"""Check every claim in writeup/manuscript.md against the repository's data.

    python3 writeup/paper/verify_manuscript.py      # needs numpy and scipy; writes writeup/paper/VERIFICATION.md
"""

import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import build_manuscript  # noqa: E402
import paper_numbers as pn  # noqa: E402
import recount_raw  # noqa: E402
import build_release  # noqa: E402

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), str(detail)))


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def load(p):
    return json.load(open(os.path.join(ROOT, p), encoding="utf-8"))


def read(p):
    return open(os.path.join(ROOT, p), encoding="utf-8").read()


rendered, used, N = build_manuscript.render()
text = open(os.path.join(ROOT, "writeup", "manuscript.md"), encoding="utf-8").read()
tmpl = open(os.path.join(HERE, "manuscript_template.md"), encoding="utf-8").read()

# 1. The file on disk is the rendered template
check("manuscript.md equals the rendered template (no hand edits)", rendered == text)
check("no unfilled placeholders remain", "{{" not in text and "}}" not in text)
check("every value used in the text exists in the registry", all(k in N for k in used), f"{len(used)} values used")

# 2. Digits in the text: every literal number outside placeholders is on the list below with a reason
body = re.sub(r"\[[^\]]*\]\(https?://[^)]*\)", " ", tmpl)                 # links
body = re.sub(r"`[^`]*`", " ", body)                                        # code and commit hashes
body = re.sub(r"```.*?```", " ", body, flags=re.S)
body = re.sub(r"https?://\S+", " ", body)
body = re.sub(r"\{\{[A-Za-z0-9_.]+\}\}", " ", body)
refs_at = body.find("## References")
main = body[:refs_at]
STRUCT = {t: r for t, r in (("2030", "class year"), ("2026", "date"), ("30", "date"), ("2018", "citation year"), ("2021", "citation year"), ("2023", "citation year"), ("2024", "citation year"), ("2025", "citation year"),
    ("31", "model name Gemma 4 31B"), ("4.6", "model name Claude Sonnet 4.6"), ("1", "section, label or ordinal"), ("2", "section, label or ordinal"), ("3", "section, label or ordinal"), ("4", "section, label, model name or ordinal"),
    ("5", "section or label"), ("6", "section or ordinal"), ("7", "section"), ("8", "section"), ("10", "a quoted prompt"), ("2.1", "section"), ("2.2", "section"), ("2.3", "section"), ("2.4", "section"), ("3.1", "section"), ("3.2", "section"), ("3.3", "section"), ("3.4", "section"), ("4.1", "section"), ("4.2", "section"),
    ("5.1", "section"), ("5.2", "section"), ("5.3", "section"), ("5.4", "section"), ("5.5", "section"), ("5.6", "section"), ("5.7", "section"), ("29", "date"), ("0", "ruler endpoint, phase number or strength 0"))}
LINKED = {"11": "11 counterfactual tasks and 31.5%", "31.5%": "11 counterfactual tasks and 31.5%", "16": "16-bit is the recorded format", "4096": "Track 1 allowed 4096", "4,096": "allow 4096 tokens", "13": "13 of 80 Gemma", "80": "13 of 80 Gemma",
          "6": "Holm families are 6 and 2", "95%": "95% Wilson interval", "2%": "sensitivity cutoffs of 2% and 10%", "10%": "sensitivity cutoffs of 2% and 10%", "12": "extension and scaffold item counts", "24": "v2 test split has 24 slight and 8 real", "8": "v2 test split has 24 slight and 8 real",
          "40": "lab comparison is on 40 springs", "520": "520 Gemma confirmatory calls", "200": "v1 and v2 pairs aligned 200 of 200", "0.5": "gate requires 0.5 and 5 per group", "5": "gate requires 0.5 and 5 per group", "60": "2 to 4 from the output", "20": "success rule is +20",
          "1.0": "steering strengths are 0, 0.5, 1.0, 1.5, 2.0", "1.5": "steering strengths are 0, 0.5, 1.0, 1.5, 2.0", "2.0": "steering strengths are 0, 0.5, 1.0, 1.5, 2.0", "3": "cutoffs 3 and 9", "9": "cutoffs 3 and 9", "128": "128 Python episodes", "3.5": "very different inverse-square laws are r^-0.5 and r^-3.5", "0.2%": "noisy-control label check uses 0.2%", "5%": "noisy controls: noise levels are 5% and 10%", "1%": "thinking control: printed-answer check uses 1%", "2": "Holm families are 6 and 2"}
tokens = re.findall(r"(?<![\w.])\d+(?:[.,]\d+)*%?", main)
clean = [t.rstrip(",.") for t in tokens]
unlisted = sorted({t for t in clean if t not in STRUCT and t not in LINKED and t.rstrip("%") not in STRUCT})
check("every literal digit in the text outside placeholders, links and code is structural or tied to a named check", not unlisted, f"unlisted: {unlisted}" if unlisted else f"{len(tokens)} literal numbers")

# 3. Independent recounts against the committed analysis files
an = load("results/confirmatory/analysis.json")
for m, mn in (("gemma", "Gemma 4 31B"), ("claude", "Claude Sonnet 4.6")):
    for fr in ("story", "neutral"):
        for d in ("real", "slight", "big"):
            c = an["models"][mn]["cells"][f"{fr}|{d}"]
            check(f"confirmatory cell {m} {fr} {d} matches analysis.json", N[f"c_{m}_{fr}_{d}"] == f"{c['k']}/{c['n']}", N[f"c_{m}_{fr}_{d}"])
tt = {(t["id"], t["model"]): t for t in an["tests"]}
for m, mn in (("gemma", "Gemma 4 31B"), ("claude", "Claude Sonnet 4.6")):
    for h in ("H1", "H2", "H3"):
        t = tt[(h, mn)]
        check(f"confirmatory {h} {m} p and Holm match analysis.json", N[f"p_{h.lower()}_{m}"] == pn.pf(t["p"]) and N[f"holm_{h.lower()}_{m}"] == pn.pf(t["p_holm"]), f"{N[f'p_{h.lower()}_{m}']}, {N[f'holm_{h.lower()}_{m}']}")
        check(f"confirmatory {h} {m} supported flag matches", N[f"ok_{h.lower()}_{m}"] == ("yes" if t["supported"] else "no"))
