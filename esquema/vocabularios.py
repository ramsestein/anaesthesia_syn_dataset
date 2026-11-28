# -*- coding: utf-8 -*-
"""Vocabularios controlados y normalización de términos de anestesia.

Objetivo: mapear el texto libre de los artículos (y las salidas del LLM) a un
conjunto estable de etiquetas, para que extracción (Vía A) y síntesis (Vía B)
hablen el mismo idioma. `normalizar_*` devuelve la etiqueta canónica o None.
"""
import re

# --------------------------------------------------------------------------
# COMORBILIDADES
# --------------------------------------------------------------------------
COMORBILIDADES = {
    "hipertension", "diabetes_mellitus", "cardiopatia_isquemica", "insuf_cardiaca",
    "fibrilacion_auricular", "valvulopatia", "epoc", "asma", "saos",
    "insuf_renal_cronica", "hepatopatia", "obesidad", "dislipemia", "tabaquismo",
    "ictus_previo", "enf_vascular_periferica", "hipotiroidismo", "hipertiroidismo",
    "anemia", "cancer", "demencia", "epilepsia", "artritis_reumatoide",
    "sahos", "hipertension_pulmonar", "vih", "coagulopatia",
}
_COMORB_SIN = {
    "htn": "hipertension", "hypertension": "hipertension", "high blood pressure": "hipertension",
    "dm": "diabetes_mellitus", "diabetes": "diabetes_mellitus", "t2dm": "diabetes_mellitus",
    "cad": "cardiopatia_isquemica", "coronary artery disease": "cardiopatia_isquemica",
    "ischemic heart disease": "cardiopatia_isquemica", "ihd": "cardiopatia_isquemica",
    "chf": "insuf_cardiaca", "heart failure": "insuf_cardiaca", "hfref": "insuf_cardiaca",
    "af": "fibrilacion_auricular", "atrial fibrillation": "fibrilacion_auricular",
    "copd": "epoc", "chronic obstructive": "epoc",
    "osa": "saos", "obstructive sleep apnea": "saos", "sleep apnoea": "saos",
    "ckd": "insuf_renal_cronica", "chronic kidney disease": "insuf_renal_cronica",
    "renal failure": "insuf_renal_cronica", "esrd": "insuf_renal_cronica",
    "liver disease": "hepatopatia", "cirrhosis": "hepatopatia",
    "obese": "obesidad", "obesity": "obesidad",
    "dyslipidemia": "dislipemia", "hyperlipidemia": "dislipemia",
    "smoker": "tabaquismo", "smoking": "tabaquismo",
    "stroke": "ictus_previo", "cva": "ictus_previo",
    "pvd": "enf_vascular_periferica", "peripheral vascular": "enf_vascular_periferica",
    "hypothyroidism": "hipotiroidismo", "anaemia": "anemia", "anemia": "anemia",
    "malignancy": "cancer", "tumor": "cancer", "neoplasm": "cancer",
    "dementia": "demencia", "epilepsy": "epilepsia", "seizure": "epilepsia",
    "ra": "artritis_reumatoide", "pulmonary hypertension": "hipertension_pulmonar",
}

