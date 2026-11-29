# Validación por transferencia: INSPIRE vs dataset nuevo

Muestra: INSPIRE n=130.960 · Nuevo n=249.401 (sintéticos+reales). Features compartidas: edad, sexo, IMC, ASA, grupo quirúrgico, técnica anestésica.

## 1. Comparación distribucional

Continuas (KS = estadístico Kolmogorov-Smirnov, 0=idénticas; Wasserstein en unidades de la variable):

| Variable | INSPIRE media (sd) | Nuevo media (sd) | KS | Wasserstein |
|---|---|---|---:|---:|
| age | 55.74 (16.04) | 55.3 (21.65) | 0.1036 | 4.2317 |
| bmi | 23.89 (3.81) | 26.36 (6.24) | 0.239 | 2.6189 |
| asa | 1.76 (0.63) | 2.28 (0.9) | 0.3056 | 0.5225 |

Categóricas (TV = distancia de variación total, 0=idénticas, 1=disjuntas; JS en bits):

| Variable | TV | JS |
|---|---:|---:|
| sex | 0.0724 | 0.0038 |
| group | 0.2965 | 0.1499 |
| technique | 0.0648 | 0.0088 |

![continuas](fig_continuas.png)

![categoricas](fig_categoricas.png)

## 2. C2ST (¿distinguible real vs sintético?)

AUC validación cruzada = **0.9985 ± 0.0003** (n=130.960/clase, balanceado). 0.5 = indistinguibles; 1.0 = perfectamente separables.

Importancia por permutación (caída de AUC al permutar cada feature):

| Feature | Importancia |
|---|---:|
| age | 0.1166 |
| technique | 0.0981 |
| bmi | 0.0423 |
| group | 0.0106 |
| sex | 0.0007 |
| asa | 0.0005 |

## 3. Transferencia TSTR/TRTS

Para cada objetivo: entrenar en una cohorte, evaluar en la otra. `within INSPIRE` es el techo (entrenar y probar en real). `TSTR` = entrenar en sintético, probar en real (lo que mide si el dataset nuevo enseña estructura real). Brecha = techo − TSTR (menor = mejor transferencia).

| Objetivo | Métrica | within INSPIRE | TSTR (sint→real) | Brecha | Retención | within Nuevo | TRTS (real→sint) |
|---|---|---:|---:|---:|---:|---:|---:|
| asa_ge3 | auc | 0.7535 | 0.6968 | 0.0567 | 0.9248 | 0.7567 | 0.6792 |
| group | macro_auc | 0.7673 | 0.6917 | 0.0756 | 0.9015 | 0.7631 | 0.648 |
| technique | macro_auc | 0.9129 | 0.8541 | 0.0588 | 0.9356 | 0.874 | 0.753 |

![transferencia](fig_transferencia.png)

### Prevalencias (objetivo binario ASA≥3)

- INSPIRE: 9.6%  ·  Nuevo: 40.2%

## 4. Lectura

**Veredicto: hay traspaso de información claro.** En los tres objetivos, un modelo entrenado SOLO con el dataset sintético predice pacientes reales de INSPIRE reteniendo entre el 90% y el 94% del rendimiento del modelo entrenado en el propio INSPIRE (ASA≥3 0.6968 vs techo 0.7535; grupo 0.6917 vs 0.7673; técnica 0.8541 vs 0.9129). Todos muy por encima del azar (0.5).

- **Las distribuciones SÍ difieren (C2ST 0.9985)** y no es un defecto: el dataset nuevo procede de la literatura global y de casos clínicos, no de un único centro coreano como INSPIRE. La separación la dominan la edad (el sintético abarca neonatos a ancianos, sd 21.5 vs 16.0), la técnica/IMC y su completitud; ASA y sexo casi no separan. Validez ≠ ser un clon distribucional: lo que importa es que **las relaciones** transfieran, y transfieren.
- **Prevalencia muy distinta** (ASA≥3: 40% en el nuevo vs 10% en INSPIRE): el dataset sintético es más grave (casos clínicos y cohortes sobre-representan pacientes complejos). El AUC mide **discriminación (ranking)**, que es independiente de la tasa base; por eso transfiere pese a la diferencia de prevalencia. Para usar probabilidades absolutas haría falta recalibrar a la población diana.
- **TRTS (real→sint) < TSTR (sint→real)** en grupo y técnica (0.753 vs 0.8541): un modelo entrenado en INSPIRE (población estrecha de un centro) generaliza algo peor al sintético heterogéneo que al revés; ambos siguen por encima del azar.
- **Limitaciones**: solo cubre el espacio estático compartido (sin labs/constantes ni series temporales, que el sintético no tiene); la urgencia se excluyó (0.2% en el sintético); el mapeo de 9.047 especialidades a 9 grupos es aproximado; INSPIRE es un solo centro, no una verdad global.
