#!/usr/bin/env python3
"""
Isolated BLIND pack preparation for `20261201_run003_ar_flash-lite-blind-verification`.

Zero overlap with ANY prior run (`DUMMY-6`, `CAP-L1`, `BUG-L62`, `BUG-L60`, `TEMPORAL-12`, `DEP-L8`):
  1. `BLIND-POST-10`: 10 post-training mints in `071b9d0b744b..13b501e30` STRICTLY DISJOINT from `TEMPORAL-12` (100% temporal hold-out!)
  2. `BLIND-BUG-L77` (`893ae2f48`): untouched real historical leaf (2 updates + 3 mints + family)
  3. `BLIND-BUG-L32` (`4efebd85a`): untouched real historical leaf (2 updates + 4 mints + family)
  4. `BLIND-BUG-L78` (`934debc1a`): untouched real historical leaf (1 update + 4 mints + family)

Exports isolated snapshots strictly into THIS run folder's `snapshots/` and runs FROZEN System 1.
"""

from __future__ import annotations

import collections
import glob
import hashlib
import io
import json
import random
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any

RUN_DIR = Path(__file__).resolve().parent
EXP_DIR = RUN_DIR.parent.parent
MEM_REPO = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember")
TRAIN_CUTOFF = "071b9d0b744b"
TARGET_TEMPORAL = "13b501e30"

# Exact 8 mints already used in TEMPORAL-12 (excluded strictly from BLIND-POST-10!)
USED_TEMPORAL_MINTS = {
    "INV-41H1CS", "INV-Q3KBXN", "INV-7WZB6F", "INV-7XXFM7",
    "INV-7W8HBG", "INV-Z1KBDN", "INV-XHJ6ZG", "INV-8QBF57",
}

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
    for p in git_out("ls-tree", "-r", "--name-only", ref, "onboarding").splitlines():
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
    live_fams, retired_fams = set(), set()
    for p in git_out("ls-tree", "-r", "--name-only", ref, "knowledge/families").splitlines():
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


def compute_v31_train_ids() -> set[str]:
    relabeled = json.loads((EXP_DIR / "dataset_v3" / "relabeled_transitions.json").read_text(encoding="utf-8"))
    graded_live = json.loads((EXP_DIR / "dataset_v3" / "graded_live_pairs.json").read_text(encoding="utf-8"))
    pinned = {r["inv_a"] for r in graded_live} | {r["inv_b"] for r in graded_live}
    live_at_cut = set()
    for p in git_out("ls-tree", "-r", "--name-only", TRAIN_CUTOFF, "knowledge/invariants").splitlines():
        if p.endswith(".json"):
            d = json.loads(git_out("show", f"{TRAIN_CUTOFF}:{p}"))
            if d.get("status") != "retired":
                live_at_cut.add(str(d["id"]))
    all_ids = sorted(live_at_cut | {t["inv_id"] for t in relabeled})
    free_ids = [i for i in all_ids if i not in pinned]
    rng = random.Random(42)
    rng.shuffle(free_ids)
    n_val = int(round(0.20 * len(free_ids)))
    return set(free_ids[n_val:])


