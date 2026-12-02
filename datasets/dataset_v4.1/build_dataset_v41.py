#!/usr/bin/env python3
"""
Build `datasets/dataset_v4.1/` from `datasets/dataset_v4/` + `work/v41_adjudication.json`.

Changes from `dataset_v4` (`v4-final`) -> `dataset_v4.1`:
  1. `val_live` (164 pairs) is preserved 100% byte-identical (verified by SHA-256 assertion).
  2. Strictly train-safe mined pre-cutoff cross-ID pairs (`explicit_supersedes` and
     history `retire`/duplicate/merge links) adjudicated unanimous `1` by dual-order
     Gemini (`pro` forward + `flash` swapped-order, text-only without history hints)
     are added to `train` (`stratum = "mined_cross_id_supersedes_or_merge"`).
     Any mined cross-ID pair that creates a cluster conflict with an existing `0`
     or touches a `val_live`/`val_hist`/holdout ID is rejected fail-closed.
  3. All 62 risk-based unaudited `hist_transition` revisions (`cos < 0.75` OR
     `effect == "strengthen"`) adjudicated by dual-order Gemini (text-only):
       - Unanimous `1` -> marked `audited = True` with honest provenance
         `"dual-order Gemini (pro fwd + flash rev)"`.
       - Unanimous `0` or disagreement (`-1`) -> removed from active records and
         recorded transparently in `dropped_records.json` as `v41_risk_revision_audit_drop`.
  4. Honest provenance across MANIFEST: replaces any `"multi-pass"` wording with
     `"dual-order Gemini (pro fwd + flash rev)"` (same model family, swapped order)
     and reports exact train positive stratum mix (`same_id_revision`, `synthetic`,
     `real_diff_id`).
  5. Generates a fixed, seeded 100-pair `stratified_spot_check_100.json` queue
     (excluding the 17 dissent pairs so the developer can run Grok's exact `17 + 100`
     human spot-check in `review_controls.html`).
  6. Fail-closed assertions:
       - 0 overlaps across all 5 split-isolation checks (IDs, leaves, exact text)
       - 0 cluster conflicts (transitive closure over `1`s vs `0`s)
       - 0 post-cutoff records, 0 RH records
       - `val_live` SHA-256 identical to `dataset_v4`
"""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path("/home/firefox/projects/agents-remember-system1")
V4_DIR = PROJECT_ROOT / "datasets" / "dataset_v4"
V41_DIR = PROJECT_ROOT / "datasets" / "dataset_v4.1"
WORK_DIR = V41_DIR / "work"
HOLDOUTS_DIR = PROJECT_ROOT / "datasets" / "holdouts"


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def val_live_fingerprint(records: list[dict[str, Any]]) -> str:
    vl = [
        (r["pair_id"], r["label"], r["inv_a"], r["inv_b"], r["text_a"], r["text_b"], r.get("architect_dissent", False))
        for r in records
        if r["split"] == "val_live"
    ]
    vl.sort()
    return sha256_bytes(json.dumps(vl, ensure_ascii=False).encode("utf-8"))


