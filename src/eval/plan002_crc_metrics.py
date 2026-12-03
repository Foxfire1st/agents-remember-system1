#!/usr/bin/env python3
"""
Plan 002 Phase 2 — Shared Leaf-Clustered Split CRC & Power-Aware Evaluation Module.

Implements `protocols/pre_registration_plan002.md` §3.3–§3.4 verbatim:
  - Leaf-clustered Split CRC threshold `lambda_star` at `alpha_FN = 0.05`
    using finite-sample bound `(sum(L_k) + 1) / (K_pos_cal + 1) <= alpha_FN`.
  - Mandatory forced-escalation (`overflow_escalated` or `ood_escalated`) items are
    NEVER demoted to low-risk appendix (0 FN contribution AND 0 noise compression credit).
  - Exact Clopper-Pearson 95% CIs (`scipy.stats.beta.ppf`) for both item-level (micro)
    and leaf-level (macro / zero-miss indicator) FNR.
  - Honest non-`deleteOnly` safe noise compression (excluding AR deterministic `deleteOnly`).
  - High-severity `T1` silent-miss check (`is_high_severity == True` demoted).
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

import numpy as np
from scipy.stats import beta as beta_dist
from sklearn.metrics import average_precision_score, f1_score, roc_auc_score


def clopper_pearson_ci(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Exact two-sided (1-alpha) Clopper-Pearson binomial confidence interval for k/n."""
    if n <= 0:
        return (0.0, 1.0)
    lo = 0.0 if k <= 0 else float(beta_dist.ppf(alpha / 2.0, k, n - k + 1))
    hi = 1.0 if k >= n else float(beta_dist.ppf(1.0 - alpha / 2.0, k + 1, n - k))
    return (round(lo, 4), round(hi, 4))


