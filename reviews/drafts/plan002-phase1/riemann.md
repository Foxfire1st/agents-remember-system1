# Cold Audit — Plan 002 Phase 1 (`6163bfc`)

- **Reviewer:** Riemann Architect (`98c9ab3e`)
- **Commit Audited:** `6163bfc1b52f4ba4e6a38f1d21c9b04c2d4ea2db` (`agents-remember-system1`)
- **Artifacts Verified:**
  - `src/data/build_upstream_hunk_dataset.py` & `src/eval/audit_upstream_hunk_data.py`
  - `datasets/upstream_hunk_v1/MANIFEST.json` + all 10 `*.jsonl` & `*.sha256` files on disk
  - `reports/phase1/native_tokenizer_audit.{md,json}` & `src/eval/audit_native_tokenizers.py`
  - `reports/phase1/t2_reconstruction_spot_audit.{md,json}`, `src/eval/score_t2_spot_audit.py`, and `datasets/upstream_hunk_v1/t2_reconstruction_audit_50_{blind,key}.json`
  - `protocols/pre_registration_plan002.md`
  - Cross-checked against live `agents-remember` (`unexplained.py`, `knowledge_curation_bundle/builder.py`, `knowledge_census/files.py`), `ar-agents-remember`, `ar-rh-proof-skeleton`, and `protocols/registry/dev_inspected_registry.json`.

---

## Verdict: **`BLOCK` (Quick Dataset Rebuild Required Before GPU Training)**

The Phase 1 engineering scaffolding is strong — SHA-256 sealing, leaf-grouped split disjointness (`0` leaf overlap and `0` `code_head` overlap across all AR splits), `K_pos_leaves_cal = 50` CRC headroom (`2/51 = 0.0392 <= 0.05`), native tokenizer measurements, and zero local user home paths across all committed Phase 1 files all verify cleanly.

However, direct forensic inspection of the generated `datasets/upstream_hunk_v1/*.jsonl` files caught **three concrete data/leakage bugs baked into the current `6163bfc` dataset seal** that would corrupt `T2` training/calibration and contaminate `post_cutoff_blind` if tonight's RX 7900 XTX GPU run launches on `6163bfc` as-is:

1. **CRITICAL — Asymmetric `base_covered` Filter & Target Leakage in `T2` (`2,865` uncovered negatives kept vs `0` uncovered positives; `78.5%` of `t2_post_cutoff_blind` negatives!)**
2. **Label-Reconstruction Bug — `23` `delete_only` Hunks Falsely Labeled `label = 1` in `T2` (`11` in `t2_cal`, corrupting Split CRC)**
3. **Holdout Leakage — Burned v1 Holdout Leaf `261125-DEP-L20` (`AR-HO-DEP-L20`) Slipped Into `post_cutoff_blind` (plus multi-commit `mem_base` drift)**

All three fixes are small, surgical edits to `src/data/build_upstream_hunk_dataset.py` (< 15 lines total, ~2-minute rebuild + manifest/pre-reg re-seal). Once rebuilt and re-sealed (with the protocol tightenings in §3 folded into `protocols/pre_registration_plan002.md`), Phase 2 GPU training is **clear to launch tonight**.

---

## 1. Blocking Findings (Must Fix & Rebuild `datasets/upstream_hunk_v1/` Before Training)

### B1. Asymmetric `base_covered` Filter & Synthetic Target Leakage in Task 2 (`build_upstream_hunk_dataset.py:499-553`)

- **What the code does:**
  - For Task 2 **positives** (`label = 1`, lines `551–553`), `build_upstream_hunk_dataset.py` strictly drops any path with `cpath not in base_covered_paths` (`3,297` AR realizations filtered out). Thus **0% of `T2` positives have `base_covered == False`**.
  - For Task 2 **negatives** (`label = 0`, lines `500–542`), there is **no `if not base_cov: continue` filter**. Every `hunk:no_invariant` row on a zero-realization file (`reals == 0`) was written into `t2_*.jsonl` with `"base_covered": False` — **and `base_covered` is also placed directly inside `features{}` (lines `539`, `619`)!**
- **Exact contamination measured directly on `datasets/upstream_hunk_v1/t2_*.jsonl`:**

