# Plan 001 (v3 — DRAFT) — Consolidator-First System 1, Hard-Negative Calibration & Batched Fast-Path Evaluation

- **Date:** `2026-12-02`
- **Status:** **`DRAFT` (Pending Peer-Architect Consensus — Opus, DeepSeek, Riemann)**
- **Supersedes (upon ratification):** [v2](001-plan-v2-fastpath-and-consolidator.md) (v1 & v2 preserved unchanged as historical record)
- **Grounded in:**
  - Phase 1 + Track A Empirical Findings: [`research/03-phase1-and-track-a-empirical-findings.md`](../research/03-phase1-and-track-a-empirical-findings.md)
  - Track A Precision Audit: [`reports/consolidator/precision_audit.md`](../reports/consolidator/precision_audit.md)
  - System-1 SOTA Research: [`research/01-system1-models-and-architectures.md`](../research/01-system1-models-and-architectures.md), [`research/02-training-calibration-and-tooling.md`](../research/02-training-calibration-and-tooling.md)

---

## Executive Delta: What Changed From v2 → v3 (After Phase 2 & Track A)

Phase 2 (DEV v3 lock + strictly fail-closed leakage checker) and Track A (zero-LLM whole-memory Consolidator sweep + strict precision audit on live `ar-agents-remember` & `ar-rh-proof-skeleton`) are now **completed and verified (`DM-036`)**.

Track A proved our **first high-precision real product use case** at `$0` LLM scan cost:
- **AR Same-File Duplicates:** `100%` P@5 (`5/5`), `90%` P@10 (`9/10`).
- **AR Cross-File Duplicates (`shared_files == 0`, invisible to `impact(files)`):** `80%` P@5 (`4/5`) above `p_ens >= 0.921` (catching a live 3-way cross-file duplicate clique `{INV-MVYAQ0, INV-Y0S1BZ, INV-ZJTNZY}`, cross-file clone `INV-1B87DB ↔ INV-E20AY2`, and duplicated quantitative SLA `INV-6NJ5ZH ↔ INV-E27J2R`).
- **AR Combined Top-15:** `90%` P@10 (`9/10`), `86.7%` P@15 (`13/15`).
- **RH Specificity:** `0` in-distribution FPs at `p_ens >= 0.50` (`100%` specificity; the single low-cosine pair `cos = 0.6636` was caught and demoted automatically by our `cos < 0.68` + `delta_sym` OOD guards).
- **AR Missing-Family Proposals (`p >= 0.85, margin >= 0.25`):** `80%` strict P@5 (`4/5`), `66.7%` strict P@15 (`10/15`, `86.7%` incl. borderline), and `3/3` standalone RH invariants cleanly rejected (`p <= 0.015`).

Those empirical results sharpen Phase 3 and Track B in **four concrete ways**:

1. **Targeted hard-negative training on the 4 proven failure modes (not generic negatives):**
   `9/12` of Track A's duplicate false positives came from just **4 structural patterns**:
   - *Cross-layer same feature* (`3`: frontend UI vs backend MCP binding/server),
   - *Different lifecycle phase* (`3`: retirement write vs post-retirement guard; cache key vs read check),
   - *Code vs Markdown documentation parity* (`2`: runtime rule vs `docs/*.md` parity),
   - *Different actor / runtime vs static test* (`2`: Manager vs Architect; pytest runtime guard vs AST scan).
   Phase 3 will directly mine & synthesize counterfactual hard negatives targeting these 4 patterns **and** feed lightweight structural boundary indicators (`docs` vs `frontend` vs `backend` vs `tests`, `shared_files > 0`) into the calibrator.
2. **Split calibration for Cross-File vs Same-File pairs (no single threshold):**
   Cross-file precision showed a sharp cliff right at `p_ens ≈ 0.92` (`80%` above `0.921`, `0/10` below `0.920`), whereas same-file stayed `90%` at P@10. Phase 3 will fit **separate Conformal Risk Control (CRC) / Platt calibration thresholds** for `cross_file (shared_files == 0)` vs `same_file (shared_files > 0)` pairs.
3. **Family Router fix incorporates `margin = p_top1 - p_top2` as a first-class calibration feature:**
   Track A showed that adding `margin >= 0.25` already lifted strict precision to `80%` P@5 (`66.7%` P@15) on AR and `3/3` standalone rejection on RH. Phase 3.1 will combine standalone-negative training (specifically mining *"shared test/file name, orthogonal security/layering rule"* negatives that caused both AR family FPs) with **Platt/Beta + 3-way CRC calibration over `(logit_top1, margin, shared_files)`**.
