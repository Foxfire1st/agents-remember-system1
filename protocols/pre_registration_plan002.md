# Plan 002 Pre-Registration Protocol (Phases 1–3, `v2`)

- **Protocol Version:** `plan002-pre-reg/v2` *(supersedes `v1` at `6163bfc` after folding 100% of Council cold-audit blockers & conditions: Riemann `B1–B3` + §3, Opus `B1–B4` + `C1–C10`)*
- **Date:** `2026-12-03`
- **Status:** **Locked BEFORE Phase 2 Neural Training & Calibration**
- **Parent Plan:** [`tasks/002-plan-v1-diff-to-dossier-curator.md`](../tasks/002-plan-v1-diff-to-dossier-curator.md) (Rev 3, Ratified `D1140`)
- **Phase 0 Gate Record:** [`reports/phase0_1a/phase0_1a_write_replay_report.md`](../reports/phase0_1a/phase0_1a_write_replay_report.md) (`PASS_CLEAR`, 2/2 Council `AGREE WITH CONDITIONS`)

---

## 1. Immutable Dataset & Exact Split Provenance (`datasets/upstream_hunk_v2/`)

- **Manifest SHA-256:** `7467ea9713d99c5cb89410145924635c3c39a90f46dac39e56452e7e39689106` (`datasets/upstream_hunk_v2/MANIFEST.json`)
- **Source Pinned HEADs:**
  - `agents-remember` code: `1e01b7e9a14c76706d7d1236595fd1b67b310b4f`
  - `ar-agents-remember` memory: `02612cae3b8d31b85523387d9563ab81fc315640`
  - `rh-proof-skeleton` code: `6e86ef365cb05b99c599985acf1f5d2c76a26bd1`
  - `ar-rh-proof-skeleton` memory: `23d47f061f93b16feae467c911bac6351c015fde`
  - **Frozen Temporal Cutoff:** `efc680322` (`train`/`val`/`cal` strictly `<= efc680322`; `261125-DEP-L28` straddling `efc680322` excluded)
- **Split Seed & Calibration Allocation (`seed = 20261203`, fail-closed `K >= 49` asserted in builder):**
  - Pre-cutoff leaves (`222` total; `134` with `>= 1` `T1` positive) partitioned strictly by leaf (`0` overlap across all splits).
  - **`T1` Calibration Positive Leaves:** **`K_pos_leaves_cal_t1 = 50`** (`train = 67`, `val = 17`, `cal = 50`) → 1-miss Split CRC bound $\frac{2}{51} = \mathbf{0.0392 \le 0.05}$.
  - **`T2` Calibration Positive Leaves:** **`K_pos_leaves_cal_t2 = 51`** (`train = 71`, `val = 18`, `cal = 51`) → 1-miss Split CRC bound $\frac{2}{52} = \mathbf{0.0385 \le 0.05}$.
- **Excluded Post-Cutoff Leaves (`14` total — Phase 0 spent, inspected, burned holdout `DEP-L20`, cutoff-straddling `DEP-L28`):**
  `261112-BUG-L76`, `261125-DEP-L17`, `261125-DEP-L18`, `261125-DEP-L19`, `261125-DEP-L20`, `261125-DEP-L21`, `261125-DEP-L26`, `261125-DEP-L28`, `261128-LRL-L2`, `261128-LRL-L3`, `261128-LRL-L6`, `261130-FEA-L2`, `261130-FEA-L4`, `261130-FEA-L5`.
