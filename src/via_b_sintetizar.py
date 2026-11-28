# -*- coding: utf-8 -*-
"""Vía B (2/2) — sintetiza pacientes a partir de una ficha de estudio.

Cópula gaussiana sobre (edad, IMC, ASA-latente) para reproducir las marginales
reportadas Y mantener coherencia (edad↑ e IMC↑ -> ASA↑). Sexo y variables binarias
se muestrean independientes. Peso/talla se derivan del IMC y el sexo para que el
triple peso/talla/IMC sea consistente.

Uso:
  .venv/Scripts/python.exe -I src/via_b_sintetizar.py --ficha salida/fichas/PMC10000228.json --n 2434
"""
import argparse
import json
import os
import sys
import uuid

import numpy as np
from scipy.stats import norm

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
import reglas_plausibilidad as R
import via_b_estadisticos as VBE
import via_a_casos as VA  # reuso sanear() para blindar enums/constantes inválidas

TALLA = {"M": (172.0, 7.0), "F": (160.0, 6.5)}  # media, sd (cm)


def _centro_sd(spec):
    """(centro, sd) de una variable continua. Acepta mediana+IQR o media+DE.

    Muchos estudios reportan media±DE en vez de mediana (IQR); antes solo se leía
    'iqr' y un spec con 'sd'/'media' reventaba con KeyError. Ahora se admiten ambos."""
    centro = spec.get("mediana", spec.get("media"))
    if centro is None:
        raise ValueError(f"spec continua sin 'mediana' ni 'media': {spec}")
    if spec.get("sd") is not None:
        return centro, spec["sd"]
    if spec.get("iqr") is not None:
        return centro, (spec["iqr"][1] - spec["iqr"][0]) / 1.349  # IQR normal -> sd
    raise ValueError(f"spec continua sin 'iqr' ni 'sd': {spec}")


def _matriz_corr(nombres, correlaciones):
    k = len(nombres)
    R_ = np.eye(k)
    idx = {n: i for i, n in enumerate(nombres)}
    for (a, b), v in correlaciones.items():
        if a in idx and b in idx:
            R_[idx[a], idx[b]] = R_[idx[b], idx[a]] = v
    # proyección a la matriz PSD más cercana (por si las correlaciones no son consistentes)
    w, Vv = np.linalg.eigh(R_)
    w = np.clip(w, 1e-6, None)
    R_ = Vv @ np.diag(w) @ Vv.T
    d = np.sqrt(np.diag(R_))
    return R_ / np.outer(d, d)


def _set(p, ruta, valor):
    cur = p
    partes = ruta.split(".")
    for k in partes[:-1]:
        cur = cur.setdefault(k, {})
    cur[partes[-1]] = valor


def _cat_desde_u(u, props):
    etiquetas = list(props.keys())
    acum = np.cumsum([props[e] for e in etiquetas])
    acum = acum / acum[-1]
    i = int(np.searchsorted(acum, u))
    return etiquetas[min(i, len(etiquetas) - 1)]


