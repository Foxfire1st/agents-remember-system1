#!/usr/bin/env python3
"""
Plan 002 Phase 2 — Native PyTorch bf16 3-Seed Trainer for ModernBERT (large & base) on RX 7900 XTX ROCm.

Implements `protocols/pre_registration_plan002.md`:
  - Dedicated 3-seed ensembles (`42, 137, 2026`) for `T1` (`linked_hunk_impact`) and `T2` (`unexplained_hunk_triage`).
  - Dynamic token-budget batching (zero OOM on long sequences, high throughput on short sequences).
  - Exact native-token overflow tracking: any eval row with `raw_tok_len > eval_max_len` sets
    `overflow_escalated = True` (NEVER demoted to low-risk appendix).
  - 3-seed ensemble OOD disagreement guard (`seed_std > tau_seed`, pre-registered `0.20`).
  - Leaf-Clustered Split CRC (`alpha_FN = 0.05`) calibrated strictly on `cal`.
"""

from __future__ import annotations

import argparse
import gc
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL", "1")

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import average_precision_score, roc_auc_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_cosine_schedule_with_warmup

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src" / "eval"))
from plan002_crc_metrics import calibrate_leaf_crc, evaluate_split, select_action_threshold_val  # noqa: E402

DS_DIR = REPO_ROOT / "datasets" / "upstream_hunk_v2"
OUT_DIR = REPO_ROOT / "reports" / "phase2"
MODELS_DIR = REPO_ROOT / "models"


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def format_input(row: dict[str, Any], task: str) -> str:
    if task == "t1":
        return f"{row['inv_text']}\n\n--- SCOPED CODE DIFF ---\n{row['diff_text']}"
    return f"File: {row['path']}\n--- UNEXPLAINED CODE HUNK ---\n{row['diff_text']}"


def pretokenize_split(
    tok: Any,
    rows: list[dict[str, Any]],
    task: str,
    max_len: int,
) -> tuple[list[list[int]], np.ndarray, np.ndarray]:
    texts = [format_input(r, task) for r in rows]
    input_ids: list[list[int]] = []
    raw_lens: list[int] = []
    for i in range(0, len(texts), 512):
        enc = tok(texts[i : i + 512], add_special_tokens=True, truncation=False, return_attention_mask=False)
        for ids in enc["input_ids"]:
            raw_lens.append(len(ids))
            if len(ids) > max_len:
                # Keep head + tail tokens only during training truncation; eval overflows are strictly forced-escalated!
                half_head = int(max_len * 0.65)
                half_tail = max_len - half_head
                ids = ids[:half_head] + ids[-half_tail:]
            input_ids.append(ids)
    raw_arr = np.array(raw_lens, dtype=np.int32)
    labels = np.array([int(r["label"]) for r in rows], dtype=np.float32)
    return input_ids, raw_arr, labels


def build_token_batches(
    lengths: list[int],
    max_tokens: int,
    max_batch_size: int,
    shuffle_groups: bool,
    rng: random.Random,
) -> list[list[int]]:
    order = sorted(range(len(lengths)), key=lambda i: lengths[i])
    # Mild jitter on train so batches vary slightly across epochs while staying length-compact
    if shuffle_groups:
        chunk = 64
        jittered: list[int] = []
        for i in range(0, len(order), chunk):
            sub = order[i : i + chunk]
            rng.shuffle(sub)
            jittered.extend(sub)
        order = jittered

    batches: list[list[int]] = []
    cur: list[int] = []
    cur_max = 0
    for idx in order:
        l = lengths[idx]
        new_max = max(cur_max, l)
        if cur and (new_max * (len(cur) + 1) > max_tokens or len(cur) >= max_batch_size):
            batches.append(cur)
            cur = [idx]
            cur_max = l
        else:
            cur.append(idx)
            cur_max = new_max
    if cur:
        batches.append(cur)
    if shuffle_groups:
        rng.shuffle(batches)
    return batches


