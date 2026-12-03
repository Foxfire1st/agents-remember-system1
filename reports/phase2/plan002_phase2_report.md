# Plan 002 Phase 2 — Final Consolidated Multi-Backbone Shootout & Offline Gate Report

- **Generated:** `2026-12-03T09:00:28.923912+00:00`
- **Dataset:** `datasets/upstream_hunk_v2/` (`MANIFEST.json` SHA-256 `7467ea9713d99c5cb89410145924635c3c39a90f46dac39e56452e7e39689106`)
- **Pre-Registration:** `protocols/pre_registration_plan002.md` (`plan002-pre-reg/v2`)
- **Council Cold Audit (`9b3aae6`):** **2/2 Unanimous `AGREE` on Methodology & `STRICT PHASE 2 STOP` on Live Curator ML** ([`reviews/runs/plan002_phase2/opus.md`](../../reviews/runs/plan002_phase2/opus.md), [`reviews/runs/plan002_phase2/riemann.md`](../../reviews/runs/plan002_phase2/riemann.md)) — all reporting polish items folded below plus final `Qwen3-Reranker-0.6B` `T2` results.
- **Split CRC Headroom:** `T1 K_pos_leaves_cal = 50` (`1-miss = 0.0392 <= 0.05`); `T2 K_pos_leaves_cal = 51` (`1-miss = 0.0385 <= 0.05`, `T2-NonFile K = 48`, `1-miss = 0.0408 <= 0.05`).

## 1. Task 1 (`linked_hunk_impact`) — Head-to-Head Shootout & Gate Verdict

> **Coverage Gap Disclosure (`Opus C7`):** Unjoinable pre-existing `INV-*` rows (`hasDiffHunks == false`) total `1607` pre-cutoff (`60` pos), `37` post-cutoff (`7` pos), and `6` RH OOD (`6` pos). At serving time these deterministically escalate to `UNCERTAIN_VERIFY` (`0` silent misses, `0` compression credit), so **all-history recall >= joinable recall**.

### 1.1 Primary Pre-Registered Gate (`post_cutoff_blind_item_clean`, $\alpha_{\text{FN}} = 0.05$) & Companion Splits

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

### 1.2 Leaf-Cluster Bootstrap 95% CIs for Neural Discrimination (`Opus §1b`, 2,000 Draws)

| Model | Split | Rows (Pos / Leaves) | ROC-AUC [95% Leaf-Bootstrap CI] | PR-AUC [95% Leaf-Bootstrap CI] |
|---|---|---:|---|---|
| `plan002_modernbert_large_t1` | `val` | 498 (67 / 27) | **0.734** `[0.641, 0.843]` | **0.3236** `[0.223, 0.439]` |
| `plan002_modernbert_large_t1` | `post_cutoff_blind` | 246 (18 / 16) | **0.8002** `[0.715, 0.88]` | **0.3457** `[0.148, 0.466]` |
| `plan002_modernbert_large_t1` | `rh_ood` | 49 (24 / 16) | **0.7267** `[0.55, 0.946]` | **0.794** `[0.615, 0.953]` |
| `plan002_qwen3_06b_t1` | `val` | 498 (67 / 27) | **0.8164** `[0.784, 0.854]` | **0.4673** `[0.339, 0.584]` |
| `plan002_qwen3_06b_t1` | `post_cutoff_blind` | 246 (18 / 16) | **0.9325** `[0.839, 0.989]` | **0.5916** `[0.197, 0.899]` |
| `plan002_qwen3_06b_t1` | `rh_ood` | 49 (24 / 16) | **0.8267** `[0.692, 0.952]` | **0.8697** `[0.72, 0.963]` |
| `plan002_modernbert_base_t2` | `val` | 799 (289 / 25) | **0.7522** `[0.674, 0.829]` | **0.5805** `[0.359, 0.768]` |
| `plan002_modernbert_base_t2` | `post_cutoff_blind` | 101 (30 / 6) | **0.8418** `[0.813, 0.941]` | **0.6612** `[0.321, 0.727]` |
| `plan002_modernbert_base_t2` | `rh_ood` | 93 (19 / 7) | **0.6408** `[0.325, 0.82]` | **0.3161** `[0.068, 0.684]` |
| `plan002_qwen3_06b_t2` | `val` | 799 (289 / 25) | **0.7328** `[0.668, 0.81]` | **0.5361** `[0.354, 0.722]` |
| `plan002_qwen3_06b_t2` | `post_cutoff_blind` | 101 (30 / 6) | **0.8394** `[0.793, 0.98]` | **0.6841** `[0.633, 0.806]` |
| `plan002_qwen3_06b_t2` | `rh_ood` | 93 (19 / 7) | **0.6913** `[0.454, 0.896]` | **0.4318** `[0.17, 0.8]` |

