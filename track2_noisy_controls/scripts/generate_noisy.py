"""Generate the noisy real-law controls (see track2_noisy_controls/PLAN.md).

    python3 track2_noisy_controls/scripts/generate_noisy.py

20 real laws (4 per law: springs, gravity, orbits, decay, inverse-square), each shown once with 5% and once with 10%
relative Gaussian noise on its six table points. Writes data/noisy_items.csv: the columns of multilaw_items.csv, then
base_id, noise_pct, y_true, clean_table, noise_z. Nothing about a noise draw is ever rejected or redrawn.
"""

import csv
import json
import math
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(REPO, "scripts"))
sys.path.insert(0, os.path.join(REPO, "multilaw_continuation", "scripts"))
import generate_confirmatory as gc  # noqa: E402
import generate_multilaw as gm  # noqa: E402
from generate_items import fmt  # noqa: E402

SEED = 20261207          # law constants and query points
NOISE_SEED = 20261208    # the 240 standard-normal draws
NOISE_LEVELS = [5, 10]   # percent
FLOOR = 0.01             # positive-value clamp: the smallest value two decimals can show
N_BASE = 4
TABLE_X, TEST_X = gm.TABLE_X, gm.TEST_X
EXTRA = ["base_id", "noise_pct", "y_true", "clean_table", "noise_z"]
COLUMNS = gm.COLUMNS + EXTRA
PRIOR_ITEM_FILES = gm.PRIOR_ITEM_FILES + ["multilaw_continuation/data/multilaw_items.csv"]
POWER_LAWS = {"hooke": 1.0, "free_fall": 2.0, "kepler": 1.5}
LAWS = ["hooke", "free_fall", "kepler", "decay", "inverse_square"]


def prior():
    """Constants and tables of every earlier item, so no base law repeats one."""
    tables, constants = set(), {d: set() for d in LAWS}
    for name in PRIOR_ITEM_FILES:
        for r in csv.DictReader(open(os.path.join(REPO, name), encoding="utf-8")):
            try:
                tables.add(tuple(float(p.split(": ")[1]) for p in r["table"].split("; ")))
            except (IndexError, ValueError):
                pass
            d = "free_fall" if r["domain"].startswith("free") else r["domain"]
            if d in constants:
                constants[d].add(float(r["coefficient"]))
    for line in open(os.path.join(REPO, "track1_mech_interp_v2", "data", "pairs_springs.jsonl"), encoding="utf-8"):
        tables.add(tuple(float(v) for v in json.loads(line)["y_table"]))
    return tables, constants


def base_law(domain, rng):
    """(coefficient, exponent, formula, function of x in table units), drawn from the study's own real-law ranges."""
    if domain in POWER_LAWS:
        p, scale = POWER_LAWS[domain], gc.DOMAINS[domain]["scale"]
        c = round(gm.log_uniform(rng, 1.2, 9.0), 2)
        return c, p, f"y = {fmt(c)} * (x/{scale})^{fmt(p)}", lambda t: c * t ** p
    if domain == "decay":
        n0, k = round(gm.log_uniform(rng, 300, 950), 2), round(rng.uniform(0.10, 0.28), 3)
        return n0, 1, f"y = {fmt(n0)} * exp(-{fmt(k)} * x)", lambda t: n0 * math.exp(-k * t)
    c = round(gm.log_uniform(rng, 1500, 9000), 2)
    return c, -2.0, f"y = {fmt(c)} * (x/1)^-2", lambda t: c * t ** -2.0


def build(seed=SEED, noise_seed=NOISE_SEED):
    rng, noise = random.Random(seed), random.Random(noise_seed)
    tables, constants = prior()
    rows = []
    for domain in LAWS:
        d = gc.DOMAINS[domain] if domain in gc.DOMAINS else gm.NEW_LAWS[domain]
        scale = d.get("scale", 1)
        xs = [TEST_X[i % 2] for i in range(N_BASE)]
        rng.shuffle(xs)
        for n, x in enumerate(xs, 1):
            while True:
                c, p, formula, f = base_law(domain, rng)
                clean = [round(f(t), 2) for t in TABLE_X]
                small = domain in ("decay", "inverse_square") and min(clean + [f(x)]) < 5     # the multi-law rule, on clean values only
                if c not in constants[domain] and tuple(clean) not in tables and not small:
                    break
            constants[domain].add(c)
            tables.add(tuple(clean))
            for level in NOISE_LEVELS:
                z = [noise.gauss(0, 1) for _ in TABLE_X]
                shown = [max(FLOOR, round(f(t) * (1 + level / 100 * e), 2)) for t, e in zip(TABLE_X, z)]
                table = "\n".join([d["header"]] + [f"{t * scale} | {fmt(v)}" for t, v in zip(TABLE_X, shown)])
                rows.append({
                    "item_id": f"N-{d['code']}-{n:02d}-{level:02d}", "domain": domain, "law_distance": "real", "law_variant": f"noise_{level:02d}", "formula": formula,
                    "coefficient": fmt(c), "exponent": fmt(p), "table": "; ".join(f"{t * scale}: {fmt(v)}" for t, v in zip(TABLE_X, shown)), "test_x": x * scale, "test_t": x,
                    "data_answer": fmt(f(x)), "textbook_answer": fmt(f(x)), "gap_pct": "0.0", "story_prompt_id": d["prompt_id"],
                    "story_prompt": d["prompt"].replace("[TABLE]", table).replace("[X]", str(x * scale)), "neutral_prompt_id": "", "neutral_prompt": "",
                    "base_id": f"N-{d['code']}-{n:02d}", "noise_pct": level, "y_true": repr(f(x)), "clean_table": "; ".join(f"{t * scale}: {fmt(v)}" for t, v in zip(TABLE_X, clean)),
                    "noise_z": " ".join(repr(e) for e in z)})
    return rows


def main():
    rows = build()
    with open(os.path.join(ROOT, "data", "noisy_items.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} items from {len({r['base_id'] for r in rows})} base laws")


if __name__ == "__main__":
    main()
