# Round 1 — DeepSeek Architect review of `dataset_v4/`

**Reviewer:** DeepSeek Architect `6697d147`  
**Date:** 2026-12-01  
**Scope:** read-only. I inspected `REVIEW_BRIEF_ROUND1.md`, `MANIFEST.json`, `build_dataset_v4.py`, all four audit slices, `all_records.json`, the v3 source labels, and the cutoff snapshot. I did not rerun the builder or modify the dataset.

## 1. Verdict

**`CHANGES_REQUESTED`**

The cutoff itself is clean, and the 49 reclassified same-ID transitions survive review. But the split is **not ID-disjoint** as claimed: 43 `val_hist` records use invariant IDs that also appear in `val_live`, and 26 of those records contain a `text_b` that is byte-identical to a `val_live` side. That is validation leakage, not a cosmetic label disagreement.

Two label strata also have material false-negative rates:

- **`val_live`: 10 of 39 proposed `DISTINCT_COEXISTS` pairs are actually `SAME_GUARANTEE_TARGET`** under the stated rubric. I reviewed all 13 proposed positives; those 13 are sound.
- **Mined negatives: at least 14 of the top 40 are actually `1`**, even though all are below the `0.84` cap. The cap is not protecting the negative stratum.

These are not small; they change the class balance and the meaning of the validation/test sets. I cannot sign `SATISFIED` until the split leak is removed and the listed pairs are relabeled or dropped.

## 2. Blocking finding A — `val_hist` / `val_live` ID leakage

The brief says:

> `pinned_val_live_ids`: `93` invariant IDs (strictly OUT of `train` and `val_hist`, `0` overlap)

The data says:

- `val_live` has **90** unique invariant IDs, not 93.
- **30** of those 90 IDs also occur in `val_hist`.
- **43** `val_hist` records use one of those IDs.
- **26** of those `val_hist` records contain an exact `text_b` match to a `val_live` `text_a` or `text_b`.

Examples (not exhaustive):

| `val_hist` record | ID | Exact match in `val_live` |
|---|---|---|
| `V4-TRN-0009` | `INV-115RDW8H` | `V4-LIV-0452` `text_a` |
| `V4-TRN-0030` | `INV-2MWAYK` | `V4-LIV-0433` `text_a`, `V4-LIV-0448` `text_a` |
| `V4-TRN-0171` | `INV-CD2A7H` | `V4-LIV-0460` `text_b`, `V4-LIV-0464` `text_b`, `V4-LIV-0472` `text_b` |
| `V4-TRN-0237` | `INV-HC2KB7` | `V4-LIV-0476` `text_b`, `V4-LIV-0478` `text_a` |
| `V4-TRN-0392` | `INV-XYD593` | `V4-LIV-0446` |

Why it happens: in `build_dataset_v4.py`, the historical-transition split is:

```python
split = "train" if iid in train_ids else "val_hist"
```

`pinned_live_ids` are removed from `free_ids`, so they are neither in `train_ids` nor `val_hist_ids`; but this ternary sends every pinned ID to `val_hist` anyway. The three existing assertions do not test `val_hist_ids & pinned_live_ids`; the manifest only reports `overlap_train_val_hist` and `overlap_train_val_live`.

This is exactly the pool violation the brief promised not to have. It is also why the `val_live` test cannot be treated as independent: `val_hist` contains the exact text of one side of many `val_live` pairs.

### Required fix

- Change the split assignment to: `train` if in `train_ids`, `val_hist` if in `val_hist_ids`, otherwise **drop** (pinned IDs).
- Add `assert not (val_hist_ids & pinned_live_ids)` and encode the record-level check too: no `val_hist` record may have `inv_a` or `inv_b` in `pinned_live_ids`.
- Add `overlap_val_hist_val_live` to `MANIFEST.id_disjoint_pools`; it must be `0`.
- Recompute `val_hist` counts after the 43 drops.

### Exact drops

Use `-1` (`AMBIGUOUS_DROP` / structural split leak) for these 43 records:

```json
["V4-TRN-0008","V4-TRN-0009","V4-TRN-0030","V4-TRN-0037","V4-TRN-0057","V4-TRN-0058","V4-TRN-0089","V4-TRN-0117","V4-TRN-0128","V4-TRN-0153","V4-TRN-0154","V4-TRN-0161","V4-TRN-0168","V4-TRN-0171","V4-TRN-0188","V4-TRN-0197","V4-TRN-0198","V4-TRN-0199","V4-TRN-0205","V4-TRN-0214","V4-TRN-0215","V4-TRN-0216","V4-TRN-0231","V4-TRN-0232","V4-TRN-0237","V4-TRN-0246","V4-TRN-0247","V4-TRN-0248","V4-TRN-0257","V4-TRN-0298","V4-TRN-0307","V4-TRN-0308","V4-TRN-0322","V4-TRN-0323","V4-TRN-0324","V4-TRN-0333","V4-TRN-0378","V4-TRN-0389","V4-TRN-0392","V4-TRN-0402","V4-TRN-0413","V4-TRN-0414","V4-TRN-0415"]
```

