# Validación por transferencia: cohorte quirúrgica combinada (MIMIC-IV + eICU)

Cohorte real: **211.665** pacientes quirúrgicos (MIMIC 177.422, eICU 34.243). Sintético muestreado: 164.900.

Las bases son de UCI y **no traen ASA ni técnica anestésica**, así que el espacio compartido es edad, sexo e IMC, y el objetivo transferible es el **grupo quirúrgico** (9 clases). Se selecciona solo a los pacientes quirúrgicos de cada base (MIMIC por `services`, eICU por `admissionDx` operatorio) y se agrupan.

## TSTR — grupo quirúrgico (macro-AUC)

| Conjunto | n test | Techo intra-real | TSTR (sintético→real) | Retención |
|---|---:|---:|---:|---:|
| combinada | 63.500 | 0.6936 | 0.6241 | 90% |
| mimic | 53.249 | 0.7164 | 0.6385 | 89% |
| eicu | 10.251 | 0.6266 | 0.5645 | 90% |

**C2ST** (edad, IMC, sexo, grupo): AUC = 0.7681 (0,5 = indistinguible, 1 = separable).

## Prevalencia de grupos (real vs sintético)

| Grupo | Real | Sintético |
|---|---:|---:|
| cardiac | 10.9% | 14.0% |
| thoracic | 4.0% | 5.2% |
| vascular | 7.9% | 1.6% |
| neuro | 8.6% | 11.3% |
| ortho | 13.3% | 22.0% |
| general_gi | 29.9% | 26.0% |
| uro_gyn | 19.2% | 13.9% |
| ent_head_neck | 0.9% | 3.3% |
| plastic_other | 5.2% | 2.8% |

Edad media real 55.84 vs sint 56.33; IMC 29.14 vs 26.33; %F real 55 vs sint 49.

![transferencia](fig_transferencia.png)
