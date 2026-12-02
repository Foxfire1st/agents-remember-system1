# Review of Gates 1, 3, 4 & `dataset_v4.1` (`DM-021` + `DM-022`) — Riemann Architect

- **Reviewer:** Riemann Architect (`98c9ab3e-ab72-448c-b7d0-614a8b8a127e`)
- **Inspected Artifacts:**
  - `reviews/datasets/dataset_v4.1/REVIEW_BRIEF.md`
  - Gate 1: `src/eval/check_leakage_ancestry.py`, `src/eval/freeze_holdouts.py`, `datasets/holdouts/{AR-BLIND-POST-EFC680322,RH-BLIND-POST-R18}.json`, `protocols/{protocol_ar,protocol_rh}.md`
  - Gate 4: `src/eval/{strict_scorer,product_baseline,telemetry}.py`
  - Gate 3: `datasets/dataset_v4.1/{MANIFEST.json, all_records.json, dropped_records.json, stratified_spot_check_100.json, work/mined_cross_id_adjudication_report.json}`
- **Overall Verdict:** **`CHANGES_REQUESTED`** *(Gate 3 `dataset_v4.1/` is **APPROVED / READY** for Gate 2 & training; Gate 1 `RH-BLIND-POST-R18` + `check_leakage_ancestry.py` and Gate 4 `strict_scorer.py`/`product_baseline.py` have a few small, concrete bugs that MUST be fixed before locking hold-outs and running Gate 5!)*

---

## 1. Gate 1 — Leakage Checker & Frozen Hold-Outs (3 Fixes Needed Before Final Lock)

### 1a. `RH-BLIND-POST-R18.json` Contradicts `protocol_rh.md`, Skips Ancestry Check, and Over-Repeats `INV-VGNZKV`
- **Excluding `14a` (`RH-R20a`, `f998b22`) is CORRECT:** Verified against `runs/20261201_run004_.../pack.json` — `run004` already evaluated `RH-R20a` (`6` items), `RH-R18` (`7` items), and `RH-R06-Stage00` (`8` items). Excluding `14a` from the blind hold-out is right.
- **BUG (Blocking — Blindness Contradiction):** `RH-HO-JOURNEY` (`9a1334fc7`, `5` items) is inside `RH-BLIND-POST-R18.json` tagged `"unseen_pre_r18"`, yet **`protocols/protocol_rh.md:14` explicitly classifies `9a1334f` (`RH-R07-Journey`) as already S1-inspected in `cross_repo_rh` (`DEV-S2-FIRST`, NOT pure `BLIND`)**!
- **BUG (Blocking — Ancestry Check Bypassed on RH):** `check_leakage_ancestry.py:143` guards `if repo_key == "ar" and cutoff_sha:`, skipping git ancestry checks entirely for `repo_key == "rh"`. That let `5` pre-`02aeddc1b` commits (`RH-HO-R05`, `RH-HO-JOURNEY`, `RH-HO-README`, `RH-HO-FIRSTPRIN`, `RH-HO-STAGE07`) sit inside a file named `RH-BLIND-POST-R18.json` (`cutoff_sha: "02aeddc1b"`).
- **Sampling Skew (`INV-VGNZKV` = 5/16 = 31.25% of RH Hold-Out):** `RH-HO-R05-4` (rev 1), `RH-HO-README-1` (2→3), `RH-HO-FIRSTPRIN-1` (3→4), `RH-HO-STAGE07-1` (4→5), and `RH-HO-L13a-1` (6→7) are **five items on the same single invariant `INV-VGNZKV`**.
- **Required Fix:**
  1. Remove `RH-HO-JOURNEY` (`9a1334fc7`) from the blind hold-out (keep it in `DEV-S2-FIRST`).
  2. Split cleanly into:
     - **`RH-BLIND-POST-R18.json`** (`4` strictly post-`02aeddc1b` items: `13a`, `13b`, `14b1`, `14b2`, with `check_leakage_ancestry.py` enforcing `not is_git_ancestor(repo, csha, "02aeddc1b")` + explicit `excluded_dev_commits: ["f998b22"]`), AND
     - Optional separate **`RH-ZERO-SHOT-PRE-R18-UNSEEN.json`** (untouched pre-R18 leaves like `RH-HO-R05` + at most `1` `INV-VGNZKV` update, or deduplicated `<= 1` update per `inv_id`), reporting cluster-bootstrap by `inv_id`.

