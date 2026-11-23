"""Independent check of data/confirmatory_items.csv. Exits non-zero on any failure.

Recomputes each table and both reference answers from the stated formula, confirms the
design is balanced, confirms the two wordings carry identical numbers, and confirms no
law repeats one used in an earlier run.
"""

import csv
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REAL_P = {"free_fall": 2.0, "hooke": 1.0, "kepler": 1.5}
SCALE = {"free_fall": 1, "hooke": 100, "kepler": 10}
EXPONENTS = {"free_fall": {"slight": {1.6, 2.4}, "big": {1.0, 3.0}},
             "hooke": {"slight": {0.7, 1.4}, "big": {0.5, 2.0}},
             "kepler": {"slight": {1.2, 1.8}, "big": {1.0, 3.0}}}
BANNED = ["gravity", "hooke", "kepler", "orbit", "physics", "newton", "elastic", "force", "law", "acceleration"]
fail = []
rows = list(csv.DictReader(open(os.path.join(ROOT, "data", "confirmatory_items.csv"), encoding="utf-8")))
if len(rows) != 240 or len({r["item_id"] for r in rows}) != 240:
    fail.append("expected 240 unique items")
cells = Counter((r["domain"], r["law_distance"]) for r in rows)
for d in REAL_P:
    if (cells[(d, "real")], cells[(d, "slight")], cells[(d, "big")]) != (20, 40, 20):
        fail.append(f"{d}: wrong cell sizes")
variants = Counter((r["domain"], r["law_variant"]) for r in rows)
for d in REAL_P:
    if (variants[(d, "slight_lower")], variants[(d, "slight_higher")], variants[(d, "big_lower")], variants[(d, "big_higher")]) != (20, 20, 10, 10):
        fail.append(f"{d}: variants not balanced")

old = set()
for name in ["freefall_starter", "hooke_standard", "kepler_standard"]:
    for r in csv.DictReader(open(os.path.join(ROOT, "data", f"{name}.csv"), encoding="utf-8")):
        old.add((name.split("_")[0], float(r["coefficient"]), float(r["exponent"]), r["test_t"]))
key = {"free_fall": "freefall", "hooke": "hooke", "kepler": "kepler"}

for r in rows:
    i, d = r["item_id"], r["domain"]
    c, p, x = float(r["coefficient"]), float(r["exponent"]), int(r["test_t"])
    if (key[d], c, p, r["test_t"]) in old:
        fail.append(f"{i}: repeats an earlier item")
    if int(r["test_x"]) != x * SCALE[d] or not 9 <= x <= 16:
        fail.append(f"{i}: test point")
    pts = [(int(a.split(": ")[0]), float(a.split(": ")[1])) for a in r["table"].split("; ")]
    if [t for t, _ in pts] != [k * SCALE[d] for k in range(1, 7)]:
        fail.append(f"{i}: table x")
    for t, y in pts:
        if abs(y - round(c * (t / SCALE[d]) ** p, 2)) > 1e-9:
            fail.append(f"{i}: table value at {t}")
    rp = REAL_P[d]
    k = sum(y * (t / SCALE[d]) ** rp for t, y in pts) / sum((t / SCALE[d]) ** (2 * rp) for t, _ in pts)
    if abs(float(r["data_answer"]) - c * x ** p) > 1e-3 or abs(float(r["textbook_answer"]) - k * x ** rp) > 1e-3:
        fail.append(f"{i}: answer key")
    if r["law_distance"] == "real":
        if p != rp:
            fail.append(f"{i}: real item has exponent {p}")
    else:
        if p not in EXPONENTS[d][r["law_distance"]]:
            fail.append(f"{i}: exponent {p}")
        if abs(float(r["textbook_answer"]) - float(r["data_answer"])) / float(r["data_answer"]) < 0.15:
            fail.append(f"{i}: answers less than 15% apart")
    st = [l for l in r["story_prompt"].split("\n\n")[1].split("\n")[1:]]
    ne = [l for l in r["neutral_prompt"].split("\n\n")[1].split("\n")[1:]]
    if st != ne or len(st) != 6:
        fail.append(f"{i}: story and neutral tables differ")
    if f"{r['test_x']} " not in r["story_prompt"] or f"{r['test_x']} tocks" not in r["neutral_prompt"]:
        fail.append(f"{i}: question value")
    for word in BANNED:
        for prompt in (r["story_prompt"], r["neutral_prompt"]):
            if re.search(rf"\b{word}\b", prompt, re.I):
                fail.append(f"{i}: prompt contains {word}")
    for word in ["ball", "spring", "planet", "moon", "meters", "grams", "days", "fallen", "stretch"]:
        if re.search(rf"\b{word}\b", r["neutral_prompt"], re.I):
            fail.append(f"{i}: neutral prompt contains {word}")

if fail:
    print(f"FAILED: {len(fail)} problem(s)")
    for f in fail[:30]:
        print(" -", f)
    sys.exit(1)
print("OK: 240 new items, balanced design, answer key recomputed, story and neutral tables identical, no physics terms.")
