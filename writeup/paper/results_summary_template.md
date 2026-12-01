# Results summary

Quick reference for *When the Data Disagree with the Textbook* (`writeup/manuscript.md`). Every number is filled in from the data by `writeup/paper/build_release.py` and checked by `writeup/paper/verify_manuscript.py`. "Followed" means within {{tol_pct}} of the data's correct answer. "Slight" laws have a slightly changed exponent.

**Read these numbers with three cautions.** Gemma's precision on Crusoe is unknown for the REPL control, scaffolds, extension, noisy controls and thinking control (the confirmatory study and Track 1 used a 16-bit Vast.ai GPU). Plans were committed with their results, so git does not prove they came first. Results marked *post hoc* were found after looking and are leads, not tests.

## Slight laws followed, by law (no tool)

| Law | Gemma, story | Gemma, neutral | Claude, story | Claude, neutral | Study |
|---|---|---|---|---|---|
| Free fall | {{d_gemma_free_fall_story}} | {{d_gemma_free_fall_neutral}} | {{d_claude_free_fall_story}} | {{d_claude_free_fall_neutral}} | confirmatory (split is post hoc) |
| Springs | {{d_gemma_hooke_story}} | {{d_gemma_hooke_neutral}} | {{d_claude_hooke_story}} | {{d_claude_hooke_neutral}} | confirmatory (split is post hoc) |
| Orbits | {{d_gemma_kepler_story}} | {{d_gemma_kepler_neutral}} | {{d_claude_kepler_story}} | {{d_claude_kepler_neutral}} | confirmatory (split is post hoc) |
| Radioactive decay | {{m_gemma_decay_story}} | {{m_gemma_decay_neutral}} | {{m_claude_decay_story}} | {{m_claude_decay_neutral}} | extension |
| Inverse-square | {{m_gemma_inverse_square_story}} | {{m_gemma_inverse_square_neutral}} | {{m_claude_inverse_square_story}} | {{m_claude_inverse_square_neutral}} | extension |

The confirmatory study and the extension had different token limits ({{conf_max_tokens}} and {{ml_max_tokens}}); {{ml_trunc_gemma_table}} of Gemma's {{ml_gemma_table}} no-tool extension replies were cut off and count as not followed.

## Pre-registered tests

| Study | Test | Gemma 4 31B | Claude Sonnet 4.6 |
|---|---|---|---|
| Confirmatory (3 laws, {{conf_table_calls}} table calls) | H1 slight below very different | Holm {{holm_h1_gemma}}, supported: {{ok_h1_gemma}} | Holm {{holm_h1_claude}}, supported: {{ok_h1_claude}} |
| | H2 story below neutral | Holm {{holm_h2_gemma}}, supported: {{ok_h2_gemma}} | Holm {{holm_h2_claude}}, supported: {{ok_h2_claude}} |
| | H3 misses lean to the textbook | Holm {{holm_h3_gemma}}, supported: {{ok_h3_gemma}} | Holm {{holm_h3_claude}}, supported: {{ok_h3_claude}} |
| Extension (2 laws) | H1 | Holm {{mholm_h1_gemma}}, supported: {{mok_h1_gemma}} | Holm {{mholm_h1_claude}}, supported: {{mok_h1_claude}} |
| | H2 | Holm {{mholm_h2_gemma}}, supported: {{mok_h2_gemma}} | Holm {{mholm_h2_claude}}, supported: {{mok_h2_claude}} |
| | H3 | Holm {{mholm_h3_gemma}}, supported: {{mok_h3_gemma}} | Holm {{mholm_h3_claude}}, supported: {{mok_h3_claude}} |
| Scaffold B with Python (4 laws) | S1 follows the data more | Holm {{s1_holm}}, supported: {{s1_ok}} | Holm {{cs1_holm}}, supported: {{cs1_ok}} |
| | S2 matches the textbook less | Holm {{s2_holm}}, supported: {{s2_ok}} | Holm {{cs2_holm}}, supported: {{cs2_ok}} |

Gemma's neutral real-law control was {{gate_neutral_gemma}}, below the {{gate_pct}} required, so its confirmatory H2 is weak evidence. Claude's scaffold tests are a separate family, registered after Gemma's results were known (not blind).

Confirmatory slight laws overall: Gemma {{c_gemma_story_slight}} story and {{c_gemma_neutral_slight}} neutral; Claude {{c_claude_story_slight}} story and {{c_claude_neutral_slight}} neutral.

## Track 1: inside Gemma, springs

- **v1:** halted at Gate 2 ({{t1_v1_followed}} followed, {{t1_v1_line}} straight line, {{t1_v1_neither}} neither, of {{t1_v1_n}}).
- **v2:** Gate 2 passed (correlation {{t1_corr_pooled}} pooled, {{t1_corr_physics}} physics wording). Baseline: physics {{t1_g_physics}}; neutral {{t1_g_neutral}}.
- **Steering:** no strength met the success rule. Slight springs followed: {{t1_sl_0.0}} at strength 0, {{t1_sl_0.5}} at 0.5, {{t1_sl_1.0}} at 1.0. Real orbits: {{t1_ro_0.0}}, {{t1_ro_0.5}}, {{t1_ro_1.0}}.

