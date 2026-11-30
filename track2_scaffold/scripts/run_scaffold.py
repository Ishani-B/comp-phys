import argparse
import datetime as dt
import json
import queue
import random
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
REPL = REPO / "repl_control" / "scripts"
PAIRS_PATH = REPO / "track1_mech_interp_v2" / "data" / "pairs_springs.jsonl"
CHECK_PATH = REPO / "track1_mech_interp_v2" / "sanity_check" / "pilot2_x500" / "data" / "pairs_springs.jsonl"
RESULTS = ROOT / "results"
WORKERS = 3
SHUFFLE_SEED = 20261203
SCAFFOLDS = {
    "A": "\n\nBefore you give your final answer, your Python script must compute and print the residual (or percent error) at every data point.",
    "B": "\n\nBefore you choose a model and give your final answer, your Python script must fit at least two distinct candidate functional forms and compare their residuals.",
}

sys.path.insert(0, str(REPL))
sys.path.insert(0, str(REPO / "scripts"))
import run_repl
from run_openrouter import load_key

BASE_PROMPT = run_repl.build_prompt


def build_prompt(item, tag):
    return BASE_PROMPT(item, "physics") + SCAFFOLDS[tag]


run_repl.build_prompt = build_prompt


def tasks_from(path, check):
    items = [json.loads(l) for l in open(path, encoding="utf-8")]
    test = [it for it in items if it["split"] == "test" and it["law_type"] in ("slight", "real")]
    if check:
        test = [it for it in test if it["law_type"] == "slight"][:1]
    tasks = [(it, tag) for it in test for tag in SCAFFOLDS]
    random.Random(SHUFFLE_SEED).shuffle(tasks)
    return tasks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    out = RESULTS / "mechanics_check" if args.check else RESULTS
    out.mkdir(parents=True, exist_ok=True)
    tasks = tasks_from(CHECK_PATH if args.check else PAIRS_PATH, args.check)
    epath, spath = out / "episodes.jsonl", out / "snippets.jsonl"
    done = {(r["item_id"], r["scaffold"]) for r in map(json.loads, open(epath, encoding="utf-8"))} if epath.exists() else set()
    todo = [t for t in tasks if (t[0]["item_id"], t[1]) not in done]
    print(f"{len(tasks)} episodes planned, {len(todo)} to run", flush=True)
    if args.dry_run:
        for tag in SCAFFOLDS:
            print(f"--- {tag}\n" + build_prompt(todo[0][0], tag))
        return
    key, lock, q, fatal = load_key(), threading.Lock(), queue.Queue(), []
    for t in todo:
        q.put(t)

    def worker():
        while not fatal:
            try:
                it, tag = q.get_nowait()
            except queue.Empty:
                return
            try:
                ep = run_repl.run_episode(it, tag, key)
            except Exception as error:
                msg = str(error)
                print("error", it["item_id"], tag, msg[:160], flush=True)
                if any(c in msg for c in ("HTTP 401", "HTTP 402", "HTTP 403", "HTTP 404")):
                    fatal.append(msg)
                continue
            eid = f"{it['item_id']}|{tag}"
            row = {"episode_id": eid, "item_id": it["item_id"], "law_type": it["law_type"], "alpha": it["alpha"], "wording": "physics", "scaffold": tag, "y_target": it["y_target"], "y_linear": it["y_linear"],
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
