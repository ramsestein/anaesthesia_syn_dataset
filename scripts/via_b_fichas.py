# -*- coding: utf-8 -*-
"""Vía B (1/2 a escala) — EXTRACTOR DE FICHAS de cohortes/caso-control con LLM (Batch).

Lee el texto + TABLAS (sobre todo la Tabla 1 de características basales) de cada
estudio y produce una "ficha": los estadísticos agregados reportados en el formato
que consume via_b_sintetizar (continuas mediana/IQR o media/DE, categóricas sexo/ASA,
binarias de comorbilidades/procedimientos, constantes del estudio y correlaciones
latentes). Luego via_b_sintetizar genera pacientes sintéticos coherentes con la ficha.

Subcomandos (como via_a_batch): submit / poll / collect. Reanudable.
  .venv/Scripts/python.exe -I scripts/via_b_fichas.py submit --carpeta data/cohortes/texto_completo_xml --n 8
  .venv/Scripts/python.exe -I scripts/via_b_fichas.py poll   --estado salida/fichas_estado.json
  .venv/Scripts/python.exe -I scripts/via_b_fichas.py collect --estado salida/fichas_estado.json

collect escribe cada ficha en salida/fichas/<PMCID>.json (formato via_b_estadisticos).
"""
import argparse
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
import jats
import vocabularios as V
import via_a_casos as VA           # reuso _extraer_json, _a_num, MAX_TOKENS, PENSAR
import via_a_batch as BB           # reuso plumbing Batch: _cargar_env, _chunks, _guardar_estado, poll
import via_b_estadisticos as VBE   # guardar_ficha (formato que lee el sintetizador)

CARPETA_DEF = os.path.join(RAIZ, "data", "cohortes", "texto_completo_xml")
ESTADO_DEF = os.path.join(RAIZ, "salida", "fichas_estado.json")
FICHAS_DIR = os.path.join(RAIZ, "salida", "fichas")
CHUNK_DEF = 5000

CONT_OK = {"demografia.edad_anios", "demografia.imc", "demografia.peso_kg",
           "demografia.talla_cm", "cirugia.duracion_min", "intra_postop.estancia_dias"}

SISTEMA = """Eres epidemiólogo clínico experto en anestesiología. Recibes el texto y las
TABLAS de un estudio de cohortes o caso-control. Devuelves UNA ficha JSON con los
estadísticos AGREGADOS reportados (sobre todo de la Tabla 1 de características basales),
para generar después pacientes sintéticos coherentes con el estudio. Reglas:
- Devuelve SOLO un objeto JSON (la ficha). Nada de texto alrededor. No inventes cifras;
  si algo no se reporta, omítelo.
- "n": tamaño de la muestra analizada (entero).
- "poblacion": descripción breve (1 frase).
- "continuas": por variable canónica, {"mediana":x,"iqr":[q1,q3]} O {"media":x,"sd":s},
  con "min"/"max" plausibles y "decimales". Canónicas: demografia.edad_anios,
  demografia.imc, demografia.peso_kg, demografia.talla_cm, cirugia.duracion_min,
  intra_postop.estancia_dias.
- "categoricas": proporciones (0-1) que sumen ~1. demografia.sexo {"M":..,"F":..};
  estado_clinico.asa {"1":..,"2":..,"3":..,"4":..}.
- "binarias": prevalencias (0-1) de comorbilidades/procedimientos como
  "extra.<nombre>" en minúsculas_con_guiones. Para comorbilidades usa el vocabulario
  canónico dado (p.ej. extra.hipertension, extra.diabetes_mellitus).
- "constantes": valores fijos si son uniformes en todo el estudio
  (cirugia.especialidad, cirugia.procedimiento, anestesia.tecnica, y
  estado_clinico.comorbilidades como lista si el estudio es de una patología).
  "anestesia.tecnica" SOLO puede ser: general, neuroaxial, regional_periferico,
  sedacion, local, combinada, no_aplica o no_reportado (nada de texto libre).
- "correlaciones": lista de [[var_a, var_b], rho] latentes para dar coherencia. Si el
  estudio no las reporta, incluye por defecto, SOLO si existen esas variables:
  [["demografia.edad_anios","estado_clinico.asa"],0.3] y
  [["demografia.imc","estado_clinico.asa"],0.15]."""


def _render_tablas(parsed, max_chars=9000):
    piezas = []
    for t in parsed["tablas"]:
        cab = f"TABLA {t.get('label','')}: {t.get('caption','')}".strip()
        filas = "\n".join(" | ".join(c for c in fila) for fila in t["filas"][:60])
        piezas.append((cab + "\n" + filas).strip())
    return "\n\n".join(piezas)[:max_chars]


