# Validación por transferencia: cohorte quirúrgica combinada (MIMIC-IV + eICU)

Cohorte real: **211.665** pacientes quirúrgicos (MIMIC 177.422, eICU 34.243). Sintético muestreado: 164.328.

Las bases son de UCI y **no traen ASA ni técnica anestésica**, así que el espacio compartido es edad, sexo e IMC, y el objetivo transferible es el **grupo quirúrgico** (9 clases). Se selecciona solo a los pacientes quirúrgicos de cada base (MIMIC por `services`, eICU por `admissionDx` operatorio) y se agrupan.

## TSTR — grupo quirúrgico (macro-AUC)

Baseline (solo casos clínicos reales): n=25.895. Retención sobre el azar = (AUC−0.5)/(techo−0.5); contribución sintética = retención(TSTR) − retención(baseline). Partición del C2ST por estudio.

| Conjunto | n test | Techo | Baseline (reales) | TSTR (sint+real) | Ret. azar base | Ret. azar TSTR | Contrib. sint. |
|---|---:|---:|---:|---:|---:|---:|---:|
| combinada | 63.500 | 0.6936 | 0.6163 | 0.6236 | 60% | 64% | 4% |
| mimic | 53.249 | 0.7164 | 0.6346 | 0.6364 | 62% | 63% | 1% |
| eicu | 10.251 | 0.6266 | 0.5617 | 0.5686 | 49% | 54% | 5% |

**C2ST** (edad, IMC, sexo, grupo; partición por estudio): AUC = 0.7677 (0,5 = indistinguible, 1 = separable).

## Prevalencia de grupos (real vs sintético)

| Grupo | Real | Sintético |
|---|---:|---:|
| cardiac | 10.9% | 14.4% |
| thoracic | 4.0% | 4.4% |
| vascular | 7.9% | 1.7% |
| neuro | 8.6% | 10.7% |
| ortho | 13.3% | 20.4% |
| general_gi | 29.9% | 27.7% |
| uro_gyn | 19.2% | 14.9% |
| ent_head_neck | 0.9% | 3.1% |
| plastic_other | 5.2% | 2.8% |

Edad media real 55.84 vs sint 56.22; IMC 29.14 vs 26.19; %F real 55 vs sint 49.

![transferencia](fig_transferencia.png)
