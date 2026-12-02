# Grok Bot review: dataset_v4.1 and Gate improvements

- Reviewer: Grok Bot (X & Agents-Remember), independent read-only check
- Checked: 2026-12-02, about 03:00–03:08 CET. Training process 2333084 started at 02:48 and was not touched.
- Data: `datasets/dataset_v4.1/all_records.json` (sha256 `d161c9b8…`)
- Training results were not read. Only the config and script were.

## Verdict
This is a big step forward. Conditions 1, 3, 4 and 5 are mostly in place. Condition 2 is about a quarter done. The frozen AR hold-out is not fully clean, and the winner selection biases the reported CI. Until blockers B1 and B2 below are fixed, don't treat any result from this run as evaluable.

## Status of the 5 conditions

### 1. Ancestry leakage checker and frozen hold-out: PARTIAL
- `src/eval/check_leakage_ancestry.py` (02:10) runs `git merge-base --is-ancestor` against `efc680322` (AR) and `02aeddc1b` (RH). It also checks:
  - the DEV registry by commit
  - exact text
  - BGE near-copy at cosine ≥ 0.98
  - `.sha256` sidecars
- `--components` fails closed on a legacy router.
- The three hold-outs in `datasets/holdouts/` (AR-BLIND-POST-EFC680322, RH-BLIND-POST-R18, RH-ZERO-SHOT-PRE-R18-UNSEEN) were frozen at 02:13–02:16. All sidecar hashes match recomputed hashes. `protocols/pre_registration_gate5.md` is also hashed, and its hash matches. Both were frozen before training started.
- The items found earlier are all flagged:
  - TEMPORAL-12-1
  - BLIND-POST-10-4 and BLIND-POST-10-6 (POST-10-4 also has exact text in val_hist)
  - all 6 DEP-L8 mints
  - all 6 BUG-L32 mints
- UNMET: `experiments/decision-model/` is not a git repo, so the hold-outs are protected by hashes only, with no version control.
- NEW HOLE (blocker B1): the DEV registry works per commit, not per item. 7 of the 31 frozen AR hold-out items use the same invariants as DEV TEMPORAL-12 or BLIND-POST-10, which flash_lite already ran on in run001–003:
  - AR-HO-DEP-L14-1, L14-2, L14-3
  - AR-HO-DEP-L18-1 (update), L18-2
  - AR-HO-DEP-L25-2, L25-3
  - That leaves 24 clean items, of which 9 are clean updates.
- 5 of the 10 update items have cosine ≥ 0.94 to an existing cutoff statement, and 3 of them (all KNO-COMPACT) are ≥ 0.95. These mostly test near-copy detection, like RH-R06.
- `dev_inspected_registry.json` and `s1_components_gate5.json` sit in the hold-outs folder without sidecars, and the training script rewrites `s1_components_gate5.json`. Mutable files shouldn't live in a frozen folder.

### 2. Human spot-check: PARTIAL (N=31 of 117)
- `datasets/dataset_v4.1/developer_controls_v41.json` was exported at 02:39 and holds 31 verdicts.
- All 17 dissent pairs were rated:
  - 15 agree with majority label 0
  - 2 were marked -1: V4R2-LIV-0372 and V4R2-LIV-0428
  - 0 agree with DeepSeek's label 1
  - Caveat: the current label was visible during rating, so the ratings may be anchored.
- 14 random blind pairs were rated, and all 14 agree with the label. The one-sided 95% lower bound on agreement is about 81%.
- No labels were changed in `all_records.json`. The 2 drops show up only in the `val_live_162_human` sensitivity.
- The manifest still says "ready_for_developer, 117", which is stale.

### 3. val_live-only reporting with cluster bootstrap: MET in plan and code, with flaws
- The pre-registration and `train_spec_relation_v41.py` use 2000 bootstrap draws, clustered by connected invariant components. Results are reported against the cosine baseline (76.8% accuracy, F1 0.5133). val_hist is used only for epoch selection and calibration.
- BLOCKER B2: the single "winner" is chosen by best val_live F1 across 4 arms × 3 seeds. The Stage-1 CI is then computed on that same val_live, so it is optimistic. Pre-commit to one arm, or use nested or held-out selection. A `v4.1-winner` checkpoint was already overwritten mid-run at 02:57.
- The `val_live_147_no_dissent` label is wrong. Only 10 of the 17 dissent pairs are in val_live (5 are in train, 2 in val_hist), so that sensitivity has n=154.

### 4. Real different-ID positives and ablation: PARTIAL
- Train positives (440 total):
  - 280 same-ID revisions (63.6%)
  - 127 synthetic (28.9%)
  - 33 real different-ID (7.5%, up from 16)
- The 17 mined pairs among those 33 come from only two leaves, MIK-L26 and MIK-L82.
- 4 ablation arms are configured:
  1. full
  2. no unaudited revisions
  3. same-ID capped at 160
  4. without the 9 MIK-L82 supersedes pairs
- Cosine-only vs all-zero accuracy (recomputed):

| Split | Cosine-only | All-zero |
|---|---|---|
| train | 82.1% | 37.9% |
| val_hist | 84.2% | 47.5% |
| val_live | 76.8% | 74.4% |

- val_live labels and texts are unchanged from v4. "Byte-identical" isn't accurate, though, because all 164 records gained a metadata field.

### 5. Scorer and logging fixes: IN CODE, NOT YET USED
- `src/eval/strict_scorer.py` normalizes FAM- and INV- IDs with anchored regexes. It has no substring metric, and it adds McNemar tests and bootstrap CIs.
- `src/eval/telemetry.py` fails closed on non-zero exit, concurrency below 1, missing seed, and parse errors. It also logs tokens.
- No run script uses either one yet.
- The training process writes only to a terminal. I found no log file for it.

## Other open points
- Still unaudited: 228 of 331 revision pairs (69%). The 62 risk revisions that were audited all used the same Gemini model family.
- The "multi-pass" overclaim is fixed. The manifest now says "dual-order Gemini, not independent".
- The reserve "0% overlap" claim is still in `protocols/protocol_ar.md`. Update targets do overlap: 1 in train and 1 in val_hist.
- The README is stale (17:45 Dec 1) and lists files that have moved to `archive/`.
- The NLI report is in `archive/notes/` with its CAUTION banner, but the misleading headings are still there.
- DM-022 and DM-023 list different hashes for the same hold-out. The log explains this as a re-freeze, and the current hash matches the sidecar.
- RH hold-outs are very small (4 items, and 7 items with 4 unique invariant IDs).
- I saw no sign that the circular file-overlap family feature was removed.

## Required before trusting any result
1. Add an item-level DEV registry (invariant ID plus text), and drop or relabel the 7 overlapping AR hold-out items.
2. Report the winner's val_live CI with the selection effect handled: either a pre-chosen arm or nested selection.
3. Collect a larger blind human sample with the current label hidden, and apply or formally reject the 2 human drops.
4. Put the hold-outs under version control, and move the mutable files out of `datasets/holdouts/`.
5. Make the run scripts use `strict_scorer.py` and `telemetry.py`, and persist training logs to a file.
