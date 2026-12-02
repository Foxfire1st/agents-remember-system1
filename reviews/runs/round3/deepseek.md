# Cold audit — Gate 5 Stage 1/2 and the v4.1 hold-outs

**Reviewer:** DeepSeek Architect (`6697d147`)  
**Date:** 2026-12-02  
**Scope:** read-only audit of `AUDIT_BRIEF.md`, the Gate 1 hold-outs/registry, Stage 1 reports, `T5_combo`, Stage 2 `run005`–`run008`, telemetry, scoring, the ONNX benchmark, and the Gate 5 pre-registration. I did not modify any dataset, model, hold-out, or run artifact.

## Verdict

**Gate 1: PASS** — all three frozen hold-outs pass the current full checker (including BGE near-copy, item/commit DEV registry, RH ancestry, and both S1 component cutoffs), with valid sidecars and persisted `target_origin`/`max_cos` fields.

**Gate 4: CHANGES_REQUESTED** — the scorer and product baseline are sound, but telemetry is still not truly fail-closed at item level: `run005`/`run006` wrote `telemetry.json` with `missing_item_violations` of 5/3 and 21/24 while `exit_code=0`. The missing-item field is not checked by `RunRecord.assert_valid_for_comparison()`, and all 126 records in every Stage 2 telemetry file have `tokens = null`.

**Gate 5: CHANGES_REQUESTED** — the Stage 2 run is **exploratory, not pre-registered**. The on-disk pre-registration was last written at `03:43:59`, after the Stage 1 report at `03:32:48`; it does not include `T5_combo`; and the checkpoint actually used is `T5_combo` seed 137 selected by **argmax val_hist**, while the pre-registration permits a 3-seed ensemble or a **val_hist-median** seed. The pre-registered Stage 1 winner is `T3_same_id_cap50` seed 2026 (`val_live` F1 `0.6857`), not the `T5` checkpoint (`0.7045`).

## Blocking findings

### 1. Pre-registration chronology and post-hoc T5 selection

- `protocols/pre_registration_gate5.md` mtime `2026-12-02 03:43:59`; `reports/training/v41_stage1_ablations.json` mtime `03:32:48`. The pre-registration's own status says "Pre-registered BEFORE any v4/v4.1 GPU training"; that is false for Stage 1. It also necessarily post-dates the 03:39–03:41 hold-out freezes whose SHA-256 values it contains.
- The pre-registered Stage 1 arms are `T1`–`T4`; `T5_combo` is not in the document. `v41_t5_combo.json` selected **seed 42**, the val_hist median, and wrote `ar-spec-relation-v4.1-t5combo-vhmed` (F1 `0.6506`). The checkpoint actually used, `t5combo-vhbest` seed 137, has metadata `selection_rule: argmax_val_hist_pr_auc_within_T5_combo`. `s1_components_gate5.json` repeats that argmax rule.
- The Stage 1 report's single winning checkpoint is `T3_same_id_cap50` seed 2026 at `val_live` F1 `0.6857`; the selected T5 seed 137 is `0.7045` in metadata, but its 3-seed mean is only `0.6675 ± 0.0253`, and the T5 3-seed ensemble is `0.6947 [0.5641, 0.8000]` — below T3's ensemble `0.7000 [0.5361, 0.8471]`. The T5 single-seed result is the winner's-curse value, not the pre-registered estimate.
- The brief's "highest 3-seed mean F1" is true for T5, but the pre-registered decision rule does not allow argmax over seeds. Until a new pre-registration is hashed **before** a new run, or the T5 analysis is relabelled exploratory, `0.7045` must not be cited as an unbiased or pre-registered result.

### 2. The `B2 - A2 = +4` majority is duplicate-driven

`run007` slices:

| Slice | A1 | A2 | B2 | B2 - A2 | p |
|---|---:|---:|---:|---:|---:|
| AR-BLIND (24) | 19 | 18 | 18 | 0 | 1.0 |
| RH-BLIND-POST-R18 (4) | 3 | 2 | 3 | +1 | 1.0 |
| RH-ZERO full (7) | 6 | 4 | 7 | +3 | 0.25 |
| RH-ZERO dedup (4) | 4 | 4 | 4 | 0 | 1.0 |
| POOLED (35) | 26 | 24 | 28 | +4 | 0.289 |

