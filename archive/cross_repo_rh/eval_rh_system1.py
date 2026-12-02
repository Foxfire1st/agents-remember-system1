#!/usr/bin/env python3
"""
Cross-Repo Zero-Shot Generalization Benchmark on `ar-rh-proof-skeleton`
(100% UNSEEN DOMAIN: Lean 4 extractor, RH 8-stage proof skeleton, VitePress site,
Concept Cards, SVG gates — ZERO overlap with any training data!).

Read-only on `ar-rh-proof-skeleton`. Runs 3 evaluations:
  1. Leave-one-out `AR-Family-Router-v2` accuracy on all 27 grouped + 4 ungrouped live invariants.
  2. Full live all-pairs (`31x30/2 = 465` pairs) `AR-Spec-Relation-v3.1` audit (checking FP rate & real findings).
  3. Zero-shot historical commit preflight replay across 4 real commits (`f998b22`, `02aeddc`, `9a1334f`, `9becc52`)
     against their exact `commit~1` snapshots (`git archive`), AND saves replay packs for `f998b22` (`RH-R20a`)
     and `02aeddc` (`RH-R18`) for end-to-end System 1 + System 2 A/B workflow evaluation!
"""

from __future__ import annotations

import collections
import glob
import io
import json
import random
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import Any

import numpy as np
import torch

EXP_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model")
RH_REPO = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-rh-proof-skeleton")
OUT_DIR = EXP_DIR / "cross_repo_rh"

sys.path.insert(0, str(EXP_DIR))
from curator_preflight_v2 import CURATOR_LABELS, CuratorPreflightV2  # noqa: E402
from train_spec_relation_v3 import build_diff_spans  # noqa: E402

REPLAY_COMMITS = [
    ("RH-R20a", "f998b22", "Leaf 14a (RH-R20a@v1): SVG gate + concept card/landing invariants"),
    ("RH-R18", "02aeddc", "RH-R18: P0/P1 explainer defects, cross-links & AR memory hygiene"),
    ("RH-R07-Journey", "9a1334f", "Full Proof Journey & Alpoge 20-Step Map (5 statement updates)"),
    ("RH-R06-Stage00", "9becc52", "Sync Stage 00 essays/cards/SVGs (7 updates + 1 mint)"),
]


def git_out(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(RH_REPO), *args], text=True).strip()


