#!/usr/bin/env python3
"""
Step 2 (Phase C Preview) — Stage 1: Whole-Store Read-Only System-1 v3.1 Scan of `ar-agents-remember`.

100% READ-ONLY on `ar-agents-remember`.
Runs on RX 7900 XTX GPU in ~30-45s across ALL live invariants & live families:
  A. All-Pairs Contradiction & Duplicate/Subsumption Mining using BOTH semantic similarity
     (cos >= 0.80) AND our tiered shared-file overlap gate (sf >= 3 & cos >= 0.55, or sf >= 2 & cos >= 0.65),
     scored symmetrically ((A,B) and (B,A) averaged!) with calibrated `AR-Spec-Relation-v3.1` (T=1.873).
  B. Full Ungrouped -> Live Family scan across all ungrouped live invariants using calibrated
     `AR-Family-Router-v2` (T=2.054 + hybrid retrieval + file overlap).

Outputs `phase_c_audit/phase_c_candidates.json` for Stage-2 parallel System-2 verification!
"""

from __future__ import annotations

import collections
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch

EXP_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model")
MEM_REPO = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember")
OUT_DIR = EXP_DIR / "phase_c_audit"

sys.path.insert(0, str(EXP_DIR))
from curator_preflight_v2 import CuratorPreflightV2, short_paths  # noqa: E402
from train_spec_relation_v3 import LABELS, build_diff_spans  # noqa: E402


