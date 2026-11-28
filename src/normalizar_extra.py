# -*- coding: utf-8 -*-
"""Normaliza las claves de variables_extra a conceptos canónicos.

Las ~190k claves distintas son sobre todo el mismo concepto escrito de muchas
formas (sinónimos, abreviaturas, plurales, acentos) en los casos clínicos reales.
canonizar(k) mapea cada clave a un concepto canónico fusionando sinónimos CLAROS,
sin unir conceptos clínicamente distintos (IRA vs IRC, hipertensión pulmonar vs
sistémica, mortalidad intrahospitalaria vs 30d, etc.).

Estrategia:
  1) normalización sintáctica (minúsculas, sin acentos, separadores -> espacio),
  2) reglas de sinónimos (regex sobre la forma normalizada; primera que acierta gana),
  3) sin regla -> la propia forma normalizada en snake_case (así las variantes
     exactas ya se fusionan entre sí).
"""
import re
import unicodedata
from functools import lru_cache


def _norm(k):
    if k.startswith("extra."):
        k = k[6:]
    k = unicodedata.normalize("NFKD", str(k)).encode("ascii", "ignore").decode("ascii")
    k = k.lower().replace("/", " ").replace("-", " ").replace("_", " ")
    return re.sub(r"\s+", " ", k).strip()