def export_preleaf_snapshot(commit: str, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    raw = subprocess.check_output(["git", "-C", str(RH_REPO), "archive", f"{commit}~1", "knowledge", "onboarding"])
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tf:
        tf.extractall(dest, filter="data")


def load_post_commit_inv_files(commit: str) -> dict[str, set[str]]:
    inv_files: dict[str, set[str]] = collections.defaultdict(set)
    paths = git_out("ls-tree", "-r", "--name-only", commit, "onboarding").splitlines()
    for p in paths:
        if not p.endswith(".json"):
            continue
        try:
            doc = json.loads(git_out("show", f"{commit}:{p}"))
        except Exception:
            continue
        src = str(doc.get("path") or "").strip()
        if not src:
            continue
        for key in ("realizes", "proves"):
            for entry in doc.get(key) or ():
                if isinstance(entry, dict) and entry.get("invariant"):
                    inv_files[str(entry["invariant"])].add(src)
    return inv_files


def load_families_at(ref: str) -> dict[str, list[str]]:
    inv_to_fams: dict[str, list[str]] = collections.defaultdict(list)
    paths = git_out("ls-tree", "-r", "--name-only", ref, "knowledge/families").splitlines()
    for p in paths:
        if not p.endswith(".json"):
            continue
        doc = json.loads(git_out("show", f"{ref}:{p}"))
        if doc.get("status") == "retired":
            continue
        fid = str(doc["id"])
        for m in doc.get("members") or []:
            inv_to_fams[str(m)].append(fid)
    return inv_to_fams


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    snap_root = OUT_DIR / "snapshots"

    # =========================================================================
    # 1. LEAVE-ONE-OUT FAMILY ROUTER v2 + ALL-PAIRS LIVE AUDIT ON HEAD
    # =========================================================================
    eng = CuratorPreflightV2(memory_root=RH_REPO)
    print(f"Booted System 1 v3.1 on ar-rh-proof-skeleton in {eng.boot_sec:.2f}s "
          f"(invs={len(eng.index.inv_ids)}, fams={len(eng.index.fam_ids)}, new_emb={eng.index.newly_embedded})", flush=True)

    grouped_total = top1_ok = top2_ok = join_ok = 0
    ungrouped_rows = []
    fam_rows = []
    for i, iid in enumerate(eng.index.inv_ids):
        stmt = eng.index.inv_stmts[i]
        true_fams = eng.index.inv_fams[i]
        t_files = sorted(eng.index.inv_files.get(iid, set()))
        pf = eng.preflight(stmt, touched_files=t_files, exclude_inv_ids={iid})
        fd = pf["family_decision"]
        top3 = fd["top3"]
        pred_top1 = top3[0]["id"] if top3 else None
        pred_top2 = [x["id"] for x in top3[:2]]
        if true_fams:
            grouped_total += 1
            hit1 = pred_top1 in true_fams
            hit2 = any(f in true_fams for f in pred_top2)
            top1_ok += int(hit1)
            top2_ok += int(hit2)
            if fd["action"] == "JOIN_FAMILY" and hit1:
                join_ok += 1
            fam_rows.append((iid, true_fams[0], pred_top1, top3[0]["prob"] if top3 else 0.0, fd["action"], hit1, len(t_files)))
        else:
            ungrouped_rows.append((iid, pred_top1, top3[0]["prob"] if top3 else 0.0, fd["action"], len(t_files)))

    print(f"\n=== 1. LEAVE-ONE-OUT FAMILY ROUTER v2 (ZERO-SHOT ON LEAN/RH REPO) ===", flush=True)
    print(f"  Grouped invariants ({grouped_total}): Top-1={top1_ok}/{grouped_total} ({100*top1_ok/max(grouped_total,1):.1f}%), "
          f"Top-2={top2_ok}/{grouped_total} ({100*top2_ok/max(grouped_total,1):.1f}%), High-conf JOIN correct={join_ok}/{grouped_total}", flush=True)
    for row in fam_rows:
        if not row[5]:
            print(f"    MISS: {row[0]} true={row[1]} pred={row[2]} (P={row[3]:.2f}, {row[4]}, files={row[6]})")
    print(f"  Ungrouped invariants ({len(ungrouped_rows)}):")
    for row in ungrouped_rows:
        print(f"    UNGROUPED {row[0]}: top={row[1]} (P={row[2]:.2f}, {row[3]}, files={row[4]})")

    # =========================================================================
    # 2. ALL-PAIRS LIVE AUDIT (31x30/2 = 465 PAIRS)
    # =========================================================================
    n = len(eng.index.inv_ids)
    sims = eng.index.inv_embs @ eng.index.inv_embs.T
    pair_meta = []
    pair_texts = []
    for a in range(n):
        for b in range(a + 1, n):
            sf = len(eng.index.inv_files.get(eng.index.inv_ids[a], set()) & eng.index.inv_files.get(eng.index.inv_ids[b], set()))
            c = float(sims[a, b])
            # Score all pairs passing cosine>=0.65 OR shared_files>=2
            if c >= 0.65 or (sf >= 2 and c >= 0.45):
                pair_meta.append((a, b, c, sf))
                pair_texts.append(build_diff_spans(eng.index.inv_stmts[a], eng.index.inv_stmts[b]))

    flagged_live = []
    if pair_texts:
        with torch.inference_mode():
            enc = eng.spec_tok(
                [x[0] for x in pair_texts],
                [x[1] for x in pair_texts],
                padding=True, truncation=True, max_length=384, return_tensors="pt",
            ).to(eng.device)
            logits = eng.spec_mod(**enc).logits.float()
            probs = torch.softmax(logits / eng.spec_temp, dim=-1).cpu().numpy()
        for (a, b, c, sf), p in zip(pair_meta, probs.tolist()):
            pi = int(np.argmax(p))
            p_act = 1.0 - p[0]
            if pi != 0 and p_act >= 0.55:
                flagged_live.append({
                    "inv_a": eng.index.inv_ids[a],
                    "inv_b": eng.index.inv_ids[b],
                    "relation": CURATOR_LABELS[pi],
                    "confidence": round(p[pi], 3),
                    "p_action": round(p_act, 3),
                    "cosine": round(c, 3),
                    "shared_files": sf,
                    "stmt_a": eng.index.inv_stmts[a][:140],
                    "stmt_b": eng.index.inv_stmts[b][:140],
                })
    flagged_live.sort(key=lambda x: -x["p_action"])
    print(f"\n=== 2. ALL-PAIRS LIVE HYGIENE AUDIT ({len(pair_meta)} candidate pairs / {n*(n-1)//2} total) ===", flush=True)
    print(f"  Flagged non-COEXISTS pairs: {len(flagged_live)}", flush=True)
    for f in flagged_live[:10]:
        print(f"    {f['inv_a']} <-> {f['inv_b']} | {f['relation']} ({f['confidence']}, P_act={f['p_action']}, cos={f['cosine']}, sf={f['shared_files']})")
        print(f"      A: {f['stmt_a']}")
        print(f"      B: {f['stmt_b']}")

    del eng

    # =========================================================================
    # 3. ZERO-SHOT HISTORICAL COMMIT PREFLIGHT REPLAY (4 REAL COMMITS)
    # =========================================================================
    print("\n=== 3. ZERO-SHOT HISTORICAL COMMIT REPLAY (4 REAL COMMITS) ===", flush=True)
    replay_packs = []
    tot_u = tot_u_hit = tot_m = tot_m_clean = tot_f = tot_f_hit = 0
    for lkey, commit, desc in REPLAY_COMMITS:
        snap_dir = snap_root / lkey
        export_preleaf_snapshot(commit, snap_dir)
        inv_files_post = load_post_commit_inv_files(commit)
        pre_inv_fams = load_families_at(f"{commit}~1")
        post_inv_fams = load_families_at(commit)

        pre_fam_ids = set()
        for fp in glob.glob(str(snap_dir / "knowledge" / "families" / "*.json")):
            d = json.loads(Path(fp).read_text())
            if d.get("status") != "retired":
                pre_fam_ids.add(str(d["id"]))

        ns = git_out("diff-tree", "--no-commit-id", "--name-status", "-r", commit, "--", "knowledge/invariants").splitlines()
        raw_items = []
        for line in ns:
            st, path = line.split("\t", 1)
            if st not in ("A", "M"):
                continue
            new_doc = json.loads(git_out("show", f"{commit}:{path}"))
            iid = str(new_doc["id"])
            old_stmt = None
            if st == "M":
                old_doc = json.loads(git_out("show", f"{commit}~1:{path}"))
                old_stmt = str(old_doc.get("statement") or "").strip()
                if old_stmt == str(new_doc.get("statement") or "").strip():
                    continue
            touched = sorted(inv_files_post.get(iid, set()))
            post_fams = sorted(post_inv_fams.get(iid, []))
            existing_post_fams = [f for f in post_fams if f in pre_fam_ids]
            raw_items.append({
                "hist_status": st,
                "hist_inv_id": iid,
                "title": str(new_doc.get("title") or "").strip(),
                "draft_statement": str(new_doc.get("statement") or "").strip(),
                "applicability": str(new_doc.get("applicability") or "").strip(),
                "touched_files": touched,
                "hist_old_statement": old_stmt,
                "hist_existing_target_fams": existing_post_fams,
                "hist_post_fams": post_fams,
            })

        rng = random.Random(f"rh-{lkey}")
        rng.shuffle(raw_items)
        eng_s = CuratorPreflightV2(memory_root=snap_dir)
        print(f"\n--- {lkey} ({commit}, {len(raw_items)} items, pre-leaf invs={len(eng_s.index.inv_ids)}, fams={len(eng_s.index.fam_ids)}) ---", flush=True)
        items_out = []
        total_ms = 0.0
        for idx, it in enumerate(raw_items, 1):
            item_id = f"{lkey}-{idx}"
            pf = eng_s.preflight(it["draft_statement"], touched_files=it["touched_files"])
            total_ms += float(pf["latency_ms"]["total"])
            cols = pf.get("collisions", [])
            top_col = cols[0]["inv_id"] if cols else None
            fam_rec = (pf["family_decision"].get("recommended") or {}).get("id")
            fam_prob = (pf["family_decision"].get("recommended") or {}).get("prob", 0.0)

            if it["hist_status"] == "M":
                tot_u += 1
                if top_col == it["hist_inv_id"]:
                    tot_u_hit += 1
            else:
                tot_m += 1
                if not cols:
                    tot_m_clean += 1
            if it["hist_existing_target_fams"]:
                tot_f += 1
                if fam_rec in it["hist_existing_target_fams"]:
                    tot_f_hit += 1

            col_s = [(c["inv_id"], c["relation"], round(c["confidence"], 2), f"sf={c['shared_files']}") for c in cols[:3]]
            print(f"  {item_id} [{it['hist_status']} {it['hist_inv_id']} trueFam={it['hist_existing_target_fams']}]: "
                  f"S1={pf['verdict']} cols={col_s} fam={pf['family_decision']['action']}:{fam_rec}({fam_prob:.2f})", flush=True)
            items_out.append({
                "item_id": item_id,
                "title": it["title"],
                "draft_statement": it["draft_statement"],
                "applicability": it["applicability"],
                "touched_files": it["touched_files"],
                "historical_truth": {
                    "action": "UPDATE_EXISTING" if it["hist_status"] == "M" else "MINT_NEW",
                    "inv_id": it["hist_inv_id"],
                    "old_statement": it["hist_old_statement"],
                    "existing_target_fams": it["hist_existing_target_fams"],
                    "post_fams": it["hist_post_fams"],
                },
                "system1_preflight": pf,
            })

        replay_packs.append({
            "leaf_key": lkey,
            "commit": commit,
            "description": desc,
            "snapshot_dir": str(snap_dir),
            "pre_leaf_invariants": len(eng_s.index.inv_ids),
            "pre_leaf_families": len(eng_s.index.fam_ids),
            "system1_total_preflight_ms": round(total_ms, 1),
            "items": items_out,
        })
        del eng_s

    print(f"\n=== OVERALL ZERO-SHOT SYSTEM-1 SUMMARY ON ar-rh-proof-skeleton ===", flush=True)
    print(f"  LOO Family Router v2: Top-1 = {top1_ok}/{grouped_total} ({100*top1_ok/max(grouped_total,1):.1f}%), Top-2 = {top2_ok}/{grouped_total}", flush=True)
    print(f"  Live All-Pairs Audit: {len(flagged_live)} flagged / {len(pair_meta)} candidate pairs ({n*(n-1)//2} total)", flush=True)
    print(f"  4-Commit Replay Updates Top-1 Exact Hit: {tot_u_hit}/{tot_u} ({100*tot_u_hit/max(tot_u,1):.1f}%)", flush=True)
    print(f"  4-Commit Replay Mints Zero-FP Clean:     {tot_m_clean}/{tot_m} ({100*tot_m_clean/max(tot_m,1):.1f}%)", flush=True)
    print(f"  4-Commit Replay Existing-Family Top-1:   {tot_f_hit}/{tot_f} ({100*tot_f_hit/max(tot_f,1):.1f}%)", flush=True)

    summary = {
        "loo_family": {"top1": f"{top1_ok}/{grouped_total}", "top2": f"{top2_ok}/{grouped_total}", "high_conf_join": f"{join_ok}/{grouped_total}"},
        "live_all_pairs": {"total_pairs": n * (n - 1) // 2, "scored_pairs": len(pair_meta), "flagged": flagged_live},
        "replay_summary": {
            "updates_top1": f"{tot_u_hit}/{tot_u}",
            "mints_clean": f"{tot_m_clean}/{tot_m}",
            "existing_family_top1": f"{tot_f_hit}/{tot_f}",
        },
    }
    (OUT_DIR / "rh_system1_eval.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (OUT_DIR / "rh_replay_packs.json").write_text(json.dumps(replay_packs, indent=2), encoding="utf-8")
    print(f"Saved results to {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
