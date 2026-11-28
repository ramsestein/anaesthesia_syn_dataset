# -*- coding: utf-8 -*-
"""Vía A a ESCALA con la Message Batches API (asíncrona, -50% de coste).

Para 41k casos, lanzar llamadas de una en una es inviable. La Batch API procesa
hasta 100.000 peticiones por lote server-side, a mitad de precio, sin pelearse con
el rate limit. Flujo en tres pasos (reanudables):

  submit  : construye las peticiones (reusa el prompt/esquema de via_a_casos,
            pre-filtra no-humanos), las trocea en lotes y los envía. Guarda el
            estado (ids de lote) en salida/batch_estado.json.
  poll    : consulta el estado de cada lote (processing/ended + recuentos).
  collect : de los lotes 'ended', descarga resultados, SANEA + valida + normaliza
            y los añade al JSONL (salta PMCIDs ya escritos -> idempotente).

Uso (la clave puede venir del entorno o de .env como CLAUDE_API_KEY, ver _cargar_env):
  .venv/Scripts/python.exe -I src/via_a_batch.py submit  --n 41241 --chunk 5000
  .venv/Scripts/python.exe -I src/via_a_batch.py poll
  .venv/Scripts/python.exe -I src/via_a_batch.py collect

Requiere `pip install anthropic`. No se puede validar del todo sin gastar; el
circuito de parseo/saneo/validación es el mismo que ya se probó en via_a_casos.
"""
import argparse
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
import jats
import reglas_plausibilidad as R
import via_a_casos as VA

CARPETA_DEF = os.path.join(RAIZ, "data", "casos_clinicos", "texto_completo_xml")
SALIDA_DEF = os.path.join(RAIZ, "salida", "casos_extraidos.jsonl")
ESTADO_DEF = os.path.join(RAIZ, "salida", "batch_estado.json")
CHUNK_DEF = 5000  # ~100 MB/lote con prompts de ~20 KB (límite: 100k peticiones / 256 MB)


def _cargar_env():
    """Carga .env si existe y mapea CLAUDE_API_KEY -> ANTHROPIC_API_KEY."""
    env = os.path.join(RAIZ, ".env")
    if os.path.exists(env):
        for ln in open(env, encoding="utf-8"):
            s = ln.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    if not os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("CLAUDE_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = os.environ["CLAUDE_API_KEY"]


def _system():
    return [
        {"type": "text", "text": VA.SISTEMA},
        {"type": "text", "text": VA._bloque_fijo(), "cache_control": {"type": "ephemeral"}},
    ]


def _pmcids_hechos(salida):
    hechos = set()
    if os.path.exists(salida):
        for ln in open(salida, encoding="utf-8"):
            try:
                hechos.add(json.loads(ln)["procedencia"]["source_pmcid"])
            except Exception:
                pass
    return hechos


def construir_requests(ficheros, modelo, hechos):
    """Una petición por XML (custom_id = PMCID). Pre-filtra no-humanos y ya hechos."""
    reqs, saltados_nh = [], 0
    for ruta in ficheros:
        pmc = os.path.splitext(os.path.basename(ruta))[0]
        if pmc in hechos:
            continue
        try:
            parsed = jats.parsear(ruta)
        except Exception:
            continue
        nh, _ = jats.pista_no_humano(parsed)
        if nh:
            saltados_nh += 1
            continue
        params = {
            "model": modelo,
            "max_tokens": VA.MAX_TOKENS,
            "system": _system(),
            "messages": [{"role": "user", "content": VA.construir_mensaje_usuario(parsed)}],
        }
        if not VA.PENSAR:  # mismo criterio que via_a_casos: sin 'thinking' en extracción
            params["thinking"] = {"type": "disabled"}
        reqs.append({"custom_id": pmc, "params": params})  # custom_id ^[a-zA-Z0-9_-]{1,64}$
    return reqs, saltados_nh


def _chunks(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i + n]


def _guardar_estado(ruta, estado):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=2)


def submit(args):
    _cargar_env()
    import anthropic
    cli = anthropic.Anthropic()
    hechos = _pmcids_hechos(args.salida)
    ficheros = [os.path.join(args.carpeta, f) for f in sorted(os.listdir(args.carpeta)) if f.endswith(".xml")]
    ficheros = ficheros[: args.n] if args.n else ficheros
    print(f"Ficheros a considerar: {len(ficheros)} (ya hechos: {len(hechos)}). "
          f"Construyendo+enviando por tandas de {args.chunk} (memoria acotada)...", flush=True)
    lotes = []
    total_reqs = total_nh = 0
    # Troceamos la LISTA DE FICHEROS (no construimos 41k peticiones de golpe): por
    # cada tanda parseamos, construimos sus peticiones, enviamos el lote y liberamos.
    for i, grupo_f in enumerate(_chunks(ficheros, args.chunk), 1):
        reqs, nh = construir_requests(grupo_f, args.modelo, hechos)
        total_nh += nh
        if not reqs:
            continue
        b = cli.messages.batches.create(requests=reqs)
        lotes.append({"id": b.id, "n": len(reqs), "status": b.processing_status, "collected": False})
        total_reqs += len(reqs)
        _guardar_estado(args.estado, {"modelo": args.modelo, "carpeta": args.carpeta,
                                      "salida": args.salida, "chunk": args.chunk, "lotes": lotes})
        print(f"  tanda {i}: lote {b.id}  ({len(reqs)} peticiones)  [acumulado {total_reqs}]", flush=True)
    if not lotes:
        print("Nada que enviar.")
        return
    print(f"Enviadas {total_reqs} peticiones en {len(lotes)} lotes "
          f"(no-humanos pre-filtrados: {total_nh}). Estado en {args.estado}.", flush=True)


