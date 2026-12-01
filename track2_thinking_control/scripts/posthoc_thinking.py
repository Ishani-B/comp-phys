"""Post hoc, exploratory numbers for the thinking-mode control. Nothing here was registered, except the no-cut-off sensitivity, which the plan announced as descriptive. Writes results/posthoc.json."""

import json
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_thinking as an  # noqa: E402

NT, PY = an.NT, an.PY
SEARCH = re.compile(r"[^\n]*(?:problem online|[Ss]earching (?:for|\.\.\.)|[Ff]ound a similar problem)[^\n]*")


def main():
    o, on, eps = an.analyze()
    items = an.items_()
    cells = {**an.baselines(items), **on}
    E = {e["episode_id"]: e for e in eps}
    sn = {}
    for s in an.load(an.R / "snippets.jsonl"):
        sn.setdefault(s["episode_id"], []).append(s)
    off_sn = {}
    for s in an.load(an.REPO / "repl_control" / "results" / "snippets.jsonl"):
        if s["episode_id"].endswith("|physics"):
            off_sn.setdefault(s["episode_id"].split("|")[0], []).append(s)
    slight = sorted(i for i in on[PY] if on[PY][i]["law_type"] == "slight")
    cut = {e.split("|")[0] for e in o["cut_off"]}
    out = {"cut_off_items": sorted(cut), "without_cut_off": {}}
    for k, (name, a, b) in {"P1": ("Python, on against off", PY, an.OFF_PY), "P2": ("no tool, on against off", NT, an.OFF_NT), "P3": ("thinking on, Python against no tool", PY, NT)}.items():
        keep = [i for i in slight if not (NT in (a, b) and i in cut)]
        x, y, p = an.mcnemar([cells[a][i]["line"] for i in keep], [cells[b][i]["line"] for i in keep])
        f = an.mcnemar([cells[a][i]["followed"] for i in keep], [cells[b][i]["followed"] for i in keep])
        out["without_cut_off"][k] = {"items": len(keep), "line": [sum(cells[a][i]["line"] for i in keep), sum(cells[b][i]["line"] for i in keep)], "line_gained": x, "line_lost": y, "line_p": p, "followed": [sum(cells[a][i]["followed"] for i in keep), sum(cells[b][i]["followed"] for i in keep)], "followed_p": f[2]}

    def first(scripts):
        for s in scripts:
            fam = an.classify(s["code"])["families"]
            if fam:
                return "straight line only" if fam == {"linear"} else "straight line and another" if "linear" in fam else "other form only"
        return "no model"
    out["first_model"] = {"on": dict(Counter(first(sn.get(f"{i}|{PY}", [])) for i in slight)), "off": dict(Counter(first(off_sn.get(i, [])) for i in slight))}
    out["families_tried"] = {"on": {"linear only": sum(o["behaviour"][f"{i}|{PY}"]["linear_only"] for i in slight), "power law": sum("power" in o["behaviour"][f"{i}|{PY}"]["families"] for i in slight), "two or more": sum(o["behaviour"][f"{i}|{PY}"]["two_families"] for i in slight)},
                             "off": {"linear only": sum(set().union(*[an.classify(s["code"])["families"] for s in off_sn.get(i, [])] or [set()]) == {"linear"} for i in slight), "power law": sum("power" in set().union(*[an.classify(s["code"])["families"] for s in off_sn.get(i, [])] or [set()]) for i in slight), "two or more": sum(len(set().union(*[an.classify(s["code"])["families"] for s in off_sn.get(i, [])] or [set()])) >= 2 for i in slight)}}
    out["calls"] = {"on": statistics.median(len(sn.get(f"{i}|{PY}", [])) for i in slight), "off": statistics.median(len(off_sn.get(i, [])) for i in slight), "on_at_limit": sum(E[f"{i}|{PY}"]["n_tool_calls"] >= 5 for i in slight)}
    out["tokens"] = {}
    for c in (NT, PY):
        for law in ("slight", "real"):
            x = [E[f"{i}|{c}"] for i, r in on[c].items() if r["law_type"] == law]
            out["tokens"][f"{c}|{law}"] = {"median_output_tokens": statistics.median(e["output_tokens"] for e in x), "median_trace_chars": statistics.median(e["trace_chars"] for e in x), "median_reported_thinking": statistics.median(e["reasoning_tokens"] for e in x), "max_output_tokens": max(e["output_tokens"] for e in x)}
    out["collapses"] = {c: sorted(i for i in slight if on[c][i]["line"]) for c in (NT, PY)}
    out["collapse_exponents"] = {c: sorted(items[i]["alpha"] for i in v) for c, v in out["collapses"].items()}
    by = lambda c: {str(a): [sum(cells[c][i]["line"] for i in slight if items[i]["alpha"] == a), sum(items[i]["alpha"] == a for i in slight)] for a in sorted({items[i]["alpha"] for i in slight})}
    out["lines_by_exponent"] = {c: by(c) for c in cells}
    out["python_off_lines_now"] = dict(Counter("followed" if on[PY][i]["followed"] else "line" if on[PY][i]["line"] else "neither" for i in slight if cells[an.OFF_PY][i]["line"]))
    out["neither_python_on"] = [{"item": i, "alpha": items[i]["alpha"], "value": on[PY][i]["value"], "target": items[i]["y_target"]} for i in slight if on[PY][i]["neither"]]
    def shown(i):
        """Did any script print a number within 1% of the data's answer?"""
        text = "\n".join(x["result"].get("stdout") or "" for x in sn.get(f"{i}|{PY}", []))
        return any(abs(float(t) / items[i]["y_target"] - 1) <= .01 for t in re.findall(r"-?\d+\.\d+(?:[eE][-+]?\d+)?|-?\d+", text))
    out["right_answer_printed"] = {g: [sum(shown(i) for i in ids), len(ids)] for g, ids in (("line", [i for i in slight if on[PY][i]["line"]]), ("followed", [i for i in slight if on[PY][i]["followed"]]), ("neither", [i for i in slight if on[PY][i]["neither"]]))}
    out["line_episodes_that_fit_a_power_law"] = sum("power" in o["behaviour"][f"{i}|{PY}"]["families"] for i in slight if on[PY][i]["line"])
    said = lambda e: bool(an.cb.CURVE.search(e["final"] or ""))
    out["reply_mentions_curvature_or_other_model"] = {c: {g: [sum(said(E[f"{i}|{c}"]) for i in slight if on[c][i][g]), sum(on[c][i][g] for i in slight)] for g in ("line", "followed")} for c in (NT, PY)}
    out["claimed_online_search"] = {e["episode_id"]: [m.group(0).strip()[:200] for t in e["traces"] for m in SEARCH.finditer(t["text"])] for e in eps if any(SEARCH.search(t["text"]) for t in e["traces"])}
    out["line_first_turn"] = {"on": sum(bool(sn.get(f"{i}|{PY}")) and "linear" in an.classify(sn[f"{i}|{PY}"][0]["code"])["families"] for i in slight)}
    lab = o["audit"]
    out["audit"] = {"agreement": [sum(r["label_A"] == r["label_B"] for r in lab), len(lab)], "python": dict(Counter(r["label"] for r in lab if r["episode_id"].endswith(PY))), "no_tool": dict(Counter(r["label"] for r in lab if r["episode_id"].endswith(NT))), "why_python": dict(Counter(r["why_line"] for r in lab if r["episode_id"].endswith(PY))), "why_no_tool": dict(Counter(r["why_line"] for r in lab if r["episode_id"].endswith(NT)))}
    json.dump(out, open(an.R / "posthoc.json", "w"), indent=1)
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
