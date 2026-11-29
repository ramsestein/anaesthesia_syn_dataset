# -*- coding: utf-8 -*-
"""Construye una COHORTE QUIRÚRGICA EXTERNA COMBINADA (MIMIC-IV + eICU) para validar
el dataset sintético por transferencia, además de INSPIRE.

MIMIC-IV y eICU son bases de UCI mixta; se seleccionan SOLO sus pacientes
quirúrgicos y se agrupan en una cohorte común. Como son bases de UCI, NO traen
ASA ni técnica anestésica: el espacio compartido con el sintético es
edad, sexo, IMC y grupo quirúrgico (+ mortalidad intrahospitalaria).

Identificación de quirúrgicos y grupo (según ../data/harmonization.yaml §4):
  - MIMIC: hosp/services.curr_service en el conjunto quirúrgico -> mimic_service.
  - eICU : admissionDx con fila '|Operative|Diagnosis|' -> eicu_admitdx_regex.

Salida: results/cohorte_quirurgica/prep/cohorte.parquet
  columnas: cohort(mimic|eicu), age, sex(M/F), bmi, group, mortalidad(0/1|NaN)

Uso:
  .venv/Scripts/python.exe -I scripts/validacion_inspire/preparar_cohorte_quirurgica.py
"""
import os
import re

import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = r"C:/Users/Ramsés/Desktop/Proyectos/data"
MIMIC = os.path.join(DATA, "mimic4", "hosp")
EICU = os.path.join(DATA, "eicu")
OUT = os.path.join(RAIZ, "results", "cohorte_quirurgica", "prep")

GRUPOS = ["cardiac", "thoracic", "vascular", "neuro", "ortho", "general_gi",
          "uro_gyn", "ent_head_neck", "plastic_other"]

# --- MIMIC: curr_service quirúrgico -> grupo (harmonization.yaml) ---
MIMIC_SERVICE = {"CSURG": "cardiac", "TSURG": "thoracic", "VSURG": "vascular",
                 "NSURG": "neuro", "SURG": "general_gi", "TRAUM": "general_gi",
                 "ORTHO": "ortho", "GU": "uro_gyn", "GYN": "uro_gyn", "OBS": "uro_gyn",
                 "ENT": "ent_head_neck", "DENT": "ent_head_neck", "PSURG": "plastic_other",
                 "EYE": "plastic_other"}
# prioridad: específico antes que general (determinista si un hadm tiene varios)
MIMIC_PRIO = ["CSURG", "TSURG", "VSURG", "NSURG", "ORTHO", "PSURG", "ENT", "DENT",
              "GU", "GYN", "OBS", "EYE", "TRAUM", "SURG"]

# --- eICU: regex sobre admitdxpath operativo, por prioridad (primera que acierta) ---
EICU_REGEX = [
    ("cardiac", r"(?i)CABG|valve|aortic root|cardiac|heart transplant|ventricular assist"),
    ("thoracic", r"(?i)\|Respiratory\||thoracotomy|lobectomy|pneumonectomy|esophag"),
    ("vascular", r"(?i)aneurysm|endarterectomy|bypass graft|(?<!cardio)vascular|embolectomy|amputation"),
    ("neuro", r"(?i)\|Neurologic\||craniotomy|spinal|laminectomy"),
    ("general_gi", r"(?i)\|Gastrointestinal\||bowel|colectomy|whipple|liver|pancrea|gastrectomy|cholecyst"),
    ("ortho", r"(?i)\|Musculoskeletal|fracture|hip|knee|orthopedic"),
    ("uro_gyn", r"(?i)\|Genitourinary\||nephrectomy|cystectomy|hysterectomy|prostat|renal transplant"),
    ("ent_head_neck", r"(?i)head and neck|neck dissection|laryn|thyroid"),
    ("plastic_other", r"(?i)\|Operative\|"),
]
EICU_REGEX = [(g, re.compile(p)) for g, p in EICU_REGEX]
OPERATIVE = re.compile(r"(?i)\|Operative\|Diagnosis\|")


def _num(s, lo, hi):
    v = pd.to_numeric(s, errors="coerce")
    return v.where((v >= lo) & (v <= hi))


