# Plan 001 (v2) — Phase 1 Grounding, Conformal Fast-Path Gating & Whole-Memory Consolidator

- **Date:** `2026-12-02`
- **Status:** `Active` (supersedes [v1](001-plan-v1-fastpath-and-consolidator.md), which is preserved unchanged as historical record)
- **Grounded in:**
  - Phase 1.1 Recall Ceiling: [`reports/phase1/impact_recall_ceiling.md`](../reports/phase1/impact_recall_ceiling.md)
  - Phase 1.2 Curator Turn Share: [`reports/phase1/curator_turn_share.md`](../reports/phase1/curator_turn_share.md)
  - System-1 SOTA Research: [`research/README.md`](../research/README.md) ([`01-system1-models-and-architectures.md`](../research/01-system1-models-and-architectures.md), [`02-training-calibration-and-tooling.md`](../research/02-training-calibration-and-tooling.md))

---

## What Changed From v1 → v2 (Phase 1 & Research Findings)

Phase 1's two zero-LLM empirical audits and our 2025–2026 System-1 survey changed **four major assumptions** from v1:

1. **No single-leaf recall gain over uncapped `A2` — the live curation problem is candidate bloat & triage:**
   - Across `505` cross-commit historical target events (`444` AR pre-cutoff, `38` AR post-cutoff, `23` RH), full uncapped `A2` (`impact` + FTS5 top-8) reaches **100.0% recall (`0/505` misses)**.
   - However, uncapped `impact(leaf_files)` dumps a **median of 114 invariants per leaf** (`p90 = 316`, `max = 437`), and naive top-12 truncation misses **65.54% (`331/505`)** of real targets.
   - **Pivot:** Stop chasing recall over uncapped `A2` on single leaves. System 1's live curation role is **reranking/collapsing 114–316 leaf candidates down to 1–2 real collisions and gating unchanged `NO_OP` items**, while its unique recall role is **Track A Whole-Memory Consolidation** (catching cross-file duplicate debt invisible to per-leaf history).
2. **Hint-only injection (`B1 vs A1`) is not worth shipping; value lives in Track A + real fast-path gating:**
   - Real production Curators run a median of **102.2 min** (`AR 141.7m`, `RH 28.7m`, pure single-pass `60.3m`), `25.9%` of recent Curator commits touch zero invariants, and strict collision+family rows are only **12.8%–15.4%** of history rows (empirically bounded at `10% / 20% / 35%` turn share).
   - Scaling `run009` by that turn share gives hint-only `B1` just **-2.9% central E2E wall savings** (`-1.5%` to `-5.1%`). Meaningful efficiency requires **Track A whole-memory cleanup** (where System 1 replaces manual/absent cross-file duplicate hunting entirely) plus **warm batched fast-path gating** (`FastPath_Strict` cold-start UB `-5.7%` to `-19.8%` E2E wall).
3. **Exact root cause & fix for Family Router over-joining (`5/18` standalone preservation):**
   - `ar-family-router-v2-efc680322` was trained without standalone negatives, and 1-DOF temperature scaling (`T = 1.6318`) **cannot move the `P = 0.50` decision boundary** ($\sigma(z/T) \ge 0.5 \iff z \ge 0$).
   - **Fix:** Mine standalone negatives (`40–50%` standalone share), train with `sentence-transformers` v4/v5 (`CrossEncoderTrainer` + optional `MarginMSELoss`), and replace temperature scaling with **Platt/Beta calibration + 3-way Conformal Risk Control (CRC)** (`FAST_JOIN` / `KEEP_STANDALONE` with hidden low-confidence IDs / `ESCALATE_S2`).
