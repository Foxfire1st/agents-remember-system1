# Plan 001 (v3) — Consolidator-First System 1, Rubric-Clean Calibration & Batched Fast-Path Evaluation

- **Date:** `2026-12-02`
- **Status:** **`Active` (Track A Whole-Memory Consolidator Active; Track B Frozen/Superseded by [Plan 002 v1](002-plan-v1-diff-to-dossier-curator.md) per `D1140` same-lock amendment — Ratified 3/3 `AGREE`: Opus `13432227`, Riemann `98c9ab3e`, DeepSeek `6697d147`)**
- **Supersedes:** [v2](001-plan-v2-fastpath-and-consolidator.md) (v1 & v2 preserved unchanged as historical record)
- **Grounded in:**
  - Phase 1 + Track A Empirical Findings: [`research/03-phase1-and-track-a-empirical-findings.md`](../research/03-phase1-and-track-a-empirical-findings.md)
  - Track A Precision Audit: [`reports/consolidator/precision_audit.md`](../reports/consolidator/precision_audit.md)
  - System-1 SOTA Research: [`research/01-system1-models-and-architectures.md`](../research/01-system1-models-and-architectures.md), [`research/02-training-calibration-and-tooling.md`](../research/02-training-calibration-and-tooling.md)
  - Architect Reviews & Sign-Offs: [`reviews/drafts/001-plan-v3/{opus,deepseek,riemann}.md`](../reviews/drafts/001-plan-v3/)

---

## 1. Honest Evidence Baseline (After Phase 1, Phase 2 & Track A v1)

Phase 1 (zero-LLM ceilings + SOTA research), Phase 2 (DEV v3 lock + fail-closed leakage checker), and Track A v1 (first whole-memory Consolidator sweep + audit) are **completed and verified (`DM-035`, `DM-036`)**:

1. **Immediate Zero-ML Product Win Available Today (Opus N8 + DeepSeek Note 1):**
   All **13/13** actionable duplicate/subsumption catches surfaced by Track A v1 in live `ar-agents-remember @ d1c038ea4` (including the 3-way cross-file clique `{INV-MVYAQ0, INV-Y0S1BZ, INV-ZJTNZY}`, cross-file clone `INV-1B87DB ↔ INV-E20AY2`, and duplicated SLA `INV-6NJ5ZH ↔ INV-E27J2R`) were **already labeled `label = 1` in `dataset_v4.1`** (`11` in `val_live`, `2` in `train`) — proving that adjudicated live duplicate debt still sits unconsolidated in memory. Listing every `dataset_v4.1` `label = 1` pair whose invariants are both still live — **explicitly formatted as a candidate review queue (never an auto-merge list) and flagging/excluding the known contradicted `label = 1` FPs (`AR-DUP-X01`, `AR-DUP-X06`) pending `label_rubric_v5.md`** — yields an immediate zero-ML input queue for an AR consolidation master today.
2. **Track A v1 Stratified Audit Scope (Not Yet Discovery Precision — Opus N1/N3/N6, DeepSeek F1–F3):**
   - **Stratified sample (`10` same-file + `15` cross-file; single score-aware grader):**
     - AR Same-File (`shared_files > 0`, `N = 10`): Actionable (`dup + subs`) **P@5 = 100.0%** (strict `dup`-only: **80.0%**), **P@10 = 90.0%** (strict `dup`: **60.0%**).
     - AR Cross-File (`shared_files == 0`, `N = 15`): Actionable **P@5 = 80.0%** (`4/5`, strict `dup`: **60.0%**), **P@10 = 40.0%** (`4/10`, strict `dup`: **30.0%**), **P@15 = 26.7%** (`4/15`, strict `dup`: **20.0%**), with `0/10` catches below `p_ens = 0.920`.
     - AR Combined Stratified (`p_ens`-sorted within the 25-pair sample, **not** global top-K): Actionable P@5 `80.0%` (strict `60.0%`), P@10 `90.0%` (`70.0%`), P@15 `86.7%` (`60.0%`), P@25 `52.0%` (`36.0%`).
     - **Unseen-pair discovery subset (`8` audited pairs absent from `dataset_v4.1`, `X08`–`X15`, all `p_ens < 0.92`):** **`0/8`** true. Plus `ar-spec-relation-v4.1-winner` was chosen by `val_live` F1. Therefore, **discovery precision on unseen pairs is NOT yet proven** and must be measured on a sealed, blind, double-graded slice.
     - **Stage-3 Coverage Gap:** `scan_whole_memory.py` dropped **67% of eligible pairs (`3,095 / 4,595`)** by capping Stage 3 at `1,500` pairs in descending cosine order (`min_cos = 0.7128`). True Consolidator recall is unknown, and the uncapped `4,595`-pair CPU ONNX FP32 baseline projects to **`~93 min`** (vs `30.45 min` for the capped `1,500` pairs). Stage 0 ran stdlib `difflib` at `1.95 ms/pair` (`42.4s`, `has_rapidfuzz: false`, `0` exact/cosmetic hits).
     - **RH Sweep (`31` live invs, `4` fams):** **`0` proposals emitted at `p_ens >= 0.50`** (`10/10` sampled sub-threshold pairs are distinct; no RH duplicate-recall evidence; the `1` low-cosine pair `cos = 0.6636` was auto-demoted by `cos < 0.68` + `delta_sym = 0.3703`). Missing-family (`N = 4` ungrouped): `3/4` standalone invariants rejected below threshold (`p <= 0.015`), `1` high-confidence borderline (`RH-FAM-01`, `p = 0.9896`).
     - **AR Missing-Family (`N = 15` audited of `122` high-conf `p >= 0.85, margin >= 0.25`):** Strict `TRUE_FAMILY_FIT` P@5 `80.0%` (`4/5`), P@10 `70.0%` (`7/10`), P@15 `66.7%` (`10/15`, `86.7%` incl. `3` borderline; `2` FPs).

