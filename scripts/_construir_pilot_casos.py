# -*- coding: utf-8 -*-
"""Construye salida/pilot_casos.jsonl con la extracción MANUAL del piloto (Vía A).

Estos 28 pacientes los extrajo el agente (LLM) a mano desde el texto de 24 casos
clínicos reales (muestra uniforme del corpus), para validar el esquema y la calidad
antes de escalar con via_a_casos.py (API). Cada registro se normaliza (vocabularios),
se valida contra el esquema y se le anotan incidencias de plausibilidad.
"""
import json
import os
import sys
import uuid

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
import vocabularios as V
import reglas_plausibilidad as R
import jsonschema


def mk(pmcid, pmid, demo=None, estado=None, cir=None, anes=None, ip=None, extra=None, conf=0.85):
    return {
        "especie": "humano",
        "procedencia": {
            "patient_id": str(uuid.uuid4()), "record_type": "real_extraido",
            "source_design": "casos_clinicos", "source_pmid": pmid, "source_pmcid": pmcid,
            "metodo": "llm:manual_piloto", "confianza": conf,
        },
        "demografia": demo or {}, "estado_clinico": estado or {}, "cirugia": cir or {},
        "anestesia": anes or {}, "intra_postop": ip or {}, "variables_extra": extra or {},
    }


def F(farmaco, rol=None, dosis=None, unidad=None):
    return {"farmaco": farmaco, "rol": rol, "dosis": dosis, "unidad": unidad}


