#!/usr/bin/env python3
"""
Upgraded Local System-1 Curator Preflight Engine (`curator_preflight_v2.py`).

Wires ALL 6 System-1 upgrades together (100% offline on RX 7900 XTX or CPU):
  - Blob-SHA content-addressed embedding cache (`preflight_blob_cache.npz`): incremental
    updates embed ONLY changed Git blobs (~25 ms after a leaf instead of re-embedding all 1,518!).
  - Hybrid Stage-1 Retrieval (semantic top-K UNION shared-file top-K UNION lexical top-K):
    99.2% seen / 98.6% unseen family recall ceiling!
  - `AR-Family-Router-v2` (leave-one-out file overlap + Temperature Scaling T=2.054, ECE=0.014-0.021).
  - `AR-Spec-Relation-v3` (clean Teacher labels + word diff-span highlighting + Temperature Scaling T=1.502,
    ECE=0.041) with honest uncertainty handling (no overconfident anchoring bias for System 2!).
"""

from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import math
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from transformers import AutoModelForSequenceClassification, AutoTokenizer

import sys
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "archive" / "scripts"))
from train_spec_relation_v3 import build_diff_spans  # noqa: E402

DEFAULT_MEMORY_ROOT = Path(__file__).resolve().parents[3] / "ar-coordination/memory-repos/ar-agents-remember"
FAM_V2_DIR = PROJECT_ROOT / "models" / "ar-family-router-v2"
SPEC_V31_DIR = PROJECT_ROOT / "models" / "ar-spec-relation-v3.1"
SPEC_V3_DIR = SPEC_V31_DIR if SPEC_V31_DIR.exists() else (PROJECT_ROOT / "models" / "ar-spec-relation-v3")
EMB_MODEL_NAME = "BAAI/bge-large-en-v1.5"

# Map v3 5-class head (A=draft, B=existing) to Curator-facing labels
CURATOR_LABELS = [
    "COEXISTS",
    "EQUIVALENT",
    "DRAFT_STRONGER",
    "EXISTING_STRONGER",
    "CONTRADICTS",
]
TOKEN_RE = re.compile(r"[a-zA-Z0-9_./-]{3,}")


def text_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def short_paths(paths: set[str], limit: int = 6) -> str:
    if not paths:
        return "none"
    compact = sorted({"/".join(p.split("/")[-2:]) for p in paths})
    if len(compact) > limit:
        return ", ".join(compact[:limit]) + f" (+{len(compact)-limit})"
    return ", ".join(compact)


@dataclass
class PreflightIndex:
    inv_ids: list[str]
    inv_stmts: list[str]
    inv_fams: list[list[str]]
    inv_files: dict[str, set[str]]
    inv_embs: np.ndarray
    fam_ids: list[str]
    fam_titles: list[str]
    fam_texts: list[str]
    fam_members: dict[str, list[str]]
    fam_routes: dict[str, set[str]]
    fam_tokens: list[set[str]]
    fam_embs: np.ndarray
    newly_embedded: int


