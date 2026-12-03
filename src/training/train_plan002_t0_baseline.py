#!/usr/bin/env python3
"""
Plan 002 Phase 2 Step 2.1 — Fair Deterministic Baseline (`A2+T0`).

Trains strictly on `datasets/upstream_hunk_v1/{t1,t2}_train.jsonl`, selects model/hyperparams
on `val`, calibrates Leaf-Clustered Split CRC (`alpha_FN = 0.05`) strictly on `cal`, and
evaluates `val`, `post_cutoff_blind` (all & `item_clean`), and `rh_ood` zero-shot:
  1. `T0-Struct-HGB`: HistGradientBoostingClassifier on pure deterministic `features{}`
  2. `T0-Struct-LR`:  Standardized LogisticRegression on pure deterministic `features{}`
  3. `T0-TFIDF-LR`:   Word+char TF-IDF + structural features + LogisticRegression (non-neural text bar)

Credited strictly to Arm `A2+T0` (`Opus C1`). Neural models MUST clearly beat `A2+T0`
on non-`deleteOnly` noise compression at CRC `alpha_FN = 0.05` to justify neural serving!
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder, StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src" / "eval"))
from plan002_crc_metrics import calibrate_leaf_crc, evaluate_split, select_action_threshold_val  # noqa: E402

DS_DIR = REPO_ROOT / "datasets" / "upstream_hunk_v2"
OUT_DIR = REPO_ROOT / "reports" / "phase2"

T1_NUM_FEATS = [
    "all_doc_files",
    "all_test_files",
    "any_code_file",
    "comment_or_ws_only",
    "delete_only_all",
    "diff_chars",
    "inv_chars",
    "inv_is_retired",
    "lines_added",
    "lines_removed",
    "n_files_touched",
    "n_hunks",
    "n_proof_anchors",
    "n_realize_anchors",
    "n_total_file_hunks",
    "symbol_overlap_hits",
]

T2_NUM_FEATS = [
    "comment_or_ws_only",
    "diff_chars",
    "is_doc_file",
    "is_test_file",
    "lines_added",
    "lines_removed",
]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def extract_struct_features(
    rows: list[dict[str, Any]],
    task: str,
    ext_enc: OneHotEncoder | None = None,
    fit: bool = False,
) -> tuple[np.ndarray, OneHotEncoder | None]:
    keys = T1_NUM_FEATS if task == "t1" else T2_NUM_FEATS
    mat = np.zeros((len(rows), len(keys) + 3), dtype=np.float32)
    for i, r in enumerate(rows):
        f = r.get("features") or {}
        for j, k in enumerate(keys):
            v = f.get(k, 0)
            mat[i, j] = float(int(v) if isinstance(v, bool) else (v or 0.0))
        # Derived log/ratio deterministic structural features
        la = float(f.get("lines_added", 0) or 0)
        lr = float(f.get("lines_removed", 0) or 0)
        dc = float(f.get("diff_chars", 0) or 0)
        mat[i, len(keys)] = np.log1p(la + lr)
        mat[i, len(keys) + 1] = np.log1p(dc)
        mat[i, len(keys) + 2] = la / (la + lr + 1.0)

    if task == "t2":
        exts = [[str((r.get("features") or {}).get("file_ext", ""))] for r in rows]
        if fit:
            ext_enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
            oh = ext_enc.fit_transform(exts)
        else:
            assert ext_enc is not None
            oh = ext_enc.transform(exts)
        mat = np.hstack([mat, oh.astype(np.float32)])
    return mat, ext_enc


def format_text(r: dict[str, Any], task: str) -> str:
    if task == "t1":
        return f"{r['inv_text']}\n{r['diff_text'][:12000]}"
    return f"File: {r['path']}\n{r['diff_text'][:8000]}"


def run_task(task: str) -> dict[str, Any]:
    splits = {
        "train": load_jsonl(DS_DIR / f"{task}_train.jsonl"),
        "val": load_jsonl(DS_DIR / f"{task}_val.jsonl"),
        "cal": load_jsonl(DS_DIR / f"{task}_cal.jsonl"),
        "post_cutoff_blind": load_jsonl(DS_DIR / f"{task}_post_cutoff_blind.jsonl"),
        "rh_ood": load_jsonl(DS_DIR / f"{task}_rh_ood.jsonl"),
    }
    y_train = np.array([int(r["label"]) for r in splits["train"]], dtype=int)

    X_tr, ext_enc = extract_struct_features(splits["train"], task, fit=True)
    X_by = {"train": X_tr}
    for s in ("val", "cal", "post_cutoff_blind", "rh_ood"):
        X_by[s], _ = extract_struct_features(splits[s], task, ext_enc=ext_enc, fit=False)

    scaler = StandardScaler()
    Xs_tr = scaler.fit_transform(X_tr)
    Xs_by = {s: scaler.transform(X_by[s]) for s in X_by}

    # 1. T0-Struct-HGB (depth/lr sweep on val PR-AUC)
    best_hgb = None
    best_hgb_val = -1.0
    for md in (3, 5, 7):
        for lr in (0.03, 0.07):
            for l2 in (0.1, 1.0):
                clf = HistGradientBoostingClassifier(
                    max_depth=md,
                    learning_rate=lr,
                    l2_regularization=l2,
                    max_iter=300,
                    class_weight="balanced",
                    random_state=42,
                )
                clf.fit(X_tr, y_train)
                vp = clf.predict_proba(X_by["val"])[:, 1]
                from sklearn.metrics import average_precision_score
                ap = float(average_precision_score([int(r["label"]) for r in splits["val"]], vp))
                if ap > best_hgb_val:
                    best_hgb_val = ap
                    best_hgb = clf
    assert best_hgb is not None

    # 2. T0-Struct-LR
    best_lr = None
    best_lr_val = -1.0
    for c in (0.05, 0.2, 1.0, 5.0):
        clf = LogisticRegression(C=c, max_iter=1000, class_weight="balanced", random_state=42)
        clf.fit(Xs_tr, y_train)
        vp = clf.predict_proba(Xs_by["val"])[:, 1]
        from sklearn.metrics import average_precision_score
        ap = float(average_precision_score([int(r["label"]) for r in splits["val"]], vp))
        if ap > best_lr_val:
            best_lr_val = ap
            best_lr = clf
    assert best_lr is not None

    # 3. T0-TFIDF-LR (word n-grams + structural features)
    vec = TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=3,
        max_features=30000,
        sublinear_tf=True,
        token_pattern=r"(?u)\b[A-Za-z_][A-Za-z0-9_]{1,}\b",
    )
    T_tr = vec.fit_transform([format_text(r, task) for r in splits["train"]])
    T_by = {s: vec.transform([format_text(r, task) for r in splits[s]]) for s in ("val", "cal", "post_cutoff_blind", "rh_ood")}
    T_by["train"] = T_tr
    Xt_tr = hstack([T_tr, csr_matrix(Xs_tr)]).tocsr()
    Xt_by = {s: hstack([T_by[s], csr_matrix(Xs_by[s])]).tocsr() for s in T_by}

    best_tfidf = None
    best_tfidf_val = -1.0
    for c in (0.2, 0.5, 1.0, 2.0):
        clf = LogisticRegression(C=c, max_iter=1000, class_weight="balanced", random_state=42)
        clf.fit(Xt_tr, y_train)
        vp = clf.predict_proba(Xt_by["val"])[:, 1]
        from sklearn.metrics import average_precision_score
        ap = float(average_precision_score([int(r["label"]) for r in splits["val"]], vp))
        if ap > best_tfidf_val:
            best_tfidf_val = ap
            best_tfidf = clf
    assert best_tfidf is not None

    models = {
        "T0-Struct-HGB": {s: best_hgb.predict_proba(X_by[s])[:, 1] for s in ("val", "cal", "post_cutoff_blind", "rh_ood")},
        "T0-Struct-LR": {s: best_lr.predict_proba(Xs_by[s])[:, 1] for s in ("val", "cal", "post_cutoff_blind", "rh_ood")},
        "T0-TFIDF-LR": {s: best_tfidf.predict_proba(Xt_by[s])[:, 1] for s in ("val", "cal", "post_cutoff_blind", "rh_ood")},
    }

    task_out: dict[str, Any] = {}
    for mname, probs_by in models.items():
        cal_forced = np.zeros(len(splits["cal"]), dtype=bool)
        crc = calibrate_leaf_crc(splits["cal"], probs_by["cal"], cal_forced, alpha_fn=0.05)
        lam = crc["lambda_star"]
        tau_action = select_action_threshold_val(splits["val"], probs_by["val"], lam)
        evals: dict[str, Any] = {}
        train_invs = {str(r["inv_id"]) for r in splits["train"]} if task == "t1" else set()
        for s in ("val", "cal", "post_cutoff_blind", "rh_ood"):
            forced = np.zeros(len(splits[s]), dtype=bool)
            evals[s] = evaluate_split(splits[s], probs_by[s], forced, task, lam, tau_action)
            if s in ("post_cutoff_blind", "rh_ood"):
                clean_mask = np.array([bool(r.get("item_clean", True)) for r in splits[s]], dtype=bool)
                evals[f"{s}_item_clean"] = evaluate_split(
                    splits[s], probs_by[s], forced, task, lam, tau_action, subset_mask=clean_mask
                )
            if task == "t1" and s in ("val", "cal", "post_cutoff_blind"):
                unseen_mask = np.array([str(r["inv_id"]) not in train_invs for r in splits[s]], dtype=bool)
                evals[f"{s}_unseen_inv"] = evaluate_split(
                    splits[s], probs_by[s], forced, task, lam, tau_action, subset_mask=unseen_mask
                )
        task_out[mname] = {"crc": crc, "tau_action": tau_action, "evals": evals}
    return task_out


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results = {
        "schema": "plan002-phase2-t0-baseline/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "t1": run_task("t1"),
        "t2": run_task("t2"),
    }
    (OUT_DIR / "t0_baseline_results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    md = [
        "# Plan 002 Phase 2 Step 2.1 — Fair Deterministic Baseline (`A2+T0`)",
        "",
        f"- **Generated:** `{results['generated_at']}`",
        "- **Rule (`Opus C1`):** All models below use strictly deterministic `features{}` / TF-IDF trained on `train`, tuned on `val`, and calibrated via Leaf-Clustered Split CRC (`alpha_FN = 0.05`) strictly on `cal`. Any neural model MUST clearly beat these non-`deleteOnly` compression numbers at the same CRC risk level!",
        "",
    ]
    for task in ("t1", "t2"):
        md.append(f"## Task `{task.upper()}`")
        md.append("")
        md.append("| Model | Split | PR-AUC | ROC-AUC | $\\lambda^*$ | Non-`delOnly` Compr. | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |")
        md.append("|---|---|---:|---:|---:|---:|---|---|---:|")
        for mname, info in results[task].items():
            lam = info["crc"]["lambda_star"]
            for s in ("val", "post_cutoff_blind", "post_cutoff_blind_item_clean", "rh_ood"):
                ev = info["evals"][s]
                hs = str(ev.get("high_severity_silent_misses", "—"))
                ci = ev.get("micro_fnr_cp95", [0, 0])
                md.append(
                    f"| `{mname}` | `{s}` | {ev['pr_auc']} | {ev['roc_auc']} | {lam:.4f} | "
                    f"**{100*ev['non_del_noise_compression']:.1f}%** | "
                    f"{100*ev['micro_fnr']:.1f}% [{100*ci[0]:.1f}%, {100*ci[1]:.1f}%] | "
                    f"{100*ev['macro_leaf_fnr']:.1f}% | {hs} |"
                )
        md.append("")
    (OUT_DIR / "t0_baseline_results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_DIR / 't0_baseline_results.md'}")


if __name__ == "__main__":
    main()
