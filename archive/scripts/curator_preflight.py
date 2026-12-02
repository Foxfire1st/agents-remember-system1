#!/usr/bin/env python3
"""
Local Curator Preflight Prototype (`curator_preflight.py`).

Composes all three stages on the local RX 7900 XTX (100% offline):
  Stage 1: BAAI/bge-large-en-v1.5         -> instant top-K retrieval over 1,518 live invariants + 119 live families
  Stage 2a: AR-Family-Router-v1 (Exp B)   -> calibrated P(belongs_to_family) for top-8 families
  Stage 2b: AR-Spec-Relation-v2 (Exp C v2)-> calibrated 5-class relation vs top-10 neighbor invariants:
              COEXISTS | CLARIFY_DUP | DRAFT_STRONGER | EXISTING_STRONGER | CONFLICTS_REPLACES

Usage:
  # Run built-in 8-scenario realistic Curator demo:
  HF_HUB_OFFLINE=1 .venv-rocm/bin/python curator_preflight.py --demo

  # Preflight a single candidate invariant statement:
  HF_HUB_OFFLINE=1 .venv-rocm/bin/python curator_preflight.py --draft "Your proposed invariant statement..."
"""

from __future__ import annotations

import argparse
import glob
import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
from sentence_transformers import SentenceTransformer
from transformers import AutoModelForSequenceClassification, AutoTokenizer

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_MEMORY_ROOT = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember")
FAMILY_MODEL_DIR = SCRIPT_DIR / "models" / "ar-family-router-v1"
SPEC_MODEL_DIR = SCRIPT_DIR / "models" / "ar-spec-relation-v2"
EMB_MODEL_NAME = "BAAI/bge-large-en-v1.5"

# Map raw model labels (where A=draft, B=existing) to Curator-facing labels
RAW_LABELS = [
    "COEXISTS",
    "CLARIFY_DUP",
    "DRAFT_STRONGER",
    "EXISTING_STRONGER",
    "CONFLICTS_REPLACES",
]


@dataclass
class CorpusIndex:
    head_sha: str
    inv_ids: list[str]
    inv_stmts: list[str]
    inv_fams: list[list[str]]
    inv_embs: np.ndarray
    fam_ids: list[str]
    fam_titles: list[str]
    fam_texts: list[str]
    fam_embs: np.ndarray


def git_head(repo: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
        ).strip()
    except Exception:
        return "unknown"


def load_or_build_index(
    memory_root: Path, emb_model: SentenceTransformer, cache_path: Path
) -> CorpusIndex:
    head = git_head(memory_root)
    fam_ids, fam_titles, fam_texts = [], [], []
    inv_to_fams: dict[str, list[str]] = {}

    for p in sorted(glob.glob(str(memory_root / "knowledge" / "families" / "*.json"))):
        doc = json.loads(Path(p).read_text(encoding="utf-8"))
        if doc.get("status") == "retired":
            continue
        fid = str(doc["id"])
        title = str(doc.get("title") or "").strip()
        guar = str(doc.get("guarantee") or "").strip()
        fam_ids.append(fid)
        fam_titles.append(title)
        fam_texts.append(f"Family: {title}\nGuarantee: {guar}".strip())
        for m in doc.get("members") or []:
            inv_to_fams.setdefault(str(m), []).append(fid)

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

    if cache_path.exists():
        data = np.load(cache_path, allow_pickle=False)
        if (
            str(data["head_sha"]) == head
            and list(data["inv_ids"]) == inv_ids
            and list(data["fam_ids"]) == fam_ids
        ):
            return CorpusIndex(
                head_sha=head,
                inv_ids=inv_ids,
                inv_stmts=inv_stmts,
                inv_fams=inv_fams,
                inv_embs=data["inv_embs"],
                fam_ids=fam_ids,
                fam_titles=fam_titles,
                fam_texts=fam_texts,
                fam_embs=data["fam_embs"],
            )

    t0 = time.perf_counter()
    inv_embs = emb_model.encode(
        inv_stmts, batch_size=64, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
    ).astype(np.float32)
    fam_embs = emb_model.encode(
        fam_texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
    ).astype(np.float32)
    np.savez(
        cache_path,
        head_sha=np.array(head),
        inv_ids=np.array(inv_ids),
        fam_ids=np.array(fam_ids),
        inv_embs=inv_embs,
        fam_embs=fam_embs,
    )
    print(f"Built & cached preflight index ({len(inv_ids)} invs, {len(fam_ids)} fams) in {time.perf_counter()-t0:.1f}s")
    return CorpusIndex(
        head_sha=head,
        inv_ids=inv_ids,
        inv_stmts=inv_stmts,
        inv_fams=inv_fams,
        inv_embs=inv_embs,
        fam_ids=fam_ids,
        fam_titles=fam_titles,
        fam_texts=fam_texts,
        fam_embs=fam_embs,
    )


