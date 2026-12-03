# Plan 002 Phase 2 — `plan002_qwen3_06b_t2` (`Qwen/Qwen3-Reranker-0.6B`, `T2`)

- **Generated:** `2026-12-03T08:58:39.216783+00:00`
- **Seeds:** `[42, 137, 2026]` | `train_max_len=2048`, `eval_max_len=4096`, `lr=2e-05`, `epochs=3`, `tau_seed=0.2`
- **Split CRC (`cal`):** `K_pos_leaves=51`, `lambda*=0.206862`, `cal_bound=0.0499`, `tau_action=0.3472`

| Split | PR-AUC | ROC-AUC | ECE | Overflow / OOD Esc | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |
|---|---:|---:|---:|---:|---:|---|---|---:|
| `val` | 0.5361 | 0.7328 | 0.0686 | 0/0 (0.0%) | **29.4%** | 3.5% [1.7%, 6.3%] | 3.3% | — |
| `cal` | 0.2837 | 0.6437 | 0.1893 | 15/0 (0.5%) | **33.4%** | 5.2% [3.6%, 7.2%] | 3.1% | — |
| `post_cutoff_blind` | 0.6841 | 0.8394 | 0.1141 | 0/0 (0.0%) | **57.8%** | 3.3% [0.1%, 17.2%] | 1.8% | — |
| `post_cutoff_blind_item_clean` | 0.6841 | 0.8394 | 0.1141 | 0/0 (0.0%) | **57.8%** | 3.3% [0.1%, 17.2%] | 1.8% | — |
| `rh_ood` | 0.4318 | 0.6913 | 0.273 | 0/0 (0.0%) | **14.9%** | 0.0% [0.0%, 17.6%] | 0.0% | — |
