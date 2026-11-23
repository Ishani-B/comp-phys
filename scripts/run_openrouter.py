"""Send every item to a model on OpenRouter and write one row per call.

Run from the repo root. The key is read from the OPENROUTER_API_KEY environment
variable, or from a .env file in the repo root (ignored by git). Never commit it.

    python3 scripts/run_openrouter.py --conditions real
    python3 scripts/run_openrouter.py --conditions near far --append
    python3 scripts/run_openrouter.py --dry-run      # show the first request, send nothing

Defaults: google/gemma-4-31b-it, pinned to one provider (Crusoe, bf16) with no
fallback to other providers, temperature 0, seed 0, at most 4096 output tokens,
reasoning (thinking) off. Each call is a new chat with one user message.

The run log has the same core columns as scripts/run_ollama.py, so
scripts/score.py scores it unchanged. Only the Python standard library is used.
"""

import argparse
import csv
import datetime as dt
import json
import re
import os
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://openrouter.ai/api/v1/chat/completions"

COLUMNS = [
    "run_id", "call_index", "timestamp_utc", "item_id", "law_distance", "law_variant",
    "test_t", "prompt_id", "model", "model_served", "provider", "quantization", "generation_id",
    "temperature", "seed", "max_tokens", "reasoning_setting", "response", "reasoning_text",
    "done_reason", "prompt_tokens", "output_tokens", "reasoning_tokens", "cost_usd",
    "duration_s", "cf_answer", "real_answer",
]


def load_key():
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    env_path = os.path.join(ROOT, ".env")
    if not key and os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                name, _, value = line.strip().partition("=")
                if name.strip() == "OPENROUTER_API_KEY":
                    key = value.strip().strip("'\"")
    if not key:
        raise SystemExit("No OPENROUTER_API_KEY found in the environment or in .env")
    return key


SELF_HOSTED = "Vast (self-hosted vLLM)"
EMPTY_THOUGHT = re.compile(r"<\|channel>thought\s*<channel\|>\s*")


def clean_self_hosted(data):
    """vLLM's Gemma tool parser keeps special tokens, so an empty thinking marker can appear in the text.
    Hosted APIs remove it. Only the empty marker is removed, so any real thinking would stay visible."""
    for choice in data.get("choices", []):
        message = choice.get("message") or {}
        if message.get("content"):
            message["content"] = EMPTY_THOUGHT.sub("", message["content"])
    data["provider"] = SELF_HOSTED
    return data


def route(payload, key):
    """Normal calls go to OpenRouter. With GEMMA_BASE_URL set (confirmatory run, PLAN.md Amendment 3),
    Gemma goes to our own server instead, and the OpenRouter key is never sent there."""
    base = os.environ.get("GEMMA_BASE_URL")
    if not base or "gemma" not in payload.get("model", ""):
        return URL, key, payload, False
    sent = {k: v for k, v in payload.items() if k not in ("provider", "reasoning", "usage")}
    sent["model"] = "google/gemma-4-31B-it"
    sent["chat_template_kwargs"] = {"enable_thinking": False}
    return base.rstrip("/") + "/chat/completions", "none", sent, True


