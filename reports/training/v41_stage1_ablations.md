# Gate 5 Stage 1 — `dataset_v4.1` Binary Spec-Relation Ablations (`val_live` Primary)

- **Dataset SHA-256:** `d161c9b8b5d56e2510fd7907289ca8dd8584e328deac508aef76d20db95757eb` (`val_live` = 164 pairs: 42 pos / 122 neg; `val_hist` diagnostic only)
- **Cosine-Only Baseline (`thr=0.805`):** F1 `0.5000` `[0.2927, 0.6765]` | BalAcc `0.6647` | PR-AUC `0.4431` | Acc `76.8%` (all-zero `74.4%`)
- **Stage 1 Go/No-Go Gate (`val_live` F1 lower 95% CI > `0.5000`):** **PASSED**

## Arm Summary (`3` Seeds Mean ± Std + 3-Seed Ensemble on `val_live` 164)

| Arm | Mean F1 ± Std | Mean BalAcc ± Std | Mean PR-AUC ± Std | Mean Acc ± Std | 3-Seed Ens F1 (95% CI) | Human-162 Ens F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `T1_full` | 0.6389 ± 0.0066 | 0.7767 ± 0.0097 | 0.7555 ± 0.0078 | 77.2% ± 2.2% | **0.6476** `[0.5067, 0.7674]` | 0.6538 |
| `T2_no_unaudited` | 0.6606 ± 0.0254 | 0.7720 ± 0.0197 | 0.7702 ± 0.0263 | 82.7% ± 0.8% | **0.6905** `[0.5476, 0.8169]` | 0.6905 |
| `T3_same_id_cap50` | 0.6504 ± 0.0287 | 0.7680 ± 0.0380 | 0.7621 ± 0.0188 | 82.5% ± 2.0% | **0.7000** `[0.5361, 0.8471]` | 0.7000 |
| `T4a_drop9_mik_l82` | 0.6443 ± 0.0338 | 0.7951 ± 0.0204 | 0.7976 ± 0.0086 | 73.8% ± 5.4% | **0.6780** `[0.5294, 0.7788]` | 0.6897 |

## Single Winning Checkpoint

- **Arm / Seed:** `T3_same_id_cap50` (seed `2026`)
- **Checkpoint:** `/home/firefox/projects/ar-coordination/experiments/decision-model/models/ar-spec-relation-v4.1-winner` (`SHA-256: ded6b02e4e63d5a5056463aac76c04c0df9a7ebeac83c0be20ec88f8b31032d1`)
- **`val_live` (164):** F1 **`0.6857`** `[0.5495, 0.8]` | BalAcc `0.8179` | PR-AUC `0.7862` | Acc `79.9%` | ECE `0.1876`
- **`T4b` Sensitivity:** Human-162 F1 `0.6857` | No-17-Dissent (147) F1 `0.7129`
