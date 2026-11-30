# Escaneo de PII — casos reales extraídos (dataset_permisivo)

Se escanean **23.336** pacientes reales (`real_extraido`) y 10.869.908 caracteres de texto en 18 columnas de texto. incluido el bolsón `variables_extra_json`. Los sintéticos no se escanean (se generan de agregados).

Los identificadores de artículo/autoría (PMID, PMCID, país) son metadatos de publicación, no PII del paciente, y se excluyen del escaneo.

| Detector | Coincidencias | Campos afectados |
|---|---:|---|
| email | 0 | — |
| url | 0 | — |
| telefono | 351 | `estado_clinico.comorbilidades_texto_libre` (24). `variables_extra_json.volumen_corriente_ml` (19). `intra_postop.eventos_intraop` (17). `cirugia.procedimiento` (12) |
| fecha_completa | 92 | `cirugia.procedimiento` (19). `variables_extra_json.apgar_1_5_10` (7). `estado_clinico.comorbilidades_texto_libre` (5). `variables_extra_json.apgar_recien_nacido` (3) |
| id_largo | 53 | `anestesia.farmacos.unidad` (22). `variables_extra_json.tipo_bloqueo` (3). `variables_extra_json.urokinasa_u` (3). `variables_extra_json.adrenalina_concentracion` (2) |
| nombre_con_titulo | 0 | — |

Pacientes con edad ≥90 (cuasi-identificador): **139** (0.6% de los reales).

## Lectura

**Atención**: se detectan posibles identificadores directos; revisar los campos indicados antes de publicar. 
Las coincidencias de `fecha_completa` e `id_largo` son en su mayoría dosis, cifras de laboratorio, años o números de referencia bibliográfica, no identificadores de paciente; se listan ejemplos enmascarados en `metrics.json` para revisión manual. La extracción por LLM volcó el texto a un esquema estructurado, de modo que el único texto libre residual es clínico (p. ej. `estado_clinico.comorbilidades_texto_libre`).