## REPL control: Gemma, slight springs (24 per cell)

| Condition (Crusoe) | Followed | Straight line | Neither |
|---|---|---|---|
| Physics, no tool | {{r_cru_physics_f}} | {{r_cru_physics_l}} | {{r_cru_physics_n}} |
| Physics, Python | {{r_tool_physics_f}} | {{r_tool_physics_l}} | {{r_tool_physics_n}} |
| Neutral, no tool | {{r_cru_neutral_f}} | {{r_cru_neutral_l}} | {{r_cru_neutral_n}} |
| Neutral, Python | {{r_tool_neutral_f}} | {{r_tool_neutral_l}} | {{r_tool_neutral_n}} |

Python raised physics straight lines ({{r_line_gain}} gained, {{r_line_loss}} lost, p = {{r_line_p}}). Claude was not run on springs with Python.

## Track 2: scaffolds, Gemma, slight springs (24)

| Condition | Followed | Straight line | Neither |
|---|---|---|---|
| Python, no scaffold | {{s_base_f}} | {{s_base_l}} | {{s_base_n}} |
| A: print residuals | {{s_A_f}} | {{s_A_l}} | {{s_A_n}} |
| B: fit and compare two forms | {{s_B_f}} | {{s_B_l}} | {{s_B_n}} |

## Scaffold B on four laws with Python (12 slight items per law): followed, then textbook matches

| Law | Gemma baseline | Gemma scaffold B | Claude baseline | Claude scaffold B |
|---|---|---|---|---|
| Decay | {{t_base_decay}}, {{tt_base_decay}} | {{t_scafb_decay}}, {{tt_scafb_decay}} | {{cl_base_decay}}, {{clt_base_decay}} | {{cl_scafb_decay}}, {{clt_scafb_decay}} |
| Inverse-square | {{t_base_inverse_square}}, {{tt_base_inverse_square}} | {{t_scafb_inverse_square}}, {{tt_scafb_inverse_square}} | {{cl_base_inverse_square}}, {{clt_base_inverse_square}} | {{cl_scafb_inverse_square}}, {{clt_scafb_inverse_square}} |
| Free fall | {{t_base_free_fall}}, {{tt_base_free_fall}} | {{t_scafb_free_fall}}, {{tt_scafb_free_fall}} | {{cl_base_free_fall}}, {{clt_base_free_fall}} | {{cl_scafb_free_fall}}, {{clt_scafb_free_fall}} |
| Orbits | {{t_base_kepler}}, {{tt_base_kepler}} | {{t_scafb_kepler}}, {{tt_scafb_kepler}} | {{cl_base_kepler}}, {{clt_base_kepler}} | {{cl_scafb_kepler}}, {{clt_scafb_kepler}} |
| All four | {{t_base_all}}, {{tt_base_all}} | {{t_scafb_all}}, {{tt_scafb_all}} | {{cl_base_all}}, {{clt_base_all}} | {{cl_scafb_all}}, {{clt_scafb_all}} |

Both models read as "partial" by the rule set before each run. Real laws were {{t_base_real}} and {{t_scafb_real}} (Gemma), {{cl_base_real}} and {{cl_scafb_real}} (Claude).

**Why Claude's decay answers moved** (*post hoc*, `multilaw_continuation/claude_decay_audit.md`). Textbook exponential answers: {{cl_nt_decay_t}} without a tool, {{clt_base_decay}} with Python, {{clt_scafb_decay}} with scaffold B (of 12). With Python, {{da_base_only_exp}} of 12 episodes fit nothing but exponentials, although all {{da_base_ratios}} printed drifting hour-to-hour ratios. With scaffold B, all {{da_scaf_lower}} fit a form with smaller residuals than the exponential and {{da_scaf_left_exp}} answered with a form other than the exponential. A stretched exponential, the form that made the data, was fit in {{da_stretched_tested}} of {{da_n}} episodes. The median error on decay was {{cl_err_nt}} without a tool, {{cl_err_base}} with Python and {{cl_err_scafb}} with scaffold B.

## Noisy real laws: does scaffold B make models reject a true law?

{{nz_items}} real-law items ({{nz_bases}} base laws, each with 5% and 10% noise), scored against the noiseless truth. **Registered result: no statistically significant difference after correction.** Smallest Holm p: Gemma {{nz_gemma_minholm}} ({{nz_gemma_pairs}} of {{nz_items}} pairs), Claude {{nz_claude_minholm}} ({{nz_claude_pairs}} of {{nz_items}} pairs; cut short by the budget). A null this small is not evidence of no effect.

