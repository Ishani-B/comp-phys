"""Recount everything from the raw files without the analysis code, and check the run against the plan.

    python3 track2_noisy_controls/scripts/verify_noisy.py            # add --rerun to execute every script again in the sandbox
"""

import csv
import hashlib
import json
import math
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
PY = "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
res = []


def check(name, ok):
    res.append((name, bool(ok)))
    if not ok:
        print("FAIL", name)


def own_parse(text):
    """Last 'Answer:' (any case, bold allowed), then the first number after it on that line or the next."""
    k = text.lower().rfind("answer:")
    if k < 0:
        k2 = [m.end() for m in re.finditer(r"answer\*{0,2}\s*:", text, re.I)]
        if not k2:
            return None
        tail = text[k2[-1]:]
    else:
        tail = text[k + 7:]
    m = re.search(r"[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)?\.?\d+", tail.strip().split("\n")[0].replace("$", "").replace("\\", " "))
    return float(m.group().replace(",", "")) if m else None


def truth(it):
    b = it["formula"][4:]
    m = re.fullmatch(r"([\d.]+) \* exp\(-([\d.]+) \* x\)", b)
    x = float(it["test_x"])
    if m:
        return float(m.group(1)) * math.exp(-float(m.group(2)) * x)
    c, s, p = re.fullmatch(r"([\d.]+) \* \(x/(\d+)\)\^(-?[\d.]+)", b).groups()
    return float(c) * (x / float(s)) ** float(p)


TOOL = "\n\nYou can run Python code with the run_python tool (numpy and scipy are available), up to 5 times."
SCAF = "\n\nBefore you choose a model and give your final answer, your Python script must fit at least two distinct candidate functional forms and compare their residuals."
MODEL = {"gemma": ("google/gemma-4-31b-it", "crusoe", "Crusoe"), "claude": ("anthropic/claude-sonnet-4.6", "anthropic", "Anthropic")}
# class table written out again by hand from PLAN.md, not imported
TEXT = {"hooke": "power_fixed:1", "free_fall": "power_fixed:2", "kepler": "power_fixed:1.5", "decay": "exp", "inverse_square": "power_fixed:-2"}
PLUS = {"hooke": {"linear", "power", "power_offset"}, "free_fall": {"poly2", "power", "power_offset", "powfixed_offset:2"}, "kepler": {"power", "power_offset", "powfixed_offset:1.5"}, "decay": {"exp_offset", "stretched"}, "inverse_square": {"power", "power_offset", "powfixed_offset:-2", "shifted_power"}}


def klass(d, f):
    if f in ("", "unclear", "none"):
        return "unclear"
    if f == TEXT[d]:
        return "exact"
    if f in PLUS[d]:
        return "extended"
    if f in ("poly3", "poly4", "poly5", "spline", "interp") or (d == "hooke" and f == "poly2"):
        return "overfit"
    return "wrong"


