#!/usr/bin/env python3
"""
Gate 5 Prerequisite (Opus G1-1) — Retrain `AR-Family-Router-v2` STRICTLY at
ar-agents-remember cutoff `efc680322` (`2026-11-28 22:38 CET`), eliminating all
post-cutoff family leakage (`LRL-BUDGET`, `BUG-L74`, `DASH-START`).

Reads `ar-agents-remember @ efc680322` via read-only `git archive` (never mutates
the memory repo), trains `BAAI/bge-reranker-base` with leave-one-out structural
context + temperature scaling, saves to `models/ar-family-router-v2-efc680322/`,
computes checkpoint SHA-256, and logs validation metrics to
`reports/training/family_router_v2_efc680322.json`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_cosine_schedule_with_warmup,
)

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(PROJECT_ROOT / "archive" / "scripts"))

from train_family_router import compute_bge_sim, load_corpus, make_splits  # noqa: E402
from train_family_router_v2 import (  # noqa: E402
    TOKEN_RE,
    PairDataset,
    evaluate_router,
    family_files_excluding,
    fit_binary_temperature,
    format_pair,
    load_structural_maps,
)

AR_REPO = Path(__file__).resolve().parents[3] / "ar-coordination/memory-repos/ar-agents-remember"


def dir_weights_sha256(ckpt_dir: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(ckpt_dir.glob("*")):
        if p.is_file() and p.name in ("model.safetensors", "pytorch_model.bin", "config.json", "calibration.json"):
            h.update(p.name.encode("utf-8"))
            h.update(p.read_bytes())
    return h.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cutoff-ref", default="efc680322")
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

    full_sha = subprocess.check_output(["git", "-C", str(AR_REPO), "rev-parse", args.cutoff_ref], text=True).strip()
    print(f"Retraining AR-Family-Router-v2 strictly at cutoff {args.cutoff_ref} ({full_sha}) on {device}", flush=True)

    with tempfile.TemporaryDirectory(prefix="fam_cut_") as td:
        tp = Path(td) / "s.tar"
        subprocess.run(
            ["git", "-C", str(AR_REPO), "archive", "--format=tar", "-o", str(tp), full_sha,
             "knowledge/invariants", "knowledge/families", "onboarding"],
            check=True,
        )
        with tarfile.open(tp) as tf:
            tf.extractall(td, filter="data")

        mem_root = Path(td)
        invs, fams = load_corpus(mem_root)
        inv_files, fam_routes = load_structural_maps(mem_root, fams)
        fam_tokens = [{t.lower() for t in TOKEN_RE.findall(f.text)} for f in fams]
        sim_mat = compute_bge_sim(invs, fams, args.emb_model, device)
        train_invs, val_seen, val_unseen, unseen_fams = make_splits(invs, fams, seed=args.seed)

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
        print(f"Cutoff corpus: {len(invs)} invs, {len(fams)} fams | train_pairs={len(train_pairs)}", flush=True)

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
                f"val_seen Top1={vm['top1_acc']*100:.1f}% Top3={vm['top3_acc']*100:.1f}% PR-AUC={vm['pr_auc']:.3f}",
                flush=True,
            )
            if vm["pr_auc"] > best_pr:
                best_pr = vm["pr_auc"]
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

        train_sec = time.perf_counter() - t0
        if best_state is not None:
            model.load_state_dict({k: v.to(device) for k, v in best_state.items()})

        _, vs_logits, vs_y = evaluate_router(
            val_seen, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens,
            model, tokenizer, device, use_hybrid=True, use_files=True,
        )
        temp = fit_binary_temperature(vs_logits, vs_y)

        v2_seen_hyb, _, _ = evaluate_router(
            val_seen, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens,
            model, tokenizer, device, use_hybrid=True, use_files=True, temperature=temp,
        )
        v2_unseen_hyb, _, _ = evaluate_router(
            val_unseen, invs, fams, sim_mat, inv_files, fam_routes, fam_tokens,
            model, tokenizer, device, use_hybrid=True, use_files=True, temperature=temp,
        )

    save_dir = PROJECT_ROOT / "models" / f"ar-family-router-v2-{args.cutoff_ref}"
    save_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(save_dir)
    tokenizer.save_pretrained(save_dir)
    (save_dir / "calibration.json").write_text(
        json.dumps({"temperature": round(temp, 4), "use_files": True, "use_hybrid": True, "cutoff_sha": full_sha}, indent=2),
        encoding="utf-8",
    )
    ckpt_sha = dir_weights_sha256(save_dir)
    report = {
        "name": f"ar-family-router-v2-{args.cutoff_ref}",
        "cutoff_ref": args.cutoff_ref,
        "cutoff_sha": full_sha,
        "base_model": args.base_model,
        "seed": args.seed,
        "train_sec": round(train_sec, 2),
        "temperature": round(temp, 4),
        "model_checkpoint_sha256": ckpt_sha,
        "val_seen_hyb": v2_seen_hyb,
        "val_unseen_hyb": v2_unseen_hyb,
    }
    (save_dir / "metadata.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    out_rep = PROJECT_ROOT / "reports" / "training" / f"family_router_v2_{args.cutoff_ref}.json"
    out_rep.parent.mkdir(parents=True, exist_ok=True)
    out_rep.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Update s1_components_gate5.json to point to the clean retrained component!
    comp_path = PROJECT_ROOT / "protocols" / "registry" / "s1_components_gate5.json"
    comps = [
        {
            "name": "ar-spec-relation-v4.1",
            "repo_key": "ar",
            "cutoff_sha": full_sha,
            "dataset_path": str(PROJECT_ROOT / "datasets" / "dataset_v4.1" / "all_records.json"),
            "status": "clean_at_cutoff_efc680322",
        },
        {
            "name": f"ar-family-router-v2-{args.cutoff_ref}",
            "repo_key": "ar",
            "cutoff_sha": full_sha,
            "checkpoint_dir": str(save_dir),
            "model_checkpoint_sha256": ckpt_sha,
            "status": "retrained_clean_at_cutoff_efc680322",
        },
    ]
    comp_path.write_text(json.dumps(comps, indent=2) + "\n", encoding="utf-8")
    print(f"DONE! Saved -> {save_dir} (SHA={ckpt_sha[:16]}...) in {train_sec:.1f}s")
    print(f"  val_seen_hyb:   Top1={v2_seen_hyb['top1_acc']*100:.1f}%, Top3={v2_seen_hyb['top3_acc']*100:.1f}%, PR-AUC={v2_seen_hyb['pr_auc']:.3f}, F1={v2_seen_hyb['best_f1']:.3f}")
    print(f"  val_unseen_hyb: Top1={v2_unseen_hyb['top1_acc']*100:.1f}%, Top3={v2_unseen_hyb['top3_acc']*100:.1f}%, PR-AUC={v2_unseen_hyb['pr_auc']:.3f}, F1={v2_unseen_hyb['best_f1']:.3f}")


if __name__ == "__main__":
    main()
