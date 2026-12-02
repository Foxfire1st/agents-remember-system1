#!/usr/bin/env python3
"""
Train & benchmark `AR-Spec-Relation-v3.1` (Patched with 120 high-overlap
same-file/diff-key config, same-tool/diff-param, different-actor/phase/branch,
and paraphrased-EQUIVALENT minimal pairs — STRICTLY TRAIN ONLY!).

Evaluates head-to-head against calibrated `AR-Spec-Relation-v3` on:
  1. `val_hist_clean` (317 100% real unseen historical pairs)
  2. `val_live_57` (57 100% real hardest live `ar-agents-remember` pairs)
  3. 6 unseen contrastive sanity checks (incl. Manager vs Architect trap!)
  4. Phase A `D2` (`integration_case_budget = 4000` vs `INV-3NAQA6`) &
     `D3` (`e2e_case_budget = 350` vs `INV-PDCN3H`) zero-leakage regression check!
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "archive" / "scripts"))

from train_spec_relation import (  # noqa: E402
    git_head,
    load_live_invariants_and_families,
    load_or_compute_inv_embs,
)
from train_spec_relation_v3 import (  # noqa: E402
    LABEL2ID,
    LABELS,
    Sample,
    build_v3_datasets,
    compute_metrics,
    fit_temperature,
    predict_logits,
    train_v3,
)


def eval_ckpt_calibrated(
    ckpt_dir: Path, samples: list[Sample], device: str, use_bf16: bool = True
) -> tuple[dict[str, Any], np.ndarray]:
    cal_path = ckpt_dir / "calibration.json"
    cal = json.loads(cal_path.read_text(encoding="utf-8")) if cal_path.exists() else {}
    temp = float(cal.get("temperature", 1.0))
    use_diff = bool(cal.get("use_diff_spans", False))
    tok = AutoTokenizer.from_pretrained(ckpt_dir)
    mod = AutoModelForSequenceClassification.from_pretrained(ckpt_dir, dtype=torch.float32).to(device)
    logits, sec = predict_logits(mod, tok, [(s.text_a, s.text_b) for s in samples], device, use_diff=use_diff, use_bf16=use_bf16)
    del mod, tok
    if device == "cuda":
        torch.cuda.empty_cache()
    y_true = np.array([s.label for s in samples], dtype=np.int64)
    metrics = compute_metrics(logits, y_true, sec, temperature=temp)
    scaled = logits / temp
    scaled = scaled - scaled.max(axis=-1, keepdims=True)
    probs = np.exp(scaled) / np.exp(scaled).sum(axis=-1, keepdims=True)
    return metrics, probs


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & benchmark AR-Spec-Relation-v3.1")
    parser.add_argument("--memory-root", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--emb-model", default="BAAI/bge-large-en-v1.5")
    parser.add_argument("--base-model", default="MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--backbone-lr", type=float, default=8e-6)
    parser.add_argument("--head-lr", type=float, default=5e-5)
    parser.add_argument("--bf16", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    ds_dir = args.work_dir / "datasets" / "dataset_v3"
    relabeled = json.loads((ds_dir / "relabeled_transitions.json").read_text(encoding="utf-8"))
    graded_live = json.loads((ds_dir / "graded_live_pairs.json").read_text(encoding="utf-8"))
    contrastive_base = json.loads((ds_dir / "contrastive_pairs.json").read_text(encoding="utf-8"))
    contrastive_patch = json.loads((ds_dir / "contrastive_patch_v31.json").read_text(encoding="utf-8"))
    contrastive_all = contrastive_base + contrastive_patch

    head = git_head(args.memory_root)
    inv_stmt, fam_members, _ = load_live_invariants_and_families(args.memory_root)
    inv_ids = sorted(inv_stmt.keys())
    embs = load_or_compute_inv_embs(
        inv_ids, inv_stmt, args.emb_model, args.work_dir / "cache" / "ar_memory_live_inv_embs.npz", head, device
    )

    # Identical val_hist and val_live_57 splits (seed=42) — 0% leakage, 0 synthetic pairs in val!
    train_samples, val_hist, val_live_57 = build_v3_datasets(
        relabeled, graded_live, contrastive_all, inv_stmt, fam_members, inv_ids, embs, seed=args.seed
    )
    tr_counts = {LABELS[k]: v for k, v in sorted(collections.Counter(s.label for s in train_samples).items())}
    vh_counts = {LABELS[k]: v for k, v in sorted(collections.Counter(s.label for s in val_hist).items())}
    vl_counts = {LABELS[k]: v for k, v in sorted(collections.Counter(s.label for s in val_live_57).items())}
    print(f"v3.1 Train ({len(train_samples)}): {tr_counts}", flush=True)
    print(f"v3.1 Val Hist Clean ({len(val_hist)}): {vh_counts}", flush=True)
    print(f"v3.1 Val Live 57    ({len(val_live_57)}): {vl_counts}", flush=True)

    # Benchmark calibrated v3 head-to-head on exact same eval splits
    v3_ckpt = args.work_dir / "models" / "ar-spec-relation-v3"
    print("Evaluating calibrated AR-Spec-Relation-v3 baseline...", flush=True)
    v3_on_hist, _ = eval_ckpt_calibrated(v3_ckpt, val_hist, device, use_bf16=args.bf16)
    v3_on_live, _ = eval_ckpt_calibrated(v3_ckpt, val_live_57, device, use_bf16=args.bf16)

    # Train v3.1
    save_dir = args.work_dir / "models" / "ar-spec-relation-v3.1"
    model, tok, history, train_sec = train_v3(
        args.base_model,
        train_samples,
        val_hist,
        device=device,
        epochs=args.epochs,
        batch_size=args.batch_size,
        grad_accum=args.grad_accum,
        backbone_lr=args.backbone_lr,
        head_lr=args.head_lr,
        use_bf16=args.bf16,
        save_dir=save_dir,
    )

    vh_logits, vh_sec = predict_logits(model, tok, [(s.text_a, s.text_b) for s in val_hist], device, use_diff=True, use_bf16=args.bf16)
    vl_logits, vl_sec = predict_logits(model, tok, [(s.text_a, s.text_b) for s in val_live_57], device, use_diff=True, use_bf16=args.bf16)
    vh_y = np.array([s.label for s in val_hist], dtype=np.int64)
    vl_y = np.array([s.label for s in val_live_57], dtype=np.int64)

    temp = fit_temperature(vh_logits, vh_y)
    (save_dir / "calibration.json").write_text(
        json.dumps({"temperature": round(temp, 4), "use_diff_spans": True, "labels": LABELS}, indent=2),
        encoding="utf-8",
    )
    print(f"Fitted post-hoc Temperature T = {temp:.3f} (saved to {save_dir}/calibration.json)", flush=True)

    v31_hist_raw = compute_metrics(vh_logits, vh_y, vh_sec, temperature=1.0)
    v31_hist_cal = compute_metrics(vh_logits, vh_y, vh_sec, temperature=temp)
    v31_live_raw = compute_metrics(vl_logits, vl_y, vl_sec, temperature=1.0)
    v31_live_cal = compute_metrics(vl_logits, vl_y, vl_sec, temperature=temp)

    scaled_vl = vl_logits / temp
    scaled_vl = scaled_vl - scaled_vl.max(axis=-1, keepdims=True)
    vl_probs = np.exp(scaled_vl) / np.exp(scaled_vl).sum(axis=-1, keepdims=True)

    # Unseen regression + sanity checks (including real INV-PDCN3H & INV-3NAQA6 from Phase A!)
    inv_pdcn = inv_stmt.get("INV-PDCN3H", "")
    inv_3naq = inv_stmt.get("INV-3NAQA6", "")
    sanity_pairs = [
        ("The root pyproject.toml declares integration_case_budget = 2000.", "The root pyproject.toml declares unit_case_budget = 10500.", "COEXISTS", "parallel keys (2000 vs 10500)"),
        ("The root pyproject.toml declares integration_case_budget = 2000.", "The root pyproject.toml declares integration_case_budget = 5000.", "CONTRADICTS", "same key conflict (2000 vs 5000)"),
        ("Worktree cleanup removes empty directories and preserves non-empty logs.", "Worktree cleanup removes empty directories and deletes all logs unconditionally.", "CONTRADICTS", "behavior conflict"),
        ("Retirement refuses open work of the master's leaves and unfinished operations.", "Retirement refuses open work of the master's leaves.", "A_STRONGER", "directional A>B"),
        ("Retirement refuses open work of the master's leaves.", "Retirement refuses open work of the master's leaves and unfinished operations.", "B_STRONGER", "directional B>A"),
        ("When system/task-publication.md exists, the Manager assigns the leaf issue and sets In Progress.", "When system/task-publication.md exists, the Architect creates the leaf's open linked issue on registration.", "COEXISTS", "Manager vs Architect trap"),
        ("The root pyproject.toml declares e2e_case_budget = 350 for the E2E suite.", inv_pdcn, "COEXISTS", "Phase A D3 vs INV-PDCN3H trap"),
        ("The root pyproject.toml declares integration_case_budget = 4000 for the integration suite.", inv_3naq, "CONTRADICTS", "Phase A D2 vs INV-3NAQA6 conflict"),
    ]
    sp_logits, _ = predict_logits(model, tok, [(a, b) for a, b, _, _ in sanity_pairs], device, use_diff=True, use_bf16=args.bf16)
    sp_scaled = sp_logits / temp
    sp_scaled = sp_scaled - sp_scaled.max(axis=-1, keepdims=True)
    sp_probs = np.exp(sp_scaled) / np.exp(sp_scaled).sum(axis=-1, keepdims=True)

    # Also check how many of the 13 true non-COEXISTS live findings have P(action) >= 0.5
    live_non_coex_recall = sum(
        1 for s, p in zip(val_live_57, vl_probs.tolist())
        if s.label != LABEL2ID["COEXISTS"] and (1.0 - p[0]) >= 0.5
    )
    live_non_coex_total = sum(1 for s in val_live_57 if s.label != LABEL2ID["COEXISTS"])

    lines: list[str] = [
        "# Experiment C v3.1 — `AR-Spec-Relation-v3.1` (Parallel-Config / Diff-Param / Diff-Actor / Equiv Patch)",
        "",
        f"- **Memory root:** `{args.memory_root}` (`{head[:12]}`)",
        f"- **Trained in:** `{train_sec:.1f}s` (`{args.epochs}` epochs, `bf16={args.bf16}`) → `{save_dir}`",
        f"- **Temperature Scaling:** `T = {temp:.3f}` (fitted on `val_hist_clean`, tested out-of-sample on `val_live_57`)",
        f"- **Train ({len(train_samples)}):** `{tr_counts}` *(+120 v3.1 contrastive pairs × 2 symmetry, strictly train-only)*",
        f"- **Val Hist Clean ({len(val_hist)}, 100% real):** `{vh_counts}`",
        f"- **Val Live 57 ({len(val_live_57)}, 100% real):** `{vl_counts}` — True-finding action recall: **`{live_non_coex_recall}/{live_non_coex_total}`**",
        "",
    ]

    def table(title: str, rows: list[tuple[str, dict[str, Any]]]) -> None:
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| Model | 5-Class Acc | **5-Class Macro-F1** | `COEXISTS` | `EQUIV` | `A>B` | `B>A` | `CONTRA` | Dir Acc | Action F1 | **ECE (↓)** |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for name, m in rows:
            pc = m["per_class"]
            lines.append(
                f"| {name} | {m['acc']*100:.1f}% | **{m['macro_f1']:.3f}** | "
                f"{pc['COEXISTS']['f1-score']:.3f} | {pc['EQUIVALENT']['f1-score']:.3f} | "
                f"{pc['A_STRONGER']['f1-score']:.3f} | {pc['B_STRONGER']['f1-score']:.3f} | "
                f"{pc['CONTRADICTS']['f1-score']:.3f} | {m['cond_dir_acc']*100:.1f}% | "
                f"{m['bin_action_f1']:.3f} | **{m['mc_ece']:.3f}** |"
            )
        lines.append("")

    table(
        "1. Held-Out Clean Historical Benchmark (`val_hist_clean`, 100% real unseen invariants)",
        [
            ("`AR-Spec-Relation-v3` (calibrated)", v3_on_hist),
            ("`AR-Spec-Relation-v3.1` (raw, T=1.0)", v31_hist_raw),
            (f"**`AR-Spec-Relation-v3.1` (calibrated, T={temp:.2f})**", v31_hist_cal),
        ],
    )
    table(
        "2. Real Live Memory Store Benchmark (`val_live_57`, 57 hardest live `ar-agents-remember` pairs)",
        [
            ("`AR-Spec-Relation-v3` (calibrated)", v3_on_live),
            ("`AR-Spec-Relation-v3.1` (raw, T=1.0)", v31_live_raw),
            (f"**`AR-Spec-Relation-v3.1` (calibrated, T={temp:.2f})**", v31_live_cal),
        ],
    )

    lines.append("## 3. Unseen Contrastive + Phase A Regression Check (8 Cases)")
    lines.append("")
    lines.append("| Case | Expected | **`v3.1` Predicted** | `COEX` | `EQUIV` | `A>B` | `B>A` | `CONTRA` |")
    lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for (_a, _b, exp, desc), p in zip(sanity_pairs, sp_probs.tolist()):
        pid = int(np.argmax(p))
        ok = "✅" if LABELS[pid] == exp else "❌"
        lines.append(f"| {desc} | `{exp}` | {ok} **`{LABELS[pid]}`** ({p[pid]:.2f}) | {p[0]:.2f} | {p[1]:.2f} | {p[2]:.2f} | {p[3]:.2f} | {p[4]:.2f} |")
    lines.append("")

    lines.append("## 4. Live 57 Detailed Results — All 13 Non-COEXISTS Findings + Key Traps")
    lines.append("")
    lines.append("| Pair | Ground Truth | **`v3.1` Pred** | `P(action)` | `COEX` | `EQ` | `A>B` | `B>A` | `CON` |")
    lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    key_traps = {("INV-25E23P", "INV-A6TJRJ"), ("INV-QJANTP", "INV-QV56TX"), ("INV-3NAQA6", "INV-Q2VTFP"), ("INV-PB6BZ0", "INV-TDHAD1"), ("INV-EF52CQ", "INV-HC2KB7"), ("INV-4T6KSE", "INV-BCXFH9")}
    for s, p in zip(val_live_57, vl_probs.tolist()):
        gt = LABELS[s.label]
        if gt == "COEXISTS" and (s.inv_a, s.inv_b) not in key_traps and (s.inv_b, s.inv_a) not in key_traps:
            continue
        pid = int(np.argmax(p))
        ok = "✅" if LABELS[pid] == gt else "⚠️"
        lines.append(
            f"| `{s.inv_a}` ↔ `{s.inv_b}` | `{gt}` | {ok} **`{LABELS[pid]}`** ({p[pid]:.2f}) | "
            f"{1.0-p[0]:.2f} | {p[0]:.2f} | {p[1]:.2f} | {p[2]:.2f} | {p[3]:.2f} | {p[4]:.2f} |"
        )
    lines.append("")

    out_md = args.work_dir / "experiment_c_v31_report.md"
    out_json = args.work_dir / "experiment_c_v31_results.json"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    out_json.write_text(
        json.dumps(
            {
                "head": head,
                "train_sec": round(train_sec, 2),
                "temperature": round(temp, 4),
                "live_non_coex_recall": f"{live_non_coex_recall}/{live_non_coex_total}",
                "history": history,
                "v3_on_hist": v3_on_hist,
                "v3_on_live": v3_on_live,
                "v31_hist_raw": v31_hist_raw,
                "v31_hist_cal": v31_hist_cal,
                "v31_live_raw": v31_live_raw,
                "v31_live_cal": v31_live_cal,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {out_md} and {out_json}", flush=True)
    print("\n".join(lines[:38]), flush=True)


if __name__ == "__main__":
    main()
