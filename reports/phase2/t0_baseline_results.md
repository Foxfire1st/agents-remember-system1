# Plan 002 Phase 2 Step 2.1 — Fair Deterministic Baseline (`A2+T0`)

- **Generated:** `2026-12-03T01:53:25.295718+00:00`
- **Rule (`Opus C1`):** All models below use strictly deterministic `features{}` / TF-IDF trained on `train`, tuned on `val`, and calibrated via Leaf-Clustered Split CRC (`alpha_FN = 0.05`) strictly on `cal`. Any neural model MUST clearly beat these non-`deleteOnly` compression numbers at the same CRC risk level!

## Task `T1`

| Model | Split | PR-AUC | ROC-AUC | $\lambda^*$ | Non-`delOnly` Compr. | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |
|---|---|---:|---:|---:|---:|---|---|---:|
| `T0-Struct-HGB` | `val` | 0.2932 | 0.7185 | 0.1543 | **10.0%** | 1.5% [0.0%, 8.0%] | 0.8% | 1 |
| `T0-Struct-HGB` | `post_cutoff_blind` | 0.2815 | 0.7636 | 0.1543 | **9.8%** | 5.6% [0.1%, 27.3%] | 1.8% | 0 |
| `T0-Struct-HGB` | `post_cutoff_blind_item_clean` | 0.3007 | 0.7583 | 0.1543 | **9.9%** | 6.2% [0.2%, 30.2%] | 2.1% | 0 |
| `T0-Struct-HGB` | `rh_ood` | 0.8127 | 0.7858 | 0.1543 | **37.5%** | 0.0% [0.0%, 14.2%] | 0.0% | 0 |
| `T0-Struct-LR` | `val` | 0.2921 | 0.6982 | 0.2612 | **20.5%** | 9.0% [3.4%, 18.5%] | 9.4% | 5 |
| `T0-Struct-LR` | `post_cutoff_blind` | 0.2141 | 0.6135 | 0.2612 | **21.8%** | 0.0% [0.0%, 18.5%] | 0.0% | 0 |
| `T0-Struct-LR` | `post_cutoff_blind_item_clean` | 0.2121 | 0.6209 | 0.2612 | **23.2%** | 0.0% [0.0%, 20.6%] | 0.0% | 0 |
| `T0-Struct-LR` | `rh_ood` | 0.8229 | 0.7733 | 0.2612 | **20.8%** | 8.3% [1.0%, 27.0%] | 12.0% | 1 |
| `T0-TFIDF-LR` | `val` | 0.3621 | 0.7819 | 0.1040 | **27.5%** | 4.5% [0.9%, 12.5%] | 7.5% | 2 |
| `T0-TFIDF-LR` | `post_cutoff_blind` | 0.519 | 0.8472 | 0.1040 | **20.0%** | 0.0% [0.0%, 18.5%] | 0.0% | 0 |
| `T0-TFIDF-LR` | `post_cutoff_blind_item_clean` | 0.5684 | 0.8722 | 0.1040 | **22.7%** | 0.0% [0.0%, 20.6%] | 0.0% | 0 |
| `T0-TFIDF-LR` | `rh_ood` | 0.8442 | 0.7767 | 0.1040 | **4.2%** | 8.3% [1.0%, 27.0%] | 12.0% | 1 |

## Task `T2`

| Model | Split | PR-AUC | ROC-AUC | $\lambda^*$ | Non-`delOnly` Compr. | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |
|---|---|---:|---:|---:|---:|---|---|---:|
| `T0-Struct-HGB` | `val` | 0.4739 | 0.6118 | 0.3160 | **17.2%** | 4.5% [2.4%, 7.6%] | 3.5% | — |
| `T0-Struct-HGB` | `post_cutoff_blind` | 0.6331 | 0.7808 | 0.3160 | **21.1%** | 0.0% [0.0%, 11.6%] | 0.0% | — |
| `T0-Struct-HGB` | `post_cutoff_blind_item_clean` | 0.6331 | 0.7808 | 0.3160 | **21.1%** | 0.0% [0.0%, 11.6%] | 0.0% | — |
| `T0-Struct-HGB` | `rh_ood` | 0.2934 | 0.5437 | 0.3160 | **2.7%** | 15.8% [3.4%, 39.6%] | 25.0% | — |
| `T0-Struct-LR` | `val` | 0.4865 | 0.6133 | 0.3505 | **15.5%** | 3.5% [1.7%, 6.3%] | 2.5% | — |
| `T0-Struct-LR` | `post_cutoff_blind` | 0.5725 | 0.7242 | 0.3505 | **14.1%** | 3.3% [0.1%, 17.2%] | 1.8% | — |
| `T0-Struct-LR` | `post_cutoff_blind_item_clean` | 0.5725 | 0.7242 | 0.3505 | **14.1%** | 3.3% [0.1%, 17.2%] | 1.8% | — |
| `T0-Struct-LR` | `rh_ood` | 0.2777 | 0.5 | 0.3505 | **1.4%** | 15.8% [3.4%, 39.6%] | 25.0% | — |
| `T0-TFIDF-LR` | `val` | 0.5114 | 0.6924 | 0.2524 | **27.5%** | 3.1% [1.4%, 5.8%] | 2.8% | — |
| `T0-TFIDF-LR` | `post_cutoff_blind` | 0.7354 | 0.8601 | 0.2524 | **45.1%** | 3.3% [0.1%, 17.2%] | 1.8% | — |
| `T0-TFIDF-LR` | `post_cutoff_blind_item_clean` | 0.7354 | 0.8601 | 0.2524 | **45.1%** | 3.3% [0.1%, 17.2%] | 1.8% | — |
| `T0-TFIDF-LR` | `rh_ood` | 0.3125 | 0.6031 | 0.2524 | **14.9%** | 15.8% [3.4%, 39.6%] | 25.0% | — |

