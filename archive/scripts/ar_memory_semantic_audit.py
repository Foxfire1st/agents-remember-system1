#!/usr/bin/env python3
"""Semantic duplicate, family-gap, and tension audit for Foxfire1st/ar-agents-remember.

Designed to run in Google Colab on a GPU (T4 / L4 / A100) in ~15 seconds, or locally
with `--parse-only` to sanity-check parsing without installing torch/sentence-transformers.

Usage in Colab:
    !pip -q install sentence-transformers scikit-learn
    !git clone --depth 1 https://github.com/Foxfire1st/ar-agents-remember.git /content/ar-agents-remember
    !python ar_memory_semantic_audit.py --memory-root /content/ar-agents-remember --out /content/ar_memory_semantic_audit_report.md
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

NEGATION_RE = re.compile(
    r"\b(never|forbid|forbids|forbidden|refuse|refuses|refused|must not|cannot|can't|"
    r"disallow|disallows|prohibit|prohibits|without|no longer|reject|rejects)\b",
    re.IGNORECASE,
)


def load_memory_corpus(memory_root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, set[str]]]:
    inv_files = sorted(glob.glob(str(memory_root / "knowledge" / "invariants" / "*.json")))
    fam_files = sorted(glob.glob(str(memory_root / "knowledge" / "families" / "*.json")))

    invariants: list[dict[str, Any]] = []
    for p in inv_files:
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        if doc.get("status") == "retired":
            continue
        invariants.append(doc)

    families: list[dict[str, Any]] = []
    for p in fam_files:
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        if doc.get("status") == "retired":
            continue
        families.append(doc)

    # Map INV-* -> realized/proven source paths from onboarding sidecars
    inv_paths: dict[str, set[str]] = defaultdict(set)
    onboarding_root = memory_root / "onboarding"
    if onboarding_root.is_dir():
        for root, _dirs, files in os.walk(onboarding_root):
            for fname in files:
                if not fname.endswith(".json"):
                    continue
                fp = Path(root) / fname
                try:
                    sidecar = json.loads(fp.read_text(encoding="utf-8"))
                except Exception:
                    continue
                src_path = sidecar.get("path") or ""
                for key in ("realizes", "proves"):
                    for entry in sidecar.get(key) or ():
                        if isinstance(entry, dict) and entry.get("invariant"):
                            inv_paths[entry["invariant"]].add(src_path)

    return invariants, families, inv_paths


def invariant_text(inv: dict[str, Any]) -> str:
    parts = []
    if inv.get("title"):
        parts.append(str(inv["title"]).strip())
    if inv.get("statement"):
        parts.append(str(inv["statement"]).strip())
    if inv.get("applicability"):
        parts.append(f"Applies to: {str(inv['applicability']).strip()}")
    conds = inv.get("conditions") or []
    if conds:
        parts.append("Conditions: " + " ".join(str(c).strip() for c in conds[:4]))
    return "\n".join(parts)


def family_text(fam: dict[str, Any]) -> str:
    parts = []
    if fam.get("title"):
        parts.append(str(fam["title"]).strip())
    if fam.get("guarantee"):
        parts.append(str(fam["guarantee"]).strip())
    return "\n".join(parts)


def short(text: str | None, limit: int = 160) -> str:
    s = " ".join(str(text or "").split())
    return s if len(s) <= limit else s[: limit - 1] + "…"


def run_audit(
    memory_root: Path,
    *,
    model_name: str = "BAAI/bge-large-en-v1.5",
    dup_threshold: float = 0.85,
    fam_threshold: float = 0.76,
    top_k: int = 40,
    parse_only: bool = False,
) -> str:
    invariants, families, inv_paths = load_memory_corpus(memory_root)

    inv_to_fams: dict[str, list[str]] = defaultdict(list)
    fam_by_id: dict[str, dict[str, Any]] = {}
    for fam in families:
        fid = fam["id"]
        fam_by_id[fid] = fam
        for mid in fam.get("members") or ():
            inv_to_fams[mid].append(fid)

    ungrouped = [inv for inv in invariants if not inv_to_fams.get(inv["id"])]
    header = [
        "# AR Memory Semantic Audit Report",
        "",
        f"- **Memory root:** `{memory_root}`",
        f"- **Live invariants:** `{len(invariants)}` (`{len(invariants) - len(ungrouped)}` grouped, `{len(ungrouped)}` ungrouped)",
        f"- **Live families:** `{len(families)}`",
        f"- **Embedding model:** `{model_name}`",
        "",
    ]

    if parse_only:
        header.append("*(Parse-only mode: skipped GPU embedding step.)*")
        return "\n".join(header)

    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer
    from sklearn.cluster import AgglomerativeClustering

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Encoding {len(invariants)} invariants and {len(families)} families on {device} ({model_name})...")
    model = SentenceTransformer(model_name, device=device)

    inv_texts = [invariant_text(inv) for inv in invariants]
    fam_texts = [family_text(fam) for fam in families]

    inv_emb = model.encode(inv_texts, batch_size=64, normalize_embeddings=True, show_progress_bar=True)
    fam_emb = model.encode(fam_texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False)
    inv_emb = np.asarray(inv_emb, dtype=np.float32)
    fam_emb = np.asarray(fam_emb, dtype=np.float32)

    inv_idx_by_id = {inv["id"]: i for i, inv in enumerate(invariants)}

    # Build blended family representations (50% guarantee text + 50% member centroid when members exist)
    fam_blended = []
    for fi, fam in enumerate(families):
        m_indices = [inv_idx_by_id[m] for m in (fam.get("members") or ()) if m in inv_idx_by_id]
        if m_indices:
            centroid = inv_emb[m_indices].mean(axis=0)
            centroid = centroid / max(float(np.linalg.norm(centroid)), 1e-8)
            vec = 0.5 * fam_emb[fi] + 0.5 * centroid
            vec = vec / max(float(np.linalg.norm(vec)), 1e-8)
        else:
            vec = fam_emb[fi]
        fam_blended.append(vec)
    fam_mat = np.vstack(fam_blended)

    # ------------------------------------------------------------------
    # Report A: Near-duplicate invariant pairs
    # ------------------------------------------------------------------
    sim_ii = inv_emb @ inv_emb.T
    dup_pairs = []
    n = len(invariants)
    for i in range(n):
        row = sim_ii[i]
        hits = np.where(row[i + 1 :] >= dup_threshold)[0] + (i + 1)
        for j in hits:
            score = float(row[j])
            a, b = invariants[i], invariants[j]
            fa, fb = set(inv_to_fams.get(a["id"], ())), set(inv_to_fams.get(b["id"], ()))
            if fa & fb:
                rel = f"same-family ({','.join(sorted(fa & fb))})"
            elif fa and fb:
                rel = f"cross-family ({','.join(sorted(fa))} vs {','.join(sorted(fb))})"
            elif fa or fb:
                rel = f"one-ungrouped ({','.join(sorted(fa | fb))})"
            else:
                rel = "both-ungrouped"
            pa, pb = inv_paths.get(a["id"], set()), inv_paths.get(b["id"], set())
            overlap = len(pa & pb)
            dup_pairs.append((score, a, b, rel, overlap, len(pa), len(pb)))
    dup_pairs.sort(key=lambda x: -x[0])

    # ------------------------------------------------------------------
    # Report B: Ungrouped invariants strongly matching an existing family
    # ------------------------------------------------------------------
    sim_if = inv_emb @ fam_mat.T
    ungrouped_matches = []
    for i, inv in enumerate(invariants):
        if inv_to_fams.get(inv["id"]):
            continue
        best_fi = int(np.argmax(sim_if[i]))
        best_score = float(sim_if[i, best_fi])
        if best_score >= fam_threshold:
            ungrouped_matches.append((best_score, inv, families[best_fi]))
    ungrouped_matches.sort(key=lambda x: -x[0])

    # ------------------------------------------------------------------
    # Report C: Possible mis-grouped family members (another family beats own by >= 0.08)
    # ------------------------------------------------------------------
    outliers = []
    fam_idx_by_id = {f["id"]: fi for fi, f in enumerate(families)}
    for i, inv in enumerate(invariants):
        own_fams = inv_to_fams.get(inv["id"])
        if not own_fams:
            continue
        own_scores = [float(sim_if[i, fam_idx_by_id[fid]]) for fid in own_fams if fid in fam_idx_by_id]
        if not own_scores:
            continue
        best_own = max(own_scores)
        best_fi = int(np.argmax(sim_if[i]))
        best_fid = families[best_fi]["id"]
        best_any = float(sim_if[i, best_fi])
        if best_fid not in own_fams and (best_any - best_own) >= 0.08:
            outliers.append((best_any - best_own, best_any, best_own, inv, own_fams, families[best_fi]))
    outliers.sort(key=lambda x: -x[0])

    # ------------------------------------------------------------------
    # Report D: Potential tension / contradiction pairs (high similarity + opposite polarity)
    # ------------------------------------------------------------------
    has_neg = [bool(NEGATION_RE.search(inv.get("statement") or "")) for inv in invariants]
    tensions = []
    for i in range(n):
        row = sim_ii[i]
        hits = np.where((row[i + 1 :] >= 0.78) & (row[i + 1 :] <= 0.94))[0] + (i + 1)
        for j in hits:
            if has_neg[i] == has_neg[j]:
                continue
            a, b = invariants[i], invariants[j]
            pa, pb = inv_paths.get(a["id"], set()), inv_paths.get(b["id"], set())
            if pa and pb and not (pa & pb):
                # Focus on pairs that actually share at least one file (or have unanchored/same-topic high sim >= 0.84)
                if float(row[j]) < 0.84:
                    continue
            tensions.append((float(row[j]), a, b, len(pa & pb)))
    tensions.sort(key=lambda x: -x[0])

    # ------------------------------------------------------------------
    # Report E: Candidate new families (clusters among the 755 ungrouped invariants)
    # ------------------------------------------------------------------
    ug_indices = [i for i, inv in enumerate(invariants) if not inv_to_fams.get(inv["id"])]
    clusters_out = []
    if len(ug_indices) >= 10:
        ug_emb = inv_emb[ug_indices]
        # Cosine distance threshold 0.28 => intra-cluster similarity ~0.72+
        clustering = AgglomerativeClustering(
            n_clusters=None,
            metric="cosine",
            linkage="average",
            distance_threshold=0.26,
        )
        labels = clustering.fit_predict(ug_emb)
        by_label: dict[int, list[int]] = defaultdict(list)
        for local_i, lbl in enumerate(labels):
            by_label[int(lbl)].append(ug_indices[local_i])
        for lbl, members in by_label.items():
            if len(members) >= 4:
                sub = inv_emb[members]
                mean_sim = float((sub @ sub.T).mean())
                clusters_out.append((len(members), mean_sim, [invariants[m] for m in members]))
        clusters_out.sort(key=lambda x: (-x[0], -x[1]))

    # Render markdown report
    lines = list(header)
    lines.append(f"- **Device used:** `{device}`")
    lines.append("")
    lines.append("## Summary counts")
    lines.append(f"- Near-duplicate pairs (`cos >= {dup_threshold}`): **{len(dup_pairs)}**")
    lines.append(f"- Ungrouped invariants matching an existing family (`cos >= {fam_threshold}`): **{len(ungrouped_matches)}** of `{len(ungrouped)}`")
    lines.append(f"- Possible mis-grouped family members (`delta >= 0.08`): **{len(outliers)}**")
    lines.append(f"- Polarity-tension pairs (`0.78 <= cos <= 0.94`, opposite negation): **{len(tensions)}**")
    lines.append(f"- Natural ungrouped clusters (size ≥ 4, potential new families): **{len(clusters_out)}**")
    lines.append("")

    lines.append(f"## A. Top {min(top_k, len(dup_pairs))} Near-Duplicate Invariant Pairs (cos ≥ {dup_threshold})")
    lines.append("")
    for score, a, b, rel, ov, la, lb in dup_pairs[:top_k]:
        lines.append(f"- **{score:.3f}** | `{a['id']}` ↔ `{b['id']}` | {rel} | shared files: `{ov}` (`{la}`/`{lb}`)")
        lines.append(f"  - `{a['id']}`: {short(a.get('statement'))}")
        lines.append(f"  - `{b['id']}`: {short(b.get('statement'))}")
    lines.append("")

    lines.append(f"## B. Top {min(top_k, len(ungrouped_matches))} Ungrouped Invariants Matching Existing Families (cos ≥ {fam_threshold})")
    lines.append("")
    for score, inv, fam in ungrouped_matches[:top_k]:
        lines.append(f"- **{score:.3f}** | `{inv['id']}` → `{fam['id']}` (*{short(fam.get('title'), 80)}*)")
        lines.append(f"  - Rule: {short(inv.get('statement'))}")
    lines.append("")

    lines.append(f"## C. Top {min(25, len(outliers))} Possible Mis-Grouped Family Members (other family beats own by ≥ 0.08)")
    lines.append("")
    for delta, best_any, best_own, inv, own_fams, other_fam in outliers[:25]:
        lines.append(
            f"- **+{delta:.3f}** (`{best_own:.3f}` in `{','.join(own_fams)}` vs `{best_any:.3f}` in `{other_fam['id']}` *{short(other_fam.get('title'), 70)}*)"
        )
        lines.append(f"  - `{inv['id']}`: {short(inv.get('statement'))}")
    lines.append("")

    lines.append(f"## D. Top {min(25, len(tensions))} Polarity-Tension Pairs (review for contradictions or complementary rules)")
    lines.append("")
    for score, a, b, ov in tensions[:25]:
        lines.append(f"- **{score:.3f}** | `{a['id']}` ↔ `{b['id']}` | shared files: `{ov}`")
        lines.append(f"  - `{a['id']}`: {short(a.get('statement'))}")
        lines.append(f"  - `{b['id']}`: {short(b.get('statement'))}")
    lines.append("")

    lines.append(f"## E. Top {min(20, len(clusters_out))} Candidate New Families Among Ungrouped Invariants (cluster size ≥ 4)")
    lines.append("")
    for idx, (sz, mean_sim, members) in enumerate(clusters_out[:20], 1):
        ids = ", ".join(m["id"] for m in members[:8]) + (f" (+{sz - 8})" if sz > 8 else "")
        lines.append(f"### Cluster {idx} — {sz} rules (mean cos `{mean_sim:.3f}`): {ids}")
        for m in members[:5]:
            lines.append(f"- `{m['id']}`: {short(m.get('statement'), 140)}")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Semantic audit of ar-agents-remember knowledge store")
    parser.add_argument("--memory-root", type=Path, required=True, help="Path to ar-agents-remember checkout")
    parser.add_argument("--out", type=Path, default=Path("ar_memory_semantic_audit_report.md"))
    parser.add_argument("--model", default="BAAI/bge-large-en-v1.5")
    parser.add_argument("--dup-threshold", type=float, default=0.85)
    parser.add_argument("--fam-threshold", type=float, default=0.76)
    parser.add_argument("--top-k", type=int, default=40)
    parser.add_argument("--parse-only", action="store_true")
    args = parser.parse_args()

    report = run_audit(
        args.memory_root,
        model_name=args.model,
        dup_threshold=args.dup_threshold,
        fam_threshold=args.fam_threshold,
        top_k=args.top_k,
        parse_only=args.parse_only,
    )
    args.out.write_text(report, encoding="utf-8")
    print(f"Wrote {len(report)} bytes to {args.out}")
    print("\n".join(report.splitlines()[:35]))


if __name__ == "__main__":
    main()
