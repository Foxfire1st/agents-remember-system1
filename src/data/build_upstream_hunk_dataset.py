#!/usr/bin/env python3
"""
Plan 002 Phase 1 — Leakage-Audited Upstream Hunk Dataset Builder (`datasets/upstream_hunk_v1/`).

100% READ-ONLY against all code and memory repositories:
  - ../agents-remember
  - ../ar-coordination/memory-repos/ar-agents-remember
  - ../rh-proof-skeleton
  - ../ar-coordination/memory-repos/ar-rh-proof-skeleton
  - protocols/registry/dev_inspected_registry.json
  - protocols/phase0_slice.json

Builds immutable, SHA-256-sealed JSONL splits for:
  - Task 1 (`linked_hunk_impact`): pre-existing INV-* rows joined to pre-leaf invariant
    prose + scoped intersecting unified-3 diff hunks (`label=1` AFFECTED incl. extended,
    `label=0` UNCHANGED_OR_MOVED).
  - Task 2 (`unexplained_hunk_triage`, covered files only per Opus C2/C3):
    - Negatives (`label=0`): resolved `hunk:sha256:...` `no_invariant` rows.
    - Positives (`label=1`): reconstructed from BOTH `author` (newly minted INV-*
      realizations in `mem_head`) AND `attach` (newly added realizations for existing
      `extended` INV-* records in `mem_head`), intersected with `code_base..code_head`
      hunks, strictly filtered to base-covered files (`base_covered == True`) and
      excluding hunks already intersected by pre-existing base anchors or conflicting
      with a `hunk:no_invariant` row.

Strict temporal & leakage guardrails:
  - Training/val/cal strictly `pre_cutoff <= efc680322` (leaf-grouped, purposeful ~29%
    positive-leaf allocation to `cal` so `K_pos_leaves_cal >= 49` for 1-miss Split CRC
    headroom `2/50 = 0.040 <= 0.05`).
  - Post-cutoff blind evaluation strictly excludes ALL 10 Phase 0 spent leaves
    (`phase0_slice.json` 8 leaves + `261125-DEP-L26` + `261125-DEP-L19`), `261130-FEA-L4`,
    `261130-FEA-L5`, and all commits in `dev_inspected_registry.json`.
  - Exports a deterministic `N = 50` blind audit pack (`25` positives + `25` negatives)
    for Task 2 reconstruction spot-grading.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))
from audit_upstream_hunk_data import (  # noqa: E402
    CODE_COMMIT_RE,
    EMPTY_TREE,
    INV_ID_RE,
    UNCHANGED_DISPOSITIONS,
    BatchBlobReader,
    find_symbol_span,
    format_invariant_card,
    hunk_hits_span,
    parse_leaf_diff,
    run_git_text,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = REPO_ROOT.parent

DEFAULT_AR_MEM = WORKSPACE_ROOT / "ar-coordination" / "memory-repos" / "ar-agents-remember"
DEFAULT_AR_CODE = WORKSPACE_ROOT / "agents-remember"
DEFAULT_RH_MEM = WORKSPACE_ROOT / "ar-coordination" / "memory-repos" / "ar-rh-proof-skeleton"
DEFAULT_RH_CODE = WORKSPACE_ROOT / "rh-proof-skeleton"
DEFAULT_REGISTRY = REPO_ROOT / "protocols" / "registry" / "dev_inspected_registry.json"
DEFAULT_PHASE0_SLICE = REPO_ROOT / "protocols" / "phase0_slice.json"
DEFAULT_OUT_DIR = REPO_ROOT / "datasets" / "upstream_hunk_v1"

CUTOFF_REF = "efc680322"

# Permanently spent Phase 0 leaves + inspected small features (strictly excluded from post-cutoff blind!)
EXCLUDED_POST_LEAVES = frozenset(
    {
        "261125-DEP-L21",
        "261125-DEP-L17",
        "261125-DEP-L18",
        "261128-LRL-L2",
        "261130-FEA-L2",
        "261112-BUG-L76",
        "261128-LRL-L6",
        "261128-LRL-L3",
        "261125-DEP-L26",  # spent in Phase 0 preflight leak-guard swap
        "261125-DEP-L19",  # spent in Phase 0 preflight leak-guard swap
        "261130-FEA-L4",   # team-inspected (Plan 002 §3.4)
        "261130-FEA-L5",   # team-inspected (Option 1a prereq)
    }
)

HIGH_SEVERITY_EFFECTS = frozenset({"retire", "weaken", "replace", "deleted"})
TEST_PATH_RE = re.compile(r"(^|/)(tests?|__tests__|spec)/|(\.|_)(test|spec)\.[a-z0-9]+$", re.IGNORECASE)
DOC_PATH_RE = re.compile(r"(^|/)(docs?|README|CHANGELOG|ROADMAP|LICENSE)|\.md$", re.IGNORECASE)
COMMENT_ONLY_LINE_RE = re.compile(r"^\s*(#|//|/\*|\*|\*/|\"\"\"|'''|$)")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_jsonl_with_sha(path: Path, rows: list[dict[str, Any]]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows)
    raw = text.encode("utf-8")
    path.write_bytes(raw)
    dig = sha256_bytes(raw)
    (path.with_suffix(path.suffix + ".sha256")).write_text(f"{dig}  {path.name}\n", encoding="utf-8")
    return dig


def is_comment_or_whitespace_only(diff_text: str) -> bool:
    changed = [
        ln[1:]
        for ln in diff_text.splitlines()
        if (ln.startswith("+") or ln.startswith("-"))
        and not ln.startswith("+++")
        and not ln.startswith("---")
    ]
    if not changed:
        return True
    return all(bool(COMMENT_ONLY_LINE_RE.match(ln)) for ln in changed)


def diff_line_counts(diff_text: str) -> tuple[int, int]:
    added = 0
    removed = 0
    for ln in diff_text.splitlines():
        if ln.startswith("+") and not ln.startswith("+++"):
            added += 1
        elif ln.startswith("-") and not ln.startswith("---"):
            removed += 1
    return added, removed


def extract_anchor_span(
    anchor: dict[str, Any],
    code_path: str,
    blob_sha: str | None,
    blob_bytes: bytes | None,
) -> tuple[int, int] | None:
    loc = anchor.get("locator") or {}
    kind = str(loc.get("kind", ""))
    if kind == "line_range":
        s = loc.get("start")
        e = loc.get("end")
        if isinstance(s, int) and isinstance(e, int):
            return (s, e)
    elif kind == "symbol":
        sym = str(loc.get("name") or loc.get("symbol") or "")
        if sym and blob_sha and blob_bytes is not None:
            return find_symbol_span(code_path, blob_sha, blob_bytes, sym)
    elif kind == "file":
        return (1, 10**9)
    return None


def load_dev_registry(path: Path) -> dict[str, dict[str, set[str]]]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict[str, set[str]]] = {}
    for key in ("ar", "rh"):
        commits: set[str] = set()
        invs: set[str] = set()
        for e in doc.get(key, []):
            sha = str(e.get("commit_sha", ""))
            if sha:
                commits.add(sha)
                commits.add(sha[:12])
        for iid in doc.get(f"{key}_excluded_inv_ids", []) or []:
            invs.add(str(iid))
        for item in doc.get(f"{key}_items", []) or []:
            if item.get("inv_id"):
                invs.add(str(item["inv_id"]))
        out[key] = {"commits": commits, "invs": invs}
    return out


def extract_repo_datasets(
    repo_label: str,
    mem_repo: Path,
    code_repo: Path,
    cutoff_ref: str | None,
    reg_commits: set[str],
    reg_invs: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Extract Task 1 (linked invariants) and Task 2 (covered unexplained hunks) from one repo."""
    cutoff_sha = run_git_text(mem_repo, ["rev-parse", cutoff_ref]).strip() if cutoff_ref else None
    pre_cutoff_commits = set(run_git_text(mem_repo, ["rev-list", cutoff_sha]).splitlines()) if cutoff_sha else set()

    # Index non-merge commits touching knowledge/history/*.json
    log_out = run_git_text(
        mem_repo,
        [
            "log",
            "--no-merges",
            "--format=COMMIT:%H|%P|%aI|%s%n%b%n---ENDMSG---",
            "--name-status",
            "--",
            "knowledge/history/",
        ],
    )
    file_commits: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for blk in log_out.split("COMMIT:")[1:]:
        msg_part, _, rest = blk.partition("---ENDMSG---")
        lines = msg_part.splitlines()
        sha, parents_s, dt, subj = lines[0].split("|", 3)
        body = "\n".join(lines[1:])
        ccs = CODE_COMMIT_RE.findall(body)
        for fl in rest.splitlines():
            fl = fl.strip()
            if not fl or "\t" not in fl:
                continue
            parts = fl.split("\t")
            if len(parts) >= 2 and parts[-1].startswith("knowledge/history/") and parts[-1].endswith(".json"):
                fn = os.path.basename(parts[-1])
                file_commits[fn].append(
                    {
                        "sha": sha,
                        "parents": parents_s.split(),
                        "dt": dt,
                        "subj": subj,
                        "code_commits": ccs,
                        "status": parts[0],
                    }
                )

    hist_dir = mem_repo / "knowledge" / "history"
    all_json_files = sorted(p.name for p in hist_dir.glob("*.json"))

    mem_reader = BatchBlobReader(mem_repo)
    code_reader = BatchBlobReader(code_repo)
    inv_tree_cache: dict[str, dict[str, str]] = {}
    sidecar_cache: dict[tuple[str, str], dict[str, Any] | None] = {}

    def get_inv_map(commit_sha: str | None) -> dict[str, str]:
        if not commit_sha:
            return {}
        if commit_sha in inv_tree_cache:
            return inv_tree_cache[commit_sha]
        out = run_git_text(mem_repo, ["ls-tree", "--name-only", commit_sha, "knowledge/invariants/"])
        mapping: dict[str, str] = {}
        for p in out.splitlines():
            m = INV_ID_RE.search(os.path.basename(p))
            if m:
                mapping[m.group(1)] = p
        inv_tree_cache[commit_sha] = mapping
        return mapping

    def get_sidecar(commit_sha: str | None, code_path: str) -> dict[str, Any] | None:
        if not commit_sha:
            return None
        key = (commit_sha, code_path)
        if key in sidecar_cache:
            return sidecar_cache[key]
        raw = mem_reader.get(f"{commit_sha}:onboarding/{code_path}.json")
        if raw is None:
            sidecar_cache[key] = None
            return None
        try:
            obj = json.loads(raw.decode("utf-8"))
        except Exception:
            obj = None
        sidecar_cache[key] = obj
        return obj

    t1_records: list[dict[str, Any]] = []
    t2_records: list[dict[str, Any]] = []
    stats: Counter[str] = Counter()

    try:
        for fn in all_json_files:
            data = json.loads((hist_dir / fn).read_text(encoding="utf-8"))
            if data.get("schema") != "ar-history/v1" or "crossing" in data:
                continue
            leaf_id = str(data.get("leaf") or fn[:-5])
            clist = file_commits.get(fn, [])
            if not clist:
                continue
            latest_c = clist[0]
            earliest_c = clist[-1]
            latest_sha = latest_c["sha"]
            mem_base = earliest_c["parents"][0] if earliest_c["parents"] else None
            if not mem_base:
                continue

            if cutoff_sha is not None:
                era = "pre_cutoff" if latest_sha in pre_cutoff_commits else "post_cutoff"
            else:
                era = "ood"

            ccs = [c for ci in clist for c in ci["code_commits"]]
            if not ccs:
                stats["skipped_no_code_commit"] += 1
                continue
            code_head = ccs[0]
            if subprocess.run(
                ["git", "-C", str(code_repo), "cat-file", "-e", f"{code_head}^{{commit}}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ).returncode != 0:
                stats["skipped_missing_code_commit"] += 1
                continue
            c_parents = run_git_text(code_repo, ["show", "-s", "--format=%P", code_head]).strip().split()
            code_base = c_parents[0] if c_parents else EMPTY_TREE

            file_patches, hunk_map = parse_leaf_diff(code_repo, code_reader, code_base, code_head)
            if not file_patches:
                stats["skipped_empty_diff"] += 1
                continue

            stats[f"leaves_{era}"] += 1
            commit_clean = not (
                latest_sha in reg_commits
                or latest_sha[:12] in reg_commits
                or code_head in reg_commits
                or code_head[:12] in reg_commits
            )

            base_inv_map = get_inv_map(mem_base)
            head_inv_map = get_inv_map(latest_sha)
            new_inv_ids = set(head_inv_map.keys()) - set(base_inv_map.keys())

            # Collect base sidecars & head sidecars ONLY for changed code files in this leaf!
            base_realizes_by_inv: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
            base_proofs_by_inv: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
            base_realize_ids_by_path: dict[str, set[str]] = defaultdict(set)
            base_covered_paths: set[str] = set()
            base_anchored_hunk_keys: set[tuple[str, int, int]] = set()

            head_new_realizes_by_path: dict[str, list[tuple[str, dict[str, Any], str]]] = defaultdict(list)

            for cpath, patch in file_patches.items():
                base_sc = get_sidecar(mem_base, cpath)
                if isinstance(base_sc, dict):
                    reals = base_sc.get("realizes") or []
                    proofs = base_sc.get("proves") or []
                    if reals:
                        base_covered_paths.add(cpath)
                    for r_ent in reals:
                        iid = str(r_ent.get("invariant", ""))
                        eid = str(r_ent.get("id", ""))
                        if iid:
                            base_realizes_by_inv[iid].append((cpath, r_ent))
                        if eid:
                            base_realize_ids_by_path[cpath].add(eid)
                        span = extract_anchor_span(
                            r_ent.get("anchor") or {}, cpath, patch.get("old_blob"), patch.get("old_bytes")
                        )
                        if span is not None:
                            for h in patch["hunks"]:
                                if hunk_hits_span(h["base"][0], h["base"][1], span):
                                    base_anchored_hunk_keys.add((cpath, h["candidate"][0], h["candidate"][1]))
                    for p_ent in proofs:
                        iid = str(p_ent.get("invariant", ""))
                        if iid:
                            base_proofs_by_inv[iid].append((cpath, p_ent))

                head_sc = get_sidecar(latest_sha, cpath)
                if isinstance(head_sc, dict):
                    for r_ent in head_sc.get("realizes") or []:
                        eid = str(r_ent.get("id", ""))
                        iid = str(r_ent.get("invariant", ""))
                        if not iid:
                            continue
                        if eid and eid in base_realize_ids_by_path[cpath]:
                            continue
                        if iid in new_inv_ids:
                            head_new_realizes_by_path[cpath].append((iid, r_ent, "author"))
                        elif iid in base_inv_map:
                            head_new_realizes_by_path[cpath].append((iid, r_ent, "attach"))

            # ---------- TASK 1: Pre-existing INV-* rows ----------
            # Keep latest row per INV subject in this leaf history file
            inv_rows: dict[str, dict[str, Any]] = {}
            no_inv_hunk_subjects: set[str] = set()
            for row in data.get("rows", []):
                subj = str(row.get("subject", ""))
                disp = str(row.get("disposition", ""))
                if subj.startswith("INV-") and subj in base_inv_map:
                    inv_rows[subj] = row
                elif subj.startswith("hunk:") and disp == "no_invariant":
                    no_inv_hunk_subjects.add(subj)

            for iid, row in sorted(inv_rows.items()):
                disp = str(row.get("disposition", ""))
                if disp in ("new", "introduced"):
                    continue
                inv_raw = mem_reader.get(f"{mem_base}:{base_inv_map[iid]}")
                if inv_raw is None:
                    stats["t1_missing_inv_blob"] += 1
                    continue
                inv_data = json.loads(inv_raw.decode("utf-8"))
                inv_card_text = format_invariant_card(inv_data)

                # Gather scoped hunks across all changed files where this invariant has base anchors
                r_anchors = base_realizes_by_inv.get(iid, [])
                p_anchors = base_proofs_by_inv.get(iid, [])
                anchor_files = sorted({p for p, _ in r_anchors} | {p for p, _ in p_anchors})
                if not anchor_files:
                    stats["t1_no_changed_anchor_file"] += 1
                    continue

                scoped_hunks: list[dict[str, Any]] = []
                symbol_overlap_hits = 0
                for cpath in anchor_files:
                    patch = file_patches.get(cpath)
                    if not patch:
                        continue
                    spans = []
                    for _, ent in [x for x in r_anchors + p_anchors if x[0] == cpath]:
                        sp = extract_anchor_span(
                            ent.get("anchor") or {}, cpath, patch.get("old_blob"), patch.get("old_bytes")
                        )
                        if sp is not None:
                            spans.append(sp)
                    for h in patch["hunks"]:
                        hit = any(hunk_hits_span(h["base"][0], h["base"][1], sp) for sp in spans) if spans else False
                        if hit:
                            symbol_overlap_hits += 1
                        scoped_hunks.append(
                            {
                                "path": cpath,
                                "hit_anchor": hit,
                                "delete_only": bool(h["delete_only"]),
                                "unified3": h["unified3"],
                                "old_count": h["base"][1],
                                "new_count": h["candidate"][1],
                            }
                        )

                # Prefer anchor-hitting hunks when present; else keep all hunks in anchored changed files
                hitting = [h for h in scoped_hunks if h["hit_anchor"]]
                selected_hunks = hitting if hitting else scoped_hunks
                if not selected_hunks:
                    stats["t1_empty_selected_hunks"] += 1
                    continue

                diff_joined = "\n\n".join(h["unified3"] for h in selected_hunks)
                added_l, removed_l = diff_line_counts(diff_joined)
                label = 0 if disp in UNCHANGED_DISPOSITIONS else 1
                effect = str(row.get("effect") or ("none" if label == 0 else disp))
                is_high_sev = bool(label == 1 and (disp in HIGH_SEVERITY_EFFECTS or effect in HIGH_SEVERITY_EFFECTS))

                touched_paths = sorted({h["path"] for h in selected_hunks})
                all_test = all(bool(TEST_PATH_RE.search(p)) for p in touched_paths)
                all_doc = all(bool(DOC_PATH_RE.search(p)) for p in touched_paths)

                t1_records.append(
                    {
                        "id": f"{repo_label}:{leaf_id}:{iid}",
                        "repo": repo_label,
                        "era": era,
                        "leaf_id": leaf_id,
                        "leaf_file": fn,
                        "mem_base": mem_base,
                        "mem_head": latest_sha,
                        "code_base": code_base,
                        "code_head": code_head,
                        "inv_id": iid,
                        "label": label,
                        "disposition": disp,
                        "effect": effect,
                        "is_high_severity": is_high_sev,
                        "commit_clean": commit_clean,
                        "item_clean": bool(commit_clean and iid not in reg_invs),
                        "inv_is_retired": bool(inv_data.get("status") == "retired" or inv_data.get("retired")),
                        "inv_text": inv_card_text,
                        "diff_text": diff_joined,
                        "features": {
                            "n_hunks": len(selected_hunks),
                            "n_total_file_hunks": len(scoped_hunks),
                            "n_files_touched": len(touched_paths),
                            "n_realize_anchors": len(r_anchors),
                            "n_proof_anchors": len(p_anchors),
                            "symbol_overlap_hits": symbol_overlap_hits,
                            "used_hitting_subset": bool(hitting),
                            "lines_added": added_l,
                            "lines_removed": removed_l,
                            "delete_only_all": all(h["delete_only"] for h in selected_hunks),
                            "comment_or_ws_only": is_comment_or_whitespace_only(diff_joined),
                            "all_test_files": all_test,
                            "all_doc_files": all_doc,
                            "any_code_file": not (all_test or all_doc),
                            "inv_is_retired": bool(inv_data.get("status") == "retired" or inv_data.get("retired")),
                            "diff_chars": len(diff_joined),
                            "inv_chars": len(inv_card_text),
                        },
                    }
                )
                stats[f"t1_{era}_total"] += 1
                stats[f"t1_{era}_pos" if label == 1 else f"t1_{era}_neg"] += 1

            # ---------- TASK 2: Covered Unexplained Hunks (Negatives + Author/Attach Positives) ----------
            neg_hunk_keys: set[tuple[str, int, int]] = set()
            for rsubj in sorted(no_inv_hunk_subjects):
                hinfo = hunk_map.get(rsubj)
                if hinfo is None:
                    stats["t2_neg_unmatched_rebase"] += 1
                    continue
                cpath = hinfo["path"]
                base_cov = cpath in base_covered_paths
                key = (cpath, hinfo["candidate"][0], hinfo["candidate"][1])
                neg_hunk_keys.add(key)
                added_l, removed_l = diff_line_counts(hinfo["unified3"])
                t2_records.append(
                    {
                        "id": f"{repo_label}:{leaf_id}:neg:{rsubj}",
                        "repo": repo_label,
                        "era": era,
                        "leaf_id": leaf_id,
                        "leaf_file": fn,
                        "mem_base": mem_base,
                        "mem_head": latest_sha,
                        "code_base": code_base,
                        "code_head": code_head,
                        "row_subject": rsubj,
                        "path": cpath,
                        "base_covered": base_cov,
                        "label": 0,
                        "positive_source": "none",
                        "linked_inv_ids": [],
                        "commit_clean": commit_clean,
                        "item_clean": commit_clean,
                        "diff_text": hinfo["unified3"],
                        "features": {
                            "delete_only": bool(hinfo["delete_only"]),
                            "lines_added": added_l,
                            "lines_removed": removed_l,
                            "comment_or_ws_only": is_comment_or_whitespace_only(hinfo["unified3"]),
                            "is_test_file": bool(TEST_PATH_RE.search(cpath)),
                            "is_doc_file": bool(DOC_PATH_RE.search(cpath)),
                            "file_ext": Path(cpath).suffix.lower() or "<none>",
                            "diff_chars": len(hinfo["unified3"]),
                            "base_covered": base_cov,
                        },
                    }
                )
                stats[f"t2_{era}_neg"] += 1

            # Reconstruct Task 2 positives from BOTH author (new INV-*) AND attach (extended INV-*) realizations!
            pos_hunk_map: dict[tuple[str, int, int], dict[str, Any]] = {}
            for cpath, new_reals in head_new_realizes_by_path.items():
                patch = file_patches.get(cpath)
                if not patch:
                    continue
                if cpath not in base_covered_paths:
                    stats["t2_pos_filtered_uncovered_file"] += len(new_reals)
                    continue
                for iid, r_ent, src_kind in new_reals:
                    span = extract_anchor_span(
                        r_ent.get("anchor") or {}, cpath, patch.get("new_blob"), patch.get("new_bytes")
                    )
                    if span is None:
                        stats["t2_pos_unresolvable_anchor"] += 1
                        continue
                    for h in patch["hunks"]:
                        if not hunk_hits_span(h["candidate"][0], h["candidate"][1], span):
                            continue
                        key = (cpath, h["candidate"][0], h["candidate"][1])
                        if key in base_anchored_hunk_keys:
                            stats["t2_pos_skipped_already_base_anchored"] += 1
                            continue
                        if key in neg_hunk_keys:
                            stats["t2_pos_conflict_with_no_inv"] += 1
                            continue
                        entry = pos_hunk_map.setdefault(
                            key,
                            {
                                "path": cpath,
                                "hunk": h,
                                "sources": set(),
                                "inv_ids": set(),
                            },
                        )
                        entry["sources"].add(src_kind)
                        entry["inv_ids"].add(iid)

            for key, pinfo in sorted(pos_hunk_map.items()):
                cpath = pinfo["path"]
                h = pinfo["hunk"]
                sources = sorted(pinfo["sources"])
                inv_ids = sorted(pinfo["inv_ids"])
                src_label = "+".join(sources)  # "author", "attach", or "attach+author"
                added_l, removed_l = diff_line_counts(h["unified3"])
                t2_records.append(
                    {
                        "id": f"{repo_label}:{leaf_id}:pos:{cpath}:{h['candidate'][0]}:{h['candidate'][1]}",
                        "repo": repo_label,
                        "era": era,
                        "leaf_id": leaf_id,
                        "leaf_file": fn,
                        "mem_base": mem_base,
                        "mem_head": latest_sha,
                        "code_base": code_base,
                        "code_head": code_head,
                        "row_subject": h.get("row_subject", ""),
                        "path": cpath,
                        "base_covered": True,
                        "label": 1,
                        "positive_source": src_label,
                        "linked_inv_ids": inv_ids,
                        "commit_clean": commit_clean,
                        "item_clean": bool(commit_clean and not (set(inv_ids) & reg_invs)),
                        "diff_text": h["unified3"],
                        "features": {
                            "delete_only": bool(h["delete_only"]),
                            "lines_added": added_l,
                            "lines_removed": removed_l,
                            "comment_or_ws_only": is_comment_or_whitespace_only(h["unified3"]),
                            "is_test_file": bool(TEST_PATH_RE.search(cpath)),
                            "is_doc_file": bool(DOC_PATH_RE.search(cpath)),
                            "file_ext": Path(cpath).suffix.lower() or "<none>",
                            "diff_chars": len(h["unified3"]),
                            "base_covered": True,
                        },
                    }
                )
                stats[f"t2_{era}_pos"] += 1
                stats[f"t2_{era}_pos_{src_label}"] += 1
    finally:
        mem_reader.close()
        code_reader.close()

    return t1_records, t2_records, dict(sorted(stats.items()))


def assign_pre_cutoff_leaf_splits(
    t1_pre: list[dict[str, Any]],
    t2_pre: list[dict[str, Any]],
    seed: int = 20261203,
) -> tuple[dict[str, str], dict[str, Any]]:
    """
    Deterministic leaf-grouped split of AR pre-cutoff leaves into `train` / `val` / `cal`.

    Per Plan 002 §3.4 & §4.3 (Opus R2-5): purposefully allocate `cal` to reach
    `K_pos_leaves_cal >= 49` positive T1 leaves (~29–35% of positive T1 leaves) so Split CRC
    at alpha_FN=0.05 has 1-miss finite-sample headroom (`2/50 = 0.040 <= 0.05`), with remaining
    leaves split ~78% `train` / ~22% `val` stratified by T1 positive-leaf status.
    """
    all_leaves = sorted({r["leaf_id"] for r in t1_pre} | {r["leaf_id"] for r in t2_pre})
    t1_pos_leaves = sorted({r["leaf_id"] for r in t1_pre if r["label"] == 1})
    t1_neg_only_leaves = sorted(set(all_leaves) - set(t1_pos_leaves))

    rng = random.Random(seed)
    pos_shuf = list(t1_pos_leaves)
    neg_shuf = list(t1_neg_only_leaves)
    rng.shuffle(pos_shuf)
    rng.shuffle(neg_shuf)

    # Target K_pos_leaves_cal = max(50, round(0.29 * len(pos_shuf))) clamped to <= 40% of pos leaves
    n_pos = len(pos_shuf)
    n_cal_pos = min(max(50, round(0.29 * n_pos)), max(1, int(0.40 * n_pos)))
    rem_pos = n_pos - n_cal_pos
    n_val_pos = max(1, round(0.20 * rem_pos))
    n_train_pos = rem_pos - n_val_pos

    n_neg = len(neg_shuf)
    n_cal_neg = round(n_neg * (n_cal_pos / max(1, n_pos)))
    rem_neg = n_neg - n_cal_neg
    n_val_neg = round(0.20 * rem_neg)
    n_train_neg = rem_neg - n_val_neg

    leaf_split: dict[str, str] = {}
    for lid in pos_shuf[:n_cal_pos]:
        leaf_split[lid] = "cal"
    for lid in pos_shuf[n_cal_pos : n_cal_pos + n_val_pos]:
        leaf_split[lid] = "val"
    for lid in pos_shuf[n_cal_pos + n_val_pos :]:
        leaf_split[lid] = "train"

    for lid in neg_shuf[:n_cal_neg]:
        leaf_split[lid] = "cal"
    for lid in neg_shuf[n_cal_neg : n_cal_neg + n_val_neg]:
        leaf_split[lid] = "val"
    for lid in neg_shuf[n_cal_neg + n_val_neg :]:
        leaf_split[lid] = "train"

    meta = {
        "seed": seed,
        "total_pre_cutoff_leaves": len(all_leaves),
        "t1_positive_leaves_total": n_pos,
        "t1_positive_leaves_by_split": {"train": n_train_pos, "val": n_val_pos, "cal": n_cal_pos},
        "t1_neg_only_leaves_by_split": {"train": n_train_neg, "val": n_val_neg, "cal": n_cal_neg},
        "crc_k_pos_leaves_cal": n_cal_pos,
        "crc_1miss_bound": round(2.0 / (n_cal_pos + 1), 4),
    }
    return leaf_split, meta


def main() -> None:
    ap = argparse.ArgumentParser(description="Build Plan 002 Phase 1 upstream_hunk_v1 dataset.")
    ap.add_argument("--ar-mem", type=Path, default=DEFAULT_AR_MEM)
    ap.add_argument("--ar-code", type=Path, default=DEFAULT_AR_CODE)
    ap.add_argument("--rh-mem", type=Path, default=DEFAULT_RH_MEM)
    ap.add_argument("--rh-code", type=Path, default=DEFAULT_RH_CODE)
    ap.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--seed", type=int, default=20261203)
    args = ap.parse_args()

    reg = load_dev_registry(args.registry)
    print("Extracting AR (pre_cutoff <= efc680322 & post_cutoff > efc680322)...", flush=True)
    ar_t1, ar_t2, ar_stats = extract_repo_datasets(
        "ar", args.ar_mem, args.ar_code, CUTOFF_REF, reg["ar"]["commits"], reg["ar"]["invs"]
    )
    print("Extracting RH (zero-shot OOD)...", flush=True)
    rh_t1, rh_t2, rh_stats = extract_repo_datasets(
        "rh", args.rh_mem, args.rh_code, None, reg["rh"]["commits"], reg["rh"]["invs"]
    )

    # Split AR pre-cutoff vs post-cutoff blind (strictly excluding spent Phase 0 + FEA-L4/L5 + dev_registry commits!)
    t1_pre = [r for r in ar_t1 if r["era"] == "pre_cutoff"]
    t2_pre = [r for r in ar_t2 if r["era"] == "pre_cutoff"]

    t1_post_all = [r for r in ar_t1 if r["era"] == "post_cutoff"]
    t2_post_all = [r for r in ar_t2 if r["era"] == "post_cutoff"]

    t1_post_blind = [
        r for r in t1_post_all if r["leaf_id"] not in EXCLUDED_POST_LEAVES and r["commit_clean"]
    ]
    t2_post_blind = [
        r for r in t2_post_all if r["leaf_id"] not in EXCLUDED_POST_LEAVES and r["commit_clean"]
    ]

    leaf_split, split_meta = assign_pre_cutoff_leaf_splits(t1_pre, t2_pre, seed=args.seed)

    # Fail-closed zero-overlap assertions
    split_sets: dict[str, set[str]] = defaultdict(set)
    for lid, sp in leaf_split.items():
        split_sets[sp].add(lid)
    post_blind_leaves = {r["leaf_id"] for r in t1_post_blind} | {r["leaf_id"] for r in t2_post_blind}
    assert not (split_sets["train"] & split_sets["val"])
    assert not (split_sets["train"] & split_sets["cal"])
    assert not (split_sets["val"] & split_sets["cal"])
    assert not (post_blind_leaves & EXCLUDED_POST_LEAVES), "LEAKAGE: excluded Phase 0 leaf in post_cutoff_blind!"
    assert not (post_blind_leaves & set(leaf_split.keys())), "LEAKAGE: pre-cutoff leaf in post_cutoff_blind!"

    files_written: dict[str, dict[str, Any]] = {}
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    for task_prefix, pre_rows, post_rows, rh_rows in (
        ("t1", t1_pre, t1_post_blind, rh_t1),
        ("t2", t2_pre, t2_post_blind, rh_t2),
    ):
        for sp in ("train", "val", "cal"):
            subset = [r for r in pre_rows if leaf_split[r["leaf_id"]] == sp]
            p = out_dir / f"{task_prefix}_{sp}.jsonl"
            sha = write_jsonl_with_sha(p, subset)
            pos_n = sum(1 for r in subset if r["label"] == 1)
            files_written[p.name] = {
                "sha256": sha,
                "n_rows": len(subset),
                "n_pos": pos_n,
                "n_neg": len(subset) - pos_n,
                "pos_rate": round(pos_n / len(subset), 4) if subset else 0.0,
                "n_leaves": len({r["leaf_id"] for r in subset}),
            }
        for name, subset in ((f"{task_prefix}_post_cutoff_blind.jsonl", post_rows), (f"{task_prefix}_rh_ood.jsonl", rh_rows)):
            p = out_dir / name
            sha = write_jsonl_with_sha(p, subset)
            pos_n = sum(1 for r in subset if r["label"] == 1)
            files_written[p.name] = {
                "sha256": sha,
                "n_rows": len(subset),
                "n_pos": pos_n,
                "n_neg": len(subset) - pos_n,
                "pos_rate": round(pos_n / len(subset), 4) if subset else 0.0,
                "n_leaves": len({r["leaf_id"] for r in subset}),
                "n_item_clean": sum(1 for r in subset if r.get("item_clean")),
            }

    # Build deterministic N=50 blind spot-audit pack for Task 2 reconstruction (Opus C3)
    rng = random.Random(args.seed + 50)
    t2_pre_pos = [r for r in t2_pre if r["label"] == 1]
    t2_pre_neg = [r for r in t2_pre if r["label"] == 0 and not r["features"]["delete_only"]]
    sample_pos = rng.sample(t2_pre_pos, min(25, len(t2_pre_pos)))
    sample_neg = rng.sample(t2_pre_neg, min(25, len(t2_pre_neg)))
    audit_items = sample_pos + sample_neg
    rng.shuffle(audit_items)
    blind_pack = [
        {
            "audit_idx": i + 1,
            "id": r["id"],
            "leaf_id": r["leaf_id"],
            "path": r["path"],
            "diff_text": r["diff_text"],
            "features": r["features"],
        }
        for i, r in enumerate(audit_items)
    ]
    key_pack = [
        {
            "audit_idx": i + 1,
            "id": r["id"],
            "label": r["label"],
            "positive_source": r["positive_source"],
            "linked_inv_ids": r["linked_inv_ids"],
        }
        for i, r in enumerate(audit_items)
    ]
    (out_dir / "t2_reconstruction_audit_50_blind.json").write_text(
        json.dumps(blind_pack, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "t2_reconstruction_audit_50_key.json").write_text(
        json.dumps(key_pack, indent=2) + "\n", encoding="utf-8"
    )

    manifest = {
        "schema": "plan002-upstream-hunk-dataset/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "cutoff_ref": CUTOFF_REF,
        "ar_mem_head": run_git_text(args.ar_mem, ["rev-parse", "HEAD"]).strip(),
        "ar_code_head": run_git_text(args.ar_code, ["rev-parse", "HEAD"]).strip(),
        "rh_mem_head": run_git_text(args.rh_mem, ["rev-parse", "HEAD"]).strip(),
        "rh_code_head": run_git_text(args.rh_code, ["rev-parse", "HEAD"]).strip(),
        "excluded_post_leaves": sorted(EXCLUDED_POST_LEAVES),
        "split_meta": split_meta,
        "ar_extraction_stats": ar_stats,
        "rh_extraction_stats": rh_stats,
        "files": files_written,
        "leakage_checks": {
            "train_val_leaf_overlap": 0,
            "train_cal_leaf_overlap": 0,
            "val_cal_leaf_overlap": 0,
            "post_blind_excluded_leaf_overlap": 0,
            "post_blind_pre_leaf_overlap": 0,
        },
    }
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    (out_dir / "MANIFEST.json").write_bytes(manifest_bytes)
    (out_dir / "MANIFEST.json.sha256").write_text(f"{sha256_bytes(manifest_bytes)}  MANIFEST.json\n", encoding="utf-8")

    print("\n=== datasets/upstream_hunk_v1/ Built Cleanly ===")
    print(f"Pre-cutoff T1 pos leaves: {split_meta['t1_positive_leaves_by_split']} (CRC 1-miss bound: {split_meta['crc_1miss_bound']})")
    for fname, info in files_written.items():
        print(f"  {fname:32s} rows={info['n_rows']:5d} pos={info['n_pos']:4d} ({info['pos_rate']*100:5.1f}%) leaves={info['n_leaves']:3d}")


if __name__ == "__main__":
    main()
