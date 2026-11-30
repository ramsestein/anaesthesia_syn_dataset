# -*- coding: utf-8 -*-
"""Consolida todos los metrics.json de la batería en un único resumen (docs/).

Lee los resultados por base (permisivo / nc / juntos) de INSPIRE, cohorte quirúrgica,
prevalencias y privacidad, más los análisis independientes de base (fidelidad y
ablación), y escribe docs/validacion_resumen.md con la matriz completa.

Uso:
  .venv/Scripts/python.exe -I scripts/resumen_validacion.py
"""
import json
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASES = ["permisivo", "nc", "juntos"]
OBJ = ["asa_ge3", "group", "technique"]


def load(*p):
    r = os.path.join(RAIZ, *p)
    return json.load(open(r, encoding="utf-8")) if os.path.exists(r) else None


def pct(v):
    return "—" if v is None else f"{v*100:.0f}%"


def num(v):
    return "—" if v is None else f"{v}"


def main():
    L = ["# Resumen de validación del dataset sintético de anestesia\n",
         "Respuesta a la revisión metodológica. Todas las cifras se miden con **partición por "
         "estudio** (sin fuga de casi-duplicados), **retención sobre el azar** "
         "((AUC−0.5)/(techo−0.5)) y un **brazo baseline** entrenado solo con los casos clínicos "
         "reales; la **contribución sintética** es la diferencia de retención entre el dataset "
         "completo y ese baseline.\n"]

    # ---- 1. INSPIRE ----
    L.append("## 1. Transferencia a INSPIRE (real)\n")
    L.append("Retención sobre el azar y contribución sintética por objetivo y base. "
             "`B` = baseline (solo reales), `T` = dataset completo, `Δ` = contribución.\n")
    head = "| Base | C2ST |"
    for o in OBJ:
        head += f" {o} B | {o} T | {o} Δ |"
    L.append(head)
    L.append("|---|---:|" + "---:|---:|---:|" * len(OBJ))
    for base in BASES:
        m = load("results", base, "inspire", "metrics.json")
        if not m:
            L.append(f"| {base} | — |" + " — | — | — |" * len(OBJ))
            continue
        row = f"| {base} | {m['c2st']['auc_cv']} |"
        for o in OBJ:
            d = m["transferencia"].get(o, {})
            row += (f" {pct(d.get('retencion_azar_baseline'))} | {pct(d.get('retencion_azar_tstr'))} |"
                    f" {pct(d.get('contribucion_sintetica_azar'))} |")
        L.append(row)
    L.append("")

    # ---- 2. Cohorte quirúrgica ----
    L.append("## 2. Transferencia a cohorte quirúrgica (MIMIC-IV + eICU)\n")
    L.append("Objetivo: grupo quirúrgico (macro-AUC). Retención sobre el azar.\n")
    L.append("| Base | Conjunto | Techo | Baseline | TSTR | Ret. azar B | Ret. azar T | Δ sint. |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for base in BASES:
        m = load("results", base, "cohorte_quirurgica", "metrics.json")
        if not m:
            continue
        for conj in ("combinada", "mimic", "eicu"):
            d = m["transferencia"].get(conj, {})
            L.append(f"| {base} | {conj} | {num(d.get('techo_intra_real'))} | "
                     f"{num(d.get('baseline_solo_reales'))} | {num(d.get('tstr_sint_a_real'))} | "
                     f"{pct(d.get('retencion_azar_baseline'))} | {pct(d.get('retencion_azar_tstr'))} | "
                     f"{pct(d.get('contribucion_sintetica_azar'))} |")
    L.append("")

    # ---- 3. Fidelidad ----
    L.append("## 3. Fidelidad de la síntesis por estudio\n")
    f = load("results", "fidelidad", "metrics.json")
    if f:
        def med(k):
            r = f.get(k)
            return r["mediana"] if r else "—"
        L.append(f"Sobre **{f['n_estudios_evaluados']:,}** estudios (≥{f['min_n_por_estudio']} "
                 "sintéticos cada uno), mediana del error vs la ficha de origen:".replace(",", "."))
        L.append("")
        L.append("| Métrica | mediana | correlación declarado–empírico |")
        L.append("|---|---:|---:|")
        L.append(f"| Edad: error de la media (en sd) | {med('edad_error_media_en_sd')} | "
                 f"{f.get('corr_edad_declarado_empirico')} |")
        L.append(f"| IMC: error de la media (en sd) | {med('imc_error_media_en_sd')} | "
                 f"{f.get('corr_imc_declarado_empirico')} |")
        L.append(f"| ASA: distancia TV | {med('asa_tv')} | — |")
        L.append(f"| Sexo: error absoluto P(F) | {med('sexo_error_abs')} | — |")
        L.append(f"| Comorbilidades: error de prevalencia | {med('binarias_error_abs_medio')} | "
                 f"{f.get('corr_prevalencias_declarado_empirico')} |")
        L.append("")

    # ---- 4. Ablación ----
    L.append("## 4. Ablación de correlaciones inyectadas (edad/IMC–ASA)\n")
    a = load("results", "ablacion", "metrics.json")
    if a:
        L.append(f"Objetivo ASA≥3. Techo INSPIRE {a['techo_inspire']}. TSTR normal "
                 f"**{a['tstr_normal']}** (ret. azar {pct(a['retencion_azar_normal'])}) vs ablada "
                 f"**{a['tstr_ablada']}** (ret. azar {pct(a['retencion_azar_ablada'])}). "
                 f"Caída por ablación: **{a['caida_auc_por_ablacion']}** AUC.")
        L.append("\nUna caída ~0 o negativa indica que el resultado en ASA **no depende** del "
                 "supuesto de correlación inyectado.\n")

    # ---- 5. Prevalencias por grupo ----
    L.append("## 5. `extra.*` como prevalencias por grupo quirúrgico\n")
    L.append("| Base | nº variables | plausibilidad clínica (top-K) |")
    L.append("|---|---:|---:|")
    for base in BASES:
        p = load("results", base, "prevalencias", "metrics.json")
        if not p:
            continue
        pl = p.get("plausibilidad", {})
        L.append(f"| {base} | {p.get('n_variables_extra')} | {pl.get('cumplidos')}/{pl.get('total')} |")
    L.append("\nLas `extra.*` se validan **solo como prevalencias por grupo**, no como asociaciones.\n")

    # ---- 6. Privacidad ----
    L.append("## 6. Privacidad — escaneo de PII (casos reales)\n")
    L.append("| Base | n reales | email | url | teléfono | fecha | id largo | nombre+título | edad≥90 |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for base in BASES:
        pv = load("results", base, "privacidad", "metrics.json")
        if not pv:
            continue
        det = pv["detectores"]
        L.append(f"| {base} | {pv['n_reales_escaneados']:,} | {det['email']['coincidencias']} | "
                 f"{det['url']['coincidencias']} | {det['telefono']['coincidencias']} | "
                 f"{det['fecha_completa']['coincidencias']} | {det['id_largo']['coincidencias']} | "
                 f"{det['nombre_con_titulo']['coincidencias']} | {pv['edad_ge_90']} |".replace(",", "."))
    L.append("\nSin identificadores directos (email/URL/teléfono/nombre). Las coincidencias de "
             "fecha/id son cifras clínicas (dosis, labs, diluciones), revisadas con ejemplos "
             "enmascarados; los sintéticos no se escanean (se generan de agregados).\n")

    os.makedirs(os.path.join(RAIZ, "docs"), exist_ok=True)
    ruta = os.path.join(RAIZ, "docs", "validacion_resumen.md")
    with open(ruta, "w", encoding="utf-8") as fo:
        fo.write("\n".join(L))
    print("->", ruta)


if __name__ == "__main__":
    main()
