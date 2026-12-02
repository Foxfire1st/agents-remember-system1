#!/usr/bin/env python3
"""
Freeze SHA-256-hashed, ancestry-verified blind hold-out manifests against `dataset_v4.1`:
  1. `datasets/holdouts/AR-BLIND-POST-EFC680322.json` (+ `.sha256`)
     Strictly post-`efc680322` (`2026-11-29..2026-12-01`) untouched AR leaves.
     Auto-excludes `BUG-L76` and `DEP-L19` (near-copy `cos >= 0.98`), documented in
     `excluded_candidates`.
  2. `datasets/holdouts/RH-BLIND-POST-R18.json` (+ `.sha256`)
     Strictly post-`02aeddc1b` (`2026-12-01`) untouched RH leaves (`13a`, `13b`, `14b1`,
     `14b2`). Explicitly documents exclusion of `14a` (`f998b22`, evaluated in `run004`)
     and `RH-R07-Journey` (`9a1334fc7`, S1-inspected per `protocol_rh.md:14`).
  3. `datasets/holdouts/RH-ZERO-SHOT-PRE-R18-UNSEEN.json` (+ `.sha256`)
     Untouched pre-R18 zero-shot RH leaves (`R05`, `README`, `FIRSTPRIN`, `STAGE07` —
     zero overlap with `run004` or `cross_repo_rh`), with explicit `dedup_first_per_inv`
     flag so evaluators can report both full and 1-item-per-`inv_id` (addressing
     `INV-VGNZKV` repeat skew).

Persists `target_origin`, `max_cos_vs_train`, `max_cos_vs_cutoff`, `excluded_candidates`,
and `verified_against_dataset_sha256` directly INSIDE each frozen JSON BEFORE locking
its `.sha256` sidecar, then runs a final fail-closed check WITH near-copy + sidecar!
"""

from __future__ import annotations

import argparse
import collections
import datetime
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "eval"))
import check_leakage_ancestry as cla  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AR_COORD_ROOT = PROJECT_ROOT.parent / "ar-coordination"
AR_REPO = AR_COORD_ROOT / "memory-repos/ar-agents-remember"
RH_REPO = AR_COORD_ROOT / "memory-repos/ar-rh-proof-skeleton"
HOLDOUT_DIR = PROJECT_ROOT / "datasets" / "holdouts"
DEFAULT_DATASET = PROJECT_ROOT / "datasets" / "dataset_v4.1" / "all_records.json"

INV_RE = re.compile(r"INV-[A-Z0-9]{6,10}")
FAM_RE = re.compile(r"FAM-[A-Z0-9]{6,10}")

AR_HOLDOUT_LEAVES = [
    ("AR-HO-DEP-L20", "a92ab19ad", "post_cutoff"),
    ("AR-HO-DEP-L14", "f3034e0bb", "post_cutoff"),
    ("AR-HO-LRL-BUDGET", "d6893bba1", "post_cutoff"),
    ("AR-HO-DEP-L18", "102660745", "post_cutoff"),
    ("AR-HO-BUG-L74", "9ee80041a", "post_cutoff"),
    ("AR-HO-DASH-START", "fce85ac43", "post_cutoff"),
    ("AR-HO-DEP-L25", "03f25e1ce", "post_cutoff"),
    ("AR-HO-KNO-COMPACT", "3c2a5ebb9", "post_cutoff"),
]

AR_EXCLUDED_CANDIDATES = [
    {
        "suite": "AR-HO-BUG-L76",
        "reason": "Auto-excluded by Gate 1 near-copy check (`INV-1ZKP4R`, `INV-CAAWDR`, `INV-VDWN33` had `cos 0.986-0.989` vs train).",
    },
    {
        "suite": "AR-HO-DEP-L19",
        "reason": "Auto-excluded by Gate 1 near-copy check (`INV-JS6GJ7` had `cos 0.9976` vs train).",
    },
    {
        "suite": "AR-HO-DEP-L13",
        "commit_sha": "4411f48a0b87fadabfc83b37dbceb53a315795c7",
        "reason": "Auto-excluded by Gate 1 cutoff-memory near-copy check (`INV-QQ8TQ7` version-number bump `0.25->0.27.0` had `cos 0.9999` vs cutoff `efc680322`).",
    },
    {
        "suite": "TEMPORAL-12 / BLIND-POST-10 / DEP-L8 / BUG-L77 / BUG-L32 / BUG-L78",
        "reason": "Previously evaluated in `run001`..`run003`; registered in `dev_inspected_registry.json` as DEV.",
    },
]

