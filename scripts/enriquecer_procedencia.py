# -*- coding: utf-8 -*-
"""Enriquece procedencia con país/año (desde geo_lookup.json) y corrige source_design.

- fichas: en salida/fichas/, añade pais/anio y arregla source_design inválido
  ('caso_control' -> 'casos_control'). El sintetizador copia pais/anio a cada paciente.
- reales: casos_extraidos.jsonl -> casos_extraidos_geo.jsonl añadiendo a procedencia
  source_country/source_year (los reales ya traen source_design válido 'casos_clinicos').

Uso:
  .venv/Scripts/python.exe -I src/enriquecer_procedencia.py --modo ambos
"""
import argparse
import glob
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
import via_b_estadisticos as VBE

LOOKUP = os.path.join(RAIZ, "salida", "geo_lookup.json")
FICHAS_DIR = os.path.join(RAIZ, "salida", "fichas")
CASOS = os.path.join(RAIZ, "salida", "casos_extraidos.jsonl")
CASOS_GEO = os.path.join(RAIZ, "salida", "casos_extraidos_geo.jsonl")
DESIGN_FIX = {"caso_control": "casos_control", "casos-control": "casos_control",
              "caso-control": "casos_control"}


def cargar_lookup():
    return json.load(open(LOOKUP, encoding="utf-8"))


def enriquecer_fichas(lookup):
    n = fixed = con_pais = con_anio = 0
    for ruta in glob.glob(os.path.join(FICHAS_DIR, "*.json")):
        pmc = os.path.splitext(os.path.basename(ruta))[0]
        try:
            d = VBE.cargar_ficha(ruta)
        except Exception:
            continue
        sd = d.get("source_design")
        if sd in DESIGN_FIX:
            d["source_design"] = DESIGN_FIX[sd]
            fixed += 1
        geo = lookup.get(pmc) or lookup.get(d.get("source_pmcid") or "") or {}
        d["pais"] = geo.get("pais")
        anio = geo.get("anio")
        d["anio"] = int(anio) if isinstance(anio, (int, float)) else None
        con_pais += d["pais"] is not None
        con_anio += d["anio"] is not None
        VBE.guardar_ficha(d, FICHAS_DIR)
        n += 1
        if n % 10000 == 0:
            print(f"  fichas {n}...", flush=True)
    print(f"Fichas enriquecidas: {n} | source_design corregido: {fixed} | "
          f"con país: {con_pais} ({100*con_pais/max(n,1):.1f}%) | con año: {con_anio}", flush=True)


def enriquecer_reales(lookup):
    n = con_pais = con_anio = sin_pmcid = 0
    with open(CASOS, encoding="utf-8") as f, open(CASOS_GEO, "w", encoding="utf-8") as out:
        for linea in f:
            linea = linea.strip()
            if not linea:
                continue
            p = json.loads(linea)
            proc = p.setdefault("procedencia", {})
            pmc = proc.get("source_pmcid")
            if not pmc:
                sin_pmcid += 1
            geo = lookup.get(pmc or "") or {}
            proc["source_country"] = geo.get("pais")
            anio = geo.get("anio")
            proc["source_year"] = int(anio) if isinstance(anio, (int, float)) else None
            con_pais += proc["source_country"] is not None
            con_anio += proc["source_year"] is not None
            out.write(json.dumps(p, ensure_ascii=False) + "\n")
            n += 1
    print(f"Reales enriquecidos: {n} -> {CASOS_GEO} | con país: {con_pais} "
          f"({100*con_pais/max(n,1):.1f}%) | con año: {con_anio} | sin source_pmcid: {sin_pmcid}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=["fichas", "reales", "ambos"], default="ambos")
    args = ap.parse_args()
    lookup = cargar_lookup()
    print(f"Lookup cargado: {len(lookup)} estudios", flush=True)
    if args.modo in ("fichas", "ambos"):
        enriquecer_fichas(lookup)
    if args.modo in ("reales", "ambos"):
        enriquecer_reales(lookup)


if __name__ == "__main__":
    main()