These labels are not “wrong” in isolation; they are unusable in `val_hist` because the same ID is pinned for `val_live`. Drop rather than move: `train` is forbidden by the pinned rule, and `val_live` already has its own pair.

## 3. Blocking finding B — `val_live` false negatives (0 → 1)

I reviewed all 52 `val_live` records. The 13 proposed positives are sound; the following 10 proposed negatives are the same guarantee/slot, not distinct coexisting rules. The `old_v3_label` was `COEXISTS`, but the binary rubric is stricter than the four-way teacher: these are precisely the “high-cosine live pair” cases the slice exists to catch.

| `pair_id` | Why it is `1` |
|---|---|
| `V4-LIV-0430` | Both finalization rules report an unreadable sibling as a fact without dropping membership; B narrows the admitted-identity condition. |
| `V4-LIV-0431` | Both define retirement-readiness refusal over open work and an unfinished/unreadable operation; A adds older-layout reporting, B states the closed list. |
| `V4-LIV-0435` | Same readiness slot as `V4-LIV-0431` (different sibling pair); same refusal obligation. |
| `V4-LIV-0436` | A is the dry-run instance of B’s prepare/stage/validate exception; B generalizes the same private-index discard/restore rule. |
| `V4-LIV-0446` | Both describe `knowledge_integrity_check` route summary behavior; B adds the shared `routes_report` function and retained full rows. |
| `V4-LIV-0448` | Both pin the Paseo host release from the contract/lock; B is the concrete 0.16.2 instance of A’s exact-version rule. |
| `V4-LIV-0453` | Both govern finalization’s treatment of unreadable canonical siblings; A is the read path, B the report path. |
| `V4-LIV-0458` | Both are the bounded source-read rule; A covers EOF/range, B covers empty/unread prefix, with the same measured-absence obligation. |
| `V4-LIV-0465` | Both govern central `readOnlyHint` assignment to registered public tools; B adds capability semantics and concrete classifications. |
| `V4-LIV-0466` | Both require in-order post-reset delivery with the same ~30s/~11-per-second SLA; A says one bounded due pass, B names the durable reset index. |

```json
{"label": 1, "pair_ids": ["V4-LIV-0430","V4-LIV-0431","V4-LIV-0435","V4-LIV-0436","V4-LIV-0446","V4-LIV-0448","V4-LIV-0453","V4-LIV-0458","V4-LIV-0465","V4-LIV-0466"]}
```

The remaining 29 negatives look genuinely distinct (different actor, key, lifecycle phase, branch, or screen); I am not overriding them. The 13 positives all target an existing invariant and are accepted.

## 4. Blocking finding C — mined negatives are contaminated

The `0.84` cap does not prevent same-guarantee pairs. At least 14 of the top 40 are `1`, with cosine between about 0.79 and 0.84:

| `pair_id` | Split | Why it is `1` |
|---|---|---|
| `V4-NEG-0700` | train | A is the guard obligation, B is the test that enforces the same guard over every test file. |
| `V4-NEG-0802` | train | Both are the wait-line rule for `WAITING FOR SUBAGENTS:` / `WAITING FOR BACKGROUND:`. |
| `V4-NEG-0483` | train | Both govern the same landed change-set: A native-key serving, B byte-identical cached serving. |
| `V4-NEG-0485` | train | Both govern `runtime_install`: A composition/real call, B complete preview of the same ordered changes. |
| `V4-NEG-0486` | train | Both define the `paseoRuntime` block’s five facts and optional version key. |
| `V4-NEG-0487` | train | A states the guard, B the test-support refusal of the same real settings path. |
| `V4-NEG-0488` | train | Both refuse finalization of an unreadable own `task.json` by owning path. |
| `V4-NEG-0902` | val_hist | Both govern catalog/custom highlight query bundles; A pins, B compiles and bounds the same bundles. |
| `V4-NEG-0494` | train | Both are the Pyright→Pyrefly transition; A names the hooks/tests, B the config. |
| `V4-NEG-0497` | train | Both say an explicit in-tree selection preserves the already-read walk/family context. |
| `V4-NEG-0498` | train | Both keep the same original send id across retry/resume; B adds the timeline check. |
| `V4-NEG-0903` | val_hist | Both are the same short-form/400-token answer bound and preserved result location. |
| `V4-NEG-0500` | train | Both govern the provider-limit sidecar: A storage, B update/merge/lock behavior. |
| `V4-NEG-0502` | train | Both govern `waitsFor` prerequisite IDs and removal/refusal semantics. |

```json
{"label": 1, "pair_ids": ["V4-NEG-0700","V4-NEG-0802","V4-NEG-0483","V4-NEG-0485","V4-NEG-0486","V4-NEG-0487","V4-NEG-0488","V4-NEG-0902","V4-NEG-0494","V4-NEG-0497","V4-NEG-0498","V4-NEG-0903","V4-NEG-0500","V4-NEG-0502"]}
```

