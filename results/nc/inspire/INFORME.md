# Validación por transferencia: INSPIRE vs dataset nuevo

Muestra: INSPIRE n=130.960 · Nuevo n=249.412 (sintéticos+reales). Features compartidas: edad, sexo, IMC, ASA, grupo quirúrgico, técnica anestésica.

## 1. Comparación distribucional

Continuas (KS = estadístico Kolmogorov-Smirnov, 0=idénticas; Wasserstein en unidades de la variable):

| Variable | INSPIRE media (sd) | Nuevo media (sd) | KS | Wasserstein |
|---|---|---|---:|---:|
| age | 55.74 (16.04) | 55.06 (21.56) | 0.0978 | 4.118 |
| bmi | 23.89 (3.81) | 25.8 (5.79) | 0.1995 | 2.077 |
| asa | 1.76 (0.63) | 2.22 (0.9) | 0.2745 | 0.4596 |

Categóricas (TV = distancia de variación total, 0=idénticas, 1=disjuntas; JS en bits):

| Variable | TV | JS |
|---|---:|---:|
| sex | 0.072 | 0.0038 |
| group | 0.2713 | 0.1202 |
| technique | 0.0315 | 0.0078 |

![continuas](fig_continuas.png)

![categoricas](fig_categoricas.png)

## 2. C2ST (¿distinguible real vs sintético?)

AUC validación cruzada = **0.9978 ± 0.0002** (n=130.960/clase, balanceado). 0.5 = indistinguibles; 1.0 = perfectamente separables.

Importancia por permutación (caída de AUC al permutar cada feature):

| Feature | Importancia |
|---|---:|
| age | 0.1368 |
| technique | 0.082 |
| bmi | 0.0451 |
| group | 0.0127 |
| sex | 0.0015 |
| asa | 0.0005 |

## 3. Transferencia TSTR/TRTS

Para cada objetivo: entrenar en una cohorte, evaluar en la otra. `within INSPIRE` es el techo (entrenar y probar en real). `TSTR` = entrenar en sintético, probar en real (lo que mide si el dataset nuevo enseña estructura real). Brecha = techo − TSTR (menor = mejor transferencia).

| Objetivo | Métrica | within INSPIRE | TSTR (sint→real) | Brecha | Retención | within Nuevo | TRTS (real→sint) |
|---|---|---:|---:|---:|---:|---:|---:|
| asa_ge3 | auc | 0.7535 | 0.6933 | 0.0602 | 0.9201 | 0.7733 | 0.6813 |
| group | macro_auc | 0.7673 | 0.7107 | 0.0566 | 0.9262 | 0.7819 | 0.6413 |
| technique | macro_auc | 0.9129 | 0.8542 | 0.0587 | 0.9357 | 0.8711 | 0.7401 |

![transferencia](fig_transferencia.png)

### Prevalencias (objetivo binario ASA≥3)

- INSPIRE: 9.6%  ·  Nuevo: 37.0%

## 4. Lectura

**Veredicto: hay traspaso de información claro.** En los tres objetivos, un modelo entrenado SOLO con el dataset sintético predice pacientes reales de INSPIRE reteniendo entre el 92% y el 94% del rendimiento del modelo entrenado en el propio INSPIRE (ASA≥3 0.6933 vs techo 0.7535; grupo 0.7107 vs 0.7673; técnica 0.8542 vs 0.9129). Todos muy por encima del azar (0.5).

- **Las distribuciones SÍ difieren (C2ST 0.9978)** y no es un defecto: el dataset nuevo procede de la literatura global y de casos clínicos, no de un único centro coreano como INSPIRE. La separación la dominan la edad (el sintético abarca neonatos a ancianos, sd 21.5 vs 16.0), la técnica/IMC y su completitud; ASA y sexo casi no separan. Validez ≠ ser un clon distribucional: lo que importa es que **las relaciones** transfieran, y transfieren.
- **Prevalencia muy distinta** (ASA≥3: 37% en el nuevo vs 10% en INSPIRE): el dataset sintético es más grave (casos clínicos y cohortes sobre-representan pacientes complejos). El AUC mide **discriminación (ranking)**, que es independiente de la tasa base; por eso transfiere pese a la diferencia de prevalencia. Para usar probabilidades absolutas haría falta recalibrar a la población diana.
- **TRTS (real→sint) < TSTR (sint→real)** en grupo y técnica (0.7401 vs 0.8542): un modelo entrenado en INSPIRE (población estrecha de un centro) generaliza algo peor al sintético heterogéneo que al revés; ambos siguen por encima del azar.
- **Limitaciones**: solo cubre el espacio estático compartido (sin labs/constantes ni series temporales, que el sintético no tiene); la urgencia se excluyó (0.2% en el sintético); el mapeo de 9.047 especialidades a 9 grupos es aproximado; INSPIRE es un solo centro, no una verdad global.
