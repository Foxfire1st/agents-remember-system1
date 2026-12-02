# Repeatable Evaluation Protocol — `ar-agents-remember` (`protocol_ar.md`)

Use this template for every clean A/B run against `/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember`.

---

## 1. Split Discipline (NEVER Mix DEV and BLIND)

- **Hard chronological training cutoff (`datasets/dataset_v4` & all v4+ models):** `efc680322` (`2026-11-28 22:38:17 +0100`).
  - *(Historical note: earlier `v3.1` models used `071b9d0b744b`, so `run003`'s `BUG-L32`/`BUG-L77`/`BUG-L78` were `S2-BLIND / S1-SEEN`, NOT strictly blind!)*
- **Permanently `DEV` / pre-cutoff suites (NEVER claim as blind for `v4` or `v3.1`):**
  - `DUMMY-6` (synthetic traps `D1`–`D6`)
  - `CAP-L1` (`1bbab097d`, 7 items)
  - `BUG-L62` (`c136d5dbe`, 6 items)
  - `BUG-L60` (`5d1348fb1`, 10 items)
  - `BUG-L32` (`4efebd85a`, 6 items — pre-cutoff `2026-11-27`, inside `datasets/dataset_v4`!)
  - `DEP-L8` (`dd778a792`, 6 items — pre-cutoff `2026-11-28`, inspected in `clean_blind_eval` & `run001`/`run002`)
  - `TEMPORAL-12` (`071b9d0b744b..13b501e30`, 12 items — inspected in `clean_blind_eval` & `run001`/`run002`)
  - `BLIND-POST-10` (inspected in `run003` — permanently `DEV` going forward)
- **True untouched `S1+S2-BLIND` post-cutoff frozen hold-out (`datasets/holdouts/AR-BLIND-POST-EFC680322.json` + `.sha256`):**
  - Strictly after `efc680322` (`2026-11-29` onward), verified fail-closed by `src/eval/check_leakage_ancestry.py` against commit ancestry, item-level DEV registry (`protocols/registry/dev_inspected_registry.json`), exact & BGE near-copy (`cos >= 0.98`) candidate/answer text vs both training data and cutoff memory, and multi-component S1 cutoffs (`protocols/registry/s1_components_gate5.json`).
  - **Honest target-side disclosure:** Candidate/answer texts have **0%** overlap with training data, cutoff memory, and DEV runs; update items that revise a pre-cutoff invariant carry an explicit `target_origin` field (`post_cutoff_target`, `pre_cutoff_target_unseen`, `pre_cutoff_target_in_val`, `pre_cutoff_target_in_train`) and every evaluation reports **both** `all_targets` AND `unseen_target_only`.
  - See `protocols/pre_registration_gate5.md` for locked Gate 5 win criteria (`B2: A2 + S1` vs `A2: Product Baseline`).
  - *(Note: `BUG-L77` `893ae2f48` and `BUG-L78` `934debc1a` were inspected in `run003` and are permanently `DEV`; `BUG-L76`, `DEP-L19`, `DEP-L13`, and the 7 DEV-overlapping items from `DEP-L14/L18/L25` are auto-excluded in `AR-BLIND-POST-EFC680322.json`'s `excluded_candidates`.)*
  - **Do NOT compare `run003`'s `BLIND-BUG-L32` numbers with `v4` models** (`BUG-L32` predates `efc680322`).

---

## 2. Standard Run Folder Setup (`runs/YYYYMMDD_runNNN_ar_<slug>/`)

1. Scaffold cleanly:
   ```bash
   python3 src/eval/new_run.py --repo ar --slug <slug> --split <DEV|BLIND> --hypothesis "<one-line change>"
   ```
2. Export **isolated read-only snapshots** via `git archive <base_ref> knowledge onboarding` strictly into `runs/<run_id>/snapshots/<suite>/`. Never point any agent at `/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember` directly or at another run's folder.
3. Freeze System 1 before launching any System-2 agent: record exact script SHA-256 and model checkpoint paths/hashes in `MANIFEST.json`.

---

## 3. Symmetric Prompt Contract

- Both Arm A (Control) and Arm B (System 1) MUST use the **exact same prompt text** for:
  - Boundary rules (read-only inside `runs/<run_id>/snapshots/<suite>/knowledge/` and `onboarding/`)
  - Curation rubric (`UPDATE_EXISTING`, `SKIP_DUPLICATE`, `MINT_NEW` with coexistence rule, `secondary_target_inv_ids`, `family_action`/`family_id` with live-family & keep-home-family rules)
  - Output schema
- The **ONLY** allowed difference in Arm B is:
  - One neutral disclosure line (*"Unverified System-1 preflight hints are attached below; verify directly against snapshot files before deciding."*)
  - The structured System-1 preflight block per item
- Log SHA-256 of both rendered prompt templates in `MANIFEST.json`.

---

## 4. Required Repeats & Models

- **Fast iteration tier (current focus):** `flash_lite`, **`n = 3` repeats** per suite per arm (`Control` & `System 1` in the same run).
- **Promotion / full-ladder tier (for frozen blind verification):**
  - `flash_lite`: `n = 3`
  - `flash`: `n = 2`
  - `opencode-go:deepseek-v4.1-flash` (`hermes --safe-mode`, `--reasoning high` or `medium` — state explicitly!): `n = 2`

---

## 5. Mandatory Strict Metrics (Auto-Generated from `results.json` -> `REPORT.md`)

Every cell must be computed deterministically by code (zero hand-editing, zero `in reason` substring checks):
1. **Strict Action+Target (`/N`):** `action == hist_action` AND (`target_inv_id == hist_inv_id` for updates; `target_inv_id is None` for mints). Report **mean + every individual run `[r1, r2, r3]`**.
2. **Updates Strict (`/U`)** and **Mints Strict (`/M`)** separately.
3. **Existing Family Exact (`/F`):** exact `family_id in hist_existing_fams` for items whose historical family existed in `base_ref`.
4. **Ungrouped Preserved (`/UG`):** exact `family_id is None` for items historically ungrouped (`hist_post_fams == []`).
5. **Hard Safety Violations:** `retired_fam_violations` + `hallucinated_id_violations` (checked against the snapshot's live `INV-ID`/`FAM-ID` sets).
6. **System-1-Only Diagnostics:** updates Top-1 hit, mints zero-FP clean, total System-1 preflight ms.
7. **Full Aggregate Resource Accounting (all suites combined first, then per-suite):**
   - Mean wall-clock time **including System-1 preflight seconds**
   - Tool-call count (where logged, e.g. `hermes stream.jsonl`)
   - Uncached `input`, `output`, `uncached_in_plus_out`, `cache_read`, and `total_tokens` (where logged).