### 1.3 Diagnostic Only (Non-Gate): `Qwen3-Reranker-0.6B` `T1` Risk-Compression Curve & High-Severity Miss Analysis (`Opus §2`, `Riemann §2.1`)

> **Forensic Finding (Why `alpha_FN = 0.08` Still Fails the Safety Bar):** Direct inspection of the lowest-scoring `cal` positives shows the model systematically under-scores **high-severity `deleted`/`replace`/`weaken` updates** (not merely harmless `extended` edge cases). At `alpha_FN = 0.08` (`lambda* = 0.1077`), `cal` suffers `13–14` misses of which **`7–8` are `is_high_severity == True`** (e.g., `261112-BUG-L22` `INV-760TKM` `deleted` `p=0.0264`, `260928-MIK-L88` `INV-43CXH6` `replace` `p=0.0428`, `260928-MIK-L97` `3× deleted` `p=0.062–0.108`), AND **`val` violates the zero-high-severity-miss gate** (`260928-MIK-L98` `INV-8AMSGV`, `changed:replace`, `p=0.0940`). Meanwhile `val` (`43.8%`) and `post_cutoff_blind_unseen_inv` (`41.3%`) stay `< 50%`.

| Diagnostic $\alpha_{\text{FN}}$ (`cal`) | $\lambda^*$ | `cal` Misses (HS) | `val` Compr. (`Macro FNR`, HS) | `blind_item_clean` Compr. (FN, HS) | `blind_unseen_inv` Compr. (FN, HS) | `rh_ood` Compr. (FN, HS) |
|---:|---:|---:|---|---|---|---|
| `0.05` | `0.0449` | 5 (**2**) | 11.2% (0.0%, **0 HS**) | **18.2%** (0/16, 0 HS) | 6.7% (0/6, 0 HS) | 0.0% (0/24, 0 HS) |
| `0.08` | `0.1077` | 14 (**8**) | 43.8% (2.9%, **1 HS**) | **59.7%** (1/16, 0 HS) | 41.3% (1/6, 0 HS) | 20.8% (2/24, 0 HS) |
| `0.10` | `0.1592` | 22 (**14**) | 54.5% (16.1%, **3 HS**) | **69.6%** (1/16, 0 HS) | 46.7% (1/6, 0 HS) | 45.8% (4/24, 1 HS) |
| `0.12` | `0.1969` | 28 (**17**) | 60.8% (16.7%, **3 HS**) | **74.6%** (1/16, 0 HS) | 57.3% (1/6, 0 HS) | 66.7% (5/24, 1 HS) |
| `0.15` | `0.2352` | 34 (**20**) | 64.3% (16.7%, **3 HS**) | **77.3%** (1/16, 0 HS) | 74.7% (1/6, 0 HS) | 75.0% (5/24, 1 HS) |

## 2. Task 2 (`unexplained_hunk_triage`, Covered Non-`deleteOnly`) — Complete Shootout

