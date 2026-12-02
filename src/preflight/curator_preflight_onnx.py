#!/usr/bin/env python3
"""
PyTorch-Free CPU System-1 Curator Preflight Engine (`curator_preflight_onnx.py`).

Uses ONLY `onnxruntime` + `tokenizers` + `numpy` (ZERO `torch` import!).
Runs our full System-1 pipeline (`bge-large-en-v1.5` + `AR-Family-Router-v2` +
`AR-Spec-Relation-v3.1`) on CPU using Dynamic INT8 (or FP32) ONNX graphs with:
  - Content-addressed text-SHA256 embedding cache (`preflight_blob_cache.npz`)
  - Hybrid Stage-1 retrieval + tiered `shared_files` gate (`sf>=2 & cos>=0.45` or `sf>=1 & cos>=0.60`)
  - Word-level diff-span highlighting + post-hoc Temperature Scaling + split-vote overlap fix
  - Home-family preservation hint when updating an existing grouped invariant
"""

from __future__ import annotations

import argparse
import collections
import difflib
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
import onnxruntime as ort
from tokenizers import Tokenizer

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
DEFAULT_MEMORY_ROOT = Path(__file__).resolve().parents[3] / "ar-coordination/memory-repos/ar-agents-remember"
DEFAULT_EXPORT_DIR = PROJECT_ROOT / "models_export" / "onnx_int8"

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


def build_diff_spans(a: str, b: str, max_words_per_side: int = 45) -> tuple[str, str]:
    wa = a.split()
    wb = b.split()
    sm = difflib.SequenceMatcher(None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False)
    if sm.ratio() < 0.35 or (len(wa) < 18 and len(wb) < 18):
        return a, b
    only_a, only_b = [], []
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


def load_fast_tokenizer(model_dir: Path, max_length: int) -> Tokenizer:
    tok = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
    tok.enable_truncation(max_length=max_length)
    # Detect pad token id from tokenizer_config.json or tokenizer vocab
    pad_id = 0
    pad_tok = "[PAD]"
    tc_path = model_dir / "tokenizer_config.json"
    if tc_path.exists():
        tc = json.loads(tc_path.read_text(encoding="utf-8"))
        pt = tc.get("pad_token")
        if isinstance(pt, dict):
            pt = pt.get("content")
        if isinstance(pt, str):
            pad_tok = pt
            vid = tok.token_to_id(pt)
            if vid is not None:
                pad_id = vid
    tok.enable_padding(pad_id=pad_id, pad_token=pad_tok)
    return tok