RH_POST_R18_LEAVES = [
    ("RH-HO-L13a", "2aab65695", "post_r18"),
    ("RH-HO-L13b", "345b2d0f8", "post_r18"),
    ("RH-HO-L14b1", "48e365a87", "post_r18"),
    ("RH-HO-L14b2", "981a07f7d", "post_r18"),
]

RH_EXCLUDED_CANDIDATES = [
    {
        "suite": "RH-R20a (Leaf 14a)",
        "commit_sha": "f998b228c0f6f49987821f627916be42a1b17c8a",
        "reason": "Already evaluated in `runs/20261201_run004_rh_flash-lite-crossrepo-clean-surface/pack.json` (6 items); classified DEV.",
    },
    {
        "suite": "RH-R07-Journey",
        "commit_sha": "9a1334fc75200670d659e87d1cbaa9749f33d958",
        "reason": "Already S1-inspected in `cross_repo_rh` (`DEV-S2-FIRST` per `protocols/protocol_rh.md:14`); removed from blind hold-outs.",
    },
    {
        "suite": "RH-R18 & RH-R06-Stage00",
        "commit_sha": "02aeddc1b9d95e9ca440464ec91f9787c2dd25cf / 9becc528674fe1730308a61309684574e74e9278",
        "reason": "Already evaluated in `run004`; classified DEV (`02aeddc1b` is the post-R18 cutoff).",
    },
]

RH_PRE_R18_UNSEEN_LEAVES = [
    ("RH-HO-R05", "186db0e88", "unseen_pre_r18"),
    ("RH-HO-README", "703c749f2", "unseen_pre_r18"),
    ("RH-HO-FIRSTPRIN", "295b094c4", "unseen_pre_r18"),
    ("RH-HO-STAGE07", "d593c5d12", "unseen_pre_r18"),
]


def load_ref_maps(
    repo: Path, ref: str, need_onboarding: bool = True
) -> tuple[dict[str, dict[str, Any]], dict[str, list[str]], set[str], dict[str, list[str]]]:
    """Return (inv_by_id, inv_to_live_fams, live_fam_ids, inv_to_files) at a git ref."""
    invs: dict[str, dict[str, Any]] = {}
    inv_to_fams: dict[str, set[str]] = collections.defaultdict(set)
    live_fam_ids: set[str] = set()
    inv_to_files: dict[str, set[str]] = collections.defaultdict(set)

    with tempfile.TemporaryDirectory(prefix="ho_ref_") as td:
        tp = Path(td) / "s.tar"
        paths = ["knowledge/invariants", "knowledge/families"] + (["onboarding"] if need_onboarding else [])
        subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", "-o", str(tp), ref, *paths], check=True)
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
                                inv_to_files[str(e["invariant"])].add(sp)

        fam_dir = Path(td) / "knowledge" / "families"
        if fam_dir.is_dir():
            for p in sorted(fam_dir.glob("*.json")):
                d = json.loads(p.read_text(encoding="utf-8"))
                if d.get("status") == "retired" or d.get("state") == "retired":
                    continue
                fid = d.get("id") or (FAM_RE.search(p.name).group(0) if FAM_RE.search(p.name) else None)
                if not fid:
                    continue
                live_fam_ids.add(fid)
                for m in d.get("members") or []:
                    mid = m if isinstance(m, str) else m.get("id")
                    if mid:
                        inv_to_fams[mid].add(fid)

        inv_dir = Path(td) / "knowledge" / "invariants"
        if inv_dir.is_dir():
            for p in sorted(inv_dir.glob("*.json")):
                d = json.loads(p.read_text(encoding="utf-8"))
                iid = d.get("id") or (INV_RE.search(p.name).group(0) if INV_RE.search(p.name) else None)
                if not iid:
                    continue
                invs[iid] = {
                    "id": iid,
                    "title": d.get("title", ""),
                    "statement": (d.get("statement") or "").strip(),
                    "applicability": (d.get("applicability") or "").strip(),
                    "revision": d.get("revision"),
                    "status": d.get("status") or d.get("state") or "live",
                }

    return (
        invs,
        {k: sorted(v) for k, v in inv_to_fams.items()},
        live_fam_ids,
        {k: sorted(v) for k, v in inv_to_files.items()},
    )


