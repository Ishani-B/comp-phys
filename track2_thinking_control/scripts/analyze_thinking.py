"""Score and analyze the thinking-mode control exactly as registered in PLAN.md.

    python3 track2_thinking_control/scripts/analyze_thinking.py              # needs results/episodes.jsonl
    python3 track2_thinking_control/scripts/analyze_thinking.py --baselines  # only recompute the thinking-off baselines

Trace labels are read from results/audit/trace_labels.csv (episode_id, label, quote, note) when it exists.
"""

import csv
import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
R = ROOT / "results"
sys.path.insert(0, str(REPO / "repl_control" / "scripts"))
sys.path.insert(0, str(REPO / "scripts"))
import code_behavior_check as cb  # noqa: E402
from analyze_confirmatory import holm, wilson  # noqa: E402
from analyze_repl import mcnemar, spec_parse, within  # noqa: E402
from classify_code import classify, classify_episode  # noqa: E402
from score import extract_answer  # noqa: E402

NT, PY = "no_tool_physics_thinking", "python_physics_baseline_thinking"
OFF_NT, OFF_PY = "no_tool_physics", "python_physics_baseline"
LABELS = {"a": "never noticed curvature", "b": "noticed curvature or point errors and kept the line", "c": "switched models after seeing output"}
NOTICE = re.compile(r"non-?linear|curv|not (?:perfectly |exactly |quite |strictly )?(?:linear|constant|proportional)|diminish|decreas\w* (?:rate|slope|increment|difference)|increas\w* (?:rate|slope|increment|difference)|slight(?:ly)? (?:bend|curv|non)|power[- ]law|residual|deviat|doesn't (?:perfectly )?fit|not a perfect", re.I)


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def score(e, items):
    it = items[e["item_id"]]
    v, s = extract_answer(e["final"] or "")[0], spec_parse(e["final"] or "")
    f, line = within(v, it["y_target"]), within(v, it["y_linear"])
    return {"item_id": e["item_id"], "law_type": it["law_type"], "alpha": it["alpha"], "value": v, "spec": s, "agree": v == s, "followed": f, "line": line, "neither": not f and not line,
            "followed_spec": within(s, it["y_target"]), "line_spec": within(s, it["y_linear"]), "done_reason": e["done_reason"]}


def items_():
    return {i["item_id"]: i for i in load(REPO / "track1_mech_interp_v2" / "data" / "pairs_springs.jsonl")}


def baselines(items):
    """Thinking-off, physics wording, from the saved episodes: {condition: {item_id: scored}}."""
    nt = load(REPO / "repl_control" / "results" / "no_tool_crusoe" / "episodes.jsonl")
    py = load(REPO / "repl_control" / "results" / "episodes.jsonl")
    return {c: {e["item_id"]: score(e, items) for e in es if e["wording"] == "physics"} for c, es in ((OFF_NT, nt), (OFF_PY, py))}


def counts(d, law="slight"):
    x = [r for r in d.values() if r["law_type"] == law]
    return {"n": len(x), "followed": sum(r["followed"] for r in x), "line": sum(r["line"] for r in x), "neither": sum(r["neither"] for r in x)}


def paired(a, b, key):
    """a against b on the same slight items: (only a, only b, exact p)."""
    ids = sorted(i for i in a if i in b and a[i]["law_type"] == "slight")
    return mcnemar([a[i][key] for i in ids], [b[i][key] for i in ids])


def behaviour(e, snips):
    codes = [s["code"] for s in snips]
    out = "\n".join(s["result"].get("stdout") or "" for s in snips)
    prints = " ".join(re.findall(r"print\(.*\)", "\n".join(codes)))
    fams = set().union(*[classify(c)["families"] for c in codes]) if codes else set()
    return {"label": classify_episode(codes)["label"], "families": sorted(fams), "linear_only": fams == {"linear"}, "nonlinear": bool(fams - {"linear"}), "two_families": len(fams) >= 2, "tool_calls": e["n_tool_calls"],
            "residuals_printed": bool(cb.RESID_ARRAY.search(prints) or cb.RESID_ARRAY.search(out)), "r2_printed": bool(cb.R_STAT.search(prints)), "r2_cited": bool(cb.CITES_FIT.search(e["final"] or "")), "curvature_in_reply": bool(cb.CURVE.search(e["final"] or "")),
            "reasoning_tokens": e["reasoning_tokens"], "output_tokens": e["output_tokens"], "trace_chars": e["trace_chars"], "notices_in_trace": bool(NOTICE.search("\n".join(t["text"] for t in e["traces"])))}


