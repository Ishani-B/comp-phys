"""Thinking-mode control on the 32 spring items (see track2_thinking_control/PLAN.md).

    python3 track2_thinking_control/scripts/run_thinking.py --dry-run   # show the first request body, send nothing
    python3 track2_thinking_control/scripts/run_thinking.py --smoke     # 2 unscored episodes; writes results/smoke/smoke.json
    python3 track2_thinking_control/scripts/run_thinking.py             # 64 episodes, only after a passing smoke test and a registered plan

Sends requests through OpenRouter pinned to Crusoe with no fallback, the route of the thinking-off baselines (the user
chose this route on 1 December 2026, after first asking for a direct one that had no key). The tool loop, sandbox and
tool prompt are the REPL control's (repl_control/scripts/run_repl.py), imported without editing.
"""

import argparse
import copy
import datetime as dt
import hashlib
import json
import os
import queue
import random
import re
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO / "repl_control" / "scripts"))
sys.path.insert(0, str(REPO / "scripts"))
import run_repl  # noqa: E402
from run_openrouter import URL, call_with_deadline, load_key  # noqa: E402

PAIRS_PATH, CHECK_PATH = run_repl.PAIRS_PATH, run_repl.CHECK_PATH
RESULTS = ROOT / "results"
PROVIDER = "crusoe"
MODEL_ID = "google/gemma-4-31b-it"
THINKING = {"reasoning": {"enabled": True}}
TRACE_FIELDS = ("reasoning", "reasoning_content", "thinking")     # whichever comes back is saved; it and reasoning_details are passed back between tool calls
MAX_TOKENS = 16384
TEMPERATURE, SEED = 0.0, 0
CAP_USD = 0.60
WORKERS = 3
SHUFFLE_SEED = 20261212
CONDITIONS = ["no_tool_physics_thinking", "python_physics_baseline_thinking"]
INLINE = re.compile(r"<\|channel>thought\s*(.*?)<channel\|>", re.S)
LOCK = threading.Lock()


def trace_of(message):
    """(field name, trace text) for one assistant message. Handles a trace left inline in the content."""
    for f in TRACE_FIELDS:
        if isinstance(message.get(f), str) and message[f].strip():
            return f, message[f]
    hits = INLINE.findall(message.get("content") or "")
    return ("inline <|channel>thought", "\n".join(hits)) if any(h.strip() for h in hits) else ("", "")


def spent(out):
    p = out / "requests.jsonl"
    with LOCK:
        return sum(json.loads(l)["cost"] for l in open(p, encoding="utf-8")) if p.exists() else 0.0


class Caller:
    """Turns the REPL harness's request into a thinking request to the same provider, and keeps each thought with its tool call."""

    def __init__(self, out, episode_id, send=call_with_deadline):
        self.out, self.episode_id, self.send, self.replies = out, episode_id, send, []

    def body(self, payload):
        messages, k = copy.deepcopy(payload["messages"]), 0
        for m in messages:
            if m["role"] == "assistant":
                field, text = trace_of(self.replies[k])
                if field in TRACE_FIELDS:
                    m[field] = text
                if self.replies[k].get("reasoning_details"):
                    m["reasoning_details"] = self.replies[k]["reasoning_details"]
                k += 1
        b = {"model": MODEL_ID, "messages": messages, "temperature": TEMPERATURE, "seed": SEED, "max_tokens": MAX_TOKENS, "usage": {"include": True},
             "provider": {"order": [PROVIDER], "allow_fallbacks": False, "require_parameters": True}, **THINKING}
        if payload.get("tools"):
            b.update(tools=payload["tools"], tool_choice="auto")
        return b

    def __call__(self, payload, key):
        if spent(self.out) > CAP_USD:
            raise RuntimeError("HTTP 402: local spending cap reached")
        b = self.body(payload)
        data = self.send(b, key)
        self.replies.append(data["choices"][0].get("message", {}))
        with LOCK, open(self.out / "requests.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"episode_id": self.episode_id, "turn": len(self.replies), "url": URL, "response_id": data.get("id", ""), "provider": data.get("provider", ""), "cost": float((data.get("usage") or {}).get("cost") or 0), "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                "request_sha256": hashlib.sha256(json.dumps(b, sort_keys=True).encode()).hexdigest(), "body": b}) + "\n")
        return data


