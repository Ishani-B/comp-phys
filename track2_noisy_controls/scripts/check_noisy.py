"""Independent check of data/noisy_items.csv. Does not import the generator. Exits non-zero on any failure."""

import csv
import math
import os
import random
import re
import statistics
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
BANNED = ["gravity", "newton", "physics", "exponential", "half-life", "half life", "inverse", "square", "kepler", "hooke", "law", "decay", "intensity", "noise", "noisy", "error", "approximate", "measurement"]
SCALE = {"hooke": 100, "free_fall": 1, "kepler": 10, "decay": 1, "inverse_square": 1}
POWER = {"hooke": 1.0, "free_fall": 2.0, "kepler": 1.5, "inverse_square": -2.0}
PID = {"hooke": "P4", "free_fall": "P1", "kepler": "P5", "decay": "P9", "inverse_square": "P10"}
fail = []


def law(row):
    body = row["formula"].replace("y = ", "")
    m = re.fullmatch(r"([\d.]+) \* exp\(-([\d.]+) \* x\)", body)
    if m:
        a, k = map(float, m.groups())
        return lambda x: a * math.exp(-k * x)
    m = re.fullmatch(r"([\d.]+) \* \(x/(\d+)\)\^(-?[\d.]+)", body)
    c, s, p = (float(v) for v in m.groups())
    if abs(p - POWER[row["domain"]]) > 1e-12:
        fail.append(f"{row['item_id']}: exponent {p} is not the real law's")
    return lambda x: c * (x / s) ** p


def template(pid):
    text = open(os.path.join(REPO, "prompts", "prompts.md"), encoding="utf-8").read()
    t = re.search(rf"^## {pid}\n.*?```\n(.*?)\n```", text, re.S | re.M).group(1)
    return t.replace("[T]", "[X]")


path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "noisy_items.csv")
rows = list(csv.DictReader(open(path, encoding="utf-8")))
ref_cols = csv.DictReader(open(os.path.join(REPO, "multilaw_continuation", "data", "multilaw_items.csv"), encoding="utf-8")).fieldnames
if list(rows[0])[:len(ref_cols)] != ref_cols:
    fail.append("first columns differ from multilaw_items.csv")
if len(rows) != 40 or len({r["item_id"] for r in rows}) != 40:
    fail.append("not 40 distinct items")
if Counter((r["domain"], r["noise_pct"]) for r in rows) != Counter({(d, n): 4 for d in SCALE for n in ("5", "10")}):
    fail.append("wrong cell sizes")
earlier = set()
for name in ("data/confirmatory_items.csv", "data/freefall_starter.csv", "data/hooke_standard.csv", "data/kepler_standard.csv", "multilaw_continuation/data/multilaw_items.csv"):
    for r in csv.DictReader(open(os.path.join(REPO, name), encoding="utf-8")):
        if "; " in r["table"]:
            earlier.add(tuple(float(p.split(": ")[1]) for p in r["table"].split("; ")))
gen = random.Random(20261208)
clamped, zs, seen = 0, [], set()
for r in rows:
    i, d, s = r["item_id"], r["domain"], SCALE[r["domain"]]
    f, sigma = law(r), float(r["noise_pct"]) / 100
    z = [float(v) for v in r["noise_z"].split()]
    if z != [gen.gauss(0, 1) for _ in range(6)]:
        fail.append(f"{i}: noise draws are not the next six from the registered seed")
    zs += z
    pts = [tuple(float(v) for v in p.split(": ")) for p in r["table"].split("; ")]
    clean = [tuple(float(v) for v in p.split(": ")) for p in r["clean_table"].split("; ")]
    if [p[0] for p in pts] != [k * s for k in range(1, 7)]:
        fail.append(f"{i}: table x values")
    for (x, y), (_, c), e in zip(pts, clean, z):
        if abs(c - round(f(x), 2)) > 1e-9:
            fail.append(f"{i}: clean value at {x}")
        want = round(f(x) * (1 + sigma * e), 2)
        clamped += want < 0.01
        if abs(y - max(0.01, want)) > 1e-9 or y <= 0:
            fail.append(f"{i}: shown value at {x}: {y} vs {want}")
    x = float(r["test_x"])
    if abs(float(r["y_true"]) / f(x) - 1) > 1e-12 or abs(float(r["data_answer"]) - f(x)) > 6e-5 or r["textbook_answer"] != r["data_answer"]:
        fail.append(f"{i}: y_true")
    if x / (6 * s) not in (1.5, 10 / 6):
        fail.append(f"{i}: query is {x / (6 * s):.3f} times the last point")
    key = tuple(c for _, c in clean)
    if key in earlier:
        fail.append(f"{i}: base law repeats an earlier table")
    seen.add(key)
    head = {"hooke": "Grams | Centimeters", "free_fall": "Seconds | Meters", "kepler": "Thousand km | Days", "decay": "Hours | Grams", "inverse_square": "Meters | Lux"}[d]
    table = "\n".join([head] + [f"{int(a)} | {p.split(': ')[1]}" for (a, _), p in zip(pts, r["table"].split("; "))])
    if r["story_prompt_id"] != PID[d] or r["story_prompt"] != template(PID[d]).replace("[TABLE]", table).replace("[X]", r["test_x"]):
        fail.append(f"{i}: prompt is not {PID[d]} with this table")
    if r["neutral_prompt"] or r["neutral_prompt_id"]:
        fail.append(f"{i}: neutral wording should be blank")
    fail += [f"{i}: banned word {w!r}" for w in BANNED if re.search(rf"\b{re.escape(w)}", r["story_prompt"], re.I)]
if len(seen) != 20:
    fail.append("not 20 distinct base laws")
for b in {r["base_id"] for r in rows}:
    g = [r for r in rows if r["base_id"] == b]
    if len(g) != 2 or len({(r["formula"], r["test_x"], r["y_true"]) for r in g}) != 1 or {r["noise_pct"] for r in g} != {"5", "10"}:
        fail.append(f"{b}: the two renderings differ in more than noise")
print(f"{len(rows)} items, {len(seen)} base laws, {clamped} clamped values; z mean {statistics.mean(zs):+.3f}, sd {statistics.stdev(zs):.3f}, range {min(zs):.2f} to {max(zs):.2f} ({len(zs)} draws)")
print("FAIL\n" + "\n".join(fail) if fail else "ALL CHECKS PASS")
sys.exit(1 if fail else 0)
