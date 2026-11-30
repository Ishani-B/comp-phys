# Verification of writeup/manuscript.md

240 of 240 checks passed. Re-run with `python3 writeup/paper/verify_manuscript.py`.

| # | Check | Result | Detail |
|---|---|---|---|
| 1 | manuscript.md equals the rendered template (no hand edits) | pass |  |
| 2 | no unfilled placeholders remain | pass |  |
| 3 | every value used in the text exists in the registry | pass | 449 values used |
| 4 | every literal digit in the text outside placeholders, links and code is structural or tied to a named check | pass | 190 literal numbers |
| 5 | confirmatory cell gemma story real matches analysis.json | pass | 60/60 |
| 6 | confirmatory cell gemma story slight matches analysis.json | pass | 48/120 |
| 7 | confirmatory cell gemma story big matches analysis.json | pass | 56/60 |
| 8 | confirmatory cell gemma neutral real matches analysis.json | pass | 51/60 |
| 9 | confirmatory cell gemma neutral slight matches analysis.json | pass | 70/120 |
| 10 | confirmatory cell gemma neutral big matches analysis.json | pass | 60/60 |
| 11 | confirmatory cell claude story real matches analysis.json | pass | 60/60 |
| 12 | confirmatory cell claude story slight matches analysis.json | pass | 67/120 |
| 13 | confirmatory cell claude story big matches analysis.json | pass | 54/60 |
| 14 | confirmatory cell claude neutral real matches analysis.json | pass | 54/60 |
| 15 | confirmatory cell claude neutral slight matches analysis.json | pass | 58/120 |
| 16 | confirmatory cell claude neutral big matches analysis.json | pass | 60/60 |
| 17 | confirmatory H1 gemma p and Holm match analysis.json | pass | 6.9 × 10^-13, 4.2 × 10^-12 |
| 18 | confirmatory H1 gemma supported flag matches | pass |  |
| 19 | confirmatory H2 gemma p and Holm match analysis.json | pass | 0.002, 0.008 |
| 20 | confirmatory H2 gemma supported flag matches | pass |  |
| 21 | confirmatory H3 gemma p and Holm match analysis.json | pass | 0.28, 0.54 |
| 22 | confirmatory H3 gemma supported flag matches | pass |  |
| 23 | confirmatory H1 claude p and Holm match analysis.json | pass | 1.8 × 10^-6, 8.8 × 10^-6 |
| 24 | confirmatory H1 claude supported flag matches | pass |  |
| 25 | confirmatory H2 claude p and Holm match analysis.json | pass | 0.27, 0.54 |
| 26 | confirmatory H2 claude supported flag matches | pass |  |
| 27 | confirmatory H3 claude p and Holm match analysis.json | pass | 0.013, 0.038 |
| 28 | confirmatory H3 claude supported flag matches | pass |  |
| 29 | 4 of 6 confirmatory tests supported | pass |  |
| 30 | Gemma neutral control 85.0% is below the 90% gate | pass |  |
| 31 | confirmatory call counts: 960 table + 40 lab = 1000 | pass |  |
| 32 | all 8 truncated confirmatory replies are Gemma's | pass |  |
| 33 | 520 Gemma confirmatory calls | pass |  |
| 34 | spring straight-line counts match robustness.json | pass |  |
| 35 | textbook-answer matches 2 of 240 match robustness.json | pass |  |
| 36 | host check 24 of 27 matches robustness.json | pass |  |
| 37 | extension cell gemma story real matches analysis.json | pass |  |
| 38 | extension cell gemma story slight matches analysis.json | pass |  |
| 39 | extension cell gemma story big matches analysis.json | pass |  |
| 40 | extension cell gemma neutral real matches analysis.json | pass |  |
| 41 | extension cell gemma neutral slight matches analysis.json | pass |  |
| 42 | extension cell gemma neutral big matches analysis.json | pass |  |
| 43 | extension cell claude story real matches analysis.json | pass |  |
| 44 | extension cell claude story slight matches analysis.json | pass |  |
| 45 | extension cell claude story big matches analysis.json | pass |  |
| 46 | extension cell claude neutral real matches analysis.json | pass |  |
| 47 | extension cell claude neutral slight matches analysis.json | pass |  |
| 48 | extension cell claude neutral big matches analysis.json | pass |  |
| 49 | extension H1 gemma p, Holm and verdict match analysis.json | pass |  |
| 50 | extension H2 gemma p, Holm and verdict match analysis.json | pass |  |
| 51 | extension H3 gemma p, Holm and verdict match analysis.json | pass |  |
| 52 | extension H1 claude p, Holm and verdict match analysis.json | pass |  |
| 53 | extension H2 claude p, Holm and verdict match analysis.json | pass |  |
| 54 | extension H3 claude p, Holm and verdict match analysis.json | pass |  |
| 55 | four-law table base decay matches analysis.json | pass |  |
| 56 | four-law table scafb decay matches analysis.json | pass |  |
| 57 | four-law table base inverse_square matches analysis.json | pass |  |
| 58 | four-law table scafb inverse_square matches analysis.json | pass |  |
| 59 | four-law table base free_fall matches analysis.json | pass |  |
| 60 | four-law table scafb free_fall matches analysis.json | pass |  |
| 61 | four-law table base kepler matches analysis.json | pass |  |
| 62 | four-law table scafb kepler matches analysis.json | pass |  |
| 63 | S1 and S2 match analysis.json | pass |  |
| 64 | extension: 288 calls, 15 truncated, 13 of 80 Gemma no-tool, 56 changed items | pass |  |
| 65 | Claude four-law table base decay matches its analysis.json | pass |  |
| 66 | Claude four-law table scafb decay matches its analysis.json | pass |  |
| 67 | Claude four-law table base inverse_square matches its analysis.json | pass |  |
| 68 | Claude four-law table scafb inverse_square matches its analysis.json | pass |  |
| 69 | Claude four-law table base free_fall matches its analysis.json | pass |  |
| 70 | Claude four-law table scafb free_fall matches its analysis.json | pass |  |
| 71 | Claude four-law table base kepler matches its analysis.json | pass |  |
| 72 | Claude four-law table scafb kepler matches its analysis.json | pass |  |
| 73 | Claude four-law table base all matches its analysis.json | pass |  |
| 74 | Claude four-law table scafb all matches its analysis.json | pass |  |
| 75 | Claude real laws base match its analysis.json | pass |  |
| 76 | Claude episodes fitting two or more families base match its analysis.json | pass |  |
| 77 | Claude real laws scafb match its analysis.json | pass |  |
| 78 | Claude episodes fitting two or more families scafb match its analysis.json | pass |  |
| 79 | Claude S1 p, Holm and verdict match its analysis.json | pass |  |
| 80 | Claude S2 p, Holm and verdict match its analysis.json | pass |  |
| 81 | Claude verdicts in the text: S1 not supported, S2 supported, reading partial | pass |  |
| 82 | Gemma S1 and S2 recomputed by the Claude analysis equal the registered ones | pass |  |
| 83 | Claude Python run: 128 unique episodes, Anthropic, temperature 0, 4096 tokens, no seed, none cut off | pass |  |
| 84 | Claude and Gemma ran the same 64 items and the same prompts in both Python conditions | pass |  |
| 85 | Claude followed 36 of 36 non-decay slight items at baseline | pass |  |
| 86 | 24 decay slight Python episodes per model, none with a free exponent inside an exponential | pass |  |
| 87 | decay form labels: 35 of 36 reproduced by refitting, the other is M-RD-S-09 without a tool | pass |  |
| 88 | decay form file agrees with the logs on answers, followed and textbook counts | pass |  |
| 89 | in both kept-exponential episodes the exponential was closer than the straight line | pass |  |
| 90 | both kept-exponential replies name the physics and a lower-residual form | pass |  |
| 91 | the decay code audit reproduces its report and numbers from the raw JSONL | pass |  |
| 92 | the decay form file reproduces from the raw logs | pass |  |
| 93 | the audit agrees with the registered counts (9 and 2 textbook, 1 followed, free exponent in 0) | pass |  |
| 94 | in 1 reply of the plain-Python episodes the drift was a reason to reject the exponential | pass |  |
| 95 | the two kept exponentials in the audit are M-RD-S-08 and M-RD-S-11, both with a lower-residual rival | pass |  |
| 96 | the Claude addendum is in the plan, says not blind, and comes before its outcome | pass |  |
| 97 | Claude's first Python call is after the last call of the Gemma extension run | pass |  |
| 98 | independent checker: 0 of 56 changed items with overlapping bands | pass | 72 items, 56 changed laws: 0 with overlapping 5% bands (0.0%); smallest gap 15.6% |
| 99 | extension items span 12 slight, 4 real, 4 big per new law (0 of 12 decay items followed in 3 cells and at most 1) | pass |  |
| 100 | extension log has the confirmatory columns | pass |  |
| 101 | raw recount: 1,000 confirmatory raw records, one per logged call | pass | 1000 raw, 1000 logged |
| 102 | raw recount: every confirmatory reply in the log equals the raw reply | pass | 0 differ [] |
| 103 | raw recount: all 12 confirmatory cells match the manuscript | pass | 12 cells |
| 104 | raw recount: all 12 per-law slight cells match the manuscript | pass | 12 cells |
| 105 | raw recount: every virtual-lab reply in the logs is in the raw turns | pass | 259 episodes, 0 missing |
| 106 | raw recount: v1 Gate 2 (0 followed, 14 straight line, 10 neither of 24) | pass |  |
| 107 | raw recount: v2 Gate 2 by wording matches the manuscript | pass | {'physics': (13, 7, 4), 'neutral': (22, 0, 2)} |
| 108 | raw recount: v2 steering, all 360 generations recounted, match the sweep table | pass | 15 cells |
| 109 | raw recount: all 15 cells of the v2 steering table in the manuscript | pass | [('t1_sl_0.0', '13/24'), ('t1_rs_0.0', '8/8')] |
| 110 | raw recount: REPL with Python slight springs match the manuscript | pass | {'physics': (7, 16, 1), 'neutral': (22, 0, 2)} |
| 111 | raw recount: REPL final text equals the last raw turn in every episode | pass | 64 |
| 112 | raw recount: REPL no tool, Crusoe slight springs match the manuscript | pass | {'physics': (13, 6, 5), 'neutral': (24, 0, 0)} |
| 113 | raw recount: scaffolds A and B on slight springs match the manuscript | pass | {('A', 'l'): 10, ('A', 'f'): 11, ('B', 'f'): 21, ('B', 'n'): 3, ('A', 'n'): 3} |
| 114 | raw recount: scaffolds A and B on real springs match the manuscript | pass | {'B': 8, 'A': 8} |
| 115 | raw recount: every registered extension reply in the log equals the raw reply | pass | 288 records, 0 differ |
| 116 | raw recount: all 12 extension table cells match the manuscript | pass | 12 cells |
| 117 | raw recount: Python cells of the registered extension match the manuscript | pass | 10 cells |
| 118 | raw recount: every Claude with Python reply in the log equals the raw reply | pass | 128 records, 0 differ |
| 119 | raw recount: Python cells of the Claude with Python match the manuscript | pass | 10 cells |
| 120 | v2 Gate 2 counts match its summary | pass |  |
| 121 | v2 top steering layers 58, 57, 56 | pass |  |
| 122 | v2 steering sweep CSV says no strength was a valid intervention | pass |  |
| 123 | v2 steering table matches the sweep CSV | pass |  |
| 124 | success rule is +20 points and 90% on controls (code) | pass |  |
| 125 | v1 halted at Gate 2 with 0, 14, 10 of 24 | pass |  |
| 126 | v1 and v2 pairs aligned 200 of 200 and v2 overlap 0 of 160 | pass |  |
| 127 | v1 and v2 pinned the same model revision as the confirmatory run | pass |  |
| 128 | steering layers are 2 to 4 from the output of a 60-layer model | pass |  |
| 129 | Phase 1 tested at least 24 test items and the straight test split has 8 real laws | pass |  |
| 130 | REPL physics with Python matches analysis.json | pass |  |
| 131 | REPL neutral with Python matches analysis.json | pass |  |
| 132 | REPL table in three_way.md matches | pass |  |
| 133 | code audit counts match code_behavior_check.md | pass |  |
| 134 | scaffold tests match analysis.json | pass |  |
| 135 | scaffold A counts match scored.csv | pass |  |
| 136 | scaffold B counts match scored.csv | pass |  |
| 137 | scaffold sentences in Track 2 are domain-neutral and present | pass |  |
| 138 | cutoffs 3 and 9 are stated in the Track 2 plan | pass |  |
| 139 | exploratory total 549 = 30+60+120+19+150+50+120 | pass |  |
| 140 | hand-read first hypotheses are the numbers in lab_comparison.md | pass |  |
| 141 | Standard controls were 10/10 in all six law-model cells | pass |  |
| 142 | Gemma Hooke near 5/4/1 in standard_comparison.md | pass |  |
| 143 | spring-lab claim: near tracked 7 to 8 of 10 in the lab versus 5 from tables | pass |  |
| 144 | early pilots' slightly changed free fall was a strength change (2.5, not an exponent) | pass |  |
| 145 | confirmatory slight gravity uses exponents 1.6 and 2.4 | pass |  |
| 146 | 5% band, 90% gate, 0.05 alpha, 0.2 ruler, 15% gap and 6 points are read from the code | pass |  |
| 147 | quoted falling-ball prompt text is P1 | pass |  |
| 148 | quoted neutral prompt text is P8 | pass |  |
| 149 | tool limits: 5 calls, 5 s, 4096 tokens (code) | pass |  |
| 150 | Track 1 allowed 4096 tokens (code) | pass |  |
| 151 | scaffold sentences in multilaw match Track 2 | pass |  |
| 152 | GPU and vLLM facts match vast_machine.json | pass |  |
| 153 | all extension calls are temperature 0 and at most 4096 tokens; Gemma via Crusoe, Claude via Anthropic | pass |  |
| 154 | the confirmatory commit changed PLAN.md and the results together (so git does not prove the order) | pass |  |
| 155 | origin/main is 85b8932, so the later commits were not pushed when checked | pass |  |
| 156 | the commits named in Section 8 exist | pass |  |
| 157 | the multi-law continuation, the manuscript and the summary are not on origin/main | pass |  |
| 158 | the follow-up commits are ahead of origin/main | pass |  |
| 159 | confirmatory plan lists three amendments and Track 1 v1 lists six | pass |  |
| 160 | hosts: confirmatory Gemma on Vast in bf16, extension Gemma on Crusoe with an unknown format | pass |  |
| 161 | hosts: every REPL, no-tool and scaffold episode ran on Crusoe | pass |  |
| 162 | hosts: the REPL and scaffold plans record the format label as unknown | pass |  |
| 163 | the host and format caveat is stated plainly | pass |  |
| 164 | the Vafa comparison is stated as the other direction, not as the same finding | pass |  |
| 165 | the change from the 0-to-1 ruler to the 5% rule is stated | pass |  |
| 166 | the change from gravity strength to exponent is stated | pass |  |
| 167 | registered and post hoc results are labeled apart | pass |  |
| 168 | the consistency check did not use temperature 0 | pass | ['default'] |
| 169 | 16-bit is the recorded format of the confirmatory Gemma rows and the model files pinned in Track 1 | pass |  |
| 170 | allow 4096 tokens in Track 1, REPL and the extension; 8192 in the confirmatory run | pass |  |
| 171 | Holm families are 6 and 2 | pass |  |
| 172 | 95% Wilson interval (z = 1.96) | pass |  |
| 173 | sensitivity cutoffs of 2% and 10% are computed for Gemma H2 | pass |  |
| 174 | extension and scaffold item counts: 4 real, 12 slight, 4 very different per new law; 12 slight and 4 real per law in the Python part | pass |  |
| 175 | v2 test split has 24 slight and 8 real laws | pass |  |
| 176 | lab comparison is on 40 springs | pass |  |
| 177 | gate requires 0.5 and 5 per group (code) | pass |  |
| 178 | steering strengths are 0, 0.5, 1.0, 1.5, 2.0 (code) | pass |  |
| 179 | 128 Python episodes in the extension | pass |  |
| 180 | very different inverse-square laws are r^-0.5 and r^-3.5 | pass |  |
| 181 | the 12 sampled scaffold episodes are described as hand-checked in the Track 2 plan | pass |  |
| 182 | baseline real springs 8 of 8 in the scaffold table | pass |  |
| 183 | the three 'neither' scaffold items are the same under A and B | pass |  |
| 184 | reference 2109.05052 in the list, title matches arXiv | pass | Entity-Based Knowledge Conflicts in Question Answering |
| 185 | reference 2309.13638 in the list, title matches arXiv | pass | Embers of Autoregression: Understanding Large Language Model |
| 186 | reference 2305.13300 in the list, title matches arXiv | pass | Adaptive Chameleon or Stubborn Sloth: Revealing the Behavior |
| 187 | reference 2307.02477 in the list, title matches arXiv | pass | Reasoning or Reciting? Exploring the Capabilities and Limita |
| 188 | reference 2504.10415 in the list, title matches arXiv | pass | LLM-SRBench: A New Benchmark for Scientific Equation Discove |
| 189 | reference 2510.07172 in the list, title matches arXiv | pass | NewtonBench: Benchmarking Generalizable Scientific Law Disco |
| 190 | reference 2303.03846 in the list, title matches arXiv | pass | Larger language models do in-context learning differently |
| 191 | reference 2501.01540 in the list, title matches arXiv | pass | BoxingGym: Benchmarking Progress in Automated Experimental D |
| 192 | reference 2507.06952 in the list, title matches arXiv | pass | What Has a Foundation Model Found? Using Inductive Bias to P |
| 193 | arXiv abstract states the 11 counterfactual tasks and 31.5% claims | pass |  |
| 194 | NewtonBench abstract states that a code interpreter can hinder capable models | pass |  |
| 195 | Vafa abstract supports 'excel at training tasks yet fail to develop inductive biases' | pass |  |
| 196 | Nosek citation volume, issue and pages match Crossref | pass |  |
| 197 | every author-year in the text has a reference entry | pass |  |
| 198 | every Markdown table has a header rule and the same number of columns in each row | pass | 14 tables, 95 rows |
| 199 | tables are separated from other lines by blank lines | pass |  |
| 200 | the pre-registration definition appears once | pass |  |
| 201 | required sections present | pass |  |
| 202 | no em dashes | pass |  |
| 203 | manuscript_anonymous.md is the current manuscript with only identifying text replaced | pass |  |
| 204 | no author, mentor, affiliation, repository or commit hash is left in the anonymous copy | pass | [] |
| 205 | the anonymous copy differs from the manuscript only on the author, code link and commit lines | pass | 5 |
| 206 | RESULTS_SUMMARY.md equals its rendered template (no hand edits) | pass |  |
| 207 | no unchecked literal numbers in the results summary | pass | [] |
| 208 | the summary's Gemma S1 and S2 verdicts match analysis.json | pass |  |
| 209 | both models' scaffold readings are 'partial' as the summary says | pass |  |
| 210 | Track 1 v2 files still match the registered fingerprints | pass |  |
| 211 | multi-law files match their plan's fingerprints | pass |  |
| 212 | literal '11' is backed by a passing check (11 counterfactual tasks and 31.5%) | pass |  |
| 213 | literal '31.5%' is backed by a passing check (11 counterfactual tasks and 31.5%) | pass |  |
| 214 | literal '16' is backed by a passing check (16-bit is the recorded format) | pass |  |
| 215 | literal '4096' is backed by a passing check (Track 1 allowed 4096) | pass |  |
| 216 | literal '4,096' is backed by a passing check (allow 4096 tokens) | pass |  |
| 217 | literal '13' is backed by a passing check (13 of 80 Gemma) | pass |  |
| 218 | literal '80' is backed by a passing check (13 of 80 Gemma) | pass |  |
| 219 | literal '6' is backed by a passing check (Holm families are 6 and 2) | pass |  |
| 220 | literal '95%' is backed by a passing check (95% Wilson interval) | pass |  |
| 221 | literal '2%' is backed by a passing check (sensitivity cutoffs of 2% and 10%) | pass |  |
| 222 | literal '10%' is backed by a passing check (sensitivity cutoffs of 2% and 10%) | pass |  |
| 223 | literal '12' is backed by a passing check (extension and scaffold item counts) | pass |  |
| 224 | literal '24' is backed by a passing check (v2 test split has 24 slight and 8 real) | pass |  |
| 225 | literal '8' is backed by a passing check (v2 test split has 24 slight and 8 real) | pass |  |
| 226 | literal '40' is backed by a passing check (lab comparison is on 40 springs) | pass |  |
| 227 | literal '520' is backed by a passing check (520 Gemma confirmatory calls) | pass |  |
| 228 | literal '200' is backed by a passing check (v1 and v2 pairs aligned 200 of 200) | pass |  |
| 229 | literal '0.5' is backed by a passing check (gate requires 0.5 and 5 per group) | pass |  |
| 230 | literal '5' is backed by a passing check (gate requires 0.5 and 5 per group) | pass |  |
| 231 | literal '60' is backed by a passing check (2 to 4 from the output) | pass |  |
| 232 | literal '20' is backed by a passing check (success rule is +20) | pass |  |
| 233 | literal '1.0' is backed by a passing check (steering strengths are 0, 0.5, 1.0, 1.5, 2.0) | pass |  |
| 234 | literal '1.5' is backed by a passing check (steering strengths are 0, 0.5, 1.0, 1.5, 2.0) | pass |  |
| 235 | literal '2.0' is backed by a passing check (steering strengths are 0, 0.5, 1.0, 1.5, 2.0) | pass |  |
| 236 | literal '3' is backed by a passing check (cutoffs 3 and 9) | pass |  |
| 237 | literal '9' is backed by a passing check (cutoffs 3 and 9) | pass |  |
| 238 | literal '128' is backed by a passing check (128 Python episodes) | pass |  |
| 239 | literal '3.5' is backed by a passing check (very different inverse-square laws are r^-0.5 and r^-3.5) | pass |  |
| 240 | literal '2' is backed by a passing check (Holm families are 6 and 2) | pass |  |

Not covered by these checks: the interpretation of the results, the hand readings of transcripts (done by the AI assistant), and whether readers will find the wording clear.
