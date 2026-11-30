# -*- coding: utf-8 -*-
"""Estudio de transferencia INSPIRE (real) <-> dataset nuevo (sintético+real).

Tres bloques sobre el espacio de features compartido (age, sex, bmi, asa, group, technique):
  1. Distribucional: marginales por variable + KS/Wasserstein (continuas) y
     distancia de variación total (TV) / Jensen-Shannon (categóricas).
  2. C2ST (classifier two-sample test): ¿puede un clasificador distinguir real de
     sintético? AUC≈0.5 = indistinguibles. + importancia por permutación.
  3. TSTR/TRTS: para 3 objetivos (ASA≥3, grupo quirúrgico, técnica), entrenar en una
     cohorte y evaluar en la otra; brecha de transferencia vs el techo intra-cohorte.

Escribe resultados/metrics.json, varias figuras PNG y resultados/INFORME.md.

Uso:
  .venv/Scripts/python.exe -I scripts/validacion_inspire/analisis.py
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import ks_2samp, wasserstein_distance
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import (GroupShuffleSplit, StratifiedGroupKFold,
                                     StratifiedKFold, train_test_split)
import argparse

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREP = os.path.join(RAIZ, "results", "inspire", "prep")
OUT = os.path.join(RAIZ, "results", "inspire")
GRUPOS = ["cardiac", "thoracic", "vascular", "neuro", "ortho", "general_gi",
          "uro_gyn", "ent_head_neck", "plastic_other"]
TECNICAS = ["general", "neuraxial", "regional", "sedation"]
SEED = 7
FEATS = ["age", "bmi", "asa", "sex", "group", "technique"]
CAT = {"sex": ["F", "M"], "group": GRUPOS + ["other"], "technique": TECNICAS}


def make_X(df, cols):
    """DataFrame tipado para HistGradientBoosting (categóricas como dtype category).

    Forzamos respaldo NumPy (no PyArrow) porque pandas 3.x devuelve columnas Arrow
    que rompen el indexado por enteros de scikit-learn (train_test_split)."""
    X = pd.DataFrame(index=range(len(df)))
    for c in cols:
        if c in CAT:
            X[c] = pd.Categorical(np.asarray(df[c], dtype=object), categories=CAT[c])
        else:
            X[c] = np.asarray(pd.to_numeric(df[c], errors="coerce"), dtype="float64")
    return X


def _grupos(df):
    """Array de grupos (clave de estudio) por fila para partición sin fuga.

    Si la columna `study` falta o es nula en una fila, se le da un grupo único
    (fila independiente). Los sintéticos del mismo estudio comparten grupo, así
    que sus casi-duplicados no caen a la vez en train y test."""
    if "study" in df.columns:
        vals = np.asarray(df["study"], dtype=object)
    else:
        vals = np.array([None] * len(df), dtype=object)
    out = np.empty(len(df), dtype=object)
    for i, v in enumerate(vals):
        out[i] = v if (v is not None and v == v) else f"__u{i}"
    return out


def hgb():
    return HistGradientBoostingClassifier(
        max_iter=250, learning_rate=0.08, max_depth=None, l2_regularization=1.0,
        categorical_features="from_dtype", random_state=SEED)


def proba_alineada(model, X, clases):
    """predict_proba con columnas reordenadas al orden `clases` (0 si falta)."""
    p = model.predict_proba(X)
    idx = {c: i for i, c in enumerate(model.classes_)}
    out = np.zeros((len(X), len(clases)))
    for j, c in enumerate(clases):
        if c in idx:
            out[:, j] = p[:, idx[c]]
    return out


def macro_auc(y_true, proba, clases):
    aucs = []
    for i, c in enumerate(clases):
        yt = (np.asarray(y_true) == c).astype(int)
        if 0 < yt.sum() < len(yt):
            aucs.append(roc_auc_score(yt, proba[:, i]))
    return float(np.mean(aucs)) if aucs else float("nan")


# ============================================================= 1. DISTRIBUCIONAL
def js_divergence(p, q):
    p, q = np.asarray(p, float), np.asarray(q, float)
    p, q = p / p.sum(), q / q.sum()
    m = 0.5 * (p + q)

    def kl(a, b):
        mask = a > 0
        return float(np.sum(a[mask] * np.log2(a[mask] / b[mask])))
    return 0.5 * kl(p, m) + 0.5 * kl(q, m)


def distribucional(ins, nue):
    res = {"continuas": {}, "categoricas": {}}
    for c in ["age", "bmi", "asa"]:
        a, b = ins[c].dropna().values, nue[c].dropna().values
        ks = ks_2samp(a, b)
        res["continuas"][c] = {
            "inspire": {"n": int(len(a)), "media": round(float(a.mean()), 2),
                        "mediana": round(float(np.median(a)), 2), "sd": round(float(a.std()), 2)},
            "nuevo": {"n": int(len(b)), "media": round(float(b.mean()), 2),
                      "mediana": round(float(np.median(b)), 2), "sd": round(float(b.std()), 2)},
            "ks_stat": round(float(ks.statistic), 4),
            "wasserstein": round(float(wasserstein_distance(a, b)), 4),
        }
    for c in ["sex", "group", "technique"]:
        niveles = CAT[c]
        pi = np.array([(ins[c] == l).sum() for l in niveles], float)
        pn = np.array([(nue[c] == l).sum() for l in niveles], float)
        pi_n, pn_n = pi / pi.sum(), pn / pn.sum()
        tv = 0.5 * float(np.abs(pi_n - pn_n).sum())
        res["categoricas"][c] = {
            "niveles": niveles,
            "inspire_prop": [round(x, 4) for x in pi_n],
            "nuevo_prop": [round(x, 4) for x in pn_n],
            "tv_distance": round(tv, 4),
            "js_divergence": round(float(js_divergence(pi_n + 1e-9, pn_n + 1e-9)), 4),
        }
    return res


# ===================================================================== 2. C2ST
def c2st(ins, nue):
    n = min(len(ins), len(nue))
    rng = np.random.default_rng(SEED)
    a = ins.iloc[rng.permutation(len(ins))[:n]].reset_index(drop=True)
    b = nue.iloc[rng.permutation(len(nue))[:n]].reset_index(drop=True)
    X = make_X(pd.concat([a, b], ignore_index=True), FEATS)
    y = np.r_[np.zeros(n), np.ones(n)]
    # Partición POR ESTUDIO: cada fila INSPIRE es su propio grupo (operaciones
    # independientes); las sintéticas comparten grupo por estudio, así ningún
    # casi-duplicado del mismo artículo cae a la vez en train y test (inflaría
    # artificialmente la "indistinguibilidad").
    groups = np.concatenate([np.array([f"__i{i}" for i in range(n)], dtype=object),
                             _grupos(b)])
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    aucs = []
    for tr, te in sgkf.split(X, y, groups=groups):
        m = hgb().fit(X.iloc[tr], y[tr])
        aucs.append(roc_auc_score(y[te], m.predict_proba(X.iloc[te])[:, 1]))
    # importancia por permutación en un holdout, también por grupos
    tr, te = next(GroupShuffleSplit(1, test_size=0.3, random_state=SEED).split(X, y, groups))
    m = hgb().fit(X.iloc[tr], y[tr])
    imp = permutation_importance(m, X.iloc[te], y[te], n_repeats=5, random_state=SEED, scoring="roc_auc")
    importancia = {f: round(float(v), 4) for f, v in zip(FEATS, imp.importances_mean)}
    return {"n_por_clase": int(n), "auc_cv": round(float(np.mean(aucs)), 4),
            "auc_cv_sd": round(float(np.std(aucs)), 4),
            "particion": "por estudio (StratifiedGroupKFold)",
            "importancia_permutacion": dict(sorted(importancia.items(), key=lambda x: -x[1]))}


# ============================================================== 3. TSTR / TRTS
TARGETS = {
    "asa_ge3": {"tipo": "bin", "feats": ["age", "bmi", "sex", "group", "technique"]},
    "group":   {"tipo": "multi", "feats": ["age", "bmi", "asa", "sex", "technique"], "clases": GRUPOS},
    "technique": {"tipo": "multi", "feats": ["age", "bmi", "asa", "sex", "group"], "clases": TECNICAS},
}


def _xy(df, target):
    spec = TARGETS[target]
    d = df
    if target == "asa_ge3":
        d = d[d["asa"].notna()]
        y = (np.asarray(d["asa"], dtype="float64") >= 3).astype(int)
    elif target == "group":
        d = d[d["group"].isin(spec["clases"])]
        y = np.asarray(d["group"], dtype=object)
    else:
        d = d[d["technique"].isin(spec["clases"])]
        y = np.asarray(d["technique"], dtype=object)
    g = _grupos(d)
    rt = (np.asarray(d["record_type"], dtype=object) if "record_type" in d.columns
          else np.array([None] * len(d), dtype=object))
    return make_X(d, spec["feats"]), y, g, rt


def _eval(model, X, y, spec):
    if spec["tipo"] == "bin":
        return {"auc": round(float(roc_auc_score(y, model.predict_proba(X)[:, 1])), 4)}
    clases = spec["clases"]
    proba = proba_alineada(model, X, clases)
    pred = model.predict(X)
    return {"macro_auc": round(macro_auc(y, proba, clases), 4),
            "accuracy": round(float(accuracy_score(y, pred)), 4),
            "macro_f1": round(float(f1_score(y, pred, average="macro", labels=clases, zero_division=0)), 4)}


def _n_clases_ok(y, tipo):
    """¿Hay al menos 2 clases para poder entrenar/evaluar?"""
    return len(np.unique(y)) > 1


def transferencia(ins, nue, reales=None):
    res = {}
    for target, spec in TARGETS.items():
        clave = "auc" if spec["tipo"] == "bin" else "macro_auc"
        Xi, yi, _, _ = _xy(ins, target)
        Xn, yn, gn, rtn = _xy(nue, target)

        # --- INSPIRE: techo real->real (split por paciente; operaciones independientes) ---
        strat_i = yi if _n_clases_ok(yi, spec["tipo"]) else None
        Xi_tr, Xi_te, yi_tr, yi_te = train_test_split(
            Xi, yi, test_size=0.3, random_state=SEED, stratify=strat_i)
        m_ins = hgb().fit(Xi_tr, yi_tr)
        within_ins = _eval(m_ins, Xi_te, yi_te, spec)   # techo

        # --- nuevo: split POR ESTUDIO (grupos disjuntos en train/test) ---
        ntr, nte = next(GroupShuffleSplit(1, test_size=0.3, random_state=SEED)
                        .split(Xn, yn, groups=gn))
        Xn_tr, Xn_te, yn_tr, yn_te = Xn.iloc[ntr], Xn.iloc[nte], yn[ntr], yn[nte]

        # TSTR (sint+real -> real): entrenar en TODO el nuevo, evaluar en test real de INSPIRE
        m_full = hgb().fit(Xn, yn)
        tstr = _eval(m_full, Xi_te, yi_te, spec)

        # BASELINE (item 5): entrenar SOLO con TODOS los casos reales extraídos de la
        # base (no solo los que caen en la muestra), mismo test real de INSPIRE.
        base = None
        n_base = 0
        if reales is not None:
            Xr, yr, _, _ = _xy(reales, target)
            n_base = int(len(yr))
            if n_base >= 50 and _n_clases_ok(yr, spec["tipo"]):
                base = _eval(hgb().fit(Xr, yr), Xi_te, yi_te, spec)

        # within nuevo (sanity, ya SIN fuga por estudio) y TRTS (real->sint)
        within_new = _eval(hgb().fit(Xn_tr, yn_tr), Xn_te, yn_te, spec)
        trts = _eval(m_ins, Xn_te, yn_te, spec)

        den = within_ins[clave] - 0.5

        def ret_azar(v):   # retención de la señal POR ENCIMA DEL AZAR (0.5)
            return round((v - 0.5) / den, 4) if den > 0 else None

        res[target] = {
            "tipo": spec["tipo"], "metrica": clave, "feats": spec["feats"],
            "n_inspire": int(len(yi)), "n_nuevo": int(len(yn)),
            "n_reales_baseline": n_base,
            "n_estudios_nuevo": int(len(np.unique(gn))),
            "within_inspire": within_ins,
            "tstr_sint_a_real": tstr,
            "baseline_solo_reales": base,
            "within_nuevo": within_new, "trts_real_a_sint": trts,
            "gap_transfer_tstr": round(within_ins[clave] - tstr[clave], 4),
            "retencion_tstr": round(tstr[clave] / within_ins[clave], 4) if within_ins[clave] else None,
            "retencion_azar_tstr": ret_azar(tstr[clave]),
            "retencion_azar_baseline": ret_azar(base[clave]) if base else None,
        }
        if base and den > 0:
            res[target]["contribucion_sintetica_azar"] = round(
                ret_azar(tstr[clave]) - ret_azar(base[clave]), 4)
        if spec["tipo"] == "bin":
            res[target]["prevalencia_inspire"] = round(float(yi.mean()), 4)
            res[target]["prevalencia_nuevo"] = round(float(yn.mean()), 4)
    return res


# ===================================================================== FIGURAS
def figuras(ins, nue, dist, c2, trans):
    os.makedirs(OUT, exist_ok=True)
    # 1. continuas
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for ax, c in zip(axes, ["age", "bmi", "asa"]):
        ax.hist(ins[c].dropna(), bins=30, density=True, alpha=0.55, label="INSPIRE")
        ax.hist(nue[c].dropna(), bins=30, density=True, alpha=0.55, label="Nuevo")
        ax.set_title(f"{c}  (KS={dist['continuas'][c]['ks_stat']})")
        ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_continuas.png"), dpi=110); plt.close(fig)
    # 2. categóricas
    fig, axes = plt.subplots(1, 3, figsize=(15, 4))
    for ax, c in zip(axes, ["sex", "group", "technique"]):
        d = dist["categoricas"][c]
        x = np.arange(len(d["niveles"])); w = 0.4
        ax.bar(x - w/2, d["inspire_prop"], w, label="INSPIRE")
        ax.bar(x + w/2, d["nuevo_prop"], w, label="Nuevo")
        ax.set_xticks(x); ax.set_xticklabels(d["niveles"], rotation=45, ha="right", fontsize=8)
        ax.set_title(f"{c}  (TV={d['tv_distance']})"); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_categoricas.png"), dpi=110); plt.close(fig)
    # 3. transferencia: techo / baseline solo-reales / TSTR (sint+real)
    fig, ax = plt.subplots(figsize=(9, 4))
    labels = list(trans.keys()); x = np.arange(len(labels)); w = 0.26
    def val(t, k):
        d = trans[t].get(k)
        return d[trans[t]["metrica"]] if d else np.nan
    ax.bar(x - w, [val(t, "within_inspire") for t in labels], w, label="within INSPIRE (techo real)")
    ax.bar(x,     [val(t, "baseline_solo_reales") for t in labels], w, label="baseline: solo casos reales")
    ax.bar(x + w, [val(t, "tstr_sint_a_real") for t in labels], w, label="TSTR: sintético+real")
    ax.axhline(0.5, ls="--", c="gray", lw=1, label="azar (0.5)")
    ax.set_xticks(x); ax.set_xticklabels(labels); ax.set_ylim(0.4, 1.0)
    ax.set_ylabel("AUC"); ax.set_title("Transferencia a INSPIRE (train→test real)")
    ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_transferencia.png"), dpi=110); plt.close(fig)


# ===================================================================== INFORME
def _mil(n):
    return f"{int(n):,}".replace(",", ".")


def informe(dist, c2, trans, meta):
    L = ["# Validación por transferencia: INSPIRE vs dataset nuevo\n",
         f"Muestra: INSPIRE n={_mil(meta['n_inspire'])} · Nuevo n={_mil(meta['n_nuevo'])} "
         "(sintéticos+reales). Features compartidas: edad, sexo, IMC, ASA, grupo "
         "quirúrgico, técnica anestésica.\n"]

    L.append("## 1. Comparación distribucional\n")
    L.append("Continuas (KS = estadístico Kolmogorov-Smirnov, 0=idénticas; Wasserstein en unidades de la variable):\n")
    L.append("| Variable | INSPIRE media (sd) | Nuevo media (sd) | KS | Wasserstein |\n|---|---|---|---:|---:|")
    for c, d in dist["continuas"].items():
        L.append(f"| {c} | {d['inspire']['media']} ({d['inspire']['sd']}) | "
                 f"{d['nuevo']['media']} ({d['nuevo']['sd']}) | {d['ks_stat']} | {d['wasserstein']} |")
    L.append("\nCategóricas (TV = distancia de variación total, 0=idénticas, 1=disjuntas; JS en bits):\n")
    L.append("| Variable | TV | JS |\n|---|---:|---:|")
    for c, d in dist["categoricas"].items():
        L.append(f"| {c} | {d['tv_distance']} | {d['js_divergence']} |")
    L.append("\n![continuas](fig_continuas.png)\n\n![categoricas](fig_categoricas.png)\n")

    L.append("## 2. C2ST (¿distinguible real vs sintético?)\n")
    L.append(f"AUC validación cruzada = **{c2['auc_cv']} ± {c2['auc_cv_sd']}** "
             f"(n={_mil(c2['n_por_clase'])}/clase, balanceado). 0.5 = indistinguibles; 1.0 = perfectamente separables.\n")
    L.append("Importancia por permutación (caída de AUC al permutar cada feature):\n")
    L.append("| Feature | Importancia |\n|---|---:|")
    for f, v in c2["importancia_permutacion"].items():
        L.append(f"| {f} | {v} |")
    L.append("")

    def _f(v):
        return "—" if v is None else f"{v}"

    def _paz(v):
        return "—" if v is None else f"{v*100:.0f}%"

    L.append("## 3. Transferencia (entrenar → evaluar en test REAL de INSPIRE)\n")
    L.append("Todos los modelos se evalúan en el **mismo test real** de INSPIRE. Tres arranques "
             "de entrenamiento: (a) **techo** = el propio INSPIRE (train real→test real); "
             "(b) **baseline** = solo los casos clínicos reales extraídos de la literatura; "
             "(c) **TSTR** = dataset completo (sintético+real). La **retención sobre el azar** = "
             "(AUC−0.5)/(techo−0.5) mide qué fracción de la señal *por encima del azar* retiene "
             "cada arranque; la **contribución sintética** = retención(TSTR) − retención(baseline) "
             "es lo que aportan los sintéticos sobre usar solo los casos reales. La partición del "
             "dataset nuevo es **por estudio** (sin fuga de casi-duplicados).\n")
    L.append("| Objetivo | Métrica | Techo | Baseline (reales) | TSTR (sint+real) | Ret. azar baseline | Ret. azar TSTR | Contribución sint. |\n"
             "|---|---|---:|---:|---:|---:|---:|---:|")
    for t, d in trans.items():
        k = d["metrica"]
        b = d.get("baseline_solo_reales")
        L.append(f"| {t} | {k} | {d['within_inspire'][k]} | {_f(b[k] if b else None)} | "
                 f"{d['tstr_sint_a_real'][k]} | {_paz(d.get('retencion_azar_baseline'))} | "
                 f"{_paz(d.get('retencion_azar_tstr'))} | "
                 f"{_paz(d.get('contribucion_sintetica_azar'))} |")
    L.append("\n![transferencia](fig_transferencia.png)\n")
    L.append("Secundario (sanity): `within Nuevo` = train/test del dataset nuevo con partición "
             "por estudio; `TRTS` = train INSPIRE → test nuevo.\n")
    L.append("| Objetivo | within Nuevo | TRTS (real→sint) | nº estudios | n reales (baseline) |\n"
             "|---|---:|---:|---:|---:|")
    for t, d in trans.items():
        k = d["metrica"]
        L.append(f"| {t} | {d['within_nuevo'][k]} | {d['trts_real_a_sint'][k]} | "
                 f"{d['n_estudios_nuevo']:,} | {d['n_reales_baseline']:,} |".replace(",", "."))
    L.append("\n### Prevalencias (objetivo binario ASA≥3)\n")
    a = trans["asa_ge3"]
    L.append(f"- INSPIRE: {a['prevalencia_inspire']*100:.1f}%  ·  Nuevo: {a['prevalencia_nuevo']*100:.1f}%\n")

    L.append("## 4. Lectura\n")
    ra = trans["asa_ge3"]; rg = trans["group"]; rt = trans["technique"]
    contribs = [d.get("contribucion_sintetica_azar") for d in (ra, rg, rt)]
    contribs = [c for c in contribs if c is not None]
    rt_tstr = [d.get("retencion_azar_tstr") for d in (ra, rg, rt)]
    rt_tstr = [c for c in rt_tstr if c is not None]
    rt_base = [d.get("retencion_azar_baseline") for d in (ra, rg, rt)]
    rt_base = [c for c in rt_base if c is not None]
    if rt_tstr and rt_base:
        L.append(
            f"**Veredicto.** Medido como retención de la señal *por encima del azar* y con "
            f"partición por estudio, el dataset completo (sintético+real) retiene entre "
            f"{min(rt_tstr)*100:.0f}% y {max(rt_tstr)*100:.0f}% del techo de INSPIRE, frente a "
            f"{min(rt_base)*100:.0f}%–{max(rt_base)*100:.0f}% entrenando solo con los casos "
            f"clínicos reales. **La aportación atribuible a la síntesis** (contribución sintética) "
            f"está entre {min(contribs)*100:+.0f} y {max(contribs)*100:+.0f} puntos de retención "
            f"según el objetivo. Esa diferencia —no el 'retiene el 90%' a secas— es la cifra "
            f"honesta: separa lo que ya estaba en los casos reales de lo que añade expandir "
            f"por cópula.\n")
    L.append(
        f"- **Las distribuciones difieren (C2ST {c2['auc_cv']}, partición por estudio)** y no es "
        "un defecto: el dataset nuevo procede de la literatura global y de casos clínicos, no de "
        "un único centro coreano como INSPIRE. La separación la dominan la edad, la técnica/IMC y "
        "su completitud; ASA y sexo casi no separan. Lo que importa es que **las relaciones** "
        "transfieran.\n"
        f"- **Prevalencia muy distinta** (ASA≥3: {ra['prevalencia_nuevo']*100:.0f}% en el nuevo "
        f"vs {ra['prevalencia_inspire']*100:.0f}% en INSPIRE): el sintético es más grave (casos "
        "clínicos y cohortes sobre-representan pacientes complejos). El AUC mide **discriminación "
        "(ranking)**, independiente de la tasa base; para usar probabilidades absolutas haría "
        "falta recalibrar a la población diana.\n"
        "- **Partición por estudio**: `within Nuevo` y el C2ST agrupan por estudio de origen, de "
        "modo que los casi-duplicados sintéticos de una misma ficha no caen a la vez en train y "
        "test (antes inflaban estas métricas).\n"
        "- **Alcance** (ver análisis de prevalencias por grupo): la transferencia solo cubre el "
        "espacio estático compartido (edad, sexo, IMC, ASA, grupo, técnica). Las 202 variables "
        "`extra.*` se validan como **prevalencias por grupo quirúrgico**, no como asociaciones. "
        "Sin labs/constantes ni series temporales; INSPIRE es un solo centro, no una verdad "
        "global.\n")
    with open(os.path.join(OUT, "INFORME.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspire", default=os.path.join(PREP, "inspire.parquet"))
    ap.add_argument("--nuevo", default=os.path.join(PREP, "nuevo.parquet"))
    ap.add_argument("--reales", default=os.path.join(PREP, "reales.parquet"),
                    help="casos reales extraídos para el brazo baseline (item 5)")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()
    OUT = args.out
    os.makedirs(OUT, exist_ok=True)
    ins = pd.read_parquet(args.inspire)
    nue = pd.read_parquet(args.nuevo)
    reales = pd.read_parquet(args.reales) if os.path.exists(args.reales) else None
    meta = {"n_inspire": len(ins), "n_nuevo": len(nue),
            "n_reales": int(len(reales)) if reales is not None else 0}
    print("Distribucional...", flush=True)
    dist = distribucional(ins, nue)
    print("C2ST...", flush=True)
    c2 = c2st(ins, nue)
    print(f"  C2ST AUC={c2['auc_cv']}", flush=True)
    print(f"Transferencia TSTR/TRTS (baseline reales n={meta['n_reales']:,})...", flush=True)
    trans = transferencia(ins, nue, reales)
    for t, d in trans.items():
        k = d["metrica"]
        b = d.get("baseline_solo_reales")
        bk = b[k] if b else None
        print(f"  {t}: techo={d['within_inspire'][k]} baseline={bk} tstr={d['tstr_sint_a_real'][k]} "
              f"| ret_azar base={d.get('retencion_azar_baseline')} tstr={d.get('retencion_azar_tstr')} "
              f"contrib={d.get('contribucion_sintetica_azar')}", flush=True)
    print("Figuras + informe...", flush=True)
    figuras(ins, nue, dist, c2, trans)
    metrics = {"meta": meta, "distribucional": dist, "c2st": c2, "transferencia": trans}
    with open(os.path.join(OUT, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    informe(dist, c2, trans, meta)
    print("Listo ->", OUT, flush=True)


if __name__ == "__main__":
    main()
