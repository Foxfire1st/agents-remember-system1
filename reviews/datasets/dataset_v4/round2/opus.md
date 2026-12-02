# dataset_v4 Round 2 review: Opus Architect (f8972358)

**Date:** 2026-12-02T00:36:41+01:00
**Verdict:** `CHANGES_REQUESTED`. Three narrow fixes remain. With them and the overrides below answered, I sign off on a delta check, with no further full round.

**Scope read:**
- `REVIEW_BRIEF_ROUND2.md`, `RECONCILIATION_ROUND1.md`, `MANIFEST.json` and `protocols/protocol_ar.md`.
- My own checks over `all_records.json`: overlaps, leaf separation and baselines.
- Two read-only Opus helpers read in full:
  - every non-confirmed positive in `val_live`, its 40 highest-cosine negatives and 20 seeded random negatives (seed 7);
  - all 21 dropped two-pass disagreements and ambiguous pairs;
  - all 105 pairs of slices 02–04.

Nothing was changed outside this file.

## 1. What Round 2 fixed (verified)

- **B4 overlap.** I measured zero shared invariant ids, zero shared texts and zero shared history files between every pair of splits.
- **B1 shortcut.** `val_live` is now honestly hard: cosine-only scores 78.1% against 76.9% for all-zero (my recomputation: 0.781 at 0.82). Pairs retrieved by the preflight are in the data with no upper cap.
- **B5 protocol.** BUG-L32, BUG-L60, BUG-L62, CAP-L1 and DEP-L8 are moved to DEV, and only post-cutoff work is blind.
- **Round 1 overrides.** Every one is answered pair by pair, and I accept the majority resolutions.
- **Two-pass label quality is good where it was applied:**
  - `val_live`: 1 of 13 two-pass positives wrong, 4 of 40 high-cosine negatives (1 clear miss, 3 ambiguous), 1 of 20 random negatives (ambiguous).
  - Slice 02: 4 of 51, all to -1.

  That makes about 1–2% clear flips and about 8% including the ambiguous pairs.

## 2. Remaining blockers

**R2-B1. Dropping the disagreements removed the hardest positives from validation.**
- Of the 21 pairs the two passes disagreed on, or called ambiguous, 15 are resolvable on reading: 12 to 1 and 3 to 0. Only 6 are truly ambiguous.
- The resolvable ones are mostly a short rule restated as one clause of a longer bundle. The forward pass called them distinct, and the swapped pass often said the same rule, so the split comes from the reading order, not from the content.
- Dropping them biases `val_live` toward easy cases and removes the subsumption positives the model most needs to be judged on.
- Fix: send the 21 to a third judge (an architect, or a third pass with the subsumption clause stated explicitly), and add the resolved ones back. Proposed labels are in §3.

**R2-B2. The unadjudicated lower band is too dirty to stay unchecked, above all in `val_hist`.**
- In 30 random lower-band negatives, 3 are clear false negatives (10%; 95% CI about 3.5–26%) and 3 more are ambiguous.
- The band holds 100 negatives: 80 in train (28% of train negatives) and 20 in `val_hist` (40% of its negatives).
- These false negatives are the low-cosine paraphrases (0644, 0683, 0706) the model must learn beyond cosine. Left at 0, they push it back toward the shortcut.
- Fix: run the same two-pass adjudication on all 100, which is cheap, and resolve disagreements as in R2-B1.

**R2-B3. Check label consistency per cluster, not only on label-1 components.**
- Recurring texts were judged pair by pair, and their labels disagree:
  - the short-form cluster has one 1 (0366) and three 0s (0383, 0388, 0415) over the same four texts;
  - the standalone-master cluster is 1 in slice 02 (AJ0X9B–Q1GFQS) but 0 in slice 03 (0700, 0705, 0706).
- Fix: group pairs by their recurring invariant ids, across all splits, and require one judgment per cluster. Run the transitivity check over 0s as well (A=B and B≠C imply A≠C).
- Note also that `val_live` concentrates on a few clusters, e.g. `paseoFrameControl.ts` supplies 6 of the 13 two-pass positives. So report its metrics with a cluster bootstrap.

## 3. Per-pair overrides and proposed resolutions

