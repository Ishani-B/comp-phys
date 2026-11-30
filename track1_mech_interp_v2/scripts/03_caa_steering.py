import json
import os
import random
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

SEED = 42
MODEL_ID = "google/gemma-4-31b-it"
MODEL_REVISION = "842da3794eaa0b77d5f08bae87a17459d91ff475"
DTYPE = torch.bfloat16
DEVICE_MAP = "auto"
ROOT = Path(__file__).resolve().parent.parent
PAIRS_PATH = ROOT / "data" / "pairs_springs.jsonl"
CONTROLS_PATH = ROOT / "data" / "controls_orbits.jsonl"
EXACT_PATH = ROOT / "results" / "phase2_exact_patching.json"
REQUIRED_PATHS = [
    ROOT / "results" / "phase1_probing_metrics.csv",
    ROOT / "results" / "phase2_prefix_validation.json",
    ROOT / "results" / "phase2_attribution_scores.npz",
    EXACT_PATH,
]
SWEEP_PATH = ROOT / "results" / "phase3_steering_sweep.csv"
GENERATIONS_PATH = ROOT / "results" / "phase3_generations.jsonl"
RUN_LOG = ROOT / "logs" / "run.log"
HALT_REPORT = ROOT / "logs" / "halt_report.md"
BASELINE_LAMBDA = 0.0
SWEEP_LAMBDAS = [0.5, 1.0, 1.5, 2.0]
LAMBDAS = [BASELINE_LAMBDA] + SWEEP_LAMBDAS
MAX_NEW_TOKENS = 4096
TOLERANCE = 0.05
BATCH_SIZE = 8
MIN_GAIN = 0.20
MIN_CONTROL_ACCURACY = 0.90
ANSWER_PATTERN = re.compile(r"Answer:\s*[\*\$\s~≈=]*(-?\d[\d,]*(?:\.\d+)?)", re.IGNORECASE)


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
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} phase3 {message}"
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


def with_first(output, tensor):
    return (tensor,) + tuple(output[1:]) if isinstance(output, tuple) else tensor


def peak_memory():
    if not torch.cuda.is_available():
        return 0
    return sum(torch.cuda.max_memory_allocated(i) for i in range(torch.cuda.device_count()))


def parse_answer(text):
    matches = ANSWER_PATTERN.findall(text)
    return float(matches[-1].replace(",", "")) if matches else None


def within(value, reference):
    return value is not None and abs(value - reference) / abs(reference) <= TOLERANCE


@torch.no_grad()
def steering_vectors(model, tokenizer, items, layer_ids):
    layers = decoder_layers(model)
    device = model.get_input_embeddings().weight.device
    sums = {i: {"physics": 0.0, "neutral": 0.0} for i in layer_ids}
    captured = {}
    hooks = [
        layers[i].register_forward_hook(
            lambda m, a, o, i=i: captured.__setitem__(i, first_tensor(o)[0, -1].detach().float().cpu())
        )
        for i in layer_ids
    ]
    for it in items:
        for wording in ("physics", "neutral"):
            ids = tokenizer(it[f"{wording}_prompt"], add_special_tokens=False, return_tensors="pt").to(device)
            model(**ids, use_cache=False, logits_to_keep=1)
            for i in layer_ids:
                sums[i][wording] = sums[i][wording] + captured[i]
    for hook in hooks:
        hook.remove()
    vectors, norms, resid_norms = {}, {}, {}
    for i in layer_ids:
        diff = (sums[i]["physics"] - sums[i]["neutral"]) / len(items)
        norms[i] = float(diff.norm())
        resid_norms[i] = float((sums[i]["physics"] / len(items)).norm())
        vectors[i] = diff
    return vectors, norms, resid_norms


def add_steering(model, vectors, strength):
    layers = decoder_layers(model)
    hooks = []
    for i, vector in vectors.items():
        def hook(module, args, output, vector=vector):
            tensor = first_tensor(output)
            return with_first(output, tensor - strength * vector.to(tensor.device, tensor.dtype))

        hooks.append(layers[i].register_forward_hook(hook))
    return hooks


@torch.no_grad()
def generate_all(model, tokenizer, prompts):
    device = model.get_input_embeddings().weight.device
    eos = model.generation_config.eos_token_id
    eos = set(eos if isinstance(eos, list) else [eos])
    texts, counts = [], []
    for start in range(0, len(prompts), BATCH_SIZE):
        batch = tokenizer(
            prompts[start:start + BATCH_SIZE], add_special_tokens=False, return_tensors="pt", padding=True, padding_side="left"
        ).to(device)
        out = model.generate(
            input_ids=batch["input_ids"],
            attention_mask=batch["attention_mask"],
            do_sample=False,
            max_new_tokens=MAX_NEW_TOKENS,
            temperature=None,
            top_p=None,
            top_k=None,
        )
        for sequence in out:
            new = sequence[batch["input_ids"].shape[1]:].tolist()
            end = next((k for k, t in enumerate(new) if t in eos), len(new))
            texts.append(tokenizer.decode(new[:end], skip_special_tokens=True))
            counts.append(end)
    return texts, counts