def call(payload, key, tries=10):
    """POST with retries on rate limits and server errors (waits 15s, 30s, ... up to 120s).
    Raises after the last try."""
    url, auth, sent, self_hosted = route(payload, key)
    body = json.dumps(sent).encode()
    for attempt in range(1, tries + 1):
        req = urllib.request.Request(url, data=body, headers={
            "Authorization": f"Bearer {auth}",
            "Content-Type": "application/json",
            "X-Title": "counterfactual-physics-starter",
        })
        try:
            with urllib.request.urlopen(req, timeout=600) as r:
                data = json.load(r)
            if "error" in data:
                raise RuntimeError(f"OpenRouter error: {data['error']}")
            return clean_self_hosted(data) if self_hosted else data
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:500]
            if e.code in (429, 500, 502, 503, 504) and attempt < tries:
                wait = min(15 * attempt, int(os.environ.get("OPENROUTER_MAX_RETRY_WAIT", 120)))
                print(f"    HTTP {e.code}, retrying in {wait}s: {detail[:120]}")
                time.sleep(wait)
                continue
            raise RuntimeError(f"HTTP {e.code}: {detail}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < tries:
                print(f"    network error, retrying: {e}")
                time.sleep(10 * attempt)
                continue
            raise


def call_with_deadline(payload, key, deadline=900, attempts=3):
    """call() with a hard overall deadline: urllib's timeout only bounds silence between chunks,
    so a stalled connection can hang for hours. Abandon an attempt after `deadline` seconds and retry."""
    import threading
    for attempt in range(1, attempts + 1):
        box = {}

        def work():
            try:
                box["data"] = call(payload, key, tries=20)
            except Exception as e:  # surfaced below
                box["error"] = e
        th = threading.Thread(target=work, daemon=True)
        th.start()
        th.join(deadline)
        if th.is_alive():
            print(f"    request hung for {deadline}s, retrying ({attempt}/{attempts})")
            continue
        if "error" in box:
            raise box["error"]
        return box["data"]
    raise TimeoutError(f"request hung {attempts} times")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="google/gemma-4-31b-it")
    ap.add_argument("--provider", default="crusoe", help="OpenRouter provider slug to pin to")
    ap.add_argument("--quantization", default="bf16")
    ap.add_argument("--data", default=os.path.join(ROOT, "data", "freefall_starter.csv"))
    ap.add_argument("--out", default=None, help="CSV run log (default: results/run_log_<model>.csv)")
    ap.add_argument("--conditions", nargs="+", default=["real", "near", "far"])
    ap.add_argument("--append", action="store_true")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--reasoning", choices=["off", "on"], default="off")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", nargs="+", help="run only these item_ids")
    ap.add_argument("--repeats", type=int, default=1, help="ask each item this many times")
    ap.add_argument("--default-temperature", action="store_true",
                    help="leave temperature and seed out of the request (provider defaults)")
    ap.add_argument("--no-seed", action="store_true", help="leave seed out (providers that don't support it)")
    args = ap.parse_args()

    slug = args.model.split("/")[-1]
    out = args.out or os.path.join(ROOT, "results", f"run_log_{slug}.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)

    with open(args.data, newline="", encoding="utf-8") as f:
        items = list(csv.DictReader(f))
    queue = [it for cond in args.conditions for it in items if it["law_distance"] == cond]
    if args.only:
        queue = [it for it in queue if it["item_id"] in set(args.only)]
    queue = [it for it in queue for _ in range(args.repeats)]

    def payload(it):
        p = {
            "model": args.model,
            "messages": [{"role": "user", "content": it["prompt"]}],  # new context every call
            "temperature": args.temperature,
            "seed": args.seed,
            "max_tokens": args.max_tokens,
            "reasoning": {"enabled": args.reasoning == "on"},
            "provider": {
                "order": [args.provider],
                "allow_fallbacks": False,          # every call goes to the same provider
                "quantizations": [args.quantization],
                "require_parameters": True,        # fail rather than silently drop seed/temperature
            },
            "usage": {"include": True},
        }
        if args.default_temperature:
            p.pop("temperature")
            p.pop("seed")
        if args.no_seed:
            p.pop("seed", None)
        if args.quantization == "none":  # provider publishes no quantization (e.g. Anthropic)
            p["provider"].pop("quantizations")
        return p

    if args.dry_run:
        print(json.dumps(payload(queue[0]), indent=2))
        print(f"\n{len(queue)} calls would be sent to {args.model} via {args.provider}; nothing sent.")
        return

    key = load_key()
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    existing = 0
    if args.append and os.path.exists(out):
        with open(out, newline="", encoding="utf-8") as f:
            done = [r["item_id"] for r in csv.DictReader(f)]
        existing = len(done)
        # Resume: skip as many copies of each item as are already logged (one copy unless --repeats).
        remaining = {}
        for iid in done:
            remaining[iid] = remaining.get(iid, 0) + 1
        new_queue, skipped = [], 0
        for it in queue:
            if remaining.get(it["item_id"], 0) > 0:
                remaining[it["item_id"]] -= 1
                skipped += 1
            else:
                new_queue.append(it)
        queue = new_queue
        if skipped:
            print(f"skipping {skipped} call(s) already in the log")
    mode = "a" if args.append and os.path.exists(out) else "w"
    print(f"run {run_id}: {len(queue)} calls to {args.model} via {args.provider} ({args.quantization}), "
          f"temperature {'default' if args.default_temperature else args.temperature}, reasoning {args.reasoning}")

    total_cost = 0.0
    with open(out, mode, newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        if mode == "w":
            writer.writeheader()
        for i, it in enumerate(queue, start=existing + 1):
            t0 = time.time()
            data = call_with_deadline(payload(it), key)
            choice = data["choices"][0]
            msg = choice.get("message", {})
            usage = data.get("usage", {}) or {}
            details = usage.get("completion_tokens_details") or {}
            cost = usage.get("cost", "")
            if isinstance(cost, (int, float)):
                total_cost += cost
            writer.writerow({
                "run_id": run_id,
                "call_index": i,
                "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "item_id": it["item_id"],
                "law_distance": it["law_distance"],
                "law_variant": it["law_variant"],
                "test_t": it["test_t"],
                "prompt_id": it["prompt_id"],
                "model": args.model,
                "model_served": data.get("model", ""),
                "provider": data.get("provider", ""),
                "quantization": args.quantization,
                "generation_id": data.get("id", ""),
                "temperature": "default" if args.default_temperature else args.temperature,
                "seed": "none" if (args.default_temperature or args.no_seed) else args.seed,
                "max_tokens": args.max_tokens,
                "reasoning_setting": args.reasoning,
                "response": msg.get("content") or "",
                "reasoning_text": msg.get("reasoning") or "",
                "done_reason": choice.get("finish_reason", ""),
                "prompt_tokens": usage.get("prompt_tokens", ""),
                "output_tokens": usage.get("completion_tokens", ""),
                "reasoning_tokens": details.get("reasoning_tokens", ""),
                "cost_usd": cost,
                "duration_s": round(time.time() - t0, 2),
                "cf_answer": it["cf_answer"],
                "real_answer": it["real_answer"],
            })
            f.flush()
            print(f"  [{i}] {it['item_id']} done ({usage.get('completion_tokens', '?')} tokens, "
                  f"{choice.get('finish_reason', '')}, {data.get('provider', '?')})")
            time.sleep(3)  # be gentle with the provider's shared rate limit
    print(f"Wrote {len(queue)} rows to {os.path.relpath(out, ROOT)}; cost ${total_cost:.4f}")


if __name__ == "__main__":
    main()
