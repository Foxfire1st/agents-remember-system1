#!/usr/bin/env python3
"""
Phase B1 — Prepare 3 Real Historical AR Leaf Replay Packs (100% read-only on `ar-agents-remember`!).

For each selected real historical commit `C`:
  1. Exports the EXACT pre-leaf memory tree (`knowledge/` + `onboarding/`) at `C~1`
     via `git archive <C>~1` into `phase_b1/snapshots/<leaf>/`.
     (`ar-agents-remember` is NEVER modified or checked out.)
  2. Extracts every added or statement-modified invariant in commit `C` as a blind
     candidate draft (no `INV-ID`, no `FAM-ID`, no commit hints — just title,
     draft_statement, applicability, and touched codePaths!).
  3. Runs local System-1 (`AR-Family-Router-v2` + `AR-Spec-Relation-v3.1`) against
     the `C~1` pre-leaf snapshot so System 1 sees ONLY what existed BEFORE the leaf!
  4. Saves `phase_b1/phase_b1_packs.json` with blind drafts, System-1 preflights,
     and full `historical_truth` for post-run scoring.
"""

from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import random
import shutil
import subprocess
import sys
import tarfile
import io
from pathlib import Path
from typing import Any

EXP_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model")
MEM_REPO = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember")
OUT_DIR = EXP_DIR / "system12_harness" / "phase_b1"

sys.path.insert(0, str(EXP_DIR))
from curator_preflight_v2 import CuratorPreflightV2  # noqa: E402

LEAVES = [
    {
        "leaf_key": "CAP-L1",
        "commit": "1bbab097d",
        "description": "261124-CAP-L1 (2026-11-25): Role-scoped MCP tool surface — real past curator updated INV-N9D91D and minted INV-DWNKBC, MISSING live contradicting INV-Z17EHY!",
        "known_historical_miss": "INV-Z17EHY (contradicts INV-DWNKBC; missed by real curator in 1bbab097d)",
    },
    {
        "leaf_key": "BUG-L62",
        "commit": "c136d5dbe",
        "description": "261112-BUG-L62 (2026-11-27): Chat readiness timing & explainer frame gating — 3 updates + 3 mints (real curator left all 3 new invariants ungrouped despite touching FAM-JY9AN3).",
        "known_historical_miss": "3 new chat/explainer-frame invariants left ungrouped instead of placed in FAM-JY9AN3",
    },
    {
        "leaf_key": "BUG-L60",
        "commit": "5d1348fb1",
        "description": "261112-BUG-L60 (2026-11-27): Window-scoped provider-limit suppressions — 5 updates + 5 mints all routed into FAM-FD58VB (includes docs overlap INV-VEGPXX vs INV-6ZZXV3).",
        "known_historical_miss": "Potential docs overlap between newly minted INV-VEGPXX and updated INV-6ZZXV3",
    },
]


def git_out(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(MEM_REPO), *args], text=True).strip()


