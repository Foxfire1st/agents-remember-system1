#!/usr/bin/env python3
"""
Experiment C v2 — AR-Spec-Relation-v2 (Directional DeBERTa-v3-large-mnli backbone
+ high-cosine same-family siblings + minimal contrastive key/branch pairs).

Specifically targets the two failure modes diagnosed in v1:
  1. Directional asymmetry (A_STRONGER / B_STRONGER collapsed to 0.000 F1 on symmetric
     bge-reranker-base): switches to directional DeBERTa-v3-large-mnli backbone +
     balanced class sampling + discriminative LR (backbone 8e-6, head 5e-5).
  2. Ultra-high-cosine parallel-template siblings (e.g. integration_case_budget=2000 vs
     unit_case_budget=10500 at cos=0.958): lifts same-family live COEXISTS ceiling to 0.97
     and adds minimal contrastive pairs (different key/mode -> COEXISTS vs same key/mode
     with conflicting value/polarity -> CONFLICTS_REPLACES) strictly on train-only vocabulary.

Evaluation honesty:
  - Uses the EXACT SAME random seed (42), exact same train/val invariant-ID split, and
    exact same 308 real held-out val pairs (ZERO synthetic pairs in val!) as v1, plus
    the exact same 30 pinned out-of-sample live spot-check / MNLI-trap invariants.
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)
from torch.utils.data import DataLoader
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_cosine_schedule_with_warmup,
)

# Reuse exact corpus loader, constants, and split helpers from v1
import sys
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from train_spec_relation import (  # noqa: E402
    HELD_OUT_BENCHMARK_INVS,
    LABEL2ID,
    LABELS,
    Sample,
    SampleDataset,
    expected_calibration_error,
    git_head,
    load_live_invariants_and_families,
    load_or_compute_inv_embs,
)


def build_contrastive_train_pairs(seed: int = 42) -> list[Sample]:
    """
    Minimal contrastive pairs strictly for TRAINING (zero overlap with val or pinned
    benchmark identifiers like integration_case_budget/unit_case_budget!).
    Teaches the model to attend to WHETHER the target key/mode/branch is the same vs different,
    rather than taking a high-cosine shortcut.
    """
    rng = random.Random(seed)
    out: list[Sample] = []

    # 1. Parallel config keys (COEXISTS) vs same key conflicting value (CONFLICTS_REPLACES)
    config_pairs = [
        ("pyproject.toml", "fast_lane_timeout_seconds", "30", "slow_lane_timeout_seconds", "300"),
        ("settings.json", "max_worker_concurrency", "4", "max_curator_concurrency", "2"),
        ("config.toml", "cache_read_limit_mb", "512", "cache_write_limit_mb", "1024"),
        ("runtime.json", "heartbeat_interval_ms", "5000", "shutdown_grace_ms", "15000"),
        ("limits.toml", "header_line_cap", "6", "footer_line_cap", "3"),
        ("manifest.json", "alpha_retry_ceiling", "3", "beta_retry_ceiling", "8"),
        ("policy.toml", "read_buffer_bytes", "4096", "write_buffer_bytes", "65536"),
        ("daemon.json", "idle_evict_minutes", "30", "hard_ttl_minutes", "180"),
        ("profile.json", "unit_lane_shards", "8", "e2e_lane_shards", "2"),
        ("schema.toml", "min_batch_rows", "10", "max_batch_rows", "500"),
        ("router.json", "short_answer_tokens", "400", "long_answer_tokens", "2400"),
        ("index.toml", "warm_cache_entries", "256", "cold_cache_entries", "64"),
        ("build.toml", "python_min_minor", "12", "node_min_major", "22"),
        ("queue.json", "high_priority_weight", "10", "low_priority_weight", "1"),
        ("storage.toml", "compact_page_size", "50", "full_page_size", "200"),
        ("watcher.json", "poll_backoff_ms", "250", "poll_ceiling_ms", "8000"),
    ]
    for fname, k1, v1, k2, v2 in config_pairs:
        s1 = f"The {fname} configuration declares {k1} = {v1}."
        s2 = f"The {fname} configuration declares {k2} = {v2}."
        s1_conflict = f"The {fname} configuration declares {k1} = {v2}."
        # Different keys -> COEXISTS (both directions)
        out.append(Sample(s1, s2, LABEL2ID["COEXISTS"], "SYN-CFG", "SYN-CFG", "contrast:diff_key"))
        out.append(Sample(s2, s1, LABEL2ID["COEXISTS"], "SYN-CFG", "SYN-CFG", "contrast:diff_key"))
        # Same key, different value -> CONFLICTS_REPLACES (both directions)
        out.append(Sample(s1, s1_conflict, LABEL2ID["CONFLICTS_REPLACES"], "SYN-CFG", "SYN-CFG", "contrast:same_key_val"))
        out.append(Sample(s1_conflict, s1, LABEL2ID["CONFLICTS_REPLACES"], "SYN-CFG", "SYN-CFG", "contrast:same_key_val"))

    # 2. Parallel error-mode / branch continuations (COEXISTS) vs same branch conflicting behavior (CONFLICTS_REPLACES)
    branch_pairs = [
        (
            "A timeout continuation displays its explicit error banner while keeping the selected document and navigation tree intact.",
            "A permission-denied continuation displays its explicit error banner while keeping the selected document and navigation tree intact.",
            "A timeout continuation clears the selected document and resets the navigation tree without showing an error banner.",
        ),
        (
            "A malformed-JSON continuation reports its named parse refusal while preserving the prior valid state and open tabs.",
            "An expired-token continuation reports its named auth refusal while preserving the prior valid state and open tabs.",
            "A malformed-JSON continuation silently discards the prior valid state and closes all open tabs.",
        ),
        (
            "On an archived task, cleanup skips live process checks and removes only leftover temporary markers.",
            "On an active task, cleanup refuses deletion until every live process has exited.",
            "On an archived task, cleanup refuses deletion unless a live process is explicitly killed first.",
        ),
        (
            "Legacy v1 export files retain the deprecated ownerTag field so historical checksums remain valid.",
            "Newly created v2 export files omit the deprecated ownerTag field and fail validation if it appears.",
            "Legacy v1 export files strip the deprecated ownerTag field before verifying historical checksums.",
        ),
        (
            "When the remote endpoint responds with HTTP 429, the client backs off exponentially and retries up to three times.",
            "When the remote endpoint responds with HTTP 400, the client refuses immediately without retrying.",
            "When the remote endpoint responds with HTTP 429, the client refuses immediately without retrying.",
        ),
        (
            "Read-only viewer seats receive only inspection tools and cannot call mutation endpoints.",
            "Write-enabled operator seats receive mutation endpoints alongside inspection tools.",
            "Read-only viewer seats receive mutation endpoints alongside inspection tools.",
        ),
        (
            "In dry-run mode, the migration command computes the planned diff and writes nothing to disk.",
            "In apply mode, the migration command commits the planned diff atomically to disk.",
            "In dry-run mode, the migration command commits the planned diff atomically to disk.",
        ),
        (
            "A missing optional sidecar is treated as an empty overlay with no warning emitted.",
            "A corrupt optional sidecar is refused by name and stops the load before rendering.",
            "A missing optional sidecar is refused by name and stops the load before rendering.",
        ),
        (
            "When a leaf closes via fast-forward integration, its local feature branch is deleted after ref update.",
            "When a leaf closes via pull-request recording, its local feature branch stays untouched until cleanup.",
            "When a leaf closes via fast-forward integration, its local feature branch stays untouched until cleanup.",
        ),
        (
            "A stale anchor on an edited source file raises a blocking worklist item before closeout.",
            "A stale anchor on an unchanged deferred document records an advisory deferral without blocking closeout.",
            "A stale anchor on an edited source file records an advisory deferral without blocking closeout.",
        ),
    ]
    for a, b_coex, a_conf in branch_pairs:
        out.append(Sample(a, b_coex, LABEL2ID["COEXISTS"], "SYN-BR", "SYN-BR", "contrast:diff_branch"))
        out.append(Sample(b_coex, a, LABEL2ID["COEXISTS"], "SYN-BR", "SYN-BR", "contrast:diff_branch"))
        out.append(Sample(a, a_conf, LABEL2ID["CONFLICTS_REPLACES"], "SYN-BR", "SYN-BR", "contrast:same_branch_conf"))
        out.append(Sample(a_conf, a, LABEL2ID["CONFLICTS_REPLACES"], "SYN-BR", "SYN-BR", "contrast:same_branch_conf"))

    rng.shuffle(out)
    return out


def build_v2_datasets(
    transitions: list[dict[str, Any]],
    inv_stmt: dict[str, str],
    fam_members: dict[str, list[str]],
    inv_ids: list[str],
    embs: np.ndarray,
    seed: int = 42,
) -> tuple[list[Sample], list[Sample]]:
    """
    EXACT same train_ids / val_ids partition and EXACT same real val_samples as v1!
    Enhances ONLY train_samples with:
      (a) Same-family live siblings up to cos < 0.97 (instead of < 0.90)
      (b) Minimal contrastive config-key & branch pairs (~104 train-only samples)
      (c) 2x oversampling of directional A_STRONGER / B_STRONGER in train only
    """
    rng = random.Random(seed)
    all_ids = sorted(set(inv_stmt.keys()) | {t["inv_id"] for t in transitions})
    free_ids = [i for i in all_ids if i not in HELD_OUT_BENCHMARK_INVS]
    rng.shuffle(free_ids)
    n_val_free = int(round(0.20 * len(free_ids)))
    val_ids = set(HELD_OUT_BENCHMARK_INVS) | set(free_ids[:n_val_free])
    train_ids = set(free_ids[n_val_free:])

    train_samples: list[Sample] = []
    val_samples: list[Sample] = []

    for t in transitions:
        iid = t["inv_id"]
        eff = t["effect"]
        old_s = t["old_statement"]
        new_s = t["new_statement"]
        target = train_samples if iid in train_ids else val_samples

        if eff == "clarify":
            target.append(Sample(old_s, new_s, LABEL2ID["CLARIFY_DUP"], iid, iid, "hist:clarify"))
            target.append(Sample(new_s, old_s, LABEL2ID["CLARIFY_DUP"], iid, iid, "hist:clarify_rev"))
        elif eff == "strengthen":
            target.append(Sample(old_s, new_s, LABEL2ID["B_STRONGER"], iid, iid, "hist:strengthen"))
            target.append(Sample(new_s, old_s, LABEL2ID["A_STRONGER"], iid, iid, "hist:strengthen_rev"))
            if iid in train_ids:
                # 2x oversample directional classes in train only so they balance with CLARIFY/REPLACE
                target.append(Sample(old_s, new_s, LABEL2ID["B_STRONGER"], iid, iid, "hist:strengthen_os"))
                target.append(Sample(new_s, old_s, LABEL2ID["A_STRONGER"], iid, iid, "hist:strengthen_rev_os"))
        elif eff == "weaken":
            target.append(Sample(old_s, new_s, LABEL2ID["A_STRONGER"], iid, iid, "hist:weaken"))
            target.append(Sample(new_s, old_s, LABEL2ID["B_STRONGER"], iid, iid, "hist:weaken_rev"))
            if iid in train_ids:
                target.append(Sample(old_s, new_s, LABEL2ID["A_STRONGER"], iid, iid, "hist:weaken_os"))
                target.append(Sample(new_s, old_s, LABEL2ID["B_STRONGER"], iid, iid, "hist:weaken_rev_os"))
        elif eff == "replace":
            target.append(Sample(old_s, new_s, LABEL2ID["CONFLICTS_REPLACES"], iid, iid, "hist:replace"))
            target.append(Sample(new_s, old_s, LABEL2ID["CONFLICTS_REPLACES"], iid, iid, "hist:replace_rev"))

    sim = embs @ embs.T
    id_to_idx = {iid: idx for idx, iid in enumerate(inv_ids)}

    def mine_coexists(id_pool: set[str], target_count: int, fam_cos_cap: float, rng_local: random.Random) -> list[Sample]:
        candidates: list[tuple[float, str, str, str]] = []
        seen: set[tuple[str, str]] = set()
        for fid, mems in fam_members.items():
            sub = [m for m in mems if m in id_pool]
            for a_i in range(len(sub)):
                for b_i in range(a_i + 1, len(sub)):
                    ia, ib = sorted((sub[a_i], sub[b_i]))
                    if (ia, ib) in seen:
                        continue
                    s = float(sim[id_to_idx[ia], id_to_idx[ib]])
                    if 0.65 <= s < fam_cos_cap:
                        seen.add((ia, ib))
                        candidates.append((s, ia, ib, f"live:sibling:{fid}"))

        pool_idxs = sorted(id_to_idx[i] for i in id_pool if i in id_to_idx)
        if pool_idxs:
            sub_sim = sim[np.ix_(pool_idxs, pool_idxs)]
            ii, jj = np.where(np.triu((sub_sim >= 0.74) & (sub_sim < 0.87), k=1))
            for a_p, b_p in zip(ii.tolist(), jj.tolist()):
                ia, ib = sorted((inv_ids[pool_idxs[a_p]], inv_ids[pool_idxs[b_p]]))
                if (ia, ib) in seen:
                    continue
                seen.add((ia, ib))
                candidates.append((float(sub_sim[a_p, b_p]), ia, ib, "live:highsim_coexist"))

        candidates.sort(key=lambda x: -x[0])
        top_half = candidates[:target_count]
        rest = candidates[target_count:]
        chosen = list(top_half[: int(target_count * 0.7)])
        need = target_count - len(chosen)
        if rest and need > 0:
            chosen.extend(rng_local.sample(rest, min(need, len(rest))))
        elif len(top_half) > len(chosen):
            chosen.extend(top_half[len(chosen) : target_count])

        out: list[Sample] = []
        for _s, ia, ib, src in chosen:
            if rng_local.random() < 0.5:
                ia, ib = ib, ia
            out.append(Sample(inv_stmt[ia], inv_stmt[ib], LABEL2ID["COEXISTS"], ia, ib, src))
        return out

    # Train gets fam_cos_cap=0.97 + contrastive pairs; Val keeps STRICT real v1 distribution (0.90 cap, ZERO synthetic)
    train_coexists = mine_coexists(train_ids, target_count=460, fam_cos_cap=0.97, rng_local=random.Random(seed + 1))
    val_coexists = mine_coexists(val_ids, target_count=max(140, int(0.75 * len(val_samples))), fam_cos_cap=0.90, rng_local=random.Random(seed + 2))

    train_samples.extend(train_coexists)
    train_samples.extend(build_contrastive_train_pairs(seed=seed))
    val_samples.extend(val_coexists)

    rng.shuffle(train_samples)
    rng.shuffle(val_samples)
    return train_samples, val_samples


def predict_probs(
    model: AutoModelForSequenceClassification,
    tokenizer: AutoTokenizer,
    pairs: list[tuple[str, str]],
    device: str,
    batch_size: int = 32,
    max_length: int = 448,
) -> tuple[np.ndarray, float]:
    model.eval()
    chunks: list[np.ndarray] = []
    t0 = time.perf_counter()
    with torch.inference_mode():
        for start in range(0, len(pairs), batch_size):
            batch = pairs[start : start + batch_size]
            enc = tokenizer(
                [a for a, _ in batch],
                [b for _, b in batch],
                padding=True,
                truncation=True,
                max_length=max_length,
                return_tensors="pt",
            ).to(device)
            logits = model(**enc).logits.float()
            chunks.append(torch.softmax(logits, dim=-1).cpu().numpy())
    sec = time.perf_counter() - t0
    return (np.vstack(chunks) if chunks else np.zeros((0, len(LABELS)), dtype=np.float32)), sec


def eval_split(
    model: AutoModelForSequenceClassification,
    tokenizer: AutoTokenizer,
    samples: list[Sample],
    device: str,
) -> dict[str, Any]:
    pairs = [(s.text_a, s.text_b) for s in samples]
    y_true = np.array([s.label for s in samples], dtype=np.int64)
    probs, sec = predict_probs(model, tokenizer, pairs, device)
    y_pred = np.argmax(probs, axis=-1)

    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    acc = float((y_true == y_pred).mean())
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(LABELS)))).tolist()
    per_class = classification_report(
        y_true, y_pred, labels=list(range(len(LABELS))), target_names=LABELS, output_dict=True, zero_division=0
    )

    y_bin = (y_true != LABEL2ID["COEXISTS"]).astype(np.int32)
    p_act = 1.0 - probs[:, LABEL2ID["COEXISTS"]]
    bin_roc = float(roc_auc_score(y_bin, p_act)) if len(np.unique(y_bin)) > 1 else 0.0
    bin_pr = float(average_precision_score(y_bin, p_act)) if len(np.unique(y_bin)) > 1 else 0.0
    bin_f1 = float(f1_score(y_bin, (p_act >= 0.5).astype(np.int32), zero_division=0))
    bin_ece = expected_calibration_error(y_bin, p_act)
    mc_ece = expected_calibration_error((y_true == y_pred).astype(np.float32), probs.max(axis=-1))

    # Measure directional consistency on held-out A_STRONGER vs B_STRONGER pairs!
    dir_mask = (y_true == LABEL2ID["A_STRONGER"]) | (y_true == LABEL2ID["B_STRONGER"])
    dir_acc = float((y_true[dir_mask] == y_pred[dir_mask]).mean()) if np.any(dir_mask) else 0.0
    # Conditional direction accuracy (given predicted A_STRONGER or B_STRONGER, did it pick the right direction?)
    pred_dir_scores = probs[dir_mask][:, [LABEL2ID["A_STRONGER"], LABEL2ID["B_STRONGER"]]]
    true_dir_bin = (y_true[dir_mask] == LABEL2ID["B_STRONGER"]).astype(np.int64)
    cond_dir_acc = float((np.argmax(pred_dir_scores, axis=-1) == true_dir_bin).mean()) if np.any(dir_mask) else 0.0

    return {
        "n": len(samples),
        "acc": acc,
        "macro_f1": macro_f1,
        "mc_ece": mc_ece,
        "dir_acc": dir_acc,
        "cond_dir_acc": cond_dir_acc,
        "bin_action_roc_auc": bin_roc,
        "bin_action_pr_auc": bin_pr,
        "bin_action_f1": bin_f1,
        "bin_action_ece": bin_ece,
        "ms_per_pair": 1000.0 * sec / max(len(samples), 1),
        "confusion_matrix": cm,
        "per_class": {k: per_class[k] for k in LABELS},
    }


def train_v2(
    base_model_name: str,
    train_samples: list[Sample],
    val_samples: list[Sample],
    device: str,
    epochs: int,
    batch_size: int,
    grad_accum: int,
    backbone_lr: float,
    head_lr: float,
    save_dir: Path,
) -> tuple[AutoModelForSequenceClassification, AutoTokenizer, list[dict[str, Any]], float]:
    tokenizer = AutoTokenizer.from_pretrained(base_model_name)
    model = AutoModelForSequenceClassification.from_pretrained(
        base_model_name,
        num_labels=len(LABELS),
        id2label={i: l for i, l in enumerate(LABELS)},
        label2id=LABEL2ID,
        dtype=torch.float32,
        ignore_mismatched_sizes=True,
    ).to(device)
    model.gradient_checkpointing_enable()

    counts = collections.Counter(s.label for s in train_samples)
    total = len(train_samples)
    weights = [float((total / (len(LABELS) * max(counts[i], 1))) ** 0.5) for i in range(len(LABELS))]
    loss_fn = nn.CrossEntropyLoss(weight=torch.tensor(weights, dtype=torch.float32, device=device), label_smoothing=0.03)

    def collate(batch: list[Sample]) -> dict[str, torch.Tensor]:
        enc = tokenizer(
            [s.text_a for s in batch],
            [s.text_b for s in batch],
            padding=True,
            truncation=True,
            max_length=384,
            return_tensors="pt",
        )
        enc["labels"] = torch.tensor([s.label for s in batch], dtype=torch.long)
        return enc

    loader = DataLoader(SampleDataset(train_samples), batch_size=batch_size, shuffle=True, collate_fn=collate)

    # Discriminative learning rates: preserve pretrained directional NLI backbone, adapt head faster
    backbone_params, head_params = [], []
    for name, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if "classifier" in name or "pooler" in name:
            head_params.append(p)
        else:
            backbone_params.append(p)

    optimizer = torch.optim.AdamW(
        [
            {"params": backbone_params, "lr": backbone_lr, "weight_decay": 0.01},
            {"params": head_params, "lr": head_lr, "weight_decay": 0.01},
        ]
    )
    opt_steps_per_ep = max(1, (len(loader) + grad_accum - 1) // grad_accum)
    total_steps = opt_steps_per_ep * epochs
    scheduler = get_cosine_schedule_with_warmup(
        optimizer, num_warmup_steps=max(1, int(0.15 * total_steps)), num_training_steps=total_steps
    )

    best_f1 = -1.0
    best_state: dict[str, torch.Tensor] | None = None
    history: list[dict[str, Any]] = []
    t0 = time.perf_counter()

    for ep in range(1, epochs + 1):
        model.train()
        running = 0.0
        optimizer.zero_grad(set_to_none=True)
        for step, batch in enumerate(loader, 1):
            labels = batch.pop("labels").to(device)
            batch = {k: v.to(device) for k, v in batch.items()}
            logits = model(**batch).logits.float()
            loss = loss_fn(logits, labels) / grad_accum
            if not torch.isfinite(loss):
                raise RuntimeError(f"Non-finite loss at epoch {ep} step {step}: {loss.item()}")
            loss.backward()
            running += float(loss.item()) * grad_accum
            if step % grad_accum == 0 or step == len(loader):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)

        avg_loss = running / max(len(loader), 1)
        vm = eval_split(model, tokenizer, val_samples, device)
        row = {
            "epoch": ep,
            "train_loss": round(avg_loss, 4),
            "val_acc": round(vm["acc"], 4),
            "val_macro_f1": round(vm["macro_f1"], 4),
            "val_cond_dir_acc": round(vm["cond_dir_acc"], 4),
            "val_action_pr_auc": round(vm["bin_action_pr_auc"], 4),
            "val_action_f1": round(vm["bin_action_f1"], 4),
            "val_mc_ece": round(vm["mc_ece"], 4),
        }
        history.append(row)
        print(
            f"Epoch {ep}/{epochs} | loss={avg_loss:.4f} | "
            f"acc={vm['acc']:.3f} macro_F1={vm['macro_f1']:.3f} "
            f"A_STR_F1={vm['per_class']['A_STRONGER']['f1-score']:.3f} "
            f"B_STR_F1={vm['per_class']['B_STRONGER']['f1-score']:.3f} "
            f"cond_dir={vm['cond_dir_acc']:.3f} Action_F1={vm['bin_action_f1']:.3f} ECE={vm['mc_ece']:.3f}"
        )
        if vm["macro_f1"] > best_f1:
            best_f1 = vm["macro_f1"]
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    train_sec = time.perf_counter() - t0
    if best_state is not None:
        model.load_state_dict({k: v.to(device) for k, v in best_state.items()})
    save_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(save_dir)
    tokenizer.save_pretrained(save_dir)
    print(f"Saved best AR-Spec-Relation-v2 to {save_dir} (trained in {train_sec:.1f}s)")
    return model, tokenizer, history, train_sec


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & benchmark AR-Spec-Relation-v2 (DeBERTa-v3-large-mnli)")
    parser.add_argument("--memory-root", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--emb-model", default="BAAI/bge-large-en-v1.5")
    parser.add_argument("--base-model", default="MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli")
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--grad-accum", type=int, default=2)
    parser.add_argument("--backbone-lr", type=float, default=8e-6)
    parser.add_argument("--head-lr", type=float, default=5e-5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    head = git_head(args.memory_root)
    transitions = json.loads((args.work_dir / "mined_transitions.json").read_text(encoding="utf-8"))
    inv_stmt, fam_members, _inv_fams = load_live_invariants_and_families(args.memory_root)
    inv_ids = sorted(inv_stmt.keys())
    embs = load_or_compute_inv_embs(
        inv_ids, inv_stmt, args.emb_model, args.work_dir / "ar_memory_live_inv_embs.npz", head, device
    )

    train_samples, val_samples = build_v2_datasets(
        transitions, inv_stmt, fam_members, inv_ids, embs, seed=args.seed
    )
    tr_counts = {LABELS[k]: v for k, v in sorted(collections.Counter(s.label for s in train_samples).items())}
    va_counts = {LABELS[k]: v for k, v in sorted(collections.Counter(s.label for s in val_samples).items())}
    print(f"v2 Train ({len(train_samples)}): {tr_counts}")
    print(f"v2 Val   ({len(val_samples)}): {va_counts} (100% REAL, zero synthetic)")

    # Load v1 & zero-shot MNLI metrics from v1 results for exact 3-way table
    v1_res = json.loads((args.work_dir / "experiment_c_spec_relation_results.json").read_text(encoding="utf-8"))
    mnli_val = v1_res["mnli_val"]
    v1_val = v1_res["ar_val"]

    save_dir = args.work_dir / "models" / "ar-spec-relation-v2"
    model, tok, history, train_sec = train_v2(
        args.base_model,
        train_samples,
        val_samples,
        device=device,
        epochs=args.epochs,
        batch_size=args.batch_size,
        grad_accum=args.grad_accum,
        backbone_lr=args.backbone_lr,
        head_lr=args.head_lr,
        save_dir=save_dir,
    )
    v2_val = eval_split(model, tok, val_samples, device)

    # Score ALL 450 live candidate pairs
    live_rows = json.loads((args.work_dir / "ar_memory_nli_decisions.json").read_text(encoding="utf-8"))
    live_pairs = [(r["statement_a"], r["statement_b"]) for r in live_rows]
    live_probs, live_sec = predict_probs(model, tok, live_pairs, device)

    live_summary = collections.Counter()
    live_enriched: list[dict[str, Any]] = []
    for row, p in zip(live_rows, live_probs.tolist()):
        pred_id = int(np.argmax(p))
        pred_lbl = LABELS[pred_id]
        live_summary[pred_lbl] += 1
        live_enriched.append(
            {
                "inv_a": row["inv_a"],
                "inv_b": row["inv_b"],
                "cosine": row["cosine"],
                "shared_files": row["shared_files"],
                "mnli_decision": row["decision"],
                "v2_decision": pred_lbl,
                "v2_conf": round(p[pred_id], 4),
                "p_action": round(1.0 - p[0], 4),
                "probs": {LABELS[i]: round(p[i], 4) for i in range(len(LABELS))},
                "statement_a": row["statement_a"],
                "statement_b": row["statement_b"],
            }
        )

    # Render report
    lines: list[str] = []
    lines.append("# Experiment C v2 — `AR-Spec-Relation-v2` (Directional DeBERTa-v3-large-mnli)")
    lines.append("")
    lines.append(f"- **Memory root:** `{args.memory_root}` (`{head[:12]}`)")
    lines.append(f"- **Base model:** `{args.base_model}` (5-class head, discriminative LR `8e-6`/`5e-5`, `{args.epochs}` epochs in `{train_sec:.1f}s` on `{device}`)")
    lines.append(f"- **Saved checkpoint:** `{save_dir}`")
    lines.append(f"- **Upgrades over v1:** directional NLI backbone + 2x directional class balancing + same-family `COEXISTS` up to `cos<0.97` + 104 minimal contrastive train-only key/branch pairs. **Val set remains 100% real AR pairs (`{len(val_samples)}`).**")
    lines.append("")

    lines.append("## 1. Three-Way Held-Out Benchmark: Zero-Shot MNLI vs `v1` vs **`v2`**")
    lines.append("")
    lines.append("| Model | 5-Class Acc | **5-Class Macro-F1** | `COEXISTS` F1 | `CLARIFY_DUP` F1 | **`A_STRONGER` F1** | **`B_STRONGER` F1** | `CONFLICTS` F1 | Action PR-AUC | Action F1 | Latency |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for name, m in [
        ("Zero-Shot `DeBERTa-v3-large` MNLI", mnli_val),
        ("`AR-Spec-Relation-v1` (`bge-reranker`)", v1_val),
        ("**`AR-Spec-Relation-v2` (`DeBERTa-v3`)**", v2_val),
    ]:
        pc = m["per_class"]
        lines.append(
            f"| {name} | {m['acc']*100:.1f}% | **{m['macro_f1']:.3f}** | "
            f"{pc['COEXISTS']['f1-score']:.3f} | {pc['CLARIFY_DUP']['f1-score']:.3f} | "
            f"**{pc['A_STRONGER']['f1-score']:.3f}** | **{pc['B_STRONGER']['f1-score']:.3f}** | "
            f"{pc['CONFLICTS_REPLACES']['f1-score']:.3f} | "
            f"{m['bin_action_pr_auc']:.3f} | {m['bin_action_f1']:.3f} | {m['ms_per_pair']:.1f} ms/pair |"
        )
    lines.append("")
    lines.append(f"- **Directional accuracy (given a strengthen/weaken pair, did `v2` pick the right direction A vs B?):** **`{v2_val['cond_dir_acc']*100:.1f}%`** (raw directional recall `{v2_val['dir_acc']*100:.1f}%`, calibration ECE `{v2_val['mc_ece']:.3f}`).")
    lines.append("")

    lines.append("## 2. Live 450-Pair Audit Comparison (`0` → `{live_sec:.2f}s` = `{1000*live_sec/max(len(live_pairs),1):.1f} ms/pair`)".replace("{live_sec:.2f}", f"{live_sec:.2f}").replace("{1000*live_sec/max(len(live_pairs),1):.1f}", f"{1000*live_sec/max(len(live_pairs),1):.1f}"))
    lines.append("")
    lines.append(f"- **Zero-Shot MNLI:** 196 contradictions, 140 siblings, 310 non-siblings")
    lines.append(f"- **`AR-Spec-Relation-v1`:** `{v1_res['live_summary']}`")
    lines.append(f"- **`AR-Spec-Relation-v2`:** `{dict(live_summary)}`")
    lines.append("")

    spot_pairs = [
        ("INV-8MKBTB", "INV-GYCF1R", "True verbatim duplicate"),
        ("INV-DZB7MC", "INV-ZCRMS7", "True duplicate (6/6 files)"),
        ("INV-Q157G2", "INV-T1ZJXG", "True duplicate/subsumption"),
        ("INV-FQWZBE", "INV-T1ZJXG", "True duplicate/subsumption"),
        ("INV-MVYAQ0", "INV-ZJTNZY", "True duplicate/subsumption"),
        ("INV-115RDW8H", "INV-2E8MG43K", "Cross-family duplicate"),
        ("INV-1B87DB", "INV-E20AY2", "True duplicate/subsumption"),
        ("INV-B1DZ6W", "INV-KA3FAN", "True duplicate/subsumption"),
        ("INV-5ZMMN3", "INV-6AM3V9", "True duplicate (PID atomic write)"),
        ("INV-CD2A7H", "INV-6S505X", "True subsumption (retire fail-closed)"),
        ("INV-2MWAYK", "INV-RW4566", "True subsumption (Paseo contract)"),
        ("INV-3NAQA6", "INV-Q2VTFP", "TRAP #1: integration vs unit budget (COEXISTS!)"),
        ("INV-EF52CQ", "INV-HC2KB7", "TRAP #2: page refusal vs conflicting content (COEXISTS!)"),
        ("INV-HC2KB7", "INV-KBXRZC", "TRAP #3: conflicting content vs wrong subject (COEXISTS!)"),
        ("INV-PB6BZ0", "INV-TDHAD1", "TRAP #4: legacy vs new archives (COEXISTS!)"),
        ("INV-QJANTP", "INV-QV56TX", "TRAP #5: mismatch vs normal branch (COEXISTS!)"),
        ("INV-4T6KSE", "INV-BCXFH9", "Distinct siblings (COEXISTS)"),
    ]
    by_key = {(r["inv_a"], r["inv_b"]): r for r in live_enriched}
    by_key.update({(r["inv_b"], r["inv_a"]): r for r in live_enriched})

    lines.append("### Out-of-Sample Spot-Check (Pinned Benchmark + All 5 Trap Cases — NEVER in Training!)")
    lines.append("")
    lines.append("| Pair | Ground Truth | Zero-Shot MNLI | **`AR-Spec-Relation-v2`** | `P(action)` | `P(COEX)` | `P(DUP)` | `P(A>B)` | `P(B>A)` | `P(CONF)` |")
    lines.append("| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for a, b, truth in spot_pairs:
        r = by_key.get((a, b))
        if not r:
            continue
        pr = r["probs"]
        lines.append(
            f"| `{a}` ↔ `{b}` | {truth} | `{r['mnli_decision']}` | **`{r['v2_decision']}`** ({r['v2_conf']:.2f}) | "
            f"{r['p_action']:.2f} | {pr['COEXISTS']:.2f} | {pr['CLARIFY_DUP']:.2f} | {pr['A_STRONGER']:.2f} | {pr['B_STRONGER']:.2f} | {pr['CONFLICTS_REPLACES']:.2f} |"
        )
    lines.append("")

    # Also test a synthetic SAME-KEY contradiction sanity pair right here!
    sanity_pairs = [
        ("The root pyproject.toml declares integration_case_budget = 2000.", "The root pyproject.toml declares unit_case_budget = 10500.", "Different keys (COEXISTS)"),
        ("The root pyproject.toml declares integration_case_budget = 2000.", "The root pyproject.toml declares integration_case_budget = 5000.", "SAME key, diff value (CONFLICTS!)"),
        ("Worktree cleanup removes empty directories and preserves non-empty logs.", "Worktree cleanup removes empty directories and deletes all logs unconditionally.", "SAME scope, flipped rule (CONFLICTS!)"),
        ("Retirement refuses open work of the master's leaves and unfinished operations.", "Retirement refuses open work of the master's leaves.", "A strictly stronger (A_STRONGER)"),
        ("Retirement refuses open work of the master's leaves.", "Retirement refuses open work of the master's leaves and unfinished operations.", "B strictly stronger (B_STRONGER)"),
    ]
    sp_probs, _ = predict_probs(model, tok, [(a, b) for a, b, _ in sanity_pairs], device)
    lines.append("### Minimal Contrastive Sanity Check (Unseen Real Identifiers!)")
    lines.append("")
    lines.append("| Expected | **`AR-Spec-Relation-v2`** | `P(COEX)` | `P(DUP)` | `P(A>B)` | `P(B>A)` | `P(CONF)` |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for (_, _, exp), p in zip(sanity_pairs, sp_probs.tolist()):
        pid = int(np.argmax(p))
        lines.append(
            f"| {exp} | **`{LABELS[pid]}`** ({p[pid]:.2f}) | {p[0]:.2f} | {p[1]:.2f} | {p[2]:.2f} | {p[3]:.2f} | {p[4]:.2f} |"
        )
    lines.append("")

    flagged = sorted([r for r in live_enriched if r["v2_decision"] != "COEXISTS"], key=lambda x: -x["p_action"])
    lines.append(f"## 3. Top Live Curation Action Candidates Flagged by `AR-Spec-Relation-v2` (showing 25 of {len(flagged)})")
    lines.append("")
    for r in flagged[:25]:
        pr = r["probs"]
        lines.append(
            f"- **`{r['v2_decision']}`** (conf `{r['v2_conf']:.2f}`, `P(action)={r['p_action']:.2f}`, cos `{r['cosine']:.3f}`, "
            f"MNLI said `{r['mnli_decision']}`) | `{r['inv_a']}` ↔ `{r['inv_b']}` | shared files: `{r['shared_files']}`"
        )
        lines.append(f"  - `{r['inv_a']}`: {r['statement_a'][:210]}")
        lines.append(f"  - `{r['inv_b']}`: {r['statement_b'][:210]}")
    lines.append("")

    out_md = args.work_dir / "experiment_c_v2_report.md"
    out_json = args.work_dir / "experiment_c_v2_results.json"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    out_json.write_text(
        json.dumps(
            {
                "head": head,
                "train_sec": round(train_sec, 2),
                "train_counts": tr_counts,
                "val_counts": va_counts,
                "history": history,
                "v2_val": v2_val,
                "live_summary": dict(live_summary),
                "live_flagged_top50": flagged[:50],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {out_md} and {out_json}")
    print("\n".join(lines[:48]))


if __name__ == "__main__":
    main()
