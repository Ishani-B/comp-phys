"""Run the confirmatory study (see "Confirmatory run" in PLAN.md).

From the repo root, with OPENROUTER_API_KEY in .env:
    python3 scripts/run_confirmatory.py --check     # 14 unscored calls on laws outside the study
    python3 scripts/run_confirmatory.py             # all 1,000 calls; safe to stop and rerun

Each finished call is written at once to results/confirmatory/run_log.csv. A rerun skips
everything already logged, so no call is ever sent twice. Calls run in a fixed shuffled
order. Billing or login errors stop the whole run immediately.
"""

import argparse
import csv
import datetime as dt
import io
import json
import os
import queue
import random
import sys
import threading
import time

import lab
from generate_confirmatory import build
from run_openrouter import call_with_deadline, load_key

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "confirmatory")
MAX_TOKENS = 8192
SHUFFLE_SEED = 20261123
WORKERS = {"gemma": int(os.environ.get("GEMMA_WORKERS", 3)), "claude": 4}

# Amendment 3, 22 November 2026 (PLAN.md): shared hosts were too rate-limited, so this study's Gemma calls
# run on a rented GPU through GEMMA_BASE_URL, same model at bf16. Earlier studies stay on Crusoe.
lab.LAB_MODELS = {**lab.LAB_MODELS, "gemma": {**lab.LAB_MODELS["gemma"], "provider": "vast-self-hosted"}}

COLUMNS = ["run_id", "call_id", "timestamp_utc", "item_id", "domain", "law_distance", "law_variant",
           "setting", "framing", "model", "model_served", "provider", "quantization", "temperature",
           "seed", "max_tokens", "reasoning_setting", "prompt_id", "prompt", "response", "transcript",
           "done_reason", "n_turns", "n_measurements", "measurements", "prompt_tokens", "output_tokens",
           "reasoning_tokens", "cost_usd", "duration_s", "data_answer", "textbook_answer", "gap_pct"]


class FatalAPIError(RuntimeError):
    """Login or billing failure: retrying can't help, so the run stops."""


def make_tasks(items, models):
    tasks = []
    for m in models:
        for it in items:
            for framing in ("story", "neutral"):
                tasks.append({"model": m, "setting": "table", "framing": framing, "item": it})
            if m == "gemma" and it["domain"] == "hooke" and it["law_distance"] == "slight":  # lab arm: Gemma only (PLAN.md)
                tasks.append({"model": m, "setting": "lab", "framing": "story", "item": it})
    random.Random(SHUFFLE_SEED).shuffle(tasks)
    return tasks


def call_id(t):
    return f"{t['model']}|{t['setting']}|{t['framing']}|{t['item']['item_id']}"


def table_payload(task):
    M = lab.LAB_MODELS[task["model"]]
    prompt = task["item"][f"{task['framing']}_prompt"]
    p = {"model": M["model"], "messages": [{"role": "user", "content": prompt}], "temperature": 0.0,
         "max_tokens": MAX_TOKENS, "reasoning": {"enabled": False},
         "provider": {"order": [M["provider"]], "allow_fallbacks": False, "require_parameters": True},
         "usage": {"include": True}}
    if M["seed"]:
        p["seed"] = 0
    if M["quant"]:
        p["provider"]["quantizations"] = [M["quant"]]
    return p


def run_table(task, key, caller):
    data = caller(table_payload(task), key)
    choice = data["choices"][0]
    usage = data.get("usage") or {}
    text = choice.get("message", {}).get("content") or ""
    fields = {"response": text, "transcript": "", "done_reason": choice.get("finish_reason", ""), "n_turns": 1,
              "n_measurements": "", "measurements": "", "prompt_tokens": usage.get("prompt_tokens", ""),
              "output_tokens": usage.get("completion_tokens", ""),
              "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", ""),
              "cost_usd": usage.get("cost", ""), "model_served": data.get("model", ""),
              "provider": data.get("provider", "")}
    return fields, json.dumps({"call_id": call_id(task), "response": data})


def run_lab(task, key):
    buf = io.StringIO()
    ep = lab.run_episode(task["item"], "physics", False, key, buf, max_tokens=MAX_TOKENS,
                         domain="hooke", model=task["model"])
    fields = {k: ep.get(k, "") for k in ["response", "transcript", "done_reason", "n_turns", "n_measurements",
                                         "measurements", "prompt_tokens", "output_tokens", "reasoning_tokens",
                                         "cost_usd", "model_served", "provider"]}
    return fields, json.dumps({"call_id": call_id(task), "turns": [json.loads(l) for l in buf.getvalue().splitlines()]})