def export_preleaf_snapshot(commit: str, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    raw = subprocess.check_output(["git", "-C", str(MEM_REPO), "archive", f"{commit}~1", "knowledge", "onboarding"])
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        tf.extractall(dest)


def load_post_commit_inv_files(commit: str) -> dict[str, set[str]]:
    """Map INV-ID -> set of anchored code paths at commit C (from onboarding sidecars)."""
    inv_files: dict[str, set[str]] = collections.defaultdict(set)
    paths = git_out("ls-tree", "-r", "--name-only", commit, "onboarding").splitlines()
    for p in paths:
        if not p.endswith(".json"):
            continue
        try:
            doc = json.loads(git_out("show", f"{commit}:{p}"))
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


def load_families_at(ref: str) -> dict[str, list[str]]:
    """Map INV-ID -> list of LIVE family IDs at git ref."""
    inv_to_fams: dict[str, list[str]] = collections.defaultdict(list)
    paths = git_out("ls-tree", "-r", "--name-only", ref, "knowledge/families").splitlines()
    for p in paths:
        if not p.endswith(".json"):
            continue
        doc = json.loads(git_out("show", f"{ref}:{p}"))
        if doc.get("status") == "retired":
            continue
        fid = str(doc["id"])
        for m in doc.get("members") or []:
            inv_to_fams[str(m)].append(fid)
    return inv_to_fams


def compute_val_ids_for_audit() -> tuple[set[str], set[str]]:
    relabeled = json.loads((EXP_DIR / "datasets" / "dataset_v3" / "relabeled_transitions.json").read_text(encoding="utf-8"))
    graded_live = json.loads((EXP_DIR / "datasets" / "dataset_v3" / "graded_live_pairs.json").read_text(encoding="utf-8"))
    pinned = {r["inv_a"] for r in graded_live} | {r["inv_b"] for r in graded_live}
    live_ids = set()
    for p in glob.glob(str(MEM_REPO / "knowledge" / "invariants" / "*.json")):
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        if d.get("status") != "retired":
            live_ids.add(d["id"])
    all_ids = sorted(live_ids | {t["inv_id"] for t in relabeled})
    free_ids = [i for i in all_ids if i not in pinned]
    rng = random.Random(42)
    rng.shuffle(free_ids)
    n_val = int(round(0.20 * len(free_ids)))
    val_ids = pinned | set(free_ids[:n_val])
    return pinned, val_ids


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--spec-model",
        type=Path,
        default=EXP_DIR / "models" / "ar-spec-relation-v3.1",
    )
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    snap_root = OUT_DIR / "snapshots"
    pinned_ids, val_ids = compute_val_ids_for_audit()

    packs: list[dict[str, Any]] = []
    for leaf in LEAVES:
        lkey = leaf["leaf_key"]
        commit = leaf["commit"]
        snap_dir = snap_root / lkey
        print(f"\n=== Preparing {lkey} ({commit}) ===", flush=True)
        export_preleaf_snapshot(commit, snap_dir)

        inv_files_post = load_post_commit_inv_files(commit)
        pre_inv_fams = load_families_at(f"{commit}~1")
        post_inv_fams = load_families_at(commit)

        # Find pre-existing live families at C~1
        pre_fam_ids = set()
        for p in glob.glob(str(snap_dir / "knowledge" / "families" / "*.json")):
            d = json.loads(Path(p).read_text(encoding="utf-8"))
            if d.get("status") != "retired":
                pre_fam_ids.add(str(d["id"]))

        ns = git_out("diff-tree", "--no-commit-id", "--name-status", "-r", commit, "--", "knowledge/invariants").splitlines()
        raw_items: list[dict[str, Any]] = []
        for line in ns:
            st, path = line.split("\t", 1)
            if st not in ("A", "M"):
                continue
            new_doc = json.loads(git_out("show", f"{commit}:{path}"))
            iid = str(new_doc["id"])
            old_stmt = None
            if st == "M":
                old_doc = json.loads(git_out("show", f"{commit}~1:{path}"))
                old_stmt = str(old_doc.get("statement") or "").strip()
                if old_stmt == str(new_doc.get("statement") or "").strip():
                    continue  # metadata/anchor-only touch

            touched = sorted(inv_files_post.get(iid, set()))
            if not touched:
                # fallback to explicit codePaths/references on the invariant doc if present
                for ref in new_doc.get("references") or []:
                    if isinstance(ref, dict) and ref.get("path"):
                        touched.append(str(ref["path"]))
                touched = sorted(set(touched))

            post_fams = sorted(post_inv_fams.get(iid, []))
            pre_fams = sorted(pre_inv_fams.get(iid, []))
            existing_post_fams = [f for f in post_fams if f in pre_fam_ids]
            created_post_fams = [f for f in post_fams if f not in pre_fam_ids]

            raw_items.append(
                {
                    "hist_status": st,
                    "hist_inv_id": iid,
                    "title": str(new_doc.get("title") or "").strip(),
                    "draft_statement": str(new_doc.get("statement") or "").strip(),
                    "applicability": str(new_doc.get("applicability") or "").strip(),
                    "touched_files": touched,
                    "hist_old_statement": old_stmt,
                    "hist_pre_fams": pre_fams,
                    "hist_post_fams": post_fams,
                    "hist_existing_target_fams": existing_post_fams,
                    "hist_created_fams": created_post_fams,
                    "unseen_by_v31": (iid in val_ids),
                    "pinned_out_of_v31": (iid in pinned_ids),
                }
            )

        # Deterministic shuffle of item order so A/M items aren't grouped by ID order!
        rng_order = random.Random(f"order-{lkey}")
        rng_order.shuffle(raw_items)

        # Boot System 1 v3.1 strictly on the PRE-LEAF snapshot (C~1)!
        engine = CuratorPreflightV2(memory_root=snap_dir, spec_model_dir=args.spec_model)
        print(
            f"  Preflight booted on {lkey} C~1 snapshot in {engine.boot_sec:.2f}s "
            f"(invs={len(engine.index.inv_ids)}, fams={len(engine.index.fam_ids)}, newly_embedded={engine.index.newly_embedded})",
            flush=True,
        )

        items_out: list[dict[str, Any]] = []
        total_pf_ms = 0.0
        for idx, it in enumerate(raw_items, 1):
            item_id = f"{lkey}-{idx}"
            pf = engine.preflight(it["draft_statement"], touched_files=it["touched_files"])
            total_pf_ms += float(pf["latency_ms"]["total"])
            col_brief = [(c["inv_id"], c["relation"], round(c["confidence"], 2)) for c in pf.get("collisions", [])[:3]]
            fam_rec = pf["family_decision"].get("recommended") or {}
            print(
                f"  {item_id} [hist={it['hist_status']} {it['hist_inv_id']} unseen={it['unseen_by_v31']}]: "
                f"S1={pf['verdict']} cols={col_brief} fam={pf['family_decision']['action']}:{fam_rec.get('id')}({fam_rec.get('prob', 0):.2f})",
                flush=True,
            )
            items_out.append(
                {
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
                        "unseen_by_v31": it["unseen_by_v31"],
                        "pinned_out_of_v31": it["pinned_out_of_v31"],
                    },
                    "system1_preflight": pf,
                }
            )

        packs.append(
            {
                "leaf_key": lkey,
                "commit": commit,
                "description": leaf["description"],
                "known_historical_miss": leaf["known_historical_miss"],
                "snapshot_dir": str(snap_dir),
                "spec_model_dir": str(args.spec_model),
                "pre_leaf_invariants": len(engine.index.inv_ids),
                "pre_leaf_families": len(engine.index.fam_ids),
                "system1_boot_sec": round(engine.boot_sec, 2),
                "system1_total_preflight_ms": round(total_pf_ms, 1),
                "items": items_out,
            }
        )
        # Release GPU memory between snapshots
        del engine

    out_path = OUT_DIR / "phase_b1_packs.json"
    out_path.write_text(json.dumps(packs, indent=2), encoding="utf-8")
    print(f"\nWrote {len(packs)} Phase B1 historical replay packs -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