### 1b. `freeze_holdouts.py` Never Persists `target_origin` / `max_cos_vs_train` + Still Points Default to `dataset_v4`
- Look at `freeze_holdouts.py:241–247`: the comment promises to embed `target_origin` and `max_cos_vs_train` into the frozen `.json` manifests, then skips writing them — neither field exists in `AR-BLIND-POST-EFC680322.json` or `RH-BLIND-POST-R18.json`, so downstream evaluators cannot directly stratify `unseen_target_only` vs `all_targets` from the frozen manifest!
- Also update `DS_V4` in `freeze_holdouts.py:40` and `--dataset` default in `check_leakage_ancestry.py:215` to `datasets/dataset_v4.1/all_records.json` (and compute/embed `target_origin` + `max_cos_vs_train` against `v4.1` before locking `.sha256`).
- Minor edge case in `freeze_holdouts.py:177`: `existing_fams` checks `any(f in fl for fl in pre_fams.values())` (misses live empty families in `base_sha`); check `f in pre_live_fams` instead.

---

## 2. Gate 4 — `strict_scorer.py`, `product_baseline.py`, `telemetry.py` (Concrete Bugs Found)

### 2a. `src/eval/strict_scorer.py`
1. **BUG (Line 329 — `paired_mcnemar` tie bug!):**
   - `chi2 = ((abs(b - c) - 1) ** 2) / (b + c)` produces `chi2 = 1/(b+c) > 0` whenever `b == c > 0` (exact tie!) because `(-1) ** 2 = 1`!
   - **Fix:** Use `max(0.0, abs(b - c) - 1.0) ** 2 / (b + c)`, **and** add exact two-sided binomial McNemar `p_exact` (`min(1.0, 2 * sum(comb(n, k) for k in range(min(b, c) + 1)) / 2**n)`) since hold-out suites have `b + c < 25`.
2. **Missing `SKIP_DUPLICATE` diagnostic (Line 173):**
   - Keep `strict_action_target` strict (`UPDATE_EXISTING` / `SUPERSEDE_EXISTING`), **and** add explicit `skip_duplicate_on_update` + `skip_duplicate_exact_target` diagnostic counters so `RH-R18 r2`-style `SKIP_DUPLICATE` decisions on an exact target aren't conflated with wrong-target hallucinations.
3. **Missing enum / null-pair checks (Lines 191–195):**
   - Catch invalid `pred_action` / `pred_fam_action` strings and the case `pred_fam_action is None and pred_fam is not None` in `family_action_consistency_violations`.

### 2b. `src/eval/product_baseline.py`
1. **RH `routes: ["."]` blind spot (Line 82):** Because all 4 `ar-rh-proof-skeleton` families use `routes: ["."]` (AR 3.1.1 `R04.1/R04.2`), `file_to_fams` is completely empty on RH; on brand-new files (`shared_files == 0`), Arm A2 gets `0` families even though live AR `knowledge_read(impact)` surfaces root-routed families. Include root-routed `"."` families (capped, e.g., when total live families `<= 12` or matching live `knowledge_read` semantics) so Arm A2 is not artificially handicapped on RH.
2. **FTS5 token selection & signed BM25 display (Lines 158–160, 209):**
   - Sorting solely by `(-len(w), w)` with `[A-Za-z0-9_]{3,}` favors generic long English words over short code/domain tokens (`SVG`, `DAG`, `CLI`, `PR`, `WAL`, `RH`, `id`). Prioritize code/CamelCase/snake_case/UPPER identifiers alongside longer words (e.g., up to 24 OR terms).
   - SQLite `bm25()` is **negative** (more negative = stronger match). Formatting `bm25=-12.4` risks confusing Flash-Lite; render as `fts_rank=#1 (bm25_mag=12.4)` instead.

