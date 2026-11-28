# -*- coding: utf-8 -*-
"""Reempaquetado NORMALIZADO del dataset (solo parquet).

Diferencias con empaquetar_stream.py:
  - Las claves de variables_extra se mapean a conceptos canónicos (normalizar_extra)
    fusionando sinónimos y combinando sus valores por paciente.
  - Umbral de inclusión bajo (por defecto 0.1%): entra todo lo presente en >=~20k.
  - Se añade la columna `variables_extra_json` con la bolsa ORIGINAL completa (nada
    se pierde: el detalle fino queda consultable ahí).
  - NO se genera SQLite; solo pacientes.parquet + cobertura_norm.json.

Uso:
  .venv/Scripts/python.exe -I src/empaquetar_norm.py \
      --casos salida/casos_extraidos_geo.jsonl --sinteticos salida/sinteticos.jsonl \
      --salida dataset --umbral 0.001
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict

import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import catalogo_variables as cat
import normalizar_extra as NE

UMBRAL = 0.001
LOTE = 100_000
PROC = ["patient_id", "record_type", "source_design", "source_country",
        "source_pmid", "source_pmcid", "source_study_id"]
PROC_INT = ["source_year"]

SI = {"si", "sí", "true", "1", "yes", "y", "positivo", "presente", "verdadero", "+"}
NO = {"no", "false", "0", "negativo", "ausente", "falso", "-"}


def interp(v):
    """(tipo, valor) de un valor crudo de variables_extra; (None,None) si ausente."""
    if v is None:
        return (None, None)
    if isinstance(v, bool):
        return ("bool", v)
    if isinstance(v, (int, float)):
        return ("num", float(v))
    if isinstance(v, list):
        return ("bool", True) if len(v) > 0 else (None, None)
    if isinstance(v, str):
        s = v.strip().lower()
        if s in ("", "no_reportado", "no_aplica", "nan", "none"):
            return (None, None)
        if s in SI:
            return ("bool", True)
        if s in NO:
            return ("bool", False)
        try:
            return ("num", float(s.replace(",", ".")))
        except ValueError:
            return ("str", v.strip())
    return (None, None)


def merge_extras(ve):
    """dict crudo variables_extra -> dict canon -> (tipo, valor) combinado por paciente."""
    if not ve:
        return {}
    acc = defaultdict(list)
    for rk, val in ve.items():
        canon = NE.canonizar(rk)
        if canon is None:
            continue
        t, x = interp(val)
        if t is not None:
            acc[canon].append((t, x))
    out = {}
    for canon, items in acc.items():
        nums = [x for t, x in items if t == "num"]
        bools = [x for t, x in items if t == "bool"]
        strs = [x for t, x in items if t == "str"]
        if nums:
            out[canon] = ("num", sum(nums) / len(nums))
        elif bools:
            out[canon] = ("bool", any(bools))
        else:
            out[canon] = ("str", strs[0])
    return out


def _valor_tabla(v):
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False) if v else None
    return v


def _clasif(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, (int, float)):
        return "num"
    return "str"


def _lineas(*rutas, limite=None):
    n = 0
    for ruta in rutas:
        if not os.path.exists(ruta):
            continue
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if linea:
                    yield json.loads(linea)
                    n += 1
                    if limite and n >= limite:
                        return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", default=os.path.join(RAIZ, "salida", "casos_extraidos_geo.jsonl"))
    ap.add_argument("--sinteticos", default=os.path.join(RAIZ, "salida", "sinteticos.jsonl"))
    ap.add_argument("--salida", default=os.path.join(RAIZ, "dataset"))
    ap.add_argument("--umbral", type=float, default=UMBRAL)
    ap.add_argument("--lote", type=int, default=LOTE)
    ap.add_argument("--limite", type=int, default=None, help="procesar solo N primeras filas (smoke test)")
    args = ap.parse_args()

    # ---------- Pasada 1: cobertura (core + canónicos) + voto de tipos ----------
    n_total = n_real = n_sint = 0
    pres_core = Counter(); votos_core = defaultdict(Counter)
    pres_ex = Counter(); votos_ex = defaultdict(Counter)
    for p in _lineas(args.casos, args.sinteticos, limite=args.limite):
        n_total += 1
        rt = p.get("procedencia", {}).get("record_type")
        if rt == "real_extraido":
            n_real += 1
        elif rt == "sintetico":
            n_sint += 1
        for k, v in cat.aplanar(p, incluir_extra=False).items():
            if cat._presente(v):
                pres_core[k] += 1
                votos_core[k][_clasif(_valor_tabla(v))] += 1
        for canon, (t, x) in merge_extras(p.get("variables_extra") or {}).items():
            pres_ex[canon] += 1
            votos_ex[canon][t] += 1
    if n_total == 0:
        print("No hay pacientes.", file=sys.stderr); sys.exit(1)

    cob_core = {k: pres_core[k] / n_total for k in pres_core}
    cob_ex = {k: pres_ex[k] / n_total for k in pres_ex}
    sel_core = sorted(set(cat.NUCLEO) | {k for k, v in cob_core.items() if v > args.umbral})
    sel_ex = sorted(k for k, v in cob_ex.items() if v > args.umbral)

    _PRIO = {"num": 0, "bool": 1, "str": 2}

    def tipo_de(votos, k):
        c = votos.get(k)
        if not c:
            return "str"
        return min(c, key=lambda t: (-c[t], _PRIO[t]))  # mayoría; empate: num>bool>str
    tipos_core = {k: tipo_de(votos_core, k) for k in sel_core}
    tipos_ex = {k: tipo_de(votos_ex, k) for k in sel_ex}

    pa_t = {"num": pa.float64(), "bool": pa.bool_(), "str": pa.string()}
    campos = [(c, pa.string()) for c in PROC] + [("source_year", pa.int64()), ("especie", pa.string())]
    campos += [(c, pa_t[tipos_core[c]]) for c in sel_core]
    campos += [("extra." + c, pa_t[tipos_ex[c]]) for c in sel_ex]
    campos += [("variables_extra_json", pa.string())]
    columnas = [c for c, _ in campos]
    schema = pa.schema(campos)

    os.makedirs(args.salida, exist_ok=True)
    pq_path = os.path.join(args.salida, "pacientes.parquet")
    writer = pq.ParquetWriter(pq_path, schema)

    def celda_core(k, raw):
        v = _valor_tabla(raw)
        if v is None:
            return None
        t = tipos_core[k]
        if t == "num":
            try:
                return float(v)
            except (TypeError, ValueError):
                return None
        if t == "bool":
            return bool(v)
        return v if isinstance(v, str) else str(v)

    def celda_ex(k, merged):
        if k not in merged:
            return None
        t_val, x = merged[k]
        t = tipos_ex[k]
        if t == "num":
            return float(x) if t_val == "num" else (1.0 if x else 0.0) if t_val == "bool" else None
        if t == "bool":
            return bool(x) if t_val == "bool" else (x != 0 if t_val == "num" else True)
        return x if isinstance(x, str) else str(x)

    buf = {c: [] for c in columnas}
    escritos = 0

    def volcar():
        if not buf[columnas[0]]:
            return
        tabla = pa.table({c: pa.array(buf[c], type=dict(campos)[c]) for c in columnas}, schema=schema)
        writer.write_table(tabla)
        for c in columnas:
            buf[c].clear()

    # ---------- Pasada 2: escritura ----------
    for p in _lineas(args.casos, args.sinteticos, limite=args.limite):
        proc = p.get("procedencia", {})
        plano = cat.aplanar(p, incluir_extra=False)
        merged = merge_extras(p.get("variables_extra") or {})
        fila = {}
        for c in PROC:
            fila[c] = proc.get(c)
        sy = proc.get("source_year")
        try:
            fila["source_year"] = int(sy) if sy is not None and str(sy) != "" else None
        except (TypeError, ValueError):
            fila["source_year"] = None
        fila["especie"] = p.get("especie")
        for c in sel_core:
            fila[c] = celda_core(c, plano.get(c))
        for c in sel_ex:
            fila["extra." + c] = celda_ex(c, merged)
        ve = p.get("variables_extra") or {}
        fila["variables_extra_json"] = json.dumps(ve, ensure_ascii=False) if ve else None
        for c in columnas:
            buf[c].append(fila[c])
        escritos += 1
        if escritos % args.lote == 0:
            volcar()
            print(f"  escritos {escritos}...", flush=True)
    volcar()
    writer.close()

    cob_all = {**{k: cob_core[k] for k in sel_core}, **{"extra." + k: cob_ex[k] for k in sel_ex}}
    cob_orden = sorted(cob_all.items(), key=lambda kv: -kv[1])
    resumen = {
        "n_total": n_total, "n_real_extraido": n_real, "n_sintetico": n_sint,
        "umbral": args.umbral, "normalizado": True,
        "n_columnas_datos": len(sel_core) + len(sel_ex),
        "n_columnas_core": len(sel_core), "n_columnas_extra": len(sel_ex),
        "cobertura": {k: round(v, 5) for k, v in cob_orden},
    }
    with open(os.path.join(args.salida, "cobertura_norm.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)

    print(f"Pacientes: {n_total} (reales {n_real}, sintéticos {n_sint})")
    print(f"Columnas datos: {len(sel_core)} core + {len(sel_ex)} extra (normalizadas) + JSON bag")
    print(f"Parquet: {pq_path}")
    print("Top 25 cobertura:")
    for k, v in cob_orden[:25]:
        print(f"  {v*100:6.2f}%  {k}")


if __name__ == "__main__":
    main()
