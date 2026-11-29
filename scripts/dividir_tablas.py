# -*- coding: utf-8 -*-
"""Divide dataset/pacientes.parquet en tablas temáticas unidas por `pid`.

Clave de unión: `pid` (entero 0..N-1, el índice de fila del dataset). Es compacta
(el UUID patient_id ocupaba el 97% de cada tabla). El UUID original `patient_id`
se conserva en la tabla `procedencia`, recuperable uniendo por `pid`.

Tablas en dataset/tablas/ (todas con `pid` como primera columna):
  procedencia    pid, patient_id (UUID), record_type, source_*, especie
  demografia     pid, demografia.* + raza/etnia
  cirugia        pid, cirugia.*
  estado_clinico pid, estado_clinico.*
  anestesia      pid, anestesia.*
  intra_postop   pid, intra_postop.*
  comorbilidades pid, extra.* (crónicas, hábitos, estado)
  farmacos       pid, extra.* (fármacos crónicos/anestésicos)
  procedimientos pid, extra.* (abordaje, vía aérea, técnica, manejo intraop)
  desenlaces     pid, extra.* (complicaciones, eventos, mortalidad)
  variables_extra_json  pid, variables_extra_json (bolsa original íntegra)

El master dataset/pacientes.parquet NO se toca.

Uso:
  .venv/Scripts/python.exe -I scripts/dividir_tablas.py --dry-run   # solo mapeo
  .venv/Scripts/python.exe -I scripts/dividir_tablas.py             # genera
"""
import argparse
import json
import os

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RAIZ, "dataset", "pacientes.parquet")
OUT = os.path.join(RAIZ, "dataset", "tablas")
KEY = "pid"                 # clave de unión compacta
FUENTE_ID = "patient_id"    # UUID original (se guarda en procedencia)
JSON_COL = "variables_extra_json"
META = ["record_type", "source_design", "source_country", "source_pmid",
        "source_pmcid", "source_study_id", "source_year", "especie"]

# --- reglas de clasificación de las extra.* (orden: primera que acierta gana) ---
FARMACOS = ["anticoagul", "antiagreg", "corticoides", "estatina", "betabloque",
            "ieca_ara", "diuretico", "insulina", "dexmedetomidina", "benzodiacepina",
            "antidepresivo", "opioide", "aines", "antibiotico", "sedacion",
            "surfactante", "bloqueo_neuromuscular"]
PROCEDIMIENTOS = ["transfusion", "laparoscopia", "intubacion", "traqueostomia",
                  "reintervencion", "cesarea", "ecmo", "terapia_reemplazo_renal",
                  "ventilacion", "vasopresor", "cateter", "drenaje", "cirugia",
                  "conversion_a_abierta", "anestesia_", "analgesia", "epidural",
                  "episiotomia", "parto", "quimioterapia", "radioterapia",
                  "pci_previa", "neurocirugia", "urgencia", "emergencia"]
DESENLACES = ["mortalidad", "ingreso", "complicacion", "infeccion", "sepsis",
              "shock", "neumonia", "sdra", "tromboembolismo", "trombosis",
              "fuga_anastomotica", "parada_cardiaca", "delirium", "neumotorax",
              "derrame", "recurrencia", "fiebre", "vomito", "cefalea", "diarrea",
              "lesion_renal_aguda", "insuf_renal_aguda", "preeclampsia",
              "corioamnionitis", "rotura_prematura", "placenta_previa",
              "prematuridad", "gestacion_multiple", "enterocolitis", "traumatismo",
              "fractura", "trauma", "hipotension", "reintubacion", "insuf_respiratoria"]
RAZA = ["raza", "hispano", "etnia"]  # -> demografia (no es clínico)
EXACTAS = {"tep": "desenlaces", "tos": "desenlaces", "disnea": "desenlaces"}


def clasificar_extra(nombre):
    """nombre canónico (sin 'extra.') -> bucket clínico."""
    if nombre in EXACTAS:
        return EXACTAS[nombre]
    if any(k in nombre for k in RAZA):
        return "demografia"
    if any(k in nombre for k in FARMACOS):
        return "farmacos"
    if any(k in nombre for k in PROCEDIMIENTOS):
        return "procedimientos"
    if any(k in nombre for k in DESENLACES):
        return "desenlaces"
    return "comorbilidades"


