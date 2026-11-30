# Track 2: falsification scaffolds (physics wording, with Python, Crusoe)

64 episodes. The two parsers disagreed on 0 answers.

## Slight springs (24 per condition, 5% bands)

| Condition | Followed | Straight line | Neither |
|---|---|---|---|
| Python, no scaffold (baseline) | 7 | 16 | 1 |
| Scaffold A (spec parser) | 11 | 10 | 3 |
| Scaffold A (study parser) | 11 | 10 | 3 |
| Scaffold B (spec parser) | 21 | 0 | 3 |
| Scaffold B (study parser) | 21 | 0 | 3 |

## Real springs (8 per condition)

| Condition | Followed |
|---|---|
| Python, no scaffold (baseline) | 8 |
| Scaffold A | 8 of 8 |
| Scaffold B | 8 of 8 |

## What the code did (24 slight-spring episodes per condition)

| | baseline | scaffold A | scaffold B |
|---|---|---|---|
| no Python call | 0 | 0 | 0 |
| one tool call | 16 | 21 | 3 |
| straight line was the only model | 16 | 10 | 0 |
| fit two or more model families | 8 | 3 | 24 |
| tested a power law | 4 | 2 | 12 |
| tested a polynomial of degree 2+ | 8 | 12 | 17 |
| tested any nonlinear model | 8 | 14 | 24 |
| printed residuals | 1 | 24 | 19 |
| printed residuals or percent error | 1 | 24 | 19 |
| printed an R or R2 | 20 | 0 | 1 |
| answer cites the fit statistic as support | 11 | 0 | 1 |
| answer mentions curvature or a nonlinear model | 8 | 14 | 24 |
| answer mentions Hooke | 1 | 0 | 3 |

Straight-line answers among episodes that did or did not print residuals or percent error, and that tested any nonlinear model:

| Condition | Printed residual/error: line | Not printed: line | Tested nonlinear: line | Not tested: line |
|---|---|---|---|---|
| baseline | 0 of 1 | 16 of 23 | 0 of 8 | 16 of 16 |
| scaffold A | 10 of 24 | 0 of 0 | 0 of 14 | 10 of 10 |
| scaffold B | 0 of 19 | 0 of 5 | 0 of 24 | 0 of 0 |
