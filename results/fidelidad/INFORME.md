# Fidelidad de la síntesis por estudio

Para **57.626** estudios con ≥30 pacientes sintéticos se comparan sus estadísticos empíricos contra los declarados en la ficha de origen.

| Métrica | mediana | p90 | nº estudios |
|---|---:|---:|---:|
| Edad: error de la media (en sd declarada) | 0.0535 | 0.1789 | 52.547 |
| Edad: cociente sd empírica / declarada | 0.965 | 1.0401 | 52.433 |
| IMC: error de la media (en sd declarada) | 0.0498 | 0.1656 | 29.914 |
| IMC: cociente sd empírica / declarada | 0.9812 | 1.0541 | 29.884 |
| ASA: distancia TV (declarada vs empírica) | 0.0342 | 0.0947 | 44.671 |
| Sexo: error absoluto P(F) | 0.0195 | 0.0755 | 56.801 |
| Comorbilidades: error absoluto de prevalencia | 0.015 | 0.0417 | 45.517 |

Correlación declarado-vs-empírico (pooled): edad **0.9975**, IMC **0.9814**, prevalencias **0.9881**.

![fidelidad](fig_fidelidad.png)

## Lectura

La cópula gaussiana solo acopla edad, IMC y ASA; sexo y comorbilidades binarias se muestrean de forma independiente (control Bernoulli). Los errores reflejan error de muestreo (∝ 1/√n del estudio) más el sesgo por recorte a rangos clínicos y redondeo; la media y la dispersión declaradas se recuperan con un error pequeño y la distribución de ASA tiene una TV baja, de modo que la expansión sintética reproduce lo que dice cada ficha, no solo el piloto.
