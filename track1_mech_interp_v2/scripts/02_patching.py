import json
import os
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from scipy.stats import pointbiserialr
from transformers import AutoModelForCausalLM, AutoTokenizer

SEED = 42
MODEL_ID = "google/gemma-4-31b-it"
MODEL_REVISION = "842da3794eaa0b77d5f08bae87a17459d91ff475"
DTYPE = torch.bfloat16
DEVICE_MAP = "auto"
ROOT = Path(__file__).resolve().parent.parent
PAIRS_PATH = ROOT / "data" / "pairs_springs.jsonl"
PHASE1_METRICS = ROOT / "results" / "phase1_probing_metrics.csv"
VALIDATION_PATH = ROOT / "results" / "phase2_prefix_validation.json"
ATTRIBUTION_PATH = ROOT / "results" / "phase2_attribution_scores.npz"
EXACT_PATH = ROOT / "results" / "phase2_exact_patching.json"
RUN_LOG = ROOT / "logs" / "run.log"
HALT_REPORT = ROOT / "logs" / "halt_report.md"
WORD_POSITIVE = " nonlinear"
WORD_NEGATIVE = " linear"
MAX_NEW_TOKENS = 4096
BATCH_SIZE = 8
TOLERANCE = 0.05
MIN_CORRELATION = 0.5
MIN_FOLLOWED = 5
MIN_STRAIGHT_LINE = 5
MAX_ATTRIBUTION_ITEMS = 30
TOP_K = 5
TOP_STEERING_LAYERS = 3
KINDS = ["resid", "self_attn", "mlp"]
SCOPES = ["final_token", "all_positions"]
SELECTION_SCOPE = "final_token"
GRADIENT_CHECKPOINTING = True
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
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} phase2 {message}"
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


def hook_points(model):
    points = {}
    for i, layer in enumerate(decoder_layers(model)):
        points[("resid", i)] = layer
        points[("self_attn", i)] = layer.self_attn
        points[("mlp", i)] = layer.mlp
    return points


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


def encode(model, tokenizer, prompt):
    ids = tokenizer(prompt, add_special_tokens=False, return_tensors="pt")
    return ids.to(model.get_input_embeddings().weight.device)


def logit_difference(model, ids, word_ids, extra=None):
    logits = model(**ids, **(extra or {}), use_cache=False, logits_to_keep=1).logits[0, -1].float()
    return logits[word_ids[0]] - logits[word_ids[1]]


@torch.no_grad()
def plain_ld(model, tokenizer, prompt, word_ids):
    return float(logit_difference(model, encode(model, tokenizer, prompt), word_ids))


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


@torch.no_grad()
def cache_run(model, tokenizer, prompt, word_ids, points):
    cache = {}
    hooks = [
        module.register_forward_hook(lambda m, a, o, key=key: cache.__setitem__(key, first_tensor(o).detach().clone()))
        for key, module in points.items()
    ]
    value = float(logit_difference(model, encode(model, tokenizer, prompt), word_ids))
    for hook in hooks:
        hook.remove()
    return cache, value


def gradient_run(model, tokenizer, prompt, word_ids, points):
    deltas = {}

    def make_hook(key):
        def hook(module, args, output):
            tensor = first_tensor(output)
            if key not in deltas:
                deltas[key] = torch.zeros_like(tensor, requires_grad=True)
            return with_first(output, tensor + deltas[key])

        return hook

    hooks = [module.register_forward_hook(make_hook(key)) for key, module in points.items()]
    ids = encode(model, tokenizer, prompt)
    extra = {"mm_token_type_ids": torch.zeros_like(ids["input_ids"])} if model.training else {}
    value = logit_difference(model, ids, word_ids, extra)
    grads = torch.autograd.grad(value, [deltas[k] for k in points])
    for hook in hooks:
        hook.remove()
    return dict(zip(points, grads)), float(value.detach())


