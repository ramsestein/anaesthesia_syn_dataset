# Prevalencias de `extra.*` por grupo quirúrgico

**202 variables** `extra.*` (comorbilidades, fármacos, procedimientos y desenlaces) caracterizadas por su **prevalencia en cada grupo quirúrgico** sobre los pacientes sintéticos. Perfil completo grupo × variable en `prevalencias_sinteticas_por_grupo.csv`.

![prevalencias](fig_prevalencias.png)

## Plausibilidad clínica

Comprobación: ciertas comorbilidades deben estar entre las **3 más altas** en el grupo esperado. Cumplidos **7/9**.

| Grupo esperado | Variable | Prevalencia | Rank (de grupos) | Cumple |
|---|---|---:|---:|:--:|
| cardiac | `extra.cardiopatia_isquemica` | 38.1% | 1/10 | ✓ |
| cardiac | `extra.insuf_cardiaca` | 21.1% | 1/10 | ✓ |
| cardiac | `extra.hipertension` | 54.7% | 2/10 | ✓ |
| vascular | `extra.tabaquismo` | 35.5% | 2/10 | ✓ |
| vascular | `extra.diabetes_mellitus` | 33.4% | 1/10 | ✓ |
| thoracic | `extra.epoc` | 14.8% | 3/10 | ✓ |
| thoracic | `extra.tabaquismo` | 36.9% | 1/10 | ✓ |
| uro_gyn | `extra.cancer` | 13.1% | 5/10 | ✗ |
| general_gi | `extra.obesidad` | 16.1% | 6/10 | ✗ |

## Alcance (importante)
- La **transferencia** (INSPIRE, cohorte quirúrgica) valida **asociaciones** y solo cubre 6 variables del espacio compartido (edad, sexo, IMC, ASA, grupo, técnica).
- Las **202 `extra.*`** se caracterizan y validan únicamente como **prevalencias por grupo**: su fidelidad a las cifras de origen (cada ficha de la literatura) se mide en el análisis de fidelidad (error absoluto de prevalencia ~0,015), y aquí se comprueba su plausibilidad clínica por grupo. **No se afirma** que reproduzcan las asociaciones entre `extra.*` ni su estructura de covarianza: la síntesis las muestrea de forma independiente dentro de cada ficha.
