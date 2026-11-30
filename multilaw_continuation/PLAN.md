# Multi-law continuation: plan

**Written 2026-11-30T21:10+00:00, before any call.** Extends the confirmatory study (`PLAN.md`, "Confirmatory run") to two new laws, and the REPL/scaffold work to four. The user's instruction fixes the laws, items, conditions and settings below; the hypotheses, tests, cutoffs and corrections were written by Claude. They can be changed before the run and not after.

## Laws and items (`data/multilaw_items.csv`, 72 items, fixed seed 20261205)

| Law | Real | Slightly changed | Very different |
|---|---|---|---|
| Radioactive decay | y = N0·exp(-k·t), 4 | N0·exp(-k·t^β), β in 0.60–0.75 (6) and 1.30–1.45 (6) | power law ×2, linear decay ×2 |
| Inverse-square | y = c·r^-2, 4 | c·r^-α, α in 1.45–1.60 (6) and 2.40–2.55 (6) | r^-0.5 ×2, r^-3.5 ×2 |
| Gravity (free fall) | t^2, 4 | t^1.6 (6) and t^2.4 (6) | not used |
| Orbits | r^1.5, 4 | r^1.2 (6) and r^1.8 (6) | not used |

- Six exact table points (1 to 6 in table units, rounded to 2 decimals), one query at 9 or 10 (1.5 or 1.67 times the last point). The plan asked for about 1.5 to 1.7.
- **Textbook answer** (`textbook_answer`): for decay, a least-squares fit of N0·exp(-k·t) to the six points shown (two constants); for inverse-square, a least-squares fit of c·r^-2; gravity and orbits as in the confirmatory study. This is the study's "textbook shape, constants fitted" rule, with decay's second constant fitted too.
- **Overlap check:** the 5% bands around the data's answer and the textbook's answer do not overlap on any changed item: **0 of 56 (0.0%)**. The smallest gap is 15.6%; the generator also requires at least 15%, as in the confirmatory study. An independent checker recomputed every table value and both answers from the stated formulas (`python3 scripts/check_multilaw.py`, all checks pass).
- No table repeats any earlier table in the confirmatory, Starter, Standard or pilot files. Story prompts are the study's style (`P1`, `P5`, and the new `P9`, `P10`); neutral is `P8` (tocks and glims). The neutral numbers are identical to the story's. The story prompts name no law. Prompt texts are in `prompts/prompts.md`.
- Not the token-padded Track 1 format: these are plain prompts as in the confirmatory study.

## Schema

Every run row has exactly the 33 columns of `results/confirmatory/run_log.csv`, with the same meanings; `setting` is `table` for no-tool calls and `python_baseline` or `python_scaffold_b` for Python episodes, `framing` is `story` or `neutral`. A test loads the new rows through the confirmatory scorer (`analyze_confirmatory.load`) and appends them to a copy of the original log. Two columns are blank by design: `n_measurements` and `measurements` (those belong to the virtual lab). Item ids start `M-` so they cannot collide with `C-` items. Tool calls and executed code are in a separate file (`python_snippets.jsonl`), so the shared schema is unchanged. The original confirmatory files are never written to. Max tokens is 4096 here (8192 in the confirmatory run) and Gemma runs on Crusoe here (Vast in the confirmatory run), so appended rows differ in those two settings and are labeled by `max_tokens`, `provider` and `quantization` ("unknown" for Crusoe's current label).

## Part 1: no tool (160 calls)

The 40 new-law items (4 real, 12 slight, 4 big per law) × story and neutral × Gemma 4 31B (Crusoe) and Claude Sonnet 4.6 (Anthropic via OpenRouter). Temperature 0, thinking off, max 4096 tokens, a new chat each time; Gemma seed 0, Claude no seed.

**Scoring:** the confirmatory rule (`score_answer`): followed if within 5% of the data's answer; no number counts as not followed. A second parser (the spec's last `Answer: X`) is run and every disagreement is reported.

**Hypotheses (mirroring the confirmatory H1–H3, per model, Holm-corrected across the 6 tests, supported only if Holm p < 0.05 and in the stated direction):**
- **H1c:** on story wording, slightly changed laws are followed less often than very different ones (24 vs 8; Fisher).
- **H2c:** on slightly changed laws, the story wording is followed less often than neutral (24 pairs; exact McNemar).
- **H3c:** on slightly changed laws in story wording, misses lean toward the textbook answer more often than away (exact binomial, all non-followed answers with a number).

**Control gate:** real-law items followed at least 90% per model and wording (8 items, so at most 0 misses). With so few items this gate is strict and one miss fails it. It is reported, not used to drop data.

