#!/usr/bin/env python3
"""
Plan 001 (v2) Track A — Zero-LLM Whole-Memory Consolidator Sweep
(`src/consolidator/scan_whole_memory.py`).

Implements a 4-stage whole-memory consolidation sweep over ALL live
(`status != "retired"` and `state != "retired"`) invariants and live families
in a read-only memory repository exported via `git archive HEAD knowledge onboarding`
into a temporary directory:

  - Stage 0 (< 0.1 ms/pair): Canonical text normalization + exact/cosmetic
    near-duplicate detection (`rapidfuzz` if installed, else `difflib.SequenceMatcher`)
    with critical-token diff tracking.
  - Stage 1 + Stage 2 (Whole-Memory Candidate Generation — ignoring file boundaries):
      * Dense embeddings via `BAAI/bge-large-en-v1.5` (GPU `cuda`, `HF_HUB_OFFLINE=1`),
        top-K (`K=15`) dense cosine neighbors (`cos >= 0.62`).
      * Lexical neighbors via in-memory SQLite FTS5 top-8 per invariant.
      * Deduplicated unordered pairs `(id_a, id_b)` (`id_a < id_b`), tagged with
        `shared_files_count`, `is_cross_file`, `same_family`, `cosine`, and
        deterministic `difflib` word-diff spans.
  - Stage 3 (3-Model Bidirectional Ensemble Reranking + Symmetry & OOD Guards):
      * Reranks eligible pairs (`stage0_exact_dup` OR `cos >= 0.72` OR `fts_top3`,
        capped cleanly at `--max-stage3-pairs`, default `1500`) in BOTH directions
        `(A, B)` and `(B, A)` across all 3 local v4.1 DeBERTa-v3-large checkpoints
        using each checkpoint's saved `calibration.json` temperature:
          1. `models/ar-spec-relation-v4.1-t5combo-vhmed`
          2. `models/ar-spec-relation-v4.1-t5combo-vhbest`
          3. `models/ar-spec-relation-v4.1-winner`
      * Records `p_ens` (mean of 6 directional/model probs), `p_models` (per-checkpoint
        sym-avg), `sigma_ens` (std across checkpoints), `delta_sym` (mean
        `|P(A,B) - P(B,A)|`), and `ood_low_cos = (cosine < 0.68)`.
      * Separates Cross-File (`shared_files_count == 0`, invisible to `impact(files)`)
        vs Same-File (`shared_files_count > 0`) proposals.
  - Missing Family Proposals (for all currently ungrouped live invariants):
      * Scores every live ungrouped invariant against its top-5 hybrid candidate live
        families using `models/ar-family-router-v2-efc680322` (`bge-reranker-base`,
        temperature from `calibration.json`), recording `p_top1`, `margin = p_top1 - p_top2`,
        `cosine`, `shared_files_count`, and `high_confidence = (p_top1 >= 0.85 and margin >= 0.25)`
        with explicit Phase 3 standalone-calibration caveats.

Outputs deterministic JSON and auto-generated Markdown reports with zero LLM cost,
exact GPU timing, CPU ONNX FP32 (`~203 ms/pair`) projections, and an explicit
`audit_sample` section for independent precision verification.
"""

from __future__ import annotations

import os

# Prevent offline DNS retry stalls in HuggingFace Hub / Transformers
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import argparse
import collections
import datetime as dt
import difflib
import gc
import glob
import hashlib
import io
import json
import re
import sqlite3
import subprocess
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from transformers import AutoModelForSequenceClassification, AutoTokenizer

try:
    from rapidfuzz import fuzz as rf_fuzz  # type: ignore[import-not-found]
    HAS_RAPIDFUZZ = True
except Exception:
    rf_fuzz = None
    HAS_RAPIDFUZZ = False

PROJECT_ROOT = Path(__file__).resolve().parents[2]
COORD_REPOS_ROOT = Path(__file__).resolve().parents[3] / "ar-coordination" / "memory-repos"

DEFAULT_REPOS: dict[str, Path] = {
    "ar": COORD_REPOS_ROOT / "ar-agents-remember",
    "rh": COORD_REPOS_ROOT / "ar-rh-proof-skeleton",
}

DEFAULT_SPEC_MODELS: list[tuple[str, Path]] = [
    ("t5combo_vhmed", PROJECT_ROOT / "models" / "ar-spec-relation-v4.1-t5combo-vhmed"),
    ("t5combo_vhbest", PROJECT_ROOT / "models" / "ar-spec-relation-v4.1-t5combo-vhbest"),
    ("v41_winner", PROJECT_ROOT / "models" / "ar-spec-relation-v4.1-winner"),
]
DEFAULT_FAM_MODEL = PROJECT_ROOT / "models" / "ar-family-router-v2-efc680322"
DEFAULT_EMB_MODEL = "BAAI/bge-large-en-v1.5"

# Measured CPU ONNX FP32 p50 latency per single DeBERTa-v3-large forward pass
# (reports/benchmarks/v41_cpu_onnx_benchmark.json & Plan 001 v2)
CPU_ONNX_MS_PER_PASS = 203.0

# Tokenization regexes matching curator_preflight_v41.py & product_baseline.py
TOKEN_RE = re.compile(r"[a-zA-Z0-9_./-]{3,}")
RAW_FTS_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{1,}")
ID_STRIP_RE = re.compile(r"\b(?:INV|FAM)-[A-Z0-9]{6}\b", re.IGNORECASE)
CANON_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[._/-][a-z0-9]+)*")
NUM_TOKEN_RE = re.compile(r"\b\d+(?:\.\d+)?%?\b")
CODE_TOKEN_RE = re.compile(r"\b(?:[A-Za-z0-9]+_[A-Za-z0-9_]+|[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+|[A-Z]{2,}[0-9_]*|[a-z]+[A-Z][A-Za-z0-9]*)\b")

FTS_STOPWORDS = {
    "the", "and", "for", "that", "with", "from", "this", "when", "only", "must",
    "not", "are", "all", "its", "any", "into", "over", "under", "each", "every",
    "one", "two", "can", "may", "will", "has", "have", "does", "without", "before",
    "after", "than", "then", "also", "other", "same", "new", "existing", "rule",
    "is", "in", "on", "to", "of", "by", "as", "at", "or", "an", "be", "if", "no", "it",
}

CRITICAL_NEG_QUANT = {
    "not", "never", "no", "none", "without", "must", "only", "always", "unless",
    "except", "forbidden", "prohibited", "refuse", "reject", "fail", "zero",
    "strictly", "all", "any", "every", "least", "most", "before", "after",
}

OOD_COS_FLOOR = 0.68
SIGMA_WARN_THR = 0.12
DELTA_SYM_WARN_THR = 0.15
FAM_HIGH_CONF_P = 0.85
FAM_HIGH_CONF_MARGIN = 0.25


def rel_display_path(p: Path) -> str:
    """Return a clean repo-relative or sibling-relative path (never /home/<user>/...)."""
    rp = p.resolve()
    try:
        return rp.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        pass
    try:
        sib = rp.relative_to(PROJECT_ROOT.parent).as_posix()
        return f"../{sib}"
    except ValueError:
        return rp.name


def canonicalize_text(text: str) -> str:
    """Canonical normalization for Stage 0 exact/cosmetic duplicate detection."""
    s = ID_STRIP_RE.sub(" ", text or "")
    s = s.replace("`", " ").replace("**", " ").replace("__", " ")
    s = s.lower()
    tokens = CANON_TOKEN_RE.findall(s)
    return " ".join(tokens)


def extract_critical_tokens(text: str) -> set[str]:
    """Extract numbers, negations/quantifiers, and code/path identifiers."""
    raw = ID_STRIP_RE.sub(" ", text or "")
    out: set[str] = set()
    for m in NUM_TOKEN_RE.findall(raw):
        out.add(m.lower())
    for m in CODE_TOKEN_RE.findall(raw):
        out.add(m.lower())
    for tok in re.findall(r"[A-Za-z]+", raw.lower()):
        if tok in CRITICAL_NEG_QUANT:
            out.add(tok)
    return out


def compute_stage0_metrics(
    raw_a: str,
    raw_b: str,
    canon_a: str,
    canon_b: str,
    hash_a: str,
    hash_b: str,
    crit_a: set[str],
    crit_b: set[str],
) -> dict[str, Any]:
    """Stage 0 deterministic lexical similarity & exact/cosmetic duplicate flags."""
    exact_dup = (hash_a == hash_b) and bool(canon_a)
    if exact_dup:
        return {
            "exact_dup": True,
            "cosmetic_near_dup": True,
            "char_ratio": 1.0,
            "word_ratio": 1.0,
            "token_set_ratio": 1.0,
            "critical_token_diff": [],
            "engine": "rapidfuzz" if HAS_RAPIDFUZZ else "difflib",
        }

    if HAS_RAPIDFUZZ and rf_fuzz is not None:
        char_ratio = float(rf_fuzz.ratio(canon_a, canon_b)) / 100.0
        token_set_ratio = float(rf_fuzz.token_set_ratio(canon_a, canon_b)) / 100.0
    else:
        char_ratio = difflib.SequenceMatcher(None, canon_a, canon_b, autojunk=False).ratio()
        ta = set(canon_a.split())
        tb = set(canon_b.split())
        inter = sorted(ta & tb)
        diff_a = sorted(ta - tb)
        diff_b = sorted(tb - ta)
        s0 = " ".join(inter)
        s1 = " ".join(inter + diff_a)
        s2 = " ".join(inter + diff_b)
        if not s0:
            token_set_ratio = difflib.SequenceMatcher(None, s1, s2, autojunk=False).ratio()
        else:
            token_set_ratio = max(
                difflib.SequenceMatcher(None, s0, s1, autojunk=False).ratio(),
                difflib.SequenceMatcher(None, s0, s2, autojunk=False).ratio(),
                difflib.SequenceMatcher(None, s1, s2, autojunk=False).ratio(),
            )

    wa = canon_a.split()
    wb = canon_b.split()
    word_ratio = difflib.SequenceMatcher(None, wa, wb, autojunk=False).ratio()
    crit_diff = sorted(crit_a ^ crit_b)
    cosmetic_near_dup = (char_ratio >= 0.96 and len(crit_diff) == 0)
    return {
        "exact_dup": False,
        "cosmetic_near_dup": cosmetic_near_dup,
        "char_ratio": round(float(char_ratio), 4),
        "word_ratio": round(float(word_ratio), 4),
        "token_set_ratio": round(float(token_set_ratio), 4),
        "critical_token_diff": crit_diff[:20],
        "engine": "rapidfuzz" if HAS_RAPIDFUZZ else "difflib",
    }