class CuratorPreflightEngine:
    def __init__(self, memory_root: Path, device: str | None = None, spec_dtype: str = "fp16"):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        t0 = time.perf_counter()
        self.emb_model = SentenceTransformer(EMB_MODEL_NAME, device=self.device)
        self.index = load_or_build_index(
            memory_root, self.emb_model, SCRIPT_DIR / "preflight_index_cache.npz"
        )

        # Load AR-Family-Router-v1 (bf16 on GPU -> ~1.8 ms/pair)
        self.fam_tok = AutoTokenizer.from_pretrained(FAMILY_MODEL_DIR)
        self.fam_mod = AutoModelForSequenceClassification.from_pretrained(
            FAMILY_MODEL_DIR, dtype=torch.bfloat16 if self.device == "cuda" else torch.float32
        ).to(self.device)
        self.fam_mod.eval()

        # Load AR-Spec-Relation-v2 (inference-only: test fp16/bf16 vs fp32)
        self.spec_tok = AutoTokenizer.from_pretrained(SPEC_MODEL_DIR)
        s_dtype = torch.float32
        if self.device == "cuda":
            if spec_dtype == "fp16":
                s_dtype = torch.float16
            elif spec_dtype == "bf16":
                s_dtype = torch.bfloat16
        self.spec_mod = AutoModelForSequenceClassification.from_pretrained(
            SPEC_MODEL_DIR, dtype=s_dtype
        ).to(self.device)
        self.spec_mod.eval()
        self.spec_dtype = str(s_dtype)
        self.boot_sec = time.perf_counter() - t0

        # Warm up GPU kernels once so query latency reflects steady-state serving
        _ = self.preflight("Warmup sentence for GPU kernel initialization.", top_k_invs=2, top_k_fams=2)

    def preflight(
        self,
        draft_statement: str,
        *,
        top_k_invs: int = 8,
        top_k_fams: int = 15,
        min_collision_cosine: float = 0.74,
        exclude_inv_ids: set[str] | None = None,
    ) -> dict[str, Any]:
        exclude = exclude_inv_ids or set()
        t_total = time.perf_counter()

        # Stage 1: Embed query + vector search
        t0 = time.perf_counter()
        q_emb = self.emb_model.encode(
            [draft_statement], normalize_embeddings=True, show_progress_bar=False, convert_to_numpy=True
        )[0].astype(np.float32)
        inv_sims = self.index.inv_embs @ q_emb
        fam_sims = self.index.fam_embs @ q_emb

        inv_order = [i for i in np.argsort(-inv_sims).tolist() if self.index.inv_ids[i] not in exclude][:top_k_invs]
        fam_order = np.argsort(-fam_sims)[:top_k_fams].tolist()
        ms_embed = 1000.0 * (time.perf_counter() - t0)

        # Stage 2a: Family Router (AR-Family-Router-v1)
        t1 = time.perf_counter()
        with torch.inference_mode():
            f_enc = self.fam_tok(
                [draft_statement] * len(fam_order),
                [self.index.fam_texts[j] for j in fam_order],
                padding=True,
                truncation=True,
                max_length=384,
                return_tensors="pt",
            ).to(self.device)
            f_logits = self.fam_mod(**f_enc).logits.squeeze(-1).float()
            f_probs = torch.sigmoid(f_logits).cpu().numpy().tolist()
        ms_fam = 1000.0 * (time.perf_counter() - t1)

        fam_ranked = sorted(
            [
                {
                    "id": self.index.fam_ids[j],
                    "title": self.index.fam_titles[j],
                    "prob": round(float(p), 4),
                    "cosine": round(float(fam_sims[j]), 4),
                }
                for j, p in zip(fam_order, f_probs)
            ],
            key=lambda x: -x["prob"],
        )
        top_fam = fam_ranked[0] if fam_ranked else None
        if top_fam and top_fam["prob"] >= 0.70:
            fam_action = "JOIN_FAMILY"
        elif top_fam and top_fam["prob"] >= 0.35:
            fam_action = "REVIEW_FAMILY"
        else:
            fam_action = "UNGROUPED_OR_NEW"

        # Stage 2b: Spec-Relation (AR-Spec-Relation-v2)
        t2 = time.perf_counter()
        with torch.inference_mode():
            s_enc = self.spec_tok(
                [draft_statement] * len(inv_order),
                [self.index.inv_stmts[i] for i in inv_order],
                padding=True,
                truncation=True,
                max_length=384,
                return_tensors="pt",
            ).to(self.device)
            s_logits = self.spec_mod(**s_enc).logits.float()
            s_probs = torch.softmax(s_logits, dim=-1).cpu().numpy()
        ms_spec = 1000.0 * (time.perf_counter() - t2)
        ms_total = 1000.0 * (time.perf_counter() - t_total)

        if not np.all(np.isfinite(s_probs)):
            raise RuntimeError(f"Non-finite probabilities from spec model ({self.spec_dtype})!")

        neighbors = []
        for idx, p_vec in zip(inv_order, s_probs.tolist()):
            pred_i = int(np.argmax(p_vec))
            p_action = 1.0 - p_vec[0]
            neighbors.append(
                {
                    "inv_id": self.index.inv_ids[idx],
                    "families": self.index.inv_fams[idx],
                    "relation": RAW_LABELS[pred_i],
                    "confidence": round(float(p_vec[pred_i]), 4),
                    "p_action": round(float(p_action), 4),
                    "cosine": round(float(inv_sims[idx]), 4),
                    "probs": {RAW_LABELS[k]: round(float(p_vec[k]), 4) for k in range(len(RAW_LABELS))},
                    "existing_statement": self.index.inv_stmts[idx],
                }
            )

        # Filter to meaningful collisions (semantic proximity floor + non-COEXISTS) and rank by p_action * cosine
        collisions = sorted(
            [
                n
                for n in neighbors
                if n["relation"] != "COEXISTS"
                and n["p_action"] >= 0.55
                and n["cosine"] >= min_collision_cosine
            ],
            key=lambda x: -(x["p_action"] * x["cosine"]),
        )

        # Synthesize top-level Curator verdict + 1-line guidance
        if collisions:
            top = collisions[0]
            rel = top["relation"]
            if rel == "CLARIFY_DUP":
                verdict = "DUPLICATE_DO_NOT_MINT"
                guidance = (
                    f"Likely duplicate of {top['inv_id']} (P(action)={top['p_action']:.2f}, "
                    f"dup={top['probs']['CLARIFY_DUP']:.2f}). Revise/clarify {top['inv_id']} instead of minting a new invariant."
                )
            elif rel == "CONFLICTS_REPLACES":
                verdict = "CONFLICT_OR_REPLACE"
                guidance = (
                    f"Conflicts with / replaces {top['inv_id']} (P(action)={top['p_action']:.2f}, "
                    f"conf={top['probs']['CONFLICTS_REPLACES']:.2f}). Either update {top['inv_id']} with effect=replace or resolve the conflict."
                )
            elif rel == "DRAFT_STRONGER":
                verdict = "STRENGTHEN_EXISTING"
                guidance = (
                    f"Your draft strengthens {top['inv_id']} (P(action)={top['p_action']:.2f}, "
                    f"draft>existing={top['probs']['DRAFT_STRONGER']:.2f}). Revise {top['inv_id']} with effect=strengthen instead of creating a sibling."
                )
            else:  # EXISTING_STRONGER
                verdict = "ALREADY_SUBSUMED_OR_WEAKENS"
                guidance = (
                    f"Existing {top['inv_id']} already subsumes your draft (or your draft weakens it; "
                    f"P(action)={top['p_action']:.2f}, existing>draft={top['probs']['EXISTING_STRONGER']:.2f}). Inspect {top['inv_id']} before adding."
                )
        else:
            if fam_action == "JOIN_FAMILY" and top_fam is not None:
                verdict = "NOVEL_JOIN_FAMILY"
                guidance = (
                    f"No rule collisions detected (all top-{top_k_invs} neighbors COEXISTS). "
                    f"Mint new invariant and attach to {top_fam['id']} ({top_fam['title']!r}, P={top_fam['prob']:.2f})."
                )
            else:
                verdict = "NOVEL_CLEAN"
                extra = (
                    f" Closest family for optional review: {top_fam['id']} (P={top_fam['prob']:.2f})."
                    if top_fam and fam_action == "REVIEW_FAMILY"
                    else ""
                )
                guidance = f"No rule collisions detected; safe to mint as a new ungrouped invariant (or open a new family).{extra}"

        return {
            "verdict": verdict,
            "guidance": guidance,
            "latency_ms": {
                "embed_search": round(ms_embed, 1),
                "family_router": round(ms_fam, 1),
                "spec_relation": round(ms_spec, 1),
                "total": round(ms_total, 1),
            },
            "family_decision": {
                "action": fam_action,
                "recommended": top_fam,
                "top3": fam_ranked[:3],
            },
            "collisions": collisions[:3],
            "top_neighbor_if_clean": neighbors[0] if (not collisions and neighbors) else None,
        }


