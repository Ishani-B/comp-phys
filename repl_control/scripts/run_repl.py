import argparse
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
PAIRS_PATH = REPO / "track1_mech_interp_v2" / "data" / "pairs_springs.jsonl"
CHECK_PATH = REPO / "track1_mech_interp_v2" / "sanity_check" / "pilot2_x500" / "data" / "pairs_springs.jsonl"
RESULTS = ROOT / "results"
MODEL_ID = "google/gemma-4-31b-it"
PROVIDER = "crusoe"
TEMPERATURE = 0.0
REQUEST_SEED = 0
MAX_TOKENS = 4096
MAX_TOOL_CALLS = 5
MAX_TURNS = 12
TOLERANCE = 0.05
WORKERS = 3
SHUFFLE_SEED = 20261201
TOOL_INSTRUCTION = "\n\nYou can run Python code with the run_python tool (numpy and scipy are available), up to 5 times."
TOOL = {
    "type": "function",
    "function": {
        "name": "run_python",
        "description": "Run Python 3 code in a fresh process and return what it prints. numpy and scipy are available. Each run has a 5 second limit, and nothing is kept between runs.",
        "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "The Python code to run. Use print() to see results."}}, "required": ["code"]},
    },
}

sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab import split_tool_calls
from run_openrouter import call_with_deadline, load_key
from sandbox import run_python


def user_text(prompt):
    return prompt.split("<|turn>user\n", 1)[1].split("<turn|>", 1)[0]


def build_prompt(item, wording):
    return user_text(item[f"{wording}_prompt"]) + TOOL_INSTRUCTION


def run_episode(item, wording, key, caller=call_with_deadline):
    messages = [{"role": "user", "content": build_prompt(item, wording)}]
    snippets, usage, raw, used, done, final = [], {"prompt_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0, "cost_usd": 0.0}, [], 0, "turn_cap", ""
    served, providers, merged_total = set(), set(), 0
    t0 = time.time()
    for turn in range(1, MAX_TURNS + 1):
        payload = {
            "model": MODEL_ID, "messages": messages, "tools": [TOOL], "tool_choice": "auto", "temperature": TEMPERATURE, "seed": REQUEST_SEED,
            "max_tokens": MAX_TOKENS, "reasoning": {"enabled": False}, "usage": {"include": True},
            "provider": {"order": [PROVIDER], "allow_fallbacks": False, "require_parameters": True},
        }
        data = caller(payload, key)
        raw.append(data)
        choice = data["choices"][0]
        msg, u = choice.get("message", {}), data.get("usage") or {}
        usage["prompt_tokens"] += u.get("prompt_tokens", 0) or 0
        usage["output_tokens"] += u.get("completion_tokens", 0) or 0
        usage["reasoning_tokens"] += (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0) or 0
        usage["cost_usd"] += u.get("cost", 0) or 0
        served.add(data.get("model", ""))
        providers.add(data.get("provider", ""))
        calls, merged = split_tool_calls(msg.get("tool_calls") or [])
        merged_total += merged
        assistant = {"role": "assistant", "content": msg.get("content") or ""}
        if calls:
            assistant["tool_calls"] = [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}} for c in calls]
        messages.append(assistant)
        if not calls:
            final, done = msg.get("content") or "", choice.get("finish_reason", "")
            break
        for c in calls:
            if used >= MAX_TOOL_CALLS:
                result = {"error": "No tool calls left. Give your answer."}
            else:
                used += 1
                try:
                    code = json.loads(c["raw"]).get("code")
                except (ValueError, AttributeError):
                    code = None
                if c["name"] != "run_python" or not isinstance(code, str):
                    result = {"error": "Use the run_python tool with a 'code' string."}
                    snippets.append({"code": c["raw"], "executed": False, "result": result})
                else:
                    res = run_python(code)
                    result = {"stdout": res["stdout"], "stderr": res["stderr"], "timed_out": res["timed_out"], "calls_left": MAX_TOOL_CALLS - used}
                    snippets.append({"code": code, "executed": True, "result": {**res}})
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": json.dumps(result)})
    return {"final": final, "done_reason": done, "n_turns": turn, "n_tool_calls": used, "merged_calls": merged_total, "messages": messages, "snippets": snippets,
            "providers": sorted(providers), "models_served": sorted(served), "seconds": round(time.time() - t0, 1), **usage, "raw": raw}


def tasks_from(path, check):
    items = [json.loads(l) for l in open(path, encoding="utf-8")]
    test = [it for it in items if it["split"] == "test" and it["law_type"] in ("slight", "real")]
    tasks = [(it, w) for it in test for w in ("physics", "neutral")]
    if check:
        tasks = [t for t in tasks if t[0]["law_type"] == "slight"][:2] + [t for t in tasks if t[0]["law_type"] == "real"][:1]
    random.Random(SHUFFLE_SEED).shuffle(tasks)
    return tasks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    out = RESULTS / ("mechanics_check" if args.check else "")
    out.mkdir(parents=True, exist_ok=True)
    tasks = tasks_from(CHECK_PATH if args.check else PAIRS_PATH, args.check)
    epath, spath = out / "episodes.jsonl", out / "snippets.jsonl"
    done = {(r["item_id"], r["wording"]) for r in map(json.loads, open(epath, encoding="utf-8"))} if epath.exists() else set()
    todo = [t for t in tasks if (t[0]["item_id"], t[1]) not in done]
    print(f"{len(tasks)} episodes planned, {len(todo)} to run", flush=True)
    if args.dry_run:
        it, w = todo[0]
        print(build_prompt(it, w))
        return
    key, lock, q = load_key(), threading.Lock(), queue.Queue()
    for t in todo:
        q.put(t)
    fatal, errors = [], []

    def worker():
        while not fatal:
            try:
                it, w = q.get_nowait()
            except queue.Empty:
                return
            try:
                ep = run_episode(it, w, key)
            except Exception as error:
                msg = str(error)
                errors.append(msg)
                print("error", it["item_id"], w, msg[:160], flush=True)
                if any(c in msg for c in ("HTTP 401", "HTTP 402", "HTTP 403", "HTTP 404")):
                    fatal.append(msg)
                continue
            eid = f"{it['item_id']}|{w}"
            row = {"episode_id": eid, "item_id": it["item_id"], "law_type": it["law_type"], "alpha": it["alpha"], "wording": w, "y_target": it["y_target"], "y_linear": it["y_linear"],
                   "x_target": it["x_target"], "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **{k: v for k, v in ep.items() if k != "snippets"}}
            with lock:
                with open(epath, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
                with open(spath, "a", encoding="utf-8") as f:
                    for k, s in enumerate(ep["snippets"], 1):
                        f.write(json.dumps({"episode_id": eid, "call": k, **s}) + "\n")
                print(f"{eid} done in {ep['seconds']}s, {ep['n_tool_calls']} tool calls, {ep['done_reason']}", flush=True)

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(WORKERS)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    n = sum(1 for _ in open(epath, encoding="utf-8")) if epath.exists() else 0
    print(f"{n} of {len(tasks)} episodes logged", flush=True)
    sys.exit(0 if n == len(tasks) else 2)


if __name__ == "__main__":
    main()