def build_diff_spans_for_model(a: str, b: str, max_words_per_side: int = 45) -> tuple[str, str]:
    """Exact diff-span augmentation matching `curator_preflight_v41.py` / `train_spec_relation_v41.py`."""
    wa = a.split()
    wb = b.split()
    sm = difflib.SequenceMatcher(None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False)
    if sm.ratio() < 0.35 or (len(wa) < 18 and len(wb) < 18):
        return a, b
    only_a: list[str] = []
    only_b: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "delete") and i2 > i1:
            only_a.append(" ".join(wa[i1:i2]))
        if tag in ("replace", "insert") and j2 > j1:
            only_b.append(" ".join(wb[j1:j2]))
    diff_a = " ; ".join(only_a)
    diff_b = " ; ".join(only_b)
    if len(diff_a.split()) > max_words_per_side:
        diff_a = " ".join(diff_a.split()[:max_words_per_side]) + "..."
    if len(diff_b.split()) > max_words_per_side:
        diff_b = " ".join(diff_b.split()[:max_words_per_side]) + "..."
    return f"{a}\n[Unique to A: {diff_a or 'none'}]", f"{b}\n[Unique to B: {diff_b or 'none'}]"


def extract_display_diff_spans(a: str, b: str, max_words_per_side: int = 45) -> tuple[str, str]:
    """Deterministic word-diff spans for audit inspection (always computed when statements differ)."""
    wa = a.split()
    wb = b.split()
    sm = difflib.SequenceMatcher(None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False)
    only_a: list[str] = []
    only_b: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "delete") and i2 > i1:
            only_a.append(" ".join(wa[i1:i2]))
        if tag in ("replace", "insert") and j2 > j1:
            only_b.append(" ".join(wb[j1:j2]))
    diff_a = " ; ".join(only_a)
    diff_b = " ; ".join(only_b)
    if len(diff_a.split()) > max_words_per_side:
        diff_a = " ".join(diff_a.split()[:max_words_per_side]) + "..."
    if len(diff_b.split()) > max_words_per_side:
        diff_b = " ".join(diff_b.split()[:max_words_per_side]) + "..."
    return diff_a, diff_b


def _extract_fts_tokens(text: str, max_terms: int = 24) -> list[str]:
    """Exact FTS5 tokenizer from `src/eval/product_baseline.py`."""
    scored: dict[str, tuple[int, int, str]] = {}
    for raw in RAW_FTS_TOKEN_RE.findall(text or ""):
        low = raw.lower()
        if low in FTS_STOPWORDS:
            continue
        is_code = (
            "_" in raw
            or any(c.isdigit() for c in raw)
            or (raw.isupper() and len(raw) >= 2)
            or (any(c.isupper() for c in raw[1:]) and any(c.islower() for c in raw))
        )
        if not is_code and len(low) < 3:
            continue
        priority = 0 if is_code else 1
        key = (priority, -len(low), low)
        if low not in scored or key < scored[low]:
            scored[low] = key
    ordered = sorted(scored.keys(), key=lambda w: scored[w])
    return ordered[:max_terms]


def _short_paths(paths: set[str], limit: int = 6) -> str:
    """Exact path compaction helper matching `curator_preflight_v41.py` & `train_family_router_v2.py`."""
    if not paths:
        return "none"
    compact = sorted({"/".join(p.split("/")[-2:]) for p in paths})
    if len(compact) > limit:
        return ", ".join(compact[:limit]) + f" (+{len(compact) - limit})"
    return ", ".join(compact)


def git_head_meta(repo_path: Path) -> dict[str, str]:
    """Read-only git HEAD metadata."""
    out = subprocess.check_output(
        ["git", "-C", str(repo_path), "show", "-s", "--format=%H%n%h%n%ci", "HEAD"],
        text=True,
    ).splitlines()
    return {
        "head_sha": out[0].strip(),
        "head_short": out[1].strip(),
        "head_date": out[2].strip(),
    }


def export_readonly_snapshot(repo_path: Path, dest_dir: Path) -> None:
    """Export `knowledge` and `onboarding` from `HEAD` via read-only `git archive`."""
    raw = subprocess.check_output(
        ["git", "-C", str(repo_path), "archive", "HEAD", "knowledge", "onboarding"]
    )
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        if hasattr(tarfile, "data_filter"):
            tf.extractall(dest_dir, filter="data")
        else:
            tf.extractall(dest_dir)


def load_snapshot_corpus(snap_dir: Path) -> dict[str, Any]:
    """Load all live invariants, live families, onboarding file anchors, and FTS5 index."""
    inv_files: dict[str, set[str]] = collections.defaultdict(set)
    ob_root = snap_dir / "onboarding"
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
                            inv_files[str(e["invariant"])].add(sp)

    fam_paths = sorted(glob.glob(str(snap_dir / "knowledge" / "families" / "*.json")))
    fams: list[dict[str, Any]] = []
    retired_fams = 0
    inv_to_fams: dict[str, list[str]] = collections.defaultdict(list)
    for p in fam_paths:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        if d.get("status") == "retired" or d.get("state") == "retired":
            retired_fams += 1
            continue
        fid = str(d["id"])
        all_routes: set[str] = set()
        non_dot_routes: set[str] = set()
        for r in d.get("routes") or []:
            rp = r if isinstance(r, str) else (r.get("path") or r.get("target") or r.get("prefix") or "")
            rp = str(rp).strip()
            if not rp:
                continue
            all_routes.add(rp)
            if rp != ".":
                non_dot_routes.add(rp)
        mems = sorted({str(m if isinstance(m, str) else m.get("id")) for m in (d.get("members") or [])})
        fam_files = set(non_dot_routes)
        for m in mems:
            fam_files.update(inv_files.get(m, set()))
            inv_to_fams[m].append(fid)
        title = (d.get("title") or "").strip()
        guar = (d.get("guarantee") or "").strip()
        text = f"{title}. {guar}".strip()
        fams.append({
            "id": fid,
            "title": title,
            "guarantee": guar,
            "text": text,
            "routes": sorted(all_routes),
            "non_dot_routes": non_dot_routes,
            "files": fam_files,
            "tokens": {t.lower() for t in TOKEN_RE.findall(text)},
            "members": mems,
        })

    inv_paths = sorted(glob.glob(str(snap_dir / "knowledge" / "invariants" / "*.json")))
    invs: list[dict[str, Any]] = []
    retired_invs = 0
    empty_stmt_invs = 0
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE VIRTUAL TABLE inv_fts USING fts5(inv_id UNINDEXED, title, statement, applicability)")

    for p in inv_paths:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        if d.get("status") == "retired" or d.get("state") == "retired":
            retired_invs += 1
            continue
        iid = str(d["id"])
        stmt = (d.get("statement") or "").strip()
        if not stmt:
            empty_stmt_invs += 1
            continue
        title = (d.get("title") or "").strip()
        appl = (d.get("applicability") or "").strip()
        canon = canonicalize_text(stmt)
        chash = hashlib.sha256(canon.encode("utf-8")).hexdigest()
        invs.append({
            "id": iid,
            "title": title,
            "statement": stmt,
            "applicability": appl,
            "families": sorted(set(inv_to_fams.get(iid, []))),
            "files": set(inv_files.get(iid, set())),
            "tokens": {t.lower() for t in TOKEN_RE.findall(stmt)},
            "canon": canon,
            "canon_sha256": chash,
            "crit_tokens": extract_critical_tokens(stmt),
        })
        conn.execute("INSERT INTO inv_fts VALUES (?, ?, ?, ?)", (iid, title, stmt, appl))

    inv_idx_by_id = {x["id"]: i for i, x in enumerate(invs)}
    grouped_count = sum(1 for x in invs if len(x["families"]) > 0)
    ungrouped_count = len(invs) - grouped_count
    anchored_count = sum(1 for x in invs if len(x["files"]) > 0)

    return {
        "invs": invs,
        "inv_idx_by_id": inv_idx_by_id,
        "fams": fams,
        "fts_conn": conn,
        "stats": {
            "total_invariant_files": len(inv_paths),
            "live_invariants": len(invs),
            "retired_invariants": retired_invs,
            "empty_statement_invariants": empty_stmt_invs,
            "total_family_files": len(fam_paths),
            "live_families": len(fams),
            "retired_families": retired_fams,
            "grouped_live_invariants": grouped_count,
            "ungrouped_live_invariants": ungrouped_count,
            "invariants_with_anchor_files": anchored_count,
            "invariants_without_anchor_files": len(invs) - anchored_count,
            "total_possible_unordered_pairs": len(invs) * (len(invs) - 1) // 2,
        },
    }


def run_fts5_neighbors(
    invs: list[dict[str, Any]],
    inv_idx_by_id: dict[str, int],
    conn: sqlite3.Connection,
    top_k: int = 8,
) -> dict[tuple[int, int], dict[str, Any]]:
    """Stage 1: SQLite FTS5 top-K lexical neighbors across the entire live corpus."""
    pair_fts: dict[tuple[int, int], dict[str, Any]] = {}
    for i, inv in enumerate(invs):
        q_terms = _extract_fts_tokens(inv["statement"], max_terms=24)
        if not q_terms:
            continue
        fts_query = " OR ".join(f'"{t}"' for t in q_terms)
        try:
            rows = conn.execute(
                "SELECT inv_id, bm25(inv_fts) AS score FROM inv_fts WHERE inv_fts MATCH ? ORDER BY score LIMIT ?",
                (fts_query, top_k + 1),
            ).fetchall()
        except sqlite3.OperationalError:
            continue
        rank = 0
        for cand_id, score in rows:
            if cand_id == inv["id"] or cand_id not in inv_idx_by_id:
                continue
            rank += 1
            if rank > top_k:
                break
            j = inv_idx_by_id[cand_id]
            lo, hi = (i, j) if invs[i]["id"] < invs[j]["id"] else (j, i)
            bm25_mag = round(abs(float(score)), 4)
            rec = pair_fts.get((lo, hi))
            if rec is None:
                pair_fts[(lo, hi)] = {"best_fts_rank": rank, "best_bm25_mag": bm25_mag}
            else:
                if rank < rec["best_fts_rank"]:
                    rec["best_fts_rank"] = rank
                if bm25_mag > rec["best_bm25_mag"]:
                    rec["best_bm25_mag"] = bm25_mag
    return pair_fts


