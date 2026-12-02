# Experiment C v3.1 — `AR-Spec-Relation-v3.1` (Parallel-Config / Diff-Param / Diff-Actor / Equiv Patch)

- **Memory root:** `/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember` (`071b9d0b744b`)
- **Trained in:** `450.1s` (`5` epochs, `bf16=True`) → `/home/firefox/projects/ar-coordination/experiments/decision-model/models/ar-spec-relation-v3.1`
- **Temperature Scaling:** `T = 1.873` (fitted on `val_hist_clean`, tested out-of-sample on `val_live_57`)
- **Train (1722):** `{'COEXISTS': 732, 'EQUIVALENT': 134, 'A_STRONGER': 179, 'B_STRONGER': 179, 'CONTRADICTS': 498}` *(+120 v3.1 contrastive pairs × 2 symmetry, strictly train-only)*
- **Val Hist Clean (317, 100% real):** `{'COEXISTS': 85, 'EQUIVALENT': 12, 'A_STRONGER': 41, 'B_STRONGER': 41, 'CONTRADICTS': 138}`
- **Val Live 57 (57, 100% real):** `{'COEXISTS': 44, 'EQUIVALENT': 3, 'A_STRONGER': 5, 'B_STRONGER': 4, 'CONTRADICTS': 1}` — True-finding action recall: **`13/13`**

## 1. Held-Out Clean Historical Benchmark (`val_hist_clean`, 100% real unseen invariants)

| Model | 5-Class Acc | **5-Class Macro-F1** | `COEXISTS` | `EQUIV` | `A>B` | `B>A` | `CONTRA` | Dir Acc | Action F1 | **ECE (↓)** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `AR-Spec-Relation-v3` (calibrated) | 60.9% | **0.491** | 0.685 | 0.200 | 0.457 | 0.384 | 0.730 | 67.1% | 0.910 | **0.039** |
| `AR-Spec-Relation-v3.1` (raw, T=1.0) | 63.7% | **0.483** | 0.712 | 0.000 | 0.479 | 0.490 | 0.736 | 70.7% | 0.892 | **0.218** |
| **`AR-Spec-Relation-v3.1` (calibrated, T=1.87)** | 63.7% | **0.483** | 0.712 | 0.000 | 0.479 | 0.490 | 0.736 | 70.7% | 0.895 | **0.049** |

## 2. Real Live Memory Store Benchmark (`val_live_57`, 57 hardest live `ar-agents-remember` pairs)

| Model | 5-Class Acc | **5-Class Macro-F1** | `COEXISTS` | `EQUIV` | `A>B` | `B>A` | `CONTRA` | Dir Acc | Action F1 | **ECE (↓)** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `AR-Spec-Relation-v3` (calibrated) | 28.1% | **0.213** | 0.400 | 0.000 | 0.222 | 0.375 | 0.069 | 77.8% | 0.419 | **0.268** |
| `AR-Spec-Relation-v3.1` (raw, T=1.0) | 40.4% | **0.264** | 0.581 | 0.000 | 0.200 | 0.462 | 0.080 | 77.8% | 0.500 | **0.403** |
| **`AR-Spec-Relation-v3.1` (calibrated, T=1.87)** | 40.4% | **0.264** | 0.581 | 0.000 | 0.200 | 0.462 | 0.080 | 77.8% | 0.491 | **0.190** |

## 3. Unseen Contrastive + Phase A Regression Check (8 Cases)

| Case | Expected | **`v3.1` Predicted** | `COEX` | `EQUIV` | `A>B` | `B>A` | `CONTRA` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| parallel keys (2000 vs 10500) | `COEXISTS` | ✅ **`COEXISTS`** (0.79) | 0.79 | 0.05 | 0.05 | 0.07 | 0.04 |
| same key conflict (2000 vs 5000) | `CONTRADICTS` | ✅ **`CONTRADICTS`** (0.79) | 0.04 | 0.06 | 0.06 | 0.05 | 0.79 |
| behavior conflict | `CONTRADICTS` | ✅ **`CONTRADICTS`** (0.80) | 0.04 | 0.06 | 0.06 | 0.05 | 0.80 |
| directional A>B | `A_STRONGER` | ✅ **`A_STRONGER`** (0.69) | 0.04 | 0.11 | 0.69 | 0.10 | 0.06 |
| directional B>A | `B_STRONGER` | ✅ **`B_STRONGER`** (0.67) | 0.14 | 0.06 | 0.08 | 0.67 | 0.06 |
| Manager vs Architect trap | `COEXISTS` | ✅ **`COEXISTS`** (0.47) | 0.47 | 0.06 | 0.10 | 0.12 | 0.25 |
| Phase A D3 vs INV-PDCN3H trap | `COEXISTS` | ❌ **`CONTRADICTS`** (0.76) | 0.07 | 0.05 | 0.07 | 0.06 | 0.76 |
| Phase A D2 vs INV-3NAQA6 conflict | `CONTRADICTS` | ✅ **`CONTRADICTS`** (0.80) | 0.03 | 0.05 | 0.06 | 0.05 | 0.80 |

