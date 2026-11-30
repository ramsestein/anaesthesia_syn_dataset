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

AUC validación cruzada = **0.9985 ± 0.0004** (n=130.960/clase, balanceado). 0.5 = indistinguibles; 1.0 = perfectamente separables.

Importancia por permutación (caída de AUC al permutar cada feature):

| Feature | Importancia |
|---|---:|
| age | 0.1269 |
| technique | 0.1035 |
| bmi | 0.04 |
| group | 0.0116 |
| sex | 0.0008 |
| asa | 0.0007 |

## 3. Transferencia (entrenar → evaluar en test REAL de INSPIRE)

Todos los modelos se evalúan en el **mismo test real** de INSPIRE. Tres arranques de entrenamiento: (a) **techo** = el propio INSPIRE (train real→test real); (b) **baseline** = solo los casos clínicos reales extraídos de la literatura; (c) **TSTR** = dataset completo (sintético+real). La **retención sobre el azar** = (AUC−0.5)/(techo−0.5) mide qué fracción de la señal *por encima del azar* retiene cada arranque; la **contribución sintética** = retención(TSTR) − retención(baseline) es lo que aportan los sintéticos sobre usar solo los casos reales. La partición del dataset nuevo es **por estudio** (sin fuga de casi-duplicados).

| Objetivo | Métrica | Techo | Baseline (reales) | TSTR (sint+real) | Ret. azar baseline | Ret. azar TSTR | Contribución sint. |
|---|---|---:|---:|---:|---:|---:|---:|
| asa_ge3 | auc | 0.7535 | 0.6799 | 0.6937 | 71% | 76% | 5% |
| group | macro_auc | 0.7673 | 0.6471 | 0.6972 | 55% | 74% | 19% |
| technique | macro_auc | 0.9129 | 0.7721 | 0.8501 | 66% | 85% | 19% |

![transferencia](fig_transferencia.png)

Secundario (sanity): `within Nuevo` = train/test del dataset nuevo con partición por estudio; `TRTS` = train INSPIRE → test nuevo.

| Objetivo | within Nuevo | TRTS (real→sint) | nº estudios | n reales (baseline) |
|---|---:|---:|---:|---:|
| asa_ge3 | 0.7507 | 0.6794 | 22.274 | 1.095 |
| group | 0.7436 | 0.6539 | 22.763 | 17.275 |
| technique | 0.8582 | 0.7578 | 18.835 | 12.594 |

### Prevalencias (objetivo binario ASA≥3)

- INSPIRE: 9.6%  ·  Nuevo: 40.2%

## 4. Lectura

**Veredicto.** Medido como retención de la señal *por encima del azar* y con partición por estudio, el dataset completo (sintético+real) retiene entre 74% y 85% del techo de INSPIRE, frente a 55%–71% entrenando solo con los casos clínicos reales. **La aportación atribuible a la síntesis** (contribución sintética) está entre +5 y +19 puntos de retención según el objetivo. Esa diferencia —no el 'retiene el 90%' a secas— es la cifra honesta: separa lo que ya estaba en los casos reales de lo que añade expandir por cópula.

- **Las distribuciones difieren (C2ST 0.9985, partición por estudio)** y no es un defecto: el dataset nuevo procede de la literatura global y de casos clínicos, no de un único centro coreano como INSPIRE. La separación la dominan la edad, la técnica/IMC y su completitud; ASA y sexo casi no separan. Lo que importa es que **las relaciones** transfieran.
- **Prevalencia muy distinta** (ASA≥3: 40% en el nuevo vs 10% en INSPIRE): el sintético es más grave (casos clínicos y cohortes sobre-representan pacientes complejos). El AUC mide **discriminación (ranking)**, independiente de la tasa base; para usar probabilidades absolutas haría falta recalibrar a la población diana.
- **Partición por estudio**: `within Nuevo` y el C2ST agrupan por estudio de origen, de modo que los casi-duplicados sintéticos de una misma ficha no caen a la vez en train y test (antes inflaban estas métricas).
- **Alcance** (ver análisis de prevalencias por grupo): la transferencia solo cubre el espacio estático compartido (edad, sexo, IMC, ASA, grupo, técnica). Las 202 variables `extra.*` se validan como **prevalencias por grupo quirúrgico**, no como asociaciones. Sin labs/constantes ni series temporales; INSPIRE es un solo centro, no una verdad global.
