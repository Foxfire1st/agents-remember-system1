#!/usr/bin/env python3
"""
Extract 100% of high-risk uncapped preflight-retrieved live pairs at cutoff `efc680322`
for multi-judge adjudication + 3-Architect reconciliation:
  - ALL preflight-retrieved live pairs with uniform `bge_stmt_cos >= 0.78` (NO upper cap!)
  - ALL same-file (`sf >= 1`) preflight-retrieved live pairs with `0.74 <= bge_stmt_cos < 0.78`
  - ALL 52 original pre-cutoff `val_live` pairs (even if uniform `bge_stmt_cos < 0.74`)
  - ALL 40 Round-1 `03_mined_hard_negatives_top40` pairs (so every R1 Architect override is preserved!)
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_dataset_v4 as b  # noqa: E402

OUT_DIR = Path("/home/firefox/projects/agents-remember-system1/datasets/dataset_v4/work")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    invs, fam_members, _ = b.load_snapshot_at_cutoff()
    live_ids = sorted(i for i, d in invs.items() if d["state"] != "retired")
    id_to_idx = {iid: idx for idx, iid in enumerate(live_ids)}

    model = SentenceTransformer(b.EMB_MODEL, device="cuda")
    embs = b.embed_texts(model, [invs[i]["statement"] for i in live_ids])
    sim = embs @ embs.T
    np.fill_diagonal(sim, -1.0)

    # Save exact pre-cutoff embeddings so Round 2 builder doesn't recompute
    np.savez_compressed(OUT_DIR / "cut_live_embs.npz", inv_ids=np.array(live_ids), embs=embs)

    # Exact preflight retrieval: top-8 semantic U tiered shared_files gate ((sf>=2 & cos>=0.45) or (sf>=1 & cos>=0.60), top-6)
    file_to_invs: dict[str, list[int]] = collections.defaultdict(list)
    for idx, iid in enumerate(live_ids):
        for fp in invs[iid]["files"]:
            file_to_invs[fp].append(idx)

    inv_to_fams: dict[str, set[str]] = collections.defaultdict(set)
    for fid, mems in fam_members.items():
        for m in mems:
            inv_to_fams[m].add(fid)

    retrieved: dict[tuple[str, str], dict[str, Any]] = {}
    for i, ia in enumerate(live_ids):
        top8 = np.argpartition(-sim[i], 8)[:8]
        sf_counts: collections.Counter[int] = collections.Counter()
        for fp in invs[ia]["files"]:
            for j in file_to_invs[fp]:
                if j != i:
                    sf_counts[j] += 1
        sf_cands = []
        for j, cnt in sf_counts.items():
            c = float(sim[i, j])
            if (cnt >= 2 and c >= 0.45) or (cnt >= 1 and c >= 0.60):
                sf_cands.append((c, j))
        sf_cands.sort(reverse=True)
        cand_js = set(top8.tolist()) | {j for _, j in sf_cands[:6]}
        for j in cand_js:
            a, b_idx = (i, j) if i < j else (j, i)
            k = (live_ids[a], live_ids[b_idx])
            if k not in retrieved:
                c = float(sim[a, b_idx])
                sf = sorted(set(invs[k[0]]["files"]) & set(invs[k[1]]["files"]))
                shared_fams = sorted(inv_to_fams[k[0]] & inv_to_fams[k[1]])
                retrieved[k] = {
                    "inv_a": k[0],
                    "inv_b": k[1],
                    "cosine": round(c, 4),
                    "shared_files_count": len(sf),
                    "shared_files": sf[:6],
                    "shared_families": shared_fams,
                    "via_retriever": True,
                }

    # Load R1 audit pairs so they are guaranteed included
    r1_live = json.loads((b.OUT_DIR / "audit_slices" / "02_val_live_52.json").read_text(encoding="utf-8"))
    r1_top40 = json.loads((b.OUT_DIR / "audit_slices" / "03_mined_hard_negatives_top40.json").read_text(encoding="utf-8"))
    r1_keys: dict[tuple[str, str], str] = {}
    for row in r1_live + r1_top40:
        ia, ib = sorted((row["inv_a"], row["inv_b"]))
        r1_keys[(ia, ib)] = row["pair_id"]

    # Select full high-risk adjudication pool:
    #   1) ALL retrieved pairs with cos >= 0.78 (uncapped!)
    #   2) ALL retrieved same-file pairs with 0.74 <= cos < 0.78
    #   3) ALL R1 val_live_52 + R1 top-40 mined negatives
    to_adj: list[dict[str, Any]] = []
    included: set[tuple[str, str]] = set()

    def add_pair(ia: str, ib: str, reason: str, via_ret: bool) -> None:
        k = tuple(sorted((ia, ib)))
        if k in included or k[0] not in id_to_idx or k[1] not in id_to_idx:
            return
        included.add(k)
        c = float(sim[id_to_idx[k[0]], id_to_idx[k[1]]])
        sf = sorted(set(invs[k[0]]["files"]) & set(invs[k[1]]["files"]))
        shared_fams = sorted(inv_to_fams[k[0]] & inv_to_fams[k[1]])
        ta, tb = invs[k[0]]["statement"], invs[k[1]]["statement"]
        da, db, ratio = b.compute_word_diff(ta, tb)
        to_adj.append({
            "key": f"{k[0]}__{k[1]}",
            "inv_a": k[0],
            "inv_b": k[1],
            "r1_pair_id": r1_keys.get(k),
            "pool_reason": reason,
            "via_retriever": via_ret,
            "cosine": round(c, 4),
            "shared_files_count": len(sf),
            "shared_files": sf[:6],
            "shared_families": shared_fams,
            "word_overlap_ratio": ratio,
            "text_a": ta,
            "text_b": tb,
            "diff_only_a": da,
            "diff_only_b": db,
        })

    for k, info in sorted(retrieved.items(), key=lambda kv: (-kv[1]["cosine"], -kv[1]["shared_files_count"])):
        if info["cosine"] >= 0.78:
            add_pair(k[0], k[1], "retriever_cos_ge_078", True)
        elif info["shared_files_count"] >= 1 and info["cosine"] >= 0.74:
            add_pair(k[0], k[1], "retriever_sf_074_078", True)

    for k, pid in sorted(r1_keys.items()):
        add_pair(k[0], k[1], f"r1_audited:{pid}", k in retrieved)

    to_adj.sort(key=lambda r: (-r["cosine"], -r["shared_files_count"]))
    (OUT_DIR / "retriever_pool_to_adjudicate.json").write_text(json.dumps(to_adj, indent=2), encoding="utf-8")

    # Also save lower-cosine clean retriever pool (0.58 <= cos < 0.74 for sf>=1, and 0.65 <= cos < 0.78 for sf==0)
    lower_pool = []
    for k, info in sorted(retrieved.items(), key=lambda kv: (-kv[1]["cosine"], -kv[1]["shared_files_count"])):
        if k in included:
            continue
        c = info["cosine"]
        sf = info["shared_files_count"]
        if (sf >= 1 and 0.58 <= c < 0.74) or (sf == 0 and 0.65 <= c < 0.78):
            lower_pool.append(info)
    (OUT_DIR / "retriever_lower_pool.json").write_text(json.dumps(lower_pool, indent=2), encoding="utf-8")

    by_reason = collections.Counter(r["pool_reason"].split(":")[0] for r in to_adj)
    print(f"Extracted {len(to_adj)} high-risk uncapped live pairs for adjudication:")
    print("  by reason:", dict(by_reason))
    print(f"  cos >= 0.84: {sum(1 for r in to_adj if r['cosine'] >= 0.84)}")
    print(f"  0.78 <= cos < 0.84: {sum(1 for r in to_adj if 0.78 <= r['cosine'] < 0.84)}")
    print(f"  0.74 <= cos < 0.78: {sum(1 for r in to_adj if 0.74 <= r['cosine'] < 0.78)}")
    print(f"  cos < 0.74 (R1 carry-ins): {sum(1 for r in to_adj if r['cosine'] < 0.74)}")
    print(f"Lower-band clean retriever pool saved: {len(lower_pool)} pairs")


if __name__ == "__main__":
    main()
