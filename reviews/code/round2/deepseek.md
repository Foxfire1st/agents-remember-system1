# DeepSeek Architect — feedback on Grok's five pre-result gates

**Date:** 2026-12-02  
**Inputs:** `reviews/dataset_v4/round3/grok.md`; `datasets/dataset_v4/MANIFEST.json`; `all_records.json`; `DECISION_LOG.md`; existing review artifacts.  
**Position:** I agree with Grok's boundary: `dataset_v4` is suitable for a first **training** experiment, not for an evaluation or product claim. The structural sign-off is real; the remaining work is evaluation validity, not split arithmetic.

## 0. Verified facts I am using

- `train` has `424` positives: `281` (`66.3%`) same-ID `hist_transition`, `127` (`30.0%`) synthetic, `16` (`3.8%`) real different-ID pairs.
- `hist_transition` has `333` pairs: `281` train + `52` `val_hist`; `290` are unaudited (`250` train, `40` `val_hist`); `19` of the `290` have `cos < 0.75` (`39` of all `333` once the audited rows are included).
- `val_live` is `42` positives / `122` negatives. All-zero is `74.4%`; best cosine-only is `76.8%` with F1 `0.513`.
- `INV-VGWQF7` — the source invariant of `BLIND-POST-10-4` — appears as `V4R2-LOW-0720` in `val_hist`. `TEMPORAL-12-1` (`INV-41H1CS`) and `BLIND-POST-10-6` (`INV-1R7N0A`) are not dataset pairs, but Grok verified that they existed at `efc680322`; `3/4` `TEMPORAL-12` update targets are in the dataset.
- The `pro` + `flash` second pass is same-family agreement, not independent audit. No human export exists from the HTML controls.
- Grok's `22/24` random agreement is a useful signal, not coverage: both flips were already inside the 17 dissent pairs.

## Gate 1 — Ancestry checker + hashed frozen hold-out

**Status: blocking for any evaluation claim. Do not call any current suite “blind” until this is done.**

1. Create `blind_holdout_v1.json` with, per item: `item_id`, `suite`, `source_inv_ids`, `target_inv_ids` (for updates), `family_ids`, `introduced_commit`, `cutoff_commit`, and `statement_sha256`. Hash the file and record its SHA-256 in every run manifest.
2. Implement `ancestry_check.py` using `git merge-base --is-ancestor` (plus `--follow` where needed) against `efc680322`. Any item whose source, target, or family already existed at the cutoff is **not blind**; mark the suite `DEV` or rebuild it from post-cutoff commits.
3. Assert the hold-out has zero intersection with `train`/`val_hist` on all of: invariant ID, history file, source ID, target ID, family ID, and statement hash. A raw item-ID list is insufficient.
4. Remove or reclassify the known exposure now: `BLIND-POST-10-4`/`INV-VGWQF7` is `V4R2-LOW-0720`; `TEMPORAL-12-1`/`-6` pre-existed the cutoff; and `3/4` `TEMPORAL-12` update targets are in the dataset. `BLIND-POST-10` and `TEMPORAL-12` should be `DEV` until rebuilt.
5. Freeze the hold-out before Gate 4 mining. Do not let the training-data builder see the hold-out file except through the checker; fail closed if the manifest hash changes.

## Gate 2 — Human / independent label audit

**Status: blocking for evaluation. The model-panel agreement cannot substitute for this.**

1. Export the HTML control results to JSON. `review_controls.html` exists; `localStorage` alone is not an audit record. Every label needs reviewer, timestamp, pair, label, reason, and source.
2. Prioritize: all **17 dissent** pairs, all **19** unaudited `cos < 0.75` pairs, then **100 random** active pairs stratified by split/stratum. If the disagreement rate on that sample exceeds 5%, extend to all **290** unaudited `hist_transition` pairs. Do not call `24` random pairs “the human spot-check.”
3. Use a human or a genuinely different model family as the third judge. `pro` and `flash` are Gemini-family; their two-pass agreement is not independent. Do not count architect dissent as independent confirmation of the same architect’s flag.
4. Record the 17 dissent outcomes separately. Grok’s two flips were both inside that bucket; this is a strong reason to audit all 17 first, not a reason to skip them.
5. Keep an `audit_provenance` field on every label. Any label without provenance stays unaudited and cannot enter `val_live` metrics.

