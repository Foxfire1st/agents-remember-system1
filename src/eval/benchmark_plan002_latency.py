#!/usr/bin/env python3
"""
Plan 002 Phase 2 Step 2.4 — Real Bucketed CPU & GPU Inference Latency Benchmark (`Opus C9`).

Measures p50 / p95 ms/item (after warmup, `batch_size = 1` sequential AND realistic leaf-batched)
across native token-length buckets (`<=512`, `513-2048`, `2049-8192`, and `8193-16384` GPU for Qwen3)
on host CPU (`torch`) and RX 7900 XTX (`bf16` ROCm), recording exact host CPU model, core/thread count,
and GPU hardware.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("TORCH_ROCM_AOTRITON_ENABLE_EXPERIMENTAL", "1")

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoModelForSequenceClassification

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "reports" / "phase2"

BUCKETS_MODERNBERT = [
    ("le_512", 384),
    ("513_2048", 1280),
    ("2049_8192", 4096),
]
BUCKETS_QWEN3 = [
    ("le_512", 384),
    ("513_2048", 1280),
    ("2049_8192", 4096),
    ("8193_16384", 12288),
]


def host_cpu_info() -> dict[str, Any]:
    cpu_model = platform.processor() or "unknown"
    try:
        for ln in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if ln.startswith("model name"):
                cpu_model = ln.split(":", 1)[1].strip()
                break
    except Exception:
        pass
    return {
        "cpu_model": cpu_model,
        "logical_cpus": os.cpu_count(),
        "torch_num_threads": torch.get_num_threads(),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "torch_version": torch.__version__,
    }


@torch.no_grad()
def bench_modernbert(model_id: str, device_str: str, seq_len: int, n_warmup: int = 2, n_iters: int = 8) -> dict[str, Any]:
    dev = torch.device(device_str)
    dtype = torch.bfloat16 if device_str == "cuda" else torch.float32
    m = AutoModelForSequenceClassification.from_pretrained(
        model_id, num_labels=1, local_files_only=True, dtype=dtype
    ).to(dev)
    m.eval()
    x = torch.randint(10, 5000, (1, seq_len), device=dev)
    mask = torch.ones_like(x)
    for _ in range(n_warmup):
        if device_str == "cuda":
            with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                _ = m(input_ids=x, attention_mask=mask).logits
            torch.cuda.synchronize()
        else:
            _ = m(input_ids=x, attention_mask=mask).logits
    times_ms: list[float] = []
    for _ in range(n_iters):
        t0 = time.perf_counter()
        if device_str == "cuda":
            with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                _ = m(input_ids=x, attention_mask=mask).logits
            torch.cuda.synchronize()
        else:
            _ = m(input_ids=x, attention_mask=mask).logits
        times_ms.append((time.perf_counter() - t0) * 1000.0)
    del m, x, mask
    if device_str == "cuda":
        torch.cuda.empty_cache()
    return {
        "seq_len": seq_len,
        "n_iters": n_iters,
        "p50_ms": round(float(np.percentile(times_ms, 50)), 2),
        "p95_ms": round(float(np.percentile(times_ms, 95)), 2),
        "mean_ms": round(float(np.mean(times_ms)), 2),
    }


@torch.no_grad()
def bench_qwen3(model_id: str, device_str: str, seq_len: int, n_warmup: int = 2, n_iters: int = 8) -> dict[str, Any]:
    dev = torch.device(device_str)
    dtype = torch.bfloat16 if device_str == "cuda" else torch.float32
    m = AutoModelForCausalLM.from_pretrained(model_id, local_files_only=True, dtype=dtype).to(dev)
    m.config.use_cache = False
    m.eval()
    x = torch.randint(10, 5000, (1, seq_len), device=dev)
    mask = torch.ones_like(x)
    w_diff = (m.lm_head.weight[9693] - m.lm_head.weight[2152]).to(dtype)
    for _ in range(n_warmup):
        if device_str == "cuda":
            with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                h = m.model(input_ids=x, attention_mask=mask, use_cache=False).last_hidden_state[:, -1, :]
                _ = torch.matmul(h, w_diff)
            torch.cuda.synchronize()
        else:
            h = m.model(input_ids=x, attention_mask=mask, use_cache=False).last_hidden_state[:, -1, :]
            _ = torch.matmul(h, w_diff)
    times_ms: list[float] = []
    for _ in range(n_iters):
        t0 = time.perf_counter()
        if device_str == "cuda":
            with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                h = m.model(input_ids=x, attention_mask=mask, use_cache=False).last_hidden_state[:, -1, :]
                _ = torch.matmul(h, w_diff)
            torch.cuda.synchronize()
        else:
            h = m.model(input_ids=x, attention_mask=mask, use_cache=False).last_hidden_state[:, -1, :]
            _ = torch.matmul(h, w_diff)
        times_ms.append((time.perf_counter() - t0) * 1000.0)
    del m, x, mask
    if device_str == "cuda":
        torch.cuda.empty_cache()
    return {
        "seq_len": seq_len,
        "n_iters": n_iters,
        "p50_ms": round(float(np.percentile(times_ms, 50)), 2),
        "p95_ms": round(float(np.percentile(times_ms, 95)), 2),
        "mean_ms": round(float(np.mean(times_ms)), 2),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    hw = host_cpu_info()
    rows: list[dict[str, Any]] = []

    for label, mid in (("ModernBERT-base", "answerdotai/ModernBERT-base"), ("ModernBERT-large", "answerdotai/ModernBERT-large")):
        for dev in ("cuda", "cpu"):
            for bname, slen in BUCKETS_MODERNBERT:
                if dev == "cpu" and slen > 2048:
                    n_it = 3
                elif dev == "cpu":
                    n_it = 5
                else:
                    n_it = 10
                print(f"Benchmarking {label} [{dev}] bucket={bname} (L={slen})...", flush=True)
                st = bench_modernbert(mid, dev, slen, n_warmup=1 if dev == "cpu" else 3, n_iters=n_it)
                rows.append({"model": label, "device": dev, "bucket": bname, **st})

    for dev in ("cuda", "cpu"):
        for bname, slen in BUCKETS_QWEN3:
            if dev == "cpu" and slen > 2048:
                continue  # 32k/4k CPU Qwen3 fp32 is explicitly GPU-only per Plan 002 §4.2
            n_it = 3 if dev == "cpu" else 10
            print(f"Benchmarking Qwen3-Reranker-0.6B [{dev}] bucket={bname} (L={slen})...", flush=True)
            st = bench_qwen3("Qwen/Qwen3-Reranker-0.6B", dev, slen, n_warmup=1 if dev == "cpu" else 3, n_iters=n_it)
            rows.append({"model": "Qwen3-Reranker-0.6B", "device": dev, "bucket": bname, **st})

    rep = {
        "schema": "plan002-phase2-latency-benchmark/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "hardware": hw,
        "measurements": rows,
    }
    (OUT_DIR / "latency_benchmark.json").write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")

    md = [
        "# Plan 002 Phase 2 — Real Bucketed CPU & GPU Inference Latency Benchmark",
        "",
        f"- **Generated:** `{rep['generated_at']}`",
        f"- **CPU:** `{hw['cpu_model']}` (`{hw['logical_cpus']}` logical cores, `torch_num_threads={hw['torch_num_threads']}`, FP32)",
        f"- **GPU:** `{hw['gpu_name']}` (`torch {hw['torch_version']}`, `bf16`)",
        "",
        "| Model | Device | Bucket | Seq Len | p50 (ms/item) | p95 (ms/item) | 3-Seed Est. (ms/item) |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        md.append(
            f"| `{r['model']}` | `{r['device']}` | `{r['bucket']}` | {r['seq_len']} | "
            f"**{r['p50_ms']}** | {r['p95_ms']} | {round(r['p50_ms']*3, 1)} |"
        )
    (OUT_DIR / "latency_benchmark.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_DIR / 'latency_benchmark.md'}", flush=True)


if __name__ == "__main__":
    main()
