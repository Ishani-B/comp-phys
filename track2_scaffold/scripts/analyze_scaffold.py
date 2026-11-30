import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
RESULTS = ROOT / "results"
REPL = REPO / "repl_control"
TAGS = ["A", "B"]
PERCENT = re.compile(r"percent|% ?error|relative error|rel_?err|pct", re.I)

sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPL / "scripts"))
from analyze_repl import load, mcnemar, spec_parse, within
from classify_code import classify
from code_behavior_check import CITES_FIT, CURVE, R_STAT, RESID_ARRAY
from score import extract_answer


def families(codes):
    return set().union(*[classify(c)["families"] for c in codes]) if codes else set()


def profile(ids, eps, snips):
    out = Counter()
    for i in ids:
        src = "\n".join(s["code"] for s in snips.get(i, []))
        stdout = "\n".join(s["result"].get("stdout") or "" for s in snips.get(i, []) if s["executed"])
        prints = " ".join(re.findall(r"print\(.*\)", src))
        fams = families([s["code"] for s in snips.get(i, [])])
        out["n"] += 1
        out["no Python call"] += eps[i]["n_tool_calls"] == 0
        out["one tool call"] += eps[i]["n_tool_calls"] == 1
        out["straight line was the only model"] += fams == {"linear"}
        out["fit two or more model families"] += len(fams) >= 2
        out["tested a power law"] += "power" in fams
        out["tested a polynomial of degree 2+"] += "poly" in fams
        out["tested any nonlinear model"] += bool(fams - {"linear"})
        out["printed residuals"] += bool(RESID_ARRAY.search(prints) or RESID_ARRAY.search(stdout))
        out["printed residuals or percent error"] += bool(RESID_ARRAY.search(prints) or RESID_ARRAY.search(stdout) or PERCENT.search(prints) or PERCENT.search(stdout))
        out["printed an R or R2"] += bool(R_STAT.search(prints))
        out["answer cites the fit statistic as support"] += bool(CITES_FIT.search(eps[i]["final"]))
        out["answer mentions curvature or a nonlinear model"] += bool(CURVE.search(eps[i]["final"]))
        out["answer mentions Hooke"] += "hooke" in eps[i]["final"].lower()
    return out


