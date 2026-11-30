"""Run the multi-law continuation (see multilaw_continuation/PLAN.md).

    python3 multilaw_continuation/scripts/run_multilaw.py --part 1     # 160 no-tool calls
    python3 multilaw_continuation/scripts/run_multilaw.py --part 2     # 128 Gemma Python episodes
    python3 multilaw_continuation/scripts/run_multilaw.py --check      # 6 unscored mechanics episodes

Every row has exactly the columns of results/confirmatory/run_log.csv, so the log can be appended to it.
Raw replies go to raw.jsonl, executed Python to python_snippets.jsonl. Safe to stop and rerun.
"""

import argparse
import csv
import datetime as dt
import json
import os
import queue
import random
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "repl_control" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab  # noqa: E402
import run_repl  # noqa: E402
from run_confirmatory import COLUMNS  # noqa: E402
from run_openrouter import call_with_deadline, load_key  # noqa: E402

RESULTS = ROOT / "results"
MODELS = {"gemma": {"model": "google/gemma-4-31b-it", "provider": "crusoe", "quant": "unknown", "seed": True},
          "claude": {"model": "anthropic/claude-sonnet-4.6", "provider": "anthropic", "quant": "n/a", "seed": False}}
MAX_TOKENS = 4096
SHUFFLE_SEED = 20261206
WORKERS = {"gemma": 4, "claude": 4}
TOOL_WORKERS = 3
TOOL_INSTRUCTION = run_repl.TOOL_INSTRUCTION
SCAFFOLD_B = "\n\nBefore you choose a model and give your final answer, your Python script must fit at least two distinct candidate functional forms and compare their residuals."
SETTINGS = {"python_baseline": TOOL_INSTRUCTION, "python_scaffold_b": TOOL_INSTRUCTION + SCAFFOLD_B}


def call_id(t):
    return f"{t['model']}|{t['setting']}|{t['framing']}|{t['item']['item_id']}"


def make_tasks(part):
    path = "multilaw_items.csv" if part == 1 else "multilaw_tool_items.csv"
    items = list(csv.DictReader(open(ROOT / "data" / path, encoding="utf-8")))
    tasks = []
    if part == 1:
        new = [i for i in items if i["domain"] in ("decay", "inverse_square")]
        for m in MODELS:
            for it in new:
                for fr in ("story", "neutral"):
                    tasks.append({"model": m, "setting": "table", "framing": fr, "item": it})
    else:
        for setting in SETTINGS:
            for it in items:
                tasks.append({"model": "gemma", "setting": setting, "framing": "story", "item": it})
    random.Random(SHUFFLE_SEED).shuffle(tasks)
    return tasks


def build_prompt(item, tag):
    return item["story_prompt"] + SETTINGS[tag]


run_repl.build_prompt = build_prompt


def table_payload(task):
    M = MODELS[task["model"]]
    p = {"model": M["model"], "messages": [{"role": "user", "content": task["item"][f"{task['framing']}_prompt"]}], "temperature": 0.0,
         "max_tokens": MAX_TOKENS, "reasoning": {"enabled": False}, "usage": {"include": True},
         "provider": {"order": [M["provider"]], "allow_fallbacks": False, "require_parameters": True}}
    if M["seed"]:
        p["seed"] = 0
    return p


def base_row(task, run_id, fields, seconds):
    it, M = task["item"], MODELS[task["model"]]
    if task["setting"] == "table":
        prompt, pid = it[f"{task['framing']}_prompt"], it[f"{task['framing']}_prompt_id"]
    else:
        prompt, pid = build_prompt(it, task["setting"]), it["story_prompt_id"] + ("+P11" if task["setting"] == "python_baseline" else "+P11+P12")
    return {"run_id": run_id, "call_id": call_id(task), "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "item_id": it["item_id"],
            "domain": it["domain"], "law_distance": it["law_distance"], "law_variant": it["law_variant"], "setting": task["setting"], "framing": task["framing"], "model": M["model"],
            "quantization": M["quant"], "temperature": 0.0, "seed": 0 if M["seed"] else "none", "max_tokens": MAX_TOKENS, "reasoning_setting": "off", "prompt_id": pid, "prompt": prompt,
            "duration_s": round(seconds, 2), "data_answer": it["data_answer"], "textbook_answer": it["textbook_answer"], "gap_pct": it["gap_pct"], "n_measurements": "", "measurements": "", **fields}


def run_table(task, key, caller=call_with_deadline):
    data = caller(table_payload(task), key)
    choice, u = data["choices"][0], data.get("usage") or {}
    fields = {"response": choice.get("message", {}).get("content") or "", "transcript": "", "done_reason": choice.get("finish_reason", ""), "n_turns": 1,
              "prompt_tokens": u.get("prompt_tokens", ""), "output_tokens": u.get("completion_tokens", ""),
              "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens", ""), "cost_usd": u.get("cost", ""),
              "model_served": data.get("model", ""), "provider": data.get("provider", "")}
    return fields, [{"call_id": call_id(task), "response": data}], []


