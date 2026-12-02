# System-1 Research Index (`agents-remember-system1`)

> **Purpose:** Literature survey, architecture comparison, calibration math, empirical audits, and local serving playbook grounding [**Plan 001 (v3)**](../tasks/001-plan-v3-fastpath-and-consolidator.md) for our local hardware (**AMD RX 7900 XTX 24 GB / ROCm 6.4** and **x86 CPU ONNX / GGUF**).

---

## Documents in This Folder

| Document | Focus | Primary Plan 001 Mapping |
| :--- | :--- | :--- |
| [**`01-system1-models-and-architectures.md`**](01-system1-models-and-architectures.md) | 2025–2026 dual-process routing & abstention survey; modern RoPE encoders (`ModernBERT`, `Ettin`, `NeoBERT`, `EuroBERT`), neural rerankers (`Qwen3-Reranker`, `mxbai-rerank-v2`, `gte-multilingual-reranker-base`, `jina-reranker-v3`), bi-encoders & late interaction (`GTE-ModernColBERT-v1` / `PyLate`, `Qwen3-Embedding` MRL), small decoders (`Qwen3`, `Gemma 3`, `SmolLM3`); hardware comparison matrix & top-3 falsifiable upgrade candidates. | Phase 3 (Backbone & `NO_OP` / Family Upgrades) & Phase 4 (Track A & B) |
| [**`02-training-calibration-and-tooling.md`**](02-training-calibration-and-tooling.md) | Small-data training (`500–5,000` pairs): positive-aware hard negatives, soft-margin LLM distillation (`MSELoss`/`MarginMSELoss`), counterfactual minimal pairs (`SALAD`), `cleanlab` noise audits, asymmetric loss & hierarchical `p_same` + `p_noop\|same` heads; Platt/Beta calibration + **Conformal Risk Control (CRC)** + 3-seed/symmetry/Mahalanobis OOD gating; DeBERTa-v3 INT8 collapse & 2025–2026 local serving/hybrid-sweep tooling. | Phase 3.1 (Family Calibration), Phase 3.2 (`NO_OP` Separation), Phase 4 Track A & B |
| [**`03-phase1-and-track-a-empirical-findings.md`**](03-phase1-and-track-a-empirical-findings.md) | Verified empirical synthesis of Phase 1 (`505`-event recall ceiling, `186`-launch Curator turn share) and Track A Whole-Memory Consolidator sweep & precision audit (re-surfacing `13/13` previously labeled unconsolidated duplicates, `0/8` on unseen audited pairs, Stage-3 `67%` cap, `10/12` grouped FP archetypes, and missing-family precision) driving Plan 001 (v3). | Plan 001 v3 (Phase 3 & Track A/B refinements) |

---

## Why This Research Matters Now (Grounded in Phase 1 Ceilings)

Phase 1's two zero-LLM empirical audits sharpen exactly where System 1 can—and cannot—add real product value:

- **Historical File-Lookup Ceiling ([`reports/phase1/impact_recall_ceiling.md`](../reports/phase1/impact_recall_ceiling.md)):** Across `505` cross-commit historical target events (`ar-agents-remember` + `ar-rh-proof-skeleton`), full uncapped deterministic `A2` (`impact` + FTS5 top-8) reaches **`100.00%`** recall (`0/505` missed), while uncapped `impact(leaf_files)` alone misses `2.77%` (`14/505`, up to `10.53%` AR post-cutoff) and returns a bloated median of **`114` candidates/leaf** (`p90 = 316`; top-12 truncation misses `65.54%`). *Implication:* System 1's live per-leaf role is **fast triage/reranking and safe `NO_OP` gating** over bloated candidate sets, while its unique recall role is **Track A Whole-Memory Consolidation** (catching cross-file duplicate debt invisible to per-leaf history).
- **Real Curator Turn Share ([`reports/phase1/curator_turn_share.md`](../reports/phase1/curator_turn_share.md)):** Real production Curators run for a median of **`102.2 min`** (`AR 141.7m`, `RH 28.7m`, single-pass `60.3m`), `25.9%` of MCP-window commits touch zero invariants, and strict collision+family rows are `12.8%–15.4%` of history rows (empirically bounded at **`10% / 20% / 35%`** turn share). Hint-only injection (`B1 vs A1`) yields only **`-1.5%` to `-5.1%`** E2E wall savings; meaningful E2E efficiency requires **warm batched fast-path gating** (`FastPath_Strict` cold-start UB `-5.7%` to `-19.8%` wall, to be tested honestly in Track B).

---

## Key Takeaways Mapped to Plan 001

