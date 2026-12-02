#!/usr/bin/env python3
"""
Clean Blind Evaluation — Pack Preparation (100% Read-Only on `ar-agents-remember`).

Constructs two strictly blind evaluation suites WITHOUT inspecting System-1 scores first:
  1. `TEMPORAL-12` (100.0% TEMPORALLY HELD-OUT AFTER TRAINING CUTOFF `071b9d0b744b`!):
     - Frozen snapshot: `071b9d0b744b` (the exact commit all System-1 models were trained on)
     - Items: ALL 4 live statement updates in `071b9d0b744b..HEAD` + 8 seeded (`seed=20261201`)
       live new mints in `071b9d0b744b..HEAD` = 12 items (ZERO bytes ever seen by System 1!).
  2. `DEP-L8` (`dd778a792`, untouched historical leaf never used in Phase A/B1/B2):
     - Frozen snapshot: `dd778a792~1`
     - Items: all 3 statement updates + 3 new mints = 6 items (+ family updates).

Runs FROZEN `CuratorPreflightV2` (zero weight/threshold edits) once and writes
`clean_blind_eval/blind_eval_bundle.json`.
"""

from __future__ import annotations

import collections
import glob
import io
import json
import random
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any

EXP_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model")
MEM_REPO = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember")
OUT_DIR = EXP_DIR / "clean_blind_eval"
TRAIN_CUTOFF = "071b9d0b744b"
DEP_L8_COMMIT = "dd778a792"

sys.path.insert(0, str(EXP_DIR))
from curator_preflight_v2 import CuratorPreflightV2  # noqa: E402


def git_out(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(MEM_REPO), *args], text=True).strip()


