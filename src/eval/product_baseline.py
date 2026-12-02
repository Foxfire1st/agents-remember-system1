#!/usr/bin/env python3
"""
Gate 4 — Product Baseline Helper (`Control + knowledge_read(impact + search)`, v2).

Implements Opus + Riemann + DeepSeek product-baseline requirements:
  1. `impact(files)` — returns ALL live invariants anchored to `touched_files` via
     `onboarding/**/*.json` (`realizes`/`proves`, no artificial 12-item cap) AND live
     families matched via `routes` (including RH root-routed `routes: ["."]` families
     when total live families <= 12, matching live AR `knowledge_read(impact)`!).
  2. `search(query)` — SQLite FTS5 lexical search over all live invariants'
     `title + statement + applicability`, preserving short code/domain tokens
     (`SVG`, `DAG`, `CLI`, `PR`, `WAL`, `RH`, `id`, CamelCase, snake_case, UPPER,
     up to 24 OR terms) and rendering positive `bm25_mag = abs(score)` rather than
     SQLite's raw negative BM25 sign.

Known stand-in limitations (explicitly disclosed per DeepSeek & Opus):
  - Deterministic OR-of-tokens FTS5 without stemming or agent-authored query refinement
    (not an upper bound on interactive deterministic retrieval).
  - Exact file-path matching for anchored invariants via onboarding sidecars.
"""

from __future__ import annotations

import collections
import glob
import json
import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

# Capture both code identifiers (2+ chars if UPPER/CamelCase/snake_case/alnum) and normal words (3+ chars)
RAW_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{1,}")
STOPWORDS = {
    "the", "and", "for", "that", "with", "from", "this", "when", "only", "must",
    "not", "are", "all", "its", "any", "into", "over", "under", "each", "every",
    "one", "two", "can", "may", "will", "has", "have", "does", "without", "before",
    "after", "than", "then", "also", "other", "same", "new", "existing", "rule",
    "is", "in", "on", "to", "of", "by", "as", "at", "or", "an", "be", "if", "no", "it",
}


def _extract_fts_tokens(text: str, max_terms: int = 24) -> list[str]:
    """Prioritize code/domain identifiers alongside longer distinctive words."""
    scored: dict[str, tuple[int, int, str]] = {}
    for raw in RAW_TOKEN_RE.findall(text or ""):
        low = raw.lower()
        if low in STOPWORDS:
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


