"""Rent one GPU on Vast.ai and serve Gemma 4 31B at 16-bit for the confirmatory run (PLAN.md, Amendment 3).

    python3 scripts/vast_gemma.py offers              # list machines and estimated cost; spends nothing
    python3 scripts/vast_gemma.py balance             # show the Vast account's credit
    python3 scripts/vast_gemma.py rent OFFER_ID --yes # starts billing
    python3 scripts/vast_gemma.py status              # machine state and whether Gemma is ready
    python3 scripts/vast_gemma.py logs                # last lines of the model server's log
    python3 scripts/vast_gemma.py tunnel              # private connection to the server (keep running)
    python3 scripts/vast_gemma.py watchdog --hours 5  # destroys the machine after this long, as a safety net
    python3 scripts/vast_gemma.py destroy             # stops billing and deletes the machine

Needs VAST_API_KEY in .env. That key stays on this computer and is never sent to the rented machine.
The model server listens only inside the machine and is reached through an encrypted SSH tunnel.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://console.vast.ai/api/v0"
STATE = os.path.expanduser(os.environ.get("VAST_STATE_DIR", "~/.cache/comp-phys-vast"))
SSH_KEY = os.path.join(STATE, "id_ed25519")
INSTANCE = os.path.join(STATE, "instance.json")
MACHINE_RECORD = os.path.join(ROOT, "results", "confirmatory", "vast_machine.json")

IMAGE = "vllm/vllm-openai:v0.32.0"
MODEL = "google/gemma-4-31B-it"
REVISION = "842da3794eaa0b77d5f08bae87a17459d91ff475"
DISK_GB = 120
DOWNLOAD_GB = 75
LOCAL_PORT = 8010
SERVE_ARGS = ["--revision", REVISION, "--dtype", "bfloat16", "--host", "127.0.0.1", "--port", "8000",
              "--max-model-len", "32768", "--gpu-memory-utilization", "0.90", "--generation-config", "vllm",
              "--enable-auto-tool-choice", "--tool-call-parser", "gemma4", "--seed", "0"]


def onstart_script():
    return ("export HF_HOME=/workspace/hf; mkdir -p /workspace/hf; "
            f"nohup vllm serve {MODEL} {' '.join(SERVE_ARGS)} > /workspace/vllm.log 2>&1 &")


def offer_query():
    return {"gpu_ram": {"gte": 90000}, "num_gpus": {"eq": 1}, "rentable": {"eq": True}, "verified": {"eq": True},
            "reliability2": {"gte": 0.98}, "disk_space": {"gte": DISK_GB}, "inet_down": {"gte": 500},
            "direct_port_count": {"gte": 1}, "cuda_max_good": {"gte": 12.8}, "order": [["dph_total", "asc"]],
            "limit": 60, "type": "on-demand"}


def estimate(offer, hours):
    """Dollars for this many hours: GPU, disk, and downloading the model once."""
    gpu = float(offer.get("dph_base") or offer.get("dph_total") or 0)
    disk = float(offer.get("storage_cost") or 0) * DISK_GB / 730
    return hours * (gpu + disk) + DOWNLOAD_GB * float(offer.get("inet_down_cost") or 0)


def load_key():
    key = os.environ.get("VAST_API_KEY")
    path = os.path.join(ROOT, ".env")
    if not key and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("VAST_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip("'\"")
    if not key:
        sys.exit("No VAST_API_KEY found. Add a line VAST_API_KEY=... to .env.")
    return key


def api(method, path, body=None, key=None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode()
    except urllib.error.HTTPError as e:
        sys.exit(f"Vast API error {e.code} on {method} {path.split('?')[0]}: {e.read().decode(errors='replace')[:300]}")
    return json.loads(text) if text else {}


def saved_instance():
    if not os.path.exists(INSTANCE):
        sys.exit("No rented machine on record.")
    with open(INSTANCE, encoding="utf-8") as f:
        return json.load(f)


def show(key, iid):
    got = api("GET", f"/instances/{iid}/", key=key)
    inst = got.get("instances", got)
    return inst[0] if isinstance(inst, list) and inst else inst


def ssh_base(inst):
    return ["ssh", "-i", SSH_KEY, "-p", str(inst["ssh_port"]), "-o", "StrictHostKeyChecking=accept-new",
            "-o", f"UserKnownHostsFile={os.path.join(STATE, 'known_hosts')}", "-o", "ServerAliveInterval=30",
            "-o", "ServerAliveCountMax=6", "-o", "ExitOnForwardFailure=yes", f"root@{inst['ssh_host']}"]


def cmd_offers(args):
    q = urllib.parse.quote(json.dumps(offer_query()))
    offers = [o for o in api("GET", f"/bundles/?q={q}").get("offers", []) if not str(o.get("gpu_name")).startswith("GB10")]  # GB10 is too slow
    offers.sort(key=lambda o: estimate(o, args.hours))
    print(f"{'offer':>10}  {'gpu':20} {'GB':>3} {'$/hr':>5} {'est $':>6} {'Mbps':>5} {'reliab':>6}  where   (estimate for {args.hours:g} hours)")
    for o in offers[:args.top]:
        print(f"{o['id']:>10}  {o['gpu_name'][:20]:20} {round(o['gpu_ram'] / 1024):>3} {o['dph_total']:>5.2f} {estimate(o, args.hours):>6.2f} "
              f"{o.get('inet_down', 0):>5.0f} {o.get('reliability2', 0):>6.3f}  {o.get('geolocation')}")


def cmd_balance(args):
    u = api("GET", "/users/current/", key=load_key())
    print(f"Vast credit: ${float(u.get('credit') or 0):.2f} | account balance field: ${float(u.get('balance') or 0):.2f}")


def cmd_rent(args):
    if not args.yes:
        sys.exit("Renting starts billing. Rerun with --yes to confirm.")
    if os.path.exists(INSTANCE):
        sys.exit("A machine is already on record. Run destroy first.")
    key = load_key()
    os.makedirs(STATE, mode=0o700, exist_ok=True)
    if not os.path.exists(SSH_KEY):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "comp-phys-vast", "-f", SSH_KEY], check=True)
    got = api("PUT", f"/asks/{args.offer}/", {"image": IMAGE, "disk": DISK_GB, "runtype": "ssh_direct", "label": "comp-phys-gemma",
                                              "onstart": onstart_script(), "cancel_unavail": True}, key=key)
    iid = got.get("new_contract")
    if not iid:
        sys.exit(f"Rental did not start: {str(got)[:300]}")
    with open(INSTANCE, "w", encoding="utf-8") as f:
        json.dump({"id": iid, "offer": args.offer, "rented_at": time.time()}, f)
    with open(SSH_KEY + ".pub", encoding="utf-8") as f:
        api("POST", f"/instances/{iid}/ssh/", {"ssh_key": f.read().strip()}, key=key)
    print(f"Rented machine {iid}. Billing has started. Run destroy when finished.")


def cmd_status(args):
    key = load_key()
    saved = saved_instance()
    inst = show(key, saved["id"])
    hrs = (time.time() - saved["rented_at"]) / 3600
    print(f"machine {saved['id']}: {inst.get('actual_status')} | {inst.get('gpu_name')} | ${float(inst.get('dph_total') or 0):.2f}/hr | rented {hrs:.2f} h")
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{LOCAL_PORT}/v1/models", timeout=5) as r:
            print("Gemma server: ready,", [m["id"] for m in json.load(r)["data"]])
    except Exception:
        print("Gemma server: not reachable through the tunnel yet")


def cmd_logs(args):
    inst = show(load_key(), saved_instance()["id"])
    subprocess.run(ssh_base(inst) + [f"tail -n {args.lines} /workspace/vllm.log; nvidia-smi --query-gpu=name,memory.used,memory.total,driver_version --format=csv,noheader"])


def cmd_tunnel(args):
    inst = show(load_key(), saved_instance()["id"])
    os.execvp("ssh", ssh_base(inst)[:1] + ["-N", "-L", f"{LOCAL_PORT}:127.0.0.1:8000"] + ssh_base(inst)[1:])


def cmd_record(args):
    """Save what ran, without addresses or keys, for the study's records."""
    inst = show(load_key(), saved_instance()["id"])
    rec = {"gpu": inst.get("gpu_name"), "gpu_ram_mb": inst.get("gpu_ram"), "cuda": inst.get("cuda_max_good"), "driver": inst.get("driver_version"),
           "image": IMAGE, "model": MODEL, "revision": REVISION, "serve_args": SERVE_ARGS, "region": inst.get("geolocation"),
           "price_per_hour": inst.get("dph_total")}
    os.makedirs(os.path.dirname(MACHINE_RECORD), exist_ok=True)
    with open(MACHINE_RECORD, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1)
    print("recorded", {k: rec[k] for k in ("gpu", "driver", "image")})


