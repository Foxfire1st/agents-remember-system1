# Plan 001 (v1) — Real-World Ceiling, Fast-Path Gating & Whole-Memory Consolidator

- **Date:** `2026-12-02`
- **Status:** `Active`
- **Baseline commit:** `654db12` (`run009` isolated telemetry complete; all four Round 3 cold audits archived)

---

## Core Objective (Why We Are Building This)

`agents-remember` maintains long-lived invariants and families across repositories. Today, two problems persist in live curation:
1. **Duplicates & missed updates:** Curators sometimes mint near-duplicates instead of updating an existing rule, or miss cross-file duplicates that simple file-based lookup cannot see.
2. **Family grouping & curation cost:** Grouping invariants into the right families (without over-grouping standalone rules) and checking hundreds of candidate/existing rules is slow and token-heavy for a full System-2 LLM Curator.

System 1 is meant to act as a **fast, local, zero-token screening layer** that narrows down which items actually need System 2's attention — and surfaces cross-file duplicates and family candidates that file-scoped lookup misses.

### Guiding Design Principle — Asymmetric Risk
> **Calling System 2 slightly more often is cheap and correctable. Missing a real collision or silently making a wrong edit is data loss.**
>
> - Over-eager suggestions (e.g., suggesting a family join that System 2 rejects) are recoverable because System 2 inspects and overrides them.
> - Failing to escalate an uncertain collision — or letting System 1 silently mutate memory without System 2 writing the record — causes silent corruption or duplicate drift.
> - We still aim to calibrate System 1 cleanly (we do not accept sloppy precision), **and** every gating threshold is biased toward **high recall / zero data loss**, with System 2 always authoring the final memory write.

---

## Phase 1 — Measure Where System 1 Can Actually Help *(Local, Free, Zero LLM Runs)*

Before training new models or spending API tokens on another benchmark, answer two concrete questions directly from existing history and logs:

1. **Historical file-lookup recall ceiling (`impact(files)` miss rate):**
   - Scan every pre-cutoff update, supersede, merge, and duplicate event across `ar-agents-remember` (and `ar-rh-proof-skeleton`) history.
   - Measure what share of ground-truth target invariants are **not** returned by deterministic `impact(files)` for the leaf's touched files.
   - **Decision signal:** This gives the exact upper bound on how much *accuracy* recall System 1 can add over file-scoped lookup during live per-leaf curation.
2. **Collision-decision share of a real Curator turn:**
   - Measure from real production Curator logs/transcripts what fraction of total turn wall time, tool calls, and tokens is spent on **duplicate/collision & family lookup** versus reading code diffs, drafting statements, anchoring, and writing records.
   - **Decision signal:** Real end-to-end product savings from fast-path gating equal `(decision share of a real Curator turn) × (harness saving)` — never extrapolate harness-only savings directly to full-turn savings.

---

## Phase 2 — Clean Up Evaluation Guardrails Before Any New Benchmark

Close every remaining audit item flagged in Round 3 ([grok.md](../reviews/runs/round3/grok.md), [riemann.md](../reviews/runs/round3/riemann.md), [deepseek.md](../reviews/runs/round3/deepseek.md), [opus.md](../reviews/runs/round3/opus.md)):

1. **Register all 35 v1 items as `DEV`:** Add `run005`–`run009` (`AR-BLIND-POST-EFC680322`, `RH-BLIND-POST-R18`, `RH-ZERO-SHOT-PRE-R18-UNSEEN`) to `protocols/registry/dev_inspected_registry.json` (including `inv_id`-level exclusion on both AR and RH) so they can never be reused as blind test data.
2. **Harden `check_leakage_ancestry.py` to fail closed everywhere:** Refuse on omitted `--components`, omitted DEV registry, git errors (`rc != 0`), or skipped near-copy checks; add RH cutoff-memory near-copy checking.
3. **Strict Git-committed pre-registration:** Commit every future pre-registration and prompt-template SHA in Git *before* training or running any evaluation; use the pre-registered 3-seed ensemble (or strictly pre-registered selection rule) rather than ad-hoc single-seed picks.

---

## Phase 3 — Fix the Two Real Flaws in System 1

1. **Fix family-router over-grouping on standalone rules:**
   - `run009` exposed that standalone `ar-family-router-v2` only preserved `5/18` ungrouped rules (vs System 2's `8.3–8.7/18`) at `P >= 0.50`.
   - Calibrate / raise the standalone family threshold, hide low-confidence family IDs (`AGENTS.md` rule 10), and route uncertain family joins to System 2 rather than auto-joining.
2. **Separate "unchanged / already covered (`SKIP_DUPLICATE` / `NO_OP`)" from "real update (`UPDATE_EXISTING`)":**
   - Current `DeBERTa-v3-large` scores both *"same rule, unchanged"* and *"same rule, meaningfully updated"* near `P ≈ 0.95+`.
   - Put a `< 0.1 ms` deterministic normalized-text / diff pre-check in front of `DeBERTa` so exact unchanged haystack items are caught before neural inference, plus a semantic-delta check for paraphrases so System 1 can cleanly filter out unchanged "nothing to do" items without wasting System-2 calls.

---

## Phase 4 — Validate System 1 in Its Two Real Product Roles

Run two clean, pre-registered evaluations (both with mandatory fail-closed wall time, tool calls, and token telemetry via `telemetry.py` v3):

### Track A — Whole-Memory Consolidator Batch *(Duplicates & Family Cleanup)*
- Run System 1 over the **entire** live memory repository on CPU (`onnx_fp32`, ~200 ms/pair; zero LLM scanning cost) to propose:
  - **Cross-file duplicate & subsumption pairs** (which file-scoped `impact(files)` cannot find), and
  - **Missing family groupings** for ungrouped invariants.
- Score precision of the top proposals against a human / strong-model audit sample.
- **Why this fits:** A wrong proposal costs one cheap rejection (zero data loss); a true catch removes hidden cross-file duplicate debt that Curators miss today.

### Track B — Realistic Batched-Transaction Fast-Path Evaluation *(Fresh v2 Blind Hold-Out)*
- Freeze a **brand-new v2 blind hold-out** (post-cutoff leaves never seen in v1 or training, `<= 1` update per target `inv_id`, target-level clustering).
- **Realistic batched format** (eliminating `run009`'s 35 cold-start artifact):
  - Evaluate per-leaf / per-transaction in a warm session, **mixing real changed items (`UPDATE_EXISTING` + `MINT_NEW`) with real unchanged `NO_OP / SKIP_DUPLICATE` haystack items** from the same snapshots.
  - Keep the exact structured JSON scoring form so changed-item accuracy, family accuracy, and false-action rate on unchanged items are all measured strictly.
  - Compare **Base System 2** vs **Deterministic `A2 + diff` (`impact(files)` + FTS5 + word-diff spans, zero ML)** vs **Live S1-Gated System 2** (skipping collision deliberation on confident `NO_OP` and confident mints while System 2 still writes every real record) on full **wall time, tool calls, uncached/cached/total tokens, and accuracy**.

---

## Exit Criteria (What "Success" Looks Like)

1. **Zero data loss:** No regression on changed-item strict Action+Target accuracy or family accuracy vs Base System 2, and near-zero false edits/mints on unchanged haystack items.
2. **Real measured efficiency:** Verified net reduction in wall time, tool calls, and uncached + total tokens on realistic batched sessions (scaled honestly by real Curator decision-turn share).
3. **Actionable Consolidator precision:** High enough precision on top whole-memory duplicate/family proposals that a Consolidator pass pays for itself in cleaned memory debt.