| Measure | Gemma, Python | Gemma, scaffold B | Claude, Python | Claude, scaffold B |
|---|---|---|---|---|
| Within 5% | {{nz_gemma_base_A5}} | {{nz_gemma_scaf_A5}} | {{nz_claude_base_A5}} | {{nz_claude_scaf_A5}} |
| Within 10% | {{nz_gemma_base_A10}} | {{nz_gemma_scaf_A10}} | {{nz_claude_base_A10}} | {{nz_claude_scaf_A10}} |
| Median error, 5% noise | {{nz_gemma_base_med5}} | {{nz_gemma_scaf_med5}} | {{nz_claude_base_med5}} | {{nz_claude_scaf_med5}} |
| Median error, 10% noise | {{nz_gemma_base_med10}} | {{nz_gemma_scaf_med10}} | {{nz_claude_base_med10}} | {{nz_claude_scaf_med10}} |
| Overfit or wrong family | {{nz_gemma_base_narrow}} | {{nz_gemma_scaf_narrow}} | {{nz_claude_base_narrow}} | {{nz_claude_scaf_narrow}} |
| Anything but the exact textbook form | {{nz_gemma_base_broad}} | {{nz_gemma_scaf_broad}} | {{nz_claude_base_broad}} | {{nz_claude_scaf_broad}} |

For scale, the true form fitted by ordinary least squares is within 5% on {{nz_ref_5}} (a reference, not a ceiling: a weighted fit reaches {{nz_refw_5}}).

**Pattern** (*post hoc*, uncorrected). An overfit or wrong form that the script had fit beat the law's own form on the points in {{nz_gemma_rival}} Gemma and {{nz_claude_rival}} Claude scaffold-B episodes and was adopted in {{nz_gemma_adopted}} and {{nz_claude_adopted}}. Pooled over both models and both noise levels, {{nz_lost}} items left the 10% band and {{nz_gained}} entered it (p = {{nz_pool_p}}; {{nz_pool_p_group}} grouped by base law). {{nz_lost_kept}} of the {{nz_lost}} kept the textbook family: {{nz_lost_ext}} added free parameters and {{nz_lost_same}} only changed how the constants were fitted.

**Labels.** One rater (the AI assistant), from shuffled replies with model, condition and noise hidden; a reply can still reveal its condition. {{nz_ambiguous}} of {{nz_labels}} labels are ambiguous, and flipping them leaves the registered verdict unchanged.

## Thinking mode: Gemma, slight springs, thinking off and on

| Condition (Crusoe) | Followed | Straight line | Neither | Real springs |
|---|---|---|---|---|
| No tool, thinking off | {{th_off_nt_f}} | {{th_off_nt_l}} | {{th_off_nt_n}} | {{th_off_nt_real}} |
| No tool, thinking on | {{th_on_nt_f}} | {{th_on_nt_l}} | {{th_on_nt_n}} | {{th_on_nt_real}} |
| Python, thinking off | {{th_off_py_f}} | {{th_off_py_l}} | {{th_off_py_n}} | {{th_off_py_real}} |
| Python, thinking on | {{th_on_py_f}} | {{th_on_py_l}} | {{th_on_py_n}} | {{th_on_py_real}} |

**Registered result: thinking significantly reduced the tool-amplified collapse** ({{th_off_py_l}} to {{th_on_py_l}} of {{th_slight}} straight lines, Holm p = {{th_P1_holm2}}; followed {{th_off_py_f}} to {{th_on_py_f}}). The net number the tool added went from {{th_amp_off}} to {{th_amp_on}}. It does not meet the "eliminates" cutoff (3 or fewer). Without the tool, thinking made no significant difference ({{th_off_nt_l}} to {{th_on_nt_l}}, Holm p = {{th_P2_holm}}); {{th_cut_nt}} of those episodes were cut off at {{th_max_tokens}} tokens and are that cell's "neither".

**Caveats.** The token limit rose from {{ml_max_tokens}} to {{th_max_tokens}} along with thinking, the thinking-off baselines were not rerun, the items were used before, and the hypotheses and cutoffs were drafted by the AI assistant.

**Trace audit** of the {{th_collapses}} remaining straight lines (never noticed curvature / noticed and kept the line / switched and went back): Python {{th_aud_py_a}} / {{th_aud_py_b}} / {{th_aud_py_c}}, no tool {{th_aud_nt_a}} / {{th_aud_nt_b}} / {{th_aud_nt_c}}; mixed by the registered rule. All {{th_collapses}} noticed the curvature. Two passes by fresh instances of the same AI model family agreed on {{th_agree}} of {{th_collapses}}, with several (b) or (c) choices called close. *Post hoc:* all {{th_on_power}} Python episodes on slight springs fit a power law; the right value was printed and discarded in all {{th_printed}} Python collapses; the reason was what is standard for such problems in {{th_why_standard}} of {{th_collapses}} and Hooke's law in {{th_why_hooke}}; {{th_search}} of {{th_episodes}} traces claim a web search that did not happen ({{th_search_line}} ended as straight lines).

**Against scaffold B** (*post hoc*, not run together): thinking left {{th_on_py_l}} of {{th_slight}} straight lines and scaffold B with thinking off left {{th_sb_l}} of {{th_slight}}, not a significant difference (p = {{th_sb_line_p}}).
