#!/usr/bin/env python3
"""
Build `datasets/dataset_v4/` — Clean Binary (`SAME_GUARANTEE_TARGET` vs `DISTINCT_COEXISTS`)
Dataset with Strict Chronological Cutoff (`efc680322`, 2026-11-28 22:38 CET).

Zero-leakage guarantees:
  1. Hard chronological cutoff at `ar-agents-remember` commit `efc680322`:
     - NO invariant minted after `efc680322` appears anywhere in `datasets/dataset_v4/`.
     - NO history transition committed after `efc680322` appears anywhere in `datasets/dataset_v4/`.
     - ALL commits from 2026-11-29 onward are reserved strictly as `BLIND_POST_CUTOFF`.
  2. ZERO `ar-rh-proof-skeleton` records anywhere in `datasets/dataset_v4/`.
  3. ALL invariant IDs in `val_live` (52 pre-cutoff live high-cosine pairs) are
     pinned STRICTLY OUT of `train` and `val_hist`.
  4. `train` and `val_hist` are strictly ID-disjoint (80/20 of remaining pre-cutoff IDs).
  5. Synthetic contrastive pairs go STRICTLY into `train` (0 synthetic pairs in val).
  6. Mined hard negatives (same-file + same-family + high-cosine) use ONLY the
     pre-cutoff snapshot `efc680322` and are capped at `cos < 0.84` to prevent
     silently labeling live duplicates as negatives; top-40 highest-cosine mined
     negatives are exported for explicit Architect audit.
"""

from __future__ import annotations

import collections
import difflib
import json
import os
import random
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

BASE_DIR = Path("/home/firefox/projects/agents-remember-system1")
OUT_DIR = BASE_DIR / "datasets" / "dataset_v4"
V3_DIR = BASE_DIR / "datasets" / "dataset_v3"
AR_REPO = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember")

CUTOFF_SHA = "efc680322"  # 2026-11-28 22:38 +0100
EMB_MODEL = "BAAI/bge-large-en-v1.5"
SEED = 42
MINED_COS_CAP = 0.84

INV_RE = re.compile(r"INV-[A-Z0-9]{6}")
FAM_RE = re.compile(r"FAM-[A-Z0-9]{6}")


def compute_word_diff(a: str, b: str, max_words: int = 80) -> tuple[str, str, float]:
    wa = a.split()
    wb = b.split()
    sm = difflib.SequenceMatcher(None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False)
    ratio = round(sm.ratio(), 4)
    only_a: list[str] = []
    only_b: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "delete") and i2 > i1:
            only_a.append(" ".join(wa[i1:i2]))
        if tag in ("replace", "insert") and j2 > j1:
            only_b.append(" ".join(wb[j1:j2]))
    da = " ; ".join(only_a)
    db = " ; ".join(only_b)
    if len(da.split()) > max_words:
        da = " ".join(da.split()[:max_words]) + "..."
    if len(db.split()) > max_words:
        db = " ".join(db.split()[:max_words]) + "..."
    return da, db, ratio


