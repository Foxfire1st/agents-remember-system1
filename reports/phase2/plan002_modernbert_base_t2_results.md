# Plan 002 Phase 2 — `plan002_modernbert_base_t2` (`answerdotai/ModernBERT-base`, `T2`)

- **Generated:** `2026-12-03T02:13:16.272612+00:00`
- **Seeds:** `[42, 137, 2026]` | `train_max_len=2048`, `eval_max_len=4096`, `lr=4e-05`, `epochs=4`, `tau_seed=0.2`
- **Split CRC (`cal`):** `K_pos_leaves=51`, `lambda*=0.202281`, `cal_bound=0.0468`, `tau_action=0.2937`

| Split | PR-AUC | ROC-AUC | ECE | Overflow / OOD Esc | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |
|---|---:|---:|---:|---:|---:|---|---|---:|
| `val` | 0.5805 | 0.7522 | 0.0486 | 0/1 (0.13%) | **28.2%** | 1.7% [0.6%, 4.0%] | 0.7% | — |
| `cal` | 0.2536 | 0.5968 | 0.2114 | 15/4 (0.63%) | **32.3%** | 18.1% [15.2%, 21.4%] | 2.8% | — |
| `post_cutoff_blind` | 0.6612 | 0.8418 | 0.1041 | 0/0 (0.0%) | **46.5%** | 0.0% [0.0%, 11.6%] | 0.0% | — |
| `post_cutoff_blind_item_clean` | 0.6612 | 0.8418 | 0.1041 | 0/0 (0.0%) | **46.5%** | 0.0% [0.0%, 11.6%] | 0.0% | — |
| `rh_ood` | 0.3161 | 0.6408 | 0.2165 | 0/0 (0.0%) | **18.9%** | 0.0% [0.0%, 17.6%] | 0.0% | — |
