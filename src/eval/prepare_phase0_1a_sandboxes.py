#!/usr/bin/env python3
"""
Plan 002 Phase 0 Option 1a — Writable, Ref-Pruned Full-Curation Replay Sandbox Builder.

Builds isolated, writable, git-history-pruned sandboxes for 3 size-stratified
already-spent Phase 0 leaves (`261125-DEP-L21`, `261128-LRL-L3`, `261112-BUG-L76`)
so a write-enabled System-2 Curator (`gemini-4-neon-high`) can run REAL end-to-end
curation (`knowledge-ingest --commit`, onboarding edits, `knowledge-worklist`,
`knowledge-validate`) with ZERO scaling-factor assumptions and ZERO fresh Phase 3
leaves burned.

100% READ-ONLY against `../agents-remember` and `../ar-coordination/memory-repos/ar-agents-remember`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CODE_REPO = PROJECT_ROOT.parent / "agents-remember"
DEFAULT_MEM_REPO = PROJECT_ROOT.parent / "ar-coordination" / "memory-repos" / "ar-agents-remember"
DEFAULT_AR_BIN = Path(shutil.which("agents-remember") or (Path.home() / ".local" / "bin" / "agents-remember"))
if not DEFAULT_AR_BIN.exists():
    DEFAULT_AR_BIN = DEFAULT_CODE_REPO / "mcp" / ".venv" / "bin" / "agents-remember"
DEFAULT_PHASE0_SLICE = PROJECT_ROOT / "protocols" / "phase0_slice.json"
DEFAULT_SLICE_OUT = PROJECT_ROOT / "protocols" / "phase0_1a_slice.json"
DEFAULT_SANDBOX_ROOT = Path("/tmp/phase0_1a_sandboxes")

# 3 size-stratified leaves ALREADY permanently spent in Phase 0 (0 fresh Phase 3 leaves burned!)
OPTION_1A_LEAF_IDS = [
    "261125-DEP-L21",  # small: pure moved/noise + 1 unexplained hunk (59.2 KB FEA-R05 bundle)
    "261128-LRL-L3",   # medium: affected + retired INV-WC3BS4 + new invariants + uncovered files (105.3 KB)
    "261112-BUG-L76",  # large: 35+ touched invariants + 36 unexplained hunks + heavy authoring/gates (346.8 KB)
]

CURATOR_DOC_RELPATHS = [
    "skills/l-01-agent-lifecycles/roles/curator.md",
    "skills/l-01-agent-lifecycles/reference/curator/knowledge-ingest.md",
    "skills/l-01-agent-lifecycles/reference/curator/worklist.md",
    "skills/l-01-agent-lifecycles/reference/curator/card-formats-and-citations.md",
    "skills/l-01-agent-lifecycles/templates/curator-handoff-ingestion.md",
    "skills/l-01-agent-lifecycles/templates/curator-handoff-list.md",
]


def run(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, check=check, capture_output=True, text=True)


def make_pruned_repo(src: Path, dst: Path, target_sha: str) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    run(["git", "init", "-q", str(dst)])
    run(["git", "-C", str(dst), "fetch", "--quiet", "--no-tags", str(src), target_sha])
    run(["git", "-C", str(dst), "checkout", "--quiet", "-B", "main", "FETCH_HEAD"])
    all_revs = set(run(["git", "-C", str(dst), "rev-list", "--all"]).stdout.strip().splitlines())
    expected_revs = set(run(["git", "-C", str(dst), "rev-list", target_sha]).stdout.strip().splitlines())
    if all_revs != expected_revs:
        raise RuntimeError(f"PRUNING CHECK FAILED in {dst}: {len(all_revs)} != {len(expected_revs)}")
    head_sha = run(["git", "-C", str(dst), "rev-parse", "HEAD"]).stdout.strip()
    if head_sha != target_sha:
        raise RuntimeError(f"HEAD mismatch in {dst}: {head_sha} != {target_sha}")


def write_synthetic_leaf_contract(
    run_dir: Path,
    code_dir: Path,
    mem_dir: Path,
    task_root: Path,
    leaf: dict[str, Any],
) -> Path:
    lid = leaf["leaf_id"]
    task_id = lid.rsplit("-L", 1)[0].replace("-", "_")
    task_name = task_id.lower()
    task_root.mkdir(parents=True, exist_ok=True)

    task_doc = {
        "schema": "ar-task-document/v1",
        "id": lid,
        "slug": lid.lower(),
        "title": f"Write-enabled curation replay for {lid}",
        "kind": "subTask",
        "status": "inProgress",
        "repo": "agents-remember",
        "type": "SubTask",
        "createdAt": "2026-12-03T00:00:00+01:00",
        "objective": f"Curate code diff {leaf['code_base'][:12]}..{leaf['code_head'][:12]} for leaf {lid} to zero open worklist items and passing knowledge validation.",
    }
    (task_root / "task.json").write_text(json.dumps(task_doc, indent=2) + "\n", encoding="utf-8")
    task_md = task_root / "task.md"
    task_md.write_text(f"# {lid}\n\nCurate code change `{leaf['code_base'][:12]}..{leaf['code_head'][:12]}`.\n", encoding="utf-8")

    contract = task_root / "series-contract.md"
    ledger = mem_dir / "memory.md"
    contract.write_text(
        "---\n"
        "schema: ar-series-contract/v1\n"
        "schemaVersion: 1.0\n"
        "kind: leaf\n"
        f"task_id: {task_id}\n"
        f"task_name: {task_name}\n"
        "repo_name: agents-remember\n"
        "workflow_kind: light-task\n"
        "memory_mode: external\n"
        "\n"
        "coordination:\n"
        f"  root: {run_dir}\n"
        f"  task_root: {task_root}\n"
        f"  task_artifact: {task_md}\n"
        f"  worktree_group: {run_dir}\n"
        f"  leaf_id: {lid}\n"
        f"  parent_task_name: {task_name}\n"
        "\n"
        "code:\n"
        f"  repo_path: {code_dir}\n"
        "  source_branch: main\n"
        "  work_branch: main\n"
        f"  base_commit: {leaf['code_base']}\n"
        f"  worktree: {code_dir}\n"
        "\n"
        "memory:\n"
        "  mode: external\n"
        f"  repo_path: {mem_dir}\n"
        "  source_branch: main\n"
        "  work_branch: main\n"
        f"  base_commit: {leaf['mem_base']}\n"
        f"  worktree: {mem_dir}\n"
        f"  ledger: {ledger}\n"
        "---\n",
        encoding="utf-8",
    )
    return contract


def build_base_template(
    leaf: dict[str, Any],
    code_repo: Path,
    mem_repo: Path,
    ar_bin: Path,
    sandbox_root: Path,
) -> dict[str, Any]:
    lid = leaf["leaf_id"]
    tmpl_dir = sandbox_root / "_templates" / lid
    if tmpl_dir.exists():
        shutil.rmtree(tmpl_dir)
    tmpl_dir.mkdir(parents=True, exist_ok=True)

    code_dst = tmpl_dir / "code_repo"
    mem_dst = tmpl_dir / "memory_repo"
    task_root = tmpl_dir / "task"
    bundle_dir = tmpl_dir / "bundle"
    docs_dir = tmpl_dir / "curator_docs"
    bundle_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    make_pruned_repo(code_repo, code_dst, leaf["code_head"])
    make_pruned_repo(mem_repo, mem_dst, leaf["mem_base"])

    # Fail-closed anti-leakage check: zero leaf history files in pre-curation memory_repo
    hist_dir = mem_dst / "knowledge" / "history"
    leaked_hist = [p.name for p in hist_dir.glob(f"{lid}*")] if hist_dir.exists() else []
    if leaked_hist:
        raise RuntimeError(f"LEAKAGE BLOCK: {lid} history files present in pre-curation memory_repo: {leaked_hist}")

    # Copy read-only AR Curator reference docs into sandbox so Curator has exact AR schema docs
    for rel in CURATOR_DOC_RELPATHS:
        src_doc = code_repo / rel
        if src_doc.exists():
            dst_doc = docs_dir / Path(rel).name
            shutil.copy2(src_doc, dst_doc)

    contract = write_synthetic_leaf_contract(tmpl_dir, code_dst, mem_dst, task_root, leaf)

    # Measure deterministic FEA-R05 bundle + initial worklist build time
    t0 = time.perf_counter()
    r_wl = run([str(ar_bin), "knowledge-worklist", "--contract", str(contract)], check=False)
    wl_sec = time.perf_counter() - t0
    if r_wl.returncode != 0:
        raise RuntimeError(f"knowledge-worklist failed for {lid}: rc={r_wl.returncode} {r_wl.stdout[:300]} {r_wl.stderr[:300]}")
    wl_doc = json.loads(r_wl.stdout)
    if wl_doc.get("state") != "complete":
        raise RuntimeError(f"Worklist incomplete for {lid}: {wl_doc.get('incomplete')}")

    t1 = time.perf_counter()
    r_bd = run(
        [str(ar_bin), "knowledge-worklist", "--contract", str(contract), "--bundle-dir", str(bundle_dir)],
        check=False,
    )
    bundle_build_sec = round(time.perf_counter() - t1, 3)
    if r_bd.returncode != 0:
        raise RuntimeError(f"curation-bundle build failed for {lid}: rc={r_bd.returncode} {r_bd.stdout[:300]} {r_bd.stderr[:300]}")

    bundle_json = bundle_dir / "curation-bundle.json"
    bundle_md = bundle_dir / "curation-bundle.md"
    bundle = json.loads(bundle_json.read_text(encoding="utf-8"))
    if bundle.get("state") != "complete":
        raise RuntimeError(f"Bundle incomplete for {lid}: {bundle.get('incomplete')}")
    sat_linked = [it["worklistItemId"] for it in bundle.get("linkedItems", []) if it.get("satisfiedBy") is not None]
    sat_unexp = [it["worklistItemId"] for it in bundle.get("unexplainedHunks", []) if it.get("satisfiedBy") is not None]
    if sat_linked or sat_unexp:
        raise RuntimeError(f"LEAKAGE BLOCK: satisfiedBy non-null in {lid}: linked={sat_linked} unexp={sat_unexp}")

    retired_invs = sorted(
        k for k, v in bundle.get("invariantCatalog", {}).items() if v.get("status") == "retired"
    )
    open_wl_items = sum(1 for it in wl_doc.get("items", []) if it.get("satisfiedBy") is None)

    return {
        "worklist_build_sec": round(wl_sec, 3),
        "bundle_build_sec": bundle_build_sec,
        "bundle_digest": bundle.get("bundleDigest"),
        "bundle_json_bytes": bundle_json.stat().st_size,
        "bundle_md_bytes": bundle_md.stat().st_size,
        "worklist_total_items": len(wl_doc.get("items", [])),
        "worklist_open_items": open_wl_items,
        "retired_invs_surfaced": retired_invs,
        "summary": bundle.get("summary", {}),
        "leak_checks_passed": True,
    }


def materialize_writable_run_workspace(
    sandbox_root: Path,
    leaf: dict[str, Any],
    rep: int,
    ar_bin: Path,
) -> Path:
    """Create a fresh, independent writable workspace copy for `(leaf_id, rep)`."""
    lid = leaf["leaf_id"]
    tmpl_dir = sandbox_root / "_templates" / lid
    if not tmpl_dir.exists():
        raise RuntimeError(f"Missing template {tmpl_dir}; run prepare_phase0_1a_sandboxes.py first")

    run_dir = sandbox_root / "runs" / f"{lid}__rep{rep}"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    # Full copy (NOT hardlinks!) for writable memory_repo so edits never mutate template;
    # code_repo is read-only (verified post-run) so copytree is still fast and 100% isolated.
    shutil.copytree(tmpl_dir / "code_repo", run_dir / "code_repo", symlinks=True)
    shutil.copytree(tmpl_dir / "memory_repo", run_dir / "memory_repo", symlinks=True)
    shutil.copytree(tmpl_dir / "bundle", run_dir / "bundle", symlinks=True)
    shutil.copytree(tmpl_dir / "curator_docs", run_dir / "curator_docs", symlinks=True)

    contract = write_synthetic_leaf_contract(
        run_dir,
        run_dir / "code_repo",
        run_dir / "memory_repo",
        run_dir / "task",
        leaf,
    )
    # Persist fresh initial worklist pointing at this run_dir's paths
    r_wl = run([str(ar_bin), "knowledge-worklist", "--contract", str(contract)], check=False)
    if r_wl.returncode != 0:
        raise RuntimeError(f"Initial run worklist failed for {run_dir}: {r_wl.stdout[:300]} {r_wl.stderr[:300]}")
    wl = json.loads(r_wl.stdout)
    if wl.get("state") != "complete":
        raise RuntimeError(f"Initial run worklist incomplete for {run_dir}: {wl.get('incomplete')}")
    return run_dir


def main() -> None:
    ap = argparse.ArgumentParser(description="Prepare Option 1a write-enabled curation replay sandboxes.")
    ap.add_argument("--code-repo", type=Path, default=DEFAULT_CODE_REPO)
    ap.add_argument("--mem-repo", type=Path, default=DEFAULT_MEM_REPO)
    ap.add_argument("--ar-bin", type=Path, default=DEFAULT_AR_BIN)
    ap.add_argument("--phase0-slice", type=Path, default=DEFAULT_PHASE0_SLICE)
    ap.add_argument("--slice-out", type=Path, default=DEFAULT_SLICE_OUT)
    ap.add_argument("--sandbox-root", type=Path, default=DEFAULT_SANDBOX_ROOT)
    args = ap.parse_args()

    phase0_doc = json.loads(args.phase0_slice.read_text(encoding="utf-8"))
    by_id = {x["leaf_id"]: x for x in phase0_doc["leaves"]}

    selected: list[dict[str, Any]] = []
    for lid in OPTION_1A_LEAF_IDS:
        leaf = dict(by_id[lid])
        pf = build_base_template(leaf, args.code_repo, args.mem_repo, args.ar_bin, args.sandbox_root)
        leaf["fea_r05_preflight"] = pf
        selected.append(leaf)
        print(
            f"[OK] {lid:16s} ({leaf['size_bucket']:6s}) | "
            f"wl={pf['worklist_build_sec']:5.2f}s bundle={pf['bundle_build_sec']:5.2f}s | "
            f"md={pf['bundle_md_bytes']/1024:5.1f}KB | "
            f"wl_items={pf['worklist_total_items']:3d} (open={pf['worklist_open_items']:3d}) | "
            f"retired={pf['retired_invs_surfaced']}"
        )

    ar_head = run(["git", "-C", str(args.code_repo), "rev-parse", "--short", "HEAD"]).stdout.strip()
    payload = {
        "schema": "plan002-phase0-1a-slice/v1",
        "purpose": "3 size-stratified already-spent Phase 0 leaves for Option 1a write-enabled full-curation replay on post-FEA-R05 AR (0 fresh Phase 3 leaves burned).",
        "ar_code_commit": ar_head,
        "source_phase0_slice": "protocols/phase0_slice.json",
        "leaf_count": len(selected),
        "leaves": selected,
    }
    args.slice_out.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, indent=2) + "\n"
    args.slice_out.write_text(serialized, encoding="utf-8")
    digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    print(f"\nWrote {args.slice_out.relative_to(PROJECT_ROOT)} (sha256: {digest})")


if __name__ == "__main__":
    main()
