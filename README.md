# The Almost-Familiar Blind Spot: How LLMs Resolve Conflicts Between Empirical Data and Textbook Physics

Ishani Bakshi, Princeton University. AI Exploration Lab; mentor: Suyog Chandramouli. The working manuscript is [`writeup/manuscript.md`](writeup/manuscript.md), under the title *When the Data Disagree with the Textbook*.

When a language model is shown data that contradict a physical law it learned, does its prediction follow the data or the textbook? Gemma 4 31B and Claude Sonnet 4.6 were given small tables generated from real, slightly changed and very different laws, in a physics story and in a neutral wording with identical numbers, and asked for a value beyond the table. Both models usually followed real and very different laws, but in the physics story they followed the data on only 48/120 (Gemma) and 67/120 (Claude) laws with a slightly changed exponent; the story lowered Gemma's rate relative to neutral wording but not Claude's. Inside Gemma, linear probes decoded the curvature of spring data from its activations, but patching did not localize a mechanism and steering did not fix the answers. With thinking off, a Python tool raised Gemma's straight-line answers on slightly changed springs from 6 to 16 of 24, a pattern consistent with confirmation bias. Requiring the script to print residuals left 10 of 24, and all 10 of those answers printed percent errors without remarking on a pattern. Requiring it to fit and compare two functional forms left 0. Thinking mode left 4, and in all 4 a script had printed the right value before the model chose the line, usually because it judged the line to be standard for such problems. Comparison helps only when the right form is among the candidates: on slightly changed radioactive decay, neither model ever fit a stretched exponential with a free exponent, and scaffolded accuracy stayed at 0/12 (Gemma) and 1/12 (Claude).

## Headline results

"Followed" means within 5% of the data's correct answer. "Slight" laws have a slightly changed exponent. "Straight line" means a match to a line with an intercept fitted to the points shown. Holm correction is within each study's family of tests, not across studies. Full tables are in [`RESULTS_SUMMARY.md`](RESULTS_SUMMARY.md).

| Phase | Model | Pre-registered result | Descriptive or post hoc |
|---|---|---|---|
| Confirmatory: 3 laws, 960 table calls and 40 lab episodes | Both | 4 of 6 tests supported. H1, slight below very different: Gemma Holm p = 4.2 × 10^-12, Claude 8.8 × 10^-6. H2, story below neutral: Gemma 0.008 (supported, but weak evidence because its neutral control was 85.0%, below the 90% gate), Claude 0.54 (no). H3, misses lean to the textbook: Gemma 0.54 (no), Claude 0.038 (yes) | Slight springs followed, story and neutral: Gemma 9/40 and 26/40, Claude 8/40 and 26/40 |
| Extension: decay and inverse-square, no tool | Both | Gemma: H1 (Holm p = 0.049) and H3 (7.3 × 10^-4) supported, H2 not (0.12). Claude: none supported | Slight decay followed in at most 1 of 12 per cell |
| Track 1 v2: probes, patching and steering on springs | Gemma | v1 halted at Gate 2. In v2 Gate 2 passed (correlation 0.64 pooled, 0.58 physics wording). The steering success rule was not met: 13/24 followed at strength 0, 10/24 at 0.5, 0/24 at 1.0 | Straight-versus-curved probe first separated perfectly at layer 28 of 60 (8 straight laws in its test split). Final-token patching ranked layers 56 to 58, too close to the output to locate the mechanism |
| REPL control: 24 slight springs | Gemma | Plan written before the calls; tests are descriptive, on reused items. Physics straight lines 6 without Python, 16 with (10 gained, 0 lost, p = 0.002). Neutral 0 and 0 | All 16 straight-line scripts used `linregress`, fit no other form and printed no residuals |
| Track 2: scaffolds A and B, 24 slight springs | Gemma | Cutoffs fixed before the run; tests are descriptive, on reused items. Straight lines 16 with Python alone, 10 with A (print residuals), 0 with B (fit and compare two forms). Followed: 7, 11, 21 | All 10 straight-line episodes under A printed percent errors and none mentioned a pattern |
| Scaffold B on 4 laws with Python, 48 slight items | Gemma | S1, followed more: 27 to 36, Holm p = 0.008 (yes). S2, textbook answers: 14 to 8, 0.18 (no). Verdict: partial | Decay stayed at 0/12 followed |
| Same 4 laws | Claude | Registered after Gemma's results were known (not blind). S1: 36 to 37, Holm p = 1.00 (no). S2: 9 to 2, 0.031 (yes). Verdict: partial | Textbook answers on decay: 1 of 12 without a tool, 9 with Python, 2 with B. Median error 26%, 23% and 28%. A stretched exponential with a free exponent was fit in 0 of 24 episodes |
| Noisy real laws: 5% and 10% noise | Both | No statistically significant effect of scaffold B: smallest Holm p 0.16 for Gemma (40 of 40 pairs) and 0.53 for Claude (31 of 40). A null this small is not evidence of no effect. Overfit or wrong family with B: Gemma 2/40, Claude 3/31 | Median error at 10% noise, Python and scaffold B: Gemma 4.6% and 8.4%, Claude 7.9% and 11.5% (uncorrected) |
| Thinking mode: 24 slight springs | Gemma | Straight lines with Python 16 to 4 (Holm p = 0.0015): "reduces", not "eliminates" (3 or fewer). Without Python 6 to 4 (1.00). Trace audit of the 8 remaining lines: mixed; all 8 noticed the curvature | The right value was printed and discarded in all 4 Python cases. Over the 8 lines the stated reason was what is standard in 7 and Hooke's law in 1. Thinking's 4 lines against scaffold B's 0: p = 0.12 |