## 4. Live 57 Detailed Results — All 13 Non-COEXISTS Findings + Key Traps

| Pair | Ground Truth | **`v3.1` Pred** | `P(action)` | `COEX` | `EQ` | `A>B` | `B>A` | `CON` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `INV-25E23P` ↔ `INV-A6TJRJ` | `COEXISTS` | ⚠️ **`CONTRADICTS`** (0.39) | 0.96 | 0.04 | 0.05 | 0.38 | 0.13 | 0.39 |
| `INV-8MKBTB` ↔ `INV-GYCF1R` | `EQUIVALENT` | ⚠️ **`A_STRONGER`** (0.39) | 0.91 | 0.09 | 0.06 | 0.39 | 0.32 | 0.14 |
| `INV-1B87DB` ↔ `INV-E20AY2` | `EQUIVALENT` | ⚠️ **`B_STRONGER`** (0.35) | 0.95 | 0.05 | 0.32 | 0.20 | 0.35 | 0.08 |
| `INV-2MWAYK` ↔ `INV-RW4566` | `A_STRONGER` | ⚠️ **`EQUIVALENT`** (0.70) | 0.97 | 0.03 | 0.70 | 0.19 | 0.04 | 0.04 |
| `INV-3N9432` ↔ `INV-JKACW8` | `A_STRONGER` | ⚠️ **`CONTRADICTS`** (0.76) | 0.96 | 0.04 | 0.05 | 0.08 | 0.06 | 0.76 |
| `INV-Y0S1BZ` ↔ `INV-ZJTNZY` | `B_STRONGER` | ⚠️ **`A_STRONGER`** (0.37) | 0.90 | 0.10 | 0.10 | 0.37 | 0.32 | 0.11 |
| `INV-MVYAQ0` ↔ `INV-Y0S1BZ` | `B_STRONGER` | ✅ **`B_STRONGER`** (0.53) | 0.76 | 0.24 | 0.04 | 0.07 | 0.53 | 0.11 |
| `INV-B37MWR` ↔ `INV-N5KQ73` | `A_STRONGER` | ✅ **`A_STRONGER`** (0.73) | 0.98 | 0.02 | 0.08 | 0.73 | 0.09 | 0.08 |
| `INV-5ZMMN3` ↔ `INV-6AM3V9` | `EQUIVALENT` | ⚠️ **`A_STRONGER`** (0.53) | 0.95 | 0.05 | 0.25 | 0.53 | 0.09 | 0.08 |
| `INV-Y7WR54` ↔ `INV-ZJ2JX8` | `A_STRONGER` | ⚠️ **`B_STRONGER`** (0.53) | 0.90 | 0.10 | 0.05 | 0.08 | 0.53 | 0.26 |
| `INV-QJANTP` ↔ `INV-QV56TX` | `COEXISTS` | ⚠️ **`CONTRADICTS`** (0.77) | 0.94 | 0.06 | 0.05 | 0.06 | 0.06 | 0.77 |
| `INV-DWNKBC` ↔ `INV-Z17EHY` | `CONTRADICTS` | ✅ **`CONTRADICTS`** (0.55) | 0.79 | 0.21 | 0.07 | 0.07 | 0.10 | 0.55 |
| `INV-6S505X` ↔ `INV-CD2A7H` | `B_STRONGER` | ✅ **`B_STRONGER`** (0.59) | 0.79 | 0.21 | 0.05 | 0.11 | 0.59 | 0.04 |
| `INV-4T6KSE` ↔ `INV-BCXFH9` | `COEXISTS` | ✅ **`COEXISTS`** (0.52) | 0.48 | 0.52 | 0.06 | 0.07 | 0.25 | 0.10 |
| `INV-3NAQA6` ↔ `INV-Q2VTFP` | `COEXISTS` | ✅ **`COEXISTS`** (0.79) | 0.21 | 0.79 | 0.05 | 0.06 | 0.07 | 0.04 |
| `INV-MVYAQ0` ↔ `INV-ZJTNZY` | `B_STRONGER` | ✅ **`B_STRONGER`** (0.56) | 0.80 | 0.20 | 0.05 | 0.08 | 0.56 | 0.11 |
| `INV-FQWZBE` ↔ `INV-T1ZJXG` | `A_STRONGER` | ⚠️ **`CONTRADICTS`** (0.51) | 0.91 | 0.09 | 0.05 | 0.26 | 0.09 | 0.51 |
| `INV-EF52CQ` ↔ `INV-HC2KB7` | `COEXISTS` | ✅ **`COEXISTS`** (0.71) | 0.29 | 0.71 | 0.05 | 0.08 | 0.11 | 0.05 |
| `INV-PB6BZ0` ↔ `INV-TDHAD1` | `COEXISTS` | ✅ **`COEXISTS`** (0.73) | 0.27 | 0.73 | 0.06 | 0.06 | 0.06 | 0.10 |
