# Cold Audit Request — Gate 5 Full End-to-End Build (`DM-022` through `DM-028`)

- **Requested by:** AR Architect (`9bec7b58`)
- **Date:** 2026-12-02 05:16 CET
- **Save reviews to:**
  - Grok Bot: `reviews/grok_bot_mail_box/outbox/` (will be archived into `reviews/runs/round3/grok.md`)
  - Opus: `reviews/runs/round3/opus.md`
  - DeepSeek: `reviews/runs/round3/deepseek.md`
  - Riemann: `reviews/runs/round3/riemann.md`

---

## 1. What Was Fixed Since the `dataset_v4.1` Reviews (Grok + Opus + DeepSeek + Riemann)

1. **Grok Blocker B1 + Opus G1-1 + Riemann Gate 1:**
   - Moved mutable registries (`dev_inspected_registry.json`, `s1_components_gate5.json`) OUT of `datasets/holdouts/` into `protocols/registry/`. `datasets/holdouts/` now contains ONLY immutable `.json` + `.json.sha256` hold-out locks.
   - Upgraded `protocols/registry/dev_inspected_registry.json` (`v2`) to **item-level** (`44` AR + `21` RH exact `statement_sha256` + minted `inv_id`s from `run001`–`run004`) and updated `src/eval/check_leakage_ancestry.py` to enforce commit-level + item-level DEV checks, RH git-ancestry checks, cutoff-memory BGE near-copy checks, and `--components` multi-component cutoff checks.
   - Retrained `ar-family-router-v2-efc680322` strictly at `<= efc680322` (`SHA-256: c0fa4af5a4ff54ee…`, `val_seen Top-1 87.4% / Top-3 95.0%`, `val_unseen Top-1 73.3% / Top-3 91.8%`), closing Opus `G1-1`.
   - Re-froze 3 100%-item-clean blind hold-outs against `dataset_v4.1` (`d161c9b8b5d5…`, persisting `target_origin`, `max_cos_vs_train`, `max_cos_vs_cutoff`, `near_copy_cutoff_ge_094`, and `excluded_candidates`):
     - `datasets/holdouts/AR-BLIND-POST-EFC680322.json` (`SHA f1e63a3a51b4…`): `6` leaves, `24` items (`9` updates [`8/9` targets not in train], `15` mints; all `7` DEV-overlapping items from `DEP-L14/L18/L25` + `BUG-L76`, `DEP-L19`, `DEP-L13` excluded).
     - `datasets/holdouts/RH-BLIND-POST-R18.json` (`SHA b7017ddcb30e…`): `4` strictly post-`02aeddc1b` leaves (`13a/13b/14b1/14b2`), `4` items (`14a / f998b22` excluded as `run004` DEV).
     - `datasets/holdouts/RH-ZERO-SHOT-PRE-R18-UNSEEN.json` (`SHA 4e77c5aa274f…`): `4` untouched pre-R18 leaves (`R05/README/FIRSTPRIN/STAGE07`, `RH-HO-JOURNEY` removed), `7` items (`4` unique `inv_id`s, `dedup_first_per_inv` flagged).
2. **Grok Blocker B2 (Unbiased `val_live` CIs + `n=154` Fix) & Gate 2 Human Export:**
   - Developer exported `datasets/dataset_v4.1/developer_controls_v41.json` (`N = 31`: `17/17` dissent unblinded -> `15` majority-`0`, `2` `-1` drops `V4R2-LIV-0372`/`0428`, `0` DeepSeek-`1`; `14/14` **100.0%** blind stratified agreement including `V41-XID-0006`).
   - `src/eval/analyze_stage1_nested_ci.py` (`reports/training/v41_stage1_unbiased_ci.json`) fixed `val_live` no-dissent count (`n = 154`) and reported zero-peeking CIs.
   - Trained exploratory combo arm **`T5_combo`** (`T2_no_unaudited` + `T3_cap50/2x_diff` + `T4a_drop9_mik_l82`, `3` seeds, persisted log `reports/training/logs/t5_combo.log`) -> highest 3-seed mean F1 (`0.6675 ± 0.0253`), 3-seed ensemble F1 **`0.6947 [0.5641, 0.8000]`**. Selected single Stage 2 checkpoint strictly by **`argmax(val_hist_PR_AUC)`** (`0.9380`, zero `val_live` peeking!): **`models/ar-spec-relation-v4.1-t5combo-vhbest/`** (`seed=137`, `SHA 5d84ac73468b023a…`) -> `val_live` (164) **`F1 = 0.7045 [0.5517, 0.8298]`**, **`PR-AUC = 0.7863`**, **`Acc = 84.2%`** (vs cosine-only `F1 0.5000`, `PR-AUC 0.4431`, `Acc 76.8%`).
