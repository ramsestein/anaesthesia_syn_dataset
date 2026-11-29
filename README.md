# anaesthesia_syn_dataset

Base de datos **sintética de pacientes de anestesia** construida a partir de
literatura clínica de PubMed/PMC (case reports, cohortes y estudios caso-control)
y ampliada mediante síntesis estadística. El resultado son ~20 millones de
pacientes quirúrgicos con un espacio de variables rico (demografía, estado
clínico, cirugía, anestesia, intra/postoperatorio y >200 comorbilidades/eventos
normalizados), validado por **transferencia** contra la cohorte real INSPIRE.

> **Datos no incluidos en el repositorio.** El corpus de origen (`data/`), el
> dataset final (`dataset/`) y los intermedios del pipeline (`salida/`) se
> excluyen por tamaño vía `.gitignore`. El repositorio contiene el **código**, la
> **documentación** y las **pruebas de utilidad** (`results/inspire/`). El
> dataset se distribuye aparte.

## Estructura

```
.
├── src/                      Librería: módulos importados por el pipeline
│   ├── jats.py               parseo de XML JATS (texto + tablas)
│   ├── normalizar_extra.py   canonización de sinónimos de variables_extra
│   ├── via_a_casos.py        extracción LLM de pacientes de case reports
│   ├── via_a_batch.py        orquestación Batch de la vía A
│   ├── via_b_sintetizar.py   síntesis por cópula gaussiana (vía B)
│   └── via_b_estadisticos.py formato de fichas de estadísticos agregados
├── scripts/                  Ejecutables (entry points)
│   ├── descargar_anestesia.py        descarga PubMed/PMC -> data/
│   ├── procedencia_geo.py            país/año desde el texto
│   ├── enriquecer_procedencia.py     fusiona procedencia en los casos
│   ├── via_b_fichas.py               extracción LLM de fichas (cohortes/caso-control)
│   ├── via_b_driver.py               orquestación de la vía B
│   ├── empaquetar_norm.py            empaquetado normalizado -> dataset/parquet
│   ├── generar_readme_norm.py        README del dataset desde la cobertura
│   ├── validar.py                    chequeos de cobertura/plausibilidad
│   └── validacion_inspire/           validación por transferencia vs INSPIRE
├── esquema/                  Esquema y reglas del paciente
│   ├── paciente.schema.json  JSON Schema (Draft 2020-12)
│   ├── catalogo_variables.py núcleo de variables + utilidades de cobertura
│   ├── reglas_plausibilidad.py coherencia clínica (ver docs/)
│   └── vocabularios.py       vocabularios controlados (fármacos, comorbilidades…)
├── docs/                     Documentación
│   ├── PLAN.md
│   ├── costes_y_verificacion.md
│   ├── limpieza_normalizacion.md     normas de limpieza y normalización
│   └── cobertura.md                  composición y cobertura del dataset
├── results/
│   └── inspire/              Validación por transferencia (informes + figuras)
├── tests/                    Pruebas (sin API ni datos pesados)
├── data/        (git-ignored) corpus descargado de PubMed/PMC
├── dataset/     (git-ignored) dataset final (pacientes.parquet, cobertura, README)
└── salida/      (git-ignored) intermedios del pipeline
```