def prompt_for(item, condition):
    text = run_repl.user_text(item["physics_prompt"])
    return text + run_repl.TOOL_INSTRUCTION if condition.startswith("python") else text


def run_episode(item, condition, key, out, send=call_with_deadline):
    eid = f"{item['item_id']}|{condition}"
    caller, t0 = Caller(out, eid, send), time.time()
    if condition.startswith("python"):
        ep = run_repl.run_episode(item, "physics", key, caller)
        ep = {k: v for k, v in ep.items() if k != "models_served"}
    else:
        data = caller({"messages": [{"role": "user", "content": prompt_for(item, condition)}]}, key)
        c, u = data["choices"][0], data.get("usage") or {}
        ep = {"final": c.get("message", {}).get("content") or "", "done_reason": c.get("finish_reason", ""), "n_turns": 1, "n_tool_calls": 0, "merged_calls": 0, "snippets": [], "raw": [data], "providers": [data.get("provider", "")], "cost_usd": u.get("cost", 0) or 0, "seconds": round(time.time() - t0, 1),
              "messages": [{"role": "user", "content": prompt_for(item, condition)}, {"role": "assistant", "content": c.get("message", {}).get("content") or ""}],
              "prompt_tokens": u.get("prompt_tokens", 0) or 0, "output_tokens": u.get("completion_tokens", 0) or 0, "reasoning_tokens": (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0) or 0}
    traces = [dict(zip(("field", "text"), trace_of(m))) for m in caller.replies]
    ep["final"] = INLINE.sub("", ep["final"]).strip() if INLINE.search(ep["final"]) else ep["final"]
    return {"episode_id": eid, "condition": condition, "item_id": item["item_id"], "law_type": item["law_type"], "alpha": item["alpha"], "x_target": item["x_target"], "y_target": item["y_target"], "y_linear": item["y_linear"],
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "traces": traces, "trace_chars": sum(len(t["text"]) for t in traces), **ep}


def tasks():
    items = [json.loads(l) for l in open(PAIRS_PATH, encoding="utf-8")]
    test = [it for it in items if it["split"] == "test" and it["law_type"] in ("slight", "real")]
    out = [(it, c) for it in test for c in CONDITIONS]
    random.Random(SHUFFLE_SEED).shuffle(out)
    return out


def smoke_verdict(eps):
    """Does the endpoint think, and does the tool loop survive it? Every reason for a failure is listed."""
    why = []
    for e in eps:
        n = e["condition"]
        if not all(t["text"].strip() for t in e["traces"][:1]):
            why.append(f"{n}: no thinking trace in the first reply, so the parameter was ignored or unsupported")
        if e["providers"] != ["Crusoe"]:
            why.append(f"{n}: served by {e['providers']}, not Crusoe")
        if e["done_reason"] == "length" or any(t["choices"][0].get("finish_reason") == "length" for t in e["raw"]):
            why.append(f"{n}: hit the {MAX_TOKENS}-token limit")
        if not re.search(r"answer\W{0,6}\s*[-\d]", e["final"], re.I):
            why.append(f"{n}: no 'Answer: <number>' in the final reply")
        if n.startswith("python") and not any(s.get("executed") for s in e["snippets"]):
            why.append(f"{n}: run_python was never executed")
    return {"pass": not why, "reasons": why, "parameter": THINKING, "max_tokens": MAX_TOKENS, "url": URL, "provider": sorted({p for e in eps for p in e["providers"]}), "model": MODEL_ID, "trace_fields": sorted({t["field"] for e in eps for t in e["traces"] if t["field"]}),
            "usage": [(e["raw"][-1].get("usage") or {}) for e in eps], "trace_chars": [e["trace_chars"] for e in eps], "tool_calls": [e["n_tool_calls"] for e in eps]}


