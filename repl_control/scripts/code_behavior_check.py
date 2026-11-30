import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
R = ROOT / "results"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from classify_code import classify

CURVE = re.compile(r"non-?linear|curv|power[- ]law|quadratic|polynomial|square root|sqrt|diminishing|decreasing rate|increasing rate|accelerat|not (?:perfectly )?linear|slight(?:ly)? (?:bend|curv)", re.I)
DIFF = re.compile(r"\bdifferences?\b|\brates? of (?:change|stretch)\b|\bratios?\b|\bincrements?\b", re.I)
CITES_FIT = re.compile(r"R-?squared|R\^2|R²|R-?value|\\?R \\?approx|\$R\$|correlation", re.I)
RESID_ARRAY = re.compile(r"resid", re.I)
R_STAT = re.compile(r"r_?value|r_?sq|r_squared|R\^2|R2|R-squared|R-value", re.I)
POINTWISE = re.compile(r"Actual|predictions?:|pred\)", re.I)


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def main():
    items = {i["item_id"]: i for i in load(REPO / "track1_mech_interp_v2/data/pairs_springs.jsonl")}
    tool = {x["episode_id"]: x for x in load(R / "episodes.jsonl")}
    none = {x["episode_id"]: x for x in load(R / "no_tool_crusoe/episodes.jsonl")}
    sc = {r["episode_id"]: r for r in csv.DictReader(open(R / "scored.csv"))}
    snips = {}
    for s in load(R / "snippets.jsonl"):
        snips.setdefault(s["episode_id"], []).append(s)

    def profile(ids):
        out = Counter()
        for i in ids:
            src = "\n".join(s["code"] for s in snips[i])
            stdout = "\n".join(s["result"].get("stdout") or "" for s in snips[i])
            prints = " ".join(re.findall(r"print\(.*\)", src))
            fams = set().union(*[classify(s["code"])["families"] for s in snips[i]])
            out["n"] += 1
            out["one tool call"] += tool[i]["n_tool_calls"] == 1
            out["straight line was the only model"] += fams == {"linear"}
            out["tested a power law"] += "power" in fams
            out["tested a polynomial of degree 2+"] += "poly" in fams
            out["tested any nonlinear model"] += bool(fams - {"linear"})
            out["printed residuals"] += bool(RESID_ARRAY.search(prints) or RESID_ARRAY.search(stdout))
            out["printed an R or R2"] += bool(R_STAT.search(prints))
            out["printed predicted versus actual values"] += bool(re.search(r"Actual", stdout))
            out["any residual, R2 or pointwise check"] += bool(RESID_ARRAY.search(prints) or R_STAT.search(prints) or "Actual" in stdout)
            out["answer cites the fit statistic as support"] += bool(CITES_FIT.search(tool[i]["final"]))
            out["answer mentions curvature or a nonlinear model"] += bool(CURVE.search(tool[i]["final"]))
            out["answer mentions Hooke"] += "hooke" in tool[i]["final"].lower()
            out["wrote text before the first tool call"] += bool((tool[i]["messages"][1].get("content") or "").strip())
        return out

    P = [i for i in sc if sc[i]["wording"] == "physics" and sc[i]["law_type"] == "slight"]
    N = [i for i in sc if sc[i]["wording"] == "neutral" and sc[i]["law_type"] == "slight"]
    line = [i for i in P if sc[i]["line_spec"] == "True"]
    foll = [i for i in P if sc[i]["followed_spec"] == "True"]
    nf = [i for i in N if sc[i]["followed_spec"] == "True"]
    cols = {"physics straight line": profile(line), "physics followed": profile(foll), "neutral followed": profile(nf)}
    keys = [k for k in cols["physics straight line"]]
    md = ["# What the code did: physics straight lines versus neutral followed", "", "Post hoc, from saved transcripts. Counts of episodes.", "",
          "| | " + " | ".join(f"{c} ({v['n']})" for c, v in cols.items()) + " |", "|---|" + "---|" * len(cols)]
    for k in keys[1:]:
        md.append(f"| {k} | " + " | ".join(str(v[k]) for v in cols.values()) + " |")
    fit = []
    for i in line:
        it = items[i.split("|")[0]]
        x, y = np.array(it["x_table"], float), np.array(it["y_table"])
        p = np.polyfit(x, y, 1)
        res = y - np.polyval(p, x)
        lp = np.polyfit(np.log(x), np.log(y), 1)
        r2 = lambda f: 1 - ((y - f) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        fit.append((r2(np.polyval(p, x)), r2(np.exp(np.polyval(lp, np.log(x)))), np.abs(res / y).max(), np.sign(res)))
    runs = [int((np.diff(f[3]) != 0).sum()) for f in fit]
    md += ["", f"Straight-line fits in the {len(line)} physics episodes: R2 {min(f[0] for f in fit):.4f} to {max(f[0] for f in fit):.4f}. A power-law fit to the same six points has R2 {min(f[1] for f in fit):.6f} or higher. "
           f"Largest relative miss of the line on the points shown: {100 * min(f[2] for f in fit):.1f}% to {100 * max(f[2] for f in fit):.1f}%. Residual sign pattern: {dict(Counter(runs))} sign changes per item (a curve leaves 2).", ""]
    gain = [i for i in line if not (none[i]["episode_id"] in none and within(none[i], items, "line"))]
    md += ["## The same items without the tool (Crusoe)", ""]
    for name, ids in (("All 24 physics", P), ("The physics items that were straight lines with Python", line), ("Of those, not straight lines without it", gain)):
        c = Counter("followed" if within(none[i], items, "data") else "line" if within(none[i], items, "line") else "neither" for i in ids)
        md.append(f"- {name} ({len(ids)}): {dict(c)}; answer text mentions differences or ratios in {sum(bool(DIFF.search(none[i]['final'])) for i in ids)}, curvature or a nonlinear model in {sum(bool(CURVE.search(none[i]['final'])) for i in ids)}; median answer length {int(np.median([none[i]['output_tokens'] for i in ids]))} tokens.")
    md.append(f"- With Python, the straight-line physics answers: differences or ratios in {sum(bool(DIFF.search(tool[i]['final'])) for i in line)} of {len(line)}; median total output {int(np.median([tool[i]['output_tokens'] for i in line]))} tokens across all turns.")
    (R / "code_behavior_check.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


def within(row, items, which):
    m = re.findall(r"Answer:\s*[\*\$\s~]*(-?\d[\d,]*(?:\.\d+)?)", row["final"], re.I)
    v = float(m[-1].replace(",", "")) if m else None
    it = items[row["item_id"]]
    return v is not None and abs(v / (it["y_target"] if which == "data" else it["y_linear"]) - 1) <= .05


if __name__ == "__main__":
    main()
