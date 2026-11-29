# -*- coding: utf-8 -*-
"""Genera dataset/README.md para el dataset NORMALIZADO (solo parquet).

Lee cobertura_norm.json (recuentos + cobertura por columna) y el esquema del
parquet (tipo por columna). No escanea las filas.

Uso:
  .venv/Scripts/python.exe -I src/generar_readme_norm.py
"""
import argparse
import json
import os

import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Reparto por sub-origen (fallback si cobertura_norm.json no trae 'por_source_design').
DISENOS_DEF = {
    "cohortes": 19302208,       # sintéticos desde cohortes
    "casos_control": 649736,    # sintéticos desde casos-control
    "casos_clinicos": 45453,    # reales extraídos de case reports
}

META = ["patient_id", "record_type", "source_design", "source_country",
        "source_pmid", "source_pmcid", "source_study_id", "source_year",
        "especie", "variables_extra_json"]

TIPO_ES = {"bool": "booleano", "double": "numérico", "int64": "entero",
           "string": "texto"}

GRUPOS = [
    ("demografia", "Demografía"),
    ("cirugia", "Cirugía"),
    ("estado_clinico", "Estado clínico"),
    ("anestesia", "Anestesia"),
    ("intra_postop", "Intra/postoperatorio"),
]


def mil(n):
    return f"{n:,}".replace(",", ".")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(RAIZ, "dataset"))
    args = ap.parse_args()
    DS = args.dataset
    PARQUET = os.path.join(DS, "pacientes.parquet")
    COB = os.path.join(DS, "cobertura_norm.json")
    with open(COB, encoding="utf-8") as f:
        cob = json.load(f)
    DISENOS = cob.get("por_source_design") or DISENOS_DEF
    sch = pq.ParquetFile(PARQUET).schema_arrow
    tipos = {sch.field(i).name: str(sch.field(i).type) for i in range(len(sch.names))}
    cobertura = cob["cobertura"]  # dict col -> fraccion (ya ordenado desc)

    n = cob["n_total"]
    nr, ns = cob["n_real_extraido"], cob["n_sintetico"]

    core = [c for c in cobertura if not c.startswith("extra.")]
    extra = [c for c in cobertura if c.startswith("extra.")]

    def fila_tabla(c):
        t = TIPO_ES.get(tipos.get(c, ""), tipos.get(c, "?"))
        pct = cobertura[c] * 100
        pres = round(cobertura[c] * n)
        pct_txt = (f"{pct:.2f}%" if pct >= 0.01 else f"{pct:.3f}%").replace(".", ",")
        return f"| `{c}` | {t} | {pct_txt} | {mil(pres)} |"

    def pctm(x):
        return f"{x*100:.2f}%".replace(".", ",")

    L = []
    L.append("# Dataset sintético de pacientes de anestesia")
    L.append("")
    L.append(f"**{mil(n)} pacientes** · **{len(tipos)} columnas** · formato **Parquet** "
             f"(`pacientes.parquet`).")
    if cob.get("licencia"):
        L.append("")
        L.append(f"Licencia: **{cob['licencia']}** (ver `LICENSE`).")
    L.append("")
    L.append("Base de datos de pacientes quirúrgicos construida a partir de literatura "
             "clínica (case reports, cohortes y estudios caso-control) y ampliada con "
             "síntesis por cópula gaussiana. Cada fila es una operación/paciente.")
    L.append("")

    # ---- Composición ----
    L.append("## Composición")
    L.append("")
    L.append("| Origen (`source_design`) | Tipo | Pacientes | % |")
    L.append("|---|---|---:|---:|")
    for d, tipo in [("cohortes", "sintético"), ("casos_control", "sintético"),
                    ("casos_clinicos", "**real extraído**")]:
        cnt = DISENOS.get(d, 0)
        if cnt:
            L.append(f"| `{d}` | {tipo} | {mil(cnt)} | {pctm(cnt/n)} |")
    L.append(f"| **Total** | | **{mil(n)}** | 100% |")
    L.append("")
    L.append(f"- Reales extraídos (`record_type = real_extraido`): **{mil(nr)}**.")
    L.append(f"- Sintéticos (`record_type = sintetico`): **{mil(ns)}**.")
    L.append("")

    # ---- Estructura ----
    L.append("## Estructura de columnas")
    L.append("")
    L.append(f"Total **{len(tipos)}** columnas = **{len(META)}** de metadatos/procedencia "
             f"+ **{len(core)}** nucleares + **{len(extra)}** clínicas normalizadas "
             f"(`extra.*`) + la bolsa íntegra `variables_extra_json`.")
    L.append("")
    L.append("### Metadatos y procedencia")
    L.append("")
    L.append("| Columna | Tipo |")
    L.append("|---|---|")
    for c in META:
        L.append(f"| `{c}` | {TIPO_ES.get(tipos.get(c,''), tipos.get(c,'?'))} |")
    L.append("")
    L.append("- `patient_id`: identificador único. `record_type`: `real_extraido` | `sintetico`.")
    L.append("- `source_design`: diseño de origen (ver Composición). `source_country`: país.")
    L.append("- `source_pmid` / `source_pmcid` / `source_study_id`: trazabilidad a la fuente "
             "(solo reales). `source_year`: año de publicación.")
    L.append("- `especie`: humano salvo casos veterinarios marcados.")
    L.append("- `variables_extra_json`: **bolsa original completa** de variables extra del "
             "paciente, en JSON (claves tal cual aparecían en la fuente). Nada se pierde en la "
             "normalización: el detalle fino queda consultable aquí.")
    L.append("")

    # ---- Normalización ----
    L.append("## Normalización de variables clínicas")
    L.append("")
    L.append("Las variables extra de los casos reales venían escritas de ~190.000 formas "
             "distintas (sinónimos, abreviaturas, plurales, acentos). Antes de empaquetar, "
             "las claves se mapean a **conceptos canónicos** fusionando sinónimos claros y "
             "combinando sus valores por paciente:")
    L.append("")
    L.append("- `HTA`, `hipertensión arterial`, `hipertenso` → **`extra.hipertension`**")
    L.append("- `DM2`, `diabetes mellitus tipo 2`, `diabético` → **`extra.diabetes_mellitus`**")
    L.append("- `SAHOS`, `OSA`, `apnea obstructiva del sueño` → **`extra.saos`**")
    L.append("- `transfusión de hematíes`, `transfusión sanguínea`, … → **`extra.transfusion`**")
    L.append("")
    L.append("Conceptos clínicamente distintos **no** se fusionan (lesión renal aguda vs "
             "crónica, hipertensión pulmonar vs sistémica, mortalidad intrahospitalaria vs "
             "30 d vs 90 d). La combinación de valores por paciente es: numérico → media, "
             "booleano → OR (cualquiera positivo), texto → primer valor. Reglas en "
             "`src/normalizar_extra.py`; empaquetado en `src/empaquetar_norm.py`.")
    L.append("")

    # ---- Umbral ----
    L.append("## Umbral de inclusión")
    L.append("")
    L.append(f"Se incluye como columna propia toda variable presente en más del "
             f"**{('%.1f' % (cob['umbral']*100)).replace('.', ',')}%** de los pacientes "
             f"(≈ {mil(round(cob['umbral']*n))} "
             f"registros). El resto permanece dentro de `variables_extra_json`. Las columnas "
             f"nucleares se incluyen siempre, aunque queden por debajo del umbral.")
    L.append("")

    # ---- Cobertura core ----
    L.append("## Columnas nucleares (cobertura)")
    L.append("")
    for pref, titulo in GRUPOS:
        cols = [c for c in core if c.split(".")[0] == pref]
        if not cols:
            continue
        L.append(f"### {titulo}")
        L.append("")
        L.append("| Columna | Tipo | Cobertura | Registros |")
        L.append("|---|---|---:|---:|")
        for c in sorted(cols, key=lambda x: -cobertura[x]):
            L.append(fila_tabla(c))
        L.append("")

    # ---- Cobertura extra ----
    L.append("## Columnas clínicas normalizadas `extra.*` (cobertura)")
    L.append("")
    L.append(f"{len(extra)} conceptos canónicos, ordenados por cobertura.")
    L.append("")
    L.append("| Columna | Tipo | Cobertura | Registros |")
    L.append("|---|---|---:|---:|")
    for c in extra:  # cobertura ya viene ordenada desc
        L.append(fila_tabla(c))
    L.append("")

    # ---- Validación ----
    L.append("## Validación por transferencia (INSPIRE)")
    L.append("")
    L.append("El dataset se validó contra la cohorte real **INSPIRE** (SNUH, Corea; cirugías "
             "reales) mediante **transferencia** (train-synthetic-test-real). Un modelo "
             "entrenado **solo** con el sintético predice INSPIRE reteniendo **~92%** del techo "
             "intra-INSPIRE en las tres tareas probadas (ASA≥3: 0,70 vs 0,75; grupo quirúrgico: "
             "0,70 vs 0,77; técnica anestésica: 0,85 vs 0,91). Las distribuciones difieren "
             "(C2ST≈0,998: distinta población, case-mix y patrón de faltantes), pero las "
             "**relaciones clínicas transfieren**: el dataset es válido para aprender "
             "relaciones reales, no es un clon distribucional.")
    L.append("")
    L.append("Por sub-origen, la capacidad de transferencia es "
             "`cohortes` > `casos_control` > `casos_clinicos` (a igual n). "
             "Resultados en `results/inspire/` (`INFORME.md`, `INFORME_suborigen.md`); "
             "código en `scripts/validacion_inspire/`.")
    L.append("")

    # ---- Limitaciones ----
    L.append("## Limitaciones")
    L.append("")
    L.append("- **Capa de desenlace/manejo casi solo en reales.** Variables de resultado y "
             "manejo intraoperatorio (mortalidad, complicaciones, vasopresores, ventilación, "
             "dolor, PONV…) provienen casi en exclusiva de los ~45.000 casos clínicos reales; "
             "en los sintéticos su cobertura es ≈0. Úsense como capa de casos reales, no como "
             "señal poblacional.")
    L.append("- **Fragmentos residuales de sinónimos.** Algunas abreviaturas poco frecuentes "
             "no se fusionaron con su concepto canónico (p. ej. `extra.enf_renal_cronica` vs "
             "`extra.insuf_renal_cronica`; `extra.insuf_renal_aguda` vs "
             "`extra.lesion_renal_aguda`; variantes de hipotensión intraoperatoria). Son cola "
             "larga <0,2% y su contenido está íntegro en `variables_extra_json`.")
    L.append("- Solo formato Parquet (sin SQLite).")
    L.append("")

    # ---- Uso ----
    L.append("## Uso")
    L.append("")
    L.append("```python")
    L.append("import pyarrow.parquet as pq")
    L.append("")
    L.append("pf = pq.ParquetFile('pacientes.parquet')")
    L.append("# por lotes (no cabe entero en RAM):")
    L.append("for lote in pf.iter_batches(batch_size=200_000,")
    L.append("                            columns=['estado_clinico.asa',")
    L.append("                                     'extra.diabetes_mellitus',")
    L.append("                                     'extra.hipertension']):")
    L.append("    df = lote.to_pandas()")
    L.append("    ...")
    L.append("```")
    L.append("")
    L.append("Archivos: `pacientes.parquet` (datos), `cobertura_norm.json` (este resumen de "
             "cobertura), `paciente.schema.json` (esquema JSON de la estructura anidada de "
             "origen).")
    L.append("")

    out = os.path.join(DS, "README.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print(f"README -> {out} ({len(L)} líneas)")
    print(f"core={len(core)} extra={len(extra)} meta={len(META)} total={len(tipos)}")


if __name__ == "__main__":
    main()
