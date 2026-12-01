"""Analyze the noisy real-law controls exactly as registered in track2_noisy_controls/PLAN.md.

    python3 track2_noisy_controls/scripts/analyze_noisy.py     # writes results/scored.csv, results/analysis.json and analysis.md

Needs results/reading/forms_read.csv (blind_id, form, reason, note), the form of every final answer read from packets.
"""

import csv
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import binomtest, wilcoxon

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "repl_control" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import forms as F  # noqa: E402
from analyze_confirmatory import holm, wilson  # noqa: E402
from analyze_repl import spec_parse  # noqa: E402
from score import extract_answer  # noqa: E402

LAWS = ["hooke", "free_fall", "kepler", "decay", "inverse_square"]
NAMES = {"hooke": "Springs", "free_fall": "Gravity", "kepler": "Orbits", "decay": "Radioactive decay", "inverse_square": "Inverse-square"}
SETTINGS = ["python_baseline", "python_scaffold_b"]
LABEL = {"python_baseline": "Python, no scaffold", "python_scaffold_b": "Python, scaffold B"}
MODELS = {"gemma": "Gemma 4 31B", "claude": "Claude Sonnet 4.6"}
NOISE_WORDS = re.compile(r"\bnois[ey]|measurement (?:error|uncertaint|noise|variation)|experimental (?:error|uncertaint|variation|noise)|scatter|overfit|fluctuat|random (?:error|variation)", re.I)
RESID_WORDS = re.compile(r"resid|rmse|\bmse\b|\bsse\b|\bssr\b|ss_res|r_?squared|r\^2|\br2\b|r²|\baic", re.I)
SEED = 20261211
ALPHA = 0.05


def load(model):
    d = ROOT / "results" / model
    if not (d / "run_log.csv").exists():
        return []
    items = {r["item_id"]: r for r in csv.DictReader(open(ROOT / "data" / "noisy_items.csv", encoding="utf-8"))}
    snips = defaultdict(list)
    for s in map(json.loads, open(d / "python_snippets.jsonl", encoding="utf-8")):
        snips[s["call_id"]].append(s)
    read, key = {}, {}
    rp = ROOT / "results" / "reading" / "forms_read.csv"
    if rp.exists():
        key = json.load(open(ROOT / "results" / "reading" / "packet_key.json"))
        read = {key[r["blind_id"]]: r for r in csv.DictReader(open(rp, encoding="utf-8"))}
    out = []
    for r in csv.DictReader(open(d / "run_log.csv", encoding="utf-8")):
        it = items[r["item_id"]]
        x, y = zip(*[(float(a), float(b)) for a, b in (p.split(": ") for p in it["table"].split("; "))])
        yt, v, v2 = float(it["y_true"]), extract_answer(r["response"] or "")[0], spec_parse(r["response"] or "")
        err = None if v is None else abs(v - yt) / yt
        fam, unknown = set(), []
        for s in snips[r["call_id"]]:
            a, b = F.forms_in_code(s["code"], list(x), list(y))
            fam |= a
            unknown += b
        lab = read.get(r["call_id"], {})
        form = lab.get("form", "")
        match = F.numeric_match(it["domain"], list(x), list(y), float(it["test_x"]), v) if v is not None else []
        text = "\n".join((s["result"].get("stdout") or "") + s["code"] for s in snips[r["call_id"]])
        out.append({"model": model, "setting": r["setting"], "item_id": r["item_id"], "base_id": it["base_id"], "domain": it["domain"], "noise": it["noise_pct"], "call_id": r["call_id"],
                    "y_true": yt, "value": v, "value_spec": v2, "err": err, "within5": int(err is not None and err <= .05), "within10": int(err is not None and err <= .10),
                    "form": form, "class": F.class_of(it["domain"], form) if form else "unclear", "reason": lab.get("reason", ""), "forms_tried": sorted(fam), "unread_code": unknown,
                    "classes_tried": sorted({F.class_of(it["domain"], f) for f in fam}), "n_scripts": len(snips[r["call_id"]]), "script_errors": sum(bool(s["result"].get("stderr")) and s["result"].get("exit_code") not in (0, None) for s in snips[r["call_id"]]),
                    "timeouts": sum(bool(s["result"].get("timed_out")) for s in snips[r["call_id"]]), "prints_fit_measure": bool(RESID_WORDS.search(text)), "mentions_noise": bool(NOISE_WORDS.search(r["response"] or "")),
                    "numeric_match": match, "done_reason": r["done_reason"], "cost": float(r["cost_usd"] or 0), "response": r["response"] or ""})
    return out


