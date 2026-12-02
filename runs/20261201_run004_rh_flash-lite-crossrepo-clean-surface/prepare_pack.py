#!/usr/bin/env python3
"""
Isolated Cross-Repo Zero-Shot pack preparation for `20261201_run004_rh_flash-lite-crossrepo-clean-surface`
(`ar-rh-proof-skeleton`, `protocol_rh.md`).

3 real historical commits (21 items total):
  - `RH-R20a` (`f998b22`, 6 items: 2 updates + 4 mints)
  - `RH-R18`  (`02aeddc`, 7 items: 3 updates + 4 mints)
  - `RH-R06-Stage00` (`9becc52`, 8 items: 7 updates + 1 mint — NEVER run with any System-2 Curator before!)
"""

from __future__ import annotations

import collections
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
RH_REPO = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-rh-proof-skeleton")

sys.path.insert(0, str(EXP_DIR))
from curator_preflight_v2 import CuratorPreflightV2  # noqa: E402


def git_out(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(RH_REPO), *args], text=True).strip()


def export_snapshot(ref: str, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    raw = subprocess.check_output(["git", "-C", str(RH_REPO), "archive", ref, "knowledge", "onboarding"])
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


def build_suite(suite_key: str, commit: str, seed: int = 20261202) -> dict[str, Any]:
    base_ref = f"{commit}~1"
    snap_dir = RUN_DIR / "snapshots" / suite_key
    export_snapshot(base_ref, snap_dir)
    inv_files_post = load_inv_files_at(commit)
    pre_inv_fams, pre_live_fams, pre_retired_fams = load_families_at(base_ref)
    post_inv_fams, _, _ = load_families_at(commit)

    ns = git_out("diff-tree", "--no-commit-id", "--name-status", "-r", commit, "--", "knowledge/invariants").splitlines()
    raw_items = []
    for line in ns:
        st, path = line.split("\t", 1)
        if st not in ("A", "M"):
            continue
        new_doc = json.loads(git_out("show", f"{commit}:{path}"))
        if new_doc.get("status") == "retired":
            continue
        iid = str(new_doc["id"])
        new_stmt = str(new_doc.get("statement") or "").strip()
        if st == "M":
            old_stmt = str(json.loads(git_out("show", f"{base_ref}:{path}")).get("statement") or "").strip()
            if old_stmt == new_stmt:
                continue
        post_fams = sorted(post_inv_fams.get(iid, []))
        raw_items.append({
            "hist_status": st,
            "hist_inv_id": iid,
            "title": str(new_doc.get("title") or "").strip(),
            "draft_statement": new_stmt,
            "applicability": str(new_doc.get("applicability") or "").strip(),
            "touched_files": sorted(inv_files_post.get(iid, set())),
            "hist_pre_fams": sorted(pre_inv_fams.get(iid, [])),
            "hist_post_fams": post_fams,
            "hist_existing_target_fams": [f for f in post_fams if f in pre_live_fams],
        })

    rng = random.Random(f"rh-{suite_key}-{seed}")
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
            },
            "system1_preflight": pf,
        })
    del eng

    print(f"[{suite_key}] items={len(items_out)} S1-only: upd={s1_u_hit}/{s1_u_tot} mint_clean={s1_m_clean}/{s1_m_tot} ({total_ms:.1f}ms)", flush=True)
    return {
        "suite_key": suite_key,
        "base_ref": base_ref,
        "target_ref": commit,
        "snapshot_dir": str(snap_dir),
        "snapshot_live_fams": sorted(pre_live_fams),
        "snapshot_retired_fams": sorted(pre_retired_fams),
        "system1_total_preflight_ms": round(total_ms, 1),
        "system1_only_updates_top1": f"{s1_u_hit}/{s1_u_tot}",
        "system1_only_mints_clean": f"{s1_m_clean}/{s1_m_tot}",
        "items": items_out,
    }


def main() -> None:
    suites = {
        "RH-R20a": build_suite("RH-R20a", "f998b22"),
        "RH-R18": build_suite("RH-R18", "02aeddc"),
        "RH-R06-Stage00": build_suite("RH-R06-Stage00", "9becc52"),
    }
    pack_path = RUN_DIR / "pack.json"
    pack_path.write_text(json.dumps({"suites": suites}, indent=2), encoding="utf-8")

    m_path = RUN_DIR / "MANIFEST.json"
    manifest = json.loads(m_path.read_text(encoding="utf-8"))
    manifest["suites"] = {
        k: {
            "base_ref": v["base_ref"],
            "target_ref": v["target_ref"],
            "items": len(v["items"]),
            "s1_only_updates_top1": v["system1_only_updates_top1"],
            "s1_only_mints_clean": v["system1_only_mints_clean"],
        }
        for k, v in suites.items()
    }
    manifest["pack_sha16"] = hashlib.sha256(pack_path.read_bytes()).hexdigest()[:16]
    manifest["status"] = "pack_ready"
    m_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared isolated RH pack -> {pack_path}")


if __name__ == "__main__":
    main()
