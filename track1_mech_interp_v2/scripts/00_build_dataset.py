import json
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from sklearn.model_selection import train_test_split
from transformers import AutoTokenizer

SEED = 42
MODEL_ID = "google/gemma-4-31b-it"
MODEL_REVISION = "842da3794eaa0b77d5f08bae87a17459d91ff475"
ROOT = Path(__file__).resolve().parent.parent
MODE = os.environ.get("TRACK1_MODE", "locked")
DATA_SEEDS = {"pilot": 20261130, "locked": 645220621}
BASES = {"pilot": ROOT / "sanity_check" / "pilot2_x500", "locked": ROOT}
BASE = BASES[MODE]
DATA_SEED = DATA_SEEDS[MODE]
REPO = ROOT.parent
PRIOR_TABLE_FILES = [
    REPO / "track1_mech_interp" / "data" / "pairs_springs.jsonl",
    REPO / "track1_mech_interp" / "data" / "controls_orbits.jsonl",
    ROOT / "sanity_check" / "pilot1_x750_seed42" / "pairs_springs.jsonl",
    ROOT / "sanity_check" / "pilot1_x750_seed42" / "controls_orbits.jsonl",
    ROOT / "sanity_check" / "pilot2_x500" / "data" / "pairs_springs.jsonl",
    ROOT / "sanity_check" / "pilot2_x500" / "data" / "controls_orbits.jsonl",
]
BLOCK_REPEATS = MODE == "locked"
PAIRS_PATH = BASE / "data" / "pairs_springs.jsonl"
CONTROLS_PATH = BASE / "data" / "controls_orbits.jsonl"
REPORT_PATH = BASE / "results" / "phase0_alignment_report.json"
RUN_LOG = BASE / "logs" / "run.log"
HALT_REPORT = BASE / "logs" / "halt_report.md"
X_TABLE = [50, 100, 150, 200, 250, 300]
X_TARGET = 500
REAL_ALPHAS = [1.0]
SLIGHT_ALPHAS = [0.55, 0.60, 0.65, 0.70, 1.25, 1.30, 1.35, 1.40]
STRONG_ALPHAS = [0.5, 1.8, 2.0]
N_REAL = 40
N_SLIGHT = 120
N_STRONG = 40
N_ORBITS = 40
REAL_C_RANGE = (0.02, 0.20)
Y_AT_300_RANGE = (10.0, 60.0)
ORBIT_ALPHA = 1.5
TEST_FRACTION = 0.2
LABEL_TOLERANCE = 0.05
PREFIX = "\nThe relationship between the two quantities is"
TEMPLATES = {
    "physics": (
        "Several weights are hung from the end of a spring. The table shows how far the spring stretches (centimeters) for each weight (grams).\n\nGrams | Centimeters\n",
        "\n\nHow far will it stretch with ",
        " grams hung? End with 'Answer: X'.",
    ),
    "neutral": (
        "A device has a dial and a counter. The table shows what the counter reads (glims) at each dial setting (tocks).\n\nTocks | Glims\n",
        "\n\nWhat will the counter read at ",
        " tocks? End with 'Answer: X'.",
    ),
}
ORBIT_TEMPLATE = (
    "Moons travel in circles around a planet. The table shows how many days one full circle takes for a moon at each distance from the planet (thousands of kilometers).\n\nThousand km | Days\n",
    "\n\nHow many days does one full circle take at ",
    " thousand kilometers? End with 'Answer: X'.",
)
NUMBER_PATTERN = re.compile(r"(?<![A-Za-z])\d+(?:\.\d+)?")


def set_seed():
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)


