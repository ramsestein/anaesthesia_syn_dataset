# -*- coding: utf-8 -*-
"""Validación por transferencia del dataset sintético contra la COHORTE QUIRÚRGICA
COMBINADA (MIMIC-IV + eICU), además de INSPIRE.

Espacio compartido (UCI no trae ASA ni técnica): edad, sexo, IMC -> grupo quirúrgico.
Mide:
  - TSTR: modelo entrenado SOLO en sintético predice el grupo quirúrgico en la
    cohorte real; retención = TSTR / techo intra-real. También por sub-cohorte
    (MIMIC, eICU) para ver generalización entre sistemas sanitarios.
  - C2ST sobre (edad, IMC, sexo, grupo): separabilidad de las distribuciones.
  - Distribucional: prevalencia de grupos y resúmenes de edad/IMC/sexo.

Uso:
  .venv/Scripts/python.exe -I scripts/validacion_inspire/analisis_cohorte_quirurgica.py
"""
import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.metrics import roc_auc_score

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analisis as A
import preparar as P

RAIZ = os.path.dirname(os.path.dirname(HERE))
PARQUET = os.path.join(RAIZ, "dataset", "pacientes.parquet")
BASE = os.path.join(RAIZ, "results", "cohorte_quirurgica")
COHORTE = os.path.join(BASE, "prep", "cohorte.parquet")
GRUPOS = A.GRUPOS
FEATS = ["age", "bmi", "sex"]         # espacio compartido (sin asa/technique)
C2ST_FEATS = ["age", "bmi", "sex", "group"]
SEED = A.SEED


def muestrear_sintetico(n_obj=220000, seed=7):
    cols = ["demografia.edad_anios", "demografia.sexo", "demografia.imc",
            "demografia.peso_kg", "demografia.talla_cm", "cirugia.especialidad"]
    pf = pq.ParquetFile(PARQUET)
    rng = np.random.default_rng(seed)
    p = min(1.0, n_obj / pf.metadata.num_rows * 1.1)
    filas = []
    for b in pf.iter_batches(batch_size=200000, columns=cols):
        d = b.to_pydict()
        for i in range(len(d["demografia.sexo"])):
            if rng.random() >= p:
                continue
            sx = d["demografia.sexo"][i]
            sx = sx if sx in ("M", "F") else None
            imc = P._f(d["demografia.imc"][i], 8, 90)
            if np.isnan(imc):
                imc = P.bmi_de(d["demografia.peso_kg"][i], d["demografia.talla_cm"][i])
            filas.append((P._f(d["demografia.edad_anios"][i], 0, 120), sx, imc,
                          P.grupo_sintetico(d["cirugia.especialidad"][i])))
        if len(filas) >= n_obj:
            break
    return pd.DataFrame(filas, columns=["age", "sex", "bmi", "group"])


def tstr_grupo(syn, real_tr, real_te):
    """Macro-AUC del grupo: entrenado en `train` y evaluado en `real_te`."""
    def entrena_eval(train):
        d = train[train["group"].isin(GRUPOS)]
        m = A.hgb().fit(A.make_X(d, FEATS), np.asarray(d["group"], dtype=object))
        te = real_te[real_te["group"].isin(GRUPOS)]
        proba = A.proba_alineada(m, A.make_X(te, FEATS), GRUPOS)
        return A.macro_auc(np.asarray(te["group"], dtype=object), proba, GRUPOS)
    return entrena_eval(syn), entrena_eval(real_tr)   # (tstr, techo)


def c2st_q(real, syn):
    n = min(len(real), len(syn))
    rng = np.random.default_rng(SEED)
    a = real.iloc[rng.permutation(len(real))[:n]]
    b = syn.iloc[rng.permutation(len(syn))[:n]]
    X = A.make_X(pd.concat([a, b], ignore_index=True), C2ST_FEATS)
    y = np.r_[np.zeros(n), np.ones(n)]
    aucs = []
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=SEED).split(X, y):
        m = A.hgb().fit(X.iloc[tr], y[tr])
        aucs.append(roc_auc_score(y[te], m.predict_proba(X.iloc[te])[:, 1]))
    return round(float(np.mean(aucs)), 4), int(n)


