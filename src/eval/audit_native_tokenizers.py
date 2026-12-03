#!/usr/bin/env python3
"""
Plan 002 Phase 1 — Exact Native Tokenizer Audit (`T1`, `T2`, Paired `T3`, Paired `T4`).

Replaces the Phase 1.3 DeBERTa-v3 screening proxy with exact native token counts
for `ModernBERT-large` (8k), `Qwen3-Reranker-0.6B` (32k), `DeBERTa-v3` (`ar-spec-relation-v4.1-winner`, 512),
and `bge-reranker-base` (`ar-family-router-v2-efc680322`, 512) across T1, T2, paired T3, and paired T4
(Plan 002 §3.3 & §5 Phase 1, DeepSeek B3, Opus C9).
"""

from __future__ import annotations

import argparse
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from transformers import AutoTokenizer  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
PROJECTS_ROOT = REPO_ROOT.parent
DEFAULT_DS_DIR = REPO_ROOT / "datasets" / "upstream_hunk_v2"
DEFAULT_OUT_DIR = REPO_ROOT / "reports" / "phase1"
AR_MEM_DIR = PROJECTS_ROOT / "ar-coordination" / "memory-repos" / "ar-agents-remember"
RH_MEM_DIR = PROJECTS_ROOT / "ar-coordination" / "memory-repos" / "ar-rh-proof-skeleton"

TOKENIZERS = [
    ("ModernBERT-large", "answerdotai/ModernBERT-large", 8192),
    ("Qwen3-Reranker-0.6B", "Qwen/Qwen3-Reranker-0.6B", 32768),
    ("DeBERTa-v3 (T3 v4.1)", str(REPO_ROOT / "models" / "ar-spec-relation-v4.1-winner"), 512),
    ("bge-reranker-base (T4 v2)", str(REPO_ROOT / "models" / "ar-family-router-v2-efc680322"), 512),
]


