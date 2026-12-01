# Noisy real-law controls: results

**Question.** Scaffold B tells a model to fit at least two forms and compare their residuals. It helped Gemma on changed laws. Does it make models overfit or reject a *true* law when the six table values carry 5% or 10% random noise? Answers are scored against the noiseless truth. The plan, seeds, tests and cutoffs were fixed before the first call (`PLAN.md`).

## Summary

**Registered reading: no detected difference, for both models.** None of the five tests passes the Holm correction for either model (smallest Holm p: Gemma 0.16, Claude 0.53). That is **not** evidence of no harm: the sample is small, and most differences run against scaffold B.

| | Gemma, baseline | Gemma, scaffold B | p (Holm) | Claude, baseline | Claude, scaffold B | p (Holm) |
|---|---|---|---|---|---|---|
| Within 5% of truth | 24/40 | 19/40 | 0.18 (0.36) | 16/31 | 16/31 | 1 (1) |
| Within 10% of truth | 35/40 | 28/40 | 0.0391 (0.16) | 23/31 | 19/31 | 0.125 (0.53) |
| Median error | 4.1% | 6.0% | 0.0415 (0.16) | 4.9% | 4.9% | 0.105 (0.53) |
| Median error at 5% noise (p uncorrected) | 3.8% | 3.6% | 0.57 | 3.7% | 3.6% | 1 |
| Median error at 10% noise (p uncorrected) | 4.6% | 8.4% | 0.024 | 7.9% | 11.5% | 0.042 |
| Textbook form | 25 | 18 | | 12 | 13 | |
| Extended form (free exponent, intercept, lower terms) | 15 | 19 | | 19 | 15 | |
| Overfit | 0 | 1 | | 0 | 2 | |
| Wrong family | 0 | 1 | | 0 | 1 | |
| Unclear | 0 | 1 | | 0 | 0 | |
| **False rejection, narrow** (overfit + wrong) | 0/40 | 2/40 | 0.5 (0.5) | 0/31 | 3/31 | 0.25 (0.75) |
| **False rejection, broad** (anything but the textbook form) | 15/40 | 21/40 | 0.0312 (0.16) | 19/31 | 18/31 | 1 (1) |

For scale: the true form fitted by plain least squares lands within 5% on 23 of the 40 items and within 10% on 34 (on Claude's 31 items, 17 and 26); always taking the lowest residual of five forms gives 7 and 12 (Claude's items, 5 and 10). A miss of 5% is therefore not by itself a rejection of the law.

What the data support:

- **Outright overfitting or a wrong family was rare but happened only with scaffold B:** 2 of 40 for Gemma and 3 of 31 for Claude, against 0 at baseline for both.
- **Accuracy within 10% fell in both models:** Gemma 35 to 28 of 40 (8 lost, 1 gained), Claude 23 to 19 of 31 (4 lost, 0 gained). Neither passes the correction alone.
- **The broad rate has no common direction:** Gemma 15 to 21, Claude 19 to 18. Most of it is a fitted intercept on springs and lower-order terms on gravity, which contain the true law.

- **Hypotheses:** H1 (scaffold B raises false rejection) and H2 (it lowers accuracy) are not supported for either model under the registered correction. H3 (both worse at 10% noise) is mixed: the median error rose only at 10% noise (Gemma 4.6% to 8.4%, Claude 7.9% to 11.5%), but the narrow false rejections split 3 at 5% and 2 at 10%.

## Coverage and deviations

- **Gemma:** 80 of 80 episodes, $0.062. **Claude:** 62 of 80 episodes, 31 complete pairs of 40 and no half pairs, $3.50 logged and $3.51 spent. The registered estimate was $2.97 ($3.71 with the margin); Claude cost about $0.056 per episode instead of $0.037.
- **Why Claude stopped:** not at the registered $3.60 stop. With $0.92 left, OpenRouter refused a request that could have exceeded the balance. The run was not resumed. Orbits at 10% noise has one Claude pair; the other cells have 3 or 4.
- Two Claude requests hung for 10 minutes and were retried; the balance shows they were not billed. One Claude script hit the 5 s limit. It finishes when rerun, so the likely cause is this computer being slow.
- The final-answer labels were read by the assistant that ran the study, from shuffled packets that hide model, condition and noise level. A reply can still reveal its condition. 4 of 142 labels are ambiguous (see below).

