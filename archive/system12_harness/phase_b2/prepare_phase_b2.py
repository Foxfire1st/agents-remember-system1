#!/usr/bin/env python3
"""
Prepare the Phase B2 19-item benchmark pack using our LATEST System 1 v3.1 engine
(AR-Family-Router-v2 + AR-Spec-Relation-v3.1 + tiered shared_files gate + split-vote fix):

  - D1..D6 (6 Phase A traps) against an isolated read-only snapshot of live `ar-agents-remember`
  - CAP-L1 (7 real historical items, incl. INV-Z17EHY now at Rank #1!) against `snapshots/CAP-L1`
  - BUG-L62 (6 real historical items, incl. INV-8P06Y0/INV-ZJ2JX8/INV-Y7WR54!) against `snapshots/BUG-L62`

`ar-agents-remember` itself is NEVER pointed at by any Phase B2 agent — only isolated snapshots
inside `experiments/decision-model/system12_harness/phase_b2/snapshots/`!
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any

EXP_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model")
MEM_REPO = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember")
B1_DIR = EXP_DIR / "system12_harness" / "phase_b1"
B2_DIR = EXP_DIR / "system12_harness" / "phase_b2"

sys.path.insert(0, str(EXP_DIR))
from curator_preflight_v2 import CuratorPreflightV2  # noqa: E402


def export_head_snapshot(dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    raw = subprocess.check_output(["git", "-C", str(MEM_REPO), "archive", "HEAD", "knowledge", "onboarding"])
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        tf.extractall(dest, filter="data")


def main() -> None:
    B2_DIR.mkdir(parents=True, exist_ok=True)
    head_snap = B2_DIR / "snapshots" / "AR-HEAD"
    print("Exporting isolated read-only snapshot of ar-agents-remember HEAD...", flush=True)
    export_head_snapshot(head_snap)

    # 1. Refresh D1-D6 against isolated AR-HEAD snapshot
    dummy_raw = json.loads((EXP_DIR / "system12_harness" / "dummy_leaf_pack.json").read_text(encoding="utf-8"))
    # Fix the two audited ground-truth rubric fields we discovered in Phase A!
    for it in dummy_raw:
        if it["item_id"] == "D4":
            # FAM-A43781 is retired -> must NOT assign FAM-A43781; null is clean!
            it["ground_truth"]["expected_family"] = None
            it["ground_truth"]["forbidden_families"] = ["FAM-A43781"]
        elif it["item_id"] == "D5":
            # Both FAM-ZPQR9K (knowledge_read drafting/verification) and FAM-C20KNR are valid live families
            it["ground_truth"]["expected_family_any"] = ["FAM-ZPQR9K", "FAM-C20KNR"]

    eng_head = CuratorPreflightV2(memory_root=head_snap)
    dummy_ms = 0.0
    for it in dummy_raw:
        pf = eng_head.preflight(it["draft_statement"], touched_files=it["touched_files"])
        it["system1_preflight"] = pf
        dummy_ms += float(pf["latency_ms"]["total"])
    del eng_head

    # 2. Refresh CAP-L1 and BUG-L62 against their isolated pre-leaf snapshots
    b1_packs = json.loads((B1_DIR / "phase_b1_packs.json").read_text(encoding="utf-8"))
    selected = {}
    for p in b1_packs:
        lk = p["leaf_key"]
        if lk not in ("CAP-L1", "BUG-L62"):
            continue
        eng = CuratorPreflightV2(memory_root=Path(p["snapshot_dir"]))
        tot_ms = 0.0
        for it in p["items"]:
            pf = eng.preflight(it["draft_statement"], touched_files=it["touched_files"])
            it["system1_preflight"] = pf
            tot_ms += float(pf["latency_ms"]["total"])
        p["system1_total_preflight_ms"] = round(tot_ms, 1)
        selected[lk] = p
        del eng

    bundle = {
        "dummy": {
            "leaf_key": "DUMMY-6",
            "snapshot_dir": str(head_snap),
            "system1_total_preflight_ms": round(dummy_ms, 1),
            "items": dummy_raw,
        },
        "CAP-L1": selected["CAP-L1"],
        "BUG-L62": selected["BUG-L62"],
    }
    out_path = B2_DIR / "phase_b2_bundle.json"
    out_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    print(f"Wrote Phase B2 19-item bundle -> {out_path}", flush=True)
    for k, v in bundle.items():
        print(f"  {k}: {len(v['items'])} items, S1 preflight={v['system1_total_preflight_ms']} ms", flush=True)


if __name__ == "__main__":
    main()
