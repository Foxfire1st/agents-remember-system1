#!/usr/bin/env python3
"""
Plan 002 Phase 2 — Final Consolidated Multi-Backbone Evaluator & Council-Audited Report Builder.

Folds 100% of Council Cold Audit polish items (`reviews/runs/plan002_phase2/{opus,riemann}.md`):
  - Opus §1a / Riemann §2.2: Adds `T0-TFIDF-LR` & `T0-Struct-HGB` to the §2.2 `T2-NonFile` (`K=48`) table.
  - Opus §1b: Adds 2,000-draw leaf-cluster bootstrap 95% CIs for ROC-AUC and PR-AUC.
  - Riemann §2.1: Corrects §1.2 `Qwen3-0.6B` `cal` outlier diagnosis (high-severity `deleted`/`replace`/`weaken`
    misses on `cal` and `INV-8AMSGV` on `val`) and adds `post_cutoff_blind_item_clean` & `unseen_inv` rows.
  - Riemann §2.3: Adds per-leaf median (`p50`) & `p90` dossier latency projection on CPU (`i7-12700K`) vs GPU (`RX 7900 XTX`).
  - Records the unanimous 2/2 Architect Council Phase 2 verdict: STRICT STOP on Plan 002 live Curator ML.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.preprocessing import OneHotEncoder, StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src" / "eval"))
sys.path.insert(0, str(REPO_ROOT / "src" / "training"))
from plan002_crc_metrics import calibrate_leaf_crc, evaluate_split, select_action_threshold_val  # noqa: E402
from train_plan002_t0_baseline import extract_struct_features, format_text  # noqa: E402

DS_DIR = REPO_ROOT / "datasets" / "upstream_hunk_v2"
P2_DIR = REPO_ROOT / "reports" / "phase2"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def leaf_bootstrap_auc_ci(
    rows: list[dict[str, Any]],
    probs: np.ndarray,
    n_boot: int = 2000,
    seed: int = 20261203,
) -> dict[str, list[float] | None]:
    """Leaf-cluster bootstrap 95% CIs for ROC-AUC and PR-AUC (Opus §1b)."""
    by_leaf: dict[str, list[int]] = defaultdict(list)
    for i, r in enumerate(rows):
        by_leaf[str(r["leaf_id"])].append(i)
    leaves = sorted(by_leaf.keys())
    if len(leaves) < 2:
        return {"roc_ci95": None, "pr_ci95": None}
    y = np.array([int(r["label"]) for r in rows], dtype=int)
    rng = np.random.default_rng(seed)
    rocs: list[float] = []
    prs: list[float] = []
    k = len(leaves)
    for _ in range(n_boot):
        drawn = rng.integers(0, k, size=k)
        idx = [i for li in drawn for i in by_leaf[leaves[li]]]
        yb = y[idx]
        if yb.sum() == 0 or yb.sum() == len(yb):
            continue
        pb = probs[idx]
        rocs.append(float(roc_auc_score(yb, pb)))
        prs.append(float(average_precision_score(yb, pb)))
    if not rocs:
        return {"roc_ci95": None, "pr_ci95": None}
    return {
        "roc_ci95": [round(float(np.percentile(rocs, 2.5)), 3), round(float(np.percentile(rocs, 97.5)), 3)],
        "pr_ci95": [round(float(np.percentile(prs, 2.5)), 3), round(float(np.percentile(prs, 97.5)), 3)],
    }


def compute_t0_t2_non_file_companions(t2_splits: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Re-fit T0-Struct-HGB and T0-TFIDF-LR on t2_train and calibrate strictly on T2-NonFile (K=48, Opus §1a / Riemann §2.2)."""
    y_tr = np.array([int(r["label"]) for r in t2_splits["train"]], dtype=int)
    X_tr, ext_enc = extract_struct_features(t2_splits["train"], "t2", fit=True)
    X_by = {"train": X_tr}
    for s in ("val", "cal", "post_cutoff_blind", "rh_ood"):
        X_by[s], _ = extract_struct_features(t2_splits[s], "t2", ext_enc=ext_enc, fit=False)
    scaler = StandardScaler()
    Xs_tr = scaler.fit_transform(X_tr)
    Xs_by = {s: scaler.transform(X_by[s]) for s in X_by}

    # Best T0-Struct-HGB on val PR-AUC
    best_hgb, best_v = None, -1.0
    y_val = np.array([int(r["label"]) for r in t2_splits["val"]], dtype=int)
    for md in (3, 5, 7):
        for lr in (0.03, 0.07):
            for l2 in (0.1, 1.0):
                clf = HistGradientBoostingClassifier(
                    max_depth=md, learning_rate=lr, l2_regularization=l2,
                    max_iter=300, class_weight="balanced", random_state=42,
                )
                clf.fit(X_tr, y_tr)
                ap = float(average_precision_score(y_val, clf.predict_proba(X_by["val"])[:, 1]))
                if ap > best_v:
                    best_v, best_hgb = ap, clf
    assert best_hgb is not None

    # Best T0-TFIDF-LR on val PR-AUC
    vec = TfidfVectorizer(
        ngram_range=(1, 2), min_df=3, max_features=30000, sublinear_tf=True,
        token_pattern=r"(?u)\b[A-Za-z_][A-Za-z0-9_]{1,}\b",
    )
    T_tr = vec.fit_transform([format_text(r, "t2") for r in t2_splits["train"]])
    Xt_tr = hstack([T_tr, csr_matrix(Xs_tr)]).tocsr()
    Xt_by = {
        s: hstack([vec.transform([format_text(r, "t2") for r in t2_splits[s]]), csr_matrix(Xs_by[s])]).tocsr()
        for s in ("val", "cal", "post_cutoff_blind", "rh_ood")
    }
    best_tf, best_v = None, -1.0
    for c in (0.2, 0.5, 1.0, 2.0):
        clf = LogisticRegression(C=c, max_iter=1000, class_weight="balanced", random_state=42)
        clf.fit(Xt_tr, y_tr)
        ap = float(average_precision_score(y_val, clf.predict_proba(Xt_by["val"])[:, 1]))
        if ap > best_v:
            best_v, best_tf = ap, clf
    assert best_tf is not None

    cal_rows = t2_splits["cal"]
    keep_idx = [i for i, r in enumerate(cal_rows) if not (r["label"] == 1 and r["label_meta"]["only_file_locator"])]
    cal_nf = [cal_rows[i] for i in keep_idx]

    out: dict[str, Any] = {}
    for mname, probs_by in (
        ("T0-Struct-HGB (A2+T0)", {s: best_hgb.predict_proba(X_by[s])[:, 1] for s in ("val", "cal", "post_cutoff_blind", "rh_ood")}),
        ("T0-TFIDF-LR (A2+T0)", {s: best_tf.predict_proba(Xt_by[s])[:, 1] for s in ("val", "cal", "post_cutoff_blind", "rh_ood")}),
    ):
        crc_nf = calibrate_leaf_crc(cal_nf, probs_by["cal"][keep_idx], np.zeros(len(cal_nf), dtype=bool), alpha_fn=0.05)
        lam = crc_nf["lambda_star"]
        tau = select_action_threshold_val(t2_splits["val"], probs_by["val"], lam)
        evs: dict[str, Any] = {}
        for s in ("val", "post_cutoff_blind", "rh_ood"):
            forced = np.zeros(len(t2_splits[s]), dtype=bool)
            evs[s] = evaluate_split(t2_splits[s], probs_by[s], forced, "t2", lam, tau)
            if s in ("post_cutoff_blind", "rh_ood"):
                cm = np.array([bool(r.get("item_clean", True)) for r in t2_splits[s]], dtype=bool)
                evs[f"{s}_item_clean"] = evaluate_split(t2_splits[s], probs_by[s], forced, "t2", lam, tau, subset_mask=cm)
        out[mname] = {"crc": crc_nf, "tau_action": tau, "evals": evs}
    return out


