# -*- coding: utf-8 -*-
"""Ablación de las correlaciones inyectadas edad–ASA e IMC–ASA (item 3).

Todas las fichas a escala llevan una correlación latente FIJA e inyectada a mano
(edad–ASA ≈ 0.30, IMC–ASA ≈ 0.15), no estimada del propio estudio. Esta es la que
da coherencia al ASA en la cópula. Pregunta: ¿cuánto del resultado de transferencia
en ASA≥3 es dato (marginales reportadas) y cuánto es ese supuesto?

Se regeneran DOS muestras sintéticas de las MISMAS fichas (misma semilla, misma n):
  - NORMAL: con las correlaciones tal cual.
  - ABLADA: poniendo a cero toda correlación que toque estado_clinico.asa.
Se entrena ASA≥3 en cada una y se evalúa en el MISMO test real de INSPIRE; la caída
de retención sobre el azar al ablar mide la parte atribuible al supuesto inyectado.

Uso:
  .venv/Scripts/python.exe -I scripts/ablacion_correlaciones.py --target 180000 \
      --inspire results/inspire/prep/inspire.parquet --out results/ablacion
"""
import argparse
import glob
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

HERE = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, os.path.join(RAIZ, "scripts", "validacion_inspire"))
import analisis as A
import preparar as P
import via_b_estadisticos as VBE
import via_b_sintetizar as VBS

COLS = ["cohort", "record_type", "source_design", "study",
        "age", "sex", "bmi", "asa", "group", "technique"]
ASA_KEY = "estado_clinico.asa"


def _semilla(sid):
    return int(hashlib.sha256(sid.encode("utf-8")).hexdigest()[:8], 16)


def _harmon(p):
    dem = p.get("demografia", {}); ec = p.get("estado_clinico", {})
    ci = p.get("cirugia", {}); an = p.get("anestesia", {})
    imc = P._f(dem.get("imc"), 8, 90)
    if np.isnan(imc):
        imc = P.bmi_de(dem.get("peso_kg"), dem.get("talla_cm"))
    sx = dem.get("sexo"); sx = sx if sx in ("M", "F") else None
    return ("nuevo", "sintetico", p.get("procedencia", {}).get("source_design"),
            p.get("procedencia", {}).get("source_study_id"),
            P._f(dem.get("edad_anios"), 0, 120), sx, imc, P._f(ec.get("asa"), 1, 5),
            P.grupo_sintetico(ci.get("especialidad")), P.tecnica_sintetica(an.get("tecnica")))


def _ablar(ficha):
    abl = dict(ficha)
    abl["correlaciones"] = {k: v for k, v in ficha["correlaciones"].items()
                            if ASA_KEY not in k}
    return abl


def generar(target, cap, seed=7):
    """Genera (df_normal, df_ablada) de las mismas fichas con ASA."""
    rutas = glob.glob(os.path.join(RAIZ, "salida", "fichas", "*.json"))
    rng = np.random.default_rng(seed)
    rng.shuffle(rutas)
    fn, fa = [], []
    n_fichas = n_con_corr = 0
    for ruta in rutas:
        if len(fn) >= target:
            break
        try:
            f = VBE.cargar_ficha(ruta)
        except Exception:
            continue
        if ASA_KEY not in f.get("categoricas", {}):
            continue   # sin ASA no entra en el experimento
        k = min(int(f.get("n", 1) or 1), cap)
        if k < 5:
            k = 5
        s = _semilla(f["study_id"])
        tiene_corr = any(ASA_KEY in key for key in f["correlaciones"])
        n_fichas += 1
        n_con_corr += int(tiene_corr)
        try:
            pn = VBS.sintetizar(f, k, semilla=s)
            pa = VBS.sintetizar(_ablar(f), k, semilla=s)
        except Exception:
            continue
        fn += [_harmon(p) for p in pn]
        fa += [_harmon(p) for p in pa]
    print(f"Fichas usadas: {n_fichas:,} (con corr-ASA: {n_con_corr:,}) | "
          f"normal n={len(fn):,} ablada n={len(fa):,}", flush=True)
    return (pd.DataFrame(fn, columns=COLS), pd.DataFrame(fa, columns=COLS))


