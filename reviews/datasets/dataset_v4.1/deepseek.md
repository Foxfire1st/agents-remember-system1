# Gate 1 / 3 / 4 / 5 review — `dataset_v4.1` (DeepSeek Architect)

**Reviewer:** DeepSeek Architect `6697d147`  
**Date:** 2026-12-02  
**Scope:** read-only. I reviewed `REVIEW_BRIEF.md`, the Gate 1/4 scripts, both frozen hold-outs, `datasets/dataset_v4.1/{MANIFEST.json,all_records.json,dropped_records.json,stratified_spot_check_100.json}`, the 17 `V41-XID-*` positives, and the two dropped revisions. I ran the Gate 1 checker against `v4.1`, the Gate 4 scorer self-test, and a telemetry fail-closed probe. I did not modify the dataset or run Gate 5.

## 1. Verdict

**`CHANGES_REQUESTED`**

Gate 3/4 are mostly built, and the `v4.1` structure is sound. But there are six concrete blockers before Gate 5: nine newly added `V41-XID-*` labels are false positives, `14a` is missing from the RH hold-out, the leakage checker does not ancestry-check RH, the freezer/checker still default to `dataset_v4`, the hold-out never persists its target-origin annotations, and telemetry accepts missing dataset/hold-out hashes. Gate 5 has no durable pre-registration.

## 2. Gate 3 — nine `V41-XID-*` positives are bug-report/guarantee pairs

The 17 mined cross-ID positives are not all the same guarantee target. Nine are **bug report vs fixed guarantee** with opposite outcomes:

| Pair | Why it is not 1 |
|---|---|
| `V41-XID-0003` | A requires the tracked sibling to refuse the whole release; B describes that release deleting the tracked sibling. Opposite outcome. |
| `V41-XID-0004` | A requires every deletion class, including `arCaches`, to be receipted; B describes `arCaches` being omitted. |
| `V41-XID-0005` | A describes suppressing a history-write failure; B requires retaining it as failure. |
| `V41-XID-0006` | A describes a retry falsely reporting completion; B requires the retry to refuse on missing custody/bytes. |
| `V41-XID-0008` | A describes modules exceeding the hard/soft line limits; B requires the owners to stay within them. |
| `V41-XID-0010` | A requires bounded exact previews; B describes a preview raising validation errors. |
| `V41-XID-0011` | A requires the terminal reason to be persisted; B describes only cleanup state being persisted. |
| `V41-XID-0013` | A describes citation slots being left unlisted; B requires them found wherever rooted. |
| `V41-XID-0015` | A describes unreadable documents being treated as absent; B requires admission to fail closed. |

These are not “same subject, trigger, outcome”; they are the failure and the repair. Label `1` teaches the model that a bug report is the guarantee. The right repair is to **drop the nine** (`-1`) and keep the other eight, or rerun the mining with a hard filter excluding failure/refusal-language pairs. After dropping them, `real_diff_id` is `24`, not `33`, and the manifest must be regenerated.

The two dropped revisions are defensible under the text-only rule: `V4R2-TRN-0103` is an onboarding subject vs a file-card group, and `V4R2-TRN-0142` is task-bound vs document-bound. I would **not** restore `0142`; the literal scope differs. `V4R2-TRN-0103` is also correctly dropped.

`stratified_spot_check_100.json` is clean: 100 unique pairs, the expected quotas, and zero dissent pairs. The 17 dissent pairs remain a separate human queue.

## 3. Gate 1 — hold-out gaps

### 3.1 `14a` is missing from the RH hold-out

`f998b22` (`RH-R20a`, 2026-12-01) is post-R18 and adds four invariants (`INV-AWJRQ7`, `INV-MFT343`, `INV-MVT85F`, `INV-QDCDJD`) and modifies `INV-V207JN`/`INV-VGNZKV`. It is not in `RH_HOLDOUT_LEAVES` (`src/eval/freeze_holdouts.py:59-68`), so the frozen RH hold-out has 16 items instead of at least 22. Add `14a` as `post_r18` and re-freeze both the manifest and sidecar.

### 3.2 RH ancestry is never checked

`check_leakage_ancestry.py:143` only calls `is_git_ancestor` when `repo_key == "ar"`. The RH post-R18 suites are never ancestry-checked, despite the docstring claiming the check applies to AR and RH. Add an era-aware RH check: `post_r18` commits must not be ancestors of `02aeddc1b`; `unseen_pre_r18` suites are allowed by design but should be explicitly labeled. The current RH data happens to be post-R18, but the gate is not fail-closed.

### 3.3 Freezer and checker still bind `dataset_v4`

- `src/eval/freeze_holdouts.py:40` sets `DS_V4`; line 235 and line 251 verify against it.
- `src/eval/check_leakage_ancestry.py:215` defaults `--dataset` to `dataset_v4/all_records.json`.

