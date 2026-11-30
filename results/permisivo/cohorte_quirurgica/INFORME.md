# Validación por transferencia: cohorte quirúrgica combinada (MIMIC-IV + eICU)

Cohorte real: **211.665** pacientes quirúrgicos (MIMIC 177.422, eICU 34.243). Sintético muestreado: 164.012.

Las bases son de UCI y **no traen ASA ni técnica anestésica**, así que el espacio compartido es edad, sexo e IMC, y el objetivo transferible es el **grupo quirúrgico** (9 clases). Se selecciona solo a los pacientes quirúrgicos de cada base (MIMIC por `services`, eICU por `admissionDx` operatorio) y se agrupan.

## TSTR — grupo quirúrgico (macro-AUC)

Baseline (solo casos clínicos reales): n=17.275. Retención sobre el azar = (AUC−0.5)/(techo−0.5); contribución sintética = retención(TSTR) − retención(baseline). Partición del C2ST por estudio.

| Conjunto | n test | Techo | Baseline (reales) | TSTR (sint+real) | Ret. azar base | Ret. azar TSTR | Contrib. sint. |
|---|---:|---:|---:|---:|---:|---:|---:|
| combinada | 63.500 | 0.6936 | 0.6109 | 0.6253 | 57% | 65% | 7% |
| mimic | 53.249 | 0.7164 | 0.6295 | 0.6387 | 60% | 64% | 4% |
| eicu | 10.251 | 0.6266 | 0.559 | 0.5707 | 47% | 56% | 9% |

**C2ST** (edad, IMC, sexo, grupo; partición por estudio): AUC = 0.7631 (0,5 = indistinguible, 1 = separable).

## Prevalencia de grupos (real vs sintético)

| Grupo | Real | Sintético |
|---|---:|---:|
| cardiac | 10.9% | 14.5% |
| thoracic | 4.0% | 4.3% |
| vascular | 7.9% | 1.9% |
| neuro | 8.6% | 10.3% |
| ortho | 13.3% | 21.0% |
| general_gi | 29.9% | 27.8% |
| uro_gyn | 19.2% | 15.0% |
| ent_head_neck | 0.9% | 2.9% |
| plastic_other | 5.2% | 2.3% |

Edad media real 55.84 vs sint 56.49; IMC 29.14 vs 26.34; %F real 55 vs sint 49.

![transferencia](fig_transferencia.png)