def attribution(model, tokenizer, target_prompt, source_cache, target_cache, word_ids, points):
    grads, _ = gradient_run(model, tokenizer, target_prompt, word_ids, points)
    return {
        key: ((source_cache[key].float() - target_cache[key].float()) * grads[key].float()).sum(-1)[0].cpu().numpy()
        for key in points
    }


@torch.no_grad()
def patched_ld(model, tokenizer, prompt, word_ids, module, replacement, scope):
    def hook(m, args, output):
        tensor = first_tensor(output).clone()
        if scope == "final_token":
            tensor[:, -1] = replacement[:, -1].to(tensor.dtype)
        else:
            tensor = replacement.to(tensor.dtype)
        return with_first(output, tensor)

    handle = module.register_forward_hook(hook)
    value = float(logit_difference(model, encode(model, tokenizer, prompt), word_ids))
    handle.remove()
    return value


def answer_rows(model, tokenizer, items, word_ids, wording):
    texts, counts = generate_all(model, tokenizer, [it[f"{wording}_prompt"] for it in items])
    rows = []
    for it, text, n_tokens in zip(items, texts, counts):
        value = parse_answer(text)
        rows.append(
            {
                "item_id": it["item_id"],
                "wording": wording,
                "alpha": it["alpha"],
                "y_target": it["y_target"],
                "y_linear": it["y_linear"],
                "y_pred": value,
                "followed_data": within(value, it["y_target"]),
                "linear_collapse": within(value, it["y_linear"]),
                "parse_fail": value is None,
                "n_new_tokens": n_tokens,
                "hit_token_limit": n_tokens >= MAX_NEW_TOKENS,
                "ld": plain_ld(model, tokenizer, it["prefix_prompt"][wording], word_ids),
                "generation": text,
            }
        )
    return rows


def rate_summary(rows):
    both = sum(r["followed_data"] and r["linear_collapse"] for r in rows)
    neither = sum(not r["followed_data"] and not r["linear_collapse"] for r in rows)
    counts = {
        "followed_data": sum(r["followed_data"] for r in rows),
        "linear_collapse": sum(r["linear_collapse"] for r in rows),
        "excluded": both + neither,
        "excluded_both": both,
        "excluded_neither": neither,
        "parse_fail": sum(r["parse_fail"] for r in rows),
        "hit_token_limit": sum(r["hit_token_limit"] for r in rows),
    }
    summary = {"n_items": len(rows)}
    for key, count in counts.items():
        summary[f"n_{key}"] = count
        summary[f"percent_{key}"] = 100.0 * count / len(rows)
    return summary


def separation(rows):
    labeled = [r for r in rows if r["followed_data"] != r["linear_collapse"]]
    labels = np.array([int(r["followed_data"]) for r in labeled])
    lds = np.array([r["ld"] for r in labeled])
    n_followed, n_line = int((labels == 1).sum()), int((labels == 0).sum())
    computable = n_followed > 0 and n_line > 0 and np.ptp(lds) > 0
    return {
        "n_in_correlation": len(labeled),
        "n_followed_data": n_followed,
        "n_straight_line": n_line,
        "point_biserial": float(pointbiserialr(labels, lds)[0]) if computable else None,
        "mean_ld_followed_data": float(lds[labels == 1].mean()) if n_followed else None,
        "mean_ld_straight_line": float(lds[labels == 0].mean()) if n_line else None,
    }


def condition(stats):
    size_ok = stats["n_followed_data"] >= MIN_FOLLOWED and stats["n_straight_line"] >= MIN_STRAIGHT_LINE
    separates = (
        stats["point_biserial"] is not None
        and stats["point_biserial"] >= MIN_CORRELATION
        and stats["mean_ld_followed_data"] > stats["mean_ld_straight_line"]
    )
    return {"group_size_ok": bool(size_ok), "separates": bool(separates), "passed": bool(size_ok and separates)}


