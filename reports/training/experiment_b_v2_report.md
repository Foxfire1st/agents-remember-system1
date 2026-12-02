# Experiment B v2 — `AR-Family-Router-v2` (Hybrid Stage-1 + Leave-One-Out File Overlap)

- **Memory root:** `/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember` (`071b9d0b744b`)
- **Trained in:** `147.2s` (`5` epochs) → `/home/firefox/projects/ar-coordination/experiments/decision-model/models/ar-family-router-v2` | Temperature `T = 2.054`

## Split 1: Held-Out Invariants on Seen Families (`val_seen`, 127 invariants)

| Model | Stage-1 Ceiling | **Top-1 Acc** | **Top-3 Acc** | MRR | ROC-AUC | **PR-AUC** | **Best F1** | ECE (↓) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bge-large` cosine (Top-10) | 87.4% | **64.6%** | **78.0%** | 0.725 | 0.887 | **0.671** | **0.638** | 0.592 |
| `AR-Family-Router-v1` (text-only, Top-10) | 87.4% | **74.8%** | **86.6%** | 0.804 | 0.976 | **0.841** | **0.769** | 0.034 |
| `AR-Family-Router-v2` (text-only fallback, Top-10) | 87.4% | **74.0%** | **85.0%** | 0.798 | 0.971 | **0.829** | **0.766** | 0.015 |
| **`AR-Family-Router-v2` (Hybrid + File Overlap)** | 99.2% | **81.9%** | **93.7%** | 0.886 | 0.970 | **0.815** | **0.754** | 0.021 |

## Split 2: Zero-Shot Generalization to 24 Completely Unseen Families (`val_unseen`, 140 invariants)

| Model | Stage-1 Ceiling | **Top-1 Acc** | **Top-3 Acc** | MRR | ROC-AUC | **PR-AUC** | **Best F1** | ECE (↓) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bge-large` cosine (Top-10) | 93.6% | **65.0%** | **81.4%** | 0.745 | 0.845 | **0.580** | **0.562** | 0.577 |
| `AR-Family-Router-v1` (text-only, Top-10) | 93.6% | **72.1%** | **85.0%** | 0.793 | 0.927 | **0.719** | **0.659** | 0.051 |
| `AR-Family-Router-v2` (text-only fallback, Top-10) | 93.6% | **70.7%** | **85.7%** | 0.793 | 0.923 | **0.736** | **0.680** | 0.024 |
| **`AR-Family-Router-v2` (Hybrid + File Overlap)** | 98.6% | **69.3%** | **89.3%** | 0.800 | 0.921 | **0.699** | **0.675** | 0.014 |

## Scenario 8 Verification (`INV-NVWE26` terse 13-word statement)

- **`FAM-V8AH28`** (`P=0.958`): *Completed host-path tool calls land one bounded, attributed river row; failed writes are counted and restarts promise nothing*
- **`FAM-26BYAY`** (`P=0.067`): *Bounded state and executable addressed recovery*
- **`FAM-57TZPE`** (`P=0.059`): *Operations presents attention without losing task truth or reach*
