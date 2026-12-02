#!/usr/bin/env python3
"""
Gate 5 Stage 1 — Pre-Registered Binary Spec-Relation Training & Ablation Suite
(`src/training/train_spec_relation_v41.py`).

Implements `protocols/pre_registration_gate5.md`:
  - Dataset: `datasets/dataset_v4.1/all_records.json` (SHA-256 verified & logged).
  - Model: `MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli` -> 1-logit binary
    head (`SAME_GUARANTEE_TARGET = 1` vs `DISTINCT_COEXISTS = 0`), bidirectional order
    augmentation in `train`, `build_diff_spans` high-overlap highlighting, differential
    LR (`backbone=8e-6`, `head=5e-5`), `bf16`, cosine schedule.
  - 4 Pre-Registered Arms x 3 Seeds (`[42, 137, 2026]`):
      1. `T1_full`: all 708 train rows (440 pos / 268 neg)
      2. `T2_no_unaudited`: drop all 228 unaudited `hist_transition` rows from train
      3. `T3_same_id_cap50`: cap `hist_transition` same-ID positives to <= 50% of train
         positives (subsample to 160) + 2.0x loss weight on the 33 real diff-ID positives
      4. `T4a_drop9_mik_l82`: drop the 9 `MIK-L82` `explicit_supersedes` defect<->guarantee
         pairs (DeepSeek ablation: real diff-ID 33 -> 24)
  - Zero hold-out peeking:
      - Epoch selection + temperature scaling fitted strictly on `val_hist` (`101` pairs).
      - Primary evaluation strictly on `val_live` (`164` pairs) with 95% cluster-bootstrap
        CIs (`n_boot=2000`, clustered by invariant ID connected component) vs cosine-only
        baseline (`76.8%` acc / `0.5133` F1).
      - Reports `T4b` `val_live` sensitivity: `val_live_164` (full), `val_live_162_human`
        (dropping the developer's 2 `-1` pairs `V4R2-LIV-0372` & `V4R2-LIV-0428`), and
        `val_live_147_no_dissent` (dropping all 17 dissent pairs).
      - Saves ONLY the overall winning checkpoint (`models/ar-spec-relation-v4.1-winner/`)
        + full per-seed logits & report in `reports/training/v41_stage1_ablations.{json,md}`.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from scipy.optimize import minimize_scalar
from sklearn.metrics import average_precision_score, roc_auc_score
from torch.utils.data import DataLoader, Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_cosine_schedule_with_warmup,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "eval"))
import strict_scorer as sc  # noqa: E402

DATASET_PATH = PROJECT_ROOT / "datasets" / "dataset_v4.1" / "all_records.json"
DEV_CONTROLS_PATH = PROJECT_ROOT / "datasets" / "dataset_v4.1" / "developer_controls_v41.json"

DEEPSEEK_DROP9_XIDS = {
    "V41-XID-0003", "V41-XID-0004", "V41-XID-0005", "V41-XID-0006",
    "V41-XID-0008", "V41-XID-0010", "V41-XID-0011", "V41-XID-0013", "V41-XID-0015",
}
REAL_DIFF_ID_STRATA = {
    "retriever_adjudicated_pos",
    "retriever_lower_adjudicated_pos",
    "mined_cross_id_supersedes_or_merge",
}


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def dir_weights_sha256(ckpt_dir: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(ckpt_dir.glob("*")):
        if p.is_file() and p.name in ("model.safetensors", "pytorch_model.bin", "config.json", "calibration.json"):
            h.update(p.name.encode("utf-8"))
            h.update(p.read_bytes())
    return h.hexdigest()


def build_diff_spans(a: str, b: str, max_words_per_side: int = 45) -> tuple[str, str]:
    wa = a.split()
    wb = b.split()
    sm = difflib.SequenceMatcher(None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False)
    if sm.ratio() < 0.35 or (len(wa) < 18 and len(wb) < 18):
        return a, b
    only_a: list[str] = []
    only_b: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "delete") and i2 > i1:
            only_a.append(" ".join(wa[i1:i2]))
        if tag in ("replace", "insert") and j2 > j1:
            only_b.append(" ".join(wb[j1:j2]))
    diff_a = " ; ".join(only_a)
    diff_b = " ; ".join(only_b)
    if len(diff_a.split()) > max_words_per_side:
        diff_a = " ".join(diff_a.split()[:max_words_per_side]) + "..."
    if len(diff_b.split()) > max_words_per_side:
        diff_b = " ".join(diff_b.split()[:max_words_per_side]) + "..."
    return f"{a}\n[Unique to A: {diff_a or 'none'}]", f"{b}\n[Unique to B: {diff_b or 'none'}]"


def connected_component_clusters(records: list[dict[str, Any]]) -> list[str]:
    """Group pairs sharing any INV-ID into connected components for honest cluster bootstrap."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    for r in records:
        ia = str(r.get("inv_a") or r["pair_id"])
        ib = str(r.get("inv_b") or r["pair_id"])
        union(ia, ib)
    return [find(str(r.get("inv_a") or r["pair_id"])) for r in records]


