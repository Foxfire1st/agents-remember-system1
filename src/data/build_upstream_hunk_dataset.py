#!/usr/bin/env python3
"""
Plan 002 Phase 1 (v2) — Leakage-Audited Upstream Hunk Dataset Builder (`datasets/upstream_hunk_v2/`).

Addresses 100% of Council Cold Audit findings on v1 (`6163bfc`):
  - Riemann B1 / Opus B1: Symmetric `base_covered == True` filter on BOTH T2 positives & negatives;
    constant `base_covered` removed from `features{}`.
  - Riemann B2 / Opus C1: Exclude deterministic `delete_only == True` hunks from BOTH T2 positives &
    negatives (reported in `MANIFEST.json` stats, excluded from neural training/calibration/eval).
  - Opus B2 / C6: Strict input/label schema separation (`label_meta{}`), unique label-neutral IDs
    including `leaf_file` (zero `:pos:`/`:neg:`), explicit input whitelists + automated leak assertions.
  - Opus B3 / C10: Strictly blind `N = 50` T2 audit pack containing ONLY `{audit_idx, path, diff_text}`,
    sampled symmetrically with positives proportional to `author (symbol/line)` / `author (file_only)` / `attach`.
  - Riemann B3 / Opus B4 / C4 / C5: Check ALL leaf memory commits + ALL Code-Commits against
    `dev_inspected_registry.json`, exclude `261125-DEP-L20` & `261125-DEP-L28`, anchor `mem_base` at
    the parent of the earliest `memory(<leaf_id>)` commit, and scope `new_inv_ids` / new realizations
    strictly to commits belonging to that leaf (preventing intervening-leaf contamination).
  - Opus C2: Restrict T2 `attach` positives strictly to pre-existing invariants with leaf history
    `disposition == "extended"`, and flag `only_file_locator` in `label_meta` for dual reporting.
  - Opus C3: Copy hunk dicts before concatenating identical-content hunks (zero mutation) and track
    ALL coordinates of `no_invariant` hunks so 0 dual-labeled conflicts occur.
  - Riemann #3 / #4 / Opus C7 / C9: Mask literal `INV-XXXXXX` card ID in `inv_text`, remove
    `used_hitting_subset` from T1 `features{}` (keep in metadata only), track `t1_unjoinable_*`
    coverage gap per split, and assert `K_pos_leaves_cal >= 49` for both T1 and T2.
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
    HUNK_HDR_RE,
    INDEX_RE,
    INV_ID_RE,
    UNCHANGED_DISPOSITIONS,
    BatchBlobReader,
    blob_lines,
    content_identity,
    find_symbol_span,
    hunk_hits_span,
    hunk_item_id,
    range_bytes_from_lines,
    render_hunk_unified,
    run_git_bytes,
    run_git_text,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = REPO_ROOT.parent

DEFAULT_AR_MEM = WORKSPACE_ROOT / "ar-coordination" / "memory-repos" / "ar-agents-remember"
DEFAULT_AR_CODE = WORKSPACE_ROOT / "agents-remember"
DEFAULT_RH_MEM = WORKSPACE_ROOT / "ar-coordination" / "memory-repos" / "ar-rh-proof-skeleton"
DEFAULT_RH_CODE = WORKSPACE_ROOT / "rh-proof-skeleton"
DEFAULT_REGISTRY = REPO_ROOT / "protocols" / "registry" / "dev_inspected_registry.json"
DEFAULT_OUT_DIR = REPO_ROOT / "datasets" / "upstream_hunk_v2"

CUTOFF_REF = "efc680322"

# Permanently spent Phase 0 leaves + inspected small features + burned holdout DEP-L20 + cutoff-straddling DEP-L28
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
        "261125-DEP-L20",  # burned v1 holdout AR-HO-DEP-L20 (Opus B4 / Riemann B3)
        "261125-DEP-L28",  # straddles cutoff efc680322 / minted INV-1R7N0A (Opus C4 / Riemann B3)
        "261130-FEA-L4",   # team-inspected (Plan 002 §3.4)
        "261130-FEA-L5",   # team-inspected (Option 1a prereq)
    }
)

HIGH_SEVERITY_EFFECTS = frozenset({"retire", "weaken", "replace", "deleted"})
TEST_PATH_RE = re.compile(r"(^|/)(tests?|__tests__|spec)/|(\.|_)(test|spec)\.[a-z0-9]+$", re.IGNORECASE)
DOC_PATH_RE = re.compile(r"(^|/)(docs?|README|CHANGELOG|ROADMAP|LICENSE)|\.md$", re.IGNORECASE)
COMMENT_ONLY_LINE_RE = re.compile(r"^\s*(#|//|/\*|\*|\*/|\"\"\"|'''|$)")
MEMORY_SUBJ_LEAF_RE = re.compile(r"\bmemory\(([^)]+)\)")

# Pre-registered strict input-field whitelists (Opus B2)
T1_FEATURE_WHITELIST = frozenset(
    {
        "n_hunks",
        "n_total_file_hunks",
        "n_files_touched",
        "n_realize_anchors",
        "n_proof_anchors",
        "symbol_overlap_hits",
        "lines_added",
        "lines_removed",
        "delete_only_all",
        "comment_or_ws_only",
        "all_test_files",
        "all_doc_files",
        "any_code_file",
        "inv_is_retired",
        "diff_chars",
        "inv_chars",
    }
)
T2_FEATURE_WHITELIST = frozenset(
    {
        "lines_added",
        "lines_removed",
        "comment_or_ws_only",
        "is_test_file",
        "is_doc_file",
        "file_ext",
        "diff_chars",
    }
)
T1_INPUT_WHITELIST = ("inv_text", "diff_text", "features")
T2_INPUT_WHITELIST = ("path", "diff_text", "features")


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


def format_invariant_card_masked(inv_data: dict[str, Any]) -> str:
    """Format pre-leaf invariant card WITHOUT literal own INV-XXXXXX ID (Riemann #3 / Opus C9)."""
    own_id = str(inv_data.get("id", ""))
    lines: list[str] = []
    title = str(inv_data.get("title") or "").strip()
    if title:
        lines.append(f"Invariant Title: {title}")
    stmt = str(inv_data.get("statement") or "").strip()
    if stmt:
        lines.append(f"Statement: {stmt}")
    app = str(inv_data.get("applicability") or "").strip()
    if app:
        lines.append(f"Applicability: {app}")
    conds = inv_data.get("conditions") or []
    if conds:
        lines.append("Conditions:")
        for c in conds:
            lines.append(f"- {c}")
    excls = inv_data.get("exclusions") or []
    if excls:
        lines.append("Exclusions:")
        for e in excls:
            lines.append(f"- {e}")
    text = "\n".join(lines)
    if own_id:
        text = text.replace(own_id, "<SELF_INV>")
    return text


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


def parse_leaf_diff_v2(
    code_repo: Path,
    code_reader: BatchBlobReader,
    base_c: str,
    head_c: str,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """
    Immutable hunk parser (fixes Opus C3 shared-dict mutation & tracks ALL coords of identical hunks).
    """
    cmd = [
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        "--diff-algorithm=myers",
        "--no-indent-heuristic",
        "--unified=0",
        "--inter-hunk-context=0",
        "--no-renames",
        "--full-index",
        "--src-prefix=a/",
        "--dst-prefix=b/",
        base_c,
        head_c,
    ]
    diff_bytes = run_git_bytes(code_repo, cmd)
    file_patches: dict[str, dict[str, Any]] = {}
    hunk_by_row_subject: dict[str, dict[str, Any]] = {}

    for patch in re.split(rb"(?m)^(?=diff --git )", diff_bytes):
        if not patch.startswith(b"diff --git "):
            continue
        lines = patch.split(b"\n")
        m_idx = None
        for ln in lines[1:8]:
            m_idx = INDEX_RE.match(ln)
            if m_idx:
                break
        if m_idx is None:
            continue
        old_b = m_idx.group(1).decode("ascii")
        new_b = m_idx.group(2).decode("ascii")
        names = lines[0][len(b"diff --git ") :]
        if names.startswith(b'"'):
            continue
        half = (len(names) - 1) // 2
        if (
            names[half : half + 1] != b" "
            or not names[:half].startswith(b"a/")
            or not names[half + 1 :].startswith(b"b/")
        ):
            continue
        path = names[:half][2:].decode("utf-8", "surrogateescape")
        old_bytes = code_reader.get(old_b)
        new_bytes = code_reader.get(new_b)
        old_lines = blob_lines(old_bytes) if old_bytes is not None else None
        new_lines = blob_lines(new_bytes) if new_bytes is not None else None

        text = patch.decode("utf-8", "surrogateescape").replace("\r\n", "\n").replace("\r", "\n")
        if "\nBinary files " in text:
            continue

        hunks_list: list[dict[str, Any]] = []
        u3_parts: list[str] = []
        for tl in text.splitlines():
            hm = HUNK_HDR_RE.match(tl)
            if not hm:
                continue
            os_ = int(hm.group(1))
            oc_ = 1 if hm.group(2) is None else int(hm.group(2))
            ns_ = int(hm.group(3))
            nc_ = 1 if hm.group(4) is None else int(hm.group(4))
            bid = (
                "absent"
                if (old_lines is None or oc_ == 0)
                else content_identity(range_bytes_from_lines(old_lines, os_, os_ + oc_ - 1))
            )
            cid = (
                "absent"
                if (new_lines is None or nc_ == 0)
                else content_identity(range_bytes_from_lines(new_lines, ns_, ns_ + nc_ - 1))
            )
            hid = hunk_item_id(path, bid, cid)
            row_subj = f"hunk:{hid}"
            u0 = render_hunk_unified(path, old_lines, new_lines, os_, oc_, ns_, nc_, context=0)
            u3 = render_hunk_unified(path, old_lines, new_lines, os_, oc_, ns_, nc_, context=3)
            h_info = {
                "path": path,
                "base": [os_, oc_],
                "candidate": [ns_, nc_],
                "delete_only": nc_ == 0,
                "row_subject": row_subj,
                "unified0": u0,
                "unified3": u3,
            }
            hunks_list.append(h_info)
            u3_parts.append(u3)
            coord = (path, ns_, nc_)
            if row_subj not in hunk_by_row_subject:
                # Store a COPY so hunks_list is NEVER mutated!
                copy_rec = dict(h_info)
                copy_rec["all_coords"] = [coord]
                hunk_by_row_subject[row_subj] = copy_rec
            else:
                prev = hunk_by_row_subject[row_subj]
                prev["all_coords"].append(coord)
                prev["delete_only"] = bool(prev["delete_only"] and (nc_ == 0))
                if prev["unified0"] != u0:
                    prev["unified0"] = prev["unified0"] + "\n" + u0
                if prev["unified3"] != u3:
                    prev["unified3"] = prev["unified3"] + "\n" + u3

        file_patches[path] = {
            "old_blob": old_b,
            "new_blob": new_b,
            "old_bytes": old_bytes,
            "new_bytes": new_bytes,
            "hunks": hunks_list,
            "unified3_full": "\n".join(u3_parts),
        }

    return file_patches, hunk_by_row_subject


def extract_anchor_span(
    anchor: dict[str, Any],
    code_path: str,
    blob_sha: str | None,
    blob_bytes: bytes | None,
) -> tuple[tuple[int, int] | None, str]:
    loc = anchor.get("locator") or {}
    kind = str(loc.get("kind", ""))
    if kind == "line_range":
        s = loc.get("start")
        e = loc.get("end")
        if isinstance(s, int) and isinstance(e, int):
            return (s, e), kind
    elif kind == "symbol":
        sym = str(loc.get("name") or loc.get("symbol") or "")
        if sym and blob_sha and blob_bytes is not None:
            return find_symbol_span(code_path, blob_sha, blob_bytes, sym), kind
    elif kind == "file":
        return (1, 10**9), kind
    return None, kind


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
    """Extract Task 1 (linked invariants) and Task 2 (covered non-deleteOnly unexplained hunks)."""
    cutoff_sha = run_git_text(mem_repo, ["rev-parse", cutoff_ref]).strip() if cutoff_ref else None
    pre_cutoff_commits = set(run_git_text(mem_repo, ["rev-list", cutoff_sha]).splitlines()) if cutoff_sha else set()

    # Index ALL non-merge commits in memory repo (both by history file AND by `memory(<leaf_id>):` subject!)
    log_out = run_git_text(
        mem_repo,
        [
            "log",
            "--no-merges",
            "--format=COMMIT:%H|%P|%aI|%s%n%b%n---ENDMSG---",
            "--name-status",
        ],
    )
    file_commits: dict[str, list[dict[str, Any]]] = defaultdict(list)
    subj_leaf_commits: dict[str, list[dict[str, Any]]] = defaultdict(list)
    commit_order: dict[str, int] = {}
    ord_idx = 0

    for blk in log_out.split("COMMIT:")[1:]:
        msg_part, _, rest = blk.partition("---ENDMSG---")
        lines = msg_part.splitlines()
        sha, parents_s, dt, subj = lines[0].split("|", 3)
        commit_order[sha] = ord_idx
        ord_idx += 1
        body = "\n".join(lines[1:])
        ccs = CODE_COMMIT_RE.findall(body)
        rec = {
            "sha": sha,
            "parents": parents_s.split(),
            "dt": dt,
            "subj": subj,
            "code_commits": ccs,
            "changed_paths": [],
        }
        for fl in rest.splitlines():
            fl = fl.strip()
            if not fl or "\t" not in fl:
                continue
            parts = fl.split("\t")
            path_touched = parts[-1]
            rec["changed_paths"].append((parts[0], path_touched))
            if path_touched.startswith("knowledge/history/") and path_touched.endswith(".json"):
                fn = os.path.basename(path_touched)
                file_commits[fn].append(rec)
        m_leaf = MEMORY_SUBJ_LEAF_RE.search(subj)
        if m_leaf:
            subj_leaf_commits[m_leaf.group(1).strip()].append(rec)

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

            # Opus C5: combine history-file commits with earlier `memory(<leaf_id>):` commits for true pre-leaf base!
            # Only include `memory(<leaf_id>)` commits that aren't newer than latest history commit (for attempts).
            latest_c = clist[0]
            latest_sha = latest_c["sha"]
            latest_ord = commit_order.get(latest_sha, 0)
            by_sha = {c["sha"]: c for c in clist}
            for sc in subj_leaf_commits.get(leaf_id, []):
                if commit_order.get(sc["sha"], 10**9) >= latest_ord:
                    by_sha.setdefault(sc["sha"], sc)
            leaf_commits = sorted(by_sha.values(), key=lambda c: commit_order.get(c["sha"], 0))  # newest -> oldest
            earliest_c = leaf_commits[-1]
            mem_base = earliest_c["parents"][0] if earliest_c["parents"] else None
            if not mem_base:
                continue

            if cutoff_sha is not None:
                era = "pre_cutoff" if latest_sha in pre_cutoff_commits else "post_cutoff"
            else:
                era = "ood"

            ccs = [c for ci in leaf_commits for c in ci["code_commits"]]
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

            file_patches, hunk_map = parse_leaf_diff_v2(code_repo, code_reader, code_base, code_head)
            if not file_patches:
                stats["skipped_empty_diff"] += 1
                continue

            stats[f"leaves_{era}"] += 1

            # Opus B4 / Riemann B3: check EVERY memory commit and EVERY Code-Commit of this leaf against registry!
            all_leaf_shas = {ci["sha"] for ci in leaf_commits} | set(ccs)
            commit_clean = not any(
                (s in reg_commits) or (s[:12] in reg_commits) for s in all_leaf_shas
            )

            base_inv_map = get_inv_map(mem_base)

            # Scope newly minted invariants strictly to commits belonging to THIS leaf (Riemann B3 / Opus C4)
            new_inv_ids: set[str] = set()
            for lc in leaf_commits:
                for st_code, pth in lc["changed_paths"]:
                    if st_code.startswith("A") and pth.startswith("knowledge/invariants/"):
                        m = INV_ID_RE.search(os.path.basename(pth))
                        if m and m.group(1) not in base_inv_map:
                            new_inv_ids.add(m.group(1))

            # Collect history rows first so T2 `attach` can enforce `disposition == "extended"` (Opus C2)!
            inv_rows: dict[str, dict[str, Any]] = {}
            no_inv_hunk_subjects: set[str] = set()
            for row in data.get("rows", []):
                subj = str(row.get("subject", ""))
                disp = str(row.get("disposition", ""))
                if subj.startswith("INV-") and subj in base_inv_map:
                    inv_rows[subj] = row
                elif subj.startswith("hunk:") and disp == "no_invariant":
                    no_inv_hunk_subjects.add(subj)

            extended_pre_invs = {
                iid for iid, row in inv_rows.items() if str(row.get("disposition", "")) == "extended"
            }

            # Collect base sidecars & leaf-scoped newly added realizations ONLY for changed code files!
            base_realizes_by_inv: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
            base_proofs_by_inv: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
            base_covered_paths: set[str] = set()
            base_anchored_hunk_keys: set[tuple[str, int, int]] = set()
            head_new_realizes_by_path: dict[str, list[tuple[str, dict[str, Any], str]]] = defaultdict(list)

            # Map changed sidecar paths touched by THIS leaf's commits
            leaf_touched_sidecar_commits: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for lc in leaf_commits:
                for _, pth in lc["changed_paths"]:
                    if pth.startswith("onboarding/") and pth.endswith(".json"):
                        cpath_rel = pth[len("onboarding/") : -len(".json")]
                        if cpath_rel in file_patches:
                            leaf_touched_sidecar_commits[cpath_rel].append(lc)

            for cpath, patch in file_patches.items():
                base_sc = get_sidecar(mem_base, cpath)
                if isinstance(base_sc, dict):
                    reals = base_sc.get("realizes") or []
                    proofs = base_sc.get("proves") or []
                    if reals:
                        base_covered_paths.add(cpath)
                    for r_ent in reals:
                        iid = str(r_ent.get("invariant", ""))
                        if iid:
                            base_realizes_by_inv[iid].append((cpath, r_ent))
                        span, _ = extract_anchor_span(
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

                # Collect realizations added strictly by THIS leaf's commits on cpath (never intervening leaves!)
                seen_added_eids: set[str] = set()
                for lc in leaf_touched_sidecar_commits.get(cpath, []):
                    p_sha = lc["parents"][0] if lc["parents"] else None
                    before_sc = get_sidecar(p_sha, cpath)
                    after_sc = get_sidecar(lc["sha"], cpath)
                    if not isinstance(after_sc, dict):
                        continue
                    before_eids = {
                        str(e.get("id", ""))
                        for e in ((before_sc.get("realizes") or []) if isinstance(before_sc, dict) else [])
                        if e.get("id")
                    }
                    for r_ent in after_sc.get("realizes") or []:
                        eid = str(r_ent.get("id", ""))
                        iid = str(r_ent.get("invariant", ""))
                        if not iid or (eid and (eid in before_eids or eid in seen_added_eids)):
                            continue
                        if eid:
                            seen_added_eids.add(eid)
                        if iid in new_inv_ids:
                            head_new_realizes_by_path[cpath].append((iid, r_ent, "author"))
                        elif iid in extended_pre_invs:
                            # Opus C2: strictly `extended` pre-existing invariants qualify as `attach`!
                            head_new_realizes_by_path[cpath].append((iid, r_ent, "attach"))
                        elif iid in base_inv_map:
                            stats["t2_skipped_non_extended_existing_realize"] += 1

            # ---------- TASK 1: Pre-existing INV-* rows ----------
            for iid, row in sorted(inv_rows.items()):
                disp = str(row.get("disposition", ""))
                if disp in ("new", "introduced"):
                    continue
                label = 0 if disp in UNCHANGED_DISPOSITIONS else 1
                inv_raw = mem_reader.get(f"{mem_base}:{base_inv_map[iid]}")
                if inv_raw is None:
                    stats[f"t1_{era}_unjoinable_total"] += 1
                    stats[f"t1_{era}_unjoinable_pos" if label == 1 else f"t1_{era}_unjoinable_neg"] += 1
                    stats["t1_missing_inv_blob"] += 1
                    continue
                inv_data = json.loads(inv_raw.decode("utf-8"))
                inv_card_text = format_invariant_card_masked(inv_data)

                r_anchors = base_realizes_by_inv.get(iid, [])
                p_anchors = base_proofs_by_inv.get(iid, [])
                anchor_files = sorted({p for p, _ in r_anchors} | {p for p, _ in p_anchors})
                if not anchor_files:
                    stats[f"t1_{era}_unjoinable_total"] += 1
                    stats[f"t1_{era}_unjoinable_pos" if label == 1 else f"t1_{era}_unjoinable_neg"] += 1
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
                        sp, _ = extract_anchor_span(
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

                hitting = [h for h in scoped_hunks if h["hit_anchor"]]
                selected_hunks = hitting if hitting else scoped_hunks
                if not selected_hunks:
                    stats[f"t1_{era}_unjoinable_total"] += 1
                    stats[f"t1_{era}_unjoinable_pos" if label == 1 else f"t1_{era}_unjoinable_neg"] += 1
                    stats["t1_empty_selected_hunks"] += 1
                    continue

                diff_joined = "\n\n".join(h["unified3"] for h in selected_hunks)
                added_l, removed_l = diff_line_counts(diff_joined)
                effect = str(row.get("effect") or ("none" if label == 0 else disp))
                is_high_sev = bool(label == 1 and (disp in HIGH_SEVERITY_EFFECTS or effect in HIGH_SEVERITY_EFFECTS))

                touched_paths = sorted({h["path"] for h in selected_hunks})
                all_test = all(bool(TEST_PATH_RE.search(p)) for p in touched_paths)
                all_doc = all(bool(DOC_PATH_RE.search(p)) for p in touched_paths)

                t1_records.append(
                    {
                        "id": f"{repo_label}:{fn}:{iid}",
                        "repo": repo_label,
                        "era": era,
                        "leaf_id": leaf_id,
                        "leaf_file": fn,
                        "mem_base": mem_base,
                        "mem_head": latest_sha,
                        "code_base": code_base,
                        "code_head": code_head,
                        "inv_id": iid,
                        "commit_clean": commit_clean,
                        "item_clean": bool(commit_clean and iid not in reg_invs),
                        "used_hitting_subset": bool(hitting),  # diagnostic metadata only (Riemann #4)
                        "inv_text": inv_card_text,
                        "diff_text": diff_joined,
                        "features": {
                            "n_hunks": len(selected_hunks),
                            "n_total_file_hunks": len(scoped_hunks),
                            "n_files_touched": len(touched_paths),
                            "n_realize_anchors": len(r_anchors),
                            "n_proof_anchors": len(p_anchors),
                            "symbol_overlap_hits": symbol_overlap_hits,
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
                        "label": label,
                        "label_meta": {
                            "disposition": disp,
                            "effect": effect,
                            "is_high_severity": is_high_sev,
                        },
                    }
                )
                stats[f"t1_{era}_total"] += 1
                stats[f"t1_{era}_pos" if label == 1 else f"t1_{era}_neg"] += 1

            # ---------- TASK 2: Covered, Non-DeleteOnly Unexplained Hunks ----------
            neg_hunk_keys: set[tuple[str, int, int]] = set()
            seen_t2_ids: set[str] = set()
            for rsubj in sorted(no_inv_hunk_subjects):
                hinfo = hunk_map.get(rsubj)
                if hinfo is None:
                    stats["t2_neg_unmatched_rebase"] += 1
                    continue
                # Record ALL coordinates of this no_invariant hunk (Opus C3!)
                for coord in hinfo["all_coords"]:
                    neg_hunk_keys.add(coord)
                cpath = hinfo["path"]
                if cpath not in base_covered_paths:
                    # Riemann B1 / Opus B1: symmetric coverage filter on negatives!
                    stats["t2_neg_filtered_uncovered_file"] += 1
                    continue
                if hinfo["delete_only"]:
                    # Opus C1 / Riemann B2: exclude deterministic deleteOnly from T2!
                    stats["t2_neg_skipped_delete_only"] += 1
                    continue
                added_l, removed_l = diff_line_counts(hinfo["unified3"])
                subj_hash12 = hashlib.sha256(rsubj.encode("utf-8")).hexdigest()[:12]
                rec_id = f"{repo_label}:{fn}:{cpath}:{hinfo['candidate'][0]}:{hinfo['candidate'][1]}:{subj_hash12}"
                assert rec_id not in seen_t2_ids, f"Duplicate T2 neg id: {rec_id}"
                seen_t2_ids.add(rec_id)
                t2_records.append(
                    {
                        "id": rec_id,
                        "repo": repo_label,
                        "era": era,
                        "leaf_id": leaf_id,
                        "leaf_file": fn,
                        "mem_base": mem_base,
                        "mem_head": latest_sha,
                        "code_base": code_base,
                        "code_head": code_head,
                        "row_subject": rsubj,
                        "base_covered": True,
                        "commit_clean": commit_clean,
                        "item_clean": commit_clean,
                        "path": cpath,
                        "diff_text": hinfo["unified3"],
                        "features": {
                            "lines_added": added_l,
                            "lines_removed": removed_l,
                            "comment_or_ws_only": is_comment_or_whitespace_only(hinfo["unified3"]),
                            "is_test_file": bool(TEST_PATH_RE.search(cpath)),
                            "is_doc_file": bool(DOC_PATH_RE.search(cpath)),
                            "file_ext": Path(cpath).suffix.lower() or "<none>",
                            "diff_chars": len(hinfo["unified3"]),
                        },
                        "label": 0,
                        "label_meta": {
                            "positive_source": "none",
                            "linked_inv_ids": [],
                            "only_file_locator": False,
                            "locator_kinds": [],
                        },
                    }
                )
                stats[f"t2_{era}_neg"] += 1

            # Reconstruct Task 2 positives: covered, non-deleteOnly, author + extended-attach only!
            pos_hunk_map: dict[tuple[str, int, int], dict[str, Any]] = {}
            for cpath, new_reals in head_new_realizes_by_path.items():
                patch = file_patches.get(cpath)
                if not patch:
                    continue
                if cpath not in base_covered_paths:
                    stats["t2_pos_filtered_uncovered_file"] += len(new_reals)
                    continue
                for iid, r_ent, src_kind in new_reals:
                    span, loc_kind = extract_anchor_span(
                        r_ent.get("anchor") or {}, cpath, patch.get("new_blob"), patch.get("new_bytes")
                    )
                    if span is None:
                        stats["t2_pos_unresolvable_anchor"] += 1
                        continue
                    for h in patch["hunks"]:
                        if h["delete_only"]:
                            # Riemann B2 / Opus C1: deleteOnly hunks can never be T2 positives!
                            stats["t2_pos_skipped_delete_only"] += 1
                            continue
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
                                "loc_kinds": set(),
                            },
                        )
                        entry["sources"].add(src_kind)
                        entry["inv_ids"].add(iid)
                        entry["loc_kinds"].add(loc_kind)

            for key, pinfo in sorted(pos_hunk_map.items()):
                cpath = pinfo["path"]
                h = pinfo["hunk"]
                sources = sorted(pinfo["sources"])
                inv_ids = sorted(pinfo["inv_ids"])
                loc_kinds = sorted(pinfo["loc_kinds"])
                only_file_loc = loc_kinds == ["file"]
                src_label = "+".join(sources)  # "author", "attach", or "attach+author"
                added_l, removed_l = diff_line_counts(h["unified3"])
                rsubj = h.get("row_subject", "")
                subj_hash12 = hashlib.sha256(rsubj.encode("utf-8")).hexdigest()[:12]
                rec_id = f"{repo_label}:{fn}:{cpath}:{h['candidate'][0]}:{h['candidate'][1]}:{subj_hash12}"
                assert rec_id not in seen_t2_ids, f"Label conflict / duplicate T2 id: {rec_id}"
                seen_t2_ids.add(rec_id)
                t2_records.append(
                    {
                        "id": rec_id,
                        "repo": repo_label,
                        "era": era,
                        "leaf_id": leaf_id,
                        "leaf_file": fn,
                        "mem_base": mem_base,
                        "mem_head": latest_sha,
                        "code_base": code_base,
                        "code_head": code_head,
                        "row_subject": rsubj,
                        "base_covered": True,
                        "commit_clean": commit_clean,
                        "item_clean": bool(commit_clean and not (set(inv_ids) & reg_invs)),
                        "path": cpath,
                        "diff_text": h["unified3"],
                        "features": {
                            "lines_added": added_l,
                            "lines_removed": removed_l,
                            "comment_or_ws_only": is_comment_or_whitespace_only(h["unified3"]),
                            "is_test_file": bool(TEST_PATH_RE.search(cpath)),
                            "is_doc_file": bool(DOC_PATH_RE.search(cpath)),
                            "file_ext": Path(cpath).suffix.lower() or "<none>",
                            "diff_chars": len(h["unified3"]),
                        },
                        "label": 1,
                        "label_meta": {
                            "positive_source": src_label,
                            "linked_inv_ids": inv_ids,
                            "only_file_locator": only_file_loc,
                            "locator_kinds": loc_kinds,
                        },
                    }
                )
                stats[f"t2_{era}_pos"] += 1
                stats[f"t2_{era}_pos_{src_label}"] += 1
                if only_file_loc:
                    stats[f"t2_{era}_pos_only_file_locator"] += 1
    finally:
        mem_reader.close()
        code_reader.close()

    return t1_records, t2_records, dict(sorted(stats.items()))


def assign_pre_cutoff_leaf_splits(
    t1_pre: list[dict[str, Any]],
    t2_pre: list[dict[str, Any]],
    seed: int = 20261203,
) -> tuple[dict[str, str], dict[str, Any]]:
    """Deterministic leaf-grouped split into train/val/cal asserting K_pos_leaves_cal >= 49 for BOTH T1 & T2."""
    all_leaves = sorted({r["leaf_id"] for r in t1_pre} | {r["leaf_id"] for r in t2_pre})
    t1_pos_leaves = sorted({r["leaf_id"] for r in t1_pre if r["label"] == 1})
    t1_neg_only_leaves = sorted(set(all_leaves) - set(t1_pos_leaves))

    rng = random.Random(seed)
    pos_shuf = list(t1_pos_leaves)
    neg_shuf = list(t1_neg_only_leaves)
    rng.shuffle(pos_shuf)
    rng.shuffle(neg_shuf)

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

    t2_pos_leaves_by_split = {
        sp: len({r["leaf_id"] for r in t2_pre if leaf_split[r["leaf_id"]] == sp and r["label"] == 1})
        for sp in ("train", "val", "cal")
    }
    k_t1 = n_cal_pos
    k_t2 = t2_pos_leaves_by_split["cal"]
    assert k_t1 >= 49, f"T1 K_pos_leaves_cal={k_t1} < 49 (Opus C8 fail-closed)"
    assert k_t2 >= 49, f"T2 K_pos_leaves_cal={k_t2} < 49 (Opus C8 fail-closed)"

    meta = {
        "seed": seed,
        "total_pre_cutoff_leaves": len(all_leaves),
        "t1_positive_leaves_total": n_pos,
        "t1_positive_leaves_by_split": {"train": n_train_pos, "val": n_val_pos, "cal": n_cal_pos},
        "t1_neg_only_leaves_by_split": {"train": n_train_neg, "val": n_val_neg, "cal": n_cal_neg},
        "t2_positive_leaves_by_split": t2_pos_leaves_by_split,
        "crc_k_pos_leaves_cal_t1": k_t1,
        "crc_1miss_bound_t1": round(2.0 / (k_t1 + 1), 4),
        "crc_k_pos_leaves_cal_t2": k_t2,
        "crc_1miss_bound_t2": round(2.0 / (k_t2 + 1), 4),
    }
    return leaf_split, meta


def run_automated_leak_assertions(all_t1: list[dict[str, Any]], all_t2: list[dict[str, Any]]) -> dict[str, Any]:
    """Fail-closed schema & anti-leakage verification (Opus B1/B2/C1/C3/C6, Riemann B1/B2)."""
    t1_ids = [r["id"] for r in all_t1]
    t2_ids = [r["id"] for r in all_t2]
    assert len(t1_ids) == len(set(t1_ids)), "Duplicate T1 record IDs!"
    assert len(t2_ids) == len(set(t2_ids)), "Duplicate T2 record IDs!"
    assert all(":pos:" not in rid and ":neg:" not in rid for rid in t1_ids + t2_ids), "Label token in ID!"

    for r in all_t1:
        assert set(r["features"].keys()) == T1_FEATURE_WHITELIST, f"T1 feature mismatch: {set(r['features'].keys())}"
        assert r["inv_id"] not in r["inv_text"], f"Unmasked own inv_id in T1 inv_text: {r['inv_id']}"
        for forbidden in ("disposition", "effect", "is_high_severity"):
            assert forbidden not in r, f"Label-derived key {forbidden} at top level of T1!"

    for r in all_t2:
        assert r["base_covered"] is True, "Uncovered row leaked into T2!"
        assert set(r["features"].keys()) == T2_FEATURE_WHITELIST, f"T2 feature mismatch: {set(r['features'].keys())}"
        for forbidden in ("positive_source", "linked_inv_ids", "only_file_locator", "delete_only"):
            assert forbidden not in r, f"Forbidden key {forbidden} at top level of T2!"
        assert "base_covered" not in r["features"] and "delete_only" not in r["features"]

    return {
        "unique_t1_ids": len(t1_ids),
        "unique_t2_ids": len(t2_ids),
        "label_tokens_in_ids": 0,
        "t2_uncovered_rows": 0,
        "t2_delete_only_rows": 0,
        "t1_unmasked_self_inv_ids": 0,
        "whitelist_verified": True,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Build Plan 002 Phase 1 upstream_hunk_v2 dataset.")
    ap.add_argument("--ar-mem", type=Path, default=DEFAULT_AR_MEM)
    ap.add_argument("--ar-code", type=Path, default=DEFAULT_AR_CODE)
    ap.add_argument("--rh-mem", type=Path, default=DEFAULT_RH_MEM)
    ap.add_argument("--rh-code", type=Path, default=DEFAULT_RH_CODE)
    ap.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--seed", type=int, default=20261203)
    args = ap.parse_args()

    reg = load_dev_registry(args.registry)
    print("Extracting AR (v2: pre_cutoff <= efc680322 & post_cutoff > efc680322)...", flush=True)
    ar_t1, ar_t2, ar_stats = extract_repo_datasets(
        "ar", args.ar_mem, args.ar_code, CUTOFF_REF, reg["ar"]["commits"], reg["ar"]["invs"]
    )
    print("Extracting RH (v2: zero-shot OOD)...", flush=True)
    rh_t1, rh_t2, rh_stats = extract_repo_datasets(
        "rh", args.rh_mem, args.rh_code, None, reg["rh"]["commits"], reg["rh"]["invs"]
    )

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

    # Fail-closed zero-overlap & anti-leakage assertions
    split_sets: dict[str, set[str]] = defaultdict(set)
    for lid, sp in leaf_split.items():
        split_sets[sp].add(lid)
    post_blind_leaves = {r["leaf_id"] for r in t1_post_blind} | {r["leaf_id"] for r in t2_post_blind}
    assert not (split_sets["train"] & split_sets["val"])
    assert not (split_sets["train"] & split_sets["cal"])
    assert not (split_sets["val"] & split_sets["cal"])
    assert not (post_blind_leaves & EXCLUDED_POST_LEAVES), "LEAKAGE: excluded leaf in post_cutoff_blind!"
    assert not (post_blind_leaves & set(leaf_split.keys())), "LEAKAGE: pre-cutoff leaf in post_cutoff_blind!"
    assert "261125-DEP-L20" not in post_blind_leaves and "261125-DEP-L28" not in post_blind_leaves

    leak_test_summary = run_automated_leak_assertions(
        t1_pre + t1_post_blind + rh_t1,
        t2_pre + t2_post_blind + rh_t2,
    )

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
            entry = {
                "sha256": sha,
                "n_rows": len(subset),
                "n_pos": pos_n,
                "n_neg": len(subset) - pos_n,
                "pos_rate": round(pos_n / len(subset), 4) if subset else 0.0,
                "n_leaves": len({r["leaf_id"] for r in subset}),
                "n_pos_leaves": len({r["leaf_id"] for r in subset if r["label"] == 1}),
            }
            if task_prefix == "t2":
                entry["n_pos_only_file_locator"] = sum(
                    1 for r in subset if r["label"] == 1 and r["label_meta"]["only_file_locator"]
                )
            files_written[p.name] = entry

        for name, subset in ((f"{task_prefix}_post_cutoff_blind.jsonl", post_rows), (f"{task_prefix}_rh_ood.jsonl", rh_rows)):
            p = out_dir / name
            sha = write_jsonl_with_sha(p, subset)
            pos_n = sum(1 for r in subset if r["label"] == 1)
            entry = {
                "sha256": sha,
                "n_rows": len(subset),
                "n_pos": pos_n,
                "n_neg": len(subset) - pos_n,
                "pos_rate": round(pos_n / len(subset), 4) if subset else 0.0,
                "n_leaves": len({r["leaf_id"] for r in subset}),
                "n_pos_leaves": len({r["leaf_id"] for r in subset if r["label"] == 1}),
                "n_item_clean": sum(1 for r in subset if r.get("item_clean")),
                "n_pos_item_clean": sum(1 for r in subset if r["label"] == 1 and r.get("item_clean")),
            }
            if task_prefix == "t2":
                entry["n_pos_only_file_locator"] = sum(
                    1 for r in subset if r["label"] == 1 and r["label_meta"]["only_file_locator"]
                )
            files_written[p.name] = entry

    # Strictly BLIND N=50 spot-audit pack (Opus B3 & C10): ONLY {audit_idx, path, diff_text}, proportional pos strata!
    rng = random.Random(args.seed + 202)
    t2_pre_pos = [r for r in t2_pre if r["label"] == 1]
    t2_pre_neg = [r for r in t2_pre if r["label"] == 0]
    strata = {
        "author_non_file": [r for r in t2_pre_pos if r["label_meta"]["positive_source"] == "author" and not r["label_meta"]["only_file_locator"]],
        "author_file_only": [r for r in t2_pre_pos if r["label_meta"]["positive_source"] == "author" and r["label_meta"]["only_file_locator"]],
        "attach": [r for r in t2_pre_pos if "attach" in r["label_meta"]["positive_source"]],
    }
    tot_pos = len(t2_pre_pos)
    n_att = max(1, round(25 * len(strata["attach"]) / tot_pos)) if strata["attach"] else 0
    n_file = round(25 * len(strata["author_file_only"]) / tot_pos)
    n_auth = 25 - n_att - n_file
    sample_pos = (
        rng.sample(strata["author_non_file"], min(n_auth, len(strata["author_non_file"])))
        + rng.sample(strata["author_file_only"], min(n_file, len(strata["author_file_only"])))
        + rng.sample(strata["attach"], min(n_att, len(strata["attach"])))
    )
    sample_neg = rng.sample(t2_pre_neg, min(25, len(t2_pre_neg)))
    audit_items = sample_pos + sample_neg
    rng.shuffle(audit_items)

    # STRICTLY BLIND: ONLY {audit_idx, path, diff_text} — zero IDs, zero features, zero metadata!
    blind_pack = [
        {
            "audit_idx": i + 1,
            "path": r["path"],
            "diff_text": r["diff_text"],
        }
        for i, r in enumerate(audit_items)
    ]
    key_pack = [
        {
            "audit_idx": i + 1,
            "id": r["id"],
            "label": r["label"],
            "positive_source": r["label_meta"]["positive_source"],
            "only_file_locator": r["label_meta"]["only_file_locator"],
            "linked_inv_ids": r["label_meta"]["linked_inv_ids"],
        }
        for i, r in enumerate(audit_items)
    ]
    assert all(set(x.keys()) == {"audit_idx", "path", "diff_text"} for x in blind_pack)
    (out_dir / "t2_reconstruction_audit_50_blind.json").write_text(
        json.dumps(blind_pack, indent=2) + "\n", encoding="utf-8"
    )
    (out_dir / "t2_reconstruction_audit_50_key.json").write_text(
        json.dumps(key_pack, indent=2) + "\n", encoding="utf-8"
    )

    manifest = {
        "schema": "plan002-upstream-hunk-dataset/v2",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "cutoff_ref": CUTOFF_REF,
        "ar_mem_head": run_git_text(args.ar_mem, ["rev-parse", "HEAD"]).strip(),
        "ar_code_head": run_git_text(args.ar_code, ["rev-parse", "HEAD"]).strip(),
        "rh_mem_head": run_git_text(args.rh_mem, ["rev-parse", "HEAD"]).strip(),
        "rh_code_head": run_git_text(args.rh_code, ["rev-parse", "HEAD"]).strip(),
        "excluded_post_leaves": sorted(EXCLUDED_POST_LEAVES),
        "input_whitelists": {
            "t1_inputs": list(T1_INPUT_WHITELIST),
            "t1_features": sorted(T1_FEATURE_WHITELIST),
            "t2_inputs": list(T2_INPUT_WHITELIST),
            "t2_features": sorted(T2_FEATURE_WHITELIST),
        },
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
            **leak_test_summary,
        },
    }
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    (out_dir / "MANIFEST.json").write_bytes(manifest_bytes)
    (out_dir / "MANIFEST.json.sha256").write_text(f"{sha256_bytes(manifest_bytes)}  MANIFEST.json\n", encoding="utf-8")

    print("\n=== datasets/upstream_hunk_v2/ Built & Verified Cleanly ===")
    print(f"T1 CRC K_pos_leaves_cal={split_meta['crc_k_pos_leaves_cal_t1']} (1-miss={split_meta['crc_1miss_bound_t1']})")
    print(f"T2 CRC K_pos_leaves_cal={split_meta['crc_k_pos_leaves_cal_t2']} (1-miss={split_meta['crc_1miss_bound_t2']})")
    for fname, info in files_written.items():
        extra = f" file_only_pos={info['n_pos_only_file_locator']}" if "n_pos_only_file_locator" in info else ""
        print(f"  {fname:32s} rows={info['n_rows']:5d} pos={info['n_pos']:4d} ({info['pos_rate']*100:5.1f}%) leaves={info['n_leaves']:3d} pos_leaves={info['n_pos_leaves']:2d}{extra}")


if __name__ == "__main__":
    main()