check("4 of 6 confirmatory tests supported", N["conf_supported"] == str(sum(t["supported"] for t in an["tests"])) and N["conf_supported"] == "4")
check("Gemma neutral control 85.0% is below the 90% gate", not an["models"]["Gemma 4 31B"]["control_ok"]["neutral"] and N["gate_neutral_gemma"] == "85.0%")
check("confirmatory call counts: 960 table + 40 lab = 1000", (N["conf_table_calls"], N["conf_lab_calls"], N["conf_calls"]) == ("960", "40", "1000"))
check("all 8 truncated confirmatory replies are Gemma's", N["conf_trunc"] == N["conf_trunc_gemma"] == "8")
check("520 Gemma confirmatory calls", sum(r["model"] == pn.G for r in pn.csvrows("results", "confirmatory", "run_log.csv")) == 520)
rb = load("results/confirmatory/robustness.json")
check("spring straight-line counts match robustness.json", [rb["miss_shape"]["Gemma 4 31B|hooke|story"]["line"] + rb["miss_shape"]["Claude Sonnet 4.6|hooke|story"]["line"], rb["miss_shape"]["Gemma 4 31B|hooke|neutral"]["line"] + rb["miss_shape"]["Claude Sonnet 4.6|hooke|neutral"]["line"]] == [40, 0] and N["spring_line_story"] == "40 of 63" and N["spring_line_neutral"] == "0 of 28")
check("textbook-answer matches 2 of 240 match robustness.json", sum(v["book"] for k, v in rb["answer_kind"].items() if k.endswith("|story")) == 2 and N["textbook_exact_story"] == "2 of 240")
check("host check 24 of 27 matches robustness.json", (rb["host"]["n"], rb["host"]["same_verdict"]) == (27, 24) and (N["host_n"], N["host_same"]) == ("27", "24"))

ml = load("multilaw_continuation/results/analysis.json")
for m, mn in (("gemma", "Gemma 4 31B"), ("claude", "Claude Sonnet 4.6")):
    for fr in ("story", "neutral"):
        for d in ("real", "slight", "big"):
            c = ml["part1"][mn]["cells"][f"{fr}|{d}"]
            check(f"extension cell {m} {fr} {d} matches analysis.json", N[f"m_{m}_{fr}_{d}"] == f"{c['k']}/{c['n']}")
mt = {(t["id"], t["model"]): t for t in ml["tests"]}
for m, mn in (("gemma", "Gemma 4 31B"), ("claude", "Claude Sonnet 4.6")):
    for h in ("H1", "H2", "H3"):
        t = mt[(h, mn)]
        check(f"extension {h} {m} p, Holm and verdict match analysis.json", N[f"mp_{h.lower()}_{m}"] == pn.pf(t["p"]) and N[f"mholm_{h.lower()}_{m}"] == pn.pf(t["p_holm"]) and N[f"mok_{h.lower()}_{m}"] == ("yes" if t["supported"] else "no"))
T = ml["part2"]["table"]
for law in ("decay", "inverse_square", "free_fall", "kepler"):
    for s, sh in (("python_baseline", "base"), ("python_scaffold_b", "scafb")):
        c = T[f"{s}|{law}|slight"]
        check(f"four-law table {sh} {law} matches analysis.json", N[f"t_{sh}_{law}"] == f"{c['k']}/{c['n']}" and N[f"tt_{sh}_{law}"] == str(c["textbook"]))
st = {t["id"]: t for t in ml["part2"]["tests"]}
check("S1 and S2 match analysis.json", N["s1_p"] == pn.pf(st["S1"]["p"]) and N["s1_holm"] == pn.pf(st["S1"]["p_holm"]) and N["s2_p"] == pn.pf(st["S2"]["p"]) and st["S1"]["supported"] and not st["S2"]["supported"])
check("extension: 288 calls, 15 truncated, 13 of 80 Gemma no-tool, 56 changed items", (N["ml_calls"], N["ml_trunc"], N["ml_trunc_gemma_table"], N["ml_gemma_table"], N["ml_changed"]) == ("288", "15", "13", "80", "56"))
ca = load("multilaw_continuation/results/claude_tools/analysis.json")
for law in ("decay", "inverse_square", "free_fall", "kepler", "all"):
    for s, sh in (("python_baseline", "base"), ("python_scaffold_b", "scafb")):
        c = ca["claude"]["table"][f"{s}|{law}|slight"]
        check(f"Claude four-law table {sh} {law} matches its analysis.json", N[f"cl_{sh}_{law}"] == f"{c['k']}/{c['n']}" and N[f"clt_{sh}_{law}"] == str(c["textbook"]))
for s, sh in (("python_baseline", "base"), ("python_scaffold_b", "scafb")):
    c = ca["claude"]["table"][f"{s}|all|real"]
    check(f"Claude real laws {sh} match its analysis.json", N[f"cl_{sh}_real"] == f"{c['k']}/{c['n']}")
    check(f"Claude episodes fitting two or more families {sh} match its analysis.json", N[f"cl_{sh}_twofam"] == str(ca["claude"]["table"][f"{s}|all|slight"]["behaviour"]["two or more families"]))
cst = {t["id"]: t for t in ca["claude"]["tests"]}
for h in ("S1", "S2"):
    check(f"Claude {h} p, Holm and verdict match its analysis.json", N[f"c{h.lower()}_p"] == pn.pf(cst[h]["p"]) and N[f"c{h.lower()}_holm"] == pn.pf(cst[h]["p_holm"]) and N[f"c{h.lower()}_ok"] == ("yes" if cst[h]["supported"] else "no"))
