#!/usr/bin/env python3
"""
Plan 001 Phase 1.1 — Historical File-Lookup Recall Ceiling (`src/eval/measure_impact_ceiling.py`).

Zero-LLM, 100% read-only audit of EVERY historical update, supersede, merge, and duplicate
event across `ar-agents-remember` (reporting pre-cutoff `<= efc680322`, post-cutoff, and
full history separately) and `ar-rh-proof-skeleton`.

For every cross-commit event whose ground-truth target invariant existed LIVE in the parent
memory snapshot `P`, evaluates exact recall and miss rate (the upper bound on recall that
System 1 semantic retrieval can add over deterministic file-scoped lookup) under:
  (a) `impact(files)` uncapped (`max_invs=None`)
  (b) `impact(files)` top-12 (`max_invs=12`)
  (c) `FTS5 search` alone (`top_k=8`)
  (d) `impact(files) + FTS5 search` (full `ProductBaselineIndex.query`: uncapped `impact` U top-8 `FTS5`)
  (e) `impact(files, top-12) + FTS5 search` (top-12 `impact` U top-8 `FTS5`)

Evaluated under TWO transparent touched-file extraction scopes:
  1. `item_files` (per-invariant post-commit anchored code files from `onboarding/**/*.json`
     `realizes`/`proves`, matching `src/eval/freeze_holdouts.py` and `prepare_stage2_pack.py`).
  2. `leaf_files` (leaf/commit-level touched code files from commit `C`'s `knowledge/history/*.json`
     rows — `onboarding:`/`file:` subjects + `covers[].before/after.path` + `sources[].path` —
     falling back to commit `C`'s `onboarding/**/*.json` sidecar diff paths when history-row
     paths are absent).

Intra-leaf / squashed-PR supersedes and duplicates (where both records were added in the
same squashed commit and the target did not yet exist in parent `P`) are inventoried and
analyzed separately (never falsely scored as parent-snapshot misses). Non-supersede,
non-duplicate obsolete-code retirements (`live -> retired`) are also measured in a separate
supplementary stratum.

Outputs (100% programmatically generated):
  - `reports/phase1/impact_recall_ceiling.json`
  - `reports/phase1/impact_recall_ceiling.md`
"""

from __future__ import annotations

import collections
import datetime
import difflib
import json
import os
import re
import sqlite3
import statistics
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
AR_COORD_ROOT = Path(__file__).resolve().parents[3] / "ar-coordination"
AR_REPO = AR_COORD_ROOT / "memory-repos" / "ar-agents-remember"
RH_REPO = AR_COORD_ROOT / "memory-repos" / "ar-rh-proof-skeleton"
AR_CUTOFF_SHA = "efc680322"

OUT_DIR = PROJECT_ROOT / "reports" / "phase1"
OUT_JSON = OUT_DIR / "impact_recall_ceiling.json"
OUT_MD = OUT_DIR / "impact_recall_ceiling.md"

sys.path.insert(0, str(PROJECT_ROOT / "src" / "eval"))
import product_baseline as pb  # noqa: E402

INV_RE = re.compile(r"INV-[A-Z0-9]{6,10}")
FAM_RE = re.compile(r"FAM-[A-Z0-9]{6,10}")
ZERO_SHA = "0" * 40


def norm_text(s: str | None) -> str:
    return " ".join((s or "").split())


def word_overlap_ratio(a: str, b: str) -> float:
    wa = [w.lower() for w in (a or "").split()]
    wb = [w.lower() for w in (b or "").split()]
    if not wa and not wb:
        return 1.0
    return round(difflib.SequenceMatcher(None, wa, wb, autojunk=False).ratio(), 4)


def run_git(repo: Path, args: list[str]) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True)


class GitBlobCache:
    """Read-only git blob JSON cache backed by batched `git cat-file --batch`."""

    def __init__(self, repo: Path) -> None:
        self.repo = repo
        self.cache: dict[str, dict[str, Any] | None] = {}
        self.batch_calls = 0
        self.blobs_fetched = 0

    def prefetch(self, shas: list[str] | set[str]) -> None:
        missing = sorted({s for s in shas if s and s != ZERO_SHA and s not in self.cache})
        if not missing:
            return
        self.batch_calls += 1
        self.blobs_fetched += len(missing)
        res = subprocess.run(
            ["git", "-C", str(self.repo), "cat-file", "--batch"],
            input=("\n".join(missing) + "\n").encode("utf-8"),
            capture_output=True,
            check=True,
        )
        data = res.stdout
        pos = 0
        n = len(data)
        while pos < n:
            nl = data.find(b"\n", pos)
            if nl == -1:
                break
            hdr = data[pos:nl].decode("utf-8", errors="replace").strip()
            pos = nl + 1
            parts = hdr.split()
            if len(parts) >= 3 and parts[1] == "blob":
                sha = parts[0]
                sz = int(parts[2])
                raw = data[pos : pos + sz]
                pos += sz + 1  # trailing newline
                try:
                    self.cache[sha] = json.loads(raw.decode("utf-8"))
                except Exception:
                    self.cache[sha] = None
            elif parts:
                self.cache[parts[0]] = None

    def get(self, sha: str | None) -> dict[str, Any] | None:
        if not sha or sha == ZERO_SHA:
            return None
        if sha not in self.cache:
            self.prefetch([sha])
        return self.cache.get(sha)


def list_tree_json(repo: Path, ref: str, subpaths: list[str]) -> list[tuple[str, str]]:
    """Return sorted list of (path, blob_sha) for *.json files under subpaths at git ref."""
    out = run_git(repo, ["ls-tree", "-r", ref, "--", *subpaths])
    entries: list[tuple[str, str]] = []
    for line in out.splitlines():
        if not line or "\t" not in line:
            continue
        meta, path = line.split("\t", 1)
        if not path.endswith(".json"):
            continue
        parts = meta.split()
        if len(parts) >= 3 and parts[1] == "blob":
            entries.append((path, parts[2]))
    entries.sort(key=lambda x: x[0])
    return entries


class GitSnapshotBaselineIndex(pb.ProductBaselineIndex):
    """
    Exact in-memory subclass of `ProductBaselineIndex` populated read-only from a git ref
    via `git ls-tree` + `GitBlobCache` (verified bit-for-bit against `git archive`).
    """

    def __init__(self, repo: Path, ref: str, blob_cache: GitBlobCache) -> None:
        self.repo = repo
        self.ref = ref
        self.blob_cache = blob_cache
        self.snapshot_dir = repo  # unused by _build
        self.invs: dict[str, dict[str, Any]] = {}
        self.fams: dict[str, dict[str, Any]] = {}
        self.file_to_invs: dict[str, set[str]] = collections.defaultdict(set)
        self.inv_to_files: dict[str, set[str]] = collections.defaultdict(set)
        self.inv_to_fams: dict[str, list[str]] = collections.defaultdict(list)
        self.file_to_fams: dict[str, set[str]] = collections.defaultdict(set)
        self.root_routed_fams: set[str] = set()
        self.conn = sqlite3.connect(":memory:")
        self._build()

    def _build(self) -> None:
        entries = list_tree_json(self.repo, self.ref, ["onboarding", "knowledge/families", "knowledge/invariants"])
        self.blob_cache.prefetch([sha for _, sha in entries])

        ob_entries = [(p, s) for p, s in entries if p.startswith("onboarding/")]
        fam_entries = [
            (p, s) for p, s in entries if p.startswith("knowledge/families/") and p.count("/") == 2
        ]
        inv_entries = [
            (p, s) for p, s in entries if p.startswith("knowledge/invariants/") and p.count("/") == 2
        ]

        # 1. Onboarding sidecars -> file -> invariants (exact parity with ProductBaselineIndex)
        for _path, sha in ob_entries:
            sc = self.blob_cache.get(sha)
            if not isinstance(sc, dict):
                continue
            sp = str(sc.get("path") or "").strip()
            if not sp or sp == ".":
                continue
            for k in ("realizes", "proves"):
                for e in sc.get(k) or ():
                    if isinstance(e, dict) and e.get("invariant"):
                        iid = str(e["invariant"])
                        self.file_to_invs[sp].add(iid)
                        self.inv_to_files[iid].add(sp)

        # 2. Live families (exact parity with ProductBaselineIndex)
        for _path, sha in fam_entries:
            d = self.blob_cache.get(sha)
            if not isinstance(d, dict):
                continue
            if d.get("status") == "retired" or d.get("state") == "retired":
                continue
            fid = str(d["id"])
            routes = []
            for r in d.get("routes") or []:
                rp = r if isinstance(r, str) else (r.get("path") or r.get("target") or r.get("prefix") or "")
                rp = str(rp).strip()
                if not rp:
                    continue
                routes.append(rp)
                if rp == ".":
                    self.root_routed_fams.add(fid)
                else:
                    self.file_to_fams[rp].add(fid)
            mems = [str(m if isinstance(m, str) else m.get("id")) for m in (d.get("members") or [])]
            self.fams[fid] = {
                "id": fid,
                "title": (d.get("title") or "").strip(),
                "guarantee": (d.get("guarantee") or "").strip(),
                "routes": sorted(set(routes)),
                "members": sorted(set(mems)),
            }
            for m in mems:
                self.inv_to_fams[m].append(fid)

        # 3. Live invariants into SQLite FTS5 (exact parity with ProductBaselineIndex)
        self.conn.execute("CREATE VIRTUAL TABLE inv_fts USING fts5(inv_id UNINDEXED, title, statement, applicability)")
        for _path, sha in inv_entries:
            d = self.blob_cache.get(sha)
            if not isinstance(d, dict):
                continue
            if d.get("status") == "retired" or d.get("state") == "retired":
                continue
            iid = str(d["id"])
            stmt = (d.get("statement") or "").strip()
            if not stmt:
                continue
            title = (d.get("title") or "").strip()
            appl = (d.get("applicability") or "").strip()
            self.invs[iid] = {
                "id": iid,
                "title": title,
                "statement": stmt,
                "applicability": appl,
                "families": sorted(set(self.inv_to_fams.get(iid, []))),
            }
            self.conn.execute("INSERT INTO inv_fts VALUES (?, ?, ?, ?)", (iid, title, stmt, appl))

    def search_fts_full_rank(self, draft_statement: str, target_inv_id: str) -> dict[str, Any]:
        """Diagnostic: check exact FTS5 rank (uncapped) and matched token overlap for target_inv_id."""
        q_terms = pb._extract_fts_tokens(draft_statement, max_terms=24)
        if not q_terms:
            return {"query_terms_count": 0, "fts_rank_uncapped": None, "matched_terms_in_target": 0}
        tgt = self.invs.get(target_inv_id)
        tgt_text = " ".join([tgt["title"], tgt["statement"], tgt["applicability"]]) if tgt else ""
        tgt_tokens = {t.lower() for t in pb.RAW_TOKEN_RE.findall(tgt_text)}
        matched = [t for t in q_terms if t in tgt_tokens]
        fts_query = " OR ".join(f'"{t}"' for t in q_terms)
        try:
            rows = self.conn.execute(
                "SELECT inv_id FROM inv_fts WHERE inv_fts MATCH ? ORDER BY bm25(inv_fts)",
                (fts_query,),
            ).fetchall()
        except sqlite3.OperationalError:
            rows = []
        rank_uncapped = None
        for idx, (iid,) in enumerate(rows, 1):
            if iid == target_inv_id:
                rank_uncapped = idx
                break
        return {
            "query_terms_count": len(q_terms),
            "matched_terms_in_target": len(matched),
            "fts_rank_uncapped": rank_uncapped,
            "fts_total_matches": len(rows),
        }


