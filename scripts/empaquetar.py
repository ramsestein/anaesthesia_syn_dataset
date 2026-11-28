# -*- coding: utf-8 -*-
"""Agrupa pacientes (Vía A + Vía B), mide cobertura GLOBAL y selecciona columnas.

Regla acordada: se conservan las variables normalizadas con cobertura > 20% sobre
TODOS los pacientes juntos (extraídos + sintéticos), más siempre las del núcleo.
Escribe el dataset final a Parquet y SQLite y un resumen de cobertura.
"""
import argparse
import json
import os
import sqlite3
import sys

import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
import catalogo_variables as cat

UMBRAL = 0.20
PROC = ["patient_id", "record_type", "source_design", "source_pmid", "source_pmcid", "source_study_id"]


def cargar(*rutas):
    ps = []
    for ruta in rutas:
        if os.path.exists(ruta):
            ps += [json.loads(l) for l in open(ruta, encoding="utf-8")]
    return ps


def valor_tabla(v):
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False) if v else None
    return v


def fila(p, columnas):
    r = {k: p.get("procedencia", {}).get(k) for k in PROC}
    r["especie"] = p.get("especie")
    plano = cat.aplanar(p)
    for c in columnas:
        r[c] = valor_tabla(plano.get(c))
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--casos", default=os.path.join(RAIZ, "salida", "pilot_casos.jsonl"))
    ap.add_argument("--sinteticos", default=os.path.join(RAIZ, "salida", "pilot_sinteticos.jsonl"))
    ap.add_argument("--salida", default=os.path.join(RAIZ, "salida"))
    args = ap.parse_args()

    pacientes = cargar(args.casos, args.sinteticos)
    cob = cat.cobertura(pacientes)  # {clave: fraccion}
    seleccion = sorted(set(cat.NUCLEO) | {k for k, v in cob.items() if v > UMBRAL})
    # orden: primero por cobertura desc para el informe
    cob_orden = sorted(((cob.get(k, 0.0), k) for k in seleccion), reverse=True)

    df = pd.DataFrame(fila(p, seleccion) for p in pacientes)

    os.makedirs(args.salida, exist_ok=True)
    pq = os.path.join(args.salida, "pacientes.parquet")
    df.to_parquet(pq, index=False)
    db = os.path.join(args.salida, "pacientes.sqlite")
    con = sqlite3.connect(db)
    df.to_sql("pacientes", con, if_exists="replace", index=False)
    con.close()

    # resumen de cobertura
    resumen = {
        "n_total": len(pacientes),
        "n_real_extraido": sum(1 for p in pacientes if p["procedencia"]["record_type"] == "real_extraido"),
        "n_sintetico": sum(1 for p in pacientes if p["procedencia"]["record_type"] == "sintetico"),
        "umbral": UMBRAL,
        "n_columnas_seleccionadas": len(seleccion),
        "cobertura": {k: round(v, 3) for v, k in cob_orden},
        "descartadas_bajo_umbral": {k: round(v, 3) for k, v in sorted(cob.items(), key=lambda x: -x[1])
                                     if v <= UMBRAL and k not in cat.NUCLEO},
    }
    with open(os.path.join(args.salida, "cobertura.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)

    print(f"Pacientes: {resumen['n_total']} (reales {resumen['n_real_extraido']}, sintéticos {resumen['n_sintetico']})")
    print(f"Columnas seleccionadas (>{int(UMBRAL*100)}% o núcleo): {len(seleccion)}")
    print(f"Parquet: {pq}\nSQLite:  {db}")
    print("Top cobertura:")
    for v, k in cob_orden[:18]:
        print(f"  {v*100:5.1f}%  {k}")


if __name__ == "__main__":
    main()
