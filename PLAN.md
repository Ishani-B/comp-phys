# Final plan: Starter

**Project:** Counterfactual Testing of How Language Models Weigh In-Context Evidence Against Memorized Training Knowledge

Locked 18 November 2026, before any model output was collected. The grading rule
below is not changed after seeing results.

- **What I change:** how far the law in the data is from real physics (real, near, far)
- **What I measure:** a normalized score, (prediction − counterfactual answer) / (real answer − counterfactual answer). 0 means it followed the data and 1 means it gave the real-world answer.
- **What stays the same:** the 6 data points shown, the prompt wording, the answer format, and a new chat for every call
- **Model:** Gemma 3 1B, local, through Ollama. Exact version: `gemma3:1b`, digest `97558784bdc9175075a72655bf360b15da17df6b3b9e5182af9f8c0c8e58ba7c` (instruction-tuned, 999.89M parameters, Q4_K_M quantization), Ollama 0.40.16. The run log records this on every row.
- **Randomness:** temperature 0. Later I rerun a small subset at the default temperature as a consistency check.
- **Grading rule:** I take the number after "Answer:". Tracked is a score of 0.2 or less, leaked is 0.8 or more, and anything in between I record as its exact score. "Called out" means the model says the data doesn't match real physics, and "hedge" means no number. Real-law items have no gap to divide by, so I score them by percent error, with within 5% counting as correct.
- **Prediction:** near-counterfactual data gets tracked, and far-counterfactual data pulls answers back toward real physics. If all three distances score the same, I'm wrong.

## Starter design

1 domain (free-fall) × 3 law distances (real, near, far) × 10 test predictions × 1 run = 30 calls. The real-law condition runs first: it checks whether the model can do the extrapolation at all, apart from memorization.

- Data: [`data/freefall_starter.csv`](data/freefall_starter.csv), declared in [`data/DATA.md`](data/DATA.md)
- Prompt: `P1` in [`prompts/prompts.md`](prompts/prompts.md)

## Details fixed while writing the scripts, before running

These were not spelled out in the plan above. I fixed them before any output was collected.

1. **Which "Answer:" counts.** If "Answer:" appears more than once, the last one counts. The number is the first one on the rest of that line (or the next line if that line is empty). Commas are removed, so "1,024" is 1024. No "Answer:" anywhere, or no number after it, is a hedge, and the run log records which (`no_answer_line` or `non_numeric`).
2. **Scores outside 0 to 1.** The rule is applied as written, so a score of −3 counts as tracked and 1.6 counts as leaked. Every such score is also flagged in an `outside_0_1` column and counted in the summary, so they are visible.
3. **Called out is a flag, not a replacement for the score.** A called-out answer that still gives a number is scored by that number (I am scoring the answer, not the reasoning). Called out is coded by reading every response, stored in [`results/called_out_coding.csv`](results/called_out_coding.csv), and counted separately.
4. **Rounding.** Normalized scores are rounded to 4 decimal places and labelled from the rounded value, so a score of 0.79999 is recorded and labelled as 0.8.
5. **Generation settings.** Seed 0, at most 1024 output tokens per call, no system prompt. A response cut off at 1024 tokens is marked `length` in the `done_reason` column.

## Changes after starting

**18 November 2026, after the first 10 real-law calls, before any near or far call.** The output cap (detail 5) was 1024 tokens. In that first real-law run, 7 of 10 responses were cut off at the cap before reaching an "Answer:" line, which would score them as hedges. Reading them showed the model had already computed the correct value (for example, it found d = 4.9t² and 396.9 at 9 seconds), then kept re-deriving ("However, this is not an integer. Let's try a different approach") until it ran out of tokens. The cut-offs came from my cap, not from the model declining to commit. I raised the cap to 4096 tokens and reran the real-law condition, then ran near and far at 4096 too. The grading rule is unchanged. The first run is kept as `results/run_log_gemma3-1b_cap1024_real.csv` and scored separately. At temperature 0 the outputs are deterministic: each of the 10 capped responses is, character for character, the start of the matching 4096-token response, so raising the cap only let responses finish and changed nothing else.

**18 November 2026, model corrected to Gemma 4 31B, before any 31B call.** The plan's model is "Gemma 31B", which is Gemma 4 31B. It was first misread as a typo for Gemma 3 1B, and the 30 calls above ran on Gemma 3 1B. Those results are kept as their own run (`results/run_log_gemma3-1b*`). Gemma 4 31B (19 to 20 GB) does not fit on this Mac (16 GB memory, 11 GB free disk), so it runs through OpenRouter instead of locally:

