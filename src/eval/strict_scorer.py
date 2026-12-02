#!/usr/bin/env python3
"""
Gate 4 — Unified Deterministic Strict Scorer (`src/eval/strict_scorer.py`, v2).

Fixes ALL scoring bugs caught by Grok, DeepSeek, Opus, and Riemann:
  1. Anchored path/ID normalization for `FAM-[A-Z0-9]{6,10}` and `INV-[A-Z0-9]{6,10}`
     (e.g. `FAM-ZD4QRG-slug.json` or `knowledge/families/FAM-ZD4QRG.json` -> `FAM-ZD4QRG`),
     reporting `formatting_normalized_by_field` and `writer_would_refuse_raw_count`
     as explicit transparent columns (per Opus + AGENTS.md rule 1).
  2. Missing-answer fail-closed fix (Opus G4-1): a missing or parse-errored item
     gets `missing=True`, `valid_id=False`, and scores WRONG on EVERY metric —
     NEVER credited as `ungrouped_kept`!
  3. Strict `family_action` enum + consistency checks:
       - `UNGROUPED` requires `not missing and pred_fam_action == "UNGROUPED" and pred_fam is None`.
       - `JOIN_EXISTING` requires a live `FAM-ID`.
       - `PROPOSE_NEW_FAMILY` requires `pred_fam is None`.
       - Flags invalid `pred_action` / `pred_fam_action` strings and `pred_fam_action is None and pred_fam is not None`.
       - Never credits `existing_family_hit` when `pred_fam_action == "UNGROUPED"`.
  4. `secondary_target_inv_ids` recall + precision + extra-valid + invalid violations.
  5. Explicit `UPDATE_EXISTING`/`SUPERSEDE_EXISTING` gold matching + `SKIP_DUPLICATE`
     diagnostic counters (`skip_duplicate_on_update`, `skip_duplicate_exact_target`).
  6. Exact paired comparison (Opus G4-2 + Riemann tie fix):
       - `collapse_repeats_majority` collapses per-item repeats before pairing.
       - `paired_mcnemar_by_item` pairs strictly by `item_id` (raises ValueError on mismatch),
         fixes continuity-corrected chi2 (`max(0.0, |b-c|-1)^2 / (b+c)`), AND computes
         exact two-sided binomial `p_exact`.
       - `cluster_bootstrap_arm_diff_ci` bootstraps per-item arm differences clustered by
         leaf (`suite_key`), reporting `n_clusters` alongside every 95% CI.
"""

from __future__ import annotations

import glob
import json
import math
import os
import random
import re
from pathlib import Path
from typing import Any

SCORER_VERSION = "strict_scorer/v2.0"

# Anchored path/filename or bare-ID patterns (never extracts an arbitrary ID buried in prose!)
INV_STRICT_RE = re.compile(r"^(?:.*/)?(INV-[A-Z0-9]{6,10})(?:-[A-Za-z0-9._-]+)?(?:\.json)?$")
FAM_STRICT_RE = re.compile(r"^(?:.*/)?(FAM-[A-Z0-9]{6,10})(?:-[A-Za-z0-9._-]+)?(?:\.json)?$")
INV_EXACT_RE = re.compile(r"^INV-[A-Z0-9]{6,10}$")
FAM_EXACT_RE = re.compile(r"^FAM-[A-Z0-9]{6,10}$")

VALID_ACTIONS = {"MINT_NEW", "UPDATE_EXISTING", "SUPERSEDE_EXISTING", "SKIP_DUPLICATE"}
VALID_FAM_ACTIONS = {"JOIN_EXISTING", "PROPOSE_NEW_FAMILY", "UNGROUPED"}


def normalize_inv_id(raw: Any) -> tuple[str | None, bool, bool]:
    """Return (normalized_id, was_normalized, writer_would_refuse_raw)."""
    if raw is None or not isinstance(raw, str):
        return None, False, False
    s = raw.strip()
    if not s:
        return None, False, False
    if INV_EXACT_RE.match(s):
        return s, False, False
    m = INV_STRICT_RE.match(s)
    if m:
        return m.group(1), True, True
    return s, False, True


def normalize_fam_id(raw: Any) -> tuple[str | None, bool, bool]:
    """Return (normalized_id, was_normalized, writer_would_refuse_raw)."""
    if raw is None or not isinstance(raw, str):
        return None, False, False
    s = raw.strip()
    if not s:
        return None, False, False
    if FAM_EXACT_RE.match(s):
        return s, False, False
    m = FAM_STRICT_RE.match(s)
    if m:
        return m.group(1), True, True
    return s, False, True


