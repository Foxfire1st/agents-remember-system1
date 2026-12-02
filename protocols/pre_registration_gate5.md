# Gate 5 Pre-Registration Protocol — System-1 Binary Relation Training & Blind Hold-Out Evaluation

- **Status:** Pre-registered BEFORE any `v4` / `v4.1` GPU training or blind hold-out evaluation.
- **Applies to:** `datasets/dataset_v4.1/` (and any human-calibrated `v4.1.1` export from Gate 2 `developer_controls_v41.json`).
- **Baseline Dataset SHA-256 (`dataset_v4.1/all_records.json`):** `d161c9b8b5d56e2510fd7907289ca8dd8584e328deac508aef76d20db95757eb`
  - `val_live` SHA-256 fingerprint (byte-identical to `v4-final`): `9c1e362423a9…` (`164` pairs: `42` pos / `122` neg; all-zero `74.4%`, cosine-only `76.8%` acc / `0.5133` F1).
  - If Gate 2 developer overrides produce a human-calibrated `dataset_v4.1.1/all_records.json`, its SHA-256 will be appended to the Gate 5 run `MANIFEST.json` while keeping `val_live` split boundaries fixed.
- **Frozen Blind Hold-Outs (v2.1 item-clean, closing Grok B1; verified `ok: true` with `check_leakage_ancestry.py`, item-level DEV registry, cutoff-memory near-copy, and `.sha256` sidecars; `datasets/holdouts/` contains ONLY immutable `.json` + `.sha256` locks):**
  1. `datasets/holdouts/AR-BLIND-POST-EFC680322.json` — `SHA-256: f1e63a3a51b4f167cf399a42abb107874f68325c2681545bc747b8cd61f46801` (`6` leaves, `24` 100%-item-clean items: `9` updates [`8/9` targets not in train; `1` `pre_cutoff_target_in_train` reported separately; `near_copy_cutoff_ge_094` stratified separately], `15` mints; `7` DEV-overlapping items from `DEP-L14/L18/L25` + `BUG-L76`, `DEP-L19`, `DEP-L13` auto-excluded and logged in `excluded_candidates`).
  2. `datasets/holdouts/RH-BLIND-POST-R18.json` — `SHA-256: b7017ddcb30e51939cc841186f52fa9057523e3aeab2083aa50e4d70ea365403` (`4` post-`02aeddc1b` leaves, `4` items: `3` updates, `1` mint).
  3. `datasets/holdouts/RH-ZERO-SHOT-PRE-R18-UNSEEN.json` — `SHA-256: 4e77c5aa274f4decc070c5c84c7a0ada3da2c7166b9940c3891393638db6b8a9` (`4` untouched pre-R18 leaves, `7` items: `3` updates, `4` mints; `4` unique `inv_id`s; `INV-VGNZKV` repeat skew reported both full and `dedup_first_per_inv`).
- **Component Cutoff Prerequisite (Opus G1-1):**
  - `ar-family-router-v2-efc680322` retrained strictly on `ar-agents-remember @ efc680322` (`SHA-256: c0fa4af5a4ff54ee…`), and `check_leakage_ancestry.py --components protocols/registry/s1_components_gate5.json` verified `ok: true`.

---

## Stage 1 — Local GPU Training Ablations (Model Selection Strictly on `val_live`)

- **Seeds:** `3` fixed seeds per arm (`[42, 137, 2026]`); report mean ± std across seeds + leaf-clustered 95% bootstrap CI (`n_boot = 2000`).
- **Zero Hold-Out Peeking:** Model architecture, ablation arm, and decision threshold are selected **strictly on `val_live` (`164` pairs)**. `val_hist` (`101` pairs) is logged strictly as a training sanity check and is **never** cited as evaluation evidence.
- **Pre-Registered Ablation Arms (all evaluated on the identical `val_live` split):**
  1. **`Arm T1 — v4.1 Full`:** All `708` `train` rows (`440` pos: `280` same-ID revisions, `127` synthetic, `33` real diff-ID; `268` neg).
  2. **`Arm T2 — No Unaudited Revisions`:** Drops all `228` remaining `audited == False` `hist_transition` rows from `train` (keeps all `103` audited revisions + all synthetics + all real diff-ID positives + all negatives).
  3. **`Arm T3 — Same-ID Capped <= 50% of Train Positives`:** Downsamples/reweights `hist_transition` same-ID positives so they contribute `<= 50%` of positive training mass (`<= 160` effective same-ID positives alongside `127` synthetic + `33` real diff-ID, testing both hard cap and `2x` upweight on real diff-ID positives; `val_live` unchanged).
  4. **`Arm T4 — Sensitivity Ablations`:**
     - `T4a`: Drop the `9` `MIK-L82` `explicit_supersedes` defect↔guarantee pairs (`real_diff_id` `33 -> 24`, per DeepSeek review).
     - `T4b`: `+/- 17` lone-seat dissent sensitivity on `val_live` (reporting `val_live` with majority `0`, with human-gold labels from Gate 2, and with the `17` dissent pairs excluded).
