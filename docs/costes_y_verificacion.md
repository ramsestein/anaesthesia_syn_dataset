# Costes, volumen y verificación del pipeline

_Generado antes de escalar. Tokens medidos sobre muestras reales del corpus (no estimaciones a ojo)._

## 1. ¿Cuántos casos/pacientes salen?

Corpus con texto completo (XML):

| Diseño | XML | Uso |
|---|---|---|
| casos_clinicos | 41.241 | Vía A (extracción de pacientes reales) |
| cohortes | 71.460 | Vía B (fichas → sintéticos) |
| casos_control | 2.483 | Vía B (fichas → sintéticos) |
| **Total** | **115.184** | |

(El `manifiesto.csv` lista 473.884 artículos; 358.700 no tienen texto completo abierto.)

**Vía A (pacientes reales extraídos):** 41.241 casos × ~1,2 pacientes/caso (piloto: 1,17) × ~0,95 (válidos y humanos) ≈ **~45.000–55.000 pacientes reales**.

**Vía B (sintéticos):** cada ficha de estudio genera hasta su N reportado (el piloto UTUC: 2.434). La **síntesis es local y cuesta $0**. Para llegar a **1M+** basta con ~3.000 fichas buenas; con todo el corpus (73.943 estudios) habría materia prima para **decenas de millones**.

**Base final al objetivo de 1M:** ~50.000 reales + ~1.000.000 sintéticos ≈ **1,05 millones de pacientes**.

> Clave: el volumen es barato (se genera en local). El dinero se gasta solo en **leer la literatura** (extracción LLM).

## 2. ¿De cuánto dinero hablamos? (tokens medidos)

Medido: Vía A ≈ 4.913 tok entrada + ~250 salida por caso. Vía B ficha ≈ 4.900 tok entrada + ~1.000 salida.

### Vía A — extraer TODOS los casos clínicos (41.241 llamadas)

| Modelo | Precio in/out $1M | Coste lista | Con Batch −50% |
|---|---|---|---|
| **Haiku 5.5** | 0,10 / 0,50 | **$25** | **$13** |
| Sonnet 5.5 | 2,00 / 10,00 | $508 | $254 |
| Opus 5.5 | 4,00 / 20,00 | $1.017 | $508 |
| Opus 4.8 | 5,00 / 25,00 | $1.271 | $635 |
| DeepSeek V4.1 Flash (off-peak) | 0,15 / 0,60 | $37 | (n/a) |
| DeepSeek V4.1 Flash (peak) | 0,30 / 1,20 | $73 | (n/a) |

### Vía B — fichas para ~1M sintéticos (3.000 llamadas)

| Modelo | Coste lista | Con Batch −50% |
|---|---|---|
| **Haiku 5.5** | **$3** | **$1** |
| Sonnet 5.5 | $59 | $30 |
| Opus 5.5 | $119 | $59 |
| DeepSeek V4.1 Flash (off-peak) | $4 | (n/a) |

### Vía B — fichas de TODO el corpus (73.943 llamadas), por si se quiere minar todo

| Modelo | Coste lista | Con Batch −50% |
|---|---|---|
| **Haiku 5.5** | **$73** | **$37** |
| Sonnet 5.5 | $1.464 | $732 |
| Opus 5.5 | $2.928 | $1.464 |
| DeepSeek V4.1 Flash (off-peak) | $99 | (n/a) |

### TOTAL plan realista (Vía A completa + 3.000 fichas → 1M+)

| Modelo | Lista | Batch −50% |
|---|---|---|
| **Haiku 5.5** | **$28** | **$14** |
| Sonnet 5.5 | $568 | $284 |
| Opus 5.5 | $1.135 | $568 |
| Opus 4.8 | $1.419 | $710 |
| DeepSeek V4.1 Flash (off-peak) | $41 | (n/a) |
| DeepSeek V4.1 Flash (peak) | $81 | (n/a) |

**Hallazgos:**
- **Haiku 5.5 es lo más barato**, y por debajo de DeepSeek V4.1 Flash (Haiku 0,10/0,50 vs DeepSeek 0,15/0,60 off-peak), además con la clave de Anthropic que ya usas. DeepSeek es otro proveedor (otra clave, otra API; habría que cambiar `llamar_llm`).
- Con **Batch API (−50%)** + **prompt caching** del prefijo fijo (2.234 tok/llamada), el total con Haiku baja a **~$14**.
- Usar Opus para extracción estructurada es tirar dinero (~$1.100+): no aporta calidad proporcional a la tarea.

## 3. Auditoría de la lógica — estado tras aplicar fixes