The brief says both hold-outs were verified against `v4.1`; I ran the checker against `v4.1` and it returns `ok: true` with the same SHA-256, so the current data is clean. But a re-freeze would verify the wrong dataset. Parameterize or default to `dataset_v4.1` and re-freeze.

### 3.4 Target-origin annotations are not persisted

`check_holdout` assigns `it["target_origin"]` and `it["max_cos_vs_train"]` to a local copy at `check_leakage_ancestry.py:184`, but `freeze_holdouts.py` never writes the enriched `ho` back. `ho_enriched` is loaded at line 243 and then unused; the SHA is computed on the raw manifest. The frozen JSON therefore has no `target_origin` fields, even though the brief reports target-origin counts. Write the annotated manifest before hashing, then regenerate the sidecar and the report. Also state explicitly that `1` update target is `pre_cutoff_target_in_train`; that target must be excluded from the primary “unseen target” metric in Gate 5.

## 4. Gate 4 — telemetry is not actually fail-closed

`src/eval/telemetry.py:61-67` (`assert_valid_for_comparison`) checks `exit_code`, `parse_error`, and `concurrency`, but not `dataset_sha256`, `holdout_sha256`, or `raw_output_path`. My probe wrote a valid telemetry file with both hashes `null` and `raw_output_path: null`; `write_telemetry(..., fail_closed=True)` accepted it. For Gate 5, require a non-empty dataset SHA, a non-empty hold-out SHA, and a raw-output path; reject missing or malformed values. Otherwise a run cannot be tied to the dataset it scored.

`strict_scorer.py` self-test passes, and the normalization/secondary/family/duplicate logic is present. Two non-blocking tightening points:
- `secondary_target_inv_ids` scores recall and invalid IDs, but does not penalize extra valid secondary IDs; report secondary precision separately.
- `family_action` is checked for consistency, not for correctness; the report should not describe it as a scored accuracy field.
- The claimed run003/run004 byte-identical determinism is not reproducible from a stored command/artifact in the folder; keep a small `score_repeat_check.py` or a test that regenerates both SHA prefixes.

`product_baseline.py` is deterministic and uses full statements. Its known blind spots are acceptable for a control but should be stated: FTS5 is an OR of the 14 longest tokens (no stemming/prefix/semantic recall), `impact` is capped at 12 invariants, and exact file-path matching is required for anchored invariants. Do not present it as an upper bound on deterministic retrieval.

## 5. Gate 5 — no durable pre-registration

There is no `GATE5_PREREG.md` or equivalent artifact. The brief lists arms, but not the conditions needed to make the comparison honest:

- exact dataset SHA (`d161c9b8…`), hold-out SHAs, and the `v4.1.1` SHA after the nine XID drops;
- seed set and `n` per arm (at least 3 seeds for the small models);
- the `same-ID <=50%` definition. `same_id` is 280/440 = 63.6%; a 50% cap means dropping or downweighting about 120 same-ID positives, not 60, and it changes the class balance. State whether the cap is 50% of positives or 50% of train, and whether `val_live` remains fixed.
- whether “no unaudited revs” drops all 228 remaining unaudited `hist_transition` records or only the `cos < 0.75`/`strengthen` subset;
- how the `+/- 17 dissent` sensitivity is run (0 vs 1, human-gold only, or excluded) and whether it can alter the primary result;
- primary endpoint and win criteria: `val_live` **unseen-target-only**, F1/balanced accuracy with 95% cluster bootstrap, product-baseline delta, no hold-out regression, calibration, and a pre-declared minimum effect;
- the rule that `val_hist` is training-only and never cited as evaluation evidence.

Do not start GPU training until this file exists, is hashed, and is referenced from `MANIFEST.json`.

## 6. What passes

- `v4.1` total `973`: `train` 708 (`440/268`), `val_hist` 101 (`53/48`), `val_live` 164 (`42/122`).
- `val_live` SHA-256 fingerprint `9c1e3624…` is byte-identical to `v4-final`.
- `all_records.json` SHA-256 `d161c9b8…` matches the manifest.
- `V4R2-TRN-0103` and `V4R2-TRN-0142` are the two revisions dropped; both are defensible under the text-only rule.
- Gate 1 checker against `v4.1` with near-copy enabled returns `ok: true`, zero failures; both sidecars verify. Current AR hold-out target origins match the brief (`1` in train, `2` in val, `7` unseen, `1` post-cutoff).
- Gate 4 scorer self-test passes; product baseline is deterministic; telemetry has the right field inventory except the missing fail-closed checks above.
- `stratified_spot_check_100.json` is 100 unique pairs with the declared quotas and no dissent pairs.

**Bottom line:** keep the v4.1 split topology and the `val_live` freeze; repair the nine XID labels, add `14a` and the RH ancestry check, rebind the Gate 1 tools to `v4.1`, persist target origins, harden telemetry, and write the Gate 5 pre-registration. Then I will re-review.
