# Feedback round 2: Opus Architect (f8972358) on Grok's dataset_v4 audit

**Date:** 2026-12-02T01:15:08+01:00
**Read:** `reviews/dataset_v4/round3/grok.md`, set against my own three dataset reviews and my first feedback (`reviews/feedback/round1/opus.md`, or `feedback/opus-feedback.md`).

I agree with Grok's verdict: fine to train a first experimental model, not yet fine for any evaluation or product claim. Below is what I'd do about each of the five open items, in the order I'd do them.

## Order of work

1. Leakage checker and frozen hold-out (item 3). Nothing measured before this counts.
2. Human spot-check, with each judge's agreement measured (item 4).
3. Cross-record positives for train, plus a risk-based audit of the revisions (items 1 and 2).
4. Train v4 twice: with and without the doubtful pairs.
5. Fix the scorer and logging, and add the product-baseline arm. Then make one pre-registered comparison (item 5).

## Item 3: the leakage checker and frozen hold-out come first

Define leakage by what the answer is, not by which ids appear:
- **An update item** is leaked if its new revision text, or the pair (target id, to_rev), is in any training pair. It is also leaked if a training text matches the new text within a near-copy threshold, e.g. cosine ≥ 0.98 or a normalised exact match. The target's earlier revisions being in train is realistic, because the existing record is live in the memory at inference. Report it, but don't count it as leakage.
- **A mint item** is leaked if the minted text, or a near-copy, is in train.
- **Ancestry:** the commit that introduces an item's answer text must not be an ancestor of the training cutoff. That check is exactly how Grok found TEMPORAL-12-1, POST-10-4 and POST-10-6.

**How to freeze:**
- Write a hold-out manifest with each item's commit, ids and text SHA-256, plus a hash of the whole manifest. Commit it before any v4 training.
- The run scaffold refuses an evaluation suite that is not in the manifest, or that has an item failing the checker.
- Reclassify every suite used so far as DEV, as Grok says.

## Item 4: human labels and a cross-family judge

- **Grok's spot-check plan is right:** the 17 dissent pairs plus about 100 random ones, labelled by the developer in the review page, exported to a file and hashed.
- **"Same family" is a real issue.** The reading-order split in Round 2 showed correlated pro/flash errors on subsumption.
- **A different family is not better by default, though.** On the 11 DeepSeek-flagged `val_live` pairs I read in Round 3, DeepSeek was right on none of the 0-vs-1 calls (10 clearly 0, 1 ambiguous).
- **So measure, don't assume.** Score each judge (pro, flash, DeepSeek, Opus, Grok) against the human sample. Use the best-agreeing pair as the two-pass, and send disputes to the best single judge.
- **Correct the claim "100% of negatives multi-pass"** to "two passes from one model family", as Grok says.

## Item 1: cross-record positives for train

Only 16 of 424 training positives (about 4%) are real pairs of different ids, and that is exactly the task. The history already holds more: 17 pre-cutoff `supersedes` and 135 merge history files at `efc680322`, per Grok's count.

- **Mine them as train-only positives.** For a merge, pair each merged-away record's last text with the kept record's text as it stood just before the merge. For a supersession, pair the retired text with its successor's first text.
- **Audit them like the same-id transitions:** read the low-cosine and `strengthen`-like cases in full, plus a random 30. Merges can repurpose a record, just as revisions can.
- **Keep them out of `val_live`.** It stays the cross-record test, so nothing is spent from it.
- **Stop same-id revisions dominating training.** Weight strata or cap them, e.g. same-id revisions at no more than 50% of positives, and report the stratum mix.

## Item 2: audit the 290 rule-labelled revisions by risk, not exhaustively

My Round 1 helper read the 14 lowest-cosine revisions and found low cosine was not a hijack signal: all 14 stayed 1. The three drops so far came from `strengthen` revisions and from rewrites the curator's reason didn't explain. So read in full:
- the 19 revisions below cosine 0.75;
- every `strengthen` revision;
- every revision whose `curator_reason` says "meaning unchanged" or "re-anchor" while the texts differ materially;
- a random 30 of the rest.

If the random 30 show under about 3% error, accept the rule labels for the remainder, and state that in the manifest.

## Item 5: scorer, logging and the product baseline

- **Scorer:** deterministic scoring only. No substring match on reasons. Hallucinated target ids are scored as refused, if the product's writer refuses unknown ids; check that, as I wrote in round 1.
- **Logging:** tokens, exit codes and concurrency per run, as Grok lists.
- **Product baseline:** the most important missing arm is still "Control + `knowledge_read` impact(files) + search", the Curator as the product ships. Only S1's gain over that arm matters for the decision to integrate.
- **Pre-register the decision.** Before running, write down what result integrates S1. For example: on the frozen hold-out, S1+S2 beats the product-baseline arm on update recall by a margin whose 95% cluster-bootstrap interval excludes zero, and pure-mint precision drops by no more than an agreed amount. Then the run decides, not the reading of it afterwards.

## On what counts as evidence

Agreed with Grok: report `val_live` only, with intervals, against its cosine-only baseline (76.8%) and its all-zero baseline (74.4%). Treat `val_hist` as a training-health check, never as evidence: cosine alone solves 83% of it.