DEMO_SCENARIOS = [
    (
        "1. Brand-new BUG-L79 invariant (not in store yet — should be NOVEL / join knowledge_read family!)",
        "knowledge_read accepts an omitted memoryRoot whenever repo_id or contractPath is supplied, resolving the configured or contract-paired memory root server-side while keeping explicit memoryRoot as an override, and defaults compact=true on impact and dependent views.",
        set(),
    ),
    (
        "2. Brand-new Row-815 Explainer video Range invariant (not in store yet — should be NOVEL_JOIN_FAMILY canvas/media!)",
        "The canvas page_asset route advertises Accept-Ranges: bytes and serves HTTP 206 Partial Content or 416 Range Not Satisfiable using serving.media.parse_range while preserving every security header from canvas.policy.asset_headers.",
        set(),
    ),
    (
        "3. Accidental rephrased duplicate of existing private staging index rule (should catch INV-DZB7MC / INV-ZCRMS7!)",
        "If validation raises an exception while validating a staged tree in a dry run, the private staging index is discarded so the real Git index stays untouched and the named error propagates.",
        set(),
    ),
    (
        "4. Silent threshold conflict on pyproject.toml budget (should catch CONFLICT with INV-3NAQA6!)",
        "The root pyproject.toml declares integration_case_budget = 4000.",
        set(),
    ),
    (
        "5. Parallel NEW config budget in pyproject.toml (TRAP — should be NOVEL / COEXISTS with 10500/2000!)",
        "The root pyproject.toml declares e2e_case_budget = 350.",
        set(),
    ),
    (
        "6. Strengthening an existing rule (adding a new refusal condition to retirement — should catch DRAFT_STRONGER!)",
        "Retirement readiness refuses open work of the master's leaves, unfinished or unreadable operations of the master's own enclosure, and any unarchived explainer workspace under that master, while older-layout reports remain facts with status and phase.",
        set(),
    ),
    (
        "7. Weakening / subset already subsumed by existing rule (should catch EXISTING_STRONGER / DUPLICATE!)",
        "The packaged contract selects the Paseo host release version.",
        set(),
    ),
    (
        "8. Real ungrouped invariant tested for family routing (INV-NVWE26 — low cosine 0.68 to FAM-V8AH28!)",
        "Rule-8 row: caller context, done/refused(code)/state outcome, target role, unknown values as-is.",
        {"INV-NVWE26"},
    ),
]


