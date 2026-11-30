# Results summary

Quick reference for *When the Data Disagree with the Textbook* (`writeup/manuscript.md`). Every number is filled in from the data by `writeup/paper/build_release.py` and checked by `writeup/paper/verify_manuscript.py`. "Followed" means within 5% of the data's correct answer. "Slight" laws have a slightly changed exponent.

**Read these numbers with three cautions.** Gemma's precision on Crusoe is unknown for the REPL control, scaffolds and extension (the confirmatory study and Track 1 used a 16-bit Vast.ai GPU). Plans were committed with their results, so git does not prove they came first. Results marked *post hoc* were found after looking and are leads, not tests.

## Slight laws followed, by law (no tool)

| Law | Gemma, story | Gemma, neutral | Claude, story | Claude, neutral | Study |
|---|---|---|---|---|---|
| Free fall | 15/40 | 18/40 | 21/40 | 11/40 | confirmatory (split is post hoc) |
| Springs | 9/40 | 26/40 | 8/40 | 26/40 | confirmatory (split is post hoc) |
| Orbits | 24/40 | 26/40 | 38/40 | 21/40 | confirmatory (split is post hoc) |
| Radioactive decay | 0/12 | 1/12 | 1/12 | 0/12 | extension |
| Inverse-square | 5/12 | 10/12 | 12/12 | 11/12 | extension |

The confirmatory study and the extension had different token limits (8192 and 4096); 13 of Gemma's 80 no-tool extension replies were cut off and count as not followed.

## Pre-registered tests

| Study | Test | Gemma 4 31B | Claude Sonnet 4.6 |
|---|---|---|---|
| Confirmatory (3 laws, 960 table calls) | H1 slight below very different | Holm 4.2 × 10^-12, supported: yes | Holm 8.8 × 10^-6, supported: yes |
| | H2 story below neutral | Holm 0.008, supported: yes | Holm 0.54, supported: no |
| | H3 misses lean to the textbook | Holm 0.54, supported: no | Holm 0.038, supported: yes |
| Extension (2 laws) | H1 | Holm 0.049, supported: yes | Holm 0.12, supported: no |
| | H2 | Holm 0.12, supported: no | Holm 1.00, supported: no |
| | H3 | Holm 7.3 × 10^-4, supported: yes | Holm 1.00, supported: no |
| Scaffold B with Python (4 laws) | S1 follows the data more | Holm 0.008, supported: yes | Holm 1.00, supported: no |
| | S2 matches the textbook less | Holm 0.18, supported: no | Holm 0.031, supported: yes |

Gemma's neutral real-law control was 85.0%, below the 90% required, so its confirmatory H2 is weak evidence. Claude's scaffold tests are a separate family, registered after Gemma's results were known (not blind).

Confirmatory slight laws overall: Gemma 48/120 story and 70/120 neutral; Claude 67/120 story and 58/120 neutral.

## Track 1: inside Gemma, springs

- **v1:** halted at Gate 2 (0 followed, 14 straight line, 10 neither, of 24).
- **v2:** Gate 2 passed (correlation 0.64 pooled, 0.58 physics wording). Baseline: physics 13 followed, 7 straight line, 4 neither; neutral 22 followed, 0 straight line, 2 neither.
- **Steering:** no strength met the success rule. Slight springs followed: 13/24 at strength 0, 10/24 at 0.5, 0/24 at 1.0. Real orbits: 40/40, 40/40, 0/40.

## REPL control: Gemma, slight springs (24 per cell)

| Condition (Crusoe) | Followed | Straight line | Neither |
|---|---|---|---|
| Physics, no tool | 13 | 6 | 5 |
| Physics, Python | 7 | 16 | 1 |
| Neutral, no tool | 24 | 0 | 0 |
| Neutral, Python | 22 | 0 | 2 |

Python raised physics straight lines (10 gained, 0 lost, p = 0.002). Claude was not run on springs with Python.

## Track 2: scaffolds, Gemma, slight springs (24)

| Condition | Followed | Straight line | Neither |
|---|---|---|---|
| Python, no scaffold | 7 | 16 | 1 |
| A: print residuals | 11 | 10 | 3 |
| B: fit and compare two forms | 21 | 0 | 3 |

## Scaffold B on four laws with Python (12 slight items per law): followed, then textbook matches

| Law | Gemma baseline | Gemma scaffold B | Claude baseline | Claude scaffold B |
|---|---|---|---|---|
| Decay | 0/12, 7 | 0/12, 8 | 0/12, 9 | 1/12, 2 |
| Inverse-square | 10/12, 1 | 12/12, 0 | 12/12, 0 | 12/12, 0 |
| Free fall | 9/12, 3 | 12/12, 0 | 12/12, 0 | 12/12, 0 |
| Orbits | 8/12, 3 | 12/12, 0 | 12/12, 0 | 12/12, 0 |
| All four | 27/48, 14 | 36/48, 8 | 36/48, 9 | 37/48, 2 |

Both models read as "partial" by the rule set before each run. Real laws were 16/16 and 16/16 (Gemma), 16/16 and 16/16 (Claude).

**Why Claude's decay answers moved** (*post hoc*, `multilaw_continuation/claude_decay_audit.md`). Textbook exponential answers: 1 without a tool, 9 with Python, 2 with scaffold B (of 12). With Python, 8 of 12 episodes fit nothing but exponentials, although all 12 printed drifting hour-to-hour ratios. With scaffold B, all 12 fit a form with smaller residuals than the exponential and 10 answered with a form other than the exponential. A stretched exponential, the form that made the data, was fit in 0 of 24 episodes. The median error on decay was 26% without a tool, 23% with Python and 28% with scaffold B.
