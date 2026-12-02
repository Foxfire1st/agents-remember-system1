# Review of Gates 1, 3 and 4 and dataset_v4.1: Opus Architect (f8972358)

**Date:** 2026-12-02T02:00:06+01:00
**Verdict:** `CHANGES_REQUESTED` before Gate 5 runs. Training on v4.1 may start. Scoring and the hold-out run may not, until G1-1, G4-1, G4-2 and G5-1 are fixed.

**How this was read:**
- I read `check_leakage_ancestry.py` and the frozen hold-outs myself, and ran the ancestry checks with git.
- I read `product_baseline.py` and the Gate 5 plan in DM-020 and DM-022.
- Two read-only Opus helpers covered the rest:
  - `strict_scorer.py` and `telemetry.py`; I re-read the two main bugs myself;
  - the 17 `V41-XID-*` pairs, the two dropped revisions, and the spot-check sample design.

Nothing was changed outside this file.

## 1. Blocking

**G1-1. One S1 component was trained after the hold-out cutoff, and the checker cannot see it.**
- `ar-family-router-v2` and `ar-spec-relation-v3.1` were trained at `071b9d0b744b` (DM-003; protocol_ar.md §1). That commit is dated 2026-12-01 15:55 and lies on another line: it is neither an ancestor nor a descendant of `efc680322`.
- Three of the nine AR hold-out suites are ancestors of `071b9d0b744b`. I checked each with `git merge-base --is-ancestor`:
  - `AR-HO-LRL-BUDGET` (7 items);
  - `AR-HO-BUG-L74` (2 items);
  - `AR-HO-DASH-START` (6 items).
- So 15 of the 32 AR hold-out items were inside the family router's training memory. The v4 S1 keeps the family router and only replaces the spec-relation head, so its family half has seen those items' final families.
- The checker compares only against `dataset_v4.1/all_records.json`. It never asks what each S1 component was trained on.
- **Fix:**
  - Give the checker one entry per S1 component: name, training cutoff commit, training data file. It fails if any hold-out suite is an ancestor of any component's cutoff, or if any answer text is in any component's training data.
  - Retrain the family router at `≤ efc680322`; it is minutes on the GPU. Otherwise, score family metrics only on the 17 clean items and say so.

**G4-1. A missing answer scores as "ungrouped kept"** (`strict_scorer.py:184–189`).
- A missing item becomes `{}`. Then `pred_fam` is None and `pred_fam_action` is None, and line 188 accepts `None`.
- With empty decisions on run003, ungrouped kept is 16/16, which beats both real arms. A parse failure also becomes `[]`.
- This contradicts the scorer's own docstring and AGENTS.md rule 4.2, which require `family_action == "UNGROUPED"`.
- **Fix:**
  - Require `UNGROUPED` explicitly.
  - Give every row `missing`, `parse_error` and `valid_id` flags, and score a missing answer as wrong on every metric.
  - Do the same in each run's `run_workflow_eval.py:score_strict`. Line 164 there has the same flaw, and run003/run004's REPORT.md came from it.

**G4-2. The paired test and the CIs cannot compare arms as built** (`strict_scorer.py:269–326`).
- McNemar pairs two bool lists by position. It has only an `assert` on their length, which `python -O` removes. Repeats are not handled.
- It calls itself exact but uses the χ² approximation. With b=5 and c=0 that gives p=0.074; the exact binomial gives 0.0625.
- The bootstrap covers one set's metrics, not the difference between arms. Rows carry no cluster id, and with run003's 4 leaves a percentile CI means nothing.
- **Fix:**
  - Pair by `item_id`, and fail on any id missing from either side.
  - Collapse each item's n repeats to a majority vote, or a mean, per arm before pairing.
  - Use the exact binomial McNemar.
  - Bootstrap the per-item difference between arms, clustered by leaf, and report the number of clusters next to every CI.

**G5-1. The decision criteria are not written down, and the decision arm is the wrong one.**
- Gate 4's "pre-register the integration decision criteria" left no criteria text. DM-020 lists the ablation arms only.
- `product_baseline.py` lists Arm B as "System 1" next to A2 "Product Baseline". The integration question is whether S1 adds value **on top of** the product, so the decision arm must be **A2 + S1**, compared with A2.
- A proposal to adopt or amend, written into a run MANIFEST before any hold-out run:
  1. **Model gate (val_live only, never the hold-out).** Pick the ablation arm (full, no-unaudited-revisions, capped same-id, ± dissent) by val_live F1 and PR-AUC with a leaf-clustered bootstrap. Go ahead only if the chosen model's lower CI bound is above the cosine-only F1 (0.513 on v4-final; recompute on v4.1). Freeze the chosen checkpoint by hash.
  2. **Arms on the hold-out:** A1 Control, A2 Product baseline, B2 A2 + S1. Run each on the production Curator models (Neon gemini-4-neon-high and DeepSeek v4.1 flash), n=3, plus flash_lite for continuity. Each hold-out is used once.
  3. **Primary endpoint:** strict action+target, AR and RH hold-outs pooled (48 items), per-item majority of 3, B2 against A2, exact McNemar.
  4. **Integrate S1 (as an advisory read view)** only if B2 − A2 is at least +3 net items with p < 0.05 on at least one production Curator model, and the other model shows no significant loss.
     - Guards: mint precision drops by at most 1 net item; hallucinated or invalid ids are no higher than A2's; and on update items, family accuracy measured only on the clean items (G1-1) is no worse.
  5. **Otherwise:** no integration claim. Keep freezing new post-cutoff leaves as they land into a v2 hold-out, and repeat.
