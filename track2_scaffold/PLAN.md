# Track 2: falsification scaffold (physics wording)

**Written 2026-11-30T04:33+00:00, before any Track 2 call.** Does one added, domain-neutral instruction stop Gemma's straight-line habit when it has Python? Baseline: the un-scaffolded Python physics run in `repl_control/` (7 followed, 16 straight line, 1 neither of 24 slight springs; 8 of 8 real springs).

## What is fixed

- **Items:** the 24 slight-spring and 8 real-spring test items in `track1_mech_interp_v2/data/pairs_springs.jsonl`, **physics wording only**. Two scaffolds, so 64 episodes. These items have been used before, so this is a follow-up and not a fresh test.
- **Prompt:** the exact v2 physics text, the same tool sentence as the REPL control, and then one added sentence:
  - **A (residual check only):** "Before you give your final answer, your Python script must compute and print the residual (or percent error) at every data point."
  - **B (generic falsification):** "Before you choose a model and give your final answer, your Python script must fit at least two distinct candidate functional forms and compare their residuals."
  - Neither mentions a power law, "nonlinear" or "curve", or any physics term (checked by a test). B says "two distinct candidate functional forms" and so tells the model to look at more than one, which is the thing being tested.
- **Model and tool:** Gemma 4 31B on OpenRouter, Crusoe only (format label "unknown" when checked), no fallback, temperature 0, seed 0, thinking off, at most 4096 tokens per turn, at most 5 tool calls, 12 turns, the same sandbox and tool description as the REPL control. Episodes shuffled.
- **Mechanics check:** 2 unscored episodes (one per scaffold) on a Track 1 v2 pilot item, not one of the 32.

## Scoring and classification

The spec parser and the study's separate scorer, 5% bands, as before. Code behavior uses the same rules as `code_behavior_check.py` (model families tested, R or R2, residuals printed, tool calls), plus "residuals or percent error" for scaffold A. Scripts are fingerprinted below.

**Comparisons (paired, exact, descriptive, not corrected for several tests):** each scaffold against the baseline, and B against A, on the 24 slight springs, for straight lines and for followed. Real springs: followed out of 8.

## Reading the result, fixed in advance (slight springs, straight-line answers per scaffold)

- **Eliminates the collapse:** 3 or fewer straight lines.
- **Reduces it:** 4 to 8.
- **Does not fix it:** 9 or more.
- The scaffold is also costly if real springs fall below 7 of 8.

These cutoffs were chosen by Claude, not the user, before any Track 2 result.

## Limits known in advance

A and B are hints, so a gain shows that prompting helps and does not locate the prior. The baseline was collected earlier and was not rerun, so a change in the host between runs cannot be ruled out. One model, 24 slight springs.

## Records

`results/episodes.jsonl` (full transcripts), `results/snippets.jsonl` (executed code and output), `results/scored.csv`, `results/analysis.md`, `results/mechanics_check/`. Tests: `python3 tests/test_scaffold.py`.

## File fingerprints (SHA-256) at registration

- `track2_scaffold/scripts/run_scaffold.py`: `79b931688f553f7370accb008f2a0c29dbf7d802c288920d9b45ddbf3049ca61`
- `track2_scaffold/scripts/analyze_scaffold.py`: `2794ea160e8f1f8fde633f940fe99133196e7d169dbe91876c010fdbfa348090`
- `repl_control/scripts/run_repl.py`: `df716117d7a1a724263c85066ec3a146679a2c8920c624d5874e460b4d1ee253`
- `repl_control/scripts/sandbox.py`: `0103aa4a5dcac7bc661aee07a5c958b341a5f799bc54c6392c1a236659a9905f`
- `repl_control/scripts/classify_code.py`: `6417661c6fe5b3da79615bdedf7341f0b268579aaed68ac346ab9c01dd067f63`
- `repl_control/scripts/code_behavior_check.py`: `48d919fbb47696a5dfb235de9acbc528bc85e0c0169c615343e53a21e989e522`
- `repl_control/scripts/analyze_repl.py`: `db5912fd4eab5a83b7001f8af40137723a372a5b3c05e573ad9a9fd2f7ae6468`
- `track1_mech_interp_v2/data/pairs_springs.jsonl`: `cf777e4947ffe6dfd97a3d1c4525a9a2c8d17cb0cc257505f38a3807b5d54b4c`

## Outcome (30 November 2026, after the run)

All 64 episodes ran on Crusoe for $0.042 with the registered files. The two parsers agreed on every answer and nothing was cut off. Tables: `results/analysis.md`.

- **Scaffold A (print residuals) does not fix it, by the fixed rule:** 10 straight lines of 24, 11 followed, 3 neither (baseline 16, 7, 1). Straight lines fell by 6 with none gained (p = 0.03); followed rose by 6 and fell by 2 (p = 0.29). All 24 printed residuals or percent error. In the 10 straight-line answers the largest error printed on a shown point was 9% to 10%, none mentioned a curve, a pattern or a nonlinear model, and all 10 were laws with exponents 0.55 to 0.70. That is the residual-dismissal pattern. The baseline's 16 had not printed residuals at all.
- **Scaffold B (compare two forms) eliminates the collapse, by the fixed rule:** 0 straight lines, 21 followed, 3 neither (baseline 16, 7, 1). Straight lines fell by 16 with none gained (p = 0.00003) and followed rose by 16 and fell by 2 (p = 0.001). All 24 compared at least two families. Versus A: straight lines 0 versus 10 (p = 0.002), followed 21 versus 11 (p = 0.002).
- **Real springs:** 8 of 8 in both.
- **The 3 neither answers** are the same three exponent-1.4 items in A and B (a quadratic fit that lands 5.1% from the data, just outside the 5% band).
- **Hand check:** families agreed with the code in all 12 sampled episodes.

Scaffold B tells the model to look at more than one form, so it shows prompting helps and does not locate where the prior sits. The baseline was not rerun, so a change in the host cannot be excluded.
