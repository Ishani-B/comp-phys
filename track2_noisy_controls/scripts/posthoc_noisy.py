"""Post hoc, exploratory reading of the noisy real-law controls. Nothing here was registered. Prints and writes results/posthoc.json."""

import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_noisy as an  # noqa: E402
import forms as F  # noqa: E402
import reference_fits as rf  # noqa: E402

ITEMS = {r["item_id"]: r for r in csv.DictReader(open(ROOT / "data" / "noisy_items.csv", encoding="utf-8"))}
B, S = an.SETTINGS
AMBIGUOUS = {"B043": "power", "B055": "power_fixed:1.5", "B089": "power_fixed:1.5", "B124": "poly2"}


def fits(i):
    it = ITEMS[i]
    x, y = rf.table(it)
    return F.refits(it["domain"], x, y, float(it["test_x"]))


FITS = {i: fits(i) for i in ITEMS}


def method(r):
    """Local fitting methods of the labeled form that reproduce the answer within 0.2%."""
    pred, _ = FITS[r["item_id"]]
    return sorted(m for (f, m), v in pred.items() if f == r["form"] and v and r["value"] is not None and abs(r["value"] / v - 1) <= .002)


def clean(forms, domain):
    """Drop the form reader's false tag (the x*y product inside a hand-written regression on springs)."""
    return {f for f in forms if not (domain == "hooke" and f == "power_fixed:-1") and not (domain == "free_fall" and f == "power_fixed:1")}


def law_form(domain):
    return "linear" if domain == "hooke" else rf.EXACT[domain]


def pairs(rows):
    t = {s: {r["item_id"]: r for r in rows if r["setting"] == s} for s in an.SETTINGS}
    return [(t[B][i], t[S][i]) for i in sorted(set(t[B]) & set(t[S]))]


def transitions(rows):
    out = defaultdict(lambda: {"n": 0, "lost5": 0, "gained5": 0, "lost10": 0, "gained10": 0, "diff": []})
    for b, s in pairs(rows):
        if b["form"] == s["form"]:
            k = "same form, same answer" if abs(b["value"] / s["value"] - 1) <= .002 else "same form, different answer"
        else:
            k = f"{b['class']} to {s['class']}"
        o = out[k]
        o["n"] += 1
        o["lost5"] += b["within5"] and not s["within5"]
        o["gained5"] += s["within5"] and not b["within5"]
        o["lost10"] += b["within10"] and not s["within10"]
        o["gained10"] += s["within10"] and not b["within10"]
        o["diff"].append(100 * (s["err"] - b["err"]))
    return {k: {**v, "mean_error_change": round(statistics.mean(v["diff"]), 1), "diff": None} for k, v in out.items()}


def competition(rows, setting):
    """Episodes in which an overfit or wrong form was fit and had a lower residual than the law's form: was it adopted?"""
    out = {"n": 0, "rival_fit": 0, "rival_lower": 0, "adopted": 0, "nested_lower": 0, "nested_adopted": 0, "kept_reasons": Counter(), "kept_class": Counter()}
    by_law = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["setting"] != setting:
            continue
        out["n"] += 1
        _, sse = FITS[r["item_id"]]
        d, tried = r["domain"], clean(r["forms_tried"], r["domain"])
        base = sse[law_form(d)][0]
        rivals = [f for f in tried if F.class_of(d, f) in ("overfit", "wrong") and f in sse]
        lower = [f for f in rivals if sse[f][0] < base * (1 - 1e-9)]
        out["rival_fit"] += bool(rivals)
        if lower:
            out["rival_lower"] += 1
            by_law[d][0] += 1
            if r["class"] in ("overfit", "wrong"):
                out["adopted"] += 1
                by_law[d][1] += 1
            else:
                out["kept_reasons"][r["reason"]] += 1
                out["kept_class"][r["class"]] += 1
        nested = [f for f in tried if F.class_of(d, f) == "extended" and f != law_form(d) and f in sse and sse[f][0] < base * (1 - 1e-9)]
        if nested:
            out["nested_lower"] += 1
            out["nested_adopted"] += r["class"] == "extended" and r["form"] != law_form(d)
    out["by_law"] = {k: v for k, v in by_law.items()}
    return out


def pooled(all_rows):
    out = {}
    P = [(b, s) for m in all_rows for b, s in pairs(all_rows[m])]
    rng = np.random.default_rng(an.SEED)
    for nm, f in (("A5", lambda r: r["within5"]), ("A10", lambda r: r["within10"]), ("R_narrow", lambda r: an.flags(r)[0]), ("R_broad", lambda r: an.flags(r)[1])):
        u, v = [f(b) for b, _ in P], [f(s) for _, s in P]
        so, bo, p = an.mcnemar(u, v)
        lo, hi, pc = an.cluster_stats([y - x for x, y in zip(u, v)], [b["base_id"] for b, _ in P], rng)
        out[nm] = {"pairs": len(P), "baseline": sum(u), "scaffold": sum(v), "scaffold_only": so, "baseline_only": bo, "p": p, "p_by_base_law": pc, "ci_points": [100 * lo, 100 * hi]}
    d = [s["err"] - b["err"] for b, s in P]
    _, _, pc = an.cluster_stats(d, [b["base_id"] for b, _ in P], rng)
    out["E"] = {"larger": sum(x > 1e-9 for x in d), "smaller": sum(x < -1e-9 for x in d), "p": float(wilcoxon([x for x in d if abs(x) > 1e-9]).pvalue), "p_by_base_law": pc, "mean_diff": 100 * float(np.mean(d))}
    return out


