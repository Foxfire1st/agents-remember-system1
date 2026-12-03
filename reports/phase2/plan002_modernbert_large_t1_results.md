# Plan 002 Phase 2 — `plan002_modernbert_large_t1` (`answerdotai/ModernBERT-large`, `T1`)

- **Generated:** `2026-12-03T04:44:00.144048+00:00`
- **Seeds:** `[42, 137, 2026]` | `train_max_len=4096`, `eval_max_len=8192`, `lr=3e-05`, `epochs=4`, `tau_seed=0.2`
- **Split CRC (`cal`):** `K_pos_leaves=50`, `lambda*=0.089987`, `cal_bound=0.0466`, `tau_action=0.2811`

| Split | PR-AUC | ROC-AUC | ECE | Overflow / OOD Esc | **Non-`delOnly` Compr.** | Micro FNR (CP 95%) | Macro Leaf FNR | High-Sev Misses |
|---|---:|---:|---:|---:|---:|---|---|---:|
| `val` | 0.3236 | 0.734 | 0.077 | 27/11 (7.43%) | **23.1%** | 4.5% [0.9%, 12.5%] | 2.3% | 0 |
| `cal` | 0.3985 | 0.7499 | 0.1791 | 158/40 (11.5%) | **18.7%** | 2.9% [1.3%, 5.7%] | 3.4% | 4 |
| `post_cutoff_blind` | 0.3457 | 0.8002 | 0.0933 | 30/6 (14.63%) | **34.2%** | 5.6% [0.1%, 27.3%] | 3.6% | 0 |
| `post_cutoff_blind_item_clean` | 0.3735 | 0.7756 | 0.1031 | 19/5 (12.18%) | **32.0%** | 6.2% [0.2%, 30.2%] | 4.2% | 0 |
| `rh_ood` | 0.794 | 0.7267 | 0.2695 | 3/6 (14.29%) | **41.7%** | 20.8% [7.1%, 42.1%] | 5.6% | 2 |
