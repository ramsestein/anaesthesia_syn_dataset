# Normas de limpieza y normalización

Cómo se garantiza que un paciente sea **lógico** (no solo estadísticamente
plausible) y cómo se **unifican** las variables clínicas antes de empaquetar.

---

## 1. Coherencia clínica (`esquema/reglas_plausibilidad.py`)

`revisar(paciente)` devuelve incidencias con severidad:

- **`error`** = combinación imposible (descarta o marca el paciente).
- **`aviso`** = improbable / a revisar (no descarta).

Reglas aplicadas:

| Ámbito | Regla | Severidad |
|---|---|---|
| Demografía | IMC incoherente con peso/talla (`|IMC − peso/talla²| > 2`) | error |
| Demografía | `grupo_etario` no concuerda con la edad | aviso |
| Demografía | Adulto (≥18 a) con < 35 kg | aviso |
| Demografía | Lactante (< 1 a) con > 15 kg | error |
| ASA | ASA 1 con ≥ 2 comorbilidades | aviso |
| ASA | ASA 3–4 sin comorbilidades reportadas | aviso |
| ASA | ASA-E (emergencia) en cirugía programada | error |
| Vocabulario | Comorbilidad fuera de `vocabularios.COMORBILIDADES` | aviso |
| Fármacos | Fármaco fuera de `vocabularios.FARMACOS` | aviso |
| Fármacos | Dosis fuera del rango `0,5×–1,5×` (solo si la unidad coincide) | aviso |
| Vía aérea | Técnica local/regional periférico con intubación (TOT) | aviso |
| BNM | Reversión (sugammadex/neostigmina) sin bloqueo neuromuscular | error |

`es_valido(p, permitir_avisos=True)` → `True` si no hay errores (los avisos no
invalidan por defecto).

---

## 2. Interpretación de valores extra (`scripts/empaquetar_norm.py::interp`)

Cada valor crudo de `variables_extra` se clasifica en `bool` / `num` / `str` o se
descarta como ausente:

- **Booleano afirmativo** (`→ True`): `sí`, `si`, `true`, `1`, `yes`, `y`,
  `positivo`, `presente`, `verdadero`, `+`.
- **Booleano negativo** (`→ False`): `no`, `false`, `0`, `negativo`, `ausente`,
  `falso`, `-`.
- **Numérico**: cadenas convertibles a número (se admite coma decimal).
- **Lista no vacía** → `True`; **lista vacía** → ausente.
- **Ausente** (se ignora): `None`, `""`, `no_reportado`, `no_aplica`, `nan`, `none`.
- El resto → texto (`str`).

---

## 3. Normalización de sinónimos (`src/normalizar_extra.py`)

Las ~190.000 claves distintas de `variables_extra` (sinónimos, abreviaturas,
plurales, acentos) se mapean a **conceptos canónicos**. Estrategia:

1. **Normalización sintáctica** — minúsculas, sin acentos, separadores (`/ - _`)
   a espacio, espacios colapsados.
2. **Reglas de sinónimos** — expresiones regulares sobre la forma normalizada;
   gana la primera que acierta (las específicas van antes que las genéricas).
3. **Sin regla** — la propia forma normalizada en `snake_case` (así las variantes
   exactas se fusionan entre sí).

Ejemplos de fusión:

| Concepto canónico | Sinónimos fusionados |
|---|---|
| `hipertension` | HTA, hipertensión arterial, hipertenso |
| `diabetes_mellitus` | DM, DM2, diabetes mellitus tipo 2, diabético, DMID, DMNID |
| `dislipemia` | dislipidemia, hiperlipidemia, hipercolesterolemia |
| `saos` | SAHOS, OSA, apnea obstructiva del sueño |
| `epoc` | COPD, enfermedad pulmonar obstructiva, broncopatía |
| `insuf_renal_cronica` | ERC, CKD, IRC, enfermedad/nefropatía renal crónica |
| `lesion_renal_aguda` | AKI, IRA, FRA, fracaso/insuficiencia renal aguda |
| `terapia_reemplazo_renal` | (hemo)diálisis, RRT, CRRT, TRR |
| `transfusion` | transfusión sanguínea / de hematíes / intra-peri-preoperatoria |
| `anticoagulacion` | ACOD, DOAC, sintrom, warfarina, acenocumarol |
| `ictus_previo` | ACV, AVC, stroke, accidente cerebrovascular |

**Fusión de valores por paciente** (cuando una misma clave canónica recibe varios
valores): numérico → **media**; booleano → **OR** (cualquiera positivo);
texto → **primer valor**.

### Conceptos que NO se fusionan (clínicamente distintos)

- Lesión renal **aguda** vs **crónica**.
- Hipertensión **pulmonar** vs **sistémica**.
- Mortalidad **intrahospitalaria** vs **30 d** vs **90 d** vs **UCI**.
- Quimioterapia **neoadyuvante** vs **adyuvante** vs genérica.
- Cesárea vs cesárea **previa**.

---

## 4. Corte de cobertura y bolsa JSON

Tras normalizar, una variable se promueve a **columna propia** si está presente en
más del **0,1%** de los pacientes (≈ 20.000 registros). El núcleo
(`esquema/catalogo_variables.NUCLEO`) se conserva siempre. **Nada se pierde**: la
bolsa original completa de cada paciente queda en la columna `variables_extra_json`.

## 5. Limitación conocida

Algunas abreviaturas poco frecuentes no se fusionaron con su concepto canónico
(p. ej. `extra.enf_renal_cronica` vs `extra.insuf_renal_cronica`;
`extra.insuf_renal_aguda` vs `extra.lesion_renal_aguda`; variantes de hipotensión
intraoperatoria). Son cola larga (<0,2% de cobertura) y su contenido está íntegro
en `variables_extra_json`.
