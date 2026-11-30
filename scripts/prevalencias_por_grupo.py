# -*- coding: utf-8 -*-
"""Caracterización y validación de las variables `extra.*` como PREVALENCIAS por
grupo quirúrgico (item 6).

Las `extra.*` (comorbilidades, fármacos, procedimientos, desenlaces) solo pueden
tratarse como **prevalencias por grupo quirúrgico**, no como asociaciones (eso lo
cubre la transferencia, limitada a 6 variables del espacio compartido). Para cada
grupo quirúrgico se calcula la prevalencia de cada `extra.*` en los SINTÉTICOS y:
  1. se publica el perfil completo grupo × variable (CSV) y un mapa de calor;
  2. se comprueba la PLAUSIBILIDAD clínica: ciertas comorbilidades deben estar
     elevadas en los grupos esperados (p. ej. cardiopatía isquémica en 'cardiac').
La fidelidad a las cifras de origen (que estas prevalencias reproducen las de cada
ficha) se valida aparte en `scripts/fidelidad_sintesis.py`.

Uso:
  .venv/Scripts/python.exe -I scripts/prevalencias_por_grupo.py --dataset dataset_permisivo \
      --out results/permisivo/prevalencias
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

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts", "validacion_inspire"))
import preparar as P

GRUPOS = ["cardiac", "thoracic", "vascular", "neuro", "ortho", "general_gi",
          "uro_gyn", "ent_head_neck", "plastic_other", "other"]
MIN_CELDA = 50   # pacientes mínimos en una celda (grupo) para reportar prevalencia

# Plausibilidad clínica: en estos grupos la comorbilidad debería estar ELEVADA
# (entre las más altas). Cada par (grupo, variable) se da por cumplido si el grupo
# está entre los TOP_K con mayor prevalencia de esa variable.
PLAUSIBLE = [
    ("cardiac", "extra.cardiopatia_isquemica"),
    ("cardiac", "extra.insuf_cardiaca"),
    ("cardiac", "extra.hipertension"),
    ("vascular", "extra.tabaquismo"),
    ("vascular", "extra.diabetes_mellitus"),
    ("thoracic", "extra.epoc"),
    ("thoracic", "extra.tabaquismo"),
    ("uro_gyn", "extra.cancer"),
    ("general_gi", "extra.obesidad"),
]
TOP_K = 3


def acumular(parquet):
    sch = pq.ParquetFile(parquet).schema_arrow
    extra = [n for n in sch.names if n.startswith("extra.")]
    cols = ["cirugia.especialidad", "record_type"] + extra
    pf = pq.ParquetFile(parquet)
    ne = len(extra)
    sums = {g: np.zeros(ne) for g in GRUPOS}
    cnts = {g: np.zeros(ne) for g in GRUPOS}
    ngrp = {g: 0 for g in GRUPOS}
    n = 0
    for b in pf.iter_batches(batch_size=100000, columns=cols):
        df = b.to_pandas()
        mask = df["record_type"] == "sintetico"
        df = df[mask]
        if len(df) == 0:
            continue
        grp = df["cirugia.especialidad"].map(P.grupo_sintetico).fillna("other")
        grp = grp.where(grp.isin(GRUPOS), "other")
        M = df[extra].apply(lambda c: c.map({True: 1.0, False: 0.0}))
        s = M.groupby(grp).sum()
        c = M.groupby(grp).count()
        for g in s.index:
            sums[g] += s.loc[g].to_numpy()
            cnts[g] += c.loc[g].to_numpy()
        for g, k in grp.value_counts().items():
            ngrp[g] += int(k)
        n += len(df)
        if n % 2_000_000 < 100000:
            print(f"  {n:,} sintéticos...", flush=True)
    return extra, sums, cnts, ngrp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(RAIZ, "dataset"))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    ds = args.dataset if os.path.isabs(args.dataset) else os.path.join(RAIZ, args.dataset)
    parquet = os.path.join(ds, "pacientes.parquet")
    out = args.out or os.path.join(RAIZ, "results",
                                   os.path.basename(ds).replace("dataset_", "") or "full",
                                   "prevalencias")
    os.makedirs(out, exist_ok=True)

    print(f"Recorriendo {parquet}...", flush=True)
    extra, sums, cnts, ngrp = acumular(parquet)

    # tabla de prevalencias por grupo (NaN si la celda no llega al mínimo)
    prev = pd.DataFrame(index=GRUPOS, columns=extra, dtype=float)
    for g in GRUPOS:
        with np.errstate(invalid="ignore", divide="ignore"):
            prev.loc[g] = np.where(cnts[g] >= MIN_CELDA, sums[g] / np.maximum(cnts[g], 1), np.nan)
    prev.to_csv(os.path.join(out, "prevalencias_sinteticas_por_grupo.csv"))

    # plausibilidad clínica
    plaus = []
    n_ok = 0
    for g, var in PLAUSIBLE:
        if var not in prev.columns:
            continue
        col = prev[var].dropna()
        if g not in col.index or len(col) < 3:
            continue
        orden = col.sort_values(ascending=False)
        rank = list(orden.index).index(g) + 1
        ok = rank <= TOP_K
        n_ok += int(ok)
        plaus.append({"grupo": g, "variable": var, "prevalencia": round(float(col[g]), 4),
                      "rank": rank, "de": len(col), "top": round(float(orden.iloc[0]), 4),
                      "cumple": ok})

    # top comorbilidades por prevalencia media entre grupos (para el mapa de calor)
    media = prev.mean(axis=0, skipna=True).sort_values(ascending=False)
    top = [c for c in media.index if media[c] == media[c]][:20]

    res = {"base": os.path.basename(ds), "n_variables_extra": len(extra),
           "min_celda": MIN_CELDA, "n_sinteticos_por_grupo": ngrp,
           "plausibilidad": {"top_k": TOP_K, "cumplidos": n_ok, "total": len(plaus),
                             "detalle": plaus},
           "top_comorbilidades_media": {c: round(float(media[c]), 4) for c in top}}
    with open(os.path.join(out, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    # mapa de calor top comorbilidades × grupo
    if top:
        H = prev[top].astype(float)
        fig, ax = plt.subplots(figsize=(max(8, len(top) * 0.55), 5))
        im = ax.imshow(H.to_numpy(), aspect="auto", cmap="viridis", vmin=0, vmax=np.nanmax(H.to_numpy()))
        ax.set_xticks(range(len(top)))
        ax.set_xticklabels([c.replace("extra.", "") for c in top], rotation=60, ha="right", fontsize=7)
        ax.set_yticks(range(len(GRUPOS))); ax.set_yticklabels(GRUPOS, fontsize=8)
        ax.set_title("Prevalencia por grupo quirúrgico (sintético)")
        fig.colorbar(im, ax=ax, fraction=0.025)
        fig.tight_layout(); fig.savefig(os.path.join(out, "fig_prevalencias.png"), dpi=110); plt.close(fig)

    # informe
    def _mil(n):
        return f"{int(n):,}".replace(",", ".")
    L = ["# Prevalencias de `extra.*` por grupo quirúrgico\n",
         f"**{len(extra)} variables** `extra.*` (comorbilidades, fármacos, procedimientos y "
         "desenlaces) caracterizadas por su **prevalencia en cada grupo quirúrgico** sobre los "
         "pacientes sintéticos. Perfil completo grupo × variable en "
         "`prevalencias_sinteticas_por_grupo.csv`.\n",
         "![prevalencias](fig_prevalencias.png)\n",
         "## Plausibilidad clínica\n",
         f"Comprobación: ciertas comorbilidades deben estar entre las **{TOP_K} más altas** en el "
         f"grupo esperado. Cumplidos **{n_ok}/{len(plaus)}**.\n",
         "| Grupo esperado | Variable | Prevalencia | Rank (de grupos) | Cumple |\n|---|---|---:|---:|:--:|"]
    for p in plaus:
        L.append(f"| {p['grupo']} | `{p['variable']}` | {p['prevalencia']*100:.1f}% | "
                 f"{p['rank']}/{p['de']} | {'✓' if p['cumple'] else '✗'} |")
    L.append("\n## Alcance (importante)\n"
             "- La **transferencia** (INSPIRE, cohorte quirúrgica) valida **asociaciones** y solo "
             "cubre 6 variables del espacio compartido (edad, sexo, IMC, ASA, grupo, técnica).\n"
             "- Las **202 `extra.*`** se caracterizan y validan únicamente como **prevalencias por "
             "grupo**: su fidelidad a las cifras de origen (cada ficha de la literatura) se mide en "
             "el análisis de fidelidad (error absoluto de prevalencia ~0,015), y aquí se comprueba "
             "su plausibilidad clínica por grupo. **No se afirma** que reproduzcan las asociaciones "
             "entre `extra.*` ni su estructura de covarianza: la síntesis las muestrea de forma "
             "independiente dentro de cada ficha.\n")
    with open(os.path.join(out, "INFORME.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(f"Plausibilidad: {n_ok}/{len(plaus)} cumplidos", flush=True)
    print("->", out, flush=True)


if __name__ == "__main__":
    main()
