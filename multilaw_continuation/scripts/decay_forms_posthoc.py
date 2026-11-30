"""Post hoc: which functional form did each of Claude's slightly changed decay answers use?

    python3 multilaw_continuation/scripts/decay_forms_posthoc.py    # writes results/claude_tools/decay_forms_read.csv

The labels were read from the 36 final replies by the AI assistant that ran the study (not an independent coder). Each
label is then checked by refitting: the answer must be reproduced by a standard fit of that form to the six points.
"""

import csv
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import curve_fit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent / "scripts"))
from score import extract_answer  # noqa: E402

READ = {
    "no_tool": "power power power power exp_sqrt exponential exp_t2 power exponential exp_quadratic power exponential".split(),
    "python_baseline": "exponential exponential hyperbolic exponential exponential exponential exponential exponential quadratic exponential exponential exponential".split(),
    "python_scaffold_b": "logarithmic exp_offset shifted_power exp_offset exp_offset exp_offset linear exponential quadratic linear exponential linear".split(),
}


def refits(form, x, y, q):
    """Predictions at q from the usual ways of fitting this form."""
    ly, lx, out = np.log(y), np.log(x), []
    add = out.append

    def lin(u, v, uq):
        b, a = np.polyfit(u, v, 1)
        return a + b * uq

    def cf(f, p0):
        try:
            p, _ = curve_fit(f, x, y, p0=p0, maxfev=200000)
            add(f(q, *p))
        except RuntimeError:
            pass

    if form == "exponential":
        add(np.exp(lin(x, ly, q)))
        cf(lambda t, a, b: a * np.exp(b * t), (y[0], -0.2))
        for i in range(6):
            for j in range(i + 1, 6):
                k = (ly[j] - ly[i]) / (x[j] - x[i])
                add(np.exp(ly[i] + k * (q - x[i])))
    elif form == "power":
        add(np.exp(lin(lx, ly, np.log(q))))
        add(y[0] * q ** (np.polyfit(lx, ly, 1)[0]))
        for i in range(6):
            for j in range(i + 1, 6):
                k = (ly[j] - ly[i]) / (lx[j] - lx[i])
                add(np.exp(ly[i] + k * (np.log(q) - lx[i])))
        cf(lambda t, a, b: a * t ** b, (y[0], -0.5))
    elif form == "exp_sqrt":
        add(np.exp(lin(np.sqrt(x), ly, np.sqrt(q))))
        for i in range(6):
            for j in range(i + 1, 6):
                k = (ly[j] - ly[i]) / (np.sqrt(x[j]) - np.sqrt(x[i]))
                add(np.exp(ly[i] + k * (np.sqrt(q) - np.sqrt(x[i]))))
    elif form == "exp_t2":
        add(np.exp(lin(x ** 2, ly, q ** 2)))
    elif form == "exp_quadratic":
        add(np.exp(np.polyval(np.polyfit(x, ly, 2), q)))
        for i in range(6):
            for j in range(i + 1, 6):
                for k in range(j + 1, 6):
                    add(np.exp(np.polyval(np.polyfit(x[[i, j, k]], ly[[i, j, k]], 2), q)))
    elif form == "logarithmic":
        add(lin(lx, y, np.log(q)))
    elif form == "linear":
        add(lin(x, y, q))
    elif form == "quadratic":
        add(np.polyval(np.polyfit(x, y, 2), q))
    elif form == "hyperbolic":
        cf(lambda t, a, b: a / (1 + b * t), (y[0], 0.3))
    elif form == "shifted_power":
        cf(lambda t, a, b, c: a * (t + c) ** b, (2800, -1.3, 5))
    elif form == "exp_offset":
        cf(lambda t, a, b, c: a * np.exp(b * t) + c, (y[0], -0.4, 30))
    return out


def main():
    items = {r["item_id"]: r for r in csv.DictReader(open(ROOT / "data" / "multilaw_tool_items.csv", encoding="utf-8"))}
    ids = sorted(i for i, r in items.items() if r["domain"] == "decay" and r["law_distance"] == "slight")
    logs = list(csv.DictReader(open(ROOT / "results" / "run_log.csv", encoding="utf-8")))
    tool = list(csv.DictReader(open(ROOT / "results" / "claude_tools" / "run_log.csv", encoding="utf-8")))
    get = {("no_tool", r["item_id"]): r for r in logs if r["setting"] == "table" and r["framing"] == "story" and r["model"].startswith("anthropic")}
    get.update({(r["setting"], r["item_id"]): r for r in tool})
    rows = []
    for cond, labels in READ.items():
        for i, form in zip(ids, labels):
            r = get[(cond, i)]
            v = extract_answer(r["response"])[0]
            pts = np.array([[float(t) for t in pair.split(":")] for pair in items[i]["table"].split(";")])
            x, y = pts[:6, 0], pts[:6, 1]
            cand = [p for p in refits(form, x, y, float(items[i]["test_x"])) if np.isfinite(p)]
            best = min(abs(v / p - 1) for p in cand)
            d, b = float(items[i]["data_answer"]), float(items[i]["textbook_answer"])
            f = abs(v - d) <= 0.05 * d
            rows.append({"condition": cond, "item_id": i, "exponent": items[i]["exponent"], "answer": v, "data_answer": d, "textbook_answer": b, "followed": f,
                         "textbook": abs(v - b) <= 0.05 * b and not f, "error_pct": round(100 * (v / d - 1), 1), "form_read_by_assistant": form, "closest_refit_gap_pct": round(100 * best, 2)})
    out = ROOT / "results" / "claude_tools" / "decay_forms_read.csv"
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for cond in READ:
        x = [r for r in rows if r["condition"] == cond]
        print(cond, "| exponential form", sum(r["form_read_by_assistant"] == "exponential" for r in x), "| textbook match", sum(r["textbook"] for r in x), "| followed", sum(r["followed"] for r in x),
              "| median abs error %.0f%%" % np.median([abs(r["error_pct"]) for r in x]), "| labels not reproduced within 2%:", [(r["item_id"], r["form_read_by_assistant"], r["closest_refit_gap_pct"]) for r in x if r["closest_refit_gap_pct"] > 2])


if __name__ == "__main__":
    main()
