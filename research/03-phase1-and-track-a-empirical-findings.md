# Phase 1 & Track A Empirical Findings (`03-phase1-and-track-a-empirical-findings.md`)

- **Date:** `2026-12-02`
- **Status:** Verified empirical synthesis (zero-LLM measurements & precision audit, updated with Round 1 Architect review findings from Opus `13432227`, DeepSeek, and Riemann)
- **Primary Artifacts:**
  - Phase 1.1 Recall Ceiling: [`reports/phase1/impact_recall_ceiling.md`](../reports/phase1/impact_recall_ceiling.md)
  - Phase 1.2 Curator Turn Share: [`reports/phase1/curator_turn_share.md`](../reports/phase1/curator_turn_share.md)
  - Track A Consolidator Sweeps: [`reports/consolidator/ar_memory_consolidator_sweep.md`](../reports/consolidator/ar_memory_consolidator_sweep.md), [`rh_memory_consolidator_sweep.md`](../reports/consolidator/rh_memory_consolidator_sweep.md)
  - Track A Precision Audit: [`reports/consolidator/precision_audit.md`](../reports/consolidator/precision_audit.md)
  - Peer Architect Audits of Plan 001 v3: [`reviews/drafts/001-plan-v3/{opus,deepseek,riemann}.md`](../reviews/drafts/001-plan-v3/)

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

## 3. Track A — Whole-Memory Consolidator Sweep & Honest Scope Boundaries

We ran `src/consolidator/scan_whole_memory.py` (3-model bidirectional v4.1 DeBERTa-v3-large ensemble + `bge-reranker-base` family router; Stage 0 ran stdlib `difflib` at `1.95 ms/pair` = `42.4s` with `has_rapidfuzz: false` and `0` exact/cosmetic hits) across live `ar-agents-remember @ d1c038ea4` (`1,547` live invs, `119` fams) and `ar-rh-proof-skeleton @ 23d47f0` (`31` live invs, `4` fams).

> [!WARNING]
> **Critical Discovery vs Re-Surfacing & Coverage Caveats (Opus `13432227` N1/N3/N6 & DeepSeek F1–F3):**
> 1. **Known-debt re-surfacing, NOT discovery precision:** All **13/13** actionable AR catches in the 25-pair stratified sample were **already labeled positives in `dataset_v4.1`** (`11` in `val_live`, `2` in `train`), and one ensemble member (`ar-spec-relation-v4.1-winner`) was selected by `val_live` F1. On the **8 audited pairs absent from `dataset_v4.1`** (`X08`–`X15`, all `p_ens < 0.92`), precision was **`0/8`**. Track A therefore proves that **adjudicated live duplicate debt still sits unconsolidated in memory** — discovery precision on unseen pairs remains unmeasured until a sealed, blind, double-graded slice is audited!
> 2. **Stage-3 cap dropped 67% of eligible pairs (`3,095 / 4,595`):** Because `scan_whole_memory.py` capped Stage 3 at `1,500` pairs in descending cosine order (`min_cos = 0.7128`), Consolidator **recall is unknown** (and the full uncapped 4,595-pair CPU ONNX FP32 baseline projects to **`~93 min`**, vs `30.45 min` for the capped 1,500 pairs).
> 3. **Single score-aware grader:** `precision_audit.md` was graded by one auditor (`phase2a-verifier`) with `p_ens` and guard flags visible; future audits require two blind graders + Cohen's $\kappa$.

### Audited Stratified Sample Summary (`10` Same-File + `15` Cross-File; Actionable = `DUP + SUBS`, Strict `DUP`-only in parentheses)

| Audited Bucket *(stratified sample — NOT global top-K)* | N | Actionable (`DUP` / `SUBS`) | FP | Actionable P@5 *(Strict DUP)* | Actionable P@10 *(Strict DUP)* | Actionable P@15 *(Strict DUP)* |
| :--- | ---: | :---: | ---: | :---: | :---: | :---: |
| AR Same-File (`shared_files > 0`) | 10 | 9 (`6` / `3`) | 1 | **100.0%** *(80.0%)* | **90.0%** *(60.0%)* | — |
| AR Cross-File (`shared_files == 0`) | 15 | 4 (`3` / `1`) | 11 | **80.0%** *(60.0%)* | **40.0%** *(30.0%)* | **26.7%** *(20.0%)* |
| AR Combined Stratified (`p_ens`-sorted within 25-pair sample) | 25 | 13 (`9` / `4`) | 12 | 80.0% *(60.0%)* | 90.0% *(70.0%)* | 86.7% *(60.0%)* |
| *Subset absent from `dataset_v4.1` (`X08`–`X15`, all `p < 0.92`)* | 8 | **0** | 8 | — | — | — |
| RH Duplicates *(0 proposed at `p >= 0.50`; 10/10 sub-threshold pairs distinct; no RH recall evidence)* | 10 *(sub-thr)* | 0 | 10 *(sub-thr)* | — | — | — |
| AR Missing-Family (`p >= 0.85, margin >= 0.25`, top 15 of 122) | 15 | **10** strict *(`+3` borderline)* | 2 | **80.0%** | **70.0%** | **66.7%** *(86.7% incl.)* |
| RH Missing-Family (all 4 ungrouped) | 4 | 0 strict *(`1` borderline `RH-FAM-01`)* | 3 *(all 3 rejected below thr)* | — | — | — |

### Four Concrete Lessons Driving Plan 001 (v3)
1. **Four grouped FP archetypes account for `10/12` duplicate FPs** (plus 2 singletons: `packaging_pin_vs_runtime_selector`, `shared_exclusion_vocabulary`), AND two of those FPs (`AR-DUP-X01`, `AR-DUP-X06`) are currently **`train label=1`** in `dataset_v4.1`! The label rubric must be reconciled *before* mining hard negatives so `dataset_v5` does not contradict itself.
2. **Sharp Cross-File vs Same-File split:** Cross-file actionable catches sit strictly above `p_ens >= 0.921` (`4/5`), dropping to `0/10` below `0.920`. Cross-file and same-file pairs need separate 2-bucket calibration (with reachable finite-sample CRC $\alpha$ on a fresh, disjoint calibration split).
3. **Top-1 vs Top-2 `margin` helps the family router, but stays separate from pair calibration:** Pairing `p_top1 >= 0.85` with `margin >= 0.25` achieved `80%` strict P@5 (`66.7%` P@15) on AR and rejected `3/4` RH ungrouped items (`1` borderline `RH-FAM-01`), with only 2 AR family FPs (orthogonal layering/security rules).
4. **Uncapping Stage 3 + proven OOD guards:** The 2-stage neural cascade's real job is **removing the 1,500-pair cap** (screening all `4,595+` eligible pairs, where full 3-model FP32 baseline is `~93 min` on CPU) using a quantization-clean RoPE encoder (`ModernBERT-large`, fallback `Ettin-encoder-400m`). Meanwhile, our **`cos < 0.68` + `delta_sym` OOD guards** already proved themselves live by demoting the sole RH false alarm (`INV-4QG397`↔`INV-QDCDJD`, `cos = 0.6636`, `delta_sym = 0.3703`).
