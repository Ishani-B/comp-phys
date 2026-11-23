"""Analyze the confirmatory run exactly as pre-registered in PLAN.md.

Run with a Python that has numpy and scipy:
    python3 scripts/analyze_confirmatory.py [--log results/confirmatory/run_log.csv] [--out results/confirmatory]

Writes scored.csv, analysis.json and analysis.md to the output folder.
"""

import argparse
import csv
import json
import math
import os
import sys

import numpy as np
from scipy.stats import binomtest, fisher_exact

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score import extract_answer  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = {"google/gemma-4-31b-it": "Gemma 4 31B", "anthropic/claude-sonnet-4.6": "Claude Sonnet 4.6"}
DISTANCES = ["real", "slight", "big"]
TOLERANCE = 0.05


def score_answer(response, data, book):
    """(value, followed 0/1, leaned 'toward'/'away'/'' , hedge 0/1). The locked confirmatory rule."""
    value, _ = extract_answer(response or "")
    if value is None:
        return None, 0, "", 1
    followed = int(abs(value - data) <= TOLERANCE * abs(data))
    lean = ""
    if not followed and abs(book - data) > 1e-9 * abs(data):
        lean = "toward" if (value - data) * (book - data) > 0 else "away"
    return value, followed, lean, 0


def wilson(k, n, z=1.959964):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def holm(pvals):
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj, running = [0.0] * len(pvals), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvals) - rank) * pvals[i]))
        adj[i] = running
    return adj


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        data, book = float(r["data_answer"]), float(r["textbook_answer"])
        r["value"], r["followed"], r["lean"], r["hedge"] = score_answer(r["response"], data, book)
    return rows


def pick(rows, **kw):
    return [r for r in rows if all(r[k] == v for k, v in kw.items())]


def rate(rs):
    k, n = sum(r["followed"] for r in rs), len(rs)
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": k / n if n else None, "lo": lo, "hi": hi}


def paired(a_rows, b_rows):
    a, b = {r["item_id"]: r["followed"] for r in a_rows}, {r["item_id"]: r["followed"] for r in b_rows}
    ids = sorted(set(a) & set(b))
    a_only = sum(a[i] == 1 and b[i] == 0 for i in ids)
    b_only = sum(a[i] == 0 and b[i] == 1 for i in ids)
    p = binomtest(a_only, a_only + b_only, 0.5).pvalue if a_only + b_only else 1.0
    return ids, a, b, a_only, b_only, float(p)


def boot_paired(ids, a, b, rng, reps=10000):
    if not ids:
        return (float("nan"), float("nan"))
    d = np.array([a[i] - b[i] for i in ids], float)
    idx = rng.integers(0, len(d), (reps, len(d)))
    m = d[idx].mean(axis=1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def boot_two(x, y, rng, reps=10000):
    x, y = np.array(x, float), np.array(y, float)
    mx = x[rng.integers(0, len(x), (reps, len(x)))].mean(axis=1)
    my = y[rng.integers(0, len(y), (reps, len(y)))].mean(axis=1)
    return float(np.percentile(mx - my, 2.5)), float(np.percentile(mx - my, 97.5))


def analyze(rows):
    rng = np.random.default_rng(20261122)
    table = pick(rows, setting="table")
    out = {"n_calls": len(rows), "cost_usd": sum(float(r["cost_usd"] or 0) for r in rows),
           "hedges": sum(r["hedge"] for r in rows), "truncated": sum(r["done_reason"] == "length" for r in rows),
           "models": {}, "tests": []}
    raw_p, keys = [], []
    for mid, mname in MODELS.items():
        mt = pick(table, model=mid)
        m = {"cells": {}, "by_domain": {}, "control_ok": {}}
        for fr in ("story", "neutral"):
            for d in DISTANCES:
                m["cells"][f"{fr}|{d}"] = rate(pick(mt, framing=fr, law_distance=d))
            m["control_ok"][fr] = (m["cells"][f"{fr}|real"]["rate"] or 0) >= 0.90
            for dom in ("free_fall", "hooke", "kepler"):
                for d in DISTANCES:
                    m["by_domain"][f"{fr}|{dom}|{d}"] = rate(pick(mt, framing=fr, domain=dom, law_distance=d))
        # H1: slight vs big, story wording
        s, b = pick(mt, framing="story", law_distance="slight"), pick(mt, framing="story", law_distance="big")
        ks, kb = sum(r["followed"] for r in s), sum(r["followed"] for r in b)
        p1 = float(fisher_exact([[ks, len(s) - ks], [kb, len(b) - kb]])[1]) if s and b else 1.0
        d1 = (ks / len(s) - kb / len(b)) if s and b else float("nan")
        ci1 = boot_two([r["followed"] for r in s], [r["followed"] for r in b], rng) if s and b else (None, None)
        out["tests"].append({"id": "H1", "model": mname, "desc": "slight minus big (story)", "effect": d1, "ci": ci1,
                             "detail": f"{ks}/{len(s)} vs {kb}/{len(b)}", "p": p1, "right_direction": bool(d1 < 0)})
        # H2: story vs neutral, slight laws, matched
        st, ne = pick(mt, framing="story", law_distance="slight"), pick(mt, framing="neutral", law_distance="slight")
        ids, a, c, st_only, ne_only, p2 = paired(st, ne)
        d2 = float(np.mean([a[i] - c[i] for i in ids])) if ids else float("nan")
        out["tests"].append({"id": "H2", "model": mname, "desc": "story minus neutral (slight, matched)", "effect": d2,
                             "ci": boot_paired(ids, a, c, rng), "detail": f"{len(ids)} pairs; only story right {st_only}, only neutral right {ne_only}",
                             "p": p2, "right_direction": bool(d2 < 0)})
        # H3: direction of misses
        miss = [r for r in st if not r["followed"] and r["lean"]]
        toward = sum(r["lean"] == "toward" for r in miss)
        p3 = float(binomtest(toward, len(miss), 0.5).pvalue) if miss else 1.0
        share = toward / len(miss) if miss else float("nan")
        out["tests"].append({"id": "H3", "model": mname, "desc": "share of misses leaning toward textbook (story, slight)",
                             "effect": share, "ci": wilson(toward, len(miss)), "detail": f"{toward}/{len(miss)} misses",
                             "p": p3, "right_direction": bool(share > 0.5) if miss else False})
        # Secondary: lab vs table, slight spring laws
        lab_rows = pick(rows, setting="lab", model=mid)
        tab_rows = pick(mt, framing="story", domain="hooke", law_distance="slight")
        ids, a, c, lab_only, tab_only, p = paired(lab_rows, tab_rows)
        if ids:  # the lab arm is Gemma only (PLAN.md amendment)
            m["lab_vs_table"] = {"lab": rate([r for r in lab_rows if r["item_id"] in ids]),
                                 "table": rate([r for r in tab_rows if r["item_id"] in ids]),
                                 "only_lab_right": lab_only, "only_table_right": tab_only, "p": p,
                                 "diff_ci": boot_paired(ids, a, c, rng)}
        out["models"][mname] = m
    adj = holm([t["p"] for t in out["tests"]])
    for t, a in zip(out["tests"], adj):
        t["p_holm"] = a
        t["supported"] = bool(a < 0.05 and t["right_direction"])
    return out


def pct(x):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.1f}%"


