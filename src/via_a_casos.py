# -*- coding: utf-8 -*-
"""Vía A — extracción de pacientes desde casos clínicos (JATS) con LLM por API.

Diseño:
  1. Parsea el XML (jats), descarta casos no humanos (heurística + confirmación del LLM).
  2. Construye un prompt con el esquema + catálogo de extras y el texto del caso.
     El bloque fijo (esquema + vocabularios) va en `system` con cache_control, así
     se cachea entre llamadas y solo se paga el prefijo una vez por ventana de caché.
  3. Pide al modelo un JSON (uno o varios pacientes: las series describen >1).
  4. SANEA la salida (coacciona tipos frecuentes mal formateados y garantiza las
     secciones requeridas) para no descartar pacientes por fallos de formato.
  5. Valida contra el esquema, normaliza vocabularios y corre reglas de plausibilidad.
  6. Escribe JSONL con reanudación (salta PMCIDs ya hechos).

Uso:
  set ANTHROPIC_API_KEY=...        (o export en Linux/Mac)
  .venv/Scripts/python.exe -I src/via_a_casos.py --n 150 --modelo claude-haiku-5-5
  .venv/Scripts/python.exe -I src/via_a_casos.py --pmcids PMC123 PMC456

El piloto NO necesita esto: la muestra del piloto se extrae a mano. Este script es
el motor de escala (41k casos). Requiere `pip install anthropic` y una API key.
"""
import argparse
import json
import os
import re
import sys
import uuid

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
import jats
import vocabularios as V
import reglas_plausibilidad as R
import catalogo_variables as cat

MODELO_DEF = "claude-haiku-5-5"
MAX_TOKENS = 8000  # margen para series grandes (antes 4000 podía truncar -> JSON inválido)
# Haiku 5.5 trae 'thinking' ON por defecto; esos tokens se facturan como salida y
# en extracción estructurada no aportan (dispararon la salida ~15x en la prueba).
# Lo desactivamos (permitido en Haiku 5.5 con effort <= high). Poner True para revertir.
PENSAR = False
SECCIONES = ("procedencia", "demografia", "estado_clinico", "cirugia", "anestesia", "intra_postop")

SISTEMA = """Eres un extractor clínico experto en anestesiología. Recibes el texto de un
caso clínico publicado y devuelves datos estructurados de CADA paciente descrito.
Reglas:
- Devuelve SOLO un JSON válido: un array de objetos "paciente". Sin texto alrededor.
- Si el sujeto NO es humano (animal/veterinario), devuelve [] (lista vacía).
- Extrae el MÁXIMO de variables presentes en el texto; no inventes nada. Lo que no
  aparezca, déjalo como null (o no lo incluyas en variables_extra).
- Usa los vocabularios canónicos indicados (fármacos, comorbilidades, etc.).
- Dosis: 'dosis' es SOLO el número; la unidad va aparte en 'unidad'. Nunca pongas
  rangos ni texto en campos numéricos (edad, peso, imc, asa, dosis, estancia...).
- 'asa' es un entero 1-6. 'sexo' es 'M'/'F'/'otro'/'no_reportado'.
- Variables fuera del núcleo van en "variables_extra" con las claves canónicas dadas
  cuando existan; si encuentras otra variable clínica útil, añádela con un nombre
  canónico claro en minúsculas_con_guiones_bajos y su unidad en el nombre si aplica."""


def _esquema_compacto():
    sch = json.load(open(os.path.join(RAIZ, "esquema", "paciente.schema.json"), encoding="utf-8"))
    return json.dumps(sch, ensure_ascii=False)


def _bloque_fijo():
    """Prefijo estable (esquema + vocabularios) idéntico en todas las llamadas -> cacheable."""
    extras = "\n".join(f"  - {k} ({u}): {d}" for k, (t, u, d) in cat.EXTRAS_SUGERIDAS.items())
    farmacos = ", ".join(sorted(V.FARMACOS))
    comorb = ", ".join(sorted(V.COMORBILIDADES))
    return (
        f"ESQUEMA JSON del paciente (cumple estrictamente, additionalProperties=false salvo variables_extra):\n{_esquema_compacto()}\n\n"
        f"FÁRMACOS canónicos: {farmacos}\n\n"
        f"COMORBILIDADES canónicas: {comorb}\n\n"
        f"VARIABLES_EXTRA sugeridas (clave, unidad, descripción):\n{extras}"
    )


