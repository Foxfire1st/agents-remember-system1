# Plan 002 Phase 2 — Consolidated Multi-Backbone Shootout & Offline Gate Report

- **Generated:** `2026-12-03T08:08:31.442587+00:00`
- **Dataset:** `datasets/upstream_hunk_v2/` (`MANIFEST.json` SHA-256 `7467ea9713d99c5cb89410145924635c3c39a90f46dac39e56452e7e39689106`)
- **Pre-Registration:** `protocols/pre_registration_plan002.md` (`plan002-pre-reg/v2`)
- **Split CRC Headroom:** `T1 K_pos_leaves_cal = 50` (`1-miss = 0.0392 <= 0.05`); `T2 K_pos_leaves_cal = 51` (`1-miss = 0.0385 <= 0.05`, `T2-NonFile K = 48`, `1-miss = 0.0408 <= 0.05`).

## 1. Task 1 (`linked_hunk_impact`) — Head-to-Head Shootout & Gate Verdict

> **Coverage Gap Disclosure (`Opus C7`):** Unjoinable pre-existing `INV-*` rows (`hasDiffHunks == false`) total `1607` pre-cutoff (`60` pos), `37` post-cutoff (`7` pos), and `6` RH OOD (`6` pos). At serving time these deterministically escalate to `UNCERTAIN_VERIFY` (`0` silent misses, `0` compression credit), so **all-history recall >= joinable recall**.

### 1.1 Primary Gate (`post_cutoff_blind_item_clean`) & Companion Splits