def destroy():
    key = load_key()
    saved = saved_instance()
    api("DELETE", f"/instances/{saved['id']}/", key=key)
    time.sleep(3)
    os.remove(INSTANCE)
    print(f"Destroyed machine {saved['id']}. Billing has stopped.")


def cmd_destroy(args):
    destroy()


def cmd_watchdog(args):
    saved = saved_instance()
    deadline = saved["rented_at"] + args.hours * 3600
    while time.time() < deadline:
        time.sleep(30)
        if not os.path.exists(INSTANCE):
            print("Machine already destroyed; watchdog done.")
            return
    print(f"{args.hours} hours reached: destroying the machine.")
    destroy()


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("offers"); p.add_argument("--hours", type=float, default=3); p.add_argument("--top", type=int, default=10); p.set_defaults(fn=cmd_offers)
    sub.add_parser("balance").set_defaults(fn=cmd_balance)
    p = sub.add_parser("rent"); p.add_argument("offer", type=int); p.add_argument("--yes", action="store_true"); p.set_defaults(fn=cmd_rent)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    p = sub.add_parser("logs"); p.add_argument("--lines", type=int, default=25); p.set_defaults(fn=cmd_logs)
    sub.add_parser("tunnel").set_defaults(fn=cmd_tunnel)
    sub.add_parser("record").set_defaults(fn=cmd_record)
    p = sub.add_parser("watchdog"); p.add_argument("--hours", type=float, required=True); p.set_defaults(fn=cmd_watchdog)
    sub.add_parser("destroy").set_defaults(fn=cmd_destroy)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
