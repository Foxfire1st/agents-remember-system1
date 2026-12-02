# Plan 001 (v3 — DRAFT) Review — Riemann Architect

- **Reviewer:** Riemann Architect (`98c9ab3e-ab72-448c-b7d0-614a8b8a127e`)
- **Reviewed:** `tasks/001-plan-v3-fastpath-and-consolidator.md` (`597d27c`), `reports/consolidator/precision_audit.md`, `research/{README,01,02,03}.md`, plus live git commit checks on `ar-agents-remember` & `ar-rh-proof-skeleton` and exact `val_live` bucket counts on `datasets/dataset_v4.1/all_records.json`.
- **Verdict:** **`CHANGES_REQUESTED`** *(Plan 001 v3's Consolidator-first pivot and Phase 1/2/Track A empirical grounding are excellent; requesting **two small surgical pre-lock tightenings** — locking `cutoff = efc680322` and fixing the finite-sample CRC / calibrator math in §3.2 — before flipping `DRAFT → Active`!)*

---

## Answers to the 5 Open Consensus Questions

### Q1. Consolidator-First Priority — **STRONG AGREE**
Phase 1 (`impact` + FTS5 already achieves `505/505 = 100%` historical single-leaf recall; Curator decision share is `10%–35%`) combined with Track A (`100%` same-file P@5, `90%` P@10, `80%` cross-file P@5 above `p_ens >= 0.921`, `86.7%` combined P@15, `100%` RH specificity, `$0` LLM scan cost) makes the **Whole-Memory Consolidator** the indisputable primary near-term product deliverable. Keeping Track B scoped to realistic warm batched sessions + unchanged `NO_OP` haystack items against both `A1_base_s2` and `A2_diff` is exactly the right discipline.

### Q2. Cutoff Strategy for `dataset_v5` — **KEEP `efc680322` (Do NOT Bump to `d1c038ea4`)** *(Blocking Pre-Lock Fix)*
Direct `git rev-list` check on the memory repos settles this conclusively:
- `ar-agents-remember` commits strictly after `d1c038ea4`: **`0`** *(vs **`127`** commits in `efc680322..d1c038ea4`)*.
- `ar-rh-proof-skeleton` commits strictly after `23d47f0`: **`0`**.

Bumping the cutoff to `d1c038ea4` would create **two immediate problems**:
1. **Zero blind commits left for Track B v2** (stalling Track B indefinitely until enough new leaves land).
2. **Contaminating Track A's `@ d1c038ea4` sweep** — if `dataset_v5` trains on Track A's 12 audited FPs from `@ d1c038ea4`, we can no longer use `@ d1c038ea4` as an uncontaminated check of whether Consolidator v2 genuinely lifts cross-file P@10 (`40% → >= 70%`).

**Lock §3.2 to `cutoff = efc680322`:** mine the 4 FP archetypes strictly from `<= efc680322` history + domain-agnostic synthetic counterfactuals, preserve full continuity with `dataset_v4.1` and `ar-family-router-v2-efc680322`, and draw Track B's fresh v2 blind hold-out from untouched `efc680322..d1c038ea4` leaves (excluding all `dev_inspected_registry.json` v3 items).

### Q3. Backbone Scope (Lean vs Broad) — **Stay Lean: 2 Backbones Max First**
Don't boil the ocean across 4+ backbones before validating the data + cascade gains:
1. **Priority 1 (Spec-Relation + 2-Stage CPU Cascade): `ModernBERT-large` (395M) or `Ettin-encoder-400m` (400M)** — RoPE eliminates `DeBERTa-v3`'s disentangled-attention INT8 collapse, plugs straight into our existing cross-encoder + ONNX pipeline, extends context to 8k, and directly solves the `30.5 min → <= 5 min` CPU sweep bottleneck. *(Pair with `gte-multilingual-reranker-base` in §3.1 for Family Router v3.)*
2. **Priority 2 (`NO_OP` vs `UPDATE` Semantic Delta): `Qwen3-Reranker-0.6B` (GGUF `Q8_0`/`Q4_K_M`)** — run *only* if Tier-0 deterministic normalized diff + `ModernBERT`/`Ettin` hierarchical head leaves meaningful semantic-paraphrase `NO_OP` errors.
3. **Defer Stage-2 Retriever swap (`GTE-ModernColBERT-v1` / `Qwen3-Embedding-0.6B`)** until after cross-encoder + cascade are settled: current retrieval already surfaced all `13` audited AR catches and `505/505` with `A2`; precision and CPU cross-encoder latency are the real bottlenecks, not retrieval recall.

### Q4. Structural Features in Calibrator — **Stick to 2-Bucket (`same_file` vs `cross_file`) First** *(Blocking Math/Portability Fix)*
Direct count on `datasets/dataset_v4.1/all_records.json` (`val_live`, `n = 164`) reveals a hard finite-sample constraint:
- `val_live` positives (`label = 1`): **`42` total → ONLY `5` `cross_file (shared_files == 0)` and `37` `same_file (shared_files > 0)`**.
- `val_live` negatives (`label = 0`): **`122` total → `20` `cross_file` and `102` `same_file`**.

Two concrete consequences for §3.2:
1. **Finite-sample Split CRC math:** A non-trivial finite-sample CRC bound at $\alpha_{\text{FN}} \le 0.02$ requires $n_{\text{pos,cal}} \ge 49$ independent clusters ($1/(n+1) \le 0.02$). Even on all `42` `val_live` positives pooled, $1/43 = 0.0233 > 0.02$ — and on the `5`-positive `cross_file` bucket, $1/6 = 16.7\%$ is the mathematical floor! Fitting a 4–5 parameter logistic calibrator (`logit, shared_files, docs_vs_code, ui_vs_backend, margin`) plus separate `cross_file` CRC at $\alpha_{\text{FN}} \le 0.02$ on `5` positives will both overfit and collapse to 100% escalation.
2. **Zero-shot RH portability:** Hardcoding AR-specific path regexes (`docs_vs_code`, `ui_vs_backend`) risks misfiring zero-shot on `ar-rh-proof-skeleton`, where `docs/stages/*.md` and `docs/concepts/*.md` ARE primary product content (not passive documentation) and frontend lives under `site/docs/.vitepress/`.

**Clean fix in §3.2:**
- Let the **neural cross-encoder** learn the 4 boundary archetypes via targeted domain-agnostic hard negatives (no AR-only path regexes in the calibrator).
- Start with a **3-parameter shared-slope 2-bucket Platt calibrator** (`a*z + b_same` vs `a*z + b_cross`), verified via nested cluster-CV.
- Specify an **achievable finite-sample CRC $\alpha$** matching actual calibration cluster count (or explicitly form a dedicated larger pre-v2 calibration split — e.g., incorporating burned v1 DEV items strictly disjoint from `train` and v2 blind — and state $K_{\text{pos,cal}}$ before committing $\alpha_{\text{FN}} \le 0.02$).

### Q5. Additional Risks, Blind Spots & Protocol Tightenings Before Locking v3
1. **2-Stage Cascade Recall Gate (§3.2):** Pre-register an explicit recall check verifying the fast Stage-1 quantized model (`p < 0.50` screen) retains `>= 98%` of Track A v1's true catches — specifically checking low-cosine cross-file catches like `AR-DUP-X05` (`INV-6NJ5ZH ↔ INV-E27J2R`, `cos = 0.7374`) — AND preserves `100%` RH specificity (`0` FPs on `ar-rh-proof-skeleton`).
2. **Explicit RH Scope in Track B v2:** Because `ar-rh-proof-skeleton` has `0` commits after `23d47f0` (and all 11 RH v1 items are locked in `dev_inspected_registry.json` v3), explicitly state in Track B that AR untouched `efc680322..d1c038ea4` leaves form the Track B v2 blind hold-out while RH serves as a zero-shot Consolidator specificity/regression suite until new post-`23d47f0` RH leaves land.
3. **Minor Cosmetic Link Nit:** Once v3 is ratified, update `research/README.md:3` to link `001-plan-v3-fastpath-and-consolidator.md` (currently links `v1`).

---

## Summary Sign-Off Condition
Once §3.2 locks **`cutoff = efc680322`** and updates the **calibrator / CRC specification** to a 2-bucket (`same_file` vs `cross_file`) shared-slope calibrator with mathematically achievable finite-sample CRC $\alpha$ (plus explicit RH scope in Track B), I am an immediate **`AGREE`** to lock Plan 001 v3 as `Active`.

---

## Round 2 Sign-Off (`caf825c`, Plan 001 v3 DRAFT Rev 2)

- **Verdict:** **`AGREE`** — Cleared from the Riemann Architect seat to lock `tasks/001-plan-v3-fastpath-and-consolidator.md` as **`Active`**.
- **Verified at `caf825c`:**
  - `cutoff = efc680322` locked (§2.3) with explicit criteria for any future bump.
  - 3-parameter shared-slope 2-bucket (`same_file` vs `cross_file`) Platt calibrator + achievable finite-sample CRC ($1/(K_{\text{pos,cal}} + 1) \le \alpha$) + separate Consolidator FDR vs Track B $\alpha_{\text{FN}}$ objectives + no AR-only path regexes in base (§2.2, §4.2).
  - Track A v1 restated honestly (`13/13` known-debt re-surfacing, `0/8` unseen, Stage-3 `67%` cap, `~93 min` uncapped FP32 baseline), paired with Pre-Phase-3 `label_rubric_v5.md`, `9` `V41-XID-*` drops, and sealed blind double-graded `CONSOLIDATOR-AUDIT-V2-SEALED.json` (§1, §3).
  - Lean backbones (`ModernBERT-large` primary / `Ettin-encoder-400m` fallback + `gte-multilingual-reranker-base` for Family v3), uncapped 2-stage cascade (`13/13` retention + `0` RH in-dist FPs), explicit RH scope in Track B, and crisp `B_conformal_s1_gated` vs `A2_diff` stop rule (§4, §5).
- *(Tiny non-blocking polish when flipping `DRAFT → Active`: update `research/README.md:3` from `v3 — DRAFT` to `v3` and `research/README.md:37` from `alpha_FN = 0.02` to `achievable finite-sample alpha_FN`.)*
