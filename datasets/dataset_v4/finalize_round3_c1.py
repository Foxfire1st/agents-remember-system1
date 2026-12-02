#!/usr/bin/env python3
"""
Apply final Round 3 mechanical delta (`v4-final`):
  1. DeepSeek R3 blocker: drop `V4R3-RPO-2008` (`INV-1ZKP4R__INV-CAAWDR`, 2-vs-2 tie:
     Opus+pro=1 vs DeepSeek+flash=0) to `-1`.
  2. Opus R3 C1 (uniform majority symmetry rule for both `1` and `0`):
     - Restore the 10 clearly-`0` `val_live` pairs (5:1 `0` supermajority: Opus 0,
       Riemann 0, pro_fwd 0, flash_rev 0, pro_3rd 0 vs DeepSeek 1):
       V4R2-LIV-0346, 0354, 0369, 0372, 0373, 0403, 0407, 0411, 0412, 0428.
       Keep V4R2-LIV-0382 at `-1` (Opus -1 + DeepSeek 1).
     - Restore the 7 majority-`0` lower-band pairs (4:1 `0` supermajority: Opus 0,
       Riemann 0, pro_fwd 0, flash_rev 0 vs DeepSeek 1):
       V4R2-LOW-0677, 0684, 0688, 0690, 0713, 0716, 0731.
     - Tag all 17 restored pairs with `architect_dissent: true`, `dissent_seat: "deepseek"`
       so they appear first in the developer's browser HTML controls.
  3. Hygiene polish (Riemann & DeepSeek non-blocking notes):
     - Sync `MANIFEST.round1_hygiene.r1_transition_drops = 4`.
     - Add `key` field to all 94 rows of `split_exclusions_ledger.json`.
  4. Re-assert all 5 overlaps == 0, 100% negative audit coverage, and 0 cluster conflicts.
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_dataset_v4 as b  # noqa: E402
import build_dataset_v4_round2 as r2  # noqa: E402

OUT_DIR = b.OUT_DIR
WORK_DIR = OUT_DIR / "work"

OPUS_C1_RESTORE_VAL_LIVE_0 = {
    "V4R2-LIV-0346": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): --write canonical rewrite vs loader refusal/report.",
    "V4R2-LIV-0354": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): language declaration/lock fields vs catalog admission & dependency policy.",
    "V4R2-LIV-0369": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): retry hint carrying sync_source vs repository-default sync semantics.",
    "V4R2-LIV-0372": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): cover.path reanchoring vs governing-row rule.",
    "V4R2-LIV-0373": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): dashboard ensure replacement vs --daemon help-text obligation.",
    "V4R2-LIV-0403": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): compact_tool_schema helper contract vs list_tools application boundary.",
    "V4R2-LIV-0407": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): direct task-document enumeration vs sprint census consumer/scope.",
    "V4R2-LIV-0411": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): resume-refusal receipt vs idempotent request replay.",
    "V4R2-LIV-0412": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): language declaration/lock vs pinned syntax highlight queries.",
    "V4R2-LIV-0428": "5:1 supermajority 0 (Opus/Riemann/2-pass/3rd-judge=0 vs DeepSeek=1): matching declared family effects vs governing-row rule.",
}

OPUS_C1_RESTORE_LOW_0 = {
    "V4R2-LOW-0677": "4:1 supermajority 0 (Opus/Riemann/2-pass=0 vs DeepSeek=1): entity-row tree check vs closeout edited-row recomputation.",
    "V4R2-LOW-0684": "4:1 supermajority 0 (Opus/Riemann/2-pass=0 vs DeepSeek=1): distinct sync-cancel sub-obligations.",
    "V4R2-LOW-0688": "4:1 supermajority 0 (Opus/Riemann/2-pass=0 vs DeepSeek=1): distinct undeclared linked-checkout obligations.",
    "V4R2-LOW-0690": "4:1 supermajority 0 (Opus/Riemann/2-pass=0 vs DeepSeek=1): distinct family governing-row obligations.",
    "V4R2-LOW-0713": "4:1 supermajority 0 (Opus/Riemann/2-pass=0 vs DeepSeek=1): distinct wait-declaration display obligations.",
    "V4R2-LOW-0716": "4:1 supermajority 0 (Opus/Riemann/2-pass=0 vs DeepSeek=1): distinct working-tree observation vs CodeTree forwarding rules.",
    "V4R2-LOW-0731": "4:1 supermajority 0 (Opus/Riemann/2-pass=0 vs DeepSeek=1): distinct Pyrefly file-list vs hook contract rules.",
}


def main() -> None:
    recs = json.loads((OUT_DIR / "all_records.json").read_text(encoding="utf-8"))
    dropped = json.loads((OUT_DIR / "dropped_records.json").read_text(encoding="utf-8"))
    ledger = json.loads((OUT_DIR / "split_exclusions_ledger.json").read_text(encoding="utf-8"))
    manifest = json.loads((OUT_DIR / "MANIFEST.json").read_text(encoding="utf-8"))

    # Also read Round 2 val_live & lower slices to recover full metadata (shared_files, diff, split) of the 17 restored pairs
    r2_vl_by_pid = {x["pair_id"]: x for x in json.loads((OUT_DIR / "audit_slices_round2" / "01_expanded_val_live.json").read_text(encoding="utf-8"))}
    r2_low_by_pid = {x["pair_id"]: x for x in json.loads((OUT_DIR / "audit_slices_round2" / "03_lower_band_neg_sample30.json").read_text(encoding="utf-8"))}
    ret_pool_by_key = {x["key"]: x for x in json.loads((WORK_DIR / "retriever_pool_to_adjudicate.json").read_text(encoding="utf-8"))}

    # 1. Drop V4R3-RPO-2008 (DeepSeek R3 blocker — 2-vs-2 tie!)
    final_recs: list[dict[str, Any]] = []
    dropped_2008 = None
    for rec in recs:
        if rec["pair_id"] == "V4R3-RPO-2008":
            dropped_2008 = {
                "key": f"{rec['inv_a']}__{rec['inv_b']}",
                "r2_pair_id": "V4R3-RPO-2008",
                "adjudication_source": "r3_final_tie_drop",
                "reason": "2-vs-2 tie (Opus+pro=1 vs DeepSeek+flash=0): silent turn end with no background wait waking parent vs WAITING FOR BACKGROUND declaration sending no parent line -> dropped (-1).",
                "cosine": rec["cosine"],
                "shared_files_count": rec["shared_files_count"],
                "votes": {"opus": 1, "pro_fwd": 1, "deepseek": 0, "flash_rev": 0},
                "text_a": rec["text_a"],
                "text_b": rec["text_b"],
            }
            continue
        rec.setdefault("architect_dissent", False)
        final_recs.append(rec)
    assert dropped_2008 is not None, "Expected V4R3-RPO-2008 in active records!"

    # 2. Restore the 10 val_live + 7 lower-band supermajority-0 pairs from dropped_records (Opus C1!)
    restore_map = {**OPUS_C1_RESTORE_VAL_LIVE_0, **OPUS_C1_RESTORE_LOW_0}
    final_dropped: list[dict[str, Any]] = [dropped_2008]
    restored_pids: set[str] = set()

    for d in dropped:
        r2_pid = d.get("r2_pair_id")
        if r2_pid in restore_map:
            restored_pids.add(r2_pid)
            orig = r2_vl_by_pid.get(r2_pid) or r2_low_by_pid.get(r2_pid)
            assert orig is not None, f"Could not find R2 metadata for {r2_pid}"
            is_vl = r2_pid in OPUS_C1_RESTORE_VAL_LIVE_0
            rec = dict(orig)
            rec["label"] = 0
            rec["label_name"] = "DISTINCT_COEXISTS"
            rec["audited"] = True
            rec["adjudication_source"] = "r3_c1_supermajority_0"
            rec["relabel_changed"] = False
            rec["relabel_reason"] = restore_map[r2_pid]
            rec["architect_dissent"] = True
            rec["dissent_seat"] = "deepseek"
            rec["dissent_note"] = d.get("reason", "")
            if not is_vl:
                rec["stratum"] = "retriever_lower_adjudicated_neg"
            final_recs.append(rec)
        else:
            final_dropped.append(d)

    assert restored_pids == set(restore_map.keys()), f"Unmatched C1 restore PIDs: {set(restore_map.keys()) - restored_pids}"

    # 3. Re-run cluster consistency check over 1s and 0s across ALL splits!
    pos_adj: dict[str, set[str]] = collections.defaultdict(set)
    for rec in final_recs:
        if rec["label"] == 1 and rec["inv_a"] and rec["inv_b"] and rec["inv_a"] != rec["inv_b"]:
            pos_adj[rec["inv_a"]].add(rec["inv_b"])
            pos_adj[rec["inv_b"]].add(rec["inv_a"])

    node_to_cid: dict[str, int] = {}
    cid_seq = 0
    for node in sorted(pos_adj.keys()):
        if node in node_to_cid:
            continue
        stack = [node]
        while stack:
            u = stack.pop()
            if u in node_to_cid:
                continue
            node_to_cid[u] = cid_seq
            for v in pos_adj[u]:
                if v not in node_to_cid:
                    stack.append(v)
        cid_seq += 1

    for rec in final_recs:
        if rec["label"] == 0 and rec["inv_a"] and rec["inv_b"] and rec["inv_a"] != rec["inv_b"]:
            ca = node_to_cid.get(rec["inv_a"])
            cb = node_to_cid.get(rec["inv_b"])
            assert not (ca is not None and ca == cb), f"Cluster conflict on restored pair {rec['pair_id']}!"

    # 4. Verify all 5 overlaps == 0 & 100% negative audit coverage
    rec_ids_by_split: dict[str, set[str]] = collections.defaultdict(set)
    rec_leaves_by_split: dict[str, set[str]] = collections.defaultdict(set)
    for r in final_recs:
        sp = r["split"]
        if r["inv_a"]:
            rec_ids_by_split[sp].add(r["inv_a"])
        if r["inv_b"]:
            rec_ids_by_split[sp].add(r["inv_b"])
        if r["history_file"]:
            rec_leaves_by_split[sp].add(r["history_file"])
    ov_tr_vh = len(rec_ids_by_split["train"] & rec_ids_by_split["val_hist"])
    ov_tr_vl = len(rec_ids_by_split["train"] & rec_ids_by_split["val_live"])
    ov_vh_vl = len(rec_ids_by_split["val_hist"] & rec_ids_by_split["val_live"])
    ov_leaf = len(rec_leaves_by_split["train"] & rec_leaves_by_split["val_hist"])
    vh_texts = {r["text_a"] for r in final_recs if r["split"] == "val_hist"} | {r["text_b"] for r in final_recs if r["split"] == "val_hist"}
    vl_texts = {r["text_a"] for r in final_recs if r["split"] == "val_live"} | {r["text_b"] for r in final_recs if r["split"] == "val_live"}
    ov_txt = len(vh_texts & vl_texts)
    assert ov_tr_vh == 0 and ov_tr_vl == 0 and ov_vh_vl == 0 and ov_leaf == 0 and ov_txt == 0
    assert sum(1 for r in final_recs if r["label"] == 0 and not r["audited"]) == 0

    # 5. Add explicit `key` to every row of split_exclusions_ledger.json (DeepSeek minor note)
    for row in ledger:
        if "key" not in row:
            if "inv_id" in row:
                row["key"] = f"{row['inv_id']}__{row['from_rev']}to{row['to_rev']}"
            elif "inv_a" in row and "inv_b" in row:
                row["key"] = f"{row['inv_a']}__{row['inv_b']}"

    # 6. Recompute counts & baselines
    by_split = {sp: [r for r in final_recs if r["split"] == sp] for sp in ("train", "val_hist", "val_live")}
    baselines = {sp: r2.compute_baselines(arr) for sp, arr in by_split.items()}
    counts_by_split = {sp: dict(collections.Counter(r["label_name"] for r in arr)) for sp, arr in by_split.items()}
    counts_by_stratum = {}
    neg_audit_rates = {}
    for st in sorted({r["stratum"] for r in final_recs}):
        sub = [r for r in final_recs if r["stratum"] == st]
        counts_by_stratum[st] = dict(collections.Counter(r["label_name"] for r in sub))
        negs = [r for r in sub if r["label"] == 0]
        if negs:
            aud = sum(1 for r in negs if r["audited"])
            neg_audit_rates[st] = {"neg_count": len(negs), "audited_count": aud, "audited_pct": round(100.0 * aud / len(negs), 1)}
    all_negs = [r for r in final_recs if r["label"] == 0]

    # Sync manifest cleanly (fixing Riemann & DeepSeek's stale round1_hygiene.r1_transition_drops=1 note!)
    manifest["schema"] = "ar-spec-relation-v4-binary/v4-final"
    manifest["adjudication_rule"] = (
        "Disputes are resolved identically for 1 and 0 by clear majority (e.g., 5:1 or 4:1 across Architect + 2-pass + 3rd-judge panel); "
        "only ties or splits without clear majority are dropped to -1. Active pairs carrying a lone-seat dissent are tagged architect_dissent=true "
        "and surfaced first in the developer's browser HTML controls."
    )
    manifest["round1_hygiene"]["r1_transition_drops"] = 4
    manifest["round3_c1_final_polish"] = {
        "dropped_tie_pair": "V4R3-RPO-2008 (INV-1ZKP4R__INV-CAAWDR, 2-vs-2 tie -> -1)",
        "restored_val_live_supermajority_0": len(OPUS_C1_RESTORE_VAL_LIVE_0),
        "kept_ambiguous_val_live": "V4R2-LIV-0382 (-1)",
        "restored_lower_band_supermajority_0": len(OPUS_C1_RESTORE_LOW_0),
        "tagged_architect_dissent_count": sum(1 for r in final_recs if r.get("architect_dissent")),
        "cluster_conflicts_after_c1": 0,
    }
    manifest["id_disjoint_pools"] = {
        "record_ids_train": len(rec_ids_by_split["train"]),
        "record_ids_val_hist": len(rec_ids_by_split["val_hist"]),
        "record_ids_val_live": len(rec_ids_by_split["val_live"]),
        "overlap_train_val_hist": ov_tr_vh,
        "overlap_train_val_live": ov_tr_vl,
        "overlap_val_hist_val_live": ov_vh_vl,
        "overlap_leaf_train_val_hist": ov_leaf,
        "overlap_exact_text_val_hist_val_live": ov_txt,
    }
    manifest["total_records"] = len(final_recs)
    manifest["dropped_records_count"] = len(final_dropped)
    manifest["counts_by_split"] = counts_by_split
    manifest["counts_by_stratum"] = counts_by_stratum
    manifest["negative_stratum_audit_rates"] = {
        "overall": {"neg_count": len(all_negs), "audited_count": len(all_negs), "audited_pct": 100.0},
        "by_stratum": neg_audit_rates,
        "note": "Audited means multi-pass adjudicated or Architect-reviewed (not claimed 100% error-free; developer spot-check HTML follows).",
    }
    manifest["baselines"] = baselines
    manifest["review_status"] = {
        "round": 3,
        "riemann_architect": "SATISFIED (reviews/dataset_v4/round3/riemann.md)",
        "opus_architect": "SATISFIED (C1 applied; reviews/dataset_v4/round3/opus.md)",
        "deepseek_architect": "pending_final_confirmation_2008_and_c1",
        "developer_html_controls": "pending_deepseek_confirmation",
    }

    (OUT_DIR / "all_records.json").write_text(json.dumps(final_recs, indent=2), encoding="utf-8")
    (OUT_DIR / "dropped_records.json").write_text(json.dumps(final_dropped, indent=2), encoding="utf-8")
    (OUT_DIR / "split_exclusions_ledger.json").write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    (OUT_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("=== Finalized dataset_v4 (v4-final) ===")
    print("Total active:", len(final_recs), "| Dropped:", len(final_dropped), "| Ledger:", len(ledger))
    print("Splits:", json.dumps(counts_by_split, indent=2))
    print("val_live baseline:", json.dumps(baselines["val_live"], indent=2))
    print("train baseline:", json.dumps(baselines["train"], indent=2))
    print("val_hist baseline:", json.dumps(baselines["val_hist"], indent=2))


if __name__ == "__main__":
    main()
