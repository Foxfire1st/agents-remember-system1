# Plan 002 Pre-Registration Protocol (Phases 1–3)

- **Protocol Version:** `plan002-pre-reg/v1`
- **Date:** `2026-12-03`
- **Status:** **Locked BEFORE Phase 2 Training & Calibration**
- **Parent Plan:** [`tasks/002-plan-v1-diff-to-dossier-curator.md`](../tasks/002-plan-v1-diff-to-dossier-curator.md) (Rev 3, Ratified `D1140`)
- **Phase 0 Gate Record:** [`reports/phase0_1a/phase0_1a_write_replay_report.md`](../reports/phase0_1a/phase0_1a_write_replay_report.md) (`PASS_CLEAR`, 2/2 Council `AGREE WITH CONDITIONS` — [`reviews/runs/phase0_1a_write_replay/{opus,riemann}.md`](../reviews/runs/phase0_1a_write_replay/))

---

## 1. Immutable Dataset & Exact Split Provenance (`datasets/upstream_hunk_v1/`)

- **Manifest SHA-256:** `75108b4f3ad423bef705a363f5f871af0dd90ec727596acb62fe1382b0e39f87` (`datasets/upstream_hunk_v1/MANIFEST.json`)
- **Source Pinned HEADs:**
  - `agents-remember` code: `1e01b7e9a14c76706d7d1236595fd1b67b310b4f`
  - `ar-agents-remember` memory: `02612cae3b8d31b85523387d9563ab81fc315640`
  - `rh-proof-skeleton` code: `6e86ef365cb05b99c599985acf1f5d2c76a26bd1`
  - `ar-rh-proof-skeleton` memory: `23d47f061f93b16feae467c911bac6351c015fde`
  - **Frozen Temporal Cutoff:** `efc680322` (100% of `train` / `val` / `cal` strictly `<= efc680322`; boundary leaf `261125-DEP-L28` strictly post-cutoff)
- **Split Seed & Calibration Allocation:** `seed = 20261203`. Pre-cutoff leaves (`223` total; `134` with `>= 1` `T1` positive) partitioned strictly by leaf (`0` leaf overlap across `train`/`val`/`cal`/`post_cutoff_blind`):
  - **Positive `T1` leaves:** `train = 67`, `val = 17`, **`cal = 50` (`K_pos_leaves_cal = 50`)**
  - **Negative-only leaves:** `train = 45`, `val = 11`, `cal = 33`
  - **Finite-Sample Split CRC Bound (`K = 50`):** 1-miss upper bound $\frac{1 + 1}{50 + 1} = \frac{2}{51} = \mathbf{0.0392 \le 0.05}$ ($\alpha_{\text{FN}} = 0.05$).
- **Excluded Post-Cutoff Leaves (`12` permanently spent / Phase 0 / inspected):**
  `261112-BUG-L76`, `261125-DEP-L17`, `261125-DEP-L18`, `261125-DEP-L19`, `261125-DEP-L21`, `261125-DEP-L26`, `261128-LRL-L2`, `261128-LRL-L3`, `261128-LRL-L6`, `261130-FEA-L2`, `261130-FEA-L4`, `261130-FEA-L5`.
- **Leakage Verification (`MANIFEST.json`):** `train_val_leaf_overlap = 0`, `train_cal_leaf_overlap = 0`, `val_cal_leaf_overlap = 0`, `post_blind_pre_leaf_overlap = 0`, `post_blind_excluded_leaf_overlap = 0`. Both full (`all`) and `dev_inspected_registry.json` v3 item-clean (`item_clean == true`) metrics MUST be reported on `post_cutoff_blind` and `rh_ood`.

### Locked Split File Inventory & SHA-256 Digests