4. **CPU latency becomes a first-class Phase 3 benchmark criterion (2-stage cascade + quantization-clean backbones):**
   Full 3-model bidirectional `DeBERTa-v3-large` CPU FP32 projects to `~30.5 min` on `1,547` AR invariants (because `DeBERTa-v3` breaks dynamic INT8). Phase 3 will add a **2-stage neural cascade** (1 fast quantized model screens out `p < 0.50` pairs → full 3-model bidirectional scoring on top ~10% survivors, cutting projected CPU sweep from `~30.5 min` to **`~3–5 min`**) and evaluate quantization-clean SOTA backbones (`ModernBERT-large` / `Ettin-encoder-400m` / `gte-multilingual-reranker-base` / `Qwen3-Reranker-0.6B` GGUF + `GTE-ModernColBERT-v1` Stage-2 retrieval) on **both accuracy AND CPU latency/parity**, while keeping our proven `cos < 0.68` + `delta_sym` OOD guards mandatory.

---

## Completed Phases (Locked & Verified)

- [x] **Phase 1 — Real-World Ceilings & SOTA Research (`DM-035`):** `impact_recall_ceiling.md`, `curator_turn_share.md`, `research/{01,02,03,README}.md`.
- [x] **Phase 2 — Evaluation Guardrails & DEV Lock (`DM-036`):** `dev_inspected_registry.json` `v3` (`35/35` v1 items locked at `item_id`, `statement_sha256`, and `inv_id` across AR & RH), fail-closed `check_leakage_ancestry.py`, and regression tests in `verify_scorer_determinism.py`.
- [x] **Phase 4 Track A (v1 Baseline) — Whole-Memory Consolidator Sweep & Precision Audit (`DM-036`):** `scan_whole_memory.py`, `{ar,rh}_memory_consolidator_sweep.{json,md}`, `precision_audit.{json,md}`.

---

## Phase 3 — Targeted Hard-Negative Retraining, Split Conformal Calibration & Quantization-Clean Backbones

*Pre-registration rule:* Commit `protocols/pre_registration_phase3.md` (exact dataset split SHAs, model candidates, CRC $\alpha$ targets, and acceptance gates) in Git **before** launching any Phase 3 training!

### 3.1 Family Router v3 (Fixing Standalone Over-Joining While Keeping `>= 80%` Precision)
- **Data:** Mine pre-cutoff standalone invariants paired against their top-5 hybrid candidate families (`label = 0`, targeting `40–50%` standalone share), explicitly oversampling *"shared test/subsystem file, orthogonal layering/security guarantee"* negatives (`AR-FAM-03`, `AR-FAM-10` archetypes).
- **Models to benchmark (same pre-cutoff split, 3-seed ensembles):**
  1. `BAAI/bge-reranker-base` (current baseline retrained with standalone negatives),
  2. **`Alibaba-NLP/gte-multilingual-reranker-base`** (306M, Apache 2.0, RoPE encoder, 8k context, INT8-friendly).
- **Calibration & Gating:** Replace 1-DOF temperature scaling with **Platt/Beta logistic calibration over `(z_top1, margin_top1_top2, shared_files_flag)`** + **3-way Conformal Risk Control** (`FAST_JOIN` / `KEEP_STANDALONE` with hidden low-confidence IDs / `ESCALATE_S2`).
- **Target:** Standalone preservation on held-out calibration/validation `>= 75%` (up from `5/18 = 27.8%`) without regressing `Existing Fam` recall below `90%`.

### 3.2 Spec-Relation v5 (`UPDATE` vs `NO_OP` + Targeted Cross-File Hard Negatives + CPU Speed)
- **Tier 0 (`< 0.1 ms`, zero ML):** Deterministic canonical text normalization + `RapidFuzz` ratio + critical-token diff (numbers, negations, identifiers, paths) to catch exact/cosmetic `NO_OP`s before neural inference.
- **Data (`dataset_v5`):**
  - Keep `dataset_v4.1` clean core (`T2`/`T3` audited pairs), clean up `cleanlab`-flagged label noise, and add targeted hard negatives covering Track A's 4 exact FP archetypes (`cross_layer`, `different_lifecycle_phase`, `code_vs_docs_parity`, `actor/static-vs-runtime`) plus `NO_OP` unchanged/cosmetic-paraphrase pairs.
  - Maintain strict chronological cutoff (`<= efc680322` or cleanly bumped & locked cutoff if mining newer pre-v2-holdout pairs — **zero overlap** with any v2 blind hold-out!).
- **Models to benchmark (3-seed ensembles, judged on BOTH `val_live` F1/PR-AUC AND CPU INT8/GGUF parity + ms/pair):**
  1. `DeBERTa-v3-large` (ONNX FP32 baseline, `~203 ms/pair` CPU),
  2. **`ModernBERT-large` / `Ettin-encoder-400m`** (RoPE encoder — verify static QDQ / INT8 parity & CPU speedup),
  3. **`Qwen3-Reranker-0.6B`** (GGUF `Q4_K_M`/`Q8_0` via `llama.cpp` — test instruction-steered `UPDATE` vs `NO_OP` separation),
  4. **Stage-2 Retriever upgrade (optional Consolidator acceleration):** Benchmark **`lightonai/GTE-ModernColBERT-v1` (`PyLate`)** and **`Qwen3-Embedding-0.6B`** (Matryoshka) vs `bge-large` (`0.443` hard-pair PR-AUC).
