"""What fixed fitting rules score on the 40 noisy items, computed from the items alone (no model). Writes data/reference_fits.csv and .json."""

import csv
import json
import math
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import forms as F  # noqa: E402

EXACT = {"hooke": F.pf(1), "free_fall": F.pf(2), "kepler": F.pf(1.5), "decay": "exp", "inverse_square": F.pf(-2)}
EXTENDED = {"hooke": "power", "free_fall": "power", "kepler": "power", "decay": "exp_offset", "inverse_square": "power"}


def table(it):
    x, y = zip(*[(float(a), float(b)) for a, b in (p.split(": ") for p in it["table"].split("; "))])
    return list(x), list(y)


def rules(it):
    d, (x, y), q = it["domain"], table(it), float(it["test_x"])
    pred, sse = F.refits(d, x, y, q)
    menu = {f: sse[f] for f in {EXACT[d], EXTENDED[d], "linear", "poly2", "poly3"} if f in sse}
    low = min(menu, key=lambda f: menu[f][0])
    aic = min(menu, key=lambda f: F.aicc(*menu[f]))
    get = lambda f: pred.get((f, "ls"), pred.get((f, "log ls")))
    nested = menu[EXTENDED[d]][0] <= menu[EXACT[d]][0] if EXTENDED[d] in menu else ""
    return {"exact_ls": get(EXACT[d]), "exact_relative_ls": pred.get((EXACT[d], "relative ls")), "extended_ls": get(EXTENDED[d]), "poly2": get("poly2"), "poly3": get("poly3"),
            "lowest_residual_of_menu": get(low), "aicc_of_menu": get(aic), "lowest_form": low, "aicc_form": aic, "extended_has_lower_residual": nested, "poly2_has_lower_residual": menu["poly2"][0] < menu[EXACT[d]][0]}


RULES = ["exact_ls", "exact_relative_ls", "extended_ls", "poly2", "poly3", "lowest_residual_of_menu", "aicc_of_menu"]


def main():
    items = list(csv.DictReader(open(ROOT / "data" / "noisy_items.csv", encoding="utf-8")))
    rows = [{"item_id": it["item_id"], "domain": it["domain"], "noise_pct": it["noise_pct"], "y_true": it["y_true"], **rules(it)} for it in items]
    with open(ROOT / "data" / "reference_fits.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    out = {}
    for lv in ("all", "5", "10"):
        rs = [r for r in rows if lv in ("all", r["noise_pct"])]
        for k in RULES:
            e = [abs(r[k] / float(r["y_true"]) - 1) if r[k] is not None else math.inf for r in rs]
            out[f"{k}|{lv}"] = {"n": len(rs), "within5": sum(v <= .05 for v in e), "within10": sum(v <= .10 for v in e), "median_err_pct": round(100 * statistics.median(e), 1)}
        out[f"counts|{lv}"] = {"extended_lower": sum(bool(r["extended_has_lower_residual"]) for r in rs), "poly2_lower": sum(bool(r["poly2_has_lower_residual"]) for r in rs),
                               "aicc_exact": sum(r["aicc_form"] == EXACT[r["domain"]] for r in rs), "lowest_is_poly3": sum(r["lowest_form"] == "poly3" for r in rs)}
    for d in EXACT:
        for lv in ("5", "10"):
            rs = [r for r in rows if r["domain"] == d and r["noise_pct"] == lv]
            e = [abs(r["exact_ls"] / float(r["y_true"]) - 1) for r in rs]
            out[f"exact_ls|{d}|{lv}"] = {"n": len(rs), "within5": sum(v <= .05 for v in e), "within10": sum(v <= .10 for v in e), "median_err_pct": round(100 * statistics.median(e), 1)}
    json.dump(out, open(ROOT / "data" / "reference_fits.json", "w"), indent=1)
    for k, v in out.items():
        print(k, v)


if __name__ == "__main__":
    main()
