# -*- coding: utf-8 -*-
"""Transfer validation with bootstrap confidence intervals and a real-to-real reference.

Part A - INSPIRE test set (targets ASA>=3, surgical group, technique):
    ceiling (trained on INSPIRE), baseline (real extracted cases only) and TSTR (full
    dataset) for each base, with 95% CIs for AUC, over-chance retention and the
    synthetic contribution (retention TSTR - retention baseline).

Part B - MIMIC-IV / eICU test sets (surgical group from age, sex, BMI):
    how much signal survives when the model comes from ANOTHER REAL cohort
    (INSPIRE -> ICU, MIMIC <-> eICU) versus from the synthetic dataset, with 95% CIs
    and the paired difference synthetic - real-to-real.

CIs are percentile bootstrap over the test set (paired across arms: every arm is
scored on the same resamples). Models and training samples are fixed, so the CIs
describe test-set sampling uncertainty.

Usage:
  .venv/Scripts/python.exe -I scripts/transfer_with_ci.py --out results/transfer_ci
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts", "validacion_inspire"))
import analisis as A

SEED = A.SEED
BASES = {"permissive": "permisivo", "nc": "nc", "combined": "juntos"}
ICU_FEATS = ["age", "bmi", "sex"]


# ------------------------------------------------------------------ fast weighted AUC
class Scorer:
    """Macro-AUC of a fixed score matrix under bootstrap weights (ties handled)."""

    def __init__(self, S, Y):
        self.Y = Y                                   # (n, k) bool one-vs-rest labels
        self.inv, self.G = [], []
        for j in range(S.shape[1]):
            _, inv = np.unique(S[:, j], return_inverse=True)
            self.inv.append(inv); self.G.append(int(inv.max()) + 1)

    def auc(self, w):
        out = []
        for j in range(self.Y.shape[1]):
            pos = w * self.Y[:, j]
            neg = w - pos
            sp, sn = pos.sum(), neg.sum()
            if sp == 0 or sn == 0:
                continue
            wp = np.bincount(self.inv[j], pos, self.G[j])
            wn = np.bincount(self.inv[j], neg, self.G[j])
            below = np.cumsum(wn) - wn
            out.append(float((wp * (below + 0.5 * wn)).sum() / (sp * sn)))
        return float(np.mean(out))


def bootstrap(scorers, n, B, seed):
    """Point estimate and B paired bootstrap replicates of every arm's AUC."""
    rng = np.random.default_rng(seed)
    ones = np.ones(n)
    point = {k: s.auc(ones) for k, s in scorers.items()}
    reps = {k: np.empty(B) for k in scorers}
    for b in range(B):
        w = np.bincount(rng.integers(0, n, n), minlength=n).astype(float)
        for k, s in scorers.items():
            reps[k][b] = s.auc(w)
    return point, reps


def ci(point, reps):
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return {"est": round(float(point), 4), "lo": round(float(lo), 4), "hi": round(float(hi), 4)}


def scores(model, X, clases, binary):
    if binary:
        return A.proba_alineada(model, X, [0, 1])[:, [1]]
    return A.proba_alineada(model, X, clases)


def summarize(point, reps, ceiling="ceiling"):
    """AUC and over-chance retention (vs the ceiling arm) with CIs for every arm."""
    out = {}
    for k in point:
        out[k] = {"auc": ci(point[k], reps[k])}
        if k != ceiling:
            out[k]["retention"] = ci((point[k] - 0.5) / (point[ceiling] - 0.5),
                                     (reps[k] - 0.5) / (reps[ceiling] - 0.5))
    return out


def diff_ret(point, reps, a, b, ceiling="ceiling"):
    """CI of retention(a) - retention(b), paired."""
    f = lambda d, k: (d[k] - 0.5) / (d[ceiling] - 0.5)
    return ci(f(point, a) - f(point, b), f(reps, a) - f(reps, b))


