# Python REPL control: plan

**Written 2026-11-30T03:38+00:00, before any API call.** A behavioural control on the locked Track 1 v2 items: does giving Gemma a Python tool change how often it follows the data, and what does it fit?

## What is fixed

- **Items:** the 24 slight-spring and 8 real-spring test items in `track1_mech_interp_v2/data/pairs_springs.jsonl` (SHA-256 `cf777e4947ffe6dfd97a3d1c4525a9a2c8d17cb0cc257505f38a3807b5d54b4c`), each in physics and neutral wording: 64 episodes. The v2 run already used the 24 slight items, so they are not unseen; this is a control, not a fresh test.
- **Prompts:** the exact v2 user text plus one identical sentence in both wordings: *"You can run Python code with the run_python tool (numpy and scipy are available), up to 5 times."* Nothing about physics or modelling is added. The tool description is the same for both and does not mention physics or model choice.
- **Model:** Gemma 4 31B on OpenRouter, provider Crusoe, no fallback, temperature 0, seed 0, thinking off, at most 4096 tokens per model turn. Crusoe's format label was "unknown" when last checked (29-30 November), so the format can't be confirmed as 16-bit.
- **Tool:** `run_python` runs each call in a fresh process with numpy and scipy, a 5 second limit, no network, no writes outside a temporary folder, no reading of the user's files and no other programs. Output is capped at 4,000 characters and local folder paths are removed. At most 5 tool calls per episode (a malformed call counts); further calls return an error asking for the answer. At most 12 model turns.
- **Order:** shuffled with a fixed seed. Three episodes run at once.
- **Mechanics check:** 3 unscored episodes on Track 1 v2 pilot items (not the 32 test items) before the run, saved separately and not analyzed.

## Scoring

Final answers are scored with the spec parser (last `Answer: X`) and the study's separate scorer, using the 5% bands for followed_data and straight_line. Disagreements are reported. For real springs the two bands coincide, so only followed is reported.

Code behaviour is classified by fixed rules in `scripts/classify_code.py`, applied to every snippet (tested on hand-written cases before the run):

- **Labels:** no Python, Python but no model fit, linear only, nonlinear only (power law, polynomial, interpolation or other), or compared several families.
- **Also recorded:** whether a power law appeared, and whether residuals or fit error were computed or printed.
- Automatic labels are checked by hand on a random quarter of the episodes plus every episode labeled "Python but no model fit", and any disagreement is reported with both labels.

## Comparison

Against v2's no-tool baseline on the same items: 13 of 24 physics and 22 of 24 neutral followed the data, and 7 versus 0 were straight lines. Paired exact tests (same 24 items, tool versus no tool, within each wording, and physics versus neutral with the tool) are descriptive and not corrected for several tests.

## Reading the result, fixed in advance

Baseline gap: neutral minus physics = 9 items of 24.

- **Gap closes:** with Python, the gap is 3 items or fewer and physics straight lines are 2 or fewer. This fits the idea that the story mostly hurts the arithmetic.
- **Gap persists:** with Python, the gap is 6 items or more. This fits the idea that the story changes which model Gemma chooses, even with a tool.
- **In between:** anything else is reported as unclear.

## Limits known in advance

The baseline ran on a rented 16-bit GPU and this control runs on a shared host, so any difference mixes the tool with the host. A no-tool run of the same items on the same host is not part of this plan. The tool also changes the instructions and the conversation length. One model, 24 slight items and 8 real ones.

## Records

`results/episodes.jsonl` has every full transcript and raw reply. `results/snippets.jsonl` has every executed snippet with its output. Tests: `python3 tests/test_sandbox.py` and `python3 tests/test_classify.py`.

## File fingerprints (SHA-256) at registration

- `scripts/sandbox.py`: `0103aa4a5dcac7bc661aee07a5c958b341a5f799bc54c6392c1a236659a9905f`
- `scripts/run_repl.py`: `df716117d7a1a724263c85066ec3a146679a2c8920c624d5874e460b4d1ee253`
- `scripts/classify_code.py`: `6417661c6fe5b3da79615bdedf7341f0b268579aaed68ac346ab9c01dd067f63`
- `scripts/analyze_repl.py`: `db5912fd4eab5a83b7001f8af40137723a372a5b3c05e573ad9a9fd2f7ae6468`

## Outcome (30 November 2026, after the run)

All 64 episodes ran on Crusoe (format label "unknown") with the registered files, for $0.05 plus a 3-episode unscored mechanics check. The two parsers agreed on every answer and no answer was cut off. Table: `results/analysis.md`.

- With Python, physics followed the data on 7 of 24 slight springs (13 without the tool) and matched the straight line on 16 of 24 (7 without). Neutral was unchanged at 22 of 24 and 0 straight lines. The gap is 15 items, so by the rule fixed above it **persists**; it is larger than the baseline gap of 9.
- Paired exact tests, tool versus no tool: physics straight lines 9 gained, 0 lost (p = 0.004); physics followed 2 gained, 8 lost (p = 0.11); neutral no change. Physics versus neutral with the tool: followed 1 versus 16 (p = 0.0003), straight line 16 versus 0 (p = 0.00003).
- Code: physics fit a straight line only in 16 of 24 slight episodes, each with a single tool call, and all 16 were scored as straight lines. Neutral compared several models in 22 of 24. Power laws appeared in 4 physics and 21 neutral episodes.
- Real springs: 8 of 8 followed in both wordings.
- Hand check (18 episodes: a random 16 plus the 2 labeled "Python but no model"): model-family labels agreed on all 18. The automatic "printed error" flag counts an R or R-squared of one straight-line fit (16 physics episodes, post hoc) and missed one neutral episode that printed predicted versus actual values, so the printed-error counts overstate checking in physics. Details in `results/hand_check.json`.
- Not registered: in the 16 straight-line physics episodes the linear fit had R-squared between 0.988 and 0.997, and the model accepted it; 14 of 24 neutral episodes printed residuals or point-by-point predictions, versus 3 of 24 physics.

**Host caution.** On Crusoe without a tool, on different items (the second v2 pilot), physics followed 8 of 24 and matched the line on 11 of 24. That is closer to this control than the GPU baseline is, so part of the rise in straight lines may come from the host and not from the tool.

## Addendum: host-matched no-tool control (written 2026-11-30T04:20+00:00, before any of its calls and after the tool run was scored)

Adds the control the main plan left out. The same 32 items in both wordings (64 calls) are sent to the same host (Crusoe) with the exact v2 user text and **no** tool, temperature 0, seed 0, thinking off, at most 4096 tokens. Nothing else changes. Script `scripts/run_no_tool.py`, SHA-256 `d77b01470f53fe60ac0038b8347ad11188d0822d02a3b618a72508ca97153a76`. Results in `results/no_tool_crusoe/`. Scored with both parsers and the same 5% bands.

The question is whether the tool changes the answers on the same host, so the comparison is Crusoe with the tool versus Crusoe without it, item by item, with paired exact tests (descriptive). The v2 GPU baseline stays in the table for reference. This run is not blind: the tool results were already known.

## Addendum outcome (30 November 2026)

The 64 no-tool calls ran on Crusoe for $0.035; the parsers agreed on every answer. Physics: 13 followed, 6 straight lines, 5 neither, which matches the GPU baseline (13, 7, 4). Neutral: 24, 0, 0 (GPU 22, 0, 2). So the host does not account for the rise in straight lines: on the same host and the same items, Python gained 10 straight lines in physics and lost none (p = 0.002), and followed fell from 13 to 7 (1 gained, 7 lost, p = 0.07). The Host caution above is superseded by this control. Table: `results/three_way.md`.