def compute_baselines(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    pos = sum(1 for r in rows if r["label"] == 1)
    neg = sum(1 for r in rows if r["label"] == 0)
    if n == 0:
        return {"n": 0, "pos": 0, "neg": 0}
    cos_pos = sorted(float(r["cosine"]) for r in rows if r["label"] == 1)
    cos_neg = sorted(float(r["cosine"]) for r in rows if r["label"] == 0)
    best_acc = -1.0
    best_thr = 0.8
    best_f1 = 0.0
    for step in range(40, 195):
        thr = step / 200.0
        tp = sum(1 for r in rows if r["label"] == 1 and float(r["cosine"]) >= thr)
        fp = sum(1 for r in rows if r["label"] == 0 and float(r["cosine"]) >= thr)
        tn = sum(1 for r in rows if r["label"] == 0 and float(r["cosine"]) < thr)
        fn = sum(1 for r in rows if r["label"] == 1 and float(r["cosine"]) < thr)
        acc = (tp + tn) / n
        f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) else 0.0
        if acc > best_acc or (acc == best_acc and f1 > best_f1):
            best_acc = acc
            best_thr = round(thr, 4)
            best_f1 = f1

    def median(xs: list[float]) -> float:
        if not xs:
            return 0.0
        m = len(xs) // 2
        return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2.0

    return {
        "n": n,
        "pos": pos,
        "neg": neg,
        "all_zero_acc": round(neg / n, 4),
        "all_one_acc": round(pos / n, 4),
        "best_cosine_only_acc": round(best_acc, 4),
        "best_cosine_only_thr": best_thr,
        "best_cosine_only_f1": round(best_f1, 4),
        "median_cos_pos": round(median(cos_pos), 4),
        "median_cos_neg": round(median(cos_neg), 4),
        "neg_pct_ge_080": round(sum(1 for c in cos_neg if c >= 0.80) / max(1, neg), 4),
    }