Claude was not run on springs with Python.

## Repository structure

```
.
├── PLAN.md                   Plans and amendments: pilots, confirmatory study, Track 1 v1 and v2
├── RESULTS_SUMMARY.md        Every headline number, generated from the data
├── data/                     Items for the pilots and confirmatory study; DATA.md documents all datasets
├── prompts/                  Prompt templates
├── scripts/, tests/          Generators, runners, scorer, analyses and tests for the pilots and confirmatory study
├── results/                  Pilot logs and NOTES.md; confirmatory/ holds the confirmatory study
├── track1_mech_interp/       Track 1 v1, halted at Gate 2; logs/halt_report.md
├── track1_mech_interp_v2/    Track 1 v2: probing, patching and steering on spring items
├── repl_control/             Python tool control on the Track 1 v2 springs
├── track2_scaffold/          Scaffolds A and B on the same springs
├── multilaw_continuation/    Decay and inverse-square extension; scaffold B on 4 laws; Claude decay audit
├── track2_noisy_controls/    Scaffold B on real laws with 5% and 10% noise
├── track2_thinking_control/  Thinking mode on the same springs, with a trace audit
└── writeup/                  Manuscript, anonymous copy, and the code that fills in and checks its numbers
```

| Experiment | Plan | Analysis |
|---|---|---|
| Confirmatory study | [`PLAN.md`](PLAN.md), "Confirmatory run" | [`results/confirmatory/analysis.md`](results/confirmatory/analysis.md), [`robustness.md`](results/confirmatory/robustness.md) (not pre-registered) |
| Track 1 v1 and v2 | [`PLAN.md`](PLAN.md), "Track 1" and "Track 1 v2" | No `analysis.md`: outcomes in [`PLAN.md`](PLAN.md) and manuscript Section 4; v2 data in [`track1_mech_interp_v2/results/`](track1_mech_interp_v2/results) |
| REPL control | [`repl_control/PLAN.md`](repl_control/PLAN.md) | [`repl_control/results/analysis.md`](repl_control/results/analysis.md), [`code_behavior_check.md`](repl_control/results/code_behavior_check.md) (post hoc) |
| Scaffolds A and B | [`track2_scaffold/PLAN.md`](track2_scaffold/PLAN.md) | [`track2_scaffold/results/analysis.md`](track2_scaffold/results/analysis.md) |
| Multi-law continuation | [`multilaw_continuation/PLAN.md`](multilaw_continuation/PLAN.md) | [`multilaw_continuation/results/analysis.md`](multilaw_continuation/results/analysis.md), [`results/claude_tools/`](multilaw_continuation/results/claude_tools), [`claude_decay_audit.md`](multilaw_continuation/claude_decay_audit.md) (post hoc) |
| Noisy real laws | [`track2_noisy_controls/PLAN.md`](track2_noisy_controls/PLAN.md) | [`track2_noisy_controls/analysis.md`](track2_noisy_controls/analysis.md) |
| Thinking mode | [`track2_thinking_control/PLAN.md`](track2_thinking_control/PLAN.md) | [`track2_thinking_control/analysis.md`](track2_thinking_control/analysis.md) |