def load_snapshot_id_sets(snapshot_dir: Path) -> dict[str, set[str]]:
    live_invs: set[str] = set()
    retired_invs: set[str] = set()
    live_fams: set[str] = set()
    retired_fams: set[str] = set()

    for p in glob.glob(str(snapshot_dir / "knowledge" / "invariants" / "*.json")):
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8"))
        except Exception:
            continue
        iid = d.get("id") or normalize_inv_id(os.path.basename(p))[0]
        if not iid:
            continue
        if d.get("status") == "retired" or d.get("state") == "retired":
            retired_invs.add(iid)
        else:
            live_invs.add(iid)

    for p in glob.glob(str(snapshot_dir / "knowledge" / "families" / "*.json")):
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8"))
        except Exception:
            continue
        fid = d.get("id") or normalize_fam_id(os.path.basename(p))[0]
        if not fid:
            continue
        if d.get("status") == "retired" or d.get("state") == "retired":
            retired_fams.add(fid)
        else:
            live_fams.add(fid)

    return {
        "live_invs": live_invs,
        "retired_invs": retired_invs,
        "live_fams": live_fams,
        "retired_fams": retired_fams,
        "live_fam_codes": {f.split("-", 1)[1] for f in live_fams if "-" in f},
    }


def score_decisions(
    suite_items: list[dict[str, Any]],
    raw_decisions: list[dict[str, Any]] | None,
    snapshot_dir: Path,
    suite_key: str = "",
    parse_error: bool = False,
) -> dict[str, Any]:
    id_sets = load_snapshot_id_sets(snapshot_dir)
    live_invs = id_sets["live_invs"]
    retired_invs = id_sets["retired_invs"]
    live_fams = id_sets["live_fams"]
    retired_fams = id_sets["retired_fams"]
    live_fam_codes = id_sets["live_fam_codes"]

    expected_ids = {it["item_id"] for it in suite_items}
    by_item: dict[str, dict[str, Any]] = {}
    duplicate_item_violations = 0
    extra_item_violations = 0
    for d in raw_decisions or []:
        if not isinstance(d, dict):
            continue
        iid = str(d.get("item_id") or "")
        if iid not in expected_ids:
            extra_item_violations += 1
            continue
        if iid in by_item:
            duplicate_item_violations += 1
            continue
        by_item[iid] = d

    missing_item_violations = len(expected_ids) - len(by_item)

    strict_at = 0
    updates_strict = 0
    updates_total = 0
    mints_strict = 0
    mints_total = 0
    skip_dup_on_update = 0
    skip_dup_exact_target = 0
    existing_fam_hit = 0
    existing_fam_total = 0
    ungrouped_kept_strict = 0
    ungrouped_total = 0
    sec_expected_total = 0
    sec_pred_total = 0
    sec_hit_total = 0
    sec_extra_valid_violations = 0
    sec_invalid_violations = 0
    invalid_action_enum_violations = 0
    fam_action_consistency_violations = 0
    retired_fam_violations = 0
    retired_inv_violations = 0
    hallucinated_id_violations = 0
    fam_as_inv_prefix_confusions = 0
    writer_would_refuse_raw_count = 0
    norm_by_field = {"target_inv_id": 0, "family_id": 0, "secondary_target_inv_ids": 0}

    rows: list[dict[str, Any]] = []

    for it in suite_items:
        item_id = it["item_id"]
        ht = it["historical_truth"]
        hist_action = ht["action"]
        hist_inv_id = ht["inv_id"]
        hist_existing_fams = list(ht.get("existing_target_fams") or [])
        hist_post_fams = list(ht.get("post_fams") or [])
        hist_sec = set(ht.get("secondary_target_inv_ids") or [])

        is_missing = item_id not in by_item
        dec = by_item.get(item_id) or {}

        pred_action = dec.get("action") if not is_missing else None
        raw_target = dec.get("target_inv_id") if not is_missing else None
        raw_fam = dec.get("family_id") if not is_missing else None
        pred_fam_action = dec.get("family_action") if not is_missing else None
        raw_sec = (dec.get("secondary_target_inv_ids") or []) if not is_missing else []

        pred_target, norm_t, ref_t = normalize_inv_id(raw_target)
        pred_fam, norm_f, ref_f = normalize_fam_id(raw_fam)
        if norm_t:
            norm_by_field["target_inv_id"] += 1
        if norm_f:
            norm_by_field["family_id"] += 1
        if ref_t:
            writer_would_refuse_raw_count += 1
        if ref_f:
            writer_would_refuse_raw_count += 1

        # Action & Target scoring (explicit per-gold-action handling; missing ALWAYS fails!)
        at_ok = False
        if hist_action == "MINT_NEW":
            mints_total += 1
            if not is_missing and pred_action == "MINT_NEW" and pred_target is None:
                at_ok = True
                mints_strict += 1
        elif hist_action in ("UPDATE_EXISTING", "SUPERSEDE_EXISTING"):
            updates_total += 1
            if not is_missing and pred_action in ("UPDATE_EXISTING", "SUPERSEDE_EXISTING") and pred_target == hist_inv_id:
                at_ok = True
                updates_strict += 1
            elif not is_missing and pred_action == "SKIP_DUPLICATE":
                skip_dup_on_update += 1
                if pred_target == hist_inv_id:
                    skip_dup_exact_target += 1
        elif hist_action == "SKIP_DUPLICATE":
            if not is_missing and pred_action == "SKIP_DUPLICATE" and pred_target == hist_inv_id:
                at_ok = True

        if at_ok:
            strict_at += 1

        # Enum validation
        if not is_missing and pred_action not in VALID_ACTIONS:
            invalid_action_enum_violations += 1

        # Family scoring (Opus G4-1: missing NEVER gets credit!)
        if hist_existing_fams:
            existing_fam_total += 1
            if not is_missing and pred_fam_action != "UNGROUPED" and pred_fam in hist_existing_fams:
                existing_fam_hit += 1
        elif not hist_post_fams:
            ungrouped_total += 1
            if not is_missing and pred_fam_action == "UNGROUPED" and pred_fam is None:
                ungrouped_kept_strict += 1

        # Family-action consistency checks (only on present rows; missing already counted)
        if not is_missing:
            if pred_fam_action is not None and pred_fam_action not in VALID_FAM_ACTIONS:
                fam_action_consistency_violations += 1
            elif pred_fam_action is None and pred_fam is not None:
                fam_action_consistency_violations += 1
            elif pred_fam_action == "UNGROUPED" and pred_fam is not None:
                fam_action_consistency_violations += 1
            elif pred_fam_action == "PROPOSE_NEW_FAMILY" and pred_fam is not None:
                fam_action_consistency_violations += 1
            elif pred_fam_action == "JOIN_EXISTING" and (not pred_fam or pred_fam not in live_fams):
                fam_action_consistency_violations += 1

        # Secondary target scoring (recall + precision + invalid violations)
        norm_sec: list[str] = []
        for s in raw_sec:
            ns, was_n, was_ref = normalize_inv_id(s)
            if was_n:
                norm_by_field["secondary_target_inv_ids"] += 1
            if was_ref:
                writer_would_refuse_raw_count += 1
            if ns:
                norm_sec.append(ns)
        norm_sec_set = set(norm_sec)
        sec_pred_total += len(norm_sec_set)
        if hist_sec:
            sec_expected_total += len(hist_sec)
            sec_hit_total += len(hist_sec & norm_sec_set)
        for ns in norm_sec_set:
            if ns not in live_invs:
                sec_invalid_violations += 1
            elif ns not in hist_sec:
                sec_extra_valid_violations += 1

        # Hallucination / retired ID checks
        row_valid_id = not is_missing
        if pred_fam:
            if pred_fam in retired_fams:
                retired_fam_violations += 1
                row_valid_id = False
            elif pred_fam not in live_fams:
                hallucinated_id_violations += 1
                row_valid_id = False

        if pred_target:
            if pred_target in retired_invs:
                retired_inv_violations += 1
                row_valid_id = False
            elif pred_target not in live_invs:
                hallucinated_id_violations += 1
                row_valid_id = False
                if pred_target.startswith("INV-") and pred_target.split("-", 1)[1] in live_fam_codes:
                    fam_as_inv_prefix_confusions += 1

        rows.append({
            "item_id": item_id,
            "suite_key": suite_key,
            "target_origin": it.get("target_origin"),
            "missing": is_missing,
            "parse_error": parse_error,
            "valid_id": row_valid_id,
            "hist_action": hist_action,
            "hist_inv_id": hist_inv_id,
            "hist_existing_fams": hist_existing_fams,
            "hist_post_fams": hist_post_fams,
            "pred_action": pred_action,
            "pred_target": pred_target,
            "pred_family_action": pred_fam_action,
            "pred_family_id": pred_fam,
            "pred_secondary": sorted(norm_sec_set),
            "strict_at_ok": at_ok,
        })

    sec_precision = round(sec_hit_total / sec_pred_total, 4) if sec_pred_total else None
    sec_recall = round(sec_hit_total / sec_expected_total, 4) if sec_expected_total else None

    return {
        "scorer_version": SCORER_VERSION,
        "suite_key": suite_key,
        "items_total": len(suite_items),
        "items_returned": len(by_item),
        "strict_action_target": strict_at,
        "updates_strict": updates_strict,
        "updates_total": updates_total,
        "mints_strict": mints_strict,
        "mints_total": mints_total,
        "skip_duplicate_on_update": skip_dup_on_update,
        "skip_duplicate_exact_target": skip_dup_exact_target,
        "existing_family_hit": existing_fam_hit,
        "existing_family_total": existing_fam_total,
        "ungrouped_kept_strict": ungrouped_kept_strict,
        "ungrouped_total": ungrouped_total,
        "secondary_hit": sec_hit_total,
        "secondary_expected_total": sec_expected_total,
        "secondary_pred_total": sec_pred_total,
        "secondary_recall": sec_recall,
        "secondary_precision": sec_precision,
        "secondary_extra_valid_violations": sec_extra_valid_violations,
        "secondary_invalid_violations": sec_invalid_violations,
        "invalid_action_enum_violations": invalid_action_enum_violations,
        "family_action_consistency_violations": fam_action_consistency_violations,
        "retired_fam_violations": retired_fam_violations,
        "retired_inv_violations": retired_inv_violations,
        "hallucinated_id_violations": hallucinated_id_violations,
        "fam_as_inv_prefix_confusions": fam_as_inv_prefix_confusions,
        "formatting_normalized_count": sum(norm_by_field.values()),
        "formatting_normalized_by_field": norm_by_field,
        "writer_would_refuse_raw_count": writer_would_refuse_raw_count,
        "duplicate_item_violations": duplicate_item_violations,
        "extra_item_violations": extra_item_violations,
        "missing_item_violations": missing_item_violations,
        "rows": rows,
    }