# ------------------------------------------------------------------------- Part A
def part_a(B):
    ins = pd.read_parquet(os.path.join(RAIZ, "results", "inspire", "prep", "inspire.parquet"))
    res = {}
    for target, spec in A.TARGETS.items():
        binary = spec["tipo"] == "bin"
        clases = [1] if binary else spec["clases"]
        Xi, yi, _, _ = A._xy(ins, target)
        Xtr, Xte, ytr, yte = train_test_split(Xi, yi, test_size=0.3, random_state=SEED, stratify=yi)
        Y = np.stack([np.asarray(yte) == c for c in clases], axis=1)
        sc = {"ceiling": Scorer(scores(A.hgb().fit(Xtr, ytr), Xte, spec.get("clases"), binary), Y)}
        for base, d in BASES.items():
            prep = os.path.join(RAIZ, "results", d, "inspire", "prep")
            for arm, fich in (("tstr", "nuevo.parquet"), ("baseline", "reales.parquet")):
                X, y, _, _ = A._xy(pd.read_parquet(os.path.join(prep, fich)), target)
                sc[f"{arm}_{base}"] = Scorer(scores(A.hgb().fit(X, y), Xte, spec.get("clases"), binary), Y)
        point, reps = bootstrap(sc, len(yte), B, SEED)
        r = {"n_test": int(len(yte)), "arms": summarize(point, reps), "contribution": {}}
        for base in BASES:
            r["contribution"][base] = diff_ret(point, reps, f"tstr_{base}", f"baseline_{base}")
        res[target] = r
        print(f"A {target}: ceiling {r['arms']['ceiling']['auc']} | " + " | ".join(
            f"{b} tstr ret {r['arms'][f'tstr_{b}']['retention']} contrib {r['contribution'][b]}"
            for b in BASES), flush=True)
    return res


# ------------------------------------------------------------------------- Part B
def _fit_group(df):
    d = df[df["group"].isin(A.GRUPOS)]
    return A.hgb().fit(A.make_X(d, ICU_FEATS), np.asarray(d["group"], dtype=object))


def part_b(B):
    coh = pd.read_parquet(os.path.join(RAIZ, "results", "cohorte_quirurgica", "prep", "cohorte.parquet"))
    coh = coh[coh["group"].isin(A.GRUPOS)].reset_index(drop=True)
    ins = pd.read_parquet(os.path.join(RAIZ, "results", "inspire", "prep", "inspire.parquet"))
    tr_idx, te_idx = train_test_split(np.arange(len(coh)), test_size=0.3, random_state=SEED,
                                      stratify=coh["group"])
    ctr, cte = coh.iloc[tr_idx], coh.iloc[te_idx]
    shared = {"inspire": _fit_group(ins)}
    for base, d in BASES.items():
        prep = os.path.join(RAIZ, "results", d, "inspire", "prep")
        shared[f"synthetic_{base}"] = _fit_group(pd.read_parquet(os.path.join(prep, "nuevo.parquet")))
        shared[f"real_cases_{base}"] = _fit_group(pd.read_parquet(os.path.join(prep, "reales.parquet")))
    site_models = {s: _fit_group(ctr[ctr.cohort == s]) for s in ("mimic", "eicu")}
    res = {}
    for nombre in ("mimic", "eicu", "icu_combined"):
        te = cte if nombre == "icu_combined" else cte[cte.cohort == nombre]
        Xte = A.make_X(te, ICU_FEATS)
        y = np.asarray(te["group"], dtype=object)
        Y = np.stack([y == c for c in A.GRUPOS], axis=1)
        models = {"ceiling": _fit_group(ctr) if nombre == "icu_combined" else site_models[nombre]}
        models.update(shared)
        if nombre == "mimic":
            models["other_icu"] = site_models["eicu"]
        if nombre == "eicu":
            models["other_icu"] = site_models["mimic"]
        sc = {k: Scorer(scores(m, Xte, A.GRUPOS, False), Y) for k, m in models.items()}
        point, reps = bootstrap(sc, len(y), B, SEED)
        r = {"n_test": int(len(y)), "arms": summarize(point, reps), "synthetic_minus_real": {}}
        for base in BASES:
            d = {"vs_inspire": diff_ret(point, reps, f"synthetic_{base}", "inspire"),
                 "vs_real_cases": diff_ret(point, reps, f"synthetic_{base}", f"real_cases_{base}")}
            if "other_icu" in models:
                d["vs_other_icu"] = diff_ret(point, reps, f"synthetic_{base}", "other_icu")
            r["synthetic_minus_real"][base] = d
        res[nombre] = r
        print(f"B {nombre}: " + " | ".join(
            f"{k} ret {v['retention']}" for k, v in r["arms"].items() if k != "ceiling"), flush=True)
    return res


