# Validación por transferencia: INSPIRE vs dataset nuevo

Muestra: INSPIRE n=130.960 · Nuevo n=249.388 (sintéticos+reales). Features compartidas: edad, sexo, IMC, ASA, grupo quirúrgico, técnica anestésica.

## 1. Comparación distribucional

Continuas (KS = estadístico Kolmogorov-Smirnov, 0=idénticas; Wasserstein en unidades de la variable):

| Variable | INSPIRE media (sd) | Nuevo media (sd) | KS | Wasserstein |
|---|---|---|---:|---:|
| age | 55.74 (16.04) | 55.16 (21.66) | 0.102 | 4.2242 |
| bmi | 23.89 (3.81) | 26.21 (6.13) | 0.2294 | 2.4799 |
| asa | 1.76 (0.63) | 2.27 (0.9) | 0.2969 | 0.5057 |

Categóricas (TV = distancia de variación total, 0=idénticas, 1=disjuntas; JS en bits):

| Variable | TV | JS |
|---|---:|---:|
| sex | 0.0717 | 0.0037 |
| group | 0.2902 | 0.1414 |
| technique | 0.0555 | 0.0082 |

![continuas](fig_continuas.png)

![categoricas](fig_categoricas.png)

## 2. C2ST (¿distinguible real vs sintético?)

AUC validación cruzada = **0.9984 ± 0.0003** (n=130.960/clase, balanceado). 0.5 = indistinguibles; 1.0 = perfectamente separables.

Importancia por permutación (caída de AUC al permutar cada feature):

| Feature | Importancia |
|---|---:|
| age | 0.116 |
| technique | 0.089 |
| bmi | 0.045 |
| group | 0.0108 |
| sex | 0.0006 |
| asa | 0.0004 |

## 3. Transferencia TSTR/TRTS

Para cada objetivo: entrenar en una cohorte, evaluar en la otra. `within INSPIRE` es el techo (entrenar y probar en real). `TSTR` = entrenar en sintético, probar en real (lo que mide si el dataset nuevo enseña estructura real). Brecha = techo − TSTR (menor = mejor transferencia).

| Objetivo | Métrica | within INSPIRE | TSTR (sint→real) | Brecha | Retención | within Nuevo | TRTS (real→sint) |
|---|---|---:|---:|---:|---:|---:|---:|
| asa_ge3 | auc | 0.7535 | 0.6964 | 0.0571 | 0.9242 | 0.7568 | 0.6763 |
| group | macro_auc | 0.7673 | 0.707 | 0.0603 | 0.9214 | 0.7639 | 0.6465 |
| technique | macro_auc | 0.9129 | 0.8528 | 0.0601 | 0.9342 | 0.8666 | 0.7484 |

![transferencia](fig_transferencia.png)

### Prevalencias (objetivo binario ASA≥3)

- INSPIRE: 9.6%  ·  Nuevo: 39.3%

## 4. Lectura

**Veredicto: hay traspaso de información claro.** En los tres objetivos, un modelo entrenado SOLO con el dataset sintético predice pacientes reales de INSPIRE reteniendo entre el 92% y el 93% del rendimiento del modelo entrenado en el propio INSPIRE (ASA≥3 0.6964 vs techo 0.7535; grupo 0.707 vs 0.7673; técnica 0.8528 vs 0.9129). Todos muy por encima del azar (0.5).

- **Las distribuciones SÍ difieren (C2ST 0.9984)** y no es un defecto: el dataset nuevo procede de la literatura global y de casos clínicos, no de un único centro coreano como INSPIRE. La separación la dominan la edad (el sintético abarca neonatos a ancianos, sd 21.5 vs 16.0), la técnica/IMC y su completitud; ASA y sexo casi no separan. Validez ≠ ser un clon distribucional: lo que importa es que **las relaciones** transfieran, y transfieren.
- **Prevalencia muy distinta** (ASA≥3: 39% en el nuevo vs 10% en INSPIRE): el dataset sintético es más grave (casos clínicos y cohortes sobre-representan pacientes complejos). El AUC mide **discriminación (ranking)**, que es independiente de la tasa base; por eso transfiere pese a la diferencia de prevalencia. Para usar probabilidades absolutas haría falta recalibrar a la población diana.
- **TRTS (real→sint) < TSTR (sint→real)** en grupo y técnica (0.7484 vs 0.8528): un modelo entrenado en INSPIRE (población estrecha de un centro) generaliza algo peor al sintético heterogéneo que al revés; ambos siguen por encima del azar.
- **Limitaciones**: solo cubre el espacio estático compartido (sin labs/constantes ni series temporales, que el sintético no tiene); la urgencia se excluyó (0.2% en el sintético); el mapeo de 9.047 especialidades a 9 grupos es aproximado; INSPIRE es un solo centro, no una verdad global.
