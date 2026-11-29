# Validación por transferencia: cohorte quirúrgica combinada (MIMIC-IV + eICU)

Cohorte real: **211.665** pacientes quirúrgicos (MIMIC 177.422, eICU 34.243). Sintético muestreado: 165.842.

Las bases son de UCI y **no traen ASA ni técnica anestésica**, así que el espacio compartido es edad, sexo e IMC, y el objetivo transferible es el **grupo quirúrgico** (9 clases). Se selecciona solo a los pacientes quirúrgicos de cada base (MIMIC por `services`, eICU por `admissionDx` operatorio) y se agrupan.

## TSTR — grupo quirúrgico (macro-AUC)

| Conjunto | n test | Techo intra-real | TSTR (sintético→real) | Retención |
|---|---:|---:|---:|---:|
| combinada | 63.500 | 0.6936 | 0.6198 | 89% |
| mimic | 53.249 | 0.7164 | 0.629 | 88% |
| eicu | 10.251 | 0.6266 | 0.563 | 90% |

**C2ST** (edad, IMC, sexo, grupo): AUC = 0.7859 (0,5 = indistinguible, 1 = separable).

## Prevalencia de grupos (real vs sintético)

| Grupo | Real | Sintético |
|---|---:|---:|
| cardiac | 10.9% | 13.3% |
| thoracic | 4.0% | 4.2% |
| vascular | 7.9% | 1.2% |
| neuro | 8.6% | 11.4% |
| ortho | 13.3% | 19.5% |
| general_gi | 29.9% | 27.8% |
| uro_gyn | 19.2% | 14.6% |
| ent_head_neck | 0.9% | 3.8% |
| plastic_other | 5.2% | 4.3% |

Edad media real 55.84 vs sint 55.74; IMC 29.14 vs 25.71; %F real 55 vs sint 49.

![transferencia](fig_transferencia.png)
