#!/usr/bin/env python3
"""
Export the TWO cutoff-clean Gate 5 v4.1 models to `fp16` safetensors + standalone
ONNX `fp32` + Dynamic `INT8` quantized ONNX (`models_export/v4.1/`) and benchmark
CPU INT8 latency + exact prediction agreement vs PyTorch fp32 on `val_live` (164 pairs).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "preflight"))
import curator_preflight_v41 as pf41  # noqa: E402
import export_onnx_int8 as base_exp  # noqa: E402

FAM_SRC = PROJECT_ROOT / "models" / "ar-family-router-v2-efc680322"
SPEC_SRC = PROJECT_ROOT / "models" / "ar-spec-relation-v4.1-t5combo-vhbest"
DATASET_PATH = PROJECT_ROOT / "datasets" / "dataset_v4.1" / "all_records.json"


def benchmark_spec_cpu_int8(src_dir: Path, int8_dir: Path) -> dict:
    recs = [r for r in json.loads(DATASET_PATH.read_text(encoding="utf-8")) if r["split"] == "val_live"]
    cal = json.loads((src_dir / "calibration.json").read_text(encoding="utf-8"))
    temp = float(cal["temperature"])
    tok = AutoTokenizer.from_pretrained(src_dir)
    pt_mod = AutoModelForSequenceClassification.from_pretrained(src_dir, dtype=torch.float32)
    pt_mod.eval()

    sess_opts = ort.SessionOptions()
    sess_opts.intra_op_num_threads = 8
    sess = ort.InferenceSession(str(int8_dir / "model.onnx"), sess_options=sess_opts, providers=["CPUExecutionProvider"])
    in_names = {i.name for i in sess.get_inputs()}

    pt_probs = []
    onnx_probs = []
    lat_ms = []
    for r in recs:
        aa, bb, _, _ = pf41.build_diff_spans(r["text_a"], r["text_b"])
        enc_pt = tok([aa], [bb], padding=True, truncation=True, max_length=448, return_tensors="pt")
        with torch.no_grad():
            pt_l = float(pt_mod(**enc_pt).logits.squeeze().item())
        pt_probs.append(1.0 / (1.0 + np.exp(-np.clip(pt_l / temp, -30.0, 30.0))))

        enc_np = {k: v.numpy() for k, v in enc_pt.items() if k in in_names}
        t0 = time.perf_counter()
        out = sess.run(None, enc_np)[0]
        lat_ms.append((time.perf_counter() - t0) * 1000.0)
        on_l = float(np.squeeze(out))
        onnx_probs.append(1.0 / (1.0 + np.exp(-np.clip(on_l / temp, -30.0, 30.0))))

    y = np.array([int(r["label"]) for r in recs])
    pt_p = np.array(pt_probs)
    on_p = np.array(onnx_probs)
    pt_pred = (pt_p >= 0.5).astype(int)
    on_pred = (on_p >= 0.5).astype(int)
    agree = float(np.mean(pt_pred == on_pred))
    max_abs = float(np.max(np.abs(pt_p - on_p)))
    mean_abs = float(np.mean(np.abs(pt_p - on_p)))

    def _f1(yp):
        tp = int(np.sum((yp == 1) & (y == 1)))
        fp = int(np.sum((yp == 1) & (y == 0)))
        fn = int(np.sum((yp == 0) & (y == 1)))
        return round(2 * tp / max(1, 2 * tp + fp + fn), 4)

    return {
        "n_val_live": len(recs),
        "single_order_pt_f1": _f1(pt_pred),
        "single_order_int8_f1": _f1(on_pred),
        "pred_agreement_rate": round(agree, 4),
        "mean_abs_prob_diff": round(mean_abs, 4),
        "max_abs_prob_diff": round(max_abs, 4),
        "cpu_int8_p50_ms_per_pair": round(float(np.percentile(lat_ms, 50)), 2),
        "cpu_int8_mean_ms_per_pair": round(float(np.mean(lat_ms)), 2),
        "cpu_int8_p95_ms_per_pair": round(float(np.percentile(lat_ms, 95)), 2),
    }


def main() -> None:
    base_exp.EXPORT_ROOT = PROJECT_ROOT / "models_export" / "v4.1"
    fam_info = base_exp.export_seq_cls("ar-family-router-v2-efc680322", FAM_SRC, max_len=384)
    spec_info = base_exp.export_seq_cls("ar-spec-relation-v4.1-t5combo-vhbest", SPEC_SRC, max_len=448)
    cpu_bench = benchmark_spec_cpu_int8(
        SPEC_SRC,
        PROJECT_ROOT / "models_export" / "v4.1" / "onnx_int8" / "ar-spec-relation-v4.1-t5combo-vhbest",
    )
    report = {
        "schema": "ar-v41-onnx-int8-export-benchmark/v1",
        "family_router_export": fam_info,
        "spec_relation_export": spec_info,
        "spec_relation_cpu_int8_val_live_benchmark": cpu_bench,
    }
    out_p = PROJECT_ROOT / "reports" / "benchmarks" / "v41_cpu_onnx_benchmark.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("\n=== v4.1 ONNX INT8 CPU Benchmark ===")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
