import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
PILOT = ROOT / "sanity_check" / "pilot2_x500"
PAIRS_PATH = PILOT / "data" / "pairs_springs.jsonl"
CALLS_PATH = PILOT / "calls.jsonl"
MODEL_ID = "google/gemma-4-31b-it"
PROVIDER = "crusoe"
QUANTIZATION = os.environ.get("TRACK1_QUANTIZATION", "bf16")
TEMPERATURE = 0.0
REQUEST_SEED = 0
MAX_TOKENS = 4096
TOLERANCE = 0.05
WORKERS = 4
WORDINGS = ["physics", "neutral"]
ANSWER_PATTERN = re.compile(r"Answer:\s*[\*\$\s~≈=]*(-?\d[\d,]*(?:\.\d+)?)", re.IGNORECASE)

sys.path.insert(0, str(REPO / "scripts"))
from run_openrouter import call_with_deadline, load_key


def user_text(prompt):
    return prompt.split("<|turn>user\n", 1)[1].split("<turn|>", 1)[0]


def parse_answer(text):
    matches = ANSWER_PATTERN.findall(text)
    return float(matches[-1].replace(",", "")) if matches else None


def within(value, reference):
    return value is not None and abs(value - reference) / abs(reference) <= TOLERANCE


def main():
    items = [json.loads(line) for line in open(PAIRS_PATH, encoding="utf-8")]
    test = [it for it in items if it["law_type"] == "slight" and it["split"] == "test"]
    done = set()
    if CALLS_PATH.exists():
        done = {(r["item_id"], r["wording"]) for r in map(json.loads, open(CALLS_PATH, encoding="utf-8"))}
    tasks = [(it, w) for it in test for w in WORDINGS if (it["item_id"], w) not in done]
    key, lock = load_key(), threading.Lock()
    print(len(test), "items,", len(tasks), "calls to send", flush=True)

    def run(task):
        it, wording = task
        payload = {
            "model": MODEL_ID,
            "messages": [{"role": "user", "content": user_text(it[f"{wording}_prompt"])}],
            "temperature": TEMPERATURE,
            "seed": REQUEST_SEED,
            "max_tokens": MAX_TOKENS,
            "reasoning": {"enabled": False},
            "usage": {"include": True},
            "provider": {"order": [PROVIDER], "allow_fallbacks": False, "require_parameters": True, **({} if QUANTIZATION == "any" else {"quantizations": [QUANTIZATION]})},
        }
        try:
            data = call_with_deadline(payload, key)
        except Exception as error:
            print("error", it["item_id"], wording, str(error)[:120], flush=True)
            return
        choice, usage = data["choices"][0], data.get("usage") or {}
        text = choice["message"].get("content") or ""
        value = parse_answer(text)
        record = {
            "item_id": it["item_id"],
            "wording": wording,
            "alpha": it["alpha"],
            "y_target": it["y_target"],
            "y_linear": it["y_linear"],
            "y_pred": value,
            "followed_data": within(value, it["y_target"]),
            "linear_collapse": within(value, it["y_linear"]),
            "parse_fail": value is None,
            "finish_reason": choice.get("finish_reason"),
            "output_tokens": usage.get("completion_tokens"),
            "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            "cost_usd": usage.get("cost"),
            "provider": data.get("provider"),
            "quantization_filter": QUANTIZATION,
            "model_served": data.get("model"),
            "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "prompt": payload["messages"][0]["content"],
            "response": text,
        }
        with lock, open(CALLS_PATH, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(run, tasks))
    logged = sum(1 for _ in open(CALLS_PATH, encoding="utf-8"))
    print(logged, "logged", flush=True)
    sys.exit(0 if logged == len(test) * len(WORDINGS) else 2)


if __name__ == "__main__":
    main()