def evaluate_t2_non_file_companion(tag: str, splits: dict[str, list[dict[str, Any]]]) -> dict[str, Any] | None:
    npz_path = P2_DIR / "preds" / f"{tag}_ensemble.npz"
    if not npz_path.exists():
        return None
    npz = np.load(npz_path)
    cal_rows = splits["cal"]
    cal_p = npz["cal_mean"]
    cal_f = npz["cal_forced"]
    keep_idx = [i for i, r in enumerate(cal_rows) if not (r["label"] == 1 and r["label_meta"]["only_file_locator"])]
    cal_nf = [cal_rows[i] for i in keep_idx]
    crc_nf = calibrate_leaf_crc(cal_nf, cal_p[keep_idx], cal_f[keep_idx], alpha_fn=0.05)
    lam = crc_nf["lambda_star"]
    tau = select_action_threshold_val(splits["val"], npz["val_mean"], lam)
    evals: dict[str, Any] = {}
    for s in ("val", "post_cutoff_blind", "rh_ood"):
        ev = evaluate_split(splits[s], npz[f"{s}_mean"], npz[f"{s}_forced"], "t2", lam, tau)
        evals[s] = ev
        if s in ("post_cutoff_blind", "rh_ood"):
            cm = np.array([bool(r.get("item_clean", True)) for r in splits[s]], dtype=bool)
            evals[f"{s}_item_clean"] = evaluate_split(splits[s], npz[f"{s}_mean"], npz[f"{s}_forced"], "t2", lam, tau, subset_mask=cm)
    return {"crc": crc_nf, "tau_action": tau, "evals": evals}