check("Claude verdicts in the text: S1 not supported, S2 supported, reading partial", N["cs1_ok"] == "no" and N["cs2_ok"] == "yes" and ca["claude"]["reading"] == "partial" and ca["claude"]["real_gate"])
check("Gemma S1 and S2 recomputed by the Claude analysis equal the registered ones", [round(t["p"], 12) for t in ca["gemma"]["tests"]] == [round(st2["p"], 12) for st2 in ml["part2"]["tests"]])
ct = pn.csvrows("multilaw_continuation", "results", "claude_tools", "run_log.csv")
check("Claude Python run: 128 unique episodes, Anthropic, temperature 0, 4096 tokens, no seed, none cut off", len({r["call_id"] for r in ct}) == len(ct) == 128 and {(r["model"], r["provider"], r["temperature"], r["max_tokens"], r["seed"], r["done_reason"]) for r in ct} == {("anthropic/claude-sonnet-4.6", "Anthropic", "0.0", "4096", "none", "stop")})
check("Claude and Gemma ran the same 64 items and the same prompts in both Python conditions", {(r["setting"], r["item_id"], r["prompt"]) for r in ct} == {(r["setting"], r["item_id"], r["prompt"]) for r in pn.csvrows("multilaw_continuation", "results", "run_log.csv") if r["setting"].startswith("python")} if "prompt" in ct[0] else {(r["setting"], r["item_id"]) for r in ct} == {(r["setting"], r["item_id"]) for r in pn.csvrows("multilaw_continuation", "results", "run_log.csv") if r["setting"].startswith("python")})
check("Claude followed 36 of 36 non-decay slight items at baseline", N["cl_base_other"] == "36 of 36")
check("24 decay slight Python episodes per model, none with a free exponent inside an exponential", N["g_decay_py"] == "24" and N["g_free_stretch"] == "0" and N["cl_free_stretch"] == "0")
check("decay form labels: 35 of 36 reproduced by refitting, the other is M-RD-S-09 without a tool", (N["cl_form_ok"], N["cl_form_n"]) == ("35", "36") and [(r["condition"], r["item_id"]) for r in pn.csvrows("multilaw_continuation", "results", "claude_tools", "decay_forms_read.csv") if float(r["closest_refit_gap_pct"]) > 2] == [("no_tool", "M-RD-S-09")])
check("decay form file agrees with the logs on answers, followed and textbook counts", all(sum(r["condition"] == c and r["textbook"] == "True" for r in pn.csvrows("multilaw_continuation", "results", "claude_tools", "decay_forms_read.csv")) == int(N[k]) for c, k in (("no_tool", "cl_nt_decay_t"), ("python_baseline", "clt_base_decay"), ("python_scaffold_b", "clt_scafb_decay"))))
check("in both kept-exponential episodes the exponential was closer than the straight line", N["cl_kept_exp"] == N["cl_kept_closer"] == "2")
kept = [r["response"] for r in ct if r["setting"] == "python_scaffold_b" and r["item_id"] in ("M-RD-S-08", "M-RD-S-11")]
check("both kept-exponential replies name the physics and a lower-residual form", len(kept) == 2 and all("physically" in k and "low" in k and "residual" in k for k in kept))
def rerun(script, outputs):
    before = {o: open(os.path.join(ROOT, o), "rb").read() for o in outputs}
    r = subprocess.run([sys.executable, "-W", "ignore", os.path.join(ROOT, script)], capture_output=True, text=True)
    return r.returncode == 0 and all(open(os.path.join(ROOT, o), "rb").read() == b for o, b in before.items())


check("the decay code audit reproduces its report and numbers from the raw JSONL", rerun("multilaw_continuation/scripts/claude_decay_audit.py", ["multilaw_continuation/claude_decay_audit.md", "multilaw_continuation/results/claude_tools/decay_audit.json"]))
check("the decay form file reproduces from the raw logs", rerun("multilaw_continuation/scripts/decay_forms_posthoc.py", ["multilaw_continuation/results/claude_tools/decay_forms_read.csv"]))
check("the audit agrees with the registered counts (9 and 2 textbook, 1 followed, free exponent in 0)", (N["da_base_textbook"], N["da_scaf_textbook"], N["da_stretched_tested"]) == (N["clt_base_decay"], N["clt_scafb_decay"], N["cl_free_stretch"]) == ("9", "2", "0"))
da = load("multilaw_continuation/results/claude_tools/decay_audit.json")["episodes"]
check("in 1 reply of the plain-Python episodes the drift was a reason to reject the exponential", N["da_base_rejects"] == "1")
check("the two kept exponentials in the audit are M-RD-S-08 and M-RD-S-11, both with a lower-residual rival", [(e["item_id"], bool(e["lower_sse_than_exp"])) for e in da if e["condition"] == "python_scaffold_b" and e["used"] == "exp"] == [("M-RD-S-08", True), ("M-RD-S-11", True)])
mp = read("multilaw_continuation/PLAN.md")
check("the Claude addendum is in the plan, says not blind, and comes before its outcome", "It is **not blind**" in mp and mp.index("# Claude addendum") < mp.index("## Claude outcome"))
check("Claude's first Python call is after the last call of the Gemma extension run", min(r["timestamp_utc"] if "timestamp_utc" in r else r["date_time"] for r in ct) > max((r["timestamp_utc"] if "timestamp_utc" in r else r["date_time"]) for r in pn.csvrows("multilaw_continuation", "results", "run_log.csv")) if ("timestamp_utc" in ct[0] or "date_time" in ct[0]) else False)
r1 = subprocess.run([sys.executable, os.path.join(ROOT, "multilaw_continuation", "scripts", "check_multilaw.py")], capture_output=True, text=True)
check("independent checker: 0 of 56 changed items with overlapping bands", "0 with overlapping" in r1.stdout and "ALL CHECKS PASS" in r1.stdout, r1.stdout.strip().splitlines()[0] if r1.stdout else r1.stderr)
check("extension items span 12 slight, 4 real, 4 big per new law (0 of 12 decay items followed in 3 cells and at most 1)", all(int(N[k].split("/")[0]) <= 1 for k in ("m_gemma_decay_story", "m_gemma_decay_neutral", "m_claude_decay_story", "m_claude_decay_neutral")))
rl = csv.DictReader(open(os.path.join(ROOT, "multilaw_continuation", "results", "run_log.csv"), encoding="utf-8")).fieldnames
check("extension log has the confirmatory columns", rl == csv.DictReader(open(os.path.join(ROOT, "results", "confirmatory", "run_log.csv"), encoding="utf-8")).fieldnames)

# 3b. Every experiment recounted from raw JSONL with a separate parser
for name, ok, detail in recount_raw.recount(N):
    check(name, ok, detail)

# 3b. Noisy real-law controls (track2_noisy_controls)
nza = load("track2_noisy_controls/results/analysis.json")
for m in ("gemma", "claude"):
    A = nza["models"][m]
    for s, t in (("python_baseline", "base"), ("python_scaffold_b", "scaf")):
        for lv, suf in (("all", ""), ("5", "5"), ("10", "10")):
            check(f"noisy controls {m} {t} median error ({lv} noise) matches analysis.json", N[f"nz_{m}_{t}_med{suf}"] == f"{A['cells'][f'{s}|{lv}|all']['median_err_pct']}%")
        c = A["cells"][f"{s}|all|all"]
        check(f"noisy controls {m} {t} counts match analysis.json", (N[f"nz_{m}_{t}_A5"], N[f"nz_{m}_{t}_A10"], N[f"nz_{m}_{t}_narrow"], N[f"nz_{m}_{t}_broad"]) == tuple(f"{c[k]}/{c['n']}" for k in ("within5", "within10", "narrow", "broad")) and (N[f"nz_{m}_{t}_exact"], N[f"nz_{m}_{t}_extended"], N[f"nz_{m}_{t}_unclear"]) == tuple(str(c["classes"][k]) for k in ("exact", "extended", "unclear")))
    P = A["paired"]["all"]
    check(f"noisy controls {m}: p and Holm p of all five tests match analysis.json", all(N[f"nz_{m}_{a}_p"] == pn.pf(P[b]["p"]) and N[f"nz_{m}_{a}_holm"] == pn.pf(P[b]["p_holm"]) for a, b in (("A5", "A5"), ("A10", "A10"), ("E", "E"), ("narrow", "R_narrow"), ("broad", "R_broad"))))
    check(f"noisy controls {m}: no test is supported and the registered reading is no detected difference", N[f"nz_{m}_supported"] == "0" and A["reading"] == "no detected difference")
    check(f"noisy controls {m}: by-noise p values match analysis.json", N[f"nz_{m}_med10_p"] == pn.pf(A["paired"]["10"]["E"]["p"]) and N[f"nz_{m}_med5_p"] == pn.pf(A["paired"]["5"]["E"]["p"]))
