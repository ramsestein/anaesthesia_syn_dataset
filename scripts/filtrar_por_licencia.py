# -*- coding: utf-8 -*-
"""Divide el dataset en dos bases publicables por licencia de la fuente.

Cada paciente (real o sintético) hereda la licencia del artículo del que procede
(`source_pmcid` -> results/fuentes/manifiesto.jsonl). Se descartan ND y desconocido
y el resto se separa en:
  dataset_permisivo/  (CC-BY)   <- licencia permisiva (CC-BY / BY-SA / CC0)
  dataset_nc/         (CC-BY-NC)<- licencia no comercial (CC-BY-NC / NC-SA)

Filtrar el dataset ya generado == haberlo filtrado antes de sintetizar (cada
sintético procede de una sola ficha/artículo). No se re-sintetiza.

Uso:
  .venv/Scripts/python.exe -I scripts/filtrar_por_licencia.py
"""
import json
import os
from collections import Counter

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MASTER = os.path.join(RAIZ, "dataset", "pacientes.parquet")
MANIF = os.path.join(RAIZ, "results", "fuentes", "manifiesto.jsonl")
SALIDAS = {"permisivo": os.path.join(RAIZ, "dataset_permisivo"),
           "nc": os.path.join(RAIZ, "dataset_nc")}
LICENCIA = {"permisivo": "CC-BY", "nc": "CC-BY-NC"}
# redistribuibilidad del manifiesto -> base (lo demás se descarta)
RED2BASE = {"permisiva": "permisivo", "no_comercial": "nc"}
META = {"patient_id", "record_type", "source_design", "source_country", "source_pmid",
        "source_pmcid", "source_study_id", "source_year", "especie", "variables_extra_json"}


def main():
    cat = {}
    for ln in open(MANIF, encoding="utf-8"):
        r = json.loads(ln)
        base = RED2BASE.get(r["redistribuibilidad"])
        if base:
            cat[r["pmcid"]] = base
    print(f"manifiesto: {sum(v=='permisivo' for v in cat.values()):,} permisivo, "
          f"{sum(v=='nc' for v in cat.values()):,} nc", flush=True)

    pf = pq.ParquetFile(MASTER)
    schema = pf.schema_arrow
    data_cols = [c for c in schema.names if c not in META]
    writers = {}
    for b, d in SALIDAS.items():
        os.makedirs(d, exist_ok=True)
        writers[b] = pq.ParquetWriter(os.path.join(d, "pacientes.parquet"), schema)
    stats = {b: {"n": 0, "real": 0, "sint": 0, "design": Counter(), "nn": Counter()}
             for b in SALIDAS}

    vistos = 0
    for bt in pf.iter_batches(batch_size=500000):
        tb = pa.Table.from_batches([bt])
        pmcids = tb.column("source_pmcid").to_pylist()
        base_arr = np.array([cat.get(p) for p in pmcids], dtype=object)
        for b in SALIDAS:
            mask = pa.array(base_arr == b)
            sub = tb.filter(mask)
            if sub.num_rows == 0:
                continue
            writers[b].write_table(sub)
            s = stats[b]
            s["n"] += sub.num_rows
            rt = sub.column("record_type").to_pylist()
            s["real"] += rt.count("real_extraido")
            s["sint"] += rt.count("sintetico")
            for sd in sub.column("source_design").to_pylist():
                s["design"][sd] += 1
            for c in data_cols:
                s["nn"][c] += sub.num_rows - sub.column(c).null_count
        vistos += tb.num_rows
        if vistos % 4_000_000 == 0:
            print(f"  {vistos:,} filas leídas...", flush=True)
    for w in writers.values():
        w.close()

    for b, d in SALIDAS.items():
        s = stats[b]
        n = s["n"] or 1
        cob = sorted(((c, s["nn"][c] / n) for c in data_cols), key=lambda kv: -kv[1])
        resumen = {
            "licencia": LICENCIA[b], "n_total": s["n"],
            "n_real_extraido": s["real"], "n_sintetico": s["sint"],
            "por_source_design": dict(s["design"].most_common()),
            "umbral": 0.001, "normalizado": True,
            "cobertura": {c: round(v, 5) for c, v in cob},
        }
        with open(os.path.join(d, "cobertura_norm.json"), "w", encoding="utf-8") as f:
            json.dump(resumen, f, ensure_ascii=False, indent=2)
        print(f"\n[{b}] {LICENCIA[b]}: {s['n']:,} pacientes "
              f"(reales {s['real']:,}, sintéticos {s['sint']:,})")
        print(f"  por diseño: {dict(s['design'].most_common())}")
    print("\nListo.")


if __name__ == "__main__":
    main()
