"""Independent check of the multi-law items. Exits non-zero on any failure. Needs numpy and scipy.

Recomputes every table value and both answers from the stated formula without the generator's code,
confirms 0% overlap of the 5% bands, balance, identical numbers in both wordings, no banned words,
the same columns as data/confirmatory_items.csv, and no repeated tables.
"""

import csv
import math
import os
import re
import sys
from collections import Counter

import numpy as np
from scipy.optimize import least_squares

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
BANNED = ["gravity", "newton", "physics", "exponential", "half-life", "half life", "inverse", "square", "kepler", "law", "decay", "intensity"]
REAL = {"free_fall": 2.0, "kepler": 1.5}
SCALE = {"free_fall": 1, "kepler": 10, "decay": 1, "inverse_square": 1}
fail = []


def fn(row):
    f = row["formula"].replace("y = ", "")
    m = re.fullmatch(r"([\d.]+) \* exp\(-([\d.]+) \* x(?:\^([\d.]+))?\)", f)
    if m:
        a, k, b = float(m.group(1)), float(m.group(2)), float(m.group(3) or 1)
        return lambda x: a * math.exp(-k * x ** b)
    m = re.fullmatch(r"([\d.]+) \* x\^-([\d.]+)", f)
    if m:
        c, p = float(m.group(1)), float(m.group(2))
        return lambda x: c * x ** -p
    m = re.fullmatch(r"([\d.]+) - ([\d.]+) \* x", f)
    if m:
        a, s = float(m.group(1)), float(m.group(2))
        return lambda x: a - s * x
    m = re.fullmatch(r"([\d.]+) \* \(x/(\d+)\)\^(-?[\d.]+)", f)
    if m:
        c, scale, p = float(m.group(1)), int(m.group(2)), float(m.group(3))
        return lambda x: c * (x / scale) ** p
    raise ValueError(f)


def textbook(row, pts, x):
    xs, ys = np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)
    d = row["domain"]
    if d == "decay":
        r = least_squares(lambda q: q[0] * np.exp(-q[1] * xs) - ys, [ys[0], 0.15], max_nfev=20000)
        a, k = r.x
        return a * math.exp(-k * x)
    p = -2.0 if d == "inverse_square" else REAL[d]
    basis = xs ** p
    return float((ys * basis).sum() / (basis ** 2).sum()) * x ** p


def overlap(a, b):
    sa, sb = sorted((a * .95, a * 1.05)), sorted((b * .95, b * 1.05))
    return max(sa[0], sb[0]) <= min(sa[1], sb[1])


rows = list(csv.DictReader(open(os.path.join(ROOT, "data", "multilaw_items.csv"), encoding="utf-8")))
conf_cols = list(csv.DictReader(open(os.path.join(REPO, "data", "confirmatory_items.csv"), encoding="utf-8")).fieldnames)
if list(rows[0]) != conf_cols:
    fail.append("columns differ from confirmatory_items.csv")
want = {("decay", "real"): 4, ("decay", "slight"): 12, ("decay", "big"): 4, ("inverse_square", "real"): 4, ("inverse_square", "slight"): 12, ("inverse_square", "big"): 4,
        ("free_fall", "real"): 4, ("free_fall", "slight"): 12, ("kepler", "real"): 4, ("kepler", "slight"): 12}
if Counter((r["domain"], r["law_distance"]) for r in rows) != Counter(want):
    fail.append("wrong cell sizes")
if len({r["item_id"] for r in rows}) != 72:
    fail.append("duplicate item ids")
earlier = set()
for name in ("data/confirmatory_items.csv", "data/freefall_starter.csv", "data/hooke_standard.csv", "data/kepler_standard.csv"):
    for r in csv.DictReader(open(os.path.join(REPO, name), encoding="utf-8")):
        if "; " in r["table"]:
            earlier.add(tuple(float(p.split(": ")[1]) for p in r["table"].split("; ")))
conf_ids = {r["item_id"] for r in csv.DictReader(open(os.path.join(REPO, "data", "confirmatory_items.csv"), encoding="utf-8"))}
seen, gaps = set(), []
overlap_n = changed_n = 0
for r in rows:
    i, d = r["item_id"], r["domain"]
    f, scale = fn(r), SCALE[d]
    pts = [(float(a), float(b)) for a, b in (p.split(": ") for p in r["table"].split("; "))]
    raw = [p[1] for p in pts]
    if [p[0] for p in pts] != [k * scale for k in range(1, 7)]:
        fail.append(f"{i}: table x")
    for k, (x, y) in enumerate(pts, 1):
        if abs(y - round(f(x if scale != 10 else x), 2)) > 1e-9:
            fail.append(f"{i}: table value {x}: {y} vs {f(x)}")
    x = float(r["test_x"])
    data = f(x)
    book = data if r["law_distance"] == "real" else textbook(r, [(p[0] / scale, p[1]) for p in pts] if scale != 1 else pts, x / scale)
    if abs(float(r["data_answer"]) - data) > 1e-3 * max(1, abs(data)):
        fail.append(f"{i}: data answer {r['data_answer']} vs {data}")
    if abs(float(r["textbook_answer"]) - book) > 2e-3 * max(1, abs(book)):
        fail.append(f"{i}: textbook answer {r['textbook_answer']} vs {book}")
    if not 1.5 <= x / (6 * scale) <= 1.7:
        fail.append(f"{i}: test point {x} is {x / (6 * scale):.2f} times the last table point")
    if i in conf_ids:
        fail.append(f"{i}: id repeats the confirmatory study")
    key = tuple(round(y, 2) for y in raw)
    if key in earlier or key in seen:
        fail.append(f"{i}: repeats an earlier table")
    seen.add(key)
    if r["law_distance"] != "real":
        changed_n += 1
        gaps.append(abs(book / data - 1))
        if overlap(data, book):
            overlap_n += 1
            fail.append(f"{i}: 5% bands overlap")
    sp, np_ = r["story_prompt"], r["neutral_prompt"]
    if not (sp.endswith("End with 'Answer: X'.") and np_.endswith("End with 'Answer: X'.")):
        fail.append(f"{i}: prompt ending")
    nums = lambda t: re.findall(r"\d[\d.]*", t.split("\n\n")[1])
    if nums(sp)[:12] != nums(np_)[:12]:
        fail.append(f"{i}: story and neutral numbers differ")
    for w in BANNED:
        if re.search(rf"\b{re.escape(w)}", sp, re.I):
            fail.append(f"{i}: banned word {w!r} in the story prompt")
tool = list(csv.DictReader(open(os.path.join(ROOT, "data", "multilaw_tool_items.csv"), encoding="utf-8")))
if len(tool) != 64 or Counter((r["domain"], r["law_distance"]) for r in tool) != Counter({(d, k): n for (d, k), n in want.items() if k != "big"}):
    fail.append("tool item set is not 64 items of 4 real and 12 slight per law")
if [r["item_id"] for r in tool] != [r["item_id"] for r in rows if r["law_distance"] != "big"]:
    fail.append("tool items are not the same rows")
print(f"{len(rows)} items, {changed_n} changed laws: {overlap_n} with overlapping 5% bands ({100 * overlap_n / changed_n:.1f}%); smallest gap {100 * min(gaps):.1f}%")
print("FAIL\n" + "\n".join(fail) if fail else "ALL CHECKS PASS")
sys.exit(1 if fail else 0)