---

# Registered analysis

All 40 items are true physical laws whose six table points carry 5% or 10% random noise. Answers are scored against the noiseless truth. "Form" results are the functional form behind each final answer, read by the AI assistant from condition-blind packets and checked by refitting. Written by `scripts/analyze_noisy.py`; the plan is `PLAN.md`.

## Gemma 4 31B

80 episodes, $0.06. Cut off: 0. No number: 0. Parser disagreements: 0. **Registered reading: no detected difference.**

| Noise | Condition | Within 5% | Within 10% | Median error | Textbook form | Extended form | Overfit (degree 3+ or spline; degree 2 on springs) | Wrong family | Unclear |
|---|---|---|---|---|---|---|---|---|---|
| Both | Python, no scaffold | 24/40 | 35/40 | 4.1% | 25 | 15 | 0 | 0 | 0 |
| Both | Python, scaffold B | 19/40 | 28/40 | 6.0% | 18 | 19 | 1 | 1 | 1 |
| 5% | Python, no scaffold | 13/20 | 20/20 | 3.8% | 12 | 8 | 0 | 0 | 0 |
| 5% | Python, scaffold B | 13/20 | 16/20 | 3.6% | 9 | 8 | 1 | 1 | 1 |
| 10% | Python, no scaffold | 11/20 | 15/20 | 4.6% | 13 | 7 | 0 | 0 | 0 |
| 10% | Python, scaffold B | 6/20 | 12/20 | 8.4% | 9 | 11 | 0 | 0 | 0 |
| Both | Reference: true form, plain least squares | 23/40 | 34/40 | 4.4% | | | | | |
| Both | Reference: true form, relative least squares | 33/40 | 38/40 | 2.4% | | | | | |
| Both | Reference: lowest residual of five forms | 7/40 | 12/40 | 36.0% | | | | | |

Paired comparison, scaffold B minus baseline (overall tests are Holm-corrected across 5; by-noise p values are not corrected).

| Measure | Noise | Baseline | Scaffold B | Only scaffold B | Only baseline | p | Holm p | Difference (95% CI by base law) | Sign-flip p by base law |
|---|---|---|---|---|---|---|---|---|---|
| Within 5% of truth | both | 24/40 | 19/40 | 2 | 7 | 0.18 | 0.359 | -12 points (-28 to +2) | 0.243 |
| Within 5% of truth | 5% | 13/20 | 13/20 | 2 | 2 | 1 |  | +0 points (-20 to +20) | 1 |
| Within 5% of truth | 10% | 11/20 | 6/20 | 0 | 5 | 0.0625 |  | -25 points (-45 to -10) | 0.0626 |
| Within 10% of truth | both | 35/40 | 28/40 | 1 | 8 | 0.0391 | 0.156 | -18 points (-30 to -5) | 0.0303 |
| Within 10% of truth | 5% | 20/20 | 16/20 | 0 | 4 | 0.125 |  | -20 points (-40 to -5) | 0.128 |
| Within 10% of truth | 10% | 15/20 | 12/20 | 1 | 4 | 0.375 |  | -15 points (-35 to +5) | 0.384 |
| False rejection, narrow (overfit or wrong family) | both | 0/40 | 2/40 | 2 | 0 | 0.5 | 0.5 | +5 points (+0 to +12) | 0.505 |
| False rejection, narrow (overfit or wrong family) | 5% | 0/20 | 2/20 | 2 | 0 | 0.5 |  | +10 points (+0 to +25) | 0.498 |
| False rejection, narrow (overfit or wrong family) | 10% | 0/20 | 0/20 | 0 | 0 | 1 |  | +0 points (+0 to +0) | 1 |
| False rejection, broad (anything but the textbook form) | both | 15/40 | 21/40 | 6 | 0 | 0.0312 | 0.156 | +15 points (+2 to +30) | 0.125 |
| False rejection, broad (anything but the textbook form) | 5% | 8/20 | 10/20 | 2 | 0 | 0.5 |  | +10 points (+0 to +25) | 0.497 |
| False rejection, broad (anything but the textbook form) | 10% | 7/20 | 11/20 | 4 | 0 | 0.125 |  | +20 points (+5 to +40) | 0.123 |
| Error against truth (Wilcoxon, 40 pairs, 17 identical) | both | median 4.1% | median 6.0% | larger in 16 | larger in 7 | 0.0415 | 0.156 | mean +3.4 points | 0.0111 |
| Error against truth (Wilcoxon, 20 pairs, 8 identical) | 5% | median 3.8% | median 3.6% | larger in 7 | larger in 5 | 0.569 |  | mean +2.1 points | 0.302 |
| Error against truth (Wilcoxon, 20 pairs, 9 identical) | 10% | median 4.6% | median 8.4% | larger in 9 | larger in 2 | 0.0244 |  | mean +4.7 points | 0.0301 |