## Instalación

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt   # Windows
# .venv/bin/pip install -r requirements.txt      # Linux/Mac
```

Las etapas con LLM y la descarga necesitan credenciales en un fichero `.env`
(no versionado):

```
CLAUDE_API_KEY=...      # extracción/síntesis con LLM
NCBI_EMAIL=...          # descarga PubMed/PMC (E-utilities)
NCBI_API_KEY=...        # opcional, sube el límite de peticiones
```

## Pipeline

1. **Descarga** — `scripts/descargar_anestesia.py`: consulta PubMed/PMC (E-utilities),
   descarga artículos de acceso abierto de anestesia y los clasifica por diseño
   de estudio → `data/{casos_clinicos,casos_control,cohortes}/` (metadatos + XML).
2. **Vía A (pacientes reales)** — `src/via_a_casos.py` + `src/via_a_batch.py`:
   extracción con LLM (Batch) de pacientes individuales de los *case reports* →
   `salida/casos_extraidos.jsonl`. Luego `scripts/procedencia_geo.py` y
   `scripts/enriquecer_procedencia.py` añaden país/año → `casos_extraidos_geo.jsonl`.
3. **Vía B (pacientes sintéticos)** — `scripts/via_b_fichas.py` extrae con LLM las
   "fichas" de estadísticos agregados de cohortes/caso-control; `src/via_b_sintetizar.py`
   genera pacientes por **cópula gaussiana** coherentes con cada ficha →
   `salida/sinteticos.jsonl` (`scripts/via_b_driver.py` orquesta).
4. **Empaquetado** — `scripts/empaquetar_norm.py`: normaliza sinónimos, fusiona
   valores por paciente, aplica el corte de cobertura (≥0,1%) y escribe
   `dataset/pacientes.parquet` + `dataset/cobertura_norm.json`. El README del
   dataset lo genera `scripts/generar_readme_norm.py`.
5. **Validación** — `scripts/validacion_inspire/`: prepara un espacio de variables
   compartido con INSPIRE y mide la transferencia → `results/inspire/`.

Todas las etapas respetan `esquema/paciente.schema.json` y las reglas de
`esquema/reglas_plausibilidad.py` (ver [docs/limpieza_normalizacion.md](docs/limpieza_normalizacion.md)).

## El dataset

- **~19,99 M pacientes** · **240 columnas** · formato Parquet.
- Composición: `cohortes` (sintético, 96,5%), `casos_control` (sintético, 3,3%),
  `casos_clinicos` (reales extraídos, 0,2%).
- Columnas: 10 de metadatos/procedencia + 28 nucleares + 202 clínicas normalizadas
  (`extra.*`) + `variables_extra_json` (bolsa original íntegra).
- Detalle en [docs/cobertura.md](docs/cobertura.md) y en `dataset/cobertura_norm.json`.

## Utilidad (validación por transferencia)

Un modelo entrenado **solo** con el dataset sintético predice la cohorte real
**INSPIRE** reteniendo **~92%** del techo intra-INSPIRE en las tres tareas
probadas (ASA≥3, grupo quirúrgico, técnica anestésica). Las distribuciones
difieren (otra población y case-mix), pero las **relaciones clínicas transfieren**:
el dataset sirve para aprender relaciones reales, no es un clon distribucional.
Informe completo en [results/inspire/INFORME.md](results/inspire/INFORME.md) y el
desglose por sub-origen en [results/inspire/INFORME_suborigen.md](results/inspire/INFORME_suborigen.md).

Como validación externa adicional se repitió la prueba contra una **cohorte quirúrgica
combinada** (pacientes quirúrgicos de **MIMIC-IV + eICU**, 211.665 en total). Al ser
bases de UCI sin ASA ni técnica anestésica, el objetivo transferible es el grupo
quirúrgico a partir de edad/sexo/IMC: el modelo entrenado solo en sintético retiene
**~90%** del techo intra-real en los dos sistemas (MIMIC 89%, eICU 90%), consistente con
INSPIRE y en otra geografía. Informe en
[results/cohorte_quirurgica/INFORME.md](results/cohorte_quirurgica/INFORME.md).

## Pruebas

```bash
.venv/Scripts/python.exe -I tests/run_tests.py
```

Cubren la canonización de sinónimos, el aplanado/cobertura, las reglas de
plausibilidad y la interpretación/fusión de valores extra. No requieren API ni
datos pesados.

## Procedencia y ética

El corpus procede de artículos de **acceso abierto** de PubMed Central. Los
pacientes "reales extraídos" son casos ya publicados en la literatura; los
sintéticos se generan a partir de estadísticos agregados, no de registros
individuales. No contiene datos personales identificables.

## Licencia

El **código** de este repositorio se publica bajo licencia **MIT** (ver
[`LICENSE`](LICENSE)). Los **datos** tienen procedencia propia: revisa las
licencias de las fuentes de origen (PMC Open Access) y de INSPIRE antes de
redistribuir el dataset o datos derivados.
