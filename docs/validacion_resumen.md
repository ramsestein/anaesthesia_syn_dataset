# Resumen de validación del dataset sintético de anestesia

Respuesta a la revisión metodológica. Todas las cifras se miden con **partición por estudio** (sin fuga de casi-duplicados), **retención sobre el azar** ((AUC−0.5)/(techo−0.5)) y un **brazo baseline** entrenado solo con los casos clínicos reales; la **contribución sintética** es la diferencia de retención entre el dataset completo y ese baseline.

## 1. Transferencia a INSPIRE (real)

Retención sobre el azar y contribución sintética por objetivo y base. `B` = baseline (solo reales), `T` = dataset completo, `Δ` = contribución.

| Base | C2ST | asa_ge3 B | asa_ge3 T | asa_ge3 Δ | group B | group T | group Δ | technique B | technique T | technique Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| permisivo | 0.9985 | 71% | 76% | 5% | 55% | 74% | 19% | 66% | 85% | 19% |
| nc | 0.9982 | 49% | 77% | 28% | 43% | 78% | 36% | 48% | 85% | 38% |
| juntos | 0.9985 | 69% | 77% | 8% | 60% | 77% | 17% | 67% | 85% | 18% |

## 2. Transferencia a cohorte quirúrgica (MIMIC-IV + eICU)

Objetivo: grupo quirúrgico (macro-AUC). Retención sobre el azar.

| Base | Conjunto | Techo | Baseline | TSTR | Ret. azar B | Ret. azar T | Δ sint. |
|---|---|---:|---:|---:|---:|---:|---:|
| permisivo | combinada | 0.6936 | 0.6109 | 0.6253 | 57% | 65% | 7% |
| permisivo | mimic | 0.7164 | 0.6295 | 0.6387 | 60% | 64% | 4% |
| permisivo | eicu | 0.6266 | 0.559 | 0.5707 | 47% | 56% | 9% |
| nc | combinada | 0.6936 | 0.5756 | 0.6198 | 39% | 62% | 23% |
| nc | mimic | 0.7164 | 0.5891 | 0.629 | 41% | 60% | 18% |
| nc | eicu | 0.6266 | 0.5405 | 0.563 | 32% | 50% | 18% |
| juntos | combinada | 0.6936 | 0.6163 | 0.6236 | 60% | 64% | 4% |
| juntos | mimic | 0.7164 | 0.6346 | 0.6364 | 62% | 63% | 1% |
| juntos | eicu | 0.6266 | 0.5617 | 0.5686 | 49% | 54% | 5% |

## 3. Fidelidad de la síntesis por estudio

Sobre **57.626** estudios (≥30 sintéticos cada uno). mediana del error vs la ficha de origen:

| Métrica | mediana | correlación declarado–empírico |
|---|---:|---:|
| Edad: error de la media (en sd) | 0.0535 | 0.9975 |
| IMC: error de la media (en sd) | 0.0498 | 0.9814 |
| ASA: distancia TV | 0.0342 | — |
| Sexo: error absoluto P(F) | 0.0195 | — |
| Comorbilidades: error de prevalencia | 0.015 | 0.9881 |

## 4. Ablación de correlaciones inyectadas (edad/IMC–ASA)

Objetivo ASA≥3. Techo INSPIRE 0.7535. TSTR normal **0.6944** (ret. azar 77%) vs ablada **0.7023** (ret. azar 80%). Caída por ablación: **-0.0079** AUC.

Una caída ~0 o negativa indica que el resultado en ASA **no depende** del supuesto de correlación inyectado.

## 5. `extra.*` como prevalencias por grupo quirúrgico

| Base | nº variables | plausibilidad clínica (top-K) |
|---|---:|---:|
| permisivo | 202 | 8/9 |
| nc | 202 | 7/9 |
| juntos | 202 | 7/9 |

Las `extra.*` se validan **solo como prevalencias por grupo**, no como asociaciones.

## 6. Privacidad — escaneo de PII (casos reales)

| Base | n reales | email | url | teléfono | fecha | id largo | nombre+título | edad≥90 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| permisivo | 23.336 | 0 | 0 | 351 | 92 | 53 | 0 | 139 |
| nc | 11.300 | 0 | 0 | 213 | 55 | 48 | 0 | 48 |
| juntos | 34.636 | 0 | 0 | 564 | 147 | 101 | 0 | 187 |

Sin identificadores directos (email/URL/teléfono/nombre). Las coincidencias de fecha/id son cifras clínicas (dosis, labs, diluciones), revisadas con ejemplos enmascarados; los sintéticos no se escanean (se generan de agregados).
