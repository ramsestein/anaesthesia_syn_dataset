# Validación por transferencia: INSPIRE vs dataset nuevo

Muestra: INSPIRE n=130.960 · Nuevo n=249.106 (sintéticos+reales). Features compartidas: edad, sexo, IMC, ASA, grupo quirúrgico, técnica anestésica.

## 1. Comparación distribucional

Continuas (KS = estadístico Kolmogorov-Smirnov, 0=idénticas; Wasserstein en unidades de la variable):

| Variable | INSPIRE media (sd) | Nuevo media (sd) | KS | Wasserstein |
|---|---|---|---:|---:|
| age | 55.74 (16.04) | 55.29 (21.51) | 0.0988 | 4.0856 |
| bmi | 23.89 (3.81) | 26.4 (6.26) | 0.2426 | 2.6574 |
| asa | 1.76 (0.63) | 2.28 (0.9) | 0.3055 | 0.5238 |

Categóricas (TV = distancia de variación total, 0=idénticas, 1=disjuntas; JS en bits):

| Variable | TV | JS |
|---|---:|---:|
| sex | 0.0688 | 0.0034 |
| group | 0.3035 | 0.1415 |
| technique | 0.0587 | 0.0084 |

![continuas](fig_continuas.png)

![categoricas](fig_categoricas.png)

## 2. C2ST (¿distinguible real vs sintético?)

AUC validación cruzada = **0.9981 ± 0.0002** (n=130.960/clase, balanceado). 0.5 = indistinguibles; 1.0 = perfectamente separables.

Importancia por permutación (caída de AUC al permutar cada feature):

| Feature | Importancia |
|---|---:|
| age | 0.1269 |
| technique | 0.1069 |
| bmi | 0.0403 |
| group | 0.0116 |
| sex | 0.0012 |
| asa | 0.0008 |

## 3. Transferencia TSTR/TRTS

Para cada objetivo: entrenar en una cohorte, evaluar en la otra. `within INSPIRE` es el techo (entrenar y probar en real). `TSTR` = entrenar en sintético, probar en real (lo que mide si el dataset nuevo enseña estructura real). Brecha = techo − TSTR (menor = mejor transferencia).

| Objetivo | Métrica | within INSPIRE | TSTR (sint→real) | Brecha | Retención | within Nuevo | TRTS (real→sint) |
|---|---|---:|---:|---:|---:|---:|---:|
| asa_ge3 | auc | 0.7535 | 0.6957 | 0.0578 | 0.9233 | 0.7591 | 0.6749 |
| group | macro_auc | 0.7673 | 0.7044 | 0.0629 | 0.918 | 0.7623 | 0.6455 |
| technique | macro_auc | 0.9129 | 0.8475 | 0.0654 | 0.9284 | 0.8661 | 0.7496 |

![transferencia](fig_transferencia.png)

### Prevalencias (objetivo binario ASA≥3)

- INSPIRE: 9.6%  ·  Nuevo: 40.1%

## 4. Lectura

**Veredicto: hay traspaso de información claro.** En los tres objetivos, un modelo entrenado SOLO con el dataset sintético predice pacientes reales de INSPIRE reteniendo entre el 92% y el 93% del rendimiento del modelo entrenado en el propio INSPIRE (ASA≥3 0.6957 vs techo 0.7535; grupo 0.7044 vs 0.7673; técnica 0.8475 vs 0.9129). Todos muy por encima del azar (0.5).

- **Las distribuciones SÍ difieren (C2ST 0.9981)** y no es un defecto: el dataset nuevo procede de la literatura global y de casos clínicos, no de un único centro coreano como INSPIRE. La separación la dominan la edad (el sintético abarca neonatos a ancianos, sd 21.5 vs 16.0), la técnica/IMC y su completitud; ASA y sexo casi no separan. Validez ≠ ser un clon distribucional: lo que importa es que **las relaciones** transfieran, y transfieren.
- **Prevalencia muy distinta** (ASA≥3: 40% en el nuevo vs 10% en INSPIRE): el dataset sintético es más grave (casos clínicos y cohortes sobre-representan pacientes complejos). El AUC mide **discriminación (ranking)**, que es independiente de la tasa base; por eso transfiere pese a la diferencia de prevalencia. Para usar probabilidades absolutas haría falta recalibrar a la población diana.
- **TRTS (real→sint) < TSTR (sint→real)** en grupo y técnica (0.7496 vs 0.8475): un modelo entrenado en INSPIRE (población estrecha de un centro) generaliza algo peor al sintético heterogéneo que al revés; ambos siguen por encima del azar.
- **Limitaciones**: solo cubre el espacio estático compartido (sin labs/constantes ni series temporales, que el sintético no tiene); la urgencia se excluyó (0.2% en el sintético); el mapeo de 9.047 especialidades a 9 grupos es aproximado; INSPIRE es un solo centro, no una verdad global.