def _percentile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


def cluster_bootstrap_binary_ci(
    y_true: list[int],
    y_pred: list[int],
    cluster_ids: list[str],
    n_boot: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """95% cluster-bootstrap CI for F1, balanced accuracy, precision, recall, accuracy."""
    if not (len(y_true) == len(y_pred) == len(cluster_ids)):
        raise ValueError("y_true, y_pred, cluster_ids must have identical lengths")
    clusters: dict[str, list[int]] = {}
    for idx, cid in enumerate(cluster_ids):
        clusters.setdefault(cid, []).append(idx)
    c_keys = sorted(clusters.keys())

    def metrics(idxs: list[int]) -> tuple[float, float, float, float, float]:
        tp = fp = tn = fn = 0
        for i in idxs:
            yt, yp = y_true[i], y_pred[i]
            if yt == 1 and yp == 1:
                tp += 1
            elif yt == 0 and yp == 1:
                fp += 1
            elif yt == 0 and yp == 0:
                tn += 1
            else:
                fn += 1
        acc = (tp + tn) / max(1, tp + fp + tn + fn)
        prec = tp / max(1, tp + fp)
        rec = tp / max(1, tp + fn)
        spec = tn / max(1, tn + fp)
        bal = 0.5 * (rec + spec)
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        return acc, bal, prec, rec, f1

    pt = metrics(list(range(len(y_true))))
    rng = random.Random(seed)
    boots: list[list[float]] = [[], [], [], [], []]
    for _ in range(n_boot):
        sampled_c = [rng.choice(c_keys) for _ in range(len(c_keys))]
        idxs = [i for c in sampled_c for i in clusters[c]]
        vals = metrics(idxs)
        for k in range(5):
            boots[k].append(vals[k])

    names = ["accuracy", "balanced_accuracy", "precision", "recall", "f1"]
    out: dict[str, Any] = {"n": len(y_true), "n_clusters": len(c_keys)}
    for k, name in enumerate(names):
        s = sorted(boots[k])
        out[name] = {"point": round(pt[k], 4), "ci95": [round(_percentile(s, 0.025), 4), round(_percentile(s, 0.975), 4)]}
    return out


def collapse_repeats_majority(repeat_scored_lists: list[list[dict[str, Any]]]) -> dict[str, bool]:
    """Collapse n repeat scored row-lists into per-item strict majority boolean (`> n/2`)."""
    counts: dict[str, list[bool]] = {}
    for rep_rows in repeat_scored_lists:
        for r in rep_rows:
            counts.setdefault(r["item_id"], []).append(bool(r["strict_at_ok"]))
    return {iid: (sum(vs) > len(vs) / 2.0) for iid, vs in sorted(counts.items())}


def exact_binomial_two_sided_p(b: int, c: int) -> float:
    """Exact two-sided binomial McNemar p-value for discordant counts (b, c)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def paired_mcnemar_by_item(
    arm_a_by_item: dict[str, bool],
    arm_b_by_item: dict[str, bool],
) -> dict[str, Any]:
    """
    Exact item-ID-keyed paired McNemar comparison (`arm_b` vs `arm_a`).
    Raises ValueError on any mismatched item_id keys (never relies on `assert`).
    """
    keys_a = set(arm_a_by_item.keys())
    keys_b = set(arm_b_by_item.keys())
    if keys_a != keys_b:
        raise ValueError(
            f"Mismatched item_ids between arms: only_in_a={sorted(keys_a - keys_b)[:5]}, "
            f"only_in_b={sorted(keys_b - keys_a)[:5]}"
        )
    a_ok_b_ok = b_wins = a_wins = both_wrong = 0
    for iid in sorted(keys_a):
        ca = bool(arm_a_by_item[iid])
        cb = bool(arm_b_by_item[iid])
        if ca and cb:
            a_ok_b_ok += 1
        elif (not ca) and cb:
            b_wins += 1
        elif ca and (not cb):
            a_wins += 1
        else:
            both_wrong += 1

    disc = b_wins + a_wins
    chi2_cc = (max(0.0, abs(b_wins - a_wins) - 1.0) ** 2) / disc if disc > 0 else 0.0
    p_chi2_cc = math.erfc(math.sqrt(chi2_cc / 2.0)) if disc > 0 else 1.0
    p_exact = exact_binomial_two_sided_p(b_wins, a_wins)
    return {
        "n_items": len(keys_a),
        "both_correct": a_ok_b_ok,
        "arm_b_wins": b_wins,
        "arm_a_wins": a_wins,
        "both_wrong": both_wrong,
        "net_gain_b_minus_a": b_wins - a_wins,
        "mcnemar_p_exact": round(p_exact, 6),
        "mcnemar_chi2_cc": round(chi2_cc, 4),
        "mcnemar_p_chi2_cc": round(p_chi2_cc, 6),
    }


def cluster_bootstrap_arm_diff_ci(
    arm_a_by_item: dict[str, float],
    arm_b_by_item: dict[str, float],
    cluster_by_item: dict[str, str],
    n_boot: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """Leaf-clustered 95% bootstrap CI for mean per-item difference (`arm_b - arm_a`)."""
    keys = sorted(arm_a_by_item.keys())
    if set(keys) != set(arm_b_by_item.keys()) or not set(keys).issubset(cluster_by_item.keys()):
        raise ValueError("Mismatched item_ids or missing cluster_ids for arm diff bootstrap")
    clusters: dict[str, list[float]] = {}
    all_diffs: list[float] = []
    for k in keys:
        d = float(arm_b_by_item[k]) - float(arm_a_by_item[k])
        all_diffs.append(d)
        clusters.setdefault(cluster_by_item[k], []).append(d)
    c_keys = sorted(clusters.keys())
    point_mean = sum(all_diffs) / max(1, len(all_diffs))
    point_sum = sum(all_diffs)

    rng = random.Random(seed)
    boot_means: list[float] = []
    boot_sums: list[float] = []
    for _ in range(n_boot):
        picked = [rng.choice(c_keys) for _ in range(len(c_keys))]
        ds = [x for c in picked for x in clusters[c]]
        boot_means.append(sum(ds) / max(1, len(ds)))
        boot_sums.append(sum(ds))
    boot_means.sort()
    boot_sums.sort()
    return {
        "n_items": len(keys),
        "n_clusters": len(c_keys),
        "mean_diff_b_minus_a": {
            "point": round(point_mean, 4),
            "ci95": [round(_percentile(boot_means, 0.025), 4), round(_percentile(boot_means, 0.975), 4)],
        },
        "sum_diff_b_minus_a": {
            "point": round(point_sum, 4),
            "ci95": [round(_percentile(boot_sums, 0.025), 4), round(_percentile(boot_sums, 0.975), 4)],
        },
    }
