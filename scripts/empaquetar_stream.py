# -*- coding: utf-8 -*-
"""Empaquetado GLOBAL a prueba de memoria (streaming) para 1M+ pacientes.

Equivale a empaquetar.py pero sin cargar todo en RAM:
  - Pasada 1: recorre casos + sintéticos, mide cobertura GLOBAL por variable y
    vota el tipo de cada columna. Selecciona NUCLEO ∪ {cobertura > umbral}.
  - Pasada 2: recorre otra vez y escribe Parquet (pyarrow, por lotes) y SQLite
    (executemany, por lotes). Memoria acotada por LOTE filas.

Uso:
  .venv/Scripts/python.exe -I src/empaquetar_stream.py \
      --casos salida/casos_extraidos.jsonl --sinteticos salida/sinteticos.jsonl --salida salida
"""
import argparse
import json
import os
import sqlite3
import sys
from collections import Counter, defaultdict

import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
import catalogo_variables as cat

UMBRAL = 0.20
LOTE = 100_000
# columnas de procedencia para subseleccionar cortes (todas texto)
PROC = ["patient_id", "record_type", "source_design", "source_country",
        "source_pmid", "source_pmcid", "source_study_id"]
PROC_INT = ["source_year"]  # entero (para cortes temporales por rango)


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


def _lineas(*rutas):
    for ruta in rutas:
        if not os.path.exists(ruta):
            continue
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if linea:
                    yield json.loads(linea)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", default=os.path.join(RAIZ, "salida", "casos_extraidos.jsonl"))
    ap.add_argument("--sinteticos", default=os.path.join(RAIZ, "salida", "sinteticos.jsonl"))
    ap.add_argument("--salida", default=os.path.join(RAIZ, "salida"))
    ap.add_argument("--umbral", type=float, default=UMBRAL)
    ap.add_argument("--lote", type=int, default=LOTE)
    args = ap.parse_args()

    # ---------- Pasada 1: cobertura global + voto de tipos ----------
    n_total = n_real = n_sint = 0
    pres = Counter()
    votos = defaultdict(set)
    for p in _lineas(args.casos, args.sinteticos):
        n_total += 1
        rt = p.get("procedencia", {}).get("record_type")
        if rt == "real_extraido":
            n_real += 1
        elif rt == "sintetico":
            n_sint += 1
        for k, v in cat.aplanar(p).items():
            if cat._presente(v):
                pres[k] += 1
                votos[k].add(_clasif(_valor_tabla(v)))
    if n_total == 0:
        print("No hay pacientes.", file=sys.stderr)
        sys.exit(1)

    cob = {k: pres[k] / n_total for k in pres}
    seleccion = sorted(set(cat.NUCLEO) | {k for k, v in cob.items() if v > args.umbral})
    columnas = PROC + PROC_INT + ["especie"] + seleccion

    def tipo_col(k):
        vs = votos.get(k, set())
        if vs == {"num"}:
            return "num"
        if vs == {"bool"}:
            return "bool"
        return "str"
    tipos = {k: tipo_col(k) for k in seleccion}

    # esquema pyarrow + DDL sqlite
    pa_tipos = {"num": pa.float64(), "bool": pa.bool_(), "str": pa.string()}
    sql_tipos = {"num": "REAL", "bool": "INTEGER", "str": "TEXT"}
    campos = [(c, pa.string()) for c in PROC] + [("source_year", pa.int64()), ("especie", pa.string())]
    campos += [(c, pa_tipos[tipos[c]]) for c in seleccion]
    schema = pa.schema(campos)
    ddl = ", ".join([f'"{c}" TEXT' for c in PROC] + ['"source_year" INTEGER', '"especie" TEXT']
                    + [f'"{c}" {sql_tipos[tipos[c]]}' for c in seleccion])

    os.makedirs(args.salida, exist_ok=True)
    pq_path = os.path.join(args.salida, "pacientes.parquet")
    db_path = os.path.join(args.salida, "pacientes.sqlite")
    writer = pq.ParquetWriter(pq_path, schema)
    con = sqlite3.connect(db_path)
    con.execute("DROP TABLE IF EXISTS pacientes")
    con.execute(f"CREATE TABLE pacientes ({ddl})")
    placeholders = ", ".join(["?"] * len(columnas))
    insert = f'INSERT INTO pacientes VALUES ({placeholders})'

    def celda(k, raw):
        v = _valor_tabla(raw)
        if v is None:
            return None
        t = tipos[k]
        if t == "num":
            try:
                return float(v)
            except (TypeError, ValueError):
                return None
        if t == "bool":
            return bool(v)
        return v if isinstance(v, str) else str(v)

    # ---------- Pasada 2: escritura por lotes ----------
    buf_cols = {c: [] for c in columnas}
    buf_sql = []
    escritos = 0

    def volcar():
        nonlocal buf_sql
        if not buf_cols[columnas[0]]:
            return
        tabla = pa.table({c: pa.array(buf_cols[c], type=dict(campos)[c]) for c in columnas}, schema=schema)
        writer.write_table(tabla)
        con.executemany(insert, buf_sql)
        con.commit()
        for c in columnas:
            buf_cols[c].clear()
        buf_sql = []

    for p in _lineas(args.casos, args.sinteticos):
        proc = p.get("procedencia", {})
        plano = cat.aplanar(p)
        fila = {}
        for c in PROC:
            fila[c] = proc.get(c)
        sy = proc.get("source_year")
        try:
            fila["source_year"] = int(sy) if sy is not None and str(sy) != "" else None
        except (TypeError, ValueError):
            fila["source_year"] = None
        fila["especie"] = p.get("especie")
        for c in seleccion:
            fila[c] = celda(c, plano.get(c))
        for c in columnas:
            buf_cols[c].append(fila[c])
        buf_sql.append(tuple(fila[c] for c in columnas))
        escritos += 1
        if escritos % args.lote == 0:
            volcar()
            print(f"  escritos {escritos}...", flush=True)
    volcar()
    writer.close()
    con.close()

    # ---------- resumen de cobertura ----------
    cob_orden = sorted(((cob.get(k, 0.0), k) for k in seleccion), reverse=True)
    resumen = {
        "n_total": n_total, "n_real_extraido": n_real, "n_sintetico": n_sint,
        "umbral": args.umbral, "n_columnas_seleccionadas": len(seleccion),
        "cobertura": {k: round(v, 4) for v, k in cob_orden},
        "descartadas_bajo_umbral": {k: round(v, 4) for k, v in sorted(cob.items(), key=lambda x: -x[1])
                                     if v <= args.umbral and k not in cat.NUCLEO},
    }
    with open(os.path.join(args.salida, "cobertura.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)

    print(f"Pacientes: {n_total} (reales {n_real}, sintéticos {n_sint})")
    print(f"Columnas seleccionadas (>{int(args.umbral*100)}% o núcleo): {len(seleccion)}")
    print(f"Parquet: {pq_path}\nSQLite:  {db_path}")
    print("Top cobertura:")
    for v, k in cob_orden[:20]:
        print(f"  {v*100:5.1f}%  {k}")


if __name__ == "__main__":
    main()
