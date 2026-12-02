#!/usr/bin/env python3
"""
Mine real curator-authored, reviewer-verified (old_statement, new_statement, effect)
transitions from ar-agents-remember Git history + knowledge/history/*.json.

Extracts every invariant revision transition (rev k-1 -> rev k) where the statement
actually changed and matches a recorded history row with effect in:
  {clarify, strengthen, weaken, replace}

Outputs mined_transitions.json for Experiment C training & zero-leakage evaluation.
"""

from __future__ import annotations

import collections
import glob
import json
import subprocess
from pathlib import Path
from typing import Any


def load_history_effects(memory_root: Path) -> dict[tuple[str, int], dict[str, Any]]:
    """Map (INV-ID, revision) -> {effect, reason, source_file} from knowledge/history/*.json."""
    mapping: dict[tuple[str, int], dict[str, Any]] = {}
    for p in sorted(glob.glob(str(memory_root / "knowledge" / "history" / "*.json"))):
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        for row in doc.get("rows") or []:
            if not isinstance(row, dict):
                continue
            subj = str(row.get("subject") or "")
            eff = row.get("effect")
            rev = row.get("revision")
            if subj.startswith("INV-") and eff in {"clarify", "strengthen", "weaken", "replace"} and isinstance(rev, int):
                mapping[(subj, rev)] = {
                    "effect": eff,
                    "reason": str(row.get("reason") or "").strip(),
                    "history_file": Path(p).name,
                }
    return mapping


def mine_git_revisions(memory_root: Path, target_invs: set[str]) -> dict[str, dict[int, str]]:
    """
    Walk git log --raw over knowledge/invariants/ ONCE to collect every (INV-ID, revision) -> statement
    in a few seconds using git cat-file --batch!
    """
    # List all commits touching knowledge/invariants/*.json with blob SHAs
    cmd = [
        "git",
        "-C",
        str(memory_root),
        "log",
        "--reverse",
        "--raw",
        "--no-abbrev",
        "--no-renames",
        "--format=COMMIT %H",
        "--",
        "knowledge/invariants/",
    ]
    out = subprocess.check_output(cmd, text=True)

    # Collect unique blob SHAs for target invariants
    inv_blobs: dict[str, list[str]] = collections.defaultdict(list)
    seen_blob: set[tuple[str, str]] = set()
    for line in out.splitlines():
        if not line.startswith(":"):
            continue
        # Format: :oldmode newmode oldsha newsha status\tpath
        meta, path = line.split("\t", 1)
        parts = meta.split()
        new_sha = parts[3]
        if new_sha == "0" * 40:
            continue
        fname = Path(path).name
        if not fname.endswith(".json") or not fname.startswith("INV-"):
            continue
        inv_id = "-".join(fname[:-5].split("-")[:2])
        if inv_id not in target_invs:
            continue
        key = (inv_id, new_sha)
        if key not in seen_blob:
            seen_blob.add(key)
            inv_blobs[inv_id].append(new_sha)

    # Batch-read all blobs with a single git cat-file --batch process
    all_shas = [sha for shas in inv_blobs.values() for sha in shas]
    unique_shas = sorted(set(all_shas))
    print(f"Batch-reading {len(unique_shas)} historical invariant blobs across {len(inv_blobs)} invariants...")

    proc = subprocess.Popen(
        ["git", "-C", str(memory_root), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    assert proc.stdin is not None and proc.stdout is not None
    proc.stdin.write(("\n".join(unique_shas) + "\n").encode("utf-8"))
    proc.stdin.close()

    blob_docs: dict[str, dict[str, Any]] = {}
    for _ in unique_shas:
        header = proc.stdout.readline().decode("utf-8").strip()
        if not header:
            break
        parts = header.split()
        sha = parts[0]
        if len(parts) < 3 or parts[1] != "blob":
            continue
        size = int(parts[2])
        raw = proc.stdout.read(size)
        proc.stdout.read(1)  # trailing newline
        try:
            blob_docs[sha] = json.loads(raw.decode("utf-8"))
        except Exception:
            continue
    proc.wait()

    # Build INV-ID -> {revision: statement}
    rev_statements: dict[str, dict[int, str]] = collections.defaultdict(dict)
    for inv_id, shas in inv_blobs.items():
        for sha in shas:
            doc = blob_docs.get(sha)
            if not doc:
                continue
            rev = doc.get("revision")
            stmt = str(doc.get("statement") or "").strip()
            if isinstance(rev, int) and stmt:
                # Keep the latest blob for a given revision number
                rev_statements[inv_id][rev] = stmt

    return rev_statements


def main() -> None:
    memory_root = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember")
    out_path = Path("/home/firefox/projects/agents-remember-system1/mined_transitions.json")

    effects = load_history_effects(memory_root)
    print(f"History (INV, rev) labels found: {len(effects)}")
    target_invs = {inv_id for inv_id, _rev in effects}

    rev_stmts = mine_git_revisions(memory_root, target_invs)

    transitions: list[dict[str, Any]] = []
    counts = collections.Counter()
    skipped_same = 0
    skipped_missing_prev = 0

    for (inv_id, rev), info in sorted(effects.items()):
        rmap = rev_stmts.get(inv_id, {})
        new_stmt = rmap.get(rev)
        # Find immediate previous revision < rev
        prev_revs = [r for r in rmap if r < rev]
        if not new_stmt or not prev_revs:
            skipped_missing_prev += 1
            continue
        prev_rev = max(prev_revs)
        old_stmt = rmap[prev_rev]
        if " ".join(old_stmt.split()) == " ".join(new_stmt.split()):
            skipped_same += 1
            continue
        transitions.append(
            {
                "inv_id": inv_id,
                "from_rev": prev_rev,
                "to_rev": rev,
                "effect": info["effect"],
                "old_statement": old_stmt,
                "new_statement": new_stmt,
                "reason": info["reason"],
                "history_file": info["history_file"],
            }
        )
        counts[info["effect"]] += 1

    out_path.write_text(json.dumps(transitions, indent=2), encoding="utf-8")
    print(
        f"Mined {len(transitions)} real statement-changing transitions -> {out_path}\n"
        f"Counts by effect: {dict(counts)}\n"
        f"Skipped (identical text): {skipped_same} | Skipped (no prev rev in git): {skipped_missing_prev}"
    )
    for eff in ("clarify", "strengthen", "weaken", "replace"):
        ex = next((t for t in transitions if t["effect"] == eff), None)
        if ex:
            print(f"\n--- Sample {eff} ({ex['inv_id']} r{ex['from_rev']}->r{ex['to_rev']}) ---")
            print(f"  OLD: {ex['old_statement'][:220]}")
            print(f"  NEW: {ex['new_statement'][:220]}")


if __name__ == "__main__":
    main()
