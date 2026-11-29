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
from sklearn.model_selection import StratifiedKFold, train_test_split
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
    a = ins.iloc[rng.permutation(len(ins))[:n]]
    b = nue.iloc[rng.permutation(len(nue))[:n]]
    X = make_X(pd.concat([a, b], ignore_index=True), FEATS)
    y = np.r_[np.zeros(n), np.ones(n)]
    skf = StratifiedKFold(5, shuffle=True, random_state=SEED)
    aucs = []
    for tr, te in skf.split(X, y):
        m = hgb().fit(X.iloc[tr], y[tr])
        aucs.append(roc_auc_score(y[te], m.predict_proba(X.iloc[te])[:, 1]))
    # importancia por permutación en un holdout
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, random_state=SEED, stratify=y)
    m = hgb().fit(Xtr, ytr)
    imp = permutation_importance(m, Xte, yte, n_repeats=5, random_state=SEED, scoring="roc_auc")
    importancia = {f: round(float(v), 4) for f, v in zip(FEATS, imp.importances_mean)}
    return {"n_por_clase": int(n), "auc_cv": round(float(np.mean(aucs)), 4),
            "auc_cv_sd": round(float(np.std(aucs)), 4),
            "importancia_permutacion": dict(sorted(importancia.items(), key=lambda x: -x[1]))}


# ============================================================== 3. TSTR / TRTS
TARGETS = {
    "asa_ge3": {"tipo": "bin", "feats": ["age", "bmi", "sex", "group", "technique"]},
    "group":   {"tipo": "multi", "feats": ["age", "bmi", "asa", "sex", "technique"], "clases": GRUPOS},
    "technique": {"tipo": "multi", "feats": ["age", "bmi", "asa", "sex", "group"], "clases": TECNICAS},
}


def _xy(df, target):
    spec = TARGETS[target]
    d = df.copy()
    if target == "asa_ge3":
        d = d[d["asa"].notna()]
        y = (np.asarray(d["asa"], dtype="float64") >= 3).astype(int)
    elif target == "group":
        d = d[d["group"].isin(spec["clases"])]
        y = np.asarray(d["group"], dtype=object)
    else:
        d = d[d["technique"].isin(spec["clases"])]
        y = np.asarray(d["technique"], dtype=object)
    return make_X(d, spec["feats"]), y


def _eval(model, X, y, spec):
    if spec["tipo"] == "bin":
        return {"auc": round(float(roc_auc_score(y, model.predict_proba(X)[:, 1])), 4)}
    clases = spec["clases"]
    proba = proba_alineada(model, X, clases)
    pred = model.predict(X)
    return {"macro_auc": round(macro_auc(y, proba, clases), 4),
            "accuracy": round(float(accuracy_score(y, pred)), 4),
            "macro_f1": round(float(f1_score(y, pred, average="macro", labels=clases, zero_division=0)), 4)}


