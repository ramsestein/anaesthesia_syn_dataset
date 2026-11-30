# -*- coding: utf-8 -*-
"""Pretrain on the synthetic dataset, then recalibrate with a small LOCAL sample.

Question: is the dataset a good base to train on and then adapt locally? For each
local site (INSPIRE, MIMIC-IV, eICU) and target, a fixed 30% local test set is held
out and models are compared as the number of available local patients n grows:

  - local_only : HGB trained on the n local patients only.
  - zero_shot  : model trained on the synthetic dataset, applied as is.
  - recal      : zero_shot + multinomial logistic recalibration fitted on the n local
                 patients (inputs = log-probabilities of the synthetic model).
  - stack      : HGB on the n local patients with the original features PLUS the
                 synthetic model's log-probabilities (fine-tuning by stacking).
  - ceiling    : HGB trained on the whole local training pool.

Metrics: discrimination (AUC / macro-AUC) and calibration (log-loss). Every n is
repeated over independent random local subsamples; all arms see the SAME subsamples,
so differences against local_only are paired. Intervals are 95% t-intervals of the
mean over subsamples (uncertainty from which local patients happen to be available).

Usage:
  .venv/Scripts/python.exe -I scripts/local_recalibration.py --out results/local_recalibration
"""
import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts", "validacion_inspire"))
import analisis as A

SEED = A.SEED
REPS = {100: 20, 300: 20, 1000: 20, 3000: 20, 10000: 10, 30000: 5}
BASES = {"permissive": "permisivo", "nc": "nc", "combined": "juntos"}


def fit_local(X, y):
    """Same learner as the rest of the validation, with early stopping so small local
    samples are not penalised by overfitting. If a class is too rare for the internal
    validation split, fall back to a short fixed-length fit."""
    kw = dict(learning_rate=0.08, l2_regularization=1.0,
              categorical_features="from_dtype", random_state=SEED)
    try:
        return HistGradientBoostingClassifier(
            max_iter=250, early_stopping=True, validation_fraction=0.2,
            n_iter_no_change=10, **kw).fit(X, y)
    except ValueError:
        return HistGradientBoostingClassifier(max_iter=60, early_stopping=False, **kw).fit(X, y)


def xy(df, target, feats, clases):
    if target == "asa_ge3":
        d = df[df["asa"].notna()]
        y = (np.asarray(d["asa"], dtype="float64") >= 3).astype(int)
    else:
        d = df[df[target].isin(clases)]
        y = np.asarray(d[target], dtype=object)
    return A.make_X(d, feats), y


def score(y, p, clases):
    idx = {c: i for i, c in enumerate(clases)}
    if len(clases) == 2:
        auc = float(roc_auc_score((y == clases[1]).astype(int), p[:, 1]))
    else:
        auc = A.macro_auc(y, p, clases)
    q = np.clip(p, 1e-6, None)
    q = q / q.sum(axis=1, keepdims=True)
    ll = float(-np.mean(np.log(q[np.arange(len(y)), [idx[v] for v in y]])))
    return auc, ll


def logp(model, X, clases):
    return np.log(np.clip(A.proba_alineada(model, X, clases), 1e-6, None))


def with_z(X, Z):
    X2 = X.reset_index(drop=True).copy()
    for j in range(Z.shape[1]):
        X2[f"z{j}"] = Z[:, j]
    return X2


def mean_ci(v):
    v = np.asarray(v, float)
    m = float(v.mean())
    h = float(stats.t.ppf(0.975, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v))) if len(v) > 1 else 0.0
    return {"est": round(m, 4), "lo": round(m - h, 4), "hi": round(m + h, 4)}


def pack(v):
    a = np.asarray(v, float)
    return {"auc": mean_ci(a[:, 0]), "logloss": mean_ci(a[:, 1])}


def pack_diff(v, ref):
    a, r = np.asarray(v, float), np.asarray(ref, float)
    return {"auc": mean_ci(a[:, 0] - r[:, 0]), "logloss": mean_ci(a[:, 1] - r[:, 1])}


