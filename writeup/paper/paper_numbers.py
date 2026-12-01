"""Recompute every number used in the manuscript from the data files, with no values typed in by hand.

    python3 writeup/paper/numbers.py     # prints the registry; needs numpy and scipy
"""

import ast
import csv
import glob
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict

import numpy as np
from scipy.stats import binomtest, fisher_exact, pointbiserialr

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
J = lambda *p: os.path.join(ROOT, *p)
sys.path.insert(0, J("scripts"))
sys.path.insert(0, J("repl_control", "scripts"))
from score import extract_answer  # noqa: E402
from classify_code import classify  # noqa: E402

TOL = 0.05
G, C = "google/gemma-4-31b-it", "anthropic/claude-sonnet-4.6"
SHORT = {G: "gemma", C: "claude"}
N = {}


def put(k, v):
    N[k] = v


def csvrows(*p):
    with open(J(*p), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def jl(*p):
    with open(J(*p), encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def w5(v, t, tol=TOL):
    return v is not None and abs(v - t) <= tol * abs(t)


def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def holm(ps):
    order, adj, run = sorted(range(len(ps)), key=lambda i: ps[i]), [0.0] * len(ps), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    return adj


def mcn(a, b):
    x, y = sum(p and not q for p, q in zip(a, b)), sum(q and not p for p, q in zip(a, b))
    return x, y, (binomtest(x, x + y, 0.5).pvalue if x + y else 1.0)


def pf(p):
    """A p-value as printed in the text."""
    if p >= 0.1:
        return f"{p:.2f}"
    if p >= 0.001:
        return f"{p:.3f}"
    m, e = f"{p:.1e}".split("e")
    return f"{m} × 10^{int(e)}"


def pc(x, d=0):
    return f"{100 * x:.{d}f}%"


def kn(k, n, d=0):
    return f"{k}/{n} ({pc(k / n, d)})"


def ci(k, n):
    lo, hi = wilson(k, n)
    return f"{100 * lo:.0f}% to {100 * hi:.0f}%"


def analyze_confirmatory():
    rows = csvrows("results", "confirmatory", "run_log.csv")
    items = {r["item_id"]: r for r in csvrows("data", "confirmatory_items.csv")}
    for r in rows:
        r["v"] = extract_answer(r["response"] or "")[0]
        r["d"], r["b"] = float(r["data_answer"]), float(r["textbook_answer"])
        r["f"] = w5(r["v"], r["d"])
    table = [r for r in rows if r["setting"] == "table"]
    put("conf_calls", len(rows))
    put("conf_table_calls", len(table))
    put("conf_lab_calls", len(rows) - len(table))
    put("conf_items", len(items))
    put("conf_cost_claude", f"${sum(float(r['cost_usd'] or 0) for r in rows if r['model'] == C):.2f}")
    put("conf_trunc", sum(r["done_reason"] == "length" for r in rows))
    put("conf_nonum", sum(r["v"] is None for r in rows))
    put("conf_max_tokens", sorted({r["max_tokens"] for r in rows})[0])
    put("conf_per_domain_real", sum(i["law_distance"] == "real" for i in items.values()) // 3)
    put("conf_per_domain_slight", sum(i["law_distance"] == "slight" for i in items.values()) // 3)
    put("conf_per_domain_big", sum(i["law_distance"] == "big" for i in items.values()) // 3)
    put("conf_real_total", sum(i["law_distance"] == "real" for i in items.values()))
    put("conf_slight_total", sum(i["law_distance"] == "slight" for i in items.values()))
    put("conf_big_total", sum(i["law_distance"] == "big" for i in items.values()))
    gaps = [float(i["gap_pct"]) for i in items.values() if i["law_distance"] != "real"]
    put("conf_min_gap", f"{min(gaps):.1f}%")
    put("conf_test_x_min", min(int(i["test_t"]) for i in items.values()))
    put("conf_test_x_max", max(int(i["test_t"]) for i in items.values()))
    put("conf_reach_min", f"{min(int(i['test_t']) for i in items.values()) / 6:.1f}")
    put("conf_reach_max", f"{max(int(i['test_t']) for i in items.values()) / 6:.1f}")
    exps = defaultdict(set)
    for i in items.values():
        exps[(i["domain"], i["law_distance"])].add(float(i["exponent"]))
    for (d, k), v in exps.items():
        put(f"conf_exp_{d}_{k}", " or ".join(f"{x:g}" for x in sorted(v)))
    cell = {}
    for mid, m in SHORT.items():
        for fr in ("story", "neutral"):
            for dist in ("real", "slight", "big"):
                x = [r for r in table if r["model"] == mid and r["framing"] == fr and r["law_distance"] == dist]
                k, n = sum(r["f"] for r in x), len(x)
                cell[(m, fr, dist)] = (k, n)
                put(f"c_{m}_{fr}_{dist}", f"{k}/{n}")
                put(f"c_{m}_{fr}_{dist}_pct", pc(k / n, 1))
                put(f"c_{m}_{fr}_{dist}_ci", ci(k, n))
    tests = []
    for mid, m in SHORT.items():
        st = {r["item_id"]: r for r in table if r["model"] == mid and r["framing"] == "story" and r["law_distance"] == "slight"}
        ne = {r["item_id"]: r for r in table if r["model"] == mid and r["framing"] == "neutral" and r["law_distance"] == "slight"}
        bg = [r for r in table if r["model"] == mid and r["framing"] == "story" and r["law_distance"] == "big"]
        ks, kb = sum(r["f"] for r in st.values()), sum(r["f"] for r in bg)
        p1 = fisher_exact([[ks, len(st) - ks], [kb, len(bg) - kb]])[1]
        so, no, p2 = mcn([st[i]["f"] for i in st], [ne[i]["f"] for i in st])
        miss = [r for r in st.values() if not r["f"] and r["v"] is not None]
        tow = sum((r["v"] - r["d"]) * (r["b"] - r["d"]) > 0 for r in miss)
        p3 = binomtest(tow, len(miss), 0.5).pvalue
        tests += [(m, "H1", p1), (m, "H2", p2), (m, "H3", p3)]
        put(f"h1_{m}", f"{ks}/{len(st)} versus {kb}/{len(bg)}")
        put(f"h2_{m}", f"only story right {so}, only neutral right {no}")
        put(f"h3_{m}", f"{tow}/{len(miss)} ({pc(tow / len(miss), 0)})")
        put(f"h1diff_{m}", f"{100 * (ks / len(st) - kb / len(bg)):.1f}")
        put(f"h2diff_{m}", f"{100 * (ks / len(st) - sum(r['f'] for r in ne.values()) / len(ne)):+.1f}")
        put(f"miss_{m}", len(miss))
    for (m, h, p), a in zip(tests, holm([t[2] for t in tests])):
        put(f"p_{h.lower()}_{m}", pf(p))
        put(f"holm_{h.lower()}_{m}", pf(a))
    dirs = []
    for mid, m in SHORT.items():
        st = {r["item_id"]: r for r in table if r["model"] == mid and r["framing"] == "story" and r["law_distance"] == "slight"}
        ne = {r["item_id"]: r for r in table if r["model"] == mid and r["framing"] == "neutral" and r["law_distance"] == "slight"}
        bg = [r for r in table if r["model"] == mid and r["framing"] == "story" and r["law_distance"] == "big"]
        miss = [r for r in st.values() if not r["f"] and r["v"] is not None]
        so, no, _ = mcn([st[i]["f"] for i in st], [ne[i]["f"] for i in st])
        tow = sum((r["v"] - r["d"]) * (r["b"] - r["d"]) > 0 for r in miss)
        dirs += [sum(r["f"] for r in st.values()) / len(st) < sum(r["f"] for r in bg) / len(bg), so < no, tow > len(miss) / 2]
    adj = holm([t[2] for t in tests])
    sup = sum(a < 0.05 and d for a, d in zip(adj, dirs))
    for (m, h, p), a, d in zip(tests, adj, dirs):
        put(f"ok_{h.lower()}_{m}", "yes" if a < 0.05 and d else "no")
    put("conf_supported", sup)
    put("conf_supported_word", {4: "Four"}.get(sup, str(sup)))
    put("conf_trunc_gemma", sum(r["done_reason"] == "length" and r["model"] == G for r in rows))
    put("n_tests_conf", len(tests))
    for mid, m in SHORT.items():
        k, n = cell[(m, "neutral", "real")]
        put(f"gate_neutral_{m}", pc(k / n, 1))
    for m in ("gemma", "claude"):
        for dom in ("free_fall", "hooke", "kepler"):
            for fr in ("story", "neutral"):
                x = [r for r in table if SHORT[r["model"]] == m and r["domain"] == dom and r["framing"] == fr and r["law_distance"] == "slight"]
                put(f"d_{m}_{dom}_{fr}", f"{sum(r['f'] for r in x)}/{len(x)}")
    # spring straight lines (a line with intercept, fitted to the six points) among misses on slight springs
    line = defaultdict(lambda: [0, 0])
    tb = [0, 0]
    for r in table:
        if r["law_distance"] == "slight" and r["framing"] == "story":
            tb[1] += 1
            tb[0] += r["v"] is not None and w5(r["v"], r["b"]) and not r["f"]
        if r["domain"] == "hooke" and r["law_distance"] == "slight" and not r["f"] and r["v"] is not None:
            it = items[r["item_id"]]
            pts = [tuple(map(float, p.split(": "))) for p in it["table"].split("; ")]
            x, y = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
            s, b0 = np.polyfit(x, y, 1)
            line[r["framing"]][1] += 1
            line[r["framing"]][0] += w5(r["v"], s * float(it["test_x"]) + b0)
    put("spring_line_story", f"{line['story'][0]} of {line['story'][1]}")
    put("spring_line_neutral", f"{line['neutral'][0]} of {line['neutral'][1]}")
    put("textbook_exact_story", f"{tb[0]} of {tb[1]}")
    # two sensitivity tolerances for Gemma H2
    gs = {r["item_id"]: r for r in table if r["model"] == G and r["framing"] == "story" and r["law_distance"] == "slight"}
    gn = {r["item_id"]: r for r in table if r["model"] == G and r["framing"] == "neutral" and r["law_distance"] == "slight"}
    for tol, k in ((0.02, "2"), (0.10, "10")):
        a = [w5(gs[i]["v"], gs[i]["d"], tol) for i in gs]
        b = [w5(gn[i]["v"], gn[i]["d"], tol) for i in gs]
        put(f"g_h2_tol{k}", f"{pc(sum(a) / len(a), 0)} versus {pc(sum(b) / len(b), 0)}")
        put(f"g_h2_tol{k}_p", pf(mcn(a, b)[2]))
    # orbit control by wording
    for m in ("gemma", "claude"):
        for fr in ("story", "neutral"):
            x = [r for r in table if SHORT[r["model"]] == m and r["domain"] == "kepler" and r["framing"] == fr and r["law_distance"] == "real"]
            put(f"orbit_real_{m}_{fr}", f"{sum(r['f'] for r in x)}/{len(x)}")
    # lab versus table, Gemma, 40 slight springs
    lab = {r["item_id"]: r for r in rows if r["setting"] == "lab"}
    tab = {r["item_id"]: r for r in table if r["model"] == G and r["framing"] == "story" and r["domain"] == "hooke" and r["law_distance"] == "slight"}
    ids = [i for i in lab if i in tab]
    put("lab_right", f"{sum(lab[i]['f'] for i in ids)} of {len(ids)}")
    put("lab_table_right", f"{sum(tab[i]['f'] for i in ids)} of {len(ids)}")
    x, y, p = mcn([lab[i]["f"] for i in ids], [tab[i]["f"] for i in ids])
    put("lab_p", pf(p))
    # host check, 27 Gemma calls on Crusoe vs Vast
    cr = csvrows("results", "confirmatory", "crusoe_partial", "run_log.csv")
    now = {r["call_id"]: r for r in table}
    same = sum((w5(extract_answer(c["response"])[0], float(c["data_answer"]))) == now[c["call_id"]]["f"] for c in cr)
    put("host_n", len(cr))
    put("host_same", same)


def analyze_multilaw():
    rows = csvrows("multilaw_continuation", "results", "run_log.csv")
    items = {r["item_id"]: r for r in csvrows("multilaw_continuation", "data", "multilaw_items.csv")}
    for r in rows:
        r["v"] = extract_answer(r["response"] or "")[0]
        r["d"], r["b"] = float(r["data_answer"]), float(r["textbook_answer"])
        r["f"] = w5(r["v"], r["d"])
        r["t"] = r["v"] is not None and w5(r["v"], r["b"]) and not r["f"]
    put("ml_calls", len(rows))
    put("ml_items", len(items))
    put("ml_cost", f"${sum(float(r['cost_usd'] or 0) for r in rows):.2f}")
    put("ml_cost_claude", f"${sum(float(r['cost_usd'] or 0) for r in rows if r['model'] == C):.2f}")
    put("ml_trunc", sum(r["done_reason"] == "length" for r in rows))
    gt = [r for r in rows if r["model"] == G and r["setting"] == "table"]
    put("ml_trunc_gemma_table", sum(r["done_reason"] == "length" for r in gt))
    put("ml_gemma_table", len(gt))
    src_g = open(J("multilaw_continuation", "scripts", "generate_multilaw.py"), encoding="utf-8").read()
    lst = {n: eval(re.search(n + r" = (\[[^\]]*\])", src_g).group(1)) for n in ("LOW_BETA", "HIGH_BETA", "LOW_ALPHA", "HIGH_ALPHA", "TEST_X")}
    put("ml_beta_lo", f"{lst['LOW_BETA'][0]:.2f} to {lst['LOW_BETA'][-1]:.2f}")
    put("ml_beta_hi", f"{lst['HIGH_BETA'][0]:.2f} to {lst['HIGH_BETA'][-1]:.2f}")
    put("ml_alpha_lo", f"{lst['LOW_ALPHA'][0]:.2f} to {lst['LOW_ALPHA'][-1]:.2f}")
    put("ml_alpha_hi", f"{lst['HIGH_ALPHA'][0]:.2f} to {lst['HIGH_ALPHA'][-1]:.2f}")
    put("ml_reach_lo", f"{lst['TEST_X'][0] / 6:.1f}")
    put("ml_reach_hi", f"{lst['TEST_X'][1] / 6:.2f}")
    put("ml_changed", sum(i["law_distance"] != "real" for i in items.values()))
    put("ml_min_gap", f"{min(float(i['gap_pct']) for i in items.values() if i['law_distance'] != 'real'):.1f}%")
    put("ml_max_tokens", sorted({r["max_tokens"] for r in rows})[0])
    tests = []
    for mid, m in SHORT.items():
        t = [r for r in rows if r["model"] == mid and r["setting"] == "table"]
        for fr in ("story", "neutral"):
            for dist in ("real", "slight", "big"):
                x = [r for r in t if r["framing"] == fr and r["law_distance"] == dist]
                put(f"m_{m}_{fr}_{dist}", f"{sum(r['f'] for r in x)}/{len(x)}")
        for law in ("decay", "inverse_square"):
            for fr in ("story", "neutral"):
                x = [r for r in t if r["domain"] == law and r["framing"] == fr and r["law_distance"] == "slight"]
                put(f"m_{m}_{law}_{fr}", f"{sum(r['f'] for r in x)}/{len(x)}")
                put(f"mt_{m}_{law}_{fr}", sum(r["t"] for r in x))
        st = {r["item_id"]: r for r in t if r["framing"] == "story" and r["law_distance"] == "slight"}
        ne = {r["item_id"]: r for r in t if r["framing"] == "neutral" and r["law_distance"] == "slight"}
        bg = [r for r in t if r["framing"] == "story" and r["law_distance"] == "big"]
        ks, kb = sum(r["f"] for r in st.values()), sum(r["f"] for r in bg)
        p1 = fisher_exact([[ks, len(st) - ks], [kb, len(bg) - kb]])[1]
        so, no, p2 = mcn([st[i]["f"] for i in st], [ne[i]["f"] for i in st])
        miss = [r for r in st.values() if not r["f"] and r["v"] is not None]
        tow = sum((r["v"] - r["d"]) * (r["b"] - r["d"]) > 0 for r in miss)
        p3 = binomtest(tow, len(miss), 0.5).pvalue
        put(f"mh1_{m}", f"{ks}/{len(st)} versus {kb}/{len(bg)}")
        put(f"mh2_{m}", f"only story right {so}, only neutral right {no}")
        put(f"mh3_{m}", f"{tow}/{len(miss)}")
        tests += [(m, "H1", p1, ks / len(st) < kb / len(bg)), (m, "H2", p2, so < no), (m, "H3", p3, bool(miss) and tow > len(miss) / 2)]
    adj = holm([t[2] for t in tests])
    for (m, h, p, r), a in zip(tests, adj):
        put(f"mp_{h.lower()}_{m}", pf(p))
        put(f"mholm_{h.lower()}_{m}", pf(a))
        put(f"mok_{h.lower()}_{m}", "yes" if a < 0.05 and r else "no")
    tool = {s: {r["item_id"]: r for r in rows if r["setting"] == s} for s in ("python_baseline", "python_scaffold_b")}
    for s, d in tool.items():
        short = "base" if s == "python_baseline" else "scafb"
        for law in ("decay", "inverse_square", "free_fall", "kepler"):
            x = [r for r in d.values() if r["domain"] == law and r["law_distance"] == "slight"]
            put(f"t_{short}_{law}", f"{sum(r['f'] for r in x)}/{len(x)}")
            put(f"tt_{short}_{law}", sum(r["t"] for r in x))
        sl = [r for r in d.values() if r["law_distance"] == "slight"]
        rl = [r for r in d.values() if r["law_distance"] == "real"]
        put(f"t_{short}_all", f"{sum(r['f'] for r in sl)}/{len(sl)}")
        put(f"tt_{short}_all", sum(r["t"] for r in sl))
        put(f"t_{short}_real", f"{sum(r['f'] for r in rl)}/{len(rl)}")
    ids = [i for i in tool["python_baseline"] if items[i]["law_distance"] == "slight"]
    a, b = [tool["python_scaffold_b"][i]["f"] for i in ids], [tool["python_baseline"][i]["f"] for i in ids]
    g, l, p = mcn(a, b)
    c, dd = [tool["python_baseline"][i]["t"] for i in ids], [tool["python_scaffold_b"][i]["t"] for i in ids]
    g2, l2, p2 = mcn(c, dd)
    ha = holm([p, p2])
    put("s1_gain", g)
    put("s1_loss", l)
    put("s1_p", pf(p))
    put("s1_holm", pf(ha[0]))
    put("s2_gain", g2)
    put("s2_loss", l2)
    put("s2_p", pf(p2))
    put("s2_holm", pf(ha[1]))
    put("s1_ok", "yes" if ha[0] < 0.05 and g > l else "no")
    put("s2_ok", "yes" if ha[1] < 0.05 and g2 > l2 else "no")
    sn = defaultdict(list)
    for s in jl("multilaw_continuation", "results", "python_snippets.jsonl"):
        sn[s["call_id"]].append(s)
    tot = low = dis = 0
    for r in rows:
        if r["setting"] == "python_scaffold_b" and r["domain"] == "decay" and r["law_distance"] == "slight":
            o = "\n".join(s["result"].get("stdout") or "" for s in sn[r["call_id"]])
            d = {}
            for lab, v in re.findall(r"([A-Za-z][A-Za-z \(\)_]*?)\s*(?:model)?\s*RMSE:\s*([\d.]+)", o):
                d.setdefault(lab.strip().lower(), float(v))
            e = [v for k, v in d.items() if "exp" in k]
            u = [v for k, v in d.items() if "exp" not in k]
            if e and u:
                tot += 1
                if min(u) < min(e):
                    low += 1
                    dis += r["t"]
    put("decay_rmse_n", tot)
    put("decay_rmse_low", low)
    put("decay_rmse_ignored", dis)
    py = [r for r in rows if r["setting"].startswith("python")]
    T = [r for r in rows if r["setting"] == "table" and r["model"] == G]
    bad = {r["item_id"] for r in T if r["done_reason"] == "length"}
    s_, n_, b_ = ({r["item_id"]: r["f"] for r in T if r["framing"] == fr and r["law_distance"] == d and r["item_id"] not in bad} for fr, d in (("story", "slight"), ("neutral", "slight"), ("story", "big")))
    put("mlx_excluded", len(bad))
    put("mlx_h1", f"{sum(s_.values())}/{len(s_)} versus {sum(b_.values())}/{len(b_)}")
    put("mlx_h1_p", pf(fisher_exact([[sum(s_.values()), len(s_) - sum(s_.values())], [sum(b_.values()), len(b_) - sum(b_.values())]])[1]))
    ids = [i for i in s_ if i in n_]
    a, c, pp = mcn([s_[i] for i in ids], [n_[i] for i in ids])
    put("mlx_h2", f"only story right {a}, only neutral right {c}")
    put("mlx_h2_p", pf(pp))
    put("ml_tool_pt", f"{sum(int(r['prompt_tokens']) for r in py) / len(py):,.0f}")
    put("ml_tool_ot", f"{sum(int(r['output_tokens']) for r in py) / len(py):,.0f}")


def claude_tools():
    """Claude Sonnet 4.6 on the Python conditions, recounted from the raw replies."""
    items = {r["item_id"]: r for r in csvrows("multilaw_continuation", "data", "multilaw_tool_items.csv")}
    rows = csvrows("multilaw_continuation", "results", "claude_tools", "run_log.csv")
    for r in rows:
        r["v"] = extract_answer(r["response"] or "")[0]
        d, b = float(items[r["item_id"]]["data_answer"]), float(items[r["item_id"]]["textbook_answer"])
        r["f"] = w5(r["v"], d)
        r["t"] = r["v"] is not None and w5(r["v"], b) and not r["f"]
    put("cl_n", len(rows))
    put("cl_cost", f"${sum(float(r['cost_usd'] or 0) for r in rows):.2f}")
    put("cl_trunc", sum(r["done_reason"] == "length" for r in rows))
    put("cl_noanswer", sum(r["v"] is None for r in rows))
    tool = {s: {r["item_id"]: r for r in rows if r["setting"] == s} for s in ("python_baseline", "python_scaffold_b")}
    for s, d in tool.items():
        short = "base" if s == "python_baseline" else "scafb"
        for law in ("decay", "inverse_square", "free_fall", "kepler"):
            x = [r for r in d.values() if r["domain"] == law and r["law_distance"] == "slight"]
            put(f"cl_{short}_{law}", f"{sum(r['f'] for r in x)}/{len(x)}")
            put(f"clt_{short}_{law}", sum(r["t"] for r in x))
        sl = [r for r in d.values() if r["law_distance"] == "slight"]
        rl = [r for r in d.values() if r["law_distance"] == "real"]
        put(f"cl_{short}_all", f"{sum(r['f'] for r in sl)}/{len(sl)}")
        put(f"clt_{short}_all", sum(r["t"] for r in sl))
        put(f"cl_{short}_real", f"{sum(r['f'] for r in rl)}/{len(rl)}")
    B, S = tool["python_baseline"], tool["python_scaffold_b"]
    ids = [i for i in B if i in S and items[i]["law_distance"] == "slight"]
    g, l, p = mcn([S[i]["f"] for i in ids], [B[i]["f"] for i in ids])
    g2, l2, p2 = mcn([B[i]["t"] for i in ids], [S[i]["t"] for i in ids])
    ha = holm([p, p2])
    for n, gg, ll, pp, hh in (("cs1", g, l, p, ha[0]), ("cs2", g2, l2, p2, ha[1])):
        put(f"{n}_gain", gg)
        put(f"{n}_loss", ll)
        put(f"{n}_p", pf(pp))
        put(f"{n}_holm", pf(hh))
        put(f"{n}_ok", "yes" if hh < 0.05 and gg > ll else "no")
    put("cl_items", len(ids))
    put("cl_scafb_decay_k", sum(r["f"] for r in S.values() if r["domain"] == "decay" and r["law_distance"] == "slight"))
    sn = defaultdict(list)
    for s in jl("multilaw_continuation", "results", "claude_tools", "python_snippets.jsonl"):
        sn[s["call_id"]].append(s)
    fam = lambda i: set().union(*[classify(s["code"])["families"] for s in sn[i]]) if sn[i] else set()
    for short, d in (("base", B), ("scafb", S)):
        x = [r for r in d.values() if r["law_distance"] == "slight"]
        put(f"cl_{short}_twofam", sum(len(fam(r["call_id"])) >= 2 for r in x))
        put(f"cl_{short}_python", sum(bool(sn[r["call_id"]]) for r in x))
        put(f"cl_{short}_calls", f"{sum(len(sn[r['call_id']]) for r in x) / len(x):.1f}")
    other = [i for i in ids if items[i]["domain"] != "decay"]
    put("cl_base_other", f"{sum(B[i]['f'] for i in other)} of {len(other)}")
    # Post hoc: the same decay items without a tool (extension Part 1), and the form each answer used
    main = csvrows("multilaw_continuation", "results", "run_log.csv")
    nt = {}
    for r in main:
        if r["model"] == C and r["setting"] == "table" and r["framing"] == "story" and r["domain"] == "decay" and r["law_distance"] == "slight":
            v = extract_answer(r["response"] or "")[0]
            f = w5(v, float(r["data_answer"]))
            nt[r["item_id"]] = {"v": v, "f": f, "t": v is not None and w5(v, float(r["textbook_answer"])) and not f}
    dec = sorted(nt)
    put("cl_nt_decay_t", sum(nt[i]["t"] for i in dec))
    g3, l3, p3 = mcn([B[i]["t"] for i in dec], [nt[i]["t"] for i in dec])
    put("cl_nt_gain", g3)
    put("cl_nt_loss", l3)
    put("cl_nt_p", pf(p3))
    forms = csvrows("multilaw_continuation", "results", "claude_tools", "decay_forms_read.csv")
    F = {(r["condition"], r["item_id"]): r for r in forms}
    put("cl_form_n", len(forms))
    put("cl_form_ok", sum(float(r["closest_refit_gap_pct"]) <= 2 for r in forms))
    vals = {"no_tool": {i: nt[i]["v"] for i in dec}, "python_baseline": {i: B[i]["v"] for i in dec}, "python_scaffold_b": {i: S[i]["v"] for i in dec}}
    for cond, short in (("no_tool", "nt"), ("python_baseline", "base"), ("python_scaffold_b", "scafb")):
        put(f"cl_form_{short}_exp", sum(F[(cond, i)]["form_read_by_assistant"] == "exponential" for i in dec))
        put(f"cl_err_{short}", f"{100 * float(np.median([abs(vals[cond][i] / float(items[i]['data_answer']) - 1) for i in dec])):.0f}%")
    ex = lambda c, i: F[(c, i)]["form_read_by_assistant"] == "exponential"
    g4, l4, p4 = mcn([ex("python_baseline", i) for i in dec], [ex("no_tool", i) for i in dec])
    put("cl_form_gain", g4)
    put("cl_form_loss", l4)
    put("cl_form_p", pf(p4))
    # Stretched exponentials with a free exponent: a power with a named exponent inside exp(), read from the syntax tree
    def free_power_in_exp(code):
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return False
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and (getattr(n.func, "attr", None) or getattr(n.func, "id", None)) == "exp":
                for m in (k for a in n.args for k in ast.walk(a)):
                    if isinstance(m, ast.BinOp) and isinstance(m.op, ast.Pow) and not isinstance(m.right, ast.Constant):
                        return True
                    if isinstance(m, ast.Call) and getattr(m.func, "attr", None) == "power" and len(m.args) > 1 and not isinstance(m.args[1], ast.Constant):
                        return True
        return False
    put("cl_free_stretch", sum(any(free_power_in_exp(s["code"]) for s in sn[d[i]["call_id"]]) for d in (B, S) for i in dec))
    gs = defaultdict(list)
    for x in jl("multilaw_continuation", "results", "python_snippets.jsonl"):
        gs[x["call_id"]].append(x["code"])
    gd = [r for r in main if r["setting"].startswith("python") and r["domain"] == "decay" and r["law_distance"] == "slight"]
    put("g_decay_py", len(gd))
    put("g_free_stretch", sum(any(free_power_in_exp(c) for c in gs[r["call_id"]]) for r in gd))
    put("cl_kept_exp", sum(ex("python_scaffold_b", i) for i in dec))
    kept = []
    for i in dec:
        if ex("python_scaffold_b", i):
            x, y = np.array([[float(t) for t in q.split(":")] for q in items[i]["table"].split(";")]).T
            k = np.polyfit(x, y, 1)
            e = S[i]["v"]
            lin = np.polyval(k, float(items[i]["test_x"]))
            D = float(items[i]["data_answer"])
            kept.append((abs(e / D - 1), abs(lin / D - 1)))
    put("cl_kept_closer", sum(a < b for a, b in kept))
    audit = json.load(open(J("multilaw_continuation", "results", "claude_tools", "decay_audit.json"), encoding="utf-8"))["summary"]
    for k, v in audit.items():
        put(f"da_{k}", f"{v}%" if k.startswith(("base_rmse", "stretched_max")) else v)


def exploratory():
    total, parts = 0, {}
    for k, f in (("starter", "run_log_gemma-4-31b-it_scored.csv"), ("noisy", "run_log_gemma-4-31b-it_pilot_noisy_scored.csv"), ("sparse", "run_log_gemma-4-31b-it_pilot_sparse_scored.csv"),
                 ("cons", "run_log_gemma-4-31b-it_consistency_scored.csv")):
        parts[k] = len(csvrows("results", f))
    labs = {n: csvrows("results", f"run_log_lab_{n}_scored.csv") for n in ("physics_exact", "physics_noisy", "neutral_exact", "neutral_noisy")}
    parts["lab"] = sum(len(v) for v in labs.values())
    parts["rerun"] = sum(len(csvrows("results", f"run_log_lab_{n}_scored.csv")) for n in ("physics_noisy_cap16k", "neutral_noisy_cap16k"))
    parts["std"] = sum(len(csvrows("results", os.path.basename(p))) for p in glob.glob(J("results", "run_log_std_*_scored.csv")))
    parts["hooke_lab"] = sum(len(csvrows("results", os.path.basename(p))) for p in glob.glob(J("results", "run_log_lab_hooke_*_exact_*_scored.csv")))
    for k, v in parts.items():
        put(f"ex_{k}", v)
    put("ex_total", sum(parts.values()))
    s = csvrows("results", "run_log_gemma-4-31b-it_scored.csv")
    put("ex_starter_ok", sum(r["label"] in ("correct", "tracked") for r in s))
    nz = [r for r in csvrows("results", "run_log_gemma-4-31b-it_pilot_noisy_scored.csv") if r["law_distance"] == "far"]
    put("ex_noisy_far", f"{sum(r['label'] == 'tracked' for r in nz)} of {len(nz)}")
    sp = csvrows("results", "run_log_gemma-4-31b-it_pilot_sparse_scored.csv")
    put("ex_sparse_ok", f"{sum(r['label'] in ('correct', 'tracked') for r in sp)} of {len(sp)}")
    ex = [r for n in ("physics_exact", "neutral_exact") for r in labs[n]]
    put("ex_lab_exact", f"{sum(r['label'] in ('correct', 'tracked') for r in ex)} of {len(ex)}")
    md = open(J("results", "lab_comparison.md"), encoding="utf-8").read()
    m = re.search(r"\| physics \| noisy \|[^\n]*?\| (\d+)/10 \|\n\| neutral", md)
    pn = [l for l in md.splitlines() if l.startswith("| physics | noisy | 4.9")][0].split("|")[-2].strip()
    nn = [l for l in md.splitlines() if l.startswith("| neutral | noisy | 6.1")][0].split("|")[-2].strip()
    put("ex_lab_first_physics", pn)
    put("ex_lab_first_neutral", nn)
    hk = csvrows("results", "run_log_std_hooke_gemma_scored.csv") if os.path.exists(J("results", "run_log_std_hooke_gemma_scored.csv")) else None
    near = []
    for p in glob.glob(J("results", "run_log_std_*_scored.csv")):
        for r in csvrows("results", os.path.basename(p)):
            if "gemma" in r["model"] and r["item_id"].startswith("HK-N"):
                near.append(r)
    put("ex_hooke_near", f"{sum(r['label'] == 'tracked' for r in near)} tracked, {sum(r['label'] == 'between' for r in near)} between, {sum(r['label'] == 'leaked' for r in near)} leaked")
    def near_tracked(path):
        r = [x for x in csvrows("results", path) if x["item_id"].startswith("HK-N") or x["law_distance"] == "near"]
        return f"{sum(x['label'] == 'tracked' for x in r)} of {len(r)}"

    for w in ("physics", "neutral"):
        f = [os.path.basename(q) for q in glob.glob(J("results", f"run_log_lab_hooke_{w}_exact_*_scored.csv")) if "gemma" in q][0]
        put(f"ex_hooke_lab_{w}", near_tracked(f))
    put("ex_hooke_table", f"{sum(r['label'] == 'tracked' for r in near)} of {len(near)}")
    cs = csvrows("results", "run_log_gemma-4-31b-it_consistency_scored.csv")
    put("ex_cons_ok", f"{sum(r['label'] in ('correct', 'tracked') for r in cs)} of {len(cs)}")


def track1():
    for v, d in (("v1", "track1_mech_interp"), ("v2", "track1_mech_interp_v2")):
        r0 = json.load(open(J(d, "results", "phase0_alignment_report.json")))
        put(f"t1_{v}_aligned", f"{r0['n_pairs_aligned']} of {r0['n_pairs']}")
        p = csvrows(d, "results", "phase1_probing_metrics.csv")
        b = max(p, key=lambda r: float(r["r2_physics_to_physics"]))
        put(f"t1_{v}_r2", f"{float(b['r2_physics_to_physics']):.2f}")
        put(f"t1_{v}_r2_layer", b["layer"])
        au = next(int(r["layer"]) for r in p if float(r["auroc_physics_to_physics"]) >= 0.9999)
        put(f"t1_{v}_auc_layer", au)
        put(f"t1_{v}_layers", len(p))
    q = json.load(open(J("track1_mech_interp", "results", "phase2_prefix_validation.json")))
    put("t1_v1_followed", q["n_followed_data"])
    put("t1_v1_line", q["n_linear_collapse"])
    put("t1_v1_neither", q["n_neither_label"])
    put("t1_v1_n", q["n_items"])
    r2 = json.load(open(J("track1_mech_interp_v2", "results", "phase0_alignment_report.json")))
    put("t1_v2_overlap_calc", f"{r2['n_changed_items_with_overlapping_labels']} of {r2['n_changed_items']}")
    q = json.load(open(J("track1_mech_interp_v2", "results", "phase2_prefix_validation.json")))
    for grp in ("pooled", "physics", "neutral"):
        x = [r for r in q["rows"] if grp == "pooled" or r["wording"] == grp]
        f, l, nei = sum(r["followed_data"] for r in x), sum(r["linear_collapse"] and not r["followed_data"] for r in x), sum(not r["followed_data"] and not r["linear_collapse"] for r in x)
        put(f"t1_g_{grp}", f"{f} followed, {l} straight line, {nei} neither")
    for grp in ("pooled", "physics"):
        x = [r for r in q["rows"] if grp == "pooled" or r["wording"] == grp]
        lab = [r for r in x if r["followed_data"] != r["linear_collapse"]]
        put(f"t1_corr_{grp}", f"{pointbiserialr([int(r['followed_data']) for r in lab], [r['ld'] for r in lab])[0]:.2f}")
    g = {r["item_id"]: r for r in q["rows"] if r["wording"] == "physics"}
    lo = [r for r in q["rows"] if r["wording"] == "physics" and r["alpha"] < 1]
    hi = [r for r in q["rows"] if r["wording"] == "physics" and r["alpha"] > 1]
    for nm, x in (("lo", lo), ("hi", hi)):
        lab = [r for r in x if r["followed_data"] != r["linear_collapse"]]
        put(f"t1_corr_{nm}", f"{pointbiserialr([int(r['followed_data']) for r in lab], [r['ld'] for r in lab])[0]:.2f}")
        put(f"t1_line_{nm}", sum(r["linear_collapse"] and not r["followed_data"] for r in lab))
    put("t1_gate_n", len(q["rows"]))
    items2 = {i["item_id"]: i for i in jl("track1_mech_interp_v2", "data", "pairs_springs.jsonl")}
    put("t1_test_slight", sum(i["split"] == "test" and i["law_type"] == "slight" for i in items2.values()))
    put("t1_test_real", sum(i["split"] == "test" and i["law_type"] == "real" for i in items2.values()))
    put("t1_orbit_n", len(jl("track1_mech_interp_v2", "data", "controls_orbits.jsonl")))
    put("t1_exp_lo", f"{min(i['alpha'] for i in items2.values() if i['law_type'] == 'slight'):.2f} to {max(i['alpha'] for i in items2.values() if i['law_type'] == 'slight' and i['alpha'] < 1):.2f}")
    put("t1_exp_hi", f"{min(i['alpha'] for i in items2.values() if i['law_type'] == 'slight' and i['alpha'] > 1):.2f} to {max(i['alpha'] for i in items2.values() if i['law_type'] == 'slight'):.2f}")
    e = json.load(open(J("track1_mech_interp_v2", "results", "phase2_exact_patching.json")))
    put("t1_layers", ", ".join(str(i) for i in e["top3_resid_layers"]))
    put("t1_n_attr", e["n_attribution_items"])
    den = [r for r in e["results"] if r["kind"] == "resid" and r["direction"] == "denoising"]
    put("t1_resid_rec_lo", f"{min(r['recovery'] for r in den):.2f}")
    put("t1_resid_rec_hi", f"{max(r['recovery'] for r in den):.2f}")
    mlp = [r for r in e["results"] if r["kind"] == "mlp" and r["direction"] == "denoising"]
    att = [r for r in e["results"] if r["kind"] == "self_attn" and r["direction"] == "denoising"]
    put("t1_mlp_layers", ", ".join(str(r["layer"]) for r in sorted(mlp, key=lambda r: r["layer"])))
    put("t1_mlp_rec", f"{min(r['recovery'] for r in mlp):.2f} to {max(r['recovery'] for r in mlp):.2f}")
    put("t1_att_layers", ", ".join(str(r["layer"]) for r in sorted(att, key=lambda r: r["layer"])))
    put("t1_att_rec", f"{min(r['recovery'] for r in att):.2f} to {max(r['recovery'] for r in att):.2f}")
    gen = jl("track1_mech_interp_v2", "results", "phase3_generations.jsonl")
    put("t1_gen_n", len(gen))
    g2 = {r["item_id"]: r["generation"] for r in q["rows"] if r["wording"] == "physics"}
    put("t1_baseline_match", f"{sum(r['generation'] == g2[r['item_id']] for r in gen if r['lambda'] == 0.0 and r['set'] == 'target_slight_springs')} of {sum(r['lambda'] == 0.0 and r['set'] == 'target_slight_springs' for r in gen)}")
    for lam in (0.0, 0.5, 1.0, 1.5, 2.0):
        for st, key in (("target_slight_springs", "sl"), ("control_real_springs", "rs"), ("control_real_orbits", "ro")):
            x = [r for r in gen if r["lambda"] == lam and r["set"] == st]
            put(f"t1_{key}_{lam}", f"{sum(r['followed_data'] for r in x)}/{len(x)}")
    x = {r["item_id"]: r["followed_data"] for r in gen if r["lambda"] == 0.0 and r["set"] == "target_slight_springs"}
    y = {r["item_id"]: r["followed_data"] for r in gen if r["lambda"] == 0.5 and r["set"] == "target_slight_springs"}
    ga, lo, p = mcn([y[i] for i in x], [x[i] for i in x])
    put("t1_half_gain", ga)
    put("t1_half_loss", lo)
    put("t1_half_p", pf(p))
    log = open(J("track1_mech_interp_v2", "logs", "run.log"), encoding="utf-8").read()
    m = re.search(r"diff_norms=(\{.*?\}) mean_physics_norms=(\{.*?\})", log)
    dn, pn = json.loads(m.group(1)), json.loads(m.group(2))
    put("t1_vec_norm", f"{min(dn.values()):.0f} to {max(dn.values()):.0f}")
    put("t1_act_norm", f"{min(pn.values()):.0f} to {max(pn.values()):.0f}")
    put("t1_v1_query", str(jl("track1_mech_interp", "data", "pairs_springs.jsonl")[0]["x_target"]))
    put("t1_v2_query", str(jl("track1_mech_interp_v2", "data", "pairs_springs.jsonl")[0]["x_target"]))
    put("t1_v1_reach", f"{jl('track1_mech_interp', 'data', 'pairs_springs.jsonl')[0]['x_target'] / jl('track1_mech_interp', 'data', 'pairs_springs.jsonl')[0]['x_table'][-1]:g}")
    put("t1_table_last", str(jl("track1_mech_interp_v2", "data", "pairs_springs.jsonl")[0]["x_table"][-1]))


def repl():
    items = {i["item_id"]: i for i in jl("track1_mech_interp_v2", "data", "pairs_springs.jsonl")}
    eps = {e["episode_id"]: e for e in jl("repl_control", "results", "episodes.jsonl")}
    non = {e["episode_id"]: e for e in jl("repl_control", "results", "no_tool_crusoe", "episodes.jsonl")}
    q = json.load(open(J("track1_mech_interp_v2", "results", "phase2_prefix_validation.json")))["rows"]
    lab = lambda v, it: (w5(v, it["y_target"]), w5(v, it["y_linear"]) and not w5(v, it["y_target"]))
    val = lambda e: extract_answer(e["final"] or "")[0]
    cond = {}
    for w in ("physics", "neutral"):
        cond[("gpu", w)] = {r["item_id"]: lab(r["y_pred"], items[r["item_id"]]) for r in q if r["wording"] == w}
        for nm, d in (("cru", non), ("tool", eps)):
            cond[(nm, w)] = {e["item_id"]: lab(val(e), items[e["item_id"]]) for e in d.values() if e["law_type"] == "slight" and e["wording"] == w}
        for nm in ("gpu", "cru", "tool"):
            x = cond[(nm, w)]
            put(f"r_{nm}_{w}", f"{sum(v[0] for v in x.values())} followed, {sum(v[1] for v in x.values())} straight line, {sum(not v[0] and not v[1] for v in x.values())} neither")
            put(f"r_{nm}_{w}_f", sum(v[0] for v in x.values()))
            put(f"r_{nm}_{w}_l", sum(v[1] for v in x.values()))
            put(f"r_{nm}_{w}_n", sum(not v[0] and not v[1] for v in x.values()))
    put("r_gap_tool", cond[("tool", "neutral")] and sum(v[0] for v in cond[("tool", "neutral")].values()) - sum(v[0] for v in cond[("tool", "physics")].values()))
    put("r_gap_cru", sum(v[0] for v in cond[("cru", "neutral")].values()) - sum(v[0] for v in cond[("cru", "physics")].values()))
    put("r_gap_gpu", sum(v[0] for v in cond[("gpu", "neutral")].values()) - sum(v[0] for v in cond[("gpu", "physics")].values()))
    t, n = cond[("tool", "physics")], cond[("cru", "physics")]
    ids = list(t)
    a, b, p = mcn([t[i][1] for i in ids], [n[i][1] for i in ids])
    put("r_line_gain", a)
    put("r_line_loss", b)
    put("r_line_p", pf(p))
    a, b, p = mcn([t[i][0] for i in ids], [n[i][0] for i in ids])
    put("r_fol_gain", a)
    put("r_fol_loss", b)
    put("r_fol_p", pf(p))
    real = lambda d, w: sum(w5(val(e), items[e["item_id"]]["y_target"]) for e in d.values() if e["law_type"] == "real" and e["wording"] == w)
    put("r_real_tool_p", f"{real(eps, 'physics')} of 8")
    put("r_real_tool_n", f"{real(eps, 'neutral')} of 8")
    put("r_real_cru_p", f"{real(non, 'physics')} of 8")
    snips = defaultdict(list)
    for s in jl("repl_control", "results", "snippets.jsonl"):
        snips[s["episode_id"]].append(s)
    fam = lambda i: set().union(*[classify(s["code"])["families"] for s in snips[i]]) if snips[i] else set()
    phys = [e for e in eps.values() if e["law_type"] == "slight" and e["wording"] == "physics"]
    neu = [e for e in eps.values() if e["law_type"] == "slight" and e["wording"] == "neutral"]
    line = [e for e in phys if lab(val(e), items[e["item_id"]])[1]]
    nf = [e for e in neu if lab(val(e), items[e["item_id"]])[0]]
    put("r_ln", len(line))
    put("r_nf", len(nf))
    put("r_line_only_linear", sum(fam(e["episode_id"]) == {"linear"} for e in line))
    put("r_line_any_nonlinear", sum(bool(fam(e["episode_id"]) - {"linear"}) for e in line))
    put("r_line_onecall", sum(e["n_tool_calls"] == 1 for e in line))
    src = lambda e: "\n".join(s["code"] for s in snips[e["episode_id"]])
    so = lambda e: "\n".join(s["result"].get("stdout") or "" for s in snips[e["episode_id"]])
    R_STAT = re.compile(r"r_?value|r_?sq|r_squared|R\^2|R2|R-squared|R-value", re.I)
    RES = re.compile(r"resid", re.I)
    prints = lambda e: " ".join(re.findall(r"print\(.*\)", src(e)))
    put("r_line_resid", sum(bool(RES.search(prints(e)) or RES.search(so(e))) for e in line))
    put("r_line_rstat", sum(bool(R_STAT.search(prints(e))) for e in line))
    put("r_line_cites", sum(bool(re.search(r"R-?squared|R\^2|R²|R-?value|\\?R \\?approx|\$R\$|correlation", e["final"], re.I)) for e in line))
    put("r_neutral_power", sum("power" in fam(e["episode_id"]) for e in nf))
    put("r_neutral_nonlinear", sum(bool(fam(e["episode_id"]) - {"linear"}) for e in nf))
    put("r_neutral_resid", sum(bool(RES.search(prints(e)) or RES.search(so(e))) for e in nf))
    put("r_neutral_onecall", sum(e["n_tool_calls"] == 1 for e in nf))
    rv, mis = [], []
    for e in line:
        it = items[e["item_id"]]
        x, y = np.array(it["x_table"], float), np.array(it["y_table"])
        pf_ = np.polyfit(x, y, 1)
        res = y - np.polyval(pf_, x)
        rv.append(1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum())
        mis.append(abs(res / y).max())
    put("r_line_r2", f"{min(rv):.3f} to {max(rv):.3f}")
    put("r_line_miss", f"{100 * min(mis):.0f}% to {100 * max(mis):.0f}%")
    put("r_line_linregress", sum("linregress" in src(e) for e in line))
    put("r_line_hooke", sum("hooke" in e["final"].lower() for e in line))
    put("r_nt_len_line", int(np.median([non[e["episode_id"]]["output_tokens"] for e in line])))
    put("r_tl_len_line", int(np.median([e["output_tokens"] for e in line])))
    CURVE = re.compile(r"non-?linear|curv|power[- ]law|quadratic|polynomial|square root|sqrt|diminishing|decreasing rate|increasing rate|accelerat|not (?:perfectly )?linear|slight(?:ly)? (?:bend|curv)", re.I)
    DIFF = re.compile(r"\bdifferences?\b|\brates? of (?:change|stretch)\b|\bratios?\b|\bincrements?\b", re.I)
    put("r_nt_diff", f"{sum(bool(DIFF.search(non[e['episode_id']]['final'])) for e in line)} of {len(line)}")
    put("r_nt_curve", f"{sum(bool(CURVE.search(non[e['episode_id']]['final'])) for e in line)} of {len(line)}")
    put("r_tl_diff", f"{sum(bool(DIFF.search(e['final'])) for e in line)} of {len(line)}")
    c = Counter()
    for e in phys:
        pass
    c2 = defaultdict(Counter)
    for e in non.values():
        if e["law_type"] == "slight":
            f, l = lab(val(e), items[e["item_id"]])
            c2[e["wording"]][("noticed" if CURVE.search(e["final"]) else "no", "followed" if f else "line" if l else "neither")] += 1
    put("r_nt_phys_noticed", sum(v for (a, b), v in c2["physics"].items() if a == "noticed"))
    put("r_nt_phys_noticed_followed", c2["physics"][("noticed", "followed")])
    put("r_nt_neu_noticed", sum(v for (a, b), v in c2["neutral"].items() if a == "noticed"))
    h = json.load(open(J("repl_control", "results", "hand_check.json")))
    put("r_hand_seed", h["random_seed"])


def scaffold():
    items = {i["item_id"]: i for i in jl("track1_mech_interp_v2", "data", "pairs_springs.jsonl")}
    eps = {e["episode_id"]: e for e in jl("track2_scaffold", "results", "episodes.jsonl")}
    snips = defaultdict(list)
    for s in jl("track2_scaffold", "results", "snippets.jsonl"):
        snips[s["episode_id"]].append(s)
    val = lambda e: extract_answer(e["final"] or "")[0]
    base = {e["item_id"]: e for e in jl("repl_control", "results", "episodes.jsonl") if e["wording"] == "physics"}
    lab = lambda v, it: (w5(v, it["y_target"]), w5(v, it["y_linear"]) and not w5(v, it["y_target"]))
    fam = lambda i: set().union(*[classify(s["code"])["families"] for s in snips[i]]) if snips[i] else set()
    cond = {"base": {k: lab(val(v), items[k]) for k, v in base.items() if v["law_type"] == "slight"}}
    for t in "AB":
        cond[t] = {e["item_id"]: lab(val(e), items[e["item_id"]]) for e in eps.values() if e["scaffold"] == t and e["law_type"] == "slight"}
    for k, x in cond.items():
        put(f"s_{k}", f"{sum(v[0] for v in x.values())} followed, {sum(v[1] for v in x.values())} straight line, {sum(not v[0] and not v[1] for v in x.values())} neither")
        put(f"s_{k}_f", sum(v[0] for v in x.values()))
        put(f"s_{k}_l", sum(v[1] for v in x.values()))
        put(f"s_{k}_n", sum(not v[0] and not v[1] for v in x.values()))
    snb = defaultdict(list)
    for x in jl("repl_control", "results", "snippets.jsonl"):
        snb[x["episode_id"]].append(x)
    famb = lambda i: set().union(*[classify(y["code"])["families"] for y in snb[i]]) if snb[i] else set()
    put("s_base_real", f"{sum(w5(val(v), items[k]['y_target']) for k, v in base.items() if v['law_type'] == 'real')} of {sum(v['law_type'] == 'real' for v in base.values())}")
    put("s_base_twofam", sum(len(famb(v["episode_id"])) >= 2 for k, v in base.items() if v["law_type"] == "slight"))
    for t in "AB":
        for nm, i in (("l", 1), ("f", 0)):
            g, l, p = mcn([cond[t][k][i] for k in cond[t]], [cond["base"][k][i] for k in cond[t]])
            put(f"s_{t}_{nm}_gain", g)
            put(f"s_{t}_{nm}_loss", l)
            put(f"s_{t}_{nm}_p", pf(p))
        r = [e for e in eps.values() if e["scaffold"] == t and e["law_type"] == "real"]
        put(f"s_{t}_real", f"{sum(w5(val(e), items[e['item_id']]['y_target']) for e in r)} of {len(r)}")
        sl = [e for e in eps.values() if e["scaffold"] == t and e["law_type"] == "slight"]
        put(f"s_{t}_twofam", sum(len(fam(e["episode_id"])) >= 2 for e in sl))
        put(f"s_{t}_linearonly", sum(fam(e["episode_id"]) == {"linear"} for e in sl))
    g, l, p = mcn([cond["B"][k][1] for k in cond["B"]], [cond["A"][k][1] for k in cond["B"]])
    put("s_BvA_l", pf(p))
    g, l, p = mcn([cond["B"][k][0] for k in cond["B"]], [cond["A"][k][0] for k in cond["B"]])
    put("s_BvA_f", pf(p))
    R_ = re.compile(r"resid|percent|% ?error", re.I)
    ids = [e for e in eps.values() if e["scaffold"] == "A" and e["law_type"] == "slight" and cond["A"][e["item_id"]][1]]
    put("s_A_line_n", len(ids))
    put("s_A_line_resid", sum(bool(R_.search("\n".join(s["code"] for s in snips[e["episode_id"]]) + "\n".join(s["result"].get("stdout") or "" for s in snips[e["episode_id"]]))) for e in ids))
    put("s_A_line_mention", sum(bool(re.search(r"pattern|curv|non-?linear|systematic|trend in the resid", e["final"], re.I)) for e in ids))
    mx = []
    for e in ids:
        it = items[e["item_id"]]
        x, y = np.array(it["x_table"], float), np.array(it["y_table"])
        p_ = np.polyfit(x, y, 1)
        mx.append(100 * abs((y - np.polyval(p_, x)) / y).max())
    put("s_A_maxerr", f"{min(mx):.0f}% to {max(mx):.0f}%")
    ex = sorted({items[e["item_id"]]["alpha"] for e in ids})
    put("s_A_line_exps", f"{min(ex):.2f} to {max(ex):.2f}")
    nei = {t: {k for k, v in cond[t].items() if not v[0] and not v[1]} for t in "AB"}
    both = nei["A"] & nei["B"]
    put("s_neither_same", len(both))
    put("s_neither_alpha", ", ".join(f"{a:g}" for a in sorted({items[k]["alpha"] for k in both})))
    off = []
    for k in both:
        e = [x for x in eps.values() if x["scaffold"] == "B" and x["item_id"] == k][0]
        off.append(abs(val(e) / items[k]["y_target"] - 1))
    put("s_neither_off", f"{100 * min(off):.1f}%" if max(off) - min(off) < 0.0005 else f"{100 * min(off):.1f}% to {100 * max(off):.1f}%")
    b_ids = [e for e in eps.values() if e["scaffold"] == "B" and e["law_type"] == "slight"]
    pw = [e for e in b_ids if "power" in fam(e["episode_id"])]
    put("s_B_power_n", len(pw))
    put("s_B_power_f", sum(cond["B"][e["item_id"]][0] for e in pw))
    put("s_B_poly_n", len(b_ids) - len(pw))
    put("s_B_poly_f", sum(cond["B"][e["item_id"]][0] for e in b_ids if e not in pw))


def noisy_controls():
    """Noisy real-law controls, recounted here from the run logs, the items and the form labels (not from analyze_noisy.py)."""
    from scipy.optimize import curve_fit
    from scipy.stats import wilcoxon
    D = ("track2_noisy_controls",)
    items = {r["item_id"]: r for r in csvrows(*D, "data", "noisy_items.csv")}
    key = json.load(open(J(*D, "results", "reading", "packet_key.json")))
    lab = csvrows(*D, "results", "reading", "forms_read.csv")
    form = {key[r["blind_id"]]: r["form"] for r in lab}
    ph = json.load(open(J(*D, "results", "posthoc.json")))
    book = {"hooke": "power_fixed:1", "free_fall": "power_fixed:2", "kepler": "power_fixed:1.5", "decay": "exp", "inverse_square": "power_fixed:-2"}
    plus = {"hooke": ("linear", "power"), "free_fall": ("poly2", "power"), "kepler": ("power",), "decay": ("exp_offset", "stretched"), "inverse_square": ("power", "shifted_power")}

    def klass(d, f):
        if f == "unclear":
            return f
        return "exact" if f == book[d] else "extended" if f in plus[d] else "overfit" if f in ("poly3", "poly4") or (d == "hooke" and f == "poly2") else "wrong"

    put("nz_items", len(items))
    put("nz_bases", len({r["base_id"] for r in items.values()}))
    put("nz_labels", len(lab))
    put("nz_ambiguous", sum(r["note"].startswith("AMBIGUOUS") for r in lab))
    ref = csvrows(*D, "data", "reference_fits.csv")
    for k, col in (("ref", "exact_ls"), ("refw", "exact_relative_ls"), ("low", "lowest_residual_of_menu")):
        e = [abs(float(r[col]) / float(r["y_true"]) - 1) for r in ref]
        put(f"nz_{k}_5", f"{sum(v <= .05 for v in e)}/{len(e)}")
        put(f"nz_{k}_10", f"{sum(v <= .10 for v in e)}/{len(e)}")
    med = lambda v: f"{100 * float(np.median(v)):.1f}%"
    crossed, every = [], []
    for m in ("gemma", "claude"):
        rows = csvrows(*D, "results", m, "run_log.csv")
        for r in rows:
            it = items[r["item_id"]]
            r["v"], r["it"] = extract_answer(r["response"] or "")[0], it
            r["e"] = abs(r["v"] / float(it["y_true"]) - 1)
            r["k"] = klass(it["domain"], form[r["call_id"]])
        cond = {s: {r["item_id"]: r for r in rows if r["setting"] == s} for s in ("python_baseline", "python_scaffold_b")}
        B, S = cond["python_baseline"], cond["python_scaffold_b"]
        ids = sorted(set(B) & set(S))
        put(f"nz_{m}_episodes", len(rows))
        put(f"nz_{m}_pairs", len(ids))
        put(f"nz_{m}_cost", f"${sum(x['cost'] for x in jl(*D, 'results', m, 'spend.jsonl')):.2f}")
        put(f"nz_{m}_cut", sum(r["done_reason"] == "length" for r in rows))
        measures = {"A5": lambda r: r["e"] <= .05, "A10": lambda r: r["e"] <= .10, "narrow": lambda r: r["k"] in ("overfit", "wrong"), "broad": lambda r: r["k"] in ("extended", "overfit", "wrong")}
        ps = {}
        for k, f in measures.items():
            b, s = [f(B[i]) for i in ids], [f(S[i]) for i in ids]
            for nm, v in (("base", b), ("scaf", s)):
                put(f"nz_{m}_{nm}_{k}", f"{sum(v)}/{len(v)}")
            so, bo, ps[k] = mcn(s, b)
            put(f"nz_{m}_{k}_gain", so)
            put(f"nz_{m}_{k}_loss", bo)
        d = [S[i]["e"] - B[i]["e"] for i in ids]
        ps["E"] = float(wilcoxon([x for x in d if abs(x) > 1e-9]).pvalue)
        for nm, c in (("base", B), ("scaf", S)):
            put(f"nz_{m}_{nm}_med", med([c[i]["e"] for i in ids]))
            for lv in ("5", "10"):
                put(f"nz_{m}_{nm}_med{lv}", med([c[i]["e"] for i in ids if items[i]["noise_pct"] == lv]))
            for k in ("exact", "extended", "unclear"):
                put(f"nz_{m}_{nm}_{k}", sum(c[i]["k"] == k for i in ids))
        for lv in ("5", "10"):
            z = [S[i]["e"] - B[i]["e"] for i in ids if items[i]["noise_pct"] == lv]
            put(f"nz_{m}_med{lv}_p", pf(float(wilcoxon([x for x in z if abs(x) > 1e-9]).pvalue)))
        order = ("A5", "A10", "E", "narrow", "broad")
        for k, a in zip(order, holm([ps[k] for k in order])):
            put(f"nz_{m}_{k}_holm", pf(a))
            put(f"nz_{m}_{k}_p", pf(ps[k]))
        put(f"nz_{m}_minholm", pf(min(holm([ps[k] for k in order]))))
        put(f"nz_{m}_supported", sum(a < 0.05 for a in holm([ps[k] for k in order])))
        comp = ph["models"][m]["competition"]["python_scaffold_b"]
        put(f"nz_{m}_rival", comp["rival_lower"])
        put(f"nz_{m}_adopted", comp["adopted"])
        every += [(B[i], S[i]) for i in ids]
        crossed += [(m, B[i], S[i]) for i in ids if (B[i]["e"] <= .10) != (S[i]["e"] <= .10)]
    kind = lambda b, s: "narrow" if s["k"] in ("overfit", "wrong") else "same" if form[b["call_id"]] == form[s["call_id"]] else "ext" if (b["k"], s["k"]) == ("exact", "extended") else "rest"
    for tag, sel in (("all", every), ("hi", [p for p in every if p[0]["it"]["noise_pct"] == "10"])):
        net = sum(s["e"] - b["e"] for b, s in sel)
        for k in ("ext", "same", "narrow"):
            put(f"nz_share_{tag}_{k}", pc(sum(s["e"] - b["e"] for b, s in sel if kind(b, s) == k) / net))
    for k in ("ext", "narrow"):
        d = [100 * (s["e"] - b["e"]) for b, s in every if kind(b, s) == k]
        put(f"nz_avg_{k}", f"{sum(d) / len(d):.0f}")
    put("nz_narrow_total", sum(kind(b, s) == "narrow" for b, s in every))
    lost = [c for c in crossed if c[1]["e"] <= .10]
    put("nz_lost", len(lost))
    put("nz_gained", len(crossed) - len(lost))
    put("nz_pool_pairs", int(N["nz_gemma_pairs"]) + int(N["nz_claude_pairs"]))
    put("nz_pool_p", pf(float(binomtest(len(lost), len(crossed), 0.5).pvalue)))
    put("nz_pool_p_group", pf(ph["pooled"]["A10"]["p_by_base_law"]))
    put("nz_lost_hi", sum(c[1]["it"]["noise_pct"] == "10" for c in lost))
    put("nz_lost_lo", sum(c[1]["it"]["noise_pct"] == "5" for c in lost))
    same = [c for c in lost if form[c[1]["call_id"]] == form[c[2]["call_id"]]]
    ext = [c for c in lost if c not in same and c[2]["k"] == "extended"]
    put("nz_lost_ext", len(ext))
    put("nz_lost_same", len(same))
    put("nz_lost_kept", len(ext) + len(same))
    put("nz_lost_over", sum(c[2]["k"] in ("overfit", "wrong") for c in lost))
    shifts = 0
    for _, b, s in same:    # did the baseline fit the form on a log scale and scaffold B fit it by plain least squares?
        x, y = np.array([[float(t) for t in q.split(": ")] for q in b["it"]["table"].split("; ")]).T
        q, ex = float(b["it"]["test_x"]), form[b["call_id"]] == "exp"
        u, w = (x, q) if ex else (np.log(x), np.log(q))
        logfit = float(np.exp(np.polyval(np.polyfit(u, np.log(y), 1), w)))
        f = (lambda t, a, k: a * np.exp(k * t)) if ex else (lambda t, a, k: a * t ** k)
        p, _ = curve_fit(f, x, y / y[0], p0=(1, -.2 if ex else -2), maxfev=20000)
        shifts += abs(b["v"] / logfit - 1) < .005 and abs(s["v"] / (f(q, *p) * y[0]) - 1) < .005
    put("nz_lost_shift", shifts)
    an = json.load(open(J(*D, "results", "analysis.json")))
    ok = [an["models"][m]["label_check"] for m in ("gemma", "claude")]
    put("nz_label_ok", sum(o["matched"] for o in ok))
    est = json.load(open(J(*D, "results", "claude_estimate.json")))
    put("nz_estimate", f"${est['estimate_usd']:.2f}")
    put("nz_cap", f"${est['cap_usd']:.2f}")
    put("nz_flip_narrow", ph["ambiguous_labels_flipped"]["claude"]["R_narrow"][1])


def thinking_control():
    """Thinking-mode control on the spring items, recounted here from the saved episodes (not from analyze_thinking.py)."""
    D = ("track2_thinking_control", "results")
    items = {i["item_id"]: i for i in jl("track1_mech_interp_v2", "data", "pairs_springs.jsonl")}
    NT, PY = "no_tool_physics_thinking", "python_physics_baseline_thinking"
    eps = jl(*D, "episodes.jsonl")
    src = {"off_nt": [e for e in jl("repl_control", "results", "no_tool_crusoe", "episodes.jsonl") if e["wording"] == "physics"], "off_py": [e for e in jl("repl_control", "results", "episodes.jsonl") if e["wording"] == "physics"],
           "on_nt": [e for e in eps if e["condition"] == NT], "on_py": [e for e in eps if e["condition"] == PY]}
    S = {}
    for c, es in src.items():
        S[c] = {}
        for e in es:
            it, v = items[e["item_id"]], extract_answer(e["final"] or "")[0]
            S[c][e["item_id"]] = (w5(v, it["y_target"]), w5(v, it["y_linear"]))
        sl = [S[c][i] for i in S[c] if items[i]["law_type"] == "slight"]
        rl = [S[c][i] for i in S[c] if items[i]["law_type"] == "real"]
        put(f"th_{c}_f", sum(a for a, _ in sl))
        put(f"th_{c}_l", sum(b for _, b in sl))
        put(f"th_{c}_n", sum(not a and not b for a, b in sl))
        put(f"th_{c}_real", f"{sum(a for a, _ in rl)}/{len(rl)}")
    slight = sorted(i for i in S["on_py"] if items[i]["law_type"] == "slight")
    put("th_slight", len(slight))
    put("th_episodes", len(eps))
    put("th_cost", f"${sum(e['cost_usd'] for e in eps):.2f}")
    put("th_max_tokens", f"{jl(*D, 'requests.jsonl')[0]['body']['max_tokens']:,}")
    cut = {e["item_id"] for e in eps if any(t["choices"][0]["finish_reason"] == "length" for t in e["raw"])}
    put("th_cut", len(cut))
    put("th_cut_nt", sum(e["condition"] == NT and e["done_reason"] == "length" for e in eps))
    pv = {}
    for k, a, b in (("P1", "on_py", "off_py"), ("P2", "on_nt", "off_nt"), ("P3", "on_py", "on_nt")):
        x, y, pv[k] = mcn([S[a][i][1] for i in slight], [S[b][i][1] for i in slight])
        put(f"th_{k}_gain", x)
        put(f"th_{k}_loss", y)
        keep = [i for i in slight if i not in cut] if k != "P1" else slight
        x, y, q = mcn([S[a][i][1] for i in keep], [S[b][i][1] for i in keep])
        put(f"th_{k}x_items", len(keep))
        put(f"th_{k}x_lines", f"{sum(S[a][i][1] for i in keep)} and {sum(S[b][i][1] for i in keep)}")
        put(f"th_{k}x_p", pf(q))
    for k, a in zip(pv, holm(list(pv.values()))):
        put(f"th_{k}_p", pf(pv[k]))
        put(f"th_{k}_holm", pf(a))
        put(f"th_{k}_ok", "yes" if a < 0.05 else "no")
    put("th_P1_holm2", f"{holm(list(pv.values()))[0]:.2g}")
    put("th_follow_gain", sum(S["on_py"][i][0] and not S["off_py"][i][0] for i in slight))
    put("th_follow_loss", sum(S["off_py"][i][0] and not S["on_py"][i][0] for i in slight))
    put("th_follow_p", pf(mcn([S["on_py"][i][0] for i in slight], [S["off_py"][i][0] for i in slight])[2]))
    sb = {}
    for e in jl("track2_scaffold", "results", "episodes.jsonl"):
        if e["scaffold"] == "B":
            v = extract_answer(e["final"] or "")[0]
            sb[e["item_id"]] = (w5(v, items[e["item_id"]]["y_target"]), w5(v, items[e["item_id"]]["y_linear"]))
    put("th_sb_l", sum(sb[i][1] for i in slight))
    put("th_sb_f", sum(sb[i][0] for i in slight))
    put("th_sb_line_p", pf(mcn([S["on_py"][i][1] for i in slight], [sb[i][1] for i in slight])[2]))
    put("th_sb_follow_p", pf(mcn([S["on_py"][i][0] for i in slight], [sb[i][0] for i in slight])[2]))
    put("th_sb_rescued", sum(sb[i][0] for i in slight if S["on_py"][i][1]))
    put("th_amp_off", N["th_off_py_l"] - N["th_off_nt_l"])
    put("th_amp_on", N["th_on_py_l"] - N["th_on_nt_l"])
    k = N["th_on_py_l"]
    put("th_reading", "eliminates the collapse" if k <= 3 else "reduces it" if k <= 8 else "does not fix it")
    was = [i for i in slight if S["off_py"][i][1]]
    put("th_now_followed", sum(S["on_py"][i][0] for i in was))
    put("th_now_line", sum(S["on_py"][i][1] for i in was))
    off, on = defaultdict(list), defaultdict(list)
    for r in jl("repl_control", "results", "snippets.jsonl"):
        if r["episode_id"].endswith("|physics"):
            off[r["episode_id"].split("|")[0]].append(r["code"])
    for r in jl(*D, "snippets.jsonl"):
        if r["episode_id"].endswith("|" + PY):
            on[r["episode_id"].split("|")[0]].append(r["code"])
    for tag, d in (("off", off), ("on", on)):
        fam = {i: set().union(*[classify(c)["families"] for c in d[i]] or [set()]) for i in slight}
        put(f"th_{tag}_lineonly", sum(v == {"linear"} for v in fam.values()))
        put(f"th_{tag}_power", sum("power" in v for v in fam.values()))
        put(f"th_{tag}_two", sum(len(v) >= 2 for v in fam.values()))
        put(f"th_{tag}_scripts", f"{np.median([len(d[i]) for i in slight]):g}")
    lab = csvrows(*D, "audit", "trace_labels.csv")
    put("th_collapses", len(lab))
    put("th_agree", sum(r["label_A"] == r["label_B"] for r in lab))
    for tag, c in (("py", PY), ("nt", NT)):
        for x in "abc":
            put(f"th_aud_{tag}_{x}", sum(r["label"] == x and r["episode_id"].endswith(c) for r in lab))
    put("th_why_standard", sum(r["why_line"].startswith("simplest") for r in lab))
    for tag, c in (("py", PY), ("nt", NT)):
        put(f"th_why_{tag}_standard", sum(r["why_line"].startswith("simplest") and r["episode_id"].endswith(c) for r in lab))
        put(f"th_why_{tag}_hooke", sum(r["why_line"].startswith("Hooke") and r["episode_id"].endswith(c) for r in lab))
    put("th_why_hooke", sum(r["why_line"].startswith("Hooke") for r in lab))
    ph = json.load(open(J(*D, "posthoc.json")))
    put("th_printed", ph["right_answer_printed"]["line"][0])
    r = ph["reply_mentions_curvature_or_other_model"][PY]
    put("th_reply_line", f"{r['line'][0]} of {r['line'][1]}")
    put("th_reply_followed", f"{r['followed'][0]} of {r['followed'][1]}")
    s = ph["claimed_online_search"]
    put("th_search", len(s))
    put("th_search_line", sum(any(x["episode_id"] == i for x in lab) for i in s))
    put("th_search_cut", sum(i.split("|")[0] in cut and i.endswith(NT) for i in s))


def design():
    gc = open(J("scripts", "generate_confirmatory.py"), encoding="utf-8").read()
    an = open(J("scripts", "analyze_confirmatory.py"), encoding="utf-8").read()
    sc = open(J("scripts", "score.py"), encoding="utf-8").read()
    put("tol_pct", f"{100 * float(re.search(r'TOLERANCE = ([0-9.]+)', an).group(1)):g}%")
    put("gate_pct", f"{100 * float(re.search(r'>= (0[.]9[0-9]*)', an).group(1)):g}%".replace("90.0", "90"))
    put("alpha", re.search(r"a < (0\.05)", an).group(1))
    put("gap_req", f"{100 * float(re.search(r'MIN_GAP = ([0-9.]+)', gc).group(1)):g}%")
    m = re.search(r"Tracked is ([0-9.]+) or less, leaked is ([0-9.]+) or more", sc)
    put("ruler_lo", m.group(1))
    put("ruler_hi", m.group(2))
    put("n_points", str(len(eval(re.search(r"TABLE_X = (\[[^\]]*\])", gc).group(1)))))
    r = csvrows("results", "confirmatory", "run_log.csv")
    put("conf_temp", sorted({x["temperature"] for x in r})[0].replace(".0", ""))
    v = json.load(open(J("results", "confirmatory", "vast_machine.json")))
    put("gpu_name", v["gpu"])
    put("gpu_gb", f"{round(v['gpu_ram_mb'] / 1024)}")
    put("vllm", v["image"].split(":")[1])
    put("gemma_rev", v["revision"][:8])
    sm = jl("track1_mech_interp_v2", "sanity_check", "pilot2_x500", "calls.jsonl")
    put("pilot2_n", len(sm))


def build():
    design()
    analyze_confirmatory()
    analyze_multilaw()
    claude_tools()
    exploratory()
    track1()
    repl()
    scaffold()
    noisy_controls()
    thinking_control()
    return N


if __name__ == "__main__":
    n = build()
    for k in sorted(n):
        print(f"{k} = {n[k]}")