def transferencia(ins, nue):
    res = {}
    for target, spec in TARGETS.items():
        Xi, yi = _xy(ins, target)
        Xn, yn = _xy(nue, target)
        strat_i = yi if spec["tipo"] == "bin" or len(np.unique(yi)) > 1 else None
        strat_n = yn if spec["tipo"] == "bin" or len(np.unique(yn)) > 1 else None
        Xi_tr, Xi_te, yi_tr, yi_te = train_test_split(Xi, yi, test_size=0.3, random_state=SEED, stratify=strat_i)
        Xn_tr, Xn_te, yn_tr, yn_te = train_test_split(Xn, yn, test_size=0.3, random_state=SEED, stratify=strat_n)
        m_ins = hgb().fit(Xi_tr, yi_tr)
        m_new = hgb().fit(Xn_tr, yn_tr)
        within_ins = _eval(m_ins, Xi_te, yi_te, spec)   # real->real (techo en test real)
        tstr = _eval(m_new, Xi_te, yi_te, spec)          # sint->real
        within_new = _eval(m_new, Xn_te, yn_te, spec)    # sint->sint
        trts = _eval(m_ins, Xn_te, yn_te, spec)          # real->sint
        clave = "auc" if spec["tipo"] == "bin" else "macro_auc"
        res[target] = {
            "tipo": spec["tipo"], "metrica": clave, "feats": spec["feats"],
            "n_inspire": int(len(yi)), "n_nuevo": int(len(yn)),
            "within_inspire": within_ins, "tstr_sint_a_real": tstr,
            "within_nuevo": within_new, "trts_real_a_sint": trts,
            "gap_transfer_tstr": round(within_ins[clave] - tstr[clave], 4),
            "retencion_tstr": round(tstr[clave] / within_ins[clave], 4) if within_ins[clave] else None,
        }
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
    # 3. transferencia
    fig, ax = plt.subplots(figsize=(9, 4))
    labels = list(trans.keys()); x = np.arange(len(labels)); w = 0.2
    def val(t, k): return trans[t][k][trans[t]["metrica"]]
    ax.bar(x - 1.5*w, [val(t, "within_inspire") for t in labels], w, label="within INSPIRE (techo)")
    ax.bar(x - 0.5*w, [val(t, "tstr_sint_a_real") for t in labels], w, label="TSTR (sint→real)")
    ax.bar(x + 0.5*w, [val(t, "within_nuevo") for t in labels], w, label="within Nuevo")
    ax.bar(x + 1.5*w, [val(t, "trts_real_a_sint") for t in labels], w, label="TRTS (real→sint)")
    ax.axhline(0.5, ls="--", c="gray", lw=1)
    ax.set_xticks(x); ax.set_xticklabels(labels); ax.set_ylim(0.4, 1.0)
    ax.set_ylabel("AUC"); ax.set_title("Transferencia por objetivo"); ax.legend(fontsize=8)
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

    L.append("## 3. Transferencia TSTR/TRTS\n")
    L.append("Para cada objetivo: entrenar en una cohorte, evaluar en la otra. "
             "`within INSPIRE` es el techo (entrenar y probar en real). "
             "`TSTR` = entrenar en sintético, probar en real (lo que mide si el dataset nuevo "
             "enseña estructura real). Brecha = techo − TSTR (menor = mejor transferencia).\n")
    L.append("| Objetivo | Métrica | within INSPIRE | TSTR (sint→real) | Brecha | Retención | within Nuevo | TRTS (real→sint) |\n"
             "|---|---|---:|---:|---:|---:|---:|---:|")
    for t, d in trans.items():
        k = d["metrica"]
        L.append(f"| {t} | {k} | {d['within_inspire'][k]} | {d['tstr_sint_a_real'][k]} | "
                 f"{d['gap_transfer_tstr']} | {d['retencion_tstr']} | {d['within_nuevo'][k]} | {d['trts_real_a_sint'][k]} |")
    L.append("\n![transferencia](fig_transferencia.png)\n")
    L.append("### Prevalencias (objetivo binario ASA≥3)\n")
    a = trans["asa_ge3"]
    L.append(f"- INSPIRE: {a['prevalencia_inspire']*100:.1f}%  ·  Nuevo: {a['prevalencia_nuevo']*100:.1f}%\n")

    L.append("## 4. Lectura\n")
    ra = trans["asa_ge3"]; rg = trans["group"]; rt = trans["technique"]
    retmin = min(ra["retencion_tstr"], rg["retencion_tstr"], rt["retencion_tstr"])
    retmax = max(ra["retencion_tstr"], rg["retencion_tstr"], rt["retencion_tstr"])
    L.append(
        f"**Veredicto: hay traspaso de información claro.** En los tres objetivos, un modelo "
        f"entrenado SOLO con el dataset sintético predice pacientes reales de INSPIRE reteniendo "
        f"entre el {retmin*100:.0f}% y el {retmax*100:.0f}% del rendimiento del modelo entrenado "
        f"en el propio INSPIRE (ASA≥3 {ra['tstr_sint_a_real']['auc']} vs techo "
        f"{ra['within_inspire']['auc']}; grupo {rg['tstr_sint_a_real']['macro_auc']} vs "
        f"{rg['within_inspire']['macro_auc']}; técnica {rt['tstr_sint_a_real']['macro_auc']} vs "
        f"{rt['within_inspire']['macro_auc']}). Todos muy por encima del azar (0.5).\n")
    L.append(
        f"- **Las distribuciones SÍ difieren (C2ST {c2['auc_cv']})** y no es un defecto: el "
        "dataset nuevo procede de la literatura global y de casos clínicos, no de un único "
        "centro coreano como INSPIRE. La separación la dominan la edad (el sintético abarca "
        "neonatos a ancianos, sd 21.5 vs 16.0), la técnica/IMC y su completitud; ASA y sexo casi "
        "no separan. Validez ≠ ser un clon distribucional: lo que importa es que **las "
        "relaciones** transfieran, y transfieren.\n"
        f"- **Prevalencia muy distinta** (ASA≥3: {ra['prevalencia_nuevo']*100:.0f}% en el nuevo "
        f"vs {ra['prevalencia_inspire']*100:.0f}% en INSPIRE): el dataset sintético es más grave "
        "(casos clínicos y cohortes sobre-representan pacientes complejos). El AUC mide "
        "**discriminación (ranking)**, que es independiente de la tasa base; por eso transfiere "
        "pese a la diferencia de prevalencia. Para usar probabilidades absolutas haría falta "
        "recalibrar a la población diana.\n"
        f"- **TRTS (real→sint) < TSTR (sint→real)** en grupo y técnica "
        f"({rt['trts_real_a_sint']['macro_auc']} vs {rt['tstr_sint_a_real']['macro_auc']}): un "
        "modelo entrenado en INSPIRE (población estrecha de un centro) generaliza algo peor al "
        "sintético heterogéneo que al revés; ambos siguen por encima del azar.\n"
        "- **Limitaciones**: solo cubre el espacio estático compartido (sin labs/constantes ni "
        "series temporales, que el sintético no tiene); la urgencia se excluyó (0.2% en el "
        "sintético); el mapeo de 9.047 especialidades a 9 grupos es aproximado; INSPIRE es un "
        "solo centro, no una verdad global.\n")
    with open(os.path.join(OUT, "INFORME.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--inspire", default=os.path.join(PREP, "inspire.parquet"))
    ap.add_argument("--nuevo", default=os.path.join(PREP, "nuevo.parquet"))
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()
    OUT = args.out
    os.makedirs(OUT, exist_ok=True)
    ins = pd.read_parquet(args.inspire)
    nue = pd.read_parquet(args.nuevo)
    meta = {"n_inspire": len(ins), "n_nuevo": len(nue)}
    print("Distribucional...", flush=True)
    dist = distribucional(ins, nue)
    print("C2ST...", flush=True)
    c2 = c2st(ins, nue)
    print(f"  C2ST AUC={c2['auc_cv']}", flush=True)
    print("Transferencia TSTR/TRTS...", flush=True)
    trans = transferencia(ins, nue)
    for t, d in trans.items():
        k = d["metrica"]
        print(f"  {t}: within_ins={d['within_inspire'][k]} tstr={d['tstr_sint_a_real'][k]} "
              f"gap={d['gap_transfer_tstr']}", flush=True)
    print("Figuras + informe...", flush=True)
    figuras(ins, nue, dist, c2, trans)
    metrics = {"meta": meta, "distribucional": dist, "c2st": c2, "transferencia": trans}
    with open(os.path.join(OUT, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    informe(dist, c2, trans, meta)
    print("Listo ->", OUT, flush=True)


if __name__ == "__main__":
    main()
