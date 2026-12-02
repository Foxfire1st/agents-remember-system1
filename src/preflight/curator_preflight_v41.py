#!/usr/bin/env python3
"""
System-1 v4.1 Binary Advisory Preflight (`src/preflight/curator_preflight_v41.py`).

Combines:
  1. `BAAI/bge-large-en-v1.5` semantic candidate retrieval (+ onboarding shared-file union)
  2. Cutoff-clean `models/ar-family-router-v2-efc680322/` (hybrid Stage-1 + leave-one-out
     structural context + temperature calibration)
  3. Binary `models/ar-spec-relation-v4.1-*` (`SAME_GUARANTEE_TARGET` vs `DISTINCT_COEXISTS`)
     with high-overlap diff spans, symmetric logit averaging `0.5*(f(A,B)+f(B,A))`, and
     post-hoc temperature scaling from `calibration.json`.

Strictly read-only over isolated `git archive` snapshots; outputs FULL invariant
statements (zero truncation) for symmetric comparison in Arm `B2 (A2 + S1)` vs `A2`.
"""

from __future__ import annotations

import collections
import difflib
import glob
import json
import os
import re
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from transformers import AutoModelForSequenceClassification, AutoTokenizer

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FAM_MODEL = PROJECT_ROOT / "models" / "ar-family-router-v2-efc680322"
DEFAULT_SPEC_MODEL = PROJECT_ROOT / "models" / "ar-spec-relation-v4.1-winner"
TOKEN_RE = re.compile(r"[a-zA-Z0-9_./-]{3,}")


def build_diff_spans(a: str, b: str, max_words_per_side: int = 45) -> tuple[str, str, str, str]:
    wa = a.split()
    wb = b.split()
    sm = difflib.SequenceMatcher(None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False)
    if sm.ratio() < 0.35 or (len(wa) < 18 and len(wb) < 18):
        return a, b, "", ""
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
    return (
        f"{a}\n[Unique to A: {diff_a or 'none'}]",
        f"{b}\n[Unique to B: {diff_b or 'none'}]",
        diff_a,
        diff_b,
    )


def _short_paths(paths: set[str], limit: int = 6) -> str:
    if not paths:
        return "none"
    compact = sorted({"/".join(p.split("/")[-2:]) for p in paths})
    if len(compact) > limit:
        return ", ".join(compact[:limit]) + f" (+{len(compact)-limit})"
    return ", ".join(compact)