def main():
    plan = (ROOT / "PLAN.md").read_text(encoding="utf-8")
    fps = re.findall(r"- `([^`]+)`: `([0-9a-f]{64})`", plan.split("## File fingerprints")[1])
    check("plan lists 17 fingerprints", len(fps) == 17)
    for f, h in fps:
        check(f"fingerprint {f}", hashlib.sha256((REPO / f).read_bytes()).hexdigest() == h)
    reg = (ROOT / "results" / "plan_sha256_before_run.txt").read_text().split()[0]
    before = plan.split("\n## Outcome")[0].rstrip("\n") + "\n"
    check("the plan text before the outcome section is the one hashed before the first call", hashlib.sha256(before.encode()).hexdigest() == reg)
    check("item checker passes", subprocess.run([PY, str(ROOT / "scripts" / "check_noisy.py")], capture_output=True).returncode == 0)
    items = {r["item_id"]: r for r in csv.DictReader(open(ROOT / "data" / "noisy_items.csv", encoding="utf-8"))}
    key_hits = [str(p) for p in ROOT.rglob("*") if p.is_file() and p.suffix != ".pyc" and re.search(rb"sk-or-[A-Za-z0-9]|sk-ant-[A-Za-z0-9]|Bearer [A-Za-z0-9]{8}|/Users/[a-z]", p.read_bytes())]
    check(f"no keys or personal paths in any file {key_hits}", not key_hits)
    scored = {r["call_id"]: r for r in csv.DictReader(open(ROOT / "results" / "scored.csv", encoding="utf-8"))}
    ana = json.load(open(ROOT / "results" / "analysis.json"))
    key = json.load(open(ROOT / "results" / "reading" / "packet_key.json"))
    read = list(csv.DictReader(open(ROOT / "results" / "reading" / "forms_read.csv", encoding="utf-8")))
    check("every packet has exactly one label", sorted(r["blind_id"] for r in read) == sorted(key))
    form = {key[r["blind_id"]]: r["form"] for r in read}
    md = (ROOT / "analysis.md").read_text(encoding="utf-8")
    plan_order = [json.loads(l) for l in subprocess.run([PY, "-c", f"import sys,json;sys.path.insert(0,{str(ROOT / 'scripts')!r});import run_noisy as r;[print(json.dumps(r.rm.call_id(t))) for t in r.make_tasks('gemma')]"], capture_output=True, text=True).stdout.splitlines()]
    check("80 planned calls", len(set(plan_order)) == 80)
    for m, (mid, prov, shown) in MODEL.items():
        d = ROOT / "results" / m
        if not (d / "run_log.csv").exists():
            continue
        log = {r["call_id"]: r for r in csv.DictReader(open(d / "run_log.csv", encoding="utf-8"))}
        raw = [json.loads(l) for l in open(d / "raw.jsonl", encoding="utf-8")]
        snips = [json.loads(l) for l in open(d / "python_snippets.jsonl", encoding="utf-8")]
        reqs = [json.loads(l) for l in open(d / "requests.jsonl", encoding="utf-8")]
        spend = [json.loads(l) for l in open(d / "spend.jsonl", encoding="utf-8")]
        want = {c.replace("gemma|", f"{m}|") for c in plan_order}
        check(f"{m}: logged calls are planned calls, none twice", set(log) <= want and len(raw) == len(log) == len({r["call_id"] for r in raw}) and {r["call_id"] for r in raw} == set(log))
        if m == "gemma":
            check("gemma: all 80 ran", set(log) == want)
        turns = [t for r in raw for t in r["turns"]]
        check(f"{m}: model and provider on every turn", all(t["model"].startswith(mid) and t["provider"] == shown for t in turns))
        check(f"{m}: no thinking tokens", all(not ((t.get("usage") or {}).get("completion_tokens_details") or {}).get("reasoning_tokens") for t in turns))
        ids = [t["id"] for t in turns]
        by_id = {q["response_id"]: q for q in reqs}
        check(f"{m}: response ids unique and every one has a saved request", len(set(ids)) == len(ids) and all(i in by_id for i in ids))
        check(f"{m}: temperature 0, 4096 tokens, thinking off, tool, provider pinned, seed as planned", all(q["temperature"] == 0.0 and q["max_tokens"] == 4096 and q["reasoning"] == {"enabled": False} and q["tool_names"] == ["run_python"] and q["provider"] == {"order": [prov], "allow_fallbacks": False, "require_parameters": True} and q["model"] == mid and (q.get("seed") == 0 if m == "gemma" else "seed" not in q) for q in reqs))
        check(f"{m}: one tool definition throughout, the REPL control's", len({q["tools_sha256"] for q in reqs}) == 1)
        bad_prompt = bad_resp = bad_code = bad_val = bad_err = bad_lab = bad_calls = bad_out = 0
        vals, cells = {}, {}
        sn = {}
        for s in snips:
            sn.setdefault(s["call_id"], []).append(s)
        for r in raw:
            c = r["call_id"]
            it, setting = items[c.split("|")[3]], c.split("|")[1]
            text = it["story_prompt"] + TOOL + (SCAF if setting == "python_scaffold_b" else "")
            bad_prompt += any(by_id[t["id"]]["first_message"] != text for t in r["turns"]) or log[c]["prompt"] != text
            msgs = [t["choices"][0]["message"] for t in r["turns"]]
            final = (msgs[-1].get("content") or "") if not msgs[-1].get("tool_calls") else ""
            bad_resp += final != log[c]["response"]
            codes = []
            for ms in msgs:
                for tc in ms.get("tool_calls") or []:
                    try:
                        codes.append(json.loads(tc["function"]["arguments"]).get("code"))
                    except ValueError:
                        codes.append(None)
            saved = [s["code"] for s in sn.get(c, []) if s["executed"]]
            bad_code += [k for k in codes if k is not None][:len(saved)] != saved
            bad_calls += len(sn.get(c, [])) > 5
            v = own_parse(final)
            sv = scored[c]["value"]
            vals[c] = v
            if (v is None) != (sv == "") or (v is not None and abs(v - float(sv)) > 1e-9):
                bad_val += 1
                print("  parse difference", c, v, sv, repr(final[-80:]))
            t = truth(it)
            e = None if v is None else abs(v / t - 1)
            se = scored[c]["err"]
            bad_err += (e is None) != (se == "") or (e is not None and abs(e - float(se)) > 1e-9) or int(e is not None and e <= .05) != int(scored[c]["within5"]) or int(e is not None and e <= .10) != int(scored[c]["within10"])
            k = klass(it["domain"], form[c])
            bad_lab += k != scored[c]["class"] or form[c] != scored[c]["form"]
            for lv in ("all", it["noise_pct"]):
                for law in ("all", it["domain"]):
                    cells.setdefault((setting, lv, law), []).append((math.inf if e is None else e, k, it["item_id"]))
        for n, b in (("prompt text sent is the item's prompt plus the two registered sentences", bad_prompt), ("logged reply is the last raw turn", bad_resp), ("saved scripts are the raw tool calls", bad_code), ("at most 5 tool calls", bad_calls), ("own parser agrees with the scored value", bad_val), ("error and both bands recomputed from the formula", bad_err), ("class recomputed from the label with a separate table", bad_lab)):
            check(f"{m}: {n} ({b} differ)", b == 0)
        A = ana["models"][m]
        ok = True
        for (s, lv, law), v in cells.items():
            a = A["cells"][f"{s}|{lv}|{law}"]
            med = statistics.median(x for x, _, _ in v)
            ok &= a["n"] == len(v) and a["within5"] == sum(x <= .05 for x, _, _ in v) and a["within10"] == sum(x <= .1 for x, _, _ in v) and (a["median_err_pct"] is None) == (med == math.inf) and (med == math.inf or abs(a["median_err_pct"] - round(100 * med, 1)) < 1e-9)
            for k in ("exact", "extended", "overfit", "wrong", "unclear"):
                ok &= a["classes"][k] == sum(x == k for _, x, _ in v)
            ok &= a["narrow"] == sum(x in ("overfit", "wrong") for _, x, _ in v) and a["broad"] == sum(x in ("overfit", "wrong", "extended") for _, x, _ in v)
        check(f"{m}: every cell of every table recounted", ok)
        ok = True
        for lv in ("all", "5", "10"):
            b = {i: (x, k) for x, k, i in cells[("python_baseline", lv, "all")]}
            s = {i: (x, k) for x, k, i in cells[("python_scaffold_b", lv, "all")]}
            both = sorted(set(b) & set(s))
            ok &= A["paired"][lv]["n_pairs"] == len(both)
            for nm, f in (("A5", lambda t: t[0] <= .05), ("A10", lambda t: t[0] <= .1), ("R_narrow", lambda t: t[1] in ("overfit", "wrong")), ("R_broad", lambda t: t[1] in ("overfit", "wrong", "extended"))):
                so, bo = sum(f(s[i]) and not f(b[i]) for i in both), sum(f(b[i]) and not f(s[i]) for i in both)
                n = so + bo
                p = min(1.0, 2 * sum(math.comb(n, k) for k in range(0, min(so, bo) + 1)) / 2 ** n) if n else 1.0
                P = A["paired"][lv][nm]
                ok &= (P["scaffold_only"], P["baseline_only"]) == (so, bo) and abs(P["p"] - p) < 1e-9
            worse = sum(s[i][0] > b[i][0] + 1e-9 for i in both if max(s[i][0], b[i][0]) < math.inf)
            ok &= A["paired"][lv]["E"]["scaffold_larger"] == worse
        check(f"{m}: paired counts and exact p values recomputed by hand formula", ok)
        ps = sorted((A["paired"]["all"][k]["p"], k) for k in ("A5", "A10", "E", "R_narrow", "R_broad"))
        run_max, ok = 0.0, True
        for n, (p, k) in enumerate(ps):
            run_max = max(run_max, min(1.0, (5 - n) * p))
            ok &= abs(A["paired"]["all"][k]["p_holm"] - run_max) < 1e-12
        check(f"{m}: Holm correction recomputed", ok)
        cost = sum((t.get("usage") or {}).get("cost") or 0 for t in turns)
        check(f"{m}: cost in the log equals the raw usage", abs(cost - sum(float(r["cost_usd"] or 0) for r in log.values())) < 1e-6)
        check(f"{m}: ledger covers every logged reply", sum(s["cost"] for s in spend) >= cost - 1e-9)
        if m == "claude":
            est = json.load(open(ROOT / "results" / "claude_estimate.json"))
            check("claude: the registered estimate allowed the run", est["run_claude"] and est["with_margin_usd"] <= 4.0)
            check(f"claude: total spending {sum(s['cost'] for s in spend):.2f} is under $4.00", sum(s["cost"] for s in spend) < 4.0)
        for s in ("python_baseline", "python_scaffold_b"):
            a = A["cells"][f"{s}|all|all"]
            check(f"{m}: {s} headline row is in analysis.md", f"| {a['within5']}/{a['n']} | {a['within10']}/{a['n']} | {a['median_err_pct']}% | {a['classes']['exact']} | {a['classes']['extended']} | {a['classes']['overfit']} | {a['classes']['wrong']} | {a['classes']['unclear']} |" in md)
        if "--rerun" in sys.argv:
            sys.path.insert(0, str(REPO / "repl_control" / "scripts"))
            from sandbox import run_python
            run = [s for s in snips if s["executed"] and not s["result"]["timed_out"]]
            for s in run:
                bad_out += run_python(s["code"])["stdout"] != s["result"]["stdout"]
            check(f"{m}: rerunning {len(run)} scripts (all but {sum(bool(s['result']['timed_out']) for s in snips)} that hit the 5 s limit in the run) gives the same output ({bad_out} differ)", bad_out == 0)
    if "--list" in sys.argv:
        for n, o in res:
            print("ok  " if o else "FAIL", n)
    print(f"{sum(o for _, o in res)} of {len(res)} checks passed")
    sys.exit(0 if all(o for _, o in res) else 1)


if __name__ == "__main__":
    main()