PACIENTES = [
    mk("PMC10289481", "37363601",
       {"edad_anios": 12, "sexo": "M", "grupo_etario": "infantil"},
       {"asa": None, "comorbilidades": []},
       {"especialidad": "neurocirugia", "procedimiento": "laminectomía D7-D9 y exéresis de quiste hidatídico vertebral"},
       {"tecnica": "general"},
       {"desenlace": "alta"}),

    mk("PMC10416626", "37576922",
       {"edad_anios": 38, "sexo": "F", "grupo_etario": "adulto"},
       {"comorbilidades": []},
       {"especialidad": "ginecologia", "procedimiento": "histeroscopia con sutura intrauterina"},
       {"tecnica": "no_reportado"},
       {"desenlace": "alta"}),

    mk("PMC10543976", "37776689",
       {"edad_anios": 42, "sexo": "F", "grupo_etario": "adulto"},
       {"comorbilidades": []},
       {"especialidad": "ginecologia", "procedimiento": "laparotomía exploradora y extracción de textiloma"},
       {"tecnica": "no_reportado"},
       {"complicaciones": [], "desenlace": "alta"},
       {"temperatura_c": 36.8, "fc_basal_lpm": 94, "pas_basal_mmhg": 110, "pad_basal_mmhg": 80}),

    mk("PMC10788043", "38222221",
       {"edad_anios": 12, "sexo": "M", "grupo_etario": "infantil"},
       {"comorbilidades": [], "comorbilidades_texto_libre": "prematuridad, displasia broncopulmonar grave, retraso del desarrollo"},
       {"especialidad": "otorrino", "procedimiento": "broncoscopia flexible y rígida; laringoscopia continua durante ejercicio"},
       {"tecnica": "sedacion"},
       {"desenlace": "no_reportado"}),

    mk("PMC10914238", "38441155",
       {"edad_anios": 16, "sexo": "M", "grupo_etario": "adolescente"},
       {"comorbilidades": [], "comorbilidades_texto_libre": "cifosis de Scheuermann"},
       {"especialidad": "neurocirugia", "procedimiento": "fusión espinal posterior con osteotomías de Ponte/Smith-Petersen", "urgencia": "programada"},
       {"tecnica": "no_reportado"},
       {"desenlace": "no_reportado"}, conf=0.6),

    mk("PMC11030024", "38640331",
       {"grupo_etario": "lactante", "sexo": "no_reportado"},
       {"comorbilidades": []},
       {"especialidad": "neurocirugia", "procedimiento": "cirugía espinal con monitorización neurofisiológica (MEP)"},
       {"tecnica": "general", "mantenimiento": "balanceada",
        "farmacos": [F("sevoflurane", "induccion", None, "vol%"), F("nitrous oxide", "mantenimiento", 40, "vol%"),
                     F("propofol", "induccion", 2, "mg/kg"), F("fentanyl", "analgesia", 2, "mcg/kg"),
                     F("remifentanil", "mantenimiento", None, "mcg/kg/min")],
        "via_aerea": {"dispositivo": "TOT"}},
       {"desenlace": "no_reportado"}, conf=0.55),

    mk("PMC11146214", "38832064",
       {"edad_anios": 57, "sexo": "F", "grupo_etario": "adulto"},
       {"comorbilidades": ["cancer"]},
       {"especialidad": "neurocirugia", "procedimiento": "laminectomía L4-S2 y debulking de metástasis intradural"},
       {"tecnica": "general"},
       {"estancia_dias": 6, "desenlace": "alta"}),
    mk("PMC11146214", "38832064",
       {"edad_anios": 72, "sexo": "F", "grupo_etario": "anciano"},
       {"comorbilidades": ["cancer"]},
       {"especialidad": "neurocirugia", "procedimiento": "resección de lesión intradural L2"},
       {"tecnica": "general"},
       {"desenlace": "no_reportado"}),

    # Serie de 4 laríngeos (ASA 3, intubación despierta con videolaringoscopio)
    mk("PMC11266728", "39050282",
       {"edad_anios": 82, "sexo": "M", "grupo_etario": "anciano"},
       {"asa": 3, "comorbilidades": ["hipertension", "epoc", "tabaquismo"]},
       {"especialidad": "otorrino", "procedimiento": "laringectomía total", "urgencia": "programada"},
       {"tecnica": "general", "via_aerea": {"dispositivo": "TOT", "via_aerea_dificil": True, "videolaringoscopia": True}},
       {"desenlace": "no_reportado"},
       {"tabaquismo_paq_anio": 60}),
    mk("PMC11266728", "39050282",
       {"edad_anios": 70, "sexo": "M", "grupo_etario": "anciano"},
       {"asa": 3, "comorbilidades": ["epoc", "cardiopatia_isquemica", "tabaquismo"]},
       {"especialidad": "otorrino", "procedimiento": "laringectomía total", "urgencia": "programada"},
       {"tecnica": "general", "via_aerea": {"dispositivo": "TOT", "via_aerea_dificil": True, "videolaringoscopia": True}},
       {"desenlace": "no_reportado"},
       {"tabaquismo_paq_anio": 80}),
    mk("PMC11266728", "39050282",
       {"edad_anios": 79, "sexo": "M", "grupo_etario": "anciano"},
       {"asa": 3, "comorbilidades": ["epoc", "cardiopatia_isquemica", "tabaquismo"]},
       {"especialidad": "otorrino", "procedimiento": "laringectomía total", "urgencia": "programada"},
       {"tecnica": "general", "via_aerea": {"dispositivo": "TOT", "via_aerea_dificil": True, "videolaringoscopia": True}},
       {"desenlace": "no_reportado"},
       {"tabaquismo_paq_anio": 50}),
    mk("PMC11266728", "39050282",
       {"edad_anios": 83, "sexo": "M", "grupo_etario": "anciano"},
       {"asa": 3, "comorbilidades": ["hipertension", "epoc", "cardiopatia_isquemica", "tabaquismo"]},
       {"especialidad": "otorrino", "procedimiento": "laringectomía total", "urgencia": "programada"},
       {"tecnica": "general", "via_aerea": {"dispositivo": "TOT", "via_aerea_dificil": True, "videolaringoscopia": True}},
       {"desenlace": "no_reportado"},
       {"tabaquismo_paq_anio": 60}),

    mk("PMC11358051", "39211364",
       {"edad_anios": 73, "sexo": "F", "grupo_etario": "anciano"},
       {"comorbilidades": []},
       {"especialidad": "ortopedia", "procedimiento": "reducción y fijación interna de fractura de muñeca"},
       {"tecnica": "general", "via_aerea": {"dispositivo": "TOT", "via_aerea_dificil": True}},
       {"eventos_intraop": ["via_aerea_dificil"], "desenlace": "alta"},
       {"complicacion_via_aerea": "rotura traqueal iatrogénica (reparada por toracotomía)"}),

    mk("PMC11463715", "39385877",
       {"edad_anios": 55, "sexo": "M", "grupo_etario": "adulto"},
       {"comorbilidades": ["cancer"], "comorbilidades_texto_libre": "distrofia muscular de cinturas (LGMD)"},
       {"especialidad": "digestiva", "procedimiento": "resección anterior baja por cáncer de colon", "urgencia": "programada"},
       {"tecnica": "general", "mantenimiento": "TIVA", "bloqueo_neuromuscular": True,
        "via_aerea": {"dispositivo": "TOT", "via_aerea_dificil": True},
        "farmacos": [F("propofol", "mantenimiento", 100, "mcg/kg/min"), F("dexmedetomidine", "sedacion", 0.7, "mcg/kg/min"),
                     F("fentanyl", "analgesia", None, "mcg/kg"), F("rocuronium", "bloqueo_neuromuscular", 0.6, "mg/kg"),
                     F("lidocaine", "anestesico_local", 4, "%")]},
       {"desenlace": "alta"},
       {"apertura_bucal_cm": 2, "precaucion_hipertermia_maligna": True}),

    mk("PMC11581431", "39841040",
       {"edad_anios": 73, "sexo": "M", "grupo_etario": "anciano"},
       {"comorbilidades": ["hipertension", "saos"]},
       {"especialidad": "neurocirugia", "procedimiento": "laminectomía y exéresis de hernia discal intradural L1-2"},
       {"tecnica": "no_reportado"},
       {"desenlace": "alta"}),

    mk("PMC11695102", "39749071",
       {"edad_anios": 25, "sexo": "F", "grupo_etario": "adulto"},
       {"comorbilidades": []},
       {"especialidad": "plastica", "procedimiento": "escisión quirúrgica seriada de nevus lipomatoso cutáneo"},
       {"tecnica": "no_reportado"},
       {"desenlace": "no_reportado"}),

    mk("PMC11826064", "39958050",
       {"edad_anios": 36, "sexo": "M", "grupo_etario": "adulto"},
       {"comorbilidades": [], "comorbilidades_texto_libre": "ERGE; antecedente de funduplicatura de Nissen"},
       {"especialidad": "digestiva", "procedimiento": "gastrectomía total y Y de Roux por vólvulo gástrico", "urgencia": "emergente"},
       {"tecnica": "no_reportado"},
       {"destino_postop": "UCI", "desenlace": "no_reportado"}),

    mk("PMC11934099", "40134453",
       {"edad_anios": 50, "sexo": "F", "grupo_etario": "adulto"},
       {"comorbilidades": ["obesidad"]},
       {"especialidad": "digestiva", "procedimiento": "esplenectomía total por quiste hidatídico esplénico (situs inversus)", "urgencia": "emergente"},
       {"tecnica": "no_reportado"},
       {"complicaciones": [], "desenlace": "alta"},
       {"temperatura_c": 38.4}),

    mk("PMC12046178", "40287784",
       {"edad_anios": 75, "sexo": "F", "grupo_etario": "anciano"},
       {"comorbilidades": ["dislipemia", "cancer"]},
       {"especialidad": "otra", "procedimiento": "intubación orotraqueal por epiglotitis (infección invasiva por GAS)", "urgencia": "emergente"},
       {"tecnica": "no_reportado", "via_aerea": {"dispositivo": "TOT"}},
       {"desenlace": "no_reportado"},
       {"pas_basal_mmhg": 140, "pad_basal_mmhg": 88, "fc_basal_lpm": 98, "temperatura_c": 38.3,
        "spo2_basal_pct": 96, "plaquetas_10e9_l": 143, "leucocitos_10e9_l": 8.5,
        "pcr_mg_l": 100.9, "procalcitonina_ng_ml": 5.62}),

    mk("PMC12151529", "40497184",
       {"edad_anios": 0, "sexo": "M", "grupo_etario": "neonato", "peso_kg": 3.365},
       {"comorbilidades": [], "comorbilidades_texto_libre": "atresia pulmonar con septo íntegro; cardiopatía congénita"},
       {"especialidad": "cardiaca", "procedimiento": "manejo neonatal e intubación; paliación univentricular planificada"},
       {"tecnica": "no_reportado", "via_aerea": {"dispositivo": "TOT"}},
       {"destino_postop": "UCI", "desenlace": "no_reportado"},
       {"edad_gestacional_sem": 39, "apgar_1min": 8, "apgar_5min": 9}),

    mk("PMC12450238", "40984908",
       {"edad_anios": 28, "sexo": "F", "grupo_etario": "adulto"},
       {"comorbilidades": [], "comorbilidades_texto_libre": "déficit de G6PD"},
       {"especialidad": "ginecologia", "procedimiento": "escisión completa de tumor de células granulares vulvar"},
       {"tecnica": "local"},
       {"desenlace": "alta"}),

    mk("PMC12535675", "41116961",
       {"edad_anios": 55, "sexo": "F", "grupo_etario": "adulto"},
       {"comorbilidades": []},
       {"especialidad": "oftalmologia", "procedimiento": "intubación de vía lagrimal con tubo de silicona (dacrioendoscopia)"},
       {"tecnica": "local"},
       {"desenlace": "no_reportado"}),

    mk("PMC12616005", "41541154",
       {"edad_anios": 26, "sexo": "M", "grupo_etario": "adulto", "imc": 29},
       {"comorbilidades": [], "comorbilidades_texto_libre": "cirugía bariátrica previa"},
       {"especialidad": "urologia", "procedimiento": "cistoscopia y extracción endoscópica de cuerpo extraño vesical", "urgencia": "emergente"},
       {"tecnica": "general"},
       {"desenlace": "no_reportado"}),

    mk("PMC12708126", "41398847",
       {"edad_anios": 25, "sexo": "F", "grupo_etario": "adulto"},
       {"comorbilidades": [], "comorbilidades_texto_libre": "G2P0A1, gestante de 36+2 semanas; antecedente de embarazo ectópico"},
       {"especialidad": "obstetricia", "procedimiento": "analgesia epidural para trabajo de parto", "urgencia": "urgente"},
       {"tecnica": "neuroaxial"},
       {"desenlace": "no_reportado"},
       {"nivel_neuroaxial": "L3-L4", "complicacion_neuraxial": "neumoencéfalo"}),

    mk("PMC12808619", "41552792",
       {"edad_anios": 78, "sexo": "M", "grupo_etario": "anciano"},
       {"comorbilidades": ["diabetes_mellitus", "cancer"]},
       {"especialidad": "toracica", "procedimiento": "crioablación broncoscópica de hamartoma endobronquial (tras segmentectomía VATS)"},
       {"tecnica": "sedacion", "via_aerea": {"dispositivo": "TOT"},
        "farmacos": [F("midazolam", "sedacion", None, "mg"), F("fentanyl", "analgesia", None, "mcg")]},
       {"complicaciones": [], "desenlace": "alta"}),

    mk("PMC12900073", "41694436",
       {"edad_anios": 48, "sexo": "M", "grupo_etario": "adulto", "peso_kg": 153, "imc": 46},
       {"comorbilidades": ["obesidad"]},
       {"especialidad": None, "procedimiento": "manejo médico no quirúrgico (agonista GLP-1 y cannabis medicinal)", "urgencia": "programada"},
       {"tecnica": "no_aplica"},
       {"dolor_eva": 8, "desenlace": "alta"}),

    mk("PMC12979092", "41836224",
       {"edad_anios": 53, "sexo": "F", "grupo_etario": "adulto"},
       {"comorbilidades": []},
       {"especialidad": "neurocirugia", "procedimiento": "resección de lesión intracraneal frontal (quiste epidermoide)", "urgencia": "programada"},
       {"tecnica": "general"},
       {"desenlace": "no_reportado"}),

    mk("PMC13062338", "41970735",
       {"edad_anios": 85, "sexo": "M", "grupo_etario": "anciano"},
       {"comorbilidades": []},
       {"especialidad": "ortopedia", "procedimiento": "reducción cerrada y clavo intramedular (PFNA) por fractura intertrocantérea", "urgencia": "urgente"},
       {"tecnica": "neuroaxial"},
       {"complicaciones": [], "desenlace": "no_reportado"}),
]


