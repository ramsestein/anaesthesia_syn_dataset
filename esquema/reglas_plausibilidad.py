# -*- coding: utf-8 -*-
"""Reglas de coherencia clínica para un paciente del esquema.

`revisar(paciente)` devuelve una lista de incidencias (severidad, campo, mensaje).
severidad: "error" = combinación imposible; "aviso" = improbable / a revisar.
Son las reglas que hacen que un paciente sintético sea *lógico*, no solo que
cuadre estadísticamente.
"""
import vocabularios as V

GRUPO_POR_EDAD = [
    (0, 1/12, "neonato"), (1/12, 2, "lactante"), (2, 12, "infantil"),
    (12, 18, "adolescente"), (18, 65, "adulto"), (65, 121, "anciano"),
]


def grupo_etario(edad):
    if edad is None:
        return None
    for lo, hi, g in GRUPO_POR_EDAD:
        if lo <= edad < hi:
            return g
    return None


def revisar(p):
    inc = []
    d = p.get("demografia", {}) or {}
    ec = p.get("estado_clinico", {}) or {}
    an = p.get("anestesia", {}) or {}
    ip = p.get("intra_postop", {}) or {}
    ci = p.get("cirugia", {}) or {}

    edad, peso, talla, imc = d.get("edad_anios"), d.get("peso_kg"), d.get("talla_cm"), d.get("imc")

    # --- demografía ---
    if edad is not None and d.get("grupo_etario") not in (None, "no_reportado"):
        g = grupo_etario(edad)
        if g and g != d["grupo_etario"]:
            inc.append(("aviso", "demografia.grupo_etario", f"edad {edad} -> {g}, no {d['grupo_etario']}"))
    if peso and talla and imc:
        imc_calc = peso / (talla / 100) ** 2
        if abs(imc_calc - imc) > 2:
            inc.append(("error", "demografia.imc", f"IMC {imc} incoherente con peso/talla (calc {imc_calc:.1f})"))
    if edad is not None and peso is not None:
        if edad >= 18 and peso < 35:
            inc.append(("aviso", "demografia.peso_kg", f"adulto con {peso} kg"))
        if edad < 1 and peso > 15:
            inc.append(("error", "demografia.peso_kg", f"lactante <1a con {peso} kg"))

    # --- ASA / urgencia ---
    asa = ec.get("asa")
    ncomorb = len(ec.get("comorbilidades") or [])
    if asa == 1 and ncomorb >= 2:
        inc.append(("aviso", "estado_clinico.asa", f"ASA 1 con {ncomorb} comorbilidades"))
    if asa in (3, 4) and ncomorb == 0:
        inc.append(("aviso", "estado_clinico.asa", f"ASA {asa} sin comorbilidades reportadas"))
    if ec.get("asa_emergencia") and ci.get("urgencia") == "programada":
        inc.append(("error", "estado_clinico.asa_emergencia", "ASA-E en cirugía programada"))

    # --- comorbilidades en vocabulario ---
    for c in (ec.get("comorbilidades") or []):
        if c not in V.COMORBILIDADES:
            inc.append(("aviso", "estado_clinico.comorbilidades", f"'{c}' fuera de vocabulario"))

    # --- fármacos y dosis ---
    for f in (an.get("farmacos") or []):
        nombre = f.get("farmaco")
        if nombre not in V.FARMACOS:
            inc.append(("aviso", "anestesia.farmacos", f"'{nombre}' fuera de vocabulario"))
            continue
        spec = V.FARMACOS[nombre]
        dosis = f.get("dosis")
        if dosis is None:
            continue
        lo, hi = spec["rango"]
        # Solo comprobamos rango cuando la unidad coincide con la del vocabulario
        # (evita comparar una infusión mcg/kg/min con un rango de bolo mg/kg).
        if f.get("unidad") == spec["unidad"] and not (lo * 0.5 <= dosis <= hi * 1.5):
            inc.append(("aviso", "anestesia.farmacos", f"{nombre} {dosis}{f.get('unidad','')} fuera de rango {lo}-{hi}{spec['unidad']}"))

    # --- técnica vs vía aérea ---
    tecnica = an.get("tecnica")
    disp = (an.get("via_aerea") or {}).get("dispositivo")
    if tecnica in ("local", "regional_periferico") and disp == "TOT":
        inc.append(("aviso", "anestesia.via_aerea", f"técnica {tecnica} con intubación (TOT)"))

    # --- reversión vs bloqueo ---
    if an.get("reversion_bnm") in ("sugammadex", "neostigmina") and an.get("bloqueo_neuromuscular") is False:
        inc.append(("error", "anestesia.reversion_bnm", "reversión de BNM sin bloqueo neuromuscular"))

    # --- desenlace ---
    if ip.get("desenlace") in ("mortalidad_30d", "mortalidad_intrahospitalaria") and "muerte" not in (ip.get("complicaciones") or []):
        pass  # no exigimos que 'muerte' esté en complicaciones; coherente pero no obligatorio

    return inc


def es_valido(p, permitir_avisos=True):
    inc = revisar(p)
    errores = [i for i in inc if i[0] == "error"]
    return (len(errores) == 0) if permitir_avisos else (len(inc) == 0), inc