| Split File | Rows | Positives | Negatives | Pos Rate | Leaves | `item_clean` | SHA-256 |
|---|---:|---:|---:|---:|---:|---:|---|
| `t1_train.jsonl` | 3,116 | 504 | 2,612 | 16.17% | 110 | — | `d602a8bd5816b1484264705f9f0bb16510cc607765c400ff92bc559ea22b6eb0` |
| `t1_val.jsonl` | 515 | 67 | 448 | 13.01% | 28 | — | `54460a05fd8a9500e57ea7e4dca51f99dcca21d90099d576fee4eb912736b2d5` |
| `t1_cal.jsonl` | 1,639 | 273 | 1,366 | 16.66% | 75 | — | `9647676c6bb5aac097f421b6328e4fd6eb8202c46ac3bdae0248683bb906b549` |
| `t1_post_cutoff_blind.jsonl` | 267 | 21 | 246 | 7.87% | 18 | 209 | `ff4c394e961c4d06258382a951002e7299d38d52d799d8f527c0acffbab829b8` |
| `t1_rh_ood.jsonl` | 49 | 24 | 25 | 48.98% | 16 | 3 | `02babac3a919c993686c4b5972b64d31c0277a96818b71bac690d6e49631cce9` |
| `t2_train.jsonl` | 9,514 | 1,397 | 8,117 | 14.68% | 104 | — | `f94ee32cf3ba6ba4b62fa8018463f0d63a55ef132b0cffb3223eba812aec9750` |
| `t2_val.jsonl` | 1,644 | 461 | 1,183 | 28.04% | 26 | — | `20165b823bdd363cafe99d2e8f347b120718292b281074ebb548804d9986b2d3` |
| `t2_cal.jsonl` | 4,617 | 549 | 4,068 | 11.89% | 76 | — | `bf4536ffab140833680c8468aa4ac6f376ed2cdee8d175f71de1085c9a6eca04` |
| `t2_post_cutoff_blind.jsonl` | 431 | 41 | 390 | 9.51% | 10 | 430 | `09f4dc066a272fbf4452254a935f7d9de8c61c99d134dac02fe546ba3d7d70e7` |
| `t2_rh_ood.jsonl` | 159 | 65 | 94 | 40.88% | 8 | 3 | `1d0b2999e38446c2386f2c6bf90b5c9a60e4d61d491dcbe9f6ad0dea140ef67a` |

- **Task 2 Label Verification (`reports/phase1/t2_reconstruction_spot_audit.md`):**
  - Covered files only (`coverageState == "covered"`; `3,297` uncovered AR hunks filtered and routed deterministically to `ONBOARDING_REQUIRED` at serving time).
  - Positives reconstruct BOTH `author` (`1,938` pre-cutoff) AND `attach` (`425` + `44` `attach+author`; `19.5%` of AR pre-cutoff positives, `70.8%` of RH OOD positives).
  - Blind double-graded `N = 50` spot audit: **inter-rater `45/50` (`90.0%`), Cohen's $\kappa = 0.8006$**; `3/3` (`100%`) consensus match on `attach`/`attach+author`; `0` reconstruction bugs (`2/25 = 8%` whole-file locator spillover faithfully reflects AR's `unexplained.py`).

---

## 2. Locked Native Sequence Caps & Universal Overflow Rules

Grounded in exact native tokenizer measurements ([`reports/phase1/native_tokenizer_audit.md`](../reports/phase1/native_tokenizer_audit.md)):

| Model Family | Active `model_max_length` | `T1` Native Retention (`AR pre / post / RH`) | `T2` Native Retention (`AR pre / post / RH`) | `T3` / `T4` Full-Card Retention |
|---|---:|---|---|---|
| **`ModernBERT-large`** (`395M`) & **`ModernBERT-base`** (`149M`) | `8192` (`T1` train/eval cap `4096` or `8192` explicitly disclosed; `T2` `2048` / `4096` — `98.57%–99.77%` retained) | `90.91%` / `85.39%` / `93.88%` (`<= 8192`) | `99.77%` / `100.0%` / `100.0%` (`<= 8192`) | `100.0%` (`<= 8192`) |
| **`Qwen3-Reranker-0.6B`** (`0.6B`) | `32768` (eval cap `8192` / `16384` / `32768` explicitly reported) | `92.47%` (`<= 8k`) / **`98.96%`** (`<= 32k`) | `99.80%` (`<= 8k`) / **`99.99%`** (`<= 32k`) | `100.0%` (`<= 2048`) |

- **Universal Overflow & Structural Safety Overrides (Mandatory `UNCERTAIN_VERIFY` — NEVER silently demoted!):**
  1. Any item whose native tokenized input exceeds its active model's `eval_max_length` (`> eval_max_length`) -> **deterministic `UNCERTAIN_VERIFY`** (counted honestly as non-compressed in compression rate!).
  2. Any item with `diffTruncated == true`, `hasDiffHunks == false`, `worklistItemKind == "stale_invariant"`, or `entryClass == "moved_or_absent"` with `uniqueMatch is None` -> **deterministic `UNCERTAIN_VERIFY`**.
  3. Any `T2` hunk with `coverageState == "uncovered"` -> **deterministic `ONBOARDING_REQUIRED`** (never `T2`-scored).
  4. Any `T2` hunk with `deleteOnly == true` (`admits == ["no_invariant"]`) -> **deterministic AR fact** (credited strictly to `A2_worklist_bundle`, excluded from neural non-`deleteOnly` noise compression!).
  5. **Ensemble Disagreement OOD Guard:** 3-seed probability std $\sigma_{\text{ens}} > \tau_{\text{seed}}$ (pre-registered grid on `val`: $\tau_{\text{seed}} = 0.20$) forces **`UNCERTAIN_VERIFY`**.
  6. **Small-Leaf Bypass (`<= 10` total items)** & **Cold-Repo Gate (`< 30` Seam 4 leaves):** Disable low-risk appendix demotion on small leaves and uncalibrated cold repositories (including RH OOD in deployment).

