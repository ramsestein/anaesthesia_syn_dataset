# -*- coding: utf-8 -*-
"""Harmoniza INSPIRE (real) y el dataset nuevo (sintético+real) a un mismo espacio
de features estático para el estudio de transferencia.

Espacio compartido por paciente/operación:
  age (años), sex (M/F), bmi (kg/m²), asa (1-5), group (grupo quirúrgico), technique
Grupos: cardiac, thoracic, vascular, neuro, ortho, general_gi, uro_gyn,
        ent_head_neck, plastic_other  (+ 'other' / None = no mapeable)
Técnica: general, neuraxial, regional, sedation  (+ None)

Salida: validacion_inspire/prep/inspire.parquet y prep/nuevo.parquet

Uso:
  .venv/Scripts/python.exe -I scripts/validacion_inspire/preparar.py --n-nuevo 250000
"""
import argparse
import csv
import gzip
import os
import re
import sys
import unicodedata

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INSPIRE_OPS = r"C:/Users/Ramsés/Desktop/Proyectos/data/inspire/operations.csv.gz"
PARQUET_NUEVO = os.path.join(RAIZ, "dataset", "pacientes.parquet")
PREP = os.path.join(RAIZ, "results", "inspire", "prep")

GRUPOS = ["cardiac", "thoracic", "vascular", "neuro", "ortho", "general_gi",
          "uro_gyn", "ent_head_neck", "plastic_other"]
TECNICAS = ["general", "neuraxial", "regional", "sedation"]


def _norm(s):
    if s is None:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    return s.strip().lower()


# ---------------------------------------------------------------- INSPIRE grupos
INSPIRE_DEPT = {
    "GS": "general_gi", "TR": "general_gi", "OS": "ortho", "NS": "neuro",
    "UR": "uro_gyn", "OG": "uro_gyn", "OB": "uro_gyn", "GY": "uro_gyn",
    "OL": "ent_head_neck", "ENT": "ent_head_neck", "DT": "ent_head_neck",
    "PS": "plastic_other", "OT": "plastic_other", "EY": "plastic_other",
    "CS": "cardiac", "TS": "thoracic", "VS": "vascular",
}


def _cts_por_pcs(pcs):
    pcs = _norm(pcs).upper()
    if pcs[:2] == "02" or pcs[:2] == "5A":
        return "cardiac"
    if len(pcs) >= 2 and pcs[0] == "0" and pcs[1] in "3456":
        return "vascular"
    return "thoracic"


def grupo_inspire(dept, pcs):
    dept = (dept or "").strip().upper()
    if dept == "CTS":
        return _cts_por_pcs(pcs)
    return INSPIRE_DEPT.get(dept, "other")


# ---------------------------------------------------- sintético especialidad->grupo
# reglas por palabra clave sobre texto normalizado (sin acentos, minúsculas); primera que acierta gana
_REGLAS_GRUPO = [
    ("neuro",         r"neurocirug|raquis|columna|\bneuro"),
    ("ortho",         r"traumatolog|ortoped|ortopedi"),
    ("cardiac",       r"cardiac|cardio"),            # cardiovascular -> cardiac (coherente con CTS)
    ("thoracic",      r"toracic|thoracic"),
    ("vascular",      r"vascular|angiolog"),
    ("uro_gyn",       r"urolog|ginecolog|obstetr"),
    ("ent_head_neck", r"otorrinolaring|maxilofacial|cabeza y cuello|\borl\b"),
    ("plastic_other", r"oftalmolog|plastic|dermatolog"),
    ("general_gi",    r"general|digestiv|colorrect|coloproct|hepatobil|bariatric|gastro|esofag|pancrea|abdominal|proctolog|endoscop"),
]
_REGLAS_GRUPO = [(g, re.compile(p)) for g, p in _REGLAS_GRUPO]
_ESP_VACIO = {"no_aplica", "no_reportado", ""}


def grupo_sintetico(esp):
    s = _norm(esp)
    if s in _ESP_VACIO:
        return None
    for g, rx in _REGLAS_GRUPO:
        if rx.search(s):
            return g
    return "other"


# ------------------------------------------------------------------- técnica
_TEC_INSPIRE = {"general": "general", "neuraxial": "neuraxial",
                "regional": "regional", "mac": "sedation"}
_TEC_SINT = {"general": "general", "neuroaxial": "neuraxial",
             "regional_periferico": "regional", "sedacion": "sedation",
             "local": "sedation", "combinada": "general"}


def tecnica_inspire(antype):
    return _TEC_INSPIRE.get(_norm(antype))


def tecnica_sintetica(t):
    return _TEC_SINT.get(_norm(t))


# --------------------------------------------------------------------- helpers
def _f(x, lo, hi):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return np.nan
    return v if lo <= v <= hi else np.nan


def bmi_de(peso, talla_cm):
    w = _f(peso, 10, 400)
    h = _f(talla_cm, 50, 230)
    if np.isnan(w) or np.isnan(h):
        return np.nan
    b = w / (h / 100.0) ** 2
    return b if 8 <= b <= 90 else np.nan


