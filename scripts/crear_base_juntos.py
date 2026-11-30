# -*- coding: utf-8 -*-
"""Reconstruye dataset_juntos/pacientes.parquet = permisivo ∪ NC (para los análisis
de la configuración 'juntos'). No es un depósito publicable: es la unión de las dos
bases ya filtradas (sin ND/Desconocido) para repetir la batería sobre el conjunto.

Uso:
  .venv/Scripts/python.exe -I scripts/crear_base_juntos.py
"""
import os

import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUENTES = [os.path.join(RAIZ, "dataset_permisivo", "pacientes.parquet"),
           os.path.join(RAIZ, "dataset_nc", "pacientes.parquet")]
DESTINO_DIR = os.path.join(RAIZ, "dataset_juntos")
DESTINO = os.path.join(DESTINO_DIR, "pacientes.parquet")


def main():
    os.makedirs(DESTINO_DIR, exist_ok=True)
    esquema = pq.ParquetFile(FUENTES[0]).schema_arrow
    writer = pq.ParquetWriter(DESTINO, esquema, compression="zstd")
    total = 0
    try:
        for src in FUENTES:
            pf = pq.ParquetFile(src)
            for b in pf.iter_batches(batch_size=200000):
                writer.write_batch(b)
                total += b.num_rows
            print(f"  {os.path.basename(os.path.dirname(src))}: acumulado {total:,}", flush=True)
    finally:
        writer.close()
    print(f"dataset_juntos/pacientes.parquet: {total:,} pacientes "
          f"({os.path.getsize(DESTINO)/1048576:.0f} MB)", flush=True)


if __name__ == "__main__":
    main()
