#!/usr/bin/env python3
"""
Step 1 Benchmark — CPU ONNX Runtime + Dynamic INT8 vs PyTorch CPU vs RX 7900 XTX GPU.

Measures:
  1. Disk footprint (`fp32` vs `fp16` vs `onnx_fp32` vs `onnx_int8`)
  2. Cold boot time & per-query CPU latency on D1-D6 (PyTorch CPU vs ONNX FP32 vs ONNX INT8)
  3. Exact accuracy/calibration fidelity of ONNX INT8 on:
     - `val_hist_clean` (317 real pairs) and `val_live_57` (57 hardest live pairs)
     - 19 Phase B2 items (`DUMMY-6`, `CAP-L1`, `BUG-L62`) + 26 `ar-rh-proof-skeleton` items (45 items total!)
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

EXP_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EXP_DIR / "src" / "preflight"))

from curator_preflight_onnx import CuratorPreflightONNX, build_diff_spans, encode_batch_ort, softmax  # noqa: E402


def main() -> None:
    export_summary = json.loads((EXP_DIR / "models_export" / "export_summary.json").read_text(encoding="utf-8"))
    b2_bundle = json.loads((EXP_DIR / "archive" / "system12_harness" / "phase_b2" / "phase_b2_bundle.json").read_text(encoding="utf-8"))
    rh_packs = json.loads((EXP_DIR / "archive" / "cross_repo_rh" / "rh_replay_packs.json").read_text(encoding="utf-8"))

    # 1. Benchmark ONNX FP32 CPU vs ONNX INT8 CPU on DUMMY-6
    bench_rows = {}
    for variant in ("onnx_fp32", "onnx_int8"):
        exp_dir = EXP_DIR / "models_export" / variant
        eng = CuratorPreflightONNX(memory_root=Path(b2_bundle["dummy"]["snapshot_dir"]), export_dir=exp_dir)
        # Warmup 1 query (not timed)
        _ = eng.preflight("Warmup query for CPU cache.", touched_files=[])
        lats = []
        sub = {"emb": [], "fam": [], "spec": []}
        verdicts = {}
        for it in b2_bundle["dummy"]["items"]:
            pf = eng.preflight(it["draft_statement"], touched_files=it["touched_files"])
            lats.append(pf["latency_ms"]["total"])
            sub["emb"].append(pf["latency_ms"]["embed_hybrid"])
            sub["fam"].append(pf["latency_ms"]["family_router_v2"])
            sub["spec"].append(pf["latency_ms"]["spec_relation_v3"])
            verdicts[it["item_id"]] = (
                pf["verdict"],
                pf["collisions"][0]["inv_id"] if pf["collisions"] else None,
                (pf["family_decision"]["recommended"] or {}).get("id"),
            )
        bench_rows[variant] = {
            "boot_sec": round(eng.boot_sec, 2),
            "avg_ms": round(sum(lats) / len(lats), 1),
            "avg_emb_ms": round(sum(sub["emb"]) / len(sub["emb"]), 1),
            "avg_fam_ms": round(sum(sub["fam"]) / len(sub["fam"]), 1),
            "avg_spec_ms": round(sum(sub["spec"]) / len(sub["spec"]), 1),
            "verdicts": verdicts,
        }
        print(
            f"[{variant:9s}] boot={eng.boot_sec:.2f}s | avg={bench_rows[variant]['avg_ms']}ms "
            f"(emb={bench_rows[variant]['avg_emb_ms']} fam={bench_rows[variant]['avg_fam_ms']} spec={bench_rows[variant]['avg_spec_ms']})",
            flush=True,
        )

    # 2. Parity check: ONNX INT8 CPU vs GPU bf16 reference across ALL 19 AR Phase B2 items + 26 RH items (45 items!)
    ar_verdict_same = ar_col_same = ar_fam_same = ar_tot = 0
    ar_diffs = []
    for sk in ("dummy", "CAP-L1", "BUG-L62"):
        pack = b2_bundle[sk]
        eng = CuratorPreflightONNX(memory_root=Path(pack["snapshot_dir"]), export_dir=EXP_DIR / "models_export" / "onnx_int8")
        for it in pack["items"]:
            ar_tot += 1
            ref = it["system1_preflight"]
            got = eng.preflight(it["draft_statement"], touched_files=it["touched_files"])
            r_col = ref["collisions"][0]["inv_id"] if ref["collisions"] else None
            g_col = got["collisions"][0]["inv_id"] if got["collisions"] else None
            r_fam = (ref["family_decision"]["recommended"] or {}).get("id")
            g_fam = (got["family_decision"]["recommended"] or {}).get("id")
            vs = ref["verdict"] == got["verdict"]
            cs = r_col == g_col
            fs = r_fam == g_fam
            ar_verdict_same += int(vs)
            ar_col_same += int(cs)
            ar_fam_same += int(fs)
            if not (vs and cs and fs):
                ar_diffs.append({
                    "item": it["item_id"],
                    "ref": (ref["verdict"], r_col, r_fam),
                    "int8": (got["verdict"], g_col, g_fam),
                })

    rh_u_hit = rh_u_tot = rh_m_clean = rh_m_tot = rh_col_same = rh_tot = 0
    rh_diffs = []
    for pack in rh_packs:
        eng = CuratorPreflightONNX(memory_root=Path(pack["snapshot_dir"]), export_dir=EXP_DIR / "models_export" / "onnx_int8")
        for it in pack["items"]:
            rh_tot += 1
            ref = it["system1_preflight"]
            got = eng.preflight(it["draft_statement"], touched_files=it["touched_files"])
            ht = it["historical_truth"]
            r_col = ref["collisions"][0]["inv_id"] if ref["collisions"] else None
            g_col = got["collisions"][0]["inv_id"] if got["collisions"] else None
            rh_col_same += int(r_col == g_col)
            if ht["action"] == "UPDATE_EXISTING":
                rh_u_tot += 1
                rh_u_hit += int(g_col == ht["inv_id"])
            else:
                rh_m_tot += 1
                rh_m_clean += int(g_col is None)
            if r_col != g_col:
                rh_diffs.append({"item": it["item_id"], "ref_col": r_col, "int8_col": g_col})

    # 3. Direct val_live_57 fidelity check on ONNX INT8 Spec Relation v3.1
    graded_live = json.loads((EXP_DIR / "datasets" / "dataset_v3" / "graded_live_pairs.json").read_text(encoding="utf-8"))
    labels = ["COEXISTS", "EQUIVALENT", "A_STRONGER", "B_STRONGER", "CONTRADICTS"]
    l2i = {l: i for i, l in enumerate(labels)}
    eng_live = CuratorPreflightONNX(memory_root=Path(b2_bundle["dummy"]["snapshot_dir"]), export_dir=EXP_DIR / "models_export" / "onnx_int8")
    pairs_57 = [build_diff_spans(r["statement_a"], r["statement_b"]) for r in graded_live]
    t0 = time.perf_counter()
    # Batch 16 for CPU efficiency
    logits_chunks = []
    for start in range(0, len(pairs_57), 16):
        feed = encode_batch_ort(eng_live.spec_tok, pairs_57[start : start + 16], eng_live.spec_in_names)
        logits_chunks.append(eng_live.spec_sess.run(["logits"], feed)[0])
    l57 = np.vstack(logits_chunks)
    ms_57 = 1000.0 * (time.perf_counter() - t0) / len(pairs_57)
    probs_57 = softmax(l57 / eng_live.spec_temp)
    y_true = np.array([l2i[r["clean_label"]] for r in graded_live])
    y_pred = np.argmax(probs_57, axis=-1)
    acc_57 = float((y_true == y_pred).mean())
    tp_c = int(((y_true == 0) & (y_pred == 0)).sum())
    fp_c = int(((y_true != 0) & (y_pred == 0)).sum())
    fn_c = int(((y_true == 0) & (y_pred != 0)).sum())
    coex_f1 = 2 * tp_c / max(2 * tp_c + fp_c + fn_c, 1)
    non_coex_recall = sum(1 for yt, p in zip(y_true.tolist(), probs_57.tolist()) if yt != 0 and (1.0 - p[0]) >= 0.5)
    non_coex_tot = int((y_true != 0).sum())

    # 4. Also measure PyTorch CPU fp32 baseline for apples-to-apples comparison on D1-D6
    from curator_preflight_v2 import CuratorPreflightV2
    pt_cpu = CuratorPreflightV2(memory_root=Path(b2_bundle["dummy"]["snapshot_dir"]), device="cpu")
    pt_lats = []
    for it in b2_bundle["dummy"]["items"]:
        pf = pt_cpu.preflight(it["draft_statement"], touched_files=it["touched_files"])
        pt_lats.append(pf["latency_ms"]["total"])
    pt_cpu_avg = round(sum(pt_lats) / len(pt_lats), 1)
    print(f"[pt_cpu   ] boot={pt_cpu.boot_sec:.2f}s | avg={pt_cpu_avg}ms", flush=True)

    out = {
        "sizes": export_summary,
        "cpu_latency_d1_d6": {
            "pytorch_cpu_fp32": {"boot_sec": round(pt_cpu.boot_sec, 2), "avg_ms": pt_cpu_avg},
            "onnx_cpu_fp32": {k: v for k, v in bench_rows["onnx_fp32"].items() if k != "verdicts"},
            "onnx_cpu_int8": {k: v for k, v in bench_rows["onnx_int8"].items() if k != "verdicts"},
            "gpu_rx7900xtx_bf16_ref": {"boot_sec": 7.3, "avg_ms": 138.9},
        },
        "parity_ar_19": {
            "verdict_match": f"{ar_verdict_same}/{ar_tot}",
            "top1_collision_match": f"{ar_col_same}/{ar_tot}",
            "top1_family_match": f"{ar_fam_same}/{ar_tot}",
            "diffs": ar_diffs,
        },
        "parity_rh_26": {
            "top1_collision_match": f"{rh_col_same}/{rh_tot}",
            "updates_top1": f"{rh_u_hit}/{rh_u_tot}",
            "mints_clean": f"{rh_m_clean}/{rh_m_tot}",
            "diffs": rh_diffs,
        },
        "val_live_57_int8": {
            "acc": round(acc_57, 4),
            "coexists_f1": round(coex_f1, 4),
            "true_finding_recall": f"{non_coex_recall}/{non_coex_tot}",
            "ms_per_pair": round(ms_57, 1),
        },
    }
    (EXP_DIR / "cpu_onnx_benchmark.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

    # Render clean markdown report
    fam_s = export_summary["family_router_v2"]
    spec_s = export_summary["spec_relation_v31"]
    emb_s = export_summary["bge_embedder"]
    tot_src = fam_s["src_fp32_mb"] + spec_s["src_fp32_mb"]
    tot_fp16 = fam_s["fp16_mb"] + spec_s["fp16_mb"]
    tot_int8_trained = fam_s["onnx_int8_mb"] + spec_s["onnx_int8_mb"]
    tot_int8_all = tot_int8_trained + emb_s["onnx_int8_mb"]
    speedup = pt_cpu_avg / max(bench_rows["onnx_int8"]["avg_ms"], 1.0)

    md = [
        "# Step 1 — CPU ONNX Runtime + Dynamic INT8 Benchmark (Zero PyTorch Dependency)",
        "",
        "## 1. Disk Footprint Reduction",
        "",
        "| Model | Trained `fp32` | HF `fp16` | ONNX `fp32` | **ONNX `INT8` *(w/ Gather)*** |",
        "| --- | ---: | ---: | ---: | ---: |",
        f"| `AR-Family-Router-v2` (278M) | `{fam_s['src_fp32_mb']:.1f} MB` | `{fam_s['fp16_mb']:.1f} MB` | `{fam_s['onnx_fp32_mb']:.1f} MB` | **`{fam_s['onnx_int8_mb']:.1f} MB`** |",
        f"| `AR-Spec-Relation-v3.1` (435M) | `{spec_s['src_fp32_mb']:.1f} MB` | `{spec_s['fp16_mb']:.1f} MB` | `{spec_s['onnx_fp32_mb']:.1f} MB` | **`{spec_s['onnx_int8_mb']:.1f} MB`** |",
        f"| **Trained System-1 Subtotal** | **`{tot_src:.1f} MB`** | **`{tot_fp16:.1f} MB`** | `{fam_s['onnx_fp32_mb']+spec_s['onnx_fp32_mb']:.1f} MB` | **`{tot_int8_trained:.1f} MB`** *(`{tot_src/tot_int8_trained:.1f}×` smaller!)* |",
        f"| `bge-large-en-v1.5` (Stage-1) | `~1280 MB` | `~640 MB` | `{emb_s['onnx_fp32_mb']:.1f} MB` | **`{emb_s['onnx_int8_mb']:.1f} MB`** *(cos parity `{emb_s['cos_parity']}`)* |",
        f"| **Full 3-Model Stack** | `~4.0 GB` | `~2.0 GB` | `~4.0 GB` | **`{tot_int8_all:.1f} MB` (`{tot_int8_all/1024:.2f} GB`)** |",
        "",
        "## 2. Speed Benchmark (`D1`–`D6` on 20-Core CPU vs RX 7900 XTX GPU)",
        "",
        "| Runtime | PyTorch Required? | Cold Boot *(cached blobs)* | **Avg Latency / Query** | Breakdown (`emb / fam / spec`) | Speedup vs PyTorch CPU |",
        "| --- | :---: | ---: | ---: | :---: | ---: |",
        f"| PyTorch `fp32` CPU | Yes (~4 GB) | `{pt_cpu.boot_sec:.2f} s` | `{pt_cpu_avg:.1f} ms` | — | `1.0×` |",
        f"| ONNX Runtime `fp32` CPU | **NO** | `{bench_rows['onnx_fp32']['boot_sec']:.2f} s` | `{bench_rows['onnx_fp32']['avg_ms']:.1f} ms` | `{bench_rows['onnx_fp32']['avg_emb_ms']} / {bench_rows['onnx_fp32']['avg_fam_ms']} / {bench_rows['onnx_fp32']['avg_spec_ms']} ms` | `{pt_cpu_avg/bench_rows['onnx_fp32']['avg_ms']:.2f}×` |",
        f"| **ONNX Runtime `INT8` CPU** | **NO** | **`{bench_rows['onnx_int8']['boot_sec']:.2f} s`** | **`{bench_rows['onnx_int8']['avg_ms']:.1f} ms`** | `{bench_rows['onnx_int8']['avg_emb_ms']} / {bench_rows['onnx_int8']['avg_fam_ms']} / {bench_rows['onnx_int8']['avg_spec_ms']} ms` | **`{speedup:.2f}×`** |",
        "| RX 7900 XTX GPU (`bf16` ref) | Yes (ROCm) | `7.30 s` | `138.9 ms` | — | *(GPU ref)* |",
        "",
        "## 3. Accuracy & Parity Check (ONNX `INT8` CPU vs GPU `bf16` Reference)",
        "",
        f"- **AR 19-Item Suite (`DUMMY-6` + `CAP-L1` + `BUG-L62`):**",
        f"  - Top-1 Collision `INV-ID` exact match: **`{ar_col_same}/{ar_tot}`**",
        f"  - Top-1 Family `FAM-ID` exact match: **`{ar_fam_same}/{ar_tot}`**",
        f"  - Verdict exact match: **`{ar_verdict_same}/{ar_tot}`**",
        f"- **Cross-Repo Lean/RH 26-Item Replay (`ar-rh-proof-skeleton`):**",
        f"  - Top-1 Collision exact match vs GPU: **`{rh_col_same}/{rh_tot}`**",
        f"  - Updates Top-1 Hit: **`{rh_u_hit}/{rh_u_tot}`** | Mints Zero-FP Clean: **`{rh_m_clean}/{rh_m_tot}`**",
        f"- **`val_live_57` (`57` hardest live `ar-agents-remember` pairs):**",
        f"  - 5-Class Acc: **`{acc_57*100:.1f}%`** *(GPU `bf16` ref: `40.4%`)*",
        f"  - `COEXISTS` F1: **`{coex_f1:.3f}`** *(GPU `bf16` ref: `0.581`)*",
        f"  - True-Finding Action Recall: **`{non_coex_recall}/{non_coex_tot}`** *(GPU ref: `13/13`)*",
        "",
    ]
    if ar_diffs or rh_diffs:
        md.append("### Any Parity Diffs Observed")
        for d in ar_diffs:
            md.append(f"- AR `{d['item']}`: ref={d['ref']} vs int8={d['int8']}")
        for d in rh_diffs:
            md.append(f"- RH `{d['item']}`: ref_col={d['ref_col']} vs int8_col={d['int8_col']}")
        md.append("")

    report = "\n".join(md)
    (EXP_DIR / "cpu_onnx_benchmark_report.md").write_text(report, encoding="utf-8")
    print("\n" + report, flush=True)


if __name__ == "__main__":
    main()
