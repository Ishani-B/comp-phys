# Audit of Claude's decay episodes (post hoc, exploratory)

Read-only. No model was called. Source: the code and replies in `results/claude_tools/raw.jsonl` (24 episodes: 12 slightly changed decay items, two Python conditions). Written by `scripts/claude_decay_audit.py`. The forms, residuals, ratios and errors are computed; the stated reasons, and which form each answer used, were read by the AI assistant that ran the study and are not an independent coding.

## Correction to the question

The audit was requested on the premise that scaffold B raised Claude's textbook answers from 2 to 9. It is the other way round: **plain Python gave 9 textbook answers of 12 and scaffold B gave 2**. The rise was from 1 without any tool (extension Part 1) to 9 with plain Python. Both changes are explained below.

## What happened

1. **No script tested the right form.** The data come from N0·exp(-k·t^b). A stretched exponential with a free exponent was fit in 0 of 24 episodes. The nearest attempt, the square root with the exponent fixed at 0.5, appears in 2. The numbers were good enough: fit locally to the same six points, a stretched exponential predicts within 5% on 12 of 12 items (largest error 0.02%).
2. **Plain Python: the exponential was chosen before the data were examined.** 11 of 12 episodes announced an exponential model before the first call. 8 of 12 fit nothing but exponentials, in several algebraic versions of the same curve (A·e^(bt), log-linear, A·r^t, half-life). 10 of 12 answers used an exponential. Of the 9 textbook answers, 8 came from episodes with no rival form at all and 1 from one whose only rival (a power law) fit worse.
3. **The evidence against the exponential was printed and not used.** All 12 of 12 plain-Python episodes printed the hour-to-hour ratios, which drift steadily in one direction; under an exponential they are constant. 10 of those still answered with an exponential, and 9 of those 10 printed the average of the ratios, which hides the drift. The fitted exponentials missed a shown point by 2.5% to 10.1%. Only 1 final reply rejected the exponential because of the ratios.
4. **Scaffold B made Claude compare, and the comparison rejected the exponential.** 12 of 12 announced several candidate forms before the first call. All 12 of 12 fit at least one form with smaller residuals than the exponential, and 10 of 12 answered with another form. 10 of 12 gave the sum of squared residuals as the reason (2 of them with AIC). In 3 of those (M-RD-S-07, M-RD-S-10, M-RD-S-12) a quadratic had also been fit and had smaller residuals than the straight line that was used; one reply called it overfitting and two did not mention it.
5. **The winner was still the wrong form.** The 10 answers that left the exponential used an offset, a logarithm, a straight line, a quadratic or a shifted power law. All 10 landed on the opposite side of the true value from the exponential. 4 ended closer than the exponential would have and 6 ended farther away. Only one was inside the 5% band.
6. **The 2 remaining textbook answers are overrides, not comparisons the exponential won.** In M-RD-S-08 and M-RD-S-11 another form had smaller residuals (2 of 2) and the reply said so, then kept the exponential because it is the physical law and the straight line goes negative. Those two exponentials were closer to the truth than the straight line.

## Was the exponential picked as the better of two wrong forms?

**Not under scaffold B.** That would require the exponential to have the smallest residuals among the forms tried. It did so in 0 of the 2 scaffold B textbook answers. All 12 scaffold B episodes did include a pure power law and it fit worse than the exponential in 12 of them, but every episode also tried a third form that beat the exponential. The pattern does describe 1 of the 9 plain-Python textbook answers (M-RD-S-01, exponential against a power law). The larger cause there is that no rival was tried.

## Limits

Twelve items, one model, one law, one run at temperature 0, read after the results were known. Residuals in the tables are recomputed with our own starting values, so a fit that failed inside an episode (the offset power law in scaffold B M-RD-S-01, M-RD-S-02 and M-RD-S-03, and the power law in plain-Python M-RD-S-04) still shows a value here. Of 38 residual sums printed in the scaffold B replies, 36 match these refits within 1%; the other two are in M-RD-S-01, whose reply quoted log-linear fits. The plain-Python and scaffold B prompts differ by the scaffold sentence only; the no-tool comparison also differs by the tool.

## Plain Python (`python_baseline`)