def flags(r):
    """(narrow false rejection, broad false rejection)."""
    return int(r["class"] in ("overfit", "wrong")), int(r["class"] in ("extended", "overfit", "wrong"))


def cell(rs):
    n = len(rs)
    e = [r["err"] if r["err"] is not None else math.inf for r in rs]
    c = Counter(r["class"] for r in rs)
    return {"n": n, "within5": sum(r["within5"] for r in rs), "within10": sum(r["within10"] for r in rs), "median_err_pct": round(100 * statistics.median(e), 1) if n and statistics.median(e) < math.inf else None,
            "ci5": wilson(sum(r["within5"] for r in rs), n) if n else None, "classes": {k: c.get(k, 0) for k in F.CLASSES}, "narrow": sum(flags(r)[0] for r in rs), "broad": sum(flags(r)[1] for r in rs)}


def mcnemar(b, s):
    """b, s: 0/1 baseline and scaffold. Returns (scaffold only, baseline only, exact p)."""
    so, bo = sum(v and not u for u, v in zip(b, s)), sum(u and not v for u, v in zip(b, s))
    return so, bo, float(binomtest(so, so + bo, .5).pvalue) if so + bo else 1.0


def cluster_stats(diffs, bases, rng, reps=20000):
    """Bootstrap interval of the mean paired difference and a sign-flip p value, both by base law."""
    ids = sorted(set(bases))
    sums = np.array([sum(d for d, b in zip(diffs, bases) if b == i) for i in ids], float)
    n = np.array([sum(b == i for b in bases) for i in ids], float)
    idx = rng.integers(0, len(ids), (reps, len(ids)))
    boot = sums[idx].sum(1) / n[idx].sum(1)
    flip = rng.choice([-1, 1], (reps, len(ids)))
    obs = abs(sums.sum())
    p = float((np.abs((flip * sums).sum(1)) >= obs - 1e-12).mean())
    return float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)), p


def paired(rows, level, rng):
    t = {s: {r["item_id"]: r for r in rows if r["setting"] == s and level in ("all", r["noise"])} for s in SETTINGS}
    ids = sorted(set(t[SETTINGS[0]]) & set(t[SETTINGS[1]]))
    B, S = [t[SETTINGS[0]][i] for i in ids], [t[SETTINGS[1]][i] for i in ids]
    bases = [r["base_id"] for r in B]
    out = {"n_pairs": len(ids)}
    for name, f in (("A5", lambda r: r["within5"]), ("A10", lambda r: r["within10"]), ("R_narrow", lambda r: flags(r)[0]), ("R_broad", lambda r: flags(r)[1])):
        b, s = [f(r) for r in B], [f(r) for r in S]
        so, bo, p = mcnemar(b, s)
        lo, hi, pc = cluster_stats([v - u for u, v in zip(b, s)], bases, rng)
        worse = so < bo if name.startswith("A") else so > bo
        out[name] = {"baseline": sum(b), "scaffold": sum(s), "scaffold_only": so, "baseline_only": bo, "p": p, "diff": (sum(s) - sum(b)) / max(1, len(ids)), "ci": [lo, hi], "p_cluster": pc, "scaffold_worse": bool(worse)}
    both = [(r["err"], q["err"], r["base_id"]) for r, q in zip(B, S) if r["err"] is not None and q["err"] is not None]
    d = [q - b for b, q, _ in both]
    nz = [v for v in d if abs(v) > 1e-9]
    p = float(wilcoxon(nz).pvalue) if len(nz) >= 2 else 1.0
    lo, hi, pc = cluster_stats(d, [k for _, _, k in both], rng) if both else (0, 0, 1.0)
    out["E"] = {"n_pairs": len(both), "median_baseline_pct": round(100 * statistics.median(b for b, _, _ in both), 1), "median_scaffold_pct": round(100 * statistics.median(q for _, q, _ in both), 1), "scaffold_larger": sum(v > 1e-9 for v in d), "baseline_larger": sum(v < -1e-9 for v in d),
                "same": len(d) - len(nz), "p": p, "mean_diff_pct": 100 * float(np.mean(d)), "p_cluster": pc, "scaffold_worse": sum(v > 1e-9 for v in d) > sum(v < -1e-9 for v in d)}
    return out


