"""Recount every experiment from the raw JSONL files, without importing any scoring code.

    python3 writeup/paper/recount_raw.py     # prints each comparison; verify_manuscript.py runs the same checks

The answer parser here is separate from scripts/score.py and from the Track 1 parser. Where a run has no JSONL (the
first pilots and the Standard run, 2026-11-18/19), the run log's response column is the raw record and is recounted.
"""

import csv
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict

csv.field_size_limit(10 ** 9)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = lambda *a: os.path.join(ROOT, *a)
rows = lambda *a: list(csv.DictReader(open(P(*a), encoding="utf-8", newline="")))
jl = lambda *a: [json.loads(x) for x in open(P(*a), encoding="utf-8")]
G, C = "google/gemma-4-31b-it", "anthropic/claude-sonnet-4.6"


def num(text):
    """The number on the line of the last 'Answer:' (or the next line with one). Independent of the study's parsers."""
    if not text:
        return None
    t = re.sub(r"[*_`$]", "", text)
    at = t.lower().rfind("answer:")
    if at < 0:
        return None
    for line in t[at + 7:].split("\n"):
        if line.strip():
            m = re.search(r"-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?|-?\.\d+", line)
            return float(m.group().replace(",", "")) if m else None
    return None


def near(v, t):
    return v is not None and abs(v - float(t)) <= 0.05 * abs(float(t)) + 1e-12


def content(rec):
    """Final text of a raw record (single response or list of turns)."""
    r = rec["turns"][-1] if "turns" in rec else rec["response"]
    if isinstance(r, list):
        r = r[-1]
    if "choices" not in r:          # virtual-lab turns keep the API response one level down
        r = r["response"]
    return r["choices"][0]["message"].get("content") or ""