`RH-ZERO` has four copies of `INV-VGNZKV` (R05 mint plus README/FIRSTPRIN/STAGE07 updates). The +3 gain is those repetitions; dedup is 4/4 for both A2 and B2. The pooled +4 therefore contains **one independent RH-BLIND item and three copies of the same target**; the effective independent gain is +1. The 35-item pooled `n` treats repeated targets as independent observations. The pre-registered power caveat then applies with even less headroom.

The `mints` guard is also false on `run007`: `A2` mints `16.00/20`, `B2` `14.00/20`, a `-2` drop against a permitted `-1`. The verdict is correctly `NOT_SHOWN_OR_GUARDRAIL_UNMET`, but the +4 should not be presented as a broad S1 gain: it is AR-neutral, RH-BLIND +1, and RH-ZERO duplicate +3.

- `run008` is +0 pooled, 0/0 on every slice, so the strong `flash` model gives no S1 signal at all.

B2 also loses `ungrouped_strict` on `run007`: `5.67/18` vs A2 `9.00/18` and A1 `5.00/18`. This is not one of the pre-registered guardrails, but it means the strict gain is an update-versus-mint trade, not a uniformly better decision. A2 improves ungrouped over A1, and S1 removes that improvement.

### 3. Human controls are incomplete and the T4a drop conflicts with the one human label

`developer_controls_v41.json` has `total_judged: 31`: all `17/17` dissent pairs (15 majority-0, 2 `-1` drops: `V4R2-LIV-0372`, `V4R2-LIV-0428`, 0 DeepSeek-1), plus **14 of the 100** stratified blind pairs. The `14/14` is 100% agreement on a 14-item sample, not 100/100. `spot_check_100.judged` is `14`, so 86 pairs remain unjudged.

The human blind sample includes `V41-XID-0006` and labels it **1**. The T4a filter drops 9 XID pairs including `0006`, so it drops a human-confirmed positive. The other eight dropped XID pairs were not in the human sample. The T4a PR-AUC `0.7976` is therefore measured on an over-broad filter; T5 inherits that filter. The human `v4.1.1` labels are also not applied to the model: T5's headline is `val_live_164` (42 pos / 122 neg), while the human export's two `-1` drops imply the 162-pair set. The 162-pair F1 is `0.7033` and PR-AUC `0.7813` — almost identical, but the reported 164 set still includes two labels the developer rejected. The dataset itself remains 973 active with all 17 `V41-XID` pairs; T4a is a training filter, not a dataset repair.

### 4. Telemetry is not fail-closed at item level, and token evidence is absent

- `run005` telemetry: A2 `missing=5`, B2 `missing=3`, `exit_code=0`; `run006`: A2 `missing=21`, B2 `missing=24`, `exit_code=0`. `telemetry.py`'s `RunRecord.assert_valid_for_comparison()` checks run-level fields but never inspects `ItemRecord.missing`; only `strict_scorer` caught these. The `run005`/`run006` `REPORT.md` files do not mark themselves invalid or show the missing counts, despite the brief's statement that they are invalidated. `run007` has a preserved `telemetry.FAILED.json` with 92 `exit_code=1` errors (a failed attempt), and the final `telemetry.json` has 0 missing; that preservation is correct, but it does not close the `run005/006` gap.
- All 126 `RunRecord`s in `run007` and `run008` have `tokens: {input: null, output: null, ...}`. The pre-registered integration criterion allows token reduction *or* wall reduction; the wall path is measured, but no token claim is supportable. The "massive token savings" language in the next-path discussion is not evidenced.
- `run007` has 10–12 suites per arm with `wall_sec=0.0`; aggregates still reconcile to `results.json`, but zero-duration suite records are not rejected by the schema. The aggregate wall comparison is usable, but the telemetry claim should say "suite wall totals" rather than imply complete per-suite coverage.
- `run005`/`run006` `REPORT.md` transparency: add an `INVALIDATED` header with the exact missing counts, or move those reports under an explicit invalid directory, so a reader cannot quote their `A2`/`B2` aggregates as valid.