def planificar(cols):
    """Devuelve {tabla: [columnas de la FUENTE (sin pid)]}. procedencia incluye patient_id."""
    grupos = {t: [] for t in ("procedencia", "demografia", "cirugia",
                              "estado_clinico", "anestesia", "intra_postop",
                              "comorbilidades", "farmacos", "procedimientos",
                              "desenlaces", "variables_extra_json")}
    grupos["procedencia"].append(FUENTE_ID)  # UUID primero
    for c in cols:
        if c in (FUENTE_ID, KEY):
            continue
        if c == JSON_COL:
            grupos["variables_extra_json"].append(c)
        elif c in META:
            grupos["procedencia"].append(c)
        elif c.startswith("extra."):
            grupos[clasificar_extra(c[6:])].append(c)
        else:
            grupos[c.split(".")[0]].append(c)
    return grupos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default=os.path.join(RAIZ, "dataset"),
                    help="carpeta con pacientes.parquet; las tablas van a <dataset>/tablas/")
    ap.add_argument("--dry-run", action="store_true", help="solo imprime el mapeo")
    ap.add_argument("--lote", type=int, default=200_000)
    args = ap.parse_args()
    SRC = os.path.join(args.dataset, "pacientes.parquet")
    OUT = os.path.join(args.dataset, "tablas")

    pf = pq.ParquetFile(SRC)
    sch = pf.schema_arrow
    grupos = planificar(sch.names)

    print(f"Fuente: {SRC}  ({pf.metadata.num_rows:,} filas)")
    print(f"Clave de unión: {KEY} (entero). UUID {FUENTE_ID} -> en procedencia.")
    total = 0
    for t, cs in grupos.items():
        total += len(cs)
        clin = t in ("comorbilidades", "farmacos", "procedimientos", "desenlaces")
        muestra = ", ".join(sorted(c[6:] for c in cs)) if clin else ", ".join(cs)
        print(f"\n[{t}]  {KEY} + {len(cs)} columnas\n   {muestra}")
    print(f"\nTotal columnas de datos repartidas: {total}")
    if args.dry_run:
        print("\n(dry-run: no se ha escrito nada)")
        return

    os.makedirs(OUT, exist_ok=True)
    pid_field = pa.field(KEY, pa.int32())
    esquemas = {t: pa.schema([pid_field] + [sch.field(c) for c in cs])
                for t, cs in grupos.items() if cs}
    writers = {t: pq.ParquetWriter(os.path.join(OUT, f"{t}.parquet"), s)
               for t, s in esquemas.items()}
    filas = 0
    for b in pf.iter_batches(batch_size=args.lote):
        n = b.num_rows
        pid_col = pa.array(np.arange(filas, filas + n, dtype=np.int32))
        tb = pa.Table.from_batches([b])
        for t, cs in grupos.items():
            if cs:
                sub = tb.select(cs).add_column(0, pid_field, pid_col)
                writers[t].write_table(sub)
        filas += n
        if filas % 2_000_000 == 0:
            print(f"  {filas:,} filas...", flush=True)
    for w in writers.values():
        w.close()

    manifiesto = {
        "clave_union": KEY,
        "nota": f"{KEY} es el índice de fila 0..N-1. El UUID {FUENTE_ID} está en procedencia.",
        "n_filas": filas,
        "fuente": "dataset/pacientes.parquet",
        "tablas": {t: {"fichero": f"{t}.parquet", "columnas": [KEY] + cs}
                   for t, cs in grupos.items() if cs},
    }
    with open(os.path.join(OUT, "manifiesto_tablas.json"), "w", encoding="utf-8") as f:
        json.dump(manifiesto, f, ensure_ascii=False, indent=2)
    print(f"\n{filas:,} filas. {len(writers)} tablas en {OUT}")


if __name__ == "__main__":
    main()