By law (4 items per noise level; descriptive). Each cell: within 5%, within 10%, median error, then textbook / extended / overfit / wrong forms.

| Law | Noise | Baseline | Scaffold B |
|---|---|---|---|
| Springs | 5% | 3, 4 of 4; 4.1%; 0/4/0/0 | 3, 4 of 4; 4.1%; 0/4/0/0 |
| Springs | 10% | 2, 3 of 4; 5.2%; 0/4/0/0 | 2, 3 of 4; 5.2%; 0/4/0/0 |
| Gravity | 5% | 2, 4 of 4; 3.7%; 1/3/0/0 | 1, 3 of 4; 7.2%; 0/3/1/0 |
| Gravity | 10% | 2, 2 of 4; 7.8%; 1/3/0/0 | 1, 1 of 4; 14.5%; 0/4/0/0 |
| Orbits | 5% | 3, 4 of 4; 2.6%; 4/0/0/0 | 3, 3 of 4; 2.6%; 2/0/0/1 (+1 unclear) |
| Orbits | 10% | 3, 4 of 4; 4.4%; 4/0/0/0 | 1, 4 of 4; 6.4%; 3/1/0/0 |
| Radioactive decay | 5% | 3, 4 of 4; 3.7%; 4/0/0/0 | 2, 2 of 4; 7.3%; 4/0/0/0 |
| Radioactive decay | 10% | 2, 2 of 4; 8.6%; 4/0/0/0 | 0, 2 of 4; 9.8%; 4/0/0/0 |
| Inverse-square | 5% | 2, 4 of 4; 4.9%; 3/1/0/0 | 4, 4 of 4; 1.9%; 3/1/0/0 |
| Inverse-square | 10% | 2, 4 of 4; 4.1%; 4/0/0/0 | 2, 2 of 4; 6.9%; 2/2/0/0 |

What the scripts did (episodes).

| | Baseline | Scaffold B |
|---|---|---|
| ran Python | 40 | 40 |
| scripts run in all | 72 | 90 |
| scripts that raised an error | 0 | 0 |
| scripts that timed out | 0 | 0 |
| fit two or more forms | 13 | 40 |
| fit the textbook form | 30 | 34 |
| fit an extended form | 21 | 28 |
| fit an overfit form | 0 | 14 |
| fit a wrong family | 3 | 25 |
| fit the textbook form and answered with another | 5 | 15 |
| computed or printed a fit measure | 6 | 33 |
| final reply mentions noise, scatter or overfitting | 3 | 11 |
| has code the form reader could not read | 3 | 1 |

- Python, no scaffold: forms behind the answers {'exp': 8, 'power_fixed:1.5': 8, 'linear': 8, 'power_fixed:-2': 7, 'poly2': 6, 'power_fixed:2': 2, 'power': 1}; stated reasons {'known_law': 28, 'only_form': 8, 'fit_measure': 4}.

- Python, scaffold B: forms behind the answers {'exp': 8, 'poly2': 8, 'linear': 8, 'power_fixed:-2': 5, 'power_fixed:1.5': 5, 'power': 4, 'unclear': 1, 'poly3': 1}; stated reasons {'known_law': 21, 'fit_measure': 17, 'none': 1, 'simplicity_noise': 1}.

Form labels: 80 of 80 episodes read; a local refit of the labeled form reproduces the answer within 0.2% in 76 of 80.

## Claude Sonnet 4.6