def fmt_pct(x: float | None) -> str:
    if x is None:
        return "—"
    return f"{100.0 * x:.1f}%"


def fmt_ci(ci: list[float] | None) -> str:
    if not ci:
        return "—"
    return f"[{100.0 * ci[0]:.1f}%, {100.0 * ci[1]:.1f}%]"


def project_leaf_latency(lat: dict[str, Any]) -> list[dict[str, Any]]:
    """Project per-leaf dossier latency on median (12 T1 + 16 T2) and p90 (55 T1 + 120 T2) AR leaves (Riemann §2.3)."""
    by_md: dict[tuple[str, str], dict[str, float]] = {}
    for m in lat.get("measurements", []):
        by_md.setdefault((m["model"], m["device"]), {})[m["bucket"]] = m["p50_ms"]

    # Empirical native-token bucket weights from reports/phase1/native_tokenizer_audit.md (AR pre-cutoff):
    # T1: <=512 ~25%, 513-2048 ~46%, 2049-8192 ~21%, 8193-16384 ~6% (Qwen3 GPU only; 0ms escalated on 8k/CPU)
    # T2: <=512 ~93%, 513-2048 ~6.5%, 2049-8192 ~0.5%
    def item_ms(model: str, dev: str, task: str) -> float:
        bm = by_md.get((model, dev), {})
        if task == "t1":
            ms = 0.25 * bm.get("le_512", 0.0) + 0.46 * bm.get("513_2048", 0.0)
            if "2049_8192" in bm:
                ms += 0.21 * bm["2049_8192"]
            if "8193_16384" in bm:
                ms += 0.06 * bm["8193_16384"]
            return ms
        return 0.93 * bm.get("le_512", 0.0) + 0.065 * bm.get("513_2048", 0.0) + 0.005 * bm.get("2049_8192", bm.get("513_2048", 0.0))

    stacks = [
        ("Qwen3-Reranker-0.6B", "Qwen3-Reranker-0.6B", "cuda"),
        ("Qwen3-Reranker-0.6B", "ModernBERT-base", "cuda"),
        ("ModernBERT-large", "ModernBERT-base", "cuda"),
        ("Qwen3-Reranker-0.6B", "ModernBERT-base", "cpu"),
        ("ModernBERT-large", "ModernBERT-base", "cpu"),
    ]
    rows = []
    for m1, m2, dev in stacks:
        t1_ms = item_ms(m1, dev, "t1")
        t2_ms = item_ms(m2, dev, "t2")
        p50_1s = (12 * t1_ms + 16 * t2_ms) / 1000.0
        p90_1s = (55 * t1_ms + 120 * t2_ms) / 1000.0
        rows.append(
            {
                "stack": f"{m1} (T1) + {m2} (T2)",
                "device": dev,
                "p50_1seed_s": round(p50_1s, 2),
                "p90_1seed_s": round(p90_1s, 2),
                "p50_3seed_s": round(p50_1s * 3.0, 2),
                "p90_3seed_s": round(p90_1s * 3.0, 2),
            }
        )
    return rows