- **Calibration & Safety Gate (Asymmetric Risk):**
  - Fit **separate Split Conformal Risk Control ($\alpha_{\text{FN}} \le 0.02$)** + logistic calibrator for **`cross_file (shared_files == 0)`** vs **`same_file (shared_files > 0)`** pairs, incorporating boundary-mismatch flags (`docs_vs_code`, `ui_vs_backend`).
  - Keep mandatory **3-seed disagreement ($\sigma_{\text{ens}}$)**, **order-symmetry gap ($\Delta_{\text{sym}}$)**, and **`cos < 0.68` OOD floor** (plus evaluate penultimate `[CLS]` Mahalanobis OOD distance).
- **Consolidator v2 Speed Upgrade:** Implement the **2-stage neural cascade** (1 fast quantized model drops `p < 0.50` pairs → full 3-model bidirectional scoring on top ~10% survivors) targeting **`<= 5 min` full-AR sweep on CPU** with `>= 98%` recall of Track A v1's true catches and improved cross-file P@10 (`40% → >= 70%`).

---

## Phase 4 Track B — Fresh v2 Blind Warm Batched-Transaction Benchmark

*Pre-registration rule:* Freeze the v2 blind hold-out and commit `protocols/pre_registration_track_b_v2.md` + prompt-template SHAs in Git **before** running any evaluation!

1. **Fresh v2 blind hold-out:**
   - Strictly post-cutoff leaves never seen in training or v1 (verified `ok: true` by our hardened fail-closed `check_leakage_ancestry.py`), `<= 1` update per target `inv_id`, target-level clustering.
   - **Realistic warm batched format:** 1 warm session per leaf/transaction (eliminating `run009`'s 35 cold-start artifact), mixing **real changed items (`UPDATE_EXISTING` + `MINT_NEW`)** with **real unchanged `NO_OP / SKIP_DUPLICATE` haystack items** from the same snapshots.
2. **Three strictly symmetric arms (`telemetry.py` v3 fail-closed: wall time, tool calls, uncached/cached/total tokens, retries, zero missing items):**
   - **`A1_base_s2`:** Raw Base System-2 Curator.
   - **`A2_diff`:** Deterministic `impact(files)` + FTS5 + `RapidFuzz`/`difflib` spans (zero ML).
   - **`B_conformal_s1_gated`:** Live Tier-0 + Conformal S1-Gated System 2 (skips collision search on confident `NO_OP` and confident mints; System 2 still writes every real memory record; low-confidence family IDs hidden).
3. **Honest Reporting:** Report **both** direct harness metrics AND projected end-to-end Curator savings scaled by Phase 1.2's `10% / 20% / 35%` decision-turn share bounds.

---

## Open Consensus Questions for Peer Architects (Before Ratifying v3)

Please review `tasks/001-plan-v3-fastpath-and-consolidator.md` + `research/` (especially `03-phase1-and-track-a-empirical-findings.md` and `reports/consolidator/precision_audit.md`) and weigh in on:

1. **Consolidator-First Priority:** Do you agree with treating the **Whole-Memory Consolidator** (already `86.7%` P@15 / `90%` same-file P@10 / `80%` cross-file P@5 at `p >= 0.92`, `$0` LLM scan) as the primary near-term product deliverable, while keeping Track B (live Curator fast-path gating) scoped to realistic warm batched + haystack savings?
2. **Cutoff Strategy for `dataset_v5`:** Should Phase 3 keep the existing `efc680322` cutoff (using only pre-`efc680322` mined hard negatives so we can still evaluate against post-`efc680322` commits not in v1), OR bump the cutoff cleanly to `d1c038ea4` (so Track A's 12 audited FPs + newer leaves can enter training) and draw Track B's v2 blind hold-out strictly from post-`d1c038ea4` leaves?
3. **Backbone Scope (Lean vs Broad):** Which 1–2 candidate backbones should we prioritize first in Phase 3.2 (`ModernBERT-large` / `Ettin-encoder-400m` vs `Qwen3-Reranker-0.6B` GGUF vs `GTE-ModernColBERT-v1` Stage-2 retrieval) to get the fastest signal without boiling the ocean?
4. **Structural Features in Calibrator:** Do you see any leakage or overfitting risk in conditioning the Phase 3 calibrator on `(shared_files > 0, layer_mismatch_flag, margin)` with our calibration set size (`n ~ 100–200`), or should we keep it strictly to a 2-bucket (`same_file` vs `cross_file`) split CRC first?
5. **Any missing risks, blind spots, or protocol tightenings** before locking Plan 001 v3 as `Active`?