- **Anti-Leakage & Schema-Hygiene Verification (`MANIFEST.json`, all asserted fail-closed):**
  - `commit_clean` verified across **all** leaf memory commits (`memory(<leaf_id>):` + history commits) AND **all** `Code-Commit:` trailers against `dev_inspected_registry.json`.
  - Pre-leaf `mem_base` pinned to parent of earliest `memory(<leaf_id>)` commit (`Opus C5`); multi-commit `new_inv_ids` / sidecar additions scoped strictly to commits belonging to that leaf (`Riemann B3`, `Opus C4`).
  - Strict input/label schema separation (`Opus B2`): all label-derived fields isolated under `label_meta{}`; unique label-neutral IDs (`leaf_file`, `0` `:pos:`/`:neg:`); own `INV-XXXXXX` ID masked to `<SELF_INV>` in `inv_text` (`Riemann #3`, `Opus C9`); `used_hitting_subset` excluded from `T1` `features{}` (`Riemann #4`); `base_covered` and `delete_only` excluded from `T2` `features{}` (`Riemann B1/B2`, `Opus B1/C1`).
  - **Input Whitelists:**
    - `T1`: `inv_text`, `diff_text`, `features` (`16` pre-leaf/code deterministic features only).
    - `T2`: `path`, `diff_text`, `features` (`7` deterministic hunk features only).
- **Task 1 Coverage Gap Disclosure (`Opus C7`):** Unjoinable pre-existing `INV-*` rows (no changed anchor file at `mem_base` / missing blob / empty hunks) total **`1,607` pre-cutoff (`60` pos = `3.7%`)**, **`37` post-cutoff (`7` pos)**, and **`6` RH OOD (`6` pos)**. At serving time these carry `hasDiffHunks == false` and route deterministically to **`UNCERTAIN_VERIFY`** (never demoted!). Every Phase 2 recall/CRC report carries BOTH joinable recall AND all-history recall.
- **Task 2 Positive Definition & Strictly-Blind `N = 50` Audit (`Opus B3/C2/C10`):** Strictly covered files (`base_covered == True`), strictly non-`deleteOnly` hunks (`0` uncovered rows, `0` `delete_only` rows, `0` dual-labeled conflicts). Positives = `author` (leaf-scoped newly minted invariants) + `attach` (pre-existing invariants with leaf history **`disposition == "extended"`** only; `852` non-`extended` existing-invariant sidecar edits excluded). Positives whose matching new anchors are strictly `{"kind": "file"}` are flagged `label_meta.only_file_locator == true` (`276/1,160` train, `28/289` val, `264/617` cal, `0/30` blind, `0/19` RH). On the strictly-blind v2 audit (`{audit_idx, path, diff_text}` only, [`reports/phase1/t2_reconstruction_spot_audit.md`](../reports/phase1/t2_reconstruction_spot_audit.md)), inter-rater agreement is `49/50` (`98.0%`, $\kappa = 0.9533$), headline consensus agreement vs reconstructed key is **`63.3%` ($\kappa = 0.2711$)** — `80.0%` on `none`, `58.8%` on `author (symbol/line)`, and only **`14.3%` (`1/7`) on `author (file_locator_only)`** (`3/7` were `mcp/uv.lock` hash bumps!). Therefore Phase 2 reports `T2` BOTH on all v2 positives (`K = 51`, 1-miss `2/52 = 0.0385 <= 0.05`) AND on a pre-registered `T2-NonFile` calibration/training companion excluding `only_file_locator` spillover (`K = 48`, 1-miss `2/49 = 0.0408 <= 0.05`).

### Locked `upstream_hunk_v2` Split Inventory & SHA-256 Digests