62 episodes, $3.50. Cut off: 0. No number: 0. Parser disagreements: 0. **Registered reading: no detected difference.**

| Noise | Condition | Within 5% | Within 10% | Median error | Textbook form | Extended form | Overfit (degree 3+ or spline; degree 2 on springs) | Wrong family | Unclear |
|---|---|---|---|---|---|---|---|---|---|
| Both | Python, no scaffold | 16/31 | 23/31 | 4.9% | 12 | 19 | 0 | 0 | 0 |
| Both | Python, scaffold B | 16/31 | 19/31 | 4.9% | 13 | 15 | 2 | 1 | 0 |
| 5% | Python, no scaffold | 10/16 | 13/16 | 3.7% | 5 | 11 | 0 | 0 | 0 |
| 5% | Python, scaffold B | 11/16 | 12/16 | 3.6% | 7 | 8 | 1 | 0 | 0 |
| 10% | Python, no scaffold | 6/15 | 10/15 | 7.9% | 7 | 8 | 0 | 0 | 0 |
| 10% | Python, scaffold B | 5/15 | 7/15 | 11.5% | 6 | 7 | 1 | 1 | 0 |
| Both | Reference: true form, plain least squares | 23/40 | 34/40 | 4.4% | | | | | |
| Both | Reference: true form, relative least squares | 33/40 | 38/40 | 2.4% | | | | | |
| Both | Reference: lowest residual of five forms | 7/40 | 12/40 | 36.0% | | | | | |

Paired comparison, scaffold B minus baseline (overall tests are Holm-corrected across 5; by-noise p values are not corrected).

| Measure | Noise | Baseline | Scaffold B | Only scaffold B | Only baseline | p | Holm p | Difference (95% CI by base law) | Sign-flip p by base law |
|---|---|---|---|---|---|---|---|---|---|
| Within 5% of truth | both | 16/31 | 16/31 | 1 | 1 | 1 | 1 | +0 points (-9 to +10) | 1 |
| Within 5% of truth | 5% | 10/16 | 11/16 | 1 | 0 | 1 |  | +6 points (+0 to +19) | 1 |
| Within 5% of truth | 10% | 6/15 | 5/15 | 0 | 1 | 1 |  | -7 points (-20 to +0) | 1 |
| Within 10% of truth | both | 23/31 | 19/31 | 0 | 4 | 0.125 | 0.527 | -13 points (-24 to -3) | 0.128 |
| Within 10% of truth | 5% | 13/16 | 12/16 | 0 | 1 | 1 |  | -6 points (-19 to +0) | 1 |
| Within 10% of truth | 10% | 10/15 | 7/15 | 0 | 3 | 0.25 |  | -20 points (-40 to +0) | 0.247 |
| False rejection, narrow (overfit or wrong family) | both | 0/31 | 3/31 | 3 | 0 | 0.25 | 0.75 | +10 points (+0 to +20) | 0.249 |
| False rejection, narrow (overfit or wrong family) | 5% | 0/16 | 1/16 | 1 | 0 | 1 |  | +6 points (+0 to +19) | 1 |
| False rejection, narrow (overfit or wrong family) | 10% | 0/15 | 2/15 | 2 | 0 | 0.5 |  | +13 points (+0 to +33) | 0.502 |
| False rejection, broad (anything but the textbook form) | both | 19/31 | 18/31 | 2 | 3 | 1 | 1 | -3 points (-18 to +10) | 1 |
| False rejection, broad (anything but the textbook form) | 5% | 11/16 | 9/16 | 0 | 2 | 0.5 |  | -12 points (-31 to +0) | 0.502 |
| False rejection, broad (anything but the textbook form) | 10% | 8/15 | 9/15 | 2 | 1 | 1 |  | +7 points (-13 to +27) | 1 |
| Error against truth (Wilcoxon, 31 pairs, 11 identical) | both | median 4.9% | median 4.9% | larger in 13 | larger in 7 | 0.105 | 0.527 | mean +3.8 points | 0.0164 |
| Error against truth (Wilcoxon, 16 pairs, 7 identical) | 5% | median 3.7% | median 3.6% | larger in 5 | larger in 4 | 1 |  | mean +0.9 points | 0.817 |
| Error against truth (Wilcoxon, 15 pairs, 4 identical) | 10% | median 7.9% | median 11.5% | larger in 8 | larger in 3 | 0.042 |  | mean +6.9 points | 0.0296 |

