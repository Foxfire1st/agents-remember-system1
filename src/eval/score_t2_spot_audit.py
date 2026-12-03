#!/usr/bin/env python3
"""Score the blind double-graded N=50 Task 2 reconstruction spot audit (Plan 002 §5 Phase 1)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
DS_DIR = REPO_ROOT / "datasets" / "upstream_hunk_v2"
OUT_DIR = REPO_ROOT / "reports" / "phase1"


def cohens_kappa(y1: list[int], y2: list[int]) -> float:
    n = len(y1)
    assert n == len(y2) and n > 0
    po = sum(a == b for a, b in zip(y1, y2)) / n
    p1_1 = sum(a == 1 for a in y1) / n
    p2_1 = sum(b == 1 for b in y2) / n
    pe = p1_1 * p2_1 + (1 - p1_1) * (1 - p2_1)
    if pe >= 1.0:
        return 1.0
    return (po - pe) / (1.0 - pe)


def binary_metrics(y_true: list[int], y_pred: list[int]) -> dict[str, Any]:
    tp = sum(t == 1 and p == 1 for t, p in zip(y_true, y_pred))
    tn = sum(t == 0 and p == 0 for t, p in zip(y_true, y_pred))
    fp = sum(t == 0 and p == 1 for t, p in zip(y_true, y_pred))
    fn = sum(t == 1 and p == 0 for t, p in zip(y_true, y_pred))
    n = len(y_true)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {
        "n": n,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": round((tp + tn) / n, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "kappa": round(cohens_kappa(y_true, y_pred), 4),
    }


def main() -> None:
    blind = {r["audit_idx"]: r for r in json.loads((DS_DIR / "t2_reconstruction_audit_50_blind.json").read_text())}
    key = {r["audit_idx"]: r for r in json.loads((DS_DIR / "t2_reconstruction_audit_50_key.json").read_text())}
    ga = {r["audit_idx"]: r for r in json.loads((OUT_DIR / "t2_grader_a_blind_v2.json").read_text())}
    gb = {r["audit_idx"]: r for r in json.loads((OUT_DIR / "t2_grader_b_blind_v2.json").read_text())}

    idxs = sorted(key.keys())
    assert len(idxs) == 50
    y_true = [int(key[i]["label"]) for i in idxs]
    y_a = [int(ga[i]["pred"]) for i in idxs]
    y_b = [int(gb[i]["pred"]) for i in idxs]

    ab_agree = sum(a == b for a, b in zip(y_a, y_b))
    ab_kappa = cohens_kappa(y_a, y_b)

    # Consensus subset (where A == B)
    cons_idx = [i for i in idxs if ga[i]["pred"] == gb[i]["pred"]]
    y_true_cons = [int(key[i]["label"]) for i in cons_idx]
    y_cons = [int(ga[i]["pred"]) for i in cons_idx]

    # Breakdown by positive_source + file_locator stratum
    by_src: dict[str, dict[str, int]] = {}
    for i in idxs:
        raw_src = str(key[i]["positive_source"])
        if raw_src == "author" and key[i].get("only_file_locator"):
            src = "author (file_locator_only)"
        elif raw_src == "author":
            src = "author (symbol/line)"
        else:
            src = raw_src
        d = by_src.setdefault(src, {"n": 0, "a_match": 0, "b_match": 0, "both_match": 0, "both_disagree_key": 0})
        t = int(key[i]["label"])
        a = int(ga[i]["pred"])
        b = int(gb[i]["pred"])
        d["n"] += 1
        d["a_match"] += int(a == t)
        d["b_match"] += int(b == t)
        d["both_match"] += int(a == t and b == t)
        d["both_disagree_key"] += int(a != t and b != t)

    disagreements = []
    for i in idxs:
        t = int(key[i]["label"])
        a = int(ga[i]["pred"])
        b = int(gb[i]["pred"])
        if not (a == b == t):
            disagreements.append(
                {
                    "audit_idx": i,
                    "path": blind[i]["path"],
                    "key_label": t,
                    "positive_source": key[i]["positive_source"],
                    "linked_inv_ids": key[i]["linked_inv_ids"],
                    "grader_a": a,
                    "grader_a_reason": ga[i]["reason"],
                    "grader_b": b,
                    "grader_b_reason": gb[i]["reason"],
                }
            )

    summary = {
        "schema": "plan002-t2-reconstruction-spot-audit/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "n": 50,
        "inter_rater": {
            "agreement_n": ab_agree,
            "agreement_rate": round(ab_agree / 50, 4),
            "cohens_kappa": round(ab_kappa, 4),
            "grader_a_pos": sum(y_a),
            "grader_b_pos": sum(y_b),
            "key_pos": sum(y_true),
        },
        "grader_a_vs_reconstructed_key": binary_metrics(y_true, y_a),
        "grader_b_vs_reconstructed_key": binary_metrics(y_true, y_b),
        "consensus_ab_vs_reconstructed_key": binary_metrics(y_true_cons, y_cons),
        "by_positive_source": by_src,
        "disagreements_count": len(disagreements),
        "disagreements": disagreements,
    }
    (OUT_DIR / "t2_reconstruction_spot_audit.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    src_counts_str = ", ".join(f"{d['n']} `{src}`" for src, d in sorted(by_src.items()))
    md = [
        "# Plan 002 Phase 1 (v2) — Strictly Blind Double-Graded `N = 50` Task 2 Reconstruction Spot Audit",
        "",
        f"- **Generated:** `{summary['generated_at']}`",
        f"- **Blindness Guarantee (`Opus B3`):** Input file `datasets/upstream_hunk_v2/t2_reconstruction_audit_50_blind.json` contains **ONLY `{{audit_idx, path, diff_text}}`** (0 IDs, 0 features, 0 metadata).",
        f"- **Sample:** `50` symmetrically filtered (covered, non-`deleteOnly`) pre-cutoff `T2` hunks (`25` `NEEDS_INVARIANT` sampled proportionally across strata, `25` `no_invariant`; breakdown: {src_counts_str}) graded independently by **Grader A** (`flash`) and **Grader B** (`inherit`).",
        "",
        "## 1. Headline Label-Fidelity & Inter-Rater Metrics (`Opus C10`)",
        "",
        f"- **Headline Label Fidelity (A=B Consensus vs Reconstructed Key, `n={len(cons_idx)}`):** **`{100*summary['consensus_ab_vs_reconstructed_key']['accuracy']:.1f}%` accuracy**, **Cohen's $\\kappa = {summary['consensus_ab_vs_reconstructed_key']['kappa']:.4f}$** (Grader A vs Key: `{100*summary['grader_a_vs_reconstructed_key']['accuracy']:.1f}%`, $\\kappa = {summary['grader_a_vs_reconstructed_key']['kappa']:.4f}$; Grader B vs Key: `{100*summary['grader_b_vs_reconstructed_key']['accuracy']:.1f}%`, $\\kappa = {summary['grader_b_vs_reconstructed_key']['kappa']:.4f}$).",
        f"- **Inter-Rater Agreement (Grader A vs Grader B):** `{ab_agree}/50` (`{100*ab_agree/50:.1f}%`), Cohen's $\\kappa = {ab_kappa:.4f}$.",
        "",
        "| Comparison | N | TP | TN | FP | FN | Accuracy | Precision | Recall | F1 | Cohen's $\\kappa$ |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, m in (
        ("Grader A vs Reconstructed Key", summary["grader_a_vs_reconstructed_key"]),
        ("Grader B vs Reconstructed Key", summary["grader_b_vs_reconstructed_key"]),
        ("A=B Consensus vs Reconstructed Key", summary["consensus_ab_vs_reconstructed_key"]),
    ):
        md.append(
            f"| {name} | {m['n']} | {m['tp']} | {m['tn']} | {m['fp']} | {m['fn']} | "
            f"**{100*m['accuracy']:.1f}%** | {100*m['precision']:.1f}% | {100*m['recall']:.1f}% | {m['f1']:.4f} | **{m['kappa']:.4f}** |"
        )
    md += [
        "",
        "## 2. Fidelity by Reconstructed Source (`author` vs `attach` vs `none`)",
        "",
        "| `positive_source` | N | Grader A Match | Grader B Match | Both Match Key | Both Disagree With Key |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for src, d in sorted(by_src.items()):
        md.append(
            f"| `{src}` | {d['n']} | {d['a_match']}/{d['n']} ({100*d['a_match']/d['n']:.1f}%) | "
            f"{d['b_match']}/{d['n']} ({100*d['b_match']/d['n']:.1f}%) | "
            f"**{d['both_match']}/{d['n']} ({100*d['both_match']/d['n']:.1f}%)** | {d['both_disagree_key']}/{d['n']} |"
        )
    md += [
        "",
        "## 3. All Disagreements (A ≠ B or Either ≠ Reconstructed Key)",
        "",
        "| `#` | Path | Key (`source`) | A | B | Grader A Reason | Grader B Reason |",
        "|---:|---|---|---:|---:|---|---|",
    ]
    for d in disagreements:
        md.append(
            f"| {d['audit_idx']} | `{d['path']}` | `{d['key_label']}` (`{d['positive_source']}`) | "
            f"{d['grader_a']} | {d['grader_b']} | {d['grader_a_reason']} | {d['grader_b_reason']} |"
        )
    (OUT_DIR / "t2_reconstruction_spot_audit.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "disagreements"}, indent=2))


if __name__ == "__main__":
    main()
