# Multi-law continuation: analysis

288 calls, $1.24. Parser disagreements: 1.

## Part 1: no tool, new laws only (followed the data, 5%)

| Model | Wording | Real | Slight | Big |
|---|---|---|---|---|
| Gemma 4 31B | story | 8/8 (100%) | 5/24 (21%) | 6/8 (75%) |
| Gemma 4 31B | neutral | 7/8 (88%) | 11/24 (46%) | 7/8 (88%) |
| Claude Sonnet 4.6 | story | 8/8 (100%) | 13/24 (54%) | 8/8 (100%) |
| Claude Sonnet 4.6 | neutral | 8/8 (100%) | 11/24 (46%) | 8/8 (100%) |

By law, slight changes (followed / matched the textbook answer):

| Model | Wording | Radioactive decay | Inverse-square |
|---|---|---|---|
| Gemma 4 31B | story | 0/12 (0%) / 3 | 5/12 (42%) / 0 |
| Gemma 4 31B | neutral | 1/12 (8%) / 0 | 10/12 (83%) / 0 |
| Claude Sonnet 4.6 | story | 1/12 (8%) / 1 | 12/12 (100%) / 0 |
| Claude Sonnet 4.6 | neutral | 0/12 (0%) / 0 | 11/12 (92%) / 0 |

Tests (Holm across 6):

| Test | Model | Result | p | Holm p | Supported? |
|---|---|---|---|---|---|
| H1 | Gemma 4 31B | 5/24 vs 6/8 | 0.009898 | 0.04949 | yes |
| H2 | Gemma 4 31B | 24 pairs; only story right 0, only neutral right 6 | 0.03125 | 0.117 | no |
| H3 | Gemma 4 31B | 14/14 misses toward textbook | 0.0001221 | 0.0007324 | yes |
| H1 | Claude Sonnet 4.6 | 13/24 vs 8/8 | 0.02924 | 0.117 | no |
| H2 | Claude Sonnet 4.6 | 24 pairs; only story right 2, only neutral right 0 | 0.5 | 1 | no |
| H3 | Claude Sonnet 4.6 | 4/11 misses toward textbook | 0.5488 | 1 | no |

## Part 2: Gemma with Python (story wording), followed the data

| Law | Baseline real | Baseline slight | Baseline textbook | Scaffold B real | Scaffold B slight | Scaffold B textbook |
|---|---|---|---|---|---|---|
| Radioactive decay | 4/4 (100%) | 0/12 (0%) | 7 | 4/4 (100%) | 0/12 (0%) | 8 |
| Inverse-square | 4/4 (100%) | 10/12 (83%) | 1 | 4/4 (100%) | 12/12 (100%) | 0 |
| Gravity | 4/4 (100%) | 9/12 (75%) | 3 | 4/4 (100%) | 12/12 (100%) | 0 |
| Orbits | 4/4 (100%) | 8/12 (67%) | 3 | 4/4 (100%) | 12/12 (100%) | 0 |
| All four | 16/16 (100%) | 27/48 (56%) | 14 | 16/16 (100%) | 36/48 (75%) | 8 |

Tests (Holm across 2):

| Test | Result | p | Holm p | Supported? |
|---|---|---|---|---|
| S1 | scaffold B right and baseline wrong 9, baseline right and scaffold B wrong 0 | 0.003906 | 0.007812 | yes |
| S2 | baseline matched the textbook and scaffold B did not 10, reverse 4 | 0.1796 | 0.1796 | no |