def normalizar(p):
    ec = p["estado_clinico"]
    ec["comorbilidades"] = [V.normalizar_comorbilidad(x) or x for x in ec.get("comorbilidades", [])]
    for f in p.get("anestesia", {}).get("farmacos", []) or []:
        f["farmaco"] = V.normalizar_farmaco(f.get("farmaco", "")) or f.get("farmaco")
    return p


def main():
    sch = json.load(open(os.path.join(RAIZ, "esquema", "paciente.schema.json"), encoding="utf-8"))
    val = jsonschema.Draft202012Validator(sch)
    destino = os.path.join(RAIZ, "salida", "pilot_casos.jsonl")
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    n_err = 0
    with open(destino, "w", encoding="utf-8") as out:
        for p in PACIENTES:
            normalizar(p)
            errs = sorted(val.iter_errors(p), key=lambda e: list(e.path))
            if errs:
                n_err += 1
                for e in errs[:3]:
                    print(f"  ESQUEMA {p['procedencia']['source_pmcid']}: {list(e.path)} -> {e.message}", file=sys.stderr)
                continue
            p["_incidencias"] = R.revisar(p)
            out.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"Escritos {len(PACIENTES) - n_err}/{len(PACIENTES)} pacientes -> {destino}  (errores esquema: {n_err})")


if __name__ == "__main__":
    main()