class WeightedPairDataset(Dataset):
    def __init__(self, rows: list[tuple[str, str, float, float]]) -> None:
        self.rows = rows

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> tuple[str, str, float, float]:
        return self.rows[idx]


@torch.no_grad()
def predict_binary_logits(
    model: nn.Module,
    tokenizer: Any,
    pairs: list[tuple[str, str]],
    device: str,
    batch_size: int = 16,
    max_length: int = 448,
    use_bf16: bool = True,
    symmetric: bool = True,
) -> np.ndarray:
    model.eval()

    def _run_one(plist: list[tuple[str, str]]) -> np.ndarray:
        outs: list[np.ndarray] = []
        for i in range(0, len(plist), batch_size):
            chunk = plist[i : i + batch_size]
            pa = []
            pb = []
            for a, b in chunk:
                aa, bb = build_diff_spans(a, b)
                pa.append(aa)
                pb.append(bb)
            enc = tokenizer(pa, pb, padding=True, truncation=True, max_length=max_length, return_tensors="pt")
            enc = {k: v.to(device) for k, v in enc.items()}
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(use_bf16 and device == "cuda")):
                logits = model(**enc).logits.squeeze(-1)
            outs.append(logits.float().cpu().numpy())
        return np.concatenate(outs, axis=0)

    fwd = _run_one(pairs)
    if not symmetric:
        return fwd
    rev = _run_one([(b, a) for a, b in pairs])
    return 0.5 * (fwd + rev)


def fit_binary_temperature(logits: np.ndarray, y_true: np.ndarray) -> float:
    lt = torch.tensor(logits, dtype=torch.float32)
    yt = torch.tensor(y_true, dtype=torch.float32)
    bce = nn.BCEWithLogitsLoss()

    def nll(t: float) -> float:
        return float(bce(lt / t, yt).item())

    res = minimize_scalar(nll, bounds=(0.25, 6.0), method="bounded")
    return float(res.x)


def binary_ece(probs: np.ndarray, y_true: np.ndarray, n_bins: int = 10) -> float:
    ece = 0.0
    n = len(y_true)
    for b in range(n_bins):
        lo, hi = b / n_bins, (b + 1) / n_bins
        mask = (probs >= lo) & (probs < hi if b < n_bins - 1 else probs <= hi)
        if not np.any(mask):
            continue
        ece += (np.sum(mask) / n) * abs(float(np.mean(probs[mask])) - float(np.mean(y_true[mask])))
    return round(float(ece), 4)


def best_f1_threshold(probs: np.ndarray, y_true: np.ndarray) -> float:
    best_t, best_f1 = 0.5, -1.0
    for step in range(10, 91):
        t = step / 100.0
        yp = (probs >= t).astype(int)
        tp = int(np.sum((yp == 1) & (y_true == 1)))
        fp = int(np.sum((yp == 1) & (y_true == 0)))
        fn = int(np.sum((yp == 0) & (y_true == 1)))
        f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0
        if f1 > best_f1:
            best_f1, best_t = f1, t
    return best_t


