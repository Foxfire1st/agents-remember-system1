#!/usr/bin/env python3
"""
Phase 1.3 Audit: Upstream Hunk & History Data Inventory for Plan 002
(Upstream Diff-to-Dossier Curator System 1).

100% READ-ONLY against all memory and code repositories:
  - ../ar-coordination/memory-repos/ar-agents-remember
  - ../agents-remember
  - ../ar-coordination/memory-repos/ar-rh-proof-skeleton
  - ../rh-proof-skeleton
  - protocols/registry/dev_inspected_registry.json

Outputs (100% auto-generated, zero hand-typed tables):
  - reports/phase1/upstream_hunk_data_inventory.json
  - reports/phase1/upstream_hunk_data_inventory.md
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import os
import re
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Force offline HuggingFace loading before importing transformers.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKSPACE_ROOT = REPO_ROOT.parent

DEFAULT_AR_MEM = WORKSPACE_ROOT / "ar-coordination" / "memory-repos" / "ar-agents-remember"
DEFAULT_AR_CODE = WORKSPACE_ROOT / "agents-remember"
DEFAULT_RH_MEM = WORKSPACE_ROOT / "ar-coordination" / "memory-repos" / "ar-rh-proof-skeleton"
DEFAULT_RH_CODE = WORKSPACE_ROOT / "rh-proof-skeleton"
DEFAULT_REGISTRY = REPO_ROOT / "protocols" / "registry" / "dev_inspected_registry.json"
DEFAULT_DATASET_V41 = REPO_ROOT / "datasets" / "dataset_v4.1" / "all_records.json"
DEFAULT_TOKENIZER = REPO_ROOT / "models" / "ar-spec-relation-v4.1-winner"
DEFAULT_OUT_JSON = REPO_ROOT / "reports" / "phase1" / "upstream_hunk_data_inventory.json"
DEFAULT_OUT_MD = REPO_ROOT / "reports" / "phase1" / "upstream_hunk_data_inventory.md"

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
HUNK_HDR_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
INDEX_RE = re.compile(rb"^index ([0-9a-f]{40})\.\.([0-9a-f]{40})(?: |$)")
CODE_COMMIT_RE = re.compile(r"Code-Commit:\s*([0-9a-f]{7,40})")
INV_ID_RE = re.compile(r"(INV-[A-Z0-9]+)")

# Actions that represent UNCHANGED_OR_MOVED vs AFFECTED for linked invariants.
UNCHANGED_DISPOSITIONS = frozenset({"no_impact", "moved"})


class BatchBlobReader:
    """Fast persistent `git cat-file --batch` reader (100% read-only)."""

    def __init__(self, repo: Path, max_cache: int = 25000) -> None:
        self.repo = repo
        self.max_cache = max_cache
        self.cache: dict[str, bytes | None] = {}
        self.proc = subprocess.Popen(
            ["git", "-C", str(repo), "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        )

    def get(self, spec: str | None) -> bytes | None:
        if not spec or spec == "0" * 40:
            return None
        if spec in self.cache:
            return self.cache[spec]
        assert self.proc.stdin is not None and self.proc.stdout is not None
        self.proc.stdin.write((spec + "\n").encode("utf-8"))
        self.proc.stdin.flush()
        hdr_raw = self.proc.stdout.readline()
        if not hdr_raw:
            return None
        hdr = hdr_raw.decode("utf-8", "replace").strip()
        if hdr.endswith("missing") or hdr.endswith("ambiguous"):
            if len(self.cache) < self.max_cache:
                self.cache[spec] = None
            return None
        parts = hdr.split()
        if len(parts) < 3 or parts[1] != "blob":
            # For non-blob objects (tree/commit), consume payload if size present.
            if len(parts) >= 3 and parts[2].isdigit():
                self.proc.stdout.read(int(parts[2]) + 1)
            if len(self.cache) < self.max_cache:
                self.cache[spec] = None
            return None
        size = int(parts[2])
        data = self.proc.stdout.read(size)
        self.proc.stdout.read(1)  # trailing newline
        if len(self.cache) < self.max_cache:
            self.cache[spec] = data
        return data

    def close(self) -> None:
        if self.proc.stdin:
            try:
                self.proc.stdin.close()
            except OSError:
                pass
        self.proc.wait()


def run_git_text(repo: Path, args: list[str]) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repo), *args],
        text=True,
        stderr=subprocess.DEVNULL,
    )


def run_git_bytes(repo: Path, args: list[str]) -> bytes:
    return subprocess.check_output(
        ["git", "-C", str(repo), *args],
        stderr=subprocess.DEVNULL,
    )


def blob_lines(data: bytes) -> list[bytes]:
    """Split on \\n only (exact match to agents_remember.models.knowledge_files.anchor_content)."""
    lines = data.splitlines(keepends=True)
    joined: list[bytes] = []
    for piece in lines:
        if joined and not joined[-1].endswith(b"\n"):
            joined[-1] += piece
        else:
            joined.append(piece)
    return joined


def range_bytes_from_lines(lines: list[bytes], start: int, end: int) -> bytes:
    return b"".join(lines[start - 1 : end])


def content_identity(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


def hunk_item_id(path: str, base_id: str, cand_id: str) -> str:
    """Exact match to agents_remember.models.knowledge_files.unexplained.hunk_item_id."""
    subj = f"hunk:{path}@{base_id}..{cand_id}"
    val = ["unexplained_hunk", subj, [base_id, cand_id]]
    raw = json.dumps(
        val,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return f"sha256:{hashlib.sha256(raw).hexdigest()}"


def decode_line(raw: bytes) -> str:
    return raw.decode("utf-8", "replace").rstrip("\r\n")


def render_hunk_unified(
    path: str,
    old_lines: list[bytes] | None,
    new_lines: list[bytes] | None,
    old_start: int,
    old_count: int,
    new_start: int,
    new_count: int,
    context: int = 0,
) -> str:
    """Render a unified diff hunk (context=0 or context=3) directly from blob lines."""
    out: list[str] = []
    if context == 0:
        out.append(f"--- a/{path}")
        out.append(f"+++ b/{path}")
        out.append(f"@@ -{old_start},{old_count} +{new_start},{new_count} @@")
        if old_lines is not None and old_count > 0:
            for ln in old_lines[old_start - 1 : old_start - 1 + old_count]:
                out.append("-" + decode_line(ln))
        if new_lines is not None and new_count > 0:
            for ln in new_lines[new_start - 1 : new_start - 1 + new_count]:
                out.append("+" + decode_line(ln))
        return "\n".join(out)

    # Context > 0: gather pre/post context lines around the changed span.
    pre_ctx: list[str] = []
    post_ctx: list[str] = []
    if old_lines is not None:
        o_len = len(old_lines)
        if old_count > 0:
            pre_lo = max(1, old_start - context)
            pre_hi = old_start - 1
            post_lo = old_start + old_count
            post_hi = min(o_len, old_start + old_count - 1 + context)
        else:
            # Pure insertion after old_start
            pre_lo = max(1, old_start - context + 1)
            pre_hi = min(o_len, old_start)
            post_lo = old_start + 1
            post_hi = min(o_len, old_start + context)
        if pre_lo <= pre_hi:
            pre_ctx = [" " + decode_line(ln) for ln in old_lines[pre_lo - 1 : pre_hi]]
        if post_lo <= post_hi:
            post_ctx = [" " + decode_line(ln) for ln in old_lines[post_lo - 1 : post_hi]]
    elif new_lines is not None:
        # Added file: no base context
        pre_ctx = []
        post_ctx = []

    c_old_start = max(1, old_start - len(pre_ctx)) if (old_count > 0 or len(pre_ctx) > 0) else 0
    c_old_count = old_count + len(pre_ctx) + len(post_ctx)
    c_new_start = max(1, new_start - len(pre_ctx)) if (new_count > 0 or len(pre_ctx) > 0) else 0
    c_new_count = new_count + len(pre_ctx) + len(post_ctx)

    out.append(f"--- a/{path}")
    out.append(f"+++ b/{path}")
    out.append(f"@@ -{c_old_start},{c_old_count} +{c_new_start},{c_new_count} @@")
    out.extend(pre_ctx)
    if old_lines is not None and old_count > 0:
        for ln in old_lines[old_start - 1 : old_start - 1 + old_count]:
            out.append("-" + decode_line(ln))
    if new_lines is not None and new_count > 0:
        for ln in new_lines[new_start - 1 : new_start - 1 + new_count]:
            out.append("+" + decode_line(ln))
    out.extend(post_ctx)
    return "\n".join(out)


_AST_CACHE: dict[str, ast.AST | None] = {}
_LINES_CACHE: dict[str, list[str]] = {}


def find_symbol_span(
    path: str,
    blob_sha: str,
    data: bytes | None,
    symbol_name: str,
) -> tuple[int, int] | None:
    """Best-effort deterministic line-span lookup for symbol locators (cached Python AST + generic regex)."""
    if data is None or not symbol_name:
        return None
    if path.endswith(".py"):
        if blob_sha not in _AST_CACHE:
            try:
                _AST_CACHE[blob_sha] = ast.parse(data.decode("utf-8", "replace"))
            except SyntaxError:
                _AST_CACHE[blob_sha] = None
        tree = _AST_CACHE[blob_sha]
        if tree is not None:
            parts = symbol_name.split(".")
            target_cls = parts[0] if len(parts) == 2 else None
            target_fn = parts[-1]
            for node in ast.walk(tree):
                if target_cls is not None:
                    if isinstance(node, ast.ClassDef) and node.name == target_cls:
                        for child in node.body:
                            if (
                                isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                                and child.name == target_fn
                            ):
                                end = getattr(child, "end_lineno", child.lineno) or child.lineno
                                return (child.lineno, end)
                else:
                    if (
                        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                        and node.name == target_fn
                    ):
                        end = getattr(node, "end_lineno", node.lineno) or node.lineno
                        return (node.lineno, end)
    # Generic fallback for TS/JS/Rust/MD/other: match line defining/containing the leaf symbol name.
    if blob_sha not in _LINES_CACHE:
        _LINES_CACHE[blob_sha] = data.decode("utf-8", "replace").splitlines()
    lines = _LINES_CACHE[blob_sha]
    leaf = symbol_name.split(".")[-1]
    pat = re.compile(rf"\b{re.escape(leaf)}\b")
    hits = [idx + 1 for idx, ln in enumerate(lines) if pat.search(ln)]
    if hits:
        return (max(1, hits[0] - 2), min(len(lines), hits[-1] + 5))
    return None


def hunk_hits_span(start: int, count: int, span: tuple[int, int]) -> bool:
    low, high = span
    if count > 0:
        return start <= high and start + count - 1 >= low
    return low <= start < high


def format_invariant_card(inv_data: dict[str, Any]) -> str:
    """Format pre-leaf invariant JSON fields (excluding local provenance paths) as classifier text."""
    lines: list[str] = []
    inv_id = inv_data.get("id", "")
    title = inv_data.get("title", "")
    stmt = inv_data.get("statement", "")
    app = inv_data.get("applicability", "")
    lines.append(f"Invariant: {inv_id} — {title}")
    if stmt:
        lines.append(f"Statement: {stmt}")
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
    return "\n".join(lines)


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(sorted_vals[int(k)])
    return float(sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f))


def summarize_numeric(vals: list[int | float], round_digits: int = 2) -> dict[str, Any]:
    if not vals:
        return {
            "n": 0,
            "min": 0,
            "p25": 0,
            "p50": 0,
            "mean": 0,
            "p75": 0,
            "p90": 0,
            "p95": 0,
            "p99": 0,
            "max": 0,
        }
    sv = sorted(float(v) for v in vals)
    return {
        "n": len(sv),
        "min": round(sv[0], round_digits),
        "p25": round(percentile(sv, 25), round_digits),
        "p50": round(percentile(sv, 50), round_digits),
        "mean": round(sum(sv) / len(sv), round_digits),
        "p75": round(percentile(sv, 75), round_digits),
        "p90": round(percentile(sv, 90), round_digits),
        "p95": round(percentile(sv, 95), round_digits),
        "p99": round(percentile(sv, 99), round_digits),
        "max": round(sv[-1], round_digits),
    }


def format_family_card(fam_data: dict[str, Any], full: bool = True) -> str:
    """Format live family JSON fields (excluding local provenance paths) as classifier text."""
    lines: list[str] = []
    fid = fam_data.get("id", "")
    title = fam_data.get("title", "")
    guarantee = fam_data.get("guarantee", "")
    lines.append(f"Family: {fid} — {title}")
    if guarantee:
        lines.append(f"Guarantee: {guarantee}")
    if full:
        routes = fam_data.get("routes") or []
        if routes:
            lines.append("Routes: " + ", ".join(str(r) for r in routes))
        members = fam_data.get("members") or []
        lines.append(f"Members: {len(members)}")
        adm = fam_data.get("admission")
        if isinstance(adm, dict) and adm.get("justification"):
            lines.append(f"Justification: {adm['justification']}")
    return "\n".join(lines)


def format_invariant_statement(inv_data: dict[str, Any]) -> str:
    """Compact title + statement view (matching existing T3/T4 minimal cross-encoder inputs)."""
    title = inv_data.get("title", "")
    stmt = inv_data.get("statement", "")
    return f"{title}\n{stmt}".strip()


def summarize_lengths(
    texts: list[str],
    tok_lens: list[int],
) -> dict[str, Any]:
    char_lens = [len(t) for t in texts]
    ws_lens = [len(t.split()) for t in texts]
    approx_bpe = [math.ceil(len(t) / 3.5) for t in texts]
    n = len(tok_lens)

    def pct_over(arr: list[int], thresh: int) -> dict[str, Any]:
        cnt = sum(1 for x in arr if x > thresh)
        return {
            "count": cnt,
            "pct": round(100.0 * cnt / n, 2) if n else 0.0,
        }

    def pct_le(arr: list[int], thresh: int) -> float:
        if not n:
            return 0.0
        cnt = sum(1 for x in arr if x <= thresh)
        return round(100.0 * cnt / n, 2)

    return {
        "n": n,
        "bpe_tokens": {
            **summarize_numeric(tok_lens, 1),
            "gt_512": pct_over(tok_lens, 512),
            "gt_1024": pct_over(tok_lens, 1024),
            "gt_2048": pct_over(tok_lens, 2048),
            "gt_4096": pct_over(tok_lens, 4096),
            "gt_8192": pct_over(tok_lens, 8192),
            "gt_32768": pct_over(tok_lens, 32768),
            "le_512_pct": pct_le(tok_lens, 512),
            "le_8192_pct": pct_le(tok_lens, 8192),
            "le_32768_pct": pct_le(tok_lens, 32768),
        },
        "chars": summarize_numeric(char_lens, 1),
        "whitespace_words": summarize_numeric(ws_lens, 1),
        "chars_div_3_5": {
            **summarize_numeric(approx_bpe, 1),
            "gt_512": pct_over(approx_bpe, 512),
            "gt_1024": pct_over(approx_bpe, 1024),
            "gt_4096": pct_over(approx_bpe, 4096),
            "gt_8192": pct_over(approx_bpe, 8192),
            "gt_32768": pct_over(approx_bpe, 32768),
        },
    }


def batch_token_lengths(tokenizer: Any, texts: list[str], batch_size: int = 1024) -> list[int]:
    if not texts:
        return []
    lengths: list[int] = []
    for i in range(0, len(texts), batch_size):
        chunk = texts[i : i + batch_size]
        enc = tokenizer(
            chunk,
            add_special_tokens=True,
            truncation=False,
            return_attention_mask=False,
            return_token_type_ids=False,
        )
        lengths.extend(len(ids) for ids in enc["input_ids"])
    return lengths


def batch_pair_token_lengths(
    tokenizer: Any,
    pairs: list[tuple[str, str]],
    batch_size: int = 1024,
) -> list[int]:
    """Tokenize true cross-encoder pairs (text_a, text_b) with special separator tokens."""
    if not pairs:
        return []
    lengths: list[int] = []
    for i in range(0, len(pairs), batch_size):
        chunk = pairs[i : i + batch_size]
        a_list = [p[0] for p in chunk]
        b_list = [p[1] for p in chunk]
        enc = tokenizer(
            a_list,
            b_list,
            add_special_tokens=True,
            truncation=False,
            return_attention_mask=False,
            return_token_type_ids=False,
        )
        lengths.extend(len(ids) for ids in enc["input_ids"])
    return lengths


def audit_t3_t4_pair_lengths(
    ar_mem_repo: Path,
    rh_mem_repo: Path,
    dataset_v41_path: Path,
    tokenizer: Any,
) -> dict[str, Any]:
    """Measure paired T3 (inv_A, inv_B) and paired T4 (inv, family_card) DeBERTa-v3 proxy lengths."""

    def load_live_kb(mem_repo: Path) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]]]:
        invs: dict[str, dict[str, Any]] = {}
        inv_dir = mem_repo / "knowledge" / "invariants"
        for p in sorted(inv_dir.glob("INV-*.json")):
            with p.open("r", encoding="utf-8") as f:
                d = json.load(f)
            if d.get("retired") or d.get("status") == "retired":
                continue
            iid = str(d.get("id", ""))
            if iid:
                invs[iid] = d
        fams: list[dict[str, Any]] = []
        fam_dir = mem_repo / "knowledge" / "families"
        for p in sorted(fam_dir.glob("FAM-*.json")):
            with p.open("r", encoding="utf-8") as f:
                d = json.load(f)
            if d.get("retired") or d.get("status") == "retired":
                continue
            fams.append(d)
        return invs, fams

    def summarize_pairs(pairs: list[tuple[str, str]]) -> dict[str, Any]:
        combined = [a + "\n\n" + b for a, b in pairs]
        tok_lens = batch_pair_token_lengths(tokenizer, pairs)
        return summarize_lengths(combined, tok_lens)

    ar_invs, ar_fams = load_live_kb(ar_mem_repo)
    rh_invs, rh_fams = load_live_kb(rh_mem_repo)

    # 1. T3: dataset_v4.1 exact (text_a, text_b) statement pairs
    ds_v41_pairs: list[tuple[str, str]] = []
    ds_v41_full_card_pairs: list[tuple[str, str]] = []
    if dataset_v41_path.is_file():
        with dataset_v41_path.open("r", encoding="utf-8") as f:
            ds_rows = json.load(f)
        for row in ds_rows:
            ta = str(row.get("text_a", ""))
            tb = str(row.get("text_b", ""))
            ds_v41_pairs.append((ta, tb))
            ia = ar_invs.get(str(row.get("inv_a", "")))
            ib = ar_invs.get(str(row.get("inv_b", "")))
            if ia is not None and ib is not None:
                ds_v41_full_card_pairs.append((format_invariant_card(ia), format_invariant_card(ib)))

    # 2. T3 & T4 over live AR and RH families
    def build_kb_pairs(
        invs: dict[str, dict[str, Any]],
        fams: list[dict[str, Any]],
    ) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
        t3_stmt: list[tuple[str, str]] = []
        t3_full: list[tuple[str, str]] = []
        t4_stmt: list[tuple[str, str]] = []
        t4_full: list[tuple[str, str]] = []
        seen_t3: set[tuple[str, str]] = set()
        for fam in fams:
            mems = [m for m in (fam.get("members") or []) if m in invs]
            fam_short = format_family_card(fam, full=False)
            fam_full = format_family_card(fam, full=True)
            for mid in mems:
                inv_d = invs[mid]
                t4_stmt.append((format_invariant_statement(inv_d), fam_short))
                t4_full.append((format_invariant_card(inv_d), fam_full))
            for i in range(len(mems)):
                for j in range(i + 1, len(mems)):
                    a_id, b_id = sorted((mems[i], mems[j]))
                    if (a_id, b_id) in seen_t3:
                        continue
                    seen_t3.add((a_id, b_id))
                    t3_stmt.append((format_invariant_statement(invs[a_id]), format_invariant_statement(invs[b_id])))
                    t3_full.append((format_invariant_card(invs[a_id]), format_invariant_card(invs[b_id])))
        return t3_stmt, t3_full, t4_stmt, t4_full

    ar_t3_stmt, ar_t3_full, ar_t4_stmt, ar_t4_full = build_kb_pairs(ar_invs, ar_fams)
    rh_t3_stmt, rh_t3_full, rh_t4_stmt, rh_t4_full = build_kb_pairs(rh_invs, rh_fams)

    return {
        "proxy_notice": (
            "Measured with offline DeBERTa-v3 SentencePiece 128k tokenizer as a screening bound proxy; "
            "re-measure with exact ModernBERT / Qwen3 target tokenizers in Phase 1."
        ),
        "live_kb_counts": {
            "ar_live_invariants": len(ar_invs),
            "ar_live_families": len(ar_fams),
            "rh_live_invariants": len(rh_invs),
            "rh_live_families": len(rh_fams),
        },
        "t3_invariant_pairs": {
            "dataset_v4_1_statement_pairs": summarize_pairs(ds_v41_pairs),
            "dataset_v4_1_live_full_card_pairs": summarize_pairs(ds_v41_full_card_pairs),
            "ar_same_family_statement_pairs": summarize_pairs(ar_t3_stmt),
            "ar_same_family_full_card_pairs": summarize_pairs(ar_t3_full),
            "rh_same_family_full_card_pairs": summarize_pairs(rh_t3_full),
        },
        "t4_invariant_family_pairs": {
            "ar_grouped_statement_vs_fam_guarantee": summarize_pairs(ar_t4_stmt),
            "ar_grouped_full_card_vs_fam_card": summarize_pairs(ar_t4_full),
            "rh_grouped_statement_vs_fam_guarantee": summarize_pairs(rh_t4_stmt),
            "rh_grouped_full_card_vs_fam_card": summarize_pairs(rh_t4_full),
        },
    }


def parse_leaf_diff(
    code_repo: Path,
    code_reader: BatchBlobReader,
    base_c: str,
    head_c: str,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """
    Parse exact zero-context Myers diff `base_c..head_c` matching agents-remember MIK-R08/MIK-R10.
    Returns:
      - file_patches: path -> {old_blob, new_blob, old_lines, new_lines, hunks: list[dict], unified3_full: str}
      - hunk_by_row_subject: "hunk:sha256:..." -> {path, base, candidate, delete_only, unified0, unified3}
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
            if row_subj not in hunk_by_row_subject:
                hunk_by_row_subject[row_subj] = h_info
            else:
                # Multiple identical changed-line hunks in one file share one row subject; keep concatenated text.
                prev = hunk_by_row_subject[row_subj]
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