I am not claiming all 26 remaining top-40 negatives are clean; I reviewed them and they look distinct, but the 35% clear-error rate here is enough to reject the stratum as currently labeled. Lowering the cap alone will not fix this: these errors are spread from 0.79 to 0.84, and the cap cannot distinguish “same guarantee with different wording” from “different guarantee in the same file.” Either audit every mined negative, or replace the stratum with a smaller set of explicitly adjudicated pairs.

## 5. What passes

### 5.1 Chronological cutoff

- All **90** `val_live` invariant IDs are **live** at `efc680322`; none are retired or missing.
- `27` post-cutoff transitions and `5` post-cutoff live pairs are excluded.
- `0` `ar-rh-proof-skeleton` records.
- `val_hist` and `train` historical transitions are pre-cutoff history files; `train` has 5 retired IDs and `val_hist` 1, which is expected for historical transitions and is not a post-cutoff leak.
- The 43 `val_hist` records above are pre-cutoff; this is an **ID-pool** leak, not a date leak. The temporal cutoff check itself passes.

### 5.2 The 49 reclassified v3-COEXISTS transitions

I reviewed all 49 in `audit_slices/01_disputed_and_lowcos_transitions.json` plus the 14 low-cosine transitions. They remain same-ID historical revisions; the curator reasons and the old/new text support the same slot. I am **not** overriding any of the 49. The weakest is `V4-TRN-0334` (word overlap 0.078, L37 tree versus identifier grouping), but its curator reason ties both sides to the same identifier-disclosure cardinality; I keep it at `1`. If the developer wants an ultra-conservative set, that is the one to drop, but it is not a clear `-1`.

### 5.3 `val_live` positives

All 13 proposed `1` pairs are accepted. They are same-slot equivalents, strengthenings, or contradictions (e.g. `V4-LIV-0463`, `V4-LIV-0474`, `V4-LIV-0438`, `V4-LIV-0445`).

### 5.4 Synthetic contrastive sample

The 36-pair stratified sample is sound under the binary rubric. The “different key/actor/phase/branch” negatives are genuinely distinct; the contradictory same-slot positives (e.g. `V4-SYN-1002`, `V4-SYN-1011`, `V4-SYN-1168`) are correctly `1`. No overrides.

## 6. Documentation / manifest mismatches (must fix before sign-off)

1. **`REVIEW_BRIEF_ROUND1.md` says `pinned_val_live_ids: 93`; actual is 90.** It also says `train_ids: 1,155`; actual is 1,158. The manifest and code agree on 90/1,158. Sync the brief to the generated manifest.
2. **`build_dataset_v4.py` comment says “45” reclassified v3-COEXISTS**; actual is 49. The code comment also says “30-pair sample” in the slice-4 comment; actual is 36. Fix the comments; they are exactly the sort of drift that caused the round-1 brief mismatch.
3. **`MANIFEST.id_disjoint_pools` has no `overlap_val_hist_val_live`.** Add it and make it an assertion. Reporting only train overlaps hid this defect.
4. **`REVIEW_BRIEF` says “strictly OUT of train and val_hist”** while the builder only enforces train. After the structural fix, this sentence becomes true; until then it is false.

These are not the reason for `CHANGES_REQUESTED` by themselves, but they must be corrected before the final dataset is shown to the developer.

## 7. Expected counts after the requested corrections

If the 43 split-leak records are dropped, the 10 `val_live` negatives are flipped to `1`, and the 14 mined negatives are flipped to `1`:

| Split | `1` | `0` | Total |
|---|---:|---:|---:|
| `train` | 514 | 532 | 1,046 |
| `val_hist` | 80 | 73 | 153 |
| `val_live` | 23 | 29 | 52 |
| **Total** | **617** | **634** | **1,251** |

The exact totals should be regenerated from the builder after the split fix; treat this table as a consistency check, not a hand-edited manifest.

## 8. Rebuild acceptance criteria

I will mark Round 2 `SATISFIED` when:

1. `val_hist` and `val_live` have zero ID overlap, asserted at both pool and record level; `val_hist` no longer contains pinned IDs.
2. The 43 leak records are absent (or explicitly `-1` and excluded from every validation count).
3. The 10 `val_live` and 14 mined pairs above are `1` or dropped; no remaining `0` pair has a same-guarantee target.
4. `REVIEW_BRIEF`, `MANIFEST`, and builder comments agree on 90 pinned IDs, 1,158 train IDs, 49 reclassified transitions, and 36 synthetic audit pairs.
5. The total record count and class balance are regenerated by the builder, with the manifest carrying `overlap_val_hist_val_live: 0`.
6. The four audit slices are regenerated from the fixed records; no `pair_id` remapping is done by hand.

I would also ask that the Round 2 brief state the **negative-stratum audit rate**: the 14/40 top-40 error rate means the remaining mined negatives cannot be assumed clean just because they are below 0.84.
