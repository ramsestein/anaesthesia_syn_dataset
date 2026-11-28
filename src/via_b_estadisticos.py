# -*- coding: utf-8 -*-
"""Vía B (1/2) — "ficha de estudio": estadísticos agregados de una cohorte/caso-control.

Una ficha describe las distribuciones marginales reportadas (Table 1) + constantes
del estudio + correlaciones latentes para dar coherencia al muestreo. La ficha del
piloto (PMC10000228) está extraída a mano de su Table 1; a escala se extraería con
LLM (mismo patrón que Vía A) ayudado por los parsers regex de abajo.

Formato de "continuas": cada variable lleva un centro y una dispersión. Admite
  - mediana + iqr:  {"mediana": 71, "iqr": [64, 77], ...}
  - media  + sd:    {"media": 71, "sd": 9.5, ...}   (lo usan muchos estudios)
El sintetizador acepta ambos (ver via_b_sintetizar._centro_sd); el constructor de
fichas a escala DEBE emitir uno de los dos (nunca una continua sin dispersión).
"""
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---- parsers para celdas de tabla (ayudan a la extracción a escala) ----
def parse_mediana_iqr(s):
    m = re.search(r"([\d.]+)\s*\(\s*([\d.]+)\s*[,–-]\s*([\d.]+)\s*\)", s or "")
    return (float(m.group(1)), [float(m.group(2)), float(m.group(3))]) if m else None


def parse_media_sd(s):
    m = re.search(r"([\d.]+)\s*[±±]\s*([\d.]+)", s or "")
    return (float(m.group(1)), float(m.group(2))) if m else None


def parse_n_pct(s):
    m = re.search(r"([\d.]+)\s*\(\s*([\d.]+)\s*%\s*\)", s or "")
    return (int(float(m.group(1))), float(m.group(2)) / 100) if m else None


# ---- Ficha del piloto (cohorte UTUC / nefroureterectomía radical) ----
FICHA_PILOTO = {
    "study_id": "PMC10000228",
    "source_pmid": "36900201",
    "source_pmcid": "PMC10000228",
    "source_design": "cohortes",
    "n": 2434,
    "poblacion": "Nefroureterectomía radical por carcinoma urotelial de tracto superior (UTUC); cohorte multicéntrica 1990-2020",
    "constantes": {
        "cirugia.especialidad": "urologia",
        "cirugia.procedimiento": "nefroureterectomía radical",
        "cirugia.urgencia": "programada",
        "anestesia.tecnica": "general",
        "estado_clinico.comorbilidades": ["cancer"],
    },
    "continuas": {
        "demografia.edad_anios": {"mediana": 71, "iqr": [64, 77], "min": 18, "max": 95, "decimales": 0},
        "demografia.imc": {"mediana": 25.8, "iqr": [23.0, 28.9], "min": 14, "max": 55, "decimales": 1},
    },
    "categoricas": {
        "demografia.sexo": {"F": 0.32, "M": 0.68},
        "estado_clinico.asa": {"1": 0.068, "2": 0.46, "3": 0.45, "4": 0.025},
    },
    "binarias": {  # prevalencia -> variables_extra booleanas
        "extra.cancer_vejiga_previo": 0.29,
        "extra.hidronefrosis": 0.43,
        "extra.ureteroscopia_diagnostica": 0.67,
        "extra.quimio_neoadyuvante": 0.05,
        "extra.linfadenectomia": 0.37,
    },
    # correlaciones latentes (copula gaussiana) para coherencia clínica
    "correlaciones": {
        ("demografia.edad_anios", "estado_clinico.asa"): 0.35,
        ("demografia.imc", "estado_clinico.asa"): 0.20,
        ("demografia.edad_anios", "demografia.imc"): -0.05,
    },
}


def guardar_ficha(ficha, carpeta=None):
    carpeta = carpeta or os.path.join(RAIZ, "salida", "fichas")
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, f"{ficha['study_id']}.json")
    serial = dict(ficha)
    serial["correlaciones"] = [[list(k), v] for k, v in ficha["correlaciones"].items()]
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(serial, f, ensure_ascii=False, indent=2)
    return ruta


def cargar_ficha(ruta):
    d = json.load(open(ruta, encoding="utf-8"))
    d["correlaciones"] = {tuple(k): v for k, v in d.get("correlaciones", [])}
    return d


if __name__ == "__main__":
    print("Ficha piloto guardada en", guardar_ficha(FICHA_PILOTO))
