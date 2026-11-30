# Escaneo de PII — casos reales extraídos (dataset_nc)

Se escanean **11.300** pacientes reales (`real_extraido`) y 5.355.581 caracteres de texto en 18 columnas de texto. incluido el bolsón `variables_extra_json`. Los sintéticos no se escanean (se generan de agregados).

Los identificadores de artículo/autoría (PMID, PMCID, país) son metadatos de publicación, no PII del paciente, y se excluyen del escaneo.

| Detector | Coincidencias | Campos afectados |
|---|---:|---|
| email | 0 | — |
| url | 0 | — |
| telefono | 213 | `intra_postop.eventos_intraop` (17). `estado_clinico.comorbilidades_texto_libre` (12). `variables_extra_json.fc_intraop_lpm` (10). `variables_extra_json.pas_intraop_mmhg` (7) |
| fecha_completa | 55 | `cirugia.procedimiento` (13). `estado_clinico.comorbilidades_texto_libre` (3). `variables_extra_json.dolor_eva_basal_nrs` (3). `intra_postop.eventos_intraop` (3) |
| id_largo | 48 | `anestesia.farmacos.unidad` (19). `cirugia.procedimiento` (5). `variables_extra_json.epinefrina_concentracion` (3). `variables_extra_json.tipo_bloqueo` (2) |
| nombre_con_titulo | 0 | — |

Pacientes con edad ≥90 (cuasi-identificador): **48** (0.4% de los reales).

## Lectura

**Atención**: se detectan posibles identificadores directos; revisar los campos indicados antes de publicar. 
Las coincidencias de `fecha_completa` e `id_largo` son en su mayoría dosis, cifras de laboratorio, años o números de referencia bibliográfica, no identificadores de paciente; se listan ejemplos enmascarados en `metrics.json` para revisión manual. La extracción por LLM volcó el texto a un esquema estructurado, de modo que el único texto libre residual es clínico (p. ej. `estado_clinico.comorbilidades_texto_libre`).
