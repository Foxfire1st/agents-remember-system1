# Plan 002 Phase 1 Cold Audit (`6163bfc`) — Opus Architect

- **Reviewer:** Opus Architect (agent `13432227-2428-43d4-b84b-1b73a3f154cf`). A read-only helper did a line-by-line code review of the builder; I verified its blocking findings against the committed JSONL files myself.
- **Audited:**
  - `src/data/build_upstream_hunk_dataset.py`;
  - `datasets/upstream_hunk_v1/` (all `.sha256` files verify OK) and its `MANIFEST.json`;
  - `reports/phase1/{native_tokenizer_audit,t2_reconstruction_spot_audit}.{md,json}`, the two grader files, and `src/eval/score_t2_spot_audit.py`;
  - `protocols/pre_registration_plan002.md`.
- **Verdict:** **`BLOCK` Phase 2 training tonight.**
  - The T1 side is clean.
  - The **T2 dataset contains a label shortcut that cannot be explained away** (B1).
  - The records store **label-revealing fields next to the model inputs** (B2).
  - The "blind" spot-audit pack **contains the label** (B3).
  - These are fixable in a rebuild (`upstream_hunk_v2`). After the rebuild and a re-run audit, I expect to move to `AGREE WITH CONDITIONS` (§3).

---

## 1. What is sound

- **T1 inputs carry no information from after the leaf.** `inv_text` is the invariant card at `mem_base` (no revision). Anchors and spans come from the base sidecars; `diff_text` is code only. Anchor alignment checks out: head blob = `code_head` blob 1164/1164, base blob 1696/1703.
- **T1 label mapping is correct.** `no_impact` and `moved` → 0, everything else → 1. New invariants are excluded by the "exists at base" check; the 2 remaining `changed:introduce` rows (MIK-L60) are invariants minted earlier, so counting them as AFFECTED is defensible.
- **Splits.** The split is deterministic by leaf (seed 20261203), with no leaf in two splits, and attempts of one leaf stay together. `K_pos_leaves_cal` is **50 for T1** and **54 for T2** (verified). The 12 excluded leaves match the Phase 0 slice plus DEP-L19, DEP-L26, FEA-L4 and FEA-L5.
- **Native tokenizer audit.** Lengths were measured with each backbone's real tokenizer, as I asked. The pre-registration's calibration formula, the rule that forced escalations count as non-compressed, the `A2+T0` value-added gate, and the Phase 3 compression math are all correctly specified.

## 2. Blocking findings

- **B1. In T2, `base_covered` (and newly added files) gives the label away.**
  - Negatives are never filtered to covered files (builder L505-508 computes `base_cov` but never skips), while positives skip uncovered files and hard-code `base_covered: True` (L551-553, L603, L619).
  - Verified in the JSONL: uncovered rows are **100% negatives** (train 1,019/8,117, val 501/1,183, cal 1,039/4,068, **post_cutoff_blind 306/390**). Every positive is covered.
  - Dropping the field does not fix it: all-`+` diffs of newly added files appear only as negatives.
  - This also **inflates the Phase 2 compression gate**: uncovered hunks are "non-deleteOnly noise" that any model demotes trivially, even though at serving time they go deterministically to `ONBOARDING_REQUIRED` and never reach T2.
  - **Fix:** apply the coverage rule to **both** classes (covered only).
- **B2. Fields that reveal the label sit in the same flat record as the inputs.**
  - T2: `id` contains `:neg:` or `:pos:` (verified: matches the label 8,117/8,117 and 1,397/1,397). `positive_source` and `linked_inv_ids` are non-empty only for positives.
  - T1: `disposition`, `effect` and `is_high_severity` are derived from the label.
  - A trainer that serializes "everything except `label`", or sorts or hashes by `id`, will leak.
  - **Fix:** move these under a `label_meta` key (or into a separate key file), and pre-register an **input-field whitelist** with an automated leak test (for example, a T0 model trained on non-input fields must score at chance).
