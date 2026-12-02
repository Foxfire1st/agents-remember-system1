# Phase 1 & Track A Empirical Findings (`03-phase1-and-track-a-empirical-findings.md`)

- **Date:** `2026-12-02`
- **Status:** Verified empirical synthesis (zero-LLM measurements & strict precision audit)
- **Primary Artifacts:**
  - Phase 1.1 Recall Ceiling: [`reports/phase1/impact_recall_ceiling.md`](../reports/phase1/impact_recall_ceiling.md)
  - Phase 1.2 Curator Turn Share: [`reports/phase1/curator_turn_share.md`](../reports/phase1/curator_turn_share.md)
  - Track A Consolidator Sweeps: [`reports/consolidator/ar_memory_consolidator_sweep.md`](../reports/consolidator/ar_memory_consolidator_sweep.md), [`rh_memory_consolidator_sweep.md`](../reports/consolidator/rh_memory_consolidator_sweep.md)
  - Track A Strict Precision Audit: [`reports/consolidator/precision_audit.md`](../reports/consolidator/precision_audit.md)

---

## 1. Phase 1.1 — Where File-Scoped Lookup Succeeds & Breaks (`N = 505` Historical Events)

Scanning all `505` cross-commit historical target events (`444` AR pre-cutoff, `38` AR post-cutoff, `23` RH) using exact `ProductBaselineIndex` parity established three facts:

| Scope (`N = 505` Combined AR + RH) | `impact` Uncapped Misses | `impact` Top-12 Misses | Full `A2` (`impact` + `FTS5`) Misses | Median / P90 Candidates |
| :--- | ---: | ---: | ---: | ---: |
| Per-item anchors (`item_files`) | 10/505 (1.98%) | 10/505 (1.98%) | **0/505 (0.00%)** | 8 / 29 |
| Whole-leaf touched files (`leaf_files`) | 14/505 (2.77%; AR post-cutoff 10.53%) | **331/505 (65.54%)** | **0/505 (0.00%)** | **114 / 316** (max 437) |

- **No single-leaf recall gain over uncapped `A2`:** On historically realized single-leaf updates, uncapped `impact + FTS5` already reaches 100% recall.
- **Candidate bloat is the real live-curation pain:** Whole-leaf `impact(leaf_files)` dumps a median of 114 invariants (`p90 = 316`) onto the Curator, and naive top-12 truncation loses 65.5% of real targets.
- **Survivorship bias:** Update commits only record duplicates past Curators noticed via file lookup; undetected cross-file duplicates remain live in memory as hidden debt.

---

## 2. Phase 1.2 — Real Production Curator Turn Share (`186` Launches / `94` Handovers)

- **Active curation duration:** Median active start → handover is **102.2 min** (`AR`: 141.7 min, `RH`: 28.7 min, pure single-pass leaves: 60.3 min).
- **Collision/family share of real work (empirically bounded at `10% / 20% / 35%`; native LLM session transcripts are not persisted in `../ar-coordination/`):**
  - `25.9%` (`43/166`) of recent Curator commits touch zero invariants.
  - Strict collision + family rows are `12.8%–15.4%` of `knowledge/history/*.json` rows across 359 leaves (`41,620` rows); `87.2%` of recent AR rows are onboarding cards, `hunk:*` code diffs, anchor moves, and dependents.
  - In `n = 2` surviving per-worktree MCP logs, verification/write gates (`MQC`/`KIC`/`knowledge_write`/`citation_fix`) consume `24.4%–39.4%` of wall span vs `knowledge_read` `0.0%–1.2%`.
  - Leaf-batching cuts per-item tool calls `-63.9%` vs single-item cold starts (`11.86 → 4.28` tools/item).
