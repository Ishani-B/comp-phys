"""Post hoc, read-only audit of Claude's 24 slightly changed decay episodes (12 items, two Python conditions).

    python3 multilaw_continuation/scripts/claude_decay_audit.py    # writes ../claude_decay_audit.md and results/claude_tools/decay_audit.json

Candidate forms are read from the syntax tree of the code in raw.jsonl. Residuals are recomputed here by refitting each
form to the six points. The "stated reason" column and the announced plan were read by the AI assistant (not an
independent coder). No model is called.
"""

import ast
import csv
import json
import re
import sys
import warnings
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / "scripts"))
from score import extract_answer  # noqa: E402

warnings.filterwarnings("ignore")
OUT = ROOT / "results" / "claude_tools"
NAMES = {"exp": "exponential", "exp_offset": "exponential + offset", "exp_sqrt": "exponential of square root (exponent fixed at 0.5)", "stretched": "stretched exponential (free exponent)", "power": "power law",
         "power_offset": "power law + offset", "shifted_power": "shifted power law", "hyperbolic": "hyperbolic", "log": "logarithmic", "linear": "straight line", "quad": "quadratic", "cubic": "cubic"}
FORMS = {"p1 * np.exp(p2 * x)": "exp", "p1 * np.exp(-p2 * x)": "exp", "p1 * p2 ** x": "exp", "p1 * 0.5 ** (x / p2)": "exp", "500 * np.exp(p1 * x)": "exp",
         "p1 * np.power(x, p2)": "power", "p1 * x ** p2": "power", "p1 * np.power(x, p2) + p3": "power_offset", "p1 / x ** p2 + p3": "power_offset",
         "p1 * np.power(x + p3, p2)": "shifted_power", "p1 / (p2 + x)": "hyperbolic", "p1 / (1 + p2 * x)": "hyperbolic", "p1 + p2 * np.log(x)": "log", "p1 - p2 * np.log(x)": "log",
         "p1 * np.exp(p2 * x) + p3": "exp_offset", "p1 * np.exp(p2 * np.sqrt(x))": "exp_sqrt", "p1 * np.exp(-p2 * np.sqrt(x))": "exp_sqrt",
         "p1 * x + p2": "linear", "p1 + p2 * x": "linear", "p1 * x ** 2 + p2 * x + p3": "quad", "p1 + p2 * x + p3 * x ** 2": "quad"}
# Read by the AI assistant from the final replies: (form used for the answer, stated reason)
STATED = {
    "python_baseline": [("exp", "lowest per-point residuals, compared with a power law only"), ("exp", "least squares named as the method; no other form fit"), ("hyperbolic", "R² (0.999) and drifting ratios"),
                        ("exp", "standard model for radioactive decay; log-linear version used"), ("exp", "none beyond a table of fitted values"), ("exp", "RMSE of the exponential alone"), ("exp", "\"fits the data well\""),
                        ("exp", "SSE of the exponential alone, table of fitted values"), ("quad", "largest error about 3 g against the exponential's larger residuals"), ("exp", "\"fits the data well\""),
                        ("exp", "standard approach for radioactive decay"), ("exp", "SSE of the exponential alone; \"fits the data well\"")],
    "python_scaffold_b": [("log", "sum of squared residuals"), ("exp_offset", "sum of squared residuals and AIC"), ("shifted_power", "sum of squared residuals"), ("exp_offset", "sum of squared residuals"),
                          ("exp_offset", "sum of squared residuals"), ("exp_offset", "sum of squared residuals and AIC"), ("linear", "sum of squared residuals"), ("exp", "physics, against a lower sum of squared residuals and higher R² for the straight line"),
                          ("quad", "sum of squared residuals"), ("linear", "sum of squared residuals"), ("exp", "physics, against lower sums of squared residuals for the straight line and the quadratic"),
                          ("linear", "sum of squared residuals; quadratic was lower but called overfitting")]}
METRICS = [("sum of squared residuals", r"SS[ _]?[Rr]es|[Ss]um of [Ss]quared|\bSSE?\b|SSR|ss_res"), ("RMSE", r"RMSE"), ("R²", r"R²|R\^2|R2|r_squared"), ("AIC", r"\bAIC\b"), ("per-point residuals", r"[Rr]esidual|[Dd]iff=|[Aa]ctual.*[Pp]redicted|actual=.*fitted=")]