def main():
    set_seed()
    log("start")
    missing = [str(p) for p in REQUIRED_PATHS if not p.exists() or p.stat().st_size == 0]
    if missing:
        halt("Phase 1 or Phase 2 output missing", {"missing": missing})
    layer_ids = json.loads(EXACT_PATH.read_text(encoding="utf-8"))["top3_resid_layers"]
    items = [json.loads(line) for line in open(PAIRS_PATH, encoding="utf-8")]
    orbits = [json.loads(line) for line in open(CONTROLS_PATH, encoding="utf-8")]
    train = [it for it in items if it["law_type"] == "slight" and it["split"] == "train"]
    sets = {
        "target_slight_springs": [it for it in items if it["law_type"] == "slight" and it["split"] == "test"],
        "control_real_springs": [it for it in items if it["law_type"] == "real" and it["split"] == "test"],
        "control_real_orbits": orbits,
    }
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    rows = []
    GENERATIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    generations = open(GENERATIONS_PATH, "w", encoding="utf-8")
    try:
        model = AutoModelForCausalLM.from_pretrained(MODEL_ID, revision=MODEL_REVISION, dtype=DTYPE, device_map=DEVICE_MAP)
        model.eval()
        vectors, norms, resid_norms = steering_vectors(model, tokenizer, train, layer_ids)
        log(f"layers={layer_ids} diff_norms={json.dumps(norms)} mean_physics_norms={json.dumps(resid_norms)}")
        for strength in LAMBDAS:
            hooks = add_steering(model, vectors, strength)
            for name, members in sets.items():
                texts, counts = generate_all(model, tokenizer, [it["physics_prompt"] for it in members])
                flags = defaultdict(list)
                for it, text, count in zip(members, texts, counts):
                    value = parse_answer(text)
                    record = {
                        "lambda": strength,
                        "set": name,
                        "item_id": it["item_id"],
                        "alpha": it["alpha"],
                        "y_target": it["y_target"],
                        "y_linear": it["y_linear"],
                        "y_pred": value,
                        "followed_data": within(value, it["y_target"]),
                        "linear_collapse": within(value, it["y_linear"]) if name != "control_real_orbits" else None,
                        "parse_fail": value is None,
                        "n_new_tokens": count,
                        "hit_token_limit": count >= MAX_NEW_TOKENS,
                        "generation": text,
                    }
                    generations.write(json.dumps(record) + "\n")
                    for key in ("followed_data", "linear_collapse", "parse_fail", "hit_token_limit"):
                        flags[key].append(record[key])
                rows.append(
                    {
                        "lambda": strength,
                        "set": name,
                        "n": len(members),
                        "followed_data": float(np.mean(flags["followed_data"])),
                        "linear_collapse": float(np.mean(flags["linear_collapse"])) if name != "control_real_orbits" else None,
                        "parse_fail": float(np.mean(flags["parse_fail"])),
                        "hit_token_limit": float(np.mean(flags["hit_token_limit"])),
                    }
                )
                generations.flush()
                os.fsync(generations.fileno())
                pd.DataFrame(rows).to_csv(SWEEP_PATH, index=False)
                sync(SWEEP_PATH)
                log(f"lambda={strength} {json.dumps(rows[-1])}")
            for hook in hooks:
                hook.remove()
    except torch.OutOfMemoryError as error:
        halt("Out of memory in Phase 3", {"error": str(error)[:2000]})
    table = pd.DataFrame(rows)
    accuracy = table.pivot(index="lambda", columns="set", values="followed_data")
    baseline = accuracy.loc[BASELINE_LAMBDA, "target_slight_springs"]
    valid = {
        strength: bool(
            strength > 0
            and accuracy.loc[strength, "target_slight_springs"] - baseline >= MIN_GAIN - 1e-9
            and accuracy.loc[strength, "control_real_springs"] >= MIN_CONTROL_ACCURACY
            and accuracy.loc[strength, "control_real_orbits"] >= MIN_CONTROL_ACCURACY
        )
        for strength in LAMBDAS
    }
    table["valid_intervention"] = table["lambda"].map(valid)
    SWEEP_PATH.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(SWEEP_PATH, index=False)
    sync(SWEEP_PATH)
    generations.close()
    log(f"end valid_lambdas={[s for s, ok in valid.items() if ok]} accuracy={accuracy.to_json()} gpu_peak_bytes={peak_memory()}")


if __name__ == "__main__":
    main()