def row_for(task, fields, run_id, seconds):
    it, M = task["item"], lab.LAB_MODELS[task["model"]]
    if task["setting"] == "lab":
        prompt_id = "P6"
        prompt = lab.HOOKE_FRAMINGS["physics"]["prompt"].replace("[T]", str(it["test_x"]))
    else:
        prompt_id = it[f"{task['framing']}_prompt_id"]
        prompt = it[f"{task['framing']}_prompt"]
    return {"run_id": run_id, "call_id": call_id(task),
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "item_id": it["item_id"], "domain": it["domain"], "law_distance": it["law_distance"],
            "law_variant": it["law_variant"], "setting": task["setting"], "framing": task["framing"],
            "model": M["model"], "quantization": M["quant"] or "n/a", "temperature": 0.0,
            "seed": 0 if M["seed"] else "none", "max_tokens": MAX_TOKENS, "reasoning_setting": "off",
            "prompt_id": prompt_id, "prompt": prompt, "duration_s": round(seconds, 2),
            "data_answer": it["data_answer"], "textbook_answer": it["textbook_answer"], "gap_pct": it["gap_pct"],
            **fields}


def run(tasks, out_dir, key, caller=call_with_deadline, lab_runner=run_lab, workers=WORKERS):
    os.makedirs(out_dir, exist_ok=True)
    log_path = os.path.join(out_dir, "run_log.csv")
    done = set()
    if os.path.exists(log_path):
        with open(log_path, newline="", encoding="utf-8") as f:
            done = {r["call_id"] for r in csv.DictReader(f)}
    todo = [t for t in tasks if call_id(t) not in done]
    run_id = dt.datetime.now(dt.timezone.utc).strftime("C%Y%m%dT%H%M%SZ")
    print(f"run {run_id}: {len(todo)} calls to send, {len(done)} already logged", flush=True)
    lock, stop = threading.Lock(), threading.Event()
    state = {"finished": 0, "cost": 0.0, "fatal": None, "errors": 0}
    new_file = not os.path.exists(log_path)
    log = open(log_path, "a", newline="", encoding="utf-8")
    raw = open(os.path.join(out_dir, "raw.jsonl"), "a", encoding="utf-8")
    writer = csv.DictWriter(log, fieldnames=COLUMNS)
    if new_file:
        writer.writeheader()
        log.flush()
    queues = {m: queue.Queue() for m in workers}
    for t in todo:
        queues[t["model"]].put(t)

    def worker(m):
        while not stop.is_set():
            try:
                t = queues[m].get_nowait()
            except queue.Empty:
                return
            t0 = time.time()
            try:
                fields, raw_line = lab_runner(t, key) if t["setting"] == "lab" else run_table(t, key, caller)
            except Exception as e:
                msg = str(e)
                with lock:
                    if any(code in msg for code in ("HTTP 401", "HTTP 402", "HTTP 403")):
                        state["fatal"] = msg[:200]
                        stop.set()
                    else:
                        state["errors"] += 1
                        print(f"  error on {call_id(t)} (left for the next run): {msg[:140]}", flush=True)
                continue
            row = row_for(t, fields, run_id, time.time() - t0)
            with lock:
                writer.writerow(row)
                log.flush()
                raw.write(raw_line + "\n")
                raw.flush()
                state["finished"] += 1
                state["cost"] += float(fields.get("cost_usd") or 0)
                if state["finished"] % 25 == 0:
                    print(f"  {state['finished']}/{len(todo)} done, ${state['cost']:.3f} so far", flush=True)

    threads = [threading.Thread(target=worker, args=(m,), daemon=True) for m, n in workers.items() for _ in range(n)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    log.close()
    raw.close()
    with open(log_path, newline="", encoding="utf-8") as f:
        logged = {r["call_id"] for r in csv.DictReader(f)}
    left = len([t for t in tasks if call_id(t) not in logged])
    print(f"finished {state['finished']} calls this run, ${state['cost']:.3f}; {left} still to send", flush=True)
    if state["fatal"]:
        print(f"STOPPED: {state['fatal']}", flush=True)
    return left, state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="unscored mechanics check on laws outside the study")
    ap.add_argument("--models", nargs="+", default=["gemma", "claude"], choices=["gemma", "claude"])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if "gemma" in args.models and not args.dry_run and not os.environ.get("GEMMA_BASE_URL"):
        sys.exit("Gemma runs on the rented server (PLAN.md, Amendment 3). Set GEMMA_BASE_URL first.")
    if args.check:
        pool = build(seed=99991)
        pick = [next(i for i in pool if i["domain"] == d and i["law_distance"] == "slight") for d in ("free_fall", "kepler")]
        pick.append(next(i for i in pool if i["domain"] == "hooke" and i["law_distance"] == "slight"))
        tasks = [t for t in make_tasks(pick, args.models)]
        out = os.path.join(OUT, "mechanics_check_vast")
    else:
        with open(os.path.join(ROOT, "data", "confirmatory_items.csv"), newline="", encoding="utf-8") as f:
            items = list(csv.DictReader(f))
        tasks = make_tasks(items, args.models)
        out = OUT
    if args.dry_run:
        print(f"{len(tasks)} calls would be sent; nothing sent.")
        print(json.dumps({**table_payload(tasks[0]), "messages": "(prompt)"}, indent=1))
        return
    left, state = run(tasks, out, load_key())
    sys.exit(0 if left == 0 and not state["fatal"] else 2)


if __name__ == "__main__":
    main()