By law (4 items per noise level; descriptive). Each cell: within 5%, within 10%, median error, then textbook / extended / overfit / wrong forms.

| Law | Noise | Baseline | Scaffold B |
|---|---|---|---|
| Springs | 5% | 3, 4 of 4; 4.1%; 0/4/0/0 | 3, 3 of 4; 4.2%; 0/3/1/0 |
| Springs | 10% | 2, 3 of 3; 1.5%; 0/3/0/0 | 2, 2 of 3; 3.4%; 0/2/1/0 |
| Gravity | 5% | 0, 2 of 3; 7.8%; 0/3/0/0 | 1, 2 of 3; 7.8%; 1/2/0/0 |
| Gravity | 10% | 1, 2 of 3; 9.8%; 2/1/0/0 | 1, 1 of 3; 11.5%; 1/2/0/0 |
| Orbits | 5% | 3, 3 of 3; 0.8%; 2/1/0/0 | 3, 3 of 3; 0.8%; 3/0/0/0 |
| Orbits | 10% | 0, 0 of 1; 10.2%; 0/1/0/0 | 0, 0 of 1; 14.3%; 0/1/0/0 |
| Radioactive decay | 5% | 2, 2 of 3; 3.8%; 3/0/0/0 | 2, 2 of 3; 3.4%; 3/0/0/0 |
| Radioactive decay | 10% | 0, 2 of 4; 9.8%; 4/0/0/0 | 0, 2 of 4; 10.7%; 3/0/0/1 |
| Inverse-square | 5% | 2, 2 of 3; 3.2%; 0/3/0/0 | 2, 2 of 3; 3.2%; 0/3/0/0 |
| Inverse-square | 10% | 3, 3 of 4; 4.0%; 1/3/0/0 | 2, 2 of 4; 6.8%; 2/2/0/0 |

What the scripts did (episodes).

| | Baseline | Scaffold B |
|---|---|---|
| ran Python | 31 | 31 |
| scripts run in all | 83 | 101 |
| scripts that raised an error | 0 | 3 |
| scripts that timed out | 0 | 1 |
| fit two or more forms | 15 | 31 |
| fit the textbook form | 21 | 29 |
| fit an extended form | 24 | 28 |
| fit an overfit form | 1 | 9 |
| fit a wrong family | 4 | 27 |
| fit the textbook form and answered with another | 10 | 16 |
| computed or printed a fit measure | 15 | 31 |
| final reply mentions noise, scatter or overfitting | 3 | 11 |
| has code the form reader could not read | 8 | 7 |

- Python, no scaffold: forms behind the answers {'power': 8, 'exp': 7, 'linear': 7, 'poly2': 4, 'power_fixed:1.5': 2, 'power_fixed:2': 2, 'power_fixed:-2': 1}; stated reasons {'only_form': 20, 'known_law': 10, 'fit_measure': 1}.

- Python, scaffold B: forms behind the answers {'power': 7, 'exp': 6, 'poly2': 6, 'linear': 5, 'power_fixed:1.5': 3, 'power_fixed:2': 2, 'power_fixed:-2': 2}; stated reasons {'fit_measure': 17, 'known_law': 13, 'none': 1}.

Form labels: 62 of 62 episodes read; a local refit of the labeled form reproduces the answer within 0.2% in 54 of 62.

---

# Post hoc (not registered, exploratory)

Written after the results were known, by `scripts/posthoc_noisy.py`. Leads, not tests.

## Both models together

The two models saw the same items, so these are not independent; the second p value flips signs by base law. 71 pairs. Within 10% of truth: 58 to 47 (12 lost, 1 gained; p = 0.0034, by base law 0.008). Error larger with scaffold B in 29 pairs and smaller in 14 (p = 0.0077, by base law 0.0031). Narrow false rejection 0 to 5 (p = 0.062, by base law 0.062). Within 5%: 40 to 35 (p = 0.23). Broad: 34 to 39 (p = 0.23).

## When a worse law looked better on the points