# ------------------------------------------------------------------ cargadores
def cargar_inspire():
    filas = []
    with gzip.open(INSPIRE_OPS, "rt", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            age = _f(row.get("age"), 0, 120)
            sx = (row.get("sex") or "").strip().upper()
            sx = sx if sx in ("M", "F") else None
            asa = _f(row.get("asa"), 1, 5)
            filas.append((
                "inspire", "inspire", None, None,
                age, sx, bmi_de(row.get("weight"), row.get("height")),
                asa, grupo_inspire(row.get("department"), row.get("icd10_pcs")),
                tecnica_inspire(row.get("antype")),
            ))
    return pd.DataFrame(filas, columns=["cohort", "record_type", "source_design", "study",
                                        "age", "sex", "bmi", "asa", "group", "technique"])


_COLS_NUEVO = ["demografia.edad_anios", "demografia.sexo", "demografia.imc",
               "demografia.peso_kg", "demografia.talla_cm", "estado_clinico.asa",
               "cirugia.especialidad", "anestesia.tecnica", "record_type", "source_design",
               "source_study_id", "source_pmcid"]
_COLS_OUT = ["cohort", "record_type", "source_design", "study",
             "age", "sex", "bmi", "asa", "group", "technique"]


def _fila(d, i):
    """Construye la fila harmonizada del paciente i del batch d."""
    sx = d["demografia.sexo"][i]
    sx = sx if sx in ("M", "F") else None
    imc = _f(d["demografia.imc"][i], 8, 90)
    if np.isnan(imc):
        imc = bmi_de(d["demografia.peso_kg"][i], d["demografia.talla_cm"][i])
    asa = _f(d["estado_clinico.asa"][i], 1, 5)
    # clave de estudio para la partición por estudio (evita fuga de casi-duplicados
    # del mismo artículo). Sintéticos: study_id de la ficha; reales: el pmcid.
    estudio = d["source_study_id"][i] or d["source_pmcid"][i] or f"row_{i}"
    return ("nuevo", d["record_type"][i], d["source_design"][i], estudio,
            _f(d["demografia.edad_anios"][i], 0, 120), sx, imc, asa,
            grupo_sintetico(d["cirugia.especialidad"][i]),
            tecnica_sintetica(d["anestesia.tecnica"][i]))


def cargar_nuevo(n_objetivo, seed=7, parquet=PARQUET_NUEVO):
    pf = pq.ParquetFile(parquet)
    p = min(1.0, n_objetivo / pf.metadata.num_rows)
    rng = np.random.default_rng(seed)
    filas = []
    for b in pf.iter_batches(batch_size=200000, columns=_COLS_NUEVO):
        d = b.to_pydict()
        keep = rng.random(len(d["record_type"])) < p
        filas += [_fila(d, i) for i in range(len(keep)) if keep[i]]
    return pd.DataFrame(filas, columns=_COLS_OUT)


def cargar_reales(parquet=PARQUET_NUEVO):
    """TODOS los pacientes reales extraídos (case reports) de la base, harmonizados.

    Es el conjunto para el brazo BASELINE (entrenar solo con casos reales), que debe
    usar todos los reales de la base, no los pocos que caen en el muestreo aleatorio."""
    pf = pq.ParquetFile(parquet)
    filas = []
    for b in pf.iter_batches(batch_size=200000, columns=_COLS_NUEVO):
        d = b.to_pydict()
        filas += [_fila(d, i) for i in range(len(d["record_type"]))
                  if d["record_type"][i] == "real_extraido"]
    return pd.DataFrame(filas, columns=_COLS_OUT)


def resumen(df, nombre):
    print(f"\n== {nombre}: n={len(df)} ==")
    for c in ["age", "bmi", "asa"]:
        v = df[c].dropna()
        print(f"  {c:10s} cob={100*len(v)/len(df):5.1f}%  media={v.mean():.1f}")
    for c in ["sex", "group", "technique"]:
        cob = 100 * df[c].notna().sum() / len(df)
        print(f"  {c:10s} cob={cob:5.1f}%  {dict(df[c].value_counts().head(10))}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-nuevo", type=int, default=250000, help="tamaño aprox. de la muestra del dataset nuevo")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--nuevo-parquet", default=PARQUET_NUEVO, help="parquet del que muestrear el dataset nuevo")
    ap.add_argument("--prep", default=PREP, help="carpeta de salida (inspire.parquet / nuevo.parquet)")
    ap.add_argument("--skip-inspire", action="store_true", help="no reconstruir inspire.parquet (reutilizar)")
    args = ap.parse_args()
    os.makedirs(args.prep, exist_ok=True)

    if not args.skip_inspire:
        print("Cargando INSPIRE...", flush=True)
        ins = cargar_inspire()
        resumen(ins, "INSPIRE")
        ins.to_parquet(os.path.join(args.prep, "inspire.parquet"), index=False)

    print(f"\nMuestreando dataset nuevo (~{args.n_nuevo}) de {args.nuevo_parquet}...", flush=True)
    nue = cargar_nuevo(args.n_nuevo, args.seed, args.nuevo_parquet)
    resumen(nue, "NUEVO (sintético+real)")
    nue.to_parquet(os.path.join(args.prep, "nuevo.parquet"), index=False)

    print("\nCargando TODOS los casos reales (baseline)...", flush=True)
    reales = cargar_reales(args.nuevo_parquet)
    resumen(reales, "REALES (casos clínicos extraídos)")
    reales.to_parquet(os.path.join(args.prep, "reales.parquet"), index=False)
    print("\nPrep escrito en", args.prep, flush=True)


if __name__ == "__main__":
    main()