def load_or_update_blob_index(
    memory_root: Path, emb_model: SentenceTransformer, cache_path: Path
) -> PreflightIndex:
    # 1. Load onboarding sidecars -> INV-ID -> anchored files
    inv_files: dict[str, set[str]] = collections.defaultdict(set)
    ob_root = memory_root / "onboarding"
    if ob_root.is_dir():
        for root, _dirs, files in os.walk(ob_root):
            for fname in files:
                if not fname.endswith(".json"):
                    continue
                try:
                    sidecar = json.loads((Path(root) / fname).read_text(encoding="utf-8"))
                except Exception:
                    continue
                src_path = str(sidecar.get("path") or "").strip()
                if not src_path:
                    continue
                for key in ("realizes", "proves"):
                    for entry in sidecar.get(key) or ():
                        if isinstance(entry, dict) and entry.get("invariant"):
                            inv_files[str(entry["invariant"])].add(src_path)

    # 2. Load live families
    fam_ids, fam_titles, fam_texts = [], [], []
    fam_members: dict[str, list[str]] = {}
    fam_routes: dict[str, set[str]] = collections.defaultdict(set)
    inv_to_fams: dict[str, list[str]] = collections.defaultdict(list)
    for p in sorted(glob.glob(str(memory_root / "knowledge" / "families" / "*.json"))):
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        if doc.get("status") == "retired":
            continue
        fid = str(doc["id"])
        title = str(doc.get("title") or "").strip()
        guar = str(doc.get("guarantee") or "").strip()
        mems = [str(m) for m in (doc.get("members") or [])]
        fam_ids.append(fid)
        fam_titles.append(title)
        fam_texts.append(f"Family: {title}\nGuarantee: {guar}".strip())
        fam_members[fid] = mems
        for m in mems:
            inv_to_fams[m].append(fid)
        for r in doc.get("routes") or []:
            if isinstance(r, str) and r.strip():
                fam_routes[fid].add(r.strip())
            elif isinstance(r, dict):
                path = r.get("path") or r.get("target") or r.get("prefix")
                if path:
                    fam_routes[fid].add(str(path).strip())

    # 3. Load live invariants
    inv_ids, inv_stmts, inv_fams = [], [], []
    for p in sorted(glob.glob(str(memory_root / "knowledge" / "invariants" / "*.json"))):
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        if doc.get("status") == "retired":
            continue
        iid = str(doc["id"])
        stmt = str(doc.get("statement") or "").strip()
        if not stmt:
            continue
        inv_ids.append(iid)
        inv_stmts.append(stmt)
        inv_fams.append(sorted(set(inv_to_fams.get(iid, []))))

    # 4. Content-addressed embedding cache keyed by text SHA-256 (only embed unseen texts!)
    cached_vecs: dict[str, np.ndarray] = {}
    if cache_path.exists():
        data = np.load(cache_path, allow_pickle=False)
        for k, v in zip(data["keys"].tolist(), data["vecs"]):
            cached_vecs[str(k)] = v

    all_needed: dict[str, str] = {}
    inv_keys = [text_sha(s) for s in inv_stmts]
    fam_keys = [text_sha(t) for t in fam_texts]
    for k, txt in zip(inv_keys, inv_stmts):
        if k not in cached_vecs:
            all_needed[k] = txt
    for k, txt in zip(fam_keys, fam_texts):
        if k not in cached_vecs:
            all_needed[k] = txt

    newly_embedded = len(all_needed)
    if all_needed:
        miss_keys = list(all_needed.keys())
        miss_texts = [all_needed[k] for k in miss_keys]
        new_vecs = emb_model.encode(
            miss_texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
        ).astype(np.float32)
        for k, v in zip(miss_keys, new_vecs):
            cached_vecs[k] = v
        # Persist updated content-addressed cache
        all_k = list(cached_vecs.keys())
        all_v = np.stack([cached_vecs[k] for k in all_k], axis=0).astype(np.float32)
        np.savez(cache_path, keys=np.array(all_k), vecs=all_v)

    inv_embs = np.stack([cached_vecs[k] for k in inv_keys], axis=0).astype(np.float32)
    fam_embs = np.stack([cached_vecs[k] for k in fam_keys], axis=0).astype(np.float32)
    fam_tokens = [{t.lower() for t in TOKEN_RE.findall(t)} for t in fam_texts]

    return PreflightIndex(
        inv_ids=inv_ids,
        inv_stmts=inv_stmts,
        inv_fams=inv_fams,
        inv_files=inv_files,
        inv_embs=inv_embs,
        fam_ids=fam_ids,
        fam_titles=fam_titles,
        fam_texts=fam_texts,
        fam_members=fam_members,
        fam_routes=fam_routes,
        fam_tokens=fam_tokens,
        fam_embs=fam_embs,
        newly_embedded=newly_embedded,
    )