```json
{
 "val_live_overrides": [
  {"pair_id":"V4R2-LIV-0440","current":"1","proposed":"-1","reason":"Bundles share only the grant clause; the remaining duties are independent"},
  {"pair_id":"V4R2-LIV-0454","current":"0","proposed":"1","reason":"Same entry-generation triggers (navigation, explicit refresh, matching memory invalidation); B adds implementation only"},
  {"pair_id":"V4R2-LIV-0355","current":"0","proposed":"-1","reason":"Same Order-drawing producer waves and state; differ on master-page reuse and accent"},
  {"pair_id":"V4R2-LIV-0439","current":"0","proposed":"-1","reason":"Two knowledge_write bundles share two of B's three clauses"},
  {"pair_id":"V4R2-LIV-0453","current":"0","proposed":"-1","reason":"A's load-wait sentence is wholly in B; only A's quiet window is its own"},
  {"pair_id":"V4R2-LIV-0565","current":"0","proposed":"-1","reason":"B adds a readable/ancestor condition to A's recorded memory base: possibly a strengthening"}
 ],
 "slice02_03_overrides": [
  {"pair_id":"V4R2-RPO-0366","current":"1","proposed":"-1","reason":"Short-form bundles with different main rules; the same four texts are 0 in 0383/0388/0415 (see R2-B3)"},
  {"pair_id":"V4R2-RNG-0383","current":"0","proposed":"-1","reason":"B's main rule is a clause of A"},
  {"pair_id":"V4R2-RNG-0415","current":"0","proposed":"-1","reason":"Same as 0383"},
  {"pair_id":"V4R2-RNG-0365","current":"0","proposed":"-1","reason":"Shares more than one clause, including B's main rule"},
  {"pair_id":"V4R2-LOW-0644","current":"0","proposed":"1","reason":"B's whole obligation (writers admit paths first, hold symlinked/escaping targets) is inside A"},
  {"pair_id":"V4R2-LOW-0683","current":"0","proposed":"1","reason":"Same promise: deferred closure takes the code commit from the closing memory publication"},
  {"pair_id":"V4R2-LOW-0706","current":"0","proposed":"1","reason":"Same subject, trigger and outcome: role start on a standalone master carries no sprint"},
  {"pair_id":"V4R2-LOW-0664","current":"0","proposed":"-1","reason":"Share the proof-construction rule; main rules differ"},
  {"pair_id":"V4R2-LOW-0700","current":"0","proposed":"-1","reason":"Same standalone-master rule on a possibly different surface; cluster conflict with slice 02"},
  {"pair_id":"V4R2-LOW-0705","current":"0","proposed":"-1","reason":"B's 'binds without a sprint' is A's outcome"}
 ],
 "dropped_disagreements_resolvable": {
  "clear_1": ["INV-1BRT5DX6__INV-4RERAJCC","INV-0EASG7__INV-BS7TH8","INV-D0QATN__INV-KSCJ1Q","INV-8P06Y0__INV-EJ38J1","INV-1ZKP4R__INV-CAAWDR","INV-6S505X__INV-C4PDDP","INV-A0240E__INV-BS7TH8"],
  "lean_1": ["INV-5TT40M__INV-68QN0P","INV-NW74GN__INV-VWRJR7","INV-VPXD65__INV-ZD9BK1","INV-1RWT3JRR__INV-RANN4DC0","INV-0HTVY3__INV-8NGD56"],
  "clear_0": ["INV-CZXJCP__INV-KPK1WT","INV-EJ38J1__INV-ZJ2JX8"],
  "lean_0": ["INV-CFECGB__INV-P0643N"],
  "truly_ambiguous_keep_-1": ["INV-49E649__INV-HWAWFT","INV-0MX54D__INV-19YW49","INV-D0QATN__INV-YFAHQM","INV-E9DYQ7__INV-H2Y6HE","INV-SYBT3F__INV-WJ9ZD7","INV-EEX84Q__INV-ZJ2JX8"]
 }
}
```

Accept the "clear" entries directly. Send the "lean" entries to the R2-B1 third judge.

## 4. Tightenings (not blocking)

- **Rubric:**
  - "Two bundles that share one clause are 0" holds only when that clause is secondary on both sides. When the shared clause is one side's main rule, the pair is 1 (subsumption) or -1.
  - "A behaviour and the mechanism that implements the same promise are 1." The adjudicators applied that too rarely (0454, 0HTVY3/8NGD56).
  - "Opposite outcomes for the same trigger are a replacement, so 1." Apply it everywhere (0368/0492 against 8P06Y0/EJ38J1).
- **The v4 hard synthetic pairs are hard only in name.**
  - The category predicts the label perfectly: long-tail, weakening and numeric pairs are always 1, same-file validator pairs always 0.
  - Cosine at 0.80 separates 22 of 24.
  - Add matched negatives: a near-identical sentence that changes a different key (as in real pair 0375, WIRE vs COMPILED), and a long-tail sentence that swaps the actor or branch (as in real pair 0341, cosine 0.907, labelled 0).
  - Drop the "In validate/x.py, the … gate" prefix, or use it on positives too; today it marks the negatives.
- **Train sees almost no positives from two different live records:** only 9 retriever-adjudicated, against 39 in `val_live`. Its positives are same-id revisions plus synthetic pairs.
  - Mine real cross-record positives for train from history: consolidation merges, and records retired as superseded by another id.
  - This doesn't cost `val_live` any pairs.
- **Long bundle against one clause.** In 0644 and 0683 a three-clause rule dilutes the embedding, so low cosine there does not mean distinct. For future mining, band by the best per-clause cosine.

## 5. Sign-off condition

When R2-B1 to R2-B3 are done and the overrides above are answered, send me the delta:
- the changed pairs;
- the new counts and baselines;
- the result of the cluster check.

I will mark `SATISFIED` on that delta without a full re-read.