def sintetizar(ficha, n, semilla=0):
    rng = np.random.default_rng(semilla)
    continuas = list(ficha["continuas"].keys())
    # ASA: limpiar claves no numéricas (p.ej. 'desconocido') que romperían int();
    # agrupar por entero y renormalizar. Si no queda nada, el estudio no aporta ASA.
    asa_props = None
    asa_raw = ficha["categoricas"].get("estado_clinico.asa")
    if asa_raw:
        tmp = {}
        for k, v in asa_raw.items():
            try:
                ik = int(float(k))
            except (TypeError, ValueError):
                continue
            tmp[str(ik)] = tmp.get(str(ik), 0.0) + v
        s = sum(tmp.values())
        if s > 0:
            asa_props = {k: v / s for k, v in tmp.items()}
    tiene_asa = asa_props is not None
    nombres = continuas + (["estado_clinico.asa"] if tiene_asa else [])
    if nombres:
        Rmat = _matriz_corr(nombres, ficha["correlaciones"])
        Z = rng.multivariate_normal(np.zeros(len(nombres)), Rmat, size=n)
    else:
        Z = np.zeros((n, 0))  # ficha sin continuas ni ASA (p.ej. solo sexo/binarias)

    pacientes = []
    for r in range(n):
        p = {"especie": "humano",
             "procedencia": {"patient_id": str(uuid.uuid4()), "record_type": "sintetico",
                             "source_design": ficha["source_design"], "source_pmid": ficha.get("source_pmid"),
                             "source_pmcid": ficha.get("source_pmcid"), "source_study_id": ficha["study_id"],
                             "source_country": ficha.get("pais"), "source_year": ficha.get("anio"),
                             "metodo": "copula_gaussiana", "confianza": None},
             "demografia": {}, "estado_clinico": {}, "cirugia": {}, "anestesia": {},
             "intra_postop": {}, "variables_extra": {}}

        # continuas
        for j, nom in enumerate(continuas):
            spec = ficha["continuas"][nom]
            centro, sd = _centro_sd(spec)
            val = centro + Z[r, j] * sd
            val = float(np.clip(val, spec.get("min", -1e9), spec.get("max", 1e9)))
            val = round(val, spec.get("decimales", 1))
            if spec.get("decimales", 1) == 0:
                val = int(val)
            _set(p, nom, val)

        # ASA (ordinal por copula)
        if tiene_asa:
            u = norm.cdf(Z[r, len(continuas)])
            _set(p, "estado_clinico.asa", int(_cat_desde_u(u, asa_props)))

        # otras categóricas independientes (p.ej. sexo)
        for nom, props in ficha["categoricas"].items():
            if nom == "estado_clinico.asa":
                continue
            _set(p, nom, _cat_desde_u(rng.random(), props))

        # binarias -> variables_extra
        for nom, prev in ficha.get("binarias", {}).items():
            clave = nom.split(".", 1)[1] if nom.startswith("extra.") else nom
            p["variables_extra"][clave] = bool(rng.random() < prev)

        # constantes del estudio
        for nom, val in ficha.get("constantes", {}).items():
            _set(p, nom, list(val) if isinstance(val, list) else val)
        p["estado_clinico"].setdefault("comorbilidades", [])

        # derivar talla/peso desde IMC + sexo
        imc = p["demografia"].get("imc")
        sexo = p["demografia"].get("sexo", "M")
        if imc:
            mu, sd = TALLA.get(sexo, TALLA["M"])
            talla = float(np.clip(rng.normal(mu, sd), 140, 205))
            p["demografia"]["talla_cm"] = round(talla)
            p["demografia"]["peso_kg"] = round(imc * (talla / 100) ** 2, 1)

        # grupo etario coherente
        p["demografia"]["grupo_etario"] = R.grupo_etario(p["demografia"].get("edad_anios"))
        # sanear: coacciona enums/constantes inválidas (p.ej. una técnica en texto libre)
        pacientes.append(VA.sanear(p))
    return pacientes


def main():
    import jsonschema
    ap = argparse.ArgumentParser()
    ap.add_argument("--ficha", default=os.path.join(RAIZ, "salida", "fichas", "PMC10000228.json"))
    ap.add_argument("--salida", default=os.path.join(RAIZ, "salida", "pilot_sinteticos.jsonl"))
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--semilla", type=int, default=0)
    args = ap.parse_args()

    ficha = VBE.cargar_ficha(args.ficha)
    n = args.n or ficha["n"]
    pacientes = sintetizar(ficha, n, args.semilla)

    sch = json.load(open(os.path.join(RAIZ, "esquema", "paciente.schema.json"), encoding="utf-8"))
    val = jsonschema.Draft202012Validator(sch)
    os.makedirs(os.path.dirname(args.salida), exist_ok=True)
    n_err = n_inc = 0
    with open(args.salida, "w", encoding="utf-8") as out:
        for p in pacientes:
            errs = list(val.iter_errors(p))
            if errs:
                n_err += 1
                if n_err <= 3:
                    print(f"  ESQUEMA: {errs[0].message}", file=sys.stderr)
                continue
            inc = R.revisar(p)
            n_inc += sum(1 for i in inc if i[0] == "error")
            p["_incidencias"] = inc
            out.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"Sintetizados {n - n_err}/{n} -> {args.salida}  (errores esquema={n_err}, errores plausibilidad={n_inc})")


if __name__ == "__main__":
    main()