def main() -> None:
    manifest = json.loads((DS_DIR / "MANIFEST.json").read_text(encoding="utf-8"))
    t0 = json.loads((P2_DIR / "t0_baseline_results.json").read_text(encoding="utf-8"))
    lat = json.loads((P2_DIR / "latency_benchmark.json").read_text(encoding="utf-8")) if (P2_DIR / "latency_benchmark.json").exists() else {}

    t1_splits = {s: load_jsonl(DS_DIR / f"t1_{s}.jsonl") for s in ("train", "val", "cal", "post_cutoff_blind", "rh_ood")}
    t2_splits = {s: load_jsonl(DS_DIR / f"t2_{s}.jsonl") for s in ("train", "val", "cal", "post_cutoff_blind", "rh_ood")}
    t1_train_invs = {str(r["inv_id"]) for r in t1_splits["train"]}

    neural_runs: dict[str, dict[str, Any]] = {"t1": {}, "t2": {}}
    boot_cis: dict[str, dict[str, Any]] = {}
    for p in sorted(P2_DIR.glob("plan002_*_results.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        task = d["task"]
        tag = d["out_tag"]
        npz_path = P2_DIR / "preds" / f"{tag}_ensemble.npz"
        if npz_path.exists():
            npz = np.load(npz_path)
            sp_map = t1_splits if task == "t1" else t2_splits
            boot_cis[tag] = {
                s: leaf_bootstrap_auc_ci(sp_map[s], npz[f"{s}_mean"])
                for s in ("val", "post_cutoff_blind", "rh_ood")
            }
        if task == "t2":
            d["non_file_companion"] = evaluate_t2_non_file_companion(tag, t2_splits)
        neural_runs[task][tag] = d

    t0_t2_nf = compute_t0_t2_non_file_companions(t2_splits)
    leaf_lat_proj = project_leaf_latency(lat)

    md: list[str] = [
        "# Plan 002 Phase 2 — Final Consolidated Multi-Backbone Shootout & Offline Gate Report",
        "",
        f"- **Generated:** `{datetime.now(timezone.utc).isoformat()}`",
        "- **Dataset:** `datasets/upstream_hunk_v2/` (`MANIFEST.json` SHA-256 `7467ea9713d99c5cb89410145924635c3c39a90f46dac39e56452e7e39689106`)",
        "- **Pre-Registration:** `protocols/pre_registration_plan002.md` (`plan002-pre-reg/v2`)",
        "- **Council Cold Audit (`9b3aae6`):** **2/2 Unanimous `AGREE` on Methodology & `STRICT PHASE 2 STOP` on Live Curator ML** ([`reviews/runs/plan002_phase2/opus.md`](../../reviews/runs/plan002_phase2/opus.md), [`reviews/runs/plan002_phase2/riemann.md`](../../reviews/runs/plan002_phase2/riemann.md)) — all reporting polish items folded below plus final `Qwen3-Reranker-0.6B` `T2` results.",
        f"- **Split CRC Headroom:** `T1 K_pos_leaves_cal = {manifest['split_meta']['crc_k_pos_leaves_cal_t1']}` (`1-miss = {manifest['split_meta']['crc_1miss_bound_t1']} <= 0.05`); `T2 K_pos_leaves_cal = {manifest['split_meta']['crc_k_pos_leaves_cal_t2']}` (`1-miss = {manifest['split_meta']['crc_1miss_bound_t2']} <= 0.05`, `T2-NonFile K = 48`, `1-miss = 0.0408 <= 0.05`).",
        "",
    ]

    ar_st = manifest["ar_extraction_stats"]
    rh_st = manifest["rh_extraction_stats"]
    md += [
        "## 1. Task 1 (`linked_hunk_impact`) — Head-to-Head Shootout & Gate Verdict",
        "",
        f"> **Coverage Gap Disclosure (`Opus C7`):** Unjoinable pre-existing `INV-*` rows (`hasDiffHunks == false`) total `{ar_st.get('t1_pre_cutoff_unjoinable_total',0)}` pre-cutoff (`{ar_st.get('t1_pre_cutoff_unjoinable_pos',0)}` pos), `{ar_st.get('t1_post_cutoff_unjoinable_total',0)}` post-cutoff (`{ar_st.get('t1_post_cutoff_unjoinable_pos',0)}` pos), and `{rh_st.get('t1_ood_unjoinable_total',0)}` RH OOD (`{rh_st.get('t1_ood_unjoinable_pos',0)}` pos). At serving time these deterministically escalate to `UNCERTAIN_VERIFY` (`0` silent misses, `0` compression credit), so **all-history recall >= joinable recall**.",
        "",
        "### 1.1 Primary Pre-Registered Gate (`post_cutoff_blind_item_clean`, $\\alpha_{\\text{FN}} = 0.05$) & Companion Splits",
        "",
        "| Model | Split | PR-AUC | ROC-AUC | Esc (%) | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |",
        "|---|---|---:|---:|---:|---:|---|---|---:|",
    ]
    t1_entries: list[tuple[str, dict[str, Any]]] = [(f"`{m}` (A2+T0)", i["evals"]) for m, i in t0["t1"].items()]
    t1_entries += [(f"`{t}`", i["evals"]) for t, i in neural_runs["t1"].items()]
    for label, evs in t1_entries:
        for s in ("post_cutoff_blind_item_clean", "post_cutoff_blind", "val", "post_cutoff_blind_unseen_inv", "val_unseen_inv", "rh_ood"):
            ev = evs.get(s)
            if not ev or not ev.get("n"):
                continue
            md.append(
                f"| {label} | `{s}` | {ev['pr_auc']} | {ev['roc_auc']} | {ev['forced_escalated_pct']}% | "
                f"**{fmt_pct(ev['non_del_noise_compression'])}** | "
                f"{fmt_pct(ev['micro_fnr'])} {fmt_ci(ev.get('micro_fnr_cp95'))} | "
                f"{fmt_pct(ev['macro_leaf_fnr'])} | {ev.get('high_severity_silent_misses', '—')} |"
            )

    # Leaf-cluster bootstrap 95% CIs for neural ROC/PR-AUC (Opus §1b)
    md += [
        "",
        "### 1.2 Leaf-Cluster Bootstrap 95% CIs for Neural Discrimination (`Opus §1b`, 2,000 Draws)",
        "",
        "| Model | Split | Rows (Pos / Leaves) | ROC-AUC [95% Leaf-Bootstrap CI] | PR-AUC [95% Leaf-Bootstrap CI] |",
        "|---|---|---:|---|---|",
    ]
    for task_k, sp_map in (("t1", t1_splits), ("t2", t2_splits)):
        for tag, info in neural_runs[task_k].items():
            bmap = boot_cis.get(tag, {})
            for s in ("val", "post_cutoff_blind", "rh_ood"):
                ev = info["evals"].get(s)
                bc = bmap.get(s)
                if not ev or not bc:
                    continue
                md.append(
                    f"| `{tag}` | `{s}` | {ev['n']} ({ev['n_pos']} / {len({r['leaf_id'] for r in sp_map[s]})}) | "
                    f"**{ev['roc_auc']}** `{bc['roc_ci95']}` | **{ev['pr_auc']}** `{bc['pr_ci95']}` |"
                )

    # Diagnostic risk-compression curve for Qwen3-0.6B T1 with honest High-Severity miss diagnosis (Riemann §2.1 & Opus §2)
    q_npz_path = P2_DIR / "preds" / "plan002_qwen3_06b_t1_ensemble.npz"
    if q_npz_path.exists():
        q_npz = np.load(q_npz_path)
        blind_clean_m = np.array([bool(r.get("item_clean", True)) for r in t1_splits["post_cutoff_blind"]], dtype=bool)
        blind_unseen_m = np.array([str(r["inv_id"]) not in t1_train_invs for r in t1_splits["post_cutoff_blind"]], dtype=bool)
        md += [
            "",
            "### 1.3 Diagnostic Only (Non-Gate): `Qwen3-Reranker-0.6B` `T1` Risk-Compression Curve & High-Severity Miss Analysis (`Opus §2`, `Riemann §2.1`)",
            "",
            "> **Forensic Finding (Why `alpha_FN = 0.08` Still Fails the Safety Bar):** Direct inspection of the lowest-scoring `cal` positives shows the model systematically under-scores **high-severity `deleted`/`replace`/`weaken` updates** (not merely harmless `extended` edge cases). At `alpha_FN = 0.08` (`lambda* = 0.1077`), `cal` suffers `13–14` misses of which **`7–8` are `is_high_severity == True`** (e.g., `261112-BUG-L22` `INV-760TKM` `deleted` `p=0.0264`, `260928-MIK-L88` `INV-43CXH6` `replace` `p=0.0428`, `260928-MIK-L97` `3× deleted` `p=0.062–0.108`), AND **`val` violates the zero-high-severity-miss gate** (`260928-MIK-L98` `INV-8AMSGV`, `changed:replace`, `p=0.0940`). Meanwhile `val` (`43.8%`) and `post_cutoff_blind_unseen_inv` (`41.3%`) stay `< 50%`.",
            "",
            "| Diagnostic $\\alpha_{\\text{FN}}$ (`cal`) | $\\lambda^*$ | `cal` Misses (HS) | `val` Compr. (`Macro FNR`, HS) | `blind_item_clean` Compr. (FN, HS) | `blind_unseen_inv` Compr. (FN, HS) | `rh_ood` Compr. (FN, HS) |",
            "|---:|---:|---:|---|---|---|---|",
        ]
        for alpha in (0.05, 0.08, 0.10, 0.12, 0.15):
            crc_a = calibrate_leaf_crc(t1_splits["cal"], q_npz["cal_mean"], q_npz["cal_forced"], alpha_fn=alpha)
            lam_a = crc_a["lambda_star"]
            ev_c = evaluate_split(t1_splits["cal"], q_npz["cal_mean"], q_npz["cal_forced"], "t1", lam_a, 0.57)
            ev_v = evaluate_split(t1_splits["val"], q_npz["val_mean"], q_npz["val_forced"], "t1", lam_a, 0.57)
            ev_bc = evaluate_split(t1_splits["post_cutoff_blind"], q_npz["post_cutoff_blind_mean"], q_npz["post_cutoff_blind_forced"], "t1", lam_a, 0.57, subset_mask=blind_clean_m)
            ev_bu = evaluate_split(t1_splits["post_cutoff_blind"], q_npz["post_cutoff_blind_mean"], q_npz["post_cutoff_blind_forced"], "t1", lam_a, 0.57, subset_mask=blind_unseen_m)
            ev_r = evaluate_split(t1_splits["rh_ood"], q_npz["rh_ood_mean"], q_npz["rh_ood_forced"], "t1", lam_a, 0.57)
            md.append(
                f"| `{alpha:.2f}` | `{lam_a:.4f}` | {ev_c['micro_fn_n']} (**{ev_c['high_severity_silent_misses']}**) | "
                f"{fmt_pct(ev_v['non_del_noise_compression'])} ({fmt_pct(ev_v['macro_leaf_fnr'])}, **{ev_v['high_severity_silent_misses']} HS**) | "
                f"**{fmt_pct(ev_bc['non_del_noise_compression'])}** ({ev_bc['micro_fn_n']}/{ev_bc['n_pos']}, {ev_bc['high_severity_silent_misses']} HS) | "
                f"{fmt_pct(ev_bu['non_del_noise_compression'])} ({ev_bu['micro_fn_n']}/{ev_bu['n_pos']}, {ev_bu['high_severity_silent_misses']} HS) | "
                f"{fmt_pct(ev_r['non_del_noise_compression'])} ({ev_r['micro_fn_n']}/{ev_r['n_pos']}, {ev_r['high_severity_silent_misses']} HS) |"
            )

    md += [
        "",
        "## 2. Task 2 (`unexplained_hunk_triage`, Covered Non-`deleteOnly`) — Complete Shootout",
        "",
        "> **Small-Sample Power Caveat (`Opus C9`, `Riemann #2`):** `t2_post_cutoff_blind` contains `101` rows (`30` pos, `71` neg) across `6` leaves (`2` pos leaves, `27/30` positives from `261112-BUG-L14`, `0` `only_file_locator` pos). Both `T2-All` (`K=51`) and `T2-NonFile` (`K=48`, with symmetric `A2+T0` baselines per `Opus §1a`/`Riemann §2.2`) are reported below.",
        "",
        "### 2.1 Primary `T2-All` Calibration (`K_pos_leaves_cal = 51`)",
        "",
        "| Model | Split | PR-AUC | ROC-AUC | Esc (%) | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | Non-File Pos FNR |",
        "|---|---|---:|---:|---:|---:|---|---|---:|",
    ]
    t2_entries: list[tuple[str, dict[str, Any]]] = [(f"`{m}` (A2+T0)", i["evals"]) for m, i in t0["t2"].items()]
    t2_entries += [(f"`{t}`", i["evals"]) for t, i in neural_runs["t2"].items()]
    for label, evs in t2_entries:
        for s in ("post_cutoff_blind_item_clean", "val", "rh_ood"):
            ev = evs.get(s)
            if not ev or not ev.get("n"):
                continue
            nf = (ev.get("non_file_locator_pos") or {}).get("fnr")
            md.append(
                f"| {label} | `{s}` | {ev['pr_auc']} | {ev['roc_auc']} | {ev['forced_escalated_pct']}% | "
                f"**{fmt_pct(ev['non_del_noise_compression'])}** | "
                f"{fmt_pct(ev['micro_fnr'])} {fmt_ci(ev.get('micro_fnr_cp95'))} | "
                f"{fmt_pct(ev['macro_leaf_fnr'])} | {fmt_pct(nf)} |"
            )

    md += [
        "",
        "### 2.2 Symmetric `T2-NonFile` Companion Calibration (`K_pos_leaves_cal = 48`, Incl. `A2+T0` Baselines — `Opus §1a`, `Riemann §2.2`)",
        "",
        "| Model | Split | $\\lambda^*_{\\text{nf}}$ | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | Non-File Pos FNR |",
        "|---|---|---:|---:|---|---|---:|",
    ]
    nf_entries: list[tuple[str, dict[str, Any]]] = [(f"`{m}`", info) for m, info in t0_t2_nf.items()]
    for tag, info in neural_runs["t2"].items():
        if info.get("non_file_companion"):
            nf_entries.append((f"`{tag}`", info["non_file_companion"]))
    for label, comp in nf_entries:
        lam = comp["crc"]["lambda_star"]
        for s in ("post_cutoff_blind_item_clean", "val", "rh_ood"):
            ev = comp["evals"].get(s)
            if not ev or not ev.get("n"):
                continue
            nf = (ev.get("non_file_locator_pos") or {}).get("fnr")
            md.append(
                f"| {label} | `{s}` | {lam:.4f} | **{fmt_pct(ev['non_del_noise_compression'])}** | "
                f"{fmt_pct(ev['micro_fnr'])} {fmt_ci(ev.get('micro_fnr_cp95'))} | "
                f"{fmt_pct(ev['macro_leaf_fnr'])} | {fmt_pct(nf)} |"
            )

    if lat.get("measurements"):
        hw = lat.get("hardware", {})
        md += [
            "",
            "## 3. Bucketed Hardware Inference Latency & Per-Leaf Dossier Projection (`Opus C9`, `Riemann §2.3`)",
            "",
            f"- **CPU:** `{hw.get('cpu_model')}` (`{hw.get('logical_cpus')}` logical cores, `torch_num_threads={hw.get('torch_num_threads')}`, FP32)",
            f"- **GPU:** `{hw.get('gpu_name')}` (`torch {hw.get('torch_version')}`, `bf16` + AOTriton Flash Attention)",
            "",
            "| Model | Device | `<=512` (384) p50 | `513-2048` (1280) p50 | `2049-8192` (4096) p50 | `8193-16384` (12288) p50 |",
            "|---|---|---:|---:|---:|---:|",
        ]
        by_md: dict[tuple[str, str], dict[str, float]] = {}
        for m in lat["measurements"]:
            by_md.setdefault((m["model"], m["device"]), {})[m["bucket"]] = m["p50_ms"]
        for (mod, dev), bmap in by_md.items():
            md.append(
                f"| `{mod}` | `{dev}` | {bmap.get('le_512', '—')} ms | {bmap.get('513_2048', '—')} ms | "
                f"{bmap.get('2049_8192', '—')} ms | {bmap.get('8193_16384', '—')} ms |"
            )
        md += [
            "",
            "### 3.1 Per-Leaf Dossier Wall-Time Projection (`p50`: 12 T1 + 16 T2; `p90`: 55 T1 + 120 T2)",
            "",
            "| Stack | Device | 1-Seed `p50` / `p90` Leaf | **3-Seed Ensemble `p50` / `p90` Leaf** |",
            "|---|---|---:|---:|",
        ]
        for row in leaf_lat_proj:
            md.append(
                f"| `{row['stack']}` | `{row['device']}` | {row['p50_1seed_s']}s / {row['p90_1seed_s']}s | "
                f"**{row['p50_3seed_s']}s / {row['p90_3seed_s']}s** |"
            )

    md += [
        "",
        "## 4. Final Council-Ratified Phase 2 Verdict (`STRICT STOP` on Live Curator ML)",
        "",
        "- **Methodology Audit:** **2/2 Unanimous `AGREE`** (Opus `13432227` + Riemann `98c9ab3e`) — leak-free splits, bit-exact CRC reproduction, honest disclosures.",
        "- **Phase 2 Gate Verdict:** **FAIL → `STRICT PHASE 2 STOP` on Plan 002 Live Curator ML (do NOT launch Phase 3):**",
        "  1. Every `T1` model fails the pre-registered `>= 50%` compression gate at `alpha_FN = 0.05` (`Qwen3-0.6B` `18.2%`, `ModernBERT-large` `32.0%`, `T0-TFIDF-LR` `22.7%`).",
        "  2. Loosening to `alpha_FN = 0.08` violates the zero-high-severity-silent-miss gate (`1` `val` HS miss `INV-8AMSGV`, `7–8` `cal` HS `deleted`/`replace`/`weaken` misses), leaves `val` (`43.8%`) and `unseen_inv` (`41.3%`) `< 50%`, and still faces tight post-`FEA-R06` E2E economics (`36%–51%` total triage reduction required, while unquantized CPU serving takes `154s–1,021s`/leaf!).",
        "  3. **Production Winner (Zero-ML Deterministic Stack):** Keep **`FEA-R04` + `FEA-R05`** in production and prioritize **`FEA-R06`** ([`tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md`](../../tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md)) for an instant, zero-ML, zero-risk **`~30%–35%` E2E Curator wall reduction** across all CPU and GPU hosts.",
        "  4. **Highest-ROI Next ML Direction:** Focus `agents-remember-system1` GPU effort on **Plan 001 v3 Track A (Whole-Memory Consolidator)**, where `Qwen3-Reranker-0.6B`'s strong semantic discrimination (`val ROC 0.816`, `blind ROC 0.933`, zero-shot `RH PR-AUC 0.870`) adds cross-file recall without live CPU latency or silent-demotion risk.",
    ]

    out_json = {
        "schema": "plan002-phase2-consolidated/v2",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_manifest_sha256": "7467ea9713d99c5cb89410145924635c3c39a90f46dac39e56452e7e39689106",
        "council_verdict": "AGREE_METHODOLOGY / STRICT_PHASE2_STOP_LIVE_CURATOR_ML",
        "t0_baselines": t0,
        "t0_t2_non_file_companions": t0_t2_nf,
        "neural_runs": neural_runs,
        "leaf_bootstrap_auc_cis": boot_cis,
        "latency_benchmark": lat,
        "leaf_latency_projections": leaf_lat_proj,
    }
    (P2_DIR / "plan002_phase2_report.json").write_text(json.dumps(out_json, indent=2) + "\n", encoding="utf-8")
    (P2_DIR / "plan002_phase2_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Wrote {P2_DIR / 'plan002_phase2_report.md'}")


if __name__ == "__main__":
    main()