def run_dense_neighbors(
    invs: list[dict[str, Any]],
    inv_embs: np.ndarray,
    top_k: int = 15,
    min_cos: float = 0.62,
) -> tuple[np.ndarray, dict[tuple[int, int], dict[str, Any]]]:
    """Stage 2: Exact cosine similarity matrix + top-K dense neighbors >= min_cos."""
    n = len(invs)
    if n == 0:
        return np.zeros((0, 0), dtype=np.float32), {}
    sim_mat = (inv_embs @ inv_embs.T).astype(np.float32)
    np.fill_diagonal(sim_mat, -2.0)

    k_eff = min(top_k, max(0, n - 1))
    pair_dense: dict[tuple[int, int], dict[str, Any]] = {}
    if k_eff == 0:
        return sim_mat, pair_dense

    for i in range(n):
        row = sim_mat[i]
        if k_eff < n:
            top_idx = np.argpartition(-row, k_eff)[:k_eff]
            top_idx = top_idx[np.argsort(-row[top_idx])]
        else:
            top_idx = np.argsort(-row)
        rank = 0
        for j_np in top_idx:
            j = int(j_np)
            cos_val = float(row[j])
            if cos_val < min_cos:
                break
            rank += 1
            lo, hi = (i, j) if invs[i]["id"] < invs[j]["id"] else (j, i)
            rec = pair_dense.get((lo, hi))
            if rec is None:
                pair_dense[(lo, hi)] = {"best_dense_rank": rank}
            elif rank < rec["best_dense_rank"]:
                rec["best_dense_rank"] = rank

    return sim_mat, pair_dense


@torch.no_grad()
def score_spec_checkpoint(
    model_dir: Path,
    pairs: list[tuple[str, str]],
    device: str,
    batch_size: int = 32,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any], float]:
    """Score pairs in BOTH directions (A, B) and (B, A) with a single v4.1 checkpoint."""
    cal = json.loads((model_dir / "calibration.json").read_text(encoding="utf-8"))
    temp = float(cal.get("temperature", 1.0))

    tok = AutoTokenizer.from_pretrained(model_dir)
    mod = AutoModelForSequenceClassification.from_pretrained(model_dir, dtype=torch.float32).to(device)
    mod.eval()

    def _run_dir(plist: list[tuple[str, str]]) -> np.ndarray:
        if not plist:
            return np.zeros((0,), dtype=np.float32)
        out_logits: list[np.ndarray] = []
        for start in range(0, len(plist), batch_size):
            chunk = plist[start : start + batch_size]
            pa: list[str] = []
            pb: list[str] = []
            for a, b in chunk:
                aa, bb = build_diff_spans_for_model(a, b)
                pa.append(aa)
                pb.append(bb)
            enc = tok(
                pa,
                pb,
                padding=True,
                truncation=True,
                max_length=448,
                return_tensors="pt",
            ).to(device)
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(device == "cuda")):
                logits = mod(**enc).logits.squeeze(-1)
            out_logits.append(logits.float().cpu().numpy())
        arr = np.concatenate(out_logits, axis=0)
        return 1.0 / (1.0 + np.exp(-np.clip(arr / temp, -30.0, 30.0)))

    t0 = time.perf_counter()
    p_fwd = _run_dir(pairs)
    p_rev = _run_dir([(b, a) for a, b in pairs])
    if device == "cuda":
        torch.cuda.synchronize()
    infer_sec = time.perf_counter() - t0

    del mod, tok
    gc.collect()
    if device == "cuda":
        torch.cuda.empty_cache()

    return p_fwd, p_rev, cal, infer_sec


@torch.no_grad()
def score_missing_families(
    invs: list[dict[str, Any]],
    inv_embs: np.ndarray,
    fams: list[dict[str, Any]],
    fam_embs: np.ndarray,
    fam_model_dir: Path,
    device: str,
    top_cands_per_inv: int = 5,
    batch_size: int = 64,
) -> tuple[list[dict[str, Any]], dict[str, Any], float, int]:
    """Score every live ungrouped invariant against its top-5 hybrid candidate live families."""
    ungrouped_idxs = [i for i, x in enumerate(invs) if len(x["families"]) == 0]
    cal = json.loads((fam_model_dir / "calibration.json").read_text(encoding="utf-8"))
    temp = float(cal.get("temperature", 1.0))

    if not ungrouped_idxs or not fams:
        return [], cal, 0.0, 0

    # Pre-select top-5 hybrid candidate live families per ungrouped invariant:
    # Up to 2 shared-file families (by shared_files_count desc, cosine desc),
    # filled to top_cands_per_inv with highest dense cosine live families.
    sim_if = (inv_embs[ungrouped_idxs] @ fam_embs.T).astype(np.float32)

    all_pairs_txt: list[tuple[str, str]] = []
    pair_meta: list[tuple[int, int, int, float, list[str]]] = []  # (u_pos, inv_idx, fam_idx, cos, shared_files)

    k_fams = min(top_cands_per_inv, len(fams))
    for u_pos, inv_idx in enumerate(ungrouped_idxs):
        inv = invs[inv_idx]
        i_files = inv["files"]
        i_dirs = {"/".join(p.split("/")[:-1]) for p in i_files if "/" in p}
        sims = sim_if[u_pos]

        chosen: list[int] = []
        chosen_set: set[int] = set()

        # 1. Shared-file priority (up to 2 slots so file-anchored families are never starved)
        if i_files:
            shared_fams = []
            for j, f in enumerate(fams):
                ov = len(i_files & f["files"])
                if ov > 0:
                    shared_fams.append((ov, float(sims[j]), j))
            shared_fams.sort(key=lambda x: (-x[0], -x[1], x[2]))
            for _ov, _cs, j in shared_fams[: min(2, k_fams)]:
                chosen.append(j)
                chosen_set.add(j)

        # 2. Fill remaining slots up to k_fams by dense cosine
        for j_np in np.argsort(-sims):
            if len(chosen) >= k_fams:
                break
            j = int(j_np)
            if j not in chosen_set:
                chosen.append(j)
                chosen_set.add(j)

        for j in chosen:
            f = fams[j]
            # Leave-one-out safe file set (ungrouped inv is not a member, still safe)
            f_files = f["files"]
            shared = sorted(i_files & f_files)
            f_dirs = {"/".join(p.split("/")[:-1]) for p in f_files if "/" in p}
            sdirs = i_dirs & f_dirs
            a_txt = f"{inv['statement']}\nAnchored files: {_short_paths(i_files, 6)}"
            b_txt = (
                f"{f['text']}\n"
                f"Family files: {_short_paths(f_files, 6)}\n"
                f"Overlap: {len(shared)} exact files ({_short_paths(set(shared), 4)}), {len(sdirs)} shared folders"
            )
            all_pairs_txt.append((a_txt, b_txt))
            pair_meta.append((u_pos, inv_idx, j, float(sims[j]), shared))

    tok = AutoTokenizer.from_pretrained(fam_model_dir)
    mod = AutoModelForSequenceClassification.from_pretrained(fam_model_dir, dtype=torch.float32).to(device)
    mod.eval()

    t0 = time.perf_counter()
    probs_chunks: list[np.ndarray] = []
    for start in range(0, len(all_pairs_txt), batch_size):
        chunk = all_pairs_txt[start : start + batch_size]
        enc = tok(
            [a for a, _ in chunk],
            [b for _, b in chunk],
            padding=True,
            truncation=True,
            max_length=384,
            return_tensors="pt",
        ).to(device)
        with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(device == "cuda")):
            logits = mod(**enc).logits.squeeze(-1)
        arr = logits.float().cpu().numpy()
        probs_chunks.append(1.0 / (1.0 + np.exp(-np.clip(arr / temp, -30.0, 30.0))))
    if device == "cuda":
        torch.cuda.synchronize()
    infer_sec = time.perf_counter() - t0

    del mod, tok
    gc.collect()
    if device == "cuda":
        torch.cuda.empty_cache()

    all_probs = np.concatenate(probs_chunks, axis=0) if probs_chunks else np.zeros((0,), dtype=np.float32)

    by_inv: dict[int, list[dict[str, Any]]] = collections.defaultdict(list)
    for (u_pos, inv_idx, fam_idx, cos_val, shared), p_val in zip(pair_meta, all_probs.tolist()):
        f = fams[fam_idx]
        by_inv[inv_idx].append({
            "id": f["id"],
            "title": f["title"],
            "guarantee": f["guarantee"],
            "routes": f["routes"],
            "member_count": len(f["members"]),
            "anchor_files_count": len(f["files"]),
            "p_join": round(float(p_val), 4),
            "cosine": round(float(cos_val), 4),
            "shared_files_count": len(shared),
            "shared_files": shared,
        })

    proposals: list[dict[str, Any]] = []
    for inv_idx in ungrouped_idxs:
        inv = invs[inv_idx]
        cands = by_inv.get(inv_idx, [])
        if not cands:
            continue
        cands.sort(key=lambda x: (-x["p_join"], -x["cosine"], x["id"]))
        top1 = cands[0]
        top2 = cands[1] if len(cands) > 1 else None
        p_top1 = top1["p_join"]
        p_top2 = top2["p_join"] if top2 is not None else 0.0
        margin = round(p_top1 - p_top2, 4)
        high_conf = (p_top1 >= FAM_HIGH_CONF_P) and (margin >= FAM_HIGH_CONF_MARGIN)
        proposals.append({
            "invariant": {
                "id": inv["id"],
                "title": inv["title"],
                "statement": inv["statement"],
                "applicability": inv["applicability"],
                "anchor_files": sorted(inv["files"]),
            },
            "top1_family": {
                "id": top1["id"],
                "title": top1["title"],
                "guarantee": top1["guarantee"],
                "routes": top1["routes"],
                "member_count": top1["member_count"],
                "anchor_files_count": top1["anchor_files_count"],
            },
            "p_top1": p_top1,
            "top2_family_id": top2["id"] if top2 is not None else None,
            "top2_family_title": top2["title"] if top2 is not None else None,
            "p_top2": p_top2,
            "margin": margin,
            "cosine": top1["cosine"],
            "shared_files_count": top1["shared_files_count"],
            "shared_files": top1["shared_files"],
            "high_confidence": high_conf,
            "top5_candidates": [
                {
                    "id": c["id"],
                    "title": c["title"],
                    "p_join": c["p_join"],
                    "cosine": c["cosine"],
                    "shared_files_count": c["shared_files_count"],
                }
                for c in cands
            ],
        })

    proposals.sort(
        key=lambda x: (
            not x["high_confidence"],
            -x["p_top1"],
            -x["margin"],
            -x["cosine"],
            x["invariant"]["id"],
        )
    )
    for rank, prop in enumerate(proposals, 1):
        prop["rank"] = rank

    return proposals, cal, infer_sec, len(all_pairs_txt)