def build_suite(
    suite_key: str,
    base_ref: str,
    target_ref: str,
    *,
    include_mods: bool = True,
    exclude_ids: set[str] | None = None,
    max_adds: int | None = None,
    seed: int = 20261202,
    train_ids: set[str] | None = None,
) -> dict[str, Any]:
    snap_dir = RUN_DIR / "snapshots" / suite_key
    export_snapshot(base_ref, snap_dir)
    inv_files_post = load_inv_files_at(target_ref)
    pre_inv_fams, pre_live_fams, pre_retired_fams = load_families_at(base_ref)
    post_inv_fams, _, _ = load_families_at(target_ref)
    excl = exclude_ids or set()
    tr_ids = train_ids or set()

    ns = git_out("diff", "--name-status", f"{base_ref}..{target_ref}", "--", "knowledge/invariants").splitlines()
    mods, adds = [], []
    for line in ns:
        st, path = line.split("\t", 1)
        if st not in ("A", "M"):
            continue
        if st == "M" and not include_mods:
            continue
        new_doc = json.loads(git_out("show", f"{target_ref}:{path}"))
        if new_doc.get("status") == "retired":
            continue
        iid = str(new_doc["id"])
        if iid in excl:
            continue
        new_stmt = str(new_doc.get("statement") or "").strip()
        old_stmt = None
        if st == "M":
            old_stmt = str(json.loads(git_out("show", f"{base_ref}:{path}")).get("statement") or "").strip()
            if old_stmt == new_stmt:
                continue
        post_fams = sorted(post_inv_fams.get(iid, []))
        row = {
            "hist_status": st,
            "hist_inv_id": iid,
            "title": str(new_doc.get("title") or "").strip(),
            "draft_statement": new_stmt,
            "applicability": str(new_doc.get("applicability") or "").strip(),
            "touched_files": sorted(inv_files_post.get(iid, set())),
            "hist_old_statement": old_stmt,
            "hist_pre_fams": sorted(pre_inv_fams.get(iid, [])),
            "hist_post_fams": post_fams,
            "hist_existing_target_fams": [f for f in post_fams if f in pre_live_fams],
            "in_v31_train_pool": (iid in tr_ids),
        }
        (mods if st == "M" else adds).append(row)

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
            "item_id": f"{suite_key}-{idx}",
            "title": it["title"],
            "draft_statement": it["draft_statement"],
            "applicability": it["applicability"],
            "touched_files": it["touched_files"],
            "historical_truth": {
                "action": "UPDATE_EXISTING" if it["hist_status"] == "M" else "MINT_NEW",
                "inv_id": it["hist_inv_id"],
                "pre_fams": it["hist_pre_fams"],
                "post_fams": it["hist_post_fams"],
                "existing_target_fams": it["hist_existing_target_fams"],
                "in_v31_train_pool": it["in_v31_train_pool"],
            },
            "system1_preflight": pf,
        })
    del eng

    n_tr = sum(1 for x in items_out if x["historical_truth"]["in_v31_train_pool"])
    print(
        f"[{suite_key}] items={len(items_out)} (in_v31_train_pool={n_tr}/{len(items_out)}) | "
        f"S1-only: upd={s1_u_hit}/{s1_u_tot} mint_clean={s1_m_clean}/{s1_m_tot} ({total_ms:.1f}ms)",
        flush=True,
    )
    return {
        "suite_key": suite_key,
        "base_ref": base_ref,
        "target_ref": target_ref,
        "snapshot_dir": str(snap_dir),
        "snapshot_live_fams": sorted(pre_live_fams),
        "snapshot_retired_fams": sorted(pre_retired_fams),
        "system1_total_preflight_ms": round(total_ms, 1),
        "system1_only_updates_top1": f"{s1_u_hit}/{s1_u_tot}",
        "system1_only_mints_clean": f"{s1_m_clean}/{s1_m_tot}",
        "in_v31_train_pool_count": n_tr,
        "items": items_out,
    }


def main() -> None:
    tr_ids = compute_v31_train_ids()
    suites = {
        "BLIND-POST-10": build_suite(
            "BLIND-POST-10", TRAIN_CUTOFF, TARGET_TEMPORAL,
            include_mods=False, exclude_ids=USED_TEMPORAL_MINTS, max_adds=10, seed=20261202, train_ids=tr_ids,
        ),
        "BLIND-BUG-L77": build_suite("BLIND-BUG-L77", "893ae2f48~1", "893ae2f48", seed=20261202, train_ids=tr_ids),
        "BLIND-BUG-L32": build_suite("BLIND-BUG-L32", "4efebd85a~1", "4efebd85a", seed=20261202, train_ids=tr_ids),
        "BLIND-BUG-L78": build_suite("BLIND-BUG-L78", "934debc1a~1", "934debc1a", seed=20261202, train_ids=tr_ids),
    }
    pack = {"suites": suites}
    pack_path = RUN_DIR / "pack.json"
    pack_path.write_text(json.dumps(pack, indent=2), encoding="utf-8")

    m_path = RUN_DIR / "MANIFEST.json"
    manifest = json.loads(m_path.read_text(encoding="utf-8"))
    manifest["suites"] = {
        k: {
            "base_ref": v["base_ref"],
            "target_ref": v["target_ref"],
            "items": len(v["items"]),
            "in_v31_train_pool_count": v["in_v31_train_pool_count"],
            "s1_only_updates_top1": v["system1_only_updates_top1"],
            "s1_only_mints_clean": v["system1_only_mints_clean"],
        }
        for k, v in suites.items()
    }
    manifest["pack_sha16"] = hashlib.sha256(pack_path.read_bytes()).hexdigest()[:16]
    manifest["status"] = "pack_ready"
    m_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared isolated BLIND pack -> {pack_path}")


if __name__ == "__main__":
    main()