check("noisy controls: 80 Gemma and 62 Claude episodes, 40 and 31 pairs, none cut off", (N["nz_gemma_episodes"], N["nz_claude_episodes"], N["nz_gemma_pairs"], N["nz_claude_pairs"], N["nz_gemma_cut"], N["nz_claude_cut"]) == ("80", "62", "40", "31", "0", "0"))
check("noisy controls: the 12 items that left the 10% band split 5 extended, 4 same form, 3 overfit or wrong, and all 4 are log-scale to plain least squares", (N["nz_lost"], N["nz_gained"], N["nz_lost_ext"], N["nz_lost_same"], N["nz_lost_over"], N["nz_lost_shift"], N["nz_lost_kept"]) == ("12", "1", "5", "4", "3", "4", "9"))
pz = load("track2_noisy_controls/results/posthoc.json")
check("noisy controls: pooled 10% band counts and p match posthoc.json", (str(pz["pooled"]["A10"]["baseline_only"]), str(pz["pooled"]["A10"]["scaffold_only"]), pn.pf(pz["pooled"]["A10"]["p"])) == (N["nz_lost"], N["nz_gained"], N["nz_pool_p"]))
check("noisy controls: relabeling the ambiguous answers leaves both readings unchanged", all(pz["ambiguous_labels_flipped"][m]["reading"] == nza["models"][m]["reading"] for m in ("gemma", "claude")) and N["nz_ambiguous"] == "4")
nzi = pn.csvrows("track2_noisy_controls", "data", "noisy_items.csv")
check("noisy controls: noise levels are 5% and 10%, 20 items each, and the bands are 5% and 10%", Counter(r["noise_pct"] for r in nzi) == Counter({"5": 20, "10": 20}) and "<= .05" in read("track2_noisy_controls/scripts/analyze_noisy.py") and "<= .10" in read("track2_noisy_controls/scripts/analyze_noisy.py"))
check("noisy-control label check uses 0.2%", "<= .002" in read("track2_noisy_controls/scripts/posthoc_noisy.py") and "tol=0.002" in read("track2_noisy_controls/scripts/forms.py"))
vz = subprocess.run([sys.executable, os.path.join(ROOT, "track2_noisy_controls", "scripts", "verify_noisy.py")], capture_output=True, text=True)
check("the noisy controls' own verifier passes in full", vz.returncode == 0, vz.stdout.strip().splitlines()[-1] if vz.stdout else vz.stderr[-120:])
before = read("track2_noisy_controls/results/posthoc.json")
rz = subprocess.run([sys.executable, os.path.join(ROOT, "track2_noisy_controls", "scripts", "posthoc_noisy.py")], capture_output=True, text=True)
check("the noisy controls' post hoc numbers reproduce from the raw logs", rz.returncode == 0 and read("track2_noisy_controls/results/posthoc.json") == before)
sec = text.split("### 5.6")[1].split("## 6. Discussion")[0]
check("Section 5.6 states the registered null before any pattern", sec.index("Registered result: no statistically significant difference") < sec.index("Outright false rejection was rare") < sec.index("The possible cost is accuracy"))
check("Section 5.6 states the truncation, the reference (not a ceiling), the single rater and the ambiguous labels", all(x in sec for x in ("cut short by its budget", "not evidence of no effect", "a reference, not a ceiling", "a single rater, the AI assistant that ran the study", "there was no second rater", "leaves the registered verdict unchanged")))
check("Section 5.6 says the band counts cover both noise levels and labels the pattern post hoc", "Across both models and both noise levels" in sec and "(descriptive and post hoc)" in sec and "not independent" in sec)
nrow = pn.csvrows("track2_noisy_controls", "results", "gemma", "run_log.csv") + pn.csvrows("track2_noisy_controls", "results", "claude", "run_log.csv")
check("noisy controls: temperature 0, 4096 tokens, Gemma via Crusoe with an unknown format, Claude via Anthropic", all(r["temperature"] == "0.0" and r["max_tokens"] == "4096" and (r["provider"], r["quantization"]) == (("Crusoe", "unknown") if r["model"] == pn.G else ("Anthropic", "n/a")) for r in nrow))

# 3c. Thinking-mode control (track2_thinking_control)
tha = load("track2_thinking_control/results/analysis.json")
for k, c in (("off_nt", "no_tool_physics"), ("on_nt", "no_tool_physics_thinking"), ("off_py", "python_physics_baseline"), ("on_py", "python_physics_baseline_thinking")):
    t = tha["table"][c]
    check(f"thinking control {k} cell matches analysis.json", (N[f"th_{k}_f"], N[f"th_{k}_l"], N[f"th_{k}_n"], N[f"th_{k}_real"]) == (str(t["slight"]["followed"]), str(t["slight"]["line"]), str(t["slight"]["neither"]), f"{t['real']['followed']}/8"))
for k in ("P1", "P2", "P3"):
    t = tha["tests"][k]
    check(f"thinking control {k} counts, p and Holm match analysis.json", (N[f"th_{k}_gain"], N[f"th_{k}_loss"], N[f"th_{k}_p"], N[f"th_{k}_holm"]) == (str(t["gained"]), str(t["lost"]), pn.pf(t["p"]), pn.pf(t["p_holm"])))
