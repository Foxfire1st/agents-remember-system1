#!/usr/bin/env python3
"""
Gate 3 Step 1 — Extract pre-cutoff (`<= efc680322`) cross-ID candidate positives
(explicit `supersedes` + history `retire`/duplicate/merge links) strictly disjoint
from `val_live`, `val_hist`, and BOTH frozen SHA-256 hold-outs, PLUS extract the
risk-based unaudited revision audit slice (`cos < 0.75` and unaudited `strengthen`
transitions from `datasets/dataset_v4/all_records.json`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
from sentence_transformers import SentenceTransformer

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "datasets" / "dataset_v4"))
import build_dataset_v4 as b  # noqa: E402

AR_REPO = Path(__file__).resolve().parents[3] / "ar-coordination/memory-repos/ar-agents-remember"
V4_DIR = PROJECT_ROOT / "datasets" / "dataset_v4"
V41_DIR = PROJECT_ROOT / "datasets" / "dataset_v4.1"
WORK_DIR = V41_DIR / "work"
INV_RE = re.compile(r"INV-[A-Z0-9]{6,10}")


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    v4_recs = json.loads((V4_DIR / "all_records.json").read_text(encoding="utf-8"))

    # Collect IDs strictly forbidden from train cross-ID mining: val_live, val_hist, and frozen holdouts
    forbidden_ids: set[str] = set()
    existing_pair_keys: set[tuple[str, str]] = set()
    for r in v4_recs:
        if r["split"] in ("val_live", "val_hist"):
            if r["inv_a"]:
                forbidden_ids.add(r["inv_a"])
            if r["inv_b"]:
                forbidden_ids.add(r["inv_b"])
        if r["inv_a"] and r["inv_b"] and r["inv_a"] != r["inv_b"]:
            existing_pair_keys.add(tuple(sorted((r["inv_a"], r["inv_b"]))))

    # Also forbid any ID appearing in frozen AR hold-out
    ar_ho = json.loads((PROJECT_ROOT / "datasets" / "holdouts" / "AR-BLIND-POST-EFC680322.json").read_text(encoding="utf-8"))
    for s in ar_ho["suites"]:
        for it in s["items"]:
            forbidden_ids.add(it["historical_truth"]["inv_id"])

    # Load ALL pre-cutoff invariants (including retired ones!) + history files at efc680322
    invs: dict[str, dict[str, Any]] = {}
    inv_files: dict[str, set[str]] = {}
    raw_cands: dict[tuple[str, str], tuple[str, str]] = {}

    with tempfile.TemporaryDirectory(prefix="v41_mine_") as td:
        tp = Path(td) / "s.tar"
        subprocess.run(
            ["git", "-C", str(AR_REPO), "archive", "--format=tar", "-o", str(tp), "efc680322", "knowledge/invariants", "knowledge/history", "onboarding"],
            check=True,
        )
        with tarfile.open(tp) as tf:
            tf.extractall(td, filter="data")

        ob_root = Path(td) / "onboarding"
        if ob_root.is_dir():
            for root, _dirs, fnames in os.walk(ob_root):
                for fn in fnames:
                    if not fn.endswith(".json"):
                        continue
                    try:
                        sc = json.loads((Path(root) / fn).read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    sp = str(sc.get("path") or "").strip()
                    if not sp or sp == ".":
                        continue
                    for k in ("realizes", "proves"):
                        for e in sc.get(k) or ():
                            if isinstance(e, dict) and e.get("invariant"):
                                inv_files.setdefault(str(e["invariant"]), set()).add(sp)

        for p in sorted((Path(td) / "knowledge" / "invariants").glob("*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            stmt = (d.get("statement") or "").strip()
            if not stmt:
                continue
            invs[d["id"]] = {
                "id": d["id"],
                "statement": stmt,
                "status": d.get("status") or d.get("state") or "live",
                "supersedes": d.get("supersedes") or [],
                "files": sorted(inv_files.get(d["id"], set())),
            }

        # 1. Explicit supersedes links
        for iid, d in invs.items():
            for s in d["supersedes"]:
                sid = s if isinstance(s, str) else s.get("id")
                if sid and sid in invs and sid != iid:
                    k = tuple(sorted((iid, sid)))
                    raw_cands[k] = ("explicit_supersedes", f"{iid} explicitly supersedes {sid} at efc680322.")

        # 2. History retire/merge/duplicate cross-ID links
        for p in sorted((Path(td) / "knowledge" / "history").glob("*.json")):
            d = json.loads(p.read_text(encoding="utf-8"))
            for row in d.get("rows") or []:
                subj = str(row.get("subject") or "")
                if not subj.startswith("INV-") or subj not in invs:
                    continue
                eff = str(row.get("effect") or "")
                reason = str(row.get("reason") or "")
                rl = reason.lower()
                if eff in ("retire", "merge", "replace") or any(
                    w in rl for w in ("supersed", "merge", "consolidat", "duplicate", "replaced by", "folded into", "absorbed", "subsumed")
                ):
                    for other in sorted(set(INV_RE.findall(reason))):
                        if other != subj and other in invs:
                            k = tuple(sorted((subj, other)))
                            if k not in raw_cands:
                                tag = "hist_" + (eff if eff else "note")
                                raw_cands[k] = (tag, f"{p.name} ({eff or 'note'}): {reason[:240]}")

    # Filter strictly disjoint from val_live, val_hist, frozen AR holdout, and already-present pairs
    eligible_cross: list[dict[str, Any]] = []
    skipped_forbidden = 0
    skipped_dup = 0
    for (ia, ib), (src, why) in sorted(raw_cands.items()):
        if (ia, ib) in existing_pair_keys:
            skipped_dup += 1
            continue
        if ia in forbidden_ids or ib in forbidden_ids:
            skipped_forbidden += 1
            continue
        ta, tb = invs[ia]["statement"], invs[ib]["statement"]
        if ta.strip().lower() == tb.strip().lower():
            continue
        da, db, ratio = b.compute_word_diff(ta, tb)
        sf = sorted(set(invs[ia]["files"]) & set(invs[ib]["files"]))
        eligible_cross.append({
            "key": f"{ia}__{ib}",
            "kind": "mined_cross_id",
            "inv_a": ia,
            "inv_b": ib,
            "mining_source": src,
            "mining_reason": why,
            "shared_files_count": len(sf),
            "shared_files": sf[:6],
            "word_overlap_ratio": ratio,
            "text_a": ta,
            "text_b": tb,
            "diff_only_a": da,
            "diff_only_b": db,
        })

    # Compute uniform bge-large raw-statement cosines on GPU
    model = SentenceTransformer(b.EMB_MODEL, device="cuda")
    if eligible_cross:
        ea = b.embed_texts(model, [x["text_a"] for x in eligible_cross])
        eb = b.embed_texts(model, [x["text_b"] for x in eligible_cross])
        cos_vals = np.sum(ea * eb, axis=1).tolist()
        for x, c in zip(eligible_cross, cos_vals):
            x["cosine"] = round(float(c), 4)

    # Risk-based unaudited revision audit slice (Opus + Riemann Gate 2/3):
    #   ALL unaudited hist_transition records with cos < 0.75 OR effect == "strengthen"
    risk_revisions: list[dict[str, Any]] = []
    for r in v4_recs:
        if r["stratum"] == "hist_transition" and not r["audited"]:
            if r["cosine"] < 0.75 or r.get("effect") == "strengthen":
                risk_revisions.append({
                    "key": r["pair_id"],
                    "kind": "risk_unaudited_revision",
                    "pair_id": r["pair_id"],
                    "split": r["split"],
                    "inv_a": r["inv_a"],
                    "effect": r.get("effect"),
                    "from_rev": r.get("from_rev"),
                    "to_rev": r.get("to_rev"),
                    "curator_reason": r.get("curator_reason", ""),
                    "cosine": r["cosine"],
                    "shared_files_count": r["shared_files_count"],
                    "word_overlap_ratio": r["word_overlap_ratio"],
                    "text_a": r["text_a"],
                    "text_b": r["text_b"],
                    "diff_only_a": r["diff_only_a"],
                    "diff_only_b": r["diff_only_b"],
                })

    (WORK_DIR / "mined_cross_id_candidates.json").write_text(json.dumps(eligible_cross, indent=2), encoding="utf-8")
    (WORK_DIR / "risk_revisions_to_audit.json").write_text(json.dumps(risk_revisions, indent=2), encoding="utf-8")

    print(f"Mined cross-ID candidates (strictly train-safe): {len(eligible_cross)} (skipped_forbidden={skipped_forbidden}, skipped_existing={skipped_dup})")
    print(f"Risk unaudited revisions to audit (cos<0.75 or strengthen): {len(risk_revisions)}")
    print(f"  of which cos<0.75: {sum(1 for x in risk_revisions if x['cosine'] < 0.75)}, strengthen: {sum(1 for x in risk_revisions if x['effect'] == 'strengthen')}")


if __name__ == "__main__":
    main()