def load_inv_to_files_at_ref(repo: Path, ref: str, blob_cache: GitBlobCache) -> dict[str, list[str]]:
    """Return sorted anchored code file paths per INV-ID from onboarding/**/*.json at `ref`."""
    entries = list_tree_json(repo, ref, ["onboarding"])
    blob_cache.prefetch([sha for _, sha in entries])
    inv_files: dict[str, set[str]] = collections.defaultdict(set)
    for _path, sha in entries:
        sc = blob_cache.get(sha)
        if not isinstance(sc, dict):
            continue
        sp = str(sc.get("path") or "").strip()
        if not sp or sp == ".":
            continue
        for k in ("realizes", "proves"):
            for e in sc.get(k) or ():
                if isinstance(e, dict) and e.get("invariant"):
                    inv_files[str(e["invariant"])].add(sp)
    return {k: sorted(v) for k, v in inv_files.items()}


def extract_commit_context(
    repo: Path, commit_sha: str, parent_sha: str, blob_cache: GitBlobCache
) -> dict[str, Any]:
    """
    Extract commit-level metadata, leaf touched files, and per-invariant history row annotations
    from commit `commit_sha` relative to `parent_sha`.
    """
    dt = run_git(
        repo,
        ["diff-tree", "--no-commit-id", "--raw", "--no-abbrev", "--no-renames", "-r", parent_sha, commit_sha],
    ).splitlines()

    ob_diff_shas: list[tuple[str, str, str, str]] = []
    hist_diff_shas: list[tuple[str, str, str]] = []
    shas_to_fetch: list[str] = []

    for line in dt:
        if not line.startswith(":") or "\t" not in line:
            continue
        meta, path = line.split("\t", 1)
        parts = meta.split()
        old_sha, new_sha, st = parts[2], parts[3], parts[4]
        if path.startswith("onboarding/") and path.endswith(".json"):
            ob_diff_shas.append((st, old_sha, new_sha, path))
            if new_sha != ZERO_SHA:
                shas_to_fetch.append(new_sha)
            elif old_sha != ZERO_SHA:
                shas_to_fetch.append(old_sha)
        elif path.startswith("knowledge/history/") and path.endswith(".json") and new_sha != ZERO_SHA:
            hist_diff_shas.append((old_sha, new_sha, path))
            shas_to_fetch.append(new_sha)
            if old_sha != ZERO_SHA:
                shas_to_fetch.append(old_sha)

    blob_cache.prefetch(shas_to_fetch)

    ob_touched_files: set[str] = set()
    for st, old_sha, new_sha, _path in ob_diff_shas:
        doc = blob_cache.get(new_sha if new_sha != ZERO_SHA else old_sha)
        if isinstance(doc, dict):
            sp = str(doc.get("path") or "").strip()
            if sp and sp != ".":
                ob_touched_files.add(sp)

    hist_touched_files: set[str] = set()
    inv_hist_rows: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    inv_covers_files: dict[str, set[str]] = collections.defaultdict(set)

    for old_sha, new_sha, hpath in hist_diff_shas:
        new_doc = blob_cache.get(new_sha)
        old_doc = blob_cache.get(old_sha) if old_sha != ZERO_SHA else None
        if not isinstance(new_doc, dict):
            continue
        old_row_ids = {
            r.get("id")
            for r in ((old_doc.get("rows") or []) if isinstance(old_doc, dict) else [])
            if isinstance(r, dict) and r.get("id")
        }
        new_rows = [r for r in (new_doc.get("rows") or []) if isinstance(r, dict)]
        # Prefer newly added rows when a history file was appended to; otherwise use all rows in the touched history file
        added_rows = [r for r in new_rows if not r.get("id") or r.get("id") not in old_row_ids]
        active_rows = added_rows if added_rows else new_rows

        for r in active_rows:
            subj = str(r.get("subject") or "").strip()
            if subj.startswith("onboarding:"):
                sp = subj[len("onboarding:") :].strip()
                if sp and sp != ".":
                    hist_touched_files.add(sp)
            elif subj.startswith("file:"):
                sp = subj[len("file:") :].strip()
                if sp and sp != ".":
                    hist_touched_files.add(sp)
            row_paths: set[str] = set()
            for cov in r.get("covers") or []:
                if isinstance(cov, dict):
                    for side in ("before", "after"):
                        side_obj = cov.get(side)
                        if isinstance(side_obj, dict):
                            sp = str(side_obj.get("path") or "").strip()
                            if sp and sp != ".":
                                hist_touched_files.add(sp)
                                row_paths.add(sp)
            for src in r.get("sources") or []:
                if isinstance(src, dict):
                    sp = str(src.get("path") or "").strip()
                    if sp and sp != ".":
                        hist_touched_files.add(sp)
                        row_paths.add(sp)
            if subj.startswith("INV-"):
                inv_hist_rows[subj].append(
                    {
                        "history_file": Path(hpath).name,
                        "disposition": r.get("disposition"),
                        "effect": r.get("effect"),
                        "revision": r.get("revision"),
                        "reason": str(r.get("reason") or "").strip(),
                        "covers_paths": sorted(row_paths),
                    }
                )
                inv_covers_files[subj] |= row_paths

    if hist_touched_files:
        leaf_files = sorted(hist_touched_files)
        leaf_files_source = "history_rows"
    else:
        leaf_files = sorted(ob_touched_files)
        leaf_files_source = "onboarding_diff_fallback" if ob_touched_files else "empty"

    return {
        "leaf_files": leaf_files,
        "leaf_files_source": leaf_files_source,
        "onboarding_diff_files_count": len(ob_touched_files),
        "history_row_files_count": len(hist_touched_files),
        "inv_hist_rows": inv_hist_rows,
        "inv_covers_files": {k: sorted(v) for k, v in inv_covers_files.items()},
    }


def verify_parity_with_git_archive(
    repo: Path,
    ref: str,
    blob_cache: GitBlobCache,
    sample_files: list[str],
    sample_statement: str,
) -> dict[str, Any]:
    """Export `ref` via `git archive` into a temp dir and assert 100% parity with `ProductBaselineIndex`."""
    fast_idx = GitSnapshotBaselineIndex(repo, ref, blob_cache)
    with tempfile.TemporaryDirectory(prefix="impact_parity_") as td:
        tp = Path(td) / "snap.tar"
        subprocess.run(
            ["git", "-C", str(repo), "archive", "--format=tar", "-o", str(tp), ref, "knowledge", "onboarding"],
            check=True,
        )
        with tarfile.open(tp) as tf:
            tf.extractall(td, filter="data")
        ref_idx = pb.ProductBaselineIndex(Path(td))

        assert set(fast_idx.invs.keys()) == set(ref_idx.invs.keys()), f"invs mismatch at {ref}"
        assert set(fast_idx.fams.keys()) == set(ref_idx.fams.keys()), f"fams mismatch at {ref}"
        assert dict(fast_idx.file_to_invs) == dict(ref_idx.file_to_invs), f"file_to_invs mismatch at {ref}"

        fast_imp_all = [x["id"] for x in fast_idx.impact(sample_files, max_invs=None)["invariants"]]
        ref_imp_all = [x["id"] for x in ref_idx.impact(sample_files, max_invs=None)["invariants"]]
        assert fast_imp_all == ref_imp_all, f"impact(uncapped) mismatch at {ref}"

        fast_imp_12 = [x["id"] for x in fast_idx.impact(sample_files, max_invs=12)["invariants"]]
        ref_imp_12 = [x["id"] for x in ref_idx.impact(sample_files, max_invs=12)["invariants"]]
        assert fast_imp_12 == ref_imp_12, f"impact(top12) mismatch at {ref}"

        fast_fts = [x["id"] for x in fast_idx.search_fts(sample_statement, top_k=8)]
        ref_fts = [x["id"] for x in ref_idx.search_fts(sample_statement, top_k=8)]
        assert fast_fts == ref_fts, f"search_fts mismatch at {ref}"

    return {
        "ref": ref[:12],
        "live_invs": len(fast_idx.invs),
        "live_fams": len(fast_idx.fams),
        "impact_uncapped_hits": len(fast_imp_all),
        "impact_top12_hits": len(fast_imp_12),
        "fts_hits": len(fast_fts),
        "exact_match": True,
    }


