"""Run the noisy real-law controls (see track2_noisy_controls/PLAN.md).

    python3 track2_noisy_controls/scripts/run_noisy.py --check           # 2 unscored Gemma episodes on an item outside the 40
    python3 track2_noisy_controls/scripts/run_noisy.py --model gemma     # 80 episodes
    python3 track2_noisy_controls/scripts/run_noisy.py --estimate        # Claude cost estimate from Gemma's tokens; sends no model call
    python3 track2_noisy_controls/scripts/run_noisy.py --model claude    # 80 episodes, only if the estimate passes; stops at the cap

The prompt builder, episode loop, sandbox, log columns and parsers are the registered multi-law ones, imported unedited.
Added here: the request text of every call is saved (requests.jsonl), and every paid reply is in a spend ledger.
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import random
import sys
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO / "multilaw_continuation" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_multilaw as rm  # noqa: E402

RESULTS = ROOT / "results"
ORDER_SEED = 20261209
WORKERS = {"gemma": 3, "claude": 2}
CAP_USD = 4.00             # Claude, all sessions together
NEW_EPISODE_STOP = 3.60    # no new Claude episode starts above this
TURN_STOP = 3.74           # no further Claude turn is sent above this
MARGIN = 1.25              # the estimate times this must fit under the cap
PRICE = (3e-6, 15e-6)      # Claude Sonnet 4.6, USD per input and output token
LOCK = threading.Lock()


def items():
    return list(csv.DictReader(open(ROOT / "data" / "noisy_items.csv", encoding="utf-8")))


def make_tasks(model):
    """Items in a fixed random order; the two conditions of an item are adjacent, in random order, so an early stop leaves whole pairs."""
    rng = random.Random(ORDER_SEED)
    its, tasks = items(), []
    rng.shuffle(its)
    for it in its:
        pair = list(rm.SETTINGS)
        rng.shuffle(pair)
        tasks += [{"model": model, "setting": s, "framing": "story", "item": it} for s in pair]
    return tasks


def ledger_total(path):
    return sum(json.loads(l)["cost"] for l in open(path, encoding="utf-8")) if path.exists() else 0.0


def make_caller(model, out, send=None):
    send = send or rm.call_with_deadline
    req_path, led_path = out / "requests.jsonl", out / "spend.jsonl"
    state = {"spent": ledger_total(led_path)}

    def caller(payload, key):
        p = dict(payload)
        if model == "claude":
            first = len(p["messages"]) == 1
            with LOCK:
                if state["spent"] > (NEW_EPISODE_STOP if first else TURN_STOP):
                    raise RuntimeError("HTTP 402: local spending cap reached")
            p.pop("seed", None)
            p["model"] = rm.MODELS["claude"]["model"]
            p["provider"] = {"order": [rm.MODELS["claude"]["provider"]], "allow_fallbacks": False, "require_parameters": True}
        body = json.dumps(p, sort_keys=True)
        rec = {"timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "request_sha256": hashlib.sha256(body.encode()).hexdigest(), "n_messages": len(p["messages"]),
               "first_message": p["messages"][0]["content"], **{k: v for k, v in p.items() if k not in ("messages", "tools")}, "tool_names": [t["function"]["name"] for t in p["tools"]],
               "tools_sha256": hashlib.sha256(json.dumps(p["tools"], sort_keys=True).encode()).hexdigest()}
        data = send(p, key)
        cost = float((data.get("usage") or {}).get("cost") or 0)
        with LOCK:
            state["spent"] += cost
            with open(req_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({**rec, "response_id": data.get("id", "")}) + "\n")
            with open(led_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"response_id": data.get("id", ""), "cost": cost}) + "\n")
        return data
    return caller, state


def check_item():
    """A noisy item that is not one of the 40: the same recipe with different seeds."""
    import generate_noisy as gn
    it = next(r for r in gn.build(seed=1, noise_seed=2) if r["item_id"] == "N-FF-01-05")
    it = {k: str(v) for k, v in it.items()}
    it["item_id"] = "N-CHECK-FF-05"
    return it


def estimate():
    """Claude's cost for the 80 episodes: Gemma's mean tokens here, times Claude/Gemma token ratios from the multi-law run, at Claude's price."""
    def toks(path, setting):
        rs = [r for r in csv.DictReader(open(path, encoding="utf-8")) if r["setting"] == setting]
        return [sum(int(r[k]) for r in rs) / len(rs) for k in ("prompt_tokens", "output_tokens")], len(rs)
    M = REPO / "multilaw_continuation" / "results"
    total, parts = 0.0, {}
    for s in rm.SETTINGS:
        here, n = toks(RESULTS / "gemma" / "run_log.csv", s)
        g, _ = toks(M / "run_log.csv", s)
        c, _ = toks(M / "claude_tools" / "run_log.csv", s)
        ratio = [c[i] / g[i] for i in (0, 1)]
        per = sum(here[i] * ratio[i] * PRICE[i] for i in (0, 1))
        parts[s] = {"gemma_mean_tokens": [round(v) for v in here], "gemma_episodes": n, "claude_over_gemma": [round(v, 2) for v in ratio], "usd_per_episode": round(per, 4), "usd_40": round(40 * per, 2)}
        total += 40 * per
    out = {"parts": parts, "estimate_usd": round(total, 2), "with_margin_usd": round(total * MARGIN, 2), "cap_usd": CAP_USD, "fits": total * MARGIN <= CAP_USD}
    return out


def balance(key):
    req = urllib.request.Request("https://openrouter.ai/api/v1/credits", headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        d = json.load(r)["data"]
    return d["total_credits"] - d["total_usage"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["gemma", "claude"])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.estimate:
        e = estimate()
        e["balance_usd"] = round(balance(rm.load_key()), 2)
        e["run_claude"] = e["fits"] and e["balance_usd"] >= e["with_margin_usd"]
        (RESULTS / "claude_estimate.json").write_text(json.dumps(e, indent=1), encoding="utf-8")
        print(json.dumps(e, indent=1))
        return
    if a.check:
        model, out = "gemma", RESULTS / "mechanics_check"
        tasks = [{"model": "gemma", "setting": s, "framing": "story", "item": check_item()} for s in rm.SETTINGS]
    else:
        model, out = a.model, RESULTS / a.model
        tasks = make_tasks(model)
    if a.dry_run:
        print(len(tasks), "tasks, first:\n", rm.build_prompt(tasks[0]["item"], tasks[0]["setting"]))
        return
    if model == "claude":
        e = json.loads((RESULTS / "claude_estimate.json").read_text(encoding="utf-8"))
        if not e["run_claude"]:
            sys.exit("the registered estimate does not fit under the cap; Claude is not run")
    out.mkdir(parents=True, exist_ok=True)
    caller, state = make_caller(model, out)
    left = rm.run(tasks, out, rm.load_key(), {model: WORKERS[model]}, caller=caller)
    print(f"spent ${state['spent']:.3f} on {model} in this folder")
    sys.exit(0 if left == 0 else 2)


if __name__ == "__main__":
    main()