def percentile(sv: list[int], p: float) -> float:
    if not sv:
        return 0.0
    if len(sv) == 1:
        return float(sv[0])
    k = (len(sv) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    return float(sv[f] if f == c else sv[f] * (c - k) + sv[c] * (k - f))


def summarize(lens: list[int]) -> dict[str, Any]:
    if not lens:
        return {"n": 0}
    sv = sorted(lens)
    n = len(sv)
    return {
        "n": n,
        "p50": round(percentile(sv, 50), 1),
        "p90": round(percentile(sv, 90), 1),
        "p95": round(percentile(sv, 95), 1),
        "p99": round(percentile(sv, 99), 1),
        "max": int(sv[-1]),
        "le_512_pct": round(100.0 * sum(1 for x in sv if x <= 512) / n, 2),
        "le_2048_pct": round(100.0 * sum(1 for x in sv if x <= 2048) / n, 2),
        "le_8192_pct": round(100.0 * sum(1 for x in sv if x <= 8192) / n, 2),
        "le_32768_pct": round(100.0 * sum(1 for x in sv if x <= 32768) / n, 2),
        "gt_8192_n": sum(1 for x in sv if x > 8192),
        "gt_32768_n": sum(1 for x in sv if x > 32768),
    }


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def format_t1_input(r: dict[str, Any]) -> str:
    return f"{r['inv_text']}\n\n--- SCOPED CODE DIFF ---\n{r['diff_text']}"


def format_t2_input(r: dict[str, Any]) -> str:
    return f"File: {r['path']}\n--- UNEXPLAINED CODE HUNK ---\n{r['diff_text']}"


def format_inv_card(card: dict[str, Any]) -> str:
    lines = [f"Invariant: {card.get('id', '')} — {card.get('title', '')}"]
    if card.get("statement"):
        lines.append(f"Statement: {card['statement']}")
    if card.get("applicability"):
        lines.append(f"Applicability: {card['applicability']}")
    for k, hdr in (("conditions", "Conditions:"), ("exclusions", "Exclusions:")):
        vals = card.get(k) or []
        if vals:
            lines.append(hdr)
            lines.extend(f"- {v}" for v in vals)
    return "\n".join(lines)


def format_fam_card(card: dict[str, Any]) -> str:
    lines = [f"Family: {card.get('id', '')} — {card.get('title', '')}"]
    if card.get("guarantee"):
        lines.append(f"Guarantee: {card['guarantee']}")
    if card.get("routes"):
        lines.append("Routes: " + ", ".join(str(r) for r in card["routes"]))
    return "\n".join(lines)


def load_live_cards(mem_root: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    invs: dict[str, dict[str, Any]] = {}
    fams: dict[str, dict[str, Any]] = {}
    inv_dir = mem_root / "knowledge" / "invariants"
    fam_dir = mem_root / "knowledge" / "families"
    if inv_dir.exists():
        for p in sorted(inv_dir.glob("INV-*.json")):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                if d.get("id"):
                    invs[str(d["id"])] = d
            except Exception:
                pass
    if fam_dir.exists():
        for p in sorted(fam_dir.glob("FAM-*.json")):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                if d.get("id"):
                    fams[str(d["id"])] = d
            except Exception:
                pass
    return invs, fams


def build_t3_t4_pairs() -> dict[str, list[tuple[str, str]]]:
    pairs: dict[str, list[tuple[str, str]]] = {}
    ar_invs, ar_fams = load_live_cards(AR_MEM_DIR)
    rh_invs, rh_fams = load_live_cards(RH_MEM_DIR)

    v41_path = REPO_ROOT / "datasets" / "dataset_v4.1" / "all_records.json"
    if v41_path.exists():
        recs = json.loads(v41_path.read_text(encoding="utf-8"))
        pairs["T3_v41_statement_pairs"] = [
            (str(r.get("text_a", "")), str(r.get("text_b", ""))) for r in recs
        ]
        full_pairs = []
        for r in recs:
            ia = ar_invs.get(str(r.get("inv_a", "")))
            ib = ar_invs.get(str(r.get("inv_b", "")))
            if ia and ib:
                full_pairs.append((format_inv_card(ia), format_inv_card(ib)))
        pairs["T3_v41_live_full_cards"] = full_pairs

    for tag, invs, fams in (("AR", ar_invs, ar_fams), ("RH", rh_invs, rh_fams)):
        stmt_pairs = []
        full_pairs = []
        for fam in fams.values():
            members = fam.get("members") or []
            for iid in members:
                inv = invs.get(str(iid))
                if inv:
                    stmt_pairs.append((str(inv.get("statement", "")), str(fam.get("guarantee", ""))))
                    full_pairs.append((format_inv_card(inv), format_fam_card(fam)))
        pairs[f"T4_{tag}_stmt_vs_guarantee"] = stmt_pairs
        pairs[f"T4_{tag}_full_inv_vs_fam"] = full_pairs

    return pairs


def batch_lengths_single(tok: Any, texts: list[str], batch_size: int = 512) -> list[int]:
    out: list[int] = []
    for i in range(0, len(texts), batch_size):
        enc = tok(texts[i : i + batch_size], add_special_tokens=True, truncation=False, return_attention_mask=False)
        out.extend(len(ids) for ids in enc["input_ids"])
    return out


def batch_lengths_pairs(tok: Any, pairs: list[tuple[str, str]], batch_size: int = 512) -> list[int]:
    out: list[int] = []
    for i in range(0, len(pairs), batch_size):
        batch = pairs[i : i + batch_size]
        a = [x[0] for x in batch]
        b = [x[1] for x in batch]
        enc = tok(a, b, add_special_tokens=True, truncation=False, return_attention_mask=False)
        out.extend(len(ids) for ids in enc["input_ids"])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Native tokenizer retention audit across T1, T2, paired T3, paired T4.")
    ap.add_argument("--ds-dir", type=Path, default=DEFAULT_DS_DIR)
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = ap.parse_args()

    t1_pre = load_jsonl(args.ds_dir / "t1_train.jsonl") + load_jsonl(args.ds_dir / "t1_val.jsonl") + load_jsonl(args.ds_dir / "t1_cal.jsonl")
    t1_post = load_jsonl(args.ds_dir / "t1_post_cutoff_blind.jsonl")
    t1_rh = load_jsonl(args.ds_dir / "t1_rh_ood.jsonl")

    t2_pre = load_jsonl(args.ds_dir / "t2_train.jsonl") + load_jsonl(args.ds_dir / "t2_val.jsonl") + load_jsonl(args.ds_dir / "t2_cal.jsonl")
    t2_post = load_jsonl(args.ds_dir / "t2_post_cutoff_blind.jsonl")
    t2_rh = load_jsonl(args.ds_dir / "t2_rh_ood.jsonl")

    single_slices = {
        "T1_AR_pre_cutoff": [format_t1_input(r) for r in t1_pre],
        "T1_AR_post_blind": [format_t1_input(r) for r in t1_post],
        "T1_RH_ood": [format_t1_input(r) for r in t1_rh],
        "T2_AR_pre_cutoff": [format_t2_input(r) for r in t2_pre],
        "T2_AR_post_blind": [format_t2_input(r) for r in t2_post],
        "T2_RH_ood": [format_t2_input(r) for r in t2_rh],
    }
    pair_slices = build_t3_t4_pairs()

    results: dict[str, Any] = {}
    for label, model_id, cap in TOKENIZERS:
        print(f"Tokenizing with {label}...", flush=True)
        tok = AutoTokenizer.from_pretrained(model_id, local_files_only=True)
        per_slice = {}
        for sname, texts in single_slices.items():
            per_slice[sname] = summarize(batch_lengths_single(tok, texts))
        for sname, plist in pair_slices.items():
            per_slice[sname] = summarize(batch_lengths_pairs(tok, plist))
        rel_id = model_id if not model_id.startswith("/") else str(Path(model_id).relative_to(REPO_ROOT))
        results[label] = {"model_id": rel_id, "context_cap": cap, "slices": per_slice}

    report = {
        "schema": "plan002-native-tokenizer-audit/v1.1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": "datasets/upstream_hunk_v2",
        "results": results,
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "native_tokenizer_audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md = [
        "# Plan 002 Phase 1 — Native Tokenizer Retention Audit (`T1`, `T2`, Paired `T3`, Paired `T4`)",
        "",
        f"- **Generated:** `{report['generated_at']}`",
        "- **Backbones:** `ModernBERT-large` (8k), `Qwen3-Reranker-0.6B` (32k), `DeBERTa-v3` (`ar-spec-relation-v4.1-winner`, 512), `bge-reranker-base` (`ar-family-router-v2-efc680322`, 512)",
        "- **Inputs:** `datasets/upstream_hunk_v2/` (`T1`/`T2`), `datasets/dataset_v4.1/all_records.json` + live `ar-agents-remember` / `ar-rh-proof-skeleton` cards (`T3`/`T4`).",
        "",
        "| Tokenizer | Slice | N | p50 | p90 | p95 | p99 | max | `<= 512` | `<= 2048` | **`<= 8192`** | **`<= 32768`** |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, info in results.items():
        for sname, st in info["slices"].items():
            if not st.get("n"):
                continue
            md.append(
                f"| `{label}` | `{sname}` | {st['n']} | {st['p50']} | {st['p90']} | {st['p95']} | {st['p99']} | {st['max']} | "
                f"{st['le_512_pct']}% | {st['le_2048_pct']}% | **{st['le_8192_pct']}%** | **{st['le_32768_pct']}%** |"
            )
    (args.out_dir / "native_tokenizer_audit.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Wrote {args.out_dir / 'native_tokenizer_audit.md'}")


if __name__ == "__main__":
    main()