# (regex sobre forma normalizada con espacios, canonical). ORDEN IMPORTA.
_REGLAS = [
    # --- cardio-respiratorio (específicos ANTES que genéricos) ---
    (r"\bhipertension pulmonar\b|\bhap\b|\bhtp\b", "hipertension_pulmonar"),
    (r"\bhipertension\b|\bhta\b|\bhipertension arterial\b|\bhipertenso\b", "hipertension"),
    (r"\bcardiopatia isquemica\b|\benfermedad coronaria\b|\bcoronariopatia\b|\bcardiopatia isquemica cronica\b", "cardiopatia_isquemica"),
    (r"\binfarto (de |del )?miocardio\b|\binfarto previo\b|\biam\b|\bsca\b", "infarto_miocardio_previo"),
    (r"\binsuficiencia cardiaca\b|\binsuf cardiaca\b|\bicc\b|\bfalla cardiaca\b|\bfallo cardiaco\b", "insuf_cardiaca"),
    (r"\bfibrilacion auricular\b|\bfib auricular\b|\bfa\b|\bflutter\b", "fibrilacion_auricular"),
    (r"\bvalvulopatia\b|\benfermedad valvular\b|\bestenosis aortica\b|\binsuficiencia mitral\b", "valvulopatia"),
    (r"\barritmia\b", "arritmia"),
    (r"\bepoc\b|\bcopd\b|\benfermedad pulmonar obstructiva\b|\bbroncopatia\b", "epoc"),
    (r"\basma\b", "asma"),
    (r"\b(saos|sahos|osa)\b|apnea( obstructiva)?( del sueno)?", "saos"),
    (r"\bventilacion mecanica invasiva\b|\bvmi\b|\bventilacion mecanica\b", "ventilacion_mecanica"),
    (r"\bventilacion (no|non) invasiva\b|\bvni\b|\bvmni\b|\bcpap\b|\bbipap\b", "ventilacion_no_invasiva"),
    (r"\benf(ermedad)? vascular periferica\b|\barteriopatia periferica\b|\bvasculopatia periferica\b|\bepoc periferica\b", "enf_vascular_periferica"),
    (r"\bhipertension pulmonar\b", "hipertension_pulmonar"),
    # --- renal ---
    (r"\blesion renal aguda\b|\binsuficiencia renal aguda\b|\bfracaso renal agudo\b|\baki\b|\bira\b|\bfra\b", "lesion_renal_aguda"),
    (r"\binsuficiencia renal cronica\b|\benfermedad renal cronica\b|\bnefropatia cronica\b|\berc\b|\bckd\b|\birc\b", "insuf_renal_cronica"),
    (r"\b(hemo)?dialisis\b|\bterapia (de )?(reemplazo|sustitutiva|sustitucion) renal\b|\bterapia renal sustitutiva\b|\brrt\b|\bcrrt\b|\btrr\b", "terapia_reemplazo_renal"),
    # --- endocrino / metabólico ---
    (r"\bdiabetes\b|\bdiabetes mellitus\b|\bdm2?\b|\bdiabetico\b|\bdmid\b|\bdmnid\b", "diabetes_mellitus"),
    (r"\bdislipemia\b|\bdislipidemia\b|\bhiperlipidemia\b|\bhipercolesterolemia\b", "dislipemia"),
    (r"\bobesidad\b|\bobeso\b|\bobesidad morbida\b", "obesidad"),
    (r"\bhipotiroidismo\b", "hipotiroidismo"),
    (r"\bhipertiroidismo\b", "hipertiroidismo"),
    # --- hepático / digestivo ---
    (r"\bcirrosis( hepatica)?\b", "cirrosis"),
    (r"\bhepatopatia\b|\benfermedad hepatica\b|\binsuficiencia hepatica\b|\bhepatopatia cronica\b", "hepatopatia"),
    (r"\bhepatitis b\b|\bvhb\b", "hepatitis_b"),
    (r"\bhepatitis c\b|\bvhc\b", "hepatitis_c"),
    (r"\bascitis\b", "ascitis"),
    # --- neuro / psiquiátrico ---
    (r"\bictus\b|\bacv\b|\baccidente cerebrovascular\b|\bcerebrovascular\b|\bstroke\b|\bavc\b", "ictus_previo"),
    (r"\bdemencia\b|\balzheimer\b|\bdeterioro cognitivo\b", "demencia"),
    (r"\bepilepsia\b|\bconvulsiones\b", "epilepsia"),
    (r"\bparkinson\b|\benfermedad de parkinson\b", "enfermedad_parkinson"),
    (r"\bdelirium( postoperatorio)?\b|\bsindrome confusional\b", "delirium"),
    (r"\bdepresion\b", "depresion"),
    (r"\bansiedad\b", "ansiedad"),
    # --- hematológico / inmune / oncológico ---
    (r"\banemia( preoperatoria)?\b", "anemia"),
    (r"\bcoagulopatia\b|\btrastorno (de )?(la )?coagulacion\b|\bdiscrasia sanguinea\b", "coagulopatia"),
    (r"\btrombocitopenia\b|\bplaquetopenia\b", "trombocitopenia"),
    (r"\bartritis reumatoide\b", "artritis_reumatoide"),
    (r"\b(vih|hiv)\b", "vih"),
    (r"\binmuno(supresion|deprimido|deficiencia|comprometido|depresion)\b", "inmunosupresion"),
    (r"\bcancer\b|\bneoplasia maligna\b|\bmalignidad\b|\benfermedad oncologica\b|\btumor maligno\b", "cancer"),
    (r"\bosteoporosis\b", "osteoporosis"),
    (r"\bartrosis\b|\bosteoartritis\b", "osteoartritis"),
    # --- hábitos ---
    (r"\btabaquismo\b|\bfumador\b|\btabaco\b|\bsmok(ing|er)\b|\bexfumador\b", "tabaquismo"),
    (r"\b(alcoholismo|etilismo)\b|abuso (de )?alcohol|consumo (de )?alcohol|\balcohol\b", "alcoholismo"),
    # --- fármacos crónicos ---
    (r"\banticoagula(cion|ntes?|do)\b|\bacod\b|\bdoac\b|\bsintrom\b|\bwarfarina\b|\bacenocumarol\b", "anticoagulacion"),
    (r"\bantiagrega(cion|ntes?)\b|\baas\b|\baspirina\b|\bclopidogrel\b", "antiagregacion"),
    (r"\b(cortico(ides?|terapia)|esteroides?|glucocorticoides?)( cronicos?)?\b", "corticoides_cronicos"),
    (r"\bestatinas?\b|\bstatins?\b", "estatinas"),
    (r"\bbetabloqueantes?\b|\bbeta bloqueantes?\b", "betabloqueantes"),
    (r"\b(ieca|ara ?2|ara ?ii|araii)\b", "ieca_ara2"),
    (r"\bdiureticos?\b", "diureticos"),
    (r"\binsulina\b", "insulina"),
    # --- procedimientos / abordaje ---
    (r"\btransfusion\b", "transfusion"),   # fusiona todas las transfusion_* (sangre, hematies, intra/peri/preop...)
    (r"\blaparoscopia\b|\bcirugia laparoscopica\b", "laparoscopia"),
    (r"\bintubacion( endotraqueal| orotraqueal)?\b|\biot\b|\boti\b", "intubacion"),
    (r"\btraqueostomia\b", "traqueostomia"),
    (r"\breintervencion\b|\breoperacion\b|\breintervencion quirurgica\b", "reintervencion"),
    (r"\bcesarea previa\b", "cesarea_previa"),
    (r"\bcesarea\b", "cesarea"),
    (r"\becmo\b|\boxigenacion por membrana\b", "ecmo"),
    (r"\bdialisis cronica\b", "terapia_reemplazo_renal"),
    (r"\bquimioterapia neoadyuvante\b|\bneoadyuvancia\b", "quimioterapia_neoadyuvante"),
    (r"\bquimioterapia adyuvante\b", "quimioterapia_adyuvante"),
    (r"\bquimioterapia( previa| preoperatoria)?\b", "quimioterapia"),
    (r"\bradioterapia( previa)?\b", "radioterapia"),
    # --- eventos / desenlaces (timepoints distintos NO se fusionan) ---
    (r"\bmortalidad (intrahospitalaria|hospitalaria)\b|\bmuerte intrahospitalaria\b|\bexitus\b|^mortalidad$", "mortalidad_intrahospitalaria"),
    (r"\bmortalidad (30|28) ?d(ias)?\b", "mortalidad_30d"),
    (r"\bmortalidad 90 ?d(ias)?\b", "mortalidad_90d"),
    (r"\bmortalidad uci\b", "mortalidad_uci"),
    (r"\breingreso( (30|a 30) ?d(ias)?)?\b|\breadmision( 30d)?\b", "reingreso_30d"),
    (r"\bcomplicacion(es)? (postoperatoria|postoperatorias|post operatoria)\b", "complicaciones_postoperatorias"),
    (r"\bcomplicacion(es)? intraoperatoria(s)?\b", "complicacion_intraoperatoria"),
    (r"\bshock septico\b", "shock_septico"),
    (r"\bsepsis( preoperatoria| severa| grave)?\b", "sepsis"),
    (r"\bneumonia( postoperatoria| nosocomial)?\b", "neumonia"),
    (r"\b(tvp|trombosis venosa profunda|dvt)\b", "trombosis_venosa_profunda"),
    (r"\b(tep|tromboembolismo pulmonar|embolia pulmonar)\b", "tep"),
    (r"\bfuga anastomotica\b|\bdehiscencia anastomosis\b", "fuga_anastomotica"),
    (r"\binfeccion (del )?sitio quirurgico\b|\binfeccion (de )?herida( quirurgica)?\b|\bissq\b", "infeccion_sitio_quirurgico"),
    (r"\bsdra\b|\bdistres respiratorio\b", "sdra"),
    (r"\bvasopresores?\b|\bdrogas vasoactivas\b|\bsoporte vasopresor\b", "vasopresores"),
]
_REGLAS = [(re.compile(p), c) for p, c in _REGLAS]


@lru_cache(maxsize=None)
def canonizar(clave):
    s = _norm(clave)
    if not s or s in ("no aplica", "no reportado"):
        return None
    for rx, canon in _REGLAS:
        if rx.search(s):
            return canon
    return s.replace(" ", "_")


if __name__ == "__main__":   # autotest rápido
    pruebas = ["extra.HTA", "hipertensión_arterial", "DM2", "diabetes mellitus tipo 2",
               "sahos", "SAOS", "transfusion_sanguinea", "transfusión de hematíes",
               "hemodialisis", "ERC", "insuficiencia_renal_aguda", "hiperlipidemia",
               "hipertension pulmonar", "cirrosis hepática", "FA", "ACV", "cáncer de colon"]
    for p in pruebas:
        print(f"  {p:35s} -> {canonizar(p)}")