def construir_mensaje_usuario(parsed):
    cuerpo = jats.texto_cuerpo(parsed, max_chars=10000)
    tablas = _render_tablas(parsed)
    comorb = ", ".join(sorted(V.COMORBILIDADES))
    return (
        f"COMORBILIDADES canónicas (para las binarias): {comorb}\n\n"
        f"TÍTULO: {parsed['meta'].get('titulo','')}\n\n"
        f"TEXTO (métodos/resultados):\n{cuerpo}\n\n"
        f"TABLAS:\n{tablas}\n\n"
        "Devuelve el objeto JSON de la ficha."
    )


def _system():
    return [{"type": "text", "text": SISTEMA}]


def construir_requests(ficheros, modelo, hechos):
    reqs = 0
    out = []
    for ruta in ficheros:
        pmc = os.path.splitext(os.path.basename(ruta))[0]
        if pmc in hechos:
            continue
        try:
            parsed = jats.parsear(ruta)
        except Exception:
            continue
        params = {"model": modelo, "max_tokens": VA.MAX_TOKENS, "system": _system(),
                  "messages": [{"role": "user", "content": construir_mensaje_usuario(parsed)}]}
        if not VA.PENSAR:
            params["thinking"] = {"type": "disabled"}
        out.append({"custom_id": pmc, "params": params})
        reqs += 1
    return out, 0


# ---------- normalización/validación de la ficha que devuelve el LLM ----------
def _num(v):
    return VA._a_num(v) if not isinstance(v, (int, float)) or isinstance(v, bool) else v


def _norm_continua(spec):
    if not isinstance(spec, dict):
        return None
    d = {}
    centro_med = _num(spec.get("mediana"))
    centro_mea = _num(spec.get("media"))
    if centro_med is not None:
        d["mediana"] = centro_med
    elif centro_mea is not None:
        d["media"] = centro_mea
    else:
        return None
    iqr = spec.get("iqr")
    sd = _num(spec.get("sd"))
    if isinstance(iqr, list) and len(iqr) == 2 and _num(iqr[0]) is not None and _num(iqr[1]) is not None:
        d["iqr"] = [_num(iqr[0]), _num(iqr[1])]
    elif sd is not None and sd > 0:
        d["sd"] = sd
    else:
        return None  # sin dispersión no se puede muestrear
    for k in ("min", "max"):
        if _num(spec.get(k)) is not None:
            d[k] = _num(spec[k])
    d["decimales"] = int(spec.get("decimales", 1)) if _num(spec.get("decimales")) is not None else 1
    return d


def _norm_props(dic):
    """Proporciones 0-1 que suman 1 (renormaliza; descarta no numéricas)."""
    out = {}
    for k, v in (dic or {}).items():
        n = _num(v)
        if n is not None and n >= 0:
            out[str(k)] = n
    s = sum(out.values())
    if s <= 0:
        return None
    return {k: v / s for k, v in out.items()}


def normalizar_ficha(obj, meta, design):
    if not isinstance(obj, dict):
        return None
    n = _num(obj.get("n"))
    if n is None or n < 1:
        return None
    f = {"study_id": meta.get("pmcid") or meta.get("pmid") or "sin_id",
         "source_pmid": meta.get("pmid") or None, "source_pmcid": meta.get("pmcid") or None,
         "source_design": design, "n": int(n),
         "poblacion": str(obj.get("poblacion", ""))[:300]}

    cont = {}
    for k, spec in (obj.get("continuas") or {}).items():
        if k in CONT_OK:
            c = _norm_continua(spec)
            if c:
                cont[k] = c
    f["continuas"] = cont

    cat = {}
    for k in ("demografia.sexo", "estado_clinico.asa"):
        p = _norm_props((obj.get("categoricas") or {}).get(k))
        if p:
            cat[k] = p
    f["categoricas"] = cat

    bina = {}
    for k, v in (obj.get("binarias") or {}).items():
        nv = _num(v)
        if nv is not None and 0 <= nv <= 1:
            clave = k if k.startswith("extra.") else f"extra.{k}"
            bina[clave] = nv
    f["binarias"] = bina

    const = {}
    for k, v in (obj.get("constantes") or {}).items():
        if v not in (None, "", []):
            const[k] = v
    f["constantes"] = const

    # correlaciones: dict {(a,b):r} (formato que espera guardar_ficha), solo vars presentes
    presentes = set(cont) | set(cat)
    cors = {}
    for item in (obj.get("correlaciones") or []):
        try:
            (a, b), r = item[0], float(item[1])
            if a in presentes and b in presentes and -1 <= r <= 1:
                cors[(a, b)] = r
        except Exception:
            continue
    f["correlaciones"] = cors

    # usable si hay algo que muestrear
    if not cont and not cat and not bina:
        return None
    return f