def run_tool(task, key, caller=call_with_deadline):
    ep = run_repl.run_episode(task["item"], task["setting"], key, caller)
    fields = {"response": ep["final"], "transcript": lab.render(ep["messages"]), "done_reason": ep["done_reason"], "n_turns": ep["n_turns"], "prompt_tokens": ep["prompt_tokens"],
              "output_tokens": ep["output_tokens"], "reasoning_tokens": ep["reasoning_tokens"], "cost_usd": ep["cost_usd"], "model_served": ",".join(ep["models_served"]), "provider": ",".join(ep["providers"])}
    snippets = [{"call_id": call_id(task), "call": k, **s} for k, s in enumerate(ep["snippets"], 1)]
    return fields, [{"call_id": call_id(task), "turns": ep["raw"]}], snippets


def run(tasks, out, key, workers, caller=call_with_deadline):
    out.mkdir(parents=True, exist_ok=True)
    log_path = out / "run_log.csv"
    done = {r["call_id"] for r in csv.DictReader(open(log_path, encoding="utf-8"))} if log_path.exists() else set()
    todo = [t for t in tasks if call_id(t) not in done]
    run_id = dt.datetime.now(dt.timezone.utc).strftime("M%Y%m%dT%H%M%SZ")
    print(f"run {run_id}: {len(todo)} calls to send, {len(done)} already logged", flush=True)
    new = not log_path.exists()
    log, raw, snip = open(log_path, "a", newline="", encoding="utf-8"), open(out / "raw.jsonl", "a", encoding="utf-8"), open(out / "python_snippets.jsonl", "a", encoding="utf-8")
    writer = csv.DictWriter(log, fieldnames=COLUMNS)
    if new:
        writer.writeheader()
    lock, fatal, state = threading.Lock(), [], {"n": 0, "cost": 0.0}
    queues = {m: queue.Queue() for m in workers}
    for t in todo:
        queues[t["model"]].put(t)

    def worker(m):
        while not fatal:
            try:
                t = queues[m].get_nowait()
            except queue.Empty:
                return
            t0 = time.time()
            try:
                fields, raw_rows, snippets = (run_table if t["setting"] == "table" else run_tool)(t, key, caller)
            except Exception as error:
                msg = str(error)
                print("error", call_id(t), msg[:160], flush=True)
                if any(c in msg for c in ("HTTP 401", "HTTP 402", "HTTP 403", "HTTP 404")):
                    fatal.append(msg)
                continue
            row = base_row(t, run_id, fields, time.time() - t0)
            with lock:
                writer.writerow(row)
                log.flush()
                for r in raw_rows:
                    raw.write(json.dumps(r) + "\n")
                for s in snippets:
                    snip.write(json.dumps(s) + "\n")
                raw.flush()
                snip.flush()
                state["n"] += 1
                state["cost"] += float(fields.get("cost_usd") or 0)
                if state["n"] % 20 == 0:
                    print(f"  {state['n']}/{len(todo)} done, ${state['cost']:.3f}", flush=True)

    threads = [threading.Thread(target=worker, args=(m,), daemon=True) for m, n in workers.items() for _ in range(n)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    [f.close() for f in (log, raw, snip)]
    logged = {r["call_id"] for r in csv.DictReader(open(log_path, encoding="utf-8"))}
    left = len([t for t in tasks if call_id(t) not in logged])
    print(f"finished {state['n']} calls, ${state['cost']:.3f}; {left} still to send", flush=True)
    return left


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", type=int, choices=[1, 2])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.check:
        p1, p2 = make_tasks(1), make_tasks(2)
        items = {}
        tasks = []
        for t in p1 + p2:
            k = (t["model"], t["setting"], t["item"]["domain"])
            if t["item"]["law_distance"] == "real" and k not in items:
                items[k] = t
        tasks = [items[k] for k in [("gemma", "table", "decay"), ("claude", "table", "inverse_square"), ("gemma", "python_baseline", "decay"), ("gemma", "python_scaffold_b", "inverse_square"), ("gemma", "python_baseline", "free_fall"), ("gemma", "python_scaffold_b", "kepler")]]
        out = RESULTS / "mechanics_check"
    else:
        tasks, out = make_tasks(a.part), RESULTS
    if a.dry_run:
        print(len(tasks), "tasks;", tasks[0]["setting"], "\n", tasks[0]["item"]["story_prompt"][:200] if tasks[0]["setting"] == "table" else build_prompt(tasks[0]["item"], tasks[0]["setting"]))
        return
    key = load_key()
    workers = {"gemma": TOOL_WORKERS if (a.part == 2 or a.check) else WORKERS["gemma"]}
    if a.part == 1 or a.check:
        workers["claude"] = WORKERS["claude"]
    sys.exit(0 if run(tasks, out, key, workers) == 0 else 2)


if __name__ == "__main__":
    main()