def sensitivity(all_rows):
    """Relabel the four ambiguous replies with their other reading, all at once."""
    key = json.load(open(ROOT / "results" / "reading" / "packet_key.json"))
    alt = {key[b]: f for b, f in AMBIGUOUS.items()}
    out = {}
    for m, rows in all_rows.items():
        rs = [{**r, "form": alt.get(r["call_id"], r["form"]), "class": F.class_of(r["domain"], alt.get(r["call_id"], r["form"]))} for r in rows]
        p = an.paired(rs, "all", np.random.default_rng(an.SEED))
        for k, a in zip(an.TESTS, an.holm([p[k]["p"] for k in an.TESTS])):
            p[k]["p_holm"] = a
        out[m] = {"reading": an.reading(p), **{k: [p[k]["baseline"], p[k]["scaffold"], round(p[k]["p"], 3)] for k in ("R_narrow", "R_broad")}}
    return out


def main():
    rows = {m: an.load(m) for m in an.MODELS}
    rows = {m: r for m, r in rows.items() if r}
    o = {"models": {}, "pooled": pooled(rows), "ambiguous_labels_flipped": sensitivity(rows)}
    claude_ids = {b["item_id"] for b, _ in pairs(rows["claude"])} if "claude" in rows else set()
    for m, rs in rows.items():
        d = {"transitions": transitions(rs), "competition": {s: competition(rs, s) for s in an.SETTINGS}}
        d["methods"] = {}
        for s in an.SETTINGS:
            c = Counter()
            for r in rs:
                if r["setting"] == s and r["class"] == "exact":
                    k = method(r)
                    c["plain least squares" if "ls" in k else "log least squares" if "log ls" in k else "mean of ratios" if {"mean ratio", "sums", "log mean"} & set(k) else "other"] += 1
            d["methods"][s] = dict(c)
        d["decay_methods"] = {s: dict(Counter("plain least squares" if "ls" in method(r) else "log least squares" if "log ls" in method(r) else r["form"] for r in rs if r["setting"] == s and r["domain"] == "decay")) for s in an.SETTINGS}
        d["narrow_cases"] = [{k: r[k] for k in ("item_id", "setting", "form", "class", "value", "y_true", "reason")} | {"err_pct": round(100 * r["err"], 1)} for r in rs if an.flags(r)[0]]
        d["extended_forms"] = {s: dict(Counter(f"{r['domain']}:{r['form']}" for r in rs if r["setting"] == s and r["class"] == "extended")) for s in an.SETTINGS}
        d["broad_without_springs"] = {s: [sum(an.flags(r)[1] for r in rs if r["setting"] == s and r["domain"] != "hooke"), sum(r["setting"] == s and r["domain"] != "hooke" for r in rs)] for s in an.SETTINGS}
        d["tried_corrected"] = {s: {"wrong": sum(any(F.class_of(r["domain"], f) == "wrong" for f in clean(r["forms_tried"], r["domain"])) for r in rs if r["setting"] == s), "exact": sum("exact" in r["classes_tried"] or any("np.dot" in u for u in r["unread_code"]) for r in rs if r["setting"] == s)} for s in an.SETTINGS}
        if m == "gemma" and claude_ids:
            sub = [r for r in rs if r["item_id"] in claude_ids]
            p = an.paired(sub, "all", np.random.default_rng(an.SEED))
            d["on_claudes_items"] = {k: [p[k]["baseline"], p[k]["scaffold"], p[k]["scaffold_only"], p[k]["baseline_only"], round(p[k]["p"], 3)] for k in ("A5", "A10", "R_narrow", "R_broad")}
        o["models"][m] = d
    if claude_ids:
        ref = [r for r in csv.DictReader(open(ROOT / "data" / "reference_fits.csv")) if r["item_id"] in claude_ids]
        o["reference_on_claudes_items"] = {k: {"within5": sum(abs(float(r[k]) / float(r["y_true"]) - 1) <= .05 for r in ref), "within10": sum(abs(float(r[k]) / float(r["y_true"]) - 1) <= .1 for r in ref), "n": len(ref)} for k in ("exact_ls", "exact_relative_ls", "lowest_residual_of_menu")}
    json.dump(o, open(ROOT / "results" / "posthoc.json", "w"), indent=1, default=float)
    return o


if __name__ == "__main__":
    print(json.dumps(main(), indent=1, default=float))
