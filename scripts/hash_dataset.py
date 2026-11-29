# -*- coding: utf-8 -*-
"""Escribe SHA256SUMS.txt dentro de una carpeta de dataset para verificar integridad.

Formato compatible con `sha256sum -c SHA256SUMS.txt`:
  <hash sha256>  <ruta relativa>
Recorre la carpeta en profundidad, excluye el propio SHA256SUMS.txt y ordena por ruta.
Debe regenerarse si cambia algún fichero del dataset (idealmente, paso final
antes de depositar).

Uso:
  .venv/Scripts/python.exe -I scripts/hash_dataset.py --dataset dataset_permisivo
"""
import argparse
import hashlib
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOMBRE = "SHA256SUMS.txt"


def sha256(ruta, chunk=1 << 20):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(chunk), b""):
            h.update(bloque)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    args = ap.parse_args()
    ds = args.dataset if os.path.isabs(args.dataset) else os.path.join(RAIZ, args.dataset)

    ficheros = []
    for base, _, nombres in os.walk(ds):
        for nm in nombres:
            if nm == NOMBRE:
                continue
            ap_ = os.path.join(base, nm)
            rel = os.path.relpath(ap_, ds).replace(os.sep, "/")
            ficheros.append((rel, ap_))
    ficheros.sort()

    total = 0
    lineas = []
    for rel, ap_ in ficheros:
        lineas.append(f"{sha256(ap_)}  {rel}")
        total += os.path.getsize(ap_)
        print(f"  {rel}", flush=True)

    with open(os.path.join(ds, NOMBRE), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lineas) + "\n")
    print(f"\n{os.path.basename(ds)}: {len(ficheros)} ficheros, {total/1048576:.0f} MB "
          f"-> {NOMBRE}")


if __name__ == "__main__":
    main()
