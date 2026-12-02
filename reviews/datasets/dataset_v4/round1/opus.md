# dataset_v4 Round 1 review: Opus Architect (f8972358)

**Date:** 2026-12-02T00:03:45+01:00
**Verdict:** `CHANGES_REQUESTED`
**Scope read:**
- `MANIFEST.json`, the brief, and all 191 audit-slice pairs. Every pair was read in full: four read-only Opus helpers each took one slice, and I re-read two of the flips myself.
- Whole-dataset checks over `all_records.json`: split overlap, cosine and overlap distributions per label and stratum, and history files against the cutoff commit.

Nothing was trained or changed outside this file.

## 1. Verdict in one paragraph

The cutoff holds: every history file in the set is an ancestor of `efc680322`, and no RH record is present. Train is id-disjoint from both validation sets. The relabel of the 49 old-teacher COEXISTS transitions to 1 is correct: 47 of 49 stay 1, and none should be 0. What blocks me are three things:
- the live validation labels came from the old teacher and are 23% wrong;
- the mined negatives are 30% contaminated, all of the should-be-1 pairs in the same-file stratum;
- the 0.84 cosine cap builds a shortcut. Cosine alone scores 85.7% on `val_hist` and 88.7% on train, yet only 76.9% on `val_live`, which is barely the 75% all-zero baseline. The training set teaches what the retriever already knows, and leaves out the hard cases the model will actually see.

## 2. Per-pair overrides (26)

```json
[
 {"pair_id":"V4-TRN-0394","current":"1","proposed":"-1","reason":"General one-status-table rule vs specific 'limited' state wording; only the table survives; rewrite unexplained"},
 {"pair_id":"V4-TRN-0425","current":"1","proposed":"-1","reason":"Evidence manifest retention vs refusing inconsistent part maps: mostly a new validation duty under a 'strengthen' label"},

 {"pair_id":"V4-LIV-0434","current":"1","proposed":"-1","reason":"B too terse to tell whether it summarises A or is a separate retention rule"},
 {"pair_id":"V4-LIV-0436","current":"0","proposed":"1","reason":"Same rule: validation exception discards private index, real index untouched, ignore-file state restored, named error propagates"},
 {"pair_id":"V4-LIV-0430","current":"0","proposed":"1","reason":"Paraphrase: unreadable canonical sibling is a fact, membership kept; unbound title gets named unresolved-identity refusal"},
 {"pair_id":"V4-LIV-0453","current":"0","proposed":"1","reason":"Same finalization sibling rule as 0475 (labelled 1) and 0430"},
 {"pair_id":"V4-LIV-0452","current":"0","proposed":"1","reason":"Same rule: no catalogue on leaf/task entry; reviewer reads the comparison-keyed catalogue once when opened"},
 {"pair_id":"V4-LIV-0458","current":"0","proposed":"-1","reason":"Bounded-read absence and continuation: correction of A or its complementary half"},
 {"pair_id":"V4-LIV-0477","current":"0","proposed":"1","reason":"Same rule: tool calls kept before terminal removal; a failed keep stops removal and preserves state"},
 {"pair_id":"V4-LIV-0465","current":"0","proposed":"1","reason":"Same rule: readOnlyHint from the central classification, unclassified tool refuses; B adds examples"},
 {"pair_id":"V4-LIV-0471","current":"0","proposed":"-1","reason":"Identical headline (one reader, limit only from usage report); each adds a different mechanism"},
 {"pair_id":"V4-LIV-0466","current":"0","proposed":"1","reason":"Same delivery promise after a reset; only the mechanism differs, so one is a stale replacement"},
 {"pair_id":"V4-LIV-0431","current":"0","proposed":"1","reason":"Same retirement-readiness refusals (open leaf work, unfinished/unreadable operations); rest reported as fact. Checked by me."},
 {"pair_id":"V4-LIV-0435","current":"0","proposed":"1","reason":"Same as 0431; its cluster mate 0429 is labelled 1"},

 {"pair_id":"V4-NEG-0480","current":"0","proposed":"1","reason":"Same closing-mark rule for prepared and held-seat starts; B reworded and tightened"},
 {"pair_id":"V4-NEG-0483","current":"0","proposed":"1","reason":"Same change-set cache rule: cached equals native, working view always native"},
 {"pair_id":"V4-NEG-0486","current":"0","proposed":"1","reason":"Same config key paseoRuntime and five-fact schema; B adds unknown-key refusal"},
 {"pair_id":"V4-NEG-0487","current":"0","proposed":"1","reason":"B's refusal of the real settings path before any write is contained in A. Checked by me."},
 {"pair_id":"V4-NEG-0488","current":"0","proposed":"1","reason":"B tightens A: unreadable own task.json refuses finalization"},
 {"pair_id":"V4-NEG-0500","current":"0","proposed":"1","reason":"Same atomic suppressions sidecar under a lock; B restates and extends A"},
 {"pair_id":"V4-NEG-0700","current":"0","proposed":"-1","reason":"B is the scan enforcing A's guard: a clause of A or a rule of its own"},
 {"pair_id":"V4-NEG-0802","current":"0","proposed":"-1","reason":"Same wait-declaration rule, split into product acceptance and instruction text"},
 {"pair_id":"V4-NEG-0485","current":"0","proposed":"-1","reason":"B strengthens A's read-only dry-run clause; A covers more"},
 {"pair_id":"V4-NEG-0492","current":"0","proposed":"-1","reason":"A refines one clause of B; B carries other duties"},
 {"pair_id":"V4-NEG-0497","current":"0","proposed":"-1","reason":"Unclear whether the walked tree and the read context are one thing"},
 {"pair_id":"V4-NEG-0903","current":"0","proposed":"-1","reason":"Same final clause; otherwise different duties"}
]
```

