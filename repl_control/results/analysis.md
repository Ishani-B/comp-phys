# Python REPL control

64 episodes. The two parsers disagreed on 0 answers.

## Slight springs: no tool (v2) versus with Python (5% bands)

| Wording | Condition | Followed data | Straight line | Neither |
|---|---|---|---|---|
| physics | no tool (v2) | 13/24 | 7/24 | 4/24 |
| physics | with Python (spec parser) | 7/24 | 16/24 | 1/24 |
| physics | with Python (study parser) | 7/24 | 16/24 | 1/24 |
| neutral | no tool (v2) | 22/24 | 0/24 | 2/24 |
| neutral | with Python (spec parser) | 22/24 | 0/24 | 2/24 |
| neutral | with Python (study parser) | 22/24 | 0/24 | 2/24 |

## Real springs (textbook is right; baseline physics from v2 Phase 3 at strength 0, neutral not run)

| Wording | With Python followed | No tool |
|---|---|---|
| physics | 8/8 | 8/8 |
| neutral | 8/8 | not run |

## What the code did

| Wording | Law | no_python | python_no_model | linear_only | nonlinear_only | compared_multiple | Called Python | Used a power law | Printed residuals or error | Computed residuals or error |
|---|---|---|---|---|---|---|---|---|---|---|
| physics | slight | 0 | 0 | 16 | 0 | 8 | 24 | 4 | 21 | 24 |
| neutral | slight | 0 | 0 | 0 | 2 | 22 | 24 | 21 | 20 | 22 |
| physics | real | 0 | 2 | 6 | 0 | 0 | 8 | 0 | 0 | 4 |
| neutral | real | 0 | 0 | 8 | 0 | 0 | 8 | 0 | 4 | 4 |

## How behaviour relates to the answer (slight springs, both wordings)

| Code behaviour | Episodes | Followed | Straight line |
|---|---|---|---|
| no_python | 0 | 0 | 0 |
| python_no_model | 0 | 0 | 0 |
| linear_only | 16 | 0 | 16 |
| nonlinear_only | 2 | 1 | 0 |
| compared_multiple | 30 | 28 | 0 |