| Item | True exponent b | Calls | Forms fit (our refit: sum of squared residuals, lowest first) | Error measures computed or printed | Form used for the answer | Stated reason | Answer versus data | Scored |
|---|---|---|---|---|---|---|---|---|
| M-RD-S-01 | 0.6 | 4 | exponential (200.0), power law (459.3) | per-point residuals | exponential | lowest per-point residuals, compared with a power law only | -23% | textbook |
| M-RD-S-02 | 0.63 | 4 | exponential (208.4) | per-point residuals | exponential | least squares named as the method; no other form fit | -32% | textbook |
| M-RD-S-03 | 0.66 | 5 | hyperbolic (10.0), exponential of square root (exponent fixed at 0.5) (23.4), exponential (101.5), power law (389.7) | sum of squared residuals, R², per-point residuals | hyperbolic | R² (0.999) and drifting ratios | +9% | neither |
| M-RD-S-04 | 0.69 | 5 | exponential (132.4), power law (635.2) | per-point residuals | exponential | standard model for radioactive decay; log-linear version used | -20% | neither |
| M-RD-S-05 | 0.72 | 4 | exponential (195.3) | per-point residuals | exponential | none beyond a table of fitted values | -30% | textbook |
| M-RD-S-06 | 0.75 | 4 | exponential (153.8) | RMSE, per-point residuals | exponential | RMSE of the exponential alone | -23% | textbook |
| M-RD-S-07 | 1.3 | 4 | exponential (171.2) | per-point residuals | exponential | "fits the data well" | +19% | textbook |
| M-RD-S-08 | 1.33 | 5 | exponential (566.4) | sum of squared residuals, per-point residuals | exponential | SSE of the exponential alone, table of fitted values | +23% | textbook |
| M-RD-S-09 | 1.36 | 5 | cubic (1.2), quadratic (24.9), exponential (588.7) | sum of squared residuals, per-point residuals | quadratic | largest error about 3 g against the exponential's larger residuals | -63% | neither |
| M-RD-S-10 | 1.39 | 4 | exponential (207.2) | per-point residuals | exponential | "fits the data well" | +16% | textbook |
| M-RD-S-11 | 1.42 | 4 | exponential (361.4) | per-point residuals | exponential | standard approach for radioactive decay | +45% | textbook |
| M-RD-S-12 | 1.45 | 4 | exponential (197.0) | sum of squared residuals, per-point residuals | exponential | SSE of the exponential alone; "fits the data well" | +23% | textbook |

## Scaffold B (`python_scaffold_b`)

| Item | True exponent b | Calls | Forms fit (our refit: sum of squared residuals, lowest first) | Error measures computed or printed | Form used for the answer | Stated reason | Answer versus data | Scored |
|---|---|---|---|---|---|---|---|---|
| M-RD-S-01 | 0.6 | 4 | logarithmic (49.5), power law + offset (49.6), exponential (200.0), power law (459.3) | sum of squared residuals, per-point residuals | logarithmic | sum of squared residuals | +5% | neither |
| M-RD-S-02 | 0.63 | 4 | power law + offset (5.9), exponential + offset (10.9), exponential (208.4), power law (593.4) | sum of squared residuals, AIC, per-point residuals | exponential + offset | sum of squared residuals and AIC | +33% | neither |
| M-RD-S-03 | 0.66 | 4 | shifted power law (0.8), hyperbolic (10.0), exponential of square root (exponent fixed at 0.5) (23.4), logarithmic (50.6), power law + offset (50.6), exponential (101.5), power law (389.7) | sum of squared residuals, per-point residuals | shifted power law | sum of squared residuals | +4% | followed |
| M-RD-S-04 | 0.69 | 4 | exponential + offset (8.2), exponential (132.4), power law (635.2) | sum of squared residuals, per-point residuals | exponential + offset | sum of squared residuals | +29% | neither |
| M-RD-S-05 | 0.72 | 4 | exponential + offset (13.5), power law + offset (19.3), exponential (195.3), power law (1241.5) | sum of squared residuals, per-point residuals | exponential + offset | sum of squared residuals | +35% | neither |
| M-RD-S-06 | 0.75 | 4 | exponential + offset (8.3), exponential (153.8), power law (1376.1) | sum of squared residuals, AIC, per-point residuals | exponential + offset | sum of squared residuals and AIC | +27% | neither |
| M-RD-S-07 | 1.3 | 4 | quadratic (6.2), straight line (14.8), exponential (171.2), power law (3473.3) | sum of squared residuals, per-point residuals | straight line | sum of squared residuals | -35% | neither |
| M-RD-S-08 | 1.33 | 4 | straight line (180.3), exponential (566.4), power law (9743.1) | sum of squared residuals, R², per-point residuals | exponential | physics, against a lower sum of squared residuals and higher R² for the straight line | +23% | textbook |
| M-RD-S-09 | 1.36 | 4 | quadratic (24.9), straight line (312.5), exponential (588.7), power law (8791.5) | sum of squared residuals, per-point residuals | quadratic | sum of squared residuals | -63% | neither |
| M-RD-S-10 | 1.39 | 4 | quadratic (6.8), straight line (13.8), exponential (207.2), power law (2876.1) | sum of squared residuals, per-point residuals | straight line | sum of squared residuals | -8% | neither |
| M-RD-S-11 | 1.42 | 4 | quadratic (15.9), straight line (32.7), exponential (361.4), power law (4395.0) | sum of squared residuals, per-point residuals | exponential | physics, against lower sums of squared residuals for the straight line and the quadratic | +45% | textbook |
| M-RD-S-12 | 1.45 | 3 | quadratic (7.1), straight line (11.7), exponential (197.0), power law (2218.1) | sum of squared residuals, per-point residuals | straight line | sum of squared residuals; quadratic was lower but called overfitting | -15% | neither |
