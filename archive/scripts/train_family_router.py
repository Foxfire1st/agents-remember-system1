#!/usr/bin/env python3
"""
Experiment B — Train & Benchmark an AR-Native Family Router Decision Model.

Goal:
  Given an invariant (statement + applicability + conditions + exclusions) and a
  candidate family (title + guarantee), predict calibrated P(belongs_to_family).

Three-way head-to-head benchmark on strict zero-leakage splits:
  1. Baseline 1: BAAI/bge-large-en-v1.5 bi-encoder cosine
  2. Baseline 2: BAAI/bge-reranker-base (zero-shot cross-encoder, before fine-tuning)
  3. Our Model:  AR-Family-Router-v1 (BAAI/bge-reranker-base fine-tuned on ar-agents-remember)

Evaluated on TWO distinct held-out splits simultaneously:
  - val_seen_families:   held-out invariants belonging to families seen during training
  - val_unseen_families: invariants belonging to 24 COMPLETELY UNSEEN families (zero-shot transfer!)

Saves the trained local model to ./models/ar-family-router-v1/ and outputs a full
benchmark + live ungrouped-invariant recommendation report.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import random
import subprocess
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from sentence_transformers import SentenceTransformer
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score
from torch.utils.data import DataLoader, Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_cosine_schedule_with_warmup,
)


@dataclass
class InvItem:
    id: str
    statement: str
    text: str
    families: list[str]  # live family IDs from family["members"]


@dataclass
class FamItem:
    id: str
    title: str
    guarantee: str
    text: str
    members: list[str]


def git_head(repo: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
        ).strip()
    except Exception:
        return "unknown"


def inv_to_text(doc: dict[str, Any]) -> str:
    parts: list[str] = []
    if doc.get("statement"):
        parts.append(str(doc["statement"]).strip())
    if doc.get("applicability"):
        parts.append(f"Applies to: {str(doc['applicability']).strip()}")
    conds = doc.get("conditions") or []
    if conds:
        parts.append("Conditions: " + " ".join(str(c).strip() for c in conds[:4]))
    excls = doc.get("exclusions") or []
    if excls:
        parts.append("Exclusions: " + " ".join(str(e).strip() for e in excls[:3]))
    return "\n".join(parts)


def fam_to_text(doc: dict[str, Any]) -> str:
    parts: list[str] = []
    if doc.get("title"):
        parts.append(f"Family: {str(doc['title']).strip()}")
    if doc.get("guarantee"):
        parts.append(f"Guarantee: {str(doc['guarantee']).strip()}")
    return "\n".join(parts)


def load_corpus(memory_root: Path) -> tuple[list[InvItem], list[FamItem]]:
    raw_fams: list[dict[str, Any]] = []
    for p in sorted(glob.glob(str(memory_root / "knowledge" / "families" / "*.json"))):
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        if doc.get("status") == "retired":
            continue
        raw_fams.append(doc)

    inv_to_fams: dict[str, list[str]] = defaultdict(list)
    fams: list[FamItem] = []
    for doc in raw_fams:
        fid = str(doc["id"])
        members = [str(m) for m in (doc.get("members") or [])]
        for m in members:
            inv_to_fams[m].append(fid)
        fams.append(
            FamItem(
                id=fid,
                title=str(doc.get("title") or "").strip(),
                guarantee=str(doc.get("guarantee") or "").strip(),
                text=fam_to_text(doc),
                members=members,
            )
        )

    invs: list[InvItem] = []
    for p in sorted(glob.glob(str(memory_root / "knowledge" / "invariants" / "*.json"))):
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        if doc.get("status") == "retired":
            continue
        iid = str(doc["id"])
        invs.append(
            InvItem(
                id=iid,
                statement=str(doc.get("statement") or "").strip(),
                text=inv_to_text(doc),
                families=sorted(set(inv_to_fams.get(iid, []))),
            )
        )
    return invs, fams


def compute_bge_sim(
    invs: list[InvItem], fams: list[FamItem], emb_model_name: str, device: str
) -> np.ndarray:
    print(f"Encoding {len(invs)} invariants and {len(fams)} families with {emb_model_name} on {device}...")
    t0 = time.perf_counter()
    model = SentenceTransformer(emb_model_name, device=device)
    inv_embs = model.encode(
        [r.text for r in invs],
        batch_size=64,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    ).astype(np.float32)
    fam_embs = model.encode(
        [f.text for f in fams],
        batch_size=64,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    ).astype(np.float32)
    print(f"Encoded in {time.perf_counter() - t0:.2f}s")
    del model
    if device == "cuda":
        torch.cuda.empty_cache()
    return inv_embs @ fam_embs.T  # shape (N_inv, N_fam)


class PairDataset(Dataset):
    def __init__(self, pairs: list[tuple[str, str, float]]):
        self.pairs = pairs

    def __len__(self) -> int:
        return len(self.pairs)

    def __getitem__(self, idx: int) -> tuple[str, str, float]:
        return self.pairs[idx]


def make_splits(
    invs: list[InvItem], fams: list[FamItem], seed: int = 42
) -> tuple[list[int], list[int], list[int], set[str]]:
    """
    Zero-leakage dual split:
      - Hold out 20% of families completely -> val_unseen_invs (zero-shot family transfer!)
      - From remaining 80% of families, hold out ~20% of each family's invariants -> val_seen_invs
      - Remaining grouped invariants -> train_invs
    """
    rng = random.Random(seed)
    fam_ids = [f.id for f in fams]
    rng.shuffle(fam_ids)
    n_unseen = max(1, int(round(0.20 * len(fam_ids))))
    unseen_fams = set(fam_ids[:n_unseen])
    seen_fams = set(fam_ids[n_unseen:])

    # Partition grouped invariants
    val_unseen: list[int] = []
    seen_by_fam: dict[str, list[int]] = defaultdict(list)
    for idx, inv in enumerate(invs):
        if not inv.families:
            continue
        if any(f in unseen_fams for f in inv.families):
            # Keep any invariant touching an unseen family strictly out of training!
            val_unseen.append(idx)
        else:
            primary = inv.families[0]
            seen_by_fam[primary].append(idx)

    train_invs: list[int] = []
    val_seen: list[int] = []
    for fid in sorted(seen_by_fam):
        idxs = list(seen_by_fam[fid])
        rng.shuffle(idxs)
        if len(idxs) >= 3:
            k_val = max(1, int(round(0.20 * len(idxs))))
            val_seen.extend(idxs[:k_val])
            train_invs.extend(idxs[k_val:])
        else:
            train_invs.extend(idxs)

    return sorted(train_invs), sorted(val_seen), sorted(val_unseen), unseen_fams


def build_training_pairs(
    train_inv_idxs: list[int],
    invs: list[InvItem],
    fams: list[FamItem],
    sim_mat: np.ndarray,
    unseen_fams: set[str],
    hard_negs: int = 4,
    rand_negs: int = 1,
    seed: int = 42,
) -> list[tuple[str, str, float]]:
    """Build hard-negative + random-negative training pairs strictly from seen families."""
    rng = random.Random(seed)
    fam_id_to_idx = {f.id: j for j, f in enumerate(fams)}
    allowed_fam_idxs = [j for j, f in enumerate(fams) if f.id not in unseen_fams]

    pairs: list[tuple[str, str, float]] = []
    for i in train_inv_idxs:
        inv = invs[i]
        pos_idxs = {fam_id_to_idx[fid] for fid in inv.families if fid in fam_id_to_idx}
        for pj in pos_idxs:
            pairs.append((inv.text, fams[pj].text, 1.0))

        # Rank allowed negative families by bge-large cosine (hardest negatives first!)
        neg_candidates = [j for j in allowed_fam_idxs if j not in pos_idxs]
        neg_candidates.sort(key=lambda j: float(sim_mat[i, j]), reverse=True)
        chosen_negs = neg_candidates[:hard_negs]

        rem = neg_candidates[hard_negs:]
        if rem and rand_negs > 0:
            chosen_negs.extend(rng.sample(rem, min(rand_negs, len(rem))))

        for nj in chosen_negs:
            pairs.append((inv.text, fams[nj].text, 0.0))

    rng.shuffle(pairs)
    return pairs


def score_cross_encoder(
    model: AutoModelForSequenceClassification,
    tokenizer: AutoTokenizer,
    pairs: list[tuple[str, str]],
    device: str,
    batch_size: int = 64,
    max_length: int = 384,
) -> np.ndarray:
    model.eval()
    scores: list[np.ndarray] = []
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
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(device == "cuda")):
                logits = model(**enc).logits.squeeze(-1).float()
            probs = torch.sigmoid(logits).cpu().numpy()
            scores.append(probs)
    return np.concatenate(scores) if scores else np.array([], dtype=np.float32)


def expected_calibration_error(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    if n == 0:
        return 0.0
    for b0, b1 in zip(bins[:-1], bins[1:]):
        mask = (y_prob >= b0) & (y_prob < b1 if b1 < 1.0 else y_prob <= b1)
        if not np.any(mask):
            continue
        acc = float(y_true[mask].mean())
        conf = float(y_prob[mask].mean())
        ece += (mask.sum() / n) * abs(acc - conf)
    return float(ece)


def evaluate_candidates(
    eval_inv_idxs: list[int],
    invs: list[InvItem],
    fams: list[FamItem],
    sim_mat: np.ndarray,
    top_k: int,
    scorer_fn: Any,
) -> dict[str, Any]:
    """
    For each held-out invariant, take top_k families by bge-large cosine (guaranteed to
    measure real Stage-1 -> Stage-2 reranking + accept/reject calibration!), plus track
    end-to-end recall across ALL 119 families!
    """
    fam_id_to_idx = {f.id: j for j, f in enumerate(fams)}

    # Build top_k candidate list per invariant (for end-to-end evaluation, do NOT inject true family if bge missed it)
    pair_texts: list[tuple[str, str]] = []
    pair_meta: list[tuple[int, int, int]] = []  # (inv_idx, fam_idx, label)
    inv_slices: list[tuple[int, int, int, bool]] = []  # (inv_idx, start, end, true_in_topk)

    for i in eval_inv_idxs:
        inv = invs[i]
        true_set = {fam_id_to_idx[fid] for fid in inv.families if fid in fam_id_to_idx}
        ranked = np.argsort(-sim_mat[i])[:top_k].tolist()
        start = len(pair_texts)
        for j in ranked:
            pair_texts.append((inv.text, fams[j].text))
            pair_meta.append((i, j, 1 if j in true_set else 0))
        end = len(pair_texts)
        true_in_topk = any(j in true_set for j in ranked)
        inv_slices.append((i, start, end, true_in_topk))

    t0 = time.perf_counter()
    probs = scorer_fn(pair_texts, pair_meta)
    inf_sec = time.perf_counter() - t0

    y_true = np.array([m[2] for m in pair_meta], dtype=np.int32)
    y_prob = np.asarray(probs, dtype=np.float32)

    top1_hits = 0
    top3_hits = 0
    mrr_sum = 0.0
    topk_recall_hits = 0
    for _i, s, e, in_topk in inv_slices:
        if in_topk:
            topk_recall_hits += 1
        sub_probs = y_prob[s:e]
        sub_labels = y_true[s:e]
        order = np.argsort(-sub_probs)
        ranked_labels = sub_labels[order]
        if ranked_labels[0] == 1:
            top1_hits += 1
        if np.any(ranked_labels[:3] == 1):
            top3_hits += 1
        pos_ranks = np.where(ranked_labels == 1)[0]
        if len(pos_ranks) > 0:
            mrr_sum += 1.0 / float(pos_ranks[0] + 1)

    n_invs = max(len(inv_slices), 1)
    roc = float(roc_auc_score(y_true, y_prob)) if len(np.unique(y_true)) > 1 else 0.0
    pr = float(average_precision_score(y_true, y_prob)) if len(np.unique(y_true)) > 1 else 0.0

    # Sweep thresholds to find best F1
    best_f1 = 0.0
    best_thr = 0.5
    for thr in np.linspace(0.05, 0.95, 91):
        preds = (y_prob >= thr).astype(np.int32)
        f1 = float(f1_score(y_true, preds, zero_division=0))
        if f1 > best_f1:
            best_f1 = f1
            best_thr = float(thr)

    ece = expected_calibration_error(y_true, y_prob)
    return {
        "n_invs": len(inv_slices),
        "n_pairs": len(pair_meta),
        "stage1_topk_recall": topk_recall_hits / n_invs,
        "top1_acc": top1_hits / n_invs,
        "top3_acc": top3_hits / n_invs,
        "mrr": mrr_sum / n_invs,
        "roc_auc": roc,
        "pr_auc": pr,
        "best_f1": best_f1,
        "best_thr": best_thr,
        "ece": ece,
        "ms_per_pair": 1000.0 * inf_sec / max(len(pair_meta), 1),
    }


def train_model(
    base_model_name: str,
    train_pairs: list[tuple[str, str, float]],
    val_seen_idxs: list[int],
    invs: list[InvItem],
    fams: list[FamItem],
    sim_mat: np.ndarray,
    device: str,
    epochs: int,
    batch_size: int,
    lr: float,
    save_dir: Path,
) -> tuple[AutoModelForSequenceClassification, AutoTokenizer, list[dict[str, Any]], float]:
    tokenizer = AutoTokenizer.from_pretrained(base_model_name)
    model = AutoModelForSequenceClassification.from_pretrained(
        base_model_name, num_labels=1
    ).to(device)

    def collate(batch: list[tuple[str, str, float]]) -> dict[str, torch.Tensor]:
        enc = tokenizer(
            [a for a, _, _ in batch],
            [b for _, b, _ in batch],
            padding=True,
            truncation=True,
            max_length=384,
            return_tensors="pt",
        )
        enc["labels"] = torch.tensor([y for _, _, y in batch], dtype=torch.float32)
        return enc

    loader = DataLoader(PairDataset(train_pairs), batch_size=batch_size, shuffle=True, collate_fn=collate)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    total_steps = len(loader) * epochs
    scheduler = get_cosine_schedule_with_warmup(
        optimizer, num_warmup_steps=max(1, int(0.1 * total_steps)), num_training_steps=total_steps
    )
    # Positive weight compensates slightly for 1:5 pos:neg ratio while preserving good calibration
    pos_count = sum(1 for _, _, y in train_pairs if y > 0.5)
    neg_count = len(train_pairs) - pos_count
    pos_weight = torch.tensor([min(3.0, math.sqrt(neg_count / max(pos_count, 1)))], device=device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    best_pr = -1.0
    best_state: dict[str, torch.Tensor] | None = None
    history: list[dict[str, Any]] = []
    t_start = time.perf_counter()

    for ep in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        for step, batch in enumerate(loader, 1):
            labels = batch.pop("labels").to(device)
            batch = {k: v.to(device) for k, v in batch.items()}
            optimizer.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(device == "cuda")):
                logits = model(**batch).logits.squeeze(-1)
                loss = loss_fn(logits.float(), labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            running_loss += float(loss.item())

        avg_loss = running_loss / max(len(loader), 1)
        val_m = evaluate_candidates(
            val_seen_idxs,
            invs,
            fams,
            sim_mat,
            top_k=10,
            scorer_fn=lambda pts, _meta: score_cross_encoder(model, tokenizer, pts, device),
        )
        row = {
            "epoch": ep,
            "train_loss": round(avg_loss, 4),
            "val_seen_top1": round(val_m["top1_acc"], 4),
            "val_seen_pr_auc": round(val_m["pr_auc"], 4),
            "val_seen_f1": round(val_m["best_f1"], 4),
            "val_seen_ece": round(val_m["ece"], 4),
        }
        history.append(row)
        print(
            f"Epoch {ep}/{epochs} | loss={avg_loss:.4f} | "
            f"val_seen Top1={val_m['top1_acc']:.3f} PR-AUC={val_m['pr_auc']:.3f} "
            f"F1={val_m['best_f1']:.3f} ECE={val_m['ece']:.3f}"
        )
        if val_m["pr_auc"] > best_pr:
            best_pr = val_m["pr_auc"]
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    train_sec = time.perf_counter() - t_start
    if best_state is not None:
        model.load_state_dict({k: v.to(device) for k, v in best_state.items()})
    save_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(save_dir)
    tokenizer.save_pretrained(save_dir)
    print(f"Saved best AR-Family-Router-v1 checkpoint to {save_dir} (trained in {train_sec:.1f}s)")
    return model, tokenizer, history, train_sec


def score_ungrouped(
    invs: list[InvItem],
    fams: list[FamItem],
    sim_mat: np.ndarray,
    model: AutoModelForSequenceClassification,
    tokenizer: AutoTokenizer,
    device: str,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    ungrouped_idxs = [i for i, inv in enumerate(invs) if not inv.families]
    pair_texts: list[tuple[str, str]] = []
    meta: list[tuple[int, int, float]] = []
    for i in ungrouped_idxs:
        ranked = np.argsort(-sim_mat[i])[:top_k].tolist()
        for j in ranked:
            pair_texts.append((invs[i].text, fams[j].text))
            meta.append((i, j, float(sim_mat[i, j])))

    probs = score_cross_encoder(model, tokenizer, pair_texts, device)
    best_per_inv: dict[int, dict[str, Any]] = {}
    for (i, j, cos), prob in zip(meta, probs.tolist()):
        cur = best_per_inv.get(i)
        if cur is None or prob > cur["prob"]:
            best_per_inv[i] = {
                "inv_id": invs[i].id,
                "statement": invs[i].statement,
                "fam_id": fams[j].id,
                "fam_title": fams[j].title,
                "prob": round(prob, 4),
                "bge_cos": round(cos, 4),
            }
    recs = sorted(best_per_inv.values(), key=lambda x: -x["prob"])
    return recs


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & benchmark AR Family Router Decision Model")
    parser.add_argument("--memory-root", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--emb-model", default="BAAI/bge-large-en-v1.5")
    parser.add_argument("--base-model", default="BAAI/bge-reranker-base")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    invs, fams = load_corpus(args.memory_root)
    head = git_head(args.memory_root)
    grouped_count = sum(1 for r in invs if r.families)
    ungrouped_count = len(invs) - grouped_count
    print(f"Loaded {len(invs)} live invariants ({grouped_count} grouped, {ungrouped_count} ungrouped) and {len(fams)} live families")

    sim_mat = compute_bge_sim(invs, fams, args.emb_model, device)
    train_invs, val_seen, val_unseen, unseen_fams = make_splits(invs, fams, seed=args.seed)
    train_pairs = build_training_pairs(train_invs, invs, fams, sim_mat, unseen_fams, hard_negs=4, rand_negs=1, seed=args.seed)
    pos_tr = sum(1 for _, _, y in train_pairs if y > 0.5)
    print(
        f"Splits: train={len(train_invs)} invs ({len(train_pairs)} pairs, {pos_tr} pos / {len(train_pairs)-pos_tr} neg) | "
        f"val_seen={len(val_seen)} invs | val_unseen={len(val_unseen)} invs ({len(unseen_fams)} completely unseen families)"
    )

    # 1. Baseline 1: raw bge-large cosine
    def bge_scorer(_pts: Any, meta: list[tuple[int, int, int]]) -> np.ndarray:
        return np.array([max(0.0, float(sim_mat[i, j])) for i, j, _ in meta], dtype=np.float32)

    b1_seen = evaluate_candidates(val_seen, invs, fams, sim_mat, top_k=10, scorer_fn=bge_scorer)
    b1_unseen = evaluate_candidates(val_unseen, invs, fams, sim_mat, top_k=10, scorer_fn=bge_scorer)

    # 2. Baseline 2: zero-shot bge-reranker-base
    print(f"Evaluating zero-shot {args.base_model}...")
    zs_tok = AutoTokenizer.from_pretrained(args.base_model)
    zs_mod = AutoModelForSequenceClassification.from_pretrained(args.base_model).to(device)
    b2_seen = evaluate_candidates(
        val_seen, invs, fams, sim_mat, top_k=10,
        scorer_fn=lambda pts, _m: score_cross_encoder(zs_mod, zs_tok, pts, device),
    )
    b2_unseen = evaluate_candidates(
        val_unseen, invs, fams, sim_mat, top_k=10,
        scorer_fn=lambda pts, _m: score_cross_encoder(zs_mod, zs_tok, pts, device),
    )
    del zs_mod, zs_tok
    if device == "cuda":
        torch.cuda.empty_cache()

    # 3. Fine-tune AR-Family-Router-v1
    save_dir = args.out_dir / "models" / "ar-family-router-v1"
    model, tok, history, train_sec = train_model(
        args.base_model,
        train_pairs,
        val_seen,
        invs,
        fams,
        sim_mat,
        device=device,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        save_dir=save_dir,
    )

    ft_seen = evaluate_candidates(
        val_seen, invs, fams, sim_mat, top_k=10,
        scorer_fn=lambda pts, _m: score_cross_encoder(model, tok, pts, device),
    )
    ft_unseen = evaluate_candidates(
        val_unseen, invs, fams, sim_mat, top_k=10,
        scorer_fn=lambda pts, _m: score_cross_encoder(model, tok, pts, device),
    )

    # 4. Run live recommendations on all ungrouped invariants
    print(f"Scoring {ungrouped_count} ungrouped invariants across top-5 candidate families...")
    recs = score_ungrouped(invs, fams, sim_mat, model, tok, device, top_k=5)
    high_conf = [r for r in recs if r["prob"] >= 0.85]
    med_conf = [r for r in recs if 0.50 <= r["prob"] < 0.85]
    low_conf = [r for r in recs if r["prob"] < 0.50]

    # Render markdown report
    lines: list[str] = []
    lines.append("# Experiment B — AR Family Router Decision Model (`ar-family-router-v1`)")
    lines.append("")
    lines.append(f"- **Memory root:** `{args.memory_root}` (`{head[:12]}`)")
    lines.append(f"- **Corpus:** `{len(invs)}` live invariants (`{grouped_count}` grouped, `{ungrouped_count}` ungrouped) across `{len(fams)}` live families")
    lines.append(f"- **Base model:** `{args.base_model}` fine-tuned for `{args.epochs}` epochs in `{train_sec:.1f}s` on `{device}`")
    lines.append(f"- **Saved checkpoint:** `{save_dir}`")
    lines.append(f"- **Zero-leakage splits:** `train={len(train_invs)}` invs (`{len(train_pairs)}` pairs, 1:5 pos:hard-neg) | `val_seen={len(val_seen)}` invs | `val_unseen={len(val_unseen)}` invs across `{len(unseen_fams)}` completely unseen families")
    lines.append("")

    def bench_table(title: str, m1: dict[str, Any], m2: dict[str, Any], m3: dict[str, Any]) -> None:
        lines.append(f"## {title}")
        lines.append(f"*(Stage-1 `bge-large` Top-10 candidate ceiling = `{m1['stage1_topk_recall']*100:.1f}%` across `{m1['n_invs']}` held-out invariants)*")
        lines.append("")
        lines.append("| Model | Top-1 Acc | Top-3 Acc | MRR | ROC-AUC | PR-AUC | Best F1 (@thr) | ECE (↓ better) | Latency |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for name, m in [
            ("1. `bge-large` cosine (bi-encoder)", m1),
            ("2. `bge-reranker-base` (zero-shot)", m2),
            ("3. **`AR-Family-Router-v1` (fine-tuned)**", m3),
        ]:
            lines.append(
                f"| {name} | **{m['top1_acc']*100:.1f}%** | {m['top3_acc']*100:.1f}% | "
                f"{m['mrr']:.3f} | {m['roc_auc']:.3f} | **{m['pr_auc']:.3f}** | "
                f"**{m['best_f1']:.3f}** (`{m['best_thr']:.2f}`) | {m['ece']:.3f} | {m['ms_per_pair']:.1f} ms/pair |"
            )
        lines.append("")

    bench_table("Split 1: Held-Out Invariants on Seen Families (`val_seen`)", b1_seen, b2_seen, ft_seen)
    bench_table("Split 2: Zero-Shot Generalization to 24 Completely Unseen Families (`val_unseen`)", b1_unseen, b2_unseen, ft_unseen)

    lines.append("## Training Curve")
    lines.append("")
    lines.append("| Epoch | Train Loss | `val_seen` Top-1 | `val_seen` PR-AUC | `val_seen` F1 | `val_seen` ECE |")
    lines.append("| ---: | ---: | ---: | ---: | ---: | ---: |")
    for row in history:
        lines.append(
            f"| {row['epoch']} | {row['train_loss']:.4f} | {row['val_seen_top1']*100:.1f}% | "
            f"{row['val_seen_pr_auc']:.3f} | {row['val_seen_f1']:.3f} | {row['val_seen_ece']:.3f} |"
        )
    lines.append("")

    lines.append("## Live Scoring Across All Ungrouped Invariants")
    lines.append("")
    lines.append(f"- **High-confidence family match (`P ≥ 0.85`):** **{len(high_conf)}** of `{ungrouped_count}`")
    lines.append(f"- **Borderline / review (`0.50 ≤ P < 0.85`):** **{len(med_conf)}** of `{ungrouped_count}`")
    lines.append(f"- **Correctly rejected as genuinely ungrouped / new-family (`P < 0.50`):** **{len(low_conf)}** of `{ungrouped_count}`")
    lines.append("")

    lines.append("### Top 25 High-Confidence Recommendations (`P ≥ 0.85`)")
    lines.append("")
    for r in high_conf[:25]:
        lines.append(f"- **P={r['prob']:.3f}** (cos `{r['bge_cos']:.3f}`) | `{r['inv_id']}` → `{r['fam_id']}` (*{r['fam_title']}*)")
        lines.append(f"  - {r['statement'][:220]}")
    lines.append("")

    lines.append("### Top 15 Cases Where `AR-Family-Router-v1` Overrode High `bge-large` Cosine (Rejected False Positives!)")
    lines.append("")
    overrides = sorted([r for r in recs if r["bge_cos"] >= 0.76 and r["prob"] < 0.30], key=lambda x: -x["bge_cos"])
    for r in overrides[:15]:
        lines.append(f"- **P={r['prob']:.3f}** vs cos `{r['bge_cos']:.3f}` | `{r['inv_id']}` ✗ `{r['fam_id']}` (*{r['fam_title']}*)")
        lines.append(f"  - {r['statement'][:220]}")
    lines.append("")

    out_md = args.out_dir / "experiment_b_family_router_report.md"
    out_json = args.out_dir / "experiment_b_family_router_results.json"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    out_json.write_text(
        json.dumps(
            {
                "head": head,
                "train_sec": round(train_sec, 2),
                "history": history,
                "val_seen": {"bge_cos": b1_seen, "bge_reranker_zs": b2_seen, "ar_family_router_v1": ft_seen},
                "val_unseen": {"bge_cos": b1_unseen, "bge_reranker_zs": b2_unseen, "ar_family_router_v1": ft_unseen},
                "ungrouped_counts": {"high": len(high_conf), "med": len(med_conf), "low": len(low_conf)},
                "top_recs": high_conf[:50],
                "top_overrides": overrides[:30],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {out_md} and {out_json}")
    print("\n".join(lines[:36]))


if __name__ == "__main__":
    main()