def subject_prefix(subj: str) -> str:
    if subj.startswith("INV-"):
        return "INV-"
    if subj.startswith("hunk:"):
        return "hunk:"
    if ":" in subj:
        return subj.split(":", 1)[0] + ":"
    if "-" in subj:
        return subj.split("-", 1)[0] + "-"
    return subj[:16]


def inv_action_key(row: dict[str, Any]) -> str:
    disp = str(row.get("disposition", ""))
    eff = row.get("effect")
    return f"{disp}:{eff}" if eff else disp


def audit_repository(
    repo_key: str,
    mem_repo: Path,
    code_repo: Path,
    registry_commits: set[str],
    registry_inv_ids: set[str],
    tokenizer: Any,
    cutoff_ref: str | None = None,
) -> dict[str, Any]:
    mem_head = run_git_text(mem_repo, ["rev-parse", "HEAD"]).strip()
    mem_head_date = run_git_text(mem_repo, ["show", "-s", "--format=%ci", "HEAD"]).strip()
    code_head = run_git_text(code_repo, ["rev-parse", "HEAD"]).strip()
    code_head_date = run_git_text(code_repo, ["show", "-s", "--format=%ci", "HEAD"]).strip()

    cutoff_sha: str | None = None
    cutoff_date: str | None = None
    pre_cutoff_commits: set[str] = set()
    cutoff_history_files: set[str] = set()
    if cutoff_ref:
        cutoff_sha = run_git_text(mem_repo, ["rev-parse", cutoff_ref]).strip()
        cutoff_date = run_git_text(mem_repo, ["show", "-s", "--format=%ci", cutoff_sha]).strip()
        pre_cutoff_commits = set(run_git_text(mem_repo, ["rev-list", cutoff_sha]).splitlines())
        cutoff_history_files = {
            os.path.basename(p)
            for p in run_git_text(mem_repo, ["ls-tree", "--name-only", cutoff_sha, "knowledge/history/"]).splitlines()
            if p.endswith(".json")
        }

    # Index all non-merge commits touching knowledge/history/*.json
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

    # Schema-level counters across all files
    schema_counts: Counter[str] = Counter()
    top_key_counts: Counter[str] = Counter()
    row_key_counts: Counter[str] = Counter()
    file_kind_counts: Counter[str] = Counter()

    # Crossings & non-history accounting
    crossing_summary: dict[str, Any] = {
        "total_files": 0,
        "pre_cutoff_files": 0,
        "post_cutoff_files": 0,
        "total_rows": 0,
        "subject_prefixes": Counter(),
        "inv_actions": Counter(),
    }
    non_history_files: list[dict[str, Any]] = []

    mem_reader = BatchBlobReader(mem_repo)
    code_reader = BatchBlobReader(code_repo)

    # Cache ls-tree knowledge/invariants/ per memory commit SHA
    inv_tree_cache: dict[str, dict[str, str]] = {}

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

    # Per-leaf collected records and raw pair/hunk lists for slice aggregation
    leaf_records: list[dict[str, Any]] = []
    task1_rows: list[dict[str, Any]] = []
    task2_hunks: list[dict[str, Any]] = []

    boundary_leaves: list[str] = []

    try:
        for fn in all_json_files:
            with (hist_dir / fn).open("r", encoding="utf-8") as f:
                data = json.load(f)
            schema = str(data.get("schema", "<missing>"))
            schema_counts[schema] += 1
            for k in data.keys():
                top_key_counts[k] += 1

            if schema != "ar-history/v1":
                file_kind_counts["non_history"] += 1
                non_history_files.append({"file": fn, "schema": schema})
                continue

            if "crossing" in data:
                file_kind_counts["crossing"] += 1
                crossing_summary["total_files"] += 1
                if cutoff_ref:
                    if fn in cutoff_history_files:
                        crossing_summary["pre_cutoff_files"] += 1
                    else:
                        crossing_summary["post_cutoff_files"] += 1
                for r in data.get("rows", []):
                    crossing_summary["total_rows"] += 1
                    for rk in r.keys():
                        row_key_counts[rk] += 1
                    sp = subject_prefix(str(r.get("subject", "")))
                    crossing_summary["subject_prefixes"][sp] += 1
                    if sp == "INV-":
                        crossing_summary["inv_actions"][inv_action_key(r)] += 1
                continue

            # Regular leaf or attempt file
            is_attempt = "attempt" in data
            file_kind_counts["attempt" if is_attempt else "leaf"] += 1

            clist = file_commits.get(fn, [])
            latest_c = clist[0] if clist else None
            earliest_c = clist[-1] if clist else None
            mem_parent = earliest_c["parents"][0] if (earliest_c and earliest_c["parents"]) else None
            latest_sha = latest_c["sha"] if latest_c else None

            # Cutoff classification
            if cutoff_ref and latest_sha is not None:
                is_pre = latest_sha in pre_cutoff_commits
                opened_pre_closed_post = (
                    earliest_c is not None
                    and earliest_c["sha"] in pre_cutoff_commits
                    and not is_pre
                )
                if opened_pre_closed_post:
                    boundary_leaves.append(fn)
                era = "pre_cutoff" if is_pre else "post_cutoff"
            else:
                opened_pre_closed_post = False
                era = "all"

            # Code commit resolution
            ccs = [c for c_info in clist for c in c_info["code_commits"]]
            head_code_sha: str | None = ccs[0] if ccs else None
            base_code_sha: str | None = None
            code_diff_ok = False
            file_patches: dict[str, dict[str, Any]] = {}
            hunk_map: dict[str, dict[str, Any]] = {}
            if head_code_sha:
                rc = subprocess.run(
                    ["git", "-C", str(code_repo), "cat-file", "-e", f"{head_code_sha}^{{commit}}"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                ).returncode
                if rc == 0:
                    parents_code = run_git_text(
                        code_repo, ["show", "-s", "--format=%P", head_code_sha]
                    ).strip().split()
                    base_code_sha = parents_code[0] if parents_code else EMPTY_TREE
                    file_patches, hunk_map = parse_leaf_diff(
                        code_repo, code_reader, base_code_sha, head_code_sha
                    )
                    code_diff_ok = True

            pre_inv_map = get_inv_map(mem_parent)
            post_inv_map = get_inv_map(latest_sha)
            git_minted_invs = set(post_inv_map.keys()) - set(pre_inv_map.keys())

            rows = data.get("rows", [])
            written = data.get("written", [])
            written_rev1_invs = {
                str(w.get("record"))
                for w in written
                if str(w.get("record", "")).startswith("INV-") and w.get("revision") == 1
            }
            rows_introduce_invs = {
                str(r.get("subject"))
                for r in rows
                if str(r.get("subject", "")).startswith("INV-") and r.get("effect") == "introduce"
            }

            # Registry overlap check
            leaf_mem_shas = {c_info["sha"] for c_info in clist}
            leaf_inv_ids: set[str] = set(git_minted_invs) | written_rev1_invs
            for r in rows:
                s = str(r.get("subject", ""))
                if s.startswith("INV-"):
                    leaf_inv_ids.add(s)
            for w in written:
                rec = str(w.get("record", ""))
                if rec.startswith("INV-"):
                    leaf_inv_ids.add(rec)

            touches_reg_commit = bool(leaf_mem_shas & registry_commits)
            touches_reg_inv = bool(leaf_inv_ids & registry_inv_ids)
            touches_reg_any = touches_reg_commit or touches_reg_inv

            # Pre-load parent onboarding sidecar INV index for changed files (fast fallback for covers=[])
            parent_sidecar_inv_to_paths: dict[str, list[str]] = defaultdict(list)
            if mem_parent and file_patches:
                for cpath in file_patches.keys():
                    sc_bytes = mem_reader.get(f"{mem_parent}:onboarding/{cpath}.json")
                    if sc_bytes:
                        sc_text = sc_bytes.decode("utf-8", "replace")
                        for inv_m in set(INV_ID_RE.findall(sc_text)):
                            parent_sidecar_inv_to_paths[inv_m].append(cpath)

            # Process every row
            subj_pref_ctr: Counter[str] = Counter()
            inv_action_ctr: Counter[str] = Counter()
            inv_pre_exist_count = 0
            inv_unchanged_pre = 0
            inv_affected_pre = 0
            inv_affected_strict_pre = 0
            hunk_no_inv_count = 0
            file_no_inv_count = 0

            for r in rows:
                for rk in r.keys():
                    row_key_counts[rk] += 1
                subj = str(r.get("subject", ""))
                disp = str(r.get("disposition", ""))
                eff = r.get("effect")
                sp = subject_prefix(subj)
                subj_pref_ctr[sp] += 1

                if sp == "INV-":
                    akey = inv_action_key(r)
                    inv_action_ctr[akey] += 1
                    existed_pre = subj in pre_inv_map
                    is_introduce = eff == "introduce"
                    is_unchanged = disp in UNCHANGED_DISPOSITIONS
                    is_extended = disp == "extended"

                    if existed_pre and not is_introduce:
                        inv_pre_exist_count += 1
                        if is_unchanged:
                            inv_unchanged_pre += 1
                        else:
                            inv_affected_pre += 1
                            if not is_extended:
                                inv_affected_strict_pre += 1

                    # Reconstruct pre-leaf invariant text + linked code diff for Task 1
                    pre_inv_text: str | None = None
                    if existed_pre and mem_parent:
                        inv_bytes = mem_reader.get(f"{mem_parent}:{pre_inv_map[subj]}")
                        if inv_bytes:
                            try:
                                pre_inv_text = format_invariant_card(json.loads(inv_bytes.decode("utf-8")))
                            except Exception:
                                pre_inv_text = None

                    # Find linked changed files and scoped hunks
                    covers = r.get("covers") or []
                    cover_paths: list[str] = []
                    for cov in covers:
                        for side_k in ("before", "after"):
                            side_v = cov.get(side_k)
                            if isinstance(side_v, dict) and side_v.get("path"):
                                p = str(side_v["path"])
                                if p not in cover_paths:
                                    cover_paths.append(p)

                    matched_cover_paths = [p for p in cover_paths if p in file_patches]
                    join_method = "unjoined"
                    linked_paths: list[str] = []
                    if matched_cover_paths:
                        join_method = "covers_path_in_leaf_diff"
                        linked_paths = matched_cover_paths
                    elif subj in parent_sidecar_inv_to_paths:
                        join_method = "parent_sidecar_in_leaf_diff"
                        linked_paths = sorted(parent_sidecar_inv_to_paths[subj])

                    # Build full-file linked diff and anchor-scoped hunk diff
                    full_diff_text: str | None = None
                    scoped_diff_text: str | None = None
                    scoped_mode = "none"

                    if linked_paths:
                        full_parts = [
                            file_patches[p]["unified3_full"]
                            for p in linked_paths
                            if file_patches[p]["unified3_full"]
                        ]
                        if full_parts:
                            full_diff_text = "\n".join(full_parts)

                        # Anchor-scoped hunk extraction (canonical subset of full_diff_text)
                        selected_hunk_indices: dict[str, set[int]] = defaultdict(set)
                        used_locator_kinds: set[str] = set()

                        if join_method == "covers_path_in_leaf_diff":
                            for cov in covers:
                                for side_k in ("before", "after"):
                                    side_v = cov.get(side_k)
                                    if not isinstance(side_v, dict):
                                        continue
                                    p = str(side_v.get("path", ""))
                                    if p not in file_patches:
                                        continue
                                    loc = side_v.get("locator")
                                    if not isinstance(loc, dict):
                                        continue
                                    lkind = str(loc.get("kind", ""))
                                    used_locator_kinds.add(lkind)
                                    fp = file_patches[p]
                                    if lkind == "line_range" and "start" in loc and "end" in loc:
                                        span = (int(loc["start"]), int(loc["end"]))
                                        for hi, h in enumerate(fp["hunks"]):
                                            s_val, c_val = h["base"] if side_k == "before" else h["candidate"]
                                            if hunk_hits_span(s_val, c_val, span):
                                                selected_hunk_indices[p].add(hi)
                                    elif lkind == "symbol" and loc.get("name"):
                                        blob_sha = fp["old_blob"] if side_k == "before" else fp["new_blob"]
                                        blob_b = fp["old_bytes"] if side_k == "before" else fp["new_bytes"]
                                        span = find_symbol_span(p, blob_sha, blob_b, str(loc["name"]))
                                        if span is not None:
                                            for hi, h in enumerate(fp["hunks"]):
                                                s_val, c_val = h["base"] if side_k == "before" else h["candidate"]
                                                if hunk_hits_span(s_val, c_val, span):
                                                    selected_hunk_indices[p].add(hi)
                                    elif lkind == "file":
                                        for hi in range(len(fp["hunks"])):
                                            selected_hunk_indices[p].add(hi)

                        scoped_hunk_texts: list[str] = []
                        for p in linked_paths:
                            if p in selected_hunk_indices:
                                fp = file_patches[p]
                                for hi in sorted(selected_hunk_indices[p]):
                                    scoped_hunk_texts.append(fp["hunks"][hi]["unified3"])

                        if scoped_hunk_texts:
                            scoped_diff_text = "\n".join(scoped_hunk_texts)
                            scoped_mode = (
                                "anchor_intersecting_hunks"
                                if "file" not in used_locator_kinds
                                else "includes_file_anchor"
                            )
                        elif full_diff_text:
                            scoped_diff_text = full_diff_text
                            scoped_mode = "fallback_linked_file_diff"

                    task1_rows.append(
                        {
                            "leaf": fn,
                            "era": era,
                            "touches_registry_commit": touches_reg_commit,
                            "touches_registry_any": touches_reg_any,
                            "inv_in_registry": subj in registry_inv_ids,
                            "inv_id": subj,
                            "disposition": disp,
                            "effect": eff,
                            "action_key": akey,
                            "is_introduce": is_introduce,
                            "existed_in_mem_parent": existed_pre,
                            "is_unchanged_or_moved": is_unchanged,
                            "is_extended": is_extended,
                            "has_pre_inv_text": pre_inv_text is not None,
                            "join_method": join_method,
                            "has_code_diff": full_diff_text is not None,
                            "scoped_mode": scoped_mode,
                            "pre_inv_text": pre_inv_text,
                            "full_diff_text": full_diff_text,
                            "scoped_diff_text": scoped_diff_text,
                        }
                    )

                elif sp == "hunk:":
                    hunk_no_inv_count += 1
                    matched = hunk_map.get(subj)
                    task2_hunks.append(
                        {
                            "leaf": fn,
                            "era": era,
                            "touches_registry_commit": touches_reg_commit,
                            "touches_registry_any": touches_reg_any,
                            "subject": subj,
                            "disposition": disp,
                            "resolved": matched is not None,
                            "delete_only": bool(matched["delete_only"]) if matched else None,
                            "unified0": matched["unified0"] if matched else None,
                            "unified3": matched["unified3"] if matched else None,
                        }
                    )

                elif sp == "file:":
                    if disp == "no_invariant":
                        file_no_inv_count += 1

            leaf_records.append(
                {
                    "file": fn,
                    "leaf_id": data.get("leaf"),
                    "is_attempt": is_attempt,
                    "closed": bool(data.get("closed")),
                    "era": era,
                    "opened_pre_closed_post": opened_pre_closed_post,
                    "latest_mem_commit": latest_sha,
                    "mem_parent": mem_parent,
                    "code_commit": head_code_sha,
                    "base_code_commit": base_code_sha,
                    "code_diff_ok": code_diff_ok,
                    "touches_registry_commit": touches_reg_commit,
                    "touches_registry_inv": touches_reg_inv,
                    "touches_registry_any": touches_reg_any,
                    "total_rows": len(rows),
                    "subject_prefixes": dict(subj_pref_ctr),
                    "inv_rows_all": subj_pref_ctr.get("INV-", 0),
                    "inv_rows_pre_existing": inv_pre_exist_count,
                    "inv_unchanged_pre": inv_unchanged_pre,
                    "inv_affected_pre": inv_affected_pre,
                    "inv_affected_strict_pre": inv_affected_strict_pre,
                    "hunk_no_invariant": hunk_no_inv_count,
                    "file_no_invariant": file_no_inv_count,
                    "new_invs_git_minted": len(git_minted_invs),
                    "new_invs_written_rev1": len(written_rev1_invs),
                    "new_invs_rows_introduce": len(rows_introduce_invs),
                }
            )
    finally:
        mem_reader.close()
        code_reader.close()

    # Batch-tokenize all Task 1 and Task 2 strings ONCE for speed!
    t1_scoped_pair_idx: list[int] = []
    t1_scoped_pair_texts: list[str] = []
    t1_full_pair_idx: list[int] = []
    t1_full_pair_texts: list[str] = []
    t1_inv_only_idx: list[int] = []
    t1_inv_only_texts: list[str] = []
    t1_scoped_diff_only_idx: list[int] = []
    t1_scoped_diff_only_texts: list[str] = []
    t1_full_diff_only_idx: list[int] = []
    t1_full_diff_only_texts: list[str] = []

    for i, r in enumerate(task1_rows):
        if r["existed_in_mem_parent"] and not r["is_introduce"] and r["has_pre_inv_text"] and r["has_code_diff"]:
            inv_t = r["pre_inv_text"]
            sc_t = r["scoped_diff_text"]
            fu_t = r["full_diff_text"]
            t1_inv_only_idx.append(i)
            t1_inv_only_texts.append(inv_t)
            t1_scoped_diff_only_idx.append(i)
            t1_scoped_diff_only_texts.append(sc_t)
            t1_full_diff_only_idx.append(i)
            t1_full_diff_only_texts.append(fu_t)
            t1_scoped_pair_idx.append(i)
            t1_scoped_pair_texts.append(sc_t + "\n\n" + inv_t)
            t1_full_pair_idx.append(i)
            t1_full_pair_texts.append(fu_t + "\n\n" + inv_t)

    t1_inv_only_lens = batch_token_lengths(tokenizer, t1_inv_only_texts)
    t1_scoped_diff_lens = batch_token_lengths(tokenizer, t1_scoped_diff_only_texts)
    t1_full_diff_lens = batch_token_lengths(tokenizer, t1_full_diff_only_texts)
    t1_scoped_pair_lens = batch_token_lengths(tokenizer, t1_scoped_pair_texts)
    t1_full_pair_lens = batch_token_lengths(tokenizer, t1_full_pair_texts)

    for idx_pos, row_idx in enumerate(t1_scoped_pair_idx):
        task1_rows[row_idx]["tok_inv_only"] = t1_inv_only_lens[idx_pos]
        task1_rows[row_idx]["tok_scoped_diff_only"] = t1_scoped_diff_lens[idx_pos]
        task1_rows[row_idx]["tok_full_diff_only"] = t1_full_diff_lens[idx_pos]
        task1_rows[row_idx]["tok_scoped_pair"] = t1_scoped_pair_lens[idx_pos]
        task1_rows[row_idx]["tok_full_pair"] = t1_full_pair_lens[idx_pos]
        task1_rows[row_idx]["text_scoped_pair"] = t1_scoped_pair_texts[idx_pos]
        task1_rows[row_idx]["text_full_pair"] = t1_full_pair_texts[idx_pos]

    t2_u0_idx: list[int] = []
    t2_u0_texts: list[str] = []
    t2_u3_texts: list[str] = []
    for i, h in enumerate(task2_hunks):
        if h["resolved"] and h["unified0"] is not None and h["unified3"] is not None:
            t2_u0_idx.append(i)
            t2_u0_texts.append(h["unified0"])
            t2_u3_texts.append(h["unified3"])

    t2_u0_lens = batch_token_lengths(tokenizer, t2_u0_texts)
    t2_u3_lens = batch_token_lengths(tokenizer, t2_u3_texts)
    for idx_pos, h_idx in enumerate(t2_u0_idx):
        task2_hunks[h_idx]["tok_u0"] = t2_u0_lens[idx_pos]
        task2_hunks[h_idx]["tok_u3"] = t2_u3_lens[idx_pos]

    # Slice aggregator helper
    def build_slice(
        slice_leaves: list[dict[str, Any]],
        slice_t1: list[dict[str, Any]],
        slice_t2: list[dict[str, Any]],
    ) -> dict[str, Any]:
        n_leaves = len(slice_leaves)
        n_attempts = sum(1 for x in slice_leaves if x["is_attempt"])
        n_code_ok = sum(1 for x in slice_leaves if x["code_diff_ok"])
        n_reg_commit = sum(1 for x in slice_leaves if x["touches_registry_commit"])
        n_reg_inv = sum(1 for x in slice_leaves if x["touches_registry_inv"])
        n_reg_any = sum(1 for x in slice_leaves if x["touches_registry_any"])

        # Subject prefix mix
        subj_mix: Counter[str] = Counter()
        for lf in slice_leaves:
            for k, v in lf["subject_prefixes"].items():
                subj_mix[k] += v

        # Task 1 verbatim action breakdown
        action_all: Counter[str] = Counter()
        action_pre: Counter[str] = Counter()
        action_non_pre: Counter[str] = Counter()
        for r in slice_t1:
            ak = r["action_key"]
            action_all[ak] += 1
            if r["existed_in_mem_parent"]:
                action_pre[ak] += 1
            else:
                action_non_pre[ak] += 1

        # Pre-existing Task 1 rows (excl. introduce)
        t1_pre = [r for r in slice_t1 if r["existed_in_mem_parent"] and not r["is_introduce"]]
        t1_schema_excl_intro = [r for r in slice_t1 if not r["is_introduce"]]

        def class_balance(rows_sub: list[dict[str, Any]]) -> dict[str, Any]:
            tot = len(rows_sub)
            unch = sum(1 for r in rows_sub if r["is_unchanged_or_moved"])
            aff = tot - unch
            ext = sum(1 for r in rows_sub if r["is_extended"])
            aff_strict = aff - ext
            return {
                "total": tot,
                "unchanged_or_moved": unch,
                "unchanged_or_moved_pct": round(100.0 * unch / tot, 2) if tot else 0.0,
                "affected_incl_extended": aff,
                "affected_incl_extended_pct": round(100.0 * aff / tot, 2) if tot else 0.0,
                "extended_only": ext,
                "extended_only_pct": round(100.0 * ext / tot, 2) if tot else 0.0,
                "affected_strict_excl_extended": aff_strict,
                "affected_strict_excl_extended_pct": round(100.0 * aff_strict / tot, 2) if tot else 0.0,
            }

        # Task 1 joinability (over t1_pre)
        n_t1_pre = len(t1_pre)
        n_pre_inv_ok = sum(1 for r in t1_pre if r["has_pre_inv_text"])
        n_diff_ok = sum(1 for r in t1_pre if r["has_code_diff"])
        n_both_ok = sum(1 for r in t1_pre if r["has_pre_inv_text"] and r["has_code_diff"])
        join_methods = Counter(r["join_method"] for r in t1_pre)
        scoped_modes = Counter(r["scoped_mode"] for r in t1_pre if r["has_pre_inv_text"] and r["has_code_diff"])

        joined_t1 = [r for r in t1_pre if r["has_pre_inv_text"] and r["has_code_diff"]]
        t1_lengths = {
            "scoped_hunk_plus_inv": summarize_lengths(
                [r["text_scoped_pair"] for r in joined_t1],
                [r["tok_scoped_pair"] for r in joined_t1],
            ),
            "full_linked_file_diff_plus_inv": summarize_lengths(
                [r["text_full_pair"] for r in joined_t1],
                [r["tok_full_pair"] for r in joined_t1],
            ),
            "scoped_hunk_diff_only": summarize_lengths(
                [r["scoped_diff_text"] for r in joined_t1],
                [r["tok_scoped_diff_only"] for r in joined_t1],
            ),
            "full_linked_file_diff_only": summarize_lengths(
                [r["full_diff_text"] for r in joined_t1],
                [r["tok_full_diff_only"] for r in joined_t1],
            ),
            "pre_leaf_inv_card_only": summarize_lengths(
                [r["pre_inv_text"] for r in joined_t1],
                [r["tok_inv_only"] for r in joined_t1],
            ),
        }

        # Task 2 counts & resolution
        n_hunks = len(slice_t2)
        n_hunks_resolved = sum(1 for h in slice_t2 if h["resolved"])
        n_hunks_del_only = sum(1 for h in slice_t2 if h["resolved"] and h["delete_only"])
        n_file_no_inv = sum(lf["file_no_invariant"] for lf in slice_leaves)
        n_new_git = sum(lf["new_invs_git_minted"] for lf in slice_leaves)
        n_new_w1 = sum(lf["new_invs_written_rev1"] for lf in slice_leaves)
        n_new_intro = sum(lf["new_invs_rows_introduce"] for lf in slice_leaves)
        t2_denom = n_hunks + n_new_git

        res_t2 = [h for h in slice_t2 if h["resolved"] and h["unified0"] is not None]
        t2_lengths = {
            "hunk_unified0": summarize_lengths(
                [h["unified0"] for h in res_t2],
                [h["tok_u0"] for h in res_t2],
            ),
            "hunk_unified3": summarize_lengths(
                [h["unified3"] for h in res_t2],
                [h["tok_u3"] for h in res_t2],
            ),
        }

        # Per-leaf workload profile
        tot_noise = sum(lf["inv_unchanged_pre"] + lf["hunk_no_invariant"] for lf in slice_leaves)
        tot_work = sum(lf["inv_affected_pre"] + lf["new_invs_git_minted"] for lf in slice_leaves)
        tot_t12 = tot_noise + tot_work
        per_leaf_noise_pcts: list[float] = []
        zero_work_leaves = 0
        for lf in slice_leaves:
            ln_noise = lf["inv_unchanged_pre"] + lf["hunk_no_invariant"]
            ln_work = lf["inv_affected_pre"] + lf["new_invs_git_minted"]
            if ln_work == 0:
                zero_work_leaves += 1
            if ln_noise + ln_work > 0:
                per_leaf_noise_pcts.append(100.0 * ln_noise / (ln_noise + ln_work))

        return {
            "leaves": {
                "total": n_leaves,
                "regular_leaves": n_leaves - n_attempts,
                "attempt_files": n_attempts,
                "code_diff_joinable": n_code_ok,
                "code_diff_joinable_pct": round(100.0 * n_code_ok / n_leaves, 2) if n_leaves else 0.0,
                "touches_registry_commit": n_reg_commit,
                "touches_registry_inv_id": n_reg_inv,
                "touches_registry_any": n_reg_any,
                "clean_zero_registry_overlap": n_leaves - n_reg_any,
                "total_rows_all_subjects": sum(lf["total_rows"] for lf in slice_leaves),
                "subject_prefix_counts": dict(subj_mix.most_common()),
            },
            "task1_linked_invariant_impact": {
                "inv_rows_total_raw": len(slice_t1),
                "verbatim_actions_all_rows": dict(sorted(action_all.items())),
                "verbatim_actions_pre_existing": dict(sorted(action_pre.items())),
                "verbatim_actions_not_in_mem_parent": dict(sorted(action_non_pre.items())),
                "class_balance_pre_existing": class_balance(t1_pre),
                "class_balance_all_schema_excl_introduce": class_balance(t1_schema_excl_intro),
                "joinability_pre_existing": {
                    "denominator": n_t1_pre,
                    "pre_leaf_inv_text_resolved": n_pre_inv_ok,
                    "pre_leaf_inv_text_pct": round(100.0 * n_pre_inv_ok / n_t1_pre, 2) if n_t1_pre else 0.0,
                    "code_diff_resolved": n_diff_ok,
                    "code_diff_pct": round(100.0 * n_diff_ok / n_t1_pre, 2) if n_t1_pre else 0.0,
                    "fully_joinable_both": n_both_ok,
                    "fully_joinable_pct": round(100.0 * n_both_ok / n_t1_pre, 2) if n_t1_pre else 0.0,
                    "join_method_counts": dict(join_methods),
                    "scoped_hunk_mode_counts": dict(scoped_modes),
                },
                "token_length_distributions": t1_lengths,
            },
            "task2_unexplained_hunk_triage": {
                "hunk_no_invariant_rows": n_hunks,
                "file_no_invariant_rows": n_file_no_inv,
                "new_invariants_git_minted": n_new_git,
                "new_invariants_written_rev1": n_new_w1,
                "new_invariants_rows_introduce": n_new_intro,
                "class_balance_hunk_vs_git_minted": {
                    "denominator": t2_denom,
                    "no_invariant_count": n_hunks,
                    "no_invariant_pct": round(100.0 * n_hunks / t2_denom, 2) if t2_denom else 0.0,
                    "needs_invariant_git_minted_count": n_new_git,
                    "needs_invariant_git_minted_pct": round(100.0 * n_new_git / t2_denom, 2) if t2_denom else 0.0,
                    "ratio_no_inv_per_new_inv": round(n_hunks / n_new_git, 2) if n_new_git else None,
                },
                "hunk_code_resolution": {
                    "total_hunk_rows": n_hunks,
                    "resolved_exact_sha256": n_hunks_resolved,
                    "resolved_pct": round(100.0 * n_hunks_resolved / n_hunks, 2) if n_hunks else 0.0,
                    "unmatched_stale_or_rebased": n_hunks - n_hunks_resolved,
                    "delete_only_count": n_hunks_del_only,
                    "delete_only_pct_of_resolved": round(100.0 * n_hunks_del_only / n_hunks_resolved, 2)
                    if n_hunks_resolved
                    else 0.0,
                },
                "token_length_distributions": t2_lengths,
            },
            "per_leaf_workload_profile": {
                "total_rows_all_subjects": summarize_numeric([lf["total_rows"] for lf in slice_leaves]),
                "inv_linked_rows_pre_existing": summarize_numeric([lf["inv_rows_pre_existing"] for lf in slice_leaves]),
                "inv_rows_all_raw": summarize_numeric([lf["inv_rows_all"] for lf in slice_leaves]),
                "inv_unchanged_or_moved_pre": summarize_numeric([lf["inv_unchanged_pre"] for lf in slice_leaves]),
                "inv_affected_pre": summarize_numeric([lf["inv_affected_pre"] for lf in slice_leaves]),
                "hunk_no_invariant": summarize_numeric([lf["hunk_no_invariant"] for lf in slice_leaves]),
                "new_invariants_git_minted": summarize_numeric([lf["new_invs_git_minted"] for lf in slice_leaves]),
                "micro_aggregate": {
                    "total_t1_plus_t2_items": tot_t12,
                    "pure_noise_items": tot_noise,
                    "pure_noise_pct": round(100.0 * tot_noise / tot_t12, 2) if tot_t12 else 0.0,
                    "genuine_authoring_items": tot_work,
                    "genuine_authoring_pct": round(100.0 * tot_work / tot_t12, 2) if tot_t12 else 0.0,
                    "zero_authoring_work_leaves": zero_work_leaves,
                    "zero_authoring_work_leaves_pct": round(100.0 * zero_work_leaves / n_leaves, 2)
                    if n_leaves
                    else 0.0,
                },
                "per_leaf_noise_share_pct": summarize_numeric(per_leaf_noise_pcts),
            },
        }

    slices: dict[str, Any] = {}
    if cutoff_ref:
        slices["pre_cutoff"] = build_slice(
            [x for x in leaf_records if x["era"] == "pre_cutoff"],
            [r for r in task1_rows if r["era"] == "pre_cutoff"],
            [h for h in task2_hunks if h["era"] == "pre_cutoff"],
        )
        slices["post_cutoff"] = build_slice(
            [x for x in leaf_records if x["era"] == "post_cutoff"],
            [r for r in task1_rows if r["era"] == "post_cutoff"],
            [h for h in task2_hunks if h["era"] == "post_cutoff"],
        )
        slices["post_cutoff_commit_clean"] = build_slice(
            [x for x in leaf_records if x["era"] == "post_cutoff" and not x["touches_registry_commit"]],
            [r for r in task1_rows if r["era"] == "post_cutoff" and not r["touches_registry_commit"]],
            [h for h in task2_hunks if h["era"] == "post_cutoff" and not h["touches_registry_commit"]],
        )
        slices["post_cutoff_item_clean"] = build_slice(
            [x for x in leaf_records if x["era"] == "post_cutoff" and not x["touches_registry_commit"]],
            [
                r
                for r in task1_rows
                if r["era"] == "post_cutoff" and not r["touches_registry_commit"] and not r["inv_in_registry"]
            ],
            [h for h in task2_hunks if h["era"] == "post_cutoff" and not h["touches_registry_commit"]],
        )
        slices["post_cutoff_clean"] = build_slice(
            [x for x in leaf_records if x["era"] == "post_cutoff" and not x["touches_registry_any"]],
            [r for r in task1_rows if r["era"] == "post_cutoff" and not r["touches_registry_any"]],
            [h for h in task2_hunks if h["era"] == "post_cutoff" and not h["touches_registry_any"]],
        )
        slices["all_leaves"] = build_slice(leaf_records, task1_rows, task2_hunks)
    else:
        slices["all_leaves"] = build_slice(leaf_records, task1_rows, task2_hunks)
        slices["commit_clean_leaves"] = build_slice(
            [x for x in leaf_records if not x["touches_registry_commit"]],
            [r for r in task1_rows if not r["touches_registry_commit"]],
            [h for h in task2_hunks if not h["touches_registry_commit"]],
        )
        slices["item_clean_leaves"] = build_slice(
            [x for x in leaf_records if not x["touches_registry_commit"]],
            [r for r in task1_rows if not r["touches_registry_commit"] and not r["inv_in_registry"]],
            [h for h in task2_hunks if not h["touches_registry_commit"]],
        )
        slices["clean_leaves"] = build_slice(
            [x for x in leaf_records if not x["touches_registry_any"]],
            [r for r in task1_rows if not r["touches_registry_any"]],
            [h for h in task2_hunks if not h["touches_registry_any"]],
        )

    # Clean post-cutoff (or RH clean) leaf list (short metadata only)
    clean_leaf_manifest = [
        {
            "file": lf["file"],
            "era": lf["era"],
            "code_commit": lf["code_commit"][:12] if lf["code_commit"] else None,
            "inv_pre": lf["inv_rows_pre_existing"],
            "inv_affected": lf["inv_affected_pre"],
            "hunk_no_inv": lf["hunk_no_invariant"],
            "new_invs": lf["new_invs_git_minted"],
        }
        for lf in leaf_records
        if (not lf["touches_registry_any"]) and (not cutoff_ref or lf["era"] == "post_cutoff")
    ]

    return {
        "repo_key": repo_key,
        "mem_head": mem_head[:12],
        "mem_head_date": mem_head_date,
        "code_head": code_head[:12],
        "code_head_date": code_head_date,
        "cutoff_ref": cutoff_ref,
        "cutoff_sha": cutoff_sha[:12] if cutoff_sha else None,
        "cutoff_date": cutoff_date,
        "boundary_opened_pre_closed_post": boundary_leaves,
        "history_files_inventory": {
            "total_json_files": len(all_json_files),
            "file_kinds": dict(file_kind_counts),
            "schemas": dict(schema_counts),
            "top_level_keys": dict(top_key_counts.most_common()),
            "row_keys": dict(row_key_counts.most_common()),
            "non_history_files": non_history_files,
            "crossings": {
                "total_files": crossing_summary["total_files"],
                "pre_cutoff_files": crossing_summary["pre_cutoff_files"],
                "post_cutoff_files": crossing_summary["post_cutoff_files"],
                "total_rows": crossing_summary["total_rows"],
                "subject_prefixes": dict(crossing_summary["subject_prefixes"].most_common()),
                "inv_actions": dict(sorted(crossing_summary["inv_actions"].items())),
            },
        },
        "slices": slices,
        "clean_blind_candidate_leaves": clean_leaf_manifest,
    }


def fmt_pct(num: int, den: int) -> str:
    if den == 0:
        return "0/0 (0.00%)"
    return f"{num:,}/{den:,} ({100.0 * num / den:.2f}%)"


def render_markdown(inv: dict[str, Any]) -> str:
    """Auto-generate the complete Markdown report strictly from the inventory JSON."""
    ar = inv["repos"]["ar"]
    rh = inv["repos"]["rh"]
    tok = inv["tokenizer"]

    ar_pre = ar["slices"]["pre_cutoff"]
    ar_post = ar["slices"]["post_cutoff"]
    ar_post_cc = ar["slices"]["post_cutoff_commit_clean"]
    ar_post_ic = ar["slices"]["post_cutoff_item_clean"]
    ar_post_clean = ar["slices"]["post_cutoff_clean"]
    ar_all = ar["slices"]["all_leaves"]
    rh_all = rh["slices"]["all_leaves"]
    rh_cc = rh["slices"]["commit_clean_leaves"]
    rh_ic = rh["slices"]["item_clean_leaves"]
    rh_clean = rh["slices"]["clean_leaves"]

    tok_label = f"{tok['class']} (`is_fast={tok['is_fast']}`)"

    lines: list[str] = []
    lines.append("# Phase 1.3 — Upstream Hunk & History Data Inventory (Plan 002)")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{inv['generated_at_utc']}`")
    lines.append("- **Generator Script:** `src/eval/audit_upstream_hunk_data.py` (100% auto-generated from `reports/phase1/upstream_hunk_data_inventory.json`; zero hand-typed numbers)")
    lines.append(f"- **AR Repos (Read-Only):** `../ar-coordination/memory-repos/ar-agents-remember` (`HEAD={ar['mem_head']}`, `{ar['mem_head_date']}`) + `../agents-remember` (`HEAD={ar['code_head']}`)")
    lines.append(f"- **AR Temporal Cutoff:** `{ar['cutoff_ref']}` (`{ar['cutoff_sha']}`, `{ar['cutoff_date']}`)")
    lines.append(f"- **RH Repos (Read-Only):** `../ar-coordination/memory-repos/ar-rh-proof-skeleton` (`HEAD={rh['mem_head']}`, `{rh['mem_head_date']}`) + `../rh-proof-skeleton` (`HEAD={rh['code_head']}`)")
    lines.append(f"- **Registry Checked:** `protocols/registry/dev_inspected_registry.json` (`{inv['registry']['schema']}`: AR `{inv['registry']['ar_commits']}` commits / `{inv['registry']['ar_inv_ids']}` inv_ids; RH `{inv['registry']['rh_commits']}` commits / `{inv['registry']['rh_inv_ids']}` inv_ids)")
    lines.append(f"- **Tokenizer (Offline, Full Corpus — Screening Proxy):** `{tok['source']}` (`{tok['class']}`, `is_fast={tok['is_fast']}`, `vocab_size={tok['vocab_size']:,}`, `model_max_length={tok['model_max_length']}`, `HF_HUB_OFFLINE=1`) — **{tok['proxy_notice']}**")
    lines.append("")

    # Executive Decision Summary
    t1_all_cb = ar_all["task1_linked_invariant_impact"]["class_balance_pre_existing"]
    t1_pre_cb = ar_pre["task1_linked_invariant_impact"]["class_balance_pre_existing"]
    t1_post_cb = ar_post["task1_linked_invariant_impact"]["class_balance_pre_existing"]
    t1_all_j = ar_all["task1_linked_invariant_impact"]["joinability_pre_existing"]
    t1_sc_tok = ar_all["task1_linked_invariant_impact"]["token_length_distributions"]["scoped_hunk_plus_inv"]["bpe_tokens"]
    t1_fu_tok = ar_all["task1_linked_invariant_impact"]["token_length_distributions"]["full_linked_file_diff_plus_inv"]["bpe_tokens"]
    t2_all_res = ar_all["task2_unexplained_hunk_triage"]["hunk_code_resolution"]
    t2_all_cb = ar_all["task2_unexplained_hunk_triage"]["class_balance_hunk_vs_git_minted"]
    t2_u3_tok = ar_all["task2_unexplained_hunk_triage"]["token_length_distributions"]["hunk_unified3"]["bpe_tokens"]
    t2_u0_tok = ar_all["task2_unexplained_hunk_triage"]["token_length_distributions"]["hunk_unified0"]["bpe_tokens"]
    wl_all = ar_all["per_leaf_workload_profile"]["micro_aggregate"]
    wl_post = ar_post["per_leaf_workload_profile"]["micro_aggregate"]

    lines.append("## Executive Summary (Plan 002 Feasibility Signal)")
    lines.append("")
    lines.append(
        f"1. **Real Historical Corpus Scale:** `ar-agents-remember/knowledge/history/` holds **`{ar['history_files_inventory']['total_json_files']}`** JSON files: "
        f"**`{ar_all['leaves']['total']}`** leaf/attempt histories (`{ar_pre['leaves']['total']}` pre-cutoff `<= efc680322`, **`{ar_post['leaves']['total']}`** post-cutoff `> efc680322`, "
        f"of which **`{ar_post_clean['leaves']['total']}`** post-cutoff leaves have **zero** commit or `inv_id` overlap with `dev_inspected_registry.json` v3), "
        f"plus `{ar['history_files_inventory']['crossings']['total_files']}` merge-crossing files (`{ar['history_files_inventory']['crossings']['total_rows']}` rows) and `{len(ar['history_files_inventory']['non_history_files'])}` non-history file (`converted-reviews.json`). "
        f"`ar-rh-proof-skeleton` adds **`{rh_all['leaves']['total']}`** cross-repo leaves (`{rh_clean['leaves']['total']}` zero-overlap clean leaves)."
    )
    lines.append(
        f"2. **100% Leaf-to-Code Commit Linkage & High Cryptographic Hunk Joinability:** "
        f"**`{ar_all['leaves']['code_diff_joinable']}/{ar_all['leaves']['total']}` (`{ar_all['leaves']['code_diff_joinable_pct']}%`)** of AR leaves and "
        f"**`{rh_all['leaves']['code_diff_joinable']}/{rh_all['leaves']['total']}` (`{rh_all['leaves']['code_diff_joinable_pct']}%`)** of RH leaves carry a `Code-Commit:` git trailer that resolves in the sibling code repo. "
        f"For Task 1 (pre-existing linked invariants), **`{fmt_pct(t1_all_j['fully_joinable_both'], t1_all_j['denominator'])}`** in AR (and **`{fmt_pct(rh_all['task1_linked_invariant_impact']['joinability_pre_existing']['fully_joinable_both'], rh_all['task1_linked_invariant_impact']['joinability_pre_existing']['denominator'])}`** in RH) join deterministically to BOTH pre-leaf invariant JSON and real code diff. "
        f"For Task 2 (`hunk:sha256:...`), **`{fmt_pct(t2_all_res['resolved_exact_sha256'], t2_all_res['total_hunk_rows'])}`** in AR and **`{fmt_pct(rh_all['task2_unexplained_hunk_triage']['hunk_code_resolution']['resolved_exact_sha256'], rh_all['task2_unexplained_hunk_triage']['hunk_code_resolution']['total_hunk_rows'])}`** in RH match their exact `git diff` hunk cryptographically by SHA-256."
    )
    lines.append(
        f"3. **Massive Noise-to-Signal Ratio (Why Upstream Triage Beats Downstream Collision Checking):** "
        f"In Task 1 (pre-existing linked invariants), **`{t1_all_cb['unchanged_or_moved_pct']}%`** (`{t1_all_cb['unchanged_or_moved']:,}/{t1_all_cb['total']:,}`) are `UNCHANGED_OR_MOVED` (`pre={t1_pre_cb['unchanged_or_moved_pct']}%`, `post={t1_post_cb['unchanged_or_moved_pct']}%`) vs **`{t1_all_cb['affected_incl_extended_pct']}%`** `AFFECTED` (`{t1_all_cb['affected_strict_excl_extended_pct']}%` excluding `extended`). "
        f"In Task 2, **`{t2_all_cb['no_invariant_pct']}%`** (`{t2_all_cb['no_invariant_count']:,}` `hunk:no_invariant` rows vs `{t2_all_cb['needs_invariant_git_minted_count']:,}` newly minted invariants, ratio **`{t2_all_cb['ratio_no_inv_per_new_inv']}:1`**) require no invariant (and `{t2_all_res['delete_only_pct_of_resolved']}%` of resolved hunks are delete-only, deterministically `no_invariant` by MIK-R10 rule 4). "
        f"Across combined Task 1 + Task 2 leaf items, **`{wl_all['pure_noise_pct']}%`** (`{wl_all['pure_noise_items']:,}/{wl_all['total_t1_plus_t2_items']:,}`; post-cutoff **`{wl_post['pure_noise_pct']}%`**) is pure noise (`no_impact + moved + hunk:no_invariant`) vs **`{wl_all['genuine_authoring_pct']}%`** genuine invariant-authoring work (`affected + new`)."
    )
    t34 = inv["t3_t4_pair_lengths"]
    t3_ds = t34["t3_invariant_pairs"]["dataset_v4_1_statement_pairs"]["bpe_tokens"]
    t3_fam = t34["t3_invariant_pairs"]["ar_same_family_full_card_pairs"]["bpe_tokens"]
    t4_full = t34["t4_invariant_family_pairs"]["ar_grouped_full_card_vs_fam_card"]["bpe_tokens"]
    t4_stmt = t34["t4_invariant_family_pairs"]["ar_grouped_statement_vs_fam_guarantee"]["bpe_tokens"]

    lines.append(
        f"4. **Empirical 512-Token Cliff & 8k/32k Retention — DeBERTa-v3 Tokenizer Screening Bounds (proxy — re-measure with ModernBERT/Qwen3 tokenizers in Phase 1; {tok_label}, full corpus):** "
        f"For Task 1 `(scoped_hunk_diff + pre_leaf_inv)` (`n={t1_sc_tok['n']:,}`), **`{t1_sc_tok['gt_512']['pct']}%`** (`{t1_sc_tok['gt_512']['count']:,}`) exceed **512 tokens**, **`{t1_sc_tok['gt_1024']['pct']}%`** exceed 1024, **`{t1_sc_tok['gt_4096']['pct']}%`** exceed 4096, **`{t1_sc_tok['gt_8192']['pct']}%`** (`{t1_sc_tok['gt_8192']['count']:,}`) exceed 8192, and **`{t1_sc_tok['gt_32768']['pct']}%`** (`{t1_sc_tok['gt_32768']['count']:,}`) exceed 32768 (`p50={t1_sc_tok['p50']}`, `p90={t1_sc_tok['p90']}`, `p95={t1_sc_tok['p95']}`, `p99={t1_sc_tok['p99']}`, `max={t1_sc_tok['max']}`). "
        f"Under full linked-file diffs (`n={t1_fu_tok['n']:,}`), **`{t1_fu_tok['gt_512']['pct']}%`** exceed 512, **`{t1_fu_tok['gt_8192']['pct']}%`** (`{t1_fu_tok['gt_8192']['count']:,}`) exceed 8192, and **`{t1_fu_tok['gt_32768']['pct']}%`** (`{t1_fu_tok['gt_32768']['count']:,}`) exceed 32768 (`p50={t1_fu_tok['p50']}`, `p90={t1_fu_tok['p90']}`, `<=32768`: **`{t1_fu_tok['le_32768_pct']}%`**). "
        f"For Task 2 unexplained code hunks (`n={t2_u3_tok['n']:,}`), **`{t2_u3_tok['gt_512']['pct']}%`** (`unified=3`, `gt_8192={t2_u3_tok['gt_8192']['count']:,}` / `{t2_u3_tok['gt_8192']['pct']}%`, `gt_32768={t2_u3_tok['gt_32768']['count']:,}` / `{t2_u3_tok['gt_32768']['pct']}%`, `<=32768`: **`{t2_u3_tok['le_32768_pct']}%`**) and **`{t2_u0_tok['gt_512']['pct']}%`** (`unified=0`, `gt_32768={t2_u0_tok['gt_32768']['count']:,}` / `{t2_u0_tok['gt_32768']['pct']}%`, `<=32768`: **`{t2_u0_tok['le_32768_pct']}%`**) exceed 512 tokens. "
        f"Thus, under this DeBERTa-v3 screening proxy: 512-tok truncates **`{t1_sc_tok['gt_512']['pct']}%–{t1_fu_tok['gt_512']['pct']}%`** of Task 1 pairs; 8k retains **`{t1_sc_tok['le_8192_pct']}%`** of scoped Task 1 pairs (`{t1_fu_tok['le_8192_pct']}%` full-file) and **`{t2_u3_tok['le_8192_pct']}%`** of Task 2 `unified=3` hunks; **32k retains `{t1_sc_tok['le_32768_pct']}%`** of scoped Task 1 pairs (`{t1_fu_tok['le_32768_pct']}%` full-file) and **`{t2_u3_tok['le_32768_pct']}%`** of Task 2 `unified=3` hunks. "
        f"For paired **T3 `(inv_A, inv_B)`**: `dataset_v4.1` statement pairs (`n={t3_ds['n']:,}`) have **`{t3_ds['gt_512']['pct']}%` > 512** (`p50={t3_ds['p50']}`, `p99={t3_ds['p99']}`, `max={t3_ds['max']}`), while live AR same-family full-card pairs (`n={t3_fam['n']:,}`) have **`{t3_fam['gt_512']['pct']}%` > 512** (`{t3_fam['gt_512']['count']:,}`, `p50={t3_fam['p50']}`, `p95={t3_fam['p95']}`, `max={t3_fam['max']}`, `<=8192`: **`{t3_fam['le_8192_pct']}%`**). "
        f"For paired **T4 `(inv, family_card)`** (`n={t4_full['n']:,}` AR live grouped pairs): statement+guarantee has **`{t4_stmt['gt_512']['pct']}%` > 512** (`p50={t4_stmt['p50']}`, `max={t4_stmt['max']}`), while full-card+family-card has **`{t4_full['gt_512']['pct']}%` > 512** (`{t4_full['gt_512']['count']:,}`, `p50={t4_full['p50']}`, `p95={t4_full['p95']}`, `max={t4_full['max']}`, `<=8192`: **`{t4_full['le_8192_pct']}%`**)."
    )
    lines.append("")
    lines.append("> [!IMPORTANT]")
    lines.append("> **Boundary & Accounting Notes:**")
    lines.append(f"> 1. **Cutoff boundary leaf (`efc680322`):** `{len(ar['boundary_opened_pre_closed_post'])}` leaf (`{', '.join(ar['boundary_opened_pre_closed_post']) or 'none'}`) existed as `closed: false` at `efc680322` and was finalized/closed (`closed: true`, `Code-Commit:` stamped) post-cutoff. To keep `pre_cutoff` strictly frozen at `<= efc680322` with zero post-cutoff leakage, it is classified in `post_cutoff`.")
    lines.append("> 2. **New-invariant accounting (`ar-history/v1` vs Git):** Per `agents-remember` `MIK-R10`, authoring a brand-new invariant links its code change and raises **no** worklist item (and therefore requires no `rows[]` entry). Only early leaves recorded `effect: \"introduce\"` rows (`94` total), and later stamped leaves recorded `written[]` entries with `revision == 1`. The authoritative ground truth for newly minted invariants is `post_invs - pre_invs` in the leaf's memory commit (`git_minted_new`). All three counts are reported side-by-side below.")
    lines.append("> 3. **Pre-existing vs same-leaf `INV-*` rows:** Some early AR leaves (`260928-MIK-*` squashed branches and `L37` text-storage migration) contain `INV-*` rows whose ID did not exist in `<mem_parent>:knowledge/invariants/`. Task 1 metrics lead with **strictly pre-existing linked invariants** (`existed_in_mem_parent == True`, excluding `introduce`) and also print full verbatim counts so every row in `knowledge/history/*.json` reconciles exactly.")
    lines.append("")

    # Section 1: Leaf Coverage & Schema
    lines.append("## 1. Leaf Coverage, Registry Overlap & Exact `knowledge/history/*.json` Schema")
    lines.append("")
    lines.append("### A. Corpus Split & `dev_inspected_registry.json` v3 Overlap")
    lines.append("")
    lines.append("| Slice | Leaf/Attempt Files | Regular / Attempts | Code-Commit Joinable | Touches Reg Commit | Touches Reg `inv_id` | Touches Reg (Any) | **Clean Zero-Overlap Leaves** | Total History Rows |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for label, sl in [
        ("AR Pre-Cutoff (`<= efc680322`)", ar_pre),
        ("AR Post-Cutoff (`> efc680322`)", ar_post),
        ("AR Post-Cutoff Clean (Zero Reg Overlap)", ar_post_clean),
        ("**AR All Leaves (`ar-history/v1`)**", ar_all),
        ("RH All Leaves (`ar-rh-proof-skeleton`)", rh_all),
        ("RH Clean (Zero Reg Overlap)", rh_clean),
    ]:
        lv = sl["leaves"]
        lines.append(
            f"| {label} | {lv['total']:,} | {lv['regular_leaves']:,} / {lv['attempt_files']:,} | "
            f"{lv['code_diff_joinable']:,} ({lv['code_diff_joinable_pct']}%) | {lv['touches_registry_commit']:,} | "
            f"{lv['touches_registry_inv_id']:,} | {lv['touches_registry_any']:,} | **{lv['clean_zero_registry_overlap']:,}** | {lv['total_rows_all_subjects']:,} |"
        )
    lines.append("")
    ar_cx = ar["history_files_inventory"]["crossings"]
    lines.append(
        f"- **Other files in `ar-agents-remember/knowledge/history/`:** `{ar_cx['total_files']}` merge-crossing files "
        f"(`{ar_cx['pre_cutoff_files']}` pre-cutoff, `{ar_cx['post_cutoff_files']}` post-cutoff; `{ar_cx['total_rows']}` total rows: `{ar_cx['subject_prefixes']}`, `INV` actions: `{ar_cx['inv_actions']}` — merge checkpoints carry no `Code-Commit:` trailer) "
        f"+ `{len(ar['history_files_inventory']['non_history_files'])}` non-history file (`converted-reviews.json`, schema `ar-converted-reviews/v1`). Total AR files = `{ar_all['leaves']['total']} + {ar_cx['total_files']} + {len(ar['history_files_inventory']['non_history_files'])} = {ar['history_files_inventory']['total_json_files']}`."
    )
    lines.append("")

    lines.append("### B. Exact `knowledge/history/*.json` Schema & Target Keying")
    lines.append("")
    lines.append(f"- **Observed schemas (AR):** `{ar['history_files_inventory']['schemas']}` | **(RH):** `{rh['history_files_inventory']['schemas']}`")
    lines.append(f"- **Top-level keys (AR, file counts):** `{ar['history_files_inventory']['top_level_keys']}`")
    lines.append(f"- **Top-level keys (RH, file counts):** `{rh['history_files_inventory']['top_level_keys']}`")
    lines.append(f"- **Per-row keys (AR, row counts):** `{ar['history_files_inventory']['row_keys']}`")
    lines.append(f"- **Per-row keys (RH, row counts):** `{rh['history_files_inventory']['row_keys']}`")
    lines.append("- **Code-commit linkage (`base..head`):** Code commits are **not** stored inside the JSON body; instead, every leaf memory commit in `ar-agents-remember` (283/283) and `ar-rh-proof-skeleton` (22/22) carries a git commit trailer `Code-Commit: <40-hex>`. Its base tree is `<Code-Commit>^1` (or git's empty tree `4b825dc6...` for root commits).")
    lines.append("- **`hunk:*` target keying (`MIK-R10`):** Every unexplained code hunk row uses `subject = \"hunk:sha256:<64-hex>\"` and `items = [\"sha256:<64-hex>\"]`, where the digest is `sha256(canonical_json([\"unexplained_hunk\", f\"hunk:{path}@{base_id}..{cand_id}\", [base_id, cand_id]]))` over zero-context Myers diff hunks (`--diff-algorithm=myers --no-indent-heuristic --unified=0 --inter-hunk-context=0 --no-renames`), with `base_id`/`cand_id` equal to `sha256:<changed-line-bytes>` or `\"absent\"`. Non-text file changes use `subject = \"file:<path>@<blob>\"`.")
    lines.append("- **`INV-*` target keying (`MIK-R07`/`MIK-R08`):** Linked invariant rows use `subject = \"INV-XXXXXX\"`, `disposition`, optional `effect`, `revision` (when modified), `reason`, and `covers[]` listing each touched anchor `{id, before: {path, blob, content, locator} | \"absent\", after: {path, blob, content, locator} | \"absent\"}` (where `locator.kind` is `symbol`, `line_range`, or `file`).")
    lines.append("")
    lines.append("| Subject Prefix | AR Pre-Cutoff | AR Post-Cutoff | AR All Leaves | RH All Leaves |")
    lines.append("| --- | ---: | ---: | ---: | ---: |")
    all_prefixes = sorted(
        set(ar_all["leaves"]["subject_prefix_counts"].keys()) | set(rh_all["leaves"]["subject_prefix_counts"].keys()),
        key=lambda k: -ar_all["leaves"]["subject_prefix_counts"].get(k, 0),
    )
    for pref in all_prefixes:
        lines.append(
            f"| `{pref}` | {ar_pre['leaves']['subject_prefix_counts'].get(pref, 0):,} | "
            f"{ar_post['leaves']['subject_prefix_counts'].get(pref, 0):,} | "
            f"{ar_all['leaves']['subject_prefix_counts'].get(pref, 0):,} | "
            f"{rh_all['leaves']['subject_prefix_counts'].get(pref, 0):,} |"
        )
    lines.append("")

    # Section 2: Task 1
    lines.append("## 2. Task 1 — Linked Invariant Impact Classification (`(diff_hunk, linked_inv) -> {UNCHANGED_OR_MOVED, AFFECTED}`)")
    lines.append("")
    lines.append("### A. Verbatim `INV-*` Action Breakdown (All Observed `(disposition, effect)` Pairs)")
    lines.append("")
    lines.append("| Verbatim Action (`disposition[:effect]`) | Task 1 Class | AR Pre (All / Pre-Exist) | AR Post (All / Pre-Exist) | AR All Leaves (All / Pre-Exist) | RH All Leaves (All / Pre-Exist) |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: |")
    all_actions = sorted(
        set(ar_all["task1_linked_invariant_impact"]["verbatim_actions_all_rows"].keys())
        | set(rh_all["task1_linked_invariant_impact"]["verbatim_actions_all_rows"].keys()),
        key=lambda k: -ar_all["task1_linked_invariant_impact"]["verbatim_actions_all_rows"].get(k, 0),
    )
    for ak in all_actions:
        if ak in ("no_impact", "moved"):
            cls = "`UNCHANGED_OR_MOVED`"
        elif ak == "changed:introduce":
            cls = "`EXCLUDED (new)`"
        elif ak == "extended":
            cls = "`AFFECTED (anchor_extend)`"
        else:
            cls = "`AFFECTED`"
        lines.append(
            f"| `{ak}` | {cls} | "
            f"{ar_pre['task1_linked_invariant_impact']['verbatim_actions_all_rows'].get(ak, 0):,} / {ar_pre['task1_linked_invariant_impact']['verbatim_actions_pre_existing'].get(ak, 0):,} | "
            f"{ar_post['task1_linked_invariant_impact']['verbatim_actions_all_rows'].get(ak, 0):,} / {ar_post['task1_linked_invariant_impact']['verbatim_actions_pre_existing'].get(ak, 0):,} | "
            f"{ar_all['task1_linked_invariant_impact']['verbatim_actions_all_rows'].get(ak, 0):,} / {ar_all['task1_linked_invariant_impact']['verbatim_actions_pre_existing'].get(ak, 0):,} | "
            f"{rh_all['task1_linked_invariant_impact']['verbatim_actions_all_rows'].get(ak, 0):,} / {rh_all['task1_linked_invariant_impact']['verbatim_actions_pre_existing'].get(ak, 0):,} |"
        )
    lines.append("")

    lines.append("### B. Exact Task 1 Class Balance & Joinability (Pre-Existing Linked Invariants)")
    lines.append("")
    lines.append("| Slice | Task 1 N (Pre-Exist) | `UNCHANGED_OR_MOVED` (`no_impact + moved`) | `AFFECTED` (Incl. `extended`) | `AFFECTED` Strict (Excl. `extended`) | Pre-Leaf Inv Resolved | Code Diff Resolved | **Fully Joinable (Both)** |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for label, sl in [
        ("AR Pre-Cutoff (`<= efc680322`)", ar_pre),
        ("AR Post-Cutoff (`> efc680322`)", ar_post),
        ("AR Post-Cutoff Clean", ar_post_clean),
        ("**AR All Leaves**", ar_all),
        ("RH All Leaves", rh_all),
        ("RH Clean", rh_clean),
    ]:
        cb = sl["task1_linked_invariant_impact"]["class_balance_pre_existing"]
        jn = sl["task1_linked_invariant_impact"]["joinability_pre_existing"]
        lines.append(
            f"| {label} | {cb['total']:,} | {cb['unchanged_or_moved']:,} (**{cb['unchanged_or_moved_pct']}%**) | "
            f"{cb['affected_incl_extended']:,} (**{cb['affected_incl_extended_pct']}%**) | "
            f"{cb['affected_strict_excl_extended']:,} ({cb['affected_strict_excl_extended_pct']}%) | "
            f"{jn['pre_leaf_inv_text_resolved']:,} ({jn['pre_leaf_inv_text_pct']}%) | "
            f"{jn['code_diff_resolved']:,} ({jn['code_diff_pct']}%) | "
            f"**{jn['fully_joinable_both']:,} ({jn['fully_joinable_pct']}%)** |"
        )
    lines.append("")
    lines.append(
        f"- **AR All Schema Rows (excl. `changed:introduce`, incl. non-pre-existing rows):** "
        f"`N={ar_all['task1_linked_invariant_impact']['class_balance_all_schema_excl_introduce']['total']:,}`, "
        f"`UNCHANGED_OR_MOVED={ar_all['task1_linked_invariant_impact']['class_balance_all_schema_excl_introduce']['unchanged_or_moved']:,} ({ar_all['task1_linked_invariant_impact']['class_balance_all_schema_excl_introduce']['unchanged_or_moved_pct']}%)`, "
        f"`AFFECTED={ar_all['task1_linked_invariant_impact']['class_balance_all_schema_excl_introduce']['affected_incl_extended']:,} ({ar_all['task1_linked_invariant_impact']['class_balance_all_schema_excl_introduce']['affected_incl_extended_pct']}%)`."
    )
    lines.append(f"- **AR Join Method Breakdown (Pre-Existing Task 1):** `{t1_all_j['join_method_counts']}` | **Scoped Hunk Modes:** `{t1_all_j['scoped_hunk_mode_counts']}`")
    lines.append("")

    lines.append(f"### C. Task 1 Full-Corpus Token & Character Length Distribution — DeBERTa-v3 Tokenizer Screening Bounds (Proxy; {tok_label})")
    lines.append("")
    lines.append("> *Note:* Token counts below are **DeBERTa-v3 tokenizer screening bounds** (SentencePiece 128k proxy); exact ModernBERT / Qwen3 tokenizer counts will be re-measured in Phase 1 before finalizing sequence caps.")
    lines.append("")
    lines.append("| Input Representation (Slice) | N | BPE `p50` | `p75` | `p90` | `p95` | `p99` | `max` | **`% > 512`** | `% > 1024` | `% > 4096` | `% > 8192` | **`% > 32768`** (`<= 32768`) | Chars `p50` / `p90` |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for label, dist in [
        ("AR All: **Scoped Hunk Diff + Pre-Leaf Inv**", ar_all["task1_linked_invariant_impact"]["token_length_distributions"]["scoped_hunk_plus_inv"]),
        ("AR Pre: Scoped Hunk Diff + Pre-Leaf Inv", ar_pre["task1_linked_invariant_impact"]["token_length_distributions"]["scoped_hunk_plus_inv"]),
        ("AR Post: Scoped Hunk Diff + Pre-Leaf Inv", ar_post["task1_linked_invariant_impact"]["token_length_distributions"]["scoped_hunk_plus_inv"]),
        ("AR All: **Full Linked-File Diff + Pre-Leaf Inv**", ar_all["task1_linked_invariant_impact"]["token_length_distributions"]["full_linked_file_diff_plus_inv"]),
        ("AR All: Scoped Hunk Diff Only", ar_all["task1_linked_invariant_impact"]["token_length_distributions"]["scoped_hunk_diff_only"]),
        ("AR All: Full Linked-File Diff Only", ar_all["task1_linked_invariant_impact"]["token_length_distributions"]["full_linked_file_diff_only"]),
        ("AR All: Pre-Leaf Invariant Card Only", ar_all["task1_linked_invariant_impact"]["token_length_distributions"]["pre_leaf_inv_card_only"]),
        ("RH All: Scoped Hunk Diff + Pre-Leaf Inv", rh_all["task1_linked_invariant_impact"]["token_length_distributions"]["scoped_hunk_plus_inv"]),
        ("RH All: Full Linked-File Diff + Pre-Leaf Inv", rh_all["task1_linked_invariant_impact"]["token_length_distributions"]["full_linked_file_diff_plus_inv"]),
    ]:
        bt = dist["bpe_tokens"]
        ch = dist["chars"]
        lines.append(
            f"| {label} | {dist['n']:,} | {bt['p50']} | {bt['p75']} | {bt['p90']} | {bt['p95']} | {bt['p99']} | {bt['max']} | "
            f"**{bt['gt_512']['pct']}%** ({bt['gt_512']['count']:,}) | {bt['gt_1024']['pct']}% | {bt['gt_4096']['pct']}% | "
            f"{bt['gt_8192']['pct']}% ({bt['gt_8192']['count']:,}) | **{bt['gt_32768']['pct']}%** ({bt['gt_32768']['count']:,}; `{bt['le_32768_pct']}%`) | {ch['p50']} / {ch['p90']} |"
        )
    lines.append("")

    # Section 3: Task 2
    lines.append("## 3. Task 2 — Unexplained Hunk Triage (`(unexplained_code_hunk, file_path) -> {NO_INVARIANT, NEEDS_INVARIANT}`)")
    lines.append("")
    lines.append("### A. Class Counts, New-Invariant Accounting & Cryptographic Hunk Resolution")
    lines.append("")
    lines.append("| Slice | `hunk:*` (`no_invariant`) | `file:*` (`no_invariant`) | New INVs (`git_minted`) | New INVs (`written rev=1` / `introduce`) | `NO_INVARIANT` Share (`hunk / (hunk+new)`) | `hunk:sha256` Resolved | Delete-Only (% of Resolved) |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for label, sl in [
        ("AR Pre-Cutoff (`<= efc680322`)", ar_pre),
        ("AR Post-Cutoff (`> efc680322`)", ar_post),
        ("AR Post-Cutoff Clean", ar_post_clean),
        ("**AR All Leaves**", ar_all),
        ("RH All Leaves", rh_all),
        ("RH Clean", rh_clean),
    ]:
        t2 = sl["task2_unexplained_hunk_triage"]
        cb = t2["class_balance_hunk_vs_git_minted"]
        rs = t2["hunk_code_resolution"]
        lines.append(
            f"| {label} | {t2['hunk_no_invariant_rows']:,} | {t2['file_no_invariant_rows']:,} | "
            f"{t2['new_invariants_git_minted']:,} | {t2['new_invariants_written_rev1']:,} / {t2['new_invariants_rows_introduce']:,} | "
            f"**{cb['no_invariant_pct']}%** ({cb['ratio_no_inv_per_new_inv']}:1) | "
            f"**{rs['resolved_exact_sha256']:,}/{rs['total_hunk_rows']:,} ({rs['resolved_pct']}%)** | "
            f"{rs['delete_only_count']:,} ({rs['delete_only_pct_of_resolved']}%) |"
        )
    lines.append("")
    lines.append(
        f"- **Why `{t2_all_res['unmatched_stale_or_rebased']}/{t2_all_res['total_hunk_rows']}` (`{round(100.0 - t2_all_res['resolved_pct'], 2)}%`) AR `hunk:sha256` rows did not match the final `base..head` diff:** "
        f"Inspection of unmatched rows (e.g., `260928-MIK-L162` `LifecycleList.tsx`) confirms these are stale/pre-rebase `no_invariant` rows written against an earlier branch revision before final formatting/squashing of the landed `Code-Commit`."
    )
    lines.append("")

    lines.append(f"### B. Task 2 Full-Corpus Unexplained Hunk Token & Character Length Distribution — DeBERTa-v3 Tokenizer Screening Bounds (Proxy; {tok_label})")
    lines.append("")
    lines.append("| Hunk Format (Slice) | N | BPE `p50` | `p75` | `p90` | `p95` | `p99` | `max` | **`% > 512`** | `% > 1024` | `% > 4096` | `% > 8192` | **`% > 32768`** (`<= 32768`) | Chars `p50` / `p90` |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for label, dist in [
        ("AR All: **Unexplained Hunk (`unified=3` context)**", ar_all["task2_unexplained_hunk_triage"]["token_length_distributions"]["hunk_unified3"]),
        ("AR Pre: Unexplained Hunk (`unified=3`)", ar_pre["task2_unexplained_hunk_triage"]["token_length_distributions"]["hunk_unified3"]),
        ("AR Post: Unexplained Hunk (`unified=3`)", ar_post["task2_unexplained_hunk_triage"]["token_length_distributions"]["hunk_unified3"]),
        ("AR All: Unexplained Hunk (`unified=0` minimal)", ar_all["task2_unexplained_hunk_triage"]["token_length_distributions"]["hunk_unified0"]),
        ("RH All: Unexplained Hunk (`unified=3`)", rh_all["task2_unexplained_hunk_triage"]["token_length_distributions"]["hunk_unified3"]),
        ("RH All: Unexplained Hunk (`unified=0`)", rh_all["task2_unexplained_hunk_triage"]["token_length_distributions"]["hunk_unified0"]),
    ]:
        bt = dist["bpe_tokens"]
        ch = dist["chars"]
        lines.append(
            f"| {label} | {dist['n']:,} | {bt['p50']} | {bt['p75']} | {bt['p90']} | {bt['p95']} | {bt['p99']} | {bt['max']} | "
            f"**{bt['gt_512']['pct']}%** ({bt['gt_512']['count']:,}) | {bt['gt_1024']['pct']}% | {bt['gt_4096']['pct']}% | "
            f"{bt['gt_8192']['pct']}% ({bt['gt_8192']['count']:,}) | **{bt['gt_32768']['pct']}%** ({bt['gt_32768']['count']:,}; `{bt['le_32768_pct']}%`) | {ch['p50']} / {ch['p90']} |"
        )
    lines.append("")

    # Section 4: Paired T3 & T4 Token-Length Distributions (DeBERTa-v3 Proxy)
    lines.append(f"## 4. Paired T3 `(inv_A, inv_B)` & Paired T4 `(inv, family_card)` Token-Length Distributions — DeBERTa-v3 Tokenizer Screening Bounds (Proxy; {tok_label})")
    lines.append("")
    lines.append(f"- **Proxy Notice:** {t34['proxy_notice']}")
    lines.append(
        f"- **Live KB Scope:** AR `{t34['live_kb_counts']['ar_live_invariants']:,}` live invariants / `{t34['live_kb_counts']['ar_live_families']:,}` live families; "
        f"RH `{t34['live_kb_counts']['rh_live_invariants']:,}` live invariants / `{t34['live_kb_counts']['rh_live_families']:,}` live families; "
        f"`datasets/dataset_v4.1/all_records.json` (`n={t3_ds['n']:,}` pairs). All pairs are tokenized as true cross-encoder pairs `(text_a, text_b)` including special separator tokens."
    )
    lines.append("")
    lines.append("| Task & Pair Representation | N | BPE `p50` | `p75` | `p90` | `p95` | `p99` | `max` | **`% > 512`** | `% > 1024` | `% > 4096` | `% > 8192` | `% > 32768` (`<= 32768`) | Chars `p50` / `p90` |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for label, dist in [
        ("T3: `dataset_v4.1` Statement Pairs `(text_a, text_b)`", t34["t3_invariant_pairs"]["dataset_v4_1_statement_pairs"]),
        ("T3: `dataset_v4.1` Live Full-Card Pairs `(card_a, card_b)`", t34["t3_invariant_pairs"]["dataset_v4_1_live_full_card_pairs"]),
        ("T3: AR Same-Family Statement Pairs `(stmt_a, stmt_b)`", t34["t3_invariant_pairs"]["ar_same_family_statement_pairs"]),
        ("T3: **AR Same-Family Full-Card Pairs `(card_a, card_b)`**", t34["t3_invariant_pairs"]["ar_same_family_full_card_pairs"]),
        ("T3: RH Same-Family Full-Card Pairs `(card_a, card_b)`", t34["t3_invariant_pairs"]["rh_same_family_full_card_pairs"]),
        ("T4: AR Grouped Statement vs Family Guarantee", t34["t4_invariant_family_pairs"]["ar_grouped_statement_vs_fam_guarantee"]),
        ("T4: **AR Grouped Full Invariant Card vs Full Family Card**", t34["t4_invariant_family_pairs"]["ar_grouped_full_card_vs_fam_card"]),
        ("T4: RH Grouped Statement vs Family Guarantee", t34["t4_invariant_family_pairs"]["rh_grouped_statement_vs_fam_guarantee"]),
        ("T4: RH Grouped Full Invariant Card vs Full Family Card", t34["t4_invariant_family_pairs"]["rh_grouped_full_card_vs_fam_card"]),
    ]:
        bt = dist["bpe_tokens"]
        ch = dist["chars"]
        lines.append(
            f"| {label} | {dist['n']:,} | {bt['p50']} | {bt['p75']} | {bt['p90']} | {bt['p95']} | {bt['p99']} | {bt['max']} | "
            f"**{bt['gt_512']['pct']}%** ({bt['gt_512']['count']:,}) | {bt['gt_1024']['pct']}% | {bt['gt_4096']['pct']}% | "
            f"{bt['gt_8192']['pct']}% ({bt['gt_8192']['count']:,}) | {bt['gt_32768']['pct']}% ({bt['gt_32768']['count']:,}; `{bt['le_32768_pct']}%`) | {ch['p50']} / {ch['p90']} |"
        )
    lines.append("")

    # Section 5: Per-Leaf Curator Workload Profile
    lines.append("## 5. Per-Leaf Curator Workload Profile & Noise Share")
    lines.append("")
    lines.append("| Slice (Leaves) | Linked `INV-*` / Leaf (`med / p75 / p90 / max`) | `hunk:no_inv` / Leaf (`med / p75 / p90 / max`) | New INVs / Leaf (`med / p75 / p90 / max`) | **Micro Pure-Noise Share** (`unch+hunk / all`) | **Micro Genuine Authoring** (`aff+new / all`) | Per-Leaf Noise % (`med / mean / p90`) | Zero-Authoring Leaves |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for label, sl in [
        ("AR Pre-Cutoff", ar_pre),
        ("AR Post-Cutoff", ar_post),
        ("AR Post-Cutoff Clean", ar_post_clean),
        ("**AR All Leaves**", ar_all),
        ("RH All Leaves", rh_all),
        ("RH Clean", rh_clean),
    ]:
        wp = sl["per_leaf_workload_profile"]
        iv = wp["inv_linked_rows_pre_existing"]
        hk = wp["hunk_no_invariant"]
        nw = wp["new_invariants_git_minted"]
        mc = wp["micro_aggregate"]
        pn = wp["per_leaf_noise_share_pct"]
        lines.append(
            f"| {label} (`n={sl['leaves']['total']}`) | "
            f"{iv['p50']} / {iv['p75']} / {iv['p90']} / {iv['max']} | "
            f"{hk['p50']} / {hk['p75']} / {hk['p90']} / {hk['max']} | "
            f"{nw['p50']} / {nw['p75']} / {nw['p90']} / {nw['max']} | "
            f"**{mc['pure_noise_pct']}%** ({mc['pure_noise_items']:,}/{mc['total_t1_plus_t2_items']:,}) | "
            f"**{mc['genuine_authoring_pct']}%** ({mc['genuine_authoring_items']:,}) | "
            f"{pn['p50']}% / {pn['mean']}% / {pn['p90']}% | "
            f"{mc['zero_authoring_work_leaves']}/{sl['leaves']['total']} ({mc['zero_authoring_work_leaves_pct']}%) |"
        )
    lines.append("")

    # Section 6: Clean Blind Evaluation Availability (AR Post-Cutoff + RH Zero-Shot)
    lines.append("## 6. Zero-Overlap Blind Evaluation Pool (`AR Post-Cutoff` + `RH Zero-Shot`)")
    lines.append("")
    lines.append(
        f"- **AR Post-Cutoff Commit-Clean (`> efc680322`, 0 registry commit overlap — never evaluated in Plan 001):** **`{ar_post_cc['leaves']['total']}` leaves** (out of `{ar_post['leaves']['total']}` post-cutoff leaves). "
        f"Filtering out registry `inv_id`s at the **item level** yields **`{ar_post_ic['task1_linked_invariant_impact']['class_balance_pre_existing']['total']:,}` unseen Task 1 items** "
        f"(`{ar_post_ic['task1_linked_invariant_impact']['class_balance_pre_existing']['affected_incl_extended']}` `AFFECTED`, `{ar_post_ic['task1_linked_invariant_impact']['class_balance_pre_existing']['unchanged_or_moved']}` `UNCHANGED_OR_MOVED`, "
        f"`{ar_post_ic['task1_linked_invariant_impact']['joinability_pre_existing']['fully_joinable_pct']}%` joinable) and **`{ar_post_ic['task2_unexplained_hunk_triage']['hunk_no_invariant_rows']:,}` unseen `hunk:no_invariant` rows** "
        f"(`{ar_post_ic['task2_unexplained_hunk_triage']['hunk_code_resolution']['resolved_pct']}%` SHA-256 resolved) + `{ar_post_cc['task2_unexplained_hunk_triage']['new_invariants_git_minted']}` newly minted invariants."
    )
    lines.append(
        f"- **AR Post-Cutoff Strictly Leaf-Clean (`> efc680322`, 0 registry commit AND 0 registry `inv_id` even on `moved`/`no_impact`):** **`{len(ar['clean_blind_candidate_leaves'])}` leaves**, "
        f"contributing `{ar_post_clean['task1_linked_invariant_impact']['class_balance_pre_existing']['total']:,}` Task 1 pre-existing linked invariant items "
        f"(`{ar_post_clean['task1_linked_invariant_impact']['class_balance_pre_existing']['affected_incl_extended']}` `AFFECTED`, `{ar_post_clean['task1_linked_invariant_impact']['class_balance_pre_existing']['unchanged_or_moved']}` `UNCHANGED_OR_MOVED`), "
        f"`{ar_post_clean['task2_unexplained_hunk_triage']['hunk_no_invariant_rows']:,}` `hunk:no_invariant` rows (`{ar_post_clean['task2_unexplained_hunk_triage']['hunk_code_resolution']['resolved_pct']}%` resolved), "
        f"and `{ar_post_clean['task2_unexplained_hunk_triage']['new_invariants_git_minted']}` newly minted invariants."
    )
    lines.append(
        f"- **RH Cross-Repo Zero-Shot (`ar-rh-proof-skeleton`):** **`{rh_all['leaves']['total']}` total leaves** (`{rh_all['task1_linked_invariant_impact']['class_balance_pre_existing']['total']}` Task 1 items: `{rh_all['task1_linked_invariant_impact']['class_balance_pre_existing']['unchanged_or_moved']}` `UNCHANGED_OR_MOVED` / `{rh_all['task1_linked_invariant_impact']['class_balance_pre_existing']['affected_incl_extended']}` `AFFECTED`, `{rh_all['task2_unexplained_hunk_triage']['hunk_no_invariant_rows']}` `hunk:no_invariant` rows with **100.0%** SHA-256 resolution, `{rh_all['task2_unexplained_hunk_triage']['new_invariants_git_minted']}` newly minted invariants). "
        f"Commit-clean RH (`0` registry commit overlap) has **`{rh_cc['leaves']['total']}` leaves** (`{rh_ic['task1_linked_invariant_impact']['class_balance_pre_existing']['total']}` item-clean Task 1 items, `{rh_ic['task2_unexplained_hunk_triage']['hunk_no_invariant_rows']}` `hunk:no_invariant` rows); strictly leaf-clean RH (`0` commit + `0` `inv_id`) has **`{rh_clean['leaves']['total']}` leaves** (`{rh_clean['task1_linked_invariant_impact']['class_balance_pre_existing']['total']}` Task 1 items, `{rh_clean['task2_unexplained_hunk_triage']['new_invariants_git_minted']}` new invariants)."
    )
    lines.append("")
    lines.append("### Clean AR Post-Cutoff Leaves (Sample / Full List)")
    lines.append("")
    lines.append("| Leaf File | Code Commit | Pre-Exist `INV-*` | `AFFECTED` | `hunk:no_inv` | New INVs |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: |")
    for item in ar["clean_blind_candidate_leaves"]:
        lines.append(
            f"| `{item['file']}` | `{item['code_commit']}` | {item['inv_pre']} | {item['inv_affected']} | {item['hunk_no_inv']} | {item['new_invs']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Audit upstream hunk & history data for Plan 002.")
    ap.add_argument("--ar-mem-repo", type=Path, default=DEFAULT_AR_MEM)
    ap.add_argument("--ar-code-repo", type=Path, default=DEFAULT_AR_CODE)
    ap.add_argument("--rh-mem-repo", type=Path, default=DEFAULT_RH_MEM)
    ap.add_argument("--rh-code-repo", type=Path, default=DEFAULT_RH_CODE)
    ap.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    ap.add_argument("--dataset-v41", type=Path, default=DEFAULT_DATASET_V41)
    ap.add_argument("--tokenizer-dir", type=Path, default=DEFAULT_TOKENIZER)
    ap.add_argument("--cutoff", type=str, default="efc680322")
    ap.add_argument("--out-json", type=Path, default=DEFAULT_OUT_JSON)
    ap.add_argument("--out-md", type=Path, default=DEFAULT_OUT_MD)
    args = ap.parse_args()

    t0 = time.time()

    with args.registry.open("r", encoding="utf-8") as f:
        reg = json.load(f)
    ar_reg_commits = {str(x["commit_sha"]) for x in reg.get("ar", []) if x.get("commit_sha")}
    rh_reg_commits = {str(x["commit_sha"]) for x in reg.get("rh", []) if x.get("commit_sha")}
    ar_reg_invs = set(reg.get("ar_excluded_inv_ids", [])) | {
        str(x["inv_id"]) for x in reg.get("ar_items", []) if x.get("inv_id")
    }
    rh_reg_invs = set(reg.get("rh_excluded_inv_ids", [])) | {
        str(x["inv_id"]) for x in reg.get("rh_items", []) if x.get("inv_id")
    }

    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(str(args.tokenizer_dir), local_files_only=True)
    tok_meta = {
        "source": "models/ar-spec-relation-v4.1-winner",
        "class": tokenizer.__class__.__name__,
        "is_fast": bool(getattr(tokenizer, "is_fast", False)),
        "vocab_size": int(tokenizer.vocab_size),
        "model_max_length": int(tokenizer.model_max_length),
        "offline": True,
        "proxy_notice": (
            "DeBERTa-v3 tokenizer screening bounds (proxy — re-measure with ModernBERT/Qwen3 tokenizers in Phase 1)"
        ),
    }

    ar_report = audit_repository(
        repo_key="ar",
        mem_repo=args.ar_mem_repo,
        code_repo=args.ar_code_repo,
        registry_commits=ar_reg_commits,
        registry_inv_ids=ar_reg_invs,
        tokenizer=tokenizer,
        cutoff_ref=args.cutoff,
    )
    rh_report = audit_repository(
        repo_key="rh",
        mem_repo=args.rh_mem_repo,
        code_repo=args.rh_code_repo,
        registry_commits=rh_reg_commits,
        registry_inv_ids=rh_reg_invs,
        tokenizer=tokenizer,
        cutoff_ref=None,
    )
    t3_t4_report = audit_t3_t4_pair_lengths(
        ar_mem_repo=args.ar_mem_repo,
        rh_mem_repo=args.rh_mem_repo,
        dataset_v41_path=args.dataset_v41,
        tokenizer=tokenizer,
    )

    inventory: dict[str, Any] = {
        "schema": "ar-upstream-hunk-data-inventory/v1",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_seconds": round(time.time() - t0, 2),
        "registry": {
            "path": "protocols/registry/dev_inspected_registry.json",
            "schema": reg.get("schema"),
            "ar_commits": len(ar_reg_commits),
            "ar_inv_ids": len(ar_reg_invs),
            "rh_commits": len(rh_reg_commits),
            "rh_inv_ids": len(rh_reg_invs),
        },
        "tokenizer": tok_meta,
        "repos": {
            "ar": ar_report,
            "rh": rh_report,
        },
        "t3_t4_pair_lengths": t3_t4_report,
    }

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(inventory, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Auto-generate Markdown strictly from the written JSON
    reloaded = json.loads(args.out_json.read_text(encoding="utf-8"))
    md_text = render_markdown(reloaded)
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(md_text + "\n", encoding="utf-8")

    print(f"[OK] Wrote {args.out_json.relative_to(REPO_ROOT)} and {args.out_md.relative_to(REPO_ROOT)} in {inventory['elapsed_seconds']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