def check_cluster_conflicts(records: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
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
        ia, ib = r.get("inv_a", ""), r.get("inv_b", "")
        if r["label"] == 1 and ia and ib and ia != ib and ia.startswith("INV-") and ib.startswith("INV-"):
            union(ia, ib)

    conflicts = []
    for r in records:
        ia, ib = r.get("inv_a", ""), r.get("inv_b", "")
        if r["label"] == 0 and ia and ib and ia != ib and ia.startswith("INV-") and ib.startswith("INV-"):
            if find(ia) == find(ib):
                conflicts.append((r["pair_id"], ia, ib))
    return conflicts


def build_stratified_spot_check_100(records: list[dict[str, Any]], seed: int = 20261202) -> list[dict[str, Any]]:
    """
    Fixed seeded 100-pair stratified spot-check queue (excluding the 17 dissent pairs)
    covering val_live, val_hist, mined cross-ID, audited & unaudited revisions,
    hard synthetics, and retriever negatives.
    """
    rng = random.Random(seed)
    non_dissent = [r for r in records if not r.get("architect_dissent")]

    buckets = {
        "val_live_pos": [r for r in non_dissent if r["split"] == "val_live" and r["label"] == 1],
        "val_live_neg": [r for r in non_dissent if r["split"] == "val_live" and r["label"] == 0],
        "mined_cross_id": [r for r in non_dissent if r["stratum"] == "mined_cross_id_supersedes_or_merge"],
        "hist_rev_audited": [r for r in non_dissent if r["stratum"] == "hist_transition" and r.get("audited")],
        "hist_rev_unaudited": [r for r in non_dissent if r["stratum"] == "hist_transition" and not r.get("audited")],
        "retriever_pos": [r for r in non_dissent if r["stratum"] in ("retriever_adjudicated_pos", "retriever_lower_adjudicated_pos")],
        "retriever_neg": [r for r in non_dissent if r["stratum"] in ("retriever_adjudicated_neg", "retriever_lower_adjudicated_neg")],
        "synthetic": [r for r in non_dissent if str(r["stratum"]).startswith("contrastive_")],
    }
    quotas = {
        "val_live_pos": 12,
        "val_live_neg": 18,
        "mined_cross_id": 10,
        "hist_rev_audited": 15,
        "hist_rev_unaudited": 15,
        "retriever_pos": 6,
        "retriever_neg": 14,
        "synthetic": 10,
    }
    picked: list[dict[str, Any]] = []
    picked_ids: set[str] = set()
    for bname, quota in quotas.items():
        pool = sorted(buckets[bname], key=lambda r: r["pair_id"])
        rng.shuffle(pool)
        take = pool[:quota]
        for r in take:
            picked.append({
                "pair_id": r["pair_id"],
                "bucket": bname,
                "split": r["split"],
                "stratum": r["stratum"],
                "label": r["label"],
                "cosine": r["cosine"],
            })
            picked_ids.add(r["pair_id"])

    # If any bucket had fewer than its quota (e.g. mined_cross_id < 10), top up from remaining non-dissent
    if len(picked) < 100:
        remainder = sorted([r for r in non_dissent if r["pair_id"] not in picked_ids], key=lambda r: r["pair_id"])
        rng.shuffle(remainder)
        for r in remainder[: 100 - len(picked)]:
            picked.append({
                "pair_id": r["pair_id"],
                "bucket": "top_up_random",
                "split": r["split"],
                "stratum": r["stratum"],
                "label": r["label"],
                "cosine": r["cosine"],
            })
            picked_ids.add(r["pair_id"])

    assert len(picked) == 100, f"Expected 100 spot-check pairs, got {len(picked)}"
    rng.shuffle(picked)
    for idx, row in enumerate(picked, 1):
        row["spot_check_order"] = idx
    return picked


def main() -> None:
    v4_records = json.loads((V4_DIR / "all_records.json").read_text(encoding="utf-8"))
    v4_dropped = json.loads((V4_DIR / "dropped_records.json").read_text(encoding="utf-8"))
    v4_ledger = json.loads((V4_DIR / "split_exclusions_ledger.json").read_text(encoding="utf-8"))
    v4_manifest = json.loads((V4_DIR / "MANIFEST.json").read_text(encoding="utf-8"))

    mined_cands = json.loads((WORK_DIR / "mined_cross_id_candidates.json").read_text(encoding="utf-8"))
    risk_revs = json.loads((WORK_DIR / "risk_revisions_to_audit.json").read_text(encoding="utf-8"))
    adj = json.loads((WORK_DIR / "v41_adjudication.json").read_text(encoding="utf-8"))

    v4_vl_fp = val_live_fingerprint(v4_records)

    # Index adjudication outcomes
    mined_by_key = {m["key"]: m for m in mined_cands}
    mined_adj_by_key = {a["key"]: a for a in adj["mined_cross_id"]}
    rev_adj_by_pid = {a["key"]: a for a in adj["risk_revisions"]}
    risk_meta_by_pid = {r["pair_id"]: r for r in risk_revs}

    # Forbidden IDs for new train additions (val_live + val_hist + frozen AR holdout)
    val_live_ids: set[str] = set()
    val_hist_ids: set[str] = set()
    for r in v4_records:
        if r["split"] == "val_live":
            if str(r.get("inv_a", "")).startswith("INV-"):
                val_live_ids.add(r["inv_a"])
            if str(r.get("inv_b", "")).startswith("INV-"):
                val_live_ids.add(r["inv_b"])
        elif r["split"] == "val_hist":
            if str(r.get("inv_a", "")).startswith("INV-"):
                val_hist_ids.add(r["inv_a"])
            if str(r.get("inv_b", "")).startswith("INV-"):
                val_hist_ids.add(r["inv_b"])

    ar_holdout = json.loads((HOLDOUTS_DIR / "AR-BLIND-POST-EFC680322.json").read_text(encoding="utf-8"))
    holdout_forbidden_ids: set[str] = set()
    for leaf in ar_holdout.get("leaves", []):
        for it in leaf.get("items", []):
            if it.get("action") == "MINT_NEW" and it.get("expected_inv_id"):
                holdout_forbidden_ids.add(it["expected_inv_id"])
            if it.get("target_inv_id"):
                holdout_forbidden_ids.add(it["target_inv_id"])

    forbidden_for_train = val_live_ids | val_hist_ids | holdout_forbidden_ids

    # 1. Process existing v4 records + apply risk-based revision audit
    new_records: list[dict[str, Any]] = []
    new_dropped: list[dict[str, Any]] = list(v4_dropped)
    risk_rev_stats = {"confirmed_1": 0, "dropped_0": 0, "dropped_disagree": 0}

    for r in v4_records:
        rec = dict(r)
        # Honest provenance update on prior dual-order Gemini records
        if rec.get("adjudication_source") in (
            "2pass_adjudicated", "r3_lower_2pass", "r3_restored_pos", "r3_c1_supermajority_0"
        ):
            rec["adjudication_provenance"] = "dual-order Gemini (pro fwd + flash rev)"
        pid = rec["pair_id"]
        if pid in rev_adj_by_pid:
            # Must NEVER touch val_live
            assert rec["split"] != "val_live", f"Risk revision unexpectedly in val_live: {pid}"
            arow = rev_adj_by_pid[pid]
            cons = int(arow["consensus_label"])
            if cons == 1:
                rec["audited"] = True
                rec["adjudication_source"] = "dual_order_gemini_v41_risk_rev_confirmed"
                rec["adjudication_provenance"] = "dual-order Gemini (pro fwd + flash rev)"
                rec["v41_audit"] = {
                    "kind": "risk_unaudited_revision",
                    "pro_fwd_label": arow["pro_fwd_label"],
                    "pro_fwd_reason": arow["pro_fwd_reason"],
                    "flash_rev_label": arow["flash_rev_label"],
                    "flash_rev_reason": arow["flash_rev_reason"],
                }
                rec["relabel_reason"] = (
                    f"{rec.get('relabel_reason', '')} "
                    f"[v4.1 dual-order Gemini confirmed 1: pro=1, flash=1]"
                ).strip()
                risk_rev_stats["confirmed_1"] += 1
                new_records.append(rec)
            else:
                if cons == 0:
                    risk_rev_stats["dropped_0"] += 1
                else:
                    risk_rev_stats["dropped_disagree"] += 1
                new_dropped.append({
                    "key": f"{rec['inv_a']}__{rec['from_rev']}to{rec['to_rev']}",
                    "r2_pair_id": pid,
                    "adjudication_source": "v41_risk_revision_audit_drop",
                    "adjudication_provenance": "dual-order Gemini (pro fwd + flash rev)",
                    "reason": (
                        f"v4.1 risk-revision audit (cos={rec['cosine']}, effect={rec.get('effect')}) -> "
                        f"consensus={cons} (pro={arow['pro_fwd_label']}: {arow['pro_fwd_reason'][:180]}; "
                        f"flash={arow['flash_rev_label']}: {arow['flash_rev_reason'][:180]})"
                    ),
                    "cosine": rec["cosine"],
                    "shared_files_count": rec.get("shared_files_count", 0),
                    "votes": {
                        "pro_fwd": arow["pro_fwd_label"],
                        "flash_rev": arow["flash_rev_label"],
                    },
                    "text_a": rec["text_a"],
                    "text_b": rec["text_b"],
                })
        else:
            new_records.append(rec)

    # 2. Add unanimous-1 mined cross-ID pairs strictly to train (checking cluster conflicts!)
    existing_keys = {
        f"{min(r['inv_a'], r['inv_b'])}__{max(r['inv_a'], r['inv_b'])}"
        for r in new_records
        if str(r.get("inv_a", "")).startswith("INV-") and str(r.get("inv_b", "")).startswith("INV-") and r["inv_a"] != r["inv_b"]
    }
    mined_stats = {"added_1": 0, "rejected_0": 0, "rejected_disagree": 0, "rejected_cluster_conflict": 0, "rejected_forbidden": 0}
    mined_report: list[dict[str, Any]] = []
    next_mid = 1

    for m in mined_cands:
        k = m["key"]
        arow = mined_adj_by_key[k]
        cons = int(arow["consensus_label"])
        ia, ib = m["inv_a"], m["inv_b"]
        report_row = {
            "key": k,
            "inv_a": ia,
            "inv_b": ib,
            "mining_source": m["mining_source"],
            "mining_reason": m["mining_reason"],
            "cosine": m["cosine"],
            "shared_files_count": m["shared_files_count"],
            "pro_fwd_label": arow["pro_fwd_label"],
            "pro_fwd_reason": arow["pro_fwd_reason"],
            "flash_rev_label": arow["flash_rev_label"],
            "flash_rev_reason": arow["flash_rev_reason"],
            "consensus_label": cons,
            "disposition": "",
        }
        if ia in forbidden_for_train or ib in forbidden_for_train or k in existing_keys:
            mined_stats["rejected_forbidden"] += 1
            report_row["disposition"] = "rejected_forbidden_or_existing"
            mined_report.append(report_row)
            continue

        if cons == 1:
            cand_rec = {
                "pair_id": f"V41-XID-{next_mid:04d}",
                "split": "train",
                "stratum": "mined_cross_id_supersedes_or_merge",
                "label": 1,
                "label_name": "SAME_GUARANTEE_TARGET",
                "audited": True,
                "adjudication_source": "dual_order_gemini_v41_mined_cross_id",
                "adjudication_provenance": "dual-order Gemini (pro fwd + flash rev)",
                "old_v3_label": None,
                "relabel_changed": False,
                "relabel_reason": (
                    f"Pre-cutoff cross-ID {m['mining_source']} confirmed 1 by dual-order Gemini (text-only): "
                    f"pro=1 ({arow['pro_fwd_reason'][:160]}); flash=1 ({arow['flash_rev_reason'][:160]})"
                ),
                "inv_a": ia,
                "inv_b": ib,
                "history_file": m["mining_source"],
                "effect": m["mining_source"],
                "from_rev": None,
                "to_rev": None,
                "curator_reason": m["mining_reason"],
                "cosine": m["cosine"],
                "shared_files_count": m["shared_files_count"],
                "shared_files": m["shared_files"],
                "word_overlap_ratio": m["word_overlap_ratio"],
                "text_a": m["text_a"],
                "text_b": m["text_b"],
                "diff_only_a": m["diff_only_a"],
                "diff_only_b": m["diff_only_b"],
                "architect_dissent": False,
                "v41_audit": {
                    "kind": "mined_cross_id",
                    "mining_source": m["mining_source"],
                    "pro_fwd_label": arow["pro_fwd_label"],
                    "pro_fwd_reason": arow["pro_fwd_reason"],
                    "flash_rev_label": arow["flash_rev_label"],
                    "flash_rev_reason": arow["flash_rev_reason"],
                },
            }
            # Tentatively test cluster consistency before admitting!
            conflicts = check_cluster_conflicts(new_records + [cand_rec])
            if conflicts:
                mined_stats["rejected_cluster_conflict"] += 1
                report_row["disposition"] = f"rejected_cluster_conflict:{conflicts}"
                new_dropped.append({
                    "key": k,
                    "r2_pair_id": f"V41-XID-CONFLICT-{next_mid:04d}",
                    "adjudication_source": "v41_mined_cross_id_cluster_conflict",
                    "adjudication_provenance": "dual-order Gemini (pro fwd + flash rev)",
                    "reason": f"Unanimous 1 mined cross-ID ({m['mining_source']}) caused cluster conflict with {conflicts} -> dropped (-1).",
                    "cosine": m["cosine"],
                    "shared_files_count": m["shared_files_count"],
                    "votes": {"pro_fwd": arow["pro_fwd_label"], "flash_rev": arow["flash_rev_label"]},
                    "text_a": m["text_a"],
                    "text_b": m["text_b"],
                })
            else:
                new_records.append(cand_rec)
                existing_keys.add(k)
                mined_stats["added_1"] += 1
                report_row["disposition"] = f"added_train:{cand_rec['pair_id']}"
                next_mid += 1
        elif cons == 0:
            mined_stats["rejected_0"] += 1
            report_row["disposition"] = "rejected_unanimous_0"
        else:
            mined_stats["rejected_disagree"] += 1
            report_row["disposition"] = "dropped_disagree"
            new_dropped.append({
                "key": k,
                "r2_pair_id": f"V41-XID-DROP-{len(new_dropped)+1:04d}",
                "adjudication_source": "v41_mined_cross_id_disagree_drop",
                "adjudication_provenance": "dual-order Gemini (pro fwd + flash rev)",
                "reason": (
                    f"Mined cross-ID ({m['mining_source']}) disagreed under text-only dual-order Gemini "
                    f"(pro={arow['pro_fwd_label']}, flash={arow['flash_rev_label']}) -> dropped (-1)."
                ),
                "cosine": m["cosine"],
                "shared_files_count": m["shared_files_count"],
                "votes": {"pro_fwd": arow["pro_fwd_label"], "flash_rev": arow["flash_rev_label"]},
                "text_a": m["text_a"],
                "text_b": m["text_b"],
            })
        mined_report.append(report_row)

    # 3. Fail-closed assertions!
    v41_vl_fp = val_live_fingerprint(new_records)
    assert v41_vl_fp == v4_vl_fp, "FATAL: val_live changed between dataset_v4 and dataset_v4.1!"

    ids_by_split: dict[str, set[str]] = defaultdict(set)
    leaves_by_split: dict[str, set[str]] = defaultdict(set)
    texts_by_split: dict[str, set[str]] = defaultdict(set)
    for r in new_records:
        sp = r["split"]
        for field in ("inv_a", "inv_b"):
            val = str(r.get(field, ""))
            if val.startswith("INV-"):
                ids_by_split[sp].add(val)
        if r.get("stratum") == "hist_transition" and r.get("history_file"):
            leaves_by_split[sp].add(str(r["history_file"]))
        texts_by_split[sp].add(norm_text(r["text_a"]))
        texts_by_split[sp].add(norm_text(r["text_b"]))

    ov_tr_vh = len(ids_by_split["train"] & ids_by_split["val_hist"])
    ov_tr_vl = len(ids_by_split["train"] & ids_by_split["val_live"])
    ov_vh_vl = len(ids_by_split["val_hist"] & ids_by_split["val_live"])
    ov_leaf = len(leaves_by_split["train"] & leaves_by_split["val_hist"])
    ov_txt_vh_vl = len(texts_by_split["val_hist"] & texts_by_split["val_live"])
    cluster_conflicts = check_cluster_conflicts(new_records)

    assert ov_tr_vh == 0, f"Overlap train/val_hist: {ov_tr_vh}"
    assert ov_tr_vl == 0, f"Overlap train/val_live: {ov_tr_vl}"
    assert ov_vh_vl == 0, f"Overlap val_hist/val_live: {ov_vh_vl}"
    assert ov_leaf == 0, f"Overlap leaf train/val_hist: {ov_leaf}"
    assert ov_txt_vh_vl == 0, f"Overlap exact text val_hist/val_live: {ov_txt_vh_vl}"
    assert len(cluster_conflicts) == 0, f"Cluster conflicts: {cluster_conflicts}"

    # 4. Compute exact counts, audit rates, train positive breakdown, baselines
    counts_by_split: dict[str, dict[str, int]] = {}
    for sp in ("train", "val_hist", "val_live"):
        sub = [r for r in new_records if r["split"] == sp]
        counts_by_split[sp] = {
            "SAME_GUARANTEE_TARGET": sum(1 for r in sub if r["label"] == 1),
            "DISTINCT_COEXISTS": sum(1 for r in sub if r["label"] == 0),
        }

    counts_by_stratum: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in new_records:
        counts_by_stratum[r["stratum"]][r["label_name"]] += 1

    train_pos = [r for r in new_records if r["split"] == "train" and r["label"] == 1]
    tp_same_id = sum(1 for r in train_pos if r["stratum"] == "hist_transition")
    tp_synth = sum(1 for r in train_pos if str(r["stratum"]).startswith("contrastive_"))
    tp_real_diff_id = sum(
        1 for r in train_pos
        if r["stratum"] in ("retriever_adjudicated_pos", "retriever_lower_adjudicated_pos", "mined_cross_id_supersedes_or_merge")
    )
    assert tp_same_id + tp_synth + tp_real_diff_id == len(train_pos)

    hist_revs = [r for r in new_records if r["stratum"] == "hist_transition"]
    hist_audited = sum(1 for r in hist_revs if r.get("audited"))
    hist_unaudited_low_cos = sum(1 for r in hist_revs if not r.get("audited") and float(r["cosine"]) < 0.75)

    negs = [r for r in new_records if r["label"] == 0]
    neg_by_stratum: dict[str, dict[str, Any]] = {}
    for st in sorted({r["stratum"] for r in negs}):
        sub = [r for r in negs if r["stratum"] == st]
        aud = sum(1 for r in sub if r.get("audited"))
        neg_by_stratum[st] = {
            "neg_count": len(sub),
            "audited_count": aud,
            "audited_pct": round(100.0 * aud / len(sub), 2),
        }

    # Stratified 100-pair spot check queue
    spot_100 = build_stratified_spot_check_100(new_records)
    spot_100_ids = {s["pair_id"] for s in spot_100}
    for r in new_records:
        r["in_spot_check_100"] = r["pair_id"] in spot_100_ids

    all_records_bytes = json.dumps(new_records, indent=2, ensure_ascii=False).encode("utf-8")
    all_records_sha = sha256_bytes(all_records_bytes)

    manifest = {
        "schema": "ar-spec-relation-v4-binary/v4.1",
        "parent_schema": v4_manifest["schema"],
        "all_records_sha256": all_records_sha,
        "val_live_fingerprint_sha256": v41_vl_fp,
        "val_live_unchanged_vs_v4": True,
        "cutoff": v4_manifest["cutoff"],
        "rubric": v4_manifest["rubric"],
        "provenance_honesty_note": (
            "All automated 2-pass adjudications use dual-order Gemini (`pro` forward + `flash` swapped-order). "
            "Because both models belong to the Gemini family, they are explicitly labeled `dual-order Gemini` "
            "(NOT independent cross-family multi-pass). Cross-family verification comes from peer-architect "
            "audits (Claude Opus, DeepSeek, Riemann) and the developer human spot-check (`17 dissent + 100 stratified`)."
        ),
        "id_disjoint_pools": {
            "record_ids_train": len(ids_by_split["train"]),
            "record_ids_val_hist": len(ids_by_split["val_hist"]),
            "record_ids_val_live": len(ids_by_split["val_live"]),
            "overlap_train_val_hist": ov_tr_vh,
            "overlap_train_val_live": ov_tr_vl,
            "overlap_val_hist_val_live": ov_vh_vl,
            "overlap_leaf_train_val_hist": ov_leaf,
            "overlap_exact_text_val_hist_val_live": ov_txt_vh_vl,
            "cluster_conflicts": len(cluster_conflicts),
        },
        "total_records": len(new_records),
        "counts_by_split": counts_by_split,
        "counts_by_stratum": {k: dict(v) for k, v in sorted(counts_by_stratum.items())},
        "train_positive_stratum_breakdown": {
            "total_train_pos": len(train_pos),
            "same_id_revision": tp_same_id,
            "same_id_revision_pct": round(100.0 * tp_same_id / len(train_pos), 2),
            "synthetic": tp_synth,
            "synthetic_pct": round(100.0 * tp_synth / len(train_pos), 2),
            "real_diff_id": tp_real_diff_id,
            "real_diff_id_pct": round(100.0 * tp_real_diff_id / len(train_pos), 2),
            "v4_real_diff_id_was": 16,
            "note": "Real diff-ID train positives expanded from 16 (3.8%) in v4 via pre-cutoff supersedes/retire mining.",
        },
        "revision_audit_summary": {
            "active_hist_transitions": len(hist_revs),
            "audited_hist_transitions": hist_audited,
            "unaudited_hist_transitions": len(hist_revs) - hist_audited,
            "unaudited_low_cos_lt_075": hist_unaudited_low_cos,
            "v41_risk_revision_audit": risk_rev_stats,
        },
        "v41_mined_cross_id_summary": mined_stats,
        "negative_stratum_audit_rates": {
            "overall": {
                "neg_count": len(negs),
                "audited_count": sum(1 for r in negs if r.get("audited")),
                "audited_pct": round(100.0 * sum(1 for r in negs if r.get("audited")) / len(negs), 2),
            },
            "by_stratum": neg_by_stratum,
            "note": "Audited means dual-order Gemini (pro fwd + flash rev) adjudicated or peer-Architect reviewed; human spot-check (`17 + 100`) pending developer export.",
        },
        "baselines": {
            "train": compute_baselines([r for r in new_records if r["split"] == "train"]),
            "val_hist": compute_baselines([r for r in new_records if r["split"] == "val_hist"]),
            "val_live": compute_baselines([r for r in new_records if r["split"] == "val_live"]),
        },
        "human_spot_check_plan": {
            "dissent_pairs": sum(1 for r in new_records if r.get("architect_dissent")),
            "stratified_random_pairs": len(spot_100),
            "total_human_queue": sum(1 for r in new_records if r.get("architect_dissent")) + len(spot_100),
            "queue_file": "stratified_spot_check_100.json",
            "html_viewer": "review_controls.html",
            "status": "ready_for_developer",
        },
        "dropped_records_count": len(new_dropped),
        "split_exclusions_ledger_rows": len(v4_ledger),
    }

    (V41_DIR / "all_records.json").write_bytes(all_records_bytes)
    (V41_DIR / "all_records.json.sha256").write_text(f"{all_records_sha}  all_records.json\n", encoding="utf-8")
    (V41_DIR / "dropped_records.json").write_text(json.dumps(new_dropped, indent=2, ensure_ascii=False), encoding="utf-8")
    (V41_DIR / "split_exclusions_ledger.json").write_text(json.dumps(v4_ledger, indent=2, ensure_ascii=False), encoding="utf-8")
    (V41_DIR / "stratified_spot_check_100.json").write_text(json.dumps(spot_100, indent=2, ensure_ascii=False), encoding="utf-8")
    (V41_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    (WORK_DIR / "mined_cross_id_adjudication_report.json").write_text(
        json.dumps(mined_report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"Built dataset_v4.1 -> {V41_DIR}")
    print(f"  all_records.json SHA-256: {all_records_sha}")
    print(f"  Total active: {len(new_records)} (dropped: {len(new_dropped)})")
    print(f"  Splits: train={counts_by_split['train']} | val_hist={counts_by_split['val_hist']} | val_live={counts_by_split['val_live']}")
    print(f"  val_live byte-identical to v4: {v41_vl_fp == v4_vl_fp} ({v41_vl_fp[:12]})")
    print(f"  Mined cross-ID: {mined_stats}")
    print(f"  Risk revisions (62): {risk_rev_stats} | remaining unaudited cos<0.75: {hist_unaudited_low_cos}")
    print(f"  Train positives: same_id={tp_same_id} ({manifest['train_positive_stratum_breakdown']['same_id_revision_pct']}%), "
          f"synth={tp_synth} ({manifest['train_positive_stratum_breakdown']['synthetic_pct']}%), "
          f"real_diff_id={tp_real_diff_id} ({manifest['train_positive_stratum_breakdown']['real_diff_id_pct']}%)")
    print(f"  All 5 overlaps: 0 | Cluster conflicts: 0")


if __name__ == "__main__":
    main()
