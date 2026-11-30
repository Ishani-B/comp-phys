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
TOLERANCE = 0.05
ANSWER_PATTERN = re.compile(r"Answer:\s*[\*\$\s~≈=]*(-?\d[\d,]*(?:\.\d+)?)", re.IGNORECASE)
LABELS = ["no_python", "python_no_model", "linear_only", "nonlinear_only", "compared_multiple"]

sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from classify_code import classify_episode
from score import extract_answer


def spec_parse(text):
    m = ANSWER_PATTERN.findall(text or "")
    return float(m[-1].replace(",", "")) if m else None


def within(value, reference):
    return value is not None and abs(value - reference) / abs(reference) <= TOLERANCE


def mcnemar(a, b):
    x, y = sum(p and not q for p, q in zip(a, b)), sum(q and not p for p, q in zip(a, b))
    return x, y, (binomtest(x, x + y, 0.5).pvalue if x + y else 1.0)


def load(path):
    return [json.loads(l) for l in open(path, encoding="utf-8")]


def main():
    items = {i["item_id"]: i for i in load(REPO / "track1_mech_interp_v2" / "data" / "pairs_springs.jsonl")}
    eps, snips = load(RESULTS / "episodes.jsonl"), load(RESULTS / "snippets.jsonl") if (RESULTS / "snippets.jsonl").exists() else []
    codes = {}
    for s in snips:
        codes.setdefault(s["episode_id"], []).append(s["code"])
    rows, disagree = [], []
    for e in eps:
        it = items[e["item_id"]]
        spec, study = spec_parse(e["final"]), extract_answer(e["final"] or "")[0]
        if spec != study:
            disagree.append((e["episode_id"], spec, study))
        rec = {"episode_id": e["episode_id"], "item_id": e["item_id"], "law_type": e["law_type"], "alpha": e["alpha"], "wording": e["wording"], "spec": spec, "study": study,
               "followed_spec": within(spec, it["y_target"]), "line_spec": within(spec, it["y_linear"]), "followed_study": within(study, it["y_target"]), "line_study": within(study, it["y_linear"]),
               "n_tool_calls": e["n_tool_calls"], "done_reason": e["done_reason"], **classify_episode(codes.get(e["episode_id"], []))}
        rec["called_python"] = rec["n_tool_calls"] > 0
        rows.append(rec)
    with open(RESULTS / "scored.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=[k for k in rows[0] if k != "families"] + ["families"])
        w.writeheader()
        [w.writerow({**r, "families": "|".join(r["families"])}) for r in rows]

    v2 = load_baseline()
    out = {"n_episodes": len(rows), "parser_disagreements": disagree, "table": [], "tests": {}, "behaviour": {}}
    md = ["# Python REPL control", "", f"{len(rows)} episodes. The two parsers disagreed on {len(disagree)} answers.", "",
          "## Slight springs: no tool (v2) versus with Python (5% bands)", "", "| Wording | Condition | Followed data | Straight line | Neither |", "|---|---|---|---|---|"]
    pick = lambda w, lt: [r for r in rows if r["wording"] == w and r["law_type"] == lt]
    for w in ("physics", "neutral"):
        base = v2[w]
        md.append(f"| {w} | no tool (v2) | {sum(x[0] for x in base.values())}/{len(base)} | {sum(x[1] for x in base.values())}/{len(base)} | {sum(not x[0] and not x[1] for x in base.values())}/{len(base)} |")
        for key in ("spec", "study"):
            xs = pick(w, "slight")
            f, l = sum(r[f"followed_{key}"] for r in xs), sum(r[f"line_{key}"] for r in xs)
            md.append(f"| {w} | with Python ({key} parser) | {f}/{len(xs)} | {l}/{len(xs)} | {sum(not r[f'followed_{key}'] and not r[f'line_{key}'] for r in xs)}/{len(xs)} |")
            out["table"].append([w, key, f, l, len(xs)])
    xs = {w: {r["item_id"]: r for r in pick(w, "slight")} for w in ("physics", "neutral")}
    for w in ("physics", "neutral"):
        ids = [i for i in v2[w] if i in xs[w]]
        for nm, idx, key in (("followed", 0, "followed_spec"), ("straight line", 1, "line_spec")):
            a, b = [bool(v2[w][i][idx]) for i in ids], [bool(xs[w][i][key]) for i in ids]
            out["tests"][f"{w}|{nm}|tool vs no tool"] = mcnemar(b, a)
    ids = [i for i in xs["physics"] if i in xs["neutral"]]
    for nm, key in (("followed", "followed_spec"), ("straight line", "line_spec")):
        out["tests"][f"physics vs neutral with Python|{nm}"] = mcnemar([xs["physics"][i][key] for i in ids], [xs["neutral"][i][key] for i in ids])
    md += ["", "## Real springs (textbook is right; baseline physics from v2 Phase 3 at strength 0, neutral not run)", "", "| Wording | With Python followed | No tool |", "|---|---|---|"]
    for w in ("physics", "neutral"):
        r = pick(w, "real")
        md.append(f"| {w} | {sum(x['followed_spec'] for x in r)}/{len(r)} | {v2['real_physics'] if w == 'physics' else 'not run'} |")
    md += ["", "## What the code did", "", "| Wording | Law | " + " | ".join(LABELS) + " | Called Python | Used a power law | Printed residuals or error | Computed residuals or error |", "|---|---|" + "---|" * (len(LABELS) + 4)]
    for lt in ("slight", "real"):
        for w in ("physics", "neutral"):
            r = pick(w, lt)
            c = Counter(x["label"] for x in r)
            md.append(f"| {w} | {lt} | " + " | ".join(str(c[k]) for k in LABELS) + f" | {sum(x['called_python'] for x in r)} | {sum(x['used_power_law'] for x in r)} | {sum(x['error_printed'] for x in r)} | {sum(x['error_computed'] for x in r)} |")
            out["behaviour"][f"{lt}|{w}"] = {**c, "called_python": sum(x["called_python"] for x in r), "power_law": sum(x["used_power_law"] for x in r), "error_printed": sum(x["error_printed"] for x in r), "n": len(r)}
    md += ["", "## How behaviour relates to the answer (slight springs, both wordings)", "", "| Code behaviour | Episodes | Followed | Straight line |", "|---|---|---|---|"]
    for k in LABELS:
        r = [x for x in rows if x["law_type"] == "slight" and x["label"] == k]
        md.append(f"| {k} | {len(r)} | {sum(x['followed_spec'] for x in r)} | {sum(x['line_spec'] for x in r)} |")
    (RESULTS / "analysis.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    json.dump(out, open(RESULTS / "analysis.json", "w"), indent=1, default=str)
    print("\n".join(md))


def load_baseline():
    v = json.load(open(REPO / "track1_mech_interp_v2" / "results" / "phase2_prefix_validation.json", encoding="utf-8"))["rows"]
    out = {w: {r["item_id"]: (within(r["y_pred"], r["y_target"]), within(r["y_pred"], r["y_linear"])) for r in v if r["wording"] == w} for w in ("physics", "neutral")}
    g = [json.loads(l) for l in open(REPO / "track1_mech_interp_v2" / "results" / "phase3_generations.jsonl", encoding="utf-8")]
    real = [r for r in g if r["lambda"] == 0.0 and r["set"] == "control_real_springs"]
    out["real_physics"] = f"{sum(within(r['y_pred'], r['y_target']) for r in real)}/{len(real)}"
    return out


if __name__ == "__main__":
    main()