# -------------------------------------------------------------------------- report
def _c(d, pct=True):
    if pct:
        return f"{d['est']*100:.0f}% [{d['lo']*100:.0f}, {d['hi']*100:.0f}]"
    return f"{d['est']:.3f} [{d['lo']:.3f}, {d['hi']:.3f}]"


def _d(d):
    sig = "" if d["lo"] <= 0 <= d["hi"] else " *"
    return f"{d['est']*100:+.0f} [{d['lo']*100:+.0f}, {d['hi']*100:+.0f}]{sig}"


def report(res, out):
    L = ["# Transfer validation with confidence intervals\n",
         f"Percentile bootstrap over the test set, {res['B']:,} resamples, paired across arms; "
         "values are estimate [95% CI]. Retention = (AUC-0.5)/(ceiling-0.5). Differences are in "
         "retention points; `*` marks a 95% CI that excludes 0. Models and training samples are "
         "fixed, so the CIs reflect test-set sampling uncertainty only.\n",
         "## A. Transfer to INSPIRE\n",
         "`baseline` = trained on the real extracted cases only; `TSTR` = trained on the full "
         "dataset; contribution = retention(TSTR) - retention(baseline).\n"]
    for target, r in res["inspire"].items():
        L.append(f"### {target} (n test = {r['n_test']:,}; ceiling AUC {_c(r['arms']['ceiling']['auc'], False)})\n")
        L.append("| Base | Baseline AUC | TSTR AUC | Baseline retention | TSTR retention | Synthetic contribution |")
        L.append("|---|---:|---:|---:|---:|---:|")
        for b in BASES:
            ba, ts = r["arms"][f"baseline_{b}"], r["arms"][f"tstr_{b}"]
            L.append(f"| {b} | {_c(ba['auc'], False)} | {_c(ts['auc'], False)} | {_c(ba['retention'])} | "
                     f"{_c(ts['retention'])} | {_d(r['contribution'][b])} |")
        L.append("")
    L.append("## B. Synthetic versus real-to-real transfer (surgical group; age, sex, BMI)\n")
    L.append("Each column is a test site. Rows are where the model was trained. The reference is "
             "what a model from ANOTHER REAL cohort retains.\n")
    sites = list(res["icu"])
    arms = ["inspire", "other_icu"] + [f"real_cases_{b}" for b in BASES] + [f"synthetic_{b}" for b in BASES]
    label = {"inspire": "INSPIRE (real)", "other_icu": "the other ICU database (real)"}
    label.update({f"real_cases_{b}": f"real extracted cases, {b}" for b in BASES})
    label.update({f"synthetic_{b}": f"**synthetic dataset, {b}**" for b in BASES})
    L.append("| Trained on | " + " | ".join(sites) + " |")
    L.append("|---|" + "---:|" * len(sites))
    L.append("| ceiling AUC (same site) | " + " | ".join(
        _c(res["icu"][s]["arms"]["ceiling"]["auc"], False) for s in sites) + " |")
    for a in arms:
        L.append(f"| {label[a]} | " + " | ".join(
            _c(res["icu"][s]["arms"][a]["retention"]) if a in res["icu"][s]["arms"] else "-"
            for s in sites) + " |")
    L.append("\nPaired difference in retention, synthetic minus real source:\n")
    L.append("| Base | Test site | vs INSPIRE | vs other ICU | vs real extracted cases |")
    L.append("|---|---|---:|---:|---:|")
    for b in BASES:
        for s in sites:
            d = res["icu"][s]["synthetic_minus_real"][b]
            L.append(f"| {b} | {s} | {_d(d['vs_inspire'])} | "
                     f"{_d(d['vs_other_icu']) if 'vs_other_icu' in d else '-'} | {_d(d['vs_real_cases'])} |")
    L.append("")
    with open(os.path.join(out, "REPORT.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(RAIZ, "results", "transfer_ci"))
    ap.add_argument("--B", type=int, default=2000)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    res = {"B": args.B, "inspire": part_a(args.B), "icu": part_b(args.B)}
    with open(os.path.join(args.out, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    report(res, args.out)
    print("->", args.out, flush=True)


if __name__ == "__main__":
    main()
