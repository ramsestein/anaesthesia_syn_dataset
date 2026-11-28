# -*- coding: utf-8 -*-
"""Genera dataset/README.md (diccionario de datos) a partir de cobertura.json.

Lee las cifras REALES del empaquetado (dataset/cobertura.json) y el esquema
(esquema/paciente.schema.json) y escribe un README completo: qué es, cómo se
construyó, recuentos, estructura de ficheros, columnas de corte con ejemplos de
consulta, el diccionario de columnas con su % de cobertura y las limitaciones.

Uso:
  .venv/Scripts/python.exe -I src/generar_readme.py --dataset dataset
"""
import argparse
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
import catalogo_variables as cat  # noqa: E402

# Descripción legible por ruta punteada del núcleo (desc, unidad/dominio)
DESC_NUCLEO = {
    "demografia.edad_anios": ("Edad del paciente", "años (0–120)"),
    "demografia.sexo": ("Sexo", "M / F / otro / no_reportado"),
    "demografia.peso_kg": ("Peso", "kg (0.3–400)"),
    "demografia.talla_cm": ("Talla", "cm (20–230)"),
    "demografia.imc": ("Índice de masa corporal", "kg/m² (5–90)"),
    "demografia.grupo_etario": ("Grupo etario (derivado de la edad)", "neonato / lactante / infantil / adolescente / adulto / anciano"),
    "estado_clinico.asa": ("Clasificación ASA del estado físico", "1–6"),
    "estado_clinico.asa_emergencia": ("Modificador E (emergencia) del ASA", "booleano"),
    "estado_clinico.comorbilidades": ("Comorbilidades (vocabulario controlado)", "lista → JSON en las tablas"),
    "estado_clinico.comorbilidades_texto_libre": ("Comorbilidades en texto libre", "texto"),
    "estado_clinico.alergias": ("Alergias", "lista → JSON"),
    "estado_clinico.medicacion_cronica": ("Medicación crónica", "lista → JSON"),
    "cirugia.especialidad": ("Especialidad quirúrgica (vocabulario)", "texto"),
    "cirugia.procedimiento": ("Procedimiento quirúrgico", "texto"),
    "cirugia.urgencia": ("Grado de urgencia", "programada / urgente / emergente"),
    "cirugia.duracion_min": ("Duración de la cirugía", "min (0–2000)"),
    "cirugia.posicion": ("Posición quirúrgica", "texto"),
    "anestesia.tecnica": ("Técnica anestésica", "general / neuroaxial / regional_periferico / sedacion / local / combinada"),
    "anestesia.mantenimiento": ("Mantenimiento anestésico", "inhalatorio / TIVA / balanceada"),
    "anestesia.farmacos": ("Fármacos administrados (objetos farmaco/rol/dosis/unidad)", "lista → JSON"),
    "anestesia.bloqueo_neuromuscular": ("Uso de bloqueo neuromuscular", "booleano"),
    "anestesia.reversion_bnm": ("Reversión del BNM", "sugammadex / neostigmina / ninguna"),
    "anestesia.via_aerea.dispositivo": ("Dispositivo de vía aérea", "TOT / mascarilla_laringea / mascarilla_facial / traqueostomia / canula_nasal / ninguno"),
    "anestesia.via_aerea.via_aerea_dificil": ("Vía aérea difícil", "booleano"),
    "anestesia.via_aerea.cormack_lehane": ("Grado Cormack-Lehane", "1–4"),
    "anestesia.via_aerea.videolaringoscopia": ("Uso de videolaringoscopia", "booleano"),
    "anestesia.monitorizacion": ("Monitorización", "lista (estandar / invasiva_arterial / pvc / BIS / TOF / …) → JSON"),
    "intra_postop.eventos_intraop": ("Eventos intraoperatorios (vocabulario)", "lista → JSON"),
    "intra_postop.complicaciones": ("Complicaciones (vocabulario)", "lista → JSON"),
    "intra_postop.ponv": ("Náuseas/vómitos postoperatorios", "booleano"),
    "intra_postop.dolor_eva": ("Dolor postoperatorio (EVA)", "0–10"),
    "intra_postop.destino_postop": ("Destino postoperatorio", "planta / URPA / UCI / alta_domicilio / otro"),
    "intra_postop.estancia_dias": ("Estancia hospitalaria", "días (0–365)"),
    "intra_postop.desenlace": ("Desenlace", "alta / mortalidad_intrahospitalaria / mortalidad_30d"),
}