def export_snapshot(ref: str, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    raw = subprocess.check_output(["git", "-C", str(MEM_REPO), "archive", ref, "knowledge", "onboarding"])
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        tf.extractall(dest, filter="data")


def load_inv_files_at(ref: str) -> dict[str, set[str]]:
    inv_files: dict[str, set[str]] = collections.defaultdict(set)
    paths = git_out("ls-tree", "-r", "--name-only", ref, "onboarding").splitlines()
    for p in paths:
        if not p.endswith(".json"):
            continue
        try:
            doc = json.loads(git_out("show", f"{ref}:{p}"))
        except Exception:
            continue
        src = str(doc.get("path") or "").strip()
        if not src:
            continue
        for key in ("realizes", "proves"):
            for entry in doc.get(key) or ():
                if isinstance(entry, dict) and entry.get("invariant"):
                    inv_files[str(entry["invariant"])].add(src)
    return inv_files


def load_families_at(ref: str) -> tuple[dict[str, list[str]], set[str], set[str]]:
    inv_to_fams: dict[str, list[str]] = collections.defaultdict(list)
    live_fams: set[str] = set()
    retired_fams: set[str] = set()
    paths = git_out("ls-tree", "-r", "--name-only", ref, "knowledge/families").splitlines()
    for p in paths:
        if not p.endswith(".json"):
            continue
        doc = json.loads(git_out("show", f"{ref}:{p}"))
        fid = str(doc["id"])
        if doc.get("status") == "retired":
            retired_fams.add(fid)
            continue
        live_fams.add(fid)
        for m in doc.get("members") or []:
            inv_to_fams[str(m)].append(fid)
    return inv_to_fams, live_fams, retired_fams


def load_live_inv_ids(snap_dir: Path) -> set[str]:
    out = set()
    for p in glob.glob(str(snap_dir / "knowledge" / "invariants" / "*.json")):
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        if d.get("status") != "retired":
            out.add(str(d["id"]))
    return out


def build_suite(
    suite_key: str,
    base_ref: str,
    target_ref: str,
    max_adds: int | None,
    seed: int,
    note: str,
) -> dict[str, Any]:
    snap_dir = OUT_DIR / "snapshots" / suite_key
    export_snapshot(base_ref, snap_dir)

    inv_files_post = load_inv_files_at(target_ref)
    pre_inv_fams, pre_live_fams, pre_retired_fams = load_families_at(base_ref)
    post_inv_fams, _, _ = load_families_at(target_ref)
    snap_live_invs = load_live_inv_ids(snap_dir)

    ns = git_out("diff", "--name-status", f"{base_ref}..{target_ref}", "--", "knowledge/invariants").splitlines()
    mods, adds = [], []
    for line in ns:
        st, path = line.split("\t", 1)
        if st not in ("A", "M"):
            continue
        new_doc = json.loads(git_out("show", f"{target_ref}:{path}"))
        if new_doc.get("status") == "retired":
            continue
        iid = str(new_doc["id"])
        new_stmt = str(new_doc.get("statement") or "").strip()
        old_stmt = None
        if st == "M":
            old_doc = json.loads(git_out("show", f"{base_ref}:{path}"))
            old_stmt = str(old_doc.get("statement") or "").strip()
            if old_stmt == new_stmt:
                continue
        touched = sorted(inv_files_post.get(iid, set()))
        post_fams = sorted(post_inv_fams.get(iid, []))
        existing_post_fams = [f for f in post_fams if f in pre_live_fams]
        created_post_fams = [f for f in post_fams if f not in pre_live_fams]
        row = {
            "hist_status": st,
            "hist_inv_id": iid,
            "title": str(new_doc.get("title") or "").strip(),
            "draft_statement": new_stmt,
            "applicability": str(new_doc.get("applicability") or "").strip(),
            "touched_files": touched,
            "hist_old_statement": old_stmt,
            "hist_pre_fams": sorted(pre_inv_fams.get(iid, [])),
            "hist_post_fams": post_fams,
            "hist_existing_target_fams": existing_post_fams,
            "hist_created_fams": created_post_fams,
        }
        if st == "M":
            mods.append(row)
        else:
            adds.append(row)

    rng = random.Random(seed)
    adds.sort(key=lambda x: x["hist_inv_id"])
    if max_adds is not None and len(adds) > max_adds:
        adds = rng.sample(adds, max_adds)

    raw_items = mods + adds
    rng.shuffle(raw_items)

    eng = CuratorPreflightV2(memory_root=snap_dir)
    items_out = []
    total_ms = 0.0
    s1_u_hit = s1_u_tot = s1_m_clean = s1_m_tot = 0
    for idx, it in enumerate(raw_items, 1):
        item_id = f"{suite_key}-{idx}"
        pf = eng.preflight(it["draft_statement"], touched_files=it["touched_files"])
        total_ms += float(pf["latency_ms"]["total"])
        cols = pf.get("collisions", [])
        top_col = cols[0]["inv_id"] if cols else None
        if it["hist_status"] == "M":
            s1_u_tot += 1
            s1_u_hit += int(top_col == it["hist_inv_id"])
        else:
            s1_m_tot += 1
            s1_m_clean += int(top_col is None)
        items_out.append({
            "item_id": item_id,
            "title": it["title"],
            "draft_statement": it["draft_statement"],
            "applicability": it["applicability"],
            "touched_files": it["touched_files"],
            "historical_truth": {
                "action": "UPDATE_EXISTING" if it["hist_status"] == "M" else "MINT_NEW",
                "inv_id": it["hist_inv_id"],
                "old_statement": it["hist_old_statement"],
                "pre_fams": it["hist_pre_fams"],
                "post_fams": it["hist_post_fams"],
                "existing_target_fams": it["hist_existing_target_fams"],
                "created_fams": it["hist_created_fams"],
            },
            "system1_preflight": pf,
        })
    del eng

    print(
        f"[{suite_key}] base={base_ref} -> target={target_ref} | items={len(items_out)} "
        f"(upd={s1_u_tot}, mint={s1_m_tot}) | S1-only: upd_top1={s1_u_hit}/{s1_u_tot}, "
        f"mint_clean={s1_m_clean}/{s1_m_tot} | total_S1={total_ms:.1f}ms",
        flush=True,
    )
    return {
        "suite_key": suite_key,
        "base_ref": base_ref,
        "target_ref": target_ref,
        "note": note,
        "snapshot_dir": str(snap_dir),
        "snapshot_live_invs_count": len(snap_live_invs),
        "snapshot_live_fams": sorted(pre_live_fams),
        "snapshot_retired_fams": sorted(pre_retired_fams),
        "system1_total_preflight_ms": round(total_ms, 1),
        "system1_only_updates_top1": f"{s1_u_hit}/{s1_u_tot}",
        "system1_only_mints_clean": f"{s1_m_clean}/{s1_m_tot}",
        "items": items_out,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    head = git_out("rev-parse", "--short", "HEAD")

    s_temporal = build_suite(
        suite_key="TEMPORAL-12",
        base_ref=TRAIN_CUTOFF,
        target_ref=head,
        max_adds=8,
        seed=20261201,
        note="100% temporally held-out items landed strictly AFTER training snapshot 071b9d0b744b (4 updates + 8 seeded mints).",
    )
    s_depl8 = build_suite(
        suite_key="DEP-L8",
        base_ref=f"{DEP_L8_COMMIT}~1",
        target_ref=DEP_L8_COMMIT,
        max_adds=None,
        seed=20261201,
        note="Untouched historical leaf 261125-DEP-L8 (Pyrefly replacement: 3 updates + 3 mints + family updates; never used in Phase A/B1/B2).",
    )

    bundle = {
        "protocol_version": "clean_blind_v1",
        "training_cutoff_commit": TRAIN_CUTOFF,
        "repo_head_at_prep": head,
        "suites": {
            "TEMPORAL-12": s_temporal,
            "DEP-L8": s_depl8,
        },
    }
    out_path = OUT_DIR / "blind_eval_bundle.json"
    out_path.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    print(f"\nSaved blind evaluation bundle -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
