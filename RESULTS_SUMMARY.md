# Results summary

Quick reference for *When the Data Disagree with the Textbook* (`writeup/manuscript.md`). Every number is filled in from the data by `writeup/paper/build_release.py` and checked by `writeup/paper/verify_manuscript.py`. "Followed" means within 5% of the data's correct answer. "Slight" laws have a slightly changed exponent.

**Read these numbers with three cautions.** Gemma's precision on Crusoe is unknown for the REPL control, scaffolds, extension, noisy controls and thinking control (the confirmatory study and Track 1 used a 16-bit Vast.ai GPU). Plans were committed with their results, so git does not prove they came first. Results marked *post hoc* were found after looking and are leads, not tests.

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

## Noisy real laws: does scaffold B make models reject a true law?

40 real-law items (20 base laws, each with 5% and 10% noise), scored against the noiseless truth. **Registered result: no statistically significant difference after correction.** Smallest Holm p: Gemma 0.16 (40 of 40 pairs), Claude 0.53 (31 of 40 pairs; cut short by the budget). A null this small is not evidence of no effect.

| Measure | Gemma, Python | Gemma, scaffold B | Claude, Python | Claude, scaffold B |
|---|---|---|---|---|
| Within 5% | 24/40 | 19/40 | 16/31 | 16/31 |
| Within 10% | 35/40 | 28/40 | 23/31 | 19/31 |
| Median error, 5% noise | 3.8% | 3.6% | 3.7% | 3.6% |
| Median error, 10% noise | 4.6% | 8.4% | 7.9% | 11.5% |
| Overfit or wrong family | 0/40 | 2/40 | 0/31 | 3/31 |
| Anything but the exact textbook form | 15/40 | 21/40 | 19/31 | 18/31 |

For scale, the true form fitted by ordinary least squares is within 5% on 23/40 (a reference, not a ceiling: a weighted fit reaches 33/40).

**Pattern** (*post hoc*, uncorrected). An overfit or wrong form that the script had fit beat the law's own form on the points in 22 Gemma and 16 Claude scaffold-B episodes and was adopted in 2 and 3. Pooled over both models and both noise levels, 12 items left the 10% band and 1 entered it (p = 0.003; 0.008 grouped by base law). 9 of the 12 kept the textbook family: 5 added free parameters and 4 only changed how the constants were fitted.

**Labels.** One rater (the AI assistant), from shuffled replies with model, condition and noise hidden; a reply can still reveal its condition. 4 of 142 labels are ambiguous, and flipping them leaves the registered verdict unchanged.

## Thinking mode: Gemma, slight springs, thinking off and on

| Condition (Crusoe) | Followed | Straight line | Neither | Real springs |
|---|---|---|---|---|
| No tool, thinking off | 13 | 6 | 5 | 8/8 |
| No tool, thinking on | 16 | 4 | 4 | 8/8 |
| Python, thinking off | 7 | 16 | 1 | 8/8 |
| Python, thinking on | 19 | 4 | 1 | 8/8 |

**Registered result: thinking significantly reduced the tool-amplified collapse** (16 to 4 of 24 straight lines, Holm p = 0.0015; followed 7 to 19). The net number the tool added went from 10 to 0. It does not meet the "eliminates" cutoff (3 or fewer). Without the tool, thinking made no significant difference (6 to 4, Holm p = 1.00); 4 of those episodes were cut off at 16,384 tokens and are that cell's "neither".

**Caveats.** The token limit rose from 4096 to 16,384 along with thinking, the thinking-off baselines were not rerun, the items were used before, and the hypotheses and cutoffs were drafted by the AI assistant.

**Trace audit** of the 8 remaining straight lines (never noticed curvature / noticed and kept the line / switched and went back): Python 0 / 2 / 2, no tool 0 / 3 / 1; mixed by the registered rule. All 8 noticed the curvature. Two passes by fresh instances of the same AI model family agreed on 8 of 8, with several (b) or (c) choices called close. *Post hoc:* all 24 Python episodes on slight springs fit a power law; the right value was printed and discarded in all 4 Python collapses; the reason was what is standard for such problems in 7 of 8 and Hooke's law in 1; 4 of 64 traces claim a web search that did not happen (3 ended as straight lines).

**Against scaffold B** (*post hoc*, not run together): thinking left 4 of 24 straight lines and scaffold B with thinking off left 0 of 24, not a significant difference (p = 0.12).