### 5. `unseen_target_only` and exclusion counts

The AR hold-out has `1` `post_cutoff_target`, `6` `pre_cutoff_target_unseen`, `1` `pre_cutoff_target_in_val`, `1` `pre_cutoff_target_in_train`, and `15` mints. The 23-item "unseen_target_only" slice excludes only the train-target item; `AR-HO-DASH-START-3` (`INV-EMEW6K`) is `pre_cutoff_target_in_val` and remains in the 23. It is not in training, but it is visible in `val_live`, which Stage 1 used for arm selection; "unseen" should mean unseen to training **and** selection, or the slice should be renamed. The strict unseen slice is 22.

`excluded_candidates` has 11 entries, not 7: 7 item-level exclusions (DEP-L14 3, DEP-L18 2, DEP-L25 2) plus 4 suite-level exclusions (BUG-L76, DEP-L19 near-copy; DEP-L13 cutoff near-copy; TEMPORAL/BLIND-POST/DEP-L8/BUG-L77/L32/L78 DEV). The brief's "7 DEV-overlapping items" describes the item-level portion; the file's total is 11.

## What passes

- **Gate 1 full check:** I ran the current `check_leakage_ancestry.py` with `--components protocols/registry/s1_components_gate5.json` and no `--no-cos` on all three hold-outs:
  - `AR-BLIND-POST-EFC680322`: `ok: true`, 24 items across 6 suites, `f1e63a3a…`, near-copy checked, both components checked, sidecar verified.
  - `RH-BLIND-POST-R18`: `ok: true`, 4 items, `b7017ddc…`, sidecar verified.
  - `RH-ZERO-SHOT-PRE-R18-UNSEEN`: `ok: true`, 7 items, `4e77c5aa…`, sidecar verified.
- `14a` is now correctly excluded as run004 DEV; the RH post-R18 set contains the 4 remaining leaves. `freeze_holdouts.py` now defaults to `dataset_v4.1` and persists enriched `target_origin`/`max_cos` fields before hashing. The prior `DS_V4` and unpersisted-annotation findings are closed.
- `run007` and `run008` each have 126 suite-level telemetry records (14 suites × 3 arms × 3 repeats = 630 item calls), `0` missing, `0` hallucinations, `0` retired IDs, and `0` parse errors in the final telemetry. `max_prompt_chars` is 24,975 / 24,950, well below the multi-item truncation regime. The `run007` `telemetry.FAILED.json` is preserved as an earlier failed attempt.
- `strict_scorer` v2 passes `verify_scorer_determinism.py`; my missing-dataset/hold-out telemetry probe is refused (the `dataset_sha256` check is live). The `INT8` benchmark correctly catches the DeBERTa collapse (`F1 0.2545` vs `0.7209`, agreement `0.7622`, max prob diff `0.7469`); `onnx_fp32` preserves `0.000005` logit parity at `p50 202.84 ms/pair`. The artifact does not record thread count, host CPU, or model SHA, so the brief's "8 CPU threads" is not independently verifiable from the JSON.
- `run007` and `run008` final scoring reconciles with `results.json`:
  - `run007`: A1 `26.33`, A2 `25.67`, B2 `27.00` mean; A2 mints `16`, B2 `14`; B2 `mints` guard false.
  - `run008`: A1 `32.33`, A2 `32.00`, B2 `32.33`; all majority `32`; B2 `mints` guard true.
- **A2 wall result:** `run008` A2 `2472.08s` vs A1 `3459.33s` = **-28.5% wall**, but A2's mean strict score is `32.00` vs A1 `32.33` and the majority is equal at 32. On `run007` A2 is `25.67` vs A1 `26.33` and only `-0.3%` wall. A2 is an operational wall-clock win on `flash`, not an accuracy win and not a `flash_lite` win.
- **B2 is not better than control:** `run007` B2 vs A1 +2 majority (`p=0.727`); A2 vs A1 -2 (`p=0.6875`). `run008` B2/A2/A1 all 32. B2 recovers A2's damage and is +2 over A1 on `flash_lite`, but at p=0.727; on `flash` it equals A1. That is not a product win. The pre-registered B2 vs A2 +4 is p=0.289 with a mints guard failure; run008 is 0/0.

