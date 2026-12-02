# Gate 5 cold audit (DM-022 to DM-028): Opus Architect (f8972358)

**Date:** 2026-12-02T08:49:34+01:00
**Repository:** `agents-remember-system1` at `643f1cd`.
**Method:**
- Two read-only Opus helpers covered the leakage code and data, and runs 005–008: a re-score from `raw/`, prompt rebuilds, timing and flips.
- I re-checked these myself:
  - the checkpoint selection (`reports/training/v41_t5_combo.json`, file times);
  - the B2 prompt build (`run_stage2_per_item_eval.py:93`);
  - run007's per-arm table;
  - the pre-registration text.

Nothing was run against a model, and nothing was changed outside this file.

## 1. Answer to question 1: does it pass a strict cold audit?

**On answer leakage, yes.**
- No hold-out answer text is in the dataset, the DEV registry, the cutoff memory or a suite's base snapshot (exact check).
- No suite commit is an ancestor of either component's cutoff.
- The family router really is the `efc680322` retrain. Its checkpoint hash `c0fa4af5…` was recomputed, and the spec-relation model `5d84ac73…` starts from public DeBERTa, not from v3.1.
- The hold-out SHAs match their sidecars, the MANIFESTs and every item.
- Re-scoring run007 and run008 from `raw/` reproduces every number in `results.json` and `REPORT.md`.
- The scorer fixes hold: an empty answer scores 0 ungrouped; McNemar is exact, by item id, with repeats collapsed.

**As a pre-registered confirmatory test, no.** The runs are honest data, but they are exploratory, not confirmatory:
1. **The checkpoint was chosen by a rule the pre-registration doesn't allow.**
   - `pre_registration_gate5.md:29` permits only the 3-seed ensemble or the val_hist-median seed.
   - The median seed (42) has val_live F1 0.6506 [0.500, 0.786]. Its lower bound does not exceed 0.500, so it fails the Go gate.
   - `ar-spec-relation-v4.1-t5combo-vhbest` (seed 137) was written at 03:54:55. That was 3.5 minutes after `t5_combo.log` (03:51:09) had printed val_live for every seed, and 137 is also the val_live-best seed (0.7033).
   - "Zero val_live peeking" is therefore not true of that choice. The permitted ensemble would have passed: F1 0.6947, lower bound 0.564.
2. **T5_combo was not a pre-registered arm.** Lines 21–27 list T1–T4b only, and T5 was built after Stage 1's val_live results. The pre-registration file was also edited at 03:43:59, after Stage 1 results (03:32:48), while line 3 still says "before any training". Git starts at 06:41, so the edit can't be diffed. The thresholds match my 02:00 proposal, so they probably didn't move.
3. **The prompts were redesigned after run005 and run006 had used the same hold-out.**
   - The SKIP_DUPLICATE rubric wording changed.
   - A2 was cut to 12 statements plus an index.
   - B2 was rebuilt.
   - No MANIFEST records a prompt-template SHA (AGENTS.md rule 4).
4. **B2 is not "A2 + S1".** `format_b2_dedup` builds a merged view:
   - S1's top 6 come first, with HIGH, BORDER and LOW bands and diff spans.
   - Then only 8 impact and 4 FTS statements follow, against A2's 12 and 6.
   - On 19 of 35 items, B2 drops 40 statements that A2 shows in full.

   So B2−A2 mixes S1 with layout. B2 also shows low-confidence ids that AGENTS.md rule 10 forbids: family ids at P 0.002–0.04, and neighbours at P≈0.09 on clean mints.
5. **The confidence intervals are too narrow.**
   - The bootstrap clusters by leaf (14), but INV-VGNZKV links 5 leaves and INV-QDCDJD links 2. The 15 updates hit only 11 targets, so there are about 9 independent clusters. Riemann flagged this before the freeze.
   - Seven of B2's +10 repeat-level update gains on flash_lite come from INV-VGNZKV alone.
6. **Telemetry can't support efficiency claims.**
   - Tokens and tool calls are null in all 252 rows.
   - "Wall" is summed per-call latency, not elapsed time.
   - `retry_count` is hard-coded to 0.
   - run007 hides a first attempt at concurrency 10 with 220 RESOURCE_EXHAUSTED errors. It reused 95 calls with wall=0, unevenly across arms (10/12/12).
   - run007 and run008 overlapped on the same provider, which AGENTS.md forbids.
   - Both headline runs fail the current v3 validator on every record.