| Split File | Rows | Positives | Negatives | Pos Rate | Leaves (`Pos Leaves`) | `item_clean` (`pos`) | `file_only_pos` | SHA-256 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `t1_train.jsonl` | 3,154 | 504 | 2,650 | 15.98% | 107 (67) | — | — | `554648bd9438eedf25d2167aa689ae1ff229ab3f9412fadab4c304bc0384b0e3` |
| `t1_val.jsonl` | 498 | 67 | 431 | 13.45% | 27 (17) | — | — | `ee4fb37efc901b3d7b5310bee5061102bae6115df12c6828d29efdbd02b31df8` |
| `t1_cal.jsonl` | 1,618 | 273 | 1,345 | 16.87% | 79 (**50**) | — | — | `afbb5aa8dd568cc91305af303bf80ff54a0b2a05a800edc7ad3817272d6f0e2b` |
| `t1_post_cutoff_blind.jsonl` | 246 | 18 | 228 | 7.32% | 16 (7) | 197 (16) | — | `a0f46714f62b45331d7546d09ce4fac609e0637d5b9426a7a685f09dce2a6555` |
| `t1_rh_ood.jsonl` | 49 | 24 | 25 | 48.98% | 16 (10) | 3 (0) | — | `bc2ec7b451c3798748a0c5491a9cedc99e8a33c412a7248821831d1e8d854112` |
| `t2_train.jsonl` | 7,073 | 1,160 | 5,913 | 16.40% | 102 (71) | — | 276 | `7c60d13cb46304ee44b656a62921a746a8ab8e352cf6d1ebdbe09d55ef56422a` |
| `t2_val.jsonl` | 799 | 289 | 510 | 36.17% | 25 (18) | — | 28 | `8ad3e50e7ec0f66786d726ec5fccabdb50ba006a15fd05dd20dcaea6858fe5b5` |
| `t2_cal.jsonl` | 3,007 | 617 | 2,390 | 20.52% | 75 (**51**) | — | 264 | `c3f47962ad70f735170727a40b6ec5e179b56652ae698357cb075fdff42f3fdf` |
| `t2_post_cutoff_blind.jsonl` | 101 | 30 | 71 | 29.70% | 6 (2) | 101 (30) | 0 | `adab043c714769e043d532fefdfff6cdbb30f9bbcaa5278354013fb3c2cad073` |
| `t2_rh_ood.jsonl` | 93 | 19 | 74 | 20.43% | 7 (4) | 3 (3) | 0 | `baf671f99511f1925d7c646eff492368e11b45f755665edf2823573d5ae0c71c` |

---

## 2. Locked Sequence Caps, Fine-Tuning Hyperparameters & Universal Safety Overrides (`Opus C8`, `Riemann #5`)

Grounded in exact native tokenizer measurements on `upstream_hunk_v2` ([`reports/phase1/native_tokenizer_audit.md`](../reports/phase1/native_tokenizer_audit.md)):

| Model Family | Fine-Tuning Mode | `T1` Locked `train / eval` Cap | `T2` Locked `train / eval` Cap | Locked Hyperparameters (`val`-selected best epoch by PR-AUC) |
|---|---|---:|---:|---|
| **`ModernBERT-large`** (`395M`, Apache 2.0) | Full `bf16` fine-tune (grad checkpointing, AOTriton Flash Attn) | **`4096 / 8192`** (`91.37%` pre / `87.80%` blind / `93.88%` RH retained) | **`2048 / 4096`** (`99.7%+` pre / `100.0%` blind / `100.0%` RH retained) | Seeds `{42, 137, 2026}`, `epochs=4`, `lr=3e-5`, cosine warmup 10%, `wd=0.01`, `pos_weight_cap=4.0`, `tau_seed=0.20` |
| **`ModernBERT-base`** (`149M`, Apache 2.0) | Full `bf16` fine-tune (CPU-speed comparator) | **`4096 / 8192`** | **`2048 / 4096`** | Seeds `{42, 137, 2026}`, `epochs=4`, `lr=4e-5`, cosine warmup 10%, `wd=0.01`, `pos_weight_cap=4.0`, `tau_seed=0.20` |
| **`Qwen3-Reranker-0.6B`** (`0.6B`, Apache 2.0) | **Full `bf16` fine-tune** using exact native `yes` (`9693`) vs `no` (`2152`) last-token projection (`w_yes - w_no`, skipping full vocab matmul) | **`4096 / 16384`** *(full formatted chat-template tokens counted in overflow!)* | **`2048 / 4096`** *(full formatted chat-template tokens counted in overflow!)* | Seeds `{42, 137, 2026}`, `epochs=3`, `lr=2e-5`, cosine warmup 10%, `wd=0.01`, `pos_weight_cap=4.0`, `tau_seed=0.20` |

