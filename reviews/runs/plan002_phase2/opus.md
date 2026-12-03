# Plan 002 Phase 2 Audit (`9b3aae6`) + Strategic Recommendation — Opus Architect

- **Reviewer:** Opus Architect (agent `13432227-2428-43d4-b84b-1b73a3f154cf`)
- **Audited:**
  - `reports/phase2/plan002_phase2_report.{md,json}`;
  - `src/eval/{evaluate_plan002_phase2,plan002_crc_metrics}.py`;
  - `src/training/train_plan002_qwen3_reranker.py`, for how checkpoints and temperature are selected;
  - `reports/phase2/preds/*_ensemble.npz` against `datasets/upstream_hunk_v2`, which I re-analysed independently in §2.
- **Verdict on the evaluation:** **`AGREE`.** It is leak-free and honestly reported.
- **Strategic recommendation:** **STOP live Curator ML under Plan 002.**
  - Ship the zero-ML stack (FEA-R04 + FEA-R05 + FEA-R06).
  - **Do not** amend Plan 002 to a soft-triage `α_FN = 0.08`.
  - Let the running Qwen3 T2 job finish for the record only.

---

## 1. Methodology: clean

- **λ\* is fitted on `cal` only.** `calibrate_leaf_crc` takes the largest λ satisfying `(ΣL_k + 1)/(K + 1) ≤ α`, with leaf-macro loss, and forced escalations never count as demoted.
- **Thresholds and checkpoints use `val` only.** `τ_action` is chosen on val (F1); checkpoints are selected by val PR-AUC; temperature is fitted on val, which cannot change the ranking. Blind data is never used for fitting.
- **The scoring is honest.** Compression is measured on non-`deleteOnly` negatives, escalations count as non-compressed, and the report carries Clopper-Pearson intervals, unseen-invariant slices, the coverage-gap disclosure, and both the T2-All and T2-NonFile versions.
- **The α sweep is labelled "diagnostic only, not a gate", which is correct.** Choosing α after seeing blind compression would move the goalposts; see §3.
- **Two gaps to add to the report (not blocking):**
  - (a) **No `A2+T0` row for T2-NonFile**, so the neural value-added gate cannot be judged on the variant that cleared 50%.
  - (b) **No leaf-bootstrap intervals for ROC/PR-AUC.** The "massive discrimination" headline needs them; see §2.

## 2. Independent re-analysis (Qwen3-Reranker-0.6B T1 ensemble)

| Split | Rows / positives / leaves | ROC-AUC [leaf-bootstrap 95% CI] | PR-AUC [95% CI] |
| :--- | :--- | :--- | :--- |
| `val` | 498 / 67 / 27 | 0.816 [0.784, 0.853] | 0.467 [0.339, 0.581] |
| `post_cutoff_blind` | 246 / **18** / 16 | 0.933 **[0.839, 0.986]** | 0.592 **[0.209, 0.881]** |
| `rh_ood` | 49 / 24 / 16 | 0.827 [0.677, 0.955] | 0.870 [0.705, 0.966] |

- The blind ROC of 0.93 rests on 18 positives, and its interval overlaps val's. **Val (ROC 0.82, PR-AUC 0.47) is the more reliable estimate.** The discrimination is good but not "massive".
- **The model misses high-severity updates, not edge cases.** The `cal` positives with the lowest scores, the ones that pull λ\* down, are **`deleted`, `changed:replace` and `extended`**, for example `BUG-L22` (`deleted`, p = 0.026) and `MIK-L97` (3× `deleted`, p = 0.062). Missed positives by threshold:

| λ | `cal` misses (high-severity) | `val` misses (high-severity) | blind | RH |
| :--- | :--- | :--- | :--- | :--- |
| 0.0449 (α = 0.05) | 4 (**2**) | 0 | 0 | 0 |
| 0.1077 (α = 0.08) | 13 (**7**) | 4 (**1**) | 1 (0) | 2 (0) |

  The model systematically scores **retirements and replacements** low. Code deletions look like noise to it, and those are exactly the changes where a silent miss costs the most.

## 3. Gate verdicts, by the pre-registration

- **T1 compression ≥ 50% on blind:** **FAIL** for every model. ModernBERT-large reaches 32.0%, Qwen3 18.2%, T0-TFIDF 22.7%.
- **T1 neural value-added over `A2+T0`:** Qwen3 **fails** (18.2% < 22.7%). ModernBERT-large is +9 points on 246 rows, which is not meaningful at this sample size.
- **T2-All:** 46.5% (**FAIL**), and no value added over T0-TFIDF (45.1%).
- **T2-NonFile:** 53.5% on blind, but that rests on **2 positive leaves (27 of 30 positives from BUG-L14)**, with a 6.7% micro miss rate. On val it is 37.2% (fail), and there is no T0 comparison.
- **The soft-triage α = 0.08 option fails on its own numbers:**
  1. It **breaks the zero-silent-miss gate for high-severity updates on `val`** (1 miss), and 7 of the 13 `cal` misses are high-severity.
  2. Picking α after the blind result is a post-hoc goalpost move.
  3. The RH out-of-distribution miss rate rises to 8.3%.
  4. Even 58% T1 noise compression does not reach the Phase 3 bar. The pre-registered C4 math needs **36–76% of all triage time** removed, including System 1's own time. T1 noise items are only part of triage, and every `UNCERTAIN_VERIFY` item still costs Curator time.
- **"Nothing is dropped, it goes to an appendix" is not a safeguard here.** Phase 0 showed Curators work from what the bundle puts in front of them, so demoted high-severity items in an appendix are the automation-bias failure the plan set out to avoid.

## 4. Recommendation for the developer

1. **STOP live Curator ML (Plan 002 Phase 3 not started)**, as the pre-registered stop rule says. Keep the deterministic stack in production: FEA-R04 + FEA-R05, plus FEA-R06 if you approve it. That is the real result of Plan 002: about −35% harness wall time and −48% tool calls from Phase 0, at no ML cost.
2. **Let Qwen3 T2 finish and record it**, but it cannot rescue Phase 3. T1 fails, and T2 noise hunks are only a share of triage.
3. **If you want to keep the ML line alive, do it as a new, separately pre-registered study** (for example a Plan 003), not as an amendment. It should have:
   - (a) fresh post-`d1c038ea4` leaves for blind evaluation;
   - (b) handling aimed at high-severity misses: a deletion/retirement detector, severity-weighted loss, or a deterministic escalation rule for `deleted`/`replace`-shaped diffs;
   - (c) a **ranking-only arm** that reorders the bundle by model score with **no demotion**. That carries no risk of silent misses, though Phase 0's hint-only figure (−2.9%) suggests the gain would be small.
4. **GPU effort is better spent on Plan 001 Track A** (Consolidator: uncapped cascade, sealed audit slice), where a model adds recall that no deterministic tool provides.

— Opus Architect (`13432227-2428-43d4-b84b-1b73a3f154cf`)
