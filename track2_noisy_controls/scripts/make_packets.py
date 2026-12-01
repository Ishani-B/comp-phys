"""Condition-blind reading packets: every episode's final reply, shuffled, without its model, condition or noise level.

    python3 track2_noisy_controls/scripts/make_packets.py      # writes results/reading/packets.jsonl and packet_key.json
"""

import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT.parent / "scripts"))
from score import extract_answer  # noqa: E402

PACKET_SEED = 20261210


def main():
    items = {r["item_id"]: r for r in csv.DictReader(open(ROOT / "data" / "noisy_items.csv", encoding="utf-8"))}
    eps = []
    for model in ("gemma", "claude"):
        log = ROOT / "results" / model / "run_log.csv"
        if not log.exists():
            continue
        snips = {}
        for s in map(json.loads, open(ROOT / "results" / model / "python_snippets.jsonl", encoding="utf-8")):
            snips.setdefault(s["call_id"], []).append(s)
        for r in csv.DictReader(open(log, encoding="utf-8")):
            v = extract_answer(r["response"])[0]
            lines = []
            for s in snips.get(r["call_id"], []):
                lines += [l.strip()[:200] for l in (s["result"].get("stdout") or "").splitlines() if v is not None and any(abs(float(t) - v) <= .006 * abs(v) for t in __import__("re").findall(r"-?\d+\.?\d*(?:e[+-]?\d+)?", l) if v)]
            eps.append({"call_id": r["call_id"], "law": items[r["item_id"]]["domain"], "answer": v, "matching_output_lines": lines[:12], "reply": r["response"]})
    random.Random(PACKET_SEED).shuffle(eps)
    out = ROOT / "results" / "reading"
    out.mkdir(parents=True, exist_ok=True)
    key = {}
    with open(out / "packets.jsonl", "w", encoding="utf-8") as f:
        for n, e in enumerate(eps, 1):
            b = f"B{n:03d}"
            key[b] = e.pop("call_id")
            f.write(json.dumps({"blind_id": b, **e}) + "\n")
    json.dump(key, open(out / "packet_key.json", "w"), indent=0)
    print(len(eps), "packets")


if __name__ == "__main__":
    main()