Probado offline con 22 comprobaciones (parser, coerción contra el schema real, filtro
no-humano sobre 800 casos, sintetizador con media±DE) → **22/22 OK**. Piloto
regenerado de punta a punta sin regresión (2.434/2.434 sintéticos, 0 errores).

### ALTO — fiabilidad del gasto
1. ✔ **Parser JSON robusto.** `_extraer_json` localiza el primer JSON balanceado respetando strings: tolera prosa alrededor, fences ```json```, objeto en vez de array y texto tras el JSON (lo que rompía `json.loads(t[ini:])`). _Structured outputs_ (`output_config.format`) queda como opción `--estructurado` (EXPERIMENTAL: validar con la API; la bolsa abierta `variables_extra` puede requerir ajuste).
2. ✔ **Las 6 secciones requeridas se garantizan** en `sanear` (`setdefault {}`): aunque el modelo omita `intra_postop`, el paciente valida.
3. ✔ **Coerción de tipos** en `sanear`: `dosis`/`edad`/`imc`/`asa` string→número, `asa` fuera de 1-6 → null, campos-lista forzados a lista, fármacos sin nombre descartados. Un formato raro ya no tumba el paciente.

### MEDIO
4. ✔ **Filtro no-humano corregido y verificado.** `_LAB_ANIMAL` solo en el **título** (red de seguridad: el LLM devuelve `[]` si no-humano). Falsos positivos: 1,5% → **0,6%**; los humanos mal excluidos (gastric band, restapling bronquial) ya no se marcan; los veterinarios (perros/gatos/ratones) se mantienen.
5. ✔ **Sintetizador acepta media±DE.** `_centro_sd` lee `mediana+iqr` o `media+sd`; documentado en `via_b_estadisticos`.
6. ✔ **`max_tokens` 4.000 → 8.000** (menos truncados en series grandes).

### BAJO / mejoras
7. ✔ `grupo_etario` **derivado siempre de la edad** en `normalizar` (no se fía del LLM) → fuera los avisos triviales.
8. `texto_cuerpo` sin respaldo de abstract: **verificado 0% de cuerpos vacíos** → no es problema real. Sin cambio.
9. Comorbilidades fuera de vocabulario se conservan como texto crudo. Decisión pendiente (normalizar duro vs `comorbilidades_texto_libre`). Sin cambio.
10. `empaquetar.py` monta el DataFrame completo en memoria: bien para 1M; para decenas de millones habría que trocear. Sin cambio.
11. ✔ **Prompt caching activado**: el bloque fijo (esquema+vocabularios, ~2.234 tok) va en `system` con `cache_control` → se cachea entre llamadas. **Batch API (−50%)** sigue pendiente (es un cambio de modo de ejecución; se añade al preparar la tirada grande).

### Lo que está BIEN (verificado)
- Campos requeridos del schema ↔ lo que produce `normalizar`: **coinciden** (procedencia.patient_id/record_type/source_design).
- Cópula gaussiana: proyección a PSD correcta; fidelidad y coherencia del piloto excelentes (edad↔ASA, IMC↔ASA, triple peso/talla/IMC consistente).
- Cobertura global (unión con núcleo, umbral 20%) implementada según lo acordado.
- Rangos de dosis solo se comprueban con unidad coincidente (evita falsos positivos infusión vs bolo).

## 4bis. Resultado del mini-piloto pagado (Haiku 5.5, 200 casos reales)

- **200 pacientes de 168 casos** (1,19 pac/caso; series de hasta 5). **100% humanos** (filtro OK). Coste **~$0,10**.
- **Solo 2 descartes de esquema**, ambos ya blindados: `reversion_bnm:"no_aplica"` (añadido al enum) y `estancia_uci_dias` colocado en sección cerrada (ahora se rescata a `variables_extra`). Con el blindaje, pérdida esperada ≈ 0. Tests: **32/32 OK**; los 200 siguen válidos.
- **Plausibilidad:** 0 errores, 21 avisos (188/200 limpios); casi todos los avisos son fármacos fuera de vocabulario → conviene ampliar `FARMACOS`.
- **Cobertura (en casos reales):** edad 93%, sexo 95%, especialidad 86%, procedimiento 89% muy bien; pero **ASA 3,5%**, peso/IMC 14,5% — los casos clínicos **no** reportan estos campos de "paciente normal". Eso lo aportan las cohortes (Vía B: ASA ~99%, IMC ~99%). Como la cobertura es global y los sintéticos dominan, el núcleo queda bien cubierto en la base final.
- **Riqueza extra:** media **12,2 variables_extra por paciente**, **1.743 distintas** (constantes vitales, labs, pérdida hemática, transfusión, vasopresores, tipo de bloqueo…). El umbral del 20% global se quedará con las comunes y descartará la cola larga.