def smoke(key, send=call_with_deadline, out=None):
    out = out or RESULTS / "smoke"
    out.mkdir(parents=True, exist_ok=True)
    item = next(it for it in map(json.loads, open(CHECK_PATH, encoding="utf-8")) if it["split"] == "test" and it["law_type"] == "slight")
    eps = []
    for c in CONDITIONS:
        try:
            eps.append(run_episode(item, c, key, out, send))
        except RuntimeError as error:
            v = {"pass": False, "reasons": [f"{c}: request refused: {error}"], "parameter": THINKING, "url": URL, "model": MODEL_ID}
            break
        with open(out / "episodes.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(eps[-1]) + "\n")
    else:
        v = smoke_verdict(eps)
    (out / "smoke.json").write_text(json.dumps(v, indent=1), encoding="utf-8")
    return v


def registered():
    """The plan must exist with fingerprints that match, and the smoke test must have passed."""
    plan = ROOT / "PLAN.md"
    if not plan.exists() or "Registered:" not in plan.read_text(encoding="utf-8"):
        return "PLAN.md is not registered"
    for f, h in re.findall(r"- `([^`]+)`: `([0-9a-f]{64})`", plan.read_text(encoding="utf-8")):
        if hashlib.sha256((REPO / f).read_bytes()).hexdigest() != h:
            return f"{f} differs from its registered fingerprint"
    s = RESULTS / "smoke" / "smoke.json"
    if not s.exists() or not json.loads(s.read_text(encoding="utf-8"))["pass"]:
        return "the smoke test has not passed"
    return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if os.environ.get("GEMMA_BASE_URL"):
        sys.exit("GEMMA_BASE_URL is set; unset it so calls go to Crusoe")
    if a.dry_run:
        it, c = tasks()[0]
        print(len(tasks()), "episodes;", json.dumps(Caller(RESULTS, "x").body({"messages": [{"role": "user", "content": prompt_for(it, c)}], "tools": [run_repl.TOOL] if c.startswith("python") else None}), indent=1)[:1500])
        return
    if a.smoke:
        v = smoke(load_key())
        print(json.dumps(v, indent=1))
        sys.exit(0 if v["pass"] else 3)
    why = registered()
    if why:
        sys.exit(f"not running: {why}")
    path, key = RESULTS / "episodes.jsonl", load_key()
    done = {json.loads(l)["episode_id"] for l in open(path, encoding="utf-8")} if path.exists() else set()
    q, fatal = queue.Queue(), []
    for it, c in tasks():
        if f"{it['item_id']}|{c}" not in done:
            q.put((it, c))
    print(q.qsize(), "episodes to run", flush=True)

    def worker():
        while not fatal:
            try:
                it, c = q.get_nowait()
            except queue.Empty:
                return
            try:
                ep = run_episode(it, c, key, RESULTS)
            except Exception as error:
                print("error", it["item_id"], c, str(error)[:200], flush=True)
                if any(k in str(error) for k in ("HTTP 400", "HTTP 401", "HTTP 402", "HTTP 403", "HTTP 404")):
                    fatal.append(str(error))
                continue
            with LOCK:
                with open(path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(ep) + "\n")
                with open(RESULTS / "snippets.jsonl", "a", encoding="utf-8") as f:
                    for k, s in enumerate(ep["snippets"], 1):
                        f.write(json.dumps({"episode_id": ep["episode_id"], "call": k, **s}) + "\n")
                print(ep["episode_id"], ep["seconds"], "s", ep["n_tool_calls"], "calls", ep["reasoning_tokens"] or ep["trace_chars"], "thinking", ep["done_reason"], flush=True)

    th = [threading.Thread(target=worker, daemon=True) for _ in range(WORKERS)]
    [t.start() for t in th]
    [t.join() for t in th]
    n = sum(1 for _ in open(path, encoding="utf-8")) if path.exists() else 0
    print(n, "of 64 logged", flush=True)
    sys.exit(0 if n == 64 else 2)


if __name__ == "__main__":
    main()
