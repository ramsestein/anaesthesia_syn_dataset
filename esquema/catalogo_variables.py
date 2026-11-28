# -*- coding: utf-8 -*-
"""Catálogo de variables del paciente y utilidades de cobertura.

- NUCLEO: variables del esquema fijo (siempre se conservan).
- EXTRAS_SUGERIDAS: variables extra canónicas que pedimos extraer "si aparecen".
  No son exhaustivas: el extractor puede añadir otras a variables_extra; el paso
  de cobertura (>20% global) decide el conjunto final.
- aplanar(paciente) -> dict {clave_punteada: valor} para contar cobertura.
"""

# Variables del núcleo (rutas punteadas). Se conservan aunque no lleguen al 20%.
NUCLEO = [
    "demografia.edad_anios", "demografia.sexo", "demografia.peso_kg",
    "demografia.talla_cm", "demografia.imc",
    "estado_clinico.asa", "estado_clinico.comorbilidades",
    "cirugia.especialidad", "cirugia.procedimiento", "cirugia.urgencia", "cirugia.duracion_min",
    "anestesia.tecnica", "anestesia.mantenimiento", "anestesia.farmacos",
    "anestesia.bloqueo_neuromuscular", "anestesia.reversion_bnm",
    "anestesia.via_aerea.dispositivo", "anestesia.via_aerea.via_aerea_dificil",
    "anestesia.monitorizacion",
    "intra_postop.eventos_intraop", "intra_postop.complicaciones",
    "intra_postop.ponv", "intra_postop.dolor_eva",
    "intra_postop.destino_postop", "intra_postop.estancia_dias", "intra_postop.desenlace",
]

# Extras canónicas sugeridas (clave -> tipo, unidad, descripción). Guían al LLM.
EXTRAS_SUGERIDAS = {
    # constantes basales
    "fc_basal_lpm":            ("number", "lpm", "frecuencia cardiaca basal"),
    "pas_basal_mmhg":          ("number", "mmHg", "presión arterial sistólica basal"),
    "pad_basal_mmhg":          ("number", "mmHg", "presión arterial diastólica basal"),
    "spo2_basal_pct":          ("number", "%", "saturación basal"),
    "temperatura_c":           ("number", "ºC", "temperatura"),
    # laboratorio
    "hb_g_dl":                 ("number", "g/dL", "hemoglobina"),
    "hematocrito_pct":         ("number", "%", "hematocrito"),
    "creatinina_mg_dl":        ("number", "mg/dL", "creatinina"),
    "plaquetas_10e9_l":        ("number", "10^9/L", "plaquetas"),
    "inr":                     ("number", "", "INR"),
    "glucosa_mg_dl":           ("number", "mg/dL", "glucosa"),
    "sodio_meq_l":             ("number", "mEq/L", "sodio"),
    "potasio_meq_l":           ("number", "mEq/L", "potasio"),
    "albumina_g_dl":           ("number", "g/dL", "albúmina"),
    # intraoperatorio
    "perdida_hematica_ml":     ("number", "mL", "pérdida hemática estimada"),
    "transfusion":             ("boolean", "", "transfusión intra/postop"),
    "fluidos_cristaloides_ml": ("number", "mL", "cristaloides administrados"),
    "diuresis_ml":             ("number", "mL", "diuresis intraop"),
    "uso_vasopresores":        ("boolean", "", "uso de vasopresores intraop"),
    "hipotension_intraop":     ("boolean", "", "hipotensión intraoperatoria"),
    "duracion_anestesia_min":  ("number", "min", "duración de la anestesia"),
    # regional / vía aérea
    "tipo_bloqueo":            ("string", "", "bloqueo regional concreto (p.ej. TAP, interescalénico)"),
    "nivel_neuroaxial":        ("string", "", "nivel de punción neuroaxial (p.ej. L3-L4)"),
    "mallampati":              ("number", "", "clase de Mallampati (1-4)"),
    "intentos_intubacion":     ("number", "", "nº de intentos de intubación"),
    # escalas / riesgo
    "stop_bang":               ("number", "", "puntuación STOP-BANG"),
    "rcri":                    ("number", "", "Revised Cardiac Risk Index"),
    "charlson":                ("number", "", "índice de Charlson"),
    "fraccion_eyeccion_pct":   ("number", "%", "FEVI"),
    # hábitos
    "tabaquismo_paq_anio":     ("number", "paq-año", "paquetes-año"),
    # desenlaces adicionales
    "mortalidad_dias":         ("number", "días", "día de la muerte si aplica"),
    "reingreso_30d":           ("boolean", "", "reingreso a 30 días"),
    "estancia_uci_dias":       ("number", "días", "estancia en UCI"),
}

# Valores que cuentan como "no informado" al medir cobertura.
_VACIO = (None, "", "no_reportado", "no_aplica", [], {})


def _presente(v):
    if v in (None, "", "no_reportado", "no_aplica"):
        return False
    if isinstance(v, (list, dict)):
        return len(v) > 0
    return True


def aplanar(paciente, incluir_extra=True):
    """Convierte un paciente en {clave_punteada: valor} para medir cobertura."""
    plano = {}

    def rec(prefijo, obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                rec(f"{prefijo}.{k}" if prefijo else k, v)
        else:
            plano[prefijo] = obj

    for seccion in ("demografia", "estado_clinico", "cirugia", "anestesia", "intra_postop"):
        rec(seccion, paciente.get(seccion, {}) or {})
    if incluir_extra:
        for k, v in (paciente.get("variables_extra") or {}).items():
            plano[f"extra.{k}"] = v
    return plano


def cobertura(pacientes, incluir_extra=True):
    """Devuelve {clave: fraccion_presente} sobre una lista de pacientes."""
    from collections import Counter
    n = len(pacientes) or 1
    pres = Counter()
    for p in pacientes:
        for k, v in aplanar(p, incluir_extra).items():
            if _presente(v):
                pres[k] += 1
    return {k: pres[k] / n for k in pres}