4. **Upgraded 2025–2026 model & calibration playbook (solving DeBERTa INT8 collapse + formal data-loss guarantees):**
   - Replace ad-hoc probability cutoffs with **Split Conformal Risk Control** ($\alpha_{\text{FN}} = 0.02$ on cluster-exchangeable calibration positives) + **3-seed disagreement ($\sigma_{\text{seed}}$)** + **order-symmetry gap ($\Delta_{\text{sym}}$)** + **cosine-floor guard (`cos < 0.68`, catching both `run009` mint FPs)** + **penultimate `[CLS]` Mahalanobis OOD distance**.
   - Keep `DeBERTa-v3-large` on **ONNX FP32** (`0.000005` logit parity, `~203 ms/pair`) as our baseline while benchmarking **3 quantization-clean SOTA upgrades**:
     1. **`ModernBERT-large` / `Ettin-encoder-400m` + `Alibaba-NLP/gte-multilingual-reranker-base`** (RoPE encoders that avoid DeBERTa-v3's INT8 disentangled-attention collapse),
     2. **`Qwen3-Reranker-0.6B / 4B`** (GGUF `Q4_K_M`/`Q8_0` via `llama.cpp`, instruction-steered `UPDATE` vs `NO_OP` separation),
     3. **`GTE-ModernColBERT-v1` (`PyLate`) / `Qwen3-Embedding-0.6B` (Matryoshka)** to beat `bge-large`'s `0.443` hard-pair PR-AUC for whole-memory sweeps.

---

## Guiding Design Principle — Asymmetric Risk

> **Calling System 2 slightly more often is cheap and correctable. Missing a real collision or silently making a bad edit is data loss.**
>
> - System 1 is advisory/gating only — **System 2 always authors the final memory write**.
> - Every fast-path gate uses formal **Conformal Risk Control ($\alpha_{\text{FN}} \le 0.02$)** plus multi-seed / symmetry / cosine-floor OOD guards so uncertain items always escalate to System 2.

---

## Phase 1 — Measure Real-World Ceilings *(COMPLETED — `DM-035`)*

- [x] **1.1 Historical `impact(files)` + FTS5 recall ceiling:** [`reports/phase1/impact_recall_ceiling.md`](../reports/phase1/impact_recall_ceiling.md) (`505` cross-commit events, `0.00%` uncapped `A2` miss rate, `65.54%` top-12 truncation cliff on median `114` leaf candidates).
- [x] **1.2 Real production Curator turn share:** [`reports/phase1/curator_turn_share.md`](../reports/phase1/curator_turn_share.md) (`186` launches / `94` exact handovers med `102.2 min`; `10% / 20% / 35%` decision share bounds; unobservable native LLM traces disclosed).
- [x] **1.3 System-1 2025–2026 SOTA research:** [`research/README.md`](../research/README.md).

---

## Phase 2 — Evaluation Guardrails & DEV Lock *(NEXT — Zero LLM Cost)*

Close every Round 3 audit blocker before running any new blind evaluation:

1. **Register all 35 reused v1 items permanently as `DEV`:** Add every `item_id`, `statement_sha256`, and target/minted `inv_id` from `AR-BLIND-POST-EFC680322`, `RH-BLIND-POST-R18`, and `RH-ZERO-SHOT-PRE-R18-UNSEEN` (`run005`–`run009`) to `protocols/registry/dev_inspected_registry.json` (`v3`, including `inv_id`-level exclusion on both AR and RH).
2. **Make `check_leakage_ancestry.py` strictly fail-closed:**
   - Refuse (`ok: false`, non-zero exit) if `--components` or `--dev-registry` is omitted (unless an explicit `--allow-incomplete-audit` debug flag is passed, which still forces `ok: false`).
   - Treat git ancestry errors (`rc != 0`) as **hard failure**, never "not an ancestor".
   - Require `near_copy_checked == True` for `ok: true` even when `--allow-skip-cos` is passed.
   - Add **RH cutoff-memory near-copy checking** and `inv_id`-level DEV checks on both AR and RH.
   - Add automated regression tests for every fail-closed condition in `src/eval/verify_scorer_determinism.py`.
3. **Commit every future pre-registration & prompt-template SHA in Git *before* training or running**; use the pre-registered 3-seed ensemble (never ad-hoc single-seed picks).

---

## Phase 4 Track A (Pulled Forward!) — Whole-Memory Consolidator Batch *(Duplicates & Missing Families)*

Because Phase 1.1 proved that file-scoped lookup already covers realized single-leaf updates while **undetected cross-file duplicate debt** sits invisible in live memory, we run **Track A immediately alongside Phase 2** using our existing 3-seed `T5_combo` ensemble + family router to measure real live memory debt first:

1. **Build `src/consolidator/scan_whole_memory.py` (4-stage hybrid funnel, 100% read-only on memory repos):**
   - **Stage 0 (`< 0.1 ms`):** Canonical normalization + `RapidFuzz` exact/cosmetic near-duplicate catch.
   - **Stage 1 + 2:** Whole-memory candidate generation across ALL live invariants (ignoring file boundaries so `shared_files == 0` cross-file pairs are surfaced!) via `bge-large` dense cosine + FTS5 lexical overlap.
   - **Stage 3:** Rerank top pairs with the **3-seed `T5_combo` ensemble** (`val_live` F1 `0.695 [0.564, 0.800]`), recording exact ensemble probability, **3-seed disagreement ($\sigma_{\text{seed}}$)**, **order-symmetry gap ($\Delta_{\text{sym}}$)**, `cosine`, `shared_files`, and deterministic `difflib` spans. Separate **Cross-File (`shared_files == 0`)** vs **Same-File** proposals!
   - **Missing Family Proposals:** Score all currently ungrouped live invariants against live families, flagging high-confidence + high-margin family candidates while reporting calibration caveats openly.
2. **Run on both live memory repos (`ar-agents-remember` & `ar-rh-proof-skeleton`, read-only `git archive`):**
   - Generate deterministic reports in `reports/consolidator/{ar,rh}_memory_consolidator_sweep.{json,md}` (exact GPU wall time + CPU ONNX `~203 ms/pair` projection, `$0` LLM scan cost).
3. **Measure real precision on top proposals:** Audit a stratified sample (`top-25` duplicate/subsumption proposals + `top-15` family proposals) via independent strong-model / human review so we know the exact **true-positive rate of hidden duplicate debt** in live memory!

---

## Phase 3 — Fix System 1's Two Concrete Flaws & Benchmark SOTA Backbones

1. **Fix Family Router over-joining (`5/18` → target `>= 12/18` standalone preservation without losing `Existing Fam` recall):**
   - Mine pre-cutoff standalone invariants against top-5 hybrid families (`40–50%` negative share).
   - Retrain with `sentence-transformers` v4/v5 (`CrossEncoderTrainer` + `MarginMSELoss`), comparing `bge-reranker-base` vs **`Alibaba-NLP/gte-multilingual-reranker-base`** (306M, Apache 2.0, RoPE).
   - Fit **Platt/Beta calibration** + **3-way Conformal Risk Control** (`FAST_JOIN` / `KEEP_STANDALONE` / `ESCALATE_S2`); hide low-confidence family IDs (`AGENTS.md` rule 10).
2. **Separate `SKIP_DUPLICATE` (`NO_OP`) from `UPDATE_EXISTING` & test SOTA upgrade candidates:**
   - **Tier 0 (`< 0.1 ms`):** Deterministic canonical normalization + `RapidFuzz` + critical-token diff (numbers, negations, identifiers, file paths) ahead of neural inference.
   - **Tier 1 (Hierarchical head / SOTA backbones):** Compare current 3-seed `DeBERTa-v3-large` (ONNX FP32) against **`ModernBERT-large` / `Ettin-encoder-400m`** (RoPE INT8-friendly) and **`Qwen3-Reranker-0.6B`** (GGUF `Q4_K_M`/`Q8_0` instruction-steered `UPDATE` vs `NO_OP`), plus **`GTE-ModernColBERT-v1` (`PyLate`)** for Consolidator Stage 2 retrieval.
   - **Tier 2 (Formal Asymmetric-Risk Gate):** Fit **Split Conformal Risk Control** ($\alpha_{\text{FN}} = 0.02$) + 3-seed disagreement + order-symmetry gap + `cos < 0.68` floor + Mahalanobis OOD guard strictly on held-out calibration clusters.

---

## Phase 4 Track B — Realistic Warm Batched-Transaction Blind Benchmark (Fresh v2 Hold-Out)

1. **Freeze a brand-new v2 blind hold-out** (strictly post-`d1c038ea4` leaves never seen in training or v1, verified via hardened `check_leakage_ancestry.py` with `<= 1` update per target `inv_id` and target-level clustering; pre-registration committed in Git before any run).
2. **Realistic warm batched format (eliminating `run009`'s 35 cold-start artifact):**
   - Run 1 warm session per leaf/transaction mixing **real changed items (`UPDATE_EXISTING` + `MINT_NEW`)** with **real unchanged `NO_OP / SKIP_DUPLICATE` haystack items** from the same snapshots.
   - Compare **3 arms** under fail-closed `telemetry.py` v3 (full wall time, tool calls, uncached/cached/total tokens):
     1. **`Base S2`** (raw Curator),
     2. **`Deterministic A2 + RapidFuzz/difflib`** (zero ML, reranked/compact baseline),
     3. **`Live Conformal S1-Gated S2`** (Tier-0 + CRC fast-path skipping collision search on confident `NO_OP` and confident mints, while System 2 still writes every real record).
3. **Report both harness savings AND honest E2E Curator savings** scaled by Phase 1.2's `10% / 20% / 35%` decision-turn share bounds.

---

## Exit Criteria (What "Success" Looks Like)

1. **Track A (Consolidator):** High precision on top cross-file duplicate & missing-family proposals audited against live memory (proving System 1 surfaces real debt that `impact(files)` missed).
2. **Zero data loss (Track B):** No regression on changed-item strict Action+Target or family accuracy vs `Base S2` and `A2 + diff`, and near-zero false edits/mints on unchanged haystack items (CRC $\alpha_{\text{FN}} \le 0.02$ respected).
3. **Real measured efficiency (Track B):** Verified net reduction in wall time, tool calls, and uncached + total tokens on warm batched sessions over both `Base S2` and `A2 + diff`, scaled honestly to full Curator turns.
