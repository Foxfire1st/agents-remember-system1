# Plan 002 Phase 2 — Real Bucketed CPU & GPU Inference Latency Benchmark

- **Generated:** `2026-12-03T01:47:40.254976+00:00`
- **CPU:** `12th Gen Intel(R) Core(TM) i7-12700K` (`20` logical cores, `torch_num_threads=10`, FP32)
- **GPU:** `AMD Radeon RX 7900 XTX` (`torch 2.9.1+rocm6.4`, `bf16`)

| Model | Device | Bucket | Seq Len | p50 (ms/item) | p95 (ms/item) | 3-Seed Est. (ms/item) |
|---|---|---|---:|---:|---:|---:|
| `ModernBERT-base` | `cuda` | `le_512` | 384 | **15.73** | 17.93 | 47.2 |
| `ModernBERT-base` | `cuda` | `513_2048` | 1280 | **17.03** | 17.73 | 51.1 |
| `ModernBERT-base` | `cuda` | `2049_8192` | 4096 | **76.36** | 77.56 | 229.1 |
| `ModernBERT-base` | `cpu` | `le_512` | 384 | **202.57** | 214.8 | 607.7 |
| `ModernBERT-base` | `cpu` | `513_2048` | 1280 | **759.11** | 780.99 | 2277.3 |
| `ModernBERT-base` | `cpu` | `2049_8192` | 4096 | **4455.34** | 4495.43 | 13366.0 |
| `ModernBERT-large` | `cuda` | `le_512` | 384 | **16.39** | 23.55 | 49.2 |
| `ModernBERT-large` | `cuda` | `513_2048` | 1280 | **39.54** | 41.31 | 118.6 |
| `ModernBERT-large` | `cuda` | `2049_8192` | 4096 | **158.8** | 161.27 | 476.4 |
| `ModernBERT-large` | `cpu` | `le_512` | 384 | **534.11** | 544.26 | 1602.3 |
| `ModernBERT-large` | `cpu` | `513_2048` | 1280 | **1984.76** | 2020.54 | 5954.3 |
| `ModernBERT-large` | `cpu` | `2049_8192` | 4096 | **9349.35** | 10213.41 | 28048.1 |
| `Qwen3-Reranker-0.6B` | `cuda` | `le_512` | 384 | **18.34** | 19.39 | 55.0 |
| `Qwen3-Reranker-0.6B` | `cuda` | `513_2048` | 1280 | **55.42** | 56.56 | 166.3 |
| `Qwen3-Reranker-0.6B` | `cuda` | `2049_8192` | 4096 | **204.82** | 206.43 | 614.5 |
| `Qwen3-Reranker-0.6B` | `cuda` | `8193_16384` | 12288 | **947.86** | 951.32 | 2843.6 |
| `Qwen3-Reranker-0.6B` | `cpu` | `le_512` | 384 | **677.67** | 714.16 | 2033.0 |
| `Qwen3-Reranker-0.6B` | `cpu` | `513_2048` | 1280 | **2790.53** | 2859.98 | 8371.6 |
