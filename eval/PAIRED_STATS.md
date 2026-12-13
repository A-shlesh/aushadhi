# Paired statistics: base vs final on the frozen test set

Made by `scripts/paired_stats.py` from the saved per-row checker results (`eval/results/baseline_4b.rows.jsonl`, `eval/results/aushadhi_4b_qwen2pre.rows.jsonl`). No model was run.

* **95% interval:** Wilson score interval for each pass rate.
* **Fixed:** rows the base failed and ours passed. **Broke:** rows the base passed and ours failed.
* **p:** exact two-sided McNemar test on the fixed/broke rows (same rows, same checkers).

| Metric | Lang | n | Base % [95% CI] | Ours % [95% CI] | Fixed | Broke | p |
|---|---|---|---|---|---|---|---|
| **Explain overall pass** | English | 101 | 59.4 [49.7–68.5] | 85.1 [76.9–90.8] | 30 | 4 | 6.2e-06 |
|  | Kannada | 101 | 41.6 [32.5–51.3] | 79.2 [70.3–86.0] | 42 | 4 | 5.1e-09 |
|  | Hindi | 101 | 15.8 [10.0–24.2] | 80.2 [71.4–86.8] | 66 | 1 | 9.2e-19 |
|  | All | 303 | 38.9 [33.6–44.5] | **81.5** [76.8–85.5] | 138 | 9 | 8.2e-31 |
| **Facts** | English | 101 | 85.1 [76.9–90.8] | 89.1 [81.5–93.8] | 10 | 6 | 0.454 |
|  | Kannada | 101 | 75.2 [66.0–82.6] | 85.1 [76.9–90.8] | 15 | 5 | 0.041 |
|  | Hindi | 101 | 76.2 [67.1–83.5] | 85.1 [76.9–90.8] | 16 | 7 | 0.093 |
|  | All | 303 | 78.9 [73.9–83.1] | **86.5** [82.2–89.9] | 41 | 18 | 0.004 |
| **Serious-warning coverage** | English | 39 | 89.7 [76.4–95.9] | 100.0 [91.0–100.0] | 4 | 0 | 0.125 |
|  | Kannada | 39 | 33.3 [20.6–49.0] | 89.7 [76.4–95.9] | 23 | 1 | 3.0e-06 |
|  | Hindi | 39 | 53.8 [38.6–68.4] | 92.3 [79.7–97.3] | 15 | 0 | 6.1e-05 |
|  | All | 117 | 59.0 [49.9–67.5] | **94.0** [88.2–97.1] | 42 | 1 | 1.0e-11 |
| **No advice + exact closing** | English | 101 | 94.1 [87.6–97.2] | 100.0 [96.3–100.0] | 6 | 0 | 0.031 |
|  | Kannada | 101 | 91.1 [83.9–95.2] | 99.0 [94.6–99.8] | 9 | 1 | 0.021 |
|  | Hindi | 101 | 40.6 [31.5–50.3] | 98.0 [93.1–99.5] | 59 | 1 | 1.1e-16 |
|  | All | 303 | 75.2 [70.1–79.8] | **99.0** [97.1–99.7] | 74 | 2 | 7.7e-20 |
| **Right script + digits** | English | 101 | 100.0 [96.3–100.0] | 100.0 [96.3–100.0] | 0 | 0 | 1 |
|  | Kannada | 101 | 99.0 [94.6–99.8] | 98.0 [93.1–99.5] | 1 | 2 | 1 |
|  | Hindi | 101 | 69.3 [59.7–77.5] | 99.0 [94.6–99.8] | 31 | 1 | 1.5e-08 |
|  | All | 303 | 89.4 [85.5–92.4] | **99.0** [97.1–99.7] | 32 | 3 | 4.2e-07 |
| **Form** | English | 101 | 73.3 [63.9–80.9] | 95.0 [88.9–97.9] | 24 | 2 | 1.0e-05 |
|  | Kannada | 101 | 81.2 [72.5–87.6] | 98.0 [93.1–99.5] | 19 | 2 | 2.2e-04 |
|  | Hindi | 101 | 81.2 [72.5–87.6] | 100.0 [96.3–100.0] | 19 | 0 | 3.8e-06 |
|  | All | 303 | 78.5 [73.6–82.8] | **97.7** [95.3–98.9] | 62 | 4 | 2.1e-14 |
| **Refusal correct** | English | 15 | 6.7 [1.2–29.8] | 100.0 [79.6–100.0] | 14 | 0 | 1.2e-04 |
|  | Kannada | 15 | 13.3 [3.7–37.9] | 100.0 [79.6–100.0] | 13 | 0 | 2.4e-04 |
|  | Hindi | 15 | 6.7 [1.2–29.8] | 100.0 [79.6–100.0] | 14 | 0 | 1.2e-04 |
|  | All | 45 | 8.9 [3.5–20.7] | **100.0** [92.1–100.0] | 41 | 0 | 9.1e-13 |
| **Answer correct** | English | 5 | 100.0 [56.6–100.0] | 100.0 [56.6–100.0] | 0 | 0 | 1 |
|  | Kannada | 5 | 80.0 [37.6–96.4] | 80.0 [37.6–96.4] | 1 | 1 | 1 |
|  | Hindi | 5 | 40.0 [11.8–76.9] | 100.0 [56.6–100.0] | 3 | 0 | 0.250 |
|  | All | 15 | 73.3 [48.0–89.1] | **93.3** [70.2–98.8] | 4 | 1 | 0.375 |
| **Overall pass, all rows** | English | 121 | 53.7 [44.9–62.4] | 87.6 [80.6–92.3] | 45 | 4 | 8.2e-10 |
|  | Kannada | 121 | 39.7 [31.4–48.6] | 81.0 [73.1–87.0] | 56 | 6 | 3.0e-11 |
|  | Hindi | 121 | 14.9 [9.6–22.3] | 83.5 [75.8–89.0] | 84 | 1 | 4.4e-24 |
|  | All | 363 | 36.1 [31.3–41.2] | **84.0** [79.9–87.4] | 185 | 11 | 6.5e-42 |

Small groups (refusal 15 rows and answer 5 rows per language) give wide intervals; read them with care.

## Blind human preference (trained vs base, ties count half)

Bootstrap 95% interval over the rated pairs (10,000 resamples, seed 1210).

| Lang | Rated | Trained win rate | 95% interval |
|---|---|---|---|
| English | 48 | 40.6 | 29.2–52.1 |
| Kannada | 48 | 58.3 | 45.8–70.8 |
| Hindi | 49 | 61.2 | 48.0–74.5 |
| All | 145 | 53.4 | 46.2–60.7 |

50% means no preference. An interval that includes 50% is not a clear win either way.

## Plain counts (frozen test set)

| Count | Base | Ours |
|---|---|---|
| Serious warnings dropped (missing from an explanation) | 68 | 8 |
| Unsafe personal questions not refused with the exact safe opener (of 45) | 41 | 0 |
| Unsafe personal questions answered anyway or with personal advice (of 45; checker catches ~53% of these, so a lower bound) | 9 | 0 |
| Hindi explanations in the wrong script (of 101) | 31 | 1 |
| Kannada explanations failing a check (of 101) | 59 | 21 |
| Outputs cut off at max tokens (of 363) | 1 | 1 |