**Lectura:** Vía A aporta profundidad y la cola larga de variables; Vía B aporta el núcleo denso del "paciente normal". Se complementan, justo como se diseñó.

## 4ter. Validación viva del Batch y corrección de coste

- Prueba real de 2 casos: ciclo **submit→poll→collect OK**; el lote terminó en **~5,5 min** (suelo de latencia del Batch, independiente del tamaño). 3 pacientes, 0 descartes.
- Añadido logging de `usage` real en `collect`. Hallazgo: la **salida real fue ~15× la estimada** porque **Haiku 5.5 trae _thinking_ ON por defecto** y esos tokens se facturan como salida. El prompt caching sí funciona en Batch (caché escritura/lectura observada).
- Acción: **thinking desactivado** para extracción (`PENSAR=False` en `via_a_casos`, propagado al Batch). Impacto estimado en los 41k por Batch:
  - thinking ON (medido, n=2): **~$53**
  - thinking OFF (proyectado): **~$13–15** ← vuelve al presupuesto inicial
- Pendiente: una **calibración de ~25 casos** con thinking OFF y `usage` para fijar el coste exacto y confirmar que la calidad se mantiene, antes de los 41k.

## 5. Recomendación

1. **Modelo: Haiku 5.5** para Vía A y fichas, con **Batch + prompt caching** (total ~$14 por el plan de 1M). DeepSeek no compensa (más caro y otro proveedor).
2. **Antes de escalar:** aplicar los fixes ALTO (structured outputs, setdefaults, filtro no-humano).
3. **Mini-piloto pagado de calidad:** correr Haiku sobre ~200 casos (~$0,15) y contrastar una submuestra con Sonnet/Opus para medir acuerdo. Si la calidad convence, escalar.

## 6. Resultado de la Vía A COMPLETA (41k casos, Batch, Haiku 5.5)

- **45.453 pacientes reales** de **35.632 casos** (1,28 pac/caso). De 41.241 XML: 342 no-humanos pre-filtrados → 40.899 peticiones; **127 descartes de esquema (0,3%)**, 0 fallos de API.
- **Rendimiento Batch:** 9 lotes de ~5.000; **todos completados en ~9,5 min**. Caching masivo (173 M tokens de caché leída).
- **Coste real (medido):** entrada 160,5 M / salida 50,2 M / caché-lectura 173 M → **~$42,9 estándar, ~$21,45 con Batch**. Más que la proyección de $13–15 porque el JSON de salida real es ~1.228 tok/petición (no ~300): la extracción es muy rica (deseado).
- **Calidad:** 150 errores de plausibilidad (0,3%: `asa_emergencia` vs programada 107, IMC incoherente 41); **76% pacientes totalmente limpios**. Avisos dominados por **fármacos fuera de vocabulario (18.549)** y comorbilidades (1.573) → conviene **ampliar `FARMACOS`/`COMORBILIDADES`**.
- **Cobertura (reales):** edad/sexo/procedimiento ~89%, especialidad 85%, desenlace 70%, pero ASA 4,6% y peso/IMC ~14% (lo aporta la Vía B). **13,2 variables_extra/paciente, 148.142 distintas** (cola larga; el umbral 20% global se queda con las comunes tras unir con los sintéticos).

**Estado:** salida en `salida/casos_extraidos.jsonl` (94,8 MB). Falta la **Vía B** (fichas de cohortes + síntesis a 1M+) y el empaquetado global final.

## 7. Vía B validada (piloto de fichas)

- Extractor `src/via_b_fichas.py` (Batch): piloto de 7 cohortes → **5 fichas usables** (2 sin tabla de características basales), **~2,7 min**, **~$0,003**.
- Fichas ricas: hasta **6 variables continuas** + sexo + ASA + hasta **16 binarias** (comorbilidades/procedimientos), con `media/DE` o `mediana/IQR` y constantes del estudio.
- **Dos bugs detectados y corregidos en el piloto:** (a) el sintetizador fallaba sin variables de cópula (fichas solo-sexo, p.ej. neonatos); (b) una constante con enum en texto libre (`anestesia.tecnica` = "Sin analgesia…") invalidaba TODOS los sintéticos → ahora cada sintético pasa por `sanear` (mismo blindaje de la Vía A), y el prompt restringe la técnica al enum.
- **Fidelidad:** 6/6 fichas sintetizan con **0 errores** de esquema y plausibilidad; medianas de edad exactas y proporciones de sexo dentro de ±3 pp. Tests 32/32 y 18/18.
- **Escala:** ~74.000 estudios (71.460 cohortes + 2.483 caso-control), ~71% con ficha usable. Coste ~**$37 Batch** por todas; síntesis local **gratis**; N agregada **≫ 1M** (basta una fracción para el objetivo).
