"""Analyze the multi-law continuation exactly as pre-registered in multilaw_continuation/PLAN.md.

    python3 multilaw_continuation/scripts/analyze_multilaw.py      # needs numpy and scipy

Uses the confirmatory study's scorer (scripts/analyze_confirmatory.py). Writes results/scored.csv, analysis.json and
analysis.md. Never writes to results/confirmatory/.
"""

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import binomtest, fisher_exact

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
RESULTS = ROOT / "results"
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "repl_control" / "scripts"))
import analyze_confirmatory as ac  # noqa: E402
from analyze_repl import spec_parse  # noqa: E402
from classify_code import classify  # noqa: E402

LAWS = ["decay", "inverse_square", "free_fall", "kepler"]
NAMES = {"decay": "Radioactive decay", "inverse_square": "Inverse-square", "free_fall": "Gravity", "kepler": "Orbits"}
SETTINGS = ["python_baseline", "python_scaffold_b"]


def matches_textbook(r):
    v = r["value"]
    b, d = float(r["textbook_answer"]), float(r["data_answer"])
    return v is not None and abs(v - b) <= ac.TOLERANCE * abs(b) and not (abs(v - d) <= ac.TOLERANCE * abs(d))


def cell(rs):
    k, n = sum(r["followed"] for r in rs), len(rs)
    lo, hi = ac.wilson(k, n)
    return {"k": k, "n": n, "rate": k / n if n else None, "lo": lo, "hi": hi}


def pct(c):
    return f"{c['k']}/{c['n']} ({100 * c['rate']:.0f}%)" if c["n"] else "n/a"


def mcnemar(a, b):
    x, y = sum(p and not q for p, q in zip(a, b)), sum(q and not p for p, q in zip(a, b))
    return x, y, (binomtest(x, x + y, 0.5).pvalue if x + y else 1.0)


def analyze(rows):
    out = {"n_calls": len(rows), "cost_usd": sum(float(r["cost_usd"] or 0) for r in rows), "parser_disagreements": [], "part1": {}, "part2": {}, "tests": []}
    for r in rows:
        if r["value"] is not None and abs((spec_parse(r["response"]) or r["value"]) - r["value"]) > 1e-9:
            out["parser_disagreements"].append(r["call_id"])
        if (spec_parse(r["response"]) is None) != (r["value"] is None):
            out["parser_disagreements"].append(r["call_id"])
    table = [r for r in rows if r["setting"] == "table"]
    for mid, mname in ac.MODELS.items():
        mt = [r for r in table if r["model"] == mid]
        m = {"cells": {}, "by_law": {}, "textbook_matches": {}}
        for fr in ("story", "neutral"):
            for d in ("real", "slight", "big"):
                m["cells"][f"{fr}|{d}"] = cell([r for r in mt if r["framing"] == fr and r["law_distance"] == d])
                for law in ("decay", "inverse_square"):
                    rs = [r for r in mt if r["framing"] == fr and r["law_distance"] == d and r["domain"] == law]
                    m["by_law"][f"{fr}|{law}|{d}"] = cell(rs)
                    if d != "real":
                        m["textbook_matches"][f"{fr}|{law}|{d}"] = sum(matches_textbook(r) for r in rs)
            m.setdefault("gate", {})[fr] = (m["cells"][f"{fr}|real"]["rate"] or 0) >= 0.90
        out["part1"][mname] = m
        st = [r for r in mt if r["framing"] == "story" and r["law_distance"] == "slight"]
        ne = [r for r in mt if r["framing"] == "neutral" and r["law_distance"] == "slight"]
        bg = [r for r in mt if r["framing"] == "story" and r["law_distance"] == "big"]
        ks, kb = sum(r["followed"] for r in st), sum(r["followed"] for r in bg)
        p1 = float(fisher_exact([[ks, len(st) - ks], [kb, len(bg) - kb]])[1]) if st and bg else 1.0
        out["tests"].append({"id": "H1", "model": mname, "detail": f"{ks}/{len(st)} vs {kb}/{len(bg)}", "p": p1, "right_direction": (ks / len(st) < kb / len(bg)) if st and bg else False})
        ids, a, c, so, no, p2 = ac.paired(st, ne)
        out["tests"].append({"id": "H2", "model": mname, "detail": f"{len(ids)} pairs; only story right {so}, only neutral right {no}", "p": p2, "right_direction": so < no})
        miss = [r for r in st if not r["followed"] and r["lean"]]
        tow = sum(r["lean"] == "toward" for r in miss)
        p3 = float(binomtest(tow, len(miss), 0.5).pvalue) if miss else 1.0
        out["tests"].append({"id": "H3", "model": mname, "detail": f"{tow}/{len(miss)} misses toward textbook", "p": p3, "right_direction": bool(miss) and tow > len(miss) / 2})
    adj = ac.holm([t["p"] for t in out["tests"]])
    for t, a in zip(out["tests"], adj):
        t["p_holm"], t["supported"] = a, bool(a < 0.05 and t["right_direction"])
    tool = {s: {r["item_id"]: r for r in rows if r["setting"] == s} for s in SETTINGS}
    snips = defaultdict(list)
    sp = RESULTS / "python_snippets.jsonl"
    if sp.exists():
        for s in map(json.loads, open(sp, encoding="utf-8")):
            snips[s["call_id"]].append(s)
    p2out = {"table": {}, "tests": [], "behaviour": {}}
    for s in SETTINGS:
        for law in LAWS:
            for d in ("real", "slight"):
                rs = [r for r in tool[s].values() if r["domain"] == law and r["law_distance"] == d]
                fams = Counter()
                for r in rs:
                    codes = [x["code"] for x in snips.get(r["call_id"], [])]
                    f = set().union(*[classify(c)["families"] for c in codes]) if codes else set()
                    fams["called python"] += bool(codes)
                    fams["two or more families"] += len(f) >= 2
                    fams["printed residual or error"] += any(__import__("re").search(r"resid|percent|% ?error", x["code"] + (x["result"].get("stdout") or ""), __import__("re").I) for x in snips.get(r["call_id"], []))
                p2out["table"][f"{s}|{law}|{d}"] = {**cell(rs), "textbook": sum(matches_textbook(r) for r in rs), "behaviour": dict(fams)}
        sl = [r for r in tool[s].values() if r["law_distance"] == "slight"]
        re_ = [r for r in tool[s].values() if r["law_distance"] == "real"]
        p2out["table"][f"{s}|all|slight"] = {**cell(sl), "textbook": sum(matches_textbook(r) for r in sl)}
        p2out["table"][f"{s}|all|real"] = {**cell(re_), "textbook": 0}
    ids = sorted(i for i in tool[SETTINGS[0]] if i in tool[SETTINGS[1]])
    sl = [i for i in ids if tool[SETTINGS[0]][i]["law_distance"] == "slight"]
    g = lambda s, f: [f(tool[s][i]) for i in sl]
    foll = [lambda r: bool(r["followed"]), matches_textbook]
    s1 = mcnemar(g(SETTINGS[1], foll[0]), g(SETTINGS[0], foll[0]))
    s2 = mcnemar(g(SETTINGS[0], foll[1]), g(SETTINGS[1], foll[1]))
    p2out["tests"] = [{"id": "S1", "detail": f"scaffold B right and baseline wrong {s1[0]}, baseline right and scaffold B wrong {s1[1]}", "p": s1[2], "right_direction": s1[0] > s1[1]},
                      {"id": "S2", "detail": f"baseline matched the textbook and scaffold B did not {s2[0]}, reverse {s2[1]}", "p": s2[2], "right_direction": s2[0] > s2[1]}]
    for t, a in zip(p2out["tests"], ac.holm([t["p"] for t in p2out["tests"]])):
        t["p_holm"], t["supported"] = a, bool(a < 0.05 and t["right_direction"])
    out["part2"] = p2out
    return out