def collate_batch(
    ids_list: list[list[int]],
    indices: list[int],
    pad_id: int,
    labels: np.ndarray | None = None,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor | None]:
    max_l = max(len(ids_list[i]) for i in indices)
    # Pad to multiple of 8 for TensorCore/MatrixCore efficiency
    max_l = ((max_l + 7) // 8) * 8
    bs = len(indices)
    x = torch.full((bs, max_l), pad_id, dtype=torch.long)
    m = torch.zeros((bs, max_l), dtype=torch.long)
    for bi, idx in enumerate(indices):
        seq = ids_list[idx]
        x[bi, : len(seq)] = torch.tensor(seq, dtype=torch.long)
        m[bi, : len(seq)] = 1
    y = None
    if labels is not None:
        y = torch.tensor([labels[i] for i in indices], dtype=torch.float32)
    return x, m, y


@torch.no_grad()
def predict_logits(
    model: nn.Module,
    ids_list: list[list[int]],
    pad_id: int,
    device: torch.device,
    max_tokens: int,
    max_batch_size: int,
) -> np.ndarray:
    model.eval()
    lengths = [len(s) for s in ids_list]
    batches = build_token_batches(lengths, max_tokens=max_tokens, max_batch_size=max_batch_size, shuffle_groups=False, rng=random.Random(0))
    out = np.zeros(len(ids_list), dtype=np.float32)
    for b in batches:
        x, m, _ = collate_batch(ids_list, b, pad_id)
        x = x.to(device, non_blocking=True)
        m = m.to(device, non_blocking=True)
        with torch.amp.autocast("cuda", dtype=torch.bfloat16):
            logits = model(input_ids=x, attention_mask=m).logits.squeeze(-1)
        vals = logits.float().cpu().numpy()
        if vals.ndim == 0:
            out[b[0]] = float(vals)
        else:
            for bi, idx in enumerate(b):
                out[idx] = float(vals[bi])
    return out


def sigmoid(x: np.ndarray) -> np.ndarray:
    x_clip = np.clip(x, -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-x_clip))


def fit_temperature_val(val_logits: np.ndarray, val_labels: np.ndarray) -> float:
    """1-parameter temperature scaling on val minimizing NLL (never touches cal/blind!)."""
    best_t = 1.0
    best_nll = float("inf")
    eps = 1e-7
    for t in np.exp(np.linspace(math.log(0.25), math.log(4.0), 81)):
        p = np.clip(sigmoid(val_logits / t), eps, 1.0 - eps)
        nll = float(-np.mean(val_labels * np.log(p) + (1.0 - val_labels) * np.log(1.0 - p)))
        if nll < best_nll:
            best_nll = nll
            best_t = float(t)
    return round(best_t, 4)