### 1. Phase 3.1 — Fix Family Router Over-Joining (`5/18` Standalone Preservation)
- **Root cause:** `ar-family-router-v2-efc680322` was trained without standalone negatives, and 1-DOF temperature scaling (`T = 1.6318`; `T = 2.054` on legacy `v2`) cannot move the `P = 0.50` decision boundary (`sigma(z/T) >= 0.5 <=> z >= 0`).
- **Actionable fix:** Mine pre-cutoff standalone invariants against top-5 hybrid families (`label = 0`, targeting `40–50%` standalone share), train with `sentence-transformers` v4/v5 (`CrossEncoderTrainer` + optional `MarginMSELoss`), replace temperature scaling with **Platt/Beta calibration** + a **3-way Conformal Risk Control (CRC)** gate (`FAST_JOIN` / `KEEP_STANDALONE` with hidden low-confidence IDs / `ESCALATE_S2`), and benchmark `Alibaba-NLP/gte-multilingual-reranker-base` (306M, Apache 2.0, RoPE encoder) or listwise `Qwen3` scoring against `bge-reranker-base`.

### 2. Phase 3.2 — Separate `SKIP_DUPLICATE` (`NO_OP`) from `UPDATE_EXISTING`
- **Root cause:** Binary `DeBERTa-v3-large` scores unchanged haystack items and real updates alike at `P ≈ 0.95+`; meanwhile low-cosine OOD pairs (`cos < 0.67`) caused both standalone mint FPs in `run009`.
- **Actionable fix:**
  1. **Tier 0 *(unmeasured target `< 0.1 ms` once `RapidFuzz` is installed; Track A v1 ran stdlib `difflib` at `1.95 ms/pair` with `0` exact/cosmetic hits)*:** Canonical normalization + `RapidFuzz` + critical-token diff (numbers, negations, identifiers, paths) to filter exact/cosmetic `NO_OP`s at zero neural cost.
  2. **Tier 1 (Hierarchical Neural Head / Instruction Reranker):** Decompose into `P(same_guarantee)` + conditional `P(noop | same)` (or benchmark instruction-steered `Qwen3-Reranker-0.6B/4B` & constrained `/no_think` logprob scoring on `Qwen3-1.7B` for low-label semantic-delta detection).
  3. **Safety Gate (Asymmetric Risk):** Combine **reachable finite-sample CRC bounds** ($1/(K_{\text{pos,cal}} + 1) \le \alpha_{\text{FN}}$ on a fresh disjoint cluster-exchangeable calibration split; separate FDR control for Consolidator) with **3-seed disagreement ($\sigma_{\text{seed}}$)**, **order-symmetry gap ($\Delta_{\text{sym}}$)**, **cosine-floor guard (`cos < 0.68`)**, and **penultimate `[CLS]` Mahalanobis OOD distance**. System 1 never directly mutates memory; every real update and uncertain/OOD item escalates to System 2.

### 3. Phase 4 Track A — Whole-Memory CPU Consolidator Sweep
- **Why not naive `DeBERTa-v3` INT8:** Disentangled attention activation outliers collapsed dynamic INT8 ONNX (`val_live` F1 `0.7209 → 0.2545`), and weight-only `MatMulNBits` ran slower than PyTorch CPU. Keep **ONNX FP32** (`0.000005` logit parity, `~203 ms/pair`) for current `DeBERTa-v3` baselines, and benchmark quantization-clean RoPE encoders (`ModernBERT-large` / `Ettin-encoder-400m` mixed-precision INT8) or GGUF `Q4_K_M`/`Q8_0` `Qwen3-Reranker-0.6B` via `llama.cpp`.
- **Hybrid 4-stage sweep funnel:** `Stage 0` deterministic hash/`RapidFuzz` $\to$ `Stage 1` SQLite FTS5 (+ `rensa` MinHash at scale) $\to$ `Stage 2` dense/late-interaction retrieval (`numpy` BLAS / `sqlite-vec` today; benchmark **`lightonai/GTE-ModernColBERT-v1` via `PyLate`** and **`Qwen3-Embedding-0.6B` Matryoshka** to beat `bge-large`'s `0.443` hard-pair PR-AUC) $\to$ `Stage 3` 3-seed cross-encoder rerank + CRC ranking.

### 4. Phase 4 Track B — Realistic Warm Batched-Transaction Benchmark
- **Design rule from literature & Phase 1:** Dedicated fine-tuned rerankers beat generic "System One" decision-tuned LLMs by `5–29 nDCG@10` below 9B ([Dinzinger et al., `arXiv:2610.32318`](https://arxiv.org/abs/2610.32318)), so invest in **domain-tuned cross-encoders/rerankers + post-hoc CRC calibration**.
- **Pre-registered comparison:** Commit calibration split SHAs, CRC risk levels $(\alpha_{\text{FN}}, \alpha_{\text{FP}})$, and OOD thresholds in Git before running; evaluate **Base S2** vs **Deterministic `A2 + RapidFuzz/difflib` (zero ML)** vs **Live Conformal S1-Gated S2** on fresh v2 blind warm batched leaves mixing real changes with unchanged haystack items, scaling measured savings honestly by Phase 1.2's Curator turn-share bounds.