def extract_suite(repo: Path, suite_key: str, commit_sha: str, era: str) -> dict[str, Any]:
    full_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", commit_sha], text=True).strip()
    base_sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", f"{full_sha}^"], text=True).strip()
    cdate = subprocess.check_output(["git", "-C", str(repo), "show", "-s", "--format=%ci", full_sha], text=True).strip()
    cmsg = subprocess.check_output(["git", "-C", str(repo), "show", "-s", "--format=%s", full_sha], text=True).strip()

    pre_invs, pre_fams, pre_live_fams, _ = load_ref_maps(repo, base_sha, need_onboarding=False)
    post_invs, post_fams, _, post_files = load_ref_maps(repo, full_sha, need_onboarding=True)

    diff_lines = subprocess.check_output(
        ["git", "-C", str(repo), "diff-tree", "--no-commit-id", "--name-status", "-r", full_sha, "--", "knowledge/invariants/"],
        text=True,
    ).strip().splitlines()

    items: list[dict[str, Any]] = []
    idx = 0
    for dl in diff_lines:
        st, fpath = dl.split("\t", 1)
        m = INV_RE.search(os.path.basename(fpath))
        if not m:
            continue
        iid = m.group(0)
        if iid not in post_invs:
            continue
        post_d = post_invs[iid]
        if post_d["status"] == "retired" or not post_d["statement"]:
            continue

        if st == "A" and iid not in pre_invs:
            action = "MINT_NEW"
            from_rev = None
        elif iid in pre_invs:
            if cla.norm_text(pre_invs[iid]["statement"]) == cla.norm_text(post_d["statement"]):
                continue
            action = "UPDATE_EXISTING"
            from_rev = pre_invs[iid].get("revision")
        else:
            continue

        idx += 1
        # Fixed per Riemann review: check pre_live_fams (includes live empty families at base_sha!)
        existing_fams = sorted(f for f in post_fams.get(iid, []) if f in pre_live_fams)
        items.append({
            "item_id": f"{suite_key}-{idx}",
            "title": post_d["title"],
            "draft_statement": post_d["statement"],
            "statement_sha256": cla.sha256_str(cla.norm_text(post_d["statement"])),
            "applicability": post_d["applicability"],
            "touched_files": post_files.get(iid, []),
            "historical_truth": {
                "action": action,
                "inv_id": iid,
                "from_rev": from_rev,
                "to_rev": post_d.get("revision"),
                "pre_fams": pre_fams.get(iid, []),
                "post_fams": post_fams.get(iid, []),
                "existing_target_fams": existing_fams,
            },
        })

    return {
        "suite_key": suite_key,
        "era": era,
        "commit_sha": full_sha,
        "base_sha": base_sha,
        "commit_date": cdate,
        "commit_message": cmsg,
        "items": items,
    }