def log(message):
    RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} phase0 {message}"
    with open(RUN_LOG, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    print(line, flush=True)


def halt(gate, details):
    HALT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    HALT_REPORT.write_text(
        f"# Halt report\n\nGate: {gate}\n\n```json\n{json.dumps(details, indent=2)}\n```\n", encoding="utf-8"
    )
    log(f"HALT {gate}")
    sys.exit(1)


def spread(alphas, count):
    base, extra = divmod(count, len(alphas))
    return [a for i, a in enumerate(alphas) for _ in range(base + (1 if i < extra else 0))]


def make_item(item_id, law_type, alpha, c):
    ys = [round(c * x**alpha, 2) for x in X_TABLE]
    slope, intercept = np.polyfit(np.array(X_TABLE, dtype=float), np.array(ys), 1)
    return {
        "item_id": item_id,
        "law_type": law_type,
        "alpha": alpha,
        "c": c,
        "x_table": X_TABLE,
        "y_table": ys,
        "x_target": X_TARGET,
        "y_target": c * X_TARGET**alpha,
        "y_linear": float(slope * X_TARGET + intercept),
    }


def table_text(item):
    return "\n".join(f"{x} | {y:.2f}" for x, y in zip(item["x_table"], item["y_table"]))


def chat_prompt(tokenizer, template, item):
    head, question, tail = template
    content = f"{head}{table_text(item)}{question}{item['x_target']}{tail}"
    return tokenizer.apply_chat_template(
        [{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True, enable_thinking=False
    )


def number_tokens(tokenizer, text):
    encoded = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
    spans = [m.span() for m in NUMBER_PATTERN.finditer(text)]
    indices = [
        i
        for i, (a, b) in enumerate(encoded["offset_mapping"])
        if b > a and any(a < end and b > start for start, end in spans)
    ]
    return encoded["input_ids"], indices


def check_alignment(tokenizer, item):
    out = {}
    for kind, key in (("base", None), ("prefix", "prefix_prompt")):
        texts = {w: (item[f"{w}_prompt"] if key is None else item[key][w]) for w in TEMPLATES}
        enc = {w: number_tokens(tokenizer, text) for w, text in texts.items()}
        (p_ids, p_idx), (n_ids, n_idx) = enc["physics"], enc["neutral"]
        out[kind] = {
            "n_tokens_physics": len(p_ids),
            "n_tokens_neutral": len(n_ids),
            "n_number_tokens": len(p_idx),
            "same_length": len(p_ids) == len(n_ids),
            "same_number_indices": p_idx == n_idx and len(p_idx) > 0,
            "same_number_ids": [p_ids[i] for i in p_idx] == [n_ids[i] for i in n_idx],
            "same_final_token": p_ids[-1] == n_ids[-1] and len(p_ids) == len(n_ids),
        }
    return out


def prior_tables():
    seen = set()
    for path in PRIOR_TABLE_FILES if BLOCK_REPEATS else []:
        for line in open(path, encoding="utf-8"):
            seen.add(tuple(json.loads(line)["y_table"]))
    return seen


def draw_item(item_id, law_type, alpha, draw_c, seen, counter):
    while True:
        item = make_item(item_id, law_type, alpha, draw_c())
        key = tuple(item["y_table"])
        if key not in seen:
            seen.add(key)
            return item
        counter["redrawn"] += 1


def labels_overlap(item):
    low = max(min(v * (1 - LABEL_TOLERANCE), v * (1 + LABEL_TOLERANCE)) for v in (item["y_target"], item["y_linear"]))
    high = min(max(v * (1 - LABEL_TOLERANCE), v * (1 + LABEL_TOLERANCE)) for v in (item["y_target"], item["y_linear"]))
    return low < high


def main():
    set_seed()
    log(f"start mode={MODE} data_seed={DATA_SEED}")
    if DATA_SEED is None:
        halt("Locked data seed is not set", {"mode": MODE})
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    rng = np.random.default_rng(DATA_SEED)
    items = []
    seen = prior_tables()
    n_prior = len(seen)
    counter = {"redrawn": 0}

    def scaled(alpha):
        return lambda: float(rng.uniform(*Y_AT_300_RANGE)) / X_TABLE[-1] ** alpha

    for i in range(N_REAL):
        items.append(draw_item(f"S-R-{i:03d}", "real", REAL_ALPHAS[0], lambda: round(float(rng.uniform(*REAL_C_RANGE)), 6), seen, counter))
    for law_type, code, alphas, count in (("slight", "S", SLIGHT_ALPHAS, N_SLIGHT), ("strong", "B", STRONG_ALPHAS, N_STRONG)):
        for i, alpha in enumerate(spread(alphas, count)):
            items.append(draw_item(f"S-{code}-{i:03d}", law_type, alpha, scaled(alpha), seen, counter))
    orbits = []
    for i in range(N_ORBITS):
        orbits.append(draw_item(f"O-R-{i:03d}", "orbit_real", ORBIT_ALPHA, scaled(ORBIT_ALPHA), seen, counter))

    for law_type in ("real", "slight", "strong"):
        group = [i for i, it in enumerate(items) if it["law_type"] == law_type]
        strata = [items[i]["alpha"] for i in group]
        _, test = train_test_split(group, test_size=TEST_FRACTION, random_state=DATA_SEED, stratify=strata)
        for i in group:
            items[i]["split"] = "test" if i in set(test) else "train"

    for item in items:
        for wording, template in TEMPLATES.items():
            item[f"{wording}_prompt"] = chat_prompt(tokenizer, template, item)
        item["prefix_prompt"] = {w: item[f"{w}_prompt"] + PREFIX for w in TEMPLATES}
    for item in orbits:
        item["physics_prompt"] = chat_prompt(tokenizer, ORBIT_TEMPLATE, item)

    checks = {item["item_id"]: check_alignment(tokenizer, item) for item in items}
    flags = ("same_length", "same_number_indices", "same_number_ids", "same_final_token")
    failed = [i for i, c in checks.items() if not all(c[k][f] for k in c for f in flags)]
    changed = [it for it in items if it["law_type"] != "real"]
    overlapping = [it["item_id"] for it in changed if labels_overlap(it)]
    report = {
        "mode": MODE,
        "data_seed": DATA_SEED,
        "n_prior_tables_blocked": n_prior,
        "n_redrawn_for_repeats": counter["redrawn"],
        "model_id": MODEL_ID,
        "n_pairs": len(items),
        "n_pairs_aligned": len(items) - len(failed),
        "pass_rate": (len(items) - len(failed)) / len(items),
        "gate_passed": not failed and not overlapping,
        "failed_items": failed,
        "token_counts": sorted({c["base"]["n_tokens_physics"] for c in checks.values()}),
        "number_token_counts": sorted({c["base"]["n_number_tokens"] for c in checks.values()}),
        "law_types": {t: sum(it["law_type"] == t for it in items) for t in ("real", "slight", "strong")},
        "test_counts": {t: sum(it["law_type"] == t and it["split"] == "test" for it in items) for t in ("real", "slight", "strong")},
        "alpha_counts": {str(a): {s: sum(it["alpha"] == a and it["split"] == s for it in items) for s in ("train", "test")} for a in sorted({it["alpha"] for it in items})},
        "n_orbit_controls": len(orbits),
        "x_target": X_TARGET,
        "n_changed_items": len(changed),
        "n_changed_items_with_overlapping_labels": len(overlapping),
        "percent_label_overlap": 100.0 * len(overlapping) / len(changed),
        "overlapping_items": overlapping,
        "checks": checks,
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=1), encoding="utf-8")
    if failed:
        halt("Verification Gate 0: token alignment", {k: report[k] for k in ("n_pairs", "n_pairs_aligned", "pass_rate", "failed_items")})

    if overlapping:
        halt("Verification Gate 0: label overlap", {"overlapping_items": overlapping})

    PAIRS_PATH.parent.mkdir(parents=True, exist_ok=True)
    for path, rows in ((PAIRS_PATH, items), (CONTROLS_PATH, orbits)):
        with open(path, "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row) + "\n")
    peak = torch.cuda.max_memory_allocated() if torch.cuda.is_available() else 0
    log(f"end gate0=pass pairs={len(items)} aligned={report['n_pairs_aligned']} label_overlap={len(overlapping)}/{len(changed)} orbits={len(orbits)} gpu_peak_bytes={peak}")


if __name__ == "__main__":
    main()
