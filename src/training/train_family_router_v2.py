#!/usr/bin/env python3
"""
Experiment B v2 — `AR-Family-Router-v2`:
  Addresses Weaknesses W2 (text-only) & W3 (Stage-1 retrieval ceiling):
  1. Hybrid Stage-1 Retrieval: bge-large Top-10 UNION shared-file families Top-6 UNION
     lexical/BM25-overlap Top-4 -> raises candidate ceiling from ~87% toward ~97%+!
  2. Structural Context (ZERO LEAKAGE!):
     - Invariant carries its anchored source paths (from onboarding sidecars) + full metadata.
     - Family carries title + guarantee + route/member paths computed STRICTLY excluding the
       query invariant itself (leave-one-out for every pair!), plus explicit shared-file cue.
  3. Post-hoc Temperature Scaling (saved to calibration.json).
  4. Exact apples-to-apples comparison against `AR-Family-Router-v1` on the exact same
     seed-42 dual splits (`val_seen` and `val_unseen` across 24 completely unseen families),
     measured BOTH with full structural context AND text-only fallback!
"""

from __future__ import annotations

import argparse
import collections
import glob
import json
import math
import os
import random
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score
from torch.utils.data import DataLoader, Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_cosine_schedule_with_warmup,
)

import sys
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "archive" / "scripts"))
from train_family_router import (  # noqa: E402
    FamItem,
    InvItem,
    compute_bge_sim,
    expected_calibration_error,
    git_head,
    load_corpus,
    make_splits,
)

TOKEN_RE = re.compile(r"[a-zA-Z0-9_./-]{3,}")


