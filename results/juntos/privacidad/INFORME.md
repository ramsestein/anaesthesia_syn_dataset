# Escaneo de PII — casos reales extraídos (dataset_juntos)

Se escanean **34.636** pacientes reales (`real_extraido`) y 16.225.489 caracteres de texto en 18 columnas de texto. incluido el bolsón `variables_extra_json`. Los sintéticos no se escanean (se generan de agregados).

Los identificadores de artículo/autoría (PMID, PMCID, país) son metadatos de publicación, no PII del paciente, y se excluyen del escaneo.

| Detector | Coincidencias | Campos afectados |
|---|---:|---|
| email | 0 | — |
| url | 0 | — |
| telefono | 564 | `estado_clinico.comorbilidades_texto_libre` (36). `intra_postop.eventos_intraop` (34). `variables_extra_json.volumen_corriente_ml` (22). `variables_extra_json.pas_intraop_mmhg` (15) |
| fecha_completa | 147 | `cirugia.procedimiento` (32). `estado_clinico.comorbilidades_texto_libre` (8). `variables_extra_json.apgar_1_5_10` (7). `intra_postop.eventos_intraop` (4) |
| id_largo | 101 | `anestesia.farmacos.unidad` (41). `variables_extra_json.tipo_bloqueo` (5). `cirugia.procedimiento` (5). `variables_extra_json.adrenalina_concentracion` (4) |
| nombre_con_titulo | 0 | — |

Pacientes con edad ≥90 (cuasi-identificador): **187** (0.5% de los reales).

## Lectura

**Atención**: se detectan posibles identificadores directos; revisar los campos indicados antes de publicar. 
Las coincidencias de `fecha_completa` e `id_largo` son en su mayoría dosis, cifras de laboratorio, años o números de referencia bibliográfica, no identificadores de paciente; se listan ejemplos enmascarados en `metrics.json` para revisión manual. La extracción por LLM volcó el texto a un esquema estructurado, de modo que el único texto libre residual es clínico (p. ej. `estado_clinico.comorbilidades_texto_libre`).