Slice 04 (synthetic sample, 36 pairs): no label overrides. Two pairs are implausible as rules and should be rewritten if kept: V4-SYN-1166 and V4-SYN-1168.

**After these overrides:**
- `val_live`: 21 ones, 28 zeros, 3 dropped.
- Top-40 mined negatives: 28 zeros, 6 ones, 6 dropped.
- Slice 01: 61 ones, 2 dropped.

## 3. Blocking changes

**B1. Remove the cosine shortcut. Mine negatives from the retriever's own candidate pool, not below a cap.**
- At inference, the cross-encoder only sees pairs that the bge-large top-k plus the shared-file gate let through, and those are mostly high-cosine. The training negatives are capped at 0.84 (mined strata: 0–1% at or above 0.84), while the positives have a median of 0.89 (67–70% at or above 0.84).
- So a cosine threshold of 0.80–0.81 already gets 85.7% on `val_hist` and 88.7% on train, and word overlap alone gets 88.3% on `val_hist`. On `val_live`, half the true negatives sit above 0.84, and cosine collapses to the all-zero baseline.
- Remedy: run the preflight's own retrieval (top-8 plus gate) over the live memory at the cutoff. Take every simultaneously live candidate pair it surfaces, with no cosine cap, and label those pairs by adjudication rather than by mining assumption. These are the real hard negatives and missed positives.
- Report every validation metric next to two baselines: cosine-only and all-zero.

**B2. `val_live` must be adjudicated and larger before it can calibrate anything.**
- The teacher labels were wrong on 12 of 52 pairs (23%), with 9 missed positives among the 39 zeros. The error is systematic: the teacher answers COEXISTS whenever each side adds some detail.
- Even after the overrides, about 21 positives in roughly 35 clusters give a recall interval of about ±20 points. That is a sanity check, not a calibration set.
- Remedy: grow `val_live` from the B1 candidate pool to at least 60 positives, adjudicate every pair, and report a cluster bootstrap.

**B3. The same-file mined negatives are contaminated (10 of 27 in the top-40, 37%).**
- "Both live at the same time" is weak evidence of distinctness: the memory holds near-duplicates nobody merged (0487 next to 0700, 0488).
- Remedy: send every same-file pair at cosine 0.79 or above to adjudication, or drop it. The high-cosine stratum with no shared file was clean (1 ambiguous in 11), so keep the 0.84 cap there.
- A "one text contains the other" word filter will not work: true duplicate 0488 scores 0.25 containment, and real negatives score 0.61.

**B4. The two validation sets overlap.**
- `val_hist` and `val_live` share 30 invariant ids and 26 texts. The brief says the live ids are "strictly OUT of train and val_hist", but MANIFEST only asserts disjointness from train.
- If `val_hist` is used for model selection or temperature fitting, it leaks into the `val_live` result. Make them disjoint, or state that `val_hist` is never used for selection.
- Also reconcile the counts: the brief says 93 live ids and 1,155 train ids, MANIFEST says 90 and 1,158.

**B5. Former blind suites are now in the data. Update the protocol.**
- History files of BUG-L32 (train 1, val_hist 1), BUG-L60 (train 2, val_hist 3), BUG-L62, CAP-L1 and DEP-L8 are in the set.
- `protocol_ar.md` still lists BUG-L32 among the "untouched BLIND reserve". After v4, only post-cutoff suites are blind. Strike the pre-cutoff leaves from that list, and don't compare run003's BLIND-BUG-L32 numbers with v4.

## 4. Tightenings (not blocking)

- **Two rubric lines** that would have prevented most of the teacher's errors:
  1. "Same subject, same trigger, same outcome is 1, even if each side adds different detail; a mechanism replacement for the same promise is 1."
  2. "Subsumption is 1 when one rule's whole obligation lies inside the other; it is 0 when two bundles share only one clause."
- **A cluster consistency check.** Live pairs come in clusters with inconsistent teacher labels: finalization siblings 0475/0430/0453, retirement readiness 0429/0431/0435. Run a transitivity check (A=B and A=C imply B=C) after every relabel.
- **Split by leaf, not by invariant id.** BUG-L60's transitions sit in both train and `val_hist`. Revisions from one leaf share author and phrasing, so grouping splits by history file is cleaner.
- **Synthetic pairs:** reduce and restyle rather than drop.
  - They are the only training negatives above cosine 0.84 (18 of 18) and above 0.5 overlap (34 of 35), but their register is alien: 13% invented TitleCase actors (0% in real data), "must" in 47% of texts (2% in real), 21–27 words against about 56 in real.
  - Drop the about 75 easy pairs: actors_and_roles label 0, and the opening-clause-identical positives.
  - Rewrite the rest in the project's vocabulary. Once B1 brings real hard negatives, the synthetic share can shrink further.
- **History tokens in texts** ("L37 tree", "R102 evidence manifest", "not L13's superseded 4000/1000") and change-note wording ("now adds"). A text-only model can latch onto them. Either strip leaf and requirement tokens in both training and inference, or measure whether the model's scores move when they are removed.
- **The `strengthen` effect** was the least reliable revision kind (both slice-01 drops). Low cosine was not a hijack signal: all 14 pairs below 0.68 stay 1.

## 5. What would make me SATISFIED

1. B1's candidate-pool mining is in, with the cap lifted for retrieved pairs, and baselines are reported.
2. `val_live` is grown and adjudicated (B2). The overrides above are applied or answered pair by pair.
3. The same-file stratum is adjudicated or filtered (B3).
4. The validation overlap is resolved and the counts reconciled (B4).
5. The protocol's blind list is updated (B5).

The tightenings can follow in Round 2 or later.