---

## 2. Locked Product Contract & Risk Boundaries (Unanimous Architect Consensus)

1. **Consolidator-First Product Role (Proposal-Only, Read-Only on Memory — Opus N8):**
   - System 1's Consolidator is **strictly read-only on memory and proposal-only** (never auto-merges or retires invariants).
   - **Output contract:** Emits a structured JSON + Markdown proposal pack (`schema: ar-consolidator-proposals/v1`, explicitly flagging `known_debt` vs `new_discovery`, `cross_file` vs `same_file`, `p_cal`, `sigma_ens`, `delta_sym`, and diff spans) designed as an input queue for an **AR consolidation master**, where AR's existing **System-2 Consolidator + Reviewer** judge every proposal and perform every write through AR tooling (complementing AR's file-scoped `knowledge_read view="consolidation_proposal"`).
   - **Strict vs Actionable distinction:** Proposals explicitly separate `DUPLICATE_RETIRE` candidates from `SUBSUMPTION_MERGE` candidates so precision is audited and reported on both strict duplicate-only and actionable (`dup + subs`) criteria.
2. **Separate Calibration Objectives Per Product (Opus N7):**
   - **Consolidator (Track A v2):** Controls **False Discovery Rate (FDR) / precision** at the proposal threshold plus a **reviewer-load budget** (proposals per sweep), never $\alpha_{\text{FN}}$.
   - **Curator Fast-Path Gate (Track B):** Controls **False Negative Rate ($\alpha_{\text{FN}}$)** under Asymmetric Risk (missing a real update = data loss; escalating to System 2 = cheap/correctable), with **System 2 still authoring every memory write**.
3. **Locked Chronological Cutoff (`cutoff = efc680322` — Unanimous Q2):**
   - `ar-agents-remember` has **0 commits after `d1c038ea4`** (`127` commits in `efc680322..d1c038ea4`) and `ar-rh-proof-skeleton` has **0 after `23d47f0`**.
   - **Keep `cutoff = efc680322` for all Phase 3 training (`dataset_v5` and Family Router v3).** Do NOT train on literal post-`efc680322` or Track A `@ d1c038ea4` pairs; use Track A's FP patterns ONLY as domain-agnostic templates for pre-cutoff/synthesized hard negatives after rubric reconciliation.
   - Any future cutoff bump requires: (a) a paired AR/RH cutoff SHA with ample post-cutoff leaves, (b) a frozen post-cutoff blind hold-out meeting minimum N, and (c) verified zero overlap in `dev_inspected_registry.json`.

---

## 3. Pre-Phase-3 Sealing & Rubric Reconciliation *(Mandatory Gate Before Any Phase 3 Training)*

Before touching any training script or weights, execute and commit **three mandatory artifacts in Git**:

1. **Pin One Unified Label Rubric & Explicit `dataset_v5` Drop/Flip List (Opus N2 + DeepSeek F5):**
   - Write `protocols/label_rubric_v5.md` settling the exact boundary for `SAME_GUARANTEE_TARGET = 1` vs `DISTINCT_COEXISTS = 0` across all observed failure modes:
     - **Four grouped FP archetypes (`10/12` Track A duplicate FPs):** cross-layer same feature (`3`), different lifecycle phase (`3`), code-vs-docs parity (`2`), and different actor / runtime-vs-static-test (`2`), plus the `2` singleton modes (`packaging_pin_vs_runtime_selector`, `shared_exclusion_vocabulary`).
   - Re-adjudicate every `dataset_v4.1` positive in those archetypes under `label_rubric_v5.md` (explicitly resolving contradictions like `AR-DUP-X01` and `AR-DUP-X06`, which are currently `train label = 1` in `dataset_v4.1` yet graded `FP` in Track A!) and commit an explicit drop/flip list — **including dropping the `9` `V41-XID-*` bug-report-vs-guarantee pairs** (`V41-XID-0003/0004/0005/0006/0008/0010/0011/0013/0015`, bringing real diff-ID positives from `33` to `24`).
   - Any `cleanlab` out-of-fold noise flags are **human/architect-reviewed only — never auto-flipped**.
2. **Seal a Fresh, Blind, Double-Graded Consolidator Audit Slice (Opus N5 + N6):**
   - Before any Phase 3 training, freeze and commit `datasets/holdouts/CONSOLIDATOR-AUDIT-V2-SEALED.json` (with `.sha256` sidecar) drawn from the current `@ d1c038ea4` sweep, strictly excluding the 25 already-inspected Track A v1 pairs:
     - Cross-file ranks `16–50` and same-file ranks `11–50`;
     - A stratified random sample across the full `p_ens >= 0.50` band (for unbiased precision + Clopper-Pearson / cluster-bootstrap CIs);
     - A random sample of **dropped (`cos < 0.7128`) and sub-threshold pairs** (for true **recall** measurement, Opus N3);
     - A random sample of the `107` unaudited high-confidence AR missing-family proposals.
   - **Two-way sealing guard (Opus Round 2 lock requirement):** Enforce **zero `inv_id`-cluster overlap in BOTH directions** between `CONSOLIDATOR-AUDIT-V2-SEALED.json` and `dataset_v5` (all splits, including newly mined pre-cutoff hard negatives) AND the fresh calibration split, verified fail-closed before any training begins.
   - **Grading protocol:** Grade **blind** (no `p_ens`, no rank, no guard flags shown) with **two independent graders**, report **Cohen's $\kappa$**, adjudicate disagreements, and report precision separately for **pairs absent from `dataset_v4.1` (true discovery precision)** vs previously labeled pairs!
3. **Commit `protocols/pre_registration_phase3.md` in Git:**
   - Must lock before any training: exact `dataset_v5` split SHAs, fresh disjoint calibration split (`val_live` is partly spent — state exact positive & negative cluster counts $K_{\text{pos,cal}}, K_{\text{neg,cal}}$ per bucket!), exact model candidates, product-specific calibration objectives (FDR for Consolidator vs achievable $\alpha_{\text{FN}}$ for Track B), OOD thresholds, CPU host & thread count, and acceptance/stop gates.

---

## 4. Phase 3 — Lean Retraining, Uncapped Cascade & Split Calibration

### 4.1 Family Router v3 (Standalone Negatives + Margin-Aware Calibration)
- **Data (`<= efc680322`):** Mine pre-cutoff standalone invariants paired against their top-5 hybrid candidate families (`label = 0`, targeting `40–50%` standalone share), explicitly oversampling *"shared test/subsystem file, orthogonal layering/security guarantee"* negatives (`AR-FAM-03`, `AR-FAM-10`).
- **Models (3-seed ensembles, same split):**
  1. `BAAI/bge-reranker-base` (retrained with standalone negatives),
  2. **`Alibaba-NLP/gte-multilingual-reranker-base`** (306M, Apache 2.0, RoPE, 8k context, INT8-friendly).
- **Calibration & Gating:** Keep family calibration strictly separate from pair calibration. Fit **Platt/Beta calibration** on a fresh disjoint calibration split (`logit_top1` baseline first; `margin = p_top1 - p_top2` added only as a pre-registered ablation verified via nested cluster-CV with collinearity check!) + abstain band (`FAST_JOIN` / `KEEP_STANDALONE` with hidden low-confidence IDs / `ESCALATE_S2`).
- **Reconciled Gates (DeepSeek F6):**
  - **Initial dev gate:** Standalone preservation `>= 75%` and `Existing Fam` recall `>= 90%`.
  - **Promotion exit gate (matching `research/02` §4.1):** Standalone preservation **`>= 15/18 (83.3%)`** and `Existing Fam` recall **`>= 12/13 (92.3%)`** on held-out evaluation.