def _format_duration(seconds: float) -> str:
    if seconds < 60.0:
        return f"{seconds:.1f}s"
    if seconds < 3600.0:
        return f"{seconds / 60.0:.2f} min"
    return f"{seconds / 3600.0:.2f} hr"


def _md_escape_inline(text: str) -> str:
    return (text or "").replace("\n", " ").replace("|", "\\|").strip()


def render_markdown_report(data: dict[str, Any]) -> str:
    """Auto-generate the full Markdown report directly from the JSON results dict."""
    meta = data["metadata"]
    corpus = data["corpus_stats"]
    funnel = data["funnel_counts"]
    summary = data["proposal_summary"]
    fam_sum = data["missing_family_summary"]
    timing = data["timing"]
    proj = data["cpu_onnx_projection"]
    audit = data["audit_sample"]
    repo_slug = meta["repo_slug"].upper()

    lines: list[str] = []
    lines.append(f"# Track A — Whole-Memory Consolidator Sweep (`{meta['repo_name']}`)")
    lines.append("")
    lines.append(f"- **Generated by:** `{meta['script']}` (100% auto-generated from `{meta['json_report_path']}`, zero hand-edited tables)")
    lines.append(f"- **Generated at:** `{meta['generated_at_utc']}`")
    lines.append(f"- **Memory Repo (read-only `git archive`):** `{meta['repo_path_rel']}` at `HEAD={meta['git_head_short']}` (`{meta['git_head_date']}`)")
    lines.append(f"- **Hardware:** `{meta['device']}` (`{meta['gpu_name'] or 'CPU'}`) | **LLM Scan Cost:** `$0.00` (Zero-LLM System-1 Sweep)")
    lines.append(f"- **Ensemble Checkpoints (bidirectional `(A,B)` + `(B,A)` with saved `calibration.json` temperatures):**")
    for m in meta["spec_models"]:
        lines.append(
            f"  - `{m['name']}` (`{m['path']}`, arm=`{m['arm']}`, seed=`{m['seed']}`, `T={m['temperature']:.4f}`)"
        )
    fm = meta["family_model"]
    lines.append(f"- **Family Router:** `{fm['path']}` (`T={fm['temperature']:.4f}`, cutoff=`{fm['cutoff_sha']}`)")
    lines.append(f"- **Stage-0 Lexical Engine:** `{meta['stage0_engine']}` (`rapidfuzz` installed: `{meta['has_rapidfuzz']}`)")
    lines.append("")

    lines.append("> [!IMPORTANT]")
    lines.append("> **Scope, OOD Guards & Honest Calibration Caveats:**")
    lines.append("> 1. **System 1 is advisory only** — all proposals below are read-only candidates for human/System-2 audit; zero memory records were modified.")
    lines.append("> 2. **Whole-memory cross-file discovery:** Stage 1 (SQLite FTS5 top-8) + Stage 2 (`bge-large` top-15, `cos >= 0.62`) ignore file boundaries completely so **Cross-File (`shared_files == 0`)** duplicate debt invisible to per-leaf `impact(files)` is surfaced alongside Same-File pairs.")
    lines.append(f"> 3. **Cosine-floor & epistemic OOD guards:** Pairs with `cosine < {OOD_COS_FLOOR:.2f}` are tagged `ood_low_cos = true` and demoted below in-distribution proposals (and disclosed separately below) to prevent the `run009` low-cosine OOD false-positive mode. Pairs with `sigma_ens > {SIGMA_WARN_THR:.2f}` or `delta_sym > {DELTA_SYM_WARN_THR:.2f}` are flagged as high-uncertainty.")
    lines.append(f"> 4. **Phase 3 Family Router standalone-calibration caveat:** `ar-family-router-v2-efc680322` was trained without standalone negatives and uses 1-DOF temperature scaling (`T={fm['temperature']:.4f}`), which preserved only `5/18` standalone items in `run009` at `P >= 0.50`. Flagging `p_top1 >= {FAM_HIGH_CONF_P:.2f}` AND `margin >= {FAM_HIGH_CONF_MARGIN:.2f}` is an interim high-precision filter; Phase 3.1 standalone-negative retraining + Platt/Beta calibration + Conformal Risk Control is required before automated family routing.")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Section 1: Corpus & 4-Stage Funnel Summary
    lines.append("## 1. Corpus & 4-Stage Whole-Memory Funnel")
    lines.append("")
    lines.append("| Metric | Count |")
    lines.append("| :--- | ---: |")
    lines.append(f"| Live Invariants (`status != retired`) | **{corpus['live_invariants']:,}** (retired: {corpus['retired_invariants']:,}) |")
    lines.append(f"| Live Families (`status != retired`) | **{corpus['live_families']:,}** (retired: {corpus['retired_families']:,}) |")
    lines.append(f"| Grouped / Ungrouped Live Invariants | {corpus['grouped_live_invariants']:,} grouped / **{corpus['ungrouped_live_invariants']:,} ungrouped** |")
    lines.append(f"| Invariants With / Without Anchor Files | {corpus['invariants_with_anchor_files']:,} anchored / {corpus['invariants_without_anchor_files']:,} unanchored |")
    lines.append(f"| All Unordered Invariant Pairs `C(N, 2)` | {corpus['total_possible_unordered_pairs']:,} |")
    lines.append(f"| **Stage 0:** Exact Canonical Duplicates (`sha256` match) | **{funnel['stage0_exact_dup_pairs']:,}** |")
    lines.append(f"| **Stage 0:** Cosmetic Near-Duplicates (`ratio >= 0.96`, 0 critical-token diff) | **{funnel['stage0_cosmetic_near_dup_pairs']:,}** |")
    lines.append(f"| **Stage 1:** SQLite FTS5 Top-8 Unordered Pairs | {funnel['stage1_fts5_top8_pairs']:,} (top-3: {funnel['stage1_fts5_top3_pairs']:,}) |")
    lines.append(f"| **Stage 2:** Dense `bge-large` Top-15 (`cos >= {meta['dense_min_cos']:.2f}`) Pairs | {funnel['stage2_dense_top15_pairs']:,} |")
    lines.append(f"| **Stage 1+2 Union:** Deduplicated Whole-Memory Candidate Pairs | **{funnel['union_candidate_pairs']:,}** (cross-file: {funnel['union_cross_file_pairs']:,} / same-file: {funnel['union_same_file_pairs']:,}) |")
    lines.append(f"| **Stage 3 Eligible** (`exact_dup` OR `cos >= {meta['stage3_min_cos']:.2f}` OR `fts_top3`) | {funnel['stage3_eligible_pairs']:,} (exact: {funnel['stage3_eligible_exact']:,}, `cos >= {meta['stage3_min_cos']:.2f}`: {funnel['stage3_eligible_cos_ge_thr']:,}, `fts_top3`-only: {funnel['stage3_eligible_fts_top3_only']:,}) |")
    lines.append(f"| **Stage 3 Scored** (cap `{meta['max_stage3_pairs']:,}`, dropped `{funnel['stage3_capped_dropped']:,}`) | **{funnel['stage3_scored_pairs']:,}** (cross-file: {funnel['stage3_scored_cross_file']:,} / same-file: {funnel['stage3_scored_same_file']:,}, min cos: `{funnel['stage3_scored_min_cos']:.4f}`) |")
    lines.append(f"| **Missing Family Pairs Scored** (ungrouped × top-5 families) | {fam_sum['ungrouped_invariants_scored']:,} invariants ({fam_sum['total_family_pairs_scored']:,} pairs) |")
    lines.append("")

    # Section 2: Duplicate / Subsumption Proposal Distribution
    lines.append("## 2. Stage 3 Duplicate / Subsumption Proposals (Cross-File vs Same-File)")
    lines.append("")
    lines.append("| Probability / Guard Band | Cross-File (`shared_files == 0`) | Same-File (`shared_files > 0`) | Combined Total |")
    lines.append("| :--- | ---: | ---: | ---: |")
    for label, key in [
        ("Stage 3 Scored Pairs", "scored_total"),
        ("In-Distribution (`cos >= 0.68`) & `p_ens >= 0.85`", "id_p_ge_085"),
        ("In-Distribution (`cos >= 0.68`) & `p_ens >= 0.70`", "id_p_ge_070"),
        ("In-Distribution Clean (`cos >= 0.68`, `p_ens >= 0.70`, `sigma <= 0.12`, `delta_sym <= 0.15`)", "id_clean_high_conf"),
        ("In-Distribution (`cos >= 0.68`) & `p_ens >= 0.50`", "id_p_ge_050"),
        ("In-Distribution (`cos >= 0.68`) & `p_ens >= 0.35`", "id_p_ge_035"),
        ("OOD Guarded (`cos < 0.68`) with `p_ens >= 0.50` (demoted!)", "ood_p_ge_050"),
        ("All Scored (`p_ens >= 0.50`, incl. OOD)", "all_p_ge_050"),
    ]:
        c_val = summary["cross_file"][key]
        s_val = summary["same_file"][key]
        t_val = summary["combined"][key]
        lines.append(f"| {label} | {c_val:,} | {s_val:,} | **{t_val:,}** |")
    lines.append("")
    lines.append(
        f"- **Same-family vs cross-family split among In-Distribution `p_ens >= 0.50`:** "
        f"`{summary['combined']['id_p_ge_050_same_family']:,}` share a live family, "
        f"`{summary['combined']['id_p_ge_050_diff_family']:,}` do not."
    )
    lines.append("")

    # Section 3: Runtime & CPU ONNX Projection
    lines.append("## 3. Measured GPU Runtime & CPU ONNX FP32 (`~203 ms/pair`) Projection")
    lines.append("")
    lines.append("| Stage / Workload | Measured GPU Wall Time | Notes |")
    lines.append("| :--- | ---: | :--- |")
    lines.append(f"| Read-Only `git archive` Export | {timing['git_archive_export_sec']:.2f}s | Isolated temp directory, zero writes to memory repo |")
    lines.append(f"| Corpus Parse + SQLite FTS5 Build | {timing['index_load_and_fts_sec']:.2f}s | {corpus['live_invariants']:,} invs + {corpus['live_families']:,} fams |")
    lines.append(f"| Stage 0 (Exact Hash + Lexical Diff on Union) | {timing['stage0_sec']:.3f}s | `{timing['stage0_ms_per_pair']:.4f} ms/pair` over {funnel['union_candidate_pairs']:,} union pairs |")
    lines.append(f"| Stage 1 (FTS5 Top-8 Lexical Neighbors) | {timing['stage1_fts5_sec']:.2f}s | All {corpus['live_invariants']:,} live invariants |")
    lines.append(f"| Stage 2 (`bge-large` Embed + Exact Cosine Top-15) | {timing['stage2_bge_embed_and_ann_sec']:.2f}s | Model load: {timing['bge_model_load_sec']:.2f}s (excluded from compute row) |")
    lines.append(f"| Stage 3 (3-Model Bidirectional DeBERTa-v3-large) | {timing['stage3_infer_sec']:.2f}s | {funnel['stage3_scored_pairs']:,} pairs × 6 passes (`{timing['stage3_ms_per_pair_gpu']:.2f} ms/pair` ensemble, `{timing['stage3_ms_per_pass_gpu']:.2f} ms/pass`) |")
    lines.append(f"| Missing Family Router (`bge-reranker-base`) | {timing['family_router_infer_sec']:.2f}s | {fam_sum['total_family_pairs_scored']:,} pairs (`{timing['family_router_ms_per_pair_gpu']:.2f} ms/pair`) |")
    lines.append(f"| **Total Sweep Compute (excl. model cold loads)** | **{timing['total_compute_sec']:.2f}s** | **Total E2E Wall (incl. all model loads): `{timing['total_wall_sec']:.2f}s`** |")
    lines.append("")
    lines.append("### CPU ONNX FP32 Projection (`203 ms` per DeBERTa-v3-large forward pass)")
    lines.append("")
    lines.append("| Configuration | Forward Passes | Projected CPU ONNX Time | Speedup vs Brute-Force `C(N,2)` |")
    lines.append("| :--- | ---: | ---: | ---: |")
    lines.append(f"| Funnel Stage 3 — 1 Model, 1 Direction | {proj['stage3_1model_1dir_passes']:,} | {_format_duration(proj['stage3_1model_1dir_sec'])} | {proj['funnel_reduction_factor']:.1f}× fewer pairs |")
    lines.append(f"| Funnel Stage 3 — 1 Model, Bidirectional (2 passes) | {proj['stage3_1model_bidir_passes']:,} | {_format_duration(proj['stage3_1model_bidir_sec'])} | {proj['funnel_reduction_factor']:.1f}× fewer pairs |")
    lines.append(f"| Funnel Stage 3 — Full 3-Model Bidirectional Ensemble (6 passes) | {proj['stage3_3model_bidir_passes']:,} | **{_format_duration(proj['stage3_3model_bidir_sec'])}** | {proj['funnel_reduction_factor']:.1f}× fewer pairs |")
    lines.append(f"| Brute-Force All `C(N, 2)` — 1 Model, 1 Direction | {proj['bruteforce_1model_1dir_passes']:,} | {_format_duration(proj['bruteforce_1model_1dir_sec'])} | 1.0× (baseline) |")
    lines.append(f"| Brute-Force All `C(N, 2)` — 3-Model Bidirectional (6 passes) | {proj['bruteforce_3model_bidir_passes']:,} | {_format_duration(proj['bruteforce_3model_bidir_sec'])} | 1.0× (baseline) |")
    lines.append("")

    # Section 4: Missing Family Proposals Summary
    lines.append("## 4. Missing Family Proposals (Currently Ungrouped Live Invariants)")
    lines.append("")
    lines.append("| Metric | Count |")
    lines.append("| :--- | ---: |")
    lines.append(f"| Ungrouped Live Invariants Scored | {fam_sum['ungrouped_invariants_scored']:,} |")
    lines.append(f"| High-Confidence Proposals (`p_top1 >= {FAM_HIGH_CONF_P:.2f}` AND `margin >= {FAM_HIGH_CONF_MARGIN:.2f}`) | **{fam_sum['high_confidence_count']:,}** ({fam_sum['high_confidence_pct']:.1f}%) |")
    lines.append(f"| High-Confidence With `shared_files_count > 0` | **{fam_sum['high_confidence_with_shared_files']:,}** |")
    lines.append(f"| Raw `p_top1 >= 0.85` (any margin) | {fam_sum['p_top1_ge_085_count']:,} |")
    lines.append(f"| Raw `p_top1 >= 0.50` (uncalibrated standalone caveat!) | {fam_sum['p_top1_ge_050_count']:,} |")
    lines.append("")

    def _render_dup_section(title: str, items: list[dict[str, Any]]) -> None:
        lines.append(f"### {title} ({len(items)})")
        lines.append("")
        if not items:
            lines.append("*(none)*")
            lines.append("")
            return
        lines.append("| Audit ID | Pair (`A` vs `B`) | `p_ens` | `p_models` (`vhmed`/`vhbest`/`win`) | `sigma` | `delta_sym` | `cos` | Shared Files | Same Fam | Stage 0 / Flags |")
        lines.append("| :--- | :--- | ---: | :--- | ---: | ---: | ---: | ---: | :---: | :--- |")
        for x in items:
            aid = x.get("audit_id") or f"#{x['rank']}"
            pm = x["p_models"]
            pm_str = f"{pm['t5combo_vhmed']:.3f}/{pm['t5combo_vhbest']:.3f}/{pm['v41_winner']:.3f}"
            flags = []
            if x["stage0"]["exact_dup"]:
                flags.append("EXACT_DUP")
            elif x["stage0"]["cosmetic_near_dup"]:
                flags.append("COSMETIC_DUP")
            if x["ood_low_cos"]:
                flags.append("OOD_LOW_COS")
            if x["uncertainty_flags"]["high_sigma_ens"]:
                flags.append("HIGH_SIGMA")
            if x["uncertainty_flags"]["high_delta_sym"]:
                flags.append("HIGH_SYM_GAP")
            if not flags:
                flags.append("CLEAN" if x["uncertainty_flags"]["clean_high_conf"] else "OK")
            lines.append(
                f"| `{aid}` | `{x['inv_a']['id']}` ↔ `{x['inv_b']['id']}` | **{x['p_ens']:.4f}** | `{pm_str}` | "
                f"{x['sigma_ens']:.4f} | {x['delta_sym']:.4f} | {x['cosine']:.4f} | {x['shared_files_count']} | "
                f"{'Yes' if x['same_family'] else 'No'} | {', '.join(flags)} |"
            )
        lines.append("")
        for x in items:
            aid = x.get("audit_id") or f"#{x['rank']}"
            ia = x["inv_a"]
            ib = x["inv_b"]
            lines.append(
                f"#### `{aid}` — `{ia['id']}` ↔ `{ib['id']}` "
                f"(`p_ens={x['p_ens']:.4f}`, `cos={x['cosine']:.4f}`, `sigma={x['sigma_ens']:.4f}`, "
                f"`delta_sym={x['delta_sym']:.4f}`, `shared_files={x['shared_files_count']}`)"
            )
            lines.append(f"- **`{ia['id']}`** ({ia['title'] or 'untitled'}) | families: `{', '.join(ia['families']) or 'UNGROUPED'}` | anchors: `{', '.join(ia['anchor_files'][:6]) or 'none'}`" + (f" (+{len(ia['anchor_files']) - 6})" if len(ia["anchor_files"]) > 6 else ""))
            lines.append(f"  > {ia['statement']}")
            lines.append(f"- **`{ib['id']}`** ({ib['title'] or 'untitled'}) | families: `{', '.join(ib['families']) or 'UNGROUPED'}` | anchors: `{', '.join(ib['anchor_files'][:6]) or 'none'}`" + (f" (+{len(ib['anchor_files']) - 6})" if len(ib["anchor_files"]) > 6 else ""))
            lines.append(f"  > {ib['statement']}")
            if x["shared_files"]:
                lines.append(f"- **Shared anchor files ({x['shared_files_count']}):** `{', '.join(x['shared_files'][:8])}`")
            lines.append(f"- **Word diff — Only in `{ia['id']}`:** `{x['diff_only_a'] or '(none)'}`")
            lines.append(f"- **Word diff — Only in `{ib['id']}`:** `{x['diff_only_b'] or '(none)'}`")
            lines.append("")

    # Section 5: Audit Sample — Duplicate / Subsumption Proposals
    lines.append(f"## 5. Audit Sample — Top {repo_slug} Duplicate / Subsumption Proposals")
    lines.append("")
    if meta["repo_slug"] == "ar":
        _render_dup_section("5.1 Cross-File Duplicate Proposals (`shared_files == 0` — Invisible to `impact(files)`)", audit["duplicate_proposals_cross_file"])
        _render_dup_section("5.2 Same-File Duplicate / Subsumption Proposals (`shared_files > 0`)", audit["duplicate_proposals_same_file"])
    else:
        _render_dup_section("5.1 Top Combined RH Duplicate / Subsumption Proposals", audit["duplicate_proposals_combined"])

    # Section 6: OOD-Guarded High-Probability Pairs (Disclosed Transparently)
    ood_high = data["ood_guarded_high_p_pairs"]
    lines.append(f"## 6. OOD-Guarded Pairs (`cosine < {OOD_COS_FLOOR:.2f}` with `p_ens >= 0.50`) — Demoted From Top Proposals")
    lines.append("")
    if not ood_high:
        lines.append("*(none — 0 low-cosine pairs reached `p_ens >= 0.50`)*")
        lines.append("")
    else:
        lines.append(f"Total OOD-guarded pairs with `p_ens >= 0.50`: **{len(ood_high)}** (showing up to 15):")
        lines.append("")
        lines.append("| Pair | `p_ens` | `cos` | `sigma` | `delta_sym` | Shared Files | FTS Rank |")
        lines.append("| :--- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for x in ood_high[:15]:
            lines.append(
                f"| `{x['inv_a']['id']}` ↔ `{x['inv_b']['id']}` | {x['p_ens']:.4f} | {x['cosine']:.4f} | "
                f"{x['sigma_ens']:.4f} | {x['delta_sym']:.4f} | {x['shared_files_count']} | {x['retrieval']['best_fts_rank'] or '-'} |"
            )
        lines.append("")

    # Section 7: Audit Sample — Missing Family Proposals
    fam_audit = audit["missing_family_proposals"]
    lines.append(f"## 7. Audit Sample — Top {repo_slug} Missing Family Proposals ({len(fam_audit)})")
    lines.append("")
    if not fam_audit:
        lines.append("*(no ungrouped live invariants)*")
        lines.append("")
    else:
        lines.append("| Audit ID | Invariant | Proposed Family | `p_top1` | `p_top2` | `margin` | `cos` | Shared Files | High-Conf |")
        lines.append("| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | :---: |")
        for f in fam_audit:
            aid = f.get("audit_id") or f"#{f['rank']}"
            inv = f["invariant"]
            fam = f["top1_family"]
            lines.append(
                f"| `{aid}` | `{inv['id']}` | `{fam['id']}` ({_md_escape_inline(fam['title'])[:42]}) | "
                f"**{f['p_top1']:.4f}** | {f['p_top2']:.4f} | {f['margin']:.4f} | {f['cosine']:.4f} | "
                f"{f['shared_files_count']} | {'YES' if f['high_confidence'] else 'no'} |"
            )
        lines.append("")
        for f in fam_audit:
            aid = f.get("audit_id") or f"#{f['rank']}"
            inv = f["invariant"]
            fam = f["top1_family"]
            lines.append(
                f"#### `{aid}` — `{inv['id']}` → `{fam['id']}` "
                f"(`p_top1={f['p_top1']:.4f}`, `margin={f['margin']:.4f}`, `cos={f['cosine']:.4f}`, `shared_files={f['shared_files_count']}`)"
            )
            lines.append(f"- **Ungrouped Invariant `{inv['id']}`** ({inv['title'] or 'untitled'}) | anchors: `{', '.join(inv['anchor_files'][:6]) or 'none'}`")
            lines.append(f"  > {inv['statement']}")
            lines.append(f"- **Proposed Family `{fam['id']}`** ({fam['title']}) | members: `{fam['member_count']}` | routes: `{', '.join(fam['routes'][:6]) or 'none'}`")
            lines.append(f"  > {fam['guarantee']}")
            if f["shared_files"]:
                lines.append(f"- **Shared anchor files ({f['shared_files_count']}):** `{', '.join(f['shared_files'][:8])}`")
            cands_str = ", ".join(f"`{c['id']}` ({c['p_join']:.3f}, cos={c['cosine']:.3f})" for c in f["top5_candidates"])
            lines.append(f"- **Top-5 scored families:** {cands_str}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _summarize_bucket(items: list[dict[str, Any]]) -> dict[str, int]:
    id_items = [x for x in items if not x["ood_low_cos"]]
    ood_items = [x for x in items if x["ood_low_cos"]]
    id_p50 = [x for x in id_items if x["p_ens"] >= 0.50]
    return {
        "scored_total": len(items),
        "id_p_ge_085": sum(1 for x in id_items if x["p_ens"] >= 0.85),
        "id_p_ge_070": sum(1 for x in id_items if x["p_ens"] >= 0.70),
        "id_clean_high_conf": sum(1 for x in id_items if x["uncertainty_flags"]["clean_high_conf"]),
        "id_p_ge_050": len(id_p50),
        "id_p_ge_035": sum(1 for x in id_items if x["p_ens"] >= 0.35),
        "id_p_ge_050_same_family": sum(1 for x in id_p50 if x["same_family"]),
        "id_p_ge_050_diff_family": sum(1 for x in id_p50 if not x["same_family"]),
        "ood_p_ge_050": sum(1 for x in ood_items if x["p_ens"] >= 0.50),
        "all_p_ge_050": sum(1 for x in items if x["p_ens"] >= 0.50),
    }


def sweep_memory_repo(
    repo_slug: str,
    repo_path: Path,
    out_json: Path,
    out_md: Path,
    emb_model: SentenceTransformer,
    bge_load_sec: float,
    device: str,
    dense_top_k: int = 15,
    dense_min_cos: float = 0.62,
    fts_top_k: int = 8,
    stage3_min_cos: float = 0.72,
    max_stage3_pairs: int = 1500,
    spec_batch_size: int = 32,
    fam_batch_size: int = 64,
) -> dict[str, Any]:
    """Execute the full 4-stage whole-memory consolidator sweep on one read-only memory repo."""
    t_wall_start = time.perf_counter()
    head_meta = git_head_meta(repo_path)

    with tempfile.TemporaryDirectory(prefix=f"ar_consolidator_{repo_slug}_") as tmp_dir:
        snap_dir = Path(tmp_dir)
        t0 = time.perf_counter()
        export_readonly_snapshot(repo_path, snap_dir)
        t_export = time.perf_counter() - t0

        t0 = time.perf_counter()
        corpus = load_snapshot_corpus(snap_dir)
        t_load = time.perf_counter() - t0

    invs = corpus["invs"]
    inv_idx_by_id = corpus["inv_idx_by_id"]
    fams = corpus["fams"]
    fts_conn = corpus["fts_conn"]
    stats = corpus["stats"]

    # Stage 0A: Exact canonical hash groups across ALL live invariants (O(N))
    t0_s0_exact = time.perf_counter()
    by_canon_hash: dict[str, list[int]] = collections.defaultdict(list)
    for idx, inv in enumerate(invs):
        if inv["canon"]:
            by_canon_hash[inv["canon_sha256"]].append(idx)
    exact_pairs: set[tuple[int, int]] = set()
    for idxs in by_canon_hash.values():
        if len(idxs) > 1:
            idxs_sorted = sorted(idxs, key=lambda k: invs[k]["id"])
            for a_i in range(len(idxs_sorted)):
                for b_i in range(a_i + 1, len(idxs_sorted)):
                    exact_pairs.add((idxs_sorted[a_i], idxs_sorted[b_i]))
    t_s0_exact = time.perf_counter() - t0_s0_exact

    # Stage 1: Whole-memory SQLite FTS5 lexical neighbors (top-8 per invariant)
    t0 = time.perf_counter()
    pair_fts = run_fts5_neighbors(invs, inv_idx_by_id, fts_conn, top_k=fts_top_k)
    t_stage1 = time.perf_counter() - t0
    fts_conn.close()

    # Stage 2: Whole-memory dense BGE-large embeddings + exact cosine top-15 (>= 0.62)
    t0 = time.perf_counter()
    inv_embs = (
        np.asarray(
            emb_model.encode(
                [x["statement"] for x in invs],
                batch_size=64,
                normalize_embeddings=True,
                show_progress_bar=False,
            ),
            dtype=np.float32,
        )
        if invs
        else np.zeros((0, 1024), dtype=np.float32)
    )
    fam_embs = (
        np.asarray(
            emb_model.encode(
                [f["text"] for f in fams],
                batch_size=64,
                normalize_embeddings=True,
                show_progress_bar=False,
            ),
            dtype=np.float32,
        )
        if fams
        else np.zeros((0, 1024), dtype=np.float32)
    )
    sim_mat, pair_dense = run_dense_neighbors(invs, inv_embs, top_k=dense_top_k, min_cos=dense_min_cos)
    if device == "cuda":
        torch.cuda.synchronize()
    t_stage2 = time.perf_counter() - t0

    # Union Stage 0 exact + Stage 1 FTS5 + Stage 2 dense
    all_pair_keys = sorted(
        exact_pairs | set(pair_fts.keys()) | set(pair_dense.keys()),
        key=lambda p: (invs[p[0]]["id"], invs[p[1]]["id"]),
    )

    # Stage 0B: Run deterministic lexical normalization/similarity on all union pairs
    t0 = time.perf_counter()
    union_records: list[dict[str, Any]] = []
    for lo, hi in all_pair_keys:
        ia = invs[lo]
        ib = invs[hi]
        cos_val = round(float(sim_mat[lo, hi]), 4) if len(invs) else 0.0
        fts_info = pair_fts.get((lo, hi))
        dense_info = pair_dense.get((lo, hi))
        best_fts_rank = fts_info["best_fts_rank"] if fts_info else None
        in_fts_top3 = (best_fts_rank is not None) and (best_fts_rank <= 3)

        s0 = compute_stage0_metrics(
            ia["statement"],
            ib["statement"],
            ia["canon"],
            ib["canon"],
            ia["canon_sha256"],
            ib["canon_sha256"],
            ia["crit_tokens"],
            ib["crit_tokens"],
        )
        shared_files = sorted(ia["files"] & ib["files"])
        shared_fams = sorted(set(ia["families"]) & set(ib["families"]))
        union_records.append({
            "lo": lo,
            "hi": hi,
            "id_a": ia["id"],
            "id_b": ib["id"],
            "cosine": cos_val,
            "shared_files": shared_files,
            "shared_files_count": len(shared_files),
            "is_cross_file": len(shared_files) == 0,
            "shared_families": shared_fams,
            "same_family": len(shared_fams) > 0,
            "stage0": s0,
            "retrieval": {
                "in_dense_top15": dense_info is not None,
                "best_dense_rank": dense_info["best_dense_rank"] if dense_info else None,
                "in_fts_top8": fts_info is not None,
                "best_fts_rank": best_fts_rank,
                "best_bm25_mag": fts_info["best_bm25_mag"] if fts_info else None,
                "in_fts_top3": in_fts_top3,
            },
        })
    t_stage0 = t_s0_exact + (time.perf_counter() - t0)

    # Select Stage 3 candidates: exact_dup OR cos >= stage3_min_cos OR fts_top3
    eligible = [
        r for r in union_records
        if r["stage0"]["exact_dup"] or r["cosine"] >= stage3_min_cos or r["retrieval"]["in_fts_top3"]
    ]
    eligible_exact = sum(1 for r in eligible if r["stage0"]["exact_dup"])
    eligible_cos_ge = sum(1 for r in eligible if r["cosine"] >= stage3_min_cos)
    eligible_fts_only = sum(
        1 for r in eligible
        if (not r["stage0"]["exact_dup"]) and (r["cosine"] < stage3_min_cos) and r["retrieval"]["in_fts_top3"]
    )

    # Prioritize Stage 0 exact duplicates first, then highest cosine (tie-break deterministically by IDs)
    eligible.sort(key=lambda r: (not r["stage0"]["exact_dup"], -r["cosine"], r["id_a"], r["id_b"]))
    capped_dropped = max(0, len(eligible) - max_stage3_pairs)
    stage3_cands = eligible[:max_stage3_pairs]
    min_cos_scored = min((r["cosine"] for r in stage3_cands), default=0.0)

    # Stage 3: Bidirectional 3-model ensemble reranking
    pair_texts = [(invs[r["lo"]]["statement"], invs[r["hi"]]["statement"]) for r in stage3_cands]
    per_model_fwd: dict[str, np.ndarray] = {}
    per_model_rev: dict[str, np.ndarray] = {}
    spec_model_meta: list[dict[str, Any]] = []
    stage3_infer_sec = 0.0
    t_stage3_total_start = time.perf_counter()

    for m_name, m_dir in DEFAULT_SPEC_MODELS:
        p_fwd, p_rev, cal, m_infer_sec = score_spec_checkpoint(
            m_dir, pair_texts, device=device, batch_size=spec_batch_size
        )
        per_model_fwd[m_name] = p_fwd
        per_model_rev[m_name] = p_rev
        stage3_infer_sec += m_infer_sec
        spec_model_meta.append({
            "name": m_name,
            "path": rel_display_path(m_dir),
            "temperature": float(cal.get("temperature", 1.0)),
            "arm": cal.get("arm"),
            "seed": cal.get("seed"),
            "infer_sec": round(m_infer_sec, 3),
        })
    t_stage3_with_loads = time.perf_counter() - t_stage3_total_start

    # Assemble rich scored proposal records
    scored_pairs: list[dict[str, Any]] = []
    model_names = [m_name for m_name, _ in DEFAULT_SPEC_MODELS]
    for idx, r in enumerate(stage3_cands):
        ia = invs[r["lo"]]
        ib = invs[r["hi"]]
        p_models: dict[str, float] = {}
        p_models_dir: dict[str, dict[str, float]] = {}
        six_probs: list[float] = []
        sym_avgs: list[float] = []
        sym_gaps: list[float] = []

        for m_name in model_names:
            pf = float(per_model_fwd[m_name][idx])
            pr = float(per_model_rev[m_name][idx])
            ps = 0.5 * (pf + pr)
            dg = abs(pf - pr)
            p_models[m_name] = round(ps, 4)
            p_models_dir[m_name] = {
                "fwd": round(pf, 4),
                "rev": round(pr, 4),
                "sym_avg": round(ps, 4),
                "delta_sym": round(dg, 4),
            }
            six_probs.extend([pf, pr])
            sym_avgs.append(ps)
            sym_gaps.append(dg)

        p_ens = float(np.mean(six_probs))
        sigma_ens = float(np.std(sym_avgs))
        delta_sym = float(np.mean(sym_gaps))
        ood_low_cos = bool(r["cosine"] < OOD_COS_FLOOR)
        high_sigma = bool(sigma_ens > SIGMA_WARN_THR)
        high_delta = bool(delta_sym > DELTA_SYM_WARN_THR)
        clean_high_conf = bool((p_ens >= 0.70) and (not ood_low_cos) and (not high_sigma) and (not high_delta))
        diff_a, diff_b = extract_display_diff_spans(ia["statement"], ib["statement"])

        scored_pairs.append({
            "inv_a": {
                "id": ia["id"],
                "title": ia["title"],
                "statement": ia["statement"],
                "applicability": ia["applicability"],
                "families": ia["families"],
                "anchor_files": sorted(ia["files"]),
            },
            "inv_b": {
                "id": ib["id"],
                "title": ib["title"],
                "statement": ib["statement"],
                "applicability": ib["applicability"],
                "families": ib["families"],
                "anchor_files": sorted(ib["files"]),
            },
            "shared_files": r["shared_files"],
            "shared_files_count": r["shared_files_count"],
            "is_cross_file": r["is_cross_file"],
            "shared_families": r["shared_families"],
            "same_family": r["same_family"],
            "cosine": r["cosine"],
            "p_ens": round(p_ens, 4),
            "p_models": p_models,
            "p_models_directional": p_models_dir,
            "sigma_ens": round(sigma_ens, 4),
            "delta_sym": round(delta_sym, 4),
            "ood_low_cos": ood_low_cos,
            "uncertainty_flags": {
                "ood_low_cos": ood_low_cos,
                "high_sigma_ens": high_sigma,
                "high_delta_sym": high_delta,
                "clean_high_conf": clean_high_conf,
            },
            "stage0": r["stage0"],
            "retrieval": r["retrieval"],
            "diff_only_a": diff_a,
            "diff_only_b": diff_b,
        })

    # Rank proposals: in-distribution first, then highest p_ens, then highest cosine
    sort_key = lambda x: (x["ood_low_cos"], -x["p_ens"], -x["cosine"], x["inv_a"]["id"], x["inv_b"]["id"])
    scored_pairs.sort(key=sort_key)

    cross_file_all = [x for x in scored_pairs if x["is_cross_file"]]
    same_file_all = [x for x in scored_pairs if not x["is_cross_file"]]
    for rank, item in enumerate(cross_file_all, 1):
        item["bucket_rank"] = rank
    for rank, item in enumerate(same_file_all, 1):
        item["bucket_rank"] = rank
    for rank, item in enumerate(scored_pairs, 1):
        item["rank"] = rank

    ood_guarded_high_p = sorted(
        [x for x in scored_pairs if x["ood_low_cos"] and x["p_ens"] >= 0.50],
        key=lambda x: (-x["p_ens"], -x["cosine"], x["inv_a"]["id"], x["inv_b"]["id"]),
    )

    # Missing Family Proposals (all currently ungrouped live invariants)
    t_fam_total_start = time.perf_counter()
    fam_proposals, fam_cal, fam_infer_sec, fam_pairs_scored = score_missing_families(
        invs=invs,
        inv_embs=inv_embs,
        fams=fams,
        fam_embs=fam_embs,
        fam_model_dir=DEFAULT_FAM_MODEL,
        device=device,
        top_cands_per_inv=5,
        batch_size=fam_batch_size,
    )
    t_fam_with_load = time.perf_counter() - t_fam_total_start

    total_wall_sec = time.perf_counter() - t_wall_start
    total_compute_sec = t_export + t_load + t_stage0 + t_stage1 + t_stage2 + stage3_infer_sec + fam_infer_sec

    # Explicit audit_sample section for @phase2a-verifier
    def _tag_audit(items: list[dict[str, Any]], prefix: str) -> list[dict[str, Any]]:
        tagged = []
        for idx, it in enumerate(items, 1):
            cp = dict(it)
            cp["audit_id"] = f"{prefix}{idx:02d}"
            tagged.append(cp)
        return tagged

    if repo_slug == "ar":
        audit_xfile = _tag_audit(cross_file_all[:15], "AR-DUP-X")
        audit_sfile = _tag_audit(same_file_all[:10], "AR-DUP-S")
        audit_dup_combined = audit_xfile + audit_sfile
        audit_fams = _tag_audit(fam_proposals[:15], "AR-FAM-")
    else:
        audit_dup_combined = _tag_audit(scored_pairs[:10], f"{repo_slug.upper()}-DUP-")
        audit_xfile = [x for x in audit_dup_combined if x["is_cross_file"]]
        audit_sfile = [x for x in audit_dup_combined if not x["is_cross_file"]]
        audit_fams = _tag_audit(fam_proposals[:15], f"{repo_slug.upper()}-FAM-")

    n_stage3 = len(stage3_cands)
    n_bf_pairs = stats["total_possible_unordered_pairs"]
    cpu_proj = {
        "ms_per_single_pass": CPU_ONNX_MS_PER_PASS,
        "stage3_pairs": n_stage3,
        "stage3_1model_1dir_passes": n_stage3,
        "stage3_1model_1dir_sec": round(n_stage3 * CPU_ONNX_MS_PER_PASS / 1000.0, 2),
        "stage3_1model_bidir_passes": n_stage3 * 2,
        "stage3_1model_bidir_sec": round(n_stage3 * 2 * CPU_ONNX_MS_PER_PASS / 1000.0, 2),
        "stage3_3model_bidir_passes": n_stage3 * 6,
        "stage3_3model_bidir_sec": round(n_stage3 * 6 * CPU_ONNX_MS_PER_PASS / 1000.0, 2),
        "bruteforce_1model_1dir_passes": n_bf_pairs,
        "bruteforce_1model_1dir_sec": round(n_bf_pairs * CPU_ONNX_MS_PER_PASS / 1000.0, 2),
        "bruteforce_3model_bidir_passes": n_bf_pairs * 6,
        "bruteforce_3model_bidir_sec": round(n_bf_pairs * 6 * CPU_ONNX_MS_PER_PASS / 1000.0, 2),
        "funnel_reduction_factor": round(n_bf_pairs / max(1, n_stage3), 2),
    }

    high_conf_fams = [f for f in fam_proposals if f["high_confidence"]]
    fam_summary = {
        "ungrouped_invariants_scored": len(fam_proposals),
        "total_family_pairs_scored": fam_pairs_scored,
        "high_confidence_threshold": {"p_top1_min": FAM_HIGH_CONF_P, "margin_min": FAM_HIGH_CONF_MARGIN},
        "high_confidence_count": len(high_conf_fams),
        "high_confidence_pct": round(100.0 * len(high_conf_fams) / max(1, len(fam_proposals)), 2),
        "high_confidence_with_shared_files": sum(1 for f in high_conf_fams if f["shared_files_count"] > 0),
        "p_top1_ge_085_count": sum(1 for f in fam_proposals if f["p_top1"] >= 0.85),
        "p_top1_ge_050_count": sum(1 for f in fam_proposals if f["p_top1"] >= 0.50),
        "calibration_caveat": (
            "ar-family-router-v2-efc680322 was trained without standalone negatives and uses 1-DOF "
            "temperature scaling (T=1.6318), preserving only 5/18 standalone rules in run009 at P>=0.50. "
            "p_top1>=0.85 & margin>=0.25 is an interim high-precision filter pending Phase 3.1 retraining."
        ),
    }

    gpu_name = torch.cuda.get_device_name(0) if device == "cuda" and torch.cuda.is_available() else None
    result: dict[str, Any] = {
        "metadata": {
            "script": "src/consolidator/scan_whole_memory.py",
            "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "repo_slug": repo_slug,
            "repo_name": repo_path.name,
            "repo_path_rel": rel_display_path(repo_path),
            "git_head_sha": head_meta["head_sha"],
            "git_head_short": head_meta["head_short"],
            "git_head_date": head_meta["head_date"],
            "json_report_path": rel_display_path(out_json),
            "md_report_path": rel_display_path(out_md),
            "device": device,
            "gpu_name": gpu_name,
            "llm_cost_usd": 0.0,
            "emb_model": DEFAULT_EMB_MODEL,
            "spec_models": spec_model_meta,
            "family_model": {
                "path": rel_display_path(DEFAULT_FAM_MODEL),
                "temperature": float(fam_cal.get("temperature", 1.0)),
                "use_files": bool(fam_cal.get("use_files", True)),
                "use_hybrid": bool(fam_cal.get("use_hybrid", True)),
                "cutoff_sha": str(fam_cal.get("cutoff_sha", "")),
            },
            "has_rapidfuzz": HAS_RAPIDFUZZ,
            "stage0_engine": "rapidfuzz" if HAS_RAPIDFUZZ else "difflib",
            "dense_top_k": dense_top_k,
            "dense_min_cos": dense_min_cos,
            "fts_top_k": fts_top_k,
            "stage3_min_cos": stage3_min_cos,
            "max_stage3_pairs": max_stage3_pairs,
            "ood_cos_floor": OOD_COS_FLOOR,
            "sigma_warn_thr": SIGMA_WARN_THR,
            "delta_sym_warn_thr": DELTA_SYM_WARN_THR,
        },
        "corpus_stats": stats,
        "funnel_counts": {
            "stage0_exact_dup_pairs": len(exact_pairs),
            "stage0_cosmetic_near_dup_pairs": sum(1 for r in union_records if r["stage0"]["cosmetic_near_dup"]),
            "stage1_fts5_top8_pairs": len(pair_fts),
            "stage1_fts5_top3_pairs": sum(1 for v in pair_fts.values() if v["best_fts_rank"] <= 3),
            "stage2_dense_top15_pairs": len(pair_dense),
            "union_candidate_pairs": len(union_records),
            "union_cross_file_pairs": sum(1 for r in union_records if r["is_cross_file"]),
            "union_same_file_pairs": sum(1 for r in union_records if not r["is_cross_file"]),
            "stage3_eligible_pairs": len(eligible),
            "stage3_eligible_exact": eligible_exact,
            "stage3_eligible_cos_ge_thr": eligible_cos_ge,
            "stage3_eligible_fts_top3_only": eligible_fts_only,
            "stage3_capped_dropped": capped_dropped,
            "stage3_scored_pairs": n_stage3,
            "stage3_scored_cross_file": len(cross_file_all),
            "stage3_scored_same_file": len(same_file_all),
            "stage3_scored_min_cos": round(float(min_cos_scored), 4),
        },
        "proposal_summary": {
            "cross_file": _summarize_bucket(cross_file_all),
            "same_file": _summarize_bucket(same_file_all),
            "combined": _summarize_bucket(scored_pairs),
        },
        "missing_family_summary": fam_summary,
        "timing": {
            "git_archive_export_sec": round(t_export, 3),
            "index_load_and_fts_sec": round(t_load, 3),
            "bge_model_load_sec": round(bge_load_sec, 3),
            "stage0_sec": round(t_stage0, 4),
            "stage0_ms_per_pair": round(1000.0 * t_stage0 / max(1, len(union_records)), 4),
            "stage1_fts5_sec": round(t_stage1, 3),
            "stage2_bge_embed_and_ann_sec": round(t_stage2, 3),
            "stage3_infer_sec": round(stage3_infer_sec, 3),
            "stage3_with_model_loads_sec": round(t_stage3_with_loads, 3),
            "stage3_ms_per_pair_gpu": round(1000.0 * stage3_infer_sec / max(1, n_stage3), 3),
            "stage3_ms_per_pass_gpu": round(1000.0 * stage3_infer_sec / max(1, n_stage3 * 6), 3),
            "family_router_infer_sec": round(fam_infer_sec, 3),
            "family_router_with_model_load_sec": round(t_fam_with_load, 3),
            "family_router_ms_per_pair_gpu": round(1000.0 * fam_infer_sec / max(1, fam_pairs_scored), 3),
            "total_compute_sec": round(total_compute_sec, 3),
            "total_wall_sec": round(total_wall_sec, 3),
        },
        "cpu_onnx_projection": cpu_proj,
        "audit_sample": {
            "duplicate_proposals_cross_file": audit_xfile,
            "duplicate_proposals_same_file": audit_sfile,
            "duplicate_proposals_combined": audit_dup_combined,
            "missing_family_proposals": audit_fams,
        },
        "top_proposals": {
            "stage0_exact_duplicates": [x for x in scored_pairs if x["stage0"]["exact_dup"]],
            "cross_file_top50": cross_file_all[:50],
            "same_file_top50": same_file_all[:50],
            "missing_families_top50": fam_proposals[:50],
        },
        "ood_guarded_high_p_pairs": ood_guarded_high_p,
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out_md.write_text(render_markdown_report(result), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="Plan 001 (v2) Track A Whole-Memory Consolidator Sweep")
    ap.add_argument(
        "--repos",
        nargs="+",
        choices=["ar", "rh"],
        default=["ar", "rh"],
        help="Memory repos to scan (default: ar rh)",
    )
    ap.add_argument("--dense-top-k", type=int, default=15)
    ap.add_argument("--dense-min-cos", type=float, default=0.62)
    ap.add_argument("--fts-top-k", type=int, default=8)
    ap.add_argument("--stage3-min-cos", type=float, default=0.72)
    ap.add_argument("--max-stage3-pairs", type=int, default=1500)
    ap.add_argument("--spec-batch-size", type=int, default=32)
    ap.add_argument("--fam-batch-size", type=int, default=64)
    ap.add_argument("--device", type=str, default=None, help="cuda or cpu (default: auto)")
    args = ap.parse_args()

    device = args.device or ("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[consolidator] device={device} | rapidfuzz={HAS_RAPIDFUZZ} | HF_HUB_OFFLINE={os.environ.get('HF_HUB_OFFLINE')}")

    t0 = time.perf_counter()
    emb_model = SentenceTransformer(DEFAULT_EMB_MODEL, device=device)
    bge_load_sec = time.perf_counter() - t0
    print(f"[consolidator] loaded {DEFAULT_EMB_MODEL} in {bge_load_sec:.2f}s")

    out_dir = PROJECT_ROOT / "reports" / "consolidator"
    for slug in args.repos:
        repo_path = DEFAULT_REPOS[slug]
        if not repo_path.is_dir():
            raise FileNotFoundError(f"Memory repo not found: {rel_display_path(repo_path)}")
        out_json = out_dir / f"{slug}_memory_consolidator_sweep.json"
        out_md = out_dir / f"{slug}_memory_consolidator_sweep.md"
        print(f"\n[consolidator] === Sweeping {slug.upper()} ({rel_display_path(repo_path)}) ===")
        res = sweep_memory_repo(
            repo_slug=slug,
            repo_path=repo_path,
            out_json=out_json,
            out_md=out_md,
            emb_model=emb_model,
            bge_load_sec=bge_load_sec,
            device=device,
            dense_top_k=args.dense_top_k,
            dense_min_cos=args.dense_min_cos,
            fts_top_k=args.fts_top_k,
            stage3_min_cos=args.stage3_min_cos,
            max_stage3_pairs=args.max_stage3_pairs,
            spec_batch_size=args.spec_batch_size,
            fam_batch_size=args.fam_batch_size,
        )
        cs = res["corpus_stats"]
        fc = res["funnel_counts"]
        ps = res["proposal_summary"]
        fs = res["missing_family_summary"]
        tm = res["timing"]
        print(
            f"[consolidator] {slug.upper()} DONE: live_invs={cs['live_invariants']}, live_fams={cs['live_families']}, "
            f"union={fc['union_candidate_pairs']}, stage3_scored={fc['stage3_scored_pairs']} (dropped={fc['stage3_capped_dropped']}), "
            f"xfile(p>=0.70/0.50)={ps['cross_file']['id_p_ge_070']}/{ps['cross_file']['id_p_ge_050']}, "
            f"sfile(p>=0.70/0.50)={ps['same_file']['id_p_ge_070']}/{ps['same_file']['id_p_ge_050']}, "
            f"high_conf_fams={fs['high_confidence_count']}/{fs['ungrouped_invariants_scored']}, "
            f"compute={tm['total_compute_sec']:.2f}s, wall={tm['total_wall_sec']:.2f}s"
        )
        print(f"[consolidator] wrote {rel_display_path(out_json)} and {rel_display_path(out_md)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