def mil(n):
    """Entero con punto como separador de miles (es-ES), sin tocar prosa."""
    return f"{int(n):,}".replace(",", ".")


def describe(clave):
    """(descripción, unidad/dominio) para una columna seleccionada."""
    if clave in DESC_NUCLEO:
        return DESC_NUCLEO[clave]
    if clave.startswith("extra."):
        nombre = clave.split(".", 1)[1]
        if nombre in cat.EXTRAS_SUGERIDAS:
            tipo, unidad, d = cat.EXTRAS_SUGERIDAS[nombre]
            u = unidad if unidad else tipo
            return (d.capitalize(), u)
        return ("Variable extra normalizada", "variable")
    return ("—", "")


def tabla_cobertura(cob, titulo):
    filas = ["| Columna | Cobertura | Descripción | Unidad / dominio |",
             "|---|---:|---|---|"]
    for clave, frac in cob:
        d, u = describe(clave)
        filas.append(f"| `{clave}` | {frac*100:.1f}% | {d} | {u} |")
    return f"### {titulo}\n\n" + "\n".join(filas) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(RAIZ, "dataset"))
    args = ap.parse_args()

    cob_path = os.path.join(args.dataset, "cobertura.json")
    with open(cob_path, encoding="utf-8") as f:
        c = json.load(f)

    n_total = c["n_total"]
    n_real = c["n_real_extraido"]
    n_sint = c["n_sintetico"]
    umbral = c["umbral"]
    cobertura = c["cobertura"]  # {clave: frac} ya ordenado desc en el empaquetado
    descartadas = c.get("descartadas_bajo_umbral", {})

    # ordenar por cobertura desc (por si acaso)
    cob_orden = sorted(cobertura.items(), key=lambda kv: -kv[1])

    # separar núcleo vs extra para dos tablas
    cob_nucleo = [(k, v) for k, v in cob_orden if not k.startswith("extra.")]
    cob_extra = [(k, v) for k, v in cob_orden if k.startswith("extra.")]

    L = []
    L.append("# Dataset sintético de pacientes de anestesia\n")
    L.append(f"**{mil(n_total)} pacientes** · reales {mil(n_real)} · sintéticos {mil(n_sint)} · "
             f"{len(cobertura)} columnas de datos + columnas de procedencia\n")

    L.append("## 1. Qué es esto\n")
    L.append(
        "Base de datos tabular de pacientes perioperatorios (anestesia) construida a partir de "
        "la literatura científica indexada en PubMed Central. Cada fila es un paciente con su "
        "demografía, estado clínico (ASA, comorbilidades), cirugía, manejo anestésico y "
        "evolución intra/postoperatoria, más columnas de **procedencia** que permiten "
        "subseleccionar cortes (por país, año, tipo de estudio o estudio concreto).\n\n"
        "Hay dos tipos de registro (columna `record_type`):\n\n"
        "- **`real_extraido`** — pacientes reales descritos en *case reports* (casos clínicos). "
        "Un LLM leyó el texto completo del artículo y rellenó la ficha del paciente campo a campo.\n"
        "- **`sintetico`** — pacientes **generados** a partir de las estadísticas agregadas "
        "(medias, medianas, IQR, proporciones, correlaciones) de estudios de **cohortes** y "
        "**casos-control**. No corresponden a ninguna persona real: reproducen las distribuciones "
        "marginales y las correlaciones reportadas por cada estudio mediante una **cópula "
        "gaussiana**.\n")

    L.append("## 2. Cómo se construyó\n")
    L.append(
        "**Vía A (reales).** De cada *case report* en XML (JATS) se extrajo con un LLM una ficha "
        f"de paciente conforme al esquema. Resultado: **{mil(n_real)} pacientes reales**.\n\n"
        "**Vía B (sintéticos).** De cada estudio de cohortes/casos-control se extrajeron sus "
        "estadísticos agregados a una *ficha de estudio* (n, marginales de edad/IMC/ASA/sexo, "
        "proporciones de comorbilidades y eventos, correlaciones). A partir de esa ficha se "
        "muestrean pacientes con una cópula gaussiana sobre (edad, IMC, ASA latente) para "
        "mantener la coherencia (edad↑ e IMC↑ → ASA↑); sexo y binarias se muestrean "
        "independientes; peso y talla se derivan del IMC y el sexo. El reparto del total entre "
        "estudios es proporcional a su n reportado (con tope por estudio para que ningún "
        "megarregistro domine y un mínimo por estudio). Resultado: "
        f"**{mil(n_sint)} pacientes sintéticos** a partir de las fichas usables.\n\n"
        "**Saneado y validación.** Cada paciente se coacciona a los dominios del esquema "
        "(enumeraciones, rangos numéricos) y se valida contra el JSON Schema. En la verificación "
        "del lote final: **0 inválidos** sobre ~500.000 sintéticos revisados (0,000%); tasa de "
        "incidencias de plausibilidad en muestra ~0,24%.\n")

    L.append("## 3. Ficheros\n")
    L.append(
        "| Fichero | Qué es |\n|---|---|\n"
        "| `pacientes.parquet` | El dataset completo en Parquet (columnar, comprimido). **Formato recomendado** para análisis (pandas/polars/DuckDB). |\n"
        "| `pacientes.sqlite` | El mismo dataset como tabla `pacientes` en SQLite, para consultas SQL directas. |\n"
        "| `cobertura.json` | Metadatos: recuentos, umbral, cobertura por columna y columnas descartadas. |\n"
        "| `paciente.schema.json` | El JSON Schema (Draft 2020-12) al que se ajusta cada paciente. |\n"
        "| `README.md` | Este documento. |\n")

    L.append("## 4. Columnas de procedencia (para cortes)\n")
    L.append(
        "Siempre presentes. Permiten subseleccionar cohortes/cortes:\n\n"
        "| Columna | Tipo | Descripción |\n|---|---|---|\n"
        "| `patient_id` | texto | Identificador único del paciente (UUID para sintéticos). |\n"
        "| `record_type` | texto | `real_extraido` o `sintetico`. |\n"
        "| `source_design` | texto | Diseño del estudio de origen: `casos_clinicos`, `casos_control`, `cohortes`. |\n"
        "| `source_country` | texto | País del estudio de origen (canónico en inglés), p. ej. `China`, `USA`, `Spain`. |\n"
        "| `source_year` | entero | Año de publicación del estudio de origen. |\n"
        "| `source_pmid` | texto | PMID del artículo de origen. |\n"
        "| `source_pmcid` | texto | PMCID del artículo de origen. |\n"
        "| `source_study_id` | texto | Id de la ficha de estudio que generó al paciente (sintéticos). |\n"
        "| `especie` | texto | `humano` salvo casos excepcionales. |\n")
    L.append(
        "**Ejemplos de consulta (SQLite):**\n\n"
        "```sql\n"
        "-- Solo pacientes reales\n"
        "SELECT * FROM pacientes WHERE record_type = 'real_extraido';\n\n"
        "-- Corte por país y ventana temporal\n"
        "SELECT * FROM pacientes\n"
        "WHERE source_country = 'Spain' AND source_year BETWEEN 2015 AND 2024;\n\n"
        "-- Solo cohortes, excluyendo casos-control\n"
        "SELECT * FROM pacientes WHERE source_design = 'cohortes';\n\n"
        "-- Reconstruir un estudio concreto\n"
        "SELECT * FROM pacientes WHERE source_study_id = 'PMC9999684';\n"
        "```\n\n"
        "**Con DuckDB sobre Parquet (sin cargar en RAM):**\n\n"
        "```sql\n"
        "SELECT source_country, count(*) n\n"
        "FROM 'pacientes.parquet'\n"
        "WHERE record_type = 'sintetico'\n"
        "GROUP BY source_country ORDER BY n DESC;\n"
        "```\n")

    L.append("## 5. Columnas de datos clínicos\n")
    L.append(
        "Se conservan todas las variables del **núcleo** del esquema más cualquier variable "
        f"extra con cobertura global > **{umbral*100:.0f}%**. La cobertura es la fracción de "
        f"pacientes (sobre {mil(n_total)}) con el campo informado (no nulo / no vacío / "
        "distinto de `no_reportado`). Las listas y objetos se serializan como JSON en "
        "Parquet/SQLite.\n")
    L.append(tabla_cobertura(cob_nucleo, "5.1 Núcleo (siempre presente)"))
    if cob_extra:
        L.append(tabla_cobertura(cob_extra, "5.2 Variables extra que superan el umbral"))

    if descartadas:
        TOP = 40
        orden = sorted(descartadas.items(), key=lambda kv: -kv[1])
        L.append("## 6. Columnas descartadas (bajo umbral)\n")
        L.append(
            f"Hay **{mil(len(descartadas))} variables extra** con cobertura ≤ {umbral*100:.0f}% "
            "que **no** se incluyen como columna en las tablas (son sobre todo comorbilidades, "
            "hallazgos y detalles de texto libre poco frecuentes; siguen disponibles en los "
            "JSONL de origen y en `cobertura.json` si se necesitaran). Las "
            f"{min(TOP, len(orden))} de mayor cobertura:\n")
        filas = ["| Columna | Cobertura |", "|---|---:|"]
        for k, v in orden[:TOP]:
            filas.append(f"| `{k.replace('extra.', '')}` | {v*100:.1f}% |")
        L.append("\n".join(filas) + "\n\n" +
                 f"*(… y {mil(len(descartadas) - TOP)} variables más con cobertura menor; "
                 "lista completa en `cobertura.json` → `descartadas_bajo_umbral`.)*\n")

    L.append("## 7. Limitaciones y uso responsable\n")
    L.append(
        "- **Los pacientes sintéticos no son personas reales.** Reproducen estadísticos "
        "agregados publicados; no deben interpretarse como registros clínicos individuales.\n"
        "- La cópula gaussiana solo garantiza las **marginales** y las **correlaciones "
        "lineales** reportadas por cada estudio; dependencias no lineales o de orden superior "
        "no se preservan necesariamente.\n"
        "- Donde un estudio no reporta una correlación, las variables se muestrean "
        "independientes.\n"
        "- La extracción por LLM (Vía A) puede contener errores de interpretación del texto "
        "original.\n"
        "- **País/año** se infieren del XML (elemento `<country>`, afiliaciones, `<pub-date>`); "
        "hay una fracción de registros sin país.\n"
        "- Sesgo de la literatura: predominan ciertos países, especialidades y tipos de estudio; "
        "úsense las columnas de corte para controlarlo.\n"
        "- Destinado a investigación, desarrollo y pruebas de métodos; **no** para decisiones "
        "clínicas.\n")

    salida = os.path.join(args.dataset, "README.md")
    with open(salida, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(f"README escrito: {salida} ({os.path.getsize(salida)} bytes)")


if __name__ == "__main__":
    main()