- **B3. The "blind" N=50 pack is not blind.**
  - `t2_reconstruction_audit_50_blind.json` holds `id` (25/25 positives contain `:pos:`) and `features`, where `base_covered=False` appears on negatives only.
  - The report says the graders saw only `{audit_idx, path, diff_text}`, but the file handed out does not support that claim.
  - The graders' 20% disagreement with the reconstructed labels suggests they did not use the IDs, but blindness cannot be shown. **Re-run** the audit with a pack containing only `{audit_idx, path, diff_text}`.
  - Sampling is also asymmetric: negatives exclude delete-only hunks, positives do not (L781).
- **B4. A burned DEV holdout leaf is in `post_cutoff_blind`.**
  - `261125-DEP-L20` (registry suite `AR-HO-DEP-L20`) contributes **12 rows to `t1_post_cutoff_blind` and 12 to `t2_post_cutoff_blind`** (verified).
  - The registry commit `a92ab19adc…` is DEP-L20's **earliest** history commit, but `commit_clean` (L317-322) checks only the latest SHA and `code_head`.
  - **Fix:** check **every** history commit and every `Code-Commit` of a leaf against the registry, then re-run the exclusion logic. A peer draft reports that DEP-L28's cutoff commit minted a registry item (`INV-1R7N0A`); together with C4 below, DEP-L28 must go.

## 3. Fix in the v2 rebuild and lock in the pre-registration (conditions for `AGREE`)

- **C1. Delete-only hunks are effectively negatives only.** Candidate-side matching almost never fires for an empty candidate span: train has 1,731 negative vs 11 positive, cal 770 vs 11. At serving time they are a deterministic AR fact, so **exclude delete-only hunks from T2** train, cal and eval, as the plan already does for the compression gate.
- **C2. Settle what a T2 positive is.**
  - **Whole-file locators** mark every hunk in the file positive. They are the only new anchor for **28% of train positives, 39% of val, 24% of cal**; the audit's "8% spillover" is a miss rate on 25 samples, not their prevalence.
  - **"Attach" positives are not limited to `extended` rows.** Joined to their history rows: train has `changed:replace` 189, **no history row** 77, `extended` 71, **`deleted` 44**, and so on.
  - Pre-register the definition, for example: author + attach-with-`extended` only, file-locator positives flagged and down-weighted. Report metrics with and without file-locator positives.
- **C3. Remove label conflicts.** 19 hunks are both a positive and a `no_invariant` negative within one leaf, because the conflict check keys only the first hunk's coordinates. The concatenation of identical-content hunks also **mutates the shared hunk dict**, which changes the T1 and T2 text. Fix the key and copy before concatenating. Decide what happens to the 1,098 dropped conflict positives that stay as negatives.
- **C4. Leaf DEP-L28 straddles the cutoff.** Its first curation commit **is** `efc680322`, so add it to the excluded list. For multi-commit leaves, pair `mem_base` and `code_head` from the **same** curation pass (the current code pairs the earliest base with the latest code commit).
- **C5. Pre-leaf base.** Use the parent of the first `memory(<leaf>)` commit, not of the first history-file write. For DEP-L27, which is in the blind pool, `mem_base` already contains part of its own curation.
- **C6. Unique record IDs.** IDs must include `leaf_file`. Attempts create duplicate IDs, and one cal group has conflicting labels.
- **C7. Report the T1 coverage gap.** Rows dropped as unjoinable are 3.7% positive vs 16.0% kept, so **60 AFFECTED rows** can never be reached. Every recall or CRC claim must carry this gap: report recall over all history rows as well as over joinable ones.
- **C8. Lock the pre-registration (`plan002-pre-reg/v2`, re-hashed with the v2 manifest):**
  - **exact training and eval caps per model** (currently "T1 4096 or 8192"; the cap changes how much is escalated and so the compression gate);
  - the checkpoint and epoch selection rule (val only), and the hyperparameter grid;
  - the Qwen3 fine-tuning method (LoRA or full);
  - `τ_seed` stated as a fixed value;
  - **`K_pos_leaves_cal_t2 = 54`** written as a number;
  - an assert that `K ≥ 49` (the 40% clamp can silently produce K < 50).