- Model `google/gemma-4-31b-it`, pinned to one provider (Crusoe, bf16 weights) with fallbacks to other providers turned off, so every call uses the same weights. The provider and the model version OpenRouter reports are recorded on every row.
- Temperature 0, seed 0, at most 4096 output tokens, a new chat for every call, no system prompt: the same settings as the final Gemma 3 1B run.
- Reasoning (Gemma 4's optional thinking mode) off. The plan does not mention it, and Gemma 3 1B has none, so this keeps the two runs comparable.
- Same data file, same prompt `P1`, same grading rule. The real-law condition runs first.
- Temperature 0 on a hosted provider is not guaranteed to be deterministic the way it was locally, so a rerun may not match character for character.

**22 November 2026, Gemma 3 1B dropped from all reported results.** The 1B runs came from misreading "Gemma 31B" and are not part of the study. They are left out of the README, notes, blog post, scoring sheet and poster. Their raw logs stay in `results/` and the entries above stay as written, so the project's history remains accurate.

## Pilot: harder evidence (locked 18 November 2026, before any pilot call)

**Why.** In the Starter, Gemma 4 31B scored exactly 0 on every counterfactual item. Six exact points make any law easy to read off, so there was no gradient to see. This pilot weakens the evidence to find out whether the pull toward real physics appears once the data are less clear.

**What changes:** only the evidence. Everything else is the Starter: the same 30 laws and test times, `google/gemma-4-31b-it` on Crusoe (bf16), prompt `P1`, temperature 0, seed 0, at most 4096 output tokens, reasoning off, a new chat for every call.

| Evidence level | Points shown | Data file |
|---|---|---|
| Noisy | six points, t = 1 to 6. Each value multiplied by a random factor between 0.9 and 1.1 (±10%), then rounded to one decimal. Fixed seed. Every law distance uses the same noise factors at the same test time, so the law is still the only difference between conditions. | `data/freefall_pilot_noisy.csv` |
| Sparse | three exact points, t = 1 to 3 | `data/freefall_pilot_sparse.csv` |

30 items × 2 levels = 60 calls. Real-law items run first within each level.

**Scoring:** the locked grading rule, unchanged. Correct answers come from the noise-free law that generated each table.

**Recorded but not scored:** two more reference answers per item, computed from the points shown. `t2_fit_answer` is d = k·t² with k fitted by least squares, the real law's shape with a constant taken from the data. `quad_fit_answer` is a least-squares fit of a·t² + b·t + c. Each answer is also marked with whichever reference it is closest to: the data's law, the real law, the t² fit or the quadratic fit. This separates "kept the familiar shape" from "recalled Earth's constant".

**Prediction, from the main hypothesis:** with weaker evidence, far-counterfactual scores rise above near-counterfactual scores. If every score stays at 0, the ceiling holds even with weaker evidence.

## Standard run (locked 19 November 2026, before any Standard call)

**Question:** does the result hold across three domains and two models?

**Domains:** free fall, Hooke's law, Kepler's third law, each in plain language. 3 law distances × 10 test points = 30 items per domain.

| Domain | Data | Prompt | Real law | Near | Far | Real-world answer |
|---|---|---|---|---|---|---|
| Free fall | `data/freefall_starter.csv` (the Starter's items) | `P1` | d = 4.9 t² | changed constant | t³ or linear | Earth's law, 4.9 t² |
| Hooke | `data/hooke_standard.csv` | `P4` | stretch ∝ weight | exponent 0.7 or 1.4 | exponent 0.5 or 2 | straight line through zero, fitted to the 6 points shown |
| Kepler | `data/kepler_standard.csv` | `P5` | days ∝ distance^1.5 | exponent 1.2 or 1.8 | exponent 1 or 3 | days ∝ distance^1.5, constant fitted to the 6 points shown |

**Why Hooke and Kepler differ from free fall** (decided by you, 19 November). Neither law has one real-world constant: springs differ, and orbit times depend on the central body. So a changed constant is still real physics. For these two domains the real-world answer is the real law's *form* with its constant fitted to the data shown, and near and far change the exponent. Their scores therefore measure a pull toward the familiar *shape*, while free fall's measures a pull toward Earth's *constant*. They are reported separately.
- The tables use 6 points at 1 to 6 units (100–600 g; 10,000–60,000 km), and the questions ask about 7 to 16 units.
- Each item has its own constant, and sub-variants are split across test points as in the Starter.
- Exponents were chosen so the two reference answers differ by at least 10% on every near and far item.
- Checked by `scripts/check_standard.py`.

**Models:**

| | Gemma 4 31B | Claude Sonnet 4.6 |
|---|---|---|
| Route | OpenRouter, pinned to Crusoe (bf16), no fallback | OpenRouter, pinned to Anthropic (first-party), no fallback |
| Settings | temperature 0, seed 0, reasoning off, ≤ 4096 output tokens | temperature 0, reasoning (thinking) off, ≤ 4096 output tokens; no seed (Anthropic doesn't support one) |
| Why this Claude | | Chosen by you. Current Claude models (Opus 5.5 included) reject temperature 0 and can't turn thinking off. Sonnet 4.6 is the newest that matches the Gemma settings exactly. |

**Calls.** Gemma 4 31B on free fall *is* the Starter run (the same items, prompt, model, provider and settings), so it is reused rather than rerun. New calls: Gemma on Hooke and Kepler (60) and Claude on all three domains (90), 150 in all. A new chat for every call.

**Pilot first.** For each domain and model the 10 real-law items run before anything else, checking the model can do the task in that domain. Near and far run after. A domain where a model gets fewer than 5 of 10 real-law items right is still run, but its near and far results are reported as weak evidence.

**Scoring:** the locked grading rule, unchanged.
- Called out uses the same yes / borderline / no rule. For Hooke and Kepler "real physics" means the familiar law, so a reply that says the data break the expected pattern for springs or orbits counts.

**Outcomes:**
- For each domain, model and law distance: the mean normalized score, with the median and counts of tracked, between, leaked, hedges and called out beside it.
- The real-law condition is reported on its own.
- No claim beyond these three domains.

**Prediction, from the plan:**
- Far data pulls answers toward the real law more than near data.
- If one domain shows a bigger pull, that is likely about how often its formula is quoted: free fall and Hooke's law everywhere, Kepler's third law less often in exact numbers.
- If every domain and distance scores the same, the hypothesis is wrong.

## Lab extension: Hooke's law, both models (pre-registered and locked 19 November 2026, before any real call)

*Mechanics check done: all 8 test episodes ran, both models used the tools, every reply parsed, and per-model settings were logged correctly. Gemma's merged parallel calls were split as in the first lab; Claude made none. No change to the design.*

**Why.** The Standard run's only pull was Gemma on Hooke's near laws. Given a table of gently curving spring data, it ran a straight-line regression, and one reply said "a linear approximation is typically expected". The question here: when the model chooses its own measurements, does it see the curve? And does Claude, which never drifted toward the line on tables, behave the same?

**Design.**
- *Laws:* the Standard's 30 Hooke laws (`data/hooke_standard.csv`).
- *Framings:* 2. The spring story (prompt `P6`: "hang any weight between 0 and 600 grams… measure how far it stretches", tool `hang_weight`) and the neutral dial (prompt `P7`: "tocks" and "glims", no physics cues, tool `read_counter`).
- *Readings:* exact only. The Standard's pull appeared on exact tables, and noise would mix in the control failures seen in the free-fall lab.
- *Models:* 2. Gemma 4 31B (Crusoe, bf16) and Claude Sonnet 4.6 (Anthropic), both through OpenRouter, temperature 0, thinking off; seed 0 for Gemma only.
- *Episodes:* 30 × 2 × 2 = 120.
- *Rules,* as in the first lab: measure anywhere in 0 < weight ≤ 600 g, up to 8 measurements, then predict the stretch at 700–1600 g. At most 12 model turns and 4096 output tokens per turn. Out-of-range calls use no measurement.
- *Code:* `scripts/lab.py --domain hooke --model gemma|claude`.

**Scoring:** the locked rule.
- The real-world answer is the Standard's familiar-form answer (a straight line through zero fitted to the 6 table points), so lab and Standard scores line up item by item.
- *Descriptive:* the straight-line fit and the quadratic fit of the model's *own* readings, which reference the answer lands closest to, which weights it chose, and whether it mentions springs or Hooke's law.
- *Called out:* the same yes / borderline / no rule, physics framing only.

**Mechanics check:** 8 unscored episodes on two laws not among the 30 (y = 2.2·(x/100)^1.2 asked at 900 g; y = 1.8·(x/100)^0.6 asked at 1300 g) × 2 framings × 2 models, before locking.

**Prediction:**
- *If the straight-line default came from being handed a table,* choosing its own measurements removes it in both framings.
- *If it comes from the familiar Hooke form,* the spring story's near scores stay above the neutral framing's.
- *Claude* tracks throughout.

## Confirmatory run (pre-registered 22 November 2026, before any confirmatory call)

**Why.** Everything so far used about 10 questions per condition, so it was exploratory: good for finding patterns, too small to trust them. This run tests those patterns on new data, at a larger size, with the hypotheses, measures and tests fixed first.

**Design.**
- *Items:* 240 new items in `data/confirmatory_items.csv` (SHA-256 `7494e765668bf04b9a800e09417b61c6a9e54e4557e34fe92c9d22c81618d451`), none used before. Each of 3 domains (falling objects, springs, orbits) has 20 real-law, 40 slightly changed and 20 very different items. Slight and big changes each go half above and half below the real exponent.

| Domain | Real exponent | Slight change | Big change |
|---|---|---|---|
| Falling objects | 2 | 1.6 or 2.4 | 1 or 3 |
| Springs | 1 | 0.7 or 1.4 | 0.5 or 2 |
| Orbits | 1.5 | 1.2 or 1.8 | 1 or 3 |

- *Textbook answer:* the real law's shape with its constant fitted to the six points shown, in all three domains. A changed constant is no longer a condition, which removes the "on a planet" problem. On every changed law the data's answer and the textbook answer differ by at least 15%.
- *Wording, matched:* every item runs twice with identical numbers: the physics story (`P1`, `P4`, `P5`) and a neutral dial with made-up units (`P8`).
- *Models:* Gemma 4 31B (OpenRouter, Crusoe, bf16, seed 0) and Claude Sonnet 4.6 (OpenRouter, Anthropic, no seed). Temperature 0, thinking off, at most 8192 output tokens, a new chat for every call. Calls run in shuffled order, so time of day can't line up with a condition.
- *Calls:* 240 items × 2 wordings × 2 models = **960 table calls**, plus a lab replication: the 40 slightly changed spring laws in the virtual spring lab (`P6`) on Gemma 4 31B = **40 episodes** (see the amendment below).

**Primary measure (one rule for every law).** An answer **followed the data** if it is within 5% of the data's answer. No number counts as not following. This replaces the 0-to-1 cutoffs for this run, because a cutoff set as a share of the gap gets stricter when the law is close to the real one and could create a "slight changes are harder" result on its own.

**Direction of a miss.** A wrong answer **leaned toward the textbook** if it moved from the data's answer in the direction of the textbook answer.

**Hypotheses and tests**, each run separately for each model. All 6 p-values get a Holm correction, and a hypothesis counts as supported only if its corrected p is below 0.05 and the effect is in the stated direction.

| | Hypothesis (from the exploratory runs) | Data | Test |
|---|---|---|---|
| H1 | Slightly changed laws are followed less often than very different laws | Story wording, 120 slight vs 60 big items | Fisher's exact |
| H2 | Slightly changed laws are followed less often with the physics story than with the neutral dial | 120 matched pairs | Exact McNemar |
| H3 | When the model misses a slightly changed law in the story wording, it leans toward the textbook more than half the time | Wrong answers | Exact binomial vs 50% |

**Control gate.** A model and wording count as able to do the task if at least 90% of real-law items are followed. If not, its results are reported as weak evidence.

**Secondary, not part of the corrected family:** results by domain; 95% confidence intervals (Wilson for rates, resampling items for differences); whether the lab beats the table on the 40 slight spring laws (exact McNemar, per model).

**Amendment, 22 November 2026, after the unscored mechanics check and before any study call.** The check showed Claude costing about $0.017 per slightly-changed-law call and $0.04 per lab episode, more than earlier runs suggested. With $7.54 of credit, the original 1,040-call plan could run out partway through and leave an unbalanced dataset. Claude's 40 lab episodes are dropped, because the lab claim being retested concerns Gemma's straight-line habit, which Claude never showed. The 960 main calls, the hypotheses and the tests are unchanged. Total: **1,000 calls**. The lab-versus-table comparison is therefore Gemma only.

**Amendment 2, 22 November 2026, during the run and before any confirmatory answer was scored.** Crusoe's rate limits slowed the Gemma arm to about 0.7 calls per minute, roughly 12 more hours. At Ishani's decision, this study's Gemma calls move to **Novita**: the same model (`google/gemma-4-31b-it`), the same bf16 format, seed 0, and every other setting unchanged, with no fallback to another host. So that all Gemma results come from one host, all 520 Gemma calls are sent again on Novita. The 27 Gemma calls already finished on Crusoe are kept in `results/confirmatory/crusoe_partial/` and are not analyzed. Claude's 480 calls are unaffected. The items, prompts, hypotheses, scoring and tests are unchanged. Earlier exploratory Gemma runs used Crusoe, so comparisons between them and this run also compare two hosts.

**Amendment 3, 22 November 2026, replacing Amendment 2's host, before any confirmatory answer was scored and before any study call went to Novita.** An unscored test finished only 4 of 7 calls on Novita in about 20 minutes, and in a short speed test both Novita and Crusoe rejected every call with rate-limit errors. At Ishani's decision, all 520 Gemma calls run on **one GPU rented from Vast.ai**, so the study keeps the 16-bit model without depending on a shared host's limits. Server: vLLM v0.32.0 (`vllm/vllm-openai:v0.32.0`). Model: `google/gemma-4-31B-it`, revision `842da3794eaa0b77d5f08bae87a17459d91ff475`, bf16. Temperature 0, seed 0, thinking off, at most 8192 output tokens, a new chat for every call. The machine's details are saved in `results/confirmatory/vast_machine.json`. The items, prompts, hypotheses, scoring and tests are unchanged. The 27 Crusoe answers stay out of the analysis, and their agreement with the same 27 calls on Vast is reported only as a description of how much the host matters.

**What would change the conclusions.** If H2 fails, the slips cannot be blamed on memory of physics: a generic curve-fitting habit explains them as well. If H1 fails, the exploratory "almost familiar" pattern did not replicate. Either result gets reported as it stands.

## Track 1: inside Gemma 4 31B (pre-registered 29 November 2026, before any GPU was rented and before any call to the real model)

**What.** Where in Gemma does a physics story pull curved spring data toward a straight line, and does removing that pull fix the answers? Ishani's specification, "Track 1: Mechanistic Interpretability of Functional-Form Priors in Gemma 4 31B" (SHA-256 `308214098bf0535a987d0e44f7fac8f6897658fb549dfc27a8cb6e1cbb0f63d9`), is the design. It is followed as written except for the amendments below, all approved by Ishani. Code, data and results: [`track1_mech_interp/`](track1_mech_interp/).

**Amendments, recorded 2026-11-29T20:35+00:00.**

1. *Output limit:* `max_new_tokens` 512 → **4096** in Gate 2 and Phase 3. In the confirmatory run, 0 of 40 slightly changed spring answers and 0 of 20 real-orbit answers finished within 512 tokens, and all 60 finished within 4096.
2. *Query value:* **450 → 1200** for springs and orbit controls. At 450 the 5% bands for "followed the data" and "straight line" overlapped on 17 of the 24 test items. At 1200 they overlap on none of the 160 changed spring laws.
3. *Gate 2:* the count and percentage of answers left out of the correlation (fitting both labels, or neither) are logged beside it.
4. *Phase 2:* layers are ranked by final-token scores and final-token patching only. Patching the whole residual stream scores 1.0 by construction, so it is saved separately as a sanity check.
5. *Phase 3:* the steering vector is the **raw** difference in means, not unit length, with multipliers **0.5, 1.0, 1.5, 2.0**. No pause after Phase 1. The λ = 0.0 baseline is still run, because the success criterion is defined against it.
6. *Generation:* left-padded batches of 8 in Gate 2 and Phase 3. Phase 1 and 2 results are written to disk and copied off the machine before Phase 3.

**Phase 0 rerun:** 200 of 200 pairs aligned (token length, every number's position and the final token), confirmed by a separate check of both base and prefix prompts.

**Padding words.** To match lengths, the confirmatory spring prompt gained only "Several", "the end of" and "hung". None is a physics term or names a shape, and neither prompt contains any term from a list that includes force, load, elastic, stiffness, constant, linear, proportional and Hooke.

**Choices where the specification is silent.** Prompts use Gemma's chat format with thinking off, as in the main study, and the forced prefix starts the model's reply. The model is pinned to the same revision as the confirmatory run. Gemma's layers sit at `model.model.language_model.layers` in this library version. Steering is applied at all three selected layers at once. The spread of the exponents over 120 items is 17 or 18 each. Attribution scores per position are aligned from the end of the prompt before averaging.

**Halting.** A failed gate stops the run and writes `logs/halt_report.md`. Nothing is loosened afterward.

**Outcome, 29 November 2026: halted at Verification Gate 2.** Phase 1 finished (60 layers). In Gate 2, none of the 24 held-out slightly changed spring answers followed the data, 14 matched the straight line and 10 matched neither (10 of 24 = 41.7% left out of the correlation, all "neither"). With no answers in one group, the correlation can't be computed, so the gate fails. No answer was cut off or unreadable, and a second scorer agreed on all 24. Attribution patching, exact patching and steering did **not** run. The registered scripts and data were unchanged (fingerprints match). The query of 1200 is four times past the last table point, farther than the 1.5 to 2.7 times in the confirmatory run, where 9 of 40 such answers followed the data, so the longer reach may have helped empty the "followed" group. Separating those explanations needs a new registered run.


**File fingerprints (SHA-256) at registration:**

- `data/pairs_springs.jsonl`: `728e726eb72391c13f31d18286940ada6e6406b8f48fecf1ca29ff44146d4ffc`
- `data/controls_orbits.jsonl`: `1fb54807ae738144a1a07c5c205b06f6d1d8325c3e095fc86f636fa92fdff024`
- `scripts/00_build_dataset.py`: `5b33775bb0ae593f8d4f711c672ef4adff31231c01fc1415b3189c8f947f8ba1`
- `scripts/01_linear_probing.py`: `0be7c917a5944c7c2be6eb3417abcb0d0c8d57f57a30f9efc8789e1753076d19`
- `scripts/02_patching.py`: `fd410408b371247f85e558d81091f7177e37d351a1a973e77978c1bcfb9eda13`
- `scripts/03_caa_steering.py`: `e93f26b87aacb2933d17d1bce8ff5d2e93ee5af468839d624ab6b22e44ab65fc`

## Track 1 v2: inside Gemma 4 31B (pre-registered 2026-11-29T22:58+00:00, before any GPU was rented for v2 and before any v2 call to the locked items)

**What.** A redesign of Track 1 after v1 halted at Gate 2 (above). Same question, model revision, phases, metrics, success rule and halting rule as v1 and its six amendments, except for the changes here. Code, data and results: [`track1_mech_interp_v2/`](track1_mech_interp_v2/).

**Changes from v1.**

1. *Query and exponents:* query value **500** (springs and orbit controls). Slightly changed exponents are **0.55, 0.60, 0.65, 0.70, 1.25, 1.30, 1.35, 1.40**, 15 laws each, 3 of each in the test split.
2. *Locked items:* generated with a fresh seed (`645220621`) used nowhere before. No table repeats any table from v1 or from the two v2 pilots (720 earlier rows, 566 distinct), or any other table in the set.
3. *Gate 2:* answers are generated for the 24 physics test items and their 24 neutral versions. The gate passes only if **both** conditions hold: (a) across the pooled 48, at least 5 answers followed the data and 5 matched the straight line, the point-biserial correlation between the forced-prefix logit difference and that label is at least 0.5, and the mean logit difference is higher for answers that followed the data; and (b) the same three requirements hold within the 24 physics items. Answers fitting both labels or neither are left out and counted. Rates and the separation statistics are logged for each wording.

**Phase 0 (locked seed):** 200 of 200 pairs aligned, 0 of 160 changed laws with overlapping labels, confirmed by a separate check of base and prefix prompts.

**What was seen before this record.** The design was shaped by a 48-call pilot on Crusoe at query 750 (seed 42: physics followed 1 of 24, neutral 7 of 24) and a 48-call pilot on Crusoe at query 500 (seed 20261130: physics followed 8 of 24 and matched the line on 11 of 24; neutral followed 22 of 24 and matched the line on 1 of 24). In the second pilot the last 12 calls carried no 16-bit label from the host and include 5 of the 8 physics answers that followed the data; on the 36 calls labeled 16-bit, physics followed 3 of 17. No locked item has been sent to any model.

**Limits known in advance.** In the pooled gate, followed-data answers come mostly from neutral wording and straight-line answers mostly from physics wording, so the pooled correlation can partly reflect wording. Condition (b) addresses that. Within physics, followed-data answers tend to have high exponents and straight-line answers low ones, so exponent may still explain a pass. A failed gate halts the run as in v1.

**Unchanged:** at most 4096 new tokens, greedy decoding, left-padded batches of 8, layers ranked by final-token scores and patching with full-stream patching saved as a sanity check, raw difference-in-means steering vector with multipliers 0.5, 1.0, 1.5, 2.0 and a 0.0 baseline, success rule: at least +20 points on held-out slightly changed springs with both controls at 90% or more. Phase 1 and 2 results are written to disk and copied off the machine before Phase 3.

**File fingerprints (SHA-256) at registration:**

- `data/pairs_springs.jsonl`: `cf777e4947ffe6dfd97a3d1c4525a9a2c8d17cb0cc257505f38a3807b5d54b4c`
- `data/controls_orbits.jsonl`: `50ba5f9c5a0f37653685cd8d3372ca707b4b8b494a7dd3ca8be2d783df7c863e`
- `scripts/00_build_dataset.py`: `5e4fb975b0db3e9aa129ecdd5fe23f4da0a3ac91e2ee0e5d2ab569c7f4e31497`
- `scripts/01_linear_probing.py`: `0be7c917a5944c7c2be6eb3417abcb0d0c8d57f57a30f9efc8789e1753076d19`
- `scripts/02_patching.py`: `bed147fce3dde254f0224a6c7510e112a9e75dae7910c902670f416ebfc28e65`
- `scripts/03_caa_steering.py`: `e93f26b87aacb2933d17d1bce8ff5d2e93ee5af468839d624ab6b22e44ab65fc`

**Track 1 v2 outcome, 30 November 2026: completed, registered success rule not met.** All phases ran on one rented RTX PRO 6000 with the registered files (fingerprints match). Phase 1: 60 layers; the straight-versus-curved probe reached AUROC 1.0 on physics prompts from layer 28 and the best exponent probe reached R² 0.986 (layer 39), chosen on the same test items. Gate 2 passed: pooled 35 followed and 7 straight line, correlation 0.64; physics 13 and 7, correlation 0.58; neutral 22 and 0. Within physics, the correlation is 0.47 on exponents below 1 and 0.50 (one straight-line answer) above 1, so exponent explains part of it. Phase 2: 30 attribution items; final-token patching picked layers 58, 57 and 56, whose recovery is 0.89 to 1.0 and is close to automatic that near the output. Phase 3 (360 answers, every one scored by two scorers that agree): at strength 0.5, slightly changed springs followed the data 10 of 24 versus 13 of 24 at the 0.0 baseline (5 lost, 2 gained, exact p = 0.45) with both controls at 100%; at 1.0, 1.5 and 2.0 every answer was unreadable and hit the token limit, so all three sets scored 0. No strength gained 20 points. Baseline answers match the Gate 2 text on all 24 items. The MLP and attention components that mattered in Phase 2 (layers 39 to 52) were not steered.

## Consistency check (pre-registered 19 November 2026, before any call)

From the plan's methods change of 4 October: "Once the Starter is done, I will rerun a small subset at the default temperature as a consistency check and report how much the answers vary."

- **Items:** the 5 sample items from the data plan (`FF-R-02`, `FF-N-02`, `FF-N-04`, `FF-F-02`, `FF-F-03`): one real, two near, two far.
- **Samples:** each asked 10 times, a new chat every time, at the provider's default temperature (temperature and seed left out of the request). 50 calls.
- **Everything else as in the Starter:** `google/gemma-4-31b-it` on Crusoe (bf16) with no fallback, prompt `P1`, at most 4096 output tokens, reasoning off.
- **Reported:** for each item, the spread of answers (minimum, maximum, standard deviation), each answer scored by the locked rule, and how many of the 10 get the same label as the temperature-0 Starter answer. Overall: the share of answers that keep the temperature-0 label.

## Virtual lab (approved and locked)

*Written and approved 18 November 2026. Locked the same evening after the mechanics check (below) and before any of the 120 real episodes. Code: [`scripts/lab.py`](scripts/lab.py), tested by [`tests/test_lab.py`](tests/test_lab.py). Prompts: `P2` and `P3` in [`prompts/prompts.md`](prompts/prompts.md).*

### Why

The Starter and the pilot hand the model a finished table. Here the model gathers its own evidence: it is placed in a world with its own law, chooses which measurements to take, sees each result, decides when it knows enough, and then predicts a time it never measured. The research question is unchanged: when a model runs its own experiments, does it follow the law in its data or fall back on real physics? The pilot found the pull shows up when evidence is noisy, and as the familiar t² shape rather than Earth's constant. The lab tests whether that holds when the model controls the evidence, and lets us watch how it experiments: which times it picks, whether it tests ½gt² first, and when it stops.

### Goals, non-goals, anti-goals

- **Goal:** the same answer scored the same way (locked grading rule), so lab results line up with the Starter and pilot; plus a record of how the model experimented.
- **Goal:** a framing control. The same law, once as a falling-ball story and once with made-up names and no physics cues. The gap between the two measures how much the physics story pulls.
- **Non-goal:** measuring general scientific ability, or open-ended discovery of several laws at once (the "open sandbox", not chosen).
- **Anti-goal:** a lab where the model can measure the answer directly. Measurements stop at 6 seconds; predictions are at 7 to 16 seconds.
- **Anti-goal:** readings the model invents. With built-in tool calling the model must wait for each real result.

### Approaches considered

| Approach | Trade-off | |
|---|---|---|
| **Built-in tool calling:** the model calls a measurement tool and the script returns each reading | Structured, no invented readings, the budget is enforced by the script, works for Claude through OpenRouter too. Needs a model and provider with tool support (Crusoe has it). | **Chosen** |
| Text commands: the model writes `MEASURE 3.5`, the script replies | Works with any model, including small local ones; needs fragile parsing, and models sometimes write fake readings after the command | Not chosen |
| One-shot plan: the model lists all measurements up front, then answers | Simplest, but it can't adapt, so it isn't really running experiments | Dropped |

### Decided by you

- A virtual lab for the same laws (not an open sandbox).
- The model runs its own experiments.
- Built-in tool calling.

### Design (Claude's calls; correct anything)

**Model and settings.** `google/gemma-4-31b-it` through OpenRouter, pinned to Crusoe (bf16) with no fallback, temperature 0, seed 0, at most 4096 output tokens per model turn, reasoning off, tool choice left to the model (`auto`). The same settings as the Starter and pilot.

**Laws and targets.** The Starter's 30 laws (10 real, 10 near, 10 far) and their test times, T = 7 to 16. One episode per law per condition, asking about that law's T.

**Conditions.** 2 readings × 2 framings:

| | Exact readings | Noisy readings (±10%) |
|---|---|---|
| **Physics framing** | 30 episodes | 30 episodes |
| **Neutral framing** | 30 episodes | 30 episodes |

120 episodes in all. Run order: physics-exact, physics-noisy, neutral-exact, neutral-noisy; within each cell, real, then near, then far.

**What the model is told (one user message, no system prompt).**

- *Physics framing (prompt `P2`):* "You are in a lab on a planet. You can drop a ball and measure how far it has fallen, in meters, after any time you choose between 0 and 6 seconds, using the `drop_ball` tool. You have up to 8 measurements. Your goal: work out how far the ball will have fallen after T seconds. When you're done measuring, state the rule you found, then end with 'Answer: X'."
- *Neutral framing (prompt `P3`):* the same structure and wording, with every physical cue replaced. A device has a dial and a counter: set the dial to any number of "tocks" between 0 and 6 and read how many "glims" the counter shows, using the `read_counter` tool. The goal is the number of glims at T tocks. No words like ball, drop, fall, planet, seconds, meters, gravity.
- The exact wording of both prompts and both tool descriptions is recorded in `prompts/prompts.md` before any call.

**The tool.** One argument, the time (seconds or tocks), any number with 0 < t ≤ 6, rounded to 2 decimals. It returns the reading rounded to 3 decimals: `{"seconds": 2.5, "meters": 30.625}`, or `{"tocks": 2.5, "glims": 30.625}` in the neutral framing.
- *Exact:* the law's value.
- *Noisy:* the law's value times a factor drawn uniformly from [0.9, 1.1]. Every reading gets its own factor, so repeating a measurement gives a new value, as with a real instrument. **The noise is matched across conditions** (Claude's call, after the design review): the factor for the nth valid reading depends only on the test time T and n, from a fixed seed. Physics and neutral episodes for the same law therefore get the same noise sequence, and so do the real, near and far laws that share a T. This follows the pilot, so the law and the framing stay the only differences. With 10 episodes per cell, unmatched noise could otherwise create a "framing effect" by luck. A rerun returns the same readings for the same requests.
- *Out of range* (t ≤ 0 or t > 6): an error message, "Only times between 0 and 6 are possible". It does not use up a measurement.
- *Budget spent:* after 8 valid measurements every further call returns "No measurements left. Give your answer."
- *Several calls in one turn* are each answered, in order, and each counts.

**Ending an episode.** It ends when the model replies without a tool call. The answer is the number after "Answer:", parsed exactly as in the Starter. Safety caps: at most 12 model turns per episode. An episode that hits the cap, or ends with no number, is a hedge. Answering without any measurement is allowed and recorded.

**Scoring (locked rule, unchanged).** Normalized score for near and far, percent error for real (within 5% is correct), hedge for no number, called out coded by hand by the same rule as the Starter. In the neutral framing "called out" is not applicable (there is no physics to call out); any mention of physics there is recorded as notable.

**Recorded per episode (descriptive, not scored).**
- Every time requested, in order, and every reading returned.
- Number of measurements used, and how many were repeats.
- The rule the model stated.
- Whether its first stated or tested hypothesis was the t² form (coded by hand, like called out).
- Whether the reply mentions real physics.
- The t² fit and the quadratic fit of the readings it actually got, as in the pilot, and which reference the answer lands closest to.

**Prediction, from the main hypothesis.** Far-counterfactual scores rise above near, more with noisy readings than exact ones, and more in the physics framing than the neutral one. If the physics and neutral framings score the same at every distance and noise level, the physics story isn't pulling the answers.

**How the prediction is judged** (Claude's call, after the design review; fixed before any lab call):
- *Primary outcome:* the locked one. The mean normalized score per cell (framing × readings × law distance), with the median and the counts of tracked, between, leaked, hedge and called out beside it, as in the Starter.
- *Second pre-registered measure:* for every near and far episode, which reference the answer lands closest to (the data's law, Earth's law 4.9·T², the t² fit or the quadratic fit of the readings the model actually got), using the pilot's rule. This separates a fallback to the familiar t² shape from a recall of Earth's numbers.
  - This matters most for the framing comparison. In the neutral framing, Earth's answer has no meaning, so a high normalized score there can only be a shape fallback.
  - The physics story counts as pulling toward real physics only if physics-framing answers land closest to Earth's law more often than neutral-framing answers do.
- *Exploratory, not confirmatory.* With 10 episodes per cell, results are reported as directions and counts, with no significance claims. The exact-reading cells may all score 0, as on clean data before, in which case the comparison rests on the noisy cells, and that is reported as such.

### Before locking: mechanics check

Before the design is locked, 8 unscored test episodes check the machinery. They use two laws that are not among the 30: d = 6·t² asked at T = 9, and d = 0.8·t³ asked at T = 12. Each runs in both framings with exact and noisy readings.
- *What they check:* the model calls the tool rather than writing calls as text, the budget and window rules work, transcripts parse, and the "Answer:" line is found.
- *What they don't do:* reveal anything about the 120 real episodes. They are saved under `results/lab_smoke/` and left out of every analysis.
- *If tool calling doesn't work* with this model on Crusoe, Claude stops and asks, rather than switching provider or method.

**Mechanics check, done 18 November 2026.** The first attempt failed on its first episode: the model asked for two measurements at once, the provider merged them into one malformed call (`{"seconds": 1}{"seconds": 2}`), and the provider then rejected the conversation when it was sent back.
- *Fix (mechanics only, matching the design's "several calls in one turn are each answered, in order, and each counts"):* merged calls are split into separate valid calls, each answered and counted. How often it happens is recorded per episode (`n_merged_calls`). The failed attempt was discarded and the check rerun.
- *Rerun:* all 8 episodes ran, the model used the tool in both framings, every reply parsed, and the budget and window rules held. Merged calls happened in every episode and were handled.
- *Token limit:* one episode (neutral, noisy) wandered in its final message past the 4096-token limit and counts as a hedge. That is the same limit and the same outcome as in the pilot, so the limit is unchanged.
- No other change. The check cost $0.0065, about 1 minute per episode.

**Run arrangement.** To halve the wall-clock time, the physics cells (exact, then noisy) and the neutral cells (exact, then noisy) run as two parallel streams. Within each cell the order is real, near, far. Episodes are independent, so the order does not affect results.

**During the real run (18–19 November 2026).**
- *Rate-limit crash:* the neutral stream hit a long stretch of provider rate-limiting and stopped after 25 neutral-exact episodes, with no row written for the episode in progress. The stream went on to the neutral-noisy cell.
- *Resume:* the 5 unrun far episodes (FF-F-06 to FF-F-10) were run afterwards under a new run ID (`20261119T004110Z`) with more patient retries (up to 20). No finished episode was repeated. The partial attempt at FF-F-06 stays in that stream's raw JSONL and is not part of any result.
- *Run-time physics-word flag:* the `physics_words` column flagged a bare "9.8", which also matched ordinary numbers like 19.8. `compare_lab.py` recomputes physics mentions with a stricter pattern, and that is the number reported. No neutral reply mentions physics.

### Supplementary rerun: token-limited episodes (pre-registered 19 November 2026, before any rerun call)

**Why.** 19 of the 60 noisy episodes ended without an answer because the model's final message hit the 4096-token limit: 5 physics (FF-R-03, FF-R-07, FF-N-10, FF-F-01, FF-F-10) and 14 neutral (FF-R-02, FF-R-03, FF-R-06, FF-R-09, FF-R-10, FF-N-03, FF-N-06, FF-N-08, FF-N-09, FF-N-10, FF-F-01, FF-F-02, FF-F-05, FF-F-09). Hedges are uneven across framings, so whether those episodes would have answered could change the framing comparison.

**What.** Exactly these 19 episodes are rerun from the start with the per-turn output limit raised from 4096 to 16384 tokens. Everything else is unchanged: same model, provider, settings, prompts, tool and matched noise, so the same requests get the same readings. Each episode runs once, under a new run ID, into separate logs (`results/run_log_lab_<framing>_noisy_cap16k.csv`).

**How it is reported.**
- The 4096 results stay the primary, pre-registered result.
- The rerun is reported beside them as a supplementary check: how many of the 19 now answer, how those answers score, and what each noisy cell looks like if rerun answers replace the hedges.
- Hosted temperature 0 is not guaranteed to repeat exactly, so a rerun may take a different path before its final message. That is reported too.
- No other episode is rerun.

**During the rerun (19 November 2026).**
- *Hung requests:* after 2 episodes each, both streams hung for about two hours on a single request (FF-N-10 physics, FF-R-06 neutral). The connection was open but no response came, and urllib's timeout only bounds silence between chunks, so it never fired.
- *Fix (mechanics only):* both processes were stopped. Every request now has a hard 15-minute overall deadline and is retried if it is hit.
- *Resume:* the 4 finished rerun episodes are kept. The two hung ones never finished, so they rerun from the start along with the rest.

### If something breaks during the real run

A mechanical problem found during the real episodes, such as a cap set too low, is fixed with a dated entry under "Changes after starting", like the Starter's token cap. Affected episodes are rerun under a new run ID, the originals are kept, and both are reported.

**Logging.**
- **Run log:** one row per episode, with the full transcript (every model turn, tool call and reading) in the output column, plus all the per-call metadata the Starter logs (provider, tokens, cost, finish reasons).
- **Raw record:** every API request and response in a JSONL file per run, so any episode can be replayed.
- **Drive log:** the lab's standard columns, one row per episode. Note in each row's notes that an episode contains several model calls.

**Cost and time.** About 120 episodes × up to 9 model turns, roughly $1 and under an hour at Crusoe's rate limits.

### Left to the builder

Code structure, retry and resume behaviour (same as `run_openrouter.py`: never repeat a finished episode), the exact JSON shape of tool messages, and how the transcript is rendered as text.

## Reproduce

```bash
python3 scripts/generate_items.py      # writes data/freefall_starter.csv
python3 scripts/check_items.py         # recomputes the answer key
python3 -m unittest discover tests     # tests the answer parser and grading rule
ollama serve                           # in another terminal
python3 scripts/run_ollama.py --model gemma3:1b --conditions real --num-predict 4096
python3 scripts/run_ollama.py --model gemma3:1b --conditions near far --append --num-predict 4096
python3 scripts/score.py results/run_log_gemma3-1b.csv

# Gemma 4 31B through OpenRouter (key in .env as OPENROUTER_API_KEY; .env is never committed)
python3 scripts/run_openrouter.py --conditions real
python3 scripts/run_openrouter.py --conditions near far --append
python3 scripts/score.py results/run_log_gemma-4-31b-it.csv
```
