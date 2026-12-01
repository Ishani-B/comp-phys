"""Recount the thinking-mode control from the raw replies with separate code, and check it against the plan.

    python3 track2_thinking_control/scripts/verify_thinking.py            # add --rerun to execute every saved script again
"""

import csv
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
R = ROOT / "results"
NT, PY = "no_tool_physics_thinking", "python_physics_baseline_thinking"
TOOL = "\n\nYou can run Python code with the run_python tool (numpy and scipy are available), up to 5 times."
res = []
jl = lambda p: [json.loads(x) for x in open(p, encoding="utf-8")]


def check(name, ok):
    res.append((name, bool(ok)))
    if not ok:
        print("FAIL", name)


def number(text):
    """Separate parser: the first number on the line of the last 'Answer:'."""
    t = re.sub(r"[*_`$\\]", "", text or "")
    k = t.lower().rfind("answer:")
    for line in (t[k + 7:].split("\n") if k >= 0 else []):
        if line.strip():
            m = re.search(r"-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|-?\.\d+", line)
            return float(m.group().replace(",", "")) if m else None
    return None


near = lambda v, t: v is not None and abs(v - t) <= 0.05 * abs(t)


def exact(x, y):
    n = x + y
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(x, y) + 1)) / 2 ** n) if n else 1.0


def user(prompt):
    return prompt.split("<|turn>user\n", 1)[1].split("<turn|>", 1)[0]