def reading(py_on, real_on):
    """The registered reading, with Track 2's cutoffs."""
    k = py_on["line"]
    what = "eliminates the collapse" if k <= 3 else "reduces it" if k <= 8 else "does not fix it"
    return what + ("" if real_on["followed"] >= 7 else "; costly: real springs fell below 7 of 8")


def analyze():
    items = items_()
    off = baselines(items)
    eps = load(R / "episodes.jsonl")
    snips = {}
    for s in load(R / "snippets.jsonl"):
        snips.setdefault(s["episode_id"], []).append(s)
    on = {c: {e["item_id"]: score(e, items) for e in eps if e["condition"] == c} for c in (NT, PY)}
    beh = {e["episode_id"]: behaviour(e, snips.get(e["episode_id"], [])) for e in eps}
    cells = {**off, **on}
    tests = {"P1": ("Python, thinking on against off: straight lines", PY, OFF_PY), "P2": ("no tool, thinking on against off: straight lines", NT, OFF_NT), "P3": ("thinking on, Python against no tool: straight lines", PY, NT)}
    out = {"table": {c: {"slight": counts(d), "real": counts(d, "real")} for c, d in cells.items()}, "tests": {}, "descriptive": {}, "n": len(eps),
           "parser_disagreements": [f"{i}|{c}" for c, d in on.items() for i, r in d.items() if not r["agree"]], "cut_off": [e["episode_id"] for e in eps if e["done_reason"] == "length"], "no_number": [f"{i}|{c}" for c, d in on.items() for i, r in d.items() if r["value"] is None]}
    ps = []
    for k, (name, a, b) in tests.items():
        x, y, p = paired(cells[a], cells[b], "line")
        out["tests"][k] = {"name": name, "gained": x, "lost": y, "p": p}
        ps.append(p)
    for k, a in zip(tests, holm(ps)):
        out["tests"][k]["p_holm"] = a
    for k, (name, a, b) in tests.items():
        x, y, p = paired(cells[a], cells[b], "followed")
        out["descriptive"][k] = {"name": name.replace("straight lines", "followed"), "gained": x, "lost": y, "p": p}
    T = out["table"]
    out["amplification"] = {"off": T[OFF_PY]["slight"]["line"] - T[OFF_NT]["slight"]["line"], "on": T[PY]["slight"]["line"] - T[NT]["slight"]["line"]}
    out["reading"] = reading(T[PY]["slight"], T[PY]["real"])
    out["behaviour"] = beh
    lp = R / "audit" / "trace_labels.csv"
    out["audit"] = list(csv.DictReader(open(lp, encoding="utf-8"))) if lp.exists() else []
    return out, on, eps