- **Honest E2E wall-time savings (`decision_share × harness_saving`):**
  - Hint-only (`run009 B1 vs A1`): `-1.5%` / **`-2.9%`** / `-5.1%` (does not justify complexity on its own).
  - `FastPath_Strict` (cold-start upper bound): `-5.7%` / **`-11.3%`** / `-19.8%`.
  - `FastPath_Moderate` (cold-start upper bound): `-8.1%` / **`-16.2%`** / `-28.4%`.

---

## 3. Track A — Whole-Memory Consolidator Proven on Live Memory (`$0` LLM Cost)

Running the 4-stage hybrid funnel (`src/consolidator/scan_whole_memory.py` with 3-model bidirectional v4.1 DeBERTa-v3-large ensemble + `bge-reranker-base` family router) across live `ar-agents-remember` (`1,547` live invs, `119` fams; `221s` GPU / `~30.5 min` projected CPU ONNX FP32 vs `404.6 hr` brute-force, `797×` reduction) and `ar-rh-proof-skeleton` (`31` live invs, `4` fams; `6.7s` GPU) yielded our first high-precision live product signal:

| Audited Proposal Bucket | N | True Catches | FP | P@5 | P@10 | P@15 |
| :--- | ---: | ---: | ---: | :---: | :---: | :---: |
| AR Same-File Duplicates (`shared_files > 0`) | 10 | **9** (6 dup + 3 subs) | 1 | **100.0%** | **90.0%** | — |
| AR Cross-File Duplicates (`shared_files == 0`) | 15 | **4** (3 dup + 1 subs) | 11 | **80.0%** | 40.0% | 26.7% |
| AR Combined Top-15 (`p_ens`-sorted) | 15 | **13** (9 dup + 4 subs) | 2 | 80.0% | **90.0%** | **86.7%** |
| RH Duplicates (`p_ens >= 0.50`) | 10 *(sub-thr)* | 0 proposed (0 FPs) | 0 | **100% specificity** | — | — |
| AR Missing-Family (`p >= 0.85, margin >= 0.25`) | 15 *(of 122)* | **10** strict (+3 borderline) | 2 | **80.0%** | **70.0%** | **66.7%** (86.7% incl.) |

### Four Direct Design Implications for Plan 001 (v3)
1. **Four repeatable cross-file FP archetypes (`9/12` of all duplicate FPs):**
   - *Cross-layer same feature* (`3`: UI vs backend MCP),
   - *Different lifecycle phase* (`3`: retirement write vs post-retirement guard; cache key vs read check),
   - *Code vs docs parity* (`2`: runtime rule vs `docs/*.md`),
   - *Different actor / runtime vs static test* (`2`: Manager vs Architect; pytest runtime vs AST scan).
2. **Sharp Cross-File vs Same-File calibration split:** Cross-file precision is **80% above `p_ens >= 0.921`** and drops abruptly to **0/10 below `0.920`**, whereas same-file is **90% at P@10**. Cross-file and same-file pairs must be calibrated separately (with layer/boundary metadata).
3. **Top-1 vs Top-2 `margin` transforms family-router precision:** Pairing `p_top1 >= 0.85` with `margin >= 0.25` achieved `80%` strict P@5 (`66.7%` P@15) on AR and cleanly rejected `3/3` standalone RH invariants (`p <= 0.015`). Only 2 AR family FPs occurred (orthogonal layering/security rules pulled in via shared test/subsystem names).
4. **CPU speed + proven OOD guards:** Full 3-model bidirectional `DeBERTa-v3-large` CPU FP32 takes ~30.5 min on AR; a **2-stage neural cascade** (1 fast quantized model drops `p < 0.50` pairs → full 3-model bidirectional rerank on top ~10% survivors) plus a quantization-clean backbone (`ModernBERT`/`Ettin`/`Qwen3-Reranker` GGUF) brings CPU sweep time down to ~3–5 min. Meanwhile, our **`cos < 0.68` + `delta_sym` OOD guards** already proved themselves live by auto-demoting the sole RH false alarm (`INV-4QG397`↔`INV-QDCDJD`, `cos = 0.6636`, `delta_sym = 0.3703`).
