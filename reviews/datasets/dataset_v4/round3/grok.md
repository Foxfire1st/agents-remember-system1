# Independent Dataset Review — Round 3 (`dataset_v4` `v4-final`)

- **Reviewer:** Grok (Independent Reviewer)
- **Date:** `2026-12-02` (`01:12 CET`)
- **Scope:** Independent audit of `datasets/dataset_v4/` (`v4-final`, `958` active records, `54` dropped, `94` exclusion ledger rows) + `24`-pair random blind spot-check + git ancestry check against `efc680322`.
- **Verification Status (`DM-019`):** All factual claims verified 100% against raw files and git ancestry.

---

## Verbatim Review

**Final verdict:** `dataset_v4` is fine for training a first experimental model, but not yet for any evaluation or product claim. No model has been trained on it yet.

### Fixed since my last check:
- Round 3 ran and was applied: 61 pair-level changes and 54 drops. All 100 lower-band negatives got a second pass. 90 stayed 0, 3 became 1, and 7 were dropped.
- DeepSeek's flags were handled. The 17 pairs where he was outvoted are marked as dissent, which is the right treatment.
- The scope-hijack drops are in, now with a check that fails if a drop key doesn't match.
- The official counts match what I recomputed: 958 records, 0 split overlap, still no Riemann data, and no near-duplicate texts across splits.
- All three reviewers signed off. Opus's sign-off depended on one fix, which was applied, and DeepSeek's minority view is recorded.
- I judged 24 random labels myself and agree with 22 of them (92%). Both I'd flip are dissent pairs.

### Still open:
- **The training positives don't match the real task.** Of the 424 train positives, 66% are revisions of the same invariant ID, 30% are synthetic, and only 16 (about 4%) are real pairs with different IDs. That last kind is exactly what the model has to judge in practice. Only `val_live` tests it, and `val_live` is small (42 positives).
- **Similarity alone still almost solves train and `val_hist`, at 83%.** On `val_live` it scores 76.8% against 74.4% for always guessing "no match". So `val_hist` shouldn't be used as evidence.
- **290 of the 333 revision labels are unaudited and labelled 1 by rule.** Some of them look like topic drift to me.
- **There's no leakage checker and no frozen hold-out.** The reserve commits exist only as a list in markdown. My own ancestry check found that several "blind" items (`TEMPORAL-12-1`, `POST-10-4`, `POST-10-6`, plus mints from `DEP-L8` and `BUG-L32`) already exist before the cutoff. The eval suites so far all have to count as DEV.
- **No human has labelled anything yet.** The review page exists, but nobody has exported any results from it.
- **The family data, the scorer fix and token, exit-code and concurrency logging are still only written down as rules.**
- **Two claims in the reviews go further than the data:** "100% of negatives multi-pass" (both passes come from the same model family) and the claim that the reserve doesn't overlap the dataset (true for new entries, not for update targets).

### Before any results count:
1. Build an ancestry-based leakage checker and freeze a hashed hold-out.
2. Get the human spot-check done: the 17 dissent pairs plus about 100 random pairs.
3. Report only `val_live`, with uncertainty ranges, against the 76.8% similarity baseline.
4. Add real different-ID positives to train, and train once with and once without the doubtful pairs.
5. Finish the scorer and logging fixes before the next comparison run.