---

## 3. Phase 2 Model Shootout, Fair `A2+T0` Baseline & Calibration Protocol

### 3.1 Fair Deterministic Baseline (`A2+T0`, Credited to Arm `A2`, NEVER to ML)
- Trained strictly on `t1_train` / `t2_train` (hyperparameters tuned on `val`, calibrated on `cal`):
  - **`T0-Struct`**: `HistGradientBoostingClassifier` + `LogisticRegression` over purely deterministic structural features (`features{}`: `delete_only`, `comment_or_ws_only`, `lines_added`, `lines_removed`, `diff_chars`, `inv_chars`, `n_files_touched`, `n_hunks`, `n_realize_anchors`, `n_proof_anchors`, `symbol_overlap_hits`, `all_test_files`, `all_doc_files`, `any_code_file`, `file_ext`).
  - **`T0-TFIDF`**: Char/word TF-IDF + `LogisticRegression` + structural features (strong non-neural text baseline).
- **Rule (`Opus C1`):** Any neural model MUST meaningfully outperform `A2+T0` on non-`deleteOnly` noise compression at the same CRC $\alpha_{\text{FN}} = 0.05$ risk level to justify neural serving complexity!

### 3.2 Neural Backbones (3-Seed Ensembles, Seeds `{42, 137, 2026}`)
1. **`answerdotai/ModernBERT-large`** (`395M`, Apache 2.0, `bf16` on local RX 7900 XTX `25.7 GB` ROCm) — dedicated 3-seed ensembles for `T1` and `T2`.
2. **`answerdotai/ModernBERT-base`** (`149M`, Apache 2.0, CPU-speed comparator) — dedicated 3-seed ensembles for `T1` and `T2`.
3. **`Qwen/Qwen3-Reranker-0.6B`** (`0.6B`, Apache 2.0, `bf16` on RX 7900 XTX, native `yes`/`no` reranker scoring head) — dedicated 3-seed ensembles for `T1` and `T2` (plus optional single-checkpoint prompt-routed ablation if both tasks clear gates).

### 3.3 Leaf-Clustered Split Conformal Risk Control (CRC)
- **Calibration Set:** Strictly `t1_cal.jsonl` (`K_pos_leaves_cal = 50`, `273` pos / `1,366` neg) and `t2_cal.jsonl` (`K_pos_leaves_cal_t2` positive leaves, `549` pos / `4,068` neg).
- **Risk Target:** $\alpha_{\text{FN}} = 0.05$ on **per-leaf macro FNR**:
  $$L_{\text{leaf}}(\lambda) = \frac{1}{|P_{\text{leaf}}|} \sum_{i \in P_{\text{leaf}}} \mathbb{1}\{\hat{p}_i < \lambda \text{ and not forced-escalated}\}$$
  Select the **largest threshold $\lambda^*$** (maximizing safe noise compression) satisfying the finite-sample Split CRC inequality:
  $$\frac{\sum_{k=1}^{K_{\text{pos,cal}}} L_k(\lambda) + 1}{K_{\text{pos,cal}} + 1} \le \alpha_{\text{FN}} = 0.05$$
  *(Note: items forced to `UNCERTAIN_VERIFY` by overflow `> eval_max_length` or $\sigma_{\text{ens}} > \tau_{\text{seed}}$ are NEVER demoted, so they contribute `0` to FN loss and `0` to noise compression — accounting is 100% consistent!)*
- **Upper Threshold ($\tau_{\text{action}}$):** Chosen on `val` to maximize `F1` / precision for the top `ACTION_REQUIRED` bucket (`\hat{p} >= \tau_{\text{action}}`); intermediate band `[\lambda^*, \tau_{\text{action}})` routes to `UNCERTAIN_VERIFY`; strictly `<\lambda^*` (and passing all safety overrides) routes to low-risk appendix (`LIKELY_UNCHANGED_OR_MOVED` / `LIKELY_NO_INVARIANT`).

