# Prevalencias de `extra.*` por grupo quirúrgico

**202 variables** `extra.*` (comorbilidades, fármacos, procedimientos y desenlaces) caracterizadas por su **prevalencia en cada grupo quirúrgico** sobre los pacientes sintéticos. Perfil completo grupo × variable en `prevalencias_sinteticas_por_grupo.csv`.

![prevalencias](fig_prevalencias.png)

## Plausibilidad clínica

Comprobación: ciertas comorbilidades deben estar entre las **3 más altas** en el grupo esperado. Cumplidos **7/9**.

| Grupo esperado | Variable | Prevalencia | Rank (de grupos) | Cumple |
|---|---|---:|---:|:--:|
| cardiac | `extra.cardiopatia_isquemica` | 37.2% | 1/10 | ✓ |
| cardiac | `extra.insuf_cardiaca` | 20.5% | 1/10 | ✓ |
| cardiac | `extra.hipertension` | 56.2% | 2/10 | ✓ |
| vascular | `extra.tabaquismo` | 38.9% | 2/10 | ✓ |
| vascular | `extra.diabetes_mellitus` | 29.9% | 1/10 | ✓ |
| thoracic | `extra.epoc` | 15.4% | 1/10 | ✓ |
| thoracic | `extra.tabaquismo` | 40.8% | 1/10 | ✓ |
| uro_gyn | `extra.cancer` | 14.4% | 5/10 | ✗ |
| general_gi | `extra.obesidad` | 17.9% | 5/10 | ✗ |

## Alcance (importante)
- La **transferencia** (INSPIRE, cohorte quirúrgica) valida **asociaciones** y solo cubre 6 variables del espacio compartido (edad, sexo, IMC, ASA, grupo, técnica).
- Las **202 `extra.*`** se caracterizan y validan únicamente como **prevalencias por grupo**: su fidelidad a las cifras de origen (cada ficha de la literatura) se mide en el análisis de fidelidad (error absoluto de prevalencia ~0,015), y aquí se comprueba su plausibilidad clínica por grupo. **No se afirma** que reproduzcan las asociaciones entre `extra.*` ni su estructura de covarianza: la síntesis las muestrea de forma independiente dentro de cada ficha.
