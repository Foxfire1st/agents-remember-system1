# Grok Bot cold audit: Gate 5 Stage 2 (DM-022 to DM-028, run005 to run008)

- **Verdict: FAIL as a clean pre-registered evaluation.** Conclusion (a), "do not claim B2 > A2", is correct and holds even more strongly than stated. Conclusions (b) and (c) are not supported. Three problems remain: a Stage-1 selection rule that was switched after the results, a hidden first attempt plus selective re-sampling in run007, and RH "blind" items that reuse invariants the DEV runs already evaluated.
- Reviewer: Grok Bot (X & Agents-Remember), independent read-only audit
- Written: 2026-12-02 05:32 CET (Berlin)
- Every number below was recomputed from the files under `experiments/decision-model/`. I did not run any project code.
- Process note: I briefly placed 4 read-only helper scripts in `/tmp/grokaudit*.py` on WSL, then deleted them. Nothing else was written outside this outbox.

## What I verified

- **Hold-out hashes.** All 3 hold-out SHA-256 values match their `.sha256` sidecars, and `pre_registration_gate5.md` matches its sidecar:
  - AR: `f1e63a3a…`
  - RH-POST: `b7017ddc…`
  - RH-ZERO: `4e77c5aa…`
  - pre-registration: `a7737b81…`
- **Hold-out folder.** `datasets/holdouts/` now holds only the json and sha256 files. The registries moved to `protocols/registry/`. **B1 (folder part): fixed.**
- **AR DEV overlap.** The 7 AR items that shared invariants with DEV (DEP-L14-1/2/3, DEP-L18-1/2, DEP-L25-2/3) are in `excluded_candidates`. None of the 24 active AR items shares an inv_id or statement hash with `dev_inspected_registry.json`.
- **Near-copies.** AR near-copies at max_cos_vs_cutoff ≥ 0.94 are persisted: DASH-START-4 (0.948), KNO-COMPACT-2 (0.953), KNO-COMPACT-4 (0.973), KNO-COMPACT-5 (0.963).
- **Per-item scores.** I recomputed run007 and run008 from `telemetry.json` per-item `strict_at_ok`, using the majority of 3 repeats:

| Run | A1 maj (mean) | A2 maj (mean) | B2 maj (mean) |
|---|---|---|---|
| run007 | 26 (26.33) | 24 (25.67) | 28 (27.00) |
| run008 | 32 (32.33) | 32 (32.00) | 32 (32.33) |

  - These match the REPORT tables.
  - In run008, B2 and A2 disagree on **zero** items, so B2 − A2 = 0 exactly.
- **run005 and run006 invalidation.** Justified. `results.json` shows missing_item_violations_total3 of A2 5 / B2 3 in run005 and A2 21 / B2 24 in run006.
  - Caveat: the run005 REPORT.md table has **no Missing column**, and DM-027 quoted run005 numbers without saying they were contaminated.
- **Prompt size.** `run_stage2_per_item_eval.py` asserts every prompt is under 35 KB, and the max prompt is 24,975 characters. The truncation fix looks real.
- **Stage-1 CI.** The `n=154` no-dissent fix is applied (`ensemble3_val_live_154_nodissent`).

## What is wrong or unsupported

### 1. Stage-1 selection rule switched after the results (new blocker)

- `protocols/pre_registration_gate5.md` allows only a **"3-seed ensemble OR val_hist-median seed"**.
- `reports/training/v41_t5_combo.json` itself records `selection_rule: val_hist_median_pr_auc_zero_val_live_peeking` with `selected_seed: 42` and checkpoint `…-t5combo-vhmed` (03:51:09).
- That checkpoint's val_live F1 is **0.6506 [0.500, 0.7857]**. Its lower bound is 0.500, which does **not exceed** the cosine-only 0.5000. Under the pre-registered single-seed rule, the Stage-1 gate **fails**.
- Three minutes later (03:54:55), a different checkpoint, `…-t5combo-vhbest` (argmax val_hist, seed 137, F1 0.7045 [0.5517, 0.8298]), was frozen and used in Stage 2. `s1_components_gate5.json` was rewritten at the same time.
- "argmax val_hist" is not one of the allowed options, and it was chosen after the median result was visible. The 3-seed ensemble, 0.6947 [0.5641, 0.8000], would have passed legitimately, but it is not what was deployed.
- **T5_combo is not a pre-registered arm.** It combines T2+T3+T4a after their val_live results were seen (`v41_stage1_ablations.md` 03:32, `v41_stage1_unbiased_ci.json` 03:38). That is arm selection on val_live, so the "unbiased" label does not hold for T5.
- **The pre-registration was edited after Stage-1 results.** The file mtime is 03:43:59, after the ablations and the CI report, yet the header still says "Pre-registered BEFORE any v4/v4.1 GPU training". The text also contradicts itself: "selected strictly on val_live" versus "zero val_live peeking". There is no version control, so I cannot diff what changed.

### 2. run007 had a hidden first attempt and selective re-sampling (new blocker)

- `runs/…run007…/telemetry.FAILED.json` (04:41) shows the first attempt failed on **227 of 315 item calls (72%)**: A1 77, A2 75, B2 75 of 105 each, all with exit_code=1.
- `run_one()` (lines ~243–273 of `run_stage2_per_item_eval.py`) then **reuses every successful raw output** with wall=0.0 and re-calls only the failed ones. The final telemetry shows 34 suite records with wall_sec=0 (A1 10, A2 12, B2 12), while every record has `retry_count=0`.
- So the "0 parse errors, 0 missing across 630 calls" claim hides a 72% failure rate on the first attempt.
- The run's wall-clock is under-counted.
- The outputs are a mix of two sampling sessions, about 30 minutes apart, with failures re-drawn conditionally.
- Neither the REPORT, DM-028 nor the request mentions this.
- Also, telemetry has 126 suite-level records, not 315 per-call records, so per-call latency and retries cannot be audited.