| Split | Total Rows | Pos (`uncov`) | Neg (`uncov`) | `%` of Negs Uncovered | Covered Non-`deleteOnly` Negs |
|---|---:|---:|---:|---:|---:|
| `t2_train.jsonl` | 9,514 | 1,397 (`0`) | 8,117 (`1,019`) | 12.6% | 5,807 |
| `t2_val.jsonl` | 1,644 | 461 (`0`) | 1,183 (`501`) | **42.3%** | 606 |
| `t2_cal.jsonl` | 4,617 | 549 (`0`) | 4,068 (`1,039`) | **25.5%** | 2,400 |
| `t2_post_cutoff_blind.jsonl` | 431 | 41 (`0`) | 390 (`306`) | **78.5%** | **78** (`71` excl. `DEP-L20`) |
| `t2_rh_ood.jsonl` | 159 | 65 (`0`) | 94 (`0`) | 0.0% | 74 |

- **Why this is severe:**
  1. **`features["base_covered"]` is a 100% synthetic target leak** created by the asymmetric filter. `T0-Struct` (and any neural model recognizing zero-realization paths such as `dashboard/package-lock.json` or newly added files) would get a **free 78.5% negative compression on `t2_post_cutoff_blind` and 42.3% on `t2_val`** purely from the asymmetric drop.
  2. **Single-file domination of `t2_post_cutoff_blind`:** `295/431` (`68.4%`) of the entire `t2_post_cutoff_blind.jsonl` file is a single zero-realization lockfile (`dashboard/package-lock.json`, `realizes: []`) in `261125-DEP-L15` (`243` non-`deleteOnly` + `52` `deleteOnly` rows).
  3. **Contradicts `protocols/pre_registration_plan002.md:44`**, which states Task 2 is *"Covered files only (`coverageState == "covered"`)"*.
  4. **Check against AR's exact coverage rule:** In `agents_remember/application/knowledge_worklist/unexplained.py:211-226`, `coverageState == "covered"` iff `realizationEntries > 0 or routeStatus == "migrated"`. Verified that `ar-agents-remember` and `ar-rh-proof-skeleton` currently have **`0` files under `knowledge/census/`** (all routes default to `pending`), so `entries > 0` (`base_covered == True`) matches live AR's current `coverageState == "covered"` rule — those `2,865` historical `hunk:no_invariant` rows came from pre-`MIK-R20` / voluntary `no_invariant` rows on zero-realization files.
  5. **Impact on the `N = 50` blind spot audit:** `10/25` (`40%`) of sampled negatives in `t2_reconstruction_audit_50_blind.json` (`audit_idx` `6, 14, 25, 26, 27, 28, 29, 30, 32, 41`, including consensus FPs `#14 paths.py` and `#26 .claude/skills/c-12-closeout/SKILL.md`) had `base_covered == False`, vs `0/25` positives. Reassuringly, recomputing on the `N = 40` strictly covered subset (`25` pos / `15` neg) still shows strong inter-rater reliability (`35/40 = 87.5%`, Cohen's $\kappa = 0.7475$; Grader A vs key `33/40 = 82.5%`, $\kappa = 0.6316$).
- **Required Fix:**
  - In `build_upstream_hunk_dataset.py` (line `506–507`), symmetrically filter negatives:
    ```python
    if not base_cov:
        stats["t2_neg_filtered_uncovered_file"] += 1
        continue
    ```
  - Remove the now-constant `base_covered` key from `T2` `features{}` (or assert `all(r["base_covered"] for r in t2_rows)` so it can never act as a shortcut).
  - In `pre_registration_plan002.md` §2 Rule 3, add a serving guard: if a future repo uses `knowledge/census/` `migrated` routes with `realizationEntries == 0`, force `realizationEntries == 0` covered files to `UNCERTAIN_VERIFY` unless retrained on migrated zero-realization files (preventing train/serve coverage drift).

---

### B2. `23` `delete_only` Hunks Falsely Labeled `label = 1` in Task 2 (`build_upstream_hunk_dataset.py:561-563`)

- **What the code does:**
  - Under AR's exact rule (`unexplained.py:19-20, 277`), a `delete_only` hunk (`candidate_count == 0`) has no candidate-side lines, admits ONLY `["no_invariant"]`, and can **never** require `attach` or `author`.
  - In `build_upstream_hunk_dataset.py:561-563`, the positive-reconstruction loop checks `hunk_hits_span(h["candidate"][0], h["candidate"][1], span)` without skipping `h["delete_only"]`. Because `hunk_hits_span` evaluates `low <= start < high` when `count == 0`, zero-length deletion points inside a newly added anchor span (such as a symbol or whole-file span) get falsely labeled `label = 1`:
    - `t2_train.jsonl`: **`11` false `delete_only` positives** (`9` `author`, `2` `attach`; e.g., `260928-MIK-L127` `TaskNotes.tsx:273:0`, `286:0`)
    - `t2_val.jsonl`: **`1` false `delete_only` positive** (`260928-MIK-L71` `runtime_config.py:758:0`)
    - `t2_cal.jsonl`: **`11` false `delete_only` positives** (e.g., `260928-MIK-L75` `RoleChats.tsx:533:0`, `591:0`, `665:0`)
- **Why this matters:**
  - At serving time, `pre_registration_plan002.md` §2 Rule 4 deterministically routes `deleteOnly == true` to `no_invariant`. Leaving `11` `delete_only` rows labeled `label = 1` inside `t2_cal.jsonl` would directly corrupt Split CRC FNR loss and calibration thresholds!
- **Required Fix:**
  - At `build_upstream_hunk_dataset.py:561`, skip `delete_only` hunks during positive reconstruction:
    ```python
    if h["delete_only"]:
        stats["t2_pos_skipped_delete_only"] += 1
        continue
    ```
  - **Strong recommendation:** Since `deleteOnly == true` is 100% deterministic in AR (`admits == ["no_invariant"]`) and excluded from neural non-`deleteOnly` noise compression (§2 Rule 4 & §3.4), also verify that `T2` training/calibration/evaluation explicitly excludes `delete_only == True` rows from neural loss & CRC calibration (keeping `delete_only` negatives only in an optional summary count if desired, never in neural training/CRC).

---

### B3. Burned v1 Holdout Leaf `261125-DEP-L20` (`AR-HO-DEP-L20`) Slipped Into `post_cutoff_blind` + Multi-Commit `mem_base` Drift (`build_upstream_hunk_dataset.py:284-322`)

- **What happened:**
  - `261125-DEP-L20` is permanently burned in `protocols/registry/dev_inspected_registry.json:31-36` as `AR-HO-DEP-L20` (`commit_sha = a92ab19adcfc5aa6c23653cced3aff83759d85c3`, evaluated across `run005..run009`).
  - However, `knowledge/history/261125-DEP-L20.json` has `4` non-merge commits (`a92ab19adcfc` → `ede6f4a79268` → `08776e759c67` → `a4b3b24ca789`).
  - `build_upstream_hunk_dataset.py:317-322` checked ONLY `latest_sha in reg_commits` (`a4b3b24ca789`), NOT `[ci["sha"] for ci in clist]`. As a result, `261125-DEP-L20` passed `commit_clean == True` and leaked **`12` `T1` rows (`3` pos) and `12` `T2` rows** into `t1_post_cutoff_blind.jsonl` and `t2_post_cutoff_blind.jsonl`!
- **Related multi-commit `mem_base` drift:**
  - On `5` post-cutoff leaves (`261125-DEP-L10`, `L14`, `L20`, `L27`, `L28`), `earliest_c["parents"][0]` (`mem_base`) is **`12–31` commits behind `latest_sha`**, spanning `2–10` invariants minted by other intervening leaves (`new_invs(mb..mh) = 5, 10, 7, 2, 6` vs `0` in `mh^1..mh`).
  - In particular, `261125-DEP-L28`'s `earliest_c` is literally the cutoff commit `efc680322` itself (which minted `INV-1R7N0A`, a `BLIND-POST-10-6` item in `dev_inspected_registry.json`), while its `latest_c` (`e3d064a15d10`) was 31 commits later.
  - *(Note: on pre-cutoff, only `2` leaves have `mem_base != mem_head^1` — `260928-MIK-L183` in `train` and `260928-MIK-L191` in `cal` — and both are benign 2-commit leaf pairs where commit 1 wrote the leaf and commit 2 made a 1-line edit to the history file.)*
- **Required Fix:**
  1. Compute `commit_clean` over **every** commit in `clist` and **every** `code_commit` in `ccs`:
     ```python
     all_mem_shas = {ci["sha"] for ci in clist}
     all_code_shas = set(ccs)
     commit_clean = not any(
         s in reg_commits or s[:12] in reg_commits
         for s in (all_mem_shas | all_code_shas)
     )
     ```
     and explicitly add `"261125-DEP-L20"` to `EXCLUDED_POST_LEAVES` (with fail-closed assertion).
  2. For multi-commit leaves where intervening commits exist (`mem_base != latest_sha^1`), restrict `new_inv_ids` / `head_new_realizes_by_path` to diffs introduced by commits in `clist` (or invariants named in `data["rows"]`) so other leaves' invariants cannot contaminate `T2` positives.

---

## 2. Clean Post-Fix Counts & Verification Checks

### 2.1 Verified Sound in `6163bfc`
- **SHA-256 integrity:** `MANIFEST.json` (`75108b4f3ad4…`) and all 10 `*.jsonl` files match their `.sha256` sidecars byte-for-byte.
- **Zero split leakage on pre-cutoff AR:** `train` / `val` / `cal` / `post_cutoff_blind` have `0` leaf overlap and `0` `code_head` overlap.
- **Task 1 (`T1`) labels & features:** Clean overall; `inv_is_retired` (`6.2%` pos vs `16.3%` active), `delete_only_all` (`37.7%` pos), `all_test_files` (`9.7%` pos), `all_doc_files` (`12.2%` pos), `any_code_file` (`19.0%` pos) behave sensibly.
- **Task 2 (`T2`) `attach` / `attach+author` reconstruction:** Confirmed `3/3` (`100%`) blind double-grader consensus match and `0` bugs in `score_t2_spot_audit.py` (independently recomputed `45/50`, $\kappa = 0.8006$; Grader A vs key `41/50`, $\kappa = 0.6400$; Grader B vs key `36/50`, $\kappa = 0.4400$).
- **Path hygiene:** `0` local user home paths across all 9 committed Phase 1 reports, scripts, manifest, and pre-registration files.

### 2.2 Exact Post-Fix Dataset Sizes (After B1 + B2 + B3)

Re-filtering the on-disk `6163bfc` JSONLs for B1 (`base_covered == True`), B2 (no `delete_only` positives), and B3 (excluding `261125-DEP-L20`):

| Split | Current (`6163bfc`) | Post-Fix Rows | Pos | Neg (Non-`deleteOnly` Neg) | Pos Rate | Leaves (`Pos Leaves`) |
|---|---:|---:|---:|---:|---:|---:|
| `t1_train` | 3,116 | 3,116 | 504 | 2,612 | 16.2% | 110 (`67`) |
| `t1_val` | 515 | 515 | 67 | 448 | 13.0% | 28 (`17`) |
| `t1_cal` | 1,639 | 1,639 | 273 | 1,366 | 16.7% | 75 (**`50`** → `2/51 = 0.0392`) |
| `t1_post_cutoff_blind` | 267 | **255** | **18** (`16` clean) | **237** | 7.1% | **17** (`6` high-sev, `5` clean) |
| `t1_rh_ood` | 49 | 49 | 24 | 25 | 49.0% | 16 (`3` item-clean) |
| `t2_train` | 9,514 | **8,484** | **1,386** | **7,098** (`5,807`) | 16.3% | 102 (`73`) |
| `t2_val` | 1,644 | **1,142** | **460** | **682** (`606`) | 40.3% | 26 (`23`) |
| `t2_cal` | 4,617 | **3,567** | **538** | **3,029** (`2,400`) | 15.1% | 76 (**`54`** → `2/55 = 0.0364`) |
| `t2_post_cutoff_blind` | 431 | **117** | **41** | **76** (`71`) | **35.0%** | **8** (**`4`** pos leaves!) |
| `t2_rh_ood` | 159 | 159 | 65 | 94 (`74`) | 40.9% | 8 (`6`) |

---

## 3. Non-Blocking Protocol & Modeling Tightenings (`protocols/pre_registration_plan002.md`)

Fold these into `protocols/pre_registration_plan002.md` when updating the Manifest/SHA-256 table after the rebuild:

1. **Fill in the `T2` CRC placeholder (§3.3, line `83`):** Replace literal `` `K_pos_leaves_cal_t2` `` with the exact locked integer **`54`** (1-miss Split CRC bound `2/55 = 0.0364 <= 0.05`, verified intact after B1+B2).
2. **Disclose `T2` `post_cutoff_blind` low-leaf-count power caveat (§3.4):** Once B1+B3 remove the `306` uncovered negatives and `DEP-L20`, `t2_post_cutoff_blind` has only **`8` leaves (`4` positive leaves, `71` non-`deleteOnly` negatives)**, and `36/41` (`87.8%`) of its positives come from one leaf (`261112-BUG-L14`). Report both `t2_val` (`23` pos leaves, `606` non-`deleteOnly` negs) and `t2_post_cutoff_blind` with exact Clopper-Pearson CIs, and note that `t2_val`'s `40.3%` pos rate reflects leaf-grouped variance (`261125-DEP-L1` `154/156` pos + `261124-EXP-L1` `87/141` pos landed in `val` under `T1`-stratified splitting).
3. **Strip `INV-XXXXXX` IDs from `T1` neural text inputs:** Across AR splits, `525` `inv_id`s naturally recur between `t1_train` and `t1_cal` (`100` between `t1_train` and `t1_post_cutoff_blind`) because long-lived AR invariants are touched across multiple leaves. Masking/omitting the literal `INV-XXXXXX` token from `inv_text` before feeding `ModernBERT` / `Qwen3` prevents ID memorization and improves zero-shot transfer to unseen invariants & RH OOD.
4. **Train/serve parity on `T1` `used_hitting_subset` (`build_upstream_hunk_dataset.py:481`):** `548/5,270` (`10.4%`) of pre-cutoff `T1` rows (including `82` positives) fell back to all hunks in the anchored file when `find_symbol_span` missed, whereas `curation_bundle/builder.py` uses exact tree-sitter linkage (`hasDiffHunks == false` triggers §2 Rule 2 `UNCERTAIN_VERIFY`). Do not expose `used_hitting_subset` to `T0-Struct` as a serving feature (or map strictly to `hasDiffHunks` parity).
5. **Lock exact `eval_max_length` per backbone & include Qwen3 chat-template tokens:** `pre_registration_plan002.md` §2 currently leaves "`4096` or `8192`" and "`8192` / `16384` / `32768`" open; pin the exact `train_max_length` and `eval_max_length` values before starting training, and make sure `Qwen3-Reranker-0.6B`'s overflow check (`> eval_max_length` → `UNCERTAIN_VERIFY`) counts the full formatted reranker prompt template (+~90–120 tokens), not just raw text.
6. **Note on `RH OOD` `item_clean` (`3/49` T1, `3/159` T2):** Verified why `item_clean` is `N = 3` on RH OOD — nearly all RH leaves were previously evaluated in Plan 001 `run004..run009` (`dev_inspected_registry.json`). Because Plan 002 trains strictly on AR pre-cutoff (`0` RH rows in `train`/`val`/`cal`), `rh_ood` is genuinely zero-shot for `T1`/`T2`; continue reporting both `all` (`49` / `159`) and `item_clean` (`3` / `3`), noting `item_clean` on RH is too small for standalone CIs.

---

## 4. Checklist to Clear `BLOCK` → Launch Phase 2 GPU Training Tonight

- [ ] Fix **B1** (filter `not base_cov` on `T2` negatives; drop constant `base_covered` from `features{}`), **B2** (skip `h["delete_only"]` on `T2` positives), and **B3** (check all commits in `clist`/`ccs` against `reg_commits` + add `261125-DEP-L20` to `EXCLUDED_POST_LEAVES` + bound multi-commit `mem_base..mem_head` to `clist` diffs).
- [ ] Re-run `build_upstream_hunk_dataset.py` and `audit_native_tokenizers.py` on the rebuilt `datasets/upstream_hunk_v1/` (re-sealing `MANIFEST.json` and `*.sha256`).
- [ ] Update `protocols/pre_registration_plan002.md` with the refreshed SHA-256 table, `K_pos_leaves_cal_t2 = 54`, pinned `train_max_length`/`eval_max_length`, and the §3 caveats.
- [ ] Once those 3 items are committed, **no further re-audit is required before kicking off the RX 7900 XTX training run** — just include the new commit hash & rebuilt `MANIFEST.json` summary in the Phase 2 handoff.