def build_and_lock(
    name: str,
    repo: Path,
    repo_key: str,
    cutoff_sha: str,
    leaf_specs: list[tuple[str, str, str]],
    excluded_candidates: list[dict[str, Any]],
    dataset_path: Path,
    allow_pre_cutoff_era: bool = False,
) -> None:
    reg = json.loads(cla.DEFAULT_DEV_REGISTRY.read_text(encoding="utf-8"))
    dev_shas = {str(x["statement_sha256"]).lower(): x for x in reg.get(f"{repo_key}_items", [])}
    dev_minted = {str(x["inv_id"]): x for x in reg.get(f"{repo_key}_items", []) if x.get("action") == "MINT_NEW"}

    suites = []
    auto_excluded = list(excluded_candidates)
    for sk, sha, era in leaf_specs:
        s = extract_suite(repo, sk, sha, era)
        clean_items = []
        for it in s["items"]:
            iid = it["historical_truth"]["inv_id"]
            act = it["historical_truth"]["action"]
            sh = str(it["statement_sha256"]).lower()
            if sh in dev_shas:
                auto_excluded.append({
                    "suite": sk,
                    "item_id": it["item_id"],
                    "inv_id": iid,
                    "reason": f"Auto-excluded by Gate 1 item-level DEV registry (exact text already evaluated as {dev_shas[sh]['first_seen_item_id']} in {dev_shas[sh]['first_seen_run']}).",
                })
                continue
            if act == "MINT_NEW" and iid in dev_minted:
                auto_excluded.append({
                    "suite": sk,
                    "item_id": it["item_id"],
                    "inv_id": iid,
                    "reason": f"Auto-excluded by Gate 1 item-level DEV registry (minted inv_id already evaluated as {dev_minted[iid]['first_seen_item_id']} in {dev_minted[iid]['first_seen_run']}).",
                })
                continue
            clean_items.append(it)
        if clean_items:
            s["items"] = clean_items
            suites.append(s)

    # Mark `dedup_first_per_inv` and count inv_id frequency for transparent skew reporting
    inv_counts: collections.Counter[str] = collections.Counter()
    seen_inv: set[str] = set()
    for s in suites:
        for it in s["items"]:
            iid = it["historical_truth"]["inv_id"]
            inv_counts[iid] += 1
            it["dedup_first_per_inv"] = iid not in seen_inv
            seen_inv.add(iid)

    payload = {
        "schema": "ar-frozen-blind-holdout/v2.1",
        "name": name,
        "frozen_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repo_key": repo_key,
        "repo_path": str(repo),
        "cutoff_sha": cutoff_sha,
        "allow_pre_cutoff_era": allow_pre_cutoff_era,
        "excluded_candidates": auto_excluded,
        "inv_id_repeat_counts": {k: v for k, v in sorted(inv_counts.items()) if v > 1},
        "suites": suites,
    }

    HOLDOUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = HOLDOUT_DIR / f"{name}.json"
    sha_path = HOLDOUT_DIR / f"{name}.json.sha256"
    if sha_path.exists():
        sha_path.unlink()
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    # Pass 1: fail-closed leakage + near-copy check (without sidecar yet) -> get enriched manifest!
    report, enriched = cla.check_holdout(
        out_path,
        dataset_path,
        check_near_copy_cos=True,
        near_copy_thr=0.98,
        require_sidecar=False,
    )
    if not report["ok"]:
        print(f"LEAKAGE CHECK FAILED FOR {name}:")
        print(json.dumps(report["failures"], indent=2))
        sys.exit(2)

    # Persist enriched manifest (`target_origin`, `max_cos_vs_train`, `max_cos_vs_cutoff`, `dataset_sha256`) BEFORE locking SHA-256!
    out_path.write_text(json.dumps(enriched, indent=2) + "\n", encoding="utf-8")
    digest = cla.sha256_file(out_path)
    sha_path.write_text(f"{digest}  {out_path.name}\n", encoding="utf-8")

    # Pass 2: Final fail-closed verification WITH sidecar AND near-copy check!
    verify, _ = cla.check_holdout(
        out_path,
        dataset_path,
        check_near_copy_cos=True,
        near_copy_thr=0.98,
        require_sidecar=True,
    )
    assert verify["ok"] and verify["sha256_sidecar_verified"] is True and verify["near_copy_checked"] is True

    mints = sum(1 for s in enriched["suites"] for it in s["items"] if it["historical_truth"]["action"] == "MINT_NEW")
    upds = sum(1 for s in enriched["suites"] for it in s["items"] if it["historical_truth"]["action"] == "UPDATE_EXISTING")
    dedup_n = sum(1 for s in enriched["suites"] for it in s["items"] if it.get("dedup_first_per_inv"))
    print(f"\n=== FROZEN & VERIFIED: {name} ===")
    print(f"  Path: {out_path}")
    print(f"  SHA-256: {digest}")
    print(f"  Dataset SHA-256: {verify['dataset_sha256'][:16]}...")
    print(f"  Suites: {len(enriched['suites'])} | Items: {mints + upds} (Updates={upds}, Mints={mints}, Unique inv_ids={dedup_n})")
    print(f"  Target origins: {verify['target_origin_counts']}")
    if enriched["inv_id_repeat_counts"]:
        print(f"  Repeated inv_ids: {enriched['inv_id_repeat_counts']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    args = parser.parse_args()

    build_and_lock(
        "AR-BLIND-POST-EFC680322",
        AR_REPO,
        "ar",
        "efc680322",
        AR_HOLDOUT_LEAVES,
        AR_EXCLUDED_CANDIDATES,
        args.dataset,
        allow_pre_cutoff_era=False,
    )
    build_and_lock(
        "RH-BLIND-POST-R18",
        RH_REPO,
        "rh",
        "02aeddc1b",
        RH_POST_R18_LEAVES,
        RH_EXCLUDED_CANDIDATES,
        args.dataset,
        allow_pre_cutoff_era=False,
    )
    build_and_lock(
        "RH-ZERO-SHOT-PRE-R18-UNSEEN",
        RH_REPO,
        "rh",
        "02aeddc1b",
        RH_PRE_R18_UNSEEN_LEAVES,
        RH_EXCLUDED_CANDIDATES,
        args.dataset,
        allow_pre_cutoff_era=True,
    )


if __name__ == "__main__":
    main()