- **Universal Overflow & Structural Safety Overrides (Mandatory `UNCERTAIN_VERIFY` — NEVER demoted!):**
  1. Native tokenized input length (including full Qwen3 chat-template tokens!) **`> eval_max_length`** → **deterministic `UNCERTAIN_VERIFY`** (counted honestly as non-compressed!).
  2. Any item with `diffTruncated == true`, `hasDiffHunks == false`, `worklistItemKind == "stale_invariant"`, or `entryClass == "moved_or_absent"` with `uniqueMatch is None` → **deterministic `UNCERTAIN_VERIFY`**.
  3. Any `T2` hunk with `coverageState == "uncovered"` → **deterministic `ONBOARDING_REQUIRED`** (never `T2`-scored). **Census Serving Guard (`Riemann B1`):** if a future repository enables `knowledge/census/` `migrated` routes with `realizationEntries == 0`, force `realizationEntries == 0` hunks to **`UNCERTAIN_VERIFY`** unless retrained on migrated zero-realization files.
  4. Any `T2` hunk with `deleteOnly == true` (`admits == ["no_invariant"]`) → **deterministic AR fact** (credited strictly to `A2_worklist_bundle`, excluded from `T2` training, calibration, and neural noise compression!).
  5. **Ensemble Disagreement OOD Guard:** 3-seed probability std $\sigma_{\text{ens}} > \mathbf{0.20}$ (fixed `tau_seed = 0.20`) forces **`UNCERTAIN_VERIFY`**.
  6. **Small-Leaf Bypass (`<= 10` total items)** & **Cold-Repo Gate (`< 30` Seam 4 leaves):** Disable low-risk appendix demotion on small leaves and uncalibrated cold repositories (including RH OOD in deployment).

---

## 3. Phase 2 Calibration, Evaluation Locus & Stop Rules (`Opus C1/C6/C9`)

### 3.1 Fair Deterministic Baseline (`A2+T0`, Credited to Arm `A2`)
- `T0-Struct-HGB` (`HistGradientBoostingClassifier`), `T0-Struct-LR` (`LogisticRegression`), and `T0-TFIDF-LR` (word 1–2 gram TF-IDF + `features{}` + `LogisticRegression`) trained strictly on `train`, tuned on `val`, and CRC-calibrated on `cal`.
- **Anti-Shortcut Verification (`upstream_hunk_v2`, [`reports/phase2/t0_baseline_results.md`](../reports/phase2/t0_baseline_results.md)):** `T0-Struct-HGB` achieves only `9.9%` (`T1`) and `21.1%` (`T2`) compression on `post_cutoff_blind`, confirming zero residual structural shortcuts; `T0-TFIDF-LR` sets an honest non-neural bar (`22.7%` `T1` / `45.1%` `T2` on `post_cutoff_blind_item_clean`).

### 3.2 Leaf-Clustered Split Conformal Risk Control (CRC)
- Strictly calibrated on `t1_cal` (`K = 50`) and `t2_cal` (`K = 51`), target $\alpha_{\text{FN}} = 0.05$ on per-leaf macro FNR:
  $$\lambda^* = \sup \left\{ \lambda \in [0, 1] : \frac{\sum_{k=1}^{K_{\text{pos,cal}}} L_k(\lambda) + 1}{K_{\text{pos,cal}} + 1} \le 0.05 \right\}$$
  Items forced to `UNCERTAIN_VERIFY` (overflow or $\sigma_{\text{ens}} > 0.20$) contribute `0` to FN loss and `0` to noise compression. Temperature scaling (1-parameter scalar $T$ minimizing NLL) and `tau_action` (maximizing F1) are fit strictly on `val` (never touching `cal` or `post_cutoff_blind`!).