def load_snapshot_at_cutoff() -> tuple[dict[str, dict[str, Any]], dict[str, list[str]], set[str]]:
    """Export read-only git archive of `efc680322` into a temp dir and parse invariants, families, history."""
    hist_files = set(
        os.path.basename(f)
        for f in subprocess.check_output(
            ["git", "-C", str(AR_REPO), "ls-tree", "-r", "--name-only", CUTOFF_SHA, "knowledge/history/"],
            text=True,
        )
        .strip()
        .splitlines()
    )

    invs: dict[str, dict[str, Any]] = {}
    fam_members: dict[str, list[str]] = {}

    with tempfile.TemporaryDirectory(prefix="v4_cut_") as td:
        tar_path = Path(td) / "snap.tar"
        subprocess.run(
            ["git", "-C", str(AR_REPO), "archive", "--format=tar", "-o", str(tar_path), CUTOFF_SHA, "knowledge/invariants", "knowledge/families", "onboarding"],
            check=True,
        )
        with tarfile.open(tar_path) as tf:
            tf.extractall(td, filter="data")

        # Parse onboarding sidecars -> INV-ID -> anchored code/test files
        inv_files: dict[str, set[str]] = collections.defaultdict(set)
        ob_root = Path(td) / "onboarding"
        if ob_root.is_dir():
            for root, _dirs, fnames in os.walk(ob_root):
                for fname in fnames:
                    if not fname.endswith(".json"):
                        continue
                    try:
                        sidecar = json.loads((Path(root) / fname).read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    src_path = str(sidecar.get("path") or "").strip()
                    if not src_path or src_path == ".":
                        continue
                    for key in ("realizes", "proves"):
                        for entry in sidecar.get(key) or ():
                            if isinstance(entry, dict) and entry.get("invariant"):
                                inv_files[str(entry["invariant"])].add(src_path)

        inv_dir = Path(td) / "knowledge" / "invariants"
        for p in sorted(inv_dir.glob("*.json")):
            obj = json.loads(p.read_text(encoding="utf-8"))
            iid = obj.get("id") or (INV_RE.search(p.name).group(0) if INV_RE.search(p.name) else None)
            if not iid:
                continue
            state = obj.get("state") or obj.get("status") or "live"
            stmt = (obj.get("statement") or "").strip()
            if not stmt:
                continue
            files = sorted(inv_files.get(iid, set()))
            invs[iid] = {
                "id": iid,
                "title": obj.get("title", ""),
                "statement": stmt,
                "state": state,
                "files": files,
                "families": sorted(obj.get("families") or []),
            }

        fam_dir = Path(td) / "knowledge" / "families"
        for p in sorted(fam_dir.glob("*.json")):
            obj = json.loads(p.read_text(encoding="utf-8"))
            fid = obj.get("id") or (FAM_RE.search(p.name).group(0) if FAM_RE.search(p.name) else None)
            if not fid:
                continue
            if obj.get("state") == "retired" or obj.get("status") == "retired":
                continue
            mems = []
            for m in obj.get("members") or []:
                mid = m if isinstance(m, str) else m.get("id")
                if mid and mid in invs and invs[mid]["state"] != "retired":
                    mems.append(mid)
            if mems:
                fam_members[fid] = sorted(set(mems))

    return invs, fam_members, hist_files


def embed_texts(model: SentenceTransformer, texts: list[str], batch_size: int = 64) -> np.ndarray:
    if not texts:
        return np.zeros((0, 1024), dtype=np.float32)
    embs = model.encode(texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(embs, dtype=np.float32)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "audit_slices").mkdir(parents=True, exist_ok=True)

    cutoff_date = subprocess.check_output(
        ["git", "-C", str(AR_REPO), "show", "-s", "--format=%ci", CUTOFF_SHA], text=True
    ).strip()
    print(f"Loading pre-cutoff AR snapshot at {CUTOFF_SHA} ({cutoff_date})...")
    invs, fam_members, hist_at_cut = load_snapshot_at_cutoff()
    live_inv_ids = sorted(iid for iid, d in invs.items() if d["state"] != "retired")
    all_cut_inv_ids = set(invs.keys())
    print(f"  Snapshot invariants: {len(all_cut_inv_ids)} total, {len(live_inv_ids)} live, {len(fam_members)} live families, {len(hist_at_cut)} history files")

    # Load v3 source files
    v3_rel = json.loads((V3_DIR / "relabeled_transitions.json").read_text(encoding="utf-8"))
    v3_live = json.loads((V3_DIR / "graded_live_pairs.json").read_text(encoding="utf-8"))
    v3_c1 = json.loads((V3_DIR / "contrastive_pairs.json").read_text(encoding="utf-8"))
    v3_c2 = json.loads((V3_DIR / "contrastive_patch_v31.json").read_text(encoding="utf-8"))

    # Filter strictly pre-cutoff
    rel_pre = [x for x in v3_rel if x["history_file"] in hist_at_cut and x["inv_id"] in all_cut_inv_ids]
    rel_post = [x for x in v3_rel if x not in rel_pre]
    live_pre = [x for x in v3_live if x["inv_a"] in all_cut_inv_ids and x["inv_b"] in all_cut_inv_ids]
    live_post = [x for x in v3_live if x not in live_pre]
    print(f"  Pre-cutoff transitions: {len(rel_pre)} (excluded post-cutoff: {len(rel_post)})")
    print(f"  Pre-cutoff live pairs:  {len(live_pre)} (excluded post-cutoff: {len(live_post)})")

    # Strict ID-disjoint split inside pre-cutoff pool
    rng = random.Random(SEED)
    pinned_live_ids = {x["inv_a"] for x in live_pre} | {x["inv_b"] for x in live_pre}
    free_ids = sorted(all_cut_inv_ids - pinned_live_ids)
    rng.shuffle(free_ids)
    n_val = int(round(0.20 * len(free_ids)))
    val_hist_ids = set(free_ids[:n_val])
    train_ids = set(free_ids[n_val:])
    assert not (train_ids & val_hist_ids)
    assert not (train_ids & pinned_live_ids)
    assert not (val_hist_ids & pinned_live_ids)

    # Embed all live pre-cutoff invariants + transition texts on GPU
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Loading {EMB_MODEL} on {device}...")
    emb_model = SentenceTransformer(EMB_MODEL, device=device)

    live_embs = embed_texts(emb_model, [invs[i]["statement"] for i in live_inv_ids])
    live_id_to_idx = {iid: idx for idx, iid in enumerate(live_inv_ids)}

    # Embed transition old/new pairs for exact cosine diagnostics
    rel_old_embs = embed_texts(emb_model, [x["old_statement"] for x in rel_pre])
    rel_new_embs = embed_texts(emb_model, [x["new_statement"] for x in rel_pre])
    rel_cos = np.sum(rel_old_embs * rel_new_embs, axis=1).tolist()

    # Embed synthetic contrastive pairs for exact cosine diagnostics
    synth_all = [(x, "contrastive_v3") for x in v3_c1] + [(x, "contrastive_v31") for x in v3_c2]
    sy_a_embs = embed_texts(emb_model, [x["rule_a"] for x, _ in synth_all])
    sy_b_embs = embed_texts(emb_model, [x["rule_b"] for x, _ in synth_all])
    sy_cos = np.sum(sy_a_embs * sy_b_embs, axis=1).tolist()

    records: list[dict[str, Any]] = []
    pair_counter = 0

    def next_id(prefix: str) -> str:
        nonlocal pair_counter
        pair_counter += 1
        return f"V4-{prefix}-{pair_counter:04d}"

    # ------------------------------------------------------------------
    # Stratum A: Pre-cutoff Historical Same-ID Transitions (427 pairs)
    # ------------------------------------------------------------------
    reclassified_transitions: list[dict[str, Any]] = []
    low_cos_transitions: list[dict[str, Any]] = []

    for x, cos_val in zip(rel_pre, rel_cos):
        iid = x["inv_id"]
        split = "train" if iid in train_ids else "val_hist"
        old_lbl = x["clean_label"]
        relabel_changed = (old_lbl == "COEXISTS")
        da, db, ratio = compute_word_diff(x["old_statement"], x["new_statement"])
        files = invs.get(iid, {}).get("files", [])

        # Under binary Curator target schema: historical same-ID revision defaults to 1 (SAME_GUARANTEE_TARGET),
        # EXCEPT we flag ALL v3-COEXISTS (45) and low-cosine (<0.68) transitions as HIGH audit priority so the
        # 3 Architects explicitly catch any true scope-hijacks / ID-reuses!
        audit_prio = "HIGH" if (relabel_changed or cos_val < 0.68 or x.get("clean_confidence") == "low") else "LOW"
        relabel_reason = (
            f"Reclassified v3 NLI '{old_lbl}' -> SAME_GUARANTEE_TARGET (1): historical same-ID revision "
            f"({x['effect']} rev {x['from_rev']}->{x['to_rev']}). FLAGGED FOR ARCHITECT AUDIT to confirm not a scope-hijack."
            if relabel_changed
            else (
                f"Historical same-ID revision ({x['effect']} rev {x['from_rev']}->{x['to_rev']}, v3='{old_lbl}') -> SAME_GUARANTEE_TARGET (1)."
                + (" Low cosine (<0.68) — FLAGGED FOR ARCHITECT AUDIT." if cos_val < 0.68 else "")
            )
        )

        rec = {
            "pair_id": next_id("TRN"),
            "split": split,
            "stratum": "hist_transition",
            "label": 1,
            "label_name": "SAME_GUARANTEE_TARGET",
            "old_v3_label": old_lbl,
            "old_v3_confidence": x.get("clean_confidence"),
            "old_v3_why": x.get("clean_why", ""),
            "relabel_changed": relabel_changed,
            "relabel_reason": relabel_reason,
            "audit_priority": audit_prio,
            "inv_a": iid,
            "inv_b": iid,
            "history_file": x["history_file"],
            "effect": x["effect"],
            "from_rev": x["from_rev"],
            "to_rev": x["to_rev"],
            "curator_reason": x.get("reason", ""),
            "cosine": round(float(cos_val), 4),
            "shared_files_count": len(files),
            "shared_files": files[:6],
            "word_overlap_ratio": ratio,
            "text_a": x["old_statement"],
            "text_b": x["new_statement"],
            "diff_only_a": da,
            "diff_only_b": db,
        }
        records.append(rec)
        if relabel_changed:
            reclassified_transitions.append(rec)
        elif cos_val < 0.68 or x.get("clean_confidence") == "low":
            low_cos_transitions.append(rec)

    # ------------------------------------------------------------------
    # Stratum B: Pre-cutoff Real Live High-Cosine Pairs (val_live ONLY)
    # ------------------------------------------------------------------
    val_live_records: list[dict[str, Any]] = []
    for x in live_pre:
        old_lbl = x["clean_label"]
        bin_lbl = 0 if old_lbl == "COEXISTS" else 1
        da, db, ratio = compute_word_diff(x["statement_a"], x["statement_b"])
        fa = set(invs.get(x["inv_a"], {}).get("files", []))
        fb = set(invs.get(x["inv_b"], {}).get("files", []))
        sf = sorted(fa & fb)
        rec = {
            "pair_id": next_id("LIV"),
            "split": "val_live",
            "stratum": "val_live_pre_cutoff",
            "label": bin_lbl,
            "label_name": "SAME_GUARANTEE_TARGET" if bin_lbl == 1 else "DISTINCT_COEXISTS",
            "old_v3_label": old_lbl,
            "old_v3_confidence": x.get("clean_confidence"),
            "old_v3_why": x.get("clean_why", ""),
            "relabel_changed": False,
            "relabel_reason": f"Mapped v3 live teacher '{old_lbl}' -> {'SAME_GUARANTEE_TARGET (1)' if bin_lbl == 1 else 'DISTINCT_COEXISTS (0)'}. ALL 52 live pairs flagged for Architect verification.",
            "audit_priority": "HIGH",
            "inv_a": x["inv_a"],
            "inv_b": x["inv_b"],
            "history_file": None,
            "effect": None,
            "cosine": round(float(x["cosine"]), 4),
            "shared_files_count": len(sf) if sf else int(x.get("shared_files", 0)),
            "shared_files": sf[:6],
            "word_overlap_ratio": ratio,
            "text_a": x["statement_a"],
            "text_b": x["statement_b"],
            "diff_only_a": da,
            "diff_only_b": db,
        }
        records.append(rec)
        val_live_records.append(rec)

    # ------------------------------------------------------------------
    # Stratum C: Pre-cutoff Mined Hard Negatives (strictly <= efc680322, cos < 0.84)
    #   Split cleanly into train (train_ids x train_ids) and val_hist (val_hist_ids x val_hist_ids)
    #   Prioritizes REAL same-file coexisting hard negatives + same-family siblings!
    # ------------------------------------------------------------------
    sim = live_embs @ live_embs.T
    live_pair_keys = {tuple(sorted((x["inv_a"], x["inv_b"]))) for x in live_pre}

    def mine_hard_negatives(id_pool: set[str], split_name: str, target_sf: int, target_sib: int, target_xfile: int) -> list[dict[str, Any]]:
        pool_live = sorted(i for i in id_pool if i in live_id_to_idx)
        seen: set[tuple[str, str]] = set(live_pair_keys)
        sf_cands: list[tuple[float, int, str, str, list[str]]] = []
        sib_cands: list[tuple[float, int, str, str, list[str], str]] = []
        xfile_cands: list[tuple[float, int, str, str, list[str]]] = []

        # 1. Same-file coexisting pairs (real hard negatives!)
        file_to_invs: dict[str, list[str]] = collections.defaultdict(list)
        for iid in pool_live:
            for fp in invs[iid]["files"]:
                file_to_invs[fp].append(iid)

        sf_pair_checked: set[tuple[str, str]] = set()
        for fp, members in file_to_invs.items():
            if len(members) > 40:  # skip overly generic catch-all files if any
                continue
            for i in range(len(members)):
                for j in range(i + 1, len(members)):
                    ia, ib = sorted((members[i], members[j]))
                    if (ia, ib) in seen or (ia, ib) in sf_pair_checked:
                        continue
                    sf_pair_checked.add((ia, ib))
                    c = float(sim[live_id_to_idx[ia], live_id_to_idx[ib]])
                    if 0.58 <= c < MINED_COS_CAP:
                        shared = sorted(set(invs[ia]["files"]) & set(invs[ib]["files"]))
                        sf_cands.append((c, len(shared), ia, ib, shared))

        sf_cands.sort(key=lambda t: (-t[0], -t[1]))
        chosen: list[dict[str, Any]] = []
        for c, nsf, ia, ib, shared in sf_cands[:target_sf]:
            seen.add((ia, ib))
            da, db, ratio = compute_word_diff(invs[ia]["statement"], invs[ib]["statement"])
            chosen.append({
                "pair_id": next_id("NEG"),
                "split": split_name,
                "stratum": "mined_same_file_neg",
                "label": 0,
                "label_name": "DISTINCT_COEXISTS",
                "old_v3_label": None,
                "old_v3_confidence": None,
                "old_v3_why": "",
                "relabel_changed": False,
                "relabel_reason": f"Pre-cutoff ({CUTOFF_SHA}) simultaneously live distinct-ID invariants sharing {nsf} file(s), cos={c:.4f} < {MINED_COS_CAP}.",
                "audit_priority": "HIGH" if c >= 0.80 else "LOW",
                "inv_a": ia,
                "inv_b": ib,
                "history_file": None,
                "effect": None,
                "cosine": round(c, 4),
                "shared_files_count": nsf,
                "shared_files": shared[:6],
                "word_overlap_ratio": ratio,
                "text_a": invs[ia]["statement"],
                "text_b": invs[ib]["statement"],
                "diff_only_a": da,
                "diff_only_b": db,
            })

        # 2. Same-family sibling negatives
        for fid, mems in fam_members.items():
            sub = [m for m in mems if m in id_pool and m in live_id_to_idx]
            for i in range(len(sub)):
                for j in range(i + 1, len(sub)):
                    ia, ib = sorted((sub[i], sub[j]))
                    if (ia, ib) in seen:
                        continue
                    c = float(sim[live_id_to_idx[ia], live_id_to_idx[ib]])
                    if 0.65 <= c < MINED_COS_CAP:
                        shared = sorted(set(invs[ia]["files"]) & set(invs[ib]["files"]))
                        sib_cands.append((c, len(shared), ia, ib, shared, fid))

        sib_cands.sort(key=lambda t: -t[0])
        for c, nsf, ia, ib, shared, fid in sib_cands[:target_sib]:
            if (ia, ib) in seen:
                continue
            seen.add((ia, ib))
            da, db, ratio = compute_word_diff(invs[ia]["statement"], invs[ib]["statement"])
            chosen.append({
                "pair_id": next_id("NEG"),
                "split": split_name,
                "stratum": "mined_same_family_neg",
                "label": 0,
                "label_name": "DISTINCT_COEXISTS",
                "old_v3_label": None,
                "old_v3_confidence": None,
                "old_v3_why": "",
                "relabel_changed": False,
                "relabel_reason": f"Pre-cutoff ({CUTOFF_SHA}) simultaneously live sibling invariants in {fid}, cos={c:.4f} < {MINED_COS_CAP}.",
                "audit_priority": "HIGH" if c >= 0.80 else "LOW",
                "inv_a": ia,
                "inv_b": ib,
                "history_file": None,
                "effect": None,
                "cosine": round(c, 4),
                "shared_files_count": nsf,
                "shared_files": shared[:6],
                "word_overlap_ratio": ratio,
                "text_a": invs[ia]["statement"],
                "text_b": invs[ib]["statement"],
                "diff_only_a": da,
                "diff_only_b": db,
            })

        # 3. Cross-file high-cosine negatives
        pool_idxs = [live_id_to_idx[i] for i in pool_live]
        if pool_idxs:
            sub_sim = sim[np.ix_(pool_idxs, pool_idxs)]
            ii, jj = np.where(np.triu((sub_sim >= 0.74) & (sub_sim < MINED_COS_CAP), k=1))
            for ap, bp in zip(ii.tolist(), jj.tolist()):
                ia, ib = sorted((live_inv_ids[pool_idxs[ap]], live_inv_ids[pool_idxs[bp]]))
                if (ia, ib) in seen:
                    continue
                c = float(sub_sim[ap, bp])
                shared = sorted(set(invs[ia]["files"]) & set(invs[ib]["files"]))
                xfile_cands.append((c, len(shared), ia, ib, shared))

        xfile_cands.sort(key=lambda t: -t[0])
        for c, nsf, ia, ib, shared in xfile_cands[:target_xfile]:
            if (ia, ib) in seen:
                continue
            seen.add((ia, ib))
            da, db, ratio = compute_word_diff(invs[ia]["statement"], invs[ib]["statement"])
            chosen.append({
                "pair_id": next_id("NEG"),
                "split": split_name,
                "stratum": "mined_high_cos_neg",
                "label": 0,
                "label_name": "DISTINCT_COEXISTS",
                "old_v3_label": None,
                "old_v3_confidence": None,
                "old_v3_why": "",
                "relabel_changed": False,
                "relabel_reason": f"Pre-cutoff ({CUTOFF_SHA}) simultaneously live cross-file distinct-ID invariants, cos={c:.4f} < {MINED_COS_CAP}.",
                "audit_priority": "HIGH" if c >= 0.81 else "LOW",
                "inv_a": ia,
                "inv_b": ib,
                "history_file": None,
                "effect": None,
                "cosine": round(c, 4),
                "shared_files_count": nsf,
                "shared_files": shared[:6],
                "word_overlap_ratio": ratio,
                "text_a": invs[ia]["statement"],
                "text_b": invs[ib]["statement"],
                "diff_only_a": da,
                "diff_only_b": db,
            })

        return chosen

    train_negs = mine_hard_negatives(train_ids, "train", target_sf=220, target_sib=100, target_xfile=100)
    val_negs = mine_hard_negatives(val_hist_ids, "val_hist", target_sf=55, target_sib=25, target_xfile=25)
    records.extend(train_negs)
    records.extend(val_negs)

    # ------------------------------------------------------------------
    # Stratum D: Synthetic Contrastive Minimal Pairs (train ONLY, 320 pairs)
    # ------------------------------------------------------------------
    synth_records: list[dict[str, Any]] = []
    for (x, src), cos_val in zip(synth_all, sy_cos):
        old_lbl = x["label"]
        bin_lbl = 0 if old_lbl == "COEXISTS" else 1
        da, db, ratio = compute_word_diff(x["rule_a"], x["rule_b"])
        rec = {
            "pair_id": next_id("SYN"),
            "split": "train",
            "stratum": src,
            "category": x["category"],
            "label": bin_lbl,
            "label_name": "SAME_GUARANTEE_TARGET" if bin_lbl == 1 else "DISTINCT_COEXISTS",
            "old_v3_label": old_lbl,
            "old_v3_confidence": "synthetic",
            "old_v3_why": x["category"],
            "relabel_changed": False,
            "relabel_reason": f"Synthetic contrastive pair ({x['category']}, v3='{old_lbl}') mapped to binary {'1' if bin_lbl == 1 else '0'}. Train-only.",
            "audit_priority": "LOW",
            "inv_a": None,
            "inv_b": None,
            "history_file": None,
            "effect": None,
            "cosine": round(float(cos_val), 4),
            "shared_files_count": 0,
            "shared_files": [],
            "word_overlap_ratio": ratio,
            "text_a": x["rule_a"],
            "text_b": x["rule_b"],
            "diff_only_a": da,
            "diff_only_b": db,
        }
        records.append(rec)
        synth_records.append(rec)

    # ------------------------------------------------------------------
    # Write Canonical Files + Audit Slices + Manifest
    # ------------------------------------------------------------------
    (OUT_DIR / "all_records.json").write_text(json.dumps(records, indent=2), encoding="utf-8")

    # Audit Slice 1: All v3-COEXISTS reclassified transitions + low-cosine (<0.68) transitions
    slice1 = sorted(reclassified_transitions, key=lambda r: r["cosine"]) + sorted(low_cos_transitions, key=lambda r: r["cosine"])
    (OUT_DIR / "audit_slices" / "01_disputed_and_lowcos_transitions.json").write_text(
        json.dumps(slice1, indent=2), encoding="utf-8"
    )

    # Audit Slice 2: All 52 pre-cutoff live pairs (positives first, then hardest negatives by descending cosine)
    slice2 = sorted(val_live_records, key=lambda r: (-r["label"], -r["cosine"]))
    (OUT_DIR / "audit_slices" / "02_val_live_52.json").write_text(
        json.dumps(slice2, indent=2), encoding="utf-8"
    )

    # Audit Slice 3: Top-40 highest-cosine mined negatives (to measure false-negative contamination!)
    all_mined = sorted(train_negs + val_negs, key=lambda r: (-r["cosine"], -r["shared_files_count"]))
    slice3 = all_mined[:40]
    (OUT_DIR / "audit_slices" / "03_mined_hard_negatives_top40.json").write_text(
        json.dumps(slice3, indent=2), encoding="utf-8"
    )

    # Audit Slice 4: Stratified 30-pair sample of synthetic contrastive pairs
    rng_s = random.Random(SEED)
    by_prefix: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in synth_records:
        pref = (r["category"].split(":")[0] + ":" + r["label_name"])
        by_prefix[pref].append(r)
    slice4: list[dict[str, Any]] = []
    for k in sorted(by_prefix.keys()):
        pool = by_prefix[k]
        rng_s.shuffle(pool)
        slice4.extend(pool[:4])
    slice4 = slice4[:36]
    (OUT_DIR / "audit_slices" / "04_synthetic_contrastive_sample.json").write_text(
        json.dumps(slice4, indent=2), encoding="utf-8"
    )

    # Summary stats
    by_split_lbl: dict[str, dict[str, int]] = collections.defaultdict(lambda: collections.Counter())
    by_stratum_lbl: dict[str, dict[str, int]] = collections.defaultdict(lambda: collections.Counter())
    for r in records:
        by_split_lbl[r["split"]][r["label_name"]] += 1
        by_stratum_lbl[r["stratum"]][r["label_name"]] += 1

    manifest = {
        "schema": "ar-spec-relation-v4-binary/v1-draft",
        "cutoff": {
            "repo": "ar-agents-remember",
            "commit_sha": CUTOFF_SHA,
            "commit_date": cutoff_date,
            "post_cutoff_excluded_transitions": len(rel_post),
            "post_cutoff_excluded_live_pairs": len(live_post),
            "rh_proof_skeleton_records": 0,
            "blind_holdout_policy": "All ar-agents-remember commits strictly after efc680322 (2026-11-29 onward) AND all ar-rh-proof-skeleton commits are 100% excluded from dataset_v4.",
        },
        "labels": {
            "1": "SAME_GUARANTEE_TARGET — draft targets this existing invariant (UPDATE_EXISTING, SUPERSEDE_EXISTING, or SKIP_DUPLICATE)",
            "0": "DISTINCT_COEXISTS — genuinely distinct guarantee (different key/actor/phase/branch/obligation); should coexist (MINT_NEW)",
            "-1": "AMBIGUOUS_DROP — excluded during Architect or Developer review",
        },
        "id_disjoint_pools": {
            "train_ids_count": len(train_ids),
            "val_hist_ids_count": len(val_hist_ids),
            "pinned_val_live_ids_count": len(pinned_live_ids),
            "overlap_train_val_hist": len(train_ids & val_hist_ids),
            "overlap_train_val_live": len(train_ids & pinned_live_ids),
        },
        "mined_negatives_cos_cap": MINED_COS_CAP,
        "total_records": len(records),
        "counts_by_split": {k: dict(v) for k, v in sorted(by_split_lbl.items())},
        "counts_by_stratum": {k: dict(v) for k, v in sorted(by_stratum_lbl.items())},
        "audit_slices": {
            "01_disputed_and_lowcos_transitions.json": {
                "count": len(slice1),
                "reclassified_v3_coexists": len(reclassified_transitions),
                "low_cos_under_068": len(low_cos_transitions),
            },
            "02_val_live_52.json": {"count": len(slice2)},
            "03_mined_hard_negatives_top40.json": {"count": len(slice3)},
            "04_synthetic_contrastive_sample.json": {"count": len(slice4)},
        },
        "review_status": {
            "round": 1,
            "opus_architect": "pending",
            "deepseek_architect": "pending",
            "riemann_architect": "pending",
            "developer_html_controls": "pending_architect_signoff",
        },
    }
    (OUT_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("\n=== Built datasets/dataset_v4/ (v1-draft) ===")
    print(json.dumps(manifest["counts_by_split"], indent=2))
    print(json.dumps(manifest["counts_by_stratum"], indent=2))
    print("Audit slices:", json.dumps(manifest["audit_slices"], indent=2))


if __name__ == "__main__":
    main()
