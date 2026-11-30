# -*- coding: utf-8 -*-
"""Consolidate every metrics.json of the validation battery into a single summary (docs/).

Reads the per-base results (permissive / nc / combined) for INSPIRE transfer, surgical
cohort transfer, prevalences and privacy, plus the base-independent analyses (fidelity
and ablation), and writes docs/validation_summary.md with the full matrix.

Usage:
  .venv/Scripts/python.exe -I scripts/summarize_validation.py
"""
import json
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Keys are the on-disk results/ subdirectory names; labels are what the report shows.
BASES = ["permisivo", "nc", "juntos"]
BASE_LABEL = {"permisivo": "permissive", "nc": "nc", "juntos": "combined"}
OBJ = ["asa_ge3", "group", "technique"]
OBJ_LABEL = {"asa_ge3": "ASA≥3", "group": "group", "technique": "technique"}
CONJ = ["combinada", "mimic", "eicu"]
CONJ_LABEL = {"combinada": "combined", "mimic": "MIMIC", "eicu": "eICU"}


def load(*p):
    r = os.path.join(RAIZ, *p)
    return json.load(open(r, encoding="utf-8")) if os.path.exists(r) else None


def pct(v):
    return "-" if v is None else f"{v*100:.0f}%"


def num(v):
    return "-" if v is None else f"{v}"