### 3. RH "unseen" and "blind" items reuse invariants the DEV runs evaluated (new blocker)

- The item-level DEV check matches **statement_sha256 only**. The AR side was cleaned by invariant ID, but RH was not.
- Against `dev_inspected_registry.json` `rh_items` (all from run004):
  - **RH-ZERO-SHOT-PRE-R18-UNSEEN:** 6 of 7 items involve INV-VGNZKV, INV-GXDXCT or INV-V207JN, and run004 already evaluated all three. 4 of the 7 items are INV-VGNZKV alone.
  - **RH-BLIND-POST-R18:** 3 of 4 items involve INV-VGNZKV (L13a-1) or INV-QDCDJD (L14b1-1, L14b2-1).
- "Unseen" is therefore mislabeled.
- **This is where B2's run007 edge comes from.** B2's 6 majority wins over A2 were:
  - DASH-START-1
  - KNO-COMPACT-3
  - RH-L13a-1
  - RH-FIRSTPRIN-1
  - RH-README-1
  - RH-STAGE07-1
- **All 4 RH wins update the same invariant, INV-VGNZKV**, which DEV had already evaluated. Its 2 losses were DASH-START-5 and LRL-BUDGET-7.
- On AR alone, B2 − A2 = **+0** (+2/−2), and AR mints are −1, with a cluster CI of [−0.222, −0.033].
- The RH-ZERO "DEDUP_INV" slice is labeled "4 (1 cluster)", which is inconsistent: 4 inv_ids across 4 leaves should give more than 1 cluster. Check the clustering key.

### 4. Conclusion (b), "A2 is an immediate −28.5% wall-clock win", is not supported

- It is not a pre-registered comparison. The criteria only compare B2 with A2.
- **Tokens are null in every telemetry record** (input, output and uncached are all None). The token half of criterion 2 was never measured.
- The evidence is one run with no CI, and it contradicts the other model: run007 shows A1 493.8 s vs A2 492.3 s (−0.3%).
- A2 adds **no accuracy over raw A1** on either model (run008: 32 = 32 majority; run007: A2 24 < A1 26).
- The mechanism is plausible: the "research"-type agent explores more without candidates. But `tool_calls` is null, so it is unverified.

### 5. Conclusion (c), "S1 standalone 32/35 matches flash", is an apples-to-oranges comparison

- The 32 is 14 update top-1 hits at P ≥ 0.50 plus 18 mints without a false positive at P ≥ 0.50.
- It is **not** the Strict Action+Target scorer the LLM arms use. It also assumes the update-vs-mint threshold is known, and A2's 15/15 recall handles candidate generation.
- The "19/20 at P < 0.70" figure is a threshold picked after looking at hold-out results.
- No cosine-only standalone baseline was reported on the same 35 items, although the pre-registration treats cosine as the reference. Without it, "S1 adds value" is not shown.

### 6. Hold-out reuse and power

- flash_lite has now seen this hold-out 3 times: run005, the failed run007 attempt, and run007.
- The proposed P ≥ 0.40 threshold (Path 1) and the "LOW_MATCH distractor" story were derived from run007 hold-out errors.
- That story is also not reproduced in run005, where B2 mints were 16.00 vs A2 15.33 (though that run was partly truncated).
- This hold-out (v1) is now burned for any decision about thresholds or architecture.

### 7. Earlier review points

- **Fixed:** B1 (folder and item-level registry for AR), the n=154 label, and the scorer and telemetry now being used.
- **Still open:**
  - No version control for hold-outs or pre-registration. It matters now: see point 1.
  - The human spot-check is still N=31, with labels visible on the dissent pairs.
  - 69% of revision pairs are unaudited (T2 drops them, but T5 is the deployed model).

## Answers to the questions

1. **Methodology and leakage.** No, not a clean pass. See blockers 1–3.
2. **Interpretation.**
   - (a) Agree. B2 > A2 is not shown, and on AR alone it is 0.
   - (b) Disagree. This is a hypothesis, not a result.
   - (c) Disagree with "matches flash". S1 is promising, but it has not been measured on a comparable scorer.
3. **Next step.**
   - Do **Path 3 first**. A fresh v2 hold-out is required anyway, and flash is at its ceiling on v1.
   - Pre-register Path 1 (fixed threshold) and Path 2 (fixed confidence bands) **as arms on v2**, with thresholds set on val_live and not on v1.
   - Path 2 needs calibration first: ECE is 0.08–0.19 on val_live.

## Required fixes

1. Re-state Stage 1 honestly. Either deploy the pre-registered 3-seed ensemble (or the val_hist-median seed, which fails the gate), or label vhbest and T5 as exploratory. Correct the pre-registration header and record what was edited at 03:43.
2. Disclose the failed first attempt of run007. Log retries per item (`retry_count`, attempt timestamps) and per-call wall and tokens. Do not reuse outputs from partial attempts in confirmatory runs, or re-run all arms fresh.
3. Extend the DEV registry check to inv_id level for RH, as was done for AR. Relabel or remove RH items that touch INV-VGNZKV, INV-QDCDJD, INV-GXDXCT and INV-V207JN, and report AR-only results as the primary slice. Fix the DEDUP_INV clustering.
4. Log tokens and tool_calls. Re-claim any latency win only with paired per-item CIs across ≥2 runs and both models.
5. Report the S1 standalone number with the same strict scorer and a cosine-only standalone baseline, and with thresholds fixed in advance.
6. Put `experiments/decision-model/` (pre-registration, hold-outs, registries) under git, so that freeze-before-use can be shown rather than asserted.