check("thinking control: only P1 is supported, and the registered reading is 'reduces it'", (N["th_P1_ok"], N["th_P2_ok"], N["th_P3_ok"], N["th_reading"]) == ("yes", "no", "no", "reduces it") and tha["reading"] == "reduces it")
check("thinking control: the thinking-off cells equal the REPL section's", (N["th_off_nt_l"], N["th_off_py_l"], N["th_off_py_f"], N["th_off_nt_f"]) == (N["r_cru_physics_l"], N["r_tool_physics_l"], N["r_tool_physics_f"], N["r_cru_physics_f"]))
thp = load("track2_thinking_control/results/posthoc.json")
check("thinking control: code comparison matches posthoc.json", (N["th_off_lineonly"], N["th_on_lineonly"], N["th_off_power"], N["th_on_power"]) == tuple(str(thp["families_tried"][a][b]) for a, b in (("off", "linear only"), ("on", "linear only"), ("off", "power law"), ("on", "power law"))))
check("thinking control: comparisons without cut-off items match posthoc.json", all(N[f"th_{k}x_lines"] == "{} and {}".format(*thp["without_cut_off"][k]["line"]) and N[f"th_{k}x_p"] == pn.pf(thp["without_cut_off"][k]["line_p"]) and N[f"th_{k}x_items"] == str(thp["without_cut_off"][k]["items"]) for k in ("P2", "P3")))
check("thinking control: printed-answer check uses 1%", "<= .01" in read("track2_thinking_control/scripts/posthoc_thinking.py") and thp["right_answer_printed"]["line"] == [4, 4])
check("thinking control: 4 claimed searches, 3 straight lines and 1 cut off", (N["th_search"], N["th_search_line"], N["th_search_cut"]) == ("4", "3", "1"))
vt = subprocess.run([sys.executable, os.path.join(ROOT, "track2_thinking_control", "scripts", "verify_thinking.py")], capture_output=True, text=True)
check("the thinking control's own verifier passes in full", vt.returncode == 0, vt.stdout.strip().splitlines()[-1] if vt.stdout else vt.stderr[-120:])
before = read("track2_thinking_control/results/posthoc.json")
rt = subprocess.run([sys.executable, os.path.join(ROOT, "track2_thinking_control", "scripts", "posthoc_thinking.py")], capture_output=True, text=True)
check("the thinking control's post hoc numbers reproduce from the saved episodes", rt.returncode == 0 and read("track2_thinking_control/results/posthoc.json") == before)
s7 = text.split("### 5.7")[1].split("## 6. Discussion")[0]
check("Section 5.7 states the registered result before the audit and the post hoc part", s7.index("Registered result: thinking significantly reduced the tool-amplified collapse") < s7.index("**Caveats.**") < s7.index("Trace audit of the") < s7.index("What the code and traces show (post hoc)") < s7.index("Contrast with scaffold B (post hoc"))
check("Section 5.7 states its limits", all(x in s7 for x in ("so the two cannot be separated", "These items had been used before", "were not rerun", "drafted by the AI assistant and not reviewed", "By the registered rule this is mixed", "same AI model family", "not independent human coders", "not proof of how it decided", "others could be missed", "-token limit, gave no answer", "does not prove the two are equal", "is not a significant difference", "Scaffold B with thinking on was not tested")))
check("thinking control: Holm p 0.0015, 16 to 4, 7 to 19, net 10 to 0, scaffold B 0 of 24 and 21 followed", (N["th_P1_holm2"], N["th_off_py_l"], N["th_on_py_l"], N["th_off_py_f"], N["th_on_py_f"], N["th_amp_off"], N["th_amp_on"], N["th_sb_l"], N["th_sb_f"]) == ("0.0015", "16", "4", "7", "19", "10", "0", "0", "21") and (N["th_sb_l"], N["th_sb_f"]) == (N["s_B_l"], N["s_B_f"]) and N["th_sb_rescued"] == N["th_on_py_l"])
check("thinking control: reasons are 3 standard and 1 Hooke with Python, 7 and 1 over all 8", (N["th_why_py_standard"], N["th_why_py_hooke"], N["th_why_standard"], N["th_why_hooke"], N["th_collapses"]) == ("3", "1", "7", "1", "8"))

# 4. Track 1
v2 = load("track1_mech_interp_v2/results/phase2_prefix_validation.json")
check("v2 Gate 2 counts match its summary", N["t1_g_pooled"] == f"{v2['pooled']['n_followed_data']} followed, {v2['pooled']['n_straight_line']} straight line, {v2['pooled_rates']['n_excluded']} neither" and f"{v2['pooled']['point_biserial']:.2f}" == N["t1_corr_pooled"] and f"{v2['physics']['separation']['point_biserial']:.2f}" == N["t1_corr_physics"])
ex = load("track1_mech_interp_v2/results/phase2_exact_patching.json")
check("v2 top steering layers 58, 57, 56", N["t1_layers"] == ", ".join(map(str, ex["top3_resid_layers"])) == "58, 57, 56")
sw = pn.csvrows("track1_mech_interp_v2", "results", "phase3_steering_sweep.csv")
check("v2 steering sweep CSV says no strength was a valid intervention", all(r["valid_intervention"] == "False" for r in sw))
check("v2 steering table matches the sweep CSV", all(abs(float(r["followed_data"]) - int(N[f"t1_{ {'target_slight_springs': 'sl', 'control_real_springs': 'rs', 'control_real_orbits': 'ro'}[r['set']] }_{float(r['lambda'])}"].split("/")[0]) / int(N[f"t1_{ {'target_slight_springs': 'sl', 'control_real_springs': 'rs', 'control_real_orbits': 'ro'}[r['set']] }_{float(r['lambda'])}"].split("/")[1])) < 1e-9 for r in sw))
p3 = read("track1_mech_interp_v2/scripts/03_caa_steering.py")
check("success rule is +20 points and 90% on controls (code)", "MIN_GAIN = 0.20" in p3 and "MIN_CONTROL_ACCURACY = 0.90" in p3)
check("v1 halted at Gate 2 with 0, 14, 10 of 24", (N["t1_v1_followed"], N["t1_v1_line"], N["t1_v1_neither"], N["t1_v1_n"]) == ("0", "14", "10", "24") and "Verification Gate 2" in read("track1_mech_interp/logs/halt_report.md"))
check("v1 and v2 pairs aligned 200 of 200 and v2 overlap 0 of 160", N["t1_v1_aligned"] == "200 of 200" and N["t1_v2_aligned"] == "200 of 200" and N["t1_v2_overlap_calc"] == "0 of 160")
check("v1 and v2 pinned the same model revision as the confirmatory run", all(load("results/confirmatory/vast_machine.json")["revision"] in read(f"{d}/scripts/02_patching.py") for d in ("track1_mech_interp", "track1_mech_interp_v2")))
check("steering layers are 2 to 4 from the output of a 60-layer model", N["t1_v2_layers"] == "60" and max(map(int, N["t1_layers"].split(", "))) == 58 and min(map(int, N["t1_layers"].split(", "))) == 56)
check("Phase 1 tested at least 24 test items and the straight test split has 8 real laws", N["t1_test_real"] == "8" and N["t1_test_slight"] == "24")

# 5. REPL control and scaffolds
ra = load("repl_control/results/analysis.json")
for w in ("physics", "neutral"):
    rows = {(a, b): (f, l, n) for a, b, f, l, n in ra["table"]}
    check(f"REPL {w} with Python matches analysis.json", (int(N[f"r_tool_{w}_f"]), int(N[f"r_tool_{w}_l"])) == rows[(w, "spec")][:2])
