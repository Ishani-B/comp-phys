"""Checks on the confirmatory result. None of these are pre-registered; they test how far the registered
results can be trusted and are labeled that way wherever they are reported.

    python3 scripts/robustness_confirmatory.py    (writes results/confirmatory/robustness.md and .json)
"""

import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

import numpy as np
from scipy.stats import binomtest, fisher_exact

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_confirmatory import wilson  # noqa: E402
from score import extract_answer  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "results", "confirmatory")
NAMES = {"google/gemma-4-31b-it": "Gemma 4 31B", "anthropic/claude-sonnet-4.6": "Claude Sonnet 4.6"}
PLAIN = re.compile(r"answer:\s*\**\s*\$?\s*\**\s*~?-?[\d,]*\.?\d+\s*\$?\**\s*[a-zA-Z/²³^ ]{0,24}\.?\**\s*$", re.I)


def load(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    for r in rows:
        r["v"] = extract_answer(r["response"] or "")[0]
        r["d"], r["b"] = float(r["data_answer"]), float(r["textbook_answer"])
    return rows


def hit(r, tol=0.05, drop_cut=False):
    return r["v"] is not None and abs(r["v"] - r["d"]) <= tol * abs(r["d"])


def mcnemar(a, b):
    x, y = sum(p and not q for p, q in zip(a, b)), sum(q and not p for p, q in zip(a, b))
    return x, y, (binomtest(x, x + y, .5).pvalue if x + y else 1.0)


def main():
    rows = load(os.path.join(D, "run_log.csv"))
    table = [r for r in rows if r["setting"] == "table"]
    out, md = {}, ["# Confirmatory run: robustness checks", "", "**None of these checks were pre-registered.** They ask how far the registered results can be trusted.", ""]

    # 1. Did the scorer read the right number?
    odd = []
    for r in rows:
        tail = (r["response"] or "").strip().splitlines()[-1] if (r["response"] or "").strip() else ""
        if r["v"] is not None and not PLAIN.search(tail):
            odd.append((r["call_id"], tail[-90:], r["v"]))
    out["answers_not_in_plain_form"] = len(odd)
    out["odd_examples"] = odd[:40]
    md += ["## 1. Reading the answers", "", f"{len(rows) - sum(r['v'] is None for r in rows)} of {len(rows)} replies gave a number. {len(odd)} final lines were not a plain `Answer: number`.", ""]

    # 2. Tolerance, and leaving out replies cut off by the length limit
    md += ["## 2. Do the registered tests depend on the 5% cutoff or the cut-off replies?", "", "| Model | Check | H1 slight / big (story) | p | H2 story / neutral (slight) | p |", "|---|---|---|---|---|---|"]
    out["sensitivity"] = {}
    for mid, name in NAMES.items():
        for label, tol, drop in (("2% cutoff", .02, False), ("5% (registered)", .05, False), ("10% cutoff", .10, False), ("5%, without cut-off replies", .05, True)):
            mt = [r for r in table if r["model"] == mid]
            bad = {r["item_id"] for r in mt if r["done_reason"] == "length"} if drop else set()
            pick = lambda fr, dist: sorted((r for r in mt if r["framing"] == fr and r["law_distance"] == dist and r["item_id"] not in bad), key=lambda r: r["item_id"])
            s, b = pick("story", "slight"), pick("story", "big")
            ks, kb = sum(hit(r, tol) for r in s), sum(hit(r, tol) for r in b)
            p1 = fisher_exact([[ks, len(s) - ks], [kb, len(b) - kb]])[1]
            n = pick("neutral", "slight")
            x, y, p2 = mcnemar([hit(r, tol) for r in s], [hit(r, tol) for r in n])
            kn = sum(hit(r, tol) for r in n)
            out["sensitivity"][f"{name}|{label}"] = {"h1": [ks, len(s), kb, len(b), p1], "h2": [ks, kn, len(s), x, y, p2]}
            md.append(f"| {name} | {label} | {100 * ks / len(s):.0f}% / {100 * kb / len(b):.0f}% | {p1:.2g} | {100 * ks / len(s):.0f}% / {100 * kn / len(n):.0f}% (n={len(s)}) | {p2:.3g} |")
    md.append("")

    # 3. How much of the slight-vs-big gap survives with no physics wording?
    md += ["## 3. Is the slight-versus-big gap about physics at all?", "", "If the gap also appears in neutral wording, part of it is that odd powers are harder to work out, whatever the story.", "", "| Model | Wording | Slight | Big | Gap (points) |", "|---|---|---|---|---|"]
    out["gap"] = {}
    for mid, name in NAMES.items():
        for fr in ("story", "neutral"):
            xs = {d: [hit(r) for r in table if r["model"] == mid and r["framing"] == fr and r["law_distance"] == d] for d in ("slight", "big")}
            a, b = sum(xs["slight"]) / len(xs["slight"]), sum(xs["big"]) / len(xs["big"])
            out["gap"][f"{name}|{fr}"] = [a, b, a - b]
            md.append(f"| {name} | {fr} | {100 * a:.1f}% | {100 * b:.1f}% | {100 * (a - b):+.1f} |")
    md.append("")

    # 4. How often did a model give the textbook's answer outright?
    md += ["## 4. Slightly changed laws: what kind of answer was it?", "", "Each answer is within 5% of the data's answer, within 5% of the textbook's answer, or neither.", "", "| Model | Wording | Followed data | Gave textbook answer | Neither | No number |", "|---|---|---|---|---|---|"]
    out["answer_kind"] = {}
    for mid, name in NAMES.items():
        for fr in ("story", "neutral"):
            xs = [r for r in table if r["model"] == mid and r["framing"] == fr and r["law_distance"] == "slight"]
            c = Counter("none" if r["v"] is None else "data" if hit(r) else "book" if abs(r["v"] - r["b"]) <= .05 * abs(r["b"]) else "neither" for r in xs)
            out["answer_kind"][f"{name}|{fr}"] = {k: c[k] for k in ("data", "book", "neither", "none")}
            lo, hi = wilson(c["book"], len(xs))
            md.append(f"| {name} | {fr} | {c['data']}/{len(xs)} | {c['book']}/{len(xs)} ({100 * lo:.0f}–{100 * hi:.0f}%) | {c['neither']}/{len(xs)} | {c['none']}/{len(xs)} |")
    md.append("")

    # 5. Story vs neutral on each domain, real and slight
    md += ["## 5. Story versus neutral, by law family (matched pairs, uncorrected)", "", "| Model | Family | Laws | Story | Neutral | Only story right | Only neutral right | p |", "|---|---|---|---|---|---|---|---|"]
    out["domain"] = {}
    for mid, name in NAMES.items():
        for dom in ("free_fall", "hooke", "kepler"):
            for dist in ("real", "slight"):
                g = lambda fr: sorted((r for r in table if r["model"] == mid and r["domain"] == dom and r["law_distance"] == dist and r["framing"] == fr), key=lambda r: r["item_id"])
                a, b = [hit(r) for r in g("story")], [hit(r) for r in g("neutral")]
                x, y, p = mcnemar(a, b)
                out["domain"][f"{name}|{dom}|{dist}"] = [sum(a), sum(b), len(a), x, y, p]
                md.append(f"| {name} | {dom} | {dist} | {sum(a)}/{len(a)} | {sum(b)}/{len(b)} | {x} | {y} | {p:.3g} |")
    md.append("")

    # 6. Does the host matter? The 27 Gemma calls first sent to Crusoe (Amendment 3)
    cr = load(os.path.join(D, "crusoe_partial", "run_log.csv"))
    now = {r["call_id"]: r for r in rows}
    pairs = [(r, now[r["call_id"]]) for r in cr]
    same = sum(hit(a) == hit(b) for a, b in pairs)
    samev = sum(a["v"] is not None and b["v"] is not None and abs(a["v"] - b["v"]) <= .01 * abs(b["v"]) for a, b in pairs)
    out["host"] = {"n": len(pairs), "same_verdict": same, "same_number_1pct": samev, "crusoe_followed": sum(hit(a) for a, _ in pairs), "vast_followed": sum(hit(b) for _, b in pairs)}
    md += ["## 6. Does the host matter?", "", f"The same {len(pairs)} Gemma calls ran on both Crusoe and the rented GPU. They got the same followed-or-not verdict on {same} of {len(pairs)}, and answers within 1% of each other on {samev}. Crusoe followed the data on {out['host']['crusoe_followed']}, the rented GPU on {out['host']['vast_followed']}.", ""]

    # 7. What were the misses? Compare each with simple curves fitted to the six points shown
    items = {r["item_id"]: r for r in csv.DictReader(open(os.path.join(ROOT, "data", "confirmatory_items.csv"), encoding="utf-8"))}

    def fits(it):
        pts = [tuple(float(v) for v in p.split(":")) for p in it["table"].split(";")]
        x, y = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
        X = float(it["test_x"])
        return {"straight line": float(np.polyval(np.polyfit(x, y, 1), X)), "quadratic": float(np.polyval(np.polyfit(x, y, 2), X))}

    md += ["## 7. What were the misses on slightly changed laws?", "",
           "Each miss is compared with two simple curves fitted to the six points shown. A match means within 5% of that curve's prediction.", "",
           "| Model | Family | Wording | Misses | Matched a straight line | Matched a quadratic |", "|---|---|---|---|---|---|"]
    out["miss_shape"] = {}
    for mid, name in NAMES.items():
        for dom in ("free_fall", "hooke", "kepler"):
            for fr in ("story", "neutral"):
                miss = [r for r in table if r["model"] == mid and r["domain"] == dom and r["framing"] == fr and r["law_distance"] == "slight" and r["v"] is not None and not hit(r)]
                c = Counter()
                for r in miss:
                    for k, v in fits(items[r["item_id"]]).items():
                        c[k] += abs(r["v"] - v) <= .05 * abs(v)
                out["miss_shape"][f"{name}|{dom}|{fr}"] = {"misses": len(miss), "line": c["straight line"], "quadratic": c["quadratic"]}
                md.append(f"| {name} | {dom} | {fr} | {len(miss)} | {c['straight line']} | {c['quadratic']} |")
    md.append("")

    json.dump(out, open(os.path.join(D, "robustness.json"), "w", encoding="utf-8"), indent=1)
    open(os.path.join(D, "robustness.md"), "w", encoding="utf-8").write("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
