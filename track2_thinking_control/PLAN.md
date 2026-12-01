# Thinking-mode control on springs: plan

**Registered: 2026-12-01T03:52+00:00**, after the 2-episode smoke test and before any of the 64 scored calls. Drafted before any call; the changes since the draft are the endpoint, the token limit, the spending stop, the token-count note and the two-pass trace audit, all made without seeing a scored answer.

**Question.** With Python and thinking off, Gemma answered 16 of 24 slightly changed springs with a straight line, against 6 without the tool. Does thinking before and between tool calls remove this, or does the model notice the misfit in its thinking and keep the line anyway?

The user fixed the items, model, conditions, smoke test, audit classes and no GPU rental. The user first asked for no OpenRouter; there was no direct Crusoe key and the baselines had used OpenRouter pinned to Crusoe, so the user then chose that route. Claude (the assistant) wrote the hypotheses, tests and cutoffs, without the user's review before the run. The user saw the draft plan's location and did not change it.

## What is fixed

- **Items:** the 24 slight-spring and 8 real-spring test items in `track1_mech_interp_v2/data/pairs_springs.jsonl`, physics wording, the same 32 as `repl_control/` and `track2_scaffold/`. They have been used before, so this is a follow-up, not a fresh test.
- **Conditions (64 episodes):** `no_tool_physics_thinking` (the exact no-tool prompt) and `python_physics_baseline_thinking` (the exact REPL prompt, tool, sandbox, 5-call and 12-turn limits). No scaffold. A test checks that all 64 prompts are identical to the baselines' saved prompts.
- **Model:** Gemma 4 31B, temperature 0, seed 0, thinking on (`reasoning: {"enabled": true}`), at most 16,384 tokens per turn (the baselines used 4,096 with thinking off). Thoughts are passed back between tool calls within an episode, as Google's Gemma guide requires. Order shuffled (seed 20261212).
- **Endpoint:** OpenRouter pinned to Crusoe, no fallback, `require_parameters` on: the route of the baselines. Format label on Crusoe unknown, as before. Apart from thinking and the token limit, the request is the baselines'. Spending stops at $0.60 for the study; the estimate from the smoke test is about $0.34.

## Smoke test (2 unscored episodes, an item outside the 32)

Passes only if both first replies contain a thinking trace, neither hits the token limit, both end in `Answer: <number>`, and `run_python` was executed at least once. If the parameter is refused or ignored, the study stops there and is reported.

**Result: passed.** Crusoe served both. The trace came back in the field `reasoning` (with `reasoning_details`). The Python episode ran 4 scripts in 5 turns with no parsing error, and its prompt grew by the full previous completion each turn, so thoughts stayed in context between calls. The no-tool episode used 14,258 of 16,384 tokens, so **some no-tool episodes may be cut off.** The reported `reasoning_tokens` (6,209 for a 24,127-character trace inside a 14,258-token completion with a 1,586-character reply) undercounts thinking, so total output tokens and trace characters are recorded too.

## Scoring

Both parsers (`score.py` and the spec parser) on the final reply only, 5% bands for followed_data and straight_line. A cut-off reply or no number counts as neither. If any episode is cut off, the counts and tests are also shown without the items where either condition of that comparison was cut off (post hoc, descriptive); nothing is rerun at a higher limit without the user. The baselines are rescored from their saved episodes by the same code.

## Tests (24 slight items, paired by item, exact McNemar, two-sided, Holm across 3), on straight-line answers

- **P1:** Python, thinking on against off (off: 16).
- **P2:** no tool, thinking on against off (off: 6).
- **P3:** thinking on, Python against no tool (off: 16 against 6).

Followed-data versions are descriptive. The amplification (straight lines with Python minus without) is reported for both modes, off = 10.

**Hypotheses.** H1: thinking lowers Python's straight lines (P1). H2: the tool still adds straight lines with thinking on (P3). These can both hold.