def make_cpu_session(onnx_path: Path, threads: int | None = None) -> ort.InferenceSession:
    opts = ort.SessionOptions()
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    # Use half of logical cores (typically physical cores) for optimal CPU matmul throughput
    n_threads = threads or max(1, (os.cpu_count() or 4) // 2)
    opts.intra_op_num_threads = n_threads
    opts.inter_op_num_threads = 1
    return ort.InferenceSession(str(onnx_path), sess_options=opts, providers=["CPUExecutionProvider"])


def encode_batch_ort(
    tok: Tokenizer, inputs: list[str] | list[tuple[str, str]], input_names: list[str]
) -> dict[str, np.ndarray]:
    encs = tok.encode_batch(inputs)
    ids = np.array([e.ids for e in encs], dtype=np.int64)
    mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
    feed = {"input_ids": ids, "attention_mask": mask}
    if "token_type_ids" in input_names:
        feed["token_type_ids"] = np.array([e.type_ids for e in encs], dtype=np.int64)
    return feed


def softmax(x: np.ndarray) -> np.ndarray:
    z = x - np.max(x, axis=-1, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=-1, keepdims=True)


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


class CuratorPreflightONNX:
    """Zero-PyTorch CPU preflight engine backed by ONNX Runtime."""

    def __init__(
        self,
        memory_root: Path = DEFAULT_MEMORY_ROOT,
        export_dir: Path = DEFAULT_EXPORT_DIR,
        threads: int | None = None,
    ):
        t0 = time.perf_counter()
        self.export_dir = Path(export_dir)
        emb_dir = self.export_dir / "bge-large-en-v1.5"
        fam_dir = self.export_dir / "ar-family-router-v2"
        spec_dir = self.export_dir / "ar-spec-relation-v3.1"

        self.emb_tok = load_fast_tokenizer(emb_dir, max_length=512)
        self.emb_sess = make_cpu_session(emb_dir / "model.onnx", threads=threads)
        self.emb_in_names = [i.name for i in self.emb_sess.get_inputs()]

        fam_cal = json.loads((fam_dir / "calibration.json").read_text(encoding="utf-8"))
        self.fam_temp = float(fam_cal["temperature"])
        self.fam_tok = load_fast_tokenizer(fam_dir, max_length=320)
        self.fam_sess = make_cpu_session(fam_dir / "model.onnx", threads=threads)
        self.fam_in_names = [i.name for i in self.fam_sess.get_inputs()]

        spec_cal = json.loads((spec_dir / "calibration.json").read_text(encoding="utf-8"))
        self.spec_temp = float(spec_cal["temperature"])
        self.spec_tok = load_fast_tokenizer(spec_dir, max_length=384)
        self.spec_sess = make_cpu_session(spec_dir / "model.onnx", threads=threads)
        self.spec_in_names = [i.name for i in self.spec_sess.get_inputs()]

        self.index = self._load_or_update_blob_index(memory_root, PROJECT_ROOT / "cache" / "preflight_blob_cache.npz")
        self.boot_sec = time.perf_counter() - t0

    def embed(self, texts: list[str], batch_size: int = 16) -> np.ndarray:
        chunks = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            feed = encode_batch_ort(self.emb_tok, batch, self.emb_in_names)
            embs = self.emb_sess.run(["embedding"], feed)[0].astype(np.float32)
            chunks.append(embs)
        return np.vstack(chunks) if chunks else np.zeros((0, 1024), dtype=np.float32)

    def _load_or_update_blob_index(self, memory_root: Path, cache_path: Path) -> PreflightIndex:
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
            keys_new = list(all_needed.keys())
            vecs_new = self.embed([all_needed[k] for k in keys_new]).astype(np.float16)
            for k, v in zip(keys_new, vecs_new):
                cached_vecs[k] = v

        inv_embs = np.vstack([cached_vecs[k].astype(np.float32) for k in inv_keys])
        fam_embs = np.vstack([cached_vecs[k].astype(np.float32) for k in fam_keys])
        fam_tokens = [set(TOKEN_RE.findall(t.lower())) for t in fam_texts]
        return PreflightIndex(
            inv_ids=inv_ids, inv_stmts=inv_stmts, inv_fams=inv_fams, inv_files=inv_files,
            inv_embs=inv_embs, fam_ids=fam_ids, fam_titles=fam_titles, fam_texts=fam_texts,
            fam_members=fam_members, fam_routes=fam_routes, fam_tokens=fam_tokens,
            fam_embs=fam_embs, newly_embedded=newly_embedded,
        )

    def _family_files(self, fid: str, exclude_inv_ids: set[str]) -> set[str]:
        files = set(self.index.fam_routes.get(fid, set()))
        for m in self.index.fam_members.get(fid, []):
            if m not in exclude_inv_ids:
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

        # Stage 1: Embed + Hybrid retrieval
        t0 = time.perf_counter()
        q_emb = self.embed([draft_statement])[0]
        inv_sims = self.index.inv_embs @ q_emb
        fam_sims = self.index.fam_embs @ q_emb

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

        fam_cands: list[int] = []
        fam_seen: set[int] = set()
        for j in np.argsort(-fam_sims)[:10].tolist():
            fam_seen.add(j)
            fam_cands.append(j)
        if t_files:
            scored_f = []
            for j, fid in enumerate(self.index.fam_ids):
                if j in fam_seen:
                    continue
                ff = self._family_files(fid, exclude)
                exact = len(t_files & ff)
                fdirs = {"/".join(p.split("/")[:-1]) for p in ff if "/" in p}
                dir_ov = len(t_dirs & fdirs)
                if exact > 0 or dir_ov > 0:
                    scored_f.append((exact * 3.0 + dir_ov * 0.5 + float(fam_sims[j]), j))
            scored_f.sort(key=lambda x: -x[0])
            for _sc, j in scored_f[:6]:
                fam_seen.add(j)
                fam_cands.append(j)
        q_toks = set(TOKEN_RE.findall(draft_statement.lower()))
        if q_toks:
            lex = []
            for j, ftoks in enumerate(self.index.fam_tokens):
                if j in fam_seen:
                    continue
                ov = len(q_toks & ftoks)
                if ov >= 2:
                    lex.append((ov + float(fam_sims[j]), j))
            lex.sort(key=lambda x: -x[0])
            for _sc, j in lex[:4]:
                fam_seen.add(j)
                fam_cands.append(j)
        ms_embed = 1000.0 * (time.perf_counter() - t0)

        # Stage 2a: Family Router v2 (ONNX)
        t1 = time.perf_counter()
        inv_text_ctx = f"Invariant: {draft_statement}\nFiles: {short_paths(t_files)}" if t_files else draft_statement
        fam_pairs = []
        for j in fam_cands:
            fid = self.index.fam_ids[j]
            if t_files:
                ff = self._family_files(fid, exclude)
                shared = t_files & ff
                f_ctx = f"{self.index.fam_texts[j]}\nShared files ({len(shared)}): {short_paths(shared)} | Family files: {short_paths(ff)}"
            else:
                f_ctx = self.index.fam_texts[j]
            fam_pairs.append((inv_text_ctx, f_ctx))

        f_feed = encode_batch_ort(self.fam_tok, fam_pairs, self.fam_in_names)
        f_logits = self.fam_sess.run(["logits"], f_feed)[0].reshape(-1)
        f_probs = 1.0 / (1.0 + np.exp(-np.clip(f_logits / self.fam_temp, -40, 40)))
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
                for j, p in zip(fam_cands, f_probs.tolist())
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

        # Stage 2b: Spec Relation v3.1 (ONNX)
        t2 = time.perf_counter()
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
            scored_inv_cands = inv_cands[:1]

        spec_pairs = [build_diff_spans(draft_statement, self.index.inv_stmts[i]) for i in scored_inv_cands]
        s_feed = encode_batch_ort(self.spec_tok, spec_pairs, self.spec_in_names)
        s_logits = self.spec_sess.run(["logits"], s_feed)[0]
        s_probs = softmax(s_logits / self.spec_temp)
        ms_spec = 1000.0 * (time.perf_counter() - t2)
        ms_total = 1000.0 * (time.perf_counter() - t_total)

        neighbors = []
        for idx, p_vec in zip(scored_inv_cands, s_probs.tolist()):
            pred_i = int(np.argmax(p_vec))
            p_action = 1.0 - p_vec[0]
            iid = self.index.inv_ids[idx]
            sf = len(t_files & self.index.inv_files.get(iid, set())) if t_files else 0
            cos_i = float(inv_sims[idx])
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
                tentative = eff_conf < 0.65
            neighbors.append({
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
            })

        collisions = sorted(
            [
                n for n in neighbors
                if n["relation"] != "COEXISTS"
                and (
                    n["p_action"] >= 0.55
                    or (n["cosine"] >= 0.88 and n["p_action"] >= 0.45)
                    or (n["cosine"] >= 0.90 and n["p_action"] >= 0.25)
                )
            ],
            key=lambda x: -(x["p_action"] * (x["cosine"] + 0.08 * min(x["shared_files"], 3))),
        )

        if collisions:
            top = collisions[0]
            rel = top["relation"]
            home_fam_note = (
                f" (Target already belongs to live family {top['families']}; keep existing family unless intentionally moving.)"
                if top["families"]
                else ""
            )
            if top["tentative"]:
                verdict = "OVERLAP_VERIFY_DISPOSITION"
                guidance = f"Strong overlap with {top['inv_id']} (P(action)={top['p_action']:.2f}). Compare side-by-side.{home_fam_note}"
            elif rel == "EQUIVALENT":
                verdict = "DUPLICATE_DO_NOT_MINT"
                guidance = f"Duplicate of {top['inv_id']} (conf={top['confidence']:.2f}).{home_fam_note}"
            elif rel == "CONTRADICTS":
                verdict = "CONFLICT_OR_REPLACE"
                guidance = f"Conflicts with {top['inv_id']} (conf={top['confidence']:.2f}).{home_fam_note}"
            elif rel == "DRAFT_STRONGER":
                verdict = "STRENGTHEN_EXISTING"
                guidance = f"Draft strengthens {top['inv_id']} (conf={top['confidence']:.2f}).{home_fam_note}"
            else:
                verdict = "ALREADY_SUBSUMED_OR_WEAKENS"
                guidance = f"Existing {top['inv_id']} subsumes draft (conf={top['confidence']:.2f}).{home_fam_note}"
        else:
            if fam_action == "JOIN_FAMILY" and top_fam is not None:
                verdict = "NOVEL_JOIN_FAMILY"
                guidance = f"No collisions detected. Mint new invariant in {top_fam['id']} (P={top_fam['prob']:.2f})."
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-dir", type=Path, default=DEFAULT_EXPORT_DIR)
    parser.add_argument("--threads", type=int, default=None)
    args = parser.parse_args()
    eng = CuratorPreflightONNX(export_dir=args.export_dir, threads=args.threads)
    print(f"Booted PyTorch-free ONNX engine ({args.export_dir.name}) in {eng.boot_sec:.2f}s (invs={len(eng.index.inv_ids)}, fams={len(eng.index.fam_ids)})")
    bundle = json.loads((SCRIPT_DIR / "system12_harness" / "phase_b2" / "phase_b2_bundle.json").read_text(encoding="utf-8"))
    lats = []
    for it in bundle["dummy"]["items"]:
        pf = eng.preflight(it["draft_statement"], touched_files=it["touched_files"])
        lats.append(pf["latency_ms"]["total"])
        cols = [(c["inv_id"], c["relation"], round(c["confidence"], 2)) for c in pf["collisions"]]
        print(f"  {it['item_id']}: {pf['verdict']} ({pf['latency_ms']['total']}ms: emb={pf['latency_ms']['embed_hybrid']} fam={pf['latency_ms']['family_router_v2']} spec={pf['latency_ms']['spec_relation_v3']}) cols={cols}")
    print(f"Avg CPU ONNX latency on D1-D6: {sum(lats)/len(lats):.1f} ms/query")