def recount(N):
    out = []
    add = lambda name, ok, detail="": out.append((name, bool(ok), str(detail)))

    # Confirmatory: 1,000 raw records
    raw = {r["call_id"]: r for r in jl("results", "confirmatory", "raw.jsonl")}
    log = {r["call_id"]: r for r in rows("results", "confirmatory", "run_log.csv")}
    add("raw recount: 1,000 confirmatory raw records, one per logged call", len(raw) == len(log) == 1000 and set(raw) == set(log), f"{len(raw)} raw, {len(log)} logged")
    diff = [c for c in raw if content(raw[c]).strip() != (log[c]["response"] or "").strip()]
    add("raw recount: every confirmatory reply in the log equals the raw reply", not diff, f"{len(diff)} differ {diff[:3]}")
    items = {r["item_id"]: r for r in rows("data", "confirmatory_items.csv")}
    cell = defaultdict(lambda: [0, 0])
    dom = defaultdict(lambda: [0, 0])
    for c, r in raw.items():
        m, setting, fr, i = c.split("|")
        if setting != "table":
            continue
        k = near(num(content(r)), items[i]["data_answer"])
        cell[(m, fr, items[i]["law_distance"])][0] += k
        cell[(m, fr, items[i]["law_distance"])][1] += 1
        if items[i]["law_distance"] == "slight":
            dom[(m, items[i]["domain"], fr)][0] += k
            dom[(m, items[i]["domain"], fr)][1] += 1
    bad = [(k, v, N[f"c_{k[0]}_{k[1]}_{k[2]}"]) for k, v in cell.items() if N[f"c_{k[0]}_{k[1]}_{k[2]}"] != f"{v[0]}/{v[1]}"]
    add("raw recount: all 12 confirmatory cells match the manuscript", not bad and len(cell) == 12, bad or "12 cells")
    bad = [(k, v, N[f"d_{k[0]}_{k[1]}_{k[2]}"]) for k, v in dom.items() if N[f"d_{k[0]}_{k[1]}_{k[2]}"].split(" ")[0] != f"{v[0]}/{v[1]}"]
    add("raw recount: all 12 per-law slight cells match the manuscript", not bad and len(dom) == 12, bad or "12 cells")

    # Exploratory labs: every logged reply is in the raw turns
    seen = defaultdict(set)
    for f in glob.glob(P("results", "lab_raw", "*.jsonl")):
        for x in (json.loads(l) for l in open(f, encoding="utf-8")):
            for ch in (x["response"].get("choices") or []):
                seen[x["item_id"]].add((ch["message"].get("content") or "").strip())
    n = miss = 0
    for f in sorted(glob.glob(P("results", "run_log_lab_*.csv"))):
        if f.endswith("_scored.csv"):
            continue
        for r in csv.DictReader(open(f, encoding="utf-8", newline="")):
            n += 1
            miss += (r["response"] or "").strip() not in seen[r["item_id"]]
    add("raw recount: every virtual-lab reply in the logs is in the raw turns", n > 0 and miss == 0, f"{n} episodes, {miss} missing")

    # Track 1 v1, v2 Gate 2, v2 steering
    v1 = json.load(open(P("track1_mech_interp", "results", "phase2_prefix_validation.json"), encoding="utf-8"))["rows"]
    f_, l_ = [near(num(r["generation"]), r["y_target"]) for r in v1], [near(num(r["generation"]), r["y_linear"]) for r in v1]
    add("raw recount: v1 Gate 2 (0 followed, 14 straight line, 10 neither of 24)", (sum(f_), sum(l_), sum(not a and not b for a, b in zip(f_, l_)), len(v1)) == tuple(int(N[k]) for k in ("t1_v1_followed", "t1_v1_line", "t1_v1_neither", "t1_v1_n")))
    v2 = json.load(open(P("track1_mech_interp_v2", "results", "phase2_prefix_validation.json"), encoding="utf-8"))["rows"]
    c = Counter()
    for r in v2:
        a, b = near(num(r["generation"]), r["y_target"]), near(num(r["generation"]), r["y_linear"])
        c[(r["wording"], "f" if a and not b else "l" if b and not a else "n")] += 1
    got = {w: tuple(c[(w, k)] for k in "fln") for w in ("physics", "neutral")}
    add("raw recount: v2 Gate 2 by wording matches the manuscript", all(got[w] == tuple(int(N[f"r_gpu_{w}_{k}"]) for k in "fln") for w in got), got)
    steer = defaultdict(lambda: [0, 0, 0])
    for g in jl("track1_mech_interp_v2", "results", "phase3_generations.jsonl"):
        v, s = num(g["generation"]), steer[(g["set"], float(g["lambda"]))]
        s[0] += near(v, g["y_target"])
        s[1] += near(v, g["y_linear"])
        s[2] += 1
    sw = {(r["set"], float(r["lambda"])): r for r in rows("track1_mech_interp_v2", "results", "phase3_steering_sweep.csv")}
    bad = [(k, v) for k, v in steer.items() if abs(v[0] / v[2] - float(sw[k]["followed_data"])) > 1e-9 or (sw[k]["linear_collapse"] not in ("", "None") and abs(v[1] / v[2] - float(sw[k]["linear_collapse"])) > 1e-9)]
    add("raw recount: v2 steering, all 360 generations recounted, match the sweep table", not bad and sum(v[2] for v in steer.values()) == 360 and len(steer) == len(sw), bad or f"{len(steer)} cells")
    key = {"target_slight_springs": "sl", "control_real_springs": "rs", "control_real_orbits": "ro"}
    cells = [(f"t1_{key[s]}_{lam}", f"{v[0]}/{v[2]}") for (s, lam), v in steer.items()]
    add("raw recount: all 15 cells of the v2 steering table in the manuscript", len(cells) == 15 and all(N[k].split(" ")[0] == x for k, x in cells), cells[:2])

    # REPL control, host-matched no-tool run, scaffolds
    for path, pre in ((("repl_control", "results", "episodes.jsonl"), "tool"), (("repl_control", "results", "no_tool_crusoe", "episodes.jsonl"), "cru")):
        ep = jl(*path)
        c = Counter()
        for e in ep:
            if e["law_type"] != "slight":
                continue
            v = num(e["raw"][-1]["choices"][0]["message"].get("content") if "raw" in e else e["final"])
            a, b = near(v, e["y_target"]), near(v, e["y_linear"])
            c[(e["wording"], "f" if a else "l" if b else "n")] += 1
        got = {w: tuple(c[(w, k)] for k in "fln") for w in ("physics", "neutral")}
        add(f"raw recount: REPL {'with Python' if pre == 'tool' else 'no tool, Crusoe'} slight springs match the manuscript", all(got[w] == tuple(int(N[f"r_{pre}_{w}_{k}"]) for k in "fln") for w in got), got)
        if pre == "tool":
            add("raw recount: REPL final text equals the last raw turn in every episode", all((e["raw"][-1]["choices"][0]["message"].get("content") or "") == (e["final"] or "") for e in ep), len(ep))
    ep = jl("track2_scaffold", "results", "episodes.jsonl")
    c, real = Counter(), Counter()
    for e in ep:
        v = num(e["raw"][-1]["choices"][0]["message"].get("content"))
        a, b = near(v, e["y_target"]), near(v, e["y_linear"])
        if e["law_type"] == "slight":
            c[(e["scaffold"], "f" if a else "l" if b else "n")] += 1
        else:
            real[e["scaffold"]] += a
    add("raw recount: scaffolds A and B on slight springs match the manuscript", all(tuple(c[(t, k)] for k in "fln") == tuple(int(N[f"s_{t}_{k}"]) for k in "fln") for t in "AB"), dict(c))
    add("raw recount: scaffolds A and B on real springs match the manuscript", all(N[f"s_{t}_real"].split(" ")[0] == str(real[t]) for t in "AB"), dict(real))

    # Extension: Gemma and Claude, table and Python
    for path, pre, label in ((("multilaw_continuation", "results"), None, "registered extension"), (("multilaw_continuation", "results", "claude_tools"), "cl", "Claude with Python")):
        raw = {r["call_id"]: r for r in jl(*path, "raw.jsonl")}
        log = {r["call_id"]: r for r in rows(*path, "run_log.csv")}
        diff = [k for k in log if k not in raw or content(raw[k]).strip() != (log[k]["response"] or "").strip()]
        add(f"raw recount: every {label} reply in the log equals the raw reply", not diff and set(raw) == set(log), f"{len(raw)} records, {len(diff)} differ")
        it = {r["item_id"]: r for r in rows("multilaw_continuation", "data", "multilaw_items.csv") + rows("multilaw_continuation", "data", "multilaw_tool_items.csv")}
        cell, py = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0, 0])
        for k, r in raw.items():
            m, s, fr, i = k.split("|")
            v, x = num(content(r)), it[i]
            a = near(v, x["data_answer"])
            b = near(v, x["textbook_answer"]) and not a
            if s == "table":
                cell[(m, fr, x["law_distance"])][0] += a
                cell[(m, fr, x["law_distance"])][1] += 1
            else:
                q = py[("base" if s.endswith("baseline") else "scafb", x["domain"] if x["law_distance"] == "slight" else "real")]
                q[0] += a
                q[1] += b
                q[2] += 1
        if pre is None:
            bad = [(k, v) for k, v in cell.items() if N[f"m_{k[0]}_{k[1]}_{k[2]}"] != f"{v[0]}/{v[1]}"]
            add("raw recount: all 12 extension table cells match the manuscript", not bad and len(cell) == 12, bad or "12 cells")
        t, tt = ("t", "tt") if pre is None else ("cl", "clt")
        bad = [(k, v) for k, v in py.items() if N[f"{t}_{k[0]}_{k[1]}"] != f"{v[0]}/{v[2]}" or (k[1] != "real" and N[f"{tt}_{k[0]}_{k[1]}"] != str(v[1]))]
        add(f"raw recount: Python cells of the {label} match the manuscript", not bad and len(py) == 10, bad or "10 cells")

    # Noisy real-law controls: both models, from the raw replies and the laws' own formulas
    nz = {r["item_id"]: r for r in rows("track2_noisy_controls", "data", "noisy_items.csv")}

    def truth(it):
        b, x = it["formula"][4:], float(it["test_x"])
        m = re.fullmatch(r"([\d.]+) \* exp\(-([\d.]+) \* x\)", b)
        if m:
            return float(m.group(1)) * 2.718281828459045 ** (-float(m.group(2)) * x)
        c, sc, p = re.fullmatch(r"([\d.]+) \* \(x/(\d+)\)\^(-?[\d.]+)", b).groups()
        return float(c) * (x / float(sc)) ** float(p)

    for m in ("gemma", "claude"):
        raw = {r["call_id"]: r for r in jl("track2_noisy_controls", "results", m, "raw.jsonl")}
        log = {r["call_id"]: r for r in rows("track2_noisy_controls", "results", m, "run_log.csv")}
        diff = [k for k in log if k not in raw or content(raw[k]).strip() != (log[k]["response"] or "").strip()]
        add(f"raw recount: every noisy-control reply in {m}'s log equals the raw reply", not diff and set(raw) == set(log), f"{len(raw)} records, {len(diff)} differ")
        err = {}
        for k, r in raw.items():
            _, s, _, i = k.split("|")
            err[(s, i)] = abs(num(content(r)) / truth(nz[i]) - 1)
        ids = [i for i in nz if ("python_baseline", i) in err and ("python_scaffold_b", i) in err]
        med = lambda v: (lambda w: (w[len(w) // 2] + w[(len(w) - 1) // 2]) / 2)(sorted(v))
        bad = []
        for s, t in (("python_baseline", "base"), ("python_scaffold_b", "scaf")):
            e = [err[(s, i)] for i in ids]
            got = {"A5": f"{sum(v <= .05 for v in e)}/{len(e)}", "A10": f"{sum(v <= .10 for v in e)}/{len(e)}", "med": f"{100 * med(e):.1f}%"}
            for lv in ("5", "10"):
                got[f"med{lv}"] = f"{100 * med([err[(s, i)] for i in ids if nz[i]['noise_pct'] == lv]):.1f}%"
            bad += [(m, t, k, v, N[f"nz_{m}_{t}_{k}"]) for k, v in got.items() if N[f"nz_{m}_{t}_{k}"] != v]
        add(f"raw recount: noisy-control accuracy and median errors for {m} match the manuscript", not bad and str(len(ids)) == N[f"nz_{m}_pairs"], bad or "10 values")

    # Thinking-mode control: the 2 x 2 table from the raw replies
    sp = {i["item_id"]: i for i in jl("track1_mech_interp_v2", "data", "pairs_springs.jsonl")}
    cells = defaultdict(lambda: defaultdict(int))
    differ = 0
    for e in jl("track2_thinking_control", "results", "episodes.jsonl"):
        last = e["raw"][-1]["choices"][0]["message"]
        txt = "" if last.get("tool_calls") else (last.get("content") or "")
        differ += txt != e["final"]
        v, it, c = num(txt), sp[e["item_id"]], "on_py" if e["condition"].startswith("python") else "on_nt"
        if it["law_type"] == "real":
            cells[c]["r"] += near(v, it["y_target"])
        else:
            f, l = near(v, it["y_target"]), near(v, it["y_linear"])
            cells[c]["f"] += f
            cells[c]["l"] += l
            cells[c]["n"] += not f and not l
    add("raw recount: every thinking-control reply equals the last raw turn", differ == 0, f"{differ} differ")
    add("raw recount: thinking-on cells match the manuscript", all(str(cells[c][k]) == N[f"th_{c}_{k}"] for c in cells for k in "fln") and all(f"{cells[c]['r']}/8" == N[f"th_{c}_real"] for c in cells) and len(cells) == 2, {c: dict(v) for c, v in cells.items()})
    return out


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import paper_numbers
    res = recount({k: str(v) for k, v in paper_numbers.build().items()})
    for n, ok, d in res:
        print("ok  " if ok else "FAIL", n, "|", d[:200])
    print(f"{sum(r[1] for r in res)} of {len(res)}")