def score_pairs_symmetric(
    eng: CuratorPreflightV2,
    pair_indices: list[tuple[int, int]],
    batch_size: int = 32,
) -> np.ndarray:
    """Score (A, B) and (B, A) and symmetrize probabilities: COEX, EQ, A>B, B>A, CON."""
    n = len(pair_indices)
    if n == 0:
        return np.zeros((0, 5), dtype=np.float32)

    fwd_texts = [build_diff_spans(eng.index.inv_stmts[a], eng.index.inv_stmts[b]) for a, b in pair_indices]
    rev_texts = [build_diff_spans(eng.index.inv_stmts[b], eng.index.inv_stmts[a]) for a, b in pair_indices]

    def run_pass(texts: list[tuple[str, str]]) -> np.ndarray:
        chunks = []
        with torch.inference_mode():
            for start in range(0, len(texts), batch_size):
                batch = texts[start : start + batch_size]
                enc = eng.spec_tok(
                    [x[0] for x in batch],
                    [x[1] for x in batch],
                    padding=True,
                    truncation=True,
                    max_length=384,
                    return_tensors="pt",
                ).to(eng.device)
                with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(eng.device == "cuda")):
                    logits = eng.spec_mod(**enc).logits.float()
                probs = torch.softmax(logits / eng.spec_temp, dim=-1).cpu().numpy()
                chunks.append(probs)
        return np.vstack(chunks)

    p_fwd = run_pass(fwd_texts)
    p_rev = run_pass(rev_texts)
    # Swap A_STRONGER (2) <-> B_STRONGER (3) on reverse pass
    p_rev_aligned = p_rev[:, [0, 1, 3, 2, 4]]
    return 0.5 * (p_fwd + p_rev_aligned)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t_all = time.perf_counter()

    eng = CuratorPreflightV2(memory_root=MEM_REPO)
    idx = eng.index
    n_invs = len(idx.inv_ids)
    n_fams = len(idx.fam_ids)
    print(f"Booted System 1 v3.1 on live ar-agents-remember in {eng.boot_sec:.2f}s (invs={n_invs}, fams={n_fams}, new_emb={idx.newly_embedded})", flush=True)

    # =========================================================================
    # SCAN A: All-Pairs Contradiction & Duplicate/Subsumption Candidate Mining
    # =========================================================================
    t0 = time.perf_counter()
    sims = idx.inv_embs @ idx.inv_embs.T

    # Build inverted index file -> list of inv indices for fast shared-file counting
    file_to_invs: dict[str, list[int]] = collections.defaultdict(list)
    for i, iid in enumerate(idx.inv_ids):
        for fp in idx.inv_files.get(iid, set()):
            file_to_invs[fp].append(i)

    shared_counts: dict[tuple[int, int], int] = collections.defaultdict(int)
    for fp, inv_list in file_to_invs.items():
        if len(inv_list) > 120:
            continue  # skip mega-hub files (e.g. pyproject.toml or README) for multi-file pair explosion
        for k1 in range(len(inv_list)):
            a = inv_list[k1]
            for k2 in range(k1 + 1, len(inv_list)):
                b = inv_list[k2]
                pair = (a, b) if a < b else (b, a)
                shared_counts[pair] += 1

    cand_set: set[tuple[int, int]] = set()
    # 1. High semantic similarity pairs (cos >= 0.78)
    ii, jj = np.where(np.triu(sims >= 0.78, k=1))
    for a, b in zip(ii.tolist(), jj.tolist()):
        cand_set.add((a, b))
    # 2. Multi-file co-anchored pairs (catches terse contradictions like INV-Z17EHY <-> INV-DWNKBC!)
    for (a, b), sf in shared_counts.items():
        c = float(sims[a, b])
        if (sf >= 3 and c >= 0.52) or (sf >= 2 and c >= 0.65):
            cand_set.add((a, b))

    cand_pairs = sorted(cand_set)
    print(f"Scan A: mined {len(cand_pairs)} candidate pairs out of {n_invs*(n_invs-1)//2:,} total ({time.perf_counter()-t0:.2f}s)", flush=True)

    t1 = time.perf_counter()
    sym_probs = score_pairs_symmetric(eng, cand_pairs, batch_size=32)
    print(f"Scan A: scored {len(cand_pairs)} pairs symmetrically ({len(cand_pairs)*2} DeBERTa forwards) in {time.perf_counter()-t1:.2f}s", flush=True)

    contra_cands = []
    dup_sub_cands = []
    for (a, b), p in zip(cand_pairs, sym_probs.tolist()):
        p_coex, p_eq, p_ab, p_ba, p_con = p
        p_act = 1.0 - p_coex
        pred_i = int(np.argmax(p))
        cos_v = float(sims[a, b])
        sf_files = sorted(idx.inv_files.get(idx.inv_ids[a], set()) & idx.inv_files.get(idx.inv_ids[b], set()))
        sf = len(sf_files)
        rec = {
            "inv_a": idx.inv_ids[a],
            "inv_b": idx.inv_ids[b],
            "fams_a": idx.inv_fams[a],
            "fams_b": idx.inv_fams[b],
            "pred_label": LABELS[pred_i],
            "p_action": round(p_act, 4),
            "probs": {LABELS[k]: round(p[k], 4) for k in range(5)},
            "cosine": round(cos_v, 4),
            "shared_files_count": sf,
            "shared_files": sf_files[:6],
            "statement_a": idx.inv_stmts[a],
            "statement_b": idx.inv_stmts[b],
        }
        # Contradiction bucket: CONTRADICTS leads non-COEXISTS and p_con >= 0.30 & p_act >= 0.55
        if p_con >= 0.30 and p_act >= 0.55 and p_con >= max(p_eq, p_ab, p_ba):
            rec["rank_score"] = round(p_con * (cos_v + 0.14 * min(sf, 4)), 4)
            contra_cands.append(rec)
        # Duplicate / Subsumption bucket: EQ or A>B or B>A leads and p_act >= 0.62 & cos >= 0.78
        elif max(p_eq, p_ab, p_ba) >= p_con and p_act >= 0.62 and cos_v >= 0.78:
            rec["rank_score"] = round((p_eq + p_ab + p_ba) * (cos_v + 0.08 * min(sf, 4)), 4)
            dup_sub_cands.append(rec)

    contra_cands.sort(key=lambda x: -x["rank_score"])
    dup_sub_cands.sort(key=lambda x: -x["rank_score"])
    print(f"Scan A totals: {len(contra_cands)} contradiction candidates, {len(dup_sub_cands)} duplicate/subsumption candidates", flush=True)

    # =========================================================================
    # SCAN B: All Ungrouped Live Invariants -> AR-Family-Router-v2
    # =========================================================================
    t2 = time.perf_counter()
    ungrouped_idxs = [i for i in range(n_invs) if not idx.inv_fams[i]]
    ungrouped_hits = []
    for i in ungrouped_idxs:
        iid = idx.inv_ids[i]
        stmt = idx.inv_stmts[i]
        t_files = sorted(idx.inv_files.get(iid, set()))
        # Fast Stage-1 + Family-Router-v2 only (skip DeBERTa for Scan B speed!)
        q_emb = idx.inv_embs[i]
        fam_sims = idx.fam_embs @ q_emb
        fam_cands: list[int] = list(np.argsort(-fam_sims)[:8].tolist())
        fam_seen = set(fam_cands)
        t_set = set(t_files)
        t_dirs = {"/".join(p.split("/")[:-1]) for p in t_set if "/" in p}
        if t_set:
            scored_f = []
            for j, fid in enumerate(idx.fam_ids):
                if j in fam_seen:
                    continue
                ff = eng._family_files(fid, {iid})
                exact = len(t_set & ff)
                dir_ov = len(t_dirs & {"/".join(p.split("/")[:-1]) for p in ff if "/" in p})
                if exact > 0 or dir_ov > 0:
                    scored_f.append((exact * 3.0 + dir_ov * 0.5 + float(fam_sims[j]), j))
            scored_f.sort(key=lambda x: -x[0])
            for _sc, j in scored_f[:5]:
                fam_seen.add(j)
                fam_cands.append(j)

        inv_ctx = f"Invariant: {stmt}\nFiles: {short_paths(t_set)}" if t_set else stmt
        fam_pairs = []
        for j in fam_cands:
            fid = idx.fam_ids[j]
            if t_set:
                ff = eng._family_files(fid, {iid})
                shared = t_set & ff
                f_ctx = f"{idx.fam_texts[j]}\nShared files ({len(shared)}): {short_paths(shared)} | Family files: {short_paths(ff)}"
            else:
                f_ctx = idx.fam_texts[j]
            fam_pairs.append((inv_ctx, f_ctx))

        with torch.inference_mode():
            enc = eng.fam_tok(
                [a for a, _ in fam_pairs],
                [b for _, b in fam_pairs],
                padding=True, truncation=True, max_length=320, return_tensors="pt",
            ).to(eng.device)
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(eng.device == "cuda")):
                f_logits = eng.fam_mod(**enc).logits.float().squeeze(-1)
            f_probs = torch.sigmoid(f_logits / eng.fam_temp).cpu().numpy().tolist()

        ranked = sorted(
            [
                {
                    "family_id": idx.fam_ids[j],
                    "family_title": idx.fam_titles[j],
                    "prob": round(float(p), 4),
                    "cosine": round(float(fam_sims[j]), 4),
                    "shared_files": len(t_set & eng._family_files(idx.fam_ids[j], {iid})) if t_set else 0,
                }
                for j, p in zip(fam_cands, f_probs)
            ],
            key=lambda x: -x["prob"],
        )
        top = ranked[0]
        if top["prob"] >= 0.75:
            ungrouped_hits.append({
                "inv_id": iid,
                "statement": stmt,
                "files": t_files[:6],
                "recommended_family_id": top["family_id"],
                "recommended_family_title": top["family_title"],
                "prob": top["prob"],
                "cosine": top["cosine"],
                "shared_files": top["shared_files"],
                "runner_up": ranked[1] if len(ranked) > 1 else None,
            })

    ungrouped_hits.sort(key=lambda x: -(x["prob"] + 0.02 * min(x["shared_files"], 5)))
    n_p90 = sum(1 for x in ungrouped_hits if x["prob"] >= 0.90)
    print(f"Scan B: scanned {len(ungrouped_idxs)} ungrouped invariants in {time.perf_counter()-t2:.2f}s -> {len(ungrouped_hits)} hits >=0.75 ({n_p90} hits >=0.90)", flush=True)

    # Pick diverse Top-40 ungrouped placements (cap 4 per target family so System 2 audits broad coverage!)
    fam_cap: dict[str, int] = collections.defaultdict(int)
    top40_ungrouped = []
    for x in ungrouped_hits:
        if x["prob"] < 0.85:
            break
        fid = x["recommended_family_id"]
        if fam_cap[fid] >= 4:
            continue
        fam_cap[fid] += 1
        top40_ungrouped.append(x)
        if len(top40_ungrouped) >= 40:
            break

    # Print quick top-10 preview of each bucket
    print("\n--- TOP 10 CONTRADICTION CANDIDATES ---")
    for c in contra_cands[:10]:
        print(f"  {c['inv_a']} <-> {c['inv_b']} | CON={c['probs']['CONTRADICTS']:.2f} cos={c['cosine']:.2f} sf={c['shared_files_count']} score={c['rank_score']:.2f}")
    print("\n--- TOP 10 DUPLICATE / SUBSUMPTION CANDIDATES ---")
    for c in dup_sub_cands[:10]:
        print(f"  {c['inv_a']} <-> {c['inv_b']} | {c['pred_label']} P_act={c['p_action']:.2f} cos={c['cosine']:.2f} sf={c['shared_files_count']}")
    print("\n--- TOP 10 UNGROUPED -> LIVE FAMILY CANDIDATES ---")
    for u in top40_ungrouped[:10]:
        print(f"  {u['inv_id']} -> {u['recommended_family_id']} (P={u['prob']:.3f}, sf={u['shared_files']}) {u['recommended_family_title'][:60]}")

    payload = {
        "stats": {
            "live_invariants": n_invs,
            "live_families": n_fams,
            "ungrouped_invariants": len(ungrouped_idxs),
            "total_possible_pairs": n_invs * (n_invs - 1) // 2,
            "candidate_pairs_scored": len(cand_pairs),
            "contradiction_candidates_total": len(contra_cands),
            "dup_sub_candidates_total": len(dup_sub_cands),
            "ungrouped_hits_ge_075": len(ungrouped_hits),
            "ungrouped_hits_ge_090": n_p90,
            "total_scan_sec": round(time.perf_counter() - t_all, 2),
        },
        "top40_contradictions": contra_cands[:40],
        "top40_duplicates_subsumptions": dup_sub_cands[:40],
        "top40_ungrouped_placements": top40_ungrouped,
        "all_ungrouped_ge_090_count": n_p90,
    }
    out_path = OUT_DIR / "phase_c_candidates.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved {out_path} in {time.perf_counter()-t_all:.1f}s total!", flush=True)


if __name__ == "__main__":
    main()
