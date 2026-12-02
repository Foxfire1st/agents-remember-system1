# System-1 Training, Calibration, Selective Abstention & Production Tooling (2025–2026)

- **Scope:** Methods, uncertainty/gating math, quantization, and local serving toolkit for `agents-remember-system1`.
- **Target Roadmap:** [Plan 001 (v1) — Phases 3 & 4](../tasks/001-plan-v1-fastpath-and-consolidator.md).
- **Hardware Baseline:** Local training & GPU inference on **AMD RX 7900 XTX (24 GB, ROCm 6.4)**; zero-GPU laptop/CI/Consolidator execution on **x86 CPU (ONNX Runtime / `llama.cpp`)**.

---

## Executive Summary & Repo Grounding

Every method in this report is selected to solve five concrete empirical constraints measured in this repository:

| Measured Constraint in `agents-remember-system1` | Root Cause | Recommended Fix (2025–2026) | Plan 001 Target |
| :--- | :--- | :--- | :--- |
| **Small, LLM-adjudicated dataset** (`dataset_v4.1`: `973` active pairs — `708` train, `101` `val_hist`, `164` hard `val_live`; `745` dual-order LLM-adjudicated, `31` human spot-checked) | High variance on rare cross-file duplicates (`24` clean diff-ID train positives after dropping `9` `V41-XID-*` defect↔guarantee pairs; `33` before drop) and potential label noise in `228` unaudited `hist_transition` rows | **Positive-aware hard-negative mining** + **soft-margin LLM distillation** (`MarginMSE` / `MSE`) + **synthetic counterfactual minimal pairs** + **`cleanlab` OOF noise auditing (human-reviewed, never auto-flipped)** | Phase 3 & 4 |
| **Asymmetric risk on fast-path gating** (missing a real collision = silent duplicate drift / data loss; extra S2 call = cheap & correctable) | Single-scalar temperature scaling gives no finite-sample guarantee on missed-collision rate | **Platt/Beta calibration** + **Conformal Risk Control (CRC)** bounding FNR $\le \alpha$ + **3-seed ensemble spread & order-symmetry abstention** | Phase 3 & 4 Track B |
| **Family router over-joins standalone rules** (`ar-family-router-v2-efc680322`: `5/18` ungrouped preserved at $P \ge 0.50$ vs S2's `8.33–8.67/18` in `run009`) | Trained exclusively on `(grouped_inv, family)` pairs without standalone negatives; 1-DOF temperature scaling (`T = 1.6318` on `-efc680322`; `T = 2.054` on legacy `v2`) cannot shift the ungrouped prior/intercept | Add **standalone negative pairs** `(ungrouped_inv, top_k_fams) -> 0` + **Platt/Beta intercept calibration** + **abstain-to-S2 band** (never auto-join uncertain families) | Phase 3.1 |
| **Low-cosine mint FPs & `NO_OP` conflation** (`AR-HO-LRL-BUDGET-4`/`7` mint FPs at `cos < 0.67`; `DeBERTa-v3` scores both unchanged `NO_OP` and real `UPDATE_EXISTING` near $P \approx 0.95+$) | Low-cosine pairs sit outside the cross-encoder's high-cosine training support (OOD overconfidence); binary head has no semantic-delta objective | **Cosine-floor + Mahalanobis OOD guard** + **`< 0.1 ms` deterministic normalized-diff (`RapidFuzz`/`difflib`) pre-filter** + **decomposed `p_same` + `p_noop|same` heads** | Phase 3.2 |
| **DeBERTa-v3 CPU quantization collapse** (uncalibrated dynamic INT8 dropped `val_live` F1 from `0.7209 -> 0.2545`, `mean_abs_prob_diff 0.2081`; FP32 ONNX holds exact `0.000005` parity at `~203 ms/pair` p50; weight-only `MatMulNBits` in `DM-005` held parity but ran slower than FP32 CPU) | Disentangled relative-position attention amplifies channel activation outliers (`10–100×`); weight-only unpacking adds CPU compute overhead on compute-bound encoders | For **DeBERTa-v3**: stay on **FP32 ONNX** or test **selective QDQ / OpenVINO NNCF INT8**. Longer-term: distill/migrate CPU fast-path to a **quantization-clean backbone** (`ModernBERT`, `bge-reranker-base`, or GGUF `Qwen3-Reranker-0.6B` via `llama.cpp`) | Phase 4 Track A & B |

---

## 1. Training Strategies for Small-Data High-Precision / High-Recall Classifiers (`500–5,000` Examples)

At `n ≈ 700–2,000` training pairs, architecture swaps rarely beat **better boundary data, softer teacher targets, and noise-aware objectives**.

### 1.1 Hard-Negative Mining & Iterative Error-Driven Sampling

Naive top-$k$ bi-encoder hard-negative mining breaks on small semantic-deduplication corpora because the highest-scoring unlabeled neighbors are often **unlabeled true positives (false negatives)** — training on them directly teaches the model to suppress real cross-file duplicates.

- **Positive-Aware Hard-Negative Mining (`NV-Retriever`, Moreira et al., 2024/2025, [`arXiv:2407.15831`](https://arxiv.org/abs/2407.15831)):**
  - Anchor the negative mining threshold relative to each query's known positive score $s_{\text{pos}}$: accept candidate $d^-$ as a hard negative only if $s(q, d^-) \le \gamma \cdot s_{\text{pos}}$ (e.g., $\gamma \in [0.90, 0.95]$) or $s(q, d^-) \le s_{\text{pos}} - m$.
  - On our corpus, combine positive-aware scoring with **dual-order LLM adjudication** for any candidate in the ambiguous band (`bge_cos in [0.72, 0.95]`) so false negatives are promoted to rare cross-ID positives instead of poisoning the negative pool.
- **Error-Driven Sampling for Our Two Failure Boundaries:**
  1. **Cross-file near-duplicates (`shared_files == 0`):** Run `bge-large` ANN retrieval across the *pre-cutoff* snapshot excluding file-overlapping pairs, sample pairs in `cos in [0.70, 0.92]`, adjudicate with dual-order LLM (forward + swapped order, withholding metadata as in `dataset_v4.1`), and inject confirmed positives with `2×` sample weight (`T3_same_id_cap50` pattern in [`src/training/train_spec_relation_v41.py`](../src/training/train_spec_relation_v41.py)).
  2. **Standalone-vs-Family boundary (fixing `5/18` over-joining):** [`src/training/train_family_router_v2.py`](../src/training/train_family_router_v2.py) currently trains pairwise `(inv, fam)` using only invariants that belong to some family, leaving the model blind to the base rate of standalone rules. **Fix:** Mine pre-cutoff **ungrouped invariants** paired against their Top-5 hybrid-retrieved live families as explicit hard negatives (`label = 0`), weighted so the training standalone-vs-grouped ratio reflects real curation traffic (~`40–50%` ungrouped).

### 1.2 LLM-to-System-1 Distillation

When a frontier LLM (System 2) already adjudicates pairs, discarding its confidence and reasoning down to a single hard `{0, 1}` bit wastes most of the supervision signal.

| Distillation Method | Mechanism & Loss | Data Efficiency (`~1k` Pairs) | Best Fit in `agents-remember-system1` |
| :--- | :--- | :---: | :--- |
| **Soft-Probability / Logit Distillation (`MSELoss`)** | Match student logit $z_s(A,B)$ to teacher probability/score $y_t \in [0, 1]$ (or log-odds) via MSE / soft-label BCE (`sentence-transformers` v4+ [`MSELoss`](https://sbert.net/docs/package_reference/cross_encoder/losses.html)) | **High** | Obtain calibrated teacher scores by averaging forward + swapped-order LLM logprobs (or multi-model panel consensus across 3–5 prompts) on `dataset_v4.1` + mined pairs. |
| **Margin Distillation (`MarginMSELoss`)** | On triplets `(q, d+, d-)`, match student score gap $(z_s^+ - z_s^-)$ to teacher margin $(z_t^+ - z_t^-)$ (`sentence-transformers` v4+ `MarginMSELoss`) | **Very High** | Ideal for **Family Router** (ranking `true_fam` above closest competing `wrong_fam` and above a learned `NO_FAMILY` anchor) and Consolidator ranking. |
| **Rationale-Augmented Distillation (*Distilling Step-by-Step*, Hsieh et al., ACL 2023, [`arXiv:2305.02301`](https://arxiv.org/abs/2305.02301))** | Multi-task loss: $\mathcal{L} = \mathcal{L}_{\text{label}} + \lambda \mathcal{L}_{\text{rationale}}$, training a small student to predict both the verdict and a concise rationale | **Very High** (for seq2seq / small decoders) | Works directly if adopting a small causal reranker (`Qwen3-0.6B`/`1.7B`) or T5-base. For pure encoders (`DeBERTa-v3`, `ModernBERT`), distill teacher rationales into **structured auxiliary targets** (e.g., `same_trigger`, `same_enforcement_scope`, `substantive_delta`) instead of free-text generation. |
| **Synthetic Counterfactual Pair Generation (*SALAD*, [`arXiv:2504.12185`](https://arxiv.org/abs/2504.12185))** | Prompt System 2 to perform minimal causal edits on real pre-cutoff invariants, breaking spurious lexical/file shortcuts | **High** (when strictly bounded) | Generate three targeted synthetic classes strictly inside `train`: (1) **same-file, distinct-rule negatives** (keep vocabulary & file paths, alter the invariant guarantee); (2) **cross-file paraphrase positives** (keep guarantee, rephrase completely, strip shared files); (3) **cosmetic `NO_OP` vs substantive `UPDATE` minimal pairs**. |

> **Leakage & Synthetic-Ratio Guardrail:** Keep 100% of synthetic counterfactuals strictly inside `train`, filter every generated pair through [`src/eval/check_leakage_ancestry.py`](../src/eval/check_leakage_ancestry.py) (`cos < 0.98` vs `val_live` and blind hold-outs), and cap synthetic examples at `<= 40%` of training pairs so the student does not overfit to LLM phrasing artifacts.

### 1.3 SetFit vs LoRA vs Full Fine-Tuning (`500–5,000` Examples)

| Approach | Reference / Typical Backbone | Strengths at `~1,000` Examples | Weaknesses for Our Task | Verdict for `agents-remember-system1` |
| :--- | :--- | :--- | :--- | :--- |
| **SetFit** ([Tunstall et al., `arXiv:2209.11055`](https://arxiv.org/abs/2209.11055)) | Bi-encoder (`bge-base`/`large`, `ModernBERT-embed`) + contrastive pairs + linear head | Ultra-fast (`< 3 min`), tiny footprint, strong on single-text intent/topic routing at `50–1,000` labels | **No token-level cross-attention** between Invariant A and Invariant B; struggles when two rules share 85% vocabulary but invert a condition (`cos 0.81` distinct vs `0.88` same) | **Use only** for coarse single-invariant triage (e.g., *"is this standalone vs family-prone?"*); **do not use** to replace the pairwise cross-encoder. |
| **Full Fine-Tuning (Encoders)** | `DeBERTa-v3-large` (435M), `bge-reranker-base` (278M), `ModernBERT-large` (395M) | Full cross-attention over `(A, B)` + diff spans; trains in `2–5 min` on RX 7900 XTX (`bf16`); differential LR (`backbone=8e-6`, `head=5e-5`) prevents overfitting | Prone to seed variance on `n < 1,000` (mitigated by 3-seed ensembles); DeBERTa-v3 resists CPU INT8 | **Primary baseline & strongest accuracy/latency point** for `150M–435M` cross-encoders on RX 7900 XTX. |
| **LoRA / QLoRA (Small Causal Rerankers)** | `Qwen3-Reranker-0.6B` / `1.7B` / `4B` (`r=16, alpha=32` on attention + MLP) | Strong pretrained reasoning & instruction semantics; regularizes small-data FT naturally; exports cleanly to `llama.cpp` GGUF (`Q4_K_M` / `Q8_0`) | Higher inference cost than 150M–280M encoders unless served quantized (`Q4_K_M`) or on GPU | **Top challenger** to benchmark against `DeBERTa-v3-large` (especially for nuanced semantic-delta `NO_OP` vs `UPDATE` decisions). |

### 1.4 Handling Label Noise, Asymmetric Cost & Multi-Task Heads

1. **Auditing Label Noise with Confident Learning (`cleanlab`):**
   - Because `dataset_v4.1` mixes LLM-adjudicated labels (`745`) and unaudited historical revisions (`228`), run **5-fold cluster-grouped out-of-fold (OOF) predictions** and pass `(oof_probs, labels)` to [`cleanlab`](https://github.com/cleanlab/cleanlab) (`find_label_issues`).
   - Instead of auto-dropping flagged rows, route the top-30 highest-issue pairs directly into the existing browser review UI (`datasets/dataset_v4.1/review_controls.html`) for high-leverage human spot-checking. Apply mild label smoothing ($\epsilon = 0.03$) on unaudited strata.
2. **Asymmetric / Focal / Cost-Sensitive Loss:**
   - Under asymmetric risk ($C_{\text{FN}} \gg C_{\text{FP}}$ for missed collisions), standard BCE under-penalizes rare diff-ID misses.
   - **Recommended training loss:** Cost-weighted BCE (`pos_weight` $\in [1.5, 2.5]$) or **Asymmetric Loss (ASL)** ([Ridnik et al., ICCV 2021, `arXiv:2009.14119`](https://arxiv.org/abs/2009.14119)), which uses separate focusing exponents $\gamma_+ = 0$ (never down-weight positives) and $\gamma_- \in [1, 2]$ with optional probability margin $m$ to down-weight easy negatives while preserving full gradient on hard positives (building on Focal Loss, [Lin et al., `arXiv:1708.02002`](https://arxiv.org/abs/1708.02002)).
   - **Critical Calibration Rule:** Any `pos_weight != 1`, ASL, or focal loss **warps raw logits away from true calibrated posteriors**. Always refit a 2-parameter **Platt** or **Beta** calibrator post-hoc on an unweighted validation fold before gating!
3. **Multi-Task Architecture (`SAME_RULE` + `UNCHANGED_NOOP` vs `FAMILY_JOIN`):**
   - **Share a backbone for `SAME_RULE` + `UNCHANGED_NOOP`** (both operate on the exact same `(candidate, existing_inv)` + `build_diff_spans` input!). Use a **hierarchical two-head design** rather than a flat 3-class softmax:
     - **Head 1 (`z_same`):** Binary `P(same_guarantee | A, B)` trained on all pairs. Preserves a clean scalar collision score for conformal gating.
     - **Head 2 (`z_noop`):** Conditional binary `P(unchanged_noop | same_guarantee = 1, A, B)` masked to train **only on positive pairs** (exact/cosmetic paraphrases = `1`, real historical updates = `0`).
     - Joint fast-path probabilities: $P(\text{NO\_OP}) = P(\text{same}) \cdot P(\text{noop}\mid\text{same})$ and $P(\text{UPDATE}) = P(\text{same}) \cdot (1 - P(\text{noop}\mid\text{same}))$.
   - **Keep `FAMILY_JOIN` as a separate model** (`ar-family-router`), because its input schema (`(invariant, family_card + LOO file overlap)`) and candidate pool (`~117` families) differ fundamentally from invariant-pair comparison.

---

## 2. Calibration, Uncertainty & Selective Abstention (The Core of a Safe Fast-Path Gate)

A fast-path gate is only as safe as its **abstention boundary**. Our goal is not maximizing accuracy at $P = 0.50$, but guaranteeing that **when System 1 skips System 2, the missed-collision rate is mathematically bounded**.

### 2.1 Post-Hoc Calibration: Choosing the Right Method for `n = 100–800`

| Method | Parameters (Binary) | Reference | Handles Prior / Intercept Shift? | Small-$n$ (`n ≈ 100–300`) Risk | Recommendation for Our Repo |
| :--- | :---: | :--- | :---: | :---: | :--- |
| **Temperature Scaling** | 1 ($z / T$) | [Guo et al., ICML 2017 (`arXiv:1706.04599`)](https://arxiv.org/abs/1706.04599) | **No** (leaves $P=0.5$ boundary unchanged!) | Very low | Insufficient alone for `ar-family-router-v2` (cannot fix standalone over-joining) or cost-weighted losses. |
| **Platt Scaling (Logistic)** | 2 ($\sigma(a z + b)$) | Platt (1999) | **Yes** ($b$ shifts base rate / cost bias) | Low | **Default choice** for binary `Spec-Relation` and `Family-Router` on `n = 100–500` calibration pairs. |
| **Beta Calibration** | 3 ($a \ln p - b \ln(1-p) + c$) | [Kull et al., AISTATS 2017 (PMLR 54:623–631)](https://proceedings.mlr.press/v54/kull17a.html) | **Yes** + handles asymmetric left/right skew | Low–Moderate | **Best binary upgrade** when score distributions are skewed (e.g., clustered near `0.02` and `0.98` or ensembled probabilities). |
| **Isotonic Regression** | Non-parametric (monotonic step fn) | Zadrozny & Elkan (2002) | **Yes** | **High overfitting** for `n < 1,000` | **Avoid** on `val_hist` (`n = 101`); only consider if `n_cal >= 1,000`. |
| **Dirichlet Calibration** | $K(K+1)$ (matrix + bias on $\ln p$) | [Kull et al., NeurIPS 2019](https://proceedings.neurips.cc/paper/2019/hash/8ca01ea920679a0fe3728441494041b9-Abstract.html) | **Yes** (multi-class) | Moderate (needs ODIR L2 reg) | Use **only** if adopting a flat $K \ge 3$ softmax head; unnecessary for our hierarchical binary heads. |

> **Why Temperature Scaling Failed to Stop Family Over-Joining:** Temperature scaling divides logits by $T > 0$ (`calibration.json` has `T = 1.6318` on `ar-family-router-v2-efc680322`, and `T = 2.054` on the earlier `ar-family-router-v2`). Because $\sigma(z / T) \ge 0.5 \iff z \ge 0$, temperature scaling **never changes a single binary decision at threshold `0.50`**! Fixing standalone over-joining requires both (a) training on standalone negatives and (b) fitting an intercept-bearing calibrator (**Platt** or **Beta**) + abstention thresholds.

### 2.2 Split Conformal Prediction & Conformal Risk Control (CRC)

Even a perfectly calibrated model only matches average probabilities asymptotically; it offers **no finite-sample worst-case bound** on missed collisions. **Conformal Risk Control (CRC)** ([Angelopoulos et al., ICLR 2024, `arXiv:2208.02814`](https://arxiv.org/abs/2208.02814)) and recent **Selective Conformal Risk Control** extensions (**SCRC**, [Xu et al., `arXiv:2512.12844`](https://arxiv.org/abs/2512.12844); **SCoRE**, [Bai & Jin, `arXiv:2603.24704`](https://arxiv.org/abs/2603.24704)) turn our fast-path gate into a **distribution-free finite-sample guarantee**.

#### Exact CRC Formula for Our Fast-Path Collision Gate

Suppose each incoming candidate item $x$ is scored against live memory to produce its max collision probability $\hat{p}_{\max}(x) = \max_{m \in \mathcal{C}(x)} \hat{p}_{\text{same}}(x, m)$. We want to choose a lower fast-mint threshold $\lambda_{\text{low}} \in [0, 1]$ below which System 1 skips System 2's collision search (`FAST_MINT`), while guaranteeing that the **expected False Negative Rate (missed true collision)** on future items is at most $\alpha$ (e.g., $\alpha = 0.02$ or $0.05$).

1. **Cluster-Exchangeable Calibration Set:** Take $n$ independent **positive (true-update) clusters** $\{(x_i, y_i=1)\}_{i=1}^n$ held out from model training (1 representative or cluster-averaged loss per `inv_id` connected component, matching our cluster-bootstrap rule!).
2. **Monotone Bounded Loss:** Define the missed-collision loss for threshold $\lambda$:
   $$L_i(\lambda) = \mathbb{1}\!\left\{\hat{p}_{\max}(x_i) < \lambda\right\} \in [0, 1] \quad (B = 1)$$
   As $\lambda$ decreases, $L_i(\lambda)$ is **monotonically non-increasing** (stricter lower threshold $\implies$ fewer items skipped $\implies$ fewer missed collisions).
3. **Conformal Risk Control Selection Rule:** Compute empirical calibration miss rate $\hat{R}_n(\lambda) = \frac{1}{n} \sum_{i=1}^n L_i(\lambda)$ and select:
   $$\hat{\lambda}_{\text{low}} = \sup \left\{ \lambda \in [0, 1] \;:\; \frac{n}{n+1}\,\hat{R}_n(\lambda) + \frac{1}{n+1} \le \alpha \right\}$$
4. **Finite-Sample Guarantee:** Under exchangeability between calibration clusters and test items,
   $$\mathbb{E}\!\left[\mathbb{1}\{\hat{p}_{\max}(x_{\text{test}}) < \hat{\lambda}_{\text{low}} \mid y_{\text{test}} = 1\}\right] \le \alpha$$
   with **zero distributional assumptions** on `DeBERTa-v3` or `Qwen3`.

#### Practical Sample-Size Arithmetic & Caveats (Crucial for `dataset_v4.1`!)

Look at the $\frac{1}{n+1}$ finite-sample safety term:
- For $\alpha = 0.05$ (`<= 5%` collision miss rate), even with **zero** calibration errors ($\hat{R}_n = 0$), you need $n \ge \frac{1}{\alpha} - 1 = \mathbf{19}$ independent positive clusters just for a non-trivial threshold; to tolerate 1–2 calibration outliers without collapsing $\hat{\lambda}_{\text{low}} \to 0$, you need **$n \ge 60\text{–}100$ positive clusters**.
- For $\alpha = 0.02$ (`<= 2%` miss rate), you need **$n \ge 49$** positive clusters just to get off zero, and ideally **$n \ge 100\text{–}150$**.
- **Symmetric upper threshold $\hat{\lambda}_{\text{high}}$ (for `FAST_NOOP` / `FAST_UPDATE`):** Apply the exact same CRC rule over $n_0$ held-out **negative (true-mint / distinct-rule)** clusters with loss $L_j^{\text{FP}}(\lambda_{\text{high}}) = \mathbb{1}\{\hat{p}_{\max}(x_j) \ge \lambda_{\text{high}}\}$ to bound false fast-path merges at $\le \alpha_{\text{FP}}$!
- **Tooling:** Implement directly in ~15 lines of NumPy (exact formula above) or via **[MAPIE v1+](https://github.com/scikit-learn-contrib/MAPIE)** (`scikit-learn-contrib/MAPIE`, rewritten in 2025 with modular split/cross-conformal estimators and Conformal Risk Control / Learn-Then-Test controllers).
- **Exchangeability Caveat:** Conformal guarantees assume test items come from the same distribution as calibration clusters. Moving from `ar-agents-remember` to an unseen repo (`ar-rh-proof-skeleton`) introduces **covariate shift**, which weakens the guarantee unless combined with **OOD detection** (below) or **online recalibration** after the first ~50 curated items on a new repo.

### 2.3 Ensemble Disagreement, MC Dropout & OOD Detection (Solving `cos < 0.67` Mint FPs)

In `run009` (`DECISION_LOG.md`), both standalone System-1 mint false positives (`AR-HO-LRL-BUDGET-4` and `AR-HO-LRL-BUDGET-7`) occurred at **`bge_cos < 0.67`** (and were caught `3/3` by System 2). Why? Because `dataset_v4.1` focuses on hard high-cosine pairs (`cos >= 0.75`) and historical revisions — so pairs with `cos < 0.67` lie **out-of-distribution (OOD)** for the cross-encoder, where discriminative transformers extrapolate unpredictably and emit high-confidence false logits.

Three complementary defenses close this hole:

1. **Three-Seed Deep Ensemble Disagreement + Order-Symmetry Gap (Already Nearly Free!):**
   - [Lakshminarayanan et al. (NeurIPS 2017, `arXiv:1612.01474`)](https://arxiv.org/abs/1612.01474) established that small deep ensembles (`M = 3–5` random seeds) outperform MC Dropout on both calibration and OOD detection.
   - We **already train 3 seeds (`[42, 137, 2026]`)** in `train_spec_relation_v41.py` and run **bidirectional order averaging** (`f(A,B)` and `f(B,A)`) in `curator_preflight_v41.py`!
   - Compute two zero-extra-architecture uncertainty signals per pair:
     - **Epistemic seed spread:** $\sigma_{\text{seed}} = \text{std}\!\left(\hat{p}^{(42)}, \hat{p}^{(137)}, \hat{p}^{(2026)}\right)$
     - **Order-asymmetry gap:** $\Delta_{\text{sym}} = \left|\hat{p}(A, B) - \hat{p}(B, A)\right|$
   - **Rule:** If $\sigma_{\text{seed}} > \tau_{\text{seed}}$ (e.g., `0.12`) **or** $\Delta_{\text{sym}} > \tau_{\text{sym}}$ (e.g., `0.15`), force `ESCALATE_S2` regardless of mean $\bar{p}$. (MC Dropout requires `10–20` forward passes and yields weaker epistemic variance than 3 independently initialized seeds; skip MC Dropout.)
2. **Cosine-Floor + Structural Evidence Gate (Direct Fix for `cos < 0.67` Mint FPs):**
   - A pair with `bge_cos < 0.68`, `shared_files == 0`, and low lexical token overlap (`RapidFuzz` token-set ratio `< 45`) is **outside the cross-encoder's reliable operating envelope**.
   - **Rule:** Never allow `FAST_UPDATE` / `FAST_NOOP` below the cosine floor without explicit file-anchor or lexical overlap; if the cross-encoder still fires high ($\bar{p} \ge \hat{\lambda}_{\text{low}}$) below the floor, **abstain to System 2** instead of letting System 1 hallucinate a collision!
3. **Mahalanobis Distance OOD Score on Penultimate Embeddings ([Podolskiy et al., AAAI 2021, `arXiv:2101.03778`](https://arxiv.org/abs/2101.03778)):**
   - Fit class-conditional Gaussian mean $\mu_c$ and tied shrunk covariance $\Sigma$ (Ledoit–Wolf shrinkage in `scikit-learn`) over the cross-encoder's `[CLS]` representation $h(A,B)$ on training pairs.
   - At inference, compute $d_M(h) = \min_{c \in \{0,1\}} \sqrt{(h - \mu_c)^T \Sigma^{-1} (h - \mu_c)}$ with **zero extra neural forward passes** (`< 0.05 ms`).
   - Flag pairs exceeding the 95th–99th percentile of in-distribution calibration $d_M$ as OOD $\implies$ route to `ESCALATE_S2`.

---

## 3. Production Tooling, Quantization & Local Serving (2025–2026)

### 3.1 Why Dynamic INT8 Breaks DeBERTa-v3 — and Practical Fixes

Our benchmark in [`reports/benchmarks/v41_cpu_onnx_benchmark.json`](../reports/benchmarks/v41_cpu_onnx_benchmark.json) reproduced a well-known DeBERTa-v3 failure mode: uncalibrated ONNX dynamic INT8 collapsed single-order `val_live` F1 from **`0.7209` to `0.2545`** (`mean_abs_prob_diff = 0.2081`, `max_abs_prob_diff = 0.7469`). Meanwhile, our earlier `DM-005` weight-only 8-bit `MatMulNBits` export ([`reports/benchmarks/cpu_onnx_benchmark_report.md`](../reports/benchmarks/cpu_onnx_benchmark_report.md)) kept exact parity (`0.0%` drift on `val_live_57`) **but ran slower than PyTorch FP32 on CPU** (`4.51 s/query` vs `3.22 s/query`).

**Why both happened:**
1. **Disentangled attention & activation outliers:** DeBERTa-v3 computes three separate attention interaction paths ($Q_c K_c^T$, $Q_c K_r^T$, $Q_r K_c^T$) whose intermediate hidden states exhibit `10–100×` outlier channels. Naive global dynamic INT8 (`DynamicQuantizeLinear` + `MatMulInteger`) stretches the 8-bit linear grid to cover those spikes, crushing normal activations into a handful of quantized bins and corrupting softmax routing.
2. **Why weight-only `MatMulNBits` didn't speed up CPU encoders:** Weight-only INT4/INT8 quantization accelerates **memory-bandwidth-bound** autoregressive LLM decoding (1 token/step). Bidirectional cross-encoders processing 200–448 tokens at once are **compute-bound** on CPU: `MatMulNBits` saves disk/RAM (`2.1×` smaller), but dequantizing weights on-the-fly during GEMM adds overhead unless the CPU executes true W8A8 AVX-512 VNNI / AMX integer matmuls.
3. **Why SmoothQuant & AWQ aren't drop-in fixes for DeBERTa-v3:** [SmoothQuant (`arXiv:2211.10438`)](https://arxiv.org/abs/2211.10438) migrates activation outliers into weights via per-channel diagonal scaling for decoder LLMs, and [AWQ (`arXiv:2306.00978`)](https://arxiv.org/abs/2306.00978) protects ~1% salient weights for W4A16 LLM decode. Neither preserves DeBERTa-v3's relative-position disentangled attention cleanly out of the box without custom graph surgery.

**Ranked Quantization & CPU Acceleration Ladder:**

| Option | Effort | Parity Risk on DeBERTa-v3 | Expected CPU Speedup vs FP32 | Verdict |
| :--- | :---: | :---: | :---: | :--- |
| **1. Keep ONNX FP32 (Current Baseline)** | Zero | **Exact** (`0.000005` max logit diff) | `1.0×` (`~203 ms/pair` p50 on 8 threads) | **Ship now** for Track A Consolidator & Track B blind eval; never ship broken dynamic INT8. |
| **2. Selective Dynamic INT8 (`reduce_range=True` + node exclusion)** | Low | Medium (must re-verify on `val_live`!) | `1.3–1.8×` | Worth a 1-hour test via [`optimum-onnx`](https://github.com/huggingface/optimum-onnx) excluding `/classifier`, `/pooler`, and disentangled-attention `MatMul` nodes. |
| **3. Static QDQ INT8 with Domain Calibration (`optimum-onnx`) or OpenVINO NNCF** | Medium | Low–Medium | `1.8–2.5×` (best on Intel AVX-512 / AMX via [OpenVINO NNCF](https://github.com/openvinotoolkit/nncf)) | Use `100–500` domain pairs (`train` stratified sample) with `Entropy` / `Percentile` calibration; benchmark strictly against `val_live` F1 and ECE (`mean_abs_prob_diff < 0.01`). |
| **4. Distill / Migrate to a Quantization-Clean Backbone (Recommended Medium-Term)** | Medium | **Very Low** | **`3–6×`** | Notice `bge-reranker-base` (`ar-family-router-v2`) already compressed cleanly to `282 MB` INT8! Standard RoPE/BERT encoders (`ModernBERT-base/large`, `bge-reranker-v2-m3`) and GGUF causal rerankers (`Qwen3-Reranker-0.6B`) quantize without disentangled-attention collapse. |
| **5. `llama.cpp` GGUF for Small Causal Rerankers (`Qwen3-Reranker-0.6B`)** | Low | Very Low at `Q4_K_M` / `Q8_0` | Fast CPU + ROCm GPU | Serve via `llama-server -m Qwen3-Reranker-0.6B-Q8_0.gguf --reranking --pooling rank --embedding` on `/v1/rerank`. **Pitfall:** verify the GGUF retains `cls.output.weight` (broken conversions return `~4.5e-23`) and avoid `Q2_K` (~28% drop on 0.6B). |

### 3.2 Modern Training, Reranking & Local Serving Ecosystem (2025–2026)

| Layer | Tool / Library | 2025–2026 Status & Key Capability | Fit for `agents-remember-system1` (ROCm 6.4 + CPU) |
| :--- | :--- | :--- | :--- |
| **Training & Distillation** | [`sentence-transformers`](https://github.com/UKPLab/sentence-transformers) **v4 / v5** | v4 (Mar 2025) overhauled `CrossEncoderTrainer` with native `bf16`, `MSELoss`, `MarginMSELoss`, `ListNet`/`LambdaLoss`, and ModernBERT support; v5 (Jul 2025) added Sparse Encoders (SPLADE) & Router modules | **Adopt immediately** for training/distilling cross-encoders (`Spec-Relation` & `Family-Router`) with `MarginMSELoss` / `MSELoss` on RX 7900 XTX. |
| **Late-Interaction (ColBERT)** | [`PyLate`](https://github.com/lightonai/pylate) (LightOn) | Built on `sentence-transformers`; fine-tuning + MaxSim retrieval + Rust `pylate-rs` engine | **Strong candidate** for whole-memory Consolidator retrieval if `bge-large` bi-encoder misses nuanced cross-file duplicates. |
| **Unified Reranker API** | [`AnswerDotAI/rerankers`](https://github.com/AnswerDotAI/rerankers) | Lightweight unified wrapper over cross-encoders, ColBERT, FlashRank, RankLLM, and API rerankers | Useful for rapid A/B benchmarking of candidate backbones in our eval harness. |
| **Zero-PyTorch CPU Inference** | [`onnxruntime`](https://onnxruntime.ai/) + [`optimum-onnx`](https://github.com/huggingface/optimum-onnx) | Industry standard portable CPU/x86/ARM runtime; `optimum-onnx` split out as dedicated HF export/quantization package | **Core CPU runtime** for zero-PyTorch deployment inside `agents-remember`. |
| **Lightweight CPU Embeddings / Rerank** | [`FastEmbed`](https://github.com/qdrant/fastembed) (Qdrant) & [`FlashRank`](https://github.com/PrithivirajDamodaran/FlashRank) | Zero-PyTorch ONNX wrappers for dense/sparse embeddings (`FastEmbed`) and tiny CPU cross-encoders (`FlashRank`) | `FastEmbed` is an ideal drop-in replacement for PyTorch `SentenceTransformer` on CPU-only machines. |
| **GGUF Local Rerank Serving** | [`llama.cpp`](https://github.com/ggml-org/llama.cpp) (`llama-server`) | Native `--reranking --pooling rank` + `/v1/rerank` OpenAI/Jina-compatible API; supports CPU + Vulkan/ROCm | **Best local server** if adopting `Qwen3-Reranker-0.6B` (`Q4_K_M` ~370 MB or `Q8_0` ~600 MB). |
| **High-Throughput GPU Serving** | [`vLLM`](https://docs.vllm.ai/) (`--task score`) | Native `/score` & `/v1/rerank` for cross-encoders + ROCm 6.x backend (MI300X first-class; RDNA3 RX 7900 XTX requires community/custom ROCm build check) | **Overkill** for single-workstation curation today — direct PyTorch `bf16` already runs at `0.139–0.27 s/item` on RX 7900 XTX with zero daemon overhead; consider `vLLM` only for shared multi-agent team servers. |
| **Local LLM Daemon** | [`Ollama`](https://github.com/ollama/ollama) | **Still lacks native `/v1/rerank` support** (GitHub issue `#3368` open through 2025–2026) | **Do not use** for System-1 cross-encoder serving. |
| **Calibration & Data Hygiene** | [`MAPIE` v1+](https://github.com/scikit-learn-contrib/MAPIE) & [`cleanlab`](https://github.com/cleanlab/cleanlab) | MAPIE v1+ (2025–2026) adds modular split/cross conformal & CRC/LTT controllers; `cleanlab` detects OOF label errors | **Adopt both** in Phase 3 for conformal threshold fitting and `dataset_v4.1` noise auditing. |

### 3.3 Deterministic Pre-Filters & Hybrid Pipelines for Whole-Memory Consolidator Sweeps

Running a cross-encoder over all $\binom{N}{2}$ pairs in a `1,500`-invariant repository requires **`1.12M` pairs** (`~63 hours` on CPU FP32 at `203 ms/pair`). A four-stage hybrid funnel collapses that to **`~10–15 minutes` on CPU** (or **`< 30 seconds` on RX 7900 XTX**) with near-zero recall loss:

```mermaid
flowchart LR
    M["Live Memory Corpus<br/>(N ≈ 1,500–20,000 invariants)"] --> S0["Stage 0: <0.1 ms Deterministic<br/>Canonical hash + RapidFuzz<br/>+ difflib token delta"]
    S0 -->|"Exact / cosmetic match<br/>(0 semantic token delta)"| NOOP["FAST_NOOP / Exact Dup<br/>(0 neural cost)"]
    S0 -->|"Non-trivial diff"| S1["Stage 1: <5 ms Lexical & Sketch<br/>SQLite FTS5 + MinHash/SimHash<br/>(rensa / datasketch)"]
    S0 -->|"Non-trivial diff"| S2["Stage 2: <10 ms Dense ANN<br/>bge-large / FastEmbed<br/>(numpy BLAS / sqlite-vec / USearch)"]
    S1 --> U["Union Top-K Candidates<br/>(K = 10–20/item; OOD cos floor)"]
    S2 --> U
    U --> S3["Stage 3: Neural Rerank + CRC Gate<br/>3-Seed Cross-Encoder + OOD Check<br/>(CPU ONNX FP32 or GPU bf16)"]
    S3 -->|"High confidence dup / family"| CON["Consolidator Proposals<br/>or Fast-Path Skip"]
    S3 -->|"Uncertain / OOD / Disagreement"| S2LLM["Escalate to System 2<br/>(LLM Curator)"]
```

#### Stage-by-Stage Component Choices

1. **Stage 0 — Deterministic Pre-Filter (`< 0.1 ms/pair`):**
   - Normalize statement text (lowercase, strip invariant IDs like `INV-XXXXXX`, collapse whitespace/punctuation, canonicalize inline backticks).
   - Compute exact SHA-256 hash + **[RapidFuzz](https://github.com/rapidfuzz/RapidFuzz)** (MIT, C++/SIMD, `10–50×` faster than `difflib`) `fuzz.ratio` / `fuzz.token_set_ratio` + normalized word-diff count.
   - Immediately catches exact unchanged haystack items (`SKIP_DUPLICATE` / `NO_OP`) and near-verbatim copy-pastes (`ratio >= 98` with zero numeric/negation/identifier token changes) **before invoking any neural model**.
2. **Stage 1 — Fast Lexical / Sketch Blocking (`< 5 ms/query`):**
   - Keep our existing **SQLite FTS5** (`0.27 ms/query`, already built) for exact identifier/symbol/code-token recall.
   - For large multi-repo Consolidator sweeps (`N > 10,000`), add **MinHash LSH** via **[`rensa`](https://github.com/beowolx/rensa)** (Rust-backed Python MinHash using `FxHash`, drop-in fast alternative to pure-Python [`datasketch`](https://github.com/ekzhu/datasketch)) or 64-bit **SimHash** on word 3-grams to catch near-duplicate boilerplate in $O(N)$ time.
3. **Stage 2 — Dense Vector Search (`sqlite-vec` vs `USearch` vs `FAISS`):**

| Library | Best Scale | Persistence & Metadata | Dependencies | Recommendation for `agents-remember` |
| :--- | :--- | :--- | :--- | :--- |
| **Brute-force `numpy` BLAS** | `< 25k` vectors (`6 MB` for `1.5k × 1024`) | Flat `.npy` / SQLite BLOB | `numpy` only | **Default today** — exact cosine search in `< 2 ms`, zero ANN recall loss! |
| **[`sqlite-vec`](https://github.com/asg017/sqlite-vec)** | `1k – 100k` vectors | **Native single-file SQLite** (joins directly with FTS5 + invariant metadata) | Tiny C extension | **Best product integration choice** when embedding System 1 inside `agents-remember`'s existing SQLite store. |
| **[`USearch`](https://github.com/unum-cloud/USearch)** | `50k – 10M` vectors | Compact single-file `mmap` HNSW (AVX-512 / NEON SIMD) | Lightweight C++17 wheel | **Best scale-up path** if consolidating across dozens of repos (`> 50k` invariants). |
| **[`FAISS`](https://github.com/facebookresearch/faiss)** | `1M+` vectors / GPU RAM | Manual index + external metadata store | Heavy C++/OpenMP build | **Overkill** for our memory-repo scale (`~1.5k` invariants). |

---

## 4. Actionable Playbook for `agents-remember-system1` (Plan 001 Phases 3 & 4)

### 4.1 Phase 3.1 — Fix Family Router Over-Joining (`5/18` Standalone Preservation)

1. **Data Expansion (strictly pre-cutoff `<= efc680322`):**
   - Extract all standalone (ungrouped) invariants from the pre-cutoff memory snapshot.
   - For each standalone invariant, retrieve Top-5 candidate live families using the existing hybrid retriever (`bge-large` + shared files + lexical overlap) and add `(standalone_inv, fam, label=0)` pairs so standalone invariants represent `~40–50%` of training items.
2. **Training & Calibration Recipe (`train_family_router_v3.py`):**
   - Train 3 seeds (`[42, 137, 2026]`) of `bge-reranker-base` (or `ModernBERT-base` challenger) using `sentence-transformers` v4/v5 `CrossEncoderTrainer` (`bf16` on RX 7900 XTX) with `BinaryCrossEntropy` + optional `MarginMSELoss` from LLM teacher margins.
   - Replace 1-DOF temperature scaling with **Platt scaling** (or **Beta calibration**) fitted on `val_unseen` **including held-out standalone invariants**.
3. **Three-Way Conformal Family Gate (Enforcing `AGENTS.md` Rule 10):**
   - Fit $\hat{\lambda}_{\text{fam,high}}$ via CRC on held-out standalone invariants bounding false auto-join rate $\le \alpha_{\text{join}}$ (e.g., `0.05`), and $\hat{\lambda}_{\text{fam,low}}$ on held-out grouped invariants bounding missed-family rate $\le \alpha_{\text{miss}}$ (e.g., `0.05`):
     - $p_{\text{fam}} \ge \hat{\lambda}_{\text{fam,high}}$ and $\sigma_{\text{seed}} \le 0.10$ $\implies$ **Suggest / Fast-Join Family**
     - $p_{\text{fam}} < \hat{\lambda}_{\text{fam,low}}$ $\implies$ **Keep Standalone (hide low-confidence family IDs!)**
     - $\hat{\lambda}_{\text{fam,low}} \le p_{\text{fam}} < \hat{\lambda}_{\text{fam,high}}$ or high disagreement $\implies$ **Escalate to System 2**
   - **Falsifiable Exit Check:** On pre-registered validation (including standalone items), preserve **`>= 15/18` (`>= 83%`)** ungrouped rules while maintaining **`>= 12/13` (`>= 92%`)** existing-family recall.

### 4.2 Phase 3.2 — Separate `SKIP_DUPLICATE` (`NO_OP`) from `UPDATE_EXISTING`

1. **Tier 0 Deterministic Gate (`< 0.1 ms`):**
   - Normalize `(candidate, existing)` and compute `RapidFuzz` token ratio + critical-token diff (numbers, negations like `not`/`never`/`must`, identifiers, filenames, thresholds).
   - If canonical text is identical **or** (`ratio >= 98` and zero critical-token diff) $\implies$ emit **`FAST_NOOP`** immediately without neural scoring.
2. **Tier 1 Hierarchical Neural Head (`p_same`, `p_noop | same`):**
   - Build a clean `NO_OP` training slice strictly pre-cutoff: real unchanged haystack invariants (`noop = 1`) + synthetic cosmetic paraphrases (`noop = 1`, capped `<= 40%`) vs real historical rule revisions (`noop = 0`).
   - Fine-tune the 3-seed cross-encoder with Head 1 (`z_same`, cost-weighted BCE / ASL $\gamma_+ = 0, \gamma_- = 1$) + Head 2 (`z_noop`, masked BCE on positives only), followed by post-hoc **Platt/Beta calibration** per head.
   - Any pair with high `p_same` but uncertain `p_noop | same` routes to **System 2** (`UPDATE_EXISTING` verification) — never silently drops a real update!

### 4.3 Phase 3.3 — Exact Conformal Fast-Path Gating Formula (Drop-In Pseudocode)

Before running Plan 001 Phase 4 Track B, **commit the exact calibration split SHA, target risk levels $(\alpha_{\text{FN}}, \alpha_{\text{FP}})$, and OOD thresholds in Git** (Plan 001 Phase 2.3):

```python
def conformal_fastpath_gate(
    candidate,
    top_k_candidates,        # retrieved via hybrid (bge-large + impact(files) + FTS5)
    ensemble_models,         # 3 pre-registered seeds [42, 137, 2026], Platt/Beta calibrated
    crc_params,              # {lam_low, lam_high, lam_noop, cos_floor=0.68, tau_seed=0.12, tau_sym=0.15, d_maha_max}
):
    # 1. Stage 0: <0.1 ms deterministic exact / cosmetic NO_OP check
    for m in top_k_candidates:
        if is_deterministic_noop(candidate.text, m.text):
            return Decision("FAST_NOOP", target=m.id, reason="deterministic_exact_or_cosmetic")

    # 2. Stage 3: Score top-K with 3-seed ensemble + bidirectional symmetry + Mahalanobis OOD
    scored = []
    for m in top_k_candidates:
        p_fwd = [cal_prob(mod, candidate.text, m.text) for mod in ensemble_models]
        p_rev = [cal_prob(mod, m.text, candidate.text) for mod in ensemble_models]
        p_seeds = [0.5 * (a + b) for a, b in zip(p_fwd, p_rev)]
        p_bar = float(np.mean(p_seeds))
        sigma_seed = float(np.std(p_seeds))
        delta_sym = float(abs(np.mean(p_fwd) - np.mean(p_rev)))
        d_maha = mahalanobis_cls_distance(ensemble_models[0], candidate.text, m.text)
        ood_low_cos = (m.bge_cos < crc_params["cos_floor"]) and (m.shared_files == 0) and (m.lex_ratio < 45)
        scored.append((m, p_bar, sigma_seed, delta_sym, d_maha, ood_low_cos))

    best = max(scored, key=lambda x: x[1])
    m, p_bar, sigma_seed, delta_sym, d_maha, ood_low_cos = best

    # 3. Epistemic / OOD Safety Abstention (prevents cos < 0.67 mint FPs!)
    if sigma_seed > crc_params["tau_seed"] or delta_sym > crc_params["tau_sym"] or d_maha > crc_params["d_maha_max"]:
        return Decision("ESCALATE_S2", target=m.id, reason="uncertainty_or_ood_abstain")

    # 4. Lower Conformal Gate: Confident Novel Rule (bounded missed-collision FNR <= alpha_FN)
    if p_bar < crc_params["lam_low"]:
        # Still never bypass S2 authoring — only skips collision search!
        return Decision("FAST_MINT_SKIP_SEARCH", target=None, reason="below_crc_fnr_bound")

    # 5. Low-Cosine OOD Floor Guard: never auto-update/auto-noop below cosine floor without file/lexical proof
    if ood_low_cos:
        return Decision("ESCALATE_S2", target=m.id, reason="low_cos_ood_guard")

    # 6. Upper Conformal Gate: Confident Collision -> Separate FAST_NOOP vs S2 UPDATE
    if p_bar >= crc_params["lam_high"]:
        p_noop = calibrated_noop_prob(ensemble_models, candidate.text, m.text)
        if p_noop >= crc_params["lam_noop"]:
            return Decision("FAST_NOOP", target=m.id, reason="neural_paraphrase_noop")
        # Real updates ALWAYS go to System 2 to author the memory edit (zero silent corruption!)
        return Decision("ESCALATE_S2_UPDATE", target=m.id, reason="confident_update_s2_authors")

    # 7. Middle Conformal Band [lam_low, lam_high): Uncertain -> Escalate to System 2
    return Decision("ESCALATE_S2", target=m.id, reason="conformal_ambiguous_band")
```

> **Operating Settings for Phase 4 Track B (v2 Blind Batched Benchmark):**
> - Start with **`alpha_FN = 0.02`** (targeting $\le 2\%$ missed-collision risk on positive calibration clusters) and **`alpha_FP = 0.02`** (for `FAST_NOOP` / `lam_high`).
> - Fit `lam_low` and `lam_high` strictly via **cluster-grouped OOF / `val_hist`** (never touching the fresh v2 blind hold-out!).
> - Remember Plan 001's core invariant: **System 1 NEVER directly mutates memory.** `FAST_NOOP` skips an unchanged haystack item; `FAST_MINT_SKIP_SEARCH` skips S2's collision-lookup tool calls while S2 still writes and anchors the new invariant; every real `UPDATE_EXISTING` and every uncertain/OOD case goes to System 2.

### 4.4 Phase 4 Execution Toolkit Summary

- **Track A (Whole-Memory CPU Consolidator):** `FastEmbed` (or cached `bge-large` embeddings) + `numpy` BLAS / `sqlite-vec` + `RapidFuzz` + SQLite FTS5 $\to$ Top-15 cross-file pairs per invariant $\to$ **ONNX FP32** 3-seed `DeBERTa-v3-large` (exact parity; zero dynamic INT8!) or quantized `ModernBERT` / `Qwen3-Reranker-0.6B` (`llama.cpp` `Q8_0`) once benchmarked. Output top-50 cross-file duplicate proposals and top-50 missing-family proposals ranked by conformal confidence for human/strong-LLM precision audit.
- **Track B (Fresh v2 Blind Batched Fast-Path Eval):** Commit pre-registration + conformal thresholds in Git first; run 3 repeats with mandatory fail-closed `telemetry.py` v3 comparing **Base S2** vs **Deterministic `A2 + RapidFuzz/difflib` (zero ML)** vs **Live Conformal S1-Gated S2** on mixed changed + unchanged leaves, scaling harness savings by Phase 1.2's real Curator decision-turn share.

---

## References

1. **Conformal Risk Control (CRC):** Angelopoulos, A. N., Bates, S., Fisch, A., Lei, L., & Schuster, T. (ICLR 2024). *Conformal Risk Control*. [`arXiv:2208.02814`](https://arxiv.org/abs/2208.02814)
2. **Selective Conformal Risk Control (SCRC):** Xu et al. (2025). *Selective Conformal Risk Control*. [`arXiv:2512.12844`](https://arxiv.org/abs/2512.12844)
3. **Conformal Selective Prediction with General Risk Control (SCoRE):** Bai, T., & Jin, Y. (2026). *Conformal Selective Prediction with General Risk Control*. [`arXiv:2603.24704`](https://arxiv.org/abs/2603.24704)
4. **MAPIE v1+ (Conformal Prediction & Risk Control in Python):** scikit-learn-contrib. [`github.com/scikit-learn-contrib/MAPIE`](https://github.com/scikit-learn-contrib/MAPIE)
5. **Temperature Scaling:** Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (ICML 2017). *On Calibration of Modern Neural Networks*. [`arXiv:1706.04599`](https://arxiv.org/abs/1706.04599)
6. **Beta Calibration:** Kull, M., Silva Filho, T. M., & Flach, P. (AISTATS 2017). *Beta calibration: a well-founded and easily implemented improvement on logistic calibration for binary classifiers*. [PMLR 54:623–631](https://proceedings.mlr.press/v54/kull17a.html)
7. **Dirichlet Calibration:** Kull, M., Perello-Nieto, M., Kängsepp, M., Silva Filho, T., Song, H., & Flach, P. (NeurIPS 2019). *Beyond temperature scaling: Obtaining well-calibrated multiclass probabilities with Dirichlet calibration*. [NeurIPS 2019](https://proceedings.neurips.cc/paper/2019/hash/8ca01ea920679a0fe3728441494041b9-Abstract.html)
8. **Deep Ensembles:** Lakshminarayanan, B., Pritzel, A., & Blundell, C. (NeurIPS 2017). *Simple and Scalable Predictive Uncertainty Estimation using Deep Ensembles*. [`arXiv:1612.01474`](https://arxiv.org/abs/1612.01474)
9. **Transformer Mahalanobis OOD Detection:** Podolskiy, A., Lipin, D., Bout, A., Artemova, E., & Piontkovskaya, I. (AAAI 2021). *Revisiting Mahalanobis Distance for Transformer-Based Out-of-Domain Detection*. [`arXiv:2101.03778`](https://arxiv.org/abs/2101.03778)
10. **Positive-Aware Hard-Negative Mining (`NV-Retriever`):** Moreira, G., Osmulski, R., Xu, M., Ak, R., Schifferer, B., & Oldridge, E. (2024/2025). *NV-Retriever: Improving text embedding models with effective hard-negative mining*. [`arXiv:2407.15831`](https://arxiv.org/abs/2407.15831)
11. **Distilling Step-by-Step:** Hsieh, C.-Y., Li, C.-L., Yeh, C.-K., Nakhost, H., Fujii, Y., Ratner, A., Krishna, R., Lee, C.-Y., & Pfister, T. (ACL 2023). *Distilling Step-by-Step! Outperforming Larger Language Models with Less Training Data and Smaller Model Sizes*. [`arXiv:2305.02301`](https://arxiv.org/abs/2305.02301)
12. **LLM Counterfactual Augmentation (`SALAD`):** (2025). *Structure-Aware LLM Counterfactual Data Augmentation*. [`arXiv:2504.12185`](https://arxiv.org/abs/2504.12185)
13. **SetFit:** Tunstall, L., Reimers, N., Jo, U. E. S., Bates, L., Korat, D., Wasserblat, M., & Pereg, O. (2022). *Efficient Few-Shot Learning Without Prompts*. [`arXiv:2209.11055`](https://arxiv.org/abs/2209.11055)
14. **Asymmetric Loss (ASL) & Focal Loss:** Ridnik, T., Ben-Baruch, E., Zamir, N., Noy, A., Friedman, I., Protter, M., & Zelnik-Manor, L. (ICCV 2021), [`arXiv:2009.14119`](https://arxiv.org/abs/2009.14119); Lin, T.-Y. et al. (ICCV 2017), [`arXiv:1708.02002`](https://arxiv.org/abs/1708.02002)
15. **Confident Learning (`cleanlab`):** [`github.com/cleanlab/cleanlab`](https://github.com/cleanlab/cleanlab)
16. **Post-Training Quantization (`SmoothQuant`, `AWQ`, OpenVINO NNCF, `optimum-onnx`):** Xiao et al. (ICML 2023), [`arXiv:2211.10438`](https://arxiv.org/abs/2211.10438); Lin et al. (MLSys 2024), [`arXiv:2306.00978`](https://arxiv.org/abs/2306.00978); [`github.com/openvinotoolkit/nncf`](https://github.com/openvinotoolkit/nncf); [`github.com/huggingface/optimum-onnx`](https://github.com/huggingface/optimum-onnx)
17. **Reranking & Local Serving Toolkits (2025–2026):** `sentence-transformers` v4/v5 ([`github.com/UKPLab/sentence-transformers`](https://github.com/UKPLab/sentence-transformers)), `PyLate` ([`github.com/lightonai/pylate`](https://github.com/lightonai/pylate)), `AnswerDotAI/rerankers` ([`github.com/AnswerDotAI/rerankers`](https://github.com/AnswerDotAI/rerankers)), `FastEmbed` ([`github.com/qdrant/fastembed`](https://github.com/qdrant/fastembed)), `FlashRank` ([`github.com/PrithivirajDamodaran/FlashRank`](https://github.com/PrithivirajDamodaran/FlashRank)), `llama.cpp` ([`github.com/ggml-org/llama.cpp`](https://github.com/ggml-org/llama.cpp)), `vLLM` ([`docs.vllm.ai`](https://docs.vllm.ai/)), `Ollama` rerank issue `#3368` ([`github.com/ollama/ollama/issues/3368`](https://github.com/ollama/ollama/issues/3368))
18. **Deterministic Pre-Filters & Vector Engines:** `RapidFuzz` ([`github.com/rapidfuzz/RapidFuzz`](https://github.com/rapidfuzz/RapidFuzz)), `rensa` ([`github.com/beowolx/rensa`](https://github.com/beowolx/rensa)), `datasketch` ([`github.com/ekzhu/datasketch`](https://github.com/ekzhu/datasketch)), `sqlite-vec` ([`github.com/asg017/sqlite-vec`](https://github.com/asg017/sqlite-vec)), `USearch` ([`github.com/unum-cloud/USearch`](https://github.com/unum-cloud/USearch)), `FAISS` ([`github.com/facebookresearch/faiss`](https://github.com/facebookresearch/faiss))
