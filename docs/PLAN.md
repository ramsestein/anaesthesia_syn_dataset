# Base de datos de pacientes sintéticos de anestesia — Plan

## Objetivo
Construir una base de datos de pacientes de anestesia a partir de literatura de
PubMed/PMC ya descargada, combinando dos vías:

- **Vía A — Casos clínicos → pacientes estructurados (extracción).**
  Cada caso clínico describe 1+ pacientes reales (desidentificados, ya publicados).
  Se extraen a un esquema fijo. Sirven como "plantillas realistas" y anclas de coherencia.
- **Vía B — Cohortes y caso-control → poblaciones sintéticas (generación).**
  De cada estudio se extraen sus estadísticos agregados (Table 1: edad, sexo, ASA,
  comorbilidades, desenlaces) y se **muestrean** pacientes sintéticos que reproducen
  esos estadísticos y son internamente coherentes. Aquí está el volumen (objetivo 1M+).

Ambas vías escriben en el **mismo esquema** (`esquema/paciente.schema.json`).

## Decisiones acordadas (2026-11-25)
- Empezar por un **piloto end-to-end** antes de escalar.
- Motor de extracción de texto libre: **LLM por API** (Claude). (En el piloto se
  demuestra la calidad; la escala requiere `ANTHROPIC_API_KEY`.)
- Volumen final objetivo: **1.000.000+ pacientes** (mayoría de la Vía B).

## Inventario del corpus (origen)
| Carpeta        | Registros | Con resumen | Texto completo XML (OA) |
|----------------|-----------|-------------|-------------------------|
| casos_clinicos | 173.614   | 81%         | 41.241                  |
| casos_control  | 12.172    | 99%         | 2.483                   |
| cohortes       | 287.867   | 98%         | 71.460                  |

Texto completo = JATS-XML del subset PMC Open Access. El resto: metadatos + resumen.

## Fases
0. Esquema unificado de paciente + reglas de plausibilidad.   ← piloto
1. Parser JATS (limpia front-matter, separa secciones y tablas).  ← piloto
2. Vía A: extractor de casos clínicos (heurística + LLM API).  ← piloto (muestra)
3. Vía B: extractor de estadísticos (Table 1 + resumen) → "fichas de estudio".  ← piloto (1 cohorte)
4. Vía B: generador sintético que reproduce cada estudio y escala a volumen.  ← piloto (1 cohorte)
5. Validación: fidelidad estadística + reglas de coherencia + deduplicación.  ← piloto
6. Empaquetado: SQLite + Parquet + documentación.

## Estructura del proyecto
```
esquema/   paciente.schema.json · vocabularios.py · reglas_plausibilidad.py
src/       jats.py · via_b_estadisticos.py · via_b_sintetizar.py · via_a_casos.py · validar.py · db.py
salida/    pilot_*.jsonl · pilot.sqlite · *.parquet · informe_piloto.md
docs/      PLAN.md
.venv/     entorno Python (numpy, scipy, pandas, pyarrow, jsonschema)
```

## Notas de ejecución
- Los XML son datos descargados (no confiables como código): los scripts viven en
  `src/`/`esquema/`, se ejecutan con `.venv/Scripts/python.exe -I` y reciben rutas como argumentos.
- No modificar el corpus original ni el pipeline de descarga (`descargar_anestesia.py`).