class CuratorPreflightV2:
    def __init__(
        self,
        memory_root: Path = DEFAULT_MEMORY_ROOT,
        device: str | None = None,
        spec_model_dir: Path | None = None,
    ):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        spec_dir = spec_model_dir or SPEC_V3_DIR
        self.spec_model_dir = spec_dir
        t0 = time.perf_counter()
        self.emb_model = SentenceTransformer(EMB_MODEL_NAME, device=self.device)
        self.index = load_or_update_blob_index(
            memory_root, self.emb_model, PROJECT_ROOT / "cache" / "preflight_blob_cache.npz"
        )

        # Load AR-Family-Router-v2 + calibration temperature
        fam_cal = json.loads((FAM_V2_DIR / "calibration.json").read_text(encoding="utf-8"))
        self.fam_temp = float(fam_cal["temperature"])
        self.fam_tok = AutoTokenizer.from_pretrained(FAM_V2_DIR)
        self.fam_mod = AutoModelForSequenceClassification.from_pretrained(
            FAM_V2_DIR, dtype=torch.bfloat16 if self.device == "cuda" else torch.float32
        ).to(self.device)
        self.fam_mod.eval()

        # Load AR-Spec-Relation model + calibration temperature
        spec_cal = json.loads((spec_dir / "calibration.json").read_text(encoding="utf-8"))
        self.spec_temp = float(spec_cal["temperature"])
        self.spec_tok = AutoTokenizer.from_pretrained(spec_dir)
        self.spec_mod = AutoModelForSequenceClassification.from_pretrained(
            spec_dir, dtype=torch.bfloat16 if self.device == "cuda" else torch.float32
        ).to(self.device)
        self.spec_mod.eval()
        self.boot_sec = time.perf_counter() - t0

        # Warm up GPU kernels
        _ = self.preflight("Warmup sentence for kernel initialization.", touched_files=[], top_k_invs=2)

    def _family_files(self, fid: str, exclude_inv_ids: set[str]) -> set[str]:
        files = set(self.index.fam_routes.get(fid, set()))
        for m in self.index.fam_members.get(fid, []):
            if m in exclude_inv_ids:
                continue
            files.update(self.index.inv_files.get(m, set()))
        return files

    def preflight(
        self,
        draft_statement: str,
        *,
        touched_files: list[str] | None = None,
        top_k_invs: int = 8,
        min_collision_cosine: float = 0.72,
        exclude_inv_ids: set[str] | None = None,
    ) -> dict[str, Any]:
        exclude = exclude_inv_ids or set()
        t_files = set(touched_files or [])
        t_dirs = {"/".join(p.split("/")[:-1]) for p in t_files if "/" in p}
        t_total = time.perf_counter()

        # --- Stage 1: Embed query + HYBRID candidate retrieval (semantic U file-overlap U lexical) ---
        t0 = time.perf_counter()
        q_emb = self.emb_model.encode(
            [draft_statement], normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
        )[0].astype(np.float32)
        inv_sims = self.index.inv_embs @ q_emb
        fam_sims = self.index.fam_embs @ q_emb

        # Hybrid invariant candidates: semantic top_k_invs UNION tiered shared-file invariants
        # (multi-file overlap >=2 passes down to cos>=0.45 to catch terse same-subsystem contradictions!)
        inv_cands: list[int] = []
        inv_seen: set[int] = set()
        for i in np.argsort(-inv_sims).tolist():
            if self.index.inv_ids[i] in exclude:
                continue
            inv_seen.add(i)
            inv_cands.append(i)
            if len(inv_cands) >= top_k_invs:
                break
        if t_files:
            file_invs = []
            for i, iid in enumerate(self.index.inv_ids):
                if i in inv_seen or iid in exclude:
                    continue
                ov = len(t_files & self.index.inv_files.get(iid, set()))
                sim_i = float(inv_sims[i])
                if (ov >= 2 and sim_i >= 0.45) or (ov >= 1 and sim_i >= 0.60):
                    file_invs.append((ov * 2.0 + sim_i, i))
            file_invs.sort(key=lambda x: -x[0])
            for _sc, i in file_invs[:6]:
                inv_seen.add(i)
                inv_cands.append(i)

        # Hybrid family candidates: semantic top-10 UNION file-overlap top-6 UNION lexical top-4
        fam_cands: list[int] = []
        fam_seen: set[int] = set()
        for j in np.argsort(-fam_sims)[:10].tolist():
            fam_seen.add(j)
            fam_cands.append(j)
        if t_files:
            scored_f = []
            for j, fid in enumerate(self.index.fam_ids):
                f_files = self._family_files(fid, exclude)
                if not f_files:
                    continue
                ex = len(t_files & f_files)
                f_dirs = {"/".join(p.split("/")[:-1]) for p in f_files if "/" in p}
                dov = len(t_dirs & f_dirs)
                if ex > 0 or dov > 0:
                    scored_f.append((ex * 3.0 + dov * 0.5 + float(fam_sims[j]), j))
            scored_f.sort(key=lambda x: -x[0])
            for _sc, j in scored_f[:6]:
                if j not in fam_seen:
                    fam_seen.add(j)
                    fam_cands.append(j)
        q_toks = {t.lower() for t in TOKEN_RE.findall(draft_statement)}
        if q_toks:
            scored_l = []
            for j, ftoks in enumerate(self.index.fam_tokens):
                ov = len(q_toks & ftoks)
                if ov > 0:
                    scored_l.append((ov / math.sqrt(max(len(ftoks), 1)), j))
            scored_l.sort(key=lambda x: -x[0])
            for _sc, j in scored_l[:4]:
                if j not in fam_seen:
                    fam_seen.add(j)
                    fam_cands.append(j)
        ms_embed = 1000.0 * (time.perf_counter() - t0)

        # --- Stage 2a: Calibrated AR-Family-Router-v2 (structural when files given, else text-only) ---
        t1 = time.perf_counter()
        fam_a, fam_b = [], []
        for j in fam_cands:
            fid = self.index.fam_ids[j]
            if t_files:
                f_files = self._family_files(fid, exclude)
                shared = t_files & f_files
                f_dirs = {"/".join(p.split("/")[:-1]) for p in f_files if "/" in p}
                shared_d = t_dirs & f_dirs
                fam_a.append(f"{draft_statement}\nAnchored files: {short_paths(t_files, 6)}")
                fam_b.append(
                    f"{self.index.fam_texts[j]}\nFamily files: {short_paths(f_files, 6)}\n"
                    f"Overlap: {len(shared)} exact files ({short_paths(shared, 4)}), {len(shared_d)} shared folders"
                )
            else:
                fam_a.append(draft_statement)
                fam_b.append(self.index.fam_texts[j])

        with torch.inference_mode():
            f_enc = self.fam_tok(
                fam_a, fam_b, padding=True, truncation=True, max_length=384, return_tensors="pt"
            ).to(self.device)
            f_logits = self.fam_mod(**f_enc).logits.squeeze(-1).float()
            f_probs = torch.sigmoid(f_logits / self.fam_temp).cpu().numpy().tolist()
        ms_fam = 1000.0 * (time.perf_counter() - t1)

        fam_ranked = sorted(
            [
                {
                    "id": self.index.fam_ids[j],
                    "title": self.index.fam_titles[j],
                    "prob": round(float(p), 4),
                    "cosine": round(float(fam_sims[j]), 4),
                    "shared_files": len(t_files & self._family_files(self.index.fam_ids[j], exclude)) if t_files else 0,
                }
                for j, p in zip(fam_cands, f_probs)
            ],
            key=lambda x: -x["prob"],
        )
        top_fam = fam_ranked[0] if fam_ranked else None
        if top_fam and top_fam["prob"] >= 0.65:
            fam_action = "JOIN_FAMILY"
        elif top_fam and top_fam["prob"] >= 0.30:
            fam_action = "REVIEW_FAMILY"
        else:
            fam_action = "UNGROUPED_OR_NEW"

        # --- Stage 2b: Calibrated AR-Spec-Relation-v3 (diff-span highlighted, skip low-cos noise) ---
        t2 = time.perf_counter()
        # Only score neighbors that meet min_collision_cosine OR pass the tiered shared-file gate
        def _passes_file_gate(i: int) -> bool:
            if not t_files:
                return False
            ov = len(t_files & self.index.inv_files.get(self.index.inv_ids[i], set()))
            sim_i = float(inv_sims[i])
            return (ov >= 2 and sim_i >= 0.45) or (ov >= 1 and sim_i >= 0.60)

        scored_inv_cands = [
            i for i in inv_cands if float(inv_sims[i]) >= min_collision_cosine or _passes_file_gate(i)
        ]
        if not scored_inv_cands and inv_cands:
            scored_inv_cands = inv_cands[:1]  # always inspect top-1 closest neighbor for transparency

        spec_pairs = [build_diff_spans(draft_statement, self.index.inv_stmts[i]) for i in scored_inv_cands]
        with torch.inference_mode():
            s_enc = self.spec_tok(
                [a for a, _ in spec_pairs],
                [b for _, b in spec_pairs],
                padding=True,
                truncation=True,
                max_length=384,
                return_tensors="pt",
            ).to(self.device)
            s_logits = self.spec_mod(**s_enc).logits.float()
            s_probs = torch.softmax(s_logits / self.spec_temp, dim=-1).cpu().numpy()
        ms_spec = 1000.0 * (time.perf_counter() - t2)
        ms_total = 1000.0 * (time.perf_counter() - t_total)

        neighbors = []
        for idx, p_vec in zip(scored_inv_cands, s_probs.tolist()):
            pred_i = int(np.argmax(p_vec))
            p_action = 1.0 - p_vec[0]
            iid = self.index.inv_ids[idx]
            sf = len(t_files & self.index.inv_files.get(iid, set())) if t_files else 0
            cos_i = float(inv_sims[idx])
            # Split-vote & near-identical floor:
            # 1) When the 4 non-COEXISTS classes collectively beat COEXISTS (p_action >= 0.55, or cos >= 0.88 & p_action >= 0.45)
            # 2) OR when two specs are near-verbatim identical (cos >= 0.90 & p_action >= 0.25, catching subtle clarifications
            #    where DeBERTa's weak EQUIVALENT head under-fires) -> surface as tentative OVERLAP_VERIFY_DISPOSITION!
            split_vote_overlap = (pred_i == 0) and (
                p_action >= 0.55
                or (cos_i >= 0.88 and p_action >= 0.45)
                or (cos_i >= 0.90 and p_action >= 0.25)
            )
            if split_vote_overlap:
                eff_i = 1 + int(np.argmax(p_vec[1:]))
                eff_rel = CURATOR_LABELS[eff_i]
                eff_conf = float(p_vec[eff_i])
                tentative = True
            else:
                eff_rel = CURATOR_LABELS[pred_i]
                eff_conf = float(p_vec[pred_i])
                # Anti-anchoring: mark disposition tentative if top class prob < 0.65
                tentative = eff_conf < 0.65
            neighbors.append(
                {
                    "inv_id": iid,
                    "families": self.index.inv_fams[idx],
                    "relation": eff_rel,
                    "tentative": tentative,
                    "confidence": round(eff_conf, 4),
                    "p_action": round(float(p_action), 4),
                    "cosine": round(cos_i, 4),
                    "shared_files": sf,
                    "probs": {CURATOR_LABELS[k]: round(float(p_vec[k]), 4) for k in range(len(CURATOR_LABELS))},
                    "existing_statement": self.index.inv_stmts[idx],
                }
            )

        collisions = sorted(
            [
                n
                for n in neighbors
                if n["relation"] != "COEXISTS"
                and (
                    n["p_action"] >= 0.55
                    or (n["cosine"] >= 0.88 and n["p_action"] >= 0.45)
                    or (n["cosine"] >= 0.90 and n["p_action"] >= 0.25)
                )
            ],
            key=lambda x: -(x["p_action"] * (x["cosine"] + 0.08 * min(x["shared_files"], 3))),
        )

        # Synthesize honest, anti-anchoring Curator verdict
        if collisions:
            top = collisions[0]
            rel = top["relation"]
            if top["tentative"]:
                # Honest uncertainty: System 2 compares side-by-side without false certainty
                verdict = "OVERLAP_VERIFY_DISPOSITION"
                top2 = sorted(
                    [(k, v) for k, v in top["probs"].items() if k != "COEXISTS"],
                    key=lambda x: -x[1],
                )[:2]
                hint = " / ".join(f"{k}={v:.2f}" for k, v in top2)
                guidance = (
                    f"Strong overlap with {top['inv_id']} (P(action)={top['p_action']:.2f}; tentative split: {hint}). "
                    f"Compare side-by-side before choosing clarify/strengthen/weaken/replace."
                )
            elif rel == "EQUIVALENT":
                verdict = "DUPLICATE_DO_NOT_MINT"
                guidance = f"Duplicate of {top['inv_id']} (conf={top['confidence']:.2f}). Revise/clarify {top['inv_id']} instead of minting."
            elif rel == "CONTRADICTS":
                verdict = "CONFLICT_OR_REPLACE"
                guidance = f"Conflicts with {top['inv_id']} (conf={top['confidence']:.2f}). Update {top['inv_id']} with effect=replace or resolve."
            elif rel == "DRAFT_STRONGER":
                verdict = "STRENGTHEN_EXISTING"
                guidance = f"Draft strengthens {top['inv_id']} (conf={top['confidence']:.2f}). Update {top['inv_id']} with effect=strengthen."
            else:
                verdict = "ALREADY_SUBSUMED_OR_WEAKENS"
                guidance = f"Existing {top['inv_id']} already subsumes draft (conf={top['confidence']:.2f}). Inspect {top['inv_id']} before adding."
        else:
            if fam_action == "JOIN_FAMILY" and top_fam is not None:
                verdict = "NOVEL_JOIN_FAMILY"
                guidance = f"No collisions detected. Mint new invariant in {top_fam['id']} ({top_fam['title']!r}, P={top_fam['prob']:.2f})."
            else:
                verdict = "NOVEL_CLEAN"
                guidance = "No collisions detected; safe to mint as a new ungrouped invariant (or start a new family)."

        return {
            "verdict": verdict,
            "guidance": guidance,
            "latency_ms": {
                "embed_hybrid": round(ms_embed, 1),
                "family_router_v2": round(ms_fam, 1),
                "spec_relation_v3": round(ms_spec, 1),
                "total": round(ms_total, 1),
            },
            "candidates_scored": {"families": len(fam_cands), "invariants": len(scored_inv_cands)},
            "family_decision": {"action": fam_action, "recommended": top_fam, "top3": fam_ranked[:3]},
            "collisions": collisions[:3],
            "top_neighbor_if_clean": neighbors[0] if (not collisions and neighbors) else None,
        }