def submit(args):
    BB._cargar_env()
    import anthropic
    cli = anthropic.Anthropic()
    hechos = {os.path.splitext(f)[0] for f in os.listdir(FICHAS_DIR)} if os.path.isdir(FICHAS_DIR) else set()
    ficheros = [os.path.join(args.carpeta, f) for f in sorted(os.listdir(args.carpeta)) if f.endswith(".xml")]
    ficheros = ficheros[: args.n] if args.n else ficheros
    print(f"Ficheros: {len(ficheros)} (fichas ya hechas: {len(hechos)}). Enviando por tandas de {args.chunk}...", flush=True)
    lotes, total = [], 0
    for i, grupo in enumerate(BB._chunks(ficheros, args.chunk), 1):
        reqs, _ = construir_requests(grupo, args.modelo, hechos)
        if not reqs:
            continue
        b = cli.messages.batches.create(requests=reqs)
        lotes.append({"id": b.id, "n": len(reqs), "status": b.processing_status, "collected": False})
        total += len(reqs)
        BB._guardar_estado(args.estado, {"modelo": args.modelo, "carpeta": args.carpeta,
                                         "design": args.design, "chunk": args.chunk, "lotes": lotes})
        print(f"  tanda {i}: lote {b.id} ({len(reqs)} peticiones) [acum {total}]", flush=True)
    print(f"Enviadas {total} peticiones en {len(lotes)} lotes. Estado en {args.estado}.", flush=True)


def collect(args):
    BB._cargar_env()
    import anthropic
    cli = anthropic.Anthropic()
    estado = json.load(open(args.estado, encoding="utf-8"))
    carpeta = estado.get("carpeta", args.carpeta)
    design = estado.get("design", args.design)
    os.makedirs(FICHAS_DIR, exist_ok=True)
    from collections import Counter
    uso = Counter()
    n_ok = n_mal = n_err = 0
    for b in estado["lotes"]:
        if b.get("collected"):
            continue
        info = cli.messages.batches.retrieve(b["id"])
        if info.processing_status != "ended":
            print(f"  {b['id']}: aún {info.processing_status}; se omite")
            continue
        for entry in cli.messages.batches.results(b["id"]):
            pmc = entry.custom_id
            if entry.result.type != "succeeded":
                n_err += 1
                continue
            u = entry.result.message.usage
            uso["in"] += getattr(u, "input_tokens", 0) or 0
            uso["out"] += getattr(u, "output_tokens", 0) or 0
            uso["cache_read"] += getattr(u, "cache_read_input_tokens", 0) or 0
            texto = "".join(bl.text for bl in entry.result.message.content if bl.type == "text")
            objs = VA._extraer_json(texto)  # devuelve lista; la ficha es 1 objeto
            obj = objs[0] if objs else None
            try:
                meta = jats.parsear(os.path.join(carpeta, f"{pmc}.xml"))["meta"]
            except Exception:
                meta = {"pmcid": pmc, "pmid": None}
            ficha = normalizar_ficha(obj, meta, design) if obj else None
            if not ficha:
                n_mal += 1
                continue
            VBE.guardar_ficha(ficha, FICHAS_DIR)
            n_ok += 1
        b["collected"] = True
        BB._guardar_estado(args.estado, estado)
    base = (uso["in"] * 0.10 + uso["cache_read"] * 0.01 + uso["out"] * 0.50) / 1e6
    print(f"Fichas OK: {n_ok}  (inservibles: {n_mal}, resultados fallidos: {n_err}) -> {FICHAS_DIR}")
    print(f"Tokens in={uso['in']} cache_read={uso['cache_read']} out={uso['out']} | coste ~${base:.4f} estándar, ~${base/2:.4f} Batch")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nombre in ("submit", "poll", "collect"):
        s = sub.add_parser(nombre)
        s.add_argument("--carpeta", default=CARPETA_DEF)
        s.add_argument("--estado", default=ESTADO_DEF)
        s.add_argument("--modelo", default=VA.MODELO_DEF)
        s.add_argument("--design", default="cohortes")
        if nombre == "submit":
            s.add_argument("--n", type=int, default=None)
            s.add_argument("--chunk", type=int, default=CHUNK_DEF)
    args = ap.parse_args()
    if args.cmd == "poll":
        BB.poll(args)
    else:
        {"submit": submit, "collect": collect}[args.cmd](args)


if __name__ == "__main__":
    main()
