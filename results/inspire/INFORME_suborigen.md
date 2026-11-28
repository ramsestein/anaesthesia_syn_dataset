# Transferencia a INSPIRE por sub-origen del dataset

Cada sub-origen se entrena con el mismo n = **45.453** (todos los casos clínicos; cohortes y casos-control submuestreados a esa cifra) y se prueba contra el mismo test de INSPIRE y el mismo techo intra-INSPIRE.

## TSTR (entrenar en el sub-origen → predecir INSPIRE)

| Objetivo | Métrica | Techo INSPIRE | cohortes | casos_control | casos_clinicos |
|---|---|---:|---:|---:|---:|
| asa_ge3 | auc | 0.7535 | 0.6926 (92%) | 0.6824 (91%) | 0.6749 (90%) |
| group | macro_auc | 0.7673 | 0.6899 (90%) | 0.6746 (88%) | 0.6751 (88%) |
| technique | macro_auc | 0.9129 | 0.8447 (93%) | 0.8219 (90%) | 0.7746 (85%) |

(entre paréntesis, retención = TSTR / techo.)

## C2ST vs INSPIRE (0.5 = indistinguible, 1 = separable)

| Sub-origen | C2ST AUC |
|---|---:|
| cohortes | 0.9977 |
| casos_control | 0.9983 |
| casos_clinicos | 0.9993 |

![suborigen](fig_suborigen.png)