### 3.3 Power-Aware Phase 2 Stop Gate & Evaluation Locus (`Opus C6/C9`)
- **Primary Gate Locus (`Opus C9`):** **`post_cutoff_blind_item_clean`** is the primary evaluation split for the `>= 50%` non-`deleteOnly` noise compression gate (`val` is secondary because `val` selects checkpoints and `tau_action`).
- **Mandatory Companion Slices & Honest Power Disclosures:**
  - **`T1` `unseen_inv` slice (`Opus C9`):** Report metrics on `val_unseen_inv`, `cal_unseen_inv`, and `post_cutoff_blind_unseen_inv` (rows whose `inv_id` never appears in `t1_train`) to rule out invariant-prose memorization.
  - **`T1` Coverage Gap (`Opus C7`):** Report recall over BOTH joinable rows AND total history rows (`+37` post-cutoff / `+60` pre-cutoff unjoinable rows routed to `UNCERTAIN_VERIFY`).
  - **`T2` Small-Sample Power Caveat (`Opus C9`, `Riemann #2`):** `t2_post_cutoff_blind` has only **`6` leaves (`2` positive leaves, `30` positives, `71` negatives)** and `t2_val` has `25` leaves (`18` pos leaves, leaf-concentrated). Report BOTH **per-leaf macro FNR** and **per-item micro FNR with exact Clopper-Pearson 95% CIs**, plus `non_file_locator` positive FNR, acknowledging that `t2_post_cutoff_blind` alone is underpowered for standalone FNR guarantees.
  - **`RH OOD` Zero-Shot (`Opus C6`, `Riemann #6`):** Report `all` (`49` T1 / `93` T2) and `item_clean` (`3` / `3`, noting `n = 3` is too small for standalone CIs; `0` RH rows appear in training/calibration).
- **Phase 2 Go / Stop Criteria:**
  1. **Primary Compression Gate:** **`>= 50%` safe noise compression** on non-`deleteOnly` negatives at CRC $\alpha_{\text{FN}} = 0.05$ on `post_cutoff_blind_item_clean` (with `val` reported alongside).
  2. **High-Severity Zero-Silent-Miss Gate:** **`0` silent misses** on `T1` `is_high_severity` updates across `val` and `post_cutoff_blind`.
  3. **Neural Value-Add Gate (`Opus C1`):** Best neural ensemble MUST clearly beat `A2+T0` (`T0-TFIDF-LR` / `T0-Struct-HGB`) on non-`deleteOnly` noise compression at $\alpha_{\text{FN}} = 0.05$.

---

## 4. Bucketed Latency Benchmark & Phase 3 Live E2E Stop Rules

- **Measured Hardware Latency Baseline (`reports/phase2/latency_benchmark.md`):** Recorded on `12th Gen Intel i7-12700K` (`20` logical cores, `10` torch threads, FP32) and `AMD Radeon RX 7900 XTX` (`bf16` + AOTriton Flash Attention).
- **Phase 3 Pinned `A2` Baseline (`Opus C4`, `Riemann Cond 2`):** Pins **`FEA-R06`** (`tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md`) inside the shared `A2` baseline (pending Developer approval to land `FEA-R06` before Phase 3).
  - *Required Triage Compression (`Opus C4`):* Pre-`FEA-R06` (`26.2%–41.2%` triage) requires `~49%–76%` triage wall reduction (incl. System-1 time) to clear `>= 20%` net E2E; post-`FEA-R06` (projected `~39%–55%` triage) requires `~36%–51%` triage wall reduction.
- **Phase 3 Decisive Stop Rules (`D1140`, `Opus C6/C8/C10`):** Minimum `>= 15` untouched fresh leaves (`0` overlap with all 14 excluded leaves), recall non-inferiority margin $\delta = 0.03$ (95% leaf-cluster bootstrap CI $> -0.03$) with blind adjudication of historical-label disagreements, AND `>= 20%` net reduction in BOTH CPU/GPU-inclusive Curator E2E wall time AND uncached `input + output` tokens over `A2` (`A2+T0` if deterministic heuristics are used).