| Model | Split | PR-AUC | ROC-AUC | Esc (%) | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |
|---|---|---:|---:|---:|---:|---|---|---:|
| `T0-Struct-HGB` (A2+T0) | `post_cutoff_blind_item_clean` | 0.3007 | 0.7583 | 0.0% | **9.9%** | 6.2% [0.2%, 30.2%] | 2.1% | 0 |
| `T0-Struct-HGB` (A2+T0) | `post_cutoff_blind` | 0.2815 | 0.7636 | 0.0% | **9.8%** | 5.6% [0.1%, 27.3%] | 1.8% | 0 |
| `T0-Struct-HGB` (A2+T0) | `val` | 0.2932 | 0.7185 | 0.0% | **10.0%** | 1.5% [0.0%, 8.0%] | 0.8% | 1 |
| `T0-Struct-HGB` (A2+T0) | `post_cutoff_blind_unseen_inv` | 0.3358 | 0.688 | 0.0% | **0.0%** | 16.7% [0.4%, 64.1%] | 11.1% | 0 |
| `T0-Struct-HGB` (A2+T0) | `val_unseen_inv` | 0.2103 | 0.4526 | 0.0% | **0.0%** | 0.0% [0.0%, 52.2%] | 0.0% | 0 |
| `T0-Struct-HGB` (A2+T0) | `rh_ood` | 0.8127 | 0.7858 | 0.0% | **37.5%** | 0.0% [0.0%, 14.2%] | 0.0% | 0 |
| `T0-Struct-LR` (A2+T0) | `post_cutoff_blind_item_clean` | 0.2121 | 0.6209 | 0.0% | **23.2%** | 0.0% [0.0%, 20.6%] | 0.0% | 0 |
| `T0-Struct-LR` (A2+T0) | `post_cutoff_blind` | 0.2141 | 0.6135 | 0.0% | **21.8%** | 0.0% [0.0%, 18.5%] | 0.0% | 0 |
| `T0-Struct-LR` (A2+T0) | `val` | 0.2921 | 0.6982 | 0.0% | **20.5%** | 9.0% [3.4%, 18.5%] | 9.4% | 5 |
| `T0-Struct-LR` (A2+T0) | `post_cutoff_blind_unseen_inv` | 0.3954 | 0.7628 | 0.0% | **13.3%** | 0.0% [0.0%, 45.9%] | 0.0% | 0 |
| `T0-Struct-LR` (A2+T0) | `val_unseen_inv` | 0.4805 | 0.7053 | 0.0% | **15.8%** | 0.0% [0.0%, 52.2%] | 0.0% | 0 |
| `T0-Struct-LR` (A2+T0) | `rh_ood` | 0.8229 | 0.7733 | 0.0% | **20.8%** | 8.3% [1.0%, 27.0%] | 12.0% | 1 |
| `T0-TFIDF-LR` (A2+T0) | `post_cutoff_blind_item_clean` | 0.5684 | 0.8722 | 0.0% | **22.7%** | 0.0% [0.0%, 20.6%] | 0.0% | 0 |
| `T0-TFIDF-LR` (A2+T0) | `post_cutoff_blind` | 0.519 | 0.8472 | 0.0% | **20.0%** | 0.0% [0.0%, 18.5%] | 0.0% | 0 |
| `T0-TFIDF-LR` (A2+T0) | `val` | 0.3621 | 0.7819 | 0.0% | **27.5%** | 4.5% [0.9%, 12.5%] | 7.5% | 2 |
| `T0-TFIDF-LR` (A2+T0) | `post_cutoff_blind_unseen_inv` | 0.217 | 0.7201 | 0.0% | **8.0%** | 0.0% [0.0%, 45.9%] | 0.0% | 0 |
| `T0-TFIDF-LR` (A2+T0) | `val_unseen_inv` | 0.5467 | 0.7579 | 0.0% | **26.3%** | 0.0% [0.0%, 52.2%] | 0.0% | 0 |
| `T0-TFIDF-LR` (A2+T0) | `rh_ood` | 0.8442 | 0.7767 | 0.0% | **4.2%** | 8.3% [1.0%, 27.0%] | 12.0% | 1 |
| `plan002_modernbert_large_t1` | `post_cutoff_blind_item_clean` | 0.3735 | 0.7756 | 12.18% | **32.0%** | 6.2% [0.2%, 30.2%] | 4.2% | 0 |
| `plan002_modernbert_large_t1` | `post_cutoff_blind` | 0.3457 | 0.8002 | 14.63% | **34.2%** | 5.6% [0.1%, 27.3%] | 3.6% | 0 |
| `plan002_modernbert_large_t1` | `val` | 0.3236 | 0.734 | 7.43% | **23.1%** | 4.5% [0.9%, 12.5%] | 2.3% | 0 |
| `plan002_modernbert_large_t1` | `post_cutoff_blind_unseen_inv` | 0.5282 | 0.8568 | 21.43% | **30.7%** | 16.7% [0.4%, 64.1%] | 16.7% | 0 |
| `plan002_modernbert_large_t1` | `val_unseen_inv` | 0.5769 | 0.8211 | 8.33% | **5.3%** | 0.0% [0.0%, 52.2%] | 0.0% | 0 |
| `plan002_modernbert_large_t1` | `rh_ood` | 0.794 | 0.7267 | 14.29% | **41.7%** | 20.8% [7.1%, 42.1%] | 5.6% | 2 |
| `plan002_qwen3_06b_t1` | `post_cutoff_blind_item_clean` | 0.5926 | 0.9268 | 3.55% | **18.2%** | 0.0% [0.0%, 20.6%] | 0.0% | 0 |
| `plan002_qwen3_06b_t1` | `post_cutoff_blind` | 0.5916 | 0.9325 | 4.47% | **16.0%** | 0.0% [0.0%, 18.5%] | 0.0% | 0 |
| `plan002_qwen3_06b_t1` | `val` | 0.4673 | 0.8164 | 5.42% | **11.2%** | 0.0% [0.0%, 5.4%] | 0.0% | 0 |
| `plan002_qwen3_06b_t1` | `post_cutoff_blind_unseen_inv` | 0.4872 | 0.8504 | 5.95% | **6.7%** | 0.0% [0.0%, 45.9%] | 0.0% | 0 |
| `plan002_qwen3_06b_t1` | `val_unseen_inv` | 0.6755 | 0.7789 | 12.5% | **21.1%** | 0.0% [0.0%, 52.2%] | 0.0% | 0 |
| `plan002_qwen3_06b_t1` | `rh_ood` | 0.8697 | 0.8267 | 2.04% | **0.0%** | 0.0% [0.0%, 14.2%] | 0.0% | 0 |