def cargar_mimic():
    pac = pd.read_csv(os.path.join(MIMIC, "patients.csv.gz"),
                      usecols=["subject_id", "gender", "anchor_age"])
    pac["sex"] = pac["gender"].map({"M": "M", "F": "F"})
    pac["age"] = _num(pac["anchor_age"], 0, 120)

    # BMI desde omr (result_name "BMI (kg/m2)"), mediana por subject
    omr = pd.read_csv(os.path.join(MIMIC, "omr.csv.gz"),
                      usecols=["subject_id", "result_name", "result_value"])
    bmi = omr[omr["result_name"] == "BMI (kg/m2)"].copy()
    bmi["bmi"] = _num(bmi["result_value"], 8, 90)
    bmi = bmi.groupby("subject_id")["bmi"].median()

    # hadm quirúrgicos y su grupo
    srv = pd.read_csv(os.path.join(MIMIC, "services.csv.gz"),
                      usecols=["subject_id", "hadm_id", "curr_service"])
    srv = srv[srv["curr_service"].isin(MIMIC_SERVICE)]
    prio = {s: i for i, s in enumerate(MIMIC_PRIO)}
    srv["prio"] = srv["curr_service"].map(prio)
    srv = srv.sort_values("prio").drop_duplicates("hadm_id", keep="first")
    srv["group"] = srv["curr_service"].map(MIMIC_SERVICE)

    adm = pd.read_csv(os.path.join(MIMIC, "admissions.csv.gz"),
                      usecols=["hadm_id", "subject_id", "hospital_expire_flag"])

    df = srv.merge(adm[["hadm_id", "hospital_expire_flag"]], on="hadm_id", how="left")
    df = df.merge(pac[["subject_id", "age", "sex"]], on="subject_id", how="left")
    df = df.merge(bmi.rename("bmi"), on="subject_id", how="left")
    df["cohort"] = "mimic"
    df["mortalidad"] = pd.to_numeric(df["hospital_expire_flag"], errors="coerce")
    return df[["cohort", "age", "sex", "bmi", "group", "mortalidad"]]


def cargar_eicu():
    pat = pd.read_csv(os.path.join(EICU, "patient.csv.gz"),
                      usecols=["patientunitstayid", "gender", "age", "admissionheight",
                               "admissionweight", "hospitaldischargestatus"])
    pat["sex"] = pat["gender"].map({"Male": "M", "Female": "F"})
    pat["age"] = _num(pat["age"].replace({"> 89": 90}), 0, 120)
    h = _num(pat["admissionheight"], 120, 230) / 100.0
    w = _num(pat["admissionweight"], 25, 350)
    pat["bmi"] = (w / (h ** 2)).where(lambda x: (x >= 8) & (x <= 90))
    pat["mortalidad"] = (pat["hospitaldischargestatus"] == "Expired").astype(float)
    pat.loc[pat["hospitaldischargestatus"].isna(), "mortalidad"] = np.nan

    adx = pd.read_csv(os.path.join(EICU, "admissionDx.csv.gz"),
                      usecols=["patientunitstayid", "admitdxpath"])
    adx = adx[adx["admitdxpath"].astype(str).str.contains(OPERATIVE)]
    # grupo por unidad: primera regex (prioridad) que acierta en alguna fila operativa
    grupo = {}
    for uid, paths in adx.groupby("patientunitstayid")["admitdxpath"]:
        texto = " ".join(paths.astype(str))
        for g, rx in EICU_REGEX:
            if rx.search(texto):
                grupo[uid] = g
                break
    g = pd.Series(grupo, name="group")
    g.index.name = "patientunitstayid"
    df = pat.merge(g.reset_index(), on="patientunitstayid", how="inner")
    df["cohort"] = "eicu"
    return df[["cohort", "age", "sex", "bmi", "group", "mortalidad"]]


def main():
    os.makedirs(OUT, exist_ok=True)
    print("Cargando MIMIC-IV...", flush=True)
    m = cargar_mimic()
    print(f"  MIMIC quirúrgicos: {len(m):,}", flush=True)
    print("Cargando eICU...", flush=True)
    e = cargar_eicu()
    print(f"  eICU quirúrgicos: {len(e):,}", flush=True)

    df = pd.concat([m, e], ignore_index=True)
    df = df[df["group"].isin(GRUPOS)]
    df.to_parquet(os.path.join(OUT, "cohorte.parquet"), index=False)

    print(f"\nCohorte combinada: {len(df):,} pacientes quirúrgicos")
    print("Por cohorte:\n", df["cohort"].value_counts().to_string())
    print("\nGrupo quirúrgico (combinado):\n", df["group"].value_counts().to_string())
    print("\nCobertura de features:")
    for c in ["age", "sex", "bmi", "mortalidad"]:
        print(f"  {c}: {df[c].notna().mean()*100:5.1f}% informado")
    print(f"\nedad media {df['age'].mean():.1f} | %F {(df['sex']=='F').mean()*100:.1f} | "
          f"IMC medio {df['bmi'].mean():.1f} | mortalidad {df['mortalidad'].mean()*100:.1f}%")
    print(f"\n-> {os.path.join(OUT, 'cohorte.parquet')}")


if __name__ == "__main__":
    main()