## Answers to the brief's questions

**1. Zero remaining leakage/scoring loopholes?** Gate 1: yes, on the current three hold-outs — the full checker passes and the prior `14a`, RH ancestry, v4.1 default, and target-origin persistence issues are fixed. Gate 4/5: no. The duplicate `RH-ZERO` target inflates the primary `+4`; the human audit is 14/100 plus 17/17 dissent; the pre-registration is post-hoc for Stage 1 and does not include T5; telemetry does not reject item-level missing; tokens are null.

**2. Honest interpretation.** (a) **Agree: do not claim `B2 > A2`.** The +4 is duplicate-driven and p=0.289, with the mints guard false; the flash model is +0. (b) **`A2` alone is -28.5% wall on `flash` with no ML model**, but it is **not an accuracy win**: `32.00` vs `32.33` mean, equal majority, and on `flash_lite` it is `25.67` vs `26.33` with a `-0.3%` wall change. State it as a wall-clock/non-inferior control result, not a general accuracy win. (c) **The `32/35` S1 number is a retrieval diagnostic, not a standalone S1 end-to-end score.** It comes from `14/15` update-target hits and `18/20` clean mints, not from an S1-only decision run. `B2` actually scores `27/35` on `flash_lite` and `32/35` on `flash`; on `flash` it equals A1/A2. `0.7045` is the argmax-val_hist `T5` seed, not an unbiased estimate; the pre-registered T5 median is `0.6506`, and the T5 3-seed mean is `0.6675`.

**3. Best next architecture.** **Path 3 (fresh harder unanchored/cross-file hold-out) is the clean next step.** A2 already has `15/15` update-target recall on this hold-out, so the current 35 items cannot demonstrate S1 recall value. **Path 2 is worth testing only after a real S1-only run** with the same `strict_scorer`; the current `32/35` is not that run. **Path 1's `P >= 0.40` threshold is the wrong direction**: mint false positives are `1` at `P >= 0.70` and `2` at `P >= 0.50`; lowering to `0.40` admits more, not fewer. If the goal is to preserve the update gain and avoid the mint loss, test S1 as an **update-only advisory** (or a high-confidence `P >= 0.70` gate), not a lower global threshold.

## Required before any confirmatory claim

1. **Re-register.** Write a new pre-registration before the next run, include or exclude T5 explicitly, bind the exact checkpoint SHA and the 162-pair human labels, and hash it before the first GPU step. Label the current Stage 2 exploratory.
2. **Fix the primary population.** Use `RH-ZERO` dedup (4) or cluster by target; the pooled independent count is 32, not 35. Report the duplicate `INV-VGNZKV` effect explicitly.
3. **Finish or narrow the human audit.** 14/100 blind pairs is not a completed Gate 2. At minimum, complete the `spot_check_100` or declare it a 14-pair spot-check. Resolve `V41-XID-0006` (human 1) against T4a's drop-9 and the remaining eight XID pairs; if 0006 stays, T4a must become drop-8 and T5 must be retrained or relabelled exploratory.
4. **Harden telemetry.** Make `assert_valid_for_comparison()` inspect every `ItemRecord.missing`/`hallucination`; reject item-level missing; require non-null token usage or an explicit `tokens_unavailable_reason`; reject zero-wall reports unless marked as cached; add an invalid header to `run005`/`run006` `REPORT.md`.
5. **Use the human 162 set** for the headline or label it as the pre-human 164 set. The two human `-1` drops are currently still counted as negatives in `0.7045`.
6. **Fix `unseen_target_only`.** Exclude `pre_cutoff_target_in_val` as well as `pre_cutoff_target_in_train` (22, not 23), or rename the slice to "targets-not-in-train".
7. **Bind the ONNX benchmark artifact** to model SHA, thread count, host CPU, and the exact evaluation population; the current JSON supports the INT8 catch and fp32 parity, not the "8 threads" claim.
