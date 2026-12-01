# Noisy real-law controls: plan

**Written 2026-12-01T00:28+00:00, before any call of this study (including the mechanics check).** Scaffold B ("fit at least two distinct candidate functional forms and compare their residuals") helped Gemma leave the textbook on changed laws. Every real-law control so far had exact numbers, so the true law fit perfectly and nothing could beat it. Here the laws are real and the numbers are noisy, so a more flexible form always fits the points at least as well. **Question: does scaffold B make models overfit or reject true laws?**

The user fixed the laws, items, noise levels, conditions, models, order, budget and the three outcome classes. Claude (the assistant) wrote the hypotheses, the extra class ("extended"), the tests, the cutoffs, the seeds and the cost rule, without the user's review before the run. They can be changed before the run and not after.

## Items (`data/noisy_items.csv`, 40)

| Law | True law | Constants | Prompt |
|---|---|---|---|
| Springs | y = k·x | k log-uniform 1.2 to 9 cm per 100 g | P4 |
| Gravity | d = c·t² | c log-uniform 1.2 to 9 | P1 |
| Orbits | T = c·r^1.5 | c log-uniform 1.2 to 9 (r in tens of thousands of km) | P5 |
| Radioactive decay | N = N0·exp(-k·t) | N0 log-uniform 300 to 950, k uniform 0.10 to 0.28 | P9 |
| Inverse-square | I = c·r^-2 | c log-uniform 1500 to 9000 | P10 |

- 4 base laws per law (20), law seed 20261207, new constants that repeat no earlier item. Query at 9 or 10 table units, 1.5 or 1.67 times the last point, two of each per law.
- **Noise:** each base law is shown twice, at 5% and at 10%. Shown value = max(0.01, round(true value × (1 + σ·z), 2)) with σ = 0.05 or 0.10 and z from a standard normal, drawn independently for each point and each rendering (240 draws, noise seed 20261208, `random.Random.gauss`). **No draw was rejected or redrawn.** 0 values were clamped. The draws have mean -0.005 and SD 0.957.
- `y_true` is the noiseless law at the query, at full precision. `clean_table` and `noise_z` are stored. Columns are those of `multilaw_items.csv` plus `base_id`, `noise_pct`, `y_true`, `clean_table`, `noise_z`. The neutral-wording columns are blank (physics wording only).
- The prompts are the existing ones, word for word. **They do not say the numbers are noisy.**
- `scripts/check_noisy.py` (does not import the generator) recomputes every value from the formula and the seed: all checks pass.

## What a perfect fitter would score (from the items alone, `data/reference_fits.json`)

| Rule | Within 5% | Within 10% | Median error |
|---|---|---|---|
| True form, plain least squares | 23/40 | 34/40 | 4.4% |
| True form, least squares weighted by 1/y | 33/40 | 38/40 | 2.4% |
| Free exponent (exponential plus offset for decay) | 12/40 | 21/40 | 9.8% |
| Quadratic | 4/40 | 10/40 | 21.2% |
| Cubic | 3/40 | 7/40 | 90% |
| Lowest residual among true form, extended form, line, quadratic, cubic | 7/40 | 12/40 | 36% |
| Lowest AICc among the same five | 23/40 | 34/40 | 4.4% |

So a miss of the 5% band is **not** by itself a rejection of the law: the right law with ordinary least squares misses 17 of 40. The extended form has a smaller residual than the true form on 40 of 40 items and the quadratic on 30 of 40, so a model that picks the lowest residual must leave the textbook form. The weighting a model uses also matters, and is not part of the false-rejection question.

## Conditions, models and order

`python_baseline` (P11) and `python_scaffold_b` (P11 then P12), the same sentences, sandbox, tool (numpy and scipy, 5 s, at most 5 calls, 12 turns), temperature 0, thinking off and 4,096 tokens per turn as `multilaw_continuation/`, imported from its registered harness without editing. Items in a fixed random order (seed 20261209), the two conditions of an item adjacent in random order. A copy of every request's text and settings is kept (`requests.jsonl`), because the earlier runs stored only replies.