Early pilots are described in [`results/NOTES.md`](results/NOTES.md). They are exploratory and not part of the headline results. Runs of Gemma 3 1B come from a misread model name and are excluded (see `PLAN.md`).

## Reproducibility and offline verification

All commands below run locally on the committed items, logs and raw replies. They make no model or API calls, need no key, and cost $0. Run them from the repository root.

Requirements: Python 3.12 with NumPy and SciPy (tested with Python 3.12.4, NumPy 1.26.4, SciPy 1.14.0). The sandboxed-code tests need macOS (`sandbox-exec`) and the python.org build at `/Library/Frameworks/Python.framework/Versions/3.12`, whose path is fixed in `repl_control/scripts/sandbox.py`.

```bash
python3 -m pip install numpy scipy
```

Unit tests (10 files, 97 tests):

```bash
for f in tests/test_*.py */tests/test_*.py; do python3 "$f" || break; done
```

Independent checks of the items and answer keys:

```bash
for f in scripts/check_items.py scripts/check_pilot.py scripts/check_standard.py scripts/check_confirmatory.py multilaw_continuation/scripts/check_multilaw.py track2_noisy_controls/scripts/check_noisy.py; do python3 "$f" || break; done
```

Recounts from the raw replies, without the analysis code, and the check of every manuscript number:

```bash
python3 writeup/paper/recount_raw.py
python3 track2_noisy_controls/scripts/verify_noisy.py
python3 track2_thinking_control/scripts/verify_thinking.py
python3 writeup/paper/verify_manuscript.py
```

Expected: 25 of 25, 66 of 66, 35 of 35 and 302 of 302. The last script rewrites `writeup/paper/VERIFICATION.md`. It reads the git history, so it needs a full clone, not a shallow one or a downloaded zip.

To run all saved model code again in the sandbox (macOS):

```bash
python3 track2_noisy_controls/scripts/verify_noisy.py --rerun
python3 track2_thinking_control/scripts/verify_thinking.py --rerun
```

Collecting new data is separate and is not free: the runners call hosted models through OpenRouter, and Gemma's confirmatory and Track 1 runs used a rented GPU. Track 1 also needs PyTorch, Transformers and scikit-learn. Keys are read from a git-ignored `.env`.

## Pre-registration and limits

Hypotheses, tests and cutoffs are in [`PLAN.md`](PLAN.md) and each experiment's own `PLAN.md`; datasets and checksums are in [`data/DATA.md`](data/DATA.md); results with their cautions are in [`RESULTS_SUMMARY.md`](RESULTS_SUMMARY.md). Manuscript Sections 2.3 and 7 give the status of every result and the full limitations. The main caveats are:

- **Timing is documented, not independently proven.** Plans were committed together with their results and no third-party registry was used, so git does not prove that the plans came first. The plans of every follow-up after the confirmatory study were published only after their runs. Plans were amended before runs or before scoring, and the amendments are listed in them.
- **AI assistance.** The experiments were implemented, run and analyzed with an AI coding assistant (Claude, through Claude Code), and Claude Sonnet 4.6 is one of the models tested. The assistant wrote the tests and cutoffs of the scaffold, extension, noisy-control and thinking-control plans and of Claude's addendum, and the author did not review them before the calls.
- **Hand coding.** The noisy-run form labels have one rater, the assistant, and feed two registered tests. The thinking traces were classed in two passes by instances of the same AI model family, not by independent humans.
- **Incomplete run.** Claude's noisy run stopped at 31 of 40 pairs when its budget ran out.
- **Token limits.** Thinking mode was turned on together with a rise in `max_tokens` from 4096 to 16,384, so the two cannot be separated, and the thinking-off baselines were not rerun. In the extension, 13 of Gemma's 80 no-tool replies were cut off at 4096 and count as not followed.
- **Host precision.** Gemma ran in 16-bit on a rented GPU for the confirmatory study and Track 1. Its precision on Crusoe is unknown for the REPL control, scaffolds, extension, noisy controls and thinking control.
- **Small and reused samples.** The 24 slight springs were used in Track 1 v2, the REPL control, the scaffolds and the thinking control.
- **Post hoc results are leads, not tests.** Results in the right-hand column of the table were not confirmatory tests.

## License

Python code is under the [MIT License](LICENSE). Datasets, prompts, logs, results, plans and the manuscript are under [CC BY 4.0](LICENSE-CC-BY-4.0.md), which also has a note on model outputs.
