"""Generate the multi-law continuation items (see multilaw_continuation/PLAN.md).

    python3 multilaw_continuation/scripts/generate_multilaw.py     # needs numpy and scipy

Writes data/multilaw_items.csv with exactly the columns of data/confirmatory_items.csv, and
data/multilaw_tool_items.csv with the items used in the Python conditions. Same prompt style,
neutral wording (P8) and answer-key rule as the confirmatory study. Fixed seed.
"""

import csv
import math
import os
import random
import sys

import numpy as np
from scipy.optimize import curve_fit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "scripts"))
import generate_confirmatory as gc  # noqa: E402
from generate_items import fmt  # noqa: E402

SEED = 20261205
TABLE_X = gc.TABLE_X
TEST_X = [9, 10]                # 1.5 and 1.67 times the last table point
MIN_GAP = gc.MIN_GAP            # 15%, as in the confirmatory study; wider than the 5% bands need
TOLERANCE = 0.05
COLUMNS = gc.COLUMNS
PRIOR_ITEM_FILES = ["data/confirmatory_items.csv", "data/freefall_starter.csv", "data/hooke_standard.csv", "data/kepler_standard.csv",
                    "data/freefall_pilot_noisy.csv", "data/freefall_pilot_sparse.csv"]

NEW_LAWS = {
    "decay": {"code": "RD", "prompt_id": "P9", "header": "Hours | Grams", "prompt": (
        "A radioactive sample is measured over time. The table shows how much is left (grams) after each number of hours.\n\n[TABLE]\n\n"
        "How much is left after [X] hours? End with 'Answer: X'.")},
    "inverse_square": {"code": "IS", "prompt_id": "P10", "header": "Meters | Lux", "prompt": (
        "A small lamp shines in a dark room. The table shows how bright the light is (lux) at each distance from the lamp (meters).\n\n[TABLE]\n\n"
        "How bright is the light at [X] meters? End with 'Answer: X'.")},
}
LOW_BETA = [0.60, 0.63, 0.66, 0.69, 0.72, 0.75]
HIGH_BETA = [1.30, 1.33, 1.36, 1.39, 1.42, 1.45]
LOW_ALPHA = [1.45, 1.48, 1.51, 1.54, 1.57, 1.60]
HIGH_ALPHA = [2.40, 2.43, 2.46, 2.49, 2.52, 2.55]


def log_uniform(rng, lo, hi):
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def expo(x, a, k):
    return a * np.exp(-k * x)


def prior_decay(shown, x):
    xs, ys = np.array(TABLE_X, float), np.array(shown, float)
    k0 = max(0.02, (math.log(max(ys[0], 1e-9)) - math.log(max(ys[-1], 1e-9))) / (xs[-1] - xs[0]))
    p, _ = curve_fit(expo, xs, ys, p0=[ys[0] * math.exp(k0), k0], maxfev=20000)
    return float(expo(x, *p))


def prior_inverse_square(shown, x):
    xs, ys = np.array(TABLE_X, float), np.array(shown, float)
    k = float((ys * xs ** -2).sum() / (xs ** -4).sum())
    return k * x ** -2


def bands_overlap(target, prior):
    lo = max(min(target * (1 - TOLERANCE), target * (1 + TOLERANCE)), min(prior * (1 - TOLERANCE), prior * (1 + TOLERANCE)))
    hi = min(max(target * (1 - TOLERANCE), target * (1 + TOLERANCE)), max(prior * (1 - TOLERANCE), prior * (1 + TOLERANCE)))
    return lo <= hi


def make(domain, distance, variant, n, law, f, prior_fn, coeff, exponent, formula, test_x, scale=1):
    shown = [round(f(t), 2) for t in TABLE_X]
    data = f(test_x)
    book = data if distance == "real" else prior_fn(shown, test_x)
    d = NEW_LAWS[domain] if domain in NEW_LAWS else None
    return {"shown": shown, "data": data, "book": book, "gap": abs(book - data) / data, "domain": domain, "distance": distance, "variant": variant,
            "coeff": coeff, "exponent": exponent, "formula": formula, "test_x": test_x, "scale": scale, "header": d["header"], "prompt": d["prompt"],
            "prompt_id": d["prompt_id"], "code": d["code"]}


def ok(it):
    """Keep only items whose two 5% bands are well separated and whose numbers are safely above rounding."""
    if min(abs(v) for v in it["shown"] + [it["data"]]) < 5:
        return False
    if it["distance"] == "real":
        return True
    return it["gap"] >= MIN_GAP and not bands_overlap(it["data"], it["book"])