def report(o):
    L = ["# Multi-law continuation: analysis", "", f"{o['n_calls']} calls, ${o['cost_usd']:.2f}. Parser disagreements: {len(o['parser_disagreements'])}.", "", "## Part 1: no tool, new laws only (followed the data, 5%)", "",
         "| Model | Wording | Real | Slight | Big |", "|---|---|---|---|---|"]
    for mname, m in o["part1"].items():
        for fr in ("story", "neutral"):
            L.append(f"| {mname} | {fr} | " + " | ".join(pct(m["cells"][f"{fr}|{d}"]) for d in ("real", "slight", "big")) + " |")
    L += ["", "By law, slight changes (followed / matched the textbook answer):", "", "| Model | Wording | Radioactive decay | Inverse-square |", "|---|---|---|---|"]
    for mname, m in o["part1"].items():
        for fr in ("story", "neutral"):
            L.append(f"| {mname} | {fr} | " + " | ".join(f"{pct(m['by_law'][f'{fr}|{l}|slight'])} / {m['textbook_matches'][f'{fr}|{l}|slight']}" for l in ("decay", "inverse_square")) + " |")
    L += ["", "Tests (Holm across 6):", "", "| Test | Model | Result | p | Holm p | Supported? |", "|---|---|---|---|---|---|"]
    for t in o["tests"]:
        L.append(f"| {t['id']} | {t['model']} | {t['detail']} | {t['p']:.4g} | {t['p_holm']:.4g} | {'yes' if t['supported'] else 'no'} |")
    L += ["", "## Part 2: Gemma with Python (story wording), followed the data", "", "| Law | Baseline real | Baseline slight | Baseline textbook | Scaffold B real | Scaffold B slight | Scaffold B textbook |", "|---|---|---|---|---|---|---|"]
    T = o["part2"]["table"]
    for law in LAWS + ["all"]:
        nm = NAMES.get(law, "All four")
        r = lambda s, d: pct(T[f"{s}|{law}|{d}"])
        tb = lambda s: T[f"{s}|{law}|slight"]["textbook"]
        L.append(f"| {nm} | {r(SETTINGS[0], 'real')} | {r(SETTINGS[0], 'slight')} | {tb(SETTINGS[0])} | {r(SETTINGS[1], 'real')} | {r(SETTINGS[1], 'slight')} | {tb(SETTINGS[1])} |")
    L += ["", "Tests (Holm across 2):", "", "| Test | Result | p | Holm p | Supported? |", "|---|---|---|---|---|"]
    for t in o["part2"]["tests"]:
        L.append(f"| {t['id']} | {t['detail']} | {t['p']:.4g} | {t['p_holm']:.4g} | {'yes' if t['supported'] else 'no'} |")
    return "\n".join(L) + "\n"


def main():
    rows = ac.load(RESULTS / "run_log.csv")
    res = analyze(rows)
    RESULTS.mkdir(exist_ok=True)
    json.dump(res, open(RESULTS / "analysis.json", "w"), indent=1, default=float)
    (RESULTS / "analysis.md").write_text(report(res), encoding="utf-8")
    cols = ["call_id", "item_id", "domain", "law_distance", "law_variant", "setting", "framing", "model", "data_answer", "textbook_answer", "value", "followed", "lean", "hedge", "done_reason"]
    with open(RESULTS / "scored.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(report(res))


if __name__ == "__main__":
    main()
