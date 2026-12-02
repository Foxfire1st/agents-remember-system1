# Experiment C v3 — `AR-Spec-Relation-v3` (Clean Labels + Diff Spans + Temperature Scaling)

- **Memory root:** `/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember` (`071b9d0b744b`)
- **Trained in:** `409.9s` (`5` epochs, `bf16=True`) → `/home/firefox/projects/ar-coordination/experiments/decision-model/models/ar-spec-relation-v3`
- **Temperature Scaling:** `T = 1.502` (fitted on `val_hist_clean`, tested out-of-sample on `val_live_57`)
- **Train (1482):** `{'COEXISTS': 610, 'EQUIVALENT': 94, 'A_STRONGER': 167, 'B_STRONGER': 167, 'CONTRADICTS': 444}`
- **Val Hist Clean (317, 100% real):** `{'COEXISTS': 85, 'EQUIVALENT': 12, 'A_STRONGER': 41, 'B_STRONGER': 41, 'CONTRADICTS': 138}`
- **Val Live 57 (57, 100% real live `ar-agents-remember` pairs):** `{'COEXISTS': 44, 'EQUIVALENT': 3, 'A_STRONGER': 5, 'B_STRONGER': 4, 'CONTRADICTS': 1}`

## 1. Held-Out Clean Historical Benchmark (`val_hist_clean`, 100% real unseen invariants)

| Model | 5-Class Acc | **5-Class Macro-F1** | `COEXISTS` | `EQUIV` | `A>B` | `B>A` | `CONTRA` | Dir Acc | Action F1 | **ECE (↓)** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `AR-Spec-Relation-v2` (trained on noisy Git tags) | 57.4% | **0.501** | 0.764 | 0.177 | 0.469 | 0.432 | 0.664 | 76.8% | 0.929 | **0.242** |
| `AR-Spec-Relation-v3` (raw logits, T=1.0) | 60.9% | **0.491** | 0.680 | 0.200 | 0.457 | 0.388 | 0.730 | 67.1% | 0.905 | **0.114** |
| **`AR-Spec-Relation-v3` (calibrated, T=1.50)** | 60.9% | **0.491** | 0.680 | 0.200 | 0.457 | 0.388 | 0.730 | 67.1% | 0.910 | **0.041** |

## 2. Real Live Memory Store Benchmark (`val_live_57`, 57 hardest live `ar-agents-remember` pairs)

| Model | 5-Class Acc | **5-Class Macro-F1** | `COEXISTS` | `EQUIV` | `A>B` | `B>A` | `CONTRA` | Dir Acc | Action F1 | **ECE (↓)** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `AR-Spec-Relation-v2` (noisy Git tags) | 19.3% | **0.277** | 0.196 | 0.600 | 0.333 | 0.200 | 0.054 | 55.6% | 0.375 | **0.482** |
| `AR-Spec-Relation-v3` (raw logits, T=1.0) | 28.1% | **0.213** | 0.400 | 0.000 | 0.222 | 0.375 | 0.069 | 77.8% | 0.426 | **0.398** |
| **`AR-Spec-Relation-v3` (calibrated, T=1.50)** | 28.1% | **0.213** | 0.400 | 0.000 | 0.222 | 0.375 | 0.069 | 77.8% | 0.419 | **0.268** |

## 3. Contrastive Sanity Check (6 Unseen Cases incl. Different-Actor Trap)

| Expected | **`v3` Predicted** | `COEX` | `EQUIV` | `A>B` | `B>A` | `CONTRA` |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `COEXISTS` | ✅ **`COEXISTS`** (0.70) | 0.70 | 0.03 | 0.08 | 0.15 | 0.04 |
| `CONTRADICTS` | ✅ **`CONTRADICTS`** (0.86) | 0.02 | 0.02 | 0.06 | 0.04 | 0.86 |
| `CONTRADICTS` | ✅ **`CONTRADICTS`** (0.87) | 0.02 | 0.02 | 0.05 | 0.04 | 0.87 |
| `A_STRONGER` | ❌ **`EQUIVALENT`** (0.70) | 0.02 | 0.70 | 0.17 | 0.06 | 0.05 |
| `B_STRONGER` | ✅ **`B_STRONGER`** (0.39) | 0.38 | 0.05 | 0.13 | 0.39 | 0.05 |
| `COEXISTS` | ❌ **`CONTRADICTS`** (0.44) | 0.12 | 0.04 | 0.18 | 0.22 | 0.44 |

## 4. Live 57 Detailed Results — All 13 Non-COEXISTS Ground-Truth Findings + Trap Checks

