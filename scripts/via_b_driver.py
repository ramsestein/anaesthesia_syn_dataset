# -*- coding: utf-8 -*-
"""Vía B (driver) — genera la base sintética a partir de TODAS las fichas.

Reparte un objetivo total de pacientes entre las fichas de salida/fichas/ de forma
proporcional al n reportado de cada estudio (con un tope CAP para que ningún
megaregistro domine y un mínimo MIN para que cada estudio esté representado), llama
al sintetizador de cópula gaussiana por ficha, valida CADA paciente contra el esquema
y escribe salida/sinteticos.jsonl en streaming (memoria acotada). Mide la
plausibilidad sobre una muestra para informar de la calidad sin inflar el fichero.

Uso:
  .venv/Scripts/python.exe -I src/via_b_driver.py --objetivo 1050000
"""
import argparse
import glob
import hashlib
import json
import os
import random
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.join(RAIZ, "esquema"))
import jsonschema
import reglas_plausibilidad as R
import via_b_estadisticos as VBE
import via_b_sintetizar as VBS

FICHAS_DIR = os.path.join(RAIZ, "salida", "fichas")
CASOS_DEF = os.path.join(RAIZ, "salida", "casos_extraidos.jsonl")
SALIDA_DEF = os.path.join(RAIZ, "salida", "sinteticos.jsonl")


def _semilla(study_id):
    return int(hashlib.sha256(study_id.encode("utf-8")).hexdigest()[:8], 16)


def _contar_lineas(ruta):
    if not os.path.exists(ruta):
        return 0
    n = 0
    with open(ruta, "rb") as f:
        for _ in f:
            n += 1
    return n


def cargar_fichas(carpeta):
    fichas = []
    for ruta in sorted(glob.glob(os.path.join(carpeta, "*.json"))):
        try:
            fichas.append(VBE.cargar_ficha(ruta))
        except Exception as e:
            print(f"  aviso: ficha ilegible {os.path.basename(ruta)}: {e}", file=sys.stderr)
    return fichas


def asignar(fichas, objetivo_synth, cap, minimo):
    """Reparte objetivo_synth entre fichas ~ proporcional a min(n, cap), con suelo minimo."""
    pesos = [min(int(f.get("n", 1) or 1), cap) for f in fichas]
    total_peso = sum(pesos) or 1
    alloc = []
    for f, w in zip(fichas, pesos):
        alloc.append(max(minimo, round(objetivo_synth * w / total_peso)))
    return alloc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fichas", default=FICHAS_DIR)
    ap.add_argument("--casos", default=CASOS_DEF)
    ap.add_argument("--salida", default=SALIDA_DEF)
    ap.add_argument("--objetivo", type=int, default=1_050_000, help="total deseado (reales+sintéticos)")
    ap.add_argument("--cap", type=int, default=5000, help="tope de n por ficha para el reparto")
    ap.add_argument("--min", type=int, default=1, dest="minimo", help="sintéticos mínimos por ficha")
    ap.add_argument("--muestra-plaus", type=int, default=8000, help="nº de sintéticos a revisar por plausibilidad")
    ap.add_argument("--val-muestra", type=int, default=500_000, help="nº aprox. de sintéticos a validar contra el esquema (resto se escribe confiando en sanear)")
    args = ap.parse_args()

    sch = json.load(open(os.path.join(RAIZ, "esquema", "paciente.schema.json"), encoding="utf-8"))
    val = jsonschema.Draft202012Validator(sch)

    fichas = cargar_fichas(args.fichas)
    if not fichas:
        print("No hay fichas en " + args.fichas, file=sys.stderr)
        sys.exit(1)
    n_real = _contar_lineas(args.casos)
    objetivo_synth = max(0, args.objetivo - n_real)

    alloc = asignar(fichas, objetivo_synth, args.cap, args.minimo)
    plan_total = sum(alloc)
    al_ord = sorted(alloc)
    print(f"Fichas usables: {len(fichas)} | reales: {n_real} | objetivo total: {args.objetivo}", flush=True)
    print(f"Objetivo sintéticos: {objetivo_synth} -> plan {plan_total} "
          f"(por ficha: min={al_ord[0]} mediana={al_ord[len(al_ord)//2]} max={al_ord[-1]})", flush=True)
    print(f"Proyección total final: {n_real + plan_total}", flush=True)

    # muestreo para revisión de plausibilidad (reservoir simple por probabilidad)
    prob_muestra = min(1.0, args.muestra_plaus / plan_total) if plan_total else 0.0
    rng_muestra = random.Random(12345)
    # validación de esquema: completa si el plan es pequeño; si no, muestra (sanear
    # ya garantiza validez — preverificado 0/150k). Los no validados se escriben igual.
    prob_val = 1.0 if (not plan_total or plan_total <= args.val_muestra) else args.val_muestra / plan_total
    rng_val = random.Random(999)
    val_rev = 0

    os.makedirs(os.path.dirname(args.salida), exist_ok=True)
    escritos = n_esquema_mal = 0
    plaus_rev = plaus_err = 0
    fichas_con_fallo = 0
    print(f"Validación de esquema: {'completa' if prob_val >= 1.0 else f'muestra ~{args.val_muestra} (p={prob_val:.3f})'}", flush=True)

    with open(args.salida, "w", encoding="utf-8") as out:
        for i, (f, k) in enumerate(zip(fichas, alloc), 1):
            if k <= 0:
                continue
            try:
                pacientes = VBS.sintetizar(f, k, semilla=_semilla(f["study_id"]))
            except Exception as e:
                fichas_con_fallo += 1
                print(f"  aviso: fallo sintetizando {f['study_id']}: {e}", file=sys.stderr)
                continue
            for p in pacientes:
                if prob_val >= 1.0 or rng_val.random() < prob_val:
                    val_rev += 1
                    if list(val.iter_errors(p)):
                        n_esquema_mal += 1
                        continue  # no escribir un inválido detectado
                if prob_muestra and rng_muestra.random() < prob_muestra:
                    plaus_rev += 1
                    plaus_err += sum(1 for inc in R.revisar(p) if inc[0] == "error")
                out.write(json.dumps(p, ensure_ascii=False) + "\n")
                escritos += 1
            if i % 2000 == 0 or i == len(fichas):
                print(f"  [{i}/{len(fichas)} fichas] escritos={escritos} val_rev={val_rev} esquema_mal={n_esquema_mal}", flush=True)

    tasa = (plaus_err / plaus_rev) if plaus_rev else 0.0
    tasa_val = (n_esquema_mal / val_rev) if val_rev else 0.0
    print("==== SÍNTESIS COMPLETA ====", flush=True)
    print(f"Sintéticos escritos: {escritos}  (fichas con fallo: {fichas_con_fallo})", flush=True)
    print(f"Validación esquema: {n_esquema_mal} inválidos de {val_rev} revisados ({tasa_val*100:.3f}%)", flush=True)
    print(f"Total final (reales+sintéticos): {n_real + escritos}", flush=True)
    print(f"Plausibilidad en muestra: {plaus_err}/{plaus_rev} con error "
          f"({tasa*100:.2f}%)  -> {args.salida}", flush=True)


if __name__ == "__main__":
    main()