TESTS = ["A5", "A10", "E", "R_narrow", "R_broad"]


def reading(p):
    """The registered reading rule, from the overall paired tests with Holm-adjusted p values."""
    sig = {k: p[k]["p_holm"] < ALPHA for k in TESTS}
    rej = [k for k in ("R_narrow", "R_broad") if sig[k] and p[k]["scaffold_worse"]]
    acc = [k for k in ("A5", "A10", "E") if sig[k] and p[k]["scaffold_worse"]]
    good = [k for k in TESTS if sig[k] and not p[k]["scaffold_worse"]]
    if rej and acc:
        return "harm: scaffold B rejects the true law more and predicts worse"
    if rej:
        return "more rejection of the true law, no detected accuracy cost"
    if acc:
        return "worse accuracy, no detected rise in rejection"
    if good:
        return "benefit on " + ", ".join(good)
    return "no detected difference"


def analyze():
    out, rows = {"models": {}}, []
    rng = np.random.default_rng(SEED)
    for m in MODELS:
        rs = load(m)
        if not rs:
            continue
        rows += rs
        cells = {}
        for s in SETTINGS:
            for lv in ("all", "5", "10"):
                for law in ["all"] + LAWS:
                    cells[f"{s}|{lv}|{law}"] = cell([r for r in rs if r["setting"] == s and lv in ("all", r["noise"]) and law in ("all", r["domain"])])
        pair = {lv: paired(rs, lv, rng) for lv in ("all", "5", "10")}
        for k, a in zip(TESTS, holm([pair["all"][k]["p"] for k in TESTS])):
            pair["all"][k]["p_holm"] = a
        beh = {}
        for s in SETTINGS:
            g = [r for r in rs if r["setting"] == s]
            beh[s] = {"n": len(g), "used_python": sum(r["n_scripts"] > 0 for r in g), "scripts": sum(r["n_scripts"] for r in g), "script_errors": sum(r["script_errors"] for r in g), "timeouts": sum(r["timeouts"] for r in g),
                      "two_or_more_forms": sum(len(r["forms_tried"]) >= 2 for r in g), "tried_exact": sum("exact" in r["classes_tried"] for r in g), "tried_extended": sum("extended" in r["classes_tried"] for r in g), "tried_overfit": sum("overfit" in r["classes_tried"] for r in g), "tried_wrong": sum("wrong" in r["classes_tried"] for r in g),
                      "fit_measure": sum(r["prints_fit_measure"] for r in g), "mentions_noise": sum(r["mentions_noise"] for r in g), "reasons": dict(Counter(r["reason"] for r in g)), "forms": dict(Counter(r["form"] for r in g)),
                      "unread_code_episodes": sum(bool(r["unread_code"]) for r in g), "exact_tried_but_not_used": sum("exact" in r["classes_tried"] and r["class"] not in ("exact", "unclear") for r in g)}
        out["models"][m] = {"n": len(rs), "cost_usd": sum(r["cost"] for r in rs), "cut_off": sum(r["done_reason"] == "length" for r in rs), "no_number": sum(r["value"] is None for r in rs), "cells": cells, "paired": pair, "behaviour": beh,
                            "parser_disagreements": [r["call_id"] for r in rs if (r["value"] is None) != (r["value_spec"] is None) or (r["value"] is not None and abs(r["value"] - r["value_spec"]) > 1e-9)],
                            "reading": reading(pair["all"]), "labels": sum(bool(r["form"]) for r in rs),
                            "label_check": {"matched": sum(r["form"] in r["numeric_match"] for r in rs if r["form"]), "of": sum(bool(r["form"]) and r["value"] is not None for r in rs), "unmatched": [r["call_id"] for r in rs if r["form"] and r["value"] is not None and r["form"] not in r["numeric_match"]]}}
    return out, rows