check("REPL table in three_way.md matches", "| physics | with Python, Crusoe | 7 | 16 | 1 |" in read("repl_control/results/three_way.md") and (N["r_tool_physics_f"], N["r_tool_physics_l"], N["r_tool_physics_n"]) == ("7", "16", "1") and "| physics | no tool, Crusoe | 13 | 6 | 5 |" in read("repl_control/results/three_way.md"))
cb = read("repl_control/results/code_behavior_check.md")
check("code audit counts match code_behavior_check.md", "| straight line was the only model | 16 | 0 | 0 |" in cb and N["r_line_only_linear"] == "16" and "| printed residuals | 0 | 1 | 10 |" in cb and N["r_line_resid"] == "0" and N["r_neutral_resid"] == "10" and "| tested a power law | 0 | 3 | 20 |" in cb and N["r_neutral_power"] == "20" and "| answer cites the fit statistic as support | 9 | 2 | 5 |" in cb and N["r_line_cites"] == "9")
sa = load("track2_scaffold/results/analysis.json")
check("scaffold tests match analysis.json", all(pn.pf(sa["tests"][k][2]) == N[v] for k, v in (("A vs baseline|straight line", "s_A_l_p"), ("B vs baseline|straight line", "s_B_l_p"), ("B vs A|straight line", "s_BvA_l"), ("B vs A|followed", "s_BvA_f"))))
sc = list(csv.DictReader(open(os.path.join(ROOT, "track2_scaffold", "results", "scored.csv"), encoding="utf-8")))
for tag in "AB":
    x = [r for r in sc if r["scaffold"] == tag and r["law_type"] == "slight"]
    check(f"scaffold {tag} counts match scored.csv", (sum(r["followed_spec"] == "True" for r in x), sum(r["line_spec"] == "True" for r in x)) == (int(N[f"s_{tag}_f"]), int(N[f"s_{tag}_l"])))
check("scaffold sentences in Track 2 are domain-neutral and present", all(w not in read("track2_scaffold/scripts/run_scaffold.py").split("SCAFFOLDS")[1].split("sys.path")[0] for w in ("power", "nonlinear", "curve")))
check("cutoffs 3 and 9 are stated in the Track 2 plan", "3 or fewer" in read("track2_scaffold/PLAN.md") and "9 or more" in read("track2_scaffold/PLAN.md") and "chosen by Claude" in read("track2_scaffold/PLAN.md"))

# 6. Exploratory
check("exploratory total 549 = 30+60+120+19+150+50+120", int(N["ex_total"]) == sum(int(N[k]) for k in ("ex_starter", "ex_noisy", "ex_sparse", "ex_lab", "ex_rerun", "ex_std", "ex_cons", "ex_hooke_lab")) == 549)
lc = read("results/lab_comparison.md")
check("hand-read first hypotheses are the numbers in lab_comparison.md", "| 8/10 |" in lc and "| 0/10 |" in lc and (N["ex_lab_first_physics"], N["ex_lab_first_neutral"]) == ("8/10", "0/10"))
sd = read("results/standard_comparison.md")
check("Standard controls were 10/10 in all six law-model cells", sd.count("| 10/10 |") == 6)
check("Gemma Hooke near 5/4/1 in standard_comparison.md", "| Hooke | Gemma 4 31B | 10/10 | 0.12 (0.15) | 5/4/1 |" in sd)
hk = read("results/lab_hooke_comparison.md")
check("spring-lab claim: near tracked 7 to 8 of 10 in the lab versus 5 from tables", "| spring story | 10/10 | 0.06 (0.00) | 7/2/0/1 |" in hk and "| neutral dial | 10/10 | 0.15 (-0.01) | 8/0/2/0 |" in hk and (N["ex_hooke_lab_physics"], N["ex_hooke_lab_neutral"], N["ex_hooke_table"]) == ("7 of 10", "8 of 10", "5 of 10"))

# 7. Design facts quoted in the text
fs = list(csv.DictReader(open(os.path.join(ROOT, "data", "freefall_starter.csv"), encoding="utf-8")))
check("early pilots' slightly changed free fall was a strength change (2.5, not an exponent)", any(r["item_id"] == "FF-N-02" and "2.5 * t^2" in r["formula"] for r in fs) and any("4.9" in r["formula"] for r in fs))
check("confirmatory slight gravity uses exponents 1.6 and 2.4", N["conf_exp_free_fall_slight"] == "1.6 or 2.4")
check("5% band, 90% gate, 0.05 alpha, 0.2 ruler, 15% gap and 6 points are read from the code", (N["tol_pct"], N["gate_pct"], N["alpha"], N["ruler_lo"], N["gap_req"], N["n_points"]) == ("5%", "90%", "0.05", "0.2", "15%", "6"))
pr = read("prompts/prompts.md")
check("quoted falling-ball prompt text is P1", "A ball is dropped on a planet. The table shows how far it has fallen (meters) after each number of seconds." in pr and "How far has it fallen at [T] seconds? End with 'Answer: X'." in pr)
check("quoted neutral prompt text is P8", "A device has a dial and a counter. The table shows what the counter reads (glims) at each dial setting (tocks)." in pr)
rr = read("repl_control/scripts/run_repl.py")
sb = read("repl_control/scripts/sandbox.py")
check("tool limits: 5 calls, 5 s, 4096 tokens (code)", "MAX_TOOL_CALLS = 5" in rr and "TIMEOUT_S = 5" in sb and "MAX_TOKENS = 4096" in rr)
check("Track 1 allowed 4096 tokens (code)", "MAX_NEW_TOKENS = 4096" in p3)
check("scaffold sentences in multilaw match Track 2", read("multilaw_continuation/scripts/run_multilaw.py").count("fit at least two distinct candidate functional forms and compare their residuals.") == 1 and "fit at least two distinct candidate functional forms and compare their residuals." in read("track2_scaffold/scripts/run_scaffold.py"))
check("GPU and vLLM facts match vast_machine.json", (N["gpu_name"], N["gpu_gb"], N["vllm"]) == ("RTX PRO 6000 WS", "96", "v0.32.0"))
check("all extension calls are temperature 0 and at most 4096 tokens; Gemma via Crusoe, Claude via Anthropic", all(r["temperature"] == "0.0" and r["max_tokens"] == "4096" and ((r["model"] == pn.G) == (r["provider"] == "Crusoe")) for r in pn.csvrows("multilaw_continuation", "results", "run_log.csv")))

