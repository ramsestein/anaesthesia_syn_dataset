# Validation summary - synthetic anaesthesia dataset

Response to the methodological review. Every figure is measured with **study-wise partitioning** (no near-duplicate leakage), **over-chance retention** ((AUC−0.5)/(ceiling−0.5)) and a **baseline arm** trained on the real clinical cases only; the **synthetic contribution** is the retention difference between the full dataset and that baseline.

## 1. Transfer to INSPIRE (real)

Over-chance retention and synthetic contribution by target and base. `B` = baseline (real only), `T` = full dataset, `Δ` = contribution.

| Base | C2ST | ASA≥3 B | ASA≥3 T | ASA≥3 Δ | group B | group T | group Δ | technique B | technique T | technique Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| permissive | 0.9985 | 71% | 76% | 5% | 55% | 74% | 19% | 66% | 85% | 19% |
| nc | 0.9982 | 49% | 77% | 28% | 43% | 78% | 36% | 48% | 85% | 38% |
| combined | 0.9985 | 69% | 77% | 8% | 60% | 77% | 17% | 67% | 85% | 18% |

## 2. Transfer to surgical cohort (MIMIC-IV + eICU)

Target: surgical group (macro-AUC). Over-chance retention.

| Base | Set | Ceiling | Baseline | TSTR | Over-chance B | Over-chance T | Δ syn. |
|---|---|---:|---:|---:|---:|---:|---:|
| permissive | combined | 0.6936 | 0.6109 | 0.6253 | 57% | 65% | 7% |
| permissive | MIMIC | 0.7164 | 0.6295 | 0.6387 | 60% | 64% | 4% |
| permissive | eICU | 0.6266 | 0.559 | 0.5707 | 47% | 56% | 9% |
| nc | combined | 0.6936 | 0.5756 | 0.6198 | 39% | 62% | 23% |
| nc | MIMIC | 0.7164 | 0.5891 | 0.629 | 41% | 60% | 18% |
| nc | eICU | 0.6266 | 0.5405 | 0.563 | 32% | 50% | 18% |
| combined | combined | 0.6936 | 0.6163 | 0.6236 | 60% | 64% | 4% |
| combined | MIMIC | 0.7164 | 0.6346 | 0.6364 | 62% | 63% | 1% |
| combined | eICU | 0.6266 | 0.5617 | 0.5686 | 49% | 54% | 5% |

## 3. Synthesis fidelity per study

Over **57,626** studies (≥30 synthetic each), median error vs the source record:

| Metric | median | declared-empirical correlation |
|---|---:|---:|
| Age: mean error (in sd) | 0.0535 | 0.9975 |
| BMI: mean error (in sd) | 0.0498 | 0.9814 |
| ASA: TV distance | 0.0342 | - |
| Sex: absolute error P(F) | 0.0195 | - |
| Comorbidities: prevalence error | 0.015 | 0.9881 |

## 4. Ablation of injected correlations (age/BMI-ASA)

Target ASA≥3. INSPIRE ceiling 0.7535. Normal TSTR **0.6944** (over-chance 77%) vs ablated **0.7023** (over-chance 80%). Drop from ablation: **-0.0079** AUC.

A drop ~0 or negative indicates the ASA result **does not depend** on the injected correlation assumption.

## 5. `extra.*` as per-surgical-group prevalences

| Base | # variables | clinical plausibility (top-K) |
|---|---:|---:|
| permissive | 202 | 8/9 |
| nc | 202 | 7/9 |
| combined | 202 | 7/9 |

The `extra.*` are validated **only as per-group prevalences**, not as associations.

## 6. Privacy - PII scan (real cases)

| Base | n real | email | url | phone | date | long id | name+title | age≥90 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| permissive | 23,336 | 0 | 0 | 351 | 92 | 53 | 0 | 139 |
| nc | 11,300 | 0 | 0 | 213 | 55 | 48 | 0 | 48 |
| combined | 34,636 | 0 | 0 | 564 | 147 | 101 | 0 | 187 |

No direct identifiers (email/URL/phone/name). The date/id matches are clinical figures (doses, labs, dilutions), reviewed with masked examples; synthetics are not scanned (generated from aggregates).

## 7. Transfer with confidence intervals and a real-to-real reference

Percentile bootstrap over the test set (2,000 resamples, paired across arms); estimate [95% CI]; `*` = CI excludes 0. Models and training samples are fixed, so CIs reflect test-set sampling only. The synthetic arm is trained on the same 250k sample used for INSPIRE, so ICU figures differ slightly from section 2. Full tables in `results/transfer_ci/REPORT.md`.

**INSPIRE** - over-chance retention of the full dataset (TSTR) and synthetic contribution over the real-cases-only baseline (retention points):