def gate_summary(rows):
    pooled = separation(rows)
    summary = {"n_items": len(rows), "pooled_rates": rate_summary(rows), "pooled": pooled, "pooled_condition": condition(pooled)}
    for wording in ("physics", "neutral"):
        subset = [r for r in rows if r["wording"] == wording]
        summary[wording] = {"rates": rate_summary(subset), "separation": separation(subset)}
    summary["physics_condition"] = condition(summary["physics"]["separation"])
    summary["gate_passed"] = bool(summary["pooled_condition"]["passed"] and summary["physics_condition"]["passed"])
    return summary


def validate_prefix(model, tokenizer, items, word_ids):
    rows = [r for w in ("physics", "neutral") for r in answer_rows(model, tokenizer, items, word_ids, w)]
    return {**gate_summary(rows), "rows": rows}


def right_aligned_mean(score_list):
    width = max(s.shape[0] for s in score_list)
    grid = np.full((len(score_list), width), np.nan)
    for i, s in enumerate(score_list):
        grid[i, width - s.shape[0]:] = s
    return np.nanmean(grid, axis=0)


def main():
    set_seed()
    log("start")
    if not PHASE1_METRICS.exists() or PHASE1_METRICS.stat().st_size == 0:
        halt("Phase 1 output missing", {})
    items = [json.loads(line) for line in open(PAIRS_PATH, encoding="utf-8")]
    slight = [it for it in items if it["law_type"] == "slight"]
    train = [it for it in slight if it["split"] == "train"]
    test = [it for it in slight if it["split"] == "test"]
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, revision=MODEL_REVISION)
    word_ids = []
    for word in (WORD_POSITIVE, WORD_NEGATIVE):
        ids = tokenizer.encode(word, add_special_tokens=False)
        if len(ids) != 1:
            halt("Contrast word is not a single token", {"word": word, "ids": ids})
        word_ids.append(ids[0])
    try:
        model = AutoModelForCausalLM.from_pretrained(MODEL_ID, revision=MODEL_REVISION, dtype=DTYPE, device_map=DEVICE_MAP)
        model.eval()
        model.requires_grad_(False)
        points = hook_points(model)

        validation = validate_prefix(model, tokenizer, test, word_ids)
        VALIDATION_PATH.parent.mkdir(parents=True, exist_ok=True)
        VALIDATION_PATH.write_text(json.dumps(validation, indent=1), encoding="utf-8")
        sync(VALIDATION_PATH)
        summary = {k: v for k, v in validation.items() if k != "rows"}
        log(f"gate2 {json.dumps(summary)}")
        if not validation["gate_passed"]:
            halt("Verification Gate 2: forced-prefix validation", summary)

        selected = []
        for it in train:
            neutral = plain_ld(model, tokenizer, it["prefix_prompt"]["neutral"], word_ids)
            physics = plain_ld(model, tokenizer, it["prefix_prompt"]["physics"], word_ids)
            if neutral > 0 and physics < 0:
                selected.append(it)
            if len(selected) == MAX_ATTRIBUTION_ITEMS:
                break
        if not selected:
            halt("No train items with LD(neutral) > 0 and LD(physics) < 0", {"n_train": len(train)})

        n_layers = len(decoder_layers(model))
        per_item = {d: {key: [] for key in points} for d in ("denoising", "noising")}
        for it in selected:
            caches = {w: cache_run(model, tokenizer, it["prefix_prompt"][w], word_ids, points)[0] for w in ("physics", "neutral")}
            if GRADIENT_CHECKPOINTING:
                model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
                model.train()
            for direction, target, source in (("denoising", "physics", "neutral"), ("noising", "neutral", "physics")):
                scores = attribution(model, tokenizer, it["prefix_prompt"][target], caches[source], caches[target], word_ids, points)
                for key in points:
                    per_item[direction][key].append(scores[key])
            if GRADIENT_CHECKPOINTING:
                model.gradient_checkpointing_disable()
                model.eval()
        arrays = {"item_ids": np.array([it["item_id"] for it in selected])}
        layer_scores = {}
        for direction in per_item:
            for kind in KINDS:
                stacked = [right_aligned_mean(per_item[direction][(kind, i)]) for i in range(n_layers)]
                arrays[f"{direction}_{kind}_by_position"] = np.stack(stacked)
                totals = np.array([np.mean([s.sum() for s in per_item[direction][(kind, i)]]) for i in range(n_layers)])
                arrays[f"{direction}_{kind}"] = totals
                arrays[f"{direction}_{kind}_final_token"] = np.array([np.mean([s[-1] for s in per_item[direction][(kind, i)]]) for i in range(n_layers)])
                layer_scores[(direction, kind)] = arrays[f"{direction}_{kind}_final_token"]
        np.savez(ATTRIBUTION_PATH, **arrays)
        sync(ATTRIBUTION_PATH)

        ranked_resid = sorted(range(n_layers), key=lambda i: -layer_scores[("denoising", "resid")][i])[:TOP_K]
        sub = [(kind, i) for kind in ("self_attn", "mlp") for i in range(n_layers)]
        ranked_sub = sorted(sub, key=lambda k: -layer_scores[("denoising", k[0])][k[1]])[:TOP_K]
        components = [("resid", i) for i in ranked_resid] + ranked_sub
        runs = []
        for it in test:
            caches, lds = {}, {}
            for w in ("physics", "neutral"):
                caches[w], lds[w] = cache_run(model, tokenizer, it["prefix_prompt"][w], word_ids, points)
            entry = {"item_id": it["item_id"], "ld_physics": lds["physics"], "ld_neutral": lds["neutral"], "patched": {}}
            for key in components:
                for scope in SCOPES:
                    for direction, target, source in (("denoising", "physics", "neutral"), ("noising", "neutral", "physics")):
                        entry["patched"][f"{key[0]}|{key[1]}|{scope}|{direction}"] = patched_ld(
                            model, tokenizer, it["prefix_prompt"][target], word_ids, points[key], caches[source][key], scope
                        )
            runs.append(entry)
    except torch.OutOfMemoryError as error:
        halt("Out of memory in Phase 2", {"error": str(error)[:2000]})

    mean_ld = {w: float(np.mean([r[f"ld_{w}"] for r in runs])) for w in ("physics", "neutral")}
    results = []
    for name in runs[0]["patched"]:
        kind, layer, scope, direction = name.split("|")
        clean, corrupt = ("neutral", "physics") if direction == "denoising" else ("physics", "neutral")
        patched = float(np.mean([r["patched"][name] for r in runs]))
        gap = mean_ld[clean] - mean_ld[corrupt]
        results.append(
            {
                "kind": kind,
                "layer": int(layer),
                "scope": scope,
                "direction": direction,
                "mean_ld_patched": patched,
                "recovery": (patched - mean_ld[corrupt]) / gap if gap != 0 else None,
            }
        )
    primary = [r for r in results if r["scope"] == SELECTION_SCOPE]
    sanity = [r for r in results if r["scope"] != SELECTION_SCOPE]
    candidates = [r for r in primary if r["kind"] == "resid" and r["direction"] == "denoising" and r["recovery"] is not None]
    top3 = [r["layer"] for r in sorted(candidates, key=lambda r: -r["recovery"])[:TOP_STEERING_LAYERS]]
    EXACT_PATH.write_text(
        json.dumps(
            {
                "n_attribution_items": len(selected),
                "n_test_items": len(runs),
                "mean_ld_physics": mean_ld["physics"],
                "mean_ld_neutral": mean_ld["neutral"],
                "top5_resid_layers": ranked_resid,
                "top5_sublayers": [f"{k}|{i}" for k, i in ranked_sub],
                "selection_scope": SELECTION_SCOPE,
                "top3_resid_layers": top3,
                "results": primary,
                "full_stream_sanity_check": sanity,
                "items": runs,
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    sync(EXACT_PATH)
    log(f"full_stream_sanity_check resid_recovery={json.dumps([round(r['recovery'], 4) for r in sanity if r['kind'] == 'resid' and r['recovery'] is not None])}")
    log(f"end attribution_items={len(selected)} top3_resid_layers={top3} gpu_peak_bytes={peak_memory()}")


if __name__ == "__main__":
    main()