def poll(args):
    _cargar_env()
    import anthropic
    cli = anthropic.Anthropic()
    estado = json.load(open(args.estado, encoding="utf-8"))
    tot = {"processing": 0, "succeeded": 0, "errored": 0, "canceled": 0, "expired": 0}
    endeds = 0
    for b in estado["lotes"]:
        info = cli.messages.batches.retrieve(b["id"])
        b["status"] = info.processing_status
        c = info.request_counts
        for k in tot:
            tot[k] += getattr(c, k, 0)
        endeds += (info.processing_status == "ended")
        print(f"  {b['id']}  {info.processing_status:12}  ok={c.succeeded} err={c.errored} proc={c.processing}")
    _guardar_estado(args.estado, estado)
    print(f"Lotes terminados: {endeds}/{len(estado['lotes'])}  | totales {tot}")
    if endeds == len(estado["lotes"]):
        print("Todos listos -> ejecuta 'collect'.")


def collect(args):
    _cargar_env()
    import anthropic
    import jsonschema
    cli = anthropic.Anthropic()
    estado = json.load(open(args.estado, encoding="utf-8"))
    salida = estado.get("salida", args.salida)
    carpeta = estado.get("carpeta", args.carpeta)
    modelo = estado.get("modelo", args.modelo)
    sch = json.load(open(os.path.join(RAIZ, "esquema", "paciente.schema.json"), encoding="utf-8"))
    val = jsonschema.Draft202012Validator(sch)
    hechos = _pmcids_hechos(salida)

    from collections import Counter
    uso = Counter()  # tokens reales para el coste exacto
    n_ok = n_esq = n_err = 0
    with open(salida, "a", encoding="utf-8") as out:
        for b in estado["lotes"]:
            if b.get("collected"):
                continue
            info = cli.messages.batches.retrieve(b["id"])
            if info.processing_status != "ended":
                print(f"  {b['id']}: aún {info.processing_status}; se omite")
                continue
            for entry in cli.messages.batches.results(b["id"]):
                pmc = entry.custom_id
                if pmc in hechos:
                    continue
                if entry.result.type != "succeeded":
                    n_err += 1
                    continue
                u = entry.result.message.usage
                uso["in"] += getattr(u, "input_tokens", 0) or 0
                uso["out"] += getattr(u, "output_tokens", 0) or 0
                uso["cache_read"] += getattr(u, "cache_read_input_tokens", 0) or 0
                uso["cache_write"] += getattr(u, "cache_creation_input_tokens", 0) or 0
                texto = "".join(bl.text for bl in entry.result.message.content if bl.type == "text")
                registros = VA._extraer_json(texto)
                try:
                    meta = jats.parsear(os.path.join(carpeta, f"{pmc}.xml"))["meta"]
                except Exception:
                    meta = {"pmcid": pmc, "pmid": None}
                for p in registros:
                    p = VA.sanear(p)
                    if p is None or p.get("especie") == "no_humano":
                        continue
                    p = VA.normalizar(p, meta, modelo)
                    if sorted(val.iter_errors(p), key=lambda e: list(e.path)):
                        n_esq += 1
                        continue
                    p["_incidencias"] = R.revisar(p)
                    out.write(json.dumps(p, ensure_ascii=False) + "\n")
                    n_ok += 1
            b["collected"] = True
            _guardar_estado(args.estado, estado)
    # coste real (Haiku 5.5 $/1M: in 0.10, out 0.50, cache-write 0.125, cache-read 0.01); Batch aplica -50%
    base = (uso["in"] * 0.10 + uso["cache_write"] * 0.125 + uso["cache_read"] * 0.01 + uso["out"] * 0.50) / 1e6
    print(f"Recogidos {n_ok} pacientes -> {salida}  (descartes esquema: {n_esq}, resultados fallidos: {n_err})")
    print(f"Tokens: in={uso['in']} cache_read={uso['cache_read']} cache_write={uso['cache_write']} out={uso['out']}")
    print(f"Coste estándar ~${base:.4f}  |  con Batch -50% ~${base/2:.4f}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for nombre in ("submit", "poll", "collect"):
        s = sub.add_parser(nombre)
        s.add_argument("--carpeta", default=CARPETA_DEF)
        s.add_argument("--salida", default=SALIDA_DEF)
        s.add_argument("--estado", default=ESTADO_DEF)
        s.add_argument("--modelo", default=VA.MODELO_DEF)
        if nombre == "submit":
            s.add_argument("--n", type=int, default=None, help="máx. ficheros a considerar (None = todos)")
            s.add_argument("--chunk", type=int, default=CHUNK_DEF)
    args = ap.parse_args()
    {"submit": submit, "poll": poll, "collect": collect}[args.cmd](args)


if __name__ == "__main__":
    main()