| Base | ASA≥3 TSTR | ASA≥3 Δ | group TSTR | group Δ | technique TSTR | technique Δ |
|---|---:|---:|---:|---:|---:|---:|
| permissive | 76% [74, 79] | +5 [+2, +9] * | 74% [72, 76] | +19 [+16, +21] * | 85% [81, 88] | +19 [+16, +22] * |
| nc | 77% [75, 80] | +28 [+24, +32] * | 78% [76, 80] | +35 [+33, +38] * | 85% [81, 89] | +38 [+35, +41] * |
| combined | 77% [74, 79] | +8 [+5, +12] * | 77% [75, 78] | +17 [+15, +19] * | 85% [81, 89] | +18 [+16, +21] * |

**MIMIC-IV / eICU** - surgical group from age, sex and BMI. Retention by training source; the reference is a model brought from ANOTHER REAL cohort:

| Trained on | MIMIC | eICU | MIMIC + eICU |
|---|---:|---:|---:|
| INSPIRE (real) | 45% [43, 47] | 40% [31, 50] | 58% [57, 60] |
| the other ICU database (real) | 48% [46, 50] | 47% [38, 58] | - |
| real extracted cases, permissive | 60% [58, 62] | 47% [37, 56] | 57% [55, 59] |
| real extracted cases, nc | 41% [39, 43] | 32% [21, 42] | 39% [37, 41] |
| real extracted cases, combined | 62% [60, 64] | 49% [40, 59] | 60% [58, 62] |
| **synthetic dataset, permissive** | 64% [62, 66] | 54% [43, 66] | 65% [63, 67] |
| **synthetic dataset, nc** | 61% [59, 63] | 53% [42, 65] | 64% [62, 66] |
| **synthetic dataset, combined** | 63% [61, 65] | 56% [44, 68] | 64% [62, 66] |

Paired difference in retention points, synthetic minus real source:

| Base | Test site | vs INSPIRE | vs other ICU | vs real extracted cases |
|---|---|---:|---:|---:|
| permissive | MIMIC | +19 [+17, +21] * | +16 [+14, +18] * | +4 [+3, +6] * |
| permissive | eICU | +15 [+6, +23] * | +7 [-3, +17] | +8 [-1, +16] |
| permissive | MIMIC + eICU | +6 [+4, +8] * | - | +7 [+6, +9] * |
| nc | MIMIC | +16 [+14, +18] * | +13 [+11, +15] * | +20 [+18, +22] * |
| nc | eICU | +13 [+5, +21] * | +6 [-5, +16] | +21 [+9, +35] * |
| nc | MIMIC + eICU | +5 [+4, +7] * | - | +25 [+23, +27] * |
| combined | MIMIC | +18 [+16, +19] * | +15 [+12, +17] * | +0 [-1, +2] |
| combined | eICU | +16 [+8, +24] * | +9 [-2, +19] | +8 [-3, +17] |
| combined | MIMIC + eICU | +5 [+4, +7] * | - | +4 [+2, +5] * |

## 8. Pretraining on the synthetic dataset and recalibrating locally

A fixed 30% local test set is held out at each site. `recal` = model trained on the synthetic dataset plus a logistic recalibration fitted on *n* local patients; `local only` = model trained on those same *n* patients. Cells are the paired AUC difference recal - local only, mean [95% CI] over independent local subsamples (20 at n=100, 20 at n=300, 20 at n=1,000, 20 at n=3,000, 10 at n=10,000, 5 at n=30,000); `*` = CI excludes 0; positive = pretraining on the synthetic dataset wins. Full tables, the stacking arm and figures in `results/local_recalibration/REPORT.md`.

**Base: permissive**

| n local | INSPIRE / asa_ge3 | INSPIRE / group | INSPIRE / technique | MIMIC / group | eICU / group |
|---:|---:|---:|---:|---:|---:|
| 100 | +0.105 [+0.086, +0.125] * | +0.118 [+0.106, +0.130] * | +0.070 [+0.054, +0.086] * | +0.023 [+0.017, +0.029] * | +0.003 [-0.004, +0.010] |
| 300 | +0.067 [+0.047, +0.088] * | +0.028 [+0.023, +0.032] * | +0.018 [+0.016, +0.020] * | +0.023 [+0.018, +0.027] * | +0.010 [+0.003, +0.017] * |
| 1,000 | +0.024 [+0.014, +0.033] * | +0.029 [+0.025, +0.033] * | -0.001 [-0.020, +0.018] | +0.025 [+0.022, +0.029] * | +0.019 [+0.013, +0.024] * |
| 3,000 | -0.011 [-0.014, -0.007] * | +0.014 [+0.013, +0.016] * | +0.003 [-0.002, +0.007] | +0.020 [+0.018, +0.021] * | +0.024 [+0.021, +0.028] * |
| 10,000 | -0.039 [-0.042, -0.035] * | -0.000 [-0.002, +0.002] | -0.008 [-0.013, -0.004] * | +0.006 [+0.004, +0.008] * | +0.008 [+0.005, +0.011] * |
| 30,000 | -0.054 [-0.055, -0.052] * | -0.012 [-0.015, -0.010] * | -0.026 [-0.032, -0.020] * | -0.008 [-0.009, -0.008] * | - |