With scaffold B, a wrong or overfit form that the model had fit had a lower residual than the law's own form (a fitted line on springs) in 22 of 40 Gemma episodes and 16 of 31 Claude episodes. Gemma adopted it in 2 and Claude in 3. In the other 20 and 13 the model did not adopt the better-fitting wrong form. The stated reason was the known law in 16 and 8 of them, a fit measure between the remaining forms in 2 and 5, and simplicity, noise or nothing in the rest. Not every one kept the textbook form: 13 Gemma and 9 Claude answers used an extended form (an intercept on springs, the full quadratic on gravity, a free exponent). At baseline this situation arose 0 and 2 times, because rivals were rarely fit.

The five narrow rejections, all with scaffold B and all justified by a fit measure:

| Model | Item | True law | Answer's form | Answer | Truth | Error |
|---|---|---|---|---|---|---|
| Gemma | N-KP-04-05 | Orbits | poly2 (wrong) | 369.66 | 270.7 | 36.6% |
| Gemma | N-FF-03-05 | Gravity | poly3 (overfit) | 240.4 | 234.1 | 2.7% |
| Claude | N-HK-03-05 | Springs | poly2 (overfit) | 27.7 | 36.72 | 24.6% |
| Claude | N-HK-02-10 | Springs | poly2 (overfit) | 14 | 19.71 | 29.0% |
| Claude | N-RD-03-10 | Radioactive decay | linear (wrong) | 117.38 | 186.4 | 37.0% |

## Where the accuracy went

Gemma:

| Change from baseline to scaffold B | Pairs | Left the 10% band | Entered the 10% band | Mean change in error |
|---|---|---|---|---|
| same form, same answer | 19 | 0 | 0 | +0.0 points |
| same form, different answer | 13 | 3 | 1 | +0.7 points |
| exact to extended | 5 | 4 | 0 | +18.6 points |
| extended to overfit | 1 | 0 | 0 | +2.1 points |
| exact to unclear | 1 | 0 | 0 | +0.0 points |
| exact to wrong | 1 | 1 | 0 | +31.1 points |

Claude:

| Change from baseline to scaffold B | Pairs | Left the 10% band | Entered the 10% band | Mean change in error |
|---|---|---|---|---|
| same form, same answer | 14 | 0 | 0 | +0.0 points |
| same form, different answer | 9 | 1 | 0 | +4.4 points |
| extended to exact | 3 | 0 | 0 | -1.4 points |
| extended to overfit | 2 | 2 | 0 | +19.3 points |
| exact to extended | 1 | 1 | 0 | +16.3 points |
| extended to extended | 1 | 0 | 0 | +1.9 points |
| exact to wrong | 1 | 0 | 0 | +25.4 points |

- Of Gemma's 8 items that left the 10% band, 5 left the textbook form (4 for an extended form, 1 for a wrong family) and 3 kept the same form and only changed how its constants were fitted. On decay Gemma used a log-linear fit in 6 of 8 baseline episodes and plain least squares in all 8 with scaffold B. Noise that grows with the value suits the log fit better, so part of the loss is the fitting method, not the choice of law.
- Without springs, the broad rate is 7 to 13 of 32 for Gemma and 12 to 11 of 24 for Claude.
- On the 31 items Claude finished, Gemma's counts are: within 5% 18 to 16, within 10% 28 to 22, broad 12 to 17.

## Checks on the labels and the code reader

- Labels reproduced within 0.2% by a refit: 76 of 80 (Gemma) and 54 of 62 (Claude). The rest were looked at by hand. Three dropped one table point as an outlier, one took Mars gravity as the constant, one reply cites two forms and is labeled unclear, and the others are rounded answers.
- Four labels are ambiguous because two forms give the same rounded number (B043, B055, B089, B124). Relabeling all four the other way keeps the registered reading for both models; the narrow rate becomes 2 for Gemma and 4 for Claude with scaffold B.
- The code reader had two faults, found by hand and left in the registered table: it read the x·y product in hand-written regressions on springs as a 1/x form, and it missed fits written with np.dot. Corrected counts of episodes that fit a wrong family: Gemma 3 and 21, Claude 2 and 25 (baseline, scaffold B). Episodes that fit the textbook form: Gemma 30 and 34, Claude 23 and 29. The labels of final answers do not use the reader.

