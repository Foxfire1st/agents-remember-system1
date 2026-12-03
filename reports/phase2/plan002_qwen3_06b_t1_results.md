# Plan 002 Phase 2 — `plan002_qwen3_06b_t1` (`Qwen/Qwen3-Reranker-0.6B`, `T1`)

- **Generated:** `2026-12-03T08:06:02.472106+00:00`
- **Seeds:** `[42, 137, 2026]` | `train_max_len=4096`, `eval_max_len=16384`, `lr=2e-05`, `epochs=3`, `tau_seed=0.2`
- **Split CRC (`cal`):** `K_pos_leaves=50`, `lambda*=0.044911`, `cal_bound=0.0479`, `tau_action=0.57`

| Split | PR-AUC | ROC-AUC | ECE | Overflow / OOD Esc | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |
|---|---:|---:|---:|---:|---:|---|---|---:|
| `val` | 0.4673 | 0.8164 | 0.1301 | 8/20 (5.42%) | **11.2%** | 0.0% [0.0%, 5.4%] | 0.0% | 0 |
| `cal` | 0.5588 | 0.8219 | 0.1676 | 67/113 (11.0%) | **9.6%** | 1.8% [0.6%, 4.2%] | 3.9% | 2 |
| `post_cutoff_blind` | 0.5916 | 0.9325 | 0.1475 | 4/7 (4.47%) | **16.0%** | 0.0% [0.0%, 18.5%] | 0.0% | 0 |
| `post_cutoff_blind_item_clean` | 0.5926 | 0.9268 | 0.1515 | 1/6 (3.55%) | **18.2%** | 0.0% [0.0%, 20.6%] | 0.0% | 0 |
| `rh_ood` | 0.8697 | 0.8267 | 0.1612 | 1/0 (2.04%) | **0.0%** | 0.0% [0.0%, 14.2%] | 0.0% | 0 |