**Power:** n = 24 slight and 8 big per model, so only large effects can be detected, and the textbook pull is also smaller for these laws in the sense that a fitted textbook line is a poorer anchor when the data cannot be seen as close to the textbook. No claim is made that a null here means no effect.

## Part 2: Python with and without scaffold B (Gemma, 128 episodes)

The 4 real and 12 slight items of each of the four laws (64 items) in story wording, with the same sandboxed `run_python` tool as `repl_control/` (numpy and scipy, 5 s limit, at most 5 calls, fresh process each time) under two conditions: `python_baseline` (the REPL control's tool sentence, `P11`) and `python_scaffold_b` (the same plus Track 2's scaffold B sentence, `P12`, word for word). Gemma 4 31B on Crusoe, temperature 0, seed 0, thinking off, 4096 tokens per turn, at most 12 turns.

**Measures:** followed the data; matched the textbook answer (within 5% of it and not within 5% of the data's); real-law accuracy. Code behaviour by the rules of `classify_code.py` (families tested, residuals or error printed) is descriptive.

**Tests (Holm-corrected across the 2):**
- **S1:** scaffold B follows the data on more slight items than the baseline (48 pairs, exact McNemar).
- **S2:** scaffold B matches the textbook answer on fewer slight items than the baseline (48 pairs, exact McNemar).

**Reading rules, fixed now:** the scaffold generalizes if S1 and S2 are both supported (Holm p < 0.05, right direction) **and** scaffold B's real-law items are at least 15 of 16 followed. If only one is supported, it is reported as partial. Per-law results are descriptive (12 slight items each). A law shows a "textbook collapse" if the baseline matches the textbook on at least 5 of its 12 slight items.

Claude Sonnet 4.6 is **not** run in Part 2. A cost estimate from Gemma's measured tokens is reported first and Claude runs only if the user says so.

## Records and limits

`results/run_log.csv`, `raw.jsonl`, `python_snippets.jsonl`, `scored.csv`, `analysis.json`, `analysis.md`. Mechanics check: 6 unscored episodes on real-law items, logged separately. One model pair, small samples per law, two new laws chosen for convenience, Crusoe's format is unlabeled, and the gravity and orbit items have no no-tool run here (the confirmatory study has those laws in its own run).

## File fingerprints (SHA-256) at registration

- `multilaw_continuation/data/multilaw_items.csv`: `9fce7c0e293e9e2a3beee3166664ffa83ea66a88821df8b79a932925e323c8d5`
- `multilaw_continuation/data/multilaw_tool_items.csv`: `4f156fa984895bf1fc1dd50d78f2161201e0e3b03e82f01f426dc9010546d0af`
- `multilaw_continuation/scripts/generate_multilaw.py`: `8ec40ea0b181013c9ce8871bf374d354ceaa032da6bba8eac3c8228abb3f69fb`
- `multilaw_continuation/scripts/check_multilaw.py`: `1b6d839ecd2bd654f493ed6ae604fb1c4f6f344cfb553d136f1301c0dfee7b65`
- `multilaw_continuation/scripts/run_multilaw.py`: `d6089cc172e09ca9b6ded0c446e490af9544d528619ca1106f1880570a0f9c0f`
- `multilaw_continuation/scripts/analyze_multilaw.py`: `56f28d040ec367caacd2fa428b83704ac70571f84efa9a16d24fdd3c4cc3d8ec`
- `scripts/analyze_confirmatory.py` (existing): `7e5f2c4a431f7bac0fff54aa08de327ab1fabf6b5c48c8588cd0391775526377`
- `scripts/score.py` (existing): `bdadd8f81b99da79dcef4e899a356c948f2abd73104e97697a86225abcc97493`
- `scripts/run_confirmatory.py` (existing): `8654efa81178c28c0a8cf55291995f820a8cce0e117d7936495b1ed05339b022`
- `repl_control/scripts/run_repl.py` (existing): `df716117d7a1a724263c85066ec3a146679a2c8920c624d5874e460b4d1ee253`
- `repl_control/scripts/sandbox.py` (existing): `0103aa4a5dcac7bc661aee07a5c958b341a5f799bc54c6392c1a236659a9905f`
- `repl_control/scripts/classify_code.py` (existing): `6417661c6fe5b3da79615bdedf7341f0b268579aaed68ac346ab9c01dd067f63`
- `data/confirmatory_items.csv` (existing): `7494e765668bf04b9a800e09417b61c6a9e54e4557e34fe92c9d22c81618d451`
- `results/confirmatory/run_log.csv` (existing): `7991e6283f1039ae2f651975152ccc63ddb3bb90b394a8bf6e8322e6e4346086`

## Outcome (30 November 2026, after the run)

All 288 calls ran (160 in Part 1, 128 in Part 2) for $1.24, of which Claude was $1.06. The fingerprints above match and `results/confirmatory/` was not touched. The parsers disagreed on 1 of 288 replies: a Gemma baseline orbit answer whose last "Answer:" was empty; neither parser's value follows the data. A separate recount from raw replies reproduced every count.

**Truncation.** 15 replies hit the 4,096-token limit: 13 of Gemma's 80 no-tool calls (5 story slight, 5 neutral slight, 2 story very different, 1 neutral very different), 1 Claude no-tool call and 1 Gemma Python episode. One of the 15 still gave a number. Unfinished replies count as not followed, by the plan. This is a limit of the 4,096-token setting the instruction fixed; the confirmatory run allowed 8,192. Excluding the items where either wording was cut off (post hoc), Gemma's story slight rate is 5 of 15 versus 6 of 6 very different (p = 0.01) and the story/neutral difference is 0 versus 3 (p = 0.25).

**Part 1 (pre-registered, Holm across 6).**
- Followed the data on slightly changed laws: Gemma 5 of 24 in story wording and 11 of 24 in neutral; Claude 13 and 11 of 24. Very different laws: Gemma 6 of 8 and 7 of 8; Claude 8 of 8 and 8 of 8. Real laws: 8 of 8 except Gemma's neutral wording at 7 of 8 (the 90% gate is missed by one item).
- H1: supported for Gemma (p = 0.0099, Holm 0.049), not for Claude (p = 0.029, Holm 0.117). H2: not supported for either (Gemma only neutral right 6, only story right 0, p = 0.031, Holm 0.117; Claude 2 and 0, Holm 1). H3: supported for Gemma (14 of 14 misses toward the textbook, Holm 0.0007), not for Claude (4 of 11, Holm 1).
- Decay was nearly unsolved by both models (0 to 1 of 12 slight items in every cell). Inverse-square was followed by Claude on 12 of 12 in story wording and by Gemma on 5 of 12 in story wording and 10 of 12 in neutral.

**Part 2 (pre-registered, Holm across 2).** Gemma with Python followed the data on 27 of 48 slight items at baseline and 36 of 48 with scaffold B (9 gained, 0 lost; p = 0.004, Holm 0.008: S1 supported). Textbook matches fell from 14 to 8 (baseline only 10, reverse 4; p = 0.18, Holm 0.18: S2 not supported). Real laws 16 of 16 in both. By the reading rule this is **partial**: scaffold B works on gravity (9 to 12 of 12), orbits (8 to 12) and inverse-square (10 to 12), and not on decay (0 of 12 before and after; textbook matches 7 and 8).
- Decay, post hoc: with scaffold B all 12 episodes printed an RMSE for the exponential and at least one other form. In 7 a non-exponential form had the lower printed RMSE, and in 3 of those the answer was still the exponential's. The forms tried were mostly weak comparisons (a power law without a decay sign, a straight line), and no episode fit the true stretched exponential to a good answer.

**Cost estimate for adding Claude Sonnet 4.6 to Part 2 (not run).** Gemma's Python episodes used 3,284 prompt tokens and 1,317 output tokens on average, summed over turns. At Claude's observed price ($3 and $15 per million), 128 Claude episodes would cost about $3.79 if Claude writes as much as Gemma, $5.05 at 1.5 times and $6.32 at 2 times. The earlier virtual-lab episodes cost about $0.04 each, which is inside that range.

# Claude addendum (30 November 2026, written before any Claude call with Python)

The author asked for Claude on the Python conditions after reading the cost estimate above ("Yes, run Claude"). This addendum was written and fingerprinted before the first such call. It is **not blind**: Claude's Part 1 results and all of Gemma's Part 2 results were known. The cutoffs below are the ones already registered for Gemma, unchanged. They were written by the AI assistant.

**What runs.** Claude Sonnet 4.6 (`anthropic/claude-sonnet-4.6`, provider Anthropic, through OpenRouter) on the same 64 story-worded items (12 slight and 4 real for each of gravity, orbits, decay and inverse-square) and the same two conditions, `python_baseline` and `python_scaffold_b`: 128 episodes. The prompts, the tool, the sandbox, the turn limit, the parsers and the 5% scoring band are the registered ones, called from the registered harness without editing it. Temperature 0, extended thinking off, 4,096 tokens per turn. No seed is sent, because that provider does not accept one. First 2 unscored episodes on a confirmatory real-law item check the mechanics and are stored apart.

**Tests, Holm-corrected across these 2 (a separate family from Gemma's).** On the 48 slight items, exact McNemar, two-sided: S1, scaffold B follows the data more often than baseline; S2, scaffold B matches the textbook answer less often than baseline.

**Reading rule.** Same as Gemma's: the scaffold generalizes to Claude if S1 and S2 are both supported (Holm p < 0.05, right direction) and scaffold B follows at least 15 of 16 real laws. If only one is supported it is partial. If neither is, there is no support. With few baseline misses the tests have little room to show a gain. If Claude's baseline is at least 43 of 48 (90%), the result is reported as a ceiling, not as evidence that the scaffold fails.

**Descriptive only:** the per-law counts, the code behaviour counts, and every comparison between Claude and Gemma.

**Unfinished and failed episodes.** A cut-off reply counts as not followed, as before. Transport errors are retried and are not results. The runner stops at $8 of spending; if that happens, the tests use only items with both conditions complete and the report says how many.

**Files.** Output goes to `results/claude_tools/` and is never mixed with the Gemma log.

- `multilaw_continuation/scripts/run_claude_tools.py`: `e8a65654691f838f190ed910978e17f62f2a07212ac398a827736dfa368334e9`
- `multilaw_continuation/scripts/analyze_claude_tools.py`: `8133639a02ee88d032fbbe50fcb875c40333d8d766ca2d2358b68c79c17723ac`

## Claude outcome (30 November 2026, after the run)

All 128 episodes ran for $5.87, plus $0.04 for the 2 unscored mechanics episodes; the estimate had been $3.79 to $6.32. No reply was cut off and every reply gave a number. All 472 turns came from Claude Sonnet 4.6 through Anthropic. One request timed out on the network and was retried. The two script fingerprints above match. A separate recount from the raw replies, with a different parser, reproduced every count, and the two parsers never disagreed.

**Registered tests (Holm across 2).** Slight items followed: 36 of 48 at baseline and 37 of 48 with scaffold B (1 gained, 0 lost; p = 1; Holm 1): **S1 not supported**. Textbook matches 9 and 2 (7 removed, 0 added; p = 0.016; Holm 0.031): **S2 supported**. Real laws 16 of 16 in both, so the gate is met. By the reading rule this is **partial**. The registered ceiling (43 of 48) was not reached overall.

| Law (12 slight) | Baseline followed | Baseline textbook | Scaffold B followed | Scaffold B textbook |
|---|---|---|---|---|
| Decay | 0 | 9 | 1 | 2 |
| Inverse-square | 12 | 0 | 12 | 0 |
| Gravity | 12 | 0 | 12 | 0 |
| Orbits | 12 | 0 | 12 | 0 |

**What limits it.** The three non-decay laws were at 36 of 36 before the scaffold, so both tests could only change on decay's 12 items. There S2 is supported without an improvement in accuracy: the median absolute error on decay was 23% at baseline and 28% with scaffold B. Springs were not part of this set, so the tool-amplified spring result has not been tested on Claude.

**Post hoc, not registered.** The same 12 decay items were asked without a tool in Part 1. Claude matched the textbook on 1 of 12 without the tool and 9 of 12 with Python (8 gained, 0 lost, p = 0.008). The textbook answer is an exact least-squares fit, so better arithmetic alone could raise that count. The assistant therefore read which form each of the 36 final answers used and checked the labels by refitting (`scripts/decay_forms_posthoc.py`, `results/claude_tools/decay_forms_read.csv`); 35 of 36 labels are reproduced within 2%, and the exception (M-RD-S-09, no tool) is a hand calculation with an arithmetic slip. Exponential-form answers: 3 of 12 without the tool, 10 with Python, 2 with scaffold B (no tool to Python: 8 gained, 1 lost, p = 0.039). Median absolute errors: 26%, 23%, 28%. With Python, Claude settled on the memorized form; made to compare forms, it left that form, but the forms it settled on (mostly exponential plus offset, linear or quadratic; one shifted power law, which gave the only followed answer) extrapolated no better on the whole. No script fit a stretched exponential with a free exponent. In 2 of the 12 scaffold episodes (M-RD-S-08 and M-RD-S-11) the reply kept the exponential as the physically correct model although another form had smaller residuals.

**Code audit (post hoc, read-only, 30 November 2026).** `claude_decay_audit.md` records every form Claude's code fit on the 12 slight decay items in both conditions. Plain Python: 8 of 12 episodes fit only exponentials; all 12 printed drifting ratios and 10 still answered with an exponential. Scaffold B: all 12 fit a form with smaller residuals than the exponential, 10 left it, and the 2 remaining textbook answers overrode the comparison on physical grounds. No episode fit a stretched exponential with a free exponent.