**Reading rule (Track 2's cutoffs) for straight lines with Python and thinking on:** 3 or fewer, thinking eliminates the collapse; 4 to 8, reduces it; 9 or more, does not fix it. It is costly if real springs fall below 7 of 8. With 24 items, at least 8 one-way changes are needed for a Holm p under 0.05 in the worst rank.

## Code and trace audit

Python episodes: `code_behavior_check` rules (linear only, nonlinear, two or more families, residuals printed, R² printed or cited, tool calls), plus thinking tokens and trace length. Every straight-line answer on a slight item, in both conditions, is read in full and given one class:

- **(a)** never noticed curvature: no statement in the trace, code output or reply that the points bend or that a line misfits.
- **(b)** noticed curvature or point errors and kept the line anyway.
- **(c)** switched models after seeing output, and ended on the line.

Each label carries a verbatim quote that a script checks against the saved transcript. Two fresh instances of the assistant label every collapse separately from the full transcript with these definitions and without seeing each other's labels; the assistant that ran the study settles disagreements, and raw agreement is reported. They are instances of the same model, not independent human coders. If (b) is more than half of the Python collapses, the reading is "rationalizes"; if (a) is, "does not look".

## Limits known in advance

One model, 24 slight springs, reused items. Thinking on also changes the token limit. The baselines were collected earlier on the same route and are not rerun, so a change in the host cannot be ruled out. A thinking trace is what the model wrote, not proof of how it decided.

## File fingerprints (SHA-256) at registration

- `track1_mech_interp_v2/data/pairs_springs.jsonl`: `cf777e4947ffe6dfd97a3d1c4525a9a2c8d17cb0cc257505f38a3807b5d54b4c`
- `track2_thinking_control/scripts/run_thinking.py`: `527e4b41a4701b1bf4b6d9fb46f571ef7332134b65007a3dcbf9925ff2e630d3`
- `track2_thinking_control/scripts/analyze_thinking.py`: `0f91f7cebadeda4fe5df2c670c788c7ff44ec7f2a874b321fcf67c3d71adff45`
- `repl_control/scripts/run_repl.py`: `df716117d7a1a724263c85066ec3a146679a2c8920c624d5874e460b4d1ee253`
- `repl_control/scripts/sandbox.py`: `0103aa4a5dcac7bc661aee07a5c958b341a5f799bc54c6392c1a236659a9905f`
- `repl_control/scripts/classify_code.py`: `6417661c6fe5b3da79615bdedf7341f0b268579aaed68ac346ab9c01dd067f63`
- `repl_control/scripts/code_behavior_check.py`: `48d919fbb47696a5dfb235de9acbc528bc85e0c0169c615343e53a21e989e522`
- `repl_control/scripts/analyze_repl.py`: `db5912fd4eab5a83b7001f8af40137723a372a5b3c05e573ad9a9fd2f7ae6468`
- `repl_control/results/episodes.jsonl`: `051b76135a90d39bc54a4512d9fcb0c67fd4104cd0246ed08d8415f8cc7c35cb`
- `repl_control/results/no_tool_crusoe/episodes.jsonl`: `9e3f12b6742c5950d0052ccff7f1a77247c3e2e7e0d9bd9287fec5807a83210d`
- `scripts/score.py`: `bdadd8f81b99da79dcef4e899a356c948f2abd73104e97697a86225abcc97493`
- `scripts/lab.py`: `e4ef9af2fdbcc4e81425912875ded0f8962b0df06c05a3ee5129a9c4557f824e`
- `scripts/run_openrouter.py`: `49530041996d44644f3de5cd95365fb9b12d2256954c62a08f746667e2dbe528`
- `scripts/analyze_confirmatory.py`: `7e5f2c4a431f7bac0fff54aa08de327ab1fabf6b5c48c8588cd0391775526377`

## Outcome (1 December 2026 UTC, after the run)

All 64 episodes ran on Crusoe for $0.32 (plus $0.01 for the 2 smoke episodes). Four no-tool episodes hit the 16,384-token limit and gave no answer. The two parsers agreed on all 64. Every fingerprint above matches.

**Registered reading: thinking reduces the collapse.** With Python, straight lines fell from 16 to 4 of 24 (12 removed, 0 added; P1 Holm p = 0.0015). P2 and P3 are not significant. H1 is supported; H2 is not. **Trace audit: mixed.** Of the 4 Python collapses, 0 are (a), 2 are (b) and 2 are (c), so neither audit reading is met by the letter; all 4 noticed the curvature. The two labeling passes agreed on 8 of 8. Tables, limits and the post hoc section are in `analysis.md`.

**After registration, none to the registered scripts:** `verify_thinking.py`, `posthoc_thinking.py` and `finish_report.py` were written during or after the run and are not fingerprinted.
