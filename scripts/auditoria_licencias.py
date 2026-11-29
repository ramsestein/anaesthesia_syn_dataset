# -*- coding: utf-8 -*-
"""Registro de auditoría y licencia por base.

Para la base indicada genera un JSONL (un artículo fuente por línea) con:
  pmcid, diseño, licencia, redistribuibilidad, autores, título, revista, año,
  n_pacientes (real/sintético) y la lista de patient_id que salieron de él.

Es el registro de atribución/auditoría que acompaña al dataset: permite
demostrar qué pacientes derivan de qué artículo, con qué autores y licencia.

Uso:
  .venv/Scripts/python.exe -I scripts/auditoria_licencias.py --dataset dataset_permisivo
"""
import argparse
import json
import os
from collections import Counter, defaultdict

import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIF = os.path.join(RAIZ, "results", "fuentes", "manifiesto.jsonl")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True, help="carpeta de la base (dataset_permisivo | dataset_nc)")
    ap.add_argument("--salida", default=None, help="por defecto <dataset>/auditoria_licencias.jsonl")
    args = ap.parse_args()
    ds = args.dataset if os.path.isabs(args.dataset) else os.path.join(RAIZ, args.dataset)
    out = args.salida or os.path.join(ds, "auditoria_licencias.jsonl")

    # manifiesto: pmcid -> metadatos del artículo
    man = {}
    for ln in open(MANIF, encoding="utf-8"):
        r = json.loads(ln)
        man[r["pmcid"]] = r
    print(f"manifiesto: {len(man):,} artículos", flush=True)

    # agrupar patient_id por artículo
    ids = defaultdict(list)
    reales = Counter(); sint = Counter()
    pf = pq.ParquetFile(os.path.join(ds, "pacientes.parquet"))
    n = 0
    for b in pf.iter_batches(batch_size=500000,
                             columns=["patient_id", "source_pmcid", "record_type"]):
        d = b.to_pydict()
        for pid, pm, rt in zip(d["patient_id"], d["source_pmcid"], d["record_type"]):
            ids[pm].append(pid)
            if rt == "real_extraido":
                reales[pm] += 1
            else:
                sint[pm] += 1
            n += 1
        if n % 4_000_000 == 0:
            print(f"  {n:,} pacientes...", flush=True)

    red = Counter()
    with open(out, "w", encoding="utf-8") as f:
        for pm in sorted(ids):
            m = man.get(pm, {})
            red[m.get("redistribuibilidad", "desconocida")] += 1
            f.write(json.dumps({
                "pmcid": pm,
                "diseno": m.get("diseno"),
                "licencia": m.get("licencia"),
                "licencia_url": m.get("licencia_url"),
                "redistribuibilidad": m.get("redistribuibilidad"),
                "titulo": m.get("titulo"),
                "revista": m.get("revista"),
                "anio": m.get("anio"),
                "autores": m.get("autores"),
                "n_pacientes": len(ids[pm]),
                "n_reales": reales.get(pm, 0),
                "n_sinteticos": sint.get(pm, 0),
                "patient_ids": ids[pm],
            }, ensure_ascii=False) + "\n")

    print(f"\nBase {os.path.basename(ds)}: {n:,} pacientes de {len(ids):,} artículos")
    print("Artículos por redistribuibilidad:", dict(red.most_common()))
    print(f"-> {out}  ({os.path.getsize(out)/1048576:.0f} MB)")


if __name__ == "__main__":
    main()