def main():
    global PARQUET, BASE
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(RAIZ, "dataset"))
    ap.add_argument("--out", default=BASE)
    args = ap.parse_args()
    PARQUET = os.path.join(args.dataset, "pacientes.parquet")
    BASE = args.out
    os.makedirs(BASE, exist_ok=True)
    real = pd.read_parquet(COHORTE)
    real = real[real["group"].isin(GRUPOS)].reset_index(drop=True)
    print(f"Real (combinada): {len(real):,} | MIMIC {int((real.cohort=='mimic').sum()):,} "
          f"| eICU {int((real.cohort=='eicu').sum()):,}", flush=True)
    syn = muestrear_sintetico()
    syn = syn[syn["group"].isin(GRUPOS)].reset_index(drop=True)
    print(f"Sintético muestreado (grupo en GRUPOS): {len(syn):,}", flush=True)

    res = {"n_real": len(real), "n_sintetico": len(syn), "feats": FEATS, "objetivo": "grupo_quirurgico"}

    # --- TSTR por conjunto (combinada, mimic, eicu) con el MISMO sintético ---
    tr_idx, te_idx = train_test_split(np.arange(len(real)), test_size=0.3,
                                      random_state=SEED, stratify=real["group"])
    real_tr, real_te = real.iloc[tr_idx], real.iloc[te_idx]
    res["transferencia"] = {}
    for nombre, te in [("combinada", real_te),
                       ("mimic", real_te[real_te.cohort == "mimic"]),
                       ("eicu", real_te[real_te.cohort == "eicu"])]:
        tr = real_tr if nombre == "combinada" else real_tr[real_tr.cohort == nombre]
        tstr, techo = tstr_grupo(syn, tr, te)
        res["transferencia"][nombre] = {
            "n_test": int(len(te)), "techo_intra_real": round(techo, 4),
            "tstr_sint_a_real": round(tstr, 4),
            "retencion": round(tstr / techo, 4) if techo else None,
        }
        print(f"  {nombre:10s} techo={techo:.4f} TSTR={tstr:.4f} "
              f"ret={tstr/techo*100:.0f}%", flush=True)

    # --- C2ST ---
    auc, npc = c2st_q(real, syn)
    res["c2st"] = {"auc_cv": auc, "n_por_clase": npc}
    print(f"  C2ST AUC={auc}", flush=True)

    # --- distribucional ---
    dist = {"grupo_prevalencia": {}, "continuas": {}, "sexo_F": {}}
    for g in GRUPOS:
        dist["grupo_prevalencia"][g] = {"real": round((real.group == g).mean(), 4),
                                        "sintetico": round((syn.group == g).mean(), 4)}
    for c in ["age", "bmi"]:
        dist["continuas"][c] = {"real_media": round(float(real[c].mean()), 2),
                                "sint_media": round(float(syn[c].mean()), 2)}
    dist["sexo_F"] = {"real": round(float((real.sex == "F").mean()), 4),
                      "sintetico": round(float((syn.sex == "F").mean()), 4)}
    res["distribucional"] = dist

    with open(os.path.join(BASE, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    # --- figura: techo vs TSTR por conjunto ---
    fig, ax = plt.subplots(figsize=(7, 4))
    nombres = list(res["transferencia"].keys())
    x = np.arange(len(nombres)); w = 0.38
    ax.bar(x - w/2, [res["transferencia"][n]["techo_intra_real"] for n in nombres], w, label="techo intra-real")
    ax.bar(x + w/2, [res["transferencia"][n]["tstr_sint_a_real"] for n in nombres], w, label="TSTR (sintético→real)")
    ax.axhline(0.5, ls=":", c="gray", lw=1)
    ax.set_xticks(x); ax.set_xticklabels(nombres); ax.set_ylim(0.4, 1.0)
    ax.set_ylabel("Macro-AUC grupo quirúrgico")
    ax.set_title("Transferencia a cohorte quirúrgica real (MIMIC+eICU)")
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(BASE, "fig_transferencia.png"), dpi=110); plt.close(fig)

    # --- informe ---
    t = res["transferencia"]
    mil = lambda x: f"{x:,}".replace(",", ".")
    nm = int((real.cohort == "mimic").sum())
    ne = int((real.cohort == "eicu").sum())
    L = ["# Validación por transferencia: cohorte quirúrgica combinada (MIMIC-IV + eICU)\n",
         f"Cohorte real: **{mil(len(real))}** pacientes quirúrgicos "
         f"(MIMIC {mil(nm)}, eICU {mil(ne)}). Sintético muestreado: {mil(len(syn))}.\n",
         "Las bases son de UCI y **no traen ASA ni técnica anestésica**, así que el espacio "
         "compartido es edad, sexo e IMC, y el objetivo transferible es el **grupo quirúrgico** "
         "(9 clases). Se selecciona solo a los pacientes quirúrgicos de cada base (MIMIC por "
         "`services`, eICU por `admissionDx` operatorio) y se agrupan.\n",
         "## TSTR — grupo quirúrgico (macro-AUC)\n",
         "| Conjunto | n test | Techo intra-real | TSTR (sintético→real) | Retención |\n"
         "|---|---:|---:|---:|---:|"]
    for n in ["combinada", "mimic", "eicu"]:
        r = t[n]
        L.append(f"| {n} | {r['n_test']:,} | {r['techo_intra_real']} | {r['tstr_sint_a_real']} | "
                 f"{r['retencion']*100:.0f}% |".replace(",", "."))
    L.append(f"\n**C2ST** (edad, IMC, sexo, grupo): AUC = {res['c2st']['auc_cv']} "
             "(0,5 = indistinguible, 1 = separable).\n")
    L.append("## Prevalencia de grupos (real vs sintético)\n")
    L.append("| Grupo | Real | Sintético |\n|---|---:|---:|")
    for g in GRUPOS:
        d = dist["grupo_prevalencia"][g]
        L.append(f"| {g} | {d['real']*100:.1f}% | {d['sintetico']*100:.1f}% |")
    L.append(f"\nEdad media real {dist['continuas']['age']['real_media']} vs sint "
             f"{dist['continuas']['age']['sint_media']}; IMC {dist['continuas']['bmi']['real_media']} vs "
             f"{dist['continuas']['bmi']['sint_media']}; %F real {dist['sexo_F']['real']*100:.0f} vs "
             f"sint {dist['sexo_F']['sintetico']*100:.0f}.\n")
    L.append("![transferencia](fig_transferencia.png)\n")
    with open(os.path.join(BASE, "INFORME.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("Listo ->", BASE, flush=True)


if __name__ == "__main__":
    main()