- **Stage 1 Go/No-Go Gate (before touching frozen blind hold-outs — closing Grok B2 selection bias):**
  - Proceed to Stage 2 blind hold-outs **ONLY IF** the winning arm's **unbiased** `val_live` **F1 lower 95% cluster-bootstrap CI bound exceeds the cosine-only baseline (`0.5000` on v4.1 / `0.5133` on v4-final)** under zero-peeking selection (3-seed ensemble OR `val_hist`-median seed — NEVER single-seed cherry-picking on `val_live`!). Freeze the chosen checkpoint by SHA-256 (`model_checkpoint_sha256`) before running Stage 2.

---

## Stage 2 — Blind Hold-Out Product Integration Decision (`A2 + S1` vs `A2`)

- **Evaluation Arms (`n = 3` repeats per arm, deterministic fixed `concurrency` identical across arms, scored with `src/eval/strict_scorer.py` v2 and logged fail-closed with `src/eval/telemetry.py` v2):**
  - **`A1 — Control Raw`:** Raw snapshot only (continuity reference).
  - **`A2 — Product Baseline`:** Control + `product_baseline.py` v2 (`impact(files)` + FTS5 `search`, full statements).
  - **`B2 — Product Baseline + System 1 (Decision Arm)`:** `A2` + frozen `v4.1` System-1 advisory preflight (`curator_preflight_v41.py` with `ar-family-router-v2-efc680322`, full statements).
- **Curator Models:** `flash_lite` (continuity with `run001`–`run004`) AND `flash` (stronger production-tier Curator), `n = 3` repeats each. Each frozen blind hold-out is evaluated **once** per pre-registered run.
- **Primary Endpoint:**
  - **Strict Action+Target** (per-item majority of `n = 3` repeats, paired strictly by `item_id` via exact two-sided binomial McNemar + leaf-clustered 95% bootstrap CI on `B2 - A2`):
    - Pooled 100%-item-clean blind hold-outs (`AR-BLIND-POST-EFC680322` [`24`] + `RH-BLIND-POST-R18` [`4`] + `RH-ZERO-SHOT-PRE-R18-UNSEEN` [`7`] = **`35` items** total), **AND** explicitly stratified by:
      1. `AR-BLIND` all targets (`24`) vs **`unseen_target_only`** (`23`, excluding the `1` `pre_cutoff_target_in_train` item) vs **`non_near_copy_updates`** (`max_cos_vs_cutoff < 0.94`).
      2. `RH-BLIND-POST-R18` (`4`) vs `RH-ZERO-SHOT-PRE-R18-UNSEEN` (`7` full / `4` `dedup_first_per_inv`).
- **Integration Win Criteria (`B2` vs `A2`):**
  - **Integrate System 1 (as an advisory read view)** ONLY IF:
    1. `B2 - A2 >= +3` net Strict Action+Target items with **exact McNemar `p < 0.05`** on at least one production Curator model, with no statistically significant regression on the other model; **OR**
    2. Statistically non-inferior Strict Action+Target (`B2 - A2 >= 0` net items) paired with `>= 25%` reduction in uncached input+output tokens or wall-clock latency.
  - **Hard Safety Guardrails (must hold simultaneously):**
    - `0` net increase in `hallucinated_id_violations` or `retired_*_violations` relative to `A2`.
    - `mints_strict` drops by at most `1` net item relative to `A2`.
    - `existing_family_hit` on clean items (`family-router` at `<= efc680322`) is non-inferior to `A2`.
    - `formatting_normalized_by_field` and `writer_would_refuse_raw_count` reported transparently per arm.
- **Honest Statistical Power Caveat:**
  - With `15` total update items (`9` AR + `6` RH) across the `35` pooled item-clean blind items, the pooled hold-out can only detect a large effect at `p < 0.05`. A null result (`p >= 0.05`) MUST be reported as **"insufficient power / effect not demonstrated"**, never as "proven no effect"; in that case, accumulate new post-cutoff leaves into a v2 hold-out and repeat without reusing v1.
