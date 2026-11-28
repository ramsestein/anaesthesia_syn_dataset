# -*- coding: utf-8 -*-
"""Transferencia a INSPIRE DESGLOSADA por sub-origen del dataset nuevo.

Sub-orígenes (source_design):
  cohortes        -> sintético desde cohortes      (19,3M disponibles)
  casos_control   -> sintético desde casos-control (649k disponibles)
  casos_clinicos  -> pacientes reales de case reports (45.453)

Para una comparación JUSTA se entrena cada sub-origen con el MISMO n (= el menor,
los 45.453 casos clínicos; los otros dos se submuestrean a esa cifra), y siempre se
prueba contra el MISMO conjunto de test de INSPIRE y el mismo techo intra-INSPIRE.

Uso:
  .venv/Scripts/python.exe -I scripts/validacion_inspire/analisis_suborigen.py
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.model_selection import train_test_split

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analisis as A          # make_X, hgb, _eval, _xy, c2st, TARGETS, proba_alineada, SEED...
import preparar as P          # grupo_sintetico, tecnica_sintetica, bmi_de, _f

RAIZ = os.path.dirname(os.path.dirname(HERE))
PREP = os.path.join(RAIZ, "results", "inspire", "prep")
OUT = os.path.join(RAIZ, "results", "inspire")
PARQUET = os.path.join(RAIZ, "dataset", "pacientes.parquet")
DISENOS = {"cohortes": 19302208, "casos_control": 649736, "casos_clinicos": 45453}
CAP = min(DISENOS.values())   # 45.453 -> mismo n por sub-origen
COLS_PREP = ["cohort", "record_type", "source_design", "age", "sex", "bmi", "asa", "group", "technique"]


def muestrear_por_diseno(seed=11):
    cols = ["demografia.edad_anios", "demografia.sexo", "demografia.imc",
            "demografia.peso_kg", "demografia.talla_cm", "estado_clinico.asa",
            "cirugia.especialidad", "anestesia.tecnica", "record_type", "source_design"]
    pf = pq.ParquetFile(PARQUET)
    rng = np.random.default_rng(seed)
    prob = {d: min(1.0, CAP / n) for d, n in DISENOS.items()}
    filas = {d: [] for d in DISENOS}
    for b in pf.iter_batches(batch_size=200000, columns=cols):
        d = b.to_pydict()
        for i in range(len(d["record_type"])):
            sd = d["source_design"][i]
            if sd not in filas or len(filas[sd]) >= CAP:
                continue
            if rng.random() >= prob[sd]:
                continue
            sx = d["demografia.sexo"][i]
            sx = sx if sx in ("M", "F") else None
            imc = P._f(d["demografia.imc"][i], 8, 90)
            if np.isnan(imc):
                imc = P.bmi_de(d["demografia.peso_kg"][i], d["demografia.talla_cm"][i])
            filas[sd].append((
                "nuevo", d["record_type"][i], sd,
                P._f(d["demografia.edad_anios"][i], 0, 120), sx, imc,
                P._f(d["estado_clinico.asa"][i], 1, 5),
                P.grupo_sintetico(d["cirugia.especialidad"][i]),
                P.tecnica_sintetica(d["anestesia.tecnica"][i]),
            ))
    return {d: pd.DataFrame(filas[d], columns=COLS_PREP) for d in DISENOS}


def main():
    os.makedirs(OUT, exist_ok=True)
    ins = pd.read_parquet(os.path.join(PREP, "inspire.parquet"))
    print(f"CAP (n por sub-origen) = {CAP}", flush=True)
    print("Muestreando por sub-origen...", flush=True)
    sub = muestrear_por_diseno()
    for d, df in sub.items():
        print(f"  {d:16s} n={len(df)}", flush=True)

    resultados = {"cap_por_suborigen": CAP, "objetivos": {}, "c2st": {}}

    # --- transferencia por objetivo, con techo y test INSPIRE fijos ---
    for target, spec in A.TARGETS.items():
        clave = "auc" if spec["tipo"] == "bin" else "macro_auc"
        Xi, yi = A._xy(ins, target)
        strat = yi if spec["tipo"] == "bin" or len(np.unique(yi)) > 1 else None
        Xi_tr, Xi_te, yi_tr, yi_te = train_test_split(Xi, yi, test_size=0.3, random_state=A.SEED, stratify=strat)
        m_ins = A.hgb().fit(Xi_tr, yi_tr)
        techo = A._eval(m_ins, Xi_te, yi_te, spec)[clave]
        fila = {"metrica": clave, "within_inspire": techo, "por_suborigen": {}}
        for d, df in sub.items():
            Xn, yn = A._xy(df, target)
            m_d = A.hgb().fit(Xn, yn)
            tstr = A._eval(m_d, Xi_te, yi_te, spec)[clave]
            fila["por_suborigen"][d] = {
                "n_entreno": int(len(yn)), "tstr": tstr,
                "retencion": round(tstr / techo, 4) if techo else None,
            }
        resultados["objetivos"][target] = fila
        print(f"{target}: techo={techo} | " +
              " ".join(f"{d}={fila['por_suborigen'][d]['tstr']}" for d in sub), flush=True)

    # --- C2ST por sub-origen vs INSPIRE ---
    for d, df in sub.items():
        c = A.c2st(ins, df)
        resultados["c2st"][d] = {"auc_cv": c["auc_cv"], "n_por_clase": c["n_por_clase"]}
        print(f"C2ST {d}: AUC={c['auc_cv']}", flush=True)

    with open(os.path.join(OUT, "metrics_suborigen.json"), "w", encoding="utf-8") as f:
        json.dump(resultados, f, ensure_ascii=False, indent=2)

    # --- figura: TSTR por sub-origen y objetivo (con techo) ---
    objs = list(resultados["objetivos"].keys())
    disenos = list(sub.keys())
    fig, ax = plt.subplots(figsize=(10, 4.5))
    x = np.arange(len(objs)); w = 0.22
    for j, d in enumerate(disenos):
        vals = [resultados["objetivos"][o]["por_suborigen"][d]["tstr"] for o in objs]
        ax.bar(x + (j - 1) * w, vals, w, label=d)
    for k, o in enumerate(objs):
        t = resultados["objetivos"][o]["within_inspire"]
        ax.plot([x[k] - 1.6 * w, x[k] + 1.6 * w], [t, t], "k--", lw=1.4)
    ax.plot([], [], "k--", lw=1.4, label="techo INSPIRE")
    ax.axhline(0.5, ls=":", c="gray", lw=1)
    ax.set_xticks(x); ax.set_xticklabels(objs); ax.set_ylim(0.4, 1.0)
    ax.set_ylabel("AUC (TSTR sub-origen → INSPIRE)")
    ax.set_title(f"Transferencia a INSPIRE por sub-origen (n={CAP} cada uno)")
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_suborigen.png"), dpi=110); plt.close(fig)

    # --- informe ---
    L = ["# Transferencia a INSPIRE por sub-origen del dataset\n",
         f"Cada sub-origen se entrena con el mismo n = **{CAP:,}**".replace(",", ".") +
         " (todos los casos clínicos; cohortes y casos-control submuestreados a esa cifra) "
         "y se prueba contra el mismo test de INSPIRE y el mismo techo intra-INSPIRE.\n",
         "## TSTR (entrenar en el sub-origen → predecir INSPIRE)\n",
         "| Objetivo | Métrica | Techo INSPIRE | cohortes | casos_control | casos_clinicos |\n"
         "|---|---|---:|---:|---:|---:|"]
    for o in objs:
        r = resultados["objetivos"][o]
        def cell(d):
            x = r["por_suborigen"][d]
            return f"{x['tstr']} ({x['retencion']*100:.0f}%)"
        L.append(f"| {o} | {r['metrica']} | {r['within_inspire']} | "
                 f"{cell('cohortes')} | {cell('casos_control')} | {cell('casos_clinicos')} |")
    L.append("\n(entre paréntesis, retención = TSTR / techo.)\n")
    L.append("## C2ST vs INSPIRE (0.5 = indistinguible, 1 = separable)\n")
    L.append("| Sub-origen | C2ST AUC |\n|---|---:|")
    for d in disenos:
        L.append(f"| {d} | {resultados['c2st'][d]['auc_cv']} |")
    L.append("\n![suborigen](fig_suborigen.png)\n")
    with open(os.path.join(OUT, "INFORME_suborigen.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("Listo ->", OUT, flush=True)


if __name__ == "__main__":
    main()