### 4.2 Spec-Relation v5 (Lean Backbones + Uncapped 2-Stage CPU Cascade + 2-Bucket Calibration)
- **Tier 0 (`NO_OP` deterministic pre-check):** Install `RapidFuzz` and benchmark canonical normalization + `RapidFuzz` + critical-token diff (numbers, negations, identifiers, paths) — `< 0.1 ms/pair` is an **unmeasured target** to be verified empirically against Track A v1's stdlib `difflib` baseline (`1.95 ms/pair`).
- **Lean Backbone Scope (Unanimous Q3 — 1 primary + 1 fallback + 1 conditional):**
  1. **Baseline:** `DeBERTa-v3-large` (ONNX FP32, `~203 ms/pair` CPU, 3-seed ensemble).
  2. **Primary challenger:** **`ModernBERT-large`** (RoPE encoder, 8k context — benchmark both accuracy AND static QDQ / INT8 parity + CPU ms/pair; **`Ettin-encoder-400m`** as single fallback ONLY if `ModernBERT-large` fails INT8 parity or CPU speed).
  3. **Conditional `NO_OP` challenger:** **`Qwen3-Reranker-0.6B` (GGUF `Q8_0`/`Q4_K_M`)** — run **only** if Tier 0 + the `ModernBERT`/`Ettin` hierarchical head still leaves meaningful semantic-paraphrase `NO_OP` errors.
  4. **Deferred:** Stage-2 retriever swap (`GTE-ModernColBERT-v1` / `Qwen3-Embedding`) is deferred to a separate pre-registered leaf so pair-classifier attribution stays clean.
