#!/usr/bin/env python3
"""
Exploratory Post-Stage-1 Combo Arm (`T5_combo` = `T2_no_unaudited` + `T3_same_id_cap50`
+ `T4a_drop9_mik_l82`, 3 seeds `[42, 137, 2026]`).

Closes Grok Blocker B2 & logging requirement:
  - Persists full stdout log to `reports/training/logs/t5_combo.log`.
  - Selects the saved single checkpoint strictly by `val_hist` median PR-AUC across the
    3 seeds (ZERO `val_live` cherry-picking!), and ALSO saves all 3 seeds' `val_live`
    logits to `reports/training/v41_t5_combo.json` for 3-seed ensemble comparison.
  - Reports exact `val_live_164`, `val_live_162_human`, and `val_live_154_nodissent`
    (verified n=154, fixing the earlier 147 mislabel).
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np
import torch
from transformers import AutoModelForSequenceClassification

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR))
import train_spec_relation_v41 as base  # noqa: E402


def build_t5_combo_rows(train_recs: list[dict[str, Any]], seed: int) -> tuple[list[tuple[str, str, float, float]], dict[str, int]]:
    rng = random.Random(seed)
    # 1. Drop 228 unaudited hist_transition rows (T2) AND 9 MIK-L82 defect<->fix XIDs (T4a)
    kept = [
        r for r in train_recs
        if not (r["stratum"] == "hist_transition" and not r.get("audited"))
        and r["pair_id"] not in base.DEEPSEEK_DROP9_XIDS
    ]
    same_id = [r for r in kept if r["stratum"] == "hist_transition"]  # ~63 audited same-ID (already <= 50% of pos!)
    other_pos = [r for r in kept if r["label"] == 1 and r["stratum"] != "hist_transition"]  # 127 synth + 24 real diff-ID = 151
    negs = [r for r in kept if r["label"] == 0]

    filtered: list[tuple[dict[str, Any], float]] = []
    for r in same_id:
        filtered.append((r, 1.0))
    for r in other_pos:
        w = 2.0 if r["stratum"] in base.REAL_DIFF_ID_STRATA else 1.0
        filtered.append((r, w))
    for r in negs:
        filtered.append((r, 1.0))

    rows: list[tuple[str, str, float, float]] = []
    for r, w in filtered:
        a, b = r["text_a"], r["text_b"]
        y = float(r["label"])
        aa, bb = base.build_diff_spans(a, b)
        rows.append((aa, bb, y, w))
        ba, ab = base.build_diff_spans(b, a)
        rows.append((ba, ab, y, w))
    rng.shuffle(rows)
    stats = {
        "unique_pairs": len(filtered),
        "pos": len(same_id) + len(other_pos),
        "neg": len(negs),
        "same_id_pos": len(same_id),
        "real_diff_id_pos": sum(1 for r in other_pos if r["stratum"] in base.REAL_DIFF_ID_STRATA),
        "augmented_rows": len(rows),
    }
    return rows, stats


def main() -> None:
    log_path = PROJECT_ROOT / "reports" / "training" / "logs" / "t5_combo.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_lines: list[str] = []

    def emit(msg: str) -> None:
        print(msg, flush=True)
        log_lines.append(msg)
        log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")

    # Monkey-patch build_arm_train_rows cleanly for T5_combo
    orig_fn = base.build_arm_train_rows

    def patched_rows(arm: str, train_recs: list[dict[str, Any]], seed: int):
        if arm == "T5_combo":
            return build_t5_combo_rows(train_recs, seed)
        return orig_fn(arm, train_recs, seed)

    base.build_arm_train_rows = patched_rows

    device = "cuda" if torch.cuda.is_available() else "cpu"
    ds_sha = base.sha256_file(base.DATASET_PATH)
    all_recs = json.loads(base.DATASET_PATH.read_text(encoding="utf-8"))
    train_recs = [r for r in all_recs if r["split"] == "train"]
    val_hist = [r for r in all_recs if r["split"] == "val_hist"]
    val_live = [r for r in all_recs if r["split"] == "val_live"]

    dc = json.loads(base.DEV_CONTROLS_PATH.read_text(encoding="utf-8"))
    dev_drops = {v["pair_id"] for v in dc.get("verdicts", []) if v.get("chosen_label") == -1}
    idx_human = [i for i, r in enumerate(val_live) if r["pair_id"] not in dev_drops]
    idx_nodis = [i for i, r in enumerate(val_live) if not r.get("architect_dissent")]
    assert len(idx_human) == 162 and len(idx_nodis) == 154

    base_model = "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli"
    seeds = [42, 137, 2026]
    emit(f"=== T5_combo (T2_no_unaudited + T3_cap50/2x_diff + T4a_drop9_mik_l82) | SHA={ds_sha[:12]} | device={device} ===")

    runs = []
    states: dict[int, tuple[dict[str, torch.Tensor], Any, float, dict[str, Any]]] = {}
    for seed in seeds:
        meta, state, tok, temp, vh_logits, vl_logits = base.train_one_run(
            arm="T5_combo",
            seed=seed,
            train_recs=train_recs,
            val_hist=val_hist,
            val_live=val_live,
            base_model=base_model,
            device=device,
            epochs=5,
            batch_size=4,
            grad_accum=4,
            backbone_lr=8e-6,
            head_lr=5e-5,
            use_bf16=True,
        )
        vh_eval = base.evaluate_slice(vh_logits, val_hist, temp, thr=0.5)
        vl_164 = base.evaluate_slice(vl_logits, val_live, temp, thr=0.5)
        vl_vht = base.evaluate_slice(vl_logits, val_live, temp, thr=meta["thr_tuned_on_val_hist"])
        vl_162 = base.evaluate_slice(vl_logits[idx_human], [val_live[i] for i in idx_human], temp, thr=0.5)
        vl_154 = base.evaluate_slice(vl_logits[idx_nodis], [val_live[i] for i in idx_nodis], temp, thr=0.5)
        rec = {
            **meta,
            "val_live_164_thr05": vl_164,
            "val_live_164_vhthr": vl_vht,
            "val_live_162_human_thr05": vl_162,
            "val_live_154_nodissent_thr05": vl_154,
            "val_hist_diagnostic_only": vh_eval,
            "val_live_logits": [round(float(x), 5) for x in vl_logits.tolist()],
        }
        runs.append(rec)
        states[seed] = (state, tok, temp, rec)
        emit(
            f"  [T5_combo | seed={seed}] ({meta['train_sec']}s, ep={meta['best_epoch_on_val_hist']}, T={meta['temperature_on_val_hist']}) "
            f"val_live_164 F1={vl_164['f1']['point']:.4f} {vl_164['f1']['ci95']} | BalAcc={vl_164['balanced_accuracy']['point']:.4f} | "
            f"PR-AUC={vl_164['pr_auc']:.4f} | Acc={vl_164['accuracy']['point']*100:.1f}% | ECE={vl_164['ece']:.4f} | "
            f"(human162={vl_162['f1']['point']:.4f}, nodis154={vl_154['f1']['point']:.4f}, vh_PR={vh_eval['pr_auc']:.4f})"
        )

    # Zero val_live peeking selection: pick median seed strictly by val_hist PR-AUC!
    ordered_by_vh = sorted(runs, key=lambda r: r["val_hist_diagnostic_only"]["pr_auc"])
    med_run = ordered_by_vh[len(ordered_by_vh) // 2]
    med_seed = med_run["seed"]
    med_state, med_tok, med_temp, _ = states[med_seed]

    save_dir = PROJECT_ROOT / "models" / "ar-spec-relation-v4.1-t5combo-vhmed"
    save_dir.mkdir(parents=True, exist_ok=True)
    mod = AutoModelForSequenceClassification.from_pretrained(
        base_model, num_labels=1, id2label={0: "SAME_GUARANTEE_TARGET"}, label2id={"SAME_GUARANTEE_TARGET": 0},
        dtype=torch.float32, ignore_mismatched_sizes=True,
    )
    mod.load_state_dict(med_state)
    mod.save_pretrained(save_dir)
    med_tok.save_pretrained(save_dir)
    (save_dir / "calibration.json").write_text(
        json.dumps({
            "temperature": round(med_temp, 4),
            "threshold": 0.5,
            "thr_tuned_on_val_hist": med_run["thr_tuned_on_val_hist"],
            "use_diff_spans": True,
            "symmetric_inference": True,
            "binary_labels": ["DISTINCT_COEXISTS", "SAME_GUARANTEE_TARGET"],
            "arm": "T5_combo",
            "seed": med_seed,
            "selection_rule": "val_hist_median_pr_auc_zero_val_live_peeking",
            "dataset_sha256": ds_sha,
        }, indent=2) + "\n",
        encoding="utf-8",
    )
    ckpt_sha = base.dir_weights_sha256(save_dir)

    # 3-seed ensemble
    ens_p = np.mean([
        1.0 / (1.0 + np.exp(-np.clip(np.array(r["val_live_logits"]) / r["temperature_on_val_hist"], -30.0, 30.0)))
        for r in runs
    ], axis=0)
    ens_logits = np.log(np.clip(ens_p, 1e-6, 1 - 1e-6) / np.clip(1 - ens_p, 1e-6, 1 - 1e-6))
    ens_164 = base.evaluate_slice(ens_logits, val_live, 1.0, thr=0.5)
    ens_162 = base.evaluate_slice(ens_logits[idx_human], [val_live[i] for i in idx_human], 1.0, thr=0.5)
    ens_154 = base.evaluate_slice(ens_logits[idx_nodis], [val_live[i] for i in idx_nodis], 1.0, thr=0.5)

    summary = {
        "schema": "ar-gate5-t5combo/v1",
        "dataset_sha256": ds_sha,
        "selection_rule": "val_hist_median_pr_auc_zero_val_live_peeking",
        "selected_seed": med_seed,
        "checkpoint_dir": str(save_dir),
        "model_checkpoint_sha256": ckpt_sha,
        "mean_f1": round(float(np.mean([r["val_live_164_thr05"]["f1"]["point"] for r in runs])), 4),
        "std_f1": round(float(np.std([r["val_live_164_thr05"]["f1"]["point"] for r in runs])), 4),
        "mean_pr_auc": round(float(np.mean([r["val_live_164_thr05"]["pr_auc"] for r in runs])), 4),
        "std_pr_auc": round(float(np.std([r["val_live_164_thr05"]["pr_auc"] for r in runs])), 4),
        "mean_acc": round(float(np.mean([r["val_live_164_thr05"]["accuracy"]["point"] for r in runs])), 4),
        "vh_median_val_live_164": med_run["val_live_164_thr05"],
        "ensemble3_val_live_164": ens_164,
        "ensemble3_val_live_162_human": ens_162,
        "ensemble3_val_live_154_nodissent": ens_154,
        "runs": runs,
    }
    (save_dir / "metadata.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    out_json = PROJECT_ROOT / "reports" / "training" / "v41_t5_combo.json"
    out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    emit(f"DONE T5_combo! Saved val_hist-median seed={med_seed} -> {save_dir} (SHA={ckpt_sha[:16]}...)")
    emit(f"  Mean F1={summary['mean_f1']:.4f} ± {summary['std_f1']:.4f} | Mean PR-AUC={summary['mean_pr_auc']:.4f} ± {summary['std_pr_auc']:.4f} | Mean Acc={summary['mean_acc']*100:.1f}%")
    emit(f"  vh-median (s={med_seed}) val_live_164: F1={med_run['val_live_164_thr05']['f1']['point']:.4f} {med_run['val_live_164_thr05']['f1']['ci95']} | PR-AUC={med_run['val_live_164_thr05']['pr_auc']:.4f}")
    emit(f"  Ens3 val_live_164: F1={ens_164['f1']['point']:.4f} {ens_164['f1']['ci95']} | PR-AUC={ens_164['pr_auc']:.4f} | human162={ens_162['f1']['point']:.4f} | nodis154={ens_154['f1']['point']:.4f}")


if __name__ == "__main__":
    main()