### 1.2 Diagnostic Only (Non-Gate): `Qwen3-Reranker-0.6B` `T1` Risk-Compression Curve (`cal`-Calibrated)

> **Honest Pre-Registration Disclosure:** Under the locked pre-registered `alpha_FN = 0.05` (`K = 50`, allowing `<= 1.55` leaf-loss units across 50 `cal` leaves), **no `T1` model clears `>= 50%` compression** (`ModernBERT-large` `32.0%`, `Qwen3-0.6B` `18.2%` at `0/18` FN). Yet `Qwen3-0.6B` achieves **`ROC-AUC = 0.9325` (`PR-AUC = 0.5926`)** on `post_cutoff_blind`; the diagnostic table below isolates the finite-sample CRC conservatism effect (strictly calibrated on `cal`, never tuned on blind):

| Diagnostic $\alpha_{\text{FN}}$ (`cal`) | $\lambda^*$ | `val` Compr. (`Macro FNR`, HS) | **`post_cutoff_blind` Compr.** (`Micro` / `Macro` FNR, HS) | `rh_ood` Compr. (`Micro FNR`, HS) |
|---:|---:|---|---|---|
| `0.05` | `0.0449` | 11.2% (0.0%, 0 HS) | **16.0%** (0/18 = 0.0% / 0.0%, 0 HS) | 0.0% (0/24 = 0.0%, 0 HS) |
| `0.08` | `0.1077` | 43.8% (2.9%, 1 HS) | **58.2%** (1/18 = 5.6% / 3.6%, 0 HS) | 20.8% (2/24 = 8.3%, 0 HS) |
| `0.10` | `0.1592` | 54.5% (16.1%, 3 HS) | **66.7%** (1/18 = 5.6% / 3.6%, 0 HS) | 45.8% (4/24 = 16.7%, 1 HS) |
| `0.12` | `0.1969` | 60.8% (16.7%, 3 HS) | **72.4%** (1/18 = 5.6% / 3.6%, 0 HS) | 66.7% (5/24 = 20.8%, 1 HS) |
| `0.15` | `0.2352` | 64.3% (16.7%, 3 HS) | **79.1%** (1/18 = 5.6% / 3.6%, 0 HS) | 75.0% (5/24 = 20.8%, 1 HS) |

## 2. Task 2 (`unexplained_hunk_triage`, Covered Non-`deleteOnly`) — Head-to-Head Shootout

> **Small-Sample Power Caveat (`Opus C9`, `Riemann #2`):** `t2_post_cutoff_blind` contains `101` rows (`30` pos, `71` neg) across `6` leaves (`2` pos leaves, `0` `only_file_locator` pos). Both `T2-All` (`K=51`) and pre-registered `T2-NonFile` (`K=48`, excluding `only_file_locator` lockfile spillover) calibrations are reported below.

### 2.1 Primary `T2-All` Calibration (`K_pos_leaves_cal = 51`)