- **2-Bucket Calibration & Proven OOD Guards (Unanimous Q4 + Opus N7):**
  - Start with a **3-parameter shared-slope 2-bucket Platt calibrator** (`a*z + b_same` vs `a*z + b_cross`) fitted at `inv_id`-cluster level on a **fresh disjoint calibration split** (no AR-only path regexes like `docs_vs_code` / `ui_vs_backend` in the base calibrator — keep structural path flags only as a pre-registered, mechanically defined ablation with zero-shot RH check!).
  - **Achievable finite-sample CRC:** Set per-bucket risk level $\alpha$ strictly satisfying $1/(K_{\text{pos,cal}} + 1) \le \alpha$ (requiring $K_{\text{pos,cal}} \ge 49$ independent clusters per bucket for $\alpha = 0.02$; otherwise use achievable $\alpha = 0.05$ or wider abstention band — never degenerate $\alpha$ on 5 cross-file positives!).
  - **Mandatory OOD guards:** Keep **`cos < 0.68` floor**, **3-seed disagreement ($\sigma_{\text{ens}}$)**, and **order-symmetry gap ($\Delta_{\text{sym}}$)** mandatory (proven live on RH's sole OOD pair `INV-4QG397`↔`INV-QDCDJD`).
- **Uncapped 2-Stage CPU Consolidator Cascade (Opus N3 + Riemann Q5 + DeepSeek F7):**
  - **Goal:** **Remove the 1,500-pair Stage-3 cap** so Stage 1 (single fast quantized model) screens **all `4,595+` eligible pairs** (no cosine truncation!) and passes survivors (`p >= thr_screen`, pre-registered) to full 3-model bidirectional Stage 2.
  - **Projection (to be measured, not assumed):** Target **`<= 5–10 min`** full-AR uncapped CPU sweep (vs **`~93 min`** uncapped 3-model FP32 baseline — measured p50/p95 with recorded host CPU & thread count).
  - **Pre-registered Cascade Recall & Specificity Gates:**
    1. Retain **`13/13`** of Track A v1's known catches (explicitly verifying low-cosine catch `AR-DUP-X05` at `cos = 0.7374`),
    2. Measure **true recall** on seeded `val_live` cross-file positives + the blind-audited sample of previously dropped pairs (`cos < 0.7128`),
    3. Preserve **`0` in-distribution FPs on `ar-rh-proof-skeleton`** at proposal threshold,
    4. Judge cross-file discovery precision (**target `>= 60–70%` at operating threshold**, projection only until measured) strictly on the **sealed, blind, double-graded slice** (`CONSOLIDATOR-AUDIT-V2-SEALED.json`) — never on the 25 pairs used to derive archetypes!

---

## 5. Phase 4 Track B — Fresh v2 Blind Warm Batched-Transaction Benchmark *(FROZEN / SUPERSEDED BY PLAN 002 v1 — `D1140`)*

> [!NOTE]
> **Same-Lock Amendment (`2026-12-02`, `D1140`):** Per unanimous 3/3 Council agreement and Developer approval (`D1140`), **Track B (downstream post-draft Curator fast-path) is formally FROZEN and superseded by [`Plan 002 (v1)`](002-plan-v1-diff-to-dossier-curator.md)** so both plans never compete for the same post-cutoff evaluation pool. **Plan 001 v3 Track A (Whole-Memory Consolidator)** remains **Active and independent**, and supplies the locked `T3`/`T4` checkpoints into Plan 002 Phase 2. The original Track B text is preserved below solely for historical traceability.

*Pre-registration rule:* Commit `protocols/pre_registration_track_b_v2.md` (v2 hold-out SHA, v2 item-level zero-overlap registry, prompt-template SHAs, CPU host/threads, and the **`B` vs `A2` stop rule**) in Git **before** launching any run!

1. **Fresh v2 Blind Hold-Out (Explicit AR & RH Scope — Riemann Q5 + DeepSeek F9/F11):**
   - **AR:** Drawn strictly from untouched `efc680322..d1c038ea4` leaves (excluding every `dev_inspected_registry.json` v3 item, every Track A audited pair, and every `dataset_v5` pair — verified at **`item_id` + `statement_sha256` + `inv_id`** level AND `check_leakage_ancestry.py ok: true`).
   - **Multi-update stratum:** Primary slice enforces `<= 1` update per target `inv_id` (preventing `INV-VGNZKV` dominance), PLUS an explicitly labeled **multi-update stratum** (2–3 updates on the same target) if available in untouched `efc680322..d1c038ea4` leaves (otherwise explicitly declare single-update-only scope).
   - **RH:** Because `ar-rh-proof-skeleton` has `0` commits after `23d47f0` (and all 11 RH v1 items are locked in `DEV`), RH serves as a **zero-shot Consolidator specificity/regression suite** until new post-`23d47f0` RH leaves land.
   - **Realistic warm batched format:** 1 warm session per leaf/transaction mixing **real changed items (`UPDATE_EXISTING` + `MINT_NEW`)** with **real unchanged `NO_OP / SKIP_DUPLICATE` haystack items** from the same snapshots.
2. **Three Strictly Symmetric Arms (`telemetry.py` v3 fail-closed: wall time, tool calls, uncached/cached/total tokens, retries, zero missing items):**
   - **`A1_base_s2`:** Raw Base System-2 Curator.
   - **`A2_diff`:** Deterministic `impact(files)` + FTS5 + `RapidFuzz`/`difflib` spans (zero ML).
   - **`B_conformal_s1_gated`:** Live Tier-0 + Conformal S1-Gated System 2 (skips collision search on confident `NO_OP` and confident mints; System 2 still writes every real memory record; low-confidence family IDs hidden).
3. **Pre-Registered Stop Rule (`B` vs `A2_diff` — Opus N9):**
   - The decisive comparison for shipping live Curator ML is **`B_conformal_s1_gated` vs `A2_diff`** (not vs `A1_base_s2`).
   - **Go bar:** Zero regression on changed-item strict Action+Target or family accuracy (paired McNemar + target-clustered CI), near-zero false actions on unchanged haystack items (respecting calibrated $\alpha_{\text{FN}}$), **AND** `>= 25%` net reduction in **both** harness wall time and uncached `input + output` tokens over `A2_diff` *(provisional Architect default — subject to developer confirmation before committing `pre_registration_track_b_v2.md`)*, reported alongside honest E2E Curator savings scaled by Phase 1.2's `10% / 20% / 35%` turn share.
   - **Stop rule:** If `B_conformal_s1_gated` does not clear that bar over `A2_diff`, **stop Track B, ship deterministic `A2_diff` for live curation, and focus System 1 exclusively on the Whole-Memory Consolidator**.

---

## 6. Exit Criteria (Summary)

1. **Immediate Zero-ML Quick Win:** Export the live `dataset_v4.1` known-debt **candidate review queue** (never an auto-merge list; excluding/flagging contradicted `AR-DUP-X01`/`AR-DUP-X06`) for developer review / optional AR consolidation pass.
2. **Track A v2 (Consolidator):** Uncapped 2-stage CPU sweep (`4,595+` pairs) passing `13/13` known-catch retention, measured recall on dropped/seeded pairs, `0` RH in-distribution FPs, and blind double-graded discovery precision (Cohen's $\kappa$ reported) on `CONSOLIDATOR-AUDIT-V2-SEALED.json` within reviewer-load FDR budget.
3. **Track B (Live Curator Fast-Path):** Pass the `B_conformal_s1_gated` vs `A2_diff` stop rule on the fresh v2 blind warm batched hold-out — or cleanly stop and ship `A2_diff`.