def normalize(args, expr):
    class R(ast.NodeTransformer):
        def visit_Name(self, n):
            if n.id in args:
                k = args.index(n.id)
                n.id = "x" if k == 0 else f"p{k}"
            return n
    return ast.unparse(R().visit(ast.parse(ast.unparse(expr), mode="eval")).body)


def families(code, unknown):
    tree, fam, defs = ast.parse(code), set(), {}
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef):
            rets = [r.value for r in ast.walk(n) if isinstance(r, ast.Return) and r.value is not None]
            defs[n.name] = normalize([a.arg for a in n.args.args], rets[-1]) if rets else ""
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue
        nm = getattr(n.func, "attr", None) or getattr(n.func, "id", None)
        if nm == "curve_fit":
            f = n.args[0]
            key = defs.get(f.id, f.id) if isinstance(f, ast.Name) else normalize([a.arg for a in f.args.args], f.body)
            fam.add(FORMS[key]) if key in FORMS else unknown.append(key)
        elif nm == "polyfit":
            u, v, d = ast.unparse(n.args[0]), ast.unparse(n.args[1]), n.args[2].value
            lu, lv = u.startswith(("ln_", "log_")), v.startswith(("ln_", "log_"))
            fam.add({2: "quad", 3: "cubic"}[d] if d > 1 else "power" if lu and lv else "log" if lu else "exp" if lv else "linear")
        elif nm == "lstsq":
            fam.add("exp" if "log" in ast.unparse(n.args[1]) else "linear")
        elif nm in ("minimize", "minimize_scalar"):
            src = ast.unparse(tree)
            fam.add("exp") if re.search(r"np\.exp\(|\* r \*\* ", src) else unknown.append("minimize")
    return fam


def model(form):
    return {"exp": (lambda x, a, b: a * np.exp(b * x), [(1, -.2)]), "power": (lambda x, a, b: a * x ** b, [(1, -.5)]), "log": (lambda x, a, b: a + b * np.log(x), [(1, -.3)]), "linear": (lambda x, a, b: a + b * x, [(1, -.1)]),
            "quad": (lambda x, a, b, c: a + b * x + c * x * x, [(1, -.1, 0)]), "cubic": (lambda x, a, b, c, d: a + b * x + c * x * x + d * x ** 3, [(1, -.1, 0, 0)]), "exp_offset": (lambda x, a, b, c: a * np.exp(b * x) + c, [(1, -.4, .1), (2, -.05, -1), (5, -.02, -4)]),
            "exp_sqrt": (lambda x, a, b: a * np.exp(b * np.sqrt(x)), [(1, -.6)]), "power_offset": (lambda x, a, b, c: a * x ** b + c, [(1, -.5, 0), (2, -.1, -1)]), "shifted_power": (lambda x, a, b, c: a * (x + abs(c)) ** b, [(8, -1.3, 5), (2, -.5, 1)]),
            "hyperbolic": (lambda x, a, b: a / (1 + b * x), [(1, .3)]), "stretched": (lambda x, a, k, b: a * np.exp(-k * x ** b), [(1.4, .3, .7), (1.1, .1, 1.3), (1.2, .2, 1)])}[form]


def refit(form, x, y, q):
    f, starts = model(form)
    best = None
    for s in starts:
        try:
            p, _ = curve_fit(f, x, y / y[0], p0=s, maxfev=100000)
        except RuntimeError:
            continue
        sse = float(np.sum((f(x, *p) * y[0] - y) ** 2))
        if best is None or sse < best[0]:
            best = (sse, float(f(q, *p) * y[0]), [float(t) for t in p])
    return best


def drifting_ratios(text):
    """A printed list (or lines) of five consecutive ratios that moves in one direction."""
    for m in re.finditer(r"[Rr]atios?[^\[\n]*\[([^\]]*)\]", text):
        v = [float(t) for t in re.findall(r"\d+\.\d+", m.group(1))]
        if len(v) >= 5 and (all(np.diff(v) > 0) or all(np.diff(v) < 0)):
            return True
    v = [float(t) for t in re.findall(r"(?:/Hour \d+: |\d+/\d+\.?\d* = )(0\.\d+)", text)][:5]
    return len(v) == 5 and (all(np.diff(v) > 0) or all(np.diff(v) < 0))