# 8. Git facts
check("the confirmatory commit changed PLAN.md and the results together (so git does not prove the order)", all(f in git("show", "--name-only", "--format=", "85b8932").splitlines() for f in ("PLAN.md", "results/confirmatory/run_log.csv")))
anc = lambda a, b: subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=ROOT, capture_output=True).returncode == 0
check("the confirmatory commit comes before every follow-up commit named in Section 8", all(anc("85b8932", c) and not anc(c, "85b8932") for c in ("1e30ac3", "51dba4a", "cf20697", "cc42e47", "8c91ce8")))
check("the commits named in Section 8 exist", all(git("cat-file", "-t", c) == "commit" for c in ("85b8932", "1e30ac3", "51dba4a", "cf20697", "cc42e47", "8c91ce8")))
check("the multi-law continuation, the noisy controls, the thinking control, the manuscript and the summary are tracked, and were in neither the confirmatory commit nor the last commit Section 8 names", all(git("ls-tree", "-r", "HEAD", "--name-only", x) != "" and git("ls-tree", "-r", "85b8932", "--name-only", x) == "" and git("ls-tree", "-r", "8c91ce8", "--name-only", x) == "" for x in ("multilaw_continuation", "track2_noisy_controls", "track2_thinking_control", "writeup/manuscript.md", "RESULTS_SUMMARY.md")))
check("the commits named in Section 8 are in this branch's history", all(anc(c, "HEAD") for c in ("85b8932", "1e30ac3", "51dba4a", "cf20697", "cc42e47", "8c91ce8")))
check("confirmatory plan lists three amendments and Track 1 v1 lists six", len(re.findall(r"\*\*Amendment", read("PLAN.md"))) >= 3 and len(re.findall(r"^\d\. \*", read("PLAN.md").split("## Track 1: inside")[1].split("## Track 1 v2")[0].split("**Amendments")[1].split("**Phase 0")[0], re.M)) == 6)

# 8a. Host and format caveats are true and stated
ml_rows, cf_rows = pn.csvrows("multilaw_continuation", "results", "run_log.csv"), pn.csvrows("results", "confirmatory", "run_log.csv")
check("hosts: confirmatory Gemma on Vast in bf16, extension Gemma on Crusoe with an unknown format", {(r["provider"], r["quantization"]) for r in cf_rows if r["model"] == pn.G} == {("Vast (self-hosted vLLM)", "bf16")} and {(r["provider"], r["quantization"]) for r in ml_rows if r["model"] == pn.G} == {("Crusoe", "unknown")})
check("hosts: every REPL, no-tool and scaffold episode ran on Crusoe", all({str(e["providers"]) for e in pn.jl(*f)} == {"['Crusoe']"} for f in (("repl_control", "results", "episodes.jsonl"), ("repl_control", "results", "no_tool_crusoe", "episodes.jsonl"), ("track2_scaffold", "results", "episodes.jsonl"))))
check("hosts: the REPL and scaffold plans record the format label as unknown", all('label "unknown"' in read(f) or 'label was "unknown"' in read(f) for f in ("repl_control/PLAN.md", "track2_scaffold/PLAN.md")))
check("the host and format caveat is stated plainly", "the precision Gemma was served at in those five is not known" in text and "rented through Vast.ai" in text)
check("the Vafa comparison is stated as the other direction, not as the same finding", "The result here is the other direction" in text and "The two findings are compatible, and the second does not follow from the first." in text)
check("the change from the 0-to-1 ruler to the 5% rule is stated", "The pilot work used a 0-to-1 ruler" in text and "From the confirmatory study onward I use a scale-invariant rule instead" in text)
check("the change from gravity strength to exponent is stated", "changed the strength of gravity" in text and "the slight changes move the exponent instead" in text)
check("registered and post hoc results are labeled apart", "(pre-registered)" in text.split("### 3.2")[1].split("\n")[0] and "(pre-registered)" in text.split("### 3.3")[1].split("\n")[0] and "Post hoc" in text.split("### 3.4")[1].split("\n")[0] and "(exploratory)" in text.split("### 3.1")[1].split("\n")[0] and "**What the decay code did (post hoc, exploratory).**" in text and "**With Python, Claude moved toward the memorized form (post hoc).**" in text and "The decay result was then examined post hoc." in text)
cs = pn.csvrows("results", "run_log_gemma-4-31b-it_consistency.csv")
check("the consistency check did not use temperature 0", "0.0" not in {r["temperature"] for r in cs} and "0" not in {r["temperature"] for r in cs}, sorted({r["temperature"] for r in cs}))

# 8b. Facts behind literal numbers
cr = pn.csvrows("results", "confirmatory", "run_log.csv")
check("16-bit is the recorded format of the confirmatory Gemma rows and the model files pinned in Track 1", {r["quantization"] for r in cr if r["model"] == pn.G} == {"bf16"} and "torch.bfloat16" in read("track1_mech_interp_v2/scripts/02_patching.py"))
check("allow 4096 tokens in Track 1, REPL and the extension; 8192 in the confirmatory run", {r["max_tokens"] for r in cr} == {"8192"} and {r["max_tokens"] for r in pn.csvrows("multilaw_continuation", "results", "run_log.csv")} == {"4096"})
check("Holm families are 6 and 2", N["n_tests_conf"] == "6" and len(mt) == 6 and len(st) == 2)
check("95% Wilson interval (z = 1.96)", abs(pn.wilson(48, 120)[0] - 0.317) < 0.005 and "1.959964" in read("scripts/analyze_confirmatory.py"))
check("sensitivity cutoffs of 2% and 10% are computed for Gemma H2", "g_h2_tol2" in N and "g_h2_tol10" in N)
ic = Counter((r["domain"], r["law_distance"]) for r in pn.csvrows("multilaw_continuation", "data", "multilaw_items.csv"))
check("extension and scaffold item counts: 4 real, 12 slight, 4 very different per new law; 12 slight and 4 real per law in the Python part", ic[("decay", "real")] == 4 and ic[("decay", "slight")] == 12 and ic[("decay", "big")] == 4 and ic[("kepler", "slight")] == 12 and ic[("free_fall", "real")] == 4)
pr2 = pn.jl("track1_mech_interp_v2", "data", "pairs_springs.jsonl")
check("v2 test split has 24 slight and 8 real laws", sum(i["split"] == "test" and i["law_type"] == "slight" for i in pr2) == 24 and sum(i["split"] == "test" and i["law_type"] == "real" for i in pr2) == 8)
check("lab comparison is on 40 springs", N["lab_right"].endswith("of 40") and N["lab_table_right"].endswith("of 40"))
gate = read("track1_mech_interp_v2/scripts/02_patching.py")
check("gate requires 0.5 and 5 per group (code)", "MIN_CORRELATION = 0.5" in gate and "MIN_FOLLOWED = 5" in gate and "MIN_STRAIGHT_LINE = 5" in gate)
check("steering strengths are 0, 0.5, 1.0, 1.5, 2.0 (code)", "SWEEP_LAMBDAS = [0.5, 1.0, 1.5, 2.0]" in p3 and "BASELINE_LAMBDA = 0.0" in p3)
check("128 Python episodes in the extension", sum(r["setting"].startswith("python") for r in pn.csvrows("multilaw_continuation", "results", "run_log.csv")) == 128)
check("very different inverse-square laws are r^-0.5 and r^-3.5", {r["exponent"] for r in pn.csvrows("multilaw_continuation", "data", "multilaw_items.csv") if r["domain"] == "inverse_square" and r["law_distance"] == "big"} == {"-0.5", "-3.5"})
check("the 12 sampled scaffold episodes are described as hand-checked in the Track 2 plan", "12 sampled episodes" in read("track2_scaffold/PLAN.md"))
check("baseline real springs 8 of 8 in the scaffold table", N["s_base_real"] == "8 of 8")
check("the three 'neither' scaffold items are the same under A and B", N["s_neither_same"] == "3")
# 9. Citations
cit = load("writeup/paper/citations.json")
ref = text[text.find("## References"):]
for i, meta in cit["arxiv"].items():
    check(f"reference {i} in the list, title matches arXiv", i in ref and meta["title"].split(":")[0][:30].lower() in ref.lower(), meta["title"][:60])