def tasks():
    ins = pd.read_parquet(os.path.join(RAIZ, "results", "inspire", "prep", "inspire.parquet"))
    coh = pd.read_parquet(os.path.join(RAIZ, "results", "cohorte_quirurgica", "prep", "cohorte.parquet"))
    out = []
    for t, spec in A.TARGETS.items():
        clases = [0, 1] if spec["tipo"] == "bin" else spec["clases"]
        out.append((f"INSPIRE / {t}", ins, t, spec["feats"], clases))
    for site in ("mimic", "eicu"):
        out.append((f"{'MIMIC' if site == 'mimic' else 'eICU'} / group",
                    coh[coh.cohort == site], "group", ["age", "bmi", "sex"], A.GRUPOS))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(RAIZ, "results", "local_recalibration"))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    syn = {b: pd.read_parquet(os.path.join(RAIZ, "results", d, "inspire", "prep", "nuevo.parquet"))
           for b, d in BASES.items()}
    res = {"reps": {str(k): v for k, v in REPS.items()}, "tasks": {}}

    for nombre, local, target, feats, clases in tasks():
        X, y = xy(local, target, feats, clases)
        X = X.reset_index(drop=True)
        tr, te = train_test_split(np.arange(len(y)), test_size=0.3, random_state=SEED, stratify=y)
        Xte, yte = X.iloc[te], y[te]
        sizes = [n for n in REPS if n <= len(tr)]
        print(f"=== {nombre}: pool {len(tr):,} test {len(te):,}", flush=True)
        c_auc, c_ll = score(yte, A.proba_alineada(A.hgb().fit(X.iloc[tr], y[tr]), Xte, clases), clases)
        T = {"n_pool": int(len(tr)), "n_test": int(len(te)),
             "ceiling": {"auc": round(c_auc, 4), "logloss": round(c_ll, 4)},
             "local_only": {}, "bases": {}}

        subs, raw_local = {}, {}
        for n in sizes:
            subs[n] = []
            for r in range(REPS[n]):
                rng = np.random.default_rng(SEED * 100000 + n * 100 + r)
                for _ in range(50):
                    s = rng.choice(tr, n, replace=False)
                    if len(np.unique(y[s])) > 1:
                        break
                subs[n].append(s)
            raw_local[n] = [score(yte, A.proba_alineada(fit_local(X.iloc[s], y[s]), Xte, clases), clases)
                            for s in subs[n]]
            T["local_only"][n] = pack(raw_local[n])
            print(f"  local_only n={n}: {T['local_only'][n]['auc']}", flush=True)

        cl_s = [str(c) for c in clases]
        yte_s = yte.astype(str)
        for base, df in syn.items():
            Xs, ys = xy(df, target, feats, clases)
            m = A.hgb().fit(Xs, ys)
            Zall = logp(m, X, clases)
            z_auc, z_ll = score(yte, np.exp(Zall[te]), clases)
            Bd = {"zero_shot": {"auc": round(z_auc, 4), "logloss": round(z_ll, 4)},
                  "recal": {}, "stack": {}, "recal_minus_local": {}, "stack_minus_local": {}}
            for n in sizes:
                vr, vs = [], []
                for s in subs[n]:
                    lr = LogisticRegression(max_iter=2000).fit(Zall[s], y[s].astype(str))
                    vr.append(score(yte_s, A.proba_alineada(lr, Zall[te], cl_s), cl_s))
                    st = fit_local(with_z(X.iloc[s], Zall[s]), y[s])
                    vs.append(score(yte, A.proba_alineada(st, with_z(Xte, Zall[te]), clases), clases))
                Bd["recal"][n], Bd["stack"][n] = pack(vr), pack(vs)
                Bd["recal_minus_local"][n] = pack_diff(vr, raw_local[n])
                Bd["stack_minus_local"][n] = pack_diff(vs, raw_local[n])
            T["bases"][base] = Bd
            print(f"  {base}: zero_shot={Bd['zero_shot']} | recal-local AUC " + " ".join(
                f"n={n}:{Bd['recal_minus_local'][n]['auc']['est']:+.3f}" for n in sizes), flush=True)
        res["tasks"][nombre] = T
        with open(os.path.join(args.out, "metrics.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)

    report(res, args.out)
    print("->", args.out, flush=True)


def _c(d):
    return f"{d['est']:.3f} [{d['lo']:.3f}, {d['hi']:.3f}]"


def _d(d):
    sig = "" if d["lo"] <= 0 <= d["hi"] else " *"
    return f"{d['est']:+.3f} [{d['lo']:+.3f}, {d['hi']:+.3f}]{sig}"


def report(res, out):
    names = list(res["tasks"])
    for base in BASES:
        fig, axes = plt.subplots(2, len(names), figsize=(4 * len(names), 6.5), squeeze=False)
        for j, nm in enumerate(names):
            T = res["tasks"][nm]; Bd = T["bases"][base]
            ks = list(T["local_only"]); ns = [int(n) for n in ks]
            for i, k in enumerate(["auc", "logloss"]):
                ax = axes[i][j]
                for d, mk, lab in ((T["local_only"], "o-", "local only"),
                                   (Bd["recal"], "s-", "synthetic + recalibration"),
                                   (Bd["stack"], "^-", "synthetic + stacking")):
                    ax.plot(ns, [d[n][k]["est"] for n in ks], mk, label=lab, ms=4)
                    ax.fill_between(ns, [d[n][k]["lo"] for n in ks], [d[n][k]["hi"] for n in ks], alpha=0.2)
                ax.axhline(Bd["zero_shot"][k], ls="--", c="gray", label="synthetic, zero-shot")
                ax.axhline(T["ceiling"][k], ls=":", c="k", label="ceiling (all local data)")
                ax.set_xscale("log")
                if i == 0:
                    ax.set_title(nm, fontsize=9)
                ax.set_ylabel("AUC" if k == "auc" else "log-loss")
                if i == 1:
                    ax.set_xlabel("local patients available (n)")
        axes[0][0].legend(fontsize=7)
        fig.tight_layout(); fig.savefig(os.path.join(out, f"fig_{base}.png"), dpi=110); plt.close(fig)

    L = ["# Pretraining on the synthetic dataset and recalibrating locally\n",
         "For each local site and target, a fixed 30% local test set is held out. Models are "
         "compared as the number of local training patients *n* grows: **local only** (trained on "
         "the *n* local patients), **zero-shot** (trained on the synthetic dataset, applied as is), "
         "**recal** (zero-shot + logistic recalibration on the *n* local patients), **stack** "
         "(local model that also receives the synthetic model's log-probabilities) and the "
         "**ceiling** (trained on the whole local pool). AUC = discrimination (macro-AUC for "
         "multi-class targets); log-loss = calibration (lower is better).\n",
         "Values are mean [95% CI] over independent random local subsamples ("
         + ", ".join(f"{v} at n={int(k):,}" for k, v in res["reps"].items())
         + "). All arms use the same subsamples; differences are paired and `*` marks a 95% CI "
         "that excludes 0.\n"]
    for base in BASES:
        L.append(f"## Base: {base}\n")
        L.append(f"![{base}](fig_{base}.png)\n")
        for nm in names:
            T = res["tasks"][nm]; Bd = T["bases"][base]
            L.append(f"### {nm}\n")
            L.append(f"Ceiling: AUC {T['ceiling']['auc']}, log-loss {T['ceiling']['logloss']} "
                     f"(n={T['n_pool']:,}). Zero-shot: AUC {Bd['zero_shot']['auc']}, "
                     f"log-loss {Bd['zero_shot']['logloss']}.\n")
            L.append("| n local | AUC local only | AUC recal | AUC stack | recal - local | stack - local |")
            L.append("|---:|---:|---:|---:|---:|---:|")
            for n in T["local_only"]:
                L.append(f"| {int(n):,} | {_c(T['local_only'][n]['auc'])} | {_c(Bd['recal'][n]['auc'])} | "
                         f"{_c(Bd['stack'][n]['auc'])} | {_d(Bd['recal_minus_local'][n]['auc'])} | "
                         f"{_d(Bd['stack_minus_local'][n]['auc'])} |")
            L.append("")
            L.append("| n local | log-loss local only | log-loss recal | log-loss stack | recal - local | stack - local |")
            L.append("|---:|---:|---:|---:|---:|---:|")
            for n in T["local_only"]:
                L.append(f"| {int(n):,} | {_c(T['local_only'][n]['logloss'])} | {_c(Bd['recal'][n]['logloss'])} | "
                         f"{_c(Bd['stack'][n]['logloss'])} | {_d(Bd['recal_minus_local'][n]['logloss'])} | "
                         f"{_d(Bd['stack_minus_local'][n]['logloss'])} |")
            L.append("")
    with open(os.path.join(out, "REPORT.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


if __name__ == "__main__":
    main()