def run_demo(engine: CuratorPreflightEngine, out_md: Path, out_json: Path) -> None:
    results = []
    lines = [
        "# Curator Preflight Engine — Live End-to-End Prototype Demo",
        "",
        f"- **Device:** `{engine.device}` | **Spec model dtype:** `{engine.spec_dtype}` | **Boot time:** `{engine.boot_sec:.2f}s`",
        f"- **Indexed live store:** `{len(engine.index.inv_ids)}` invariants, `{len(engine.index.fam_ids)}` families (`{engine.index.head_sha[:12]}`)",
        "",
        "## Summary Table",
        "",
        "| # | Scenario | Verdict | Top Collision (if any) | Recommended Family | Total Latency |",
        "| --- | --- | --- | --- | --- | ---: |",
    ]

    for idx, (title, draft, excl) in enumerate(DEMO_SCENARIOS, 1):
        res = engine.preflight(draft, exclude_inv_ids=excl)
        results.append({"scenario": title, "draft": draft, "result": res})
        col = res["collisions"][0] if res["collisions"] else None
        col_str = f"`{col['inv_id']}` ({col['relation']}, `P={col['p_action']:.2f}`)" if col else "*(none — clean)*"
        fam = res["family_decision"]["recommended"]
        fam_str = (
            f"`{fam['id']}` (`P={fam['prob']:.2f}`, {res['family_decision']['action']})"
            if fam
            else "none"
        )
        lines.append(
            f"| {idx} | {title.split('(', 1)[0].strip()} | **`{res['verdict']}`** | {col_str} | {fam_str} | **{res['latency_ms']['total']:.1f} ms** |"
        )

    avg_ms = sum(r["result"]["latency_ms"]["total"] for r in results) / len(results)
    lines.append("")
    lines.append(f"**Average end-to-end preflight latency across all 8 scenarios: `{avg_ms:.1f} ms`**")
    lines.append("")
    lines.append("## Detailed Preflight Outputs")
    lines.append("")
    for r in results:
        res = r["result"]
        lines.append(f"### {r['scenario']}")
        lines.append(f"- **Draft:** {r['draft']}")
        lines.append(f"- **Verdict:** **`{res['verdict']}`** (`{res['latency_ms']['total']:.1f} ms` = embed `{res['latency_ms']['embed_search']:.1f}` + family `{res['latency_ms']['family_router']:.1f}` + spec `{res['latency_ms']['spec_relation']:.1f}`)")
        lines.append(f"- **Guidance:** {res['guidance']}")
        fam = res["family_decision"]["recommended"]
        if fam:
            lines.append(f"- **Top family:** `{fam['id']}` — *{fam['title']}* (`P={fam['prob']:.3f}`, cos `{fam['cosine']:.3f}`, action `{res['family_decision']['action']}`)")
        if res["collisions"]:
            for c in res["collisions"]:
                lines.append(
                    f"- **Collision `{c['inv_id']}`:** `{c['relation']}` (`conf={c['confidence']:.2f}`, `P(action)={c['p_action']:.2f}`, cos `{c['cosine']:.3f}`, fams `{c['families']}`)"
                )
                lines.append(f"  - Existing: {c['existing_statement'][:220]}")
        elif res["top_neighbor_if_clean"]:
            n = res["top_neighbor_if_clean"]
            lines.append(
                f"- **Closest neighbor (cleared `COEXISTS`):** `{n['inv_id']}` (`P(COEX)={n['probs']['COEXISTS']:.2f}`, cos `{n['cosine']:.3f}`): {n['existing_statement'][:180]}"
            )
        lines.append("")

    out_md.write_text("\n".join(lines), encoding="utf-8")
    out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("\n".join(lines[:22]))
    print(f"\nFull report written to {out_md}")


def main() -> None:
    parser = argparse.ArgumentParser(description="AR Local Curator Preflight Prototype")
    parser.add_argument("--memory-root", type=Path, default=DEFAULT_MEMORY_ROOT)
    parser.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto")
    parser.add_argument("--spec-dtype", choices=["fp16", "bf16", "fp32"], default="fp16")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--draft", type=str, default=None)
    args = parser.parse_args()

    dev = None if args.device == "auto" else args.device
    engine = CuratorPreflightEngine(args.memory_root, device=dev, spec_dtype=args.spec_dtype)
    if args.demo or not args.draft:
        suffix = f"_{engine.device}"
        run_demo(
            engine,
            SCRIPT_DIR / f"curator_preflight_demo_report{suffix}.md",
            SCRIPT_DIR / f"curator_preflight_demo_results{suffix}.json",
        )
    else:
        res = engine.preflight(args.draft)
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