def evaluate_scope(
    idx: GitSnapshotBaselineIndex,
    target_inv_id: str,
    query_statement: str,
    query_files: list[str],
    fts_ids_top8: list[str],
    fts_diag: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate `impact` (uncapped & top-12) and `impact + FTS5` for one event under one file scope."""
    pre_files = sorted(idx.inv_to_files.get(target_inv_id, set()))
    q_files = sorted({f.strip() for f in query_files if f and f.strip() and f.strip() != "."})
    shared_files = sorted(set(pre_files) & set(q_files))

    imp_all = idx.impact(q_files, max_invs=None)["invariants"]
    imp_all_ids = [x["id"] for x in imp_all]
    imp_top12_ids = imp_all_ids[:12]

    rank_in_impact = (imp_all_ids.index(target_inv_id) + 1) if target_inv_id in imp_all_ids else None
    hit_impact_uncapped = rank_in_impact is not None
    hit_impact_top12 = target_inv_id in imp_top12_ids
    hit_fts_top8 = target_inv_id in fts_ids_top8
    fts_rank_top8 = (fts_ids_top8.index(target_inv_id) + 1) if hit_fts_top8 else None

    hit_impact_uncapped_plus_fts = hit_impact_uncapped or hit_fts_top8
    hit_impact_top12_plus_fts = hit_impact_top12 or hit_fts_top8

    # Mutually exclusive miss root-cause classification
    if hit_impact_uncapped:
        impact_uncapped_miss_category = None
    elif not pre_files:
        impact_uncapped_miss_category = "target_unanchored_in_parent"
    elif not q_files:
        impact_uncapped_miss_category = "query_unanchored_no_files"
    else:
        impact_uncapped_miss_category = "cross_file_disjoint_anchors"

    if hit_impact_top12:
        impact_top12_miss_category = None
    elif hit_impact_uncapped:
        impact_top12_miss_category = "top12_rank_truncation"
    else:
        impact_top12_miss_category = impact_uncapped_miss_category

    if hit_fts_top8:
        fts_miss_category = None
    elif fts_diag["query_terms_count"] == 0:
        fts_miss_category = "fts_empty_query"
    elif fts_diag["matched_terms_in_target"] == 0 or fts_diag["fts_rank_uncapped"] is None:
        fts_miss_category = "fts_zero_token_overlap"
    else:
        fts_miss_category = "fts_ranked_outside_top8"

    if hit_impact_uncapped_plus_fts:
        full_a2_miss_category = None
    else:
        full_a2_miss_category = f"{impact_uncapped_miss_category}__AND__{fts_miss_category}"

    return {
        "query_files_count": len(q_files),
        "pre_files_count": len(pre_files),
        "shared_files_count": len(shared_files),
        "query_files_sample": q_files[:8],
        "pre_files_sample": pre_files[:8],
        "impact_candidates_uncapped": len(imp_all_ids),
        "rank_in_impact": rank_in_impact,
        "fts_rank_top8": fts_rank_top8,
        "hit_impact_uncapped": hit_impact_uncapped,
        "hit_impact_top12": hit_impact_top12,
        "hit_fts_top8": hit_fts_top8,
        "hit_impact_uncapped_plus_fts": hit_impact_uncapped_plus_fts,
        "hit_impact_top12_plus_fts": hit_impact_top12_plus_fts,
        "impact_uncapped_miss_category": impact_uncapped_miss_category,
        "impact_top12_miss_category": impact_top12_miss_category,
        "fts_miss_category": fts_miss_category,
        "full_a2_miss_category": full_a2_miss_category,
    }


def scan_repo(repo: Path, repo_key: str, cutoff_sha: str | None = None) -> dict[str, Any]:
    """Scan all historical invariant events in `repo` and evaluate parent-snapshot recall."""
    blob_cache = GitBlobCache(repo)
    head_sha = run_git(repo, ["rev-parse", "HEAD"]).strip()
    head_date = run_git(repo, ["show", "-s", "--format=%ci", head_sha]).strip()
    pre_cutoff_set: set[str] | None = None
    cutoff_full_sha: str | None = None
    cutoff_date: str | None = None
    if cutoff_sha:
        cutoff_full_sha = run_git(repo, ["rev-parse", cutoff_sha]).strip()
        cutoff_date = run_git(repo, ["show", "-s", "--format=%ci", cutoff_full_sha]).strip()
        pre_cutoff_set = set(run_git(repo, ["rev-list", cutoff_full_sha]).splitlines())

    # 1. Collect all non-merge commits touching knowledge/invariants/
    raw_log = run_git(
        repo,
        [
            "log",
            "--reverse",
            "--no-merges",
            "--raw",
            "--no-abbrev",
            "--no-renames",
            "--format=COMMIT %H|%P|%ci|%s",
            "--",
            "knowledge/invariants/",
        ],
    )
    commits: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    needed_shas: set[str] = set()

    for line in raw_log.splitlines():
        if line.startswith("COMMIT "):
            rest = line[len("COMMIT ") :]
            sha, parents_s, cdate, cmsg = rest.split("|", 3)
            parents = parents_s.split()
            cur = {
                "sha": sha,
                "parent": parents[0] if parents else None,
                "parent2": None,
                "is_merge": False,
                "date": cdate,
                "msg": cmsg,
                "changes": [],
            }
            commits.append(cur)
        elif line.startswith(":") and cur is not None and "\t" in line:
            meta, path = line.split("\t", 1)
            parts = meta.split()
            old_sha, new_sha, st = parts[2], parts[3], parts[4]
            fname = Path(path).name
            if not fname.startswith("INV-") or not fname.endswith(".json"):
                continue
            cur["changes"].append((st, old_sha, new_sha, path))
            if old_sha != ZERO_SHA:
                needed_shas.add(old_sha)
            if new_sha != ZERO_SHA:
                needed_shas.add(new_sha)

    # 2. Collect true crossing-merge commits (-c diff differs from ALL parents on knowledge/invariants/)
    merge_shas = run_git(repo, ["rev-list", "--reverse", "--merges", "HEAD", "--", "knowledge/invariants/"]).splitlines()
    for msha in merge_shas:
        dt_c = run_git(
            repo,
            ["diff-tree", "-c", "--no-commit-id", "--name-status", "-r", msha, "--", "knowledge/invariants/"],
        ).strip()
        if not dt_c:
            continue
        c_paths = {l.split("\t", 1)[1] for l in dt_c.splitlines() if "\t" in l}
        hdr = run_git(repo, ["show", "-s", "--format=%P|%ci|%s", msha]).strip()
        parents_s, cdate, cmsg = hdr.split("|", 2)
        parents = parents_s.split()
        if len(parents) < 2:
            continue
        dt1 = run_git(
            repo,
            ["diff-tree", "--no-commit-id", "--raw", "--no-abbrev", "--no-renames", "-r", parents[0], msha, "--", "knowledge/invariants/"],
        ).splitlines()
        dt2 = run_git(
            repo,
            ["diff-tree", "--no-commit-id", "--raw", "--no-abbrev", "--no-renames", "-r", parents[1], msha, "--", "knowledge/invariants/"],
        ).splitlines()
        p2_blobs: dict[str, str] = {}
        for l in dt2:
            if l.startswith(":") and "\t" in l:
                meta, path = l.split("\t", 1)
                if path in c_paths:
                    old_sha = meta.split()[2]
                    if old_sha != ZERO_SHA:
                        p2_blobs[path] = old_sha
                        needed_shas.add(old_sha)

        m_changes = []
        for l in dt1:
            if not l.startswith(":") or "\t" not in l:
                continue
            meta, path = l.split("\t", 1)
            if path not in c_paths:
                continue
            parts = meta.split()
            old_sha, new_sha, st = parts[2], parts[3], parts[4]
            fname = Path(path).name
            if not fname.startswith("INV-") or not fname.endswith(".json"):
                continue
            m_changes.append((st, old_sha, new_sha, path))
            if old_sha != ZERO_SHA:
                needed_shas.add(old_sha)
            if new_sha != ZERO_SHA:
                needed_shas.add(new_sha)
        if m_changes:
            commits.append(
                {
                    "sha": msha,
                    "parent": parents[0],
                    "parent2": parents[1],
                    "p2_blobs": p2_blobs,
                    "is_merge": True,
                    "date": cdate,
                    "msg": cmsg,
                    "changes": m_changes,
                }
            )

    blob_cache.prefetch(needed_shas)

    # 3. Extract raw candidate events per commit
    primary_candidates: list[dict[str, Any]] = []
    retire_obsolete_candidates: list[dict[str, Any]] = []
    intra_leaf_events: list[dict[str, Any]] = []
    non_inv_duplicate_notes: list[dict[str, Any]] = []

    commits_needing_eval: set[str] = set()
    commit_ctx_cache: dict[str, dict[str, Any]] = {}

    def get_ctx(c: dict[str, Any]) -> dict[str, Any]:
        sha = c["sha"]
        if sha not in commit_ctx_cache:
            commit_ctx_cache[sha] = extract_commit_context(repo, sha, c["parent"], blob_cache)
        return commit_ctx_cache[sha]

    for c in commits:
        if not c["parent"]:
            continue
        era = (
            ("pre_cutoff" if c["sha"] in pre_cutoff_set else "post_cutoff")
            if pre_cutoff_set is not None
            else "full"
        )
        # Group file changes in this commit by INV-ID (handles slug renames D+A cleanly)
        by_inv: dict[str, list[tuple[str, str, str, str]]] = collections.defaultdict(list)
        for st, old_sha, new_sha, path in c["changes"]:
            m = INV_RE.search(Path(path).name)
            if m:
                by_inv[m.group(0)].append((st, old_sha, new_sha, path))

        inv_docs_in_commit: dict[str, tuple[dict[str, Any] | None, dict[str, Any] | None]] = {}
        for iid, chs in by_inv.items():
            old_doc = next((blob_cache.get(o) for _, o, _, _ in chs if o != ZERO_SHA and blob_cache.get(o)), None)
            new_doc = next((blob_cache.get(n) for _, _, n, _ in chs if n != ZERO_SHA and blob_cache.get(n)), None)
            inv_docs_in_commit[iid] = (old_doc, new_doc)

        # Track IDs already accounted for by cross-commit supersede in this commit
        superseded_targets_in_commit: set[str] = set()

        # Pass A: Supersedes (newly added entries in `supersedes` list)
        for iid, (old_doc, new_doc) in sorted(inv_docs_in_commit.items()):
            if not new_doc:
                continue
            old_sup = set(old_doc.get("supersedes") or []) if old_doc else set()
            new_sup = set(new_doc.get("supersedes") or [])
            added_sup = sorted(new_sup - old_sup)
            for tgt_id in added_sup:
                # Check if target existed in parent commit
                tgt_old_doc, tgt_new_doc = inv_docs_in_commit.get(tgt_id, (None, None))
                # If target wasn't modified in this commit, check parent tree via ls-tree
                tgt_in_parent = tgt_old_doc is not None
                if not tgt_in_parent and tgt_id not in inv_docs_in_commit:
                    p_match = [
                        p
                        for p, _ in list_tree_json(repo, c["parent"], ["knowledge/invariants"])
                        if tgt_id in Path(p).name
                    ]
                    tgt_in_parent = bool(p_match)

                if tgt_in_parent:
                    superseded_targets_in_commit.add(tgt_id)
                    commits_needing_eval.add(c["sha"])
                    primary_candidates.append(
                        {
                            "repo": repo_key,
                            "era": era,
                            "event_type": "supersede",
                            "history_effect": "supersede",
                            "commit_sha": c["sha"],
                            "parent_sha": c["parent"],
                            "commit_date": c["date"],
                            "commit_message": c["msg"],
                            "source_inv_id": iid,
                            "target_inv_id": tgt_id,
                            "from_rev": tgt_old_doc.get("revision") if tgt_old_doc else None,
                            "to_rev": new_doc.get("revision"),
                            "query_statement": (new_doc.get("statement") or "").strip(),
                            "target_old_statement": (tgt_old_doc.get("statement") or "").strip() if tgt_old_doc else "",
                            "query_file_source": "source_inv_post_anchors",
                        }
                    )
                else:
                    ctx = get_ctx(c)
                    tgt_stmt = (tgt_new_doc.get("statement") or "").strip() if tgt_new_doc else ""
                    intra_leaf_events.append(
                        {
                            "repo": repo_key,
                            "era": era,
                            "event_type": "supersede_intra_leaf",
                            "commit_sha": c["sha"],
                            "commit_date": c["date"],
                            "commit_message": c["msg"],
                            "source_inv_id": iid,
                            "target_inv_id": tgt_id,
                            "source_statement": (new_doc.get("statement") or "").strip(),
                            "target_statement": tgt_stmt,
                            "source_covers_files": ctx["inv_covers_files"].get(iid, []),
                            "target_covers_files": ctx["inv_covers_files"].get(tgt_id, []),
                            "reason": "Both superseding and superseded records were introduced in the same squashed commit (target absent from parent snapshot).",
                        }
                    )

        # Pass B: Updates and Crossing-Merges (live -> live with normalized statement change)
        for iid, (old_doc, new_doc) in sorted(inv_docs_in_commit.items()):
            if not old_doc or not new_doc:
                continue
            ost = old_doc.get("status") or old_doc.get("state") or "live"
            nst = new_doc.get("status") or new_doc.get("state") or "live"
            if ost == "retired" or nst == "retired":
                continue
            old_stmt = (old_doc.get("statement") or "").strip()
            new_stmt = (new_doc.get("statement") or "").strip()
            if not new_stmt or norm_text(old_stmt) == norm_text(new_stmt):
                continue

            if c["is_merge"]:
                # Only include genuine statement-synthesizing crossing merges (stmt differs from BOTH parents)
                p2_same = False
                for _, _, _, path in by_inv[iid]:
                    p2_sha = c.get("p2_blobs", {}).get(path)
                    p2_doc = blob_cache.get(p2_sha) if p2_sha else None
                    if p2_doc and norm_text(p2_doc.get("statement")) == norm_text(new_stmt):
                        p2_same = True
                if p2_same:
                    continue
                ev_type = "merge"
            else:
                ev_type = "update"

            ctx = get_ctx(c)
            hrows = [
                r
                for r in ctx["inv_hist_rows"].get(iid, [])
                if r.get("disposition") == "changed" and r.get("effect")
            ]
            heff = hrows[-1]["effect"] if hrows else ("merge" if ev_type == "merge" else "unlabeled")
            if heff == "merge":
                ev_type = "merge"

            commits_needing_eval.add(c["sha"])
            primary_candidates.append(
                {
                    "repo": repo_key,
                    "era": era,
                    "event_type": ev_type,
                    "history_effect": heff,
                    "commit_sha": c["sha"],
                    "parent_sha": c["parent"],
                    "commit_date": c["date"],
                    "commit_message": c["msg"],
                    "source_inv_id": iid,
                    "target_inv_id": iid,
                    "from_rev": old_doc.get("revision"),
                    "to_rev": new_doc.get("revision"),
                    "query_statement": new_stmt,
                    "target_old_statement": old_stmt,
                    "query_file_source": "source_inv_post_anchors",
                }
            )

        # Pass C: Retirements — check for cross-commit duplicates, intra-leaf duplicates, and obsolete retirements
        for iid, (old_doc, new_doc) in sorted(inv_docs_in_commit.items()):
            if not new_doc:
                continue
            ost = (old_doc.get("status") or old_doc.get("state") or "live") if old_doc else None
            nst = new_doc.get("status") or new_doc.get("state") or "live"
            if nst != "retired":
                continue

            # Case C1: Added ALREADY retired in this commit -> check if duplicate of another INV-* (intra-leaf)
            if old_doc is None:
                ctx = get_ctx(c)
                rrows = [
                    r
                    for r in ctx["inv_hist_rows"].get(iid, [])
                    if r.get("effect") == "retire" or r.get("disposition") == "deleted"
                ]
                reason = rrows[-1]["reason"] if rrows else ""
                rlow = reason.lower()
                if "duplicate of" in rlow or "withdrawn as a duplicate" in rlow:
                    other_invs = [x for x in sorted(set(INV_RE.findall(reason))) if x != iid]
                    if other_invs:
                        tgt_id = other_invs[0]
                        _, tgt_new_doc = inv_docs_in_commit.get(tgt_id, (None, None))
                        tgt_stmt = (tgt_new_doc.get("statement") or "").strip() if tgt_new_doc else ""
                        intra_leaf_events.append(
                            {
                                "repo": repo_key,
                                "era": era,
                                "event_type": "duplicate_intra_leaf",
                                "commit_sha": c["sha"],
                                "commit_date": c["date"],
                                "commit_message": c["msg"],
                                "source_inv_id": iid,
                                "target_inv_id": tgt_id,
                                "source_statement": (new_doc.get("statement") or "").strip(),
                                "target_statement": tgt_stmt,
                                "source_covers_files": ctx["inv_covers_files"].get(iid, []),
                                "target_covers_files": ctx["inv_covers_files"].get(tgt_id, []),
                                "reason": reason,
                            }
                        )
                    else:
                        non_inv_duplicate_notes.append(
                            {
                                "repo": repo_key,
                                "era": era,
                                "commit_sha": c["sha"],
                                "source_inv_id": iid,
                                "reason": reason,
                            }
                        )
                continue

            # Case C2: Live -> Retired transition across commits
            if ost != "retired":
                if iid in superseded_targets_in_commit:
                    continue  # already evaluated as cross-commit supersede
                ctx = get_ctx(c)
                rrows = [
                    r
                    for r in ctx["inv_hist_rows"].get(iid, [])
                    if r.get("effect") == "retire" or r.get("disposition") == "deleted"
                ]
                reason = rrows[-1]["reason"] if rrows else ""
                rlow = reason.lower()
                other_invs = [x for x in sorted(set(INV_RE.findall(reason))) if x != iid]
                if ("duplicate of" in rlow or "withdrawn as a duplicate" in rlow) and other_invs:
                    commits_needing_eval.add(c["sha"])
                    primary_candidates.append(
                        {
                            "repo": repo_key,
                            "era": era,
                            "event_type": "duplicate",
                            "history_effect": "retire_duplicate",
                            "commit_sha": c["sha"],
                            "parent_sha": c["parent"],
                            "commit_date": c["date"],
                            "commit_message": c["msg"],
                            "source_inv_id": iid,
                            "target_inv_id": other_invs[0],
                            "from_rev": old_doc.get("revision"),
                            "to_rev": new_doc.get("revision"),
                            "query_statement": (old_doc.get("statement") or "").strip(),
                            "target_old_statement": "",
                            "query_file_source": "source_inv_pre_anchors",
                        }
                    )
                else:
                    commits_needing_eval.add(c["sha"])
                    retire_obsolete_candidates.append(
                        {
                            "repo": repo_key,
                            "era": era,
                            "event_type": "retire_obsolete",
                            "history_effect": "retire",
                            "commit_sha": c["sha"],
                            "parent_sha": c["parent"],
                            "commit_date": c["date"],
                            "commit_message": c["msg"],
                            "source_inv_id": iid,
                            "target_inv_id": iid,
                            "from_rev": old_doc.get("revision"),
                            "to_rev": new_doc.get("revision"),
                            "query_statement": (old_doc.get("statement") or "").strip(),
                            "target_old_statement": (old_doc.get("statement") or "").strip(),
                            "retire_reason": reason[:240],
                            "query_file_source": "source_inv_covers_or_pre_anchors",
                        }
                    )

    # 4. Evaluate every candidate against its parent snapshot `P` (grouped by commit to build each index ONCE)
    commit_by_sha = {c["sha"]: c for c in commits}
    parent_idx_cache: dict[str, GitSnapshotBaselineIndex] = {}
    post_files_cache: dict[str, dict[str, list[str]]] = {}

    def get_parent_idx(psha: str) -> GitSnapshotBaselineIndex:
        if psha not in parent_idx_cache:
            parent_idx_cache[psha] = GitSnapshotBaselineIndex(repo, psha, blob_cache)
        return parent_idx_cache[psha]

    def get_post_files(csha: str) -> dict[str, list[str]]:
        if csha not in post_files_cache:
            post_files_cache[csha] = load_inv_to_files_at_ref(repo, csha, blob_cache)
        return post_files_cache[csha]

    def eval_list(cands: list[dict[str, Any]]) -> list[dict[str, Any]]:
        evaluated: list[dict[str, Any]] = []
        for ev in cands:
            csha = ev["commit_sha"]
            psha = ev["parent_sha"]
            idx = get_parent_idx(psha)
            tgt_id = ev["target_inv_id"]
            if tgt_id not in idx.invs:
                # Defensive guard: target must exist live in parent snapshot
                continue
            ctx = get_ctx(commit_by_sha[csha])
            post_files_map = get_post_files(csha)

            if ev["query_file_source"] == "source_inv_post_anchors":
                item_files = post_files_map.get(ev["source_inv_id"], [])
            elif ev["query_file_source"] == "source_inv_pre_anchors":
                item_files = sorted(idx.inv_to_files.get(ev["source_inv_id"], set()))
            else:
                # For retire_obsolete: use covers paths from the retire history row (what code was removed),
                # falling back to pre_files only if no covers paths exist (flagged transparently)
                cov_f = ctx["inv_covers_files"].get(ev["source_inv_id"], [])
                item_files = cov_f if cov_f else sorted(idx.inv_to_files.get(ev["source_inv_id"], set()))

            leaf_files = ctx["leaf_files"]
            q_stmt = ev["query_statement"]
            tgt_stmt = idx.invs[tgt_id]["statement"]

            fts_top8 = idx.search_fts(q_stmt, top_k=8)
            fts_ids_top8 = [x["id"] for x in fts_top8]
            fts_diag = idx.search_fts_full_rank(q_stmt, tgt_id)

            res_item = evaluate_scope(idx, tgt_id, q_stmt, item_files, fts_ids_top8, fts_diag)
            res_leaf = evaluate_scope(idx, tgt_id, q_stmt, leaf_files, fts_ids_top8, fts_diag)

            evaluated.append(
                {
                    **ev,
                    "parent_live_invs": len(idx.invs),
                    "leaf_files_source": ctx["leaf_files_source"],
                    "word_overlap_ratio": word_overlap_ratio(tgt_stmt, q_stmt),
                    "fts_diag": fts_diag,
                    "item_files": res_item,
                    "leaf_files": res_leaf,
                    "target_statement_excerpt": tgt_stmt[:220],
                    "query_statement_excerpt": q_stmt[:220],
                }
            )
        return evaluated

    primary_eval = eval_list(primary_candidates)
    retire_eval = eval_list(retire_obsolete_candidates)

    # 5. Enrich intra-leaf supersedes & duplicates with post-commit file-anchor & token overlap diagnostics
    for il in intra_leaf_events:
        csha = il["commit_sha"]
        post_f = get_post_files(csha)
        s_files = sorted(set(post_f.get(il["source_inv_id"], [])) | set(il["source_covers_files"]))
        t_files = sorted(set(post_f.get(il["target_inv_id"], [])) | set(il["target_covers_files"]))
        shared = sorted(set(s_files) & set(t_files))
        q_toks = set(pb._extract_fts_tokens(il["source_statement"], max_terms=24))
        t_toks = {t.lower() for t in pb.RAW_TOKEN_RE.findall(il["target_statement"])}
        il["source_files_count"] = len(s_files)
        il["target_files_count"] = len(t_files)
        il["shared_files_count"] = len(shared)
        il["shared_files_sample"] = shared[:5]
        il["fts_token_overlap_count"] = len(q_toks & t_toks)
        il["word_overlap_ratio"] = word_overlap_ratio(il["target_statement"], il["source_statement"])

    # 6. Run live git-archive parity self-check on sampled commits from this repo
    parity_checks: list[dict[str, Any]] = []
    if primary_eval:
        sample_evts = [primary_eval[0]]
        if len(primary_eval) > 1:
            sample_evts.append(primary_eval[-1])
        seen_p: set[str] = set()
        for se in sample_evts:
            if se["parent_sha"] in seen_p:
                continue
            seen_p.add(se["parent_sha"])
            p_files = se["item_files"]["query_files_sample"] or se["leaf_files"]["query_files_sample"]
            parity_checks.append(
                verify_parity_with_git_archive(repo, se["parent_sha"], blob_cache, p_files, se["query_statement"])
            )

    return {
        "repo_key": repo_key,
        "repo_rel_path": f"../ar-coordination/memory-repos/{repo.name}",
        "head_sha": head_sha,
        "head_date": head_date,
        "cutoff_sha": cutoff_full_sha,
        "cutoff_date": cutoff_date,
        "commits_scanned_touching_invariants": len(commits),
        "unique_parent_snapshots_indexed": len(parent_idx_cache),
        "git_blob_cache_stats": {
            "batch_calls": blob_cache.batch_calls,
            "unique_blobs_fetched": blob_cache.blobs_fetched,
        },
        "parity_checks": parity_checks,
        "primary_events": primary_eval,
        "retire_obsolete_events": retire_eval,
        "intra_leaf_events": intra_leaf_events,
        "non_inv_duplicate_notes": non_inv_duplicate_notes,
    }


def pct(num: int, den: int) -> float:
    return round((100.0 * num / den), 2) if den > 0 else 0.0


def summarize_events(events: list[dict[str, Any]], scope_key: str) -> dict[str, Any]:
    """Compute strict deterministic recall, miss rate, candidate count stats, and miss breakdown."""
    n = len(events)
    if n == 0:
        return {"n": 0}

    h_imp_all = sum(1 for e in events if e[scope_key]["hit_impact_uncapped"])
    h_imp_12 = sum(1 for e in events if e[scope_key]["hit_impact_top12"])
    h_fts = sum(1 for e in events if e[scope_key]["hit_fts_top8"])
    h_full_a2 = sum(1 for e in events if e[scope_key]["hit_impact_uncapped_plus_fts"])
    h_top12_fts = sum(1 for e in events if e[scope_key]["hit_impact_top12_plus_fts"])

    m_imp_all = n - h_imp_all
    m_imp_12 = n - h_imp_12
    m_fts = n - h_fts
    m_full_a2 = n - h_full_a2
    m_top12_fts = n - h_top12_fts

    cands = sorted(e[scope_key]["impact_candidates_uncapped"] for e in events)
    q_fcounts = sorted(e[scope_key]["query_files_count"] for e in events)
    ranks = sorted(e[scope_key]["rank_in_impact"] for e in events if e[scope_key]["rank_in_impact"] is not None)

    def quantiles(vals: list[int]) -> dict[str, float | int]:
        if not vals:
            return {"min": 0, "median": 0, "mean": 0.0, "p90": 0, "max": 0}
        return {
            "min": vals[0],
            "median": statistics.median(vals),
            "mean": round(statistics.mean(vals), 2),
            "p90": vals[min(len(vals) - 1, int(0.9 * len(vals)))],
            "max": vals[-1],
        }

    imp_all_miss_cats = collections.Counter(
        e[scope_key]["impact_uncapped_miss_category"]
        for e in events
        if e[scope_key]["impact_uncapped_miss_category"]
    )
    imp_12_miss_cats = collections.Counter(
        e[scope_key]["impact_top12_miss_category"]
        for e in events
        if e[scope_key]["impact_top12_miss_category"]
    )
    full_a2_miss_cats = collections.Counter(
        e[scope_key]["full_a2_miss_category"]
        for e in events
        if e[scope_key]["full_a2_miss_category"]
    )
    fts_miss_cats = collections.Counter(
        e[scope_key]["fts_miss_category"]
        for e in events
        if e[scope_key]["fts_miss_category"]
    )
    by_event_type = collections.Counter(e["event_type"] for e in events)
    by_effect = collections.Counter(e["history_effect"] for e in events)

    return {
        "n": n,
        "by_event_type": dict(sorted(by_event_type.items())),
        "by_history_effect": dict(sorted(by_effect.items())),
        "impact_uncapped": {
            "hits": h_imp_all,
            "misses": m_imp_all,
            "recall_pct": pct(h_imp_all, n),
            "miss_rate_pct": pct(m_imp_all, n),
        },
        "impact_top12": {
            "hits": h_imp_12,
            "misses": m_imp_12,
            "recall_pct": pct(h_imp_12, n),
            "miss_rate_pct": pct(m_imp_12, n),
            "truncation_loss_count": h_imp_all - h_imp_12,
            "truncation_loss_pct": pct(h_imp_all - h_imp_12, n),
        },
        "fts5_top8_alone": {
            "hits": h_fts,
            "misses": m_fts,
            "recall_pct": pct(h_fts, n),
            "miss_rate_pct": pct(m_fts, n),
        },
        "impact_uncapped_plus_fts5": {
            "hits": h_full_a2,
            "misses": m_full_a2,
            "recall_pct": pct(h_full_a2, n),
            "miss_rate_pct": pct(m_full_a2, n),
            "fts_rescued_over_impact_uncapped": h_full_a2 - h_imp_all,
        },
        "impact_top12_plus_fts5": {
            "hits": h_top12_fts,
            "misses": m_top12_fts,
            "recall_pct": pct(h_top12_fts, n),
            "miss_rate_pct": pct(m_top12_fts, n),
            "fts_rescued_over_impact_top12": h_top12_fts - h_imp_12,
        },
        "query_files_count_stats": quantiles(q_fcounts),
        "impact_candidates_uncapped_stats": quantiles(cands),
        "target_rank_in_impact_when_hit": quantiles(ranks),
        "miss_breakdown": {
            "impact_uncapped": dict(imp_all_miss_cats.most_common()),
            "impact_top12": dict(imp_12_miss_cats.most_common()),
            "fts5_top8_alone": dict(fts_miss_cats.most_common()),
            "impact_uncapped_plus_fts5": dict(full_a2_miss_cats.most_common()),
        },
    }


def select_concrete_examples(events: list[dict[str, Any]], scope_key: str) -> dict[str, list[dict[str, Any]]]:
    """Extract concrete examples for every miss category (sorted deterministically by commit date/sha)."""
    def slim(e: dict[str, Any]) -> dict[str, Any]:
        sc = e[scope_key]
        return {
            "repo": e["repo"],
            "era": e["era"],
            "event_type": e["event_type"],
            "history_effect": e["history_effect"],
            "commit_sha": e["commit_sha"][:9],
            "commit_date": e["commit_date"][:10],
            "source_inv_id": e["source_inv_id"],
            "target_inv_id": e["target_inv_id"],
            "word_overlap_ratio": e["word_overlap_ratio"],
            "pre_files_count": sc["pre_files_count"],
            "query_files_count": sc["query_files_count"],
            "pre_files_sample": sc["pre_files_sample"][:4],
            "query_files_sample": sc["query_files_sample"][:4],
            "impact_candidates_uncapped": sc["impact_candidates_uncapped"],
            "rank_in_impact": sc["rank_in_impact"],
            "fts_rank_top8": sc["fts_rank_top8"],
            "fts_rank_uncapped": e["fts_diag"]["fts_rank_uncapped"],
            "fts_matched_terms": e["fts_diag"]["matched_terms_in_target"],
            "impact_uncapped_miss_category": sc["impact_uncapped_miss_category"],
            "impact_top12_miss_category": sc["impact_top12_miss_category"],
            "full_a2_miss_category": sc["full_a2_miss_category"],
            "target_statement_excerpt": e["target_statement_excerpt"][:150],
            "query_statement_excerpt": e["query_statement_excerpt"][:150],
        }

    missed_full_a2 = [slim(e) for e in events if not e[scope_key]["hit_impact_uncapped_plus_fts"]]
    missed_imp_uncapped = [slim(e) for e in events if not e[scope_key]["hit_impact_uncapped"]]
    missed_fts_top8 = [slim(e) for e in events if not e[scope_key]["hit_fts_top8"]]
    missed_top12_plus_fts = [slim(e) for e in events if not e[scope_key]["hit_impact_top12_plus_fts"]]
    missed_top12_only = [
        slim(e)
        for e in events
        if e[scope_key]["hit_impact_uncapped"] and not e[scope_key]["hit_impact_top12"]
    ]
    return {
        "all_missed_by_impact_uncapped_plus_fts5": missed_full_a2,
        "all_missed_by_impact_uncapped": missed_imp_uncapped,
        "all_missed_by_fts5_top8": missed_fts_top8,
        "all_missed_by_impact_top12_plus_fts5": missed_top12_plus_fts,
        "sample_top12_truncation_misses": missed_top12_only[:15],
    }


def render_markdown(payload: dict[str, Any]) -> str:
    """Auto-generate `reports/phase1/impact_recall_ceiling.md` strictly from the JSON payload."""
    s = payload["summaries"]
    ar_pre_item = s["ar_pre_cutoff"]["item_files"]
    ar_pre_leaf = s["ar_pre_cutoff"]["leaf_files"]
    ar_post_item = s["ar_post_cutoff"]["item_files"]
    ar_post_leaf = s["ar_post_cutoff"]["leaf_files"]
    ar_full_item = s["ar_full"]["item_files"]
    ar_full_leaf = s["ar_full"]["leaf_files"]
    rh_full_item = s["rh_full"]["item_files"]
    rh_full_leaf = s["rh_full"]["leaf_files"]
    comb_item = s["combined_full"]["item_files"]
    comb_leaf = s["combined_full"]["leaf_files"]

    def fmt_cell(block: dict[str, Any]) -> str:
        return f"{block['hits']}/{block['hits'] + block['misses']} ({block['recall_pct']:.2f}%)"

    def fmt_miss(block: dict[str, Any]) -> str:
        return f"**{block['misses']}/{block['hits'] + block['misses']} ({block['miss_rate_pct']:.2f}%)**"

    lines: list[str] = [
        "# Phase 1.1 — Historical File-Lookup Recall Ceiling (`impact(files)` & FTS5)",
        "",
        f"- **Generated by:** `src/eval/measure_impact_ceiling.py` (100% auto-generated from `reports/phase1/impact_recall_ceiling.json`, zero hand-edited tables)",
        f"- **Generated at:** `{payload['generated_at']}`",
        f"- **AR repo (`ar-agents-remember`):** `HEAD={payload['repos']['ar']['head_sha'][:12]}` (`{payload['repos']['ar']['head_date']}`) | cutoff `{payload['repos']['ar']['cutoff_sha'][:9]}` (`{payload['repos']['ar']['cutoff_date']}`)",
        f"- **RH repo (`ar-rh-proof-skeleton`):** `HEAD={payload['repos']['rh']['head_sha'][:12]}` (`{payload['repos']['rh']['head_date']}`)",
        f"- **Parity verification:** All {len(payload['parity_checks'])} sampled `git archive` snapshots matched `ProductBaselineIndex` 100.0% (`exact_match=True`).",
        "",
        "> [!IMPORTANT]",
        "> **Scope & Honest Caveats:**",
        "> 1. **Primary denominator** includes ONLY cross-commit events (`update`, `merge`, `supersede`, `duplicate`) where the ground-truth target invariant existed **LIVE** in the parent snapshot `P` before commit `C`.",
        "> 2. **Intra-leaf / squashed-PR supersedes & duplicates** (where both records were landed in the same squashed commit and the target did not yet exist in `P`) are excluded from the parent-snapshot denominator and audited separately in Section 5 so they are neither hidden nor falsely scored as `impact()` misses.",
        "> 3. **Two touched-file scopes are reported side-by-side:**",
        ">    - **`item_files` (Per-Invariant Anchors):** post-commit `onboarding/**/*.json` (`realizes`/`proves`) files anchoring the event's source invariant (exact match to `freeze_holdouts.py` / `prepare_stage2_pack.py`). *Caveat:* for in-place updates whose anchor file did not change, `item_files` includes the invariant's own anchor even if the leaf diff edited a different file.",
        ">    - **`leaf_files` (Leaf/Commit Touched Files):** all file paths recorded in commit `C`'s `knowledge/history/*.json` rows (`onboarding:`/`file:` subjects, `covers[].before/after.path`, `sources[].path`), falling back to commit `C`'s `onboarding/**/*.json` diff paths when history-row paths are absent. *Caveat:* reflects the whole leaf's touched files (the actual input to `knowledge_read(impact)` at the start of a Curator turn), so uncapped `impact(leaf_files)` returns a much larger candidate list (and suffers severe top-12 truncation).",
        "> 4. **Survivorship-Bias Caveat:** Git history records only updates, supersedes, merges, and duplicates that past Curators *actually noticed* (primarily via file-scoped `impact` + search). Undetected cross-file duplicates that past Curators missed never appear as historical update/duplicate commits — they remain live in memory as duplicate debt (which Plan 001 Phase 4 Track A Whole-Memory Consolidator measures directly).",
        "",
        "---",
        "",
        "## 1. Executive Headline — Exact Recall Ceiling Over File-Scoped Lookup",
        "",
        "### A. Per-Invariant Anchor Scope (`item_files`, matching `freeze_holdouts.py` / `run009`)",
        "",
        "| Slice | Events (N) | `impact` Uncapped Miss Ceiling | `impact` Top-12 Miss Ceiling | `FTS5` Top-8 Alone Recall | Full `A2` (`impact` Uncapped + `FTS5`) Miss Ceiling | `impact` Top-12 + `FTS5` Miss Ceiling | Median / P90 `impact` Cands |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    for label, d in [
        ("AR Pre-Cutoff (`<= efc680322`)", ar_pre_item),
        ("AR Post-Cutoff (`> efc680322`)", ar_post_item),
        ("AR Full History", ar_full_item),
        ("RH Full History", rh_full_item),
        ("**Combined Full (AR + RH)**", comb_item),
    ]:
        cs = d["impact_candidates_uncapped_stats"]
        lines.append(
            f"| {label} | {d['n']} | {fmt_miss(d['impact_uncapped'])} | {fmt_miss(d['impact_top12'])} "
            f"| {fmt_cell(d['fts5_top8_alone'])} | {fmt_miss(d['impact_uncapped_plus_fts5'])} "
            f"| {fmt_miss(d['impact_top12_plus_fts5'])} | {cs['median']} / {cs['p90']} |"
        )

    lines.extend(
        [
            "",
            "### B. Leaf / Commit Touched-Files Scope (`leaf_files`, whole-leaf `knowledge_read(impact)`)",
            "",
            "| Slice | Events (N) | `impact` Uncapped Miss Ceiling | `impact` Top-12 Miss Ceiling | `FTS5` Top-8 Alone Recall | Full `A2` (`impact` Uncapped + `FTS5`) Miss Ceiling | `impact` Top-12 + `FTS5` Miss Ceiling | Median / P90 `impact` Cands |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )

    for label, d in [
        ("AR Pre-Cutoff (`<= efc680322`)", ar_pre_leaf),
        ("AR Post-Cutoff (`> efc680322`)", ar_post_leaf),
        ("AR Full History", ar_full_leaf),
        ("RH Full History", rh_full_leaf),
        ("**Combined Full (AR + RH)**", comb_leaf),
    ]:
        cs = d["impact_candidates_uncapped_stats"]
        lines.append(
            f"| {label} | {d['n']} | {fmt_miss(d['impact_uncapped'])} | {fmt_miss(d['impact_top12'])} "
            f"| {fmt_cell(d['fts5_top8_alone'])} | {fmt_miss(d['impact_uncapped_plus_fts5'])} "
            f"| {fmt_miss(d['impact_top12_plus_fts5'])} | {cs['median']} / {cs['p90']} |"
        )

    lines.extend(
        [
            "",
            "### Key Decision Signal (Plan 001 Phase 1.1)",
            "",
            f"- **Over uncapped `impact(files)` alone (Combined Full, N={comb_item['n']}):** "
            f"miss ceiling is **{comb_item['impact_uncapped']['miss_rate_pct']:.2f}%** (`{comb_item['impact_uncapped']['misses']}/{comb_item['n']}`) under `item_files` "
            f"and **{comb_leaf['impact_uncapped']['miss_rate_pct']:.2f}%** (`{comb_leaf['impact_uncapped']['misses']}/{comb_leaf['n']}`) under `leaf_files` "
            f"(rising to **{ar_post_leaf['impact_uncapped']['miss_rate_pct']:.2f}%** on AR post-cutoff and **{rh_full_leaf['impact_uncapped']['miss_rate_pct']:.2f}%** on RH under `leaf_files`).",
            f"- **Over `impact(files)` top-12 alone (truncation cliff):** "
            f"Under `leaf_files`, uncapped `impact()` returns a median of **{comb_leaf['impact_candidates_uncapped_stats']['median']}** invariants (p90=**{comb_leaf['impact_candidates_uncapped_stats']['p90']}**, max=**{comb_leaf['impact_candidates_uncapped_stats']['max']}**) per leaf. "
            f"Capping `impact(leaf_files)` at top-12 misses **{comb_leaf['impact_top12']['miss_rate_pct']:.2f}% (`{comb_leaf['impact_top12']['misses']}/{comb_leaf['n']}`)** of ground-truth targets "
            f"(`{comb_leaf['impact_top12']['truncation_loss_count']}` pure top-12 truncation losses), whereas under tight per-item `item_files` top-12 loses `{comb_item['impact_top12']['truncation_loss_count']}` targets (`{comb_item['impact_top12']['truncation_loss_pct']:.2f}%`, max target rank `#{comb_item['target_rank_in_impact_when_hit']['max']}`).",
            f"- **Over `impact(files, top-12) + FTS5`:** "
            f"miss ceiling is **{comb_item['impact_top12_plus_fts5']['miss_rate_pct']:.2f}% (`{comb_item['impact_top12_plus_fts5']['misses']}/{comb_item['n']}`)** under `item_files` "
            f"and **{comb_leaf['impact_top12_plus_fts5']['miss_rate_pct']:.2f}% (`{comb_leaf['impact_top12_plus_fts5']['misses']}/{comb_leaf['n']}`)** under `leaf_files` (heavy rewrites dropped by both top-12 `impact` and top-8 `FTS5`).",
            f"- **Over full deterministic `A2` (`impact` uncapped + FTS5 top-8):** "
            f"FTS5 rescues `{comb_item['impact_uncapped_plus_fts5']['fts_rescued_over_impact_uncapped']}/{comb_item['impact_uncapped']['misses']}` `item_files` misses "
            f"and `{comb_leaf['impact_uncapped_plus_fts5']['fts_rescued_over_impact_uncapped']}/{comb_leaf['impact_uncapped']['misses']}` `leaf_files` misses, "
            f"leaving a **strict recall ceiling of {comb_item['impact_uncapped_plus_fts5']['miss_rate_pct']:.2f}% (`{comb_item['impact_uncapped_plus_fts5']['misses']}/{comb_item['n']}`)** under `item_files` "
            f"and **{comb_leaf['impact_uncapped_plus_fts5']['miss_rate_pct']:.2f}% (`{comb_leaf['impact_uncapped_plus_fts5']['misses']}/{comb_leaf['n']}`)** under `leaf_files` on historically realized updates.",
            f"- **Implication for System 1's product role:** On historically realized per-leaf updates, uncapped `impact(files) + FTS5` already reaches **{comb_item['impact_uncapped_plus_fts5']['recall_pct']:.2f}%** (`item_files`) / **{comb_leaf['impact_uncapped_plus_fts5']['recall_pct']:.2f}%** (`leaf_files`) recall — meaning System 1's primary value in live curation is **not** discovering missed single-leaf updates over uncapped `A2`, but rather **(1) fast-path triage/reranking over bloated `impact(leaf_files)` candidate sets** (collapsing median {comb_leaf['impact_candidates_uncapped_stats']['median']} / p90 {comb_leaf['impact_candidates_uncapped_stats']['p90']} candidates to the 1–2 real colliding rules and gating `NO_OP`s) and **(2) whole-memory background Consolidation** to surface undetected cross-file duplicate debt invisible to per-leaf history.",
            "",
            "---",
            "",
            "## 2. Event Inventory & Breakdown by Event Type / History Effect",
            "",
            "| Slice | Total Primary (Cross-Commit Live in `P`) | `update` | `merge` | `supersede` (Cross-Commit) | `duplicate` (Cross-Commit) | Intra-Leaf `supersede` (Excluded from `P`) | Intra-Leaf `duplicate` (Excluded from `P`) | Supplementary `retire_obsolete` |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )

    inv_counts = payload["event_inventory"]
    for label, k in [
        ("AR Pre-Cutoff (`<= efc680322`)", "ar_pre_cutoff"),
        ("AR Post-Cutoff (`> efc680322`)", "ar_post_cutoff"),
        ("AR Full History", "ar_full"),
        ("RH Full History", "rh_full"),
        ("**Combined Full (AR + RH)**", "combined_full"),
    ]:
        ic = inv_counts[k]
        lines.append(
            f"| {label} | {ic['primary_total']} | {ic['update']} | {ic['merge']} | {ic['supersede']} | {ic['duplicate']} "
            f"| {ic['supersede_intra_leaf']} | {ic['duplicate_intra_leaf']} | {ic['retire_obsolete']} |"
        )

    lines.extend(
        [
            "",
            "### Breakdown by `knowledge/history/*.json` Effect (Combined Full Primary Events)",
            "",
            "| Effect | N | `item_files` `impact` Uncapped Recall | `item_files` Full `A2` Recall | `leaf_files` `impact` Uncapped Recall | `leaf_files` `impact` Top-12 Recall | `leaf_files` Full `A2` Recall |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for eff, blk in payload["by_effect_combined"].items():
        it = blk["item_files"]
        lf = blk["leaf_files"]
        lines.append(
            f"| `{eff}` | {it['n']} | {fmt_cell(it['impact_uncapped'])} | {fmt_cell(it['impact_uncapped_plus_fts5'])} "
            f"| {fmt_cell(lf['impact_uncapped'])} | {fmt_cell(lf['impact_top12'])} | {fmt_cell(lf['impact_uncapped_plus_fts5'])} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Exact Miss Categorization (Combined Full AR + RH)",
            "",
            "### A. `item_files` Scope Miss Breakdown",
            "",
            "| Retrieval Mode | Total Misses | Category | Count | Share of Total N |",
            "| --- | ---: | --- | ---: | ---: |",
        ]
    )
    for mode_label, mkey, total_m in [
        ("`impact(item_files)` Uncapped", "impact_uncapped", comb_item["impact_uncapped"]["misses"]),
        ("`impact(item_files)` Top-12", "impact_top12", comb_item["impact_top12"]["misses"]),
        ("Full `A2` (`impact` Uncapped + `FTS5`)", "impact_uncapped_plus_fts5", comb_item["impact_uncapped_plus_fts5"]["misses"]),
    ]:
        cats = comb_item["miss_breakdown"][mkey]
        if not cats:
            lines.append(f"| {mode_label} | 0 | *(none)* | 0 | 0.00% |")
        else:
            for cat, cnt in cats.items():
                lines.append(f"| {mode_label} | {total_m} | `{cat}` | {cnt} | {pct(cnt, comb_item['n']):.2f}% |")

    lines.extend(
        [
            "",
            "### B. `leaf_files` Scope Miss Breakdown",
            "",
            "| Retrieval Mode | Total Misses | Category | Count | Share of Total N |",
            "| --- | ---: | --- | ---: | ---: |",
        ]
    )
    for mode_label, mkey, total_m in [
        ("`impact(leaf_files)` Uncapped", "impact_uncapped", comb_leaf["impact_uncapped"]["misses"]),
        ("`impact(leaf_files)` Top-12", "impact_top12", comb_leaf["impact_top12"]["misses"]),
        ("Full `A2` (`impact` Uncapped + `FTS5`)", "impact_uncapped_plus_fts5", comb_leaf["impact_uncapped_plus_fts5"]["misses"]),
    ]:
        cats = comb_leaf["miss_breakdown"][mkey]
        if not cats:
            lines.append(f"| {mode_label} | 0 | *(none)* | 0 | 0.00% |")
        else:
            for cat, cnt in cats.items():
                lines.append(f"| {mode_label} | {total_m} | `{cat}` | {cnt} | {pct(cnt, comb_leaf['n']):.2f}% |")

    # Section 4: Concrete missed examples
    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Concrete Missed Examples",
            "",
            "### A. Every Event Missed by Full `A2` (`impact(item_files)` Uncapped + `FTS5` Top-8)",
            "",
        ]
    )
    ex_item_a2 = payload["concrete_examples"]["item_files"]["all_missed_by_impact_uncapped_plus_fts5"]
    if not ex_item_a2:
        lines.append("*(0 events missed by Full `A2` under `item_files`.)*")
    else:
        lines.append("| Repo / Era | Commit | Type | Target (`Source`) | Miss Category | Word Overlap | FTS Rank (Uncapped) | Pre Files -> Query Files | Excerpt (Target -> Query) |")
        lines.append("| --- | --- | --- | --- | --- | ---: | ---: | --- | --- |")
        for ex in ex_item_a2:
            id_col = f"`{ex['target_inv_id']}`" if ex["source_inv_id"] == ex["target_inv_id"] else f"`{ex['target_inv_id']}` (`{ex['source_inv_id']}`)"
            pf = ", ".join(f"`{p}`" for p in ex["pre_files_sample"][:2]) or "*(unanchored)*"
            qf = ", ".join(f"`{p}`" for p in ex["query_files_sample"][:2]) or "*(none)*"
            t_ex = ex["target_statement_excerpt"].replace("|", "/").replace("\n", " ")[:75]
            q_ex = ex["query_statement_excerpt"].replace("|", "/").replace("\n", " ")[:75]
            fr = str(ex["fts_rank_uncapped"]) if ex["fts_rank_uncapped"] is not None else "none"
            lines.append(
                f"| {ex['repo']}/{ex['era']} | `{ex['commit_sha']}` | `{ex['event_type']}` | {id_col} "
                f"| `{ex['full_a2_miss_category']}` | {ex['word_overlap_ratio']:.2f} | {fr} | {pf} -> {qf} | {t_ex}... -> {q_ex}... |"
            )

    lines.extend(
        [
            "",
            "### B. Every Event Missed by Full `A2` (`impact(leaf_files)` Uncapped + `FTS5` Top-8)",
            "",
        ]
    )
    ex_leaf_a2 = payload["concrete_examples"]["leaf_files"]["all_missed_by_impact_uncapped_plus_fts5"]
    if not ex_leaf_a2:
        lines.append("*(0 events missed by Full `A2` under `leaf_files`.)*")
    else:
        lines.append("| Repo / Era | Commit | Type | Target (`Source`) | Miss Category | Word Overlap | FTS Rank (Uncapped) | Pre Files (n) / Leaf Files (n) | Excerpt (Target -> Query) |")
        lines.append("| --- | --- | --- | --- | --- | ---: | ---: | --- | --- |")
        for ex in ex_leaf_a2:
            id_col = f"`{ex['target_inv_id']}`" if ex["source_inv_id"] == ex["target_inv_id"] else f"`{ex['target_inv_id']}` (`{ex['source_inv_id']}`)"
            t_ex = ex["target_statement_excerpt"].replace("|", "/").replace("\n", " ")[:75]
            q_ex = ex["query_statement_excerpt"].replace("|", "/").replace("\n", " ")[:75]
            fr = str(ex["fts_rank_uncapped"]) if ex["fts_rank_uncapped"] is not None else "none"
            lines.append(
                f"| {ex['repo']}/{ex['era']} | `{ex['commit_sha']}` | `{ex['event_type']}` | {id_col} "
                f"| `{ex['full_a2_miss_category']}` | {ex['word_overlap_ratio']:.2f} | {fr} | {ex['pre_files_count']} / {ex['query_files_count']} | {t_ex}... -> {q_ex}... |"
            )

    lines.extend(
        [
            "",
            "### C. All Events Missed by `impact(item_files)` Uncapped (Including Those Rescued by `FTS5`)",
            "",
        ]
    )
    ex_item_imp = payload["concrete_examples"]["item_files"]["all_missed_by_impact_uncapped"]
    if not ex_item_imp:
        lines.append("*(0 events missed.)*")
    else:
        lines.append("| Repo / Era | Commit | Type | Target (`Source`) | `impact` Miss Category | Rescued by `FTS5`? | Pre Files -> Query Files |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for ex in ex_item_imp[:30]:
            id_col = f"`{ex['target_inv_id']}`" if ex["source_inv_id"] == ex["target_inv_id"] else f"`{ex['target_inv_id']}` (`{ex['source_inv_id']}`)"
            pf = ", ".join(f"`{p}`" for p in ex["pre_files_sample"][:2]) or "*(unanchored)*"
            qf = ", ".join(f"`{p}`" for p in ex["query_files_sample"][:2]) or "*(none)*"
            resc = f"YES (rank #{ex['fts_rank_top8']})" if ex["fts_rank_top8"] is not None else f"NO (uncapped rank={ex['fts_rank_uncapped']})"
            lines.append(
                f"| {ex['repo']}/{ex['era']} | `{ex['commit_sha']}` | `{ex['event_type']}` | {id_col} "
                f"| `{ex['impact_uncapped_miss_category']}` | {resc} | {pf} -> {qf} |"
            )
        if len(ex_item_imp) > 30:
            lines.append(f"\n*(Showing first 30 of {len(ex_item_imp)} `impact(item_files)` misses; full list in `impact_recall_ceiling.json`.)*")

    lines.extend(
        [
            "",
            "### D. All Events Missed by `impact(leaf_files)` Uncapped (Cross-File Leaf Edits & Unanchored Leaves)",
            "",
        ]
    )
    ex_leaf_imp = payload["concrete_examples"]["leaf_files"]["all_missed_by_impact_uncapped"]
    if not ex_leaf_imp:
        lines.append("*(0 events missed.)*")
    else:
        lines.append("| Repo / Era | Commit | Type / Effect | Target | `impact` Miss Category | Rescued by `FTS5`? | Pre Files -> Sample Leaf Files |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for ex in ex_leaf_imp:
            pf = ", ".join(f"`{p}`" for p in ex["pre_files_sample"][:2]) or "*(unanchored)*"
            qf = ", ".join(f"`{p}`" for p in ex["query_files_sample"][:2]) or "*(none)*"
            resc = f"YES (rank #{ex['fts_rank_top8']})" if ex["fts_rank_top8"] is not None else f"NO (uncapped rank={ex['fts_rank_uncapped']})"
            lines.append(
                f"| {ex['repo']}/{ex['era']} | `{ex['commit_sha']}` | `{ex['event_type']}/{ex['history_effect']}` | `{ex['target_inv_id']}` "
                f"| `{ex['impact_uncapped_miss_category']}` | {resc} | {pf} -> {qf} |"
            )

    lines.extend(
        [
            "",
            "### E. All Events Missed by `FTS5` Top-8 Alone (Heavy Paraphrases / Low Lexical Overlap)",
            "",
        ]
    )
    ex_fts = payload["concrete_examples"]["leaf_files"]["all_missed_by_fts5_top8"]
    if not ex_fts:
        lines.append("*(0 events missed by `FTS5` top-8 alone.)*")
    else:
        lines.append("| Repo / Era | Commit | Target | Word Overlap | FTS Uncapped Rank | Leaf `impact` Rank | Missed `top-12 + FTS5`? | Excerpt (Target -> Query) |")
        lines.append("| --- | --- | --- | ---: | ---: | --- | --- | --- |")
        for ex in ex_fts:
            fr = f"#{ex['fts_rank_uncapped']}" if ex["fts_rank_uncapped"] is not None else "none"
            ir = f"#{ex['rank_in_impact']}/{ex['impact_candidates_uncapped']}" if ex["rank_in_impact"] is not None else "miss"
            m12 = "**YES**" if ex["rank_in_impact"] is None or ex["rank_in_impact"] > 12 else "no"
            t_ex = ex["target_statement_excerpt"].replace("|", "/").replace("\n", " ")[:65]
            q_ex = ex["query_statement_excerpt"].replace("|", "/").replace("\n", " ")[:65]
            lines.append(
                f"| {ex['repo']}/{ex['era']} | `{ex['commit_sha']}` | `{ex['target_inv_id']}` | {ex['word_overlap_ratio']:.2f} "
                f"| {fr} | {ir} | {m12} | {t_ex}... -> {q_ex}... |"
            )

    lines.extend(
        [
            "",
            "### F. Sample Top-12 Truncation Losses (`impact(leaf_files)` Hit Uncapped, Dropped at Top-12)",
            "",
            "| Repo / Era | Commit | Type | Target | Uncapped `impact` Cands | Target Rank in `impact` | `FTS5` Top-8 Rank |",
            "| --- | --- | --- | --- | ---: | ---: | ---: |",
        ]
    )
    for ex in payload["concrete_examples"]["leaf_files"]["sample_top12_truncation_misses"][:10]:
        fr = f"#{ex['fts_rank_top8']}" if ex["fts_rank_top8"] is not None else "miss"
        lines.append(
            f"| {ex['repo']}/{ex['era']} | `{ex['commit_sha']}` | `{ex['event_type']}` | `{ex['target_inv_id']}` "
            f"| {ex['impact_candidates_uncapped']} | #{ex['rank_in_impact']} | {fr} |"
        )

    # Section 5: Intra-leaf squashed supersedes & duplicates
    il_sum = payload["intra_leaf_audit"]
    lines.extend(
        [
            "",
            "---",
            "",
            "## 5. Supplementary Audit — Intra-Leaf / Squashed-PR Supersedes & Duplicates",
            "",
            "In `ar-agents-remember`, several PR commits landed both a superseded/duplicate invariant (drafted in an earlier attempt) and its canonical successor in the **same squashed commit** (`target` absent from parent snapshot `P`). They are excluded from the parent-snapshot denominator above and audited at the pair level here:",
            "",
            "| Category | Count | Pairs Sharing `>= 1` Anchored/Covered File | Pairs with `0` Shared Files | Pairs with `>= 1` FTS Token Overlap | Median Word Overlap |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for k, blk in il_sum["by_type"].items():
        lines.append(
            f"| `{k}` | {blk['count']} | {blk['shared_files_ge_1']} | {blk['shared_files_eq_0']} "
            f"| {blk['fts_token_overlap_ge_1']} | {blk['median_word_overlap']:.3f} |"
        )
    if il_sum["non_inv_duplicate_notes"]:
        lines.append("")
        lines.append(
            f"- **Non-invariant duplicate note:** {len(il_sum['non_inv_duplicate_notes'])} retired invariant(s) were withdrawn as duplicates of non-invariant records "
            + ", ".join(f"`{x['source_inv_id']}` (`{x['commit_sha'][:9]}`)" for x in il_sum["non_inv_duplicate_notes"])
            + "."
        )

    # Section 6: Supplementary retire_obsolete stratum
    ret_s = payload["supplementary_retire_obsolete"]
    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Supplementary Stratum — Obsolete-Code Retirements (`live -> retired`)",
            "",
            "Non-supersede, non-duplicate retirements where an existing live invariant in `P` was retired in `C` because its code/feature was removed:",
            "",
            "| Scope | Events (N) | `impact` Uncapped Recall (Miss Ceiling) | `impact` Top-12 Recall (Miss Ceiling) | Full `A2` (`impact` + `FTS5`) Recall (Miss Ceiling) |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for sc_name, sc_key in [("`item_files` (retire covers / pre-anchors)", "item_files"), ("`leaf_files` (leaf touched files)", "leaf_files")]:
        b = ret_s["combined_full"][sc_key]
        if b["n"] > 0:
            lines.append(
                f"| {sc_name} | {b['n']} | {fmt_cell(b['impact_uncapped'])} / {fmt_miss(b['impact_uncapped'])} "
                f"| {fmt_cell(b['impact_top12'])} / {fmt_miss(b['impact_top12'])} "
                f"| {fmt_cell(b['impact_uncapped_plus_fts5'])} / {fmt_miss(b['impact_uncapped_plus_fts5'])} |"
            )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 7. Extraction & Verification Details",
            "",
            "- **Read-only access:** Both `../ar-coordination/memory-repos/ar-agents-remember` and `../ar-coordination/memory-repos/ar-rh-proof-skeleton` were queried strictly via read-only `git` commands (`log`, `rev-list`, `diff-tree`, `ls-tree`, `cat-file --batch`, `archive` into temp dirs).",
            f"- **Runtime & snapshots indexed:** AR indexed `{payload['repos']['ar']['unique_parent_snapshots_indexed']}` unique parent snapshots (`{payload['repos']['ar']['commits_scanned_touching_invariants']}` invariant-touching commits); RH indexed `{payload['repos']['rh']['unique_parent_snapshots_indexed']}` unique parent snapshots (`{payload['repos']['rh']['commits_scanned_touching_invariants']}` commits); total runtime `{payload['runtime_sec']:.2f}s`.",
            "- **FTS5 parity:** Uses `product_baseline._extract_fts_tokens` (max 24 OR terms, code identifiers prioritized) and SQLite FTS5 `bm25(inv_fts)` `LIMIT 8` verbatim.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    t0 = time.perf_counter()
    assert AR_REPO.is_dir(), f"Missing AR repo: {AR_REPO}"
    assert RH_REPO.is_dir(), f"Missing RH repo: {RH_REPO}"

    print("Scanning ar-agents-remember (read-only)...", flush=True)
    ar_data = scan_repo(AR_REPO, "ar", cutoff_sha=AR_CUTOFF_SHA)
    print(
        f"  AR done: {len(ar_data['primary_events'])} primary events, "
        f"{len(ar_data['retire_obsolete_events'])} retire_obsolete, "
        f"{len(ar_data['intra_leaf_events'])} intra-leaf | "
        f"{ar_data['unique_parent_snapshots_indexed']} parent snapshots",
        flush=True,
    )

    print("Scanning ar-rh-proof-skeleton (read-only)...", flush=True)
    rh_data = scan_repo(RH_REPO, "rh", cutoff_sha=None)
    print(
        f"  RH done: {len(rh_data['primary_events'])} primary events, "
        f"{len(rh_data['retire_obsolete_events'])} retire_obsolete, "
        f"{len(rh_data['intra_leaf_events'])} intra-leaf | "
        f"{rh_data['unique_parent_snapshots_indexed']} parent snapshots",
        flush=True,
    )

    ar_pre = [e for e in ar_data["primary_events"] if e["era"] == "pre_cutoff"]
    ar_post = [e for e in ar_data["primary_events"] if e["era"] == "post_cutoff"]
    ar_full = ar_data["primary_events"]
    rh_full = rh_data["primary_events"]
    comb_full = ar_full + rh_full

    slices = {
        "ar_pre_cutoff": ar_pre,
        "ar_post_cutoff": ar_post,
        "ar_full": ar_full,
        "rh_full": rh_full,
        "combined_full": comb_full,
    }
    summaries = {
        k: {
            "item_files": summarize_events(evts, "item_files"),
            "leaf_files": summarize_events(evts, "leaf_files"),
        }
        for k, evts in slices.items()
    }

    # Inventory counts per slice
    def inv_row(prim: list[dict[str, Any]], il: list[dict[str, Any]], ret: list[dict[str, Any]]) -> dict[str, int]:
        c_p = collections.Counter(e["event_type"] for e in prim)
        c_i = collections.Counter(e["event_type"] for e in il)
        return {
            "primary_total": len(prim),
            "update": c_p["update"],
            "merge": c_p["merge"],
            "supersede": c_p["supersede"],
            "duplicate": c_p["duplicate"],
            "supersede_intra_leaf": c_i["supersede_intra_leaf"],
            "duplicate_intra_leaf": c_i["duplicate_intra_leaf"],
            "retire_obsolete": len(ret),
        }

    ar_il_pre = [e for e in ar_data["intra_leaf_events"] if e["era"] == "pre_cutoff"]
    ar_il_post = [e for e in ar_data["intra_leaf_events"] if e["era"] == "post_cutoff"]
    ar_ret_pre = [e for e in ar_data["retire_obsolete_events"] if e["era"] == "pre_cutoff"]
    ar_ret_post = [e for e in ar_data["retire_obsolete_events"] if e["era"] == "post_cutoff"]

    event_inventory = {
        "ar_pre_cutoff": inv_row(ar_pre, ar_il_pre, ar_ret_pre),
        "ar_post_cutoff": inv_row(ar_post, ar_il_post, ar_ret_post),
        "ar_full": inv_row(ar_full, ar_data["intra_leaf_events"], ar_data["retire_obsolete_events"]),
        "rh_full": inv_row(rh_full, rh_data["intra_leaf_events"], rh_data["retire_obsolete_events"]),
        "combined_full": inv_row(
            comb_full,
            ar_data["intra_leaf_events"] + rh_data["intra_leaf_events"],
            ar_data["retire_obsolete_events"] + rh_data["retire_obsolete_events"],
        ),
    }

    # Breakdown by history effect across combined full primary events
    by_eff_groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for e in comb_full:
        by_eff_groups[e["history_effect"]].append(e)
    by_effect_combined = {
        eff: {
            "item_files": summarize_events(evts, "item_files"),
            "leaf_files": summarize_events(evts, "leaf_files"),
        }
        for eff, evts in sorted(by_eff_groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    }

    # Intra-leaf audit summary
    all_il = ar_data["intra_leaf_events"] + rh_data["intra_leaf_events"]
    il_by_type: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for x in all_il:
        il_by_type[x["event_type"]].append(x)
    il_summary_by_type = {}
    for k, lst in sorted(il_by_type.items()):
        il_summary_by_type[k] = {
            "count": len(lst),
            "shared_files_ge_1": sum(1 for x in lst if x["shared_files_count"] >= 1),
            "shared_files_eq_0": sum(1 for x in lst if x["shared_files_count"] == 0),
            "fts_token_overlap_ge_1": sum(1 for x in lst if x["fts_token_overlap_count"] >= 1),
            "median_word_overlap": round(statistics.median([x["word_overlap_ratio"] for x in lst]), 4) if lst else 0.0,
        }

    # Supplementary retire_obsolete summaries
    comb_ret = ar_data["retire_obsolete_events"] + rh_data["retire_obsolete_events"]
    supp_retire = {
        "ar_pre_cutoff": {
            "item_files": summarize_events(ar_ret_pre, "item_files"),
            "leaf_files": summarize_events(ar_ret_pre, "leaf_files"),
        },
        "ar_post_cutoff": {
            "item_files": summarize_events(ar_ret_post, "item_files"),
            "leaf_files": summarize_events(ar_ret_post, "leaf_files"),
        },
        "combined_full": {
            "item_files": summarize_events(comb_ret, "item_files"),
            "leaf_files": summarize_events(comb_ret, "leaf_files"),
        },
    }

    runtime_sec = round(time.perf_counter() - t0, 2)

    payload = {
        "schema": "ar-phase1-impact-recall-ceiling/v1",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "runtime_sec": runtime_sec,
        "extraction_methodology": {
            "item_files": "Post-commit onboarding/**/*.json (`realizes`/`proves`) anchored code paths for the event's source invariant (matches `freeze_holdouts.py` / `prepare_stage2_pack.py`).",
            "leaf_files": "Leaf-level touched code paths from commit `C`'s `knowledge/history/*.json` rows (`onboarding:`/`file:` subjects + `covers[].before/after.path` + `sources[].path`), falling back to commit `C`'s `onboarding/**/*.json` sidecar diff paths when history-row paths are absent.",
            "fts5": "Verbatim `ProductBaselineIndex.search_fts(query_statement, top_k=8)` using `_extract_fts_tokens(..., max_terms=24)` and SQLite FTS5 BM25.",
            "parent_snapshot_rule": "Primary denominator includes only cross-commit events whose target invariant existed LIVE in parent snapshot `P`. Intra-leaf squashed supersedes/duplicates are audited separately.",
        },
        "parity_checks": ar_data["parity_checks"] + rh_data["parity_checks"],
        "repos": {
            "ar": {k: v for k, v in ar_data.items() if k not in ("primary_events", "retire_obsolete_events", "intra_leaf_events", "non_inv_duplicate_notes")},
            "rh": {k: v for k, v in rh_data.items() if k not in ("primary_events", "retire_obsolete_events", "intra_leaf_events", "non_inv_duplicate_notes")},
        },
        "event_inventory": event_inventory,
        "summaries": summaries,
        "by_effect_combined": by_effect_combined,
        "concrete_examples": {
            "item_files": select_concrete_examples(comb_full, "item_files"),
            "leaf_files": select_concrete_examples(comb_full, "leaf_files"),
        },
        "intra_leaf_audit": {
            "by_type": il_summary_by_type,
            "events": all_il,
            "non_inv_duplicate_notes": ar_data["non_inv_duplicate_notes"] + rh_data["non_inv_duplicate_notes"],
        },
        "supplementary_retire_obsolete": supp_retire,
        "all_primary_events": comb_full,
        "all_retire_obsolete_events": comb_ret,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    OUT_MD.write_text(render_markdown(payload) + "\n", encoding="utf-8")

    print(f"\nWrote {OUT_JSON.relative_to(PROJECT_ROOT)} and {OUT_MD.relative_to(PROJECT_ROOT)} in {runtime_sec:.2f}s")
    for k in ("ar_pre_cutoff", "ar_post_cutoff", "ar_full", "rh_full", "combined_full"):
        it = summaries[k]["item_files"]
        lf = summaries[k]["leaf_files"]
        print(
            f"  [{k}] N={it['n']} | item_files miss: uncapped={it['impact_uncapped']['miss_rate_pct']}% "
            f"top12={it['impact_top12']['miss_rate_pct']}% fullA2={it['impact_uncapped_plus_fts5']['miss_rate_pct']}% | "
            f"leaf_files miss: uncapped={lf['impact_uncapped']['miss_rate_pct']}% "
            f"top12={lf['impact_top12']['miss_rate_pct']}% fullA2={lf['impact_uncapped_plus_fts5']['miss_rate_pct']}%"
        )


if __name__ == "__main__":
    main()