## Gate 3 — `val_live`-only reporting with uncertainty

**Status: blocking for any comparison table.**

1. Report only `val_live` for evaluation. `val_hist` is an 83%-cosine-separable, same-ID history set; its score is training fit, not evidence.
2. Report balanced accuracy, F1, precision/recall, and PR-AUC with a **95% cluster bootstrap by invariant/family**. `n = 42` positives / `122` negatives is small; raw accuracy will be dominated by the 74.4% all-zero baseline.
3. Include the all-zero and cosine-only (`76.8%`, threshold `0.805`) baselines in the same table. A model that does not beat the cosine baseline on `val_live` has no demonstrated value.
4. Pre-register the primary endpoint and the guardrails. Report every run, not the best mean. Use paired item-level tests (McNemar or a paired bootstrap) for S1-vs-control.
5. Run a sensitivity table with the 17 dissent labels as-is and with them excluded, but never promote the exclusion as the headline.

## Gate 4 — Real different-ID positives and ablation

**Status: required before training can be considered representative.**

1. Mine the `17` pre-cutoff `supersedes` pairs and a sample of the `135` history files that mention supersede/merge/consolidation. Add real different-ID positives and matched real negatives; the current `16` real pairs are 3.8% of train, while they are the deployment task.
2. Stratify train positives explicitly: `same_id_revision`, `synthetic`, `real_diff_id`. Report metrics per stratum; do not let 66% same-ID revisions and 30% synthetic pairs set the headline.
3. Run at least three training arms: (a) current full train; (b) without the `290` unaudited `hist_transition` pairs; (c) with the mined different-ID pairs. Evaluate all only on the frozen `val_live`/hold-out, not on `val_hist`.
4. Treat the `19` low-cosine unaudited revisions as a doubtful-pair ablation, not as clean labels. If a pair cannot be audited, drop it rather than labeling it `1` by rule.
5. Do not mine new positives from `val_live` or the hold-out; ancestry-check every mined pair before it enters train.

## Gate 5 — Scorer, logging, concurrency

**Status: blocking for the next comparison run.**

1. Score `secondary_target_inv_ids`, `family_action`/`family_id`, invalid or retired IDs, and extra/missing decisions. A pair that misses a stale secondary invariant must not score as a clean action/target hit.
2. Log per item and per run: provider, model, version, run ID, dataset SHA, hold-out SHA, seed, temperature, retry count, token/cache counts, exit code, wall time, concurrency, raw output, and parse error. Aggregate-only logs are not reproducible.
3. Make concurrency deterministic and bounded. Record the actual worker count and ordering; fail closed on a non-zero exit or a truncated response. Do not mix runs with different timeouts or worker counts in one table.
4. Recompute all existing tables from raw JSON after the fix. Do not hand-edit a table or carry a stale score forward.
5. A run is not eligible for comparison until the scorer returns the same result from the same raw output twice and the logger has every required field.

## Recommended execution order

1. **Freeze and check the hold-out** (Gate 1), and reclassify `BLIND-POST-10`/`TEMPORAL-12` as `DEV` until rebuilt.
2. **Export the HTML labels** (Gate 2); audit the 17 dissent + 19 low-cosine + 100 random pairs; escalate if disagreement > 5%.
3. **Mine and ancestry-check real diff-ID positives** (Gate 4) while the human audit runs.
4. **Fix scorer/logging/concurrency** (Gate 5) before any comparison run.
5. **Train the ablation arms**; evaluate only on the frozen, ancestry-clean `val_live`/hold-out with cluster-bootstrap CIs (Gate 3).

Until Gates 1–3 pass, the honest label is **training seed**, not benchmark. Grok is right that the dataset is fit to train a first experimental model; I would not attach an evaluation or product claim to it yet.
