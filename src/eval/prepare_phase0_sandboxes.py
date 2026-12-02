#!/usr/bin/env python3
"""
Plan 002 Phase 0 — Ref-Pruned Pre-Curation Replay Sandbox & Bundle Builder.

Materializes isolated, ref-pruned, git-history-cut-off code and memory repositories
for the 8-leaf Phase 0 slice, builds deterministic zero-ML `ar-curation-bundle/v1`
bundles using AR's `knowledge-worklist --bundle-dir`, and enforces fail-closed
anti-leakage assertions (Plan 002 §5 Phase 0, Opus C4 & R2-3):
  1. `bundle["state"] == "complete"`
  2. `all(item["satisfiedBy"] is None)` across linkedItems & unexplainedHunks
  3. Zero `knowledge/history/<leaf_id>*` files in `memory_repo`
  4. `git rev-list --all` in `memory_repo` == `git rev-list <mem_base>` (zero future commits)
  5. `git rev-list --all` in `code_repo` == `git rev-list <code_head>` (zero future commits)

100% READ-ONLY against `../agents-remember` and `../ar-coordination/memory-repos/ar-agents-remember`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CODE_REPO = PROJECT_ROOT.parent / "agents-remember"
DEFAULT_MEM_REPO = PROJECT_ROOT.parent / "ar-coordination" / "memory-repos" / "ar-agents-remember"
DEFAULT_AR_BIN = DEFAULT_CODE_REPO / "mcp" / ".venv" / "bin" / "agents-remember"
DEFAULT_REGISTRY = PROJECT_ROOT / "protocols" / "registry" / "dev_inspected_registry.json"
DEFAULT_SLICE_OUT = PROJECT_ROOT / "protocols" / "phase0_slice.json"
DEFAULT_SANDBOX_ROOT = Path("/tmp/phase0_sandboxes")

# Size-stratified 8-leaf Phase 0 slice (strictly post-cutoff efc680322..d1c038ea4,
# zero overlap with dev_inspected_registry.json v3, excluding 261130-FEA-L4,
# permanently spent on Phase 0 and excluded from Phase 3).
PHASE0_LEAVES = [
    {"leaf_file": "261125-DEP-L21.json", "size_bucket": "small", "role_note": "small pure-noise / zero-authoring"},
    {"leaf_file": "261125-DEP-L17.json", "size_bucket": "small", "role_note": "small with new invariant authoring"},
    {"leaf_file": "261125-DEP-L18.json", "size_bucket": "medium", "role_note": "medium mixed affected + new + noise"},
    {"leaf_file": "261128-LRL-L2.json", "size_bucket": "medium", "role_note": "medium hunk-heavy with 1 affected"},
    {"leaf_file": "261130-FEA-L2.json", "size_bucket": "medium", "role_note": "medium small-feature with 19 no-inv hunks + 4 new"},
    {"leaf_file": "261112-BUG-L76.json", "size_bucket": "large", "role_note": "large bugfix with 8 affected + 2 new + 46 noise"},
    {"leaf_file": "261128-LRL-L6.json", "size_bucket": "large", "role_note": "large noise-heavy feature with 5 new"},
    {"leaf_file": "261128-LRL-L3.json", "size_bucket": "large", "role_note": "large hunk-heavy feature with 48 no-inv hunks + 9 new"},
]


def run(cmd: list[str], cwd: Path | None = None) -> str:
    proc = subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True)
    return proc.stdout


def resolve_leaf_metadata(
    leaf_file: str,
    mem_repo: Path,
    code_repo: Path,
    reg_commits: set[str],
) -> dict[str, Any]:
    out = run(
        [
            "git",
            "-C",
            str(mem_repo),
            "log",
            "--diff-filter=A",
            "--reverse",
            "--format=%H|%P",
            "efc680322..d1c038ea4",
            "--",
            f"knowledge/history/{leaf_file}",
        ]
    )
    matches = []
    for line in out.strip().splitlines():
        if not line.strip():
            continue
        sha, parents = line.split("|")
        plist = parents.split()
        if len(plist) != 1:
            continue
        msg = run(["git", "-C", str(mem_repo), "show", "-s", "--format=%B", sha])
        m = re.search(r"Code-Commit:\s*([0-9a-f]{7,40})", msg)
        if m:
            matches.append((sha, plist[0], m.group(1)))
    if not matches:
        raise RuntimeError(f"Could not find single-parent Code-Commit leaf for {leaf_file}")
    mem_head, mem_base, code_ref = matches[0]

    cp = run(["git", "-C", str(code_repo), "show", "-s", "--format=%H|%P", code_ref]).strip()
    code_head, code_parents = cp.split("|")
    cplist = code_parents.split()
    if len(cplist) != 1:
        raise RuntimeError(f"Expected single-parent code commit for {leaf_file}, got {cplist}")
    code_base = cplist[0]

    for sha in (mem_head, code_head):
        if sha in reg_commits or sha[:12] in reg_commits:
            raise RuntimeError(f"LEAKAGE BLOCK: {leaf_file} commit {sha} is in dev_inspected_registry.json!")

    raw = run(["git", "-C", str(mem_repo), "show", f"{mem_head}:knowledge/history/{leaf_file}"])
    hist = json.loads(raw)
    rows = hist.get("rows", [])

    gt_inv_no_impact: list[str] = []
    gt_inv_moved: list[str] = []
    gt_inv_affected: dict[str, str] = {}
    gt_hunk_no_inv: list[str] = []
    for r in rows:
        subj = str(r.get("subject", ""))
        disp = str(r.get("disposition", ""))
        if subj.startswith("INV-"):
            if disp == "no_impact":
                gt_inv_no_impact.append(subj)
            elif disp == "moved":
                gt_inv_moved.append(subj)
            elif disp not in ("new", "introduced"):
                gt_inv_affected[subj] = disp
        elif subj.startswith("hunk:") and disp == "no_invariant":
            gt_hunk_no_inv.append(subj)

    new_inv_files = [
        p
        for p in run(
            [
                "git",
                "-C",
                str(mem_repo),
                "diff-tree",
                "--no-commit-id",
                "--diff-filter=A",
                "--name-only",
                "-r",
                mem_head,
                "--",
                "knowledge/invariants/",
            ]
        )
        .strip()
        .splitlines()
        if p.endswith(".json")
    ]
    new_inv_ids: list[str] = []
    for p in new_inv_files:
        inv_obj = json.loads(run(["git", "-C", str(mem_repo), "show", f"{mem_head}:{p}"]))
        if inv_obj.get("id"):
            new_inv_ids.append(inv_obj["id"])

    return {
        "leaf_id": hist["leaf"],
        "leaf_file": leaf_file,
        "code_base": code_base,
        "code_head": code_head,
        "mem_base": mem_base,
        "mem_head": mem_head,
        "ground_truth": {
            "inv_no_impact": sorted(set(gt_inv_no_impact)),
            "inv_moved": sorted(set(gt_inv_moved)),
            "inv_affected": dict(sorted(gt_inv_affected.items())),
            "hunk_no_invariant_count": len(gt_hunk_no_inv),
            "hunk_no_invariant_subjects": sorted(gt_hunk_no_inv),
            "new_inv_ids": sorted(set(new_inv_ids)),
        },
    }


def make_pruned_repo(src: Path, dst: Path, target_sha: str) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "-q", str(dst)])
    run(["git", "-C", str(dst), "fetch", "--quiet", "--no-tags", str(src), target_sha])
    run(["git", "-C", str(dst), "checkout", "--quiet", "-B", "main", "FETCH_HEAD"])
    # Verify ref pruning: zero refs other than refs/heads/main, and rev-list --all == rev-list target_sha
    all_revs = set(run(["git", "-C", str(dst), "rev-list", "--all"]).strip().splitlines())
    expected_revs = set(run(["git", "-C", str(dst), "rev-list", target_sha]).strip().splitlines())
    if all_revs != expected_revs:
        raise RuntimeError(
            f"PRUNING CHECK FAILED in {dst}: {len(all_revs)} all revs vs {len(expected_revs)} expected!"
        )
    head_sha = run(["git", "-C", str(dst), "rev-parse", "HEAD"]).strip()
    if head_sha != target_sha:
        raise RuntimeError(f"HEAD mismatch in {dst}: {head_sha} != {target_sha}")


def build_sandbox_and_bundle(
    entry: dict[str, Any],
    code_repo: Path,
    mem_repo: Path,
    ar_bin: Path,
    sandbox_root: Path,
) -> dict[str, Any]:
    leaf_id = entry["leaf_id"]
    leaf_dir = sandbox_root / leaf_id
    if leaf_dir.exists():
        shutil.rmtree(leaf_dir)
    leaf_dir.mkdir(parents=True, exist_ok=True)

    code_dst = leaf_dir / "code_repo"
    mem_dst = leaf_dir / "memory_repo"
    bundle_dir = leaf_dir / "bundle"
    bundle_dir.mkdir(parents=True, exist_ok=True)

    make_pruned_repo(code_repo, code_dst, entry["code_head"])
    make_pruned_repo(mem_repo, mem_dst, entry["mem_base"])

    # Fail-closed check: zero history files matching leaf_id in memory_repo
    hist_dir = mem_dst / "knowledge" / "history"
    leaked_hist = [p.name for p in hist_dir.glob(f"{leaf_id}*")] if hist_dir.exists() else []
    if leaked_hist:
        raise RuntimeError(f"LEAKAGE BLOCK: {leaf_id} history files present in pre-curation memory_repo: {leaked_hist}")

    # Build deterministic zero-ML bundle via AR's 4-side CLI (memory-candidate == mem_base!)
    t0 = time.perf_counter()
    cli_out = run(
        [
            str(ar_bin),
            "knowledge-worklist",
            "--code",
            str(code_dst),
            "--base",
            entry["code_base"],
            "--candidate",
            entry["code_head"],
            "--memory",
            str(mem_dst),
            "--memory-base",
            entry["mem_base"],
            "--memory-candidate",
            entry["mem_base"],
            "--bundle-dir",
            str(bundle_dir),
        ]
    )
    bundle_build_sec = round(time.perf_counter() - t0, 3)

    bundle_json_path = bundle_dir / "curation-bundle.json"
    bundle_md_path = bundle_dir / "curation-bundle.md"
    if not bundle_json_path.exists() or not bundle_md_path.exists():
        raise RuntimeError(f"Missing bundle output in {bundle_dir}: {cli_out}")

    bundle = json.loads(bundle_json_path.read_text(encoding="utf-8"))

    # Fail-closed pre-curation replay assertions (Opus C4 & R2-3)
    if bundle.get("state") != "complete":
        raise RuntimeError(f"Bundle not complete for {leaf_id}: state={bundle.get('state')} incomplete={bundle.get('incomplete')}")
    sat_linked = [it["worklistItemId"] for it in bundle.get("linkedItems", []) if it.get("satisfiedBy") is not None]
    sat_unexp = [it["worklistItemId"] for it in bundle.get("unexplainedHunks", []) if it.get("satisfiedBy") is not None]
    if sat_linked or sat_unexp:
        raise RuntimeError(f"LEAKAGE BLOCK: satisfiedBy non-null in {leaf_id}: linked={sat_linked} unexp={sat_unexp}")

    return {
        "bundle_build_sec": bundle_build_sec,
        "bundle_digest": bundle.get("bundleDigest"),
        "bundle_json_bytes": bundle_json_path.stat().st_size,
        "bundle_md_bytes": bundle_md_path.stat().st_size,
        "truncated": bundle.get("truncated", False),
        "summary": bundle.get("summary", {}),
        "leak_checks_passed": True,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Prepare Phase 0 ref-pruned sandboxes and deterministic AR bundles.")
    ap.add_argument("--code-repo", type=Path, default=DEFAULT_CODE_REPO)
    ap.add_argument("--mem-repo", type=Path, default=DEFAULT_MEM_REPO)
    ap.add_argument("--ar-bin", type=Path, default=DEFAULT_AR_BIN)
    ap.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    ap.add_argument("--slice-out", type=Path, default=DEFAULT_SLICE_OUT)
    ap.add_argument("--sandbox-root", type=Path, default=DEFAULT_SANDBOX_ROOT)
    ap.add_argument("--skip-sandboxes", action="store_true", help="Only write protocols/phase0_slice.json")
    args = ap.parse_args()

    reg = json.loads(args.registry.read_text(encoding="utf-8"))
    reg_commits: set[str] = set()
    for e in reg.get("ar", []):
        sha = e.get("commit_sha", "")
        if sha:
            reg_commits.add(sha)
            reg_commits.add(sha[:12])

    leaves_out: list[dict[str, Any]] = []
    for spec in PHASE0_LEAVES:
        meta = resolve_leaf_metadata(spec["leaf_file"], args.mem_repo, args.code_repo, reg_commits)
        meta["size_bucket"] = spec["size_bucket"]
        meta["role_note"] = spec["role_note"]
        if not args.skip_sandboxes:
            bundle_info = build_sandbox_and_bundle(meta, args.code_repo, args.mem_repo, args.ar_bin, args.sandbox_root)
            meta["bundle_preflight"] = bundle_info
            print(
                f"[OK] {meta['leaf_id']:18s} ({meta['size_bucket']:6s}) | "
                f"build={bundle_info['bundle_build_sec']:5.2f}s | "
                f"md={bundle_info['bundle_md_bytes']//1024:3d}KB | "
                f"linked={bundle_info['summary'].get('linkedItemCount',0):2d} "
                f"unexp={bundle_info['summary'].get('unexplainedHunkCount',0):2d} | "
                f"gt_aff={len(meta['ground_truth']['inv_affected']):2d} gt_new={len(meta['ground_truth']['new_inv_ids']):2d}"
            )
        leaves_out.append(meta)

    payload = {
        "schema": "plan002-phase0-slice/v1",
        "purpose": "Dedicated 8-leaf size-stratified post-cutoff AR slice for Plan 002 Phase 0 (A1_current_curator vs A2_worklist_bundle). Permanently spent on Phase 0 and excluded from Phase 3.",
        "cutoff_ref": "efc680322",
        "pool_end_ref": "d1c038ea4",
        "dev_registry_checked": "protocols/registry/dev_inspected_registry.json",
        "excluded_leaves": ["261130-FEA-L4"],
        "leaf_count": len(leaves_out),
        "leaves": leaves_out,
    }
    args.slice_out.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2) + "\n"
    args.slice_out.write_text(serialized, encoding="utf-8")
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    print(f"\nWrote {args.slice_out.relative_to(PROJECT_ROOT)} (sha256: {digest})")


if __name__ == "__main__":
    main()
