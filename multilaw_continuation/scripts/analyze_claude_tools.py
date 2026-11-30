"""Analyze Claude's Python episodes exactly as in the Claude addendum of multilaw_continuation/PLAN.md.

    python3 multilaw_continuation/scripts/analyze_claude_tools.py     # writes results/claude_tools/analysis.md and .json
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_multilaw as am  # noqa: E402
import re  # noqa: E402

OUT = am.RESULTS / "claude_tools"
RE_ERR = re.compile(r"resid|percent|% ?error|rmse|mse|\br\^?2\b|r_?sq", re.I)


def load_rows(path):
    return am.ac.load(path)


def summarize(rows, snips):
    tool = {s: {r["item_id"]: r for r in rows if r["setting"] == s} for s in am.SETTINGS}
    out = {"table": {}, "tests": [], "behaviour": {}}
    for s in am.SETTINGS:
        for law in am.LAWS + ["all"]:
            for d in ("real", "slight"):
                rs = [r for r in tool[s].values() if (law == "all" or r["domain"] == law) and r["law_distance"] == d]
                c = Counter()
                for r in rs:
                    codes = [x["code"] for x in snips.get(r["call_id"], [])]
                    f = set().union(*[am.classify(c_)["families"] for c_ in codes]) if codes else set()
                    c["called python"] += bool(codes)
                    c["two or more families"] += len(f) >= 2
                    c["straight/other single family"] += len(f) == 1
                    c["any error or residual text"] += any(RE_ERR.search(x["code"] + (x["result"].get("stdout") or "")) for x in snips.get(r["call_id"], []))
                    c["tool calls"] += len(codes)
                out["table"][f"{s}|{law}|{d}"] = {**am.cell(rs), "textbook": sum(am.matches_textbook(r) for r in rs) if d == "slight" else 0, "behaviour": dict(c)}
    ids = [i for i in tool[am.SETTINGS[0]] if i in tool[am.SETTINGS[1]] and tool[am.SETTINGS[0]][i]["law_distance"] == "slight"]
    g = lambda s, f: [f(tool[s][i]) for i in ids]
    foll = lambda r: bool(r["followed"])
    s1 = am.mcnemar(g(am.SETTINGS[1], foll), g(am.SETTINGS[0], foll))
    s2 = am.mcnemar(g(am.SETTINGS[0], am.matches_textbook), g(am.SETTINGS[1], am.matches_textbook))
    tests = [{"id": "S1", "detail": f"scaffold B right and baseline wrong {s1[0]}, baseline right and scaffold B wrong {s1[1]}", "p": s1[2], "right_direction": s1[0] > s1[1]},
             {"id": "S2", "detail": f"baseline matched the textbook and scaffold B did not {s2[0]}, reverse {s2[1]}", "p": s2[2], "right_direction": s2[0] > s2[1]}]
    for t, a in zip(tests, am.ac.holm([t["p"] for t in tests])):
        t["p_holm"], t["supported"] = a, bool(a < 0.05 and t["right_direction"])
    out["tests"] = tests
    real_b = out["table"][f"{am.SETTINGS[1]}|all|real"]
    out["real_gate"] = real_b["k"] >= 15
    out["n_items"] = len(ids)
    n_sup = sum(t["supported"] for t in tests)
    out["reading"] = "generalizes" if n_sup == 2 and out["real_gate"] else ("partial" if n_sup else "no support")
    return out


def report(c, g, n):
    L = ["# Claude Sonnet 4.6 with Python (four laws, story wording)", "", f"{n} episodes. The Gemma columns are the registered Gemma run, shown for reference.", "",
         "| Law | Claude baseline slight | Claude baseline textbook | Claude scaffold B slight | Claude scaffold B textbook | Gemma baseline slight | Gemma scaffold B slight |", "|---|---|---|---|---|---|---|"]
    for law in am.LAWS + ["all"]:
        nm = am.NAMES.get(law, "All four")
        T, U = c["table"], g["table"]
        L.append(f"| {nm} | {am.pct(T[f'python_baseline|{law}|slight'])} | {T[f'python_baseline|{law}|slight']['textbook']} | {am.pct(T[f'python_scaffold_b|{law}|slight'])} | {T[f'python_scaffold_b|{law}|slight']['textbook']} | {am.pct(U[f'python_baseline|{law}|slight'])} | {am.pct(U[f'python_scaffold_b|{law}|slight'])} |")
    L += ["", f"Real laws: baseline {am.pct(c['table']['python_baseline|all|real'])}, scaffold B {am.pct(c['table']['python_scaffold_b|all|real'])}.", "", "| Test | Result | p | Holm p | Supported? |", "|---|---|---|---|---|"]
    for t in c["tests"]:
        L.append(f"| {t['id']} | {t['detail']} | {t['p']:.4g} | {t['p_holm']:.4g} | {'yes' if t['supported'] else 'no'} |")
    L += ["", f"Real-law gate (scaffold B at least 15 of 16): {'met' if c['real_gate'] else 'missed'}. Reading by the addendum's rule: **{c['reading']}**."]
    L += ["", "Code behaviour, slight items (of 48 per condition): called Python / at least two model families / any residual or error text.", ""]
    for s in am.SETTINGS:
        b = c["table"][f"{s}|all|slight"]["behaviour"]
        L.append(f"- {s}: {b['called python']} / {b['two or more families']} / {b['any error or residual text']}; mean calls {b['tool calls'] / 48:.1f}")
    return "\n".join(L) + "\n"


def main():
    rows = load_rows(OUT / "run_log.csv")
    gem = [r for r in load_rows(am.RESULTS / "run_log.csv") if r["setting"] in am.SETTINGS]

    def snip(p):
        d = defaultdict(list)
        for s in map(json.loads, open(p, encoding="utf-8")):
            d[s["call_id"]].append(s)
        return d

    c = summarize(rows, snip(OUT / "python_snippets.jsonl"))
    g = summarize(gem, snip(am.RESULTS / "python_snippets.jsonl"))
    json.dump({"claude": c, "gemma": g, "cost_usd": sum(float(r["cost_usd"] or 0) for r in rows)}, open(OUT / "analysis.json", "w"), indent=1, default=float)
    text = report(c, g, len(rows))
    (OUT / "analysis.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