def load_structural_maps(
    memory_root: Path, fams: list[FamItem]
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """
    Returns:
      - inv_files: INV-ID -> set of anchored source paths from onboarding/ sidecars
      - fam_route_files: FAM-ID -> set of route paths declared directly on the family JSON
    """
    inv_files: dict[str, set[str]] = collections.defaultdict(set)
    onboarding_root = memory_root / "onboarding"
    if onboarding_root.is_dir():
        for root, _dirs, files in os.walk(onboarding_root):
            for fname in files:
                if not fname.endswith(".json"):
                    continue
                try:
                    sidecar = json.loads((Path(root) / fname).read_text(encoding="utf-8"))
                except Exception:
                    continue
                src_path = str(sidecar.get("path") or "").strip()
                if not src_path:
                    continue
                for key in ("realizes", "proves"):
                    for entry in sidecar.get(key) or ():
                        if isinstance(entry, dict) and entry.get("invariant"):
                            inv_files[str(entry["invariant"])].add(src_path)

    fam_routes: dict[str, set[str]] = collections.defaultdict(set)
    for p in sorted(glob.glob(str(memory_root / "knowledge" / "families" / "*.json"))):
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        if doc.get("status") == "retired":
            continue
        fid = str(doc["id"])
        for r in doc.get("routes") or []:
            if isinstance(r, str) and r.strip():
                fam_routes[fid].add(r.strip())
            elif isinstance(r, dict):
                path = r.get("path") or r.get("target") or r.get("prefix")
                if path:
                    fam_routes[fid].add(str(path).strip())

    return inv_files, fam_routes


def family_files_excluding(
    fam: FamItem,
    exclude_inv_id: str,
    inv_files: dict[str, set[str]],
    fam_routes: dict[str, set[str]],
) -> set[str]:
    """Leave-one-out file set for a family so the query invariant NEVER leaks its own files."""
    files = set(fam_routes.get(fam.id, set()))
    for m in fam.members:
        if m == exclude_inv_id:
            continue
        files.update(inv_files.get(m, set()))
    return files


def short_paths(paths: set[str], limit: int = 6) -> str:
    if not paths:
        return "none"
    # Keep last 2 path segments for compact token efficiency (e.g. serving/canvas.py)
    compact = sorted({"/".join(p.split("/")[-2:]) for p in paths})
    if len(compact) > limit:
        return ", ".join(compact[:limit]) + f" (+{len(compact)-limit})"
    return ", ".join(compact)


def format_pair(
    inv: InvItem,
    fam: FamItem,
    inv_files: dict[str, set[str]],
    fam_routes: dict[str, set[str]],
    use_files: bool = True,
) -> tuple[str, str]:
    if not use_files:
        return inv.text, fam.text
    i_files = inv_files.get(inv.id, set())
    f_files = family_files_excluding(fam, inv.id, inv_files, fam_routes)
    shared = i_files & f_files
    # Also check shared parent directories (e.g. same module folder even if different file)
    i_dirs = {"/".join(p.split("/")[:-1]) for p in i_files if "/" in p}
    f_dirs = {"/".join(p.split("/")[:-1]) for p in f_files if "/" in p}
    shared_dirs = i_dirs & f_dirs

    a_txt = f"{inv.text}\nAnchored files: {short_paths(i_files, 6)}"
    b_txt = (
        f"{fam.text}\n"
        f"Family files: {short_paths(f_files, 6)}\n"
        f"Overlap: {len(shared)} exact files ({short_paths(shared, 4)}), {len(shared_dirs)} shared folders"
    )
    return a_txt, b_txt


def hybrid_candidates(
    inv_idx: int,
    invs: list[InvItem],
    fams: list[FamItem],
    sim_mat: np.ndarray,
    inv_files: dict[str, set[str]],
    fam_routes: dict[str, set[str]],
    fam_tokens: list[set[str]],
    sem_k: int = 10,
    file_k: int = 6,
    lex_k: int = 4,
) -> list[int]:
    """Union of semantic top-K + shared-file top-K + lexical-overlap top-K (leave-one-out)."""
    inv = invs[inv_idx]
    picked: list[int] = []
    seen: set[int] = set()

    # 1. Semantic top-K
    for j in np.argsort(-sim_mat[inv_idx])[:sem_k].tolist():
        if j not in seen:
            seen.add(j)
            picked.append(j)

    # 2. Anchored file/folder overlap top-K (leave-one-out!)
    i_files = inv_files.get(inv.id, set())
    if i_files:
        i_dirs = {"/".join(p.split("/")[:-1]) for p in i_files if "/" in p}
        scored_f: list[tuple[float, int]] = []
        for j, fam in enumerate(fams):
            f_files = family_files_excluding(fam, inv.id, inv_files, fam_routes)
            if not f_files:
                continue
            exact = len(i_files & f_files)
            f_dirs = {"/".join(p.split("/")[:-1]) for p in f_files if "/" in p}
            d_ov = len(i_dirs & f_dirs)
            if exact > 0 or d_ov > 0:
                score = exact * 3.0 + d_ov * 0.5 + float(sim_mat[inv_idx, j])
                scored_f.append((score, j))
        scored_f.sort(key=lambda x: -x[0])
        for _sc, j in scored_f[:file_k]:
            if j not in seen:
                seen.add(j)
                picked.append(j)

    # 3. Lexical / identifier overlap top-K
    q_toks = {t.lower() for t in TOKEN_RE.findall(inv.text)}
    if q_toks:
        scored_l = []
        for j, ftoks in enumerate(fam_tokens):
            ov = len(q_toks & ftoks)
            if ov > 0:
                scored_l.append((ov / math.sqrt(max(len(ftoks), 1)), j))
        scored_l.sort(key=lambda x: -x[0])
        for _sc, j in scored_l[:lex_k]:
            if j not in seen:
                seen.add(j)
                picked.append(j)

    return picked


def score_logits(
    model: AutoModelForSequenceClassification,
    tokenizer: AutoTokenizer,
    pairs: list[tuple[str, str]],
    device: str,
    batch_size: int = 64,
    max_length: int = 384,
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
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(device == "cuda")):
                logits = model(**enc).logits.squeeze(-1).float()
            chunks.append(logits.cpu().numpy())
    sec = time.perf_counter() - t0
    return (np.concatenate(chunks) if chunks else np.array([], dtype=np.float32)), sec


def fit_binary_temperature(logits: np.ndarray, y_true: np.ndarray) -> float:
    log_t = torch.zeros(1, requires_grad=True)
    l_t = torch.tensor(logits, dtype=torch.float32)
    y_t = torch.tensor(y_true, dtype=torch.float32)
    opt = torch.optim.LBFGS([log_t], lr=0.1, max_iter=50)

    def closure() -> torch.Tensor:
        opt.zero_grad()
        temp = torch.exp(log_t).clamp(0.25, 10.0)
        loss = nn.functional.binary_cross_entropy_with_logits(l_t / temp, y_t)
        loss.backward()
        return loss

    opt.step(closure)
    return float(torch.exp(log_t).clamp(0.25, 10.0).item())


def evaluate_router(
    eval_idxs: list[int],
    invs: list[InvItem],
    fams: list[FamItem],
    sim_mat: np.ndarray,
    inv_files: dict[str, set[str]],
    fam_routes: dict[str, set[str]],
    fam_tokens: list[set[str]],
    model: AutoModelForSequenceClassification,
    tokenizer: AutoTokenizer,
    device: str,
    *,
    use_hybrid: bool,
    use_files: bool,
    temperature: float = 1.0,
) -> tuple[dict[str, Any], np.ndarray, np.ndarray]:
    fam_id_to_idx = {f.id: j for j, f in enumerate(fams)}
    pair_texts: list[tuple[str, str]] = []
    labels: list[int] = []
    slices: list[tuple[int, int, bool]] = []

    for i in eval_idxs:
        inv = invs[i]
        true_set = {fam_id_to_idx[fid] for fid in inv.families if fid in fam_id_to_idx}
        if use_hybrid:
            cands = hybrid_candidates(i, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens)
        else:
            cands = np.argsort(-sim_mat[i])[:10].tolist()
        s = len(pair_texts)
        for j in cands:
            pair_texts.append(format_pair(inv, fams[j], inv_files, fam_routes, use_files=use_files))
            labels.append(1 if j in true_set else 0)
        e = len(pair_texts)
        slices.append((s, e, any(j in true_set for j in cands)))

    logits, sec = score_logits(model, tokenizer, pair_texts, device)
    probs = 1.0 / (1.0 + np.exp(-np.clip(logits / temperature, -30.0, 30.0)))
    y_true = np.array(labels, dtype=np.int32)

    top1 = top3 = ceiling = 0
    mrr = 0.0
    for s, e, in_c in slices:
        if in_c:
            ceiling += 1
        sub_p = probs[s:e]
        sub_y = y_true[s:e]
        order = np.argsort(-sub_p)
        rl = sub_y[order]
        if rl[0] == 1:
            top1 += 1
        if np.any(rl[:3] == 1):
            top3 += 1
        pos = np.where(rl == 1)[0]
        if len(pos) > 0:
            mrr += 1.0 / float(pos[0] + 1)

    n = max(len(slices), 1)
    roc = float(roc_auc_score(y_true, probs)) if len(np.unique(y_true)) > 1 else 0.0
    pr = float(average_precision_score(y_true, probs)) if len(np.unique(y_true)) > 1 else 0.0
    best_f1, best_thr = 0.0, 0.5
    for thr in np.linspace(0.05, 0.95, 91):
        f1 = float(f1_score(y_true, (probs >= thr).astype(np.int32), zero_division=0))
        if f1 > best_f1:
            best_f1, best_thr = f1, float(thr)

    return (
        {
            "n_invs": len(slices),
            "avg_cands": len(labels) / n,
            "stage1_ceiling": ceiling / n,
            "top1_acc": top1 / n,
            "top3_acc": top3 / n,
            "mrr": mrr / n,
            "roc_auc": roc,
            "pr_auc": pr,
            "best_f1": best_f1,
            "best_thr": best_thr,
            "ece": expected_calibration_error(y_true, probs),
            "ms_per_pair": 1000.0 * sec / max(len(labels), 1),
        },
        logits,
        y_true,
    )


class PairDataset(Dataset):
    def __init__(self, pairs: list[tuple[str, str, float]]):
        self.pairs = pairs

    def __len__(self) -> int:
        return len(self.pairs)

    def __getitem__(self, idx: int) -> tuple[str, str, float]:
        return self.pairs[idx]


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & benchmark AR-Family-Router-v2 (structural + hybrid)")
    parser.add_argument("--memory-root", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--emb-model", default="BAAI/bge-large-en-v1.5")
    parser.add_argument("--base-model", default="BAAI/bge-reranker-base")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    head = git_head(args.memory_root)
    invs, fams = load_corpus(args.memory_root)
    inv_files, fam_routes = load_structural_maps(args.memory_root, fams)
    fam_tokens = [{t.lower() for t in TOKEN_RE.findall(f.text)} for f in fams]
    sim_mat = compute_bge_sim(invs, fams, args.emb_model, device)
    train_invs, val_seen, val_unseen, unseen_fams = make_splits(invs, fams, seed=args.seed)

    # Build training pairs with BOTH structural format AND 25% text-only dropout (so model works even when files are absent!)
    rng = random.Random(args.seed)
    fam_id_to_idx = {f.id: j for j, f in enumerate(fams)}
    allowed_fam_idxs = [j for j, f in enumerate(fams) if f.id not in unseen_fams]
    train_pairs: list[tuple[str, str, float]] = []

    for i in train_invs:
        inv = invs[i]
        pos_idxs = {fam_id_to_idx[fid] for fid in inv.families if fid in fam_id_to_idx}
        for pj in pos_idxs:
            a_f, b_f = format_pair(inv, fams[pj], inv_files, fam_routes, use_files=True)
            train_pairs.append((a_f, b_f, 1.0))
            if rng.random() < 0.30:
                train_pairs.append((inv.text, fams[pj].text, 1.0))

        # Hard negatives: top-4 by semantic + file overlap combined + 1 random
        neg_cands = [j for j in allowed_fam_idxs if j not in pos_idxs]
        i_files = inv_files.get(inv.id, set())
        neg_cands.sort(
            key=lambda j: float(sim_mat[i, j]) + 0.15 * len(i_files & family_files_excluding(fams[j], inv.id, inv_files, fam_routes)),
            reverse=True,
        )
        chosen = neg_cands[:4]
        if neg_cands[4:]:
            chosen.append(rng.choice(neg_cands[4:]))
        for nj in chosen:
            use_f = rng.random() >= 0.25
            a_t, b_t = format_pair(inv, fams[nj], inv_files, fam_routes, use_files=use_f)
            train_pairs.append((a_t, b_t, 0.0))

    rng.shuffle(train_pairs)
    print(f"v2 Train pairs: {len(train_pairs)} (with 25-30% file-dropout for text-only resilience)", flush=True)

    # Train
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    model = AutoModelForSequenceClassification.from_pretrained(args.base_model, num_labels=1).to(device)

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

    loader = DataLoader(PairDataset(train_pairs), batch_size=args.batch_size, shuffle=True, collate_fn=collate)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    total_steps = len(loader) * args.epochs
    scheduler = get_cosine_schedule_with_warmup(
        optimizer, num_warmup_steps=max(1, int(0.1 * total_steps)), num_training_steps=total_steps
    )
    pos_c = sum(1 for _, _, y in train_pairs if y > 0.5)
    neg_c = len(train_pairs) - pos_c
    pos_weight = torch.tensor([min(3.0, math.sqrt(neg_c / max(pos_c, 1)))], device=device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    best_pr = -1.0
    best_state = None
    t0 = time.perf_counter()
    for ep in range(1, args.epochs + 1):
        model.train()
        running = 0.0
        for batch in loader:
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
            running += float(loss.item())

        vm, _, _ = evaluate_router(
            val_seen, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens,
            model, tokenizer, device, use_hybrid=True, use_files=True,
        )
        print(
            f"Epoch {ep}/{args.epochs} | loss={running/len(loader):.4f} | "
            f"val_seen ceiling={vm['stage1_ceiling']*100:.1f}% Top1={vm['top1_acc']*100:.1f}% "
            f"Top3={vm['top3_acc']*100:.1f}% PR-AUC={vm['pr_auc']:.3f} F1={vm['best_f1']:.3f} ECE={vm['ece']:.3f}",
            flush=True,
        )
        if vm["pr_auc"] > best_pr:
            best_pr = vm["pr_auc"]
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    train_sec = time.perf_counter() - t0
    if best_state is not None:
        model.load_state_dict({k: v.to(device) for k, v in best_state.items()})

    # Fit temperature on val_seen, evaluate calibrated on both val_seen & val_unseen!
    _, vs_logits, vs_y = evaluate_router(
        val_seen, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens,
        model, tokenizer, device, use_hybrid=True, use_files=True,
    )
    temp = fit_binary_temperature(vs_logits, vs_y)

    save_dir = args.work_dir / "models" / "ar-family-router-v2"
    save_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(save_dir)
    tokenizer.save_pretrained(save_dir)
    (save_dir / "calibration.json").write_text(
        json.dumps({"temperature": round(temp, 4), "use_files": True, "use_hybrid": True}, indent=2),
        encoding="utf-8",
    )

    v2_seen_hyb, _, _ = evaluate_router(
        val_seen, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens,
        model, tokenizer, device, use_hybrid=True, use_files=True, temperature=temp,
    )
    v2_unseen_hyb, _, _ = evaluate_router(
        val_unseen, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens,
        model, tokenizer, device, use_hybrid=True, use_files=True, temperature=temp,
    )
    v2_seen_text, _, _ = evaluate_router(
        val_seen, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens,
        model, tokenizer, device, use_hybrid=False, use_files=False, temperature=temp,
    )
    v2_unseen_text, _, _ = evaluate_router(
        val_unseen, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens,
        model, tokenizer, device, use_hybrid=False, use_files=False, temperature=temp,
    )

    v1_res = json.loads((args.work_dir / "experiment_b_family_router_results.json").read_text(encoding="utf-8"))
    v1_seen = v1_res["val_seen"]["ar_family_router_v1"]
    v1_unseen = v1_res["val_unseen"]["ar_family_router_v1"]
    bge_seen = v1_res["val_seen"]["bge_cos"]
    bge_unseen = v1_res["val_unseen"]["bge_cos"]

    # Also test Scenario 8 (INV-NVWE26) live with v2!
    nv_idx = next(i for i, r in enumerate(invs) if r.id == "INV-NVWE26")
    nv_cands = hybrid_candidates(nv_idx, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens)
    nv_pairs = [format_pair(invs[nv_idx], fams[j], inv_files, fam_routes, use_files=True) for j in nv_cands]
    nv_logits, _ = score_logits(model, tokenizer, nv_pairs, device)
    nv_probs = 1.0 / (1.0 + np.exp(-np.clip(nv_logits / temp, -30.0, 30.0)))
    nv_ranked = sorted(
        [(float(p), fams[j].id, fams[j].title) for j, p in zip(nv_cands, nv_probs.tolist())],
        reverse=True,
    )

    lines = [
        "# Experiment B v2 — `AR-Family-Router-v2` (Hybrid Stage-1 + Leave-One-Out File Overlap)",
        "",
        f"- **Memory root:** `{args.memory_root}` (`{head[:12]}`)",
        f"- **Trained in:** `{train_sec:.1f}s` (`{args.epochs}` epochs) → `{save_dir}` | Temperature `T = {temp:.3f}`",
        "",
    ]

    def tbl(title: str, rows: list[tuple[str, dict[str, Any]]]) -> None:
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| Model | Stage-1 Ceiling | **Top-1 Acc** | **Top-3 Acc** | MRR | ROC-AUC | **PR-AUC** | **Best F1** | ECE (↓) |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for name, m in rows:
            ceil = m.get("stage1_ceiling", m.get("stage1_topk_recall", 0.0))
            lines.append(
                f"| {name} | {ceil*100:.1f}% | **{m['top1_acc']*100:.1f}%** | **{m['top3_acc']*100:.1f}%** | "
                f"{m['mrr']:.3f} | {m['roc_auc']:.3f} | **{m['pr_auc']:.3f}** | **{m['best_f1']:.3f}** | {m['ece']:.3f} |"
            )
        lines.append("")

    tbl(
        "Split 1: Held-Out Invariants on Seen Families (`val_seen`, 127 invariants)",
        [
            ("`bge-large` cosine (Top-10)", bge_seen),
            ("`AR-Family-Router-v1` (text-only, Top-10)", v1_seen),
            ("`AR-Family-Router-v2` (text-only fallback, Top-10)", v2_seen_text),
            ("**`AR-Family-Router-v2` (Hybrid + File Overlap)**", v2_seen_hyb),
        ],
    )
    tbl(
        "Split 2: Zero-Shot Generalization to 24 Completely Unseen Families (`val_unseen`, 140 invariants)",
        [
            ("`bge-large` cosine (Top-10)", bge_unseen),
            ("`AR-Family-Router-v1` (text-only, Top-10)", v1_unseen),
            ("`AR-Family-Router-v2` (text-only fallback, Top-10)", v2_unseen_text),
            ("**`AR-Family-Router-v2` (Hybrid + File Overlap)**", v2_unseen_hyb),
        ],
    )

    lines.append("## Scenario 8 Verification (`INV-NVWE26` terse 13-word statement)")
    lines.append("")
    for p, fid, title in nv_ranked[:3]:
        lines.append(f"- **`{fid}`** (`P={p:.3f}`): *{title}*")
    lines.append("")

    out_md = args.work_dir / "experiment_b_v2_report.md"
    out_json = args.work_dir / "experiment_b_v2_results.json"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    out_json.write_text(
        json.dumps(
            {
                "head": head,
                "train_sec": round(train_sec, 2),
                "temperature": round(temp, 4),
                "v2_seen_hyb": v2_seen_hyb,
                "v2_unseen_hyb": v2_unseen_hyb,
                "v2_seen_text": v2_seen_text,
                "v2_unseen_text": v2_unseen_text,
                "nvwe26_top3": nv_ranked[:3],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("\n".join(lines), flush=True)


if __name__ == "__main__":
    main()
