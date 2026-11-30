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

AUC validación cruzada = **0.9985 ± 0.0002** (n=130.960/clase, balanceado). 0.5 = indistinguibles; 1.0 = perfectamente separables.

Importancia por permutación (caída de AUC al permutar cada feature):

| Feature | Importancia |
|---|---:|
| age | 0.1233 |
| technique | 0.0858 |
| bmi | 0.0396 |
| group | 0.0114 |
| sex | 0.0006 |
| asa | 0.0005 |

## 3. Transferencia (entrenar → evaluar en test REAL de INSPIRE)

Todos los modelos se evalúan en el **mismo test real** de INSPIRE. Tres arranques de entrenamiento: (a) **techo** = el propio INSPIRE (train real→test real); (b) **baseline** = solo los casos clínicos reales extraídos de la literatura; (c) **TSTR** = dataset completo (sintético+real). La **retención sobre el azar** = (AUC−0.5)/(techo−0.5) mide qué fracción de la señal *por encima del azar* retiene cada arranque; la **contribución sintética** = retención(TSTR) − retención(baseline) es lo que aportan los sintéticos sobre usar solo los casos reales. La partición del dataset nuevo es **por estudio** (sin fuga de casi-duplicados).

| Objetivo | Métrica | Techo | Baseline (reales) | TSTR (sint+real) | Ret. azar baseline | Ret. azar TSTR | Contribución sint. |
|---|---|---:|---:|---:|---:|---:|---:|
| asa_ge3 | auc | 0.7535 | 0.674 | 0.6945 | 69% | 77% | 8% |
| group | macro_auc | 0.7673 | 0.6592 | 0.7046 | 60% | 77% | 17% |
| technique | macro_auc | 0.9129 | 0.7761 | 0.852 | 67% | 85% | 18% |

![transferencia](fig_transferencia.png)

Secundario (sanity): `within Nuevo` = train/test del dataset nuevo con partición por estudio; `TRTS` = train INSPIRE → test nuevo.

| Objetivo | within Nuevo | TRTS (real→sint) | nº estudios | n reales (baseline) |
|---|---:|---:|---:|---:|
| asa_ge3 | 0.7527 | 0.6781 | 29.129 | 1.666 |
| group | 0.7463 | 0.6518 | 29.588 | 25.895 |
| technique | 0.8392 | 0.7551 | 24.804 | 19.397 |

### Prevalencias (objetivo binario ASA≥3)

- INSPIRE: 9.6%  ·  Nuevo: 39.3%

## 4. Lectura

**Veredicto.** Medido como retención de la señal *por encima del azar* y con partición por estudio, el dataset completo (sintético+real) retiene entre 77% y 85% del techo de INSPIRE, frente a 60%–69% entrenando solo con los casos clínicos reales. **La aportación atribuible a la síntesis** (contribución sintética) está entre +8 y +18 puntos de retención según el objetivo. Esa diferencia —no el 'retiene el 90%' a secas— es la cifra honesta: separa lo que ya estaba en los casos reales de lo que añade expandir por cópula.

- **Las distribuciones difieren (C2ST 0.9985, partición por estudio)** y no es un defecto: el dataset nuevo procede de la literatura global y de casos clínicos, no de un único centro coreano como INSPIRE. La separación la dominan la edad, la técnica/IMC y su completitud; ASA y sexo casi no separan. Lo que importa es que **las relaciones** transfieran.
- **Prevalencia muy distinta** (ASA≥3: 39% en el nuevo vs 10% en INSPIRE): el sintético es más grave (casos clínicos y cohortes sobre-representan pacientes complejos). El AUC mide **discriminación (ranking)**, independiente de la tasa base; para usar probabilidades absolutas haría falta recalibrar a la población diana.
- **Partición por estudio**: `within Nuevo` y el C2ST agrupan por estudio de origen, de modo que los casi-duplicados sintéticos de una misma ficha no caen a la vez en train y test (antes inflaban estas métricas).
- **Alcance** (ver análisis de prevalencias por grupo): la transferencia solo cubre el espacio estático compartido (edad, sexo, IMC, ASA, grupo, técnica). Las 202 variables `extra.*` se validan como **prevalencias por grupo quirúrgico**, no como asociaciones. Sin labs/constantes ni series temporales; INSPIRE es un solo centro, no una verdad global.