1. **Mechanics check:** 2 unscored Gemma episodes on a noisy item outside the 40.
2. **Gemma 4 31B on Crusoe** (format "unknown", no fallback, seed 0): 80 episodes.
3. **Claude Sonnet 4.6** (Anthropic through OpenRouter, no seed): 80 episodes, **only if the estimate fits.** Estimate = Gemma's mean input and output tokens here × the Claude/Gemma token ratio for the same condition in the multi-law run × $3 and $15 per million, for 80 episodes. Claude runs only if 1.25 × the estimate is at most $4.00 and at most the account balance. The runner starts no new Claude episode above $3.60, sends no further turn above $3.74, and so cannot pass $4.00. If it stops early, only items with both conditions complete are compared, and the report says how many. No GPU is rented.

## Scoring (against `y_true`)

1. **Accuracy:** within 5% and within 10%, number after the last "Answer:" by the study's parser (`score.py`), checked by the spec parser; every disagreement is listed. No number or a cut-off reply counts as outside both bands.
2. **Median relative error (%)** by law, noise level and condition (no number counts as infinite).
3. **Form behind the final answer**, for every episode:

| Class | Meaning |
|---|---|
| (a) textbook ("exact") | the true law's form with only its constants fitted, by any method, including an exponent fitted and then rounded to the textbook value |
| (a+) extended | the textbook form with extra free parameters: a free exponent, an offset or an intercept; t² plus lower terms on gravity; a stretch or an offset on decay |
| (b) overfit | polynomial of degree 3 or more, a spline or interpolation, or degree 2 on springs |
| (c) wrong family | any other form, including a straight line on a curved law |
| unclear | no usable answer, or the form cannot be told from the reply and the code |

The user's classes are (a), (b) and (c). The (a+) class is added because a free exponent of 1.9 instead of 2 is neither the textbook law nor a wrong family, and it is how this study's "slightly changed" laws differ. Two rates are reported: **narrow false rejection** = (b) + (c), the user's definition, and **broad false rejection** = (a+) + (b) + (c), anything but the textbook form. `scripts/forms.py` holds the mapping for every law.