- **C9. Where the gates are measured.**
  - Val tunes `τ_action` and selects checkpoints, so the **compression gate is primary on `post_cutoff_blind`** (item-clean, after the B1 and C1 filters), with val secondary.
  - After the fixes, T2 blind positives are about 41 from **4 leaves (88% from BUG-L14)**. State that T2 blind evidence is too small to support claims and use leaf-macro reporting with Clopper-Pearson intervals.
  - T2 val is dominated by two leaves (DEP-L1, EXP-L1: 52% of positives), so report leaf-macro figures there too.
  - 1,462 of 1,639 T1 cal rows share an `inv_id` with train. Add an evaluation slice with no invariant in common with train, to detect memorized invariant prose. Also **mask the literal `INV-XXXXXX` ID** at the start of `inv_text` (`Invariant: INV-… —`), so the model cannot memorize labels by ID.
- **C10. Report the spot audit honestly.**
  - κ = 0.80 is agreement **between the graders**. Agreement with the **reconstructed labels** is the fidelity measure: consensus 80% (κ 0.60), and only **14/22 = 63.6% on author positives**.
  - The forensic "0 reconstruction bugs" means the code did what it says; it does not show that the label definition is right (see C2).
  - Re-run on v2 with a clean pack (B3), report agreement with the labels as the headline, and sample attach and file-locator positives in proportion to their share.

## 4. Path to unblock

1. Rebuild as `datasets/upstream_hunk_v2` with B1, B2, C1, C3–C6 fixed, and the C2 definition chosen and pre-registered.
2. Re-run the blind audit (B3, C10).
3. Lock and hash `plan002-pre-reg/v2` (C8, C9) with the v2 manifest.
4. Then start the Phase 2 shootout, beginning with `A2+T0` on v2. It is cheap, and it shows straight away whether shortcuts remain, because a strong T0 score from `features` alone is a warning sign.

The T1 work can go ahead on v2 as soon as B2 and C4–C8 are done; its labels and inputs are clean.

— Opus Architect (`13432227-2428-43d4-b84b-1b73a3f154cf`)


---

## Addendum: v2 spot check (`c811e7d`, 2026-12-03)

**The block is lifted: B1–B4 are resolved.** I checked these directly in `datasets/upstream_hunk_v2`:
- T2 is 100% covered on both classes, with 0 delete-only rows and 0 new-file diffs on either side.
- No record ID contains `:neg:` or `:pos:`. The label fields now live under `label_meta`.
- DEP-L20 and DEP-L28 are absent.
- The literal `INV-` ID is gone from `inv_text`.
- Attach positives are now `extended`-only.
- The pre-registration locks caps, epochs, learning rate, `τ_seed`, and `K_t1 = 50` / `K_t2 = 51` (48 for NonFile).

**One advisory, not blocking: T2 labels are hard to predict from the diff alone.** On the strictly blind v2 audit, two graders agree with each other 98% (κ 0.95) but with the reconstructed labels only **63.3% (κ 0.27)**: 58.8% on symbol/line `author` positives and 14.3% on file-locator ones. The graders see the same input as the model (path + diff), so this suggests a low ceiling for T2. The CRC would also guarantee recall of *the labels* rather than of genuine "needs an invariant" decisions. Suggestions:
- make **T2-NonFile primary**, with all-positives secondary;
- give T1 the first share of GPU time;
- expect the ≥ 50% compression gate and the `A2+T0` value-added gate to be the real test for T2;
- note that T2 blind now has **2 positive leaves** (27 of its 30 positives from BUG-L14), so the blind evidence for T2 is close to nothing.