def asa_transfer(train_df, Xi_te, yi_te, spec):
    Xn, yn, _, _ = A._xy(train_df, "asa_ge3")
    if len(np.unique(yn)) < 2:
        return None
    m = A.hgb().fit(Xn, yn)
    return A._eval(m, Xi_te, yi_te, spec)["auc"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=180000)
    ap.add_argument("--cap", type=int, default=150)
    ap.add_argument("--inspire", default=os.path.join(RAIZ, "results", "inspire", "prep", "inspire.parquet"))
    ap.add_argument("--out", default=os.path.join(RAIZ, "results", "ablacion"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    print("Generando sintéticos normal vs ablada...", flush=True)
    df_norm, df_abl = generar(args.target, args.cap)

    ins = pd.read_parquet(args.inspire)
    spec = A.TARGETS["asa_ge3"]
    Xi, yi, _, _ = A._xy(ins, "asa_ge3")
    Xi_tr, Xi_te, yi_tr, yi_te = train_test_split(
        Xi, yi, test_size=0.3, random_state=A.SEED, stratify=yi)
    techo = A._eval(A.hgb().fit(Xi_tr, yi_tr), Xi_te, yi_te, spec)["auc"]

    auc_norm = asa_transfer(df_norm, Xi_te, yi_te, spec)
    auc_abl = asa_transfer(df_abl, Xi_te, yi_te, spec)
    den = techo - 0.5

    def ret(v):
        return round((v - 0.5) / den, 4) if (den > 0 and v is not None) else None

    res = {
        "objetivo": "asa_ge3", "metrica": "auc",
        "n_normal": int(len(df_norm)), "n_ablada": int(len(df_abl)),
        "correlaciones_abladas": ["edad–ASA", "IMC–ASA"],
        "techo_inspire": round(techo, 4),
        "tstr_normal": round(auc_norm, 4) if auc_norm else None,
        "tstr_ablada": round(auc_abl, 4) if auc_abl else None,
        "retencion_azar_normal": ret(auc_norm),
        "retencion_azar_ablada": ret(auc_abl),
        "caida_auc_por_ablacion": round(auc_norm - auc_abl, 4) if (auc_norm and auc_abl) else None,
        "caida_retencion_azar": (round(ret(auc_norm) - ret(auc_abl), 4)
                                 if (auc_norm and auc_abl and den > 0) else None),
    }
    with open(os.path.join(args.out, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    L = ["# Ablación de las correlaciones inyectadas edad–ASA / IMC–ASA\n",
         "Objetivo **ASA≥3**, evaluado en el mismo test real de INSPIRE. Se comparan dos "
         "muestras sintéticas de las mismas fichas (misma semilla y n): con las correlaciones "
         "inyectadas (normal) y con las correlaciones que tocan ASA puestas a cero (ablada).\n",
         f"- Muestra: normal n={res['n_normal']:,}, ablada n={res['n_ablada']:,}".replace(",", "."),
         f"- Techo INSPIRE (within): **{res['techo_inspire']}**",
         f"- TSTR normal: **{res['tstr_normal']}** (retención sobre azar {res['retencion_azar_normal']})",
         f"- TSTR ablada: **{res['tstr_ablada']}** (retención sobre azar {res['retencion_azar_ablada']})",
         f"- **Caída de AUC por ablación: {res['caida_auc_por_ablacion']}** "
         f"(caída de retención sobre azar: {res['caida_retencion_azar']})\n",
         "## Lectura\n"]
    caida = res["caida_auc_por_ablacion"]
    if caida is None:
        interp = ("No se pudo estimar una de las dos muestras (clases insuficientes).")
    elif caida <= 0.01:
        interp = (
            f"La caída al ablar es ~0 o negativa ({caida:+.4f} AUC), de modo que **el resultado de "
            "transferencia en ASA≥3 NO depende del supuesto inyectado**: la señal transferible "
            "proviene de las marginales reportadas (prevalencia de ASA) y de la relación indirecta "
            "de ASA con grupo/técnica/sexo, no de las correlaciones edad/IMC–ASA fijadas a mano. "
            "Que ablar incluso suba ligeramente la transferencia sugiere que forzar una correlación "
            "fija (0.30/0.15) introduce un pequeño desajuste frente a la relación real de INSPIRE.")
    else:
        interp = (
            f"La caída al ablar es {caida:.4f} AUC ({res['caida_retencion_azar']*100:.0f} puntos de "
            "retención sobre el azar): esa parte del resultado en ASA≥3 es atribuible al supuesto "
            "inyectado (correlaciones edad/IMC–ASA) y debe declararse como suposición del método, "
            "no como señal del dato. El resto proviene de las marginales reportadas.")
    L += [interp + "\n"]
    with open(os.path.join(args.out, "INFORME.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("Resultado:", json.dumps(res, ensure_ascii=False), flush=True)
    print("->", args.out, flush=True)


if __name__ == "__main__":
    main()
