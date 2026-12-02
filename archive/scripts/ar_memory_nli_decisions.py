#!/usr/bin/env python3
"""
Stage-2 Bidirectional NLI Curation Decision Model for ar-agents-remember.

Stage 1 (Retrieval): BAAI/bge-large-en-v1.5 finds high-similarity candidate pairs
  (plus shared-file / polarity-tension candidates) across all live invariants.
Stage 2 (Decision):  DeBERTa-v3-large NLI scores every candidate pair (A -> B) and (B -> A)
  to produce calibrated curation probabilities:
    - DUPLICATE        (mutual entailment: A => B and B => A)
    - CONTRADICTION    (either direction contradicts)
    - SUBSUMES         (one-way entailment: A => B or B => A)
    - DISTINCT_SIBLING (high cosine, neutral both ways — e.g. two separate budgets)
    - AMBIGUOUS_REVIEW (borderline — escalate to System 2 LLM curator)
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from transformers import AutoModelForSequenceClassification, AutoTokenizer

# Reuse exact parser from the Stage-1 audit script in the same folder
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from ar_memory_semantic_audit import (  # noqa: E402
    NEGATION_RE,
    invariant_text,
    load_memory_corpus,
)


@dataclass
class InvariantRec:
    id: str
    statement: str
    family: str | None
    files: list[str]
    embed_str: str

    def embed_text(self) -> str:
        return self.embed_str


def has_negation(text: str) -> bool:
    return bool(NEGATION_RE.search(text))


def load_records(memory_root: Path) -> tuple[list[InvariantRec], list[dict[str, Any]], dict[str, int]]:
    invariants, families, inv_paths = load_memory_corpus(memory_root)
    recs: list[InvariantRec] = []
    for doc in invariants:
        inv_id = str(doc["id"])
        stmt = str(doc.get("statement") or doc.get("title") or "").strip()
        fam = doc.get("family") or None
        files = sorted(inv_paths.get(inv_id, set()))
        recs.append(
            InvariantRec(
                id=inv_id,
                statement=stmt,
                family=str(fam) if fam else None,
                files=files,
                embed_str=invariant_text(doc),
            )
        )
    return recs, families, {"live_invariants": len(recs), "live_families": len(families)}


@dataclass
class PairDecision:
    inv_a: str
    inv_b: str
    cosine: float
    shared_files: int
    files_a: int
    files_b: int
    fam_a: str | None
    fam_b: str | None
    fam_relation: str
    pool: str
    p_ent_ab: float
    p_neu_ab: float
    p_con_ab: float
    p_ent_ba: float
    p_neu_ba: float
    p_con_ba: float
    p_duplicate: float
    p_contradiction: float
    p_subsumes_ab: float
    p_subsumes_ba: float
    p_sibling: float
    decision: str
    confidence: float
    statement_a: str
    statement_b: str


def git_head(repo: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
        ).strip()
    except Exception:
        return "unknown"


def get_embeddings(
    invs: list[InvariantRec],
    model_name: str,
    device: str,
    cache_path: Path,
    head_sha: str,
) -> np.ndarray:
    if cache_path.exists():
        data = np.load(cache_path, allow_pickle=False)
        if (
            str(data["head_sha"]) == head_sha
            and str(data["model_name"]) == model_name
            and list(data["ids"]) == [r.id for r in invs]
        ):
            print(f"Loaded cached embeddings from {cache_path} ({len(invs)} invariants)")
            return data["embs"]

    print(f"Encoding {len(invs)} invariants on {device} ({model_name})...")
    t0 = time.perf_counter()
    emb_model = SentenceTransformer(model_name, device=device)
    texts = [r.embed_text() for r in invs]
    embs = emb_model.encode(
        texts,
        batch_size=64,
        normalize_embeddings=True,
        show_progress_bar=False,
        convert_to_numpy=True,
    ).astype(np.float32)
    print(f"Encoded in {time.perf_counter() - t0:.2f}s")
    np.savez(
        cache_path,
        head_sha=np.array(head_sha),
        model_name=np.array(model_name),
        ids=np.array([r.id for r in invs]),
        embs=embs,
    )
    del emb_model
    if device == "cuda":
        torch.cuda.empty_cache()
    return embs


def select_candidate_pairs(
    invs: list[InvariantRec],
    embs: np.ndarray,
    dup_cos: float,
    tension_cos: float,
    shared_file_cos: float,
    max_pairs: int,
) -> list[tuple[int, int, float, int, str]]:
    sim = embs @ embs.T
    np.fill_diagonal(sim, -1.0)
    n = len(invs)
    negs = [has_negation(r.statement) for r in invs]

    chosen: dict[tuple[int, int], tuple[float, int, str]] = {}

    # Pool 1: high-similarity pairs (cos >= dup_cos)
    ii, jj = np.where(np.triu(sim, k=1) >= dup_cos)
    for i, j in zip(ii.tolist(), jj.tolist()):
        s = float(sim[i, j])
        shared = len(set(invs[i].files) & set(invs[j].files))
        chosen[(i, j)] = (s, shared, "high-sim")

    # Pool 2: polarity-tension pairs (tension_cos <= cos < dup_cos) with opposite negation
    ii, jj = np.where(np.triu((sim >= tension_cos) & (sim < dup_cos), k=1))
    tension_list: list[tuple[float, int, int, int]] = []
    for i, j in zip(ii.tolist(), jj.tolist()):
        if negs[i] != negs[j]:
            shared = len(set(invs[i].files) & set(invs[j].files))
            tension_list.append((float(sim[i, j]), i, j, shared))
    tension_list.sort(key=lambda x: (-x[3], -x[0]))
    for s, i, j, shared in tension_list[:180]:
        chosen.setdefault((i, j), (s, shared, "polarity-tension"))

    # Pool 3: shared-file pairs with moderate-high similarity (great contradiction candidates!)
    file_to_invs: dict[str, list[int]] = {}
    for idx, r in enumerate(invs):
        for f in r.files:
            file_to_invs.setdefault(f, []).append(idx)
    shared_candidates: dict[tuple[int, int], int] = {}
    for idxs in file_to_invs.values():
        if len(idxs) > 40:
            continue  # skip huge mega-files like pyproject.toml unless already high-sim
        for a_pos in range(len(idxs)):
            for b_pos in range(a_pos + 1, len(idxs)):
                i, j = idxs[a_pos], idxs[b_pos]
                if i > j:
                    i, j = j, i
                shared_candidates[(i, j)] = shared_candidates.get((i, j), 0) + 1

    sf_list: list[tuple[float, int, int, int]] = []
    for (i, j), shared in shared_candidates.items():
        if (i, j) in chosen:
            continue
        s = float(sim[i, j])
        if s >= shared_file_cos and shared >= 1:
            sf_list.append((s, i, j, shared))
    sf_list.sort(key=lambda x: (-x[0], -x[3]))
    budget = max(0, max_pairs - len(chosen))
    for s, i, j, shared in sf_list[:budget]:
        chosen[(i, j)] = (s, shared, "shared-file")

    out = [(i, j, s, shared, pool) for (i, j), (s, shared, pool) in chosen.items()]
    out.sort(key=lambda x: -x[2])
    return out[:max_pairs]


def resolve_label_indices(id2label: dict[int, str]) -> tuple[int, int, int]:
    ent = neu = con = None
    for idx, name in id2label.items():
        low = name.lower()
        if "entail" in low:
            ent = int(idx)
        elif "neutral" in low:
            neu = int(idx)
        elif "contra" in low:
            con = int(idx)
    if ent is None or neu is None or con is None:
        raise ValueError(f"Could not map NLI labels from {id2label}")
    return ent, neu, con


def classify_pair(
    p_ent_ab: float,
    p_neu_ab: float,
    p_con_ab: float,
    p_ent_ba: float,
    p_neu_ba: float,
    p_con_ba: float,
) -> tuple[str, float, float, float, float, float, float]:
    p_dup = min(p_ent_ab, p_ent_ba)
    p_con = max(p_con_ab, p_con_ba)
    p_sub_ab = p_ent_ab * (1.0 - p_ent_ba) * (1.0 - p_con)
    p_sub_ba = p_ent_ba * (1.0 - p_ent_ab) * (1.0 - p_con)
    p_sib = min(p_neu_ab, p_neu_ba)

    # Clear decision thresholds (conservative — borderline goes to AMBIGUOUS_REVIEW)
    if p_con >= 0.55 and p_con >= p_dup:
        return "CONTRADICTION", p_con, p_dup, p_con, p_sub_ab, p_sub_ba, p_sib
    if p_dup >= 0.55 and p_con < 0.35:
        return "DUPLICATE", p_dup, p_dup, p_con, p_sub_ab, p_sub_ba, p_sib
    if p_sub_ab >= 0.55 and p_sub_ab >= p_sub_ba and p_con < 0.35:
        return "SUBSUMES (A=>B)", p_sub_ab, p_dup, p_con, p_sub_ab, p_sub_ba, p_sib
    if p_sub_ba >= 0.55 and p_sub_ba > p_sub_ab and p_con < 0.35:
        return "SUBSUMES (B=>A)", p_sub_ba, p_dup, p_con, p_sub_ab, p_sub_ba, p_sib
    if p_sib >= 0.50 and p_con < 0.35 and p_dup < 0.35:
        return "DISTINCT_SIBLING", p_sib, p_dup, p_con, p_sub_ab, p_sub_ba, p_sib

    best = max(p_dup, p_con, p_sub_ab, p_sub_ba, p_sib)
    return "AMBIGUOUS_REVIEW", best, p_dup, p_con, p_sub_ab, p_sub_ba, p_sib


def run_nli(
    invs: list[InvariantRec],
    pairs: list[tuple[int, int, float, int, str]],
    nli_model_name: str,
    device: str,
    batch_size: int = 32,
) -> tuple[list[PairDecision], float]:
    print(f"Loading NLI decision model {nli_model_name} on {device}...")
    t0 = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(nli_model_name)
    dtype = torch.float16 if device == "cuda" else torch.float32
    model = AutoModelForSequenceClassification.from_pretrained(
        nli_model_name, torch_dtype=dtype
    ).to(device)
    model.eval()
    ent_i, neu_i, con_i = resolve_label_indices(model.config.id2label)
    print(f"Model ready in {time.perf_counter() - t0:.2f}s | id2label={model.config.id2label}")

    # Build 2*N directed premise/hypothesis pairs
    premises: list[str] = []
    hypotheses: list[str] = []
    for i, j, *_ in pairs:
        a = invs[i].statement.strip()
        b = invs[j].statement.strip()
        premises.append(a)
        hypotheses.append(b)
        premises.append(b)
        hypotheses.append(a)

    t_inf = time.perf_counter()
    all_probs: list[np.ndarray] = []
    with torch.inference_mode():
        for start in range(0, len(premises), batch_size):
            enc = tokenizer(
                premises[start : start + batch_size],
                hypotheses[start : start + batch_size],
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            ).to(device)
            logits = model(**enc).logits.float()
            probs = torch.softmax(logits, dim=-1).cpu().numpy()
            all_probs.append(probs)
    probs_arr = np.vstack(all_probs)
    inf_sec = time.perf_counter() - t_inf
    print(
        f"Scored {len(pairs)} pairs ({len(premises)} directed NLI calls) "
        f"in {inf_sec:.2f}s ({len(premises)/max(inf_sec,1e-6):.1f} calls/s, "
        f"{1000*inf_sec/max(len(pairs),1):.1f} ms/pair)"
    )

    decisions: list[PairDecision] = []
    for k, (i, j, cos, shared, pool) in enumerate(pairs):
        p_ab = probs_arr[2 * k]
        p_ba = probs_arr[2 * k + 1]
        p_ent_ab, p_neu_ab, p_con_ab = float(p_ab[ent_i]), float(p_ab[neu_i]), float(p_ab[con_i])
        p_ent_ba, p_neu_ba, p_con_ba = float(p_ba[ent_i]), float(p_ba[neu_i]), float(p_ba[con_i])
        dec, conf, p_dup, p_con, p_sub_ab, p_sub_ba, p_sib = classify_pair(
            p_ent_ab, p_neu_ab, p_con_ab, p_ent_ba, p_neu_ba, p_con_ba
        )
        ra, rb = invs[i], invs[j]
        if ra.family and ra.family == rb.family:
            frel = f"same-family ({ra.family})"
        elif ra.family and rb.family:
            frel = f"cross-family ({ra.family} vs {rb.family})"
        elif ra.family or rb.family:
            frel = f"one-ungrouped ({ra.family or rb.family})"
        else:
            frel = "both-ungrouped"

        decisions.append(
            PairDecision(
                inv_a=ra.id,
                inv_b=rb.id,
                cosine=round(cos, 4),
                shared_files=shared,
                files_a=len(ra.files),
                files_b=len(rb.files),
                fam_a=ra.family,
                fam_b=rb.family,
                fam_relation=frel,
                pool=pool,
                p_ent_ab=round(p_ent_ab, 4),
                p_neu_ab=round(p_neu_ab, 4),
                p_con_ab=round(p_con_ab, 4),
                p_ent_ba=round(p_ent_ba, 4),
                p_neu_ba=round(p_neu_ba, 4),
                p_con_ba=round(p_con_ba, 4),
                p_duplicate=round(p_dup, 4),
                p_contradiction=round(p_con, 4),
                p_subsumes_ab=round(p_sub_ab, 4),
                p_subsumes_ba=round(p_sub_ba, 4),
                p_sibling=round(p_sib, 4),
                decision=dec,
                confidence=round(conf, 4),
                statement_a=ra.statement,
                statement_b=rb.statement,
            )
        )
    return decisions, inf_sec


def render_report(
    decisions: list[PairDecision],
    memory_root: Path,
    head_sha: str,
    emb_model: str,
    nli_model: str,
    device: str,
    inf_sec: float,
) -> str:
    counts: dict[str, int] = {}
    high_sim_counts: dict[str, int] = {}
    for d in decisions:
        counts[d.decision] = counts.get(d.decision, 0) + 1
        if d.cosine >= 0.85:
            high_sim_counts[d.decision] = high_sim_counts.get(d.decision, 0) + 1

    lines: list[str] = []
    lines.append("# AR Memory Bidirectional NLI Curation Decision Report")
    lines.append("")
    lines.append(f"- **Memory root:** `{memory_root}` (`{head_sha[:12]}`)")
    lines.append(f"- **Stage 1 Retriever:** `{emb_model}`")
    lines.append(f"- **Stage 2 Decision Model:** `{nli_model}` on `{device}`")
    lines.append(
        f"- **Pairs evaluated:** `{len(decisions)}` (`{2*len(decisions)}` directed NLI calls in `{inf_sec:.2f}s` = `{1000*inf_sec/max(len(decisions),1):.1f} ms/pair`)"
    )
    lines.append("")

    lines.append("## Decision Breakdown")
    lines.append("")
    lines.append("| Decision | All Evaluated Pairs | High-Cosine Pairs (`cos ≥ 0.85`) |")
    lines.append("| --- | ---: | ---: |")
    for label in [
        "DUPLICATE",
        "CONTRADICTION",
        "SUBSUMES (A=>B)",
        "SUBSUMES (B=>A)",
        "DISTINCT_SIBLING",
        "AMBIGUOUS_REVIEW",
    ]:
        lines.append(f"| `{label}` | **{counts.get(label, 0)}** | **{high_sim_counts.get(label, 0)}** |")
    lines.append("")

    # Spot-check on known benchmark pairs from Stage 1
    spot_ids = {
        ("INV-8MKBTB", "INV-GYCF1R"),
        ("INV-DZB7MC", "INV-ZCRMS7"),
        ("INV-3NAQA6", "INV-Q2VTFP"),
        ("INV-Q157G2", "INV-T1ZJXG"),
        ("INV-FQWZBE", "INV-T1ZJXG"),
        ("INV-MVYAQ0", "INV-ZJTNZY"),
        ("INV-115RDW8H", "INV-2E8MG43K"),
        ("INV-1B87DB", "INV-E20AY2"),
        ("INV-B1DZ6W", "INV-KA3FAN"),
        ("INV-4T6KSE", "INV-BCXFH9"),
    }
    spot = [
        d for d in decisions
        if (d.inv_a, d.inv_b) in spot_ids or (d.inv_b, d.inv_a) in spot_ids
    ]
    if spot:
        lines.append("## Calibration Spot-Check (Known Stage-1 Pairs)")
        lines.append("")
        lines.append("| Pair | Cos | Decision | `p_dup` | `p_sub` | `p_sib` | `p_con` | Family Relation |")
        lines.append("| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |")
        for d in sorted(spot, key=lambda x: -x.cosine):
            psub = max(d.p_subsumes_ab, d.p_subsumes_ba)
            lines.append(
                f"| `{d.inv_a}` ↔ `{d.inv_b}` | {d.cosine:.3f} | **{d.decision}** | "
                f"{d.p_duplicate:.2f} | {psub:.2f} | {d.p_sibling:.2f} | {d.p_contradiction:.2f} | {d.fam_relation} |"
            )
        lines.append("")

    def add_section(title: str, items: list[PairDecision], limit: int = 25) -> None:
        lines.append(f"## {title} (showing {min(len(items), limit)} of {len(items)})")
        lines.append("")
        for d in items[:limit]:
            lines.append(
                f"- **{d.decision}** (conf `{d.confidence:.2f}`, cos `{d.cosine:.3f}`, "
                f"A⇒B `E={d.p_ent_ab:.2f}/N={d.p_neu_ab:.2f}/C={d.p_con_ab:.2f}`, "
                f"B⇒A `E={d.p_ent_ba:.2f}/N={d.p_neu_ba:.2f}/C={d.p_con_ba:.2f}`) "
                f"| `{d.inv_a}` ↔ `{d.inv_b}` | {d.fam_relation} | shared files: `{d.shared_files}` (`{d.files_a}`/`{d.files_b}`)"
            )
            lines.append(f"  - `{d.inv_a}`: {d.statement_a}")
            lines.append(f"  - `{d.inv_b}`: {d.statement_b}")
        lines.append("")

    dups = sorted([d for d in decisions if d.decision == "DUPLICATE"], key=lambda x: -x.p_duplicate)
    cons = sorted([d for d in decisions if d.decision == "CONTRADICTION"], key=lambda x: (-x.shared_files, -x.p_contradiction))
    subs = sorted([d for d in decisions if d.decision.startswith("SUBSUMES")], key=lambda x: -x.confidence)
    sibs = sorted([d for d in decisions if d.decision == "DISTINCT_SIBLING" and d.cosine >= 0.85], key=lambda x: -x.cosine)
    ambs = sorted([d for d in decisions if d.decision == "AMBIGUOUS_REVIEW" and d.cosine >= 0.85], key=lambda x: -x.cosine)

    add_section("1. Confirmed True Duplicates (Mutual Entailment)", dups, limit=30)
    add_section("2. Flagged Contradictions (Sorted by Shared Files, then Confidence)", cons, limit=30)
    add_section("3. One-Way Subsumptions / Refinements", subs, limit=25)
    add_section("4. High-Cosine Pairs Correctly Cleared as Distinct Siblings (cos ≥ 0.85)", sibs, limit=20)
    add_section("5. Borderline High-Cosine Pairs Escalated to System-2 Review (cos ≥ 0.85)", ambs, limit=15)

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Bidirectional NLI curation decision audit")
    parser.add_argument("--memory-root", type=Path, required=True)
    parser.add_argument("--out-md", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    parser.add_argument("--emb-model", default="BAAI/bge-large-en-v1.5")
    parser.add_argument(
        "--nli-model",
        default="MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli",
    )
    parser.add_argument("--dup-cos", type=float, default=0.83)
    parser.add_argument("--tension-cos", type=float, default=0.78)
    parser.add_argument("--shared-file-cos", type=float, default=0.75)
    parser.add_argument("--max-pairs", type=int, default=450)
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    invs, _fams, _stats = load_records(args.memory_root)
    head = git_head(args.memory_root)
    cache_path = args.out_md.parent / "ar_memory_embeddings_cache.npz"
    embs = get_embeddings(invs, args.emb_model, device, cache_path, head)

    pairs = select_candidate_pairs(
        invs,
        embs,
        dup_cos=args.dup_cos,
        tension_cos=args.tension_cos,
        shared_file_cos=args.shared_file_cos,
        max_pairs=args.max_pairs,
    )
    pool_counts: dict[str, int] = {}
    for *_, pool in pairs:
        pool_counts[pool] = pool_counts.get(pool, 0) + 1
    print(f"Selected {len(pairs)} candidate pairs: {pool_counts}")

    decisions, inf_sec = run_nli(
        invs, pairs, args.nli_model, device=device, batch_size=args.batch_size
    )

    md = render_report(
        decisions,
        args.memory_root,
        head,
        args.emb_model,
        args.nli_model,
        device,
        inf_sec,
    )
    args.out_md.write_text(md, encoding="utf-8")
    args.out_json.write_text(
        json.dumps([asdict(d) for d in decisions], indent=2), encoding="utf-8"
    )
    print(f"Wrote {args.out_md} ({len(md)} bytes) and {args.out_json}")
    print("\n".join(md.splitlines()[:45]))


if __name__ == "__main__":
    main()
