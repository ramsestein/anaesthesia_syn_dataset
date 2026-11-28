# Composición y cobertura del dataset

Resumen legible de `dataset/pacientes.parquet`. La fuente canónica y completa (las
240 columnas con su cobertura exacta) está en `dataset/cobertura_norm.json`; el
detalle por columna, también en `dataset/README.md`.

## Composición

**19.997.397 pacientes** · **240 columnas** · Parquet.

| Origen (`source_design`) | Tipo | Pacientes | % |
|---|---|---:|---:|
| `cohortes` | sintético | 19.302.208 | 96,52% |
| `casos_control` | sintético | 649.736 | 3,25% |
| `casos_clinicos` | real extraído | 45.453 | 0,23% |
| **Total** | | **19.997.397** | 100% |

## Estructura de columnas

240 = **10** metadatos/procedencia + **28** nucleares + **202** clínicas
normalizadas (`extra.*`) + `variables_extra_json` (bolsa original íntegra).

- **Metadatos**: `patient_id`, `record_type`, `source_design`, `source_country`,
  `source_pmid`, `source_pmcid`, `source_study_id`, `source_year`, `especie`,
  `variables_extra_json`.
- **Nucleares**: siempre presentes en el esquema (demografía, cirugía, estado
  clínico, anestesia, intra/postoperatorio).
- **`extra.*`**: conceptos clínicos canónicos (comorbilidades, fármacos, eventos y
  desenlaces) promovidos a columna por superar el **0,1%** de cobertura.

## Qué es la "cobertura"

Fracción de pacientes en los que la variable está **informada** (no nula/ausente).
Es baja en muchas columnas porque el dato depende de lo que cada estudio reporta;
las de desenlace/manejo provienen casi solo de los casos clínicos reales
(ver Limitaciones del `dataset/README.md`).

## Columnas nucleares (cobertura)

| Columna | Cobertura |
|---|---:|
| `demografia.sexo` | 98,48% |
| `demografia.grupo_etario` | 92,01% |
| `demografia.edad_anios` | 91,99% |
| `cirugia.especialidad` | 82,36% |
| `cirugia.procedimiento` | 82,05% |
| `estado_clinico.asa` | 74,98% |
| `anestesia.tecnica` | 56,50% |
| `demografia.peso_kg` | 55,97% |
| `intra_postop.estancia_dias` | 52,50% |
| `demografia.talla_cm` | 52,20% |
| `demografia.imc` | 51,02% |
| `cirugia.duracion_min` | 46,65% |
| `estado_clinico.comorbilidades` | 46,30% |
| (resto de nucleares < 1%, ver `cobertura_norm.json`) | |

## Columnas clínicas `extra.*` más frecuentes (top 25 de 202)

| Columna | Cobertura |
|---|---:|
| `extra.diabetes_mellitus` | 71,22% |
| `extra.hipertension` | 66,66% |
| `extra.tabaquismo` | 59,06% |
| `extra.cardiopatia_isquemica` | 51,38% |
| `extra.epoc` | 48,78% |
| `extra.insuf_renal_cronica` | 48,51% |
| `extra.cancer` | 43,10% |
| `extra.obesidad` | 41,12% |
| `extra.insuf_cardiaca` | 33,70% |
| `extra.hepatopatia` | 29,43% |
| `extra.ictus_previo` | 27,86% |
| `extra.dislipemia` | 25,77% |
| `extra.asma` | 22,59% |
| `extra.fibrilacion_auricular` | 21,77% |
| `extra.anemia` | 21,58% |
| `extra.demencia` | 17,62% |
| `extra.enf_vascular_periferica` | 17,47% |
| `extra.saos` | 17,15% |
| `extra.coagulopatia` | 16,81% |
| `extra.hipotiroidismo` | 15,46% |
| `extra.valvulopatia` | 13,02% |
| `extra.vih` | 11,92% |
| `extra.artritis_reumatoide` | 11,25% |
| `extra.epilepsia` | 10,37% |
| `extra.hipertension_pulmonar` | 9,65% |

Las 202 columnas `extra.*` completas, con su cobertura y tipo, están en
`dataset/cobertura_norm.json`.

## Cómo se construyó

Normalización de sinónimos + fusión de valores + corte de cobertura ≥ 0,1%:
ver [limpieza_normalizacion.md](limpieza_normalizacion.md). Empaquetado:
`scripts/empaquetar_norm.py`.