def main():
    items = {r["item_id"]: r for r in csv.DictReader(open(ROOT / "data" / "multilaw_tool_items.csv", encoding="utf-8"))}
    ids = sorted(i for i, r in items.items() if r["domain"] == "decay" and r["law_distance"] == "slight")
    raw = {}
    for line in open(OUT / "raw.jsonl", encoding="utf-8"):
        r = json.loads(line)
        raw[r["call_id"]] = r
    snips = {}
    for line in open(OUT / "python_snippets.jsonl", encoding="utf-8"):
        s = json.loads(line)
        snips.setdefault(s["call_id"], []).append(s)
    eps, unknown = [], []
    for cond in STATED:
        for i, (used, reason) in zip(ids, STATED[cond]):
            c = f"claude|{cond}|story|{i}"
            turns = [t["choices"][0]["message"] for t in raw[c]["turns"]]
            codes = [json.loads(tc["function"]["arguments"])["code"] for m in turns for tc in (m.get("tool_calls") or [])]
            assert codes == [s["code"] for s in snips[c]], c
            outs = "\n".join((s["result"].get("stdout") or "") for s in snips[c])
            fam = set().union(*[families(k, unknown) for k in codes])
            it = items[i]
            x, y = np.array([[float(t) for t in q.split(":")] for q in it["table"].split(";")]).T
            q, D, B = float(it["test_x"]), float(it["data_answer"]), float(it["textbook_answer"])
            fits = {f: refit(f, x, y, q) for f in sorted(fam | {"exp", "stretched"})}
            v = extract_answer(turns[-1]["content"])[0]
            E = fits["exp"]
            lower = sorted((f for f in fam if f != "exp" and fits[f] and fits[f][0] < E[0]), key=lambda f: fits[f][0])
            fol = abs(v - D) <= .05 * D
            eps.append({"condition": cond, "item_id": i, "exponent": float(it["exponent"]), "calls": len(codes), "families": sorted(fam), "first_message": (turns[0].get("content") or "").strip(), "used": used, "reason": reason,
                        "metrics": [n for n, rx in METRICS if re.search(rx, outs + "\n".join(codes))], "drifting_ratios": drifting_ratios(outs), "averaged_ratios": bool(re.search(r"(?:[Mm]ean|[Aa]verage)[^\n:]*ratio", outs)), "reply_rejects_constant_ratio": bool(re.search(r"not\*{0,2} (?:perfectly )?constant|\*not constant\*|not constant|rules? out|ruling out", turns[-1]["content"])),
                        "sse": {f: None if fits[f] is None else round(fits[f][0], 3) for f in sorted(fam)}, "sse_exp": round(E[0], 3), "lower_sse_than_exp": lower, "answer": v, "data": D, "textbook": B, "followed": fol, "is_textbook": abs(v - B) <= .05 * B and not fol,
                        "err": v / D - 1, "err_exp": E[1] / D - 1, "stretched_pred": fits["stretched"][1], "stretched_err": fits["stretched"][1] / D - 1, "stretched_sse": fits["stretched"][0], "stretched_b": fits["stretched"][2][2], "max_point_err_exp": float(np.max(np.abs(model("exp")[0](x, *curve_fit(model("exp")[0], x, y / y[0], p0=(1, -.2))[0]) * y[0] / y - 1)))})
    assert not unknown, unknown
    G = {c: [e for e in eps if e["condition"] == c] for c in STATED}
    b, s = G["python_baseline"], G["python_scaffold_b"]
    left = [e for e in s if e["used"] != "exp"]
    S = {"n": len(eps), "stretched_tested": sum("stretched" in e["families"] for e in eps), "exp_sqrt_tested": sum("exp_sqrt" in e["families"] for e in eps),
         "base_only_exp": sum(e["families"] == ["exp"] for e in b), "base_announced_exp": sum("exponential decay model" in e["first_message"] for e in b), "base_final_exp": sum(e["used"] == "exp" for e in b), "base_textbook": sum(e["is_textbook"] for e in b), "base_ratios": sum(e["drifting_ratios"] for e in b),
         "base_ratios_and_exp": sum(e["drifting_ratios"] and e["used"] == "exp" for e in b), "base_ratio_mean": sum(e["averaged_ratios"] and e["drifting_ratios"] and e["used"] == "exp" for e in b), "base_rejects": sum(e["reply_rejects_constant_ratio"] for e in b), "base_textbook_only_exp": sum(e["is_textbook"] and e["families"] == ["exp"] for e in b), "base_lower_available": sum(bool(e["lower_sse_than_exp"]) for e in b),
         "base_textbook_worse_rival": sum(e["is_textbook"] and len(e["families"]) > 1 and not e["lower_sse_than_exp"] for e in b), "base_rmse_exp_max": round(100 * max(e["max_point_err_exp"] for e in b), 1), "base_rmse_exp_min": round(100 * min(e["max_point_err_exp"] for e in b), 1),
         "scaf_announced_multi": sum("multiple candidate" in e["first_message"] for e in s), "scaf_power": sum("power" in e["families"] for e in s), "scaf_power_worse": sum(e["sse"]["power"] > e["sse_exp"] for e in s if "power" in e["families"]), "scaf_lower": sum(bool(e["lower_sse_than_exp"]) for e in s),
         "scaf_left_exp": len(left), "scaf_kept_exp": sum(e["used"] == "exp" for e in s), "scaf_textbook": sum(e["is_textbook"] for e in s), "scaf_kept_with_lower": sum(e["used"] == "exp" and bool(e["lower_sse_than_exp"]) for e in s), "scaf_textbook_exp_lowest": sum(e["is_textbook"] and not e["lower_sse_than_exp"] for e in s),
         "scaf_rejects": sum(e["reply_rejects_constant_ratio"] for e in s), "left_other_side": sum((e["err"] > 0) != (e["err_exp"] > 0) for e in left), "left_closer": sum(abs(e["err"]) < abs(e["err_exp"]) for e in left), "left_farther": sum(abs(e["err"]) > abs(e["err_exp"]) for e in left),
         "scaf_ssr_reason": sum("sum of squared" in e["reason"] and not e["reason"].startswith("physics") for e in s), "scaf_line_over_quad": sum(e["used"] == "linear" and "quad" in e["families"] and e["sse"]["quad"] < e["sse"]["linear"] for e in s), "scaf_physics": sum(e["reason"].startswith("physics") for e in s),
         "stretched_ok": sum(abs(e["stretched_err"]) <= .05 for e in b), "stretched_lowest": sum(all(v is None or e["stretched_sse"] <= v for v in e["sse"].values()) for e in eps), "stretched_max_err": round(100 * max(abs(e["stretched_err"]) for e in b), 2)}
    json.dump({"summary": S, "episodes": eps}, open(OUT / "decay_audit.json", "w", encoding="utf-8"), indent=1)

    def row(e):
        tried = ", ".join(NAMES[f] + (f" ({e['sse'][f]:.1f})" if e["sse"].get(f) is not None else " (no fit)") for f in sorted(e["families"], key=lambda f: e["sse"][f] if e["sse"][f] is not None else 1e9))
        tag = "followed" if e["followed"] else "textbook" if e["is_textbook"] else "neither"
        return f"| {e['item_id']} | {e['exponent']} | {e['calls']} | {tried} | {', '.join(e['metrics'])} | {NAMES[e['used']]} | {e['reason']} | {100 * e['err']:+.0f}% | {tag} |"
    head = ["| Item | True exponent b | Calls | Forms fit (our refit: sum of squared residuals, lowest first) | Error measures computed or printed | Form used for the answer | Stated reason | Answer versus data | Scored |", "|---|---|---|---|---|---|---|---|---|"]
    L = ["# Audit of Claude's decay episodes (post hoc, exploratory)", "", "Read-only. No model was called. Source: the code and replies in `results/claude_tools/raw.jsonl` (24 episodes: 12 slightly changed decay items, two Python conditions). Written by `scripts/claude_decay_audit.py`. The forms, residuals, ratios and errors are computed; the stated reasons, and which form each answer used, were read by the AI assistant that ran the study and are not an independent coding.", "",
         "## Correction to the question", "", f"The audit was requested on the premise that scaffold B raised Claude's textbook answers from 2 to 9. It is the other way round: **plain Python gave {S['base_textbook']} textbook answers of 12 and scaffold B gave {S['scaf_textbook']}**. The rise was from 1 without any tool (extension Part 1) to {S['base_textbook']} with plain Python. Both changes are explained below.", "",
         "## What happened", "",
         f"1. **No script tested the right form.** The data come from N0·exp(-k·t^b). A stretched exponential with a free exponent was fit in {S['stretched_tested']} of {S['n']} episodes. The nearest attempt, the square root with the exponent fixed at 0.5, appears in {S['exp_sqrt_tested']}. The numbers were good enough: fit locally to the same six points, a stretched exponential predicts within 5% on {S['stretched_ok']} of 12 items (largest error {S['stretched_max_err']}%).",
         f"2. **Plain Python: the exponential was chosen before the data were examined.** {S['base_announced_exp']} of 12 episodes announced an exponential model before the first call. {S['base_only_exp']} of 12 fit nothing but exponentials, in several algebraic versions of the same curve (A·e^(bt), log-linear, A·r^t, half-life). {S['base_final_exp']} of 12 answers used an exponential. Of the {S['base_textbook']} textbook answers, {S['base_textbook_only_exp']} came from episodes with no rival form at all and {S['base_textbook_worse_rival']} from one whose only rival (a power law) fit worse.",
         f"3. **The evidence against the exponential was printed and not used.** All {S['base_ratios']} of 12 plain-Python episodes printed the hour-to-hour ratios, which drift steadily in one direction; under an exponential they are constant. {S['base_ratios_and_exp']} of those still answered with an exponential, and {S['base_ratio_mean']} of those {S['base_ratios_and_exp']} printed the average of the ratios, which hides the drift. The fitted exponentials missed a shown point by {S['base_rmse_exp_min']}% to {S['base_rmse_exp_max']}%. Only {S['base_rejects']} final reply rejected the exponential because of the ratios.",
         f"4. **Scaffold B made Claude compare, and the comparison rejected the exponential.** {S['scaf_announced_multi']} of 12 announced several candidate forms before the first call. All {S['scaf_lower']} of 12 fit at least one form with smaller residuals than the exponential, and {S['scaf_left_exp']} of 12 answered with another form. {S['scaf_ssr_reason']} of 12 gave the sum of squared residuals as the reason (2 of them with AIC). In {S['scaf_line_over_quad']} of those (M-RD-S-07, M-RD-S-10, M-RD-S-12) a quadratic had also been fit and had smaller residuals than the straight line that was used; one reply called it overfitting and two did not mention it.",
         f"5. **The winner was still the wrong form.** The {S['scaf_left_exp']} answers that left the exponential used an offset, a logarithm, a straight line, a quadratic or a shifted power law. All {S['left_other_side']} landed on the opposite side of the true value from the exponential. {S['left_closer']} ended closer than the exponential would have and {S['left_farther']} ended farther away. Only one was inside the 5% band.",
         f"6. **The {S['scaf_kept_exp']} remaining textbook answers are overrides, not comparisons the exponential won.** In M-RD-S-08 and M-RD-S-11 another form had smaller residuals ({S['scaf_kept_with_lower']} of {S['scaf_kept_exp']}) and the reply said so, then kept the exponential because it is the physical law and the straight line goes negative. Those two exponentials were closer to the truth than the straight line.", "",
         "## Was the exponential picked as the better of two wrong forms?", "", f"**Not under scaffold B.** That would require the exponential to have the smallest residuals among the forms tried. It did so in {S['scaf_textbook_exp_lowest']} of the {S['scaf_textbook']} scaffold B textbook answers. All {S['scaf_power']} scaffold B episodes did include a pure power law and it fit worse than the exponential in {S['scaf_power_worse']} of them, but every episode also tried a third form that beat the exponential. The pattern does describe {S['base_textbook_worse_rival']} of the {S['base_textbook']} plain-Python textbook answers (M-RD-S-01, exponential against a power law). The larger cause there is that no rival was tried.", "",
         "## Limits", "", "Twelve items, one model, one law, one run at temperature 0, read after the results were known. Residuals in the tables are recomputed with our own starting values, so a fit that failed inside an episode (the offset power law in scaffold B M-RD-S-01, M-RD-S-02 and M-RD-S-03, and the power law in plain-Python M-RD-S-04) still shows a value here. Of 38 residual sums printed in the scaffold B replies, 36 match these refits within 1%; the other two are in M-RD-S-01, whose reply quoted log-linear fits. The plain-Python and scaffold B prompts differ by the scaffold sentence only; the no-tool comparison also differs by the tool.", "",
         "## Plain Python (`python_baseline`)", ""] + head + [row(e) for e in b] + ["", "## Scaffold B (`python_scaffold_b`)", ""] + head + [row(e) for e in s] + [""]
    (ROOT / "claude_decay_audit.md").write_text("\n".join(L), encoding="utf-8")
    print(json.dumps(S, indent=0))


if __name__ == "__main__":
    main()