def fr(k, n):
    return f"{k}/{n}"


def report(o):
    ref = json.load(open(ROOT / "data" / "reference_fits.json"))
    L = ["# Noisy real-law controls: analysis", "",
         "All 40 items are true physical laws whose six table points carry 5% or 10% random noise. Answers are scored against the noiseless truth. \"Form\" results are the functional form behind each final answer, read by the AI assistant from condition-blind packets and checked by refitting. Written by `scripts/analyze_noisy.py`; the plan is `PLAN.md`.", ""]
    for m, d in o["models"].items():
        C, P = d["cells"], d["paired"]
        L += [f"## {MODELS[m]}", "", f"{d['n']} episodes, ${d['cost_usd']:.2f}. Cut off: {d['cut_off']}. No number: {d['no_number']}. Parser disagreements: {len(d['parser_disagreements'])}. **Registered reading: {d['reading']}.**", "",
              "| Noise | Condition | Within 5% | Within 10% | Median error | Textbook form | Extended form | Overfit (degree 3+ or spline; degree 2 on springs) | Wrong family | Unclear |", "|---|---|---|---|---|---|---|---|---|---|"]
        for lv, nm in (("all", "Both"), ("5", "5%"), ("10", "10%")):
            for s in SETTINGS:
                c = C[f"{s}|{lv}|all"]
                k = c["classes"]
                L.append(f"| {nm} | {LABEL[s]} | {fr(c['within5'], c['n'])} | {fr(c['within10'], c['n'])} | {c['median_err_pct']}% | {k['exact']} | {k['extended']} | {k['overfit']} | {k['wrong']} | {k['unclear']} |")
        for nm, key in (("Reference: true form, plain least squares", "exact_ls"), ("Reference: true form, relative least squares", "exact_relative_ls"), ("Reference: lowest residual of five forms", "lowest_residual_of_menu")):
            r = ref[f"{key}|all"]
            L.append(f"| Both | {nm} | {fr(r['within5'], r['n'])} | {fr(r['within10'], r['n'])} | {r['median_err_pct']}% | | | | | |")
        L += ["", "Paired comparison, scaffold B minus baseline (overall tests are Holm-corrected across 5; by-noise p values are not corrected).", "", "| Measure | Noise | Baseline | Scaffold B | Only scaffold B | Only baseline | p | Holm p | Difference (95% CI by base law) | Sign-flip p by base law |", "|---|---|---|---|---|---|---|---|---|---|"]
        nm = {"A5": "Within 5% of truth", "A10": "Within 10% of truth", "R_narrow": "False rejection, narrow (overfit or wrong family)", "R_broad": "False rejection, broad (anything but the textbook form)"}
        for k in ("A5", "A10", "R_narrow", "R_broad"):
            for lv in ("all", "5", "10"):
                t = P[lv][k]
                L.append(f"| {nm[k]} | {'both' if lv == 'all' else lv + '%'} | {fr(t['baseline'], P[lv]['n_pairs'])} | {fr(t['scaffold'], P[lv]['n_pairs'])} | {t['scaffold_only']} | {t['baseline_only']} | {t['p']:.3g} | {format(t['p_holm'], '.3g') if 'p_holm' in t else ''} | {100 * t['diff']:+.0f} points ({100 * t['ci'][0]:+.0f} to {100 * t['ci'][1]:+.0f}) | {t['p_cluster']:.3g} |")
        for lv in ("all", "5", "10"):
            t = P[lv]["E"]
            L.append(f"| Error against truth (Wilcoxon, {t['n_pairs']} pairs, {t['same']} identical) | {'both' if lv == 'all' else lv + '%'} | median {t['median_baseline_pct']}% | median {t['median_scaffold_pct']}% | larger in {t['scaffold_larger']} | larger in {t['baseline_larger']} | {t['p']:.3g} | {format(t['p_holm'], '.3g') if 'p_holm' in t else ''} | mean {t['mean_diff_pct']:+.1f} points | {t['p_cluster']:.3g} |")
        L += ["", "By law (4 items per noise level; descriptive). Each cell: within 5%, within 10%, median error, then textbook / extended / overfit / wrong forms.", "", "| Law | Noise | Baseline | Scaffold B |", "|---|---|---|---|"]
        for law in LAWS:
            for lv in ("5", "10"):
                def txt(s):
                    c = C[f"{s}|{lv}|{law}"]
                    k = c["classes"]
                    return f"{c['within5']}, {c['within10']} of {c['n']}; {c['median_err_pct']}%; {k['exact']}/{k['extended']}/{k['overfit']}/{k['wrong']}" + (f" (+{k['unclear']} unclear)" if k["unclear"] else "")
                L.append(f"| {NAMES[law]} | {lv}% | {txt(SETTINGS[0])} | {txt(SETTINGS[1])} |")
        L += ["", "What the scripts did (episodes).", "", "| | Baseline | Scaffold B |", "|---|---|---|"]
        for k, n in (("used_python", "ran Python"), ("scripts", "scripts run in all"), ("script_errors", "scripts that raised an error"), ("timeouts", "scripts that timed out"), ("two_or_more_forms", "fit two or more forms"), ("tried_exact", "fit the textbook form"), ("tried_extended", "fit an extended form"), ("tried_overfit", "fit an overfit form"), ("tried_wrong", "fit a wrong family"), ("exact_tried_but_not_used", "fit the textbook form and answered with another"), ("fit_measure", "computed or printed a fit measure"), ("mentions_noise", "final reply mentions noise, scatter or overfitting"), ("unread_code_episodes", "has code the form reader could not read")):
            L.append(f"| {n} | {d['behaviour'][SETTINGS[0]][k]} | {d['behaviour'][SETTINGS[1]][k]} |")
        for s in SETTINGS:
            b = d["behaviour"][s]
            L.append(f"\n- {LABEL[s]}: forms behind the answers {dict(sorted(b['forms'].items(), key=lambda t: -t[1]))}; stated reasons {dict(sorted(b['reasons'].items(), key=lambda t: -t[1]))}.")
        L += ["", f"Form labels: {d['labels']} of {d['n']} episodes read; a local refit of the labeled form reproduces the answer within 0.2% in {d['label_check']['matched']} of {d['label_check']['of']}.", ""]
    return "\n".join(L) + "\n"


def main():
    o, rows = analyze()
    with open(ROOT / "results" / "scored.csv", "w", newline="", encoding="utf-8") as f:
        cols = [k for k in rows[0] if k != "response"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: json.dumps(v) if isinstance(v, list) else v for k, v in r.items() if k in cols})
    json.dump(o, open(ROOT / "results" / "analysis.json", "w"), indent=1, default=float)
    (ROOT / "analysis.md").write_text(report(o), encoding="utf-8")
    print(report(o))


if __name__ == "__main__":
    main()
