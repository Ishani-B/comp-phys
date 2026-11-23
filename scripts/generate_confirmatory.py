"""Generate the confirmatory run's items (see "Confirmatory run" in PLAN.md).

Run from the repo root:
    python3 scripts/generate_confirmatory.py

Writes data/confirmatory_items.csv: 240 new items that were not used in any
earlier run. Each domain has 20 real-law, 40 slightly changed and 20 very
different items. Every item carries two prompts with identical numbers: a
physics story (the existing P1, P4 or P5) and a neutral dial (P8).

Fixed seed, so rerunning gives the identical file.
"""

import csv
import math
import os
import random

from generate_items import PROMPT_TEMPLATE as FREE_FALL_PROMPT, fmt
from generate_standard import DOMAINS as STANDARD

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEED = 20261122
TABLE_X = [1, 2, 3, 4, 5, 6]
TEST_X = list(range(9, 17))     # asked about, in table units
MIN_GAP = 0.15                  # data's answer and textbook answer must differ by at least this
N = {"real": 20, "slight": 20, "big": 10}  # per variant; slight and big each have two variants

NEUTRAL_PROMPT = ("A device has a dial and a counter. The table shows what the counter reads (glims) "
                  "at each dial setting (tocks).\n\n[TABLE]\n\n"
                  "What will the counter read at [X] tocks? End with 'Answer: X'.")

DOMAINS = {
    "free_fall": {"code": "FF", "scale": 1, "real_p": 2.0, "slight": (1.6, 2.4), "big": (1.0, 3.0),
                  "prompt": FREE_FALL_PROMPT.replace("[T]", "[X]"), "prompt_id": "P1",
                  "header": "Seconds | Meters"},
    "hooke": {"code": "HK", "scale": 100, "real_p": 1.0, "slight": (0.7, 1.4), "big": (0.5, 2.0),
              "prompt": STANDARD["hooke"]["prompt"], "prompt_id": "P4", "header": STANDARD["hooke"]["header"]},
    "kepler": {"code": "KP", "scale": 10, "real_p": 1.5, "slight": (1.2, 1.8), "big": (1.0, 3.0),
               "prompt": STANDARD["kepler"]["prompt"], "prompt_id": "P5", "header": STANDARD["kepler"]["header"]},
}

COLUMNS = ["item_id", "domain", "law_distance", "law_variant", "formula", "coefficient", "exponent",
           "table", "test_x", "test_t", "data_answer", "textbook_answer", "gap_pct",
           "story_prompt_id", "story_prompt", "neutral_prompt_id", "neutral_prompt"]


def textbook_answer(shown, real_p, x):
    """The real law's shape with its constant fitted (least squares) to the points shown."""
    k = sum(y * t ** real_p for t, y in zip(TABLE_X, shown)) / sum(t ** (2 * real_p) for t in TABLE_X)
    return k * x ** real_p


def gap(c, p, real_p, x):
    shown = [round(c * t ** p, 2) for t in TABLE_X]
    data = c * x ** p
    return abs(textbook_answer(shown, real_p, x) - data) / data


def constants(rng, n, used):
    out = []
    while len(out) < n:
        c = round(math.exp(rng.uniform(math.log(1.2), math.log(9.0))), 2)
        if c not in used:
            used.add(c)
            out.append(c)
    return out


def build_domain(name, rng):
    d = DOMAINS[name]
    used = set()
    plan = [("real", "real", d["real_p"], N["real"]),
            ("slight", "slight_lower", d["slight"][0], N["slight"]),
            ("slight", "slight_higher", d["slight"][1], N["slight"]),
            ("big", "big_lower", d["big"][0], N["big"]),
            ("big", "big_higher", d["big"][1], N["big"])]
    rows = []
    for distance, variant, p, n in plan:
        cs = constants(rng, n, used)
        allowed = [x for x in TEST_X if distance == "real" or gap(3.0, p, d["real_p"], x) >= MIN_GAP + 0.005]
        xs = [allowed[i % len(allowed)] for i in range(n)]   # balanced across allowed test points
        rng.shuffle(xs)
        rows += [(distance, variant, p, c, x) for c, x in zip(cs, xs)]
    order = {"real": "R", "slight": "S", "big": "B"}
    counters = {}
    items = []
    for distance, variant, p, c, x in rows:
        counters[distance] = counters.get(distance, 0) + 1
        scale = d["scale"]
        shown = [round(c * t ** p, 2) for t in TABLE_X]
        data = c * x ** p
        book = textbook_answer(shown, d["real_p"], x)
        story_table = "\n".join([d["header"]] + [f"{t * scale} | {fmt(v)}" for t, v in zip(TABLE_X, shown)])
        neutral_table = "\n".join(["Tocks | Glims"] + [f"{t * scale} | {fmt(v)}" for t, v in zip(TABLE_X, shown)])
        items.append({
            "item_id": f"C-{d['code']}-{order[distance]}-{counters[distance]:02d}",
            "domain": name, "law_distance": distance, "law_variant": variant,
            "formula": f"y = {fmt(c)} * (x/{scale})^{fmt(p)}",
            "coefficient": fmt(c), "exponent": fmt(p),
            "table": "; ".join(f"{t * scale}: {fmt(v)}" for t, v in zip(TABLE_X, shown)),
            "test_x": x * scale, "test_t": x,
            "data_answer": fmt(data), "textbook_answer": fmt(book),
            "gap_pct": f"{100 * abs(book - data) / data:.1f}",
            "story_prompt_id": d["prompt_id"],
            "story_prompt": d["prompt"].replace("[TABLE]", story_table).replace("[X]", str(x * scale)),
            "neutral_prompt_id": "P8",
            "neutral_prompt": NEUTRAL_PROMPT.replace("[TABLE]", neutral_table).replace("[X]", str(x * scale)),
        })
    return items


def build(seed=SEED):
    rng = random.Random(seed)
    return [it for name in DOMAINS for it in build_domain(name, rng)]


def main():
    items = build()
    path = os.path.join(ROOT, "data", "confirmatory_items.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(items)
    changed = [float(i["gap_pct"]) for i in items if i["law_distance"] != "real"]
    print(f"Wrote {len(items)} items to {os.path.relpath(path, ROOT)}; smallest gap on changed laws {min(changed):.1f}%")


if __name__ == "__main__":
    main()