def train_one_seed(
    seed: int,
    args: argparse.Namespace,
    tok: Any,
    tr_ids: list[list[int]],
    tr_y: np.ndarray,
    eval_tok: dict[str, tuple[list[list[int]], np.ndarray, np.ndarray]],
    device: torch.device,
) -> dict[str, Any]:
    seed_everything(seed)
    t0 = time.time()
    model = AutoModelForSequenceClassification.from_pretrained(
        args.model_id,
        num_labels=1,
        local_files_only=True,
        dtype=torch.bfloat16,
    )
    if args.grad_checkpointing and hasattr(model, "gradient_checkpointing_enable"):
        model.gradient_checkpointing_enable()
    model.to(device)

    pos_cnt = float(tr_y.sum())
    neg_cnt = float(len(tr_y) - pos_cnt)
    raw_pw = neg_cnt / max(pos_cnt, 1.0)
    pos_weight = min(raw_pw, args.pos_weight_cap)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([pos_weight], device=device, dtype=torch.float32))

    # Separate weight decay for norm/bias
    no_decay = ("bias", "LayerNorm.weight", "norm.weight")
    params = [
        {"params": [p for n, p in model.named_parameters() if p.requires_grad and not any(nd in n for nd in no_decay)], "weight_decay": args.weight_decay},
        {"params": [p for n, p in model.named_parameters() if p.requires_grad and any(nd in n for nd in no_decay)], "weight_decay": 0.0},
    ]
    opt = torch.optim.AdamW(params, lr=args.lr)

    tr_lens = [len(s) for s in tr_ids]
    rng = random.Random(seed)
    est_batches = len(build_token_batches(tr_lens, args.train_max_tokens, args.max_batch_size, False, rng))
    steps_per_epoch = max(1, math.ceil(est_batches / args.grad_accum))
    total_steps = steps_per_epoch * args.epochs
    sched = get_cosine_schedule_with_warmup(opt, num_warmup_steps=max(1, int(0.1 * total_steps)), num_training_steps=total_steps)

    best_val_ap = -1.0
    best_epoch = 0
    best_state_path = MODELS_DIR / f"{args.out_tag}_seed{seed}"
    best_state_path.mkdir(parents=True, exist_ok=True)
    epoch_logs: list[dict[str, Any]] = []

    val_ids, _, val_y = eval_tok["val"]
    pad_id = tok.pad_token_id if tok.pad_token_id is not None else 0

    for ep in range(1, args.epochs + 1):
        model.train()
        batches = build_token_batches(tr_lens, args.train_max_tokens, args.max_batch_size, True, rng)
        opt.zero_grad(set_to_none=True)
        run_loss = 0.0
        n_samples = 0
        accum_samples = 0
        step_batches = 0

        for bi, b in enumerate(batches):
            x, m, y = collate_batch(tr_ids, b, pad_id, tr_y)
            x = x.to(device, non_blocking=True)
            m = m.to(device, non_blocking=True)
            assert y is not None
            y = y.to(device, non_blocking=True)

            with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                logits = model(input_ids=x, attention_mask=m).logits.squeeze(-1)
                loss = loss_fn(logits.float(), y)

            scaled_loss = loss / args.grad_accum
            scaled_loss.backward()
            run_loss += float(loss.item()) * len(b)
            n_samples += len(b)
            accum_samples += len(b)
            step_batches += 1

            if step_batches >= args.grad_accum or (bi + 1) == len(batches):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
                sched.step()
                opt.zero_grad(set_to_none=True)
                step_batches = 0
                accum_samples = 0

        val_logits = predict_logits(model, val_ids, pad_id, device, args.eval_max_tokens, args.max_batch_size * 2)
        val_probs = sigmoid(val_logits)
        val_ap = float(average_precision_score(val_y, val_probs))
        val_roc = float(roc_auc_score(val_y, val_probs))
        ep_sec = round(time.time() - t0, 1)
        epoch_logs.append({"epoch": ep, "train_loss": round(run_loss / max(n_samples, 1), 4), "val_pr_auc": round(val_ap, 4), "val_roc_auc": round(val_roc, 4), "elapsed_s": ep_sec})
        print(f"[{args.out_tag} seed={seed}] ep={ep}/{args.epochs} loss={run_loss/max(n_samples,1):.4f} val_PR-AUC={val_ap:.4f} val_ROC={val_roc:.4f} ({ep_sec}s)", flush=True)

        if val_ap > best_val_ap:
            best_val_ap = val_ap
            best_epoch = ep
            model.save_pretrained(best_state_path)
            tok.save_pretrained(best_state_path)

    # Reload best checkpoint and score all eval splits cleanly
    del model
    gc.collect()
    torch.cuda.empty_cache()

    best_model = AutoModelForSequenceClassification.from_pretrained(
        best_state_path, local_files_only=True, dtype=torch.bfloat16
    ).to(device)
    logits_by: dict[str, np.ndarray] = {}
    for sname, (s_ids, _, _) in eval_tok.items():
        logits_by[sname] = predict_logits(best_model, s_ids, pad_id, device, args.eval_max_tokens, args.max_batch_size * 2)

    temp = fit_temperature_val(logits_by["val"], eval_tok["val"][2])
    probs_by = {s: sigmoid(lg / temp) for s, lg in logits_by.items()}

    preds_dir = OUT_DIR / "preds"
    preds_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        preds_dir / f"{args.out_tag}_seed{seed}.npz",
        **{f"{s}_logits": logits_by[s] for s in logits_by},
        **{f"{s}_probs": probs_by[s] for s in probs_by},
        temperature=np.array([temp], dtype=np.float32),
    )

    del best_model
    gc.collect()
    torch.cuda.empty_cache()

    return {
        "seed": seed,
        "best_epoch": best_epoch,
        "best_val_pr_auc": round(best_val_ap, 4),
        "temperature_val": temp,
        "pos_weight": round(pos_weight, 4),
        "wall_s": round(time.time() - t0, 1),
        "epoch_logs": epoch_logs,
        "probs_by": probs_by,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Train 3-seed ModernBERT ensemble for Plan 002 Phase 2.")
    ap.add_argument("--task", choices=("t1", "t2"), required=True)
    ap.add_argument("--model-id", default="answerdotai/ModernBERT-large")
    ap.add_argument("--out-tag", required=True)
    ap.add_argument("--seeds", default="42,137,2026")
    ap.add_argument("--train-max-len", type=int, default=4096)
    ap.add_argument("--eval-max-len", type=int, default=8192)
    ap.add_argument("--train-max-tokens", type=int, default=8192)
    ap.add_argument("--eval-max-tokens", type=int, default=16384)
    ap.add_argument("--max-batch-size", type=int, default=16)
    ap.add_argument("--grad-accum", type=int, default=4)
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--weight-decay", type=float, default=0.01)
    ap.add_argument("--pos-weight-cap", type=float, default=4.0)
    ap.add_argument("--tau-seed", type=float, default=0.20)
    ap.add_argument("--grad-checkpointing", action="store_true", default=True)
    args = ap.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device} ({torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu'})", flush=True)
    tok = AutoTokenizer.from_pretrained(args.model_id, local_files_only=True)

    splits = {
        s: load_jsonl(DS_DIR / f"{args.task}_{s}.jsonl")
        for s in ("train", "val", "cal", "post_cutoff_blind", "rh_ood")
    }
    print(f"Pre-tokenizing {args.task} (train_max_len={args.train_max_len}, eval_max_len={args.eval_max_len})...", flush=True)
    tr_ids, tr_raw, tr_y = pretokenize_split(tok, splits["train"], args.task, args.train_max_len)
    eval_tok: dict[str, tuple[list[list[int]], np.ndarray, np.ndarray]] = {}
    for s in ("val", "cal", "post_cutoff_blind", "rh_ood"):
        eval_tok[s] = pretokenize_split(tok, splits[s], args.task, args.eval_max_len)

    seeds = [int(x.strip()) for x in args.seeds.split(",") if x.strip()]
    seed_runs = []
    for sd in seeds:
        seed_runs.append(train_one_seed(sd, args, tok, tr_ids, tr_y, eval_tok, device))

    # Ensemble mean & std + overflow/OOD forced escalation
    ens_probs: dict[str, np.ndarray] = {}
    ens_std: dict[str, np.ndarray] = {}
    forced_by: dict[str, np.ndarray] = {}
    overflow_by: dict[str, np.ndarray] = {}
    ood_by: dict[str, np.ndarray] = {}

    for s in ("val", "cal", "post_cutoff_blind", "rh_ood"):
        mat = np.stack([sr["probs_by"][s] for sr in seed_runs], axis=0)
        ens_probs[s] = mat.mean(axis=0)
        ens_std[s] = mat.std(axis=0)
        ov = eval_tok[s][1] > args.eval_max_len
        ood = ens_std[s] > args.tau_seed if len(seeds) > 1 else np.zeros(len(splits[s]), dtype=bool)
        overflow_by[s] = ov
        ood_by[s] = ood
        forced_by[s] = ov | ood

    crc = calibrate_leaf_crc(splits["cal"], ens_probs["cal"], forced_by["cal"], alpha_fn=0.05)
    lam = crc["lambda_star"]
    tau_action = select_action_threshold_val(splits["val"], ens_probs["val"], lam)

    evals: dict[str, Any] = {}
    train_invs = {str(r["inv_id"]) for r in splits["train"]} if args.task == "t1" else set()
    for s in ("val", "cal", "post_cutoff_blind", "rh_ood"):
        ev = evaluate_split(splits[s], ens_probs[s], forced_by[s], args.task, lam, tau_action)
        ev["overflow_escalated_n"] = int(overflow_by[s].sum())
        ev["ood_std_escalated_n"] = int(ood_by[s].sum())
        evals[s] = ev
        if s in ("post_cutoff_blind", "rh_ood"):
            clean_mask = np.array([bool(r.get("item_clean", True)) for r in splits[s]], dtype=bool)
            ev_c = evaluate_split(splits[s], ens_probs[s], forced_by[s], args.task, lam, tau_action, subset_mask=clean_mask)
            ev_c["overflow_escalated_n"] = int((overflow_by[s] & clean_mask).sum())
            ev_c["ood_std_escalated_n"] = int((ood_by[s] & clean_mask).sum())
            evals[f"{s}_item_clean"] = ev_c
        if args.task == "t1" and s in ("val", "cal", "post_cutoff_blind"):
            unseen_mask = np.array([str(r["inv_id"]) not in train_invs for r in splits[s]], dtype=bool)
            ev_u = evaluate_split(splits[s], ens_probs[s], forced_by[s], args.task, lam, tau_action, subset_mask=unseen_mask)
            ev_u["overflow_escalated_n"] = int((overflow_by[s] & unseen_mask).sum())
            ev_u["ood_std_escalated_n"] = int((ood_by[s] & unseen_mask).sum())
            evals[f"{s}_unseen_inv"] = ev_u

    # Also save ensemble predictions
    np.savez_compressed(
        OUT_DIR / "preds" / f"{args.out_tag}_ensemble.npz",
        **{f"{s}_mean": ens_probs[s] for s in ens_probs},
        **{f"{s}_std": ens_std[s] for s in ens_std},
        **{f"{s}_overflow": overflow_by[s] for s in overflow_by},
        **{f"{s}_forced": forced_by[s] for s in forced_by},
    )

    report = {
        "schema": "plan002-phase2-neural-run/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "task": args.task,
        "model_id": args.model_id,
        "out_tag": args.out_tag,
        "config": {
            "seeds": seeds,
            "train_max_len": args.train_max_len,
            "eval_max_len": args.eval_max_len,
            "epochs": args.epochs,
            "lr": args.lr,
            "grad_accum": args.grad_accum,
            "pos_weight_cap": args.pos_weight_cap,
            "tau_seed": args.tau_seed,
        },
        "seed_runs": [{k: v for k, v in sr.items() if k != "probs_by"} for sr in seed_runs],
        "crc": crc,
        "tau_action": tau_action,
        "evals": evals,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{args.out_tag}_results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md = [
        f"# Plan 002 Phase 2 — `{args.out_tag}` (`{args.model_id}`, `{args.task.upper()}`)",
        "",
        f"- **Generated:** `{report['generated_at']}`",
        f"- **Seeds:** `{seeds}` | `train_max_len={args.train_max_len}`, `eval_max_len={args.eval_max_len}`, `lr={args.lr}`, `epochs={args.epochs}`, `tau_seed={args.tau_seed}`",
        f"- **Split CRC (`cal`):** `K_pos_leaves={crc['k_pos_leaves_cal']}`, `lambda*={lam:.6f}`, `cal_bound={crc['cal_crc_upper_bound']}`, `tau_action={tau_action}`",
        "",
        "| Split | PR-AUC | ROC-AUC | ECE | Overflow / OOD Esc | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |",
        "|---|---:|---:|---:|---:|---:|---|---|---:|",
    ]
    for s in ("val", "cal", "post_cutoff_blind", "post_cutoff_blind_item_clean", "rh_ood"):
        ev = evals[s]
        ci = ev.get("micro_fnr_cp95", [0, 0])
        hs = str(ev.get("high_severity_silent_misses", "—"))
        md.append(
            f"| `{s}` | {ev['pr_auc']} | {ev['roc_auc']} | {ev['ece']} | "
            f"{ev.get('overflow_escalated_n',0)}/{ev.get('ood_std_escalated_n',0)} ({ev['forced_escalated_pct']}%) | "
            f"**{100*ev['non_del_noise_compression']:.1f}%** | "
            f"{100*ev['micro_fnr']:.1f}% [{100*ci[0]:.1f}%, {100*ci[1]:.1f}%] | "
            f"{100*ev['macro_leaf_fnr']:.1f}% | {hs} |"
        )
    (OUT_DIR / f"{args.out_tag}_results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"DONE {args.out_tag} -> {OUT_DIR / f'{args.out_tag}_results.md'}", flush=True)


if __name__ == "__main__":
    main()