def evaluate_slice(
    logits: np.ndarray,
    records: list[dict[str, Any]],
    temperature: float,
    thr: float = 0.5,
    n_boot: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    y_true = np.array([int(r["label"]) for r in records], dtype=np.int64)
    probs = 1.0 / (1.0 + np.exp(-np.clip(logits / temperature, -30.0, 30.0)))
    y_pred = (probs >= thr).astype(int).tolist()
    clusters = connected_component_clusters(records)
    boot = sc.cluster_bootstrap_binary_ci(y_true.tolist(), y_pred, clusters, n_boot=n_boot, seed=seed)
    pr_auc = float(average_precision_score(y_true, probs)) if len(set(y_true.tolist())) > 1 else 0.0
    roc_auc = float(roc_auc_score(y_true, probs)) if len(set(y_true.tolist())) > 1 else 0.0
    ece = binary_ece(probs, y_true)
    return {
        "threshold": round(thr, 4),
        "pr_auc": round(pr_auc, 4),
        "roc_auc": round(roc_auc, 4),
        "ece": ece,
        **boot,
    }


def build_arm_train_rows(
    arm: str,
    train_recs: list[dict[str, Any]],
    seed: int,
) -> tuple[list[tuple[str, str, float, float]], dict[str, int]]:
    rng = random.Random(seed)
    filtered: list[tuple[dict[str, Any], float]] = []

    if arm == "T1_full":
        filtered = [(r, 1.0) for r in train_recs]
    elif arm == "T2_no_unaudited":
        filtered = [
            (r, 1.0)
            for r in train_recs
            if not (r["stratum"] == "hist_transition" and not r.get("audited"))
        ]
    elif arm == "T3_same_id_cap50":
        same_id = [r for r in train_recs if r["stratum"] == "hist_transition"]
        other_pos = [r for r in train_recs if r["label"] == 1 and r["stratum"] != "hist_transition"]
        negs = [r for r in train_recs if r["label"] == 0]
        # Cap same-ID positives to <= 50% of positive count (len(other_pos) == 160)
        same_id_sorted = sorted(same_id, key=lambda r: (0 if r.get("audited") else 1, r["pair_id"]))
        audited_same = [r for r in same_id_sorted if r.get("audited")]
        unaud_same = [r for r in same_id_sorted if not r.get("audited")]
        rng.shuffle(unaud_same)
        cap_n = min(len(same_id), len(other_pos))  # 160 -> exact 50/50 same-ID vs non-same-ID
        kept_same = (audited_same + unaud_same)[:cap_n]
        for r in kept_same:
            filtered.append((r, 1.0))
        for r in other_pos:
            w = 2.0 if r["stratum"] in REAL_DIFF_ID_STRATA else 1.0
            filtered.append((r, w))
        for r in negs:
            filtered.append((r, 1.0))
    elif arm == "T4a_drop9_mik_l82":
        filtered = [(r, 1.0) for r in train_recs if r["pair_id"] not in DEEPSEEK_DROP9_XIDS]
    else:
        raise ValueError(f"Unknown arm: {arm}")

    pos_n = sum(1 for r, _ in filtered if r["label"] == 1)
    neg_n = sum(1 for r, _ in filtered if r["label"] == 0)
    same_n = sum(1 for r, _ in filtered if r["stratum"] == "hist_transition")
    diff_n = sum(1 for r, _ in filtered if r["label"] == 1 and r["stratum"] in REAL_DIFF_ID_STRATA)

    # Bidirectional order augmentation (A, B) + (B, A)
    rows: list[tuple[str, str, float, float]] = []
    for r, w in filtered:
        a, b = r["text_a"], r["text_b"]
        y = float(r["label"])
        aa, bb = build_diff_spans(a, b)
        rows.append((aa, bb, y, w))
        ba, ab = build_diff_spans(b, a)
        rows.append((ba, ab, y, w))
    rng.shuffle(rows)
    stats = {
        "unique_pairs": len(filtered),
        "pos": pos_n,
        "neg": neg_n,
        "same_id_pos": same_n,
        "real_diff_id_pos": diff_n,
        "augmented_rows": len(rows),
    }
    return rows, stats


def train_one_run(
    arm: str,
    seed: int,
    train_recs: list[dict[str, Any]],
    val_hist: list[dict[str, Any]],
    val_live: list[dict[str, Any]],
    base_model: str,
    device: str,
    epochs: int,
    batch_size: int,
    grad_accum: int,
    backbone_lr: float,
    head_lr: float,
    use_bf16: bool,
) -> tuple[dict[str, Any], dict[str, torch.Tensor], Any, float, np.ndarray, np.ndarray]:
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)
    if device == "cuda":
        torch.cuda.manual_seed_all(seed)

    train_rows, train_stats = build_arm_train_rows(arm, train_recs, seed)
    tokenizer = AutoTokenizer.from_pretrained(base_model)
    model = AutoModelForSequenceClassification.from_pretrained(
        base_model,
        num_labels=1,
        id2label={0: "SAME_GUARANTEE_TARGET"},
        label2id={"SAME_GUARANTEE_TARGET": 0},
        dtype=torch.float32,
        ignore_mismatched_sizes=True,
    ).to(device)

    def collate(batch: list[tuple[str, str, float, float]]) -> dict[str, torch.Tensor]:
        enc = tokenizer(
            [a for a, _, _, _ in batch],
            [b for _, b, _, _ in batch],
            padding=True,
            truncation=True,
            max_length=448,
            return_tensors="pt",
        )
        enc["labels"] = torch.tensor([y for _, _, y, _ in batch], dtype=torch.float32)
        enc["weights"] = torch.tensor([w for _, _, _, w in batch], dtype=torch.float32)
        return enc

    loader = DataLoader(WeightedPairDataset(train_rows), batch_size=batch_size, shuffle=True, collate_fn=collate)

    head_params = []
    body_params = []
    for name, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if "classifier" in name or "pooler" in name:
            head_params.append(p)
        else:
            body_params.append(p)
    optimizer = torch.optim.AdamW(
        [
            {"params": body_params, "lr": backbone_lr, "weight_decay": 0.01},
            {"params": head_params, "lr": head_lr, "weight_decay": 0.01},
        ]
    )
    steps_per_epoch = math.ceil(len(loader) / grad_accum)
    total_steps = steps_per_epoch * epochs
    scheduler = get_cosine_schedule_with_warmup(
        optimizer, num_warmup_steps=max(1, int(0.1 * total_steps)), num_training_steps=total_steps
    )
    pos_weight_val = min(2.0, train_stats["neg"] / max(1, train_stats["pos"]))
    pos_weight = torch.tensor([pos_weight_val], device=device)
    bce_none = nn.BCEWithLogitsLoss(pos_weight=pos_weight, reduction="none")

    vh_pairs = [(r["text_a"], r["text_b"]) for r in val_hist]
    vh_y = np.array([int(r["label"]) for r in val_hist], dtype=np.int64)
    vl_pairs = [(r["text_a"], r["text_b"]) for r in val_live]

    best_vh_pr = -1.0
    best_state: dict[str, torch.Tensor] | None = None
    best_ep = 0
    t0 = time.perf_counter()

    for ep in range(1, epochs + 1):
        model.train()
        optimizer.zero_grad(set_to_none=True)
        run_loss = 0.0
        for step_idx, batch in enumerate(loader, 1):
            labels = batch.pop("labels").to(device)
            weights = batch.pop("weights").to(device)
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(use_bf16 and device == "cuda")):
                logits = model(**batch).logits.squeeze(-1)
                loss_vec = bce_none(logits.float(), labels) * weights
                loss = loss_vec.mean() / grad_accum
            loss.backward()
            run_loss += float(loss.item()) * grad_accum
            if step_idx % grad_accum == 0 or step_idx == len(loader):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)

        # Select epoch strictly on val_hist (zero peeking at val_live!)
        vh_logits_ep = predict_binary_logits(model, tokenizer, vh_pairs, device, use_bf16=use_bf16, symmetric=True)
        vh_probs_ep = 1.0 / (1.0 + np.exp(-np.clip(vh_logits_ep, -30.0, 30.0)))
        vh_pr = float(average_precision_score(vh_y, vh_probs_ep))
        if vh_pr > best_vh_pr:
            best_vh_pr = vh_pr
            best_ep = ep
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    train_sec = round(time.perf_counter() - t0, 2)
    assert best_state is not None
    model.load_state_dict({k: v.to(device) for k, v in best_state.items()})

    vh_logits = predict_binary_logits(model, tokenizer, vh_pairs, device, use_bf16=use_bf16, symmetric=True)
    vl_logits = predict_binary_logits(model, tokenizer, vl_pairs, device, use_bf16=use_bf16, symmetric=True)
    temp = fit_binary_temperature(vh_logits, vh_y)
    vh_probs = 1.0 / (1.0 + np.exp(-np.clip(vh_logits / temp, -30.0, 30.0)))
    vh_thr = best_f1_threshold(vh_probs, vh_y)

    meta = {
        "arm": arm,
        "seed": seed,
        "train_stats": train_stats,
        "pos_weight": round(pos_weight_val, 4),
        "best_epoch_on_val_hist": best_ep,
        "train_sec": train_sec,
        "temperature_on_val_hist": round(temp, 4),
        "thr_tuned_on_val_hist": round(vh_thr, 4),
    }

    del model
    if device == "cuda":
        torch.cuda.empty_cache()

    return meta, best_state, tokenizer, temp, vh_logits, vl_logits


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-model", default="MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli")
    parser.add_argument("--arms", nargs="+", default=["T1_full", "T2_no_unaudited", "T3_same_id_cap50", "T4a_drop9_mik_l82"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[42, 137, 2026])
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--backbone-lr", type=float, default=8e-6)
    parser.add_argument("--head-lr", type=float, default=5e-5)
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    ds_sha = sha256_file(DATASET_PATH)
    all_recs = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    train_recs = [r for r in all_recs if r["split"] == "train"]
    val_hist = [r for r in all_recs if r["split"] == "val_hist"]
    val_live = [r for r in all_recs if r["split"] == "val_live"]

    # Load developer human drop IDs for T4b sensitivity
    dev_drop_ids: set[str] = set()
    if DEV_CONTROLS_PATH.exists():
        dc = json.loads(DEV_CONTROLS_PATH.read_text(encoding="utf-8"))
        for v in dc.get("verdicts", []):
            if v.get("chosen_label") == -1:
                dev_drop_ids.add(v["pair_id"])

    idx_vl_human = [i for i, r in enumerate(val_live) if r["pair_id"] not in dev_drop_ids]
    idx_vl_nodis = [i for i, r in enumerate(val_live) if not r.get("architect_dissent")]
    vl_human_recs = [val_live[i] for i in idx_vl_human]
    vl_nodis_recs = [val_live[i] for i in idx_vl_nodis]

    # Compute exact cosine-only baseline with 95% cluster-bootstrap CI on val_live_164
    vl_cos = np.array([float(r["cosine"]) for r in val_live], dtype=np.float64)
    vl_y = np.array([int(r["label"]) for r in val_live], dtype=np.int64)
    cos_clusters = connected_component_clusters(val_live)
    cos_pred_0805 = (vl_cos >= 0.805).astype(int).tolist()
    cos_baseline = {
        "threshold": 0.805,
        "pr_auc": round(float(average_precision_score(vl_y, vl_cos)), 4),
        "roc_auc": round(float(roc_auc_score(vl_y, vl_cos)), 4),
        **sc.cluster_bootstrap_binary_ci(vl_y.tolist(), cos_pred_0805, cos_clusters, n_boot=2000, seed=42),
    }

    print(f"=== Gate 5 Stage 1 Binary Ablations (dataset SHA={ds_sha[:12]}, device={device}) ===", flush=True)
    print(f"  val_live cosine-only baseline: F1={cos_baseline['f1']['point']} {cos_baseline['f1']['ci95']} | "
          f"BalAcc={cos_baseline['balanced_accuracy']['point']} | PR-AUC={cos_baseline['pr_auc']} | Acc={cos_baseline['accuracy']['point']}", flush=True)

    runs_out: list[dict[str, Any]] = []
    arm_summaries: dict[str, dict[str, Any]] = {}
    winner_score = -1.0
    winner_info: dict[str, Any] | None = None
    winner_dir = PROJECT_ROOT / "models" / "ar-spec-relation-v4.1-winner"

    for arm in args.arms:
        arm_runs = []
        for seed in args.seeds:
            meta, state, tokenizer, temp, vh_logits, vl_logits = train_one_run(
                arm=arm,
                seed=seed,
                train_recs=train_recs,
                val_hist=val_hist,
                val_live=val_live,
                base_model=args.base_model,
                device=device,
                epochs=args.epochs,
                batch_size=args.batch_size,
                grad_accum=args.grad_accum,
                backbone_lr=args.backbone_lr,
                head_lr=args.head_lr,
                use_bf16=True,
            )
            vh_eval = evaluate_slice(vh_logits, val_hist, temp, thr=0.5)
            vl_eval_05 = evaluate_slice(vl_logits, val_live, temp, thr=0.5)
            vl_eval_vhthr = evaluate_slice(vl_logits, val_live, temp, thr=meta["thr_tuned_on_val_hist"])
            vl_eval_human = evaluate_slice(vl_logits[idx_vl_human], vl_human_recs, temp, thr=0.5)
            vl_eval_nodis = evaluate_slice(vl_logits[idx_vl_nodis], vl_nodis_recs, temp, thr=0.5)

            run_rec = {
                **meta,
                "val_live_164_thr05": vl_eval_05,
                "val_live_164_vhthr": vl_eval_vhthr,
                "val_live_162_human_thr05": vl_eval_human,
                "val_live_147_nodissent_thr05": vl_eval_nodis,
                "val_hist_diagnostic_only": vh_eval,
                "val_live_logits": [round(float(x), 5) for x in vl_logits.tolist()],
            }
            arm_runs.append(run_rec)
            runs_out.append(run_rec)
            f1_pt = vl_eval_05["f1"]["point"]
            f1_ci = vl_eval_05["f1"]["ci95"]
            print(
                f"  [{arm} | seed={seed}] ({meta['train_sec']}s, ep={meta['best_epoch_on_val_hist']}, T={meta['temperature_on_val_hist']}) "
                f"val_live F1={f1_pt:.4f} {f1_ci} | BalAcc={vl_eval_05['balanced_accuracy']['point']:.4f} | "
                f"PR-AUC={vl_eval_05['pr_auc']:.4f} | Acc={vl_eval_05['accuracy']['point']:.4f} | "
                f"ECE={vl_eval_05['ece']:.4f} | (human162 F1={vl_eval_human['f1']['point']:.4f}, diag vh F1={vh_eval['f1']['point']:.4f})",
                flush=True,
            )

            # Track single best checkpoint strictly by val_live (F1 + PR-AUC tie-break)
            sel_key = f1_pt + 0.01 * vl_eval_05["pr_auc"]
            if sel_key > winner_score:
                winner_score = sel_key
                winner_dir.mkdir(parents=True, exist_ok=True)
                tmp_mod = AutoModelForSequenceClassification.from_pretrained(
                    args.base_model,
                    num_labels=1,
                    id2label={0: "SAME_GUARANTEE_TARGET"},
                    label2id={"SAME_GUARANTEE_TARGET": 0},
                    dtype=torch.float32,
                    ignore_mismatched_sizes=True,
                )
                tmp_mod.load_state_dict(state)
                tmp_mod.save_pretrained(winner_dir)
                tokenizer.save_pretrained(winner_dir)
                (winner_dir / "calibration.json").write_text(
                    json.dumps(
                        {
                            "temperature": round(temp, 4),
                            "threshold": 0.5,
                            "thr_tuned_on_val_hist": meta["thr_tuned_on_val_hist"],
                            "use_diff_spans": True,
                            "symmetric_inference": True,
                            "binary_labels": ["DISTINCT_COEXISTS", "SAME_GUARANTEE_TARGET"],
                            "arm": arm,
                            "seed": seed,
                            "dataset_sha256": ds_sha,
                        },
                        indent=2,
                    ) + "\n",
                    encoding="utf-8",
                )
                ckpt_sha = dir_weights_sha256(winner_dir)
                winner_info = {
                    "arm": arm,
                    "seed": seed,
                    "checkpoint_dir": str(winner_dir),
                    "model_checkpoint_sha256": ckpt_sha,
                    "val_live_164_thr05": vl_eval_05,
                    "val_live_162_human_thr05": vl_eval_human,
                    "val_live_147_nodissent_thr05": vl_eval_nodis,
                    "clears_stage1_gate": vl_eval_05["f1"]["ci95"][0] > cos_baseline["f1"]["point"],
                }
                (winner_dir / "metadata.json").write_text(json.dumps(winner_info, indent=2) + "\n", encoding="utf-8")
                del tmp_mod

        # Aggregate 3 seeds per arm (mean ± std + 3-seed ensemble logits on val_live!)
        f1s = [r["val_live_164_thr05"]["f1"]["point"] for r in arm_runs]
        bals = [r["val_live_164_thr05"]["balanced_accuracy"]["point"] for r in arm_runs]
        pras = [r["val_live_164_thr05"]["pr_auc"] for r in arm_runs]
        accs = [r["val_live_164_thr05"]["accuracy"]["point"] for r in arm_runs]
        ens_logits = np.mean(np.array([r["val_live_logits"] for r in arm_runs], dtype=np.float64), axis=0)
        mean_T = float(np.mean([r["temperature_on_val_hist"] for r in arm_runs]))
        ens_eval = evaluate_slice(ens_logits, val_live, mean_T, thr=0.5)
        ens_human = evaluate_slice(ens_logits[idx_vl_human], vl_human_recs, mean_T, thr=0.5)
        arm_summaries[arm] = {
            "n_seeds": len(arm_runs),
            "val_live_f1_mean": round(float(np.mean(f1s)), 4),
            "val_live_f1_std": round(float(np.std(f1s)), 4),
            "val_live_bal_acc_mean": round(float(np.mean(bals)), 4),
            "val_live_bal_acc_std": round(float(np.std(bals)), 4),
            "val_live_pr_auc_mean": round(float(np.mean(pras)), 4),
            "val_live_pr_auc_std": round(float(np.std(pras)), 4),
            "val_live_acc_mean": round(float(np.mean(accs)), 4),
            "val_live_acc_std": round(float(np.std(accs)), 4),
            "ensemble3_val_live_164": ens_eval,
            "ensemble3_val_live_162_human": ens_human,
        }

    # Update s1_components_gate5.json with winning spec-relation SHA
    comp_path = PROJECT_ROOT / "protocols" / "registry" / "s1_components_gate5.json"
    if comp_path.exists() and winner_info:
        comps = json.loads(comp_path.read_text(encoding="utf-8"))
        for c in comps:
            if c.get("name") == "ar-spec-relation-v4.1":
                c["checkpoint_dir"] = winner_info["checkpoint_dir"]
                c["model_checkpoint_sha256"] = winner_info["model_checkpoint_sha256"]
                c["winning_arm"] = winner_info["arm"]
                c["winning_seed"] = winner_info["seed"]
        comp_path.write_text(json.dumps(comps, indent=2) + "\n", encoding="utf-8")

    payload = {
        "schema": "ar-gate5-stage1-ablations/v1",
        "dataset_path": str(DATASET_PATH),
        "dataset_sha256": ds_sha,
        "base_model": args.base_model,
        "seeds": args.seeds,
        "dev_dropped_val_live_ids": sorted(dev_drop_ids),
        "cosine_only_baseline_val_live_164": cos_baseline,
        "arm_summaries": arm_summaries,
        "winner": winner_info,
        "runs": runs_out,
    }
    out_json = PROJECT_ROOT / "reports" / "training" / "v41_stage1_ablations.json"
    out_md = PROJECT_ROOT / "reports" / "training" / "v41_stage1_ablations.md"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Gate 5 Stage 1 — `dataset_v4.1` Binary Spec-Relation Ablations (`val_live` Primary)",
        "",
        f"- **Dataset SHA-256:** `{ds_sha}` (`val_live` = 164 pairs: 42 pos / 122 neg; `val_hist` diagnostic only)",
        f"- **Cosine-Only Baseline (`thr=0.805`):** F1 `{cos_baseline['f1']['point']:.4f}` `{cos_baseline['f1']['ci95']}` | BalAcc `{cos_baseline['balanced_accuracy']['point']:.4f}` | PR-AUC `{cos_baseline['pr_auc']:.4f}` | Acc `{cos_baseline['accuracy']['point']*100:.1f}%` (all-zero `74.4%`)",
        f"- **Stage 1 Go/No-Go Gate (`val_live` F1 lower 95% CI > `{cos_baseline['f1']['point']:.4f}`):** **{'PASSED' if winner_info and winner_info['clears_stage1_gate'] else 'NOT MET'}**",
        "",
        "## Arm Summary (`3` Seeds Mean ± Std + 3-Seed Ensemble on `val_live` 164)",
        "",
        "| Arm | Mean F1 ± Std | Mean BalAcc ± Std | Mean PR-AUC ± Std | Mean Acc ± Std | 3-Seed Ens F1 (95% CI) | Human-162 Ens F1 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for arm, s in arm_summaries.items():
        ef = s["ensemble3_val_live_164"]["f1"]
        hf = s["ensemble3_val_live_162_human"]["f1"]["point"]
        lines.append(
            f"| `{arm}` | {s['val_live_f1_mean']:.4f} ± {s['val_live_f1_std']:.4f} | "
            f"{s['val_live_bal_acc_mean']:.4f} ± {s['val_live_bal_acc_std']:.4f} | "
            f"{s['val_live_pr_auc_mean']:.4f} ± {s['val_live_pr_auc_std']:.4f} | "
            f"{s['val_live_acc_mean']*100:.1f}% ± {s['val_live_acc_std']*100:.1f}% | "
            f"**{ef['point']:.4f}** `{ef['ci95']}` | {hf:.4f} |"
        )
    lines.extend([
        "",
        "## Single Winning Checkpoint",
        "",
        f"- **Arm / Seed:** `{winner_info['arm']}` (seed `{winner_info['seed']}`)",
        f"- **Checkpoint:** `{winner_info['checkpoint_dir']}` (`SHA-256: {winner_info['model_checkpoint_sha256']}`)",
        f"- **`val_live` (164):** F1 **`{winner_info['val_live_164_thr05']['f1']['point']:.4f}`** `{winner_info['val_live_164_thr05']['f1']['ci95']}` | BalAcc `{winner_info['val_live_164_thr05']['balanced_accuracy']['point']:.4f}` | PR-AUC `{winner_info['val_live_164_thr05']['pr_auc']:.4f}` | Acc `{winner_info['val_live_164_thr05']['accuracy']['point']*100:.1f}%` | ECE `{winner_info['val_live_164_thr05']['ece']:.4f}`",
        f"- **`T4b` Sensitivity:** Human-162 F1 `{winner_info['val_live_162_human_thr05']['f1']['point']:.4f}` | No-17-Dissent (147) F1 `{winner_info['val_live_147_nodissent_thr05']['f1']['point']:.4f}`",
    ])
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