- **Power, stated honestly:** 22 update items in total (11 AR + 11 RH) can show only a large effect. Say that in the MANIFEST, so a null result reads as "not shown", not "no effect".

## 2. Should fix before Gate 5 (not blocking training)

- **Checker:**
  - `--dataset` defaults to `datasets/dataset_v4/` (line 215), so a run that omits it checks against the old set. Make the argument required, or read it from the hold-out manifest, and print the dataset SHA in the result.
  - `--no-cos` skips the near-copy check and still reports `ok: true`. Report `near_copy_checked`, and make `ok` require it.
  - A missing `.sha256` sidecar passes silently.
  - Mint and update texts are compared only with dataset texts. Also compare them, exact and near-copy, with every statement in the memory at the cutoff. That is how Grok's TEMPORAL-12-1 and POST-10-4 pre-existed.
  - Ancestry runs only for AR; for RH, check the post-R18 leaves against `02aeddc1b` as the docstring says.
  - There is no registry of DEV-inspected suites and items. Add a machine-readable one, and fail on any overlap, so the RH pre-R18 items can be shown not to come from run004's inspected suites.
- **Hold-out manifests:**
  - Record every candidate leaf considered and why each was excluded: BUG-L76 and DEP-L19 (near-copy), and RH 14a, which DM-020 named but which is missing with no reason. Otherwise the selection itself cannot be audited.
- **Scorer, smaller issues:**
  - Normalisation helps only Control, whose ids are path-style. Report `formatting_normalized_count` per arm and per field, as its own column (AGENTS.md rule 1), and record whether the real writer would refuse those strings.
  - A `family_id` that matches gold while `family_action` is UNGROUPED still counts as an existing-family hit.
  - Any gold action other than MINT_NEW counts as an update. It is latent today, but it will mis-score a SKIP_DUPLICATE gold.
  - The unanchored `search` takes the first id it finds in free text.
  - The 97.5th-percentile index is off by one.
- **Telemetry:**
  - There is no per-item record.
  - Missing fields: prompt or template hash, S1 output hash, scorer version, snapshot ref, effort, harness version, raw-output hash.
  - `seed`, `temperature` and `dataset_sha256` may be None, yet a record still passes the "fail-closed" check.
  - A bad record makes the writer write nothing.
  - Nothing imports it yet.
- **Product baseline (`product_baseline.py`):**
  - It re-implements impact and search instead of calling the product.
  - `impact` caps at 12 invariants (line 117), while the real view returns them all, paged, with family guarantees and siblings.
  - The FTS query is an OR of the draft's terms, where a real Curator writes its own query.
  - That is acceptable as a stand-in if it is validated: on the hold-out items, compare the stand-in's candidate set with the real `knowledge_read(view="impact")` run on the same memory snapshot, from a clean-copy environment. Report recall of the gold target for both. At minimum, lift the cap of 12.

## 3. Gate 3, dataset_v4.1

- **The 17 `V41-XID-*` pairs:** all 17 correctly 1, and no repurposed records. They come from only two leaves, though:
  - MIK-L26: 8 pairs, 7 of them the same handoff entry written twice with different case ("R3 Finding N" and "R3 finding N").
  - MIK-L82: 9 pairs, defect-worded review records replaced by their positive guarantee. That pattern is now forbidden in live memory, so it is off-distribution.

  So "16 → 33 real cross-record positives" overstates the gain in variety. Also, text_a and text_b are ordered by record id, not old → new.
- **Restore both dropped revisions:**
  - V4R2-TRN-0142, the Investigator "task-bound → document-bound" rename at cosine 0.967, is **1** with high confidence. It has the same subject, trigger, obligation and outcome. The identical rename on INV-0EASG7 (V4R2-TRN-0002) is already labelled 1 in train. The two Gemini passes read it literally.
  - V4R2-TRN-0103 is **1** with moderate confidence (or -1, never 0). It is a strengthening of the same source-binding duty; its next revision, 0104, is 1 in `val_hist`, so return it to `val_hist`.

## 4. The Gate 2 spot-check sample

- **The sample cannot give each judge's error rate.** The 100 come only from active, non-dissent records. Most are unanimous by construction, 39 carry no per-judge votes, and the dropped pool, 61 records including the 2 above, is never sampled. Your labels measure how often the consensus is wrong per bucket, not how often each judge is wrong.
  - Add about 20 dropped records and about 20 records where the judges disagreed, with every judge's vote stored.
- **The quotas are fixed:** 59% of mined cross-record pairs, but only 6.6% of unaudited revisions and 4.2% of synthetics. `val_hist` has no bucket. Export inclusion weights, so that population estimates can be computed.
- **Bucket size limits the conclusions:** 6–18 pairs each, so zero errors in 15 still allows about 20% error at 95% confidence. State that limit in the summary.
- **Blind mode starts OFF**, so the developer sees the current label and the AI's reasoning first. Default it to ON. For labels already given with it off, the export records the mode; report the two groups separately.

## 5. What is sound

- The seed and the sorted pools make the sample reproducible.
- The 17 dissent pairs are separate from the 100.
- `val_live` is byte-identical to v4-final.
- The hold-out SHA sidecars match.
- The near-copy gate excluded BUG-L76 and DEP-L19 on its own.
- `target_origin` is reported for every update.
- The product-baseline block shows full statements to the model, in the same form as the S1 block, which keeps the arms symmetric.