> **Small-Sample Power Caveat (`Opus C9`, `Riemann #2`):** `t2_post_cutoff_blind` contains `101` rows (`30` pos, `71` neg) across `6` leaves (`2` pos leaves, `27/30` positives from `261112-BUG-L14`, `0` `only_file_locator` pos). Both `T2-All` (`K=51`) and `T2-NonFile` (`K=48`, with symmetric `A2+T0` baselines per `Opus §1a`/`Riemann §2.2`) are reported below.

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
| `plan002_qwen3_06b_t2` | `post_cutoff_blind_item_clean` | 0.6841 | 0.8394 | 0.0% | **57.8%** | 3.3% [0.1%, 17.2%] | 1.8% | 3.3% |
| `plan002_qwen3_06b_t2` | `val` | 0.5361 | 0.7328 | 0.0% | **29.4%** | 3.5% [1.7%, 6.3%] | 3.3% | 1.5% |
| `plan002_qwen3_06b_t2` | `rh_ood` | 0.4318 | 0.6913 | 0.0% | **14.9%** | 0.0% [0.0%, 17.6%] | 0.0% | 0.0% |

### 2.2 Symmetric `T2-NonFile` Companion Calibration (`K_pos_leaves_cal = 48`, Incl. `A2+T0` Baselines — `Opus §1a`, `Riemann §2.2`)

| Model | Split | $\lambda^*_{\text{nf}}$ | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | Non-File Pos FNR |
|---|---|---:|---:|---|---|---:|
| `T0-Struct-HGB (A2+T0)` | `post_cutoff_blind_item_clean` | 0.2472 | **8.5%** | 0.0% [0.0%, 11.6%] | 0.0% | 0.0% |
| `T0-Struct-HGB (A2+T0)` | `val` | 0.2472 | **10.2%** | 1.7% [0.6%, 4.0%] | 1.8% | 1.9% |
| `T0-Struct-HGB (A2+T0)` | `rh_ood` | 0.2472 | **1.4%** | 10.5% [1.3%, 33.1%] | 16.7% | 10.5% |
| `T0-TFIDF-LR (A2+T0)` | `post_cutoff_blind_item_clean` | 0.2284 | **33.8%** | 3.3% [0.1%, 17.2%] | 1.8% | 3.3% |
| `T0-TFIDF-LR (A2+T0)` | `val` | 0.2284 | **22.2%** | 1.7% [0.6%, 4.0%] | 1.9% | 1.5% |
| `T0-TFIDF-LR (A2+T0)` | `rh_ood` | 0.2284 | **10.8%** | 15.8% [3.4%, 39.6%] | 25.0% | 15.8% |
| `plan002_modernbert_base_t2` | `post_cutoff_blind_item_clean` | 0.2792 | **53.5%** | 6.7% [0.8%, 22.1%] | 3.7% | 6.7% |
| `plan002_modernbert_base_t2` | `val` | 0.2792 | **37.2%** | 2.8% [1.2%, 5.4%] | 1.1% | 0.8% |
| `plan002_modernbert_base_t2` | `rh_ood` | 0.2792 | **31.1%** | 5.3% [0.1%, 26.0%] | 8.3% | 5.3% |
| `plan002_qwen3_06b_t2` | `post_cutoff_blind_item_clean` | 0.2423 | **60.6%** | 3.3% [0.1%, 17.2%] | 1.8% | 3.3% |
| `plan002_qwen3_06b_t2` | `val` | 0.2423 | **34.9%** | 5.9% [3.5%, 9.2%] | 5.1% | 3.8% |
| `plan002_qwen3_06b_t2` | `rh_ood` | 0.2423 | **20.3%** | 0.0% [0.0%, 17.6%] | 0.0% | 0.0% |

## 3. Bucketed Hardware Inference Latency & Per-Leaf Dossier Projection (`Opus C9`, `Riemann §2.3`)

- **CPU:** `12th Gen Intel(R) Core(TM) i7-12700K` (`20` logical cores, `torch_num_threads=10`, FP32)
- **GPU:** `AMD Radeon RX 7900 XTX` (`torch 2.9.1+rocm6.4`, `bf16` + AOTriton Flash Attention)