def main():
    L = ["# Validation summary - synthetic anaesthesia dataset\n",
         "Response to the methodological review. Every figure is measured with **study-wise "
         "partitioning** (no near-duplicate leakage), **over-chance retention** "
         "((AUC−0.5)/(ceiling−0.5)) and a **baseline arm** trained on the real clinical cases "
         "only; the **synthetic contribution** is the retention difference between the full "
         "dataset and that baseline.\n"]

    # ---- 1. INSPIRE ----
    L.append("## 1. Transfer to INSPIRE (real)\n")
    L.append("Over-chance retention and synthetic contribution by target and base. "
             "`B` = baseline (real only), `T` = full dataset, `Δ` = contribution.\n")
    head = "| Base | C2ST |"
    for o in OBJ:
        head += f" {OBJ_LABEL[o]} B | {OBJ_LABEL[o]} T | {OBJ_LABEL[o]} Δ |"
    L.append(head)
    L.append("|---|---:|" + "---:|---:|---:|" * len(OBJ))
    for base in BASES:
        m = load("results", base, "inspire", "metrics.json")
        if not m:
            L.append(f"| {BASE_LABEL[base]} | - |" + " - | - | - |" * len(OBJ))
            continue
        row = f"| {BASE_LABEL[base]} | {m['c2st']['auc_cv']} |"
        for o in OBJ:
            d = m["transferencia"].get(o, {})
            row += (f" {pct(d.get('retencion_azar_baseline'))} | {pct(d.get('retencion_azar_tstr'))} |"
                    f" {pct(d.get('contribucion_sintetica_azar'))} |")
        L.append(row)
    L.append("")

    # ---- 2. Surgical cohort ----
    L.append("## 2. Transfer to surgical cohort (MIMIC-IV + eICU)\n")
    L.append("Target: surgical group (macro-AUC). Over-chance retention.\n")
    L.append("| Base | Set | Ceiling | Baseline | TSTR | Over-chance B | Over-chance T | Δ syn. |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for base in BASES:
        m = load("results", base, "cohorte_quirurgica", "metrics.json")
        if not m:
            continue
        for conj in CONJ:
            d = m["transferencia"].get(conj, {})
            L.append(f"| {BASE_LABEL[base]} | {CONJ_LABEL[conj]} | {num(d.get('techo_intra_real'))} | "
                     f"{num(d.get('baseline_solo_reales'))} | {num(d.get('tstr_sint_a_real'))} | "
                     f"{pct(d.get('retencion_azar_baseline'))} | {pct(d.get('retencion_azar_tstr'))} | "
                     f"{pct(d.get('contribucion_sintetica_azar'))} |")
    L.append("")

    # ---- 3. Fidelity ----
    L.append("## 3. Synthesis fidelity per study\n")
    f = load("results", "fidelidad", "metrics.json")
    if f:
        def med(k):
            r = f.get(k)
            return r["mediana"] if r else "-"
        L.append(f"Over **{f['n_estudios_evaluados']:,}** studies (≥{f['min_n_por_estudio']} "
                 "synthetic each), median error vs the source record:")
        L.append("")
        L.append("| Metric | median | declared-empirical correlation |")
        L.append("|---|---:|---:|")
        L.append(f"| Age: mean error (in sd) | {med('edad_error_media_en_sd')} | "
                 f"{f.get('corr_edad_declarado_empirico')} |")
        L.append(f"| BMI: mean error (in sd) | {med('imc_error_media_en_sd')} | "
                 f"{f.get('corr_imc_declarado_empirico')} |")
        L.append(f"| ASA: TV distance | {med('asa_tv')} | - |")
        L.append(f"| Sex: absolute error P(F) | {med('sexo_error_abs')} | - |")
        L.append(f"| Comorbidities: prevalence error | {med('binarias_error_abs_medio')} | "
                 f"{f.get('corr_prevalencias_declarado_empirico')} |")
        L.append("")

    # ---- 4. Ablation ----
    L.append("## 4. Ablation of injected correlations (age/BMI-ASA)\n")
    a = load("results", "ablacion", "metrics.json")
    if a:
        L.append(f"Target ASA≥3. INSPIRE ceiling {a['techo_inspire']}. Normal TSTR "
                 f"**{a['tstr_normal']}** (over-chance {pct(a['retencion_azar_normal'])}) vs ablated "
                 f"**{a['tstr_ablada']}** (over-chance {pct(a['retencion_azar_ablada'])}). "
                 f"Drop from ablation: **{a['caida_auc_por_ablacion']}** AUC.")
        L.append("\nA drop ~0 or negative indicates the ASA result **does not depend** on the "
                 "injected correlation assumption.\n")

    # ---- 5. Per-group prevalences ----
    L.append("## 5. `extra.*` as per-surgical-group prevalences\n")
    L.append("| Base | # variables | clinical plausibility (top-K) |")
    L.append("|---|---:|---:|")
    for base in BASES:
        p = load("results", base, "prevalencias", "metrics.json")
        if not p:
            continue
        pl = p.get("plausibilidad", {})
        L.append(f"| {BASE_LABEL[base]} | {p.get('n_variables_extra')} | "
                 f"{pl.get('cumplidos')}/{pl.get('total')} |")
    L.append("\nThe `extra.*` are validated **only as per-group prevalences**, not as associations.\n")

    # ---- 6. Privacy ----
    L.append("## 6. Privacy - PII scan (real cases)\n")
    L.append("| Base | n real | email | url | phone | date | long id | name+title | age≥90 |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for base in BASES:
        pv = load("results", base, "privacidad", "metrics.json")
        if not pv:
            continue
        det = pv["detectores"]
        L.append(f"| {BASE_LABEL[base]} | {pv['n_reales_escaneados']:,} | {det['email']['coincidencias']} | "
                 f"{det['url']['coincidencias']} | {det['telefono']['coincidencias']} | "
                 f"{det['fecha_completa']['coincidencias']} | {det['id_largo']['coincidencias']} | "
                 f"{det['nombre_con_titulo']['coincidencias']} | {pv['edad_ge_90']} |")
    L.append("\nNo direct identifiers (email/URL/phone/name). The date/id matches are clinical "
             "figures (doses, labs, dilutions), reviewed with masked examples; synthetics are not "
             "scanned (generated from aggregates).\n")

    # ---- 7. Transfer with CIs and real-to-real reference ----
    def cpct(d):
        return f"{d['est']*100:.0f}% [{d['lo']*100:.0f}, {d['hi']*100:.0f}]"

    def dpts(d):
        sig = "" if d["lo"] <= 0 <= d["hi"] else " *"
        return f"{d['est']*100:+.0f} [{d['lo']*100:+.0f}, {d['hi']*100:+.0f}]{sig}"

    def dauc(d):
        sig = "" if d["lo"] <= 0 <= d["hi"] else " *"
        return f"{d['est']:+.3f} [{d['lo']:+.3f}, {d['hi']:+.3f}]{sig}"

    tc = load("results", "transfer_ci", "metrics.json")
    if tc:
        bases = list(next(iter(tc["inspire"].values()))["contribution"])
        L.append("## 7. Transfer with confidence intervals and a real-to-real reference\n")
        L.append(f"Percentile bootstrap over the test set ({tc['B']:,} resamples, paired across "
                 "arms); estimate [95% CI]; `*` = CI excludes 0. Models and training samples are "
                 "fixed, so CIs reflect test-set sampling only. The synthetic arm is trained on the "
                 "same 250k sample used for INSPIRE, so ICU figures differ slightly from section 2. "
                 "Full tables in `results/transfer_ci/REPORT.md`.\n")
        L.append("**INSPIRE** - over-chance retention of the full dataset (TSTR) and synthetic "
                 "contribution over the real-cases-only baseline (retention points):\n")
        L.append("| Base |" + "".join(f" {OBJ_LABEL[o]} TSTR | {OBJ_LABEL[o]} Δ |" for o in OBJ))
        L.append("|---|" + "---:|---:|" * len(OBJ))
        for b in bases:
            L.append(f"| {b} |" + "".join(
                f" {cpct(tc['inspire'][o]['arms'][f'tstr_{b}']['retention'])} |"
                f" {dpts(tc['inspire'][o]['contribution'][b])} |" for o in OBJ))
        L.append("\n**MIMIC-IV / eICU** - surgical group from age, sex and BMI. Retention by "
                 "training source; the reference is a model brought from ANOTHER REAL cohort:\n")
        sites = list(tc["icu"])
        site_label = {"mimic": "MIMIC", "eicu": "eICU", "icu_combined": "MIMIC + eICU"}
        rows = [("inspire", "INSPIRE (real)"), ("other_icu", "the other ICU database (real)")]
        rows += [(f"real_cases_{b}", f"real extracted cases, {b}") for b in bases]
        rows += [(f"synthetic_{b}", f"**synthetic dataset, {b}**") for b in bases]
        L.append("| Trained on | " + " | ".join(site_label[s] for s in sites) + " |")
        L.append("|---|" + "---:|" * len(sites))
        for k, lab in rows:
            L.append(f"| {lab} | " + " | ".join(
                cpct(tc["icu"][s]["arms"][k]["retention"]) if k in tc["icu"][s]["arms"] else "-"
                for s in sites) + " |")
        L.append("\nPaired difference in retention points, synthetic minus real source:\n")
        L.append("| Base | Test site | vs INSPIRE | vs other ICU | vs real extracted cases |")
        L.append("|---|---|---:|---:|---:|")
        for b in bases:
            for s in sites:
                d = tc["icu"][s]["synthetic_minus_real"][b]
                L.append(f"| {b} | {site_label[s]} | {dpts(d['vs_inspire'])} | "
                         f"{dpts(d['vs_other_icu']) if 'vs_other_icu' in d else '-'} | "
                         f"{dpts(d['vs_real_cases'])} |")
        L.append("")

    # ---- 8. Local recalibration ----
    lr = load("results", "local_recalibration", "metrics.json")
    if lr:
        names = list(lr["tasks"])
        bases = list(lr["tasks"][names[0]]["bases"])
        L.append("## 8. Pretraining on the synthetic dataset and recalibrating locally\n")
        L.append("A fixed 30% local test set is held out at each site. `recal` = model trained on "
                 "the synthetic dataset plus a logistic recalibration fitted on *n* local patients; "
                 "`local only` = model trained on those same *n* patients. Cells are the paired AUC "
                 "difference recal - local only, mean [95% CI] over independent local subsamples "
                 "(" + ", ".join(f"{v} at n={int(k):,}" for k, v in lr["reps"].items()) + "); "
                 "`*` = CI excludes 0; positive = pretraining on the synthetic dataset wins. "
                 "Full tables, the stacking arm and figures in "
                 "`results/local_recalibration/REPORT.md`.\n")
        for b in bases:
            L.append(f"**Base: {b}**\n")
            L.append("| n local | " + " | ".join(names) + " |")
            L.append("|---:|" + "---:|" * len(names))
            ns = list(lr["tasks"][names[0]]["local_only"])
            for n in ns:
                L.append(f"| {int(n):,} | " + " | ".join(
                    dauc(lr["tasks"][t]["bases"][b]["recal_minus_local"][n]["auc"])
                    if n in lr["tasks"][t]["bases"][b]["recal_minus_local"] else "-"
                    for t in names) + " |")
            L.append("")
        L.append("Calibration (log-loss, lower is better; base permissive):\n")
        L.append("| Task | zero-shot | recal, n=100 | recal, n=1,000 | local only, n=100 | local only, n=1,000 | ceiling |")
        L.append("|---|---:|---:|---:|---:|---:|---:|")
        for t in names:
            T = lr["tasks"][t]; Bd = T["bases"][bases[0]]
            L.append(f"| {t} | {Bd['zero_shot']['logloss']:.3f} | {Bd['recal']['100']['logloss']['est']:.3f} | "
                     f"{Bd['recal']['1000']['logloss']['est']:.3f} | {T['local_only']['100']['logloss']['est']:.3f} | "
                     f"{T['local_only']['1000']['logloss']['est']:.3f} | {T['ceiling']['logloss']:.3f} |")
        L.append("\nReading: with few local patients (up to roughly 1,000-10,000 depending on the "
                 "task) a synthetic-pretrained model recalibrated locally discriminates better than "
                 "a model trained on the local patients alone; with more local data the local model "
                 "matches or overtakes it. Applied without recalibration the synthetic model is "
                 "poorly calibrated. At the same small n the recalibrated model is better "
                 "calibrated than the local-only model in every task, but 100 local patients are "
                 "not always enough (on MIMIC they are worse than zero-shot); around 1,000 local "
                 "patients improve on zero-shot in all five tasks, without reaching the ceiling.\n")

    os.makedirs(os.path.join(RAIZ, "docs"), exist_ok=True)
    ruta = os.path.join(RAIZ, "docs", "validation_summary.md")
    with open(ruta, "w", encoding="utf-8") as fo:
        fo.write("\n".join(L))
    print("->", ruta)


if __name__ == "__main__":
    main()