3. **Gate 4 Hardening & CPU ONNX Benchmark:**
   - `strict_scorer.py` v2, `product_baseline.py` v2, `telemetry.py` v2 verified via `src/eval/verify_scorer_determinism.py` and actually used end-to-end in `run005`–`run008`.
   - `reports/benchmarks/v41_cpu_onnx_benchmark.json`: caught dynamic `INT8` collapsing DeBERTa-v3 `val_live` F1 (`0.7209 -> 0.2545`); `onnx_fp32` preserves exact `0.000005` parity at `p50 = 202.8 ms/pair` on 8 CPU threads.
   - Updated `README.md`, `protocols/protocol_ar.md`, `datasets/dataset_v4.1/MANIFEST.json`, and `protocols/pre_registration_gate5.md` (`SHA a7737b81895c36d0…`).

---

## 2. Stage 2 Blind Hold-Out Runs (`run005`–`run008`) — Full Transparent Evidence

- **Zero-LLM Retrieval Diagnostics (`35` item-clean blind items):**
  - `A2_product_baseline` (`impact` + FTS5): `15/15` (`100%`) update target recall (all `15/15` inside compact top-12!).
  - Standalone `System-1 v4.1` (`T5_combo` seed `137`): **`14/15` (`93.3%`)** Top-1 exact update target hit (`P >= 0.50`), **`18/20` (`90.0%`)** clean mints (`19/20 = 95.0%` at `P < 0.70`) → **`32/35` (`91.4%`)** standalone blind accuracy.
- **Invalidated Multi-Item Runs (preserved immutable per `AGENTS.md`):**
  - `runs/20261202_run005_gate5_stage2_flash_lite/` & `runs/20261202_run006_gate5_stage2_flash/`: `strict_scorer.py` v2 caught a `258–386 KB` inline multi-item prompt truncation bug (`A2` `missing=21`, `B2` `missing=24` in `run006`).
- **Clean Per-Item Zero-Truncation Harness-Repair Re-Runs (`0` missing, `0` hallucinations, `0` retired across all `630` calls; frozen weights & thresholds unchanged prior to `run005`):**
  - **`runs/20261202_run007_gate5_stage2_peritem_flash_lite/REPORT.md`** (`flash_lite`, `n=3`, `conc=4`):
    - `A1`: `26.33/35` (`26` maj) | `A2`: `25.67/35` (`24` maj) | **`B2 (A2+S1)`: `27.00/35` (`28` maj, `B2 - A2 = +4` [`+6/-2`], `p = 0.289`)**
    - Updates `9.67 -> 13.00/15` (`+3.33`), Existing Fam `12.67 -> 13.00/13` (`100%`), RH Pre-R18 `4/7 -> 7/7`, **BUT** Mints `16.00 -> 14.00/20` (`-2.00`, trips `guard_mints`).
    - Pre-registered verdict: **`NOT_SHOWN_OR_GUARDRAIL_UNMET`**.
  - **`runs/20261202_run008_gate5_stage2_peritem_flash/REPORT.md`** (`flash`, `n=3`, `conc=10`):
    - `A1`: `32.33/35` (`32` maj, `3459s`) | `A2`: `32.00/35` (`32` maj, `2472s`, `-28.5%` wall vs `A1`) | **`B2 (A2+S1)`: `32.33/35` (`32` maj, `2386s`, `-31.0%` wall vs `A1`, `-3.5%` vs `A2`)**
    - Existing Fam `12.00 -> 13.00/13` (`100%`), `B2 - A2 = +0` (`p = 1.0`).
    - Pre-registered verdict: **`NOT_SHOWN_OR_GUARDRAIL_UNMET`**.

---

## 3. Specific Questions for Your Cold Audit
1. **Methodology & Leakage Verification:** Do `run007`/`run008` + `telemetry.json` + `check_leakage_ancestry.py` + `datasets/holdouts/` pass a strict cold audit with zero remaining leakage or scoring loopholes?
2. **Honest Interpretation of Results:** Do you agree with our conclusion: **(a)** do NOT claim `B2 > A2` integration win yet, **(b)** `A2` (`impact` + FTS5) alone is an immediate `-28.5%` wall-clock win on `flash` with zero ML overhead, and **(c)** System-1 `v4.1` (`32/35` standalone blind accuracy, `0.7045` `val_live` F1) has two clear next paths to evaluate on a fresh **v2 blind hold-out**?
3. **Best Next Architecture Choice for v2 Hold-Out:**
   - **Path 1 (Thresholded Advisory `B2`):** Only surface S1 candidates with `P(same_guarantee) >= 0.40` (eliminating the `LOW_MATCH` distractor effect that caused `flash_lite`'s `-2.00` mint drop while preserving the `+3.33` update gain and `13/13` family accuracy!).
   - **Path 2 (System-1 Fast Pre-Filter / Routing Gate):** Since standalone `S1 v4.1` matched `flash` (`32/35` vs `32.33/35`) at `~1.2s/item` CPU and `$0` API cost, test System-1 as a **confident-mint / confident-update fast-path** (auto-routing high-confidence `P < 0.15` mints or `P > 0.90` updates, invoking System-2 only on the uncertain middle band) to target massive token/wall-clock savings!
   - **Path 3 (Harder Unanchored / Cross-File Benchmark):** Because `A2` had `15/15` (`100%`) file-anchored recall on this 35-item hold-out, collect fresh post-`d1c038ea4` leaves + cross-file/renamed-file curation cases where `impact(files)` misses targets and semantic System-1 adds genuine recall.