# --------------------------------------------------------------------------
# FÁRMACOS  (canónico -> rol por defecto, unidad típica, rango de dosis plausible)
# Rango en la unidad indicada; dosis "por kg" se marcan con _por_kg=True.
# --------------------------------------------------------------------------
FARMACOS = {
    "propofol":        {"rol": "induccion", "unidad": "mg/kg", "rango": (1.0, 3.0), "por_kg": True},
    "sevoflurano":     {"rol": "mantenimiento", "unidad": "vol%", "rango": (0.5, 4.0)},
    "desflurano":      {"rol": "mantenimiento", "unidad": "vol%", "rango": (2.0, 9.0)},
    "isoflurano":      {"rol": "mantenimiento", "unidad": "vol%", "rango": (0.4, 2.5)},
    "oxido_nitroso":   {"rol": "mantenimiento", "unidad": "vol%", "rango": (30, 70)},
    "ketamina":        {"rol": "induccion", "unidad": "mg/kg", "rango": (0.5, 2.0), "por_kg": True},
    "etomidato":       {"rol": "induccion", "unidad": "mg/kg", "rango": (0.2, 0.4), "por_kg": True},
    "tiopental":       {"rol": "induccion", "unidad": "mg/kg", "rango": (3.0, 7.0), "por_kg": True},
    "midazolam":       {"rol": "sedacion", "unidad": "mg", "rango": (0.5, 10)},
    "dexmedetomidina": {"rol": "sedacion", "unidad": "mcg/kg/h", "rango": (0.2, 1.4)},
    "fentanilo":       {"rol": "analgesia", "unidad": "mcg/kg", "rango": (1, 5), "por_kg": True},
    "remifentanilo":   {"rol": "analgesia", "unidad": "mcg/kg/min", "rango": (0.05, 0.5)},
    "sufentanilo":     {"rol": "analgesia", "unidad": "mcg/kg", "rango": (0.1, 1.0), "por_kg": True},
    "alfentanilo":     {"rol": "analgesia", "unidad": "mcg/kg", "rango": (10, 50), "por_kg": True},
    "morfina":         {"rol": "analgesia", "unidad": "mg", "rango": (1, 15)},
    "rocuronio":       {"rol": "bloqueo_neuromuscular", "unidad": "mg/kg", "rango": (0.3, 1.2), "por_kg": True},
    "vecuronio":       {"rol": "bloqueo_neuromuscular", "unidad": "mg/kg", "rango": (0.08, 0.15), "por_kg": True},
    "cisatracurio":    {"rol": "bloqueo_neuromuscular", "unidad": "mg/kg", "rango": (0.1, 0.2), "por_kg": True},
    "atracurio":       {"rol": "bloqueo_neuromuscular", "unidad": "mg/kg", "rango": (0.3, 0.6), "por_kg": True},
    "succinilcolina":  {"rol": "bloqueo_neuromuscular", "unidad": "mg/kg", "rango": (0.5, 2.0), "por_kg": True},
    "sugammadex":      {"rol": "reversion", "unidad": "mg/kg", "rango": (2, 16), "por_kg": True},
    "neostigmina":     {"rol": "reversion", "unidad": "mg", "rango": (0.5, 5)},
    "bupivacaina":     {"rol": "anestesico_local", "unidad": "mg", "rango": (5, 150)},
    "levobupivacaina": {"rol": "anestesico_local", "unidad": "mg", "rango": (5, 150)},
    "ropivacaina":     {"rol": "anestesico_local", "unidad": "mg", "rango": (10, 200)},
    "lidocaina":       {"rol": "anestesico_local", "unidad": "mg", "rango": (20, 400)},
    "mepivacaina":     {"rol": "anestesico_local", "unidad": "mg", "rango": (50, 400)},
    "dantroleno":      {"rol": "otro", "unidad": "mg/kg", "rango": (1, 10), "por_kg": True},
    "efedrina":        {"rol": "vasoactivo", "unidad": "mg", "rango": (3, 30)},
    "fenilefrina":     {"rol": "vasoactivo", "unidad": "mcg", "rango": (50, 500)},
    "noradrenalina":   {"rol": "vasoactivo", "unidad": "mcg/kg/min", "rango": (0.01, 1.0)},
}
_FARM_SIN = {
    "propofol": "propofol", "sevoflurane": "sevoflurano", "desflurane": "desflurano",
    "isoflurane": "isoflurano", "nitrous oxide": "oxido_nitroso", "n2o": "oxido_nitroso",
    "ketamine": "ketamina", "etomidate": "etomidato", "thiopental": "tiopental",
    "thiopentone": "tiopental", "midazolam": "midazolam", "dexmedetomidine": "dexmedetomidina",
    "fentanyl": "fentanilo", "remifentanil": "remifentanilo", "sufentanil": "sufentanilo",
    "alfentanil": "alfentanilo", "morphine": "morfina", "rocuronium": "rocuronio",
    "vecuronium": "vecuronio", "cisatracurium": "cisatracurio", "atracurium": "atracurio",
    "succinylcholine": "succinilcolina", "suxamethonium": "succinilcolina",
    "sugammadex": "sugammadex", "neostigmine": "neostigmina",
    "bupivacaine": "bupivacaina", "levobupivacaine": "levobupivacaina",
    "ropivacaine": "ropivacaina", "lidocaine": "lidocaina", "lignocaine": "lidocaina",
    "mepivacaine": "mepivacaina", "chloroprocaine": "mepivacaina",
    "dantrolene": "dantroleno", "ephedrine": "efedrina", "phenylephrine": "fenilefrina",
    "norepinephrine": "noradrenalina", "noradrenaline": "noradrenalina",
}

ESPECIALIDADES = {
    "general", "ortopedia", "cardiaca", "toracica", "vascular", "neurocirugia",
    "urologia", "ginecologia", "obstetricia", "otorrino", "oftalmologia",
    "maxilofacial", "plastica", "pediatrica", "trasplante", "digestiva", "otra",
}
EVENTOS = {
    "hipotension", "hipertension", "bradicardia", "taquicardia", "arritmia",
    "broncoespasmo", "laringoespasmo", "desaturacion", "hipoxemia", "sangrado",
    "via_aerea_dificil", "aspiracion", "anafilaxia", "hipertermia_maligna",
    "despertar_intraoperatorio", "hipotermia",
}
COMPLICACIONES = {
    "ponv", "dolor_postop_severo", "delirio_emergencia", "bloqueo_residual",
    "reintubacion", "neumonia", "lesion_renal_aguda", "iam_postop", "ictus_postop",
    "infeccion_herida", "tromboembolismo", "reingreso_uci", "muerte", "ninguna",
}


def _norm_txt(s):
    return re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).strip()


def normalizar_comorbilidad(s):
    t = _norm_txt(s)
    if t in COMORBILIDADES:
        return t
    for k, v in _COMORB_SIN.items():
        if k in t:
            return v
    return None


def normalizar_farmaco(s):
    t = _norm_txt(s)
    if t in FARMACOS:
        return t
    for k, v in _FARM_SIN.items():
        if k in t:
            return v
    return None