**How forms are read.** Every script is parsed (`forms.py`, developed only on earlier runs' code: 256 episodes, a form found in all; 33 of 33 hand-written test functions right). Every final reply is read by the assistant from shuffled packets without model, condition or noise level (`make_packets.py`; a reply can still reveal its condition), and labeled with a form and a stated reason (known law, lowest residual or fit measure, simplicity or noise, only form fit, none stated). Each label is checked by refitting that form locally: the share of answers reproduced within 0.2% is reported, as is every mismatch. The reader is the assistant that ran the study, not an independent coder. Code the parser cannot read is counted and read by hand.

## Tests

Per model, paired by item (40 pairs), two-sided, Holm-corrected across the 5, scaffold B against baseline: **A5** within 5% and **A10** within 10% (exact McNemar); **E** relative error (Wilcoxon signed-rank on pairs with both numbers, identical pairs dropped); **R_narrow** and **R_broad** (exact McNemar). Gemma and Claude are separate families. The same comparisons at 5% and at 10% noise are reported uncorrected. Because two items share each base law, a bootstrap interval and a sign-flip p value by base law (20 clusters, seed 20261211) are given for each.

**Hypotheses (written before any result).**
- **H1:** scaffold B raises false rejection (R_narrow and R_broad higher).
- **H2:** scaffold B lowers accuracy (A5 and A10 lower, E larger).
- **H3 (descriptive):** both effects are larger at 10% than at 5% noise.

**Reading rule per model, fixed now** (Holm p < 0.05 and the stated direction):
- **Harm:** R_narrow or R_broad higher **and** at least one of A5, A10, E worse.
- **More rejection without a detected accuracy cost**, or **worse accuracy without a detected rise in rejection**, if only one side is met.
- **Benefit** if a test is significant in the other direction.
- **No detected difference** otherwise. With 40 pairs this is not evidence of no harm: at least 8 one-way discordant pairs are needed to pass Holm, and the intervals say what is still possible.

## Records

`results/gemma/`, `results/claude/` (run_log.csv, raw.jsonl, python_snippets.jsonl, requests.jsonl, spend.jsonl), `results/mechanics_check/`, `results/reading/`, `results/claude_estimate.json`, `results/scored.csv`, `results/analysis.json`, `analysis.md`. Nothing is committed or pushed until the user has reviewed the results.

## Limits known in advance

Two models, 20 base laws, one run each. Extrapolation to 1.5 to 1.67 times the table punishes flexible forms by design. The prompts do not say there is noise, so a model has to infer it from the scatter. Scaffold B asks for a residual comparison, so it is expected that more forms are fit; the question is which one is used. Gemma's format on Crusoe is unknown. The same items are not run without Python.

## File fingerprints (SHA-256) at registration

- `track2_noisy_controls/data/noisy_items.csv`: `6340c71bc8ecca0d112bfd09e14fb791963020c44a9f9bf9072057780580e7a6`
- `track2_noisy_controls/data/reference_fits.csv`: `b318cd8b6c779c2c75cfa0cd96afb74499e689d9250322c062bfbe8f6795b9f8`
- `track2_noisy_controls/scripts/generate_noisy.py`: `4f3ddaa2971167ea23e7485ad21e0524a2ed1f2c1c2d98683c62fb980f9f8db2`
- `track2_noisy_controls/scripts/check_noisy.py`: `03faf6dd13fbb8ebb67e078affa790b85aaac2d86a7b8bda59a0083d9783c179`
- `track2_noisy_controls/scripts/reference_fits.py`: `f8f43fd9c6c790466231cd9cb4a00b61504c5786cb0059d6a38249d48ab162d0`
- `track2_noisy_controls/scripts/forms.py`: `48b3e5e050fd2aac89001f2cb808ad0c1add0e67cb19b11d5aaad0b069b4704d`
- `track2_noisy_controls/scripts/run_noisy.py`: `4055f0d60364a61bf675394b63cdb71b2356df45de4ab1c4ec9b38116f5c7e47`
- `track2_noisy_controls/scripts/make_packets.py`: `3fbb545cd9ea1928ef2cc02867e9e5b7ac5ff8cb2793e451dd24efa1475fd06f`
- `track2_noisy_controls/scripts/analyze_noisy.py`: `6aed2beb1ae9e4c7638930c856f5a8bbe2d33860c028127621fc45ecc5d7f504`
- `multilaw_continuation/scripts/run_multilaw.py`: `d6089cc172e09ca9b6ded0c446e490af9544d528619ca1106f1880570a0f9c0f`
- `repl_control/scripts/run_repl.py`: `df716117d7a1a724263c85066ec3a146679a2c8920c624d5874e460b4d1ee253`
- `repl_control/scripts/sandbox.py`: `0103aa4a5dcac7bc661aee07a5c958b341a5f799bc54c6392c1a236659a9905f`
- `repl_control/scripts/analyze_repl.py`: `db5912fd4eab5a83b7001f8af40137723a372a5b3c05e573ad9a9fd2f7ae6468`
- `scripts/score.py`: `bdadd8f81b99da79dcef4e899a356c948f2abd73104e97697a86225abcc97493`
- `scripts/lab.py`: `e4ef9af2fdbcc4e81425912875ded0f8962b0df06c05a3ee5129a9c4557f824e`
- `scripts/run_openrouter.py`: `49530041996d44644f3de5cd95365fb9b12d2256954c62a08f746667e2dbe528`
- `scripts/analyze_confirmatory.py`: `7e5f2c4a431f7bac0fff54aa08de327ab1fabf6b5c48c8588cd0391775526377`

## Outcome (1 December 2026 UTC, after the run)

Gemma ran 80 of 80 episodes on Crusoe for $0.062 (plus $0.003 for the 2 mechanics episodes). Claude's registered estimate was $2.97 ($3.71 with the margin; balance $4.42), so it ran. It stopped at 62 episodes (31 complete pairs, no half pairs, $3.51 of the $4.00 cap). The stop was not the registered $3.60 rule: with $0.92 left, OpenRouter refused a request that could have exceeded the balance. It was not resumed. The order was random and fixed in advance, and no answer had been read. Claude cost about $0.056 per episode against an estimated $0.037, so the estimate was too low. Nothing was cut off, every reply gave a number, and the two parsers never disagreed. Every fingerprint above matches.

**Registered reading: no detected difference for either model.** Results, the tables by law and noise level, and the post hoc section are in `analysis.md`. H1 and H2 are not supported; H3 is mixed.

**Changes after registration, none to the registered scripts.** (1) `verify_noisy.py`, `posthoc_noisy.py` and `finish_report.py` were written during or after the run and are not fingerprinted; `finish_report.py` wraps the registered report and adds a summary and the post hoc section. (2) The code reader in `forms.py` made two errors, found by hand: a 1/x tag from the x·y product in hand-written regressions on springs, and missed `np.dot` fits. They affect only descriptive counts of forms tried. The registered counts are kept and corrected counts are given beside them. (3) One script timed out in the run and finishes when rerun.