def expected_calibration_error(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> float:
    if len(y_true) == 0:
        return 0.0
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        if i == n_bins - 1:
            mask = (probs >= lo) & (probs <= hi)
        else:
            mask = (probs >= lo) & (probs < hi)
        cnt = int(mask.sum())
        if cnt > 0:
            acc = float(y_true[mask].mean())
            conf = float(probs[mask].mean())
            ece += (cnt / n) * abs(acc - conf)
    return round(float(ece), 4)


def row_is_delete_only(row: dict[str, Any], task: str) -> bool:
    feats = row.get("features") or {}
    if task == "t2":
        return bool(feats.get("delete_only", False))
    return bool(feats.get("delete_only_all", False))


def leaf_macro_fnr(
    rows: list[dict[str, Any]],
    probs: np.ndarray,
    forced_escalated: np.ndarray,
    lam: float,
) -> tuple[float, int, int, list[float]]:
    """
    Compute per-leaf macro FNR across all leaves with >= 1 positive item.
    An item is demoted (predicted low-risk negative) iff `probs[i] < lam and not forced_escalated[i]`.
    Returns: (mean_leaf_fnr, k_pos_leaves, n_leaves_with_any_miss, per_leaf_fnrs).
    """
    by_leaf: dict[str, list[int]] = defaultdict(list)
    for i, r in enumerate(rows):
        if int(r["label"]) == 1:
            by_leaf[str(r["leaf_id"])].append(i)
    fnrs: list[float] = []
    leaves_with_miss = 0
    for leaf_id in sorted(by_leaf.keys()):
        idxs = by_leaf[leaf_id]
        misses = sum(1 for i in idxs if (probs[i] < lam and not forced_escalated[i]))
        fnr = misses / len(idxs)
        fnrs.append(fnr)
        if misses > 0:
            leaves_with_miss += 1
    k = len(fnrs)
    mean_fnr = float(sum(fnrs) / k) if k > 0 else 0.0
    return mean_fnr, k, leaves_with_miss, fnrs


def calibrate_leaf_crc(
    cal_rows: list[dict[str, Any]],
    cal_probs: np.ndarray,
    cal_forced: np.ndarray,
    alpha_fn: float = 0.05,
) -> dict[str, Any]:
    """
    Select the LARGEST threshold `lambda_star` in [0, 1] such that:
        (sum_{k=1}^{K_pos_cal} L_k(lambda) + 1) / (K_pos_cal + 1) <= alpha_fn
    """
    by_leaf: dict[str, list[int]] = defaultdict(list)
    for i, r in enumerate(cal_rows):
        if int(r["label"]) == 1:
            by_leaf[str(r["leaf_id"])].append(i)
    k_pos = len(by_leaf)
    assert k_pos > 0, "Calibration set must contain >= 1 positive leaf"

    # Candidate thresholds: 0.0 plus unique probabilities of non-forced positive items (and midpoints / just below)
    pos_non_forced = sorted(
        {
            float(cal_probs[i])
            for idxs in by_leaf.values()
            for i in idxs
            if not cal_forced[i]
        }
    )
    # Also include all unique cal probs as dense grid so we find exact supremum threshold
    cands = sorted({0.0, 1.0} | {float(p) for p in cal_probs} | {max(0.0, p - 1e-7) for p in pos_non_forced})

    best_lam = 0.0
    best_bound = 1.0 / (k_pos + 1)
    best_emp = 0.0
    for lam in cands:
        total_loss = 0.0
        for idxs in by_leaf.values():
            misses = sum(1 for i in idxs if (cal_probs[i] < lam and not cal_forced[i]))
            total_loss += misses / len(idxs)
        crc_bound = (total_loss + 1.0) / (k_pos + 1.0)
        if crc_bound <= alpha_fn + 1e-12:
            best_lam = float(lam)
            best_bound = float(crc_bound)
            best_emp = float(total_loss / k_pos)

    return {
        "alpha_fn": alpha_fn,
        "k_pos_leaves_cal": k_pos,
        "lambda_star": round(best_lam, 6),
        "cal_crc_upper_bound": round(best_bound, 4),
        "cal_empirical_leaf_fnr": round(best_emp, 4),
        "zero_miss_bound": round(1.0 / (k_pos + 1.0), 4),
        "one_miss_bound": round(2.0 / (k_pos + 1.0), 4),
    }


def select_action_threshold_val(val_rows: list[dict[str, Any]], val_probs: np.ndarray, lam: float) -> float:
    """Choose tau_action >= lam on val maximizing F1."""
    y = np.array([int(r["label"]) for r in val_rows], dtype=int)
    best_t = max(lam, 0.5)
    best_f1 = -1.0
    for t in np.linspace(max(lam, 0.05), 0.95, 91):
        pred = (val_probs >= t).astype(int)
        f1 = float(f1_score(y, pred, zero_division=0))
        if f1 > best_f1:
            best_f1 = f1
            best_t = float(t)
    return round(best_t, 4)


def evaluate_split(
    rows: list[dict[str, Any]],
    probs: np.ndarray,
    forced_escalated: np.ndarray,
    task: str,
    lam: float,
    tau_action: float,
    subset_mask: np.ndarray | None = None,
) -> dict[str, Any]:
    """Compute complete power-aware Plan 002 Phase 2 metrics on a split (or item_clean subset)."""
    if subset_mask is not None:
        idxs = [i for i, keep in enumerate(subset_mask) if keep]
        rows = [rows[i] for i in idxs]
        probs = probs[idxs]
        forced_escalated = forced_escalated[idxs]

    n = len(rows)
    if n == 0:
        return {"n": 0}

    y = np.array([int(r["label"]) for r in rows], dtype=int)
    n_pos = int(y.sum())
    n_neg = int(n - n_pos)

    demoted = (probs < lam) & (~forced_escalated)
    action = (~demoted) & (~forced_escalated) & (probs >= tau_action)
    uncertain = (~demoted) & (~action)

    # Item-level (micro) FN among positives
    pos_mask = y == 1
    neg_mask = y == 0
    fn_items = int((pos_mask & demoted).sum())
    micro_fnr = fn_items / n_pos if n_pos > 0 else 0.0
    micro_fnr_ci = clopper_pearson_ci(fn_items, n_pos)

    # Leaf-level (macro) FNR among positive leaves
    macro_fnr, k_pos_leaves, leaves_with_miss, _ = leaf_macro_fnr(rows, probs, forced_escalated, lam)
    leaf_any_miss_rate = leaves_with_miss / k_pos_leaves if k_pos_leaves > 0 else 0.0
    leaf_any_miss_ci = clopper_pearson_ci(leaves_with_miss, k_pos_leaves)

    # Non-deleteOnly noise compression (the Plan 002 §5 Phase 2 primary gate!)
    del_only = np.array([row_is_delete_only(r, task) for r in rows], dtype=bool)
    non_del_neg = neg_mask & (~del_only)
    n_non_del_neg = int(non_del_neg.sum())
    n_non_del_neg_demoted = int((non_del_neg & demoted).sum())
    non_del_compression = n_non_del_neg_demoted / n_non_del_neg if n_non_del_neg > 0 else 0.0

    # All-negative compression (for reference only)
    all_neg_demoted = int((neg_mask & demoted).sum())
    all_neg_compression = all_neg_demoted / n_neg if n_neg > 0 else 0.0

    # High-severity silent misses (T1)
    high_sev_total = 0
    high_sev_missed = 0
    if task == "t1":
        for i, r in enumerate(rows):
            lm = r.get("label_meta") or {}
            if lm.get("is_high_severity") or r.get("is_high_severity"):
                high_sev_total += 1
                if demoted[i]:
                    high_sev_missed += 1

    # T2 positive_source recall breakdown (author vs attach & non-file-locator vs file-locator-only)
    pos_by_source: dict[str, dict[str, Any]] = {}
    t2_non_file_recall: dict[str, Any] = {}
    if task == "t2":
        src_counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        nf_tot = 0
        nf_kept = 0
        for i, r in enumerate(rows):
            if int(r["label"]) == 1:
                lm = r.get("label_meta") or {}
                src = str(lm.get("positive_source") or r.get("positive_source", "unknown"))
                src_counts[src][0] += 1
                if not demoted[i]:
                    src_counts[src][1] += 1
                if not lm.get("only_file_locator", False):
                    nf_tot += 1
                    if not demoted[i]:
                        nf_kept += 1
        for src, (tot, kept) in sorted(src_counts.items()):
            pos_by_source[src] = {
                "n": tot,
                "retained": kept,
                "missed": tot - kept,
                "recall": round(kept / tot, 4) if tot else 0.0,
            }
        t2_non_file_recall = {
            "n": nf_tot,
            "retained": nf_kept,
            "missed": nf_tot - nf_kept,
            "fnr": round((nf_tot - nf_kept) / nf_tot, 4) if nf_tot else 0.0,
            "fnr_cp95": list(clopper_pearson_ci(nf_tot - nf_kept, nf_tot)),
        }

    # Discrimination & calibration metrics (computed on all rows; also note if constant label)
    pr_auc = round(float(average_precision_score(y, probs)), 4) if (0 < n_pos < n) else None
    roc_auc = round(float(roc_auc_score(y, probs)), 4) if (0 < n_pos < n) else None
    ece = expected_calibration_error(y, probs)

    out: dict[str, Any] = {
        "n": n,
        "n_pos": n_pos,
        "n_neg": n_neg,
        "n_non_del_neg": n_non_del_neg,
        "k_pos_leaves": k_pos_leaves,
        "pr_auc": pr_auc,
        "roc_auc": roc_auc,
        "ece": ece,
        "forced_escalated_n": int(forced_escalated.sum()),
        "forced_escalated_pct": round(100.0 * float(forced_escalated.mean()), 2),
        "bucket_counts": {
            "ACTION_REQUIRED": int(action.sum()),
            "UNCERTAIN_VERIFY": int(uncertain.sum()),
            "LOW_RISK_APPENDIX": int(demoted.sum()),
        },
        "micro_fn_n": fn_items,
        "micro_fnr": round(micro_fnr, 4),
        "micro_fnr_cp95": list(micro_fnr_ci),
        "micro_recall": round(1.0 - micro_fnr, 4),
        "macro_leaf_fnr": round(macro_fnr, 4),
        "leaves_with_any_miss": leaves_with_miss,
        "leaf_any_miss_rate": round(leaf_any_miss_rate, 4),
        "leaf_any_miss_cp95": list(leaf_any_miss_ci),
        "non_del_noise_compression": round(non_del_compression, 4),
        "non_del_noise_demoted_n": n_non_del_neg_demoted,
        "all_neg_compression": round(all_neg_compression, 4),
        "total_items_demoted_pct": round(100.0 * float(demoted.mean()), 2),
    }
    if task == "t1":
        out["high_severity_total"] = high_sev_total
        out["high_severity_silent_misses"] = high_sev_missed
    if task == "t2":
        out["pos_recall_by_source"] = pos_by_source
        out["non_file_locator_pos"] = t2_non_file_recall
    return out