### 2c. `src/eval/telemetry.py`
- Add `prompt_sha256: str | None = None` and `model_checkpoint_sha256: str | None = None` to `RunRecord` (required by `protocol_ar.md:47`), and in `assert_valid_for_comparison()` enforce non-empty `holdout_sha256` on blind runs.

---

## 3. Gate 3 — `datasets/dataset_v4.1/` (**APPROVED / READY**)

- **Structural checks verified:** `973` active (`train` `440/268`, `val_hist` `53/48`, `val_live` `42/122`), `val_live` 100% byte-identical to `v4-final` (`9c1e362423a9`), `0` across all 5 split overlaps, `0` cluster conflicts, `0` unaudited revisions `< 0.75` cos, honest `dual-order Gemini` provenance.
- **All `17/17` newly added `V41-XID-*` train positives verified clean (`17/17` keep as `1`):**
  - `8` `hist_retire` pairs (`0001, 0002, 0007, 0009, 0012, 0014, 0016, 0017`) are clean duplicate/consolidation equivalences.
  - `9` `explicit_supersedes` pairs (`0003, 0004, 0005, 0006, 0008, 0010, 0011, 0013, 0015`) are genuine `weakness-statement ↔ fixing-invariant` contradictions (`cos 0.54–0.88`) — super high-value real diff-ID `SAME_GUARANTEE_TARGET` training signal!
- **The `2` dropped risk revisions:**
  - `V4R2-TRN-0103` (`INV-7V4K9G 2→3`, `val_hist`, `cos=0.749`): **Keep dropped (`-1`)** — text-only scope genuinely diverges without curator context.
  - `V4R2-TRN-0142` (`INV-BS7TH8 1→2`, `train`, `cos=0.9666`): **Prefer restoring to `1`** (it's a pure `task-bound → document-bound (sprint or standalone master)` rename/generalization with an identical second clause — exact rename-resilience we need on RH `Abitur → First-Principles`!). However, keeping it dropped as `-1` (never `0`) is non-blocking if you prefer strict adherence to the text-only adjudication rule.
- **`stratified_spot_check_100.json`:** Well-balanced (`63` train / `30` `val_live` / `7` `val_hist`, `63` pos / `37` neg, including `30` `hist_transition` and `10` `V41-XID-*`). Good to go!

---

## 4. Gate 5 Pre-Registration Check (Endorsed with 2 Guardrails)

The 4 planned `dataset_v4.1` training ablations (`v4.1` full vs `no unaudited revs` vs `same-ID capped <= 50%` [consider also testing `2x–3x` loss weight on the `33` real diff-ID positives] vs `+/- 17 dissent`) directly test every Grok hypothesis. Before running on GPU, lock these two pre-registered rules:
1. **Model/ablation/threshold selection strictly on `val_live`** (primary: `val_live` F1 + Balanced Accuracy with 95% cluster-bootstrap CI vs `76.8%` acc / `0.50` F1 cosine baseline; `val_hist` diagnostic only; zero peeking at `AR-BLIND` or `RH-BLIND`).
2. **Product-baseline win criteria (Arm B System 1 vs Arm A2 Product Baseline on frozen blind hold-outs):**
   - **Hard safety parity:** `0` retired/hallucinated ID violations (no worse than Arm A2).
   - **Primary win:** Superior `Strict Action+Target` on `AR-BLIND` (reporting **both** `all_targets` and `unseen_target_only` with exact McNemar `p` + cluster-bootstrap CI) AND non-inferior on `RH-BLIND` (`post_r18` + zero-shot unseen, with no regression on `Existing Family Exact`), **or** matched accuracy with significant uncached-token / wall-clock reduction.
