"""Claude Sonnet 4.6 on the Python conditions (PLAN.md, Claude addendum).

    python3 multilaw_continuation/scripts/run_claude_tools.py --check   # 2 unscored episodes on confirmatory items
    python3 multilaw_continuation/scripts/run_claude_tools.py           # 128 episodes, stops at the spending cap

Reuses the registered Gemma harness unchanged. The only differences are the model, the provider (Anthropic) and no
seed, because that provider does not accept one. Writes to results/claude_tools/ so the Gemma log is never mixed.
"""

import argparse
import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_multilaw as rm  # noqa: E402

OUT = rm.RESULTS / "claude_tools"
CAP_USD = 8.0
WORKERS = 3
STATE = {"spent": 0.0}


def claude_caller(payload, key):
    """The registered harness builds a Gemma request; send the same request to Claude."""
    if STATE["spent"] > CAP_USD:
        raise RuntimeError("HTTP 402: local spending cap reached")
    p = {k: v for k, v in payload.items() if k != "seed"}
    p["model"] = rm.MODELS["claude"]["model"]
    p["provider"] = {"order": [rm.MODELS["claude"]["provider"]], "allow_fallbacks": False, "require_parameters": True}
    data = rm.call_with_deadline(p, key)
    STATE["spent"] += float((data.get("usage") or {}).get("cost") or 0)
    return data


def make_tasks():
    tasks = [{"model": "claude", "setting": s, "framing": "story", "item": it} for s in rm.SETTINGS for it in csv.DictReader(open(rm.ROOT / "data" / "multilaw_tool_items.csv", encoding="utf-8"))]
    random.Random(rm.SHUFFLE_SEED).shuffle(tasks)
    return tasks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.check:
        conf = list(csv.DictReader(open(rm.REPO / "data" / "confirmatory_items.csv", encoding="utf-8")))
        item = next(i for i in conf if i["item_id"] == "C-FF-R-01")
        tasks, out = [{"model": "claude", "setting": s, "framing": "story", "item": item} for s in rm.SETTINGS], OUT / "mechanics_check"
    else:
        tasks, out = make_tasks(), OUT
    if a.dry_run:
        print(len(tasks), "tasks")
        return
    left = rm.run(tasks, out, rm.load_key(), {"claude": WORKERS}, caller=claude_caller)
    print(f"spent ${STATE['spent']:.2f} in this session (cap ${CAP_USD:.0f})")
    sys.exit(0 if left == 0 else 2)


if __name__ == "__main__":
    main()