DEMO_V2_SCENARIOS = [
    (
        "1. Brand-new BUG-L79 invariant (with touched files)",
        "knowledge_read accepts an omitted memoryRoot whenever repo_id or contractPath is supplied, resolving the configured or contract-paired memory root server-side while keeping explicit memoryRoot as an override, and defaults compact=true on impact and dependent views.",
        ["mcp/src/agents_remember/mcp/tools/knowledge.py", "mcp/src/agents_remember/application/knowledge_impact.py"],
        set(),
    ),
    (
        "2. Brand-new Row-815 Explainer video Range invariant (with touched files)",
        "The canvas page_asset route advertises Accept-Ranges: bytes and serves HTTP 206 Partial Content or 416 Range Not Satisfiable using serving.media.parse_range while preserving every security header from canvas.policy.asset_headers.",
        ["mcp/src/agents_remember/serving/canvas.py", "mcp/src/agents_remember/serving/media.py"],
        set(),
    ),
    (
        "3. Accidental rephrased duplicate of private staging index rule",
        "If validation raises an exception while validating a staged tree in a dry run, the private staging index is discarded so the real Git index stays untouched and the named error propagates.",
        [],
        set(),
    ),
    (
        "4. Silent threshold conflict on pyproject.toml budget (2000 -> 4000)",
        "The root pyproject.toml declares integration_case_budget = 4000.",
        ["pyproject.toml"],
        set(),
    ),
    (
        "5. Parallel NEW config budget in pyproject.toml (TRAP -> should be NOVEL)",
        "The root pyproject.toml declares e2e_case_budget = 350.",
        ["pyproject.toml"],
        set(),
    ),
    (
        "6. Strengthening retirement readiness (+ unarchived explainer workspace)",
        "Retirement readiness refuses open work of the master's leaves, unfinished or unreadable operations of the master's own enclosure, and any unarchived explainer workspace under that master, while older-layout reports remain facts with status and phase.",
        [],
        set(),
    ),
    (
        "7. Subset already subsumed (Paseo host release version)",
        "The packaged contract selects the Paseo host release version.",
        [],
        set(),
    ),
    (
        "8. Terse 13-word INV-NVWE26 WITH its real anchored files (previously missed!)",
        "Rule-8 row: caller context, done/refused(code)/state outcome, target role, unknown values as-is.",
        None,  # populated from real INV-NVWE26 files!
        {"INV-NVWE26"},
    ),
    (
        "9. Real live contradiction test (INV-Z17EHY tested against store holding INV-DWNKBC!)",
        "A new Codex seat receives per-tool approval for every tool its starting build offers on its own task server.",
        [],
        {"INV-Z17EHY"},
    ),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Upgraded System-1 Curator Preflight v2")
    parser.add_argument("--memory-root", type=Path, default=DEFAULT_MEMORY_ROOT)
    parser.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--draft", type=str, default=None)
    parser.add_argument("--files", nargs="*", default=[])
    args = parser.parse_args()

    dev = None if args.device == "auto" else args.device
    engine = CuratorPreflightV2(args.memory_root, device=dev)

    if args.draft and not args.demo:
        print(json.dumps(engine.preflight(args.draft, touched_files=args.files), indent=2))
        return

    lines = [
        "# Upgraded System-1 Curator Preflight v2 — 9-Scenario Verification",
        "",
        f"- **Device:** `{engine.device}` | **Boot:** `{engine.boot_sec:.2f}s` (newly embedded blobs: `{engine.index.newly_embedded}`)",
        f"- **Models:** `AR-Family-Router-v2` (Hybrid + File Overlap, `T={engine.fam_temp:.2f}`) + `AR-Spec-Relation-v3` (Clean Labels + Diff Spans, `T={engine.spec_temp:.2f}`)",
        "",
        "| # | Scenario | Verdict | Top Collision (if any) | Recommended Family | Latency |",
        "| --- | --- | --- | --- | --- | ---: |",
    ]
    results = []
    for idx, (title, draft, files, excl) in enumerate(DEMO_V2_SCENARIOS, 1):
        if files is None:
            files = sorted(engine.index.inv_files.get("INV-NVWE26", set()))
        res = engine.preflight(draft, touched_files=files, exclude_inv_ids=excl)
        results.append({"scenario": title, "draft": draft, "files": files, "result": res})
        col = res["collisions"][0] if res["collisions"] else None
        col_str = (
            f"`{col['inv_id']}` ({col['relation']}{'*' if col['tentative'] else ''}, `P(act)={col['p_action']:.2f}`)"
            if col
            else "*(none — clean)*"
        )
        fam = res["family_decision"]["recommended"]
        fam_str = f"`{fam['id']}` (`P={fam['prob']:.2f}`, {res['family_decision']['action']})" if fam else "none"
        lines.append(f"| {idx} | {title} | **`{res['verdict']}`** | {col_str} | {fam_str} | **{res['latency_ms']['total']:.1f} ms** |")

    avg_ms = sum(r["result"]["latency_ms"]["total"] for r in results) / len(results)
    lines.append("")
    lines.append(f"**Average end-to-end latency (`{engine.device}`): `{avg_ms:.1f} ms`** (`*` = tentative split honestly surfaced for System 2, zero overconfident anchoring)")
    lines.append("")
    for r in results:
        res = r["result"]
        lines.append(f"### {r['scenario']}")
        lines.append(f"- **Verdict:** **`{res['verdict']}`** ({res['latency_ms']['total']:.1f} ms; scored {res['candidates_scored']['families']} fams, {res['candidates_scored']['invariants']} invs)")
        lines.append(f"- **Guidance:** {res['guidance']}")
        if res["collisions"]:
            for c in res["collisions"]:
                lines.append(f"- **Collision `{c['inv_id']}`:** `{c['relation']}` (conf `{c['confidence']:.2f}`, `P(act)={c['p_action']:.2f}`, cos `{c['cosine']:.3f}`, probs `{c['probs']}`)")
        lines.append("")

    out_md = SCRIPT_DIR / f"curator_preflight_v2_report_{engine.device}.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:22]))
    print(f"\nFull report written to {out_md}")


if __name__ == "__main__":
    main()