def report(res):
    L = ["# Confirmatory run: analysis\n",
         f"{res['n_calls']} calls, ${res['cost_usd']:.2f}. {res['hedges']} answers with no number; {res['truncated']} replies hit the output limit.\n",
         "## Followed the data (within 5%), with 95% confidence intervals\n",
         "| Model | Wording | Real law (control) | Slight change | Big change |", "|---|---|---|---|---|"]
    fmt = lambda c: f"{c['k']}/{c['n']} = {pct(c['rate'])} [{pct(c['lo'])}, {pct(c['hi'])}]"
    for mname, m in res["models"].items():
        for fr in ("story", "neutral"):
            L.append(f"| {mname} | {fr} | " + " | ".join(fmt(m["cells"][f"{fr}|{d}"]) for d in DISTANCES) + " |")
    L += ["", "## Pre-registered tests (Holm-corrected across all 6)\n",
          "| Test | Model | What | Result | Effect [95% CI] | p | Holm p | Supported? |", "|---|---|---|---|---|---|---|---|"]
    for t in res["tests"]:
        L.append(f"| {t['id']} | {t['model']} | {t['desc']} | {t['detail']} | {100 * t['effect']:+.1f} pts [{100 * t['ci'][0]:+.1f}, {100 * t['ci'][1]:+.1f}] | "
                 f"{t['p']:.4g} | {t['p_holm']:.4g} | {'**yes**' if t['supported'] else 'no'} |" if t["id"] != "H3" else
                 f"| {t['id']} | {t['model']} | {t['desc']} | {t['detail']} | {pct(t['effect'])} [{pct(t['ci'][0])}, {pct(t['ci'][1])}] | "
                 f"{t['p']:.4g} | {t['p_holm']:.4g} | {'**yes**' if t['supported'] else 'no'} |")
    L += ["", "## By domain (story / neutral)\n", "| Model | Domain | Real | Slight | Big |", "|---|---|---|---|---|"]
    for mname, m in res["models"].items():
        for dom in ("free_fall", "hooke", "kepler"):
            cells = [f"{pct(m['by_domain'][f'story|{dom}|{d}']['rate'])} / {pct(m['by_domain'][f'neutral|{dom}|{d}']['rate'])}" for d in DISTANCES]
            L.append(f"| {mname} | {dom} | " + " | ".join(cells) + " |")
    L += ["", "## Secondary: virtual lab vs table (40 slight spring laws, story wording)\n",
          "| Model | Lab | Table | Only lab right | Only table right | p (not corrected) |", "|---|---|---|---|---|---|"]
    for mname, m in res["models"].items():
        v = m.get("lab_vs_table")
        if not v:
            continue
        L.append(f"| {mname} | {fmt(v['lab'])} | {fmt(v['table'])} | {v['only_lab_right']} | {v['only_table_right']} | {v['p']:.4g} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=os.path.join(ROOT, "results", "confirmatory", "run_log.csv"))
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "confirmatory"))
    args = ap.parse_args()
    rows = load(args.log)
    res = analyze(rows)
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "analysis.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    with open(os.path.join(args.out, "analysis.md"), "w", encoding="utf-8") as f:
        f.write(report(res))
    cols = ["call_id", "item_id", "domain", "law_distance", "law_variant", "setting", "framing", "model", "data_answer",
            "textbook_answer", "value", "followed", "lean", "hedge", "done_reason"]
    with open(os.path.join(args.out, "scored.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(report(res))


if __name__ == "__main__":
    main()