def draw(maker, used, tries=2000):
    for _ in range(tries):
        it = maker()
        if tuple(it["shown"]) not in used and ok(it):
            used.add(tuple(it["shown"]))
            return it
    raise RuntimeError("no valid item found")


def decay_items(rng, used):
    items = []

    def base(distance, variant, test_x, law):
        if law == "real":
            n0, k = round(log_uniform(rng, 300, 950), 2), round(rng.uniform(0.10, 0.28), 3)
            return make("decay", distance, variant, 0, law, lambda t: n0 * math.exp(-k * t), prior_decay, n0, 1, f"y = {fmt(n0)} * exp(-{fmt(k)} * x)", test_x)
        if law[0] == "stretched":
            beta = law[1]
            n0 = round(log_uniform(rng, 300, 950), 2)
            k = round(rng.uniform(0.25, 0.60) if beta < 1 else rng.uniform(0.04, 0.11), 3)
            return make("decay", distance, variant, 0, law, lambda t: n0 * math.exp(-k * t ** beta), prior_decay, n0, beta, f"y = {fmt(n0)} * exp(-{fmt(k)} * x^{fmt(beta)})", test_x)
        if law[0] == "power":
            p = law[1]
            c = round(log_uniform(rng, 300, 950), 2)
            return make("decay", distance, variant, 0, law, lambda t: c * t ** -p, prior_decay, c, -p, f"y = {fmt(c)} * x^-{fmt(p)}", test_x)
        a = round(log_uniform(rng, 300, 950), 2)
        m = round(a * rng.uniform(0.065, 0.085), 2)
        return make("decay", distance, variant, 0, law, lambda t: a - m * t, prior_decay, a, 1, f"y = {fmt(a)} - {fmt(m)} * x", test_x)

    xs = [TEST_X[i % 2] for i in range(4)]
    rng.shuffle(xs)
    items += [draw(lambda x=x: base("real", "real", x, "real"), used) for x in xs]
    for variant, betas in (("slight_lower", LOW_BETA), ("slight_higher", HIGH_BETA)):
        xs = [TEST_X[i % 2] for i in range(6)]
        rng.shuffle(xs)
        items += [draw(lambda b=b, x=x, v=variant: base("slight", v, x, ("stretched", b)), used) for b, x in zip(betas, xs)]
    for variant, p, x in (("big_power", 0.8, 9), ("big_power", 1.2, 10)):
        items.append(draw(lambda p=p, x=x: base("big", "big_power", x, ("power", p)), used))
    for x in (9, 10):
        items.append(draw(lambda x=x: base("big", "big_linear", x, ("linear",)), used))
    return items


def inverse_items(rng, used):
    items = []

    def base(distance, variant, test_x, alpha, lo, hi):
        c = round(log_uniform(rng, lo, hi), 2)
        return make("inverse_square", distance, variant, 0, alpha, lambda r: c * r ** -alpha, prior_inverse_square, c, -alpha, f"y = {fmt(c)} * (x/1)^-{fmt(alpha)}", test_x)

    xs = [TEST_X[i % 2] for i in range(4)]
    rng.shuffle(xs)
    items += [draw(lambda x=x: base("real", "real", x, 2.0, 1500, 9000), used) for x in xs]
    for variant, alphas, lo, hi in (("slight_lower", LOW_ALPHA, 600, 4000), ("slight_higher", HIGH_ALPHA, 4000, 12000)):
        xs = [TEST_X[i % 2] for i in range(6)]
        rng.shuffle(xs)
        items += [draw(lambda a=a, x=x, v=variant, lo=lo, hi=hi: base("slight", v, x, a, lo, hi), used) for a, x in zip(alphas, xs)]
    for x in (9, 10):
        items.append(draw(lambda x=x: base("big", "big_lower", x, 0.5, 300, 900), used))
    for x in (9, 10):
        items.append(draw(lambda x=x: base("big", "big_higher", x, 3.5, 20000, 60000), used))
    return items


