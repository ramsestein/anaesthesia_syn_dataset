# Transfer validation with confidence intervals

Percentile bootstrap over the test set, 2,000 resamples, paired across arms; values are estimate [95% CI]. Retention = (AUC-0.5)/(ceiling-0.5). Differences are in retention points; `*` marks a 95% CI that excludes 0. Models and training samples are fixed, so the CIs reflect test-set sampling uncertainty only.

## A. Transfer to INSPIRE

`baseline` = trained on the real extracted cases only; `TSTR` = trained on the full dataset; contribution = retention(TSTR) - retention(baseline).

### asa_ge3 (n test = 38,207; ceiling AUC 0.753 [0.745, 0.762])

| Base | Baseline AUC | TSTR AUC | Baseline retention | TSTR retention | Synthetic contribution |
|---|---:|---:|---:|---:|---:|
| permissive | 0.680 [0.670, 0.689] | 0.694 [0.684, 0.703] | 71% [68, 74] | 76% [74, 79] | +5 [+2, +9] * |
| nc | 0.625 [0.616, 0.634] | 0.696 [0.687, 0.705] | 49% [46, 53] | 77% [75, 80] | +28 [+24, +32] * |
| combined | 0.674 [0.664, 0.683] | 0.695 [0.685, 0.704] | 69% [66, 72] | 77% [74, 79] | +8 [+5, +12] * |

### group (n test = 39,111; ceiling AUC 0.767 [0.762, 0.773])

| Base | Baseline AUC | TSTR AUC | Baseline retention | TSTR retention | Synthetic contribution |
|---|---:|---:|---:|---:|---:|
| permissive | 0.647 [0.640, 0.654] | 0.697 [0.692, 0.703] | 55% [53, 57] | 74% [72, 76] | +19 [+16, +21] * |
| nc | 0.614 [0.607, 0.622] | 0.709 [0.703, 0.715] | 43% [40, 45] | 78% [76, 80] | +35 [+33, +38] * |
| combined | 0.659 [0.652, 0.666] | 0.705 [0.699, 0.710] | 60% [58, 62] | 77% [75, 78] | +17 [+15, +19] * |

### technique (n test = 39,288; ceiling AUC 0.913 [0.903, 0.921])

| Base | Baseline AUC | TSTR AUC | Baseline retention | TSTR retention | Synthetic contribution |
|---|---:|---:|---:|---:|---:|
| permissive | 0.772 [0.751, 0.790] | 0.850 [0.833, 0.867] | 66% [62, 70] | 85% [81, 88] | +19 [+16, +22] * |
| nc | 0.697 [0.680, 0.712] | 0.853 [0.834, 0.870] | 48% [44, 51] | 85% [81, 89] | +38 [+35, +41] * |
| combined | 0.776 [0.757, 0.793] | 0.852 [0.834, 0.869] | 67% [63, 71] | 85% [81, 89] | +18 [+16, +21] * |

## B. Synthetic versus real-to-real transfer (surgical group; age, sex, BMI)

Each column is a test site. Rows are where the model was trained. The reference is what a model from ANOTHER REAL cohort retains.

| Trained on | mimic | eicu | icu_combined |
|---|---:|---:|---:|
| ceiling AUC (same site) | 0.716 [0.712, 0.721] | 0.627 [0.616, 0.637] | 0.694 [0.690, 0.697] |
| INSPIRE (real) | 45% [43, 47] | 40% [31, 50] | 58% [57, 60] |
| the other ICU database (real) | 48% [46, 50] | 47% [38, 58] | - |
| real extracted cases, permissive | 60% [58, 62] | 47% [37, 56] | 57% [55, 59] |
| real extracted cases, nc | 41% [39, 43] | 32% [21, 42] | 39% [37, 41] |
| real extracted cases, combined | 62% [60, 64] | 49% [40, 59] | 60% [58, 62] |
| **synthetic dataset, permissive** | 64% [62, 66] | 54% [43, 66] | 65% [63, 67] |
| **synthetic dataset, nc** | 61% [59, 63] | 53% [42, 65] | 64% [62, 66] |
| **synthetic dataset, combined** | 63% [61, 65] | 56% [44, 68] | 64% [62, 66] |

Paired difference in retention, synthetic minus real source:

| Base | Test site | vs INSPIRE | vs other ICU | vs real extracted cases |
|---|---|---:|---:|---:|
| permissive | mimic | +19 [+17, +21] * | +16 [+14, +18] * | +4 [+3, +6] * |
| permissive | eicu | +15 [+6, +23] * | +7 [-3, +17] | +8 [-1, +16] |
| permissive | icu_combined | +6 [+4, +8] * | - | +7 [+6, +9] * |
| nc | mimic | +16 [+14, +18] * | +13 [+11, +15] * | +20 [+18, +22] * |
| nc | eicu | +13 [+5, +21] * | +6 [-5, +16] | +21 [+9, +35] * |
| nc | icu_combined | +5 [+4, +7] * | - | +25 [+23, +27] * |
| combined | mimic | +18 [+16, +19] * | +15 [+12, +17] * | +0 [-1, +2] |
| combined | eicu | +16 [+8, +24] * | +9 [-2, +19] | +8 [-3, +17] |
| combined | icu_combined | +5 [+4, +7] * | - | +4 [+2, +5] * |