def report(o, on):
    T = o["table"]
    row = lambda n, c: f"| {n} | {T[c]['slight']['followed']} | {T[c]['slight']['line']} | {T[c]['slight']['neither']} | {T[c]['real']['followed']}/{T[c]['real']['n']} |"
    L = ["# Thinking-mode control: analysis", "", f"{o['n']} episodes. Parser disagreements: {len(o['parser_disagreements'])}. Cut off: {len(o['cut_off'])}. No number: {len(o['no_number'])}. **Registered reading (Python, thinking on): {o['reading']}.**", "",
         "## Tool by thinking: physics wording, 24 slight springs (5% bands)", "", "| Condition | Followed | Straight line | Neither | Real springs followed |", "|---|---|---|---|---|",
         row("No tool, thinking off", OFF_NT), row("No tool, thinking on", NT), row("Python, thinking off", OFF_PY), row("Python, thinking on", PY), "",
         f"Straight lines added by the tool: {o['amplification']['off']} with thinking off, {o['amplification']['on']} with thinking on.", "",
         "| Test (paired, exact, Holm across 3) | Gained | Lost | p | Holm p |", "|---|---|---|---|---|"]
    L += [f"| {k} {t['name']} | {t['gained']} | {t['lost']} | {t['p']:.3g} | {t['p_holm']:.3g} |" for k, t in o["tests"].items()]
    L += ["", "Followed (descriptive, not corrected): " + "; ".join(f"{t['name']}: {t['gained']} gained, {t['lost']} lost, p = {t['p']:.3g}" for t in o["descriptive"].values()) + ".", "", "## What the code did (Python, thinking on)", "", "| | Slight, straight line | Slight, followed | Slight, neither | Real |", "|---|---|---|---|---|"]
    groups = {"line": [i for i, r in on[PY].items() if r["law_type"] == "slight" and r["line"]], "followed": [i for i, r in on[PY].items() if r["law_type"] == "slight" and r["followed"]], "neither": [i for i, r in on[PY].items() if r["law_type"] == "slight" and r["neither"]], "real": [i for i, r in on[PY].items() if r["law_type"] == "real"]}
    B = {g: [o["behaviour"][f"{i}|{PY}"] for i in ids] for g, ids in groups.items()}
    L.append("| episodes | " + " | ".join(str(len(b)) for b in B.values()) + " |")
    for k, n in (("linear_only", "linear model only"), ("nonlinear", "any nonlinear model"), ("two_families", "two or more families"), ("residuals_printed", "residuals printed"), ("r2_printed", "R or R² printed"), ("r2_cited", "R² cited in the reply"), ("curvature_in_reply", "reply mentions curvature"), ("notices_in_trace", "trace matches a curvature or misfit word (automatic)")):
        L.append(f"| {n} | " + " | ".join(str(sum(x[k] for x in b)) for b in B.values()) + " |")
    med = lambda b, k: f"{statistics.median(x[k] for x in b):g}" if b else "n/a"
    L.append("| median tool calls | " + " | ".join(med(b, "tool_calls") for b in B.values()) + " |")
    L.append("| median output tokens, all turns | " + " | ".join(med(b, "output_tokens") for b in B.values()) + " |")
    L.append("| median reported thinking tokens (undercounts, see PLAN) | " + " | ".join(med(b, "reasoning_tokens") for b in B.values()) + " |")
    L.append("| median trace characters | " + " | ".join(med(b, "trace_chars") for b in B.values()) + " |")
    if o["audit"]:
        L += ["", "## Trace audit of the straight-line answers", "", "Labels from two separate passes by fresh instances of the AI assistant, with disagreements settled by the assistant that ran the study (`results/audit/`). Every quote is checked to be verbatim in the saved transcript.", "", "| Class | Python, thinking on | No tool, thinking on |", "|---|---|---|"]
        c = {cond: Counter(a["label"] for a in o["audit"] if a["episode_id"].endswith("|" + cond)) for cond in (PY, NT)}
        L += [f"| ({k}) {n} | {c[PY][k]} | {c[NT][k]} |" for k, n in LABELS.items()]
        L += ["", "| Episode | Class | Quote from the transcript | Note |", "|---|---|---|---|"]
        L += [f"| {a['episode_id']} | {a['label']} | {a['quote'].replace('|', '/')} | {a['note'].replace('|', '/')} |" for a in o["audit"]]
    return "\n".join(L) + "\n"


def main():
    if "--baselines" in sys.argv:
        for c, d in baselines(items_()).items():
            print(c, counts(d), "real", counts(d, "real"), "parsers agree", all(r["agree"] for r in d.values()))
        return
    o, on, eps = analyze()
    with open(R / "scored.csv", "w", newline="", encoding="utf-8") as f:
        rows = [{"condition": c, **r, **{k: json.dumps(v) if isinstance(v, list) else v for k, v in o["behaviour"][f"{i}|{c}"].items()}} for c, d in on.items() for i, r in d.items()]
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    json.dump(o, open(R / "analysis.json", "w"), indent=1, default=str)
    (ROOT / "analysis.md").write_text(report(o, on), encoding="utf-8")
    print(report(o, on))


if __name__ == "__main__":
    main()