def construir_mensaje_usuario(parsed):
    cuerpo = jats.texto_cuerpo(parsed, max_chars=16000)
    return (
        f"TÍTULO: {parsed['meta'].get('titulo','')}\n\n"
        f"TEXTO DEL CASO:\n{cuerpo}\n\n"
        "Devuelve el array JSON de pacientes."
    )


# Mantengo construir_prompt por compatibilidad con scripts de medición.
def construir_prompt(parsed):
    return _bloque_fijo() + "\n\n" + construir_mensaje_usuario(parsed)


def _extraer_json(texto):
    """Extrae el primer JSON (array u objeto) balanceado, respetando strings.

    Robusto frente a: prosa alrededor, fences ```json, objeto en vez de array,
    y texto tras el JSON (lo que rompía el parser anterior con json.loads(t[ini:]))."""
    t = (texto or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    cand = [(t.find(c), c) for c in "[{" if t.find(c) >= 0]
    if not cand:
        return []
    i, abre = min(cand)
    cierra = "]" if abre == "[" else "}"
    prof = 0
    en_str = False
    esc = False
    for j in range(i, len(t)):
        ch = t[j]
        if en_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                en_str = False
            continue
        if ch == '"':
            en_str = True
        elif ch == abre:
            prof += 1
        elif ch == cierra:
            prof -= 1
            if prof == 0:
                try:
                    val = json.loads(t[i:j + 1])
                except Exception:
                    return []
                return val if isinstance(val, list) else [val]
    return []  # sin cierre (salida truncada)


_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def _a_num(v):
    """Coacciona a número si se puede; None si no."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str):
        m = _NUM.search(v.replace(",", "."))
        if m:
            try:
                return float(m.group(0))
            except Exception:
                return None
    return None


_ESCALAR = (str, int, float, bool)


def _construir_specs():
    """Mapa guiado por el esquema: por cada objeto (ruta), sus props permitidas,
    si es cerrado, sus campos numéricos, enum (escalar) y listas (con enum de ítem)."""
    sch = json.load(open(os.path.join(RAIZ, "esquema", "paciente.schema.json"), encoding="utf-8"))
    specs = {}

    def walk(obj, ruta):
        props = obj.get("properties", {})
        info = {"props": set(props), "closed": obj.get("additionalProperties") is False,
                "enums": {}, "nums": set(), "lists": set(), "list_enums": {}, "bounds": {}}
        for k, v in props.items():
            tipos = v.get("type")
            tipos = tipos if isinstance(tipos, list) else [tipos]
            if "enum" in v:
                info["enums"][k] = set(v["enum"])
            if ("number" in tipos) or ("integer" in tipos):
                info["nums"].add(k)
                if v.get("minimum") is not None or v.get("maximum") is not None:
                    info["bounds"][k] = (v.get("minimum"), v.get("maximum"))
            if ("array" in tipos) or (v.get("type") == "array"):
                info["lists"].add(k)
                item = v.get("items", {})
                if "enum" in item:
                    info["list_enums"][k] = set(item["enum"])
            if ("object" in tipos) or ("properties" in v):
                walk(v, ruta + (k,))
        specs[ruta] = info

    walk(sch, ())
    return specs


_SPECS = None


def _specs():
    global _SPECS
    if _SPECS is None:
        _SPECS = _construir_specs()
    return _SPECS


def sanear(p):
    """Coacciona la salida del modelo contra el esquema para no descartar pacientes
    por formato: garantiza las secciones, convierte strings->número, arregla enums
    inválidos y RESCATA claves inesperadas de objetos cerrados hacia variables_extra."""
    if not isinstance(p, dict):
        return None
    for s in SECCIONES:
        if not isinstance(p.get(s), dict):
            p[s] = {}
    if not isinstance(p.get("variables_extra"), dict):
        p["variables_extra"] = {}
    extra = p["variables_extra"]
    specs = _specs()

    def rec(obj, ruta):
        info = specs.get(ruta)
        if info is None:
            return
        for k in list(obj):  # subobjetos conocidos primero
            if (ruta + (k,)) in specs and isinstance(obj.get(k), dict):
                rec(obj[k], ruta + (k,))
        for k in info["lists"]:  # forzar listas y filtrar ítems con enum
            if k in obj and not isinstance(obj[k], list):
                obj[k] = [obj[k]] if obj[k] not in (None, "", []) else []
            if k in obj and k in info["list_enums"]:
                obj[k] = [x for x in obj[k] if x in info["list_enums"][k]]
        for k in info["nums"]:  # strings -> número
            if k in obj and obj[k] is not None and not isinstance(obj[k], (int, float)):
                obj[k] = _a_num(obj[k])
        for k, (lo, hi) in info["bounds"].items():  # recorte a límites del esquema
            v = obj.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if lo is not None and v < lo:
                    obj[k] = lo
                elif hi is not None and v > hi:
                    obj[k] = hi
        for k, allowed in info["enums"].items():  # enum inválido -> valor seguro
            if k not in obj:
                continue
            v = obj[k]
            if isinstance(v, bool):
                v = None  # bool no es un enum válido aquí
            if isinstance(v, float) and v.is_integer() and int(v) in allowed:
                obj[k] = int(v)
                continue
            if isinstance(v, str):
                nv = _a_num(v)
                if nv is not None and nv.is_integer() and int(nv) in allowed:
                    obj[k] = int(nv)
                    continue
            if (v in allowed) if isinstance(v, _ESCALAR) or v is None else False:
                continue
            obj[k] = None if None in allowed else ("no_reportado" if "no_reportado" in allowed else None)
            if obj[k] is None and None not in allowed:
                obj.pop(k, None)
        if info["closed"]:  # claves inesperadas -> variables_extra
            for k in list(obj):
                if k not in info["props"]:
                    v = obj.pop(k)
                    if v is None or isinstance(v, _ESCALAR) or isinstance(v, list):
                        extra.setdefault(k, v)  # dicts se descartan (no caben en variables_extra)

    rec(p, ())

    # fármacos: ítem sin 'farmaco' fuera; dosis -> número; claves raras fuera
    an = p["anestesia"]
    fs = an.get("farmacos")
    if isinstance(fs, list):
        limpio = []
        for f in fs:
            if not isinstance(f, dict) or not f.get("farmaco"):
                continue
            if f.get("dosis") is not None and not isinstance(f["dosis"], (int, float)):
                f["dosis"] = _a_num(f["dosis"])
            for k in list(f):
                if k not in ("farmaco", "rol", "dosis", "unidad"):
                    f.pop(k, None)
            limpio.append(f)
        an["farmacos"] = limpio
    elif fs is not None:
        an["farmacos"] = []

    # variables_extra: los valores dict no son válidos (tipo array/num/str/bool/null)
    for k in list(extra):
        if isinstance(extra[k], dict):
            extra.pop(k, None)
    return p


def _schema_salida():
    """Schema de respuesta (array de pacientes) para structured outputs.
    EXPERIMENTAL: validar contra la API antes de fiarse (la bolsa abierta
    variables_extra puede requerir ajuste). Por defecto NO se usa."""
    return {"type": "array", "items": json.load(
        open(os.path.join(RAIZ, "esquema", "paciente.schema.json"), encoding="utf-8"))}


def llamar_llm(parsed, modelo, estructurado=False):
    import anthropic  # perezoso: solo si se usa de verdad
    cli = anthropic.Anthropic()
    system = [
        {"type": "text", "text": SISTEMA},
        {"type": "text", "text": _bloque_fijo(), "cache_control": {"type": "ephemeral"}},
    ]
    kwargs = dict(
        model=modelo, max_tokens=MAX_TOKENS, system=system,
        messages=[{"role": "user", "content": construir_mensaje_usuario(parsed)}],
    )
    if not PENSAR:
        kwargs["thinking"] = {"type": "disabled"}
    if estructurado:
        kwargs["output_config"] = {"format": {"type": "json_schema", "schema": _schema_salida()}}
    msg = cli.messages.create(**kwargs)
    return _extraer_json("".join(b.text for b in msg.content if b.type == "text"))


def normalizar(p, meta, modelo):
    p.setdefault("procedencia", {})
    p["procedencia"].update({
        "patient_id": str(uuid.uuid4()),
        "record_type": "real_extraido",
        "source_design": "casos_clinicos",
        "source_pmid": meta.get("pmid") or None,
        "source_pmcid": meta.get("pmcid") or None,
        "metodo": f"llm:{modelo}",
    })
    p.setdefault("especie", "humano")
    ec = p.get("estado_clinico", {}) or {}
    ec["comorbilidades"] = [c for c in (V.normalizar_comorbilidad(x) or x for x in ec.get("comorbilidades", [])) if c]
    p["estado_clinico"] = ec
    for f in (p.get("anestesia", {}) or {}).get("farmacos", []) or []:
        f["farmaco"] = V.normalizar_farmaco(f.get("farmaco", "")) or f.get("farmaco")
    # grupo_etario SIEMPRE derivado de la edad (no se fía de la etiqueta del modelo)
    d = p.get("demografia", {}) or {}
    if d.get("edad_anios") is not None:
        d["grupo_etario"] = R.grupo_etario(d["edad_anios"])
    p["demografia"] = d
    return p


def procesar(ruta, modelo, estructurado=False):
    parsed = jats.parsear(ruta)
    nh, _ = jats.pista_no_humano(parsed)
    if nh:
        return []  # filtro humanos
    registros = llamar_llm(parsed, modelo, estructurado)
    salida = []
    for p in registros:
        p = sanear(p)
        if p is None:
            continue
        if p.get("especie") == "no_humano":
            continue
        salida.append(normalizar(p, parsed["meta"], modelo))
    return salida


def main():
    import jsonschema
    ap = argparse.ArgumentParser()
    ap.add_argument("--carpeta", default=os.path.join(RAIZ, "data", "casos_clinicos", "texto_completo_xml"))
    ap.add_argument("--salida", default=os.path.join(RAIZ, "salida", "casos_extraidos.jsonl"))
    ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--pmcids", nargs="*")
    ap.add_argument("--modelo", default=MODELO_DEF)
    ap.add_argument("--estructurado", action="store_true",
                    help="usa structured outputs (EXPERIMENTAL: validar con la API)")
    args = ap.parse_args()

    sch = json.load(open(os.path.join(RAIZ, "esquema", "paciente.schema.json"), encoding="utf-8"))
    val = jsonschema.Draft202012Validator(sch)
    os.makedirs(os.path.dirname(args.salida), exist_ok=True)

    hechos = set()
    if os.path.exists(args.salida):
        for ln in open(args.salida, encoding="utf-8"):
            try:
                hechos.add(json.loads(ln)["procedencia"]["source_pmcid"])
            except Exception:
                pass

    if args.pmcids:
        ficheros = [os.path.join(args.carpeta, f"{p}.xml") for p in args.pmcids]
    else:
        ficheros = [os.path.join(args.carpeta, f) for f in sorted(os.listdir(args.carpeta))][: args.n * 3]

    n_ok = n_esq = 0
    with open(args.salida, "a", encoding="utf-8") as out:
        for ruta in ficheros:
            pmc = os.path.splitext(os.path.basename(ruta))[0]
            if pmc in hechos:
                continue
            try:
                for p in procesar(ruta, args.modelo, args.estructurado):
                    errs = sorted(val.iter_errors(p), key=lambda e: list(e.path))
                    if errs:
                        n_esq += 1
                        print(f"  {pmc}: {len(errs)} errores de esquema ({errs[0].message[:80]}); se omite", file=sys.stderr)
                        continue
                    p["_incidencias"] = R.revisar(p)
                    out.write(json.dumps(p, ensure_ascii=False) + "\n")
                    n_ok += 1
            except Exception as e:
                print(f"  {pmc}: fallo ({e})", file=sys.stderr)
            if n_ok >= args.n:
                break
    print(f"Extraídos {n_ok} pacientes -> {args.salida}  (descartados por esquema: {n_esq})")


if __name__ == "__main__":
    main()
