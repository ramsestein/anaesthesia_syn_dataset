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