### 3.4 Power-Aware Phase 2 Offline Stop Gate (`Opus C6`)
Report **exact Clopper-Pearson 95% CIs** for both per-leaf (macro) and per-item (micro) FNR on `val`, `post_cutoff_blind` (`all` and `item_clean`), and `rh_ood` (zero-shot):
1. **Primary Compression Gate:** **`>= 50%` safe noise compression** on true **non-`deleteOnly`** negative items at CRC $\alpha_{\text{FN}} = 0.05$ on `val` and `post_cutoff_blind` (excluding `deleteOnly` and counting overflow/OOD escalations honestly as non-compressed!). If CRC demotes `< 50%` of non-`deleteOnly` noise, **STOP before Phase 3**.
2. **High-Severity Zero-Silent-Miss Gate:** **`0` silent misses** (never demoted to low-risk appendix) on high-severity `T1` updates (`is_high_severity == true`: `deleted`/`retire`/`weaken`/`replace`) across `val` and `post_cutoff_blind`.
3. **Neural Value-Add Gate (`Opus C1`):** Best neural ensemble MUST beat `A2+T0` (`T0-Struct` / `T0-TFIDF`) on **non-`deleteOnly` noise compression at $\alpha_{\text{FN}} = 0.05$** (or PR-AUC + compression jointly). If `A2+T0` already matches neural compression, promote `A2+T0` and skip neural serving!
4. **Honest Drift Framing:** Split CRC is calibrated pre-cutoff and continuously monitored via Seam 4 under distribution shift (not an unconditional post-shift guarantee). `T3`/`T4` integrate ONLY once Plan 001 v3 locks them; otherwise Phase 3 proceeds standalone with `T1+T2` (`B_s1_t1t2_dossier`).

---

## 4. Bucketed CPU & GPU Latency Benchmark Protocol (`Opus C9`)

- Record exact host CPU model, physical/logical core count, `OMP_NUM_THREADS` / `torch.get_num_threads()`, and GPU model (`AMD Radeon RX 7900 XTX`, ROCm `torch 2.9.1+rocm6.4`).
- Measure p50 / p95 ms/item (after warmup, `batch_size = 1` and realistic leaf-batched inference) stratified strictly across native token-length buckets: **`<= 512`**, **`513–2048`**, **`2049–8192`** (plus **`8193–16384`** for Qwen3-0.6B GPU), and total per-leaf dossier wall time on median and `p90` AR leaves.

---

## 5. Phase 3 Live End-to-End Evaluation & Decisive Stop Rules (`Opus C4/C6/C8/C10`, `Riemann Cond 2`)

- **Pinned `A2` Baseline (`Opus C4`, `Riemann Cond 2`):**
  - Phase 3 pins **`FEA-R06` (`~5–6×` faster `knowledge-validate` / `knowledge-ingest`, drafted in `tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md`) inside the shared `A2` baseline** (pending Developer approval to land `FEA-R06` before Phase 3 E2E runs).
  - **Explicit Triage Compression Math (`Opus C4`):**
    - *Pre-`FEA-R06` (`v1.2` triage `41.2%`, Riemann strict `26.2%–32.2%`, proportional `~30%`):* clearing a `>= 20%` net E2E wall reduction requires removing **`~49%–76%`** of triage time (including System-1 dossier time).
    - *Post-`FEA-R06` (projected triage `~39%–55%` of E2E wall after gates shrink `~5.5×`):* clearing a `>= 20%` net E2E wall reduction requires removing **`~36%–51%`** of triage time (including System-1 dossier time).
- **Disjoint Fresh Leaf Pool (`Opus C6`):** Minimum **`>= 15` untouched leaves** drawn strictly from unspent commit-clean post-cutoff leaves (`t1_post_cutoff_blind` leaves / fresh post-`1e01b7e9a` AR leaves; `0` overlap with Phase 0's 12 excluded leaves), stratified by leaf size (`small <= 15` vs `medium/large > 15`), `n >= 2` repeats per arm inside ref-pruned git-history-cutoff sandboxes (`all(satisfiedBy is None)`, `0` post-base history reachable).
- **Decisive Go / Stop Rule (`B_s1_dossier` vs `A2_worklist_bundle` / `A2+T0`):**
  1. **Recall Non-Inferiority (`Opus C8`):** Lower 95% leaf-cluster-bootstrap CI of `Recall(B) - Recall(A2) > -0.03` ($\delta = 0.03$) on `AFFECTED` (`T1`) and `NEEDS_INVARIANT` (`T2`), `0` hallucinated/retired IDs, non-inferior family preservation, plus blind adjudication of disagreements with historical single-Curator labels.
  2. **Unified Net Efficiency Bar (`D1140`):** **`>= 20%` net reduction** in BOTH full-suite Curator E2E wall time (**including 100% of System-1 dossier generation time**) AND uncached `input + output` tokens over `A2_worklist_bundle` (and `A2+T0` if deterministic heuristics are used).
  3. **Stop Rule:** Failing either gate halts live Curator ML, retains deterministic `A2` (`FEA-R04` + `FEA-R05` + `FEA-R06`) in production, and focuses `agents-remember-system1` exclusively on Plan 001 v3 Track A (Whole-Memory Consolidator).
