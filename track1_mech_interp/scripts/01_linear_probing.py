import json
import os
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import r2_score, roc_auc_score
from transformers import AutoModelForCausalLM, AutoTokenizer

SEED = 42
MODEL_ID = "google/gemma-4-31b-it"
MODEL_REVISION = "842da3794eaa0b77d5f08bae87a17459d91ff475"
DTYPE = torch.bfloat16
DEVICE_MAP = "auto"
ROOT = Path(__file__).resolve().parent.parent
PAIRS_PATH = ROOT / "data" / "pairs_springs.jsonl"
PHASE0_REPORT = ROOT / "results" / "phase0_alignment_report.json"
METRICS_PATH = ROOT / "results" / "phase1_probing_metrics.csv"
RUN_LOG = ROOT / "logs" / "run.log"
HALT_REPORT = ROOT / "logs" / "halt_report.md"
WORDINGS = ["physics", "neutral"]
TRANSFERS = [("neutral", "neutral"), ("physics", "physics"), ("neutral", "physics"), ("physics", "neutral")]
RIDGE_ALPHA = 10.0
LOGISTIC_C = 0.1
LOGISTIC_MAX_ITER = 1000
NONLINEAR_EPS = 1e-3


def set_seed():
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)


def sync(path):
    with open(path, "rb") as handle:
        os.fsync(handle.fileno())


def log(message):
    RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} phase1 {message}"
    with open(RUN_LOG, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")
    print(line, flush=True)


def halt(gate, details):
    HALT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    HALT_REPORT.write_text(
        f"# Halt report\n\nGate: {gate}\n\n```json\n{json.dumps(details, indent=2)}\n```\n", encoding="utf-8"
    )
    log(f"HALT {gate}")
    sys.exit(1)


def decoder_layers(model):
    inner = model.model
    return inner.layers if hasattr(inner, "layers") else inner.language_model.layers


def first_tensor(output):
    return output[0] if isinstance(output, tuple) else output


def peak_memory():
    if not torch.cuda.is_available():
        return 0
    return sum(torch.cuda.max_memory_allocated(i) for i in range(torch.cuda.device_count()))


@torch.no_grad()
def final_token_states(model, tokenizer, prompts):
    layers = decoder_layers(model)
    captured = {}
    hooks = [
        layer.register_forward_hook(
            lambda module, args, output, i=i: captured.__setitem__(i, first_tensor(output)[0, -1].detach().float().cpu())
        )
        for i, layer in enumerate(layers)
    ]
    device = model.get_input_embeddings().weight.device
    out = []
    for prompt in prompts:
        ids = tokenizer(prompt, add_special_tokens=False, return_tensors="pt").to(device)
        model(**ids, use_cache=False, logits_to_keep=1)
        out.append(torch.stack([captured[i] for i in range(len(layers))]).numpy())
    for hook in hooks:
        hook.remove()
    return np.stack(out)


def main():
    set_seed()
    log("start")
    if not json.loads(PHASE0_REPORT.read_text(encoding="utf-8"))["gate_passed"]:
        halt("Phase 0 gate not passed", {})
    items = [json.loads(line) for line in open(PAIRS_PATH, encoding="utf-8")]
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    try:
        model = AutoModelForCausalLM.from_pretrained(MODEL_ID, revision=MODEL_REVISION, dtype=DTYPE, device_map=DEVICE_MAP)
        model.eval()
        states = {w: final_token_states(model, tokenizer, [it[f"{w}_prompt"] for it in items]) for w in WORDINGS}
    except torch.OutOfMemoryError as error:
        halt("Out of memory in Phase 1", {"error": str(error)[:2000]})
    if not all(np.isfinite(s).all() for s in states.values()):
        halt("Non-finite activations in Phase 1", {})

    alpha = np.array([it["alpha"] for it in items])
    nonlinear = (np.abs(alpha - 1.0) > NONLINEAR_EPS).astype(int)
    train = np.array([it["split"] == "train" for it in items])
    test = ~train
    rows = []
    for layer in range(states["physics"].shape[1]):
        row = {"layer": layer}
        for wording in WORDINGS:
            row[f"mean_norm_{wording}"] = float(np.linalg.norm(states[wording][:, layer], axis=1).mean())
        ridge = {w: Ridge(alpha=RIDGE_ALPHA).fit(states[w][train, layer], alpha[train]) for w in WORDINGS}
        logistic = {
            w: LogisticRegression(C=LOGISTIC_C, max_iter=LOGISTIC_MAX_ITER, random_state=SEED).fit(
                states[w][train, layer], nonlinear[train]
            )
            for w in WORDINGS
        }
        for source, target in TRANSFERS:
            x = states[target][test, layer]
            row[f"r2_{source}_to_{target}"] = float(r2_score(alpha[test], ridge[source].predict(x)))
            row[f"auroc_{source}_to_{target}"] = float(roc_auc_score(nonlinear[test], logistic[source].decision_function(x)))
        rows.append(row)
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame(rows)
    table.to_csv(METRICS_PATH, index=False)
    sync(METRICS_PATH)
    best = {c: f"{table[c].max():.4f}@{int(table[c].idxmax())}" for c in table.columns if c.startswith(("r2_", "auroc_"))}
    log(f"end layers={len(rows)} best={json.dumps(best)} gpu_peak_bytes={peak_memory()}")


if __name__ == "__main__":
    main()