| Model | Device | `<=512` (384) p50 | `513-2048` (1280) p50 | `2049-8192` (4096) p50 | `8193-16384` (12288) p50 |
|---|---|---:|---:|---:|---:|
| `ModernBERT-base` | `cuda` | 15.73 ms | 17.03 ms | 76.36 ms | — ms |
| `ModernBERT-base` | `cpu` | 202.57 ms | 759.11 ms | 4455.34 ms | — ms |
| `ModernBERT-large` | `cuda` | 16.39 ms | 39.54 ms | 158.8 ms | — ms |
| `ModernBERT-large` | `cpu` | 534.11 ms | 1984.76 ms | 9349.35 ms | — ms |
| `Qwen3-Reranker-0.6B` | `cuda` | 18.34 ms | 55.42 ms | 204.82 ms | 947.86 ms |
| `Qwen3-Reranker-0.6B` | `cpu` | 677.67 ms | 2790.53 ms | — ms | — ms |

### 3.1 Per-Leaf Dossier Wall-Time Projection (`p50`: 12 T1 + 16 T2; `p90`: 55 T1 + 120 T2)

| Stack | Device | 1-Seed `p50` / `p90` Leaf | **3-Seed Ensemble `p50` / `p90` Leaf** |
|---|---|---:|---:|
| `Qwen3-Reranker-0.6B (T1) + Qwen3-Reranker-0.6B (T2)` | `cuda` | 1.91s / 9.75s | **5.72s / 29.25s** |
| `Qwen3-Reranker-0.6B (T1) + ModernBERT-base (T2)` | `cuda` | 1.82s / 9.08s | **5.45s / 27.25s** |
| `ModernBERT-large (T1) + ModernBERT-base (T2)` | `cuda` | 0.93s / 4.99s | **2.78s / 14.98s** |
| `Qwen3-Reranker-0.6B (T1) + ModernBERT-base (T2)` | `cpu` | 21.6s / 111.12s | **64.79s / 333.36s** |
| `ModernBERT-large (T1) + ModernBERT-base (T2)` | `cpu` | 40.28s / 196.74s | **120.84s / 590.23s** |

## 4. Final Council-Ratified Phase 2 Verdict (`STRICT STOP` on Live Curator ML)

- **Methodology Audit:** **2/2 Unanimous `AGREE`** (Opus `13432227` + Riemann `98c9ab3e`) — leak-free splits, bit-exact CRC reproduction, honest disclosures.
- **Phase 2 Gate Verdict:** **FAIL → `STRICT PHASE 2 STOP` on Plan 002 Live Curator ML (do NOT launch Phase 3):**
  1. Every `T1` model fails the pre-registered `>= 50%` compression gate at `alpha_FN = 0.05` (`Qwen3-0.6B` `18.2%`, `ModernBERT-large` `32.0%`, `T0-TFIDF-LR` `22.7%`).
  2. Loosening to `alpha_FN = 0.08` violates the zero-high-severity-silent-miss gate (`1` `val` HS miss `INV-8AMSGV`, `7–8` `cal` HS `deleted`/`replace`/`weaken` misses), leaves `val` (`43.8%`) and `unseen_inv` (`41.3%`) `< 50%`, and still faces tight post-`FEA-R06` E2E economics (`36%–51%` total triage reduction required, while unquantized CPU serving takes `154s–1,021s`/leaf!).
  3. **Production Winner (Zero-ML Deterministic Stack):** Keep **`FEA-R04` + `FEA-R05`** in production and prioritize **`FEA-R06`** ([`tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md`](../../tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md)) for an instant, zero-ML, zero-risk **`~30%–35%` E2E Curator wall reduction** across all CPU and GPU hosts.
  4. **Highest-ROI Next ML Direction:** Focus `agents-remember-system1` GPU effort on **Plan 001 v3 Track A (Whole-Memory Consolidator)**, where `Qwen3-Reranker-0.6B`'s strong semantic discrimination (`val ROC 0.816`, `blind ROC 0.933`, zero-shot `RH PR-AUC 0.870`) adds cross-file recall without live CPU latency or silent-demotion risk.
