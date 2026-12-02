#!/usr/bin/env python3
"""
Unbiased Stage 1 `val_live` CI Analysis (Fixes Grok Blocker B2 & `n=154` no-dissent count).

Computes THREE zero-optimism `val_live` evaluations from `reports/training/v41_stage1_ablations.json`:
  1. Pure `val_hist`-selected single model (ZERO `val_live` peeking even for arm/seed choice!).
  2. Nested 5-fold cluster-CV across all 12 `(arm, seed)` runs on `val_live`
     (selects best model strictly on 4/5 of clusters, evaluates on held-out 1/5).
  3. Per-arm 3-seed ensemble & median-seed CIs (eliminating single-seed cherry-picking)
     on `val_live_164`, `val_live_162_human`, and `val_live_154_nodissent` (exact n=154).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "eval"))
import strict_scorer as sc  # noqa: E402

DATASET_PATH = PROJECT_ROOT / "datasets" / "dataset_v4.1" / "all_records.json"
ABLATIONS_PATH = PROJECT_ROOT / "reports" / "training" / "v41_stage1_ablations.json"
DEV_CONTROLS_PATH = PROJECT_ROOT / "datasets" / "dataset_v4.1" / "developer_controls_v41.json"


def connected_component_clusters(records: list[dict[str, Any]]) -> list[str]:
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
        union(str(r.get("inv_a") or r["pair_id"]), str(r.get("inv_b") or r["pair_id"]))
    return [find(str(r.get("inv_a") or r["pair_id"])) for r in records]


def eval_probs(probs: np.ndarray, records: list[dict[str, Any]], thr: float = 0.5) -> dict[str, Any]:
    y = np.array([int(r["label"]) for r in records], dtype=np.int64)
    yp = (probs >= thr).astype(int).tolist()
    clusters = connected_component_clusters(records)
    boot = sc.cluster_bootstrap_binary_ci(y.tolist(), yp, clusters, n_boot=2000, seed=42)
    return {
        "n": len(records),
        "pr_auc": round(float(average_precision_score(y, probs)), 4),
        "roc_auc": round(float(roc_auc_score(y, probs)), 4),
        **boot,
    }


def main() -> None:
    recs = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    val_live = [r for r in recs if r["split"] == "val_live"]
    y_live = np.array([int(r["label"]) for r in val_live], dtype=np.int64)
    clusters = connected_component_clusters(val_live)

    dc = json.loads(DEV_CONTROLS_PATH.read_text(encoding="utf-8"))
    dev_drops = {v["pair_id"] for v in dc.get("verdicts", []) if v.get("chosen_label") == -1}
    idx_human = [i for i, r in enumerate(val_live) if r["pair_id"] not in dev_drops]
    idx_nodis = [i for i, r in enumerate(val_live) if not r.get("architect_dissent")]
    assert len(idx_human) == 162, len(idx_human)
    assert len(idx_nodis) == 154, f"Expected 154 non-dissent in val_live (10 dissent in val_live), got {len(idx_nodis)}"

    abl = json.loads(ABLATIONS_PATH.read_text(encoding="utf-8"))
    runs = abl["runs"]

    # Precompute calibrated probabilities for each run
    run_probs = []
    for r in runs:
        logits = np.array(r["val_live_logits"], dtype=np.float64)
        temp = float(r["temperature_on_val_hist"])
        p = 1.0 / (1.0 + np.exp(-np.clip(logits / temp, -30.0, 30.0)))
        run_probs.append(p)

    # 1. Pure val_hist-selected model (ZERO val_live peeking!)
    best_vh_idx = max(range(len(runs)), key=lambda i: (runs[i]["val_hist_diagnostic_only"]["pr_auc"], runs[i]["val_hist_diagnostic_only"]["f1"]["point"]))
    vh_sel_run = runs[best_vh_idx]
    vh_sel_eval = eval_probs(run_probs[best_vh_idx], val_live)

    # 2. Nested 5-fold cluster-CV across all 12 runs on val_live (unbiased out-of-fold CI!)
    uniq_clusters = sorted(set(clusters))
    fold_of_cluster = {c: (i % 5) for i, c in enumerate(uniq_clusters)}
    oof_probs = np.zeros(len(val_live), dtype=np.float64)
    fold_winners = []
    for k in range(5):
        in_idx = [i for i, c in enumerate(clusters) if fold_of_cluster[c] != k]
        out_idx = [i for i, c in enumerate(clusters) if fold_of_cluster[c] == k]
        best_i = max(
            range(len(runs)),
            key=lambda i: (
                f1_score(y_live[in_idx], (run_probs[i][in_idx] >= 0.5).astype(int), zero_division=0),
                average_precision_score(y_live[in_idx], run_probs[i][in_idx]),
            ),
        )
        oof_probs[out_idx] = run_probs[best_i][out_idx]
        fold_winners.append({"fold": k, "selected_arm": runs[best_i]["arm"], "selected_seed": runs[best_i]["seed"]})

    nested_cv_164 = eval_probs(oof_probs, val_live)
    nested_cv_162 = eval_probs(oof_probs[idx_human], [val_live[i] for i in idx_human])
    nested_cv_154 = eval_probs(oof_probs[idx_nodis], [val_live[i] for i in idx_nodis])

    # 3. Per-arm 3-seed ensemble & median-seed evaluation on 164 / 162 / 154
    by_arm: dict[str, list[int]] = {}
    for i, r in enumerate(runs):
        by_arm.setdefault(r["arm"], []).append(i)
    arm_unbiased = {}
    for arm, idxs in by_arm.items():
        ens_p = np.mean(np.array([run_probs[i] for i in idxs]), axis=0)
        # Median seed by val_hist F1 (zero val_live peeking!)
        idxs_by_vh = sorted(idxs, key=lambda i: runs[i]["val_hist_diagnostic_only"]["pr_auc"])
        med_i = idxs_by_vh[len(idxs_by_vh) // 2]
        arm_unbiased[arm] = {
            "ensemble3_val_live_164": eval_probs(ens_p, val_live),
            "ensemble3_val_live_162_human": eval_probs(ens_p[idx_human], [val_live[i] for i in idx_human]),
            "ensemble3_val_live_154_nodissent": eval_probs(ens_p[idx_nodis], [val_live[i] for i in idx_nodis]),
            "val_hist_median_seed": runs[med_i]["seed"],
            "val_hist_median_val_live_164": eval_probs(run_probs[med_i], val_live),
        }

    out = {
        "schema": "ar-stage1-unbiased-val-live-ci/v1",
        "cosine_baseline_val_live_164": abl["cosine_only_baseline_val_live_164"],
        "val_live_dissent_count_verified": len(val_live) - len(idx_nodis),
        "val_live_nodissent_n_verified": len(idx_nodis),
        "pure_val_hist_selected_zero_peeking": {
            "arm": vh_sel_run["arm"],
            "seed": vh_sel_run["seed"],
            "val_hist_pr_auc": vh_sel_run["val_hist_diagnostic_only"]["pr_auc"],
            "val_live_164": vh_sel_eval,
        },
        "nested_5fold_cluster_cv_unbiased": {
            "fold_winners": fold_winners,
            "val_live_164": nested_cv_164,
            "val_live_162_human": nested_cv_162,
            "val_live_154_nodissent": nested_cv_154,
        },
        "per_arm_unbiased": arm_unbiased,
    }
    out_path = PROJECT_ROOT / "reports" / "training" / "v41_stage1_unbiased_ci.json"
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    print("=== Unbiased val_live CI Analysis (Fixes Grok B2 + n=154) ===")
    print("Cosine baseline:          F1=%.4f %s | PR-AUC=%.4f" % (
        out["cosine_baseline_val_live_164"]["f1"]["point"],
        out["cosine_baseline_val_live_164"]["f1"]["ci95"],
        out["cosine_baseline_val_live_164"]["pr_auc"],
    ))
    print("Pure val_hist selected:   %s s=%d -> F1=%.4f %s | BalAcc=%.4f | PR-AUC=%.4f" % (
        vh_sel_run["arm"], vh_sel_run["seed"],
        vh_sel_eval["f1"]["point"], vh_sel_eval["f1"]["ci95"],
        vh_sel_eval["balanced_accuracy"]["point"], vh_sel_eval["pr_auc"],
    ))
    print("Nested 5-fold CV (164):   F1=%.4f %s | BalAcc=%.4f | PR-AUC=%.4f" % (
        nested_cv_164["f1"]["point"], nested_cv_164["f1"]["ci95"],
        nested_cv_164["balanced_accuracy"]["point"], nested_cv_164["pr_auc"],
    ))
    print("Nested 5-fold CV (162h):  F1=%.4f %s | (154 no-dissent): F1=%.4f %s" % (
        nested_cv_162["f1"]["point"], nested_cv_162["f1"]["ci95"],
        nested_cv_154["f1"]["point"], nested_cv_154["f1"]["ci95"],
    ))
    for arm, info in arm_unbiased.items():
        e = info["ensemble3_val_live_164"]
        m = info["val_hist_median_val_live_164"]
        print("  %-18s Ens3 F1=%.4f %s PR=%.4f | vh-med(s=%d) F1=%.4f %s" % (
            arm, e["f1"]["point"], e["f1"]["ci95"], e["pr_auc"],
            info["val_hist_median_seed"], m["f1"]["point"], m["f1"]["ci95"],
        ))


if __name__ == "__main__":
    main()