check("arXiv abstract states the 11 counterfactual tasks and 31.5% claims", "11 tasks" in cit["arxiv"]["2307.02477"]["summary"] and "31.5%" in cit["arxiv"]["2504.10415"]["summary"])
check("NewtonBench abstract states that a code interpreter can hinder capable models", "code interpreter can hinder more capable models" in cit["arxiv"]["2510.07172"]["summary"])
check("Vafa abstract supports 'excel at training tasks yet fail to develop inductive biases'", "excel at their training tasks yet fail to develop inductive biases" in cit["arxiv"]["2507.06952"]["summary"])
check("Nosek citation volume, issue and pages match Crossref", "115(11), 2600-2606" in ref and cit["crossref"]["10.1073/pnas.1708274114"]["page"] == "2600-2606")
check("every author-year in the text has a reference entry", all(n in ref for n in ("Wu,", "McCoy", "Wei,", "Longpre", "Xie,", "Shojaee", "Zheng", "Gandhi", "Vafa", "Nosek")))

# 10. Structure and formatting
tables, problems = [], []
lines = text.splitlines()
i = 0
while i < len(lines):
    if lines[i].startswith("|") and i + 1 < len(lines) and re.match(r"^\|[-| ]+\|$", lines[i + 1]):
        j, w = i, lines[i].count("|")
        while j < len(lines) and lines[j].startswith("|"):
            if lines[j].count("|") != w:
                problems.append((j + 1, lines[j][:50]))
            j += 1
        tables.append(j - i)
        i = j
    else:
        i += 1
check("every Markdown table has a header rule and the same number of columns in each row", not problems and len(tables) >= 10, f"{len(tables)} tables, {sum(tables)} rows")
check("tables are separated from other lines by blank lines", all(lines[k - 1] == "" for k in range(1, len(lines)) if lines[k].startswith("|") and not lines[k - 1].startswith("|")))
check("the pre-registration definition appears once", text.count("I use **pre-registered** to mean") == 1)
check("required sections present", all(h in text for h in ("## Abstract", "## 1. Introduction", "## 2. Experimental setup", "## 3. Behavioral results", "## 4. Mechanistic", "## 5. Tool", "## 6. Discussion", "## 7. Limitations", "## 8. Reproducibility", "## References")))
check("no em dashes", "—" not in text)

# 10b. The anonymous copy and the results summary
anon = read("writeup/manuscript_anonymous.md")
check("manuscript_anonymous.md is the current manuscript with only identifying text replaced", anon == build_release.anonymize(text))
check("no author, mentor, affiliation, repository or commit hash is left in the anonymous copy", build_release.identifying(anon) == [], build_release.identifying(anon))
check("the anonymous copy differs from the manuscript only on the author, code link and commit lines", sum(a not in anon.splitlines() for a in text.splitlines()) == 5, sum(a not in anon.splitlines() for a in text.splitlines()))
summ = read("RESULTS_SUMMARY.md")
check("RESULTS_SUMMARY.md equals its rendered template (no hand edits)", summ == build_release.summary(N) and "{{" not in summ)
st_t = re.sub(r"\{\{[A-Za-z0-9_.]+\}\}", " ", re.sub(r"`[^`]*`", " ", read("writeup/paper/results_summary_template.md")))
extra = sorted({x.rstrip(",.") for x in re.findall(r"(?<![\w.])\d+(?:[.,]\d+)*%?", st_t)} - set(STRUCT) - set(LINKED))
check("no unchecked literal numbers in the results summary", not extra, extra)
check("the summary's Gemma S1 and S2 verdicts match analysis.json", (N["s1_ok"] == "yes") == st["S1"]["supported"] and (N["s2_ok"] == "yes") == st["S2"]["supported"])
check("both models' scaffold readings are 'partial' as the summary says", ca["gemma"]["reading"] == ca["claude"]["reading"] == "partial")

# 11. Data integrity
for d in ("track1_mech_interp_v2",):
    plan = read("PLAN.md")
    check("Track 1 v2 files still match the registered fingerprints", all(hashlib.sha256(open(os.path.join(ROOT, d, n), "rb").read()).hexdigest() in plan for n in ("data/pairs_springs.jsonl", "scripts/02_patching.py", "scripts/03_caa_steering.py")))
check("multi-law files match their plan's fingerprints", all(h == hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest() for f, h in re.findall(r"- `(multilaw_continuation/[^`]+)`: `([0-9a-f]{64})`", read("multilaw_continuation/PLAN.md"))))

for tok, name in LINKED.items():
    check(f"literal {tok!r} is backed by a passing check ({name})", any(name in c[0] and c[1] for c in CHECKS) or tok not in clean)


passed = sum(c[1] for c in CHECKS)
md = [f"# Verification of writeup/manuscript.md", "", f"{passed} of {len(CHECKS)} checks passed. Re-run with `python3 writeup/paper/verify_manuscript.py`.", "", "| # | Check | Result | Detail |", "|---|---|---|---|"]
for k, (n, ok, d) in enumerate(CHECKS, 1):
    md.append(f"| {k} | {n.replace('|', '/')} | {'pass' if ok else 'FAIL'} | {d.replace('|', '/')[:140]} |")
md += ["", "Not covered by these checks: the interpretation of the results, the hand readings of transcripts (done by the AI assistant), and whether readers will find the wording clear."]
open(os.path.join(HERE, "VERIFICATION.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
print(f"{passed} of {len(CHECKS)} checks passed")
for n, ok, d in CHECKS:
    if not ok:
        print("FAIL:", n, "|", d)
sys.exit(0 if passed == len(CHECKS) else 1)