def main():
    items = {i["item_id"]: i for i in load(REPO / "track1_mech_interp_v2" / "data" / "pairs_springs.jsonl")}
    eps = {e["episode_id"]: e for e in load(RESULTS / "episodes.jsonl")}
    snips = {}
    for s in load(RESULTS / "snippets.jsonl") if (RESULTS / "snippets.jsonl").exists() else []:
        snips.setdefault(s["episode_id"], []).append(s)
    base_eps = {e["episode_id"]: e for e in load(REPL / "results" / "episodes.jsonl") if e["wording"] == "physics"}
    base_snips = {}
    for s in load(REPL / "results" / "snippets.jsonl"):
        if s["episode_id"] in base_eps:
            base_snips.setdefault(s["episode_id"], []).append(s)
    rows, disagree = [], []
    for e in eps.values():
        it = items[e["item_id"]]
        spec, study = spec_parse(e["final"]), extract_answer(e["final"] or "")[0]
        if spec != study:
            disagree.append((e["episode_id"], spec, study))
        fams = families([s["code"] for s in snips.get(e["episode_id"], [])])
        rows.append({"episode_id": e["episode_id"], "item_id": e["item_id"], "scaffold": e["scaffold"], "law_type": e["law_type"], "alpha": e["alpha"], "spec": spec, "study": study,
                     "followed_spec": within(spec, it["y_target"]), "line_spec": within(spec, it["y_linear"]), "followed_study": within(study, it["y_target"]), "line_study": within(study, it["y_linear"]),
                     "n_tool_calls": e["n_tool_calls"], "done_reason": e["done_reason"], "families": "|".join(sorted(fams))})
    with open(RESULTS / "scored.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    base = {}
    for e in base_eps.values():
        v = spec_parse(e["final"])
        it = items[e["item_id"]]
        base[e["item_id"]] = (within(v, it["y_target"]), within(v, it["y_linear"]), e["law_type"], e["episode_id"])
    out = {"n": len(rows), "parser_disagreements": disagree, "tests": {}}
    md = ["# Track 2: falsification scaffolds (physics wording, with Python, Crusoe)", "", f"{len(rows)} episodes. The two parsers disagreed on {len(disagree)} answers.", "",
          "## Slight springs (24 per condition, 5% bands)", "", "| Condition | Followed | Straight line | Neither |", "|---|---|---|---|"]

    def line(label, trio):
        md.append(f"| {label} | {trio[0]} | {trio[1]} | {trio[2]} |")

    bs = [v for v in base.values() if v[2] == "slight"]
    line("Python, no scaffold (baseline)", (sum(v[0] for v in bs), sum(v[1] for v in bs), sum(not v[0] and not v[1] for v in bs)))
    for tag in TAGS:
        for key in ("spec", "study"):
            x = [r for r in rows if r["scaffold"] == tag and r["law_type"] == "slight"]
            line(f"Scaffold {tag} ({key} parser)", (sum(r[f"followed_{key}"] for r in x), sum(r[f"line_{key}"] for r in x), sum(not r[f"followed_{key}"] and not r[f"line_{key}"] for r in x)))
    md += ["", "## Real springs (8 per condition)", "", "| Condition | Followed |", "|---|---|", f"| Python, no scaffold (baseline) | {sum(v[0] for v in base.values() if v[2] == 'real')} |"]
    for tag in TAGS:
        x = [r for r in rows if r["scaffold"] == tag and r["law_type"] == "real"]
        md.append(f"| Scaffold {tag} | {sum(r['followed_spec'] for r in x)} of {len(x)} |")
    for tag in TAGS:
        x = {r["item_id"]: r for r in rows if r["scaffold"] == tag and r["law_type"] == "slight"}
        for nm, idx, key in (("followed", 0, "followed_spec"), ("straight line", 1, "line_spec")):
            out["tests"][f"{tag} vs baseline|{nm}"] = mcnemar([bool(x[i][key]) for i in x], [bool(base[i][idx]) for i in x])
    xa = {r["item_id"]: r for r in rows if r["scaffold"] == "A" and r["law_type"] == "slight"}
    xb = {r["item_id"]: r for r in rows if r["scaffold"] == "B" and r["law_type"] == "slight"}
    for nm, key in (("followed", "followed_spec"), ("straight line", "line_spec")):
        out["tests"][f"B vs A|{nm}"] = mcnemar([bool(xb[i][key]) for i in xa], [bool(xa[i][key]) for i in xa])
    groups = {"baseline": ([v[3] for v in base.values() if v[2] == "slight"], base_eps, base_snips)}
    for tag in TAGS:
        groups[f"scaffold {tag}"] = ([r["episode_id"] for r in rows if r["scaffold"] == tag and r["law_type"] == "slight"], eps, snips)
    profs = {k: profile(*v) for k, v in groups.items()}
    md += ["", "## What the code did (24 slight-spring episodes per condition)", "", "| | " + " | ".join(profs) + " |", "|---|" + "---|" * len(profs)]
    for key in [k for k in profs["baseline"] if k != "n"]:
        md.append(f"| {key} | " + " | ".join(str(profs[p][key]) for p in profs) + " |")
    md += ["", "Straight-line answers among episodes that did or did not print residuals or percent error, and that tested any nonlinear model:", "", "| Condition | Printed residual/error: line | Not printed: line | Tested nonlinear: line | Not tested: line |", "|---|---|---|---|---|"]
    for name, (ids, E, S) in groups.items():
        c = Counter()
        for i in ids:
            src = "\n".join(s["code"] for s in S.get(i, []))
            so = "\n".join(s["result"].get("stdout") or "" for s in S.get(i, []) if s["executed"])
            pr = " ".join(re.findall(r"print\(.*\)", src))
            res = bool(RESID_ARRAY.search(pr) or RESID_ARRAY.search(so) or PERCENT.search(pr) or PERCENT.search(so))
            nl = bool(families([s["code"] for s in S.get(i, [])]) - {"linear"})
            item = E[i]["item_id"]
            is_line = base[item][1] if name == "baseline" else next(r["line_spec"] for r in rows if r["episode_id"] == i)
            c[("res", res, is_line)] += 1
            c[("nl", nl, is_line)] += 1
        f = lambda k, v: f"{c[(k, v, True)]} of {c[(k, v, True)] + c[(k, v, False)]}"
        md.append(f"| {name} | {f('res', True)} | {f('res', False)} | {f('nl', True)} | {f('nl', False)} |")
    (RESULTS / "analysis.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    json.dump(out, open(RESULTS / "analysis.json", "w"), indent=1, default=str)
    print("\n".join(md))
    print(json.dumps(out["tests"]), "| disagreements", disagree)


if __name__ == "__main__":
    main()