| Pair | Ground Truth | **`v3` Pred** | `P(action)` | `COEX` | `EQ` | `A>B` | `B>A` | `CON` |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `INV-25E23P` ↔ `INV-A6TJRJ` | `COEXISTS` | ⚠️ **`A_STRONGER`** (0.57) | 0.98 | 0.02 | 0.03 | 0.57 | 0.22 | 0.17 |
| `INV-8MKBTB` ↔ `INV-GYCF1R` | `EQUIVALENT` | ⚠️ **`B_STRONGER`** (0.58) | 0.97 | 0.03 | 0.04 | 0.29 | 0.58 | 0.06 |
| `INV-1B87DB` ↔ `INV-E20AY2` | `EQUIVALENT` | ⚠️ **`B_STRONGER`** (0.49) | 0.94 | 0.06 | 0.12 | 0.21 | 0.49 | 0.13 |
| `INV-2MWAYK` ↔ `INV-RW4566` | `A_STRONGER` | ⚠️ **`EQUIVALENT`** (0.83) | 0.98 | 0.02 | 0.83 | 0.10 | 0.03 | 0.03 |
| `INV-3N9432` ↔ `INV-JKACW8` | `A_STRONGER` | ⚠️ **`CONTRADICTS`** (0.52) | 0.93 | 0.07 | 0.07 | 0.25 | 0.09 | 0.52 |
| `INV-Y0S1BZ` ↔ `INV-ZJTNZY` | `B_STRONGER` | ⚠️ **`EQUIVALENT`** (0.51) | 0.98 | 0.02 | 0.51 | 0.31 | 0.07 | 0.08 |
| `INV-MVYAQ0` ↔ `INV-Y0S1BZ` | `B_STRONGER` | ✅ **`B_STRONGER`** (0.48) | 0.97 | 0.03 | 0.06 | 0.28 | 0.48 | 0.15 |
| `INV-B37MWR` ↔ `INV-N5KQ73` | `A_STRONGER` | ✅ **`A_STRONGER`** (0.45) | 0.98 | 0.02 | 0.04 | 0.45 | 0.11 | 0.37 |
| `INV-5ZMMN3` ↔ `INV-6AM3V9` | `EQUIVALENT` | ⚠️ **`A_STRONGER`** (0.64) | 0.98 | 0.02 | 0.18 | 0.64 | 0.08 | 0.07 |
| `INV-Y7WR54` ↔ `INV-ZJ2JX8` | `A_STRONGER` | ⚠️ **`CONTRADICTS`** (0.44) | 0.96 | 0.04 | 0.05 | 0.13 | 0.34 | 0.44 |
| `INV-QJANTP` ↔ `INV-QV56TX` | `COEXISTS` | ⚠️ **`CONTRADICTS`** (0.68) | 0.91 | 0.09 | 0.04 | 0.10 | 0.09 | 0.68 |
| `INV-DWNKBC` ↔ `INV-Z17EHY` | `CONTRADICTS` | ✅ **`CONTRADICTS`** (0.51) | 0.77 | 0.23 | 0.05 | 0.10 | 0.11 | 0.51 |
| `INV-6S505X` ↔ `INV-CD2A7H` | `B_STRONGER` | ✅ **`B_STRONGER`** (0.48) | 0.85 | 0.15 | 0.09 | 0.23 | 0.48 | 0.04 |
| `INV-4T6KSE` ↔ `INV-BCXFH9` | `COEXISTS` | ⚠️ **`B_STRONGER`** (0.52) | 0.83 | 0.17 | 0.04 | 0.09 | 0.52 | 0.18 |
| `INV-3NAQA6` ↔ `INV-Q2VTFP` | `COEXISTS` | ✅ **`COEXISTS`** (0.70) | 0.30 | 0.70 | 0.03 | 0.08 | 0.15 | 0.04 |
| `INV-MVYAQ0` ↔ `INV-ZJTNZY` | `B_STRONGER` | ✅ **`B_STRONGER`** (0.66) | 0.94 | 0.06 | 0.04 | 0.10 | 0.66 | 0.14 |
| `INV-FQWZBE` ↔ `INV-T1ZJXG` | `A_STRONGER` | ⚠️ **`CONTRADICTS`** (0.40) | 0.97 | 0.03 | 0.05 | 0.37 | 0.16 | 0.40 |
| `INV-EF52CQ` ↔ `INV-HC2KB7` | `COEXISTS` | ✅ **`COEXISTS`** (0.75) | 0.25 | 0.75 | 0.06 | 0.06 | 0.11 | 0.03 |
| `INV-PB6BZ0` ↔ `INV-TDHAD1` | `COEXISTS` | ✅ **`COEXISTS`** (0.41) | 0.59 | 0.41 | 0.04 | 0.06 | 0.17 | 0.33 |