| Model | Split | PR-AUC | ROC-AUC | Esc (%) | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | Non-File Pos FNR |
|---|---|---:|---:|---:|---:|---|---|---:|
| `T0-Struct-HGB` (A2+T0) | `post_cutoff_blind_item_clean` | 0.6331 | 0.7808 | 0.0% | **21.1%** | 0.0% [0.0%, 11.6%] | 0.0% | 0.0% |
| `T0-Struct-HGB` (A2+T0) | `val` | 0.4739 | 0.6118 | 0.0% | **17.2%** | 4.5% [2.4%, 7.6%] | 3.5% | 3.8% |
| `T0-Struct-HGB` (A2+T0) | `rh_ood` | 0.2934 | 0.5437 | 0.0% | **2.7%** | 15.8% [3.4%, 39.6%] | 25.0% | 15.8% |
| `T0-Struct-LR` (A2+T0) | `post_cutoff_blind_item_clean` | 0.5725 | 0.7242 | 0.0% | **14.1%** | 3.3% [0.1%, 17.2%] | 1.8% | 3.3% |
| `T0-Struct-LR` (A2+T0) | `val` | 0.4865 | 0.6133 | 0.0% | **15.5%** | 3.5% [1.7%, 6.3%] | 2.5% | 2.7% |
| `T0-Struct-LR` (A2+T0) | `rh_ood` | 0.2777 | 0.5 | 0.0% | **1.4%** | 15.8% [3.4%, 39.6%] | 25.0% | 15.8% |
| `T0-TFIDF-LR` (A2+T0) | `post_cutoff_blind_item_clean` | 0.7354 | 0.8601 | 0.0% | **45.1%** | 3.3% [0.1%, 17.2%] | 1.8% | 3.3% |
| `T0-TFIDF-LR` (A2+T0) | `val` | 0.5114 | 0.6924 | 0.0% | **27.5%** | 3.1% [1.4%, 5.8%] | 2.8% | 2.3% |
| `T0-TFIDF-LR` (A2+T0) | `rh_ood` | 0.3125 | 0.6031 | 0.0% | **14.9%** | 15.8% [3.4%, 39.6%] | 25.0% | 15.8% |
| `plan002_modernbert_base_t2` | `post_cutoff_blind_item_clean` | 0.6612 | 0.8418 | 0.0% | **46.5%** | 0.0% [0.0%, 11.6%] | 0.0% | 0.0% |
| `plan002_modernbert_base_t2` | `val` | 0.5805 | 0.7522 | 0.13% | **28.2%** | 1.7% [0.6%, 4.0%] | 0.7% | 0.0% |
| `plan002_modernbert_base_t2` | `rh_ood` | 0.3161 | 0.6408 | 0.0% | **18.9%** | 0.0% [0.0%, 17.6%] | 0.0% | 0.0% |

### 2.2 Pre-Registered `T2-NonFile` Companion Calibration (`K_pos_leaves_cal = 48`, Excluding `only_file_locator` Spillover)

| Model | Split | $\lambda^*_{\text{nf}}$ | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | Non-File Pos FNR |
|---|---|---:|---:|---|---|---:|
| `plan002_modernbert_base_t2` | `post_cutoff_blind_item_clean` | 0.2792 | **53.5%** | 6.7% [0.8%, 22.1%] | 3.7% | 6.7% |
| `plan002_modernbert_base_t2` | `val` | 0.2792 | **37.2%** | 2.8% [1.2%, 5.4%] | 1.1% | 0.8% |
| `plan002_modernbert_base_t2` | `rh_ood` | 0.2792 | **31.1%** | 5.3% [0.1%, 26.0%] | 8.3% | 5.3% |

## 3. Bucketed Hardware Inference Latency (`Opus C9`)

- **CPU:** `12th Gen Intel(R) Core(TM) i7-12700K` (`20` logical cores, `torch_num_threads=10`, FP32)
- **GPU:** `AMD Radeon RX 7900 XTX` (`torch 2.9.1+rocm6.4`, `bf16` + AOTriton)

| Model | Device | `<=512` (384) p50 | `513-2048` (1280) p50 | `2049-8192` (4096) p50 | `8193-16384` (12288) p50 |
|---|---|---:|---:|---:|---:|
| `ModernBERT-base` | `cuda` | 15.73 ms | 17.03 ms | 76.36 ms | — ms |
| `ModernBERT-base` | `cpu` | 202.57 ms | 759.11 ms | 4455.34 ms | — ms |
| `ModernBERT-large` | `cuda` | 16.39 ms | 39.54 ms | 158.8 ms | — ms |
| `ModernBERT-large` | `cpu` | 534.11 ms | 1984.76 ms | 9349.35 ms | — ms |
| `Qwen3-Reranker-0.6B` | `cuda` | 18.34 ms | 55.42 ms | 204.82 ms | 947.86 ms |
| `Qwen3-Reranker-0.6B` | `cpu` | 677.67 ms | 2790.53 ms | — ms | — ms |