class ProductBaselineIndex:
    def __init__(self, snapshot_dir: Path) -> None:
        self.snapshot_dir = Path(snapshot_dir)
        self.invs: dict[str, dict[str, Any]] = {}
        self.fams: dict[str, dict[str, Any]] = {}
        self.file_to_invs: dict[str, set[str]] = collections.defaultdict(set)
        self.inv_to_fams: dict[str, list[str]] = collections.defaultdict(list)
        self.file_to_fams: dict[str, set[str]] = collections.defaultdict(set)
        self.root_routed_fams: set[str] = set()
        self.conn = sqlite3.connect(":memory:")
        self._build()

    def _build(self) -> None:
        # 1. Load onboarding sidecars -> file -> invariants
        ob_root = self.snapshot_dir / "onboarding"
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
                                self.file_to_invs[sp].add(str(e["invariant"]))

        # 2. Load live families (preserving root-routed "." families for RH repos!)
        for p in sorted(glob.glob(str(self.snapshot_dir / "knowledge" / "families" / "*.json"))):
            d = json.loads(Path(p).read_text(encoding="utf-8"))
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

        # 3. Load live invariants into SQLite FTS5
        self.conn.execute("CREATE VIRTUAL TABLE inv_fts USING fts5(inv_id UNINDEXED, title, statement, applicability)")
        for p in sorted(glob.glob(str(self.snapshot_dir / "knowledge" / "invariants" / "*.json"))):
            d = json.loads(Path(p).read_text(encoding="utf-8"))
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

    def impact(self, touched_files: list[str], max_invs: int | None = None) -> dict[str, Any]:
        inv_hits: collections.Counter[str] = collections.Counter()
        inv_shared: dict[str, list[str]] = collections.defaultdict(list)
        fam_hits: set[str] = set()

        for fp in touched_files:
            fp = fp.strip()
            if not fp or fp == ".":
                continue
            for iid in self.file_to_invs.get(fp, ()):
                if iid in self.invs:
                    inv_hits[iid] += 1
                    inv_shared[iid].append(fp)
            for rpath, fids in self.file_to_fams.items():
                if fp == rpath or fp.startswith(rpath.rstrip("/") + "/"):
                    fam_hits |= fids

        # Include root-routed "." families (e.g. RH repos where all families use routes=["."])
        # when root-routed families are small/repo-wide (<= 12 live families)
        if self.root_routed_fams and len(self.root_routed_fams) <= 12:
            fam_hits |= self.root_routed_fams

        ordered_invs = sorted(inv_hits.items(), key=lambda kv: (-kv[1], kv[0]))
        if max_invs is not None:
            ordered_invs = ordered_invs[:max_invs]

        for iid, _ in ordered_invs:
            fam_hits |= set(self.invs[iid]["families"])

        return {
            "invariants": [
                {
                    **self.invs[iid],
                    "shared_files": sorted(set(inv_shared[iid])),
                    "shared_files_count": len(set(inv_shared[iid])),
                }
                for iid, _ in ordered_invs
            ],
            "families": [self.fams[fid] for fid in sorted(fam_hits) if fid in self.fams],
        }

    def search_fts(self, draft_statement: str, top_k: int = 8) -> list[dict[str, Any]]:
        q_terms = _extract_fts_tokens(draft_statement, max_terms=24)
        if not q_terms:
            return []
        fts_query = " OR ".join(f'"{t}"' for t in q_terms)
        try:
            cur = self.conn.execute(
                "SELECT inv_id, bm25(inv_fts) AS score FROM inv_fts WHERE inv_fts MATCH ? ORDER BY score LIMIT ?",
                (fts_query, top_k),
            )
            rows = cur.fetchall()
        except sqlite3.OperationalError:
            return []
        out = []
        for rank, (iid, score) in enumerate(rows, 1):
            if iid in self.invs:
                out.append({
                    **self.invs[iid],
                    "fts_rank": rank,
                    "bm25_mag": round(abs(float(score)), 4),
                })
        return out

    def query(self, draft_statement: str, touched_files: list[str]) -> dict[str, Any]:
        t0 = time.perf_counter()
        imp = self.impact(touched_files)
        fts = self.search_fts(draft_statement)
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {"impact": imp, "search": fts, "latency_ms": ms}


def format_product_baseline_block(res: dict[str, Any]) -> str:
    """Render deterministic impact + FTS5 search results with FULL statements (zero truncation)."""
    lines = ["### Deterministic `knowledge_read` Baseline (`impact(files)` + FTS5 `search`)"]
    imp_invs = res["impact"]["invariants"]
    imp_fams = res["impact"]["families"]
    fts_invs = res["search"]

    if imp_invs:
        lines.append(f"- **`impact(files)` invariants ({len(imp_invs)}):**")
        for x in imp_invs:
            fams = f" [fams: {', '.join(x['families'])}]" if x["families"] else ""
            lines.append(f"  - `{x['id']}`{fams} (shared_files={x['shared_files_count']}): {x['statement']}")
    else:
        lines.append("- **`impact(files)` invariants:** (none anchored to touched files)")

    if imp_fams:
        lines.append(f"- **`impact(files)` families ({len(imp_fams)}):**")
        for f in imp_fams:
            lines.append(f"  - `{f['id']}` — {f['title']}: {f['guarantee']}")

    seen_ids = {x["id"] for x in imp_invs}
    extra_fts = [x for x in fts_invs if x["id"] not in seen_ids]
    if extra_fts:
        lines.append(f"- **Additional FTS5 `search` invariants ({len(extra_fts)}):**")
        for x in extra_fts:
            fams = f" [fams: {', '.join(x['families'])}]" if x["families"] else ""
            lines.append(f"  - `{x['id']}`{fams} (fts_rank=#{x['fts_rank']}, bm25_mag={x['bm25_mag']}): {x['statement']}")
    return "\n".join(lines)