class System1PreflightV41:
    def __init__(
        self,
        spec_model_dir: Path = DEFAULT_SPEC_MODEL,
        fam_model_dir: Path = DEFAULT_FAM_MODEL,
        emb_model_name: str = "BAAI/bge-large-en-v1.5",
        device: str | None = None,
    ) -> None:
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.spec_model_dir = Path(spec_model_dir)
        self.fam_model_dir = Path(fam_model_dir)

        self.emb_model = SentenceTransformer(emb_model_name, device=self.device)

        self.fam_cal = json.loads((self.fam_model_dir / "calibration.json").read_text(encoding="utf-8"))
        self.fam_temp = float(self.fam_cal.get("temperature", 1.0))
        self.fam_tok = AutoTokenizer.from_pretrained(self.fam_model_dir)
        self.fam_mod = AutoModelForSequenceClassification.from_pretrained(
            self.fam_model_dir, dtype=torch.float32
        ).to(self.device)
        self.fam_mod.eval()

        self.spec_cal = json.loads((self.spec_model_dir / "calibration.json").read_text(encoding="utf-8"))
        self.spec_temp = float(self.spec_cal.get("temperature", 1.0))
        self.spec_tok = AutoTokenizer.from_pretrained(self.spec_model_dir)
        self.spec_mod = AutoModelForSequenceClassification.from_pretrained(
            self.spec_model_dir, dtype=torch.float32
        ).to(self.device)
        self.spec_mod.eval()

    def index_snapshot(self, snapshot_dir: Path) -> dict[str, Any]:
        snap = Path(snapshot_dir)
        inv_files: dict[str, set[str]] = collections.defaultdict(set)
        file_to_invs: dict[str, set[str]] = collections.defaultdict(set)
        ob_root = snap / "onboarding"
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
                                iid = str(e["invariant"])
                                inv_files[iid].add(sp)
                                file_to_invs[sp].add(iid)

        fams: list[dict[str, Any]] = []
        inv_to_fams: dict[str, list[str]] = collections.defaultdict(list)
        for p in sorted(glob.glob(str(snap / "knowledge" / "families" / "*.json"))):
            d = json.loads(Path(p).read_text(encoding="utf-8"))
            if d.get("status") == "retired" or d.get("state") == "retired":
                continue
            fid = str(d["id"])
            routes = set()
            for r in d.get("routes") or []:
                rp = r if isinstance(r, str) else (r.get("path") or r.get("target") or r.get("prefix") or "")
                rp = str(rp).strip()
                if rp and rp != ".":
                    routes.add(rp)
            mems = [str(m if isinstance(m, str) else m.get("id")) for m in (d.get("members") or [])]
            fam_files = set(routes)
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
                "files": fam_files,
                "tokens": {t.lower() for t in TOKEN_RE.findall(text)},
                "members": sorted(set(mems)),
            })

        invs: list[dict[str, Any]] = []
        for p in sorted(glob.glob(str(snap / "knowledge" / "invariants" / "*.json"))):
            d = json.loads(Path(p).read_text(encoding="utf-8"))
            if d.get("status") == "retired" or d.get("state") == "retired":
                continue
            iid = str(d["id"])
            stmt = (d.get("statement") or "").strip()
            if not stmt:
                continue
            invs.append({
                "id": iid,
                "title": (d.get("title") or "").strip(),
                "statement": stmt,
                "applicability": (d.get("applicability") or "").strip(),
                "families": sorted(set(inv_to_fams.get(iid, []))),
                "files": inv_files.get(iid, set()),
            })

        inv_embs = (
            np.asarray(
                self.emb_model.encode([x["statement"] for x in invs], batch_size=64, normalize_embeddings=True, show_progress_bar=False),
                dtype=np.float32,
            )
            if invs
            else np.zeros((0, 1024), dtype=np.float32)
        )
        fam_embs = (
            np.asarray(
                self.emb_model.encode([f["text"] for f in fams], batch_size=64, normalize_embeddings=True, show_progress_bar=False),
                dtype=np.float32,
            )
            if fams
            else np.zeros((0, 1024), dtype=np.float32)
        )
        inv_idx_by_id = {x["id"]: i for i, x in enumerate(invs)}
        return {
            "invs": invs,
            "inv_idx_by_id": inv_idx_by_id,
            "inv_embs": inv_embs,
            "fams": fams,
            "fam_embs": fam_embs,
            "file_to_invs": file_to_invs,
        }

    @torch.no_grad()
    def _score_spec_pairs(self, pairs: list[tuple[str, str]]) -> np.ndarray:
        if not pairs:
            return np.zeros((0,), dtype=np.float32)

        def _one(plist: list[tuple[str, str]]) -> np.ndarray:
            pa, pb = [], []
            for a, b in plist:
                aa, bb, _, _ = build_diff_spans(a, b)
                pa.append(aa)
                pb.append(bb)
            enc = self.spec_tok(pa, pb, padding=True, truncation=True, max_length=448, return_tensors="pt").to(self.device)
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(self.device == "cuda")):
                logits = self.spec_mod(**enc).logits.squeeze(-1)
            return logits.float().cpu().numpy()

        fwd = _one(pairs)
        rev = _one([(b, a) for a, b in pairs])
        avg = 0.5 * (fwd + rev)
        return 1.0 / (1.0 + np.exp(-np.clip(avg / self.spec_temp, -30.0, 30.0)))

    @torch.no_grad()
    def _score_fam_pairs(self, pairs: list[tuple[str, str]]) -> np.ndarray:
        if not pairs:
            return np.zeros((0,), dtype=np.float32)
        enc = self.fam_tok(
            [a for a, _ in pairs],
            [b for _, b in pairs],
            padding=True,
            truncation=True,
            max_length=384,
            return_tensors="pt",
        ).to(self.device)
        with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(self.device == "cuda")):
            logits = self.fam_mod(**enc).logits.squeeze(-1)
        arr = logits.float().cpu().numpy()
        return 1.0 / (1.0 + np.exp(-np.clip(arr / self.fam_temp, -30.0, 30.0)))

    def query(
        self,
        snap_index: dict[str, Any],
        draft_statement: str,
        touched_files: list[str],
        top_invs_k: int = 6,
        top_fams_k: int = 4,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        invs = snap_index["invs"]
        inv_embs = snap_index["inv_embs"]
        fams = snap_index["fams"]
        fam_embs = snap_index["fam_embs"]
        file_to_invs = snap_index["file_to_invs"]
        inv_idx_by_id = snap_index["inv_idx_by_id"]

        q_emb = np.asarray(
            self.emb_model.encode([draft_statement], normalize_embeddings=True, show_progress_bar=False),
            dtype=np.float32,
        )[0]

        # 1. Stage-1 Invariant Candidates: Top-10 BGE semantic UNION shared-file invariants
        cand_idxs: set[int] = set()
        if len(invs):
            sims = inv_embs @ q_emb
            top_sem = np.argsort(-sims)[:10].tolist()
            cand_idxs.update(top_sem)
            tset = {fp.strip() for fp in touched_files if fp.strip() and fp.strip() != "."}
            file_hits = collections.Counter()
            for fp in tset:
                for iid in file_to_invs.get(fp, ()):
                    if iid in inv_idx_by_id:
                        file_hits[inv_idx_by_id[iid]] += 1
            for ci, _ in file_hits.most_common(6):
                cand_idxs.add(ci)

            ordered_cands = sorted(cand_idxs)
            pairs = [(invs[ci]["statement"], draft_statement) for ci in ordered_cands]
            probs = self._score_spec_pairs(pairs)
            scored_invs = []
            for ci, p_same in zip(ordered_cands, probs.tolist()):
                inv = invs[ci]
                shared = sorted(tset & inv["files"])
                _, _, da, db = build_diff_spans(inv["statement"], draft_statement)
                scored_invs.append({
                    "id": inv["id"],
                    "title": inv["title"],
                    "statement": inv["statement"],
                    "families": inv["families"],
                    "cosine": round(float(sims[ci]), 4),
                    "p_same_guarantee": round(float(p_same), 4),
                    "shared_files_count": len(shared),
                    "shared_files": shared,
                    "diff_only_existing": da,
                    "diff_only_draft": db,
                })
            # Rank primarily by binary P(SAME_GUARANTEE_TARGET), tie-break by cosine
            scored_invs.sort(key=lambda x: (-x["p_same_guarantee"], -x["cosine"]))
            top_invs = scored_invs[:top_invs_k]
        else:
            top_invs = []

        # 2. Hybrid Family Routing via cutoff-clean family-router-v2-efc680322
        top_fams = []
        if fams:
            tset = {fp.strip() for fp in touched_files if fp.strip() and fp.strip() != "."}
            q_dirs = {"/".join(p.split("/")[:-1]) for p in tset if "/" in p}
            q_toks = {t.lower() for t in TOKEN_RE.findall(draft_statement)}
            f_sims = fam_embs @ q_emb

            cand_f: set[int] = set(np.argsort(-f_sims)[:10].tolist())
            # Shared-file families top-6
            f_ov = sorted(range(len(fams)), key=lambda j: len(tset & fams[j]["files"]), reverse=True)
            for j in f_ov[:6]:
                if len(tset & fams[j]["files"]) > 0:
                    cand_f.add(j)
            # Lexical overlap top-4
            f_lex = sorted(range(len(fams)), key=lambda j: len(q_toks & fams[j]["tokens"]), reverse=True)
            for j in f_lex[:4]:
                if len(q_toks & fams[j]["tokens"]) > 0:
                    cand_f.add(j)

            ordered_f = sorted(cand_f)
            fpairs = []
            for j in ordered_f:
                f = fams[j]
                shared = tset & f["files"]
                f_dirs = {"/".join(p.split("/")[:-1]) for p in f["files"] if "/" in p}
                sdirs = q_dirs & f_dirs
                a_txt = f"{draft_statement}\nAnchored files: {_short_paths(tset, 6)}"
                b_txt = (
                    f"{f['text']}\n"
                    f"Family files: {_short_paths(f['files'], 6)}\n"
                    f"Overlap: {len(shared)} exact files ({_short_paths(shared, 4)}), {len(sdirs)} shared folders"
                )
                fpairs.append((a_txt, b_txt))
            fprobs = self._score_fam_pairs(fpairs)
            for j, pf in zip(ordered_f, fprobs.tolist()):
                f = fams[j]
                top_fams.append({
                    "id": f["id"],
                    "title": f["title"],
                    "guarantee": f["guarantee"],
                    "p_join": round(float(pf), 4),
                    "cosine": round(float(f_sims[j]), 4),
                    "shared_files_count": len(tset & f["files"]),
                })
            top_fams.sort(key=lambda x: (-x["p_join"], -x["cosine"]))
            top_fams = top_fams[:top_fams_k]

        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {"invariants": top_invs, "families": top_fams, "latency_ms": ms}


def format_v41_advisory_block(res: dict[str, Any]) -> str:
    """Format System-1 v4.1 advisory block with FULL statements (zero truncation)."""
    lines = ["### Unverified System-1 v4.1 Advisory Signals (Binary Same-Guarantee + Family Router)"]
    invs = res["invariants"]
    fams = res["families"]
    if invs:
        lines.append(f"- **Top Candidate Invariants ranked by `P(SAME_GUARANTEE_TARGET)` ({len(invs)}):**")
        for x in invs:
            fams_s = f" [fams: {', '.join(x['families'])}]" if x["families"] else ""
            band = "HIGH_MATCH" if x["p_same_guarantee"] >= 0.70 else ("BORDERLINE" if x["p_same_guarantee"] >= 0.40 else "LOW_MATCH")
            lines.append(
                f"  - `{x['id']}`{fams_s} | `P(same_guarantee)={x['p_same_guarantee']:.3f}` ({band}) | "
                f"cos={x['cosine']:.3f} | shared_files={x['shared_files_count']}: {x['statement']}"
            )
            if x["diff_only_existing"] or x["diff_only_draft"]:
                lines.append(
                    f"    - Diff spans -> Only existing: `{x['diff_only_existing'] or '(none)'}` | "
                    f"Only draft: `{x['diff_only_draft'] or '(none)'}`"
                )
    else:
        lines.append("- **Top Candidate Invariants:** (none)")

    if fams:
        lines.append(f"- **Top Live Family Candidates ({len(fams)}):**")
        for f in fams:
            lines.append(
                f"  - `{f['id']}` (`P(join)={f['p_join']:.3f}`, cos={f['cosine']:.3f}, shared_files={f['shared_files_count']}) — "
                f"{f['title']}: {f['guarantee']}"
            )
    return "\n".join(lines)
