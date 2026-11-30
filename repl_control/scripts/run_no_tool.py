import datetime as dt
import json
import random
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
PAIRS_PATH = REPO / "track1_mech_interp_v2" / "data" / "pairs_springs.jsonl"
OUT = ROOT / "results" / "no_tool_crusoe" / "episodes.jsonl"
MODEL_ID = "google/gemma-4-31b-it"
PROVIDER = "crusoe"
TEMPERATURE = 0.0
REQUEST_SEED = 0
MAX_TOKENS = 4096
WORKERS = 4
SHUFFLE_SEED = 20261201

sys.path.insert(0, str(REPO / "scripts"))
from run_openrouter import call_with_deadline, load_key


def user_text(prompt):
    return prompt.split("<|turn>user\n", 1)[1].split("<turn|>", 1)[0]


def main():
    items = [json.loads(l) for l in open(PAIRS_PATH, encoding="utf-8")]
    tasks = [(it, w) for it in items if it["split"] == "test" and it["law_type"] in ("slight", "real") for w in ("physics", "neutral")]
    random.Random(SHUFFLE_SEED).shuffle(tasks)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["item_id"], r["wording"]) for r in map(json.loads, open(OUT, encoding="utf-8"))} if OUT.exists() else set()
    todo = [t for t in tasks if (t[0]["item_id"], t[1]) not in done]
    key, lock = load_key(), threading.Lock()
    print(len(tasks), "planned,", len(todo), "to send", flush=True)

    def run(task):
        it, w = task
        payload = {"model": MODEL_ID, "messages": [{"role": "user", "content": user_text(it[f"{w}_prompt"])}], "temperature": TEMPERATURE, "seed": REQUEST_SEED,
                   "max_tokens": MAX_TOKENS, "reasoning": {"enabled": False}, "usage": {"include": True},
                   "provider": {"order": [PROVIDER], "allow_fallbacks": False, "require_parameters": True}}
        try:
            d = call_with_deadline(payload, key)
        except Exception as error:
            print("error", it["item_id"], w, str(error)[:140], flush=True)
            return
        c, u = d["choices"][0], d.get("usage") or {}
        row = {"episode_id": f"{it['item_id']}|{w}", "item_id": it["item_id"], "law_type": it["law_type"], "alpha": it["alpha"], "wording": w, "y_target": it["y_target"],
               "y_linear": it["y_linear"], "final": c["message"].get("content") or "", "done_reason": c.get("finish_reason"), "output_tokens": u.get("completion_tokens"),
               "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens"), "cost_usd": u.get("cost"), "providers": [d.get("provider")],
               "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "prompt": payload["messages"][0]["content"]}
        with lock, open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(run, todo))
    n = sum(1 for _ in open(OUT, encoding="utf-8")) if OUT.exists() else 0
    print(n, "of", len(tasks), "logged", flush=True)
    sys.exit(0 if n == len(tasks) else 2)


if __name__ == "__main__":
    main()
