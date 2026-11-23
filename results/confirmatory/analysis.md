# Confirmatory run: analysis

1000 calls, $5.65. 8 answers with no number; 8 replies hit the output limit.

## Followed the data (within 5%), with 95% confidence intervals

| Model | Wording | Real law (control) | Slight change | Big change |
|---|---|---|---|---|
| Gemma 4 31B | story | 60/60 = 100.0% [94.0%, 100.0%] | 48/120 = 40.0% [31.7%, 48.9%] | 56/60 = 93.3% [84.1%, 97.4%] |
| Gemma 4 31B | neutral | 51/60 = 85.0% [73.9%, 91.9%] | 70/120 = 58.3% [49.4%, 66.8%] | 60/60 = 100.0% [94.0%, 100.0%] |
| Claude Sonnet 4.6 | story | 60/60 = 100.0% [94.0%, 100.0%] | 67/120 = 55.8% [46.9%, 64.4%] | 54/60 = 90.0% [79.9%, 95.3%] |
| Claude Sonnet 4.6 | neutral | 54/60 = 90.0% [79.9%, 95.3%] | 58/120 = 48.3% [39.6%, 57.2%] | 60/60 = 100.0% [94.0%, 100.0%] |

## Pre-registered tests (Holm-corrected across all 6)

| Test | Model | What | Result | Effect [95% CI] | p | Holm p | Supported? |
|---|---|---|---|---|---|---|---|
| H1 | Gemma 4 31B | slight minus big (story) | 48/120 vs 56/60 | -53.3 pts [-63.3, -42.5] | 6.919e-13 | 4.152e-12 | **yes** |
| H2 | Gemma 4 31B | story minus neutral (slight, matched) | 120 pairs; only story right 13, only neutral right 35 | -18.3 pts [-29.2, -7.5] | 0.002088 | 0.008352 | **yes** |
| H3 | Gemma 4 31B | share of misses leaning toward textbook (story, slight) | 40/70 misses | 57.1% [45.5%, 68.1%] | 0.282 | 0.5434 | no |
| H1 | Claude Sonnet 4.6 | slight minus big (story) | 67/120 vs 54/60 | -34.2 pts [-45.8, -21.7] | 1.761e-06 | 8.804e-06 | **yes** |
| H2 | Claude Sonnet 4.6 | story minus neutral (slight, matched) | 120 pairs; only story right 31, only neutral right 22 | +7.5 pts [-4.2, +19.2] | 0.2717 | 0.5434 | no |
| H3 | Claude Sonnet 4.6 | share of misses leaning toward textbook (story, slight) | 36/53 misses | 67.9% [54.5%, 78.9%] | 0.01266 | 0.03798 | **yes** |

## By domain (story / neutral)

| Model | Domain | Real | Slight | Big |
|---|---|---|---|---|
| Gemma 4 31B | free_fall | 100.0% / 100.0% | 37.5% / 45.0% | 100.0% / 100.0% |
| Gemma 4 31B | hooke | 100.0% / 100.0% | 22.5% / 65.0% | 80.0% / 100.0% |
| Gemma 4 31B | kepler | 100.0% / 55.0% | 60.0% / 65.0% | 100.0% / 100.0% |
| Claude Sonnet 4.6 | free_fall | 100.0% / 100.0% | 52.5% / 27.5% | 100.0% / 100.0% |
| Claude Sonnet 4.6 | hooke | 100.0% / 100.0% | 20.0% / 65.0% | 70.0% / 100.0% |
| Claude Sonnet 4.6 | kepler | 100.0% / 70.0% | 95.0% / 52.5% | 100.0% / 100.0% |

## Secondary: virtual lab vs table (40 slight spring laws, story wording)

| Model | Lab | Table | Only lab right | Only table right | p (not corrected) |
|---|---|---|---|---|---|
| Gemma 4 31B | 27/40 = 67.5% [52.0%, 79.9%] | 9/40 = 22.5% [12.3%, 37.5%] | 21 | 3 | 0.0002772 |