7. **The checker still fails open.**
   - Omitting `--components` or the DEV registry still gives `ok:true`.
   - A git error (rc 128) counts as "not an ancestor".
   - `--no-cos --allow-skip-cos` gives `ok:true`.
   - RH has no cutoff-memory comparison.
   - The hold-out exclusion lists cover only hard-coded candidates. About 20 other post-cutoff AR leaves (e.g. BUG-L75, BUG-L69, DEP-L10/L15/L17/L22/L23/L26) and RH R01–R04 have no stated reason.
8. **An unreported regression.** On flash_lite, B2's ungrouped kept fell to 5.67/18, against A2's 9.00 (run007 REPORT.md:15–16). DM-028 does not list it, and AGENTS.md rule 4.4 says never to bury a regression.

**None of this flips the verdict.** Every listed bias favours B2, and B2 still did not win. NOT_SHOWN is robust.

## 2. Answer to question 2: interpretation

- **(a) Agree: no integration claim.** Also, register the v1 hold-outs as DEV now. run005–run009 all scored the same 35 items, Path 1's threshold was derived from run007, and the DEV registry has no run005+ entries. A v2 freeze would not block them otherwise.
- **(b) Disagree with "A2 is an immediate −28.5% wall-clock win."**
  - The figure is summed per-call latency from one model.
  - There are no tokens or tool calls behind it.
  - It doesn't replicate on flash_lite: where all three arms have real times, A2 is 4% slower than A1.
  - The arms were interleaved, which rules out time-of-day effects. The gap sits on three large AR leaves (DASH-START, LRL-BUDGET, KNO-COMPACT, 79% of it), which fits "A1 explores more files". That is a hypothesis worth one measured run with real token and tool counts. It is not a result.
  - It would be a product change in its own right: pre-injecting impact results into the Curator's brief, against today's on-demand tool call. So it belongs in a product experiment, not in an S1 conclusion.
- **(c) Partly agree.**
  - S1 standalone 32/35 is real, but it comes from a hold-out where A2's file lookup already finds 15/15 targets. S1's accuracy there duplicates what the product already knows.
  - The val_live F1 0.7045 is not a "zero-peeking" number. The pre-registered ensemble's 0.6947 [0.564, 0.800] is the honest one to quote.

## 3. Answer to question 3: the next path

**First, fix the process, which is cheap and needed for any path:**
- Lock the pre-registration in git, by commit, before training.
- Record the prompt-template SHA in every MANIFEST.
- Select checkpoints by the registered rule; use the ensemble.
- Record real tokens and tool calls, and count retries.
- Make the checker fail closed on missing components, a missing registry, git errors or a skipped near-copy check.
- Register the v1 hold-outs as DEV.

**Then, in this order:**

1. **Path 3, but measure before you collect, and with no LLM cost.**
   - Over every pre-cutoff update, supersede, merge and duplicate event in history, compute whether the target is in `impact(files the leaf touched)`.
   - The share that is *not* is the ceiling on what S1 can add to a Curator's recall.
   - If it is small, say under 10%, S1's accuracy value for the Curator is small whatever the model, and the project should move to step 2. If it is large, freeze a v2 hold-out drawn from exactly those cases, with at least 40 updates and clustering by target as well as by leaf.
2. **The Consolidator batch: my round-1 recommendation 1, still untested and, I think, the best product use.**
   - Run S1 over the whole memory as a background pass that proposes cross-record duplicates and subsumptions, about 200 ms per pair on CPU.
   - That is where its strength (val_live F1 about 0.69 on two-record pairs) meets a need `impact` cannot serve, since impact works per file.
   - It needs no Curator A/B. Measure the precision of the top proposals against a human or strong-model sample. A wrong proposal costs one rejection.
3. **Path 1, only as a clean redesign.**
   - B2 must be A2 unchanged plus an S1 block, so the contrast is pure.
   - Hide LOW_MATCH and low-P family ids, as rule 10 already requires.
   - Evaluate only on a fresh v2 hold-out.
   - Note that a 0.40 cutoff would not remove the LRL-BUDGET-7 lure (P=0.818). Of the two broken mints, only DASH-START-5 was a LOW_MATCH effect.
4. **Path 2: not now.**
   - S1 can choose an action, but it can't write the record. A Curator's cost is reading code and writing records, so skipping the decision saves little.
   - An ML auto-decision changes memory with no LLM or human judge, against the advisory-only principle, and a wrong confident update loses information.
   - If revisited, use it only as "skip collision deliberation for confident mints", with S2 still writing, and measure it in real tokens.