def existing_items(name, rng, used_tables, used_constants):
    """Gravity and orbits: the confirmatory generator's laws, fresh constants, test points 9 and 10."""
    d = gc.DOMAINS[name]
    plan = [("real", "real", d["real_p"], 4), ("slight", "slight_lower", d["slight"][0], 6), ("slight", "slight_higher", d["slight"][1], 6)]
    out = []
    for distance, variant, p, n in plan:
        xs = [TEST_X[i % 2] for i in range(n)]
        rng.shuffle(xs)
        for x in xs:
            for _ in range(2000):
                c = round(log_uniform(rng, 1.2, 9.0), 2)
                shown = [round(c * t ** p, 2) for t in TABLE_X]
                if c in used_constants or tuple(shown) in used_tables:
                    continue
                data, book = c * x ** p, gc.textbook_answer(shown, d["real_p"], x)
                if distance == "real" or (abs(book - data) / data >= MIN_GAP and not bands_overlap(data, book)):
                    break
            else:
                raise RuntimeError("no valid item found")
            used_constants.add(c)
            used_tables.add(tuple(shown))
            scale = d["scale"]
            out.append({"shown": shown, "data": data, "book": data if distance == "real" else book, "gap": abs(book - data) / data, "domain": name, "distance": distance,
                        "variant": variant, "coeff": c, "exponent": p, "formula": f"y = {fmt(c)} * (x/{scale})^{fmt(p)}", "test_x": x, "scale": scale,
                        "header": d["header"], "prompt": d["prompt"], "prompt_id": d["prompt_id"], "code": d["code"]})
    return out


def to_row(it, n):
    s = it["scale"]
    table = "\n".join([it["header"]] + [f"{t * s} | {fmt(v)}" for t, v in zip(TABLE_X, it["shown"])])
    neutral = "\n".join(["Tocks | Glims"] + [f"{t * s} | {fmt(v)}" for t, v in zip(TABLE_X, it["shown"])])
    order = {"real": "R", "slight": "S", "big": "B"}[it["distance"]]
    real_gap = 0.0 if it["distance"] == "real" else it["gap"]
    return {"item_id": f"M-{it['code']}-{order}-{n:02d}", "domain": it["domain"], "law_distance": it["distance"], "law_variant": it["variant"], "formula": it["formula"],
            "coefficient": fmt(it["coeff"]), "exponent": fmt(it["exponent"]), "table": "; ".join(f"{t * s}: {fmt(v)}" for t, v in zip(TABLE_X, it["shown"])),
            "test_x": it["test_x"] * s, "test_t": it["test_x"], "data_answer": fmt(it["data"]), "textbook_answer": fmt(it["book"]), "gap_pct": f"{100 * real_gap:.1f}",
            "story_prompt_id": it["prompt_id"], "story_prompt": it["prompt"].replace("[TABLE]", table).replace("[X]", str(it["test_x"] * s)),
            "neutral_prompt_id": "P8", "neutral_prompt": gc.NEUTRAL_PROMPT.replace("[TABLE]", neutral).replace("[X]", str(it["test_x"] * s))}


def prior_items():
    """Earlier tables and constants, so nothing in the fresh gravity/orbit set repeats them."""
    tables, constants = set(), {"free_fall": set(), "kepler": set()}
    for name in PRIOR_ITEM_FILES:
        for r in csv.DictReader(open(os.path.join(REPO, name), encoding="utf-8")):
            try:
                tables.add(tuple(float(p.split(": ")[1]) for p in r["table"].split("; ")))
            except (IndexError, ValueError, KeyError):
                pass
            key = r["domain"] if r.get("domain") in constants else ("free_fall" if r["domain"].startswith("free") else None)
            if key:
                constants[key].add(float(r["coefficient"]))
    return tables, constants


def build(seed=SEED):
    rng = random.Random(seed)
    tables, constants = prior_items()
    used = set(tables)
    out = []
    for dom, maker in (("decay", decay_items), ("inverse_square", inverse_items)):
        out += maker(rng, used)
    for dom in ("free_fall", "kepler"):
        out += existing_items(dom, rng, used, constants[dom])
    counters, rows = {}, []
    for it in out:
        k = (it["code"], it["distance"])
        counters[k] = counters.get(k, 0) + 1
        rows.append(to_row(it, counters[k]))
    return rows


def main():
    rows = build()
    with open(os.path.join(ROOT, "data", "multilaw_items.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    tool = [r for r in rows if r["law_distance"] in ("real", "slight")]
    with open(os.path.join(ROOT, "data", "multilaw_tool_items.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(tool)
    changed = [float(r["gap_pct"]) for r in rows if r["law_distance"] != "real"]
    print(f"{len(rows)} items, {len(tool)} for the Python conditions; smallest gap on changed laws {min(changed):.1f}%")


if __name__ == "__main__":
    main()