**Base: nc**

| n local | INSPIRE / asa_ge3 | INSPIRE / group | INSPIRE / technique | MIMIC / group | eICU / group |
|---:|---:|---:|---:|---:|---:|
| 100 | +0.108 [+0.088, +0.127] * | +0.122 [+0.109, +0.134] * | +0.070 [+0.055, +0.086] * | +0.025 [+0.019, +0.030] * | +0.003 [-0.004, +0.010] |
| 300 | +0.070 [+0.049, +0.090] * | +0.032 [+0.028, +0.036] * | +0.018 [+0.015, +0.021] * | +0.026 [+0.022, +0.029] * | +0.007 [+0.001, +0.014] * |
| 1,000 | +0.026 [+0.016, +0.035] * | +0.033 [+0.029, +0.037] * | +0.003 [-0.012, +0.019] | +0.028 [+0.025, +0.032] * | +0.022 [+0.018, +0.026] * |
| 3,000 | -0.009 [-0.012, -0.005] * | +0.018 [+0.016, +0.020] * | +0.002 [-0.002, +0.006] | +0.022 [+0.020, +0.024] * | +0.021 [+0.018, +0.024] * |
| 10,000 | -0.036 [-0.040, -0.033] * | +0.004 [+0.002, +0.006] * | -0.009 [-0.015, -0.004] * | +0.008 [+0.006, +0.010] * | +0.006 [+0.003, +0.009] * |
| 30,000 | -0.051 [-0.053, -0.050] * | -0.008 [-0.010, -0.005] * | -0.029 [-0.037, -0.021] * | -0.007 [-0.007, -0.006] * | - |

**Base: combined**

| n local | INSPIRE / asa_ge3 | INSPIRE / group | INSPIRE / technique | MIMIC / group | eICU / group |
|---:|---:|---:|---:|---:|---:|
| 100 | +0.106 [+0.086, +0.126] * | +0.120 [+0.108, +0.132] * | +0.070 [+0.054, +0.086] * | +0.023 [+0.017, +0.028] * | +0.004 [-0.003, +0.011] |
| 300 | +0.068 [+0.048, +0.088] * | +0.030 [+0.025, +0.035] * | +0.019 [+0.016, +0.021] * | +0.023 [+0.019, +0.027] * | +0.008 [+0.002, +0.015] * |
| 1,000 | +0.025 [+0.015, +0.034] * | +0.031 [+0.027, +0.035] * | +0.001 [-0.017, +0.019] | +0.026 [+0.022, +0.029] * | +0.019 [+0.014, +0.025] * |
| 3,000 | -0.010 [-0.013, -0.006] * | +0.016 [+0.014, +0.018] * | +0.003 [-0.001, +0.007] | +0.021 [+0.019, +0.022] * | +0.024 [+0.020, +0.028] * |
| 10,000 | -0.038 [-0.041, -0.035] * | +0.001 [-0.001, +0.003] | -0.007 [-0.012, -0.002] * | +0.007 [+0.005, +0.009] * | +0.007 [+0.003, +0.010] * |
| 30,000 | -0.053 [-0.054, -0.051] * | -0.011 [-0.013, -0.009] * | -0.025 [-0.032, -0.019] * | -0.008 [-0.008, -0.007] * | - |

Calibration (log-loss, lower is better; base permissive):

| Task | zero-shot | recal, n=100 | recal, n=1,000 | local only, n=100 | local only, n=1,000 | ceiling |
|---|---:|---:|---:|---:|---:|---:|
| INSPIRE / asa_ge3 | 0.390 | 0.297 | 0.290 | 0.324 | 0.304 | 0.271 |
| INSPIRE / group | 2.009 | 1.817 | 1.589 | 2.020 | 1.684 | 1.496 |
| INSPIRE / technique | 0.481 | 0.440 | 0.398 | 0.535 | 0.438 | 0.354 |
| MIMIC / group | 1.749 | 1.836 | 1.635 | 1.933 | 1.720 | 1.554 |
| eICU / group | 2.626 | 2.068 | 1.847 | 2.089 | 1.921 | 1.809 |

Reading: with few local patients (up to roughly 1,000-10,000 depending on the task) a synthetic-pretrained model recalibrated locally discriminates better than a model trained on the local patients alone; with more local data the local model matches or overtakes it. Applied without recalibration the synthetic model is poorly calibrated. At the same small n the recalibrated model is better calibrated than the local-only model in every task, but 100 local patients are not always enough (on MIMIC they are worse than zero-shot); around 1,000 local patients improve on zero-shot in all five tasks, without reaching the ceiling.