def main():
    plan = (ROOT / "PLAN.md").read_text(encoding="utf-8")
    before = plan.split("\n## Outcome")[0].rstrip("\n") + "\n"
    check("the plan before its outcome section is the one hashed before the run", hashlib.sha256(before.encode()).hexdigest() == (R / "plan_sha256_before_run.txt").read_text().split()[0])
    fps = re.findall(r"- `([^`]+)`: `([0-9a-f]{64})`", before)
    check("14 fingerprints, all matching", len(fps) == 14 and all(hashlib.sha256((REPO / f).read_bytes()).hexdigest() == h for f, h in fps))
    check("the smoke test passed and used an item outside the 32", json.loads((R / "smoke" / "smoke.json").read_text())["pass"])
    items = {i["item_id"]: i for i in jl(REPO / "track1_mech_interp_v2" / "data" / "pairs_springs.jsonl")}
    test = {i for i, r in items.items() if r["split"] == "test" and r["law_type"] in ("slight", "real")}
    eps, reqs, snips = jl(R / "episodes.jsonl"), jl(R / "requests.jsonl"), jl(R / "snippets.jsonl")
    check("64 episodes: each of the 32 items once per condition", len(eps) == 64 and {(e["item_id"], e["condition"]) for e in eps} == {(i, c) for i in test for c in (NT, PY)})
    smoke_tables = {json.dumps(e["messages"][0]["content"]) for e in jl(R / "smoke" / "episodes.jsonl")}
    check("the smoke prompts are not among the 64", not smoke_tables & {json.dumps(e["messages"][0]["content"]) for e in eps})
    turns = [t for e in eps for t in e["raw"]]
    by = {q["response_id"]: q for q in reqs}
    check("every reply is Gemma 4 31B from Crusoe and has its saved request", all(t["model"].startswith("google/gemma-4-31b-it") and t["provider"] == "Crusoe" and t["id"] in by for t in turns) and len({t["id"] for t in turns}) == len(turns))
    check("every request: thinking on, temperature 0, seed 0, 16384 tokens, Crusoe only", all(q["body"]["reasoning"] == {"enabled": True} and (q["body"]["temperature"], q["body"]["seed"], q["body"]["max_tokens"]) == (0.0, 0, 16384) and q["body"]["provider"] == {"order": ["crusoe"], "allow_fallbacks": False, "require_parameters": True} for q in reqs))
    check("no-tool requests carry no tool; Python requests carry run_python only", all(("tools" in q["body"]) == (PY in q["episode_id"]) and all(t["function"]["name"] == "run_python" for t in q["body"].get("tools", [])) for q in reqs))
    check("every first reply has a thinking trace", all(e["traces"][0]["text"].strip() for e in eps))
    off_py = {e["item_id"]: e for e in jl(REPO / "repl_control/results/episodes.jsonl") if e["wording"] == "physics"}
    off_nt = {e["item_id"]: e for e in jl(REPO / "repl_control/results/no_tool_crusoe/episodes.jsonl") if e["wording"] == "physics"}
    bad = {k: 0 for k in ("prompt", "final", "trace", "code", "thoughts", "calls")}
    sn = {}
    for s in snips:
        sn.setdefault(s["episode_id"], []).append(s)
    for e in eps:
        want = user(items[e["item_id"]]["physics_prompt"]) + (TOOL if e["condition"] == PY else "")
        bad["prompt"] += e["messages"][0]["content"] != want or any(by[t["id"]]["body"]["messages"][0]["content"] != want for t in e["raw"]) or want != (off_py[e["item_id"]]["messages"][0]["content"] if e["condition"] == PY else off_nt[e["item_id"]]["prompt"])
        msgs = [t["choices"][0]["message"] for t in e["raw"]]
        bad["final"] += e["final"] != ("" if msgs[-1].get("tool_calls") else (msgs[-1].get("content") or ""))
        bad["trace"] += [t["text"] for t in e["traces"]] != [m.get("reasoning") or "" for m in msgs]
        codes = [json.loads(c["function"]["arguments"]).get("code") for m in msgs for c in (m.get("tool_calls") or [])]
        saved = [s["code"] for s in sn.get(e["episode_id"], []) if s["executed"]]
        bad["code"] += codes[:len(saved)] != saved or saved != [s["code"] for s in e["snippets"] if s["executed"]]
        bad["calls"] += len(sn.get(e["episode_id"], [])) > 5 or e["n_tool_calls"] > 5
        for k, t in enumerate(e["raw"]):
            sent = [m.get("reasoning") for m in by[t["id"]]["body"]["messages"] if m["role"] == "assistant"]
            bad["thoughts"] += sent != [m.get("reasoning") for m in msgs[:k]]
    for k, n in (("prompt", "prompts sent are the baselines' prompts"), ("final", "saved final replies are the last raw turn"), ("trace", "saved traces are the raw reasoning"), ("code", "saved scripts are the raw tool calls"), ("calls", "at most 5 tool calls"), ("thoughts", "thoughts were passed back between tool calls in every turn")):
        check(f"{n} ({bad[k]} differ)", bad[k] == 0)
    sc = {(r["condition"], r["item_id"]): r for r in csv.DictReader(open(R / "scored.csv", encoding="utf-8"))}
    ana = json.load(open(R / "analysis.json"))
    S = {}
    for c, d in (("no_tool_physics", {i: e["final"] for i, e in off_nt.items()}), ("python_physics_baseline", {i: e["final"] for i, e in off_py.items()}), (NT, {e["item_id"]: e["final"] for e in eps if e["condition"] == NT}), (PY, {e["item_id"]: e["final"] for e in eps if e["condition"] == PY})):
        S[c] = {i: (number(t), near(number(t), items[i]["y_target"]), near(number(t), items[i]["y_linear"])) for i, t in d.items()}
    check("own parser agrees with the scored value in all 64", all((S[c][i][0] is None) == (r["value"] == "") and (S[c][i][0] is None or abs(S[c][i][0] - float(r["value"])) < 1e-9) for (c, i), r in sc.items()))
    slight = sorted(i for i in test if items[i]["law_type"] == "slight")
    real = sorted(test - set(slight))
    for c in S:
        f, l = sum(S[c][i][1] for i in slight), sum(S[c][i][2] for i in slight)
        n = sum(not S[c][i][1] and not S[c][i][2] for i in slight)
        t = ana["table"][c]
        check(f"{c}: 2x2 cell recounted ({f}, {l}, {n}; real {sum(S[c][i][1] for i in real)}/8)", (t["slight"]["followed"], t["slight"]["line"], t["slight"]["neither"], t["slight"]["n"], t["real"]["followed"]) == (f, l, n, 24, sum(S[c][i][1] for i in real)))
    check("thinking-off baselines are 13/6/5 and 7/16/1 with 8 of 8 real", [sum(S[c][i][k] for i in slight) for c in ("no_tool_physics", "python_physics_baseline") for k in (1, 2)] == [13, 6, 7, 16] and all(sum(S[c][i][1] for i in real) == 8 for c in ("no_tool_physics", "python_physics_baseline")))
    ps = {}
    for k, a, b in (("P1", PY, "python_physics_baseline"), ("P2", NT, "no_tool_physics"), ("P3", PY, NT)):
        x, y = sum(S[a][i][2] and not S[b][i][2] for i in slight), sum(S[b][i][2] and not S[a][i][2] for i in slight)
        ps[k] = exact(x, y)
        check(f"{k} counts and exact p recomputed ({x} gained, {y} lost)", (ana["tests"][k]["gained"], ana["tests"][k]["lost"]) == (x, y) and abs(ana["tests"][k]["p"] - ps[k]) < 1e-12)
    run, ok = 0.0, True
    for n, (p, k) in enumerate(sorted((p, k) for k, p in ps.items())):
        run = max(run, min(1.0, (3 - n) * p))
        ok &= abs(ana["tests"][k]["p_holm"] - run) < 1e-12
    check("Holm correction recomputed", ok)
    k = ana["table"][PY]["slight"]["line"]
    check("registered reading follows the cutoffs", ana["reading"].startswith("eliminates" if k <= 3 else "reduces" if k <= 8 else "does not"))
    cut = {e["episode_id"] for e in eps if any(t["choices"][0]["finish_reason"] == "length" for t in e["raw"])}
    check(f"cut-off list recounted ({len(cut)})", cut == set(ana["cut_off"]) and all(S[i.split("|")[1]][i.split("|")[0]][0] is None for i in cut))
    cost = sum(float((t.get("usage") or {}).get("cost") or 0) for t in turns)
    check(f"cost ${cost:.3f} matches the request ledger and is under $0.60", abs(cost - sum(q["cost"] for q in reqs)) < 1e-6 and cost < 0.60)
    want = {f"{i}|{c}" for c in (NT, PY) for i in slight if S[c][i][2]}
    lp = R / "audit" / "trace_labels.csv"
    if lp.exists():
        lab = list(csv.DictReader(open(lp, encoding="utf-8")))
        check("every straight-line answer on a slight item has exactly one audit label", sorted(r["episode_id"] for r in lab) == sorted(want) and all(r["label"] in "abc" for r in lab))
        full = {e["episode_id"]: "\n".join([t["text"] for t in e["traces"]] + [t["choices"][0]["message"].get("content") or "" for t in e["raw"]] + [s["code"] + (s["result"].get("stdout") or "") for s in e["snippets"]]) for e in eps}
        check("every audit quote is verbatim in the saved transcript", all(r["quote"] and r["quote"] in full[r["episode_id"]] and (not r["reason_quote"] or r["reason_quote"] in full[r["episode_id"]]) for r in lab))
    md = (ROOT / "analysis.md").read_text(encoding="utf-8")
    for n, c in (("No tool, thinking off", "no_tool_physics"), ("No tool, thinking on", NT), ("Python, thinking off", "python_physics_baseline"), ("Python, thinking on", PY)):
        t = ana["table"][c]
        check(f"'{n}' row is in analysis.md", f"| {n} | {t['slight']['followed']} | {t['slight']['line']} | {t['slight']['neither']} | {t['real']['followed']}/8 |" in md)
    hits = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file() and p.suffix != ".pyc" and re.search(rb"sk-or-[A-Za-z0-9]|sk-ant-[A-Za-z0-9]|Bearer [A-Za-z0-9]{8}|/Users/[a-z]", p.read_bytes())]
    check(f"no keys or personal paths in any file {hits}", not hits)
    if "--rerun" in sys.argv:
        sys.path.insert(0, str(REPO / "repl_control" / "scripts"))
        from sandbox import run_python
        go = [s for s in snips if s["executed"] and not s["result"]["timed_out"]]
        diff = [s["episode_id"] for s in go if run_python(s["code"])["stdout"] != s["result"]["stdout"]]
        check(f"rerunning {len(go)} scripts ({sum(bool(s['result'].get('timed_out')) for s in snips if s['executed'])} timed out in the run) gives the same output {diff}", not diff)
    print(f"{sum(o for _, o in res)} of {len(res)} checks passed")
    sys.exit(0 if all(o for _, o in res) else 1)


if __name__ == "__main__":
    main()
