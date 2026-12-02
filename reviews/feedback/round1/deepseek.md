# DeepSeek adversarial read — System-1 + System-2 Curator experiment

**Date:** 2026-12-01  
**Reviewer:** DeepSeek Architect (`6697d147`), independent read  
**Inputs:** `ARCHITECT_FEEDBACK_BRIEF.md`; `AGENTS.md`; `run003` MANIFEST/REPORT/results/pack/run script; `run004` MANIFEST/REPORT; `clean_blind_eval/CLEAN_BLIND_REPORT.md` and `blind_protocol.py`; `cpu_onnx_benchmark_report.md`.  
**Scope:** read-only. I did not rerun any model or modify any run folder.

## 1. Bottom line

**Run003 does not show that frozen System 1 beats a symmetric Control on blind AR items.** It shows that System 1 helps on the 11/26 items that its v3.1 training pool had already seen, and slightly hurts on the 15/26 items that are S1-blind. The headline `22.67 vs 20.67` is a leakage-weighted average, not a blind win.

- **S1-blind items (15):** Control 91.1% vs S1 88.9% strict Action+Target — **−2.2 points**, 2 wins / 3 losses / 10 ties. In item counts: ~13.67/15 Control vs ~13.33/15 S1.
- **S1-seen items (11):** Control 63.6% vs S1 84.8% — **+21.2 points**, 6 wins / 1 loss / 4 ties. In item counts: ~7.0/11 Control vs ~9.33/11 S1.
- **All 5/5 S1-only update hits in run003 are on S1-seen items.** There are **zero blind S1 update hits**. The claimed update-recall gain is training exposure, not generalization.
- **The only fully clean S1 suite is `BLIND-POST-10` (0/10 in the v3.1 pool), and it is a regression:** Control 10.0 vs S1 8.67 `[7,9,10]`. The two non-`-9` false updates are direct FAM-ID→INV-ID prefix substitutions; the third is a low-confidence CONTRADICTS false positive.

That is not a “small regression to note.” It changes the conclusion: **run003 is an interface-debug run, not evidence for the frozen S1 design.** The next step should be a clean S1-blind rerun after the surface/scoring fixes below, not a promotion decision.

## 2. Leakage: the suite is S2-blind, not S1-blind

`run003` is labelled `split: BLIND` and the report calls the suites “completely untouched.” The pack itself records the contradiction:

| Suite | Items | `in_v31_train_pool` |
|---|---:|---:|
| BLIND-POST-10 | 10 | 0/10 |
| BLIND-BUG-L77 | 5 | 4/5 |
| BLIND-BUG-L32 | 6 | 2/6 |
| BLIND-BUG-L78 | 5 | 5/5 |
| **Total** | **26** | **11/26** |

So 11 of 26 items were in the System-1 v3.1 pool. The flag is ID-level; it is a **lower bound** on exposure, not an upper bound — training also brings family/file/statement context. The correct claim is:

> “S2 had not seen these drafts; S1 had seen 11/26 of the item IDs.”

Not “blind” without qualification. `run003` should be renamed or split into `S2-BLIND/S1-SEEN`, and every aggregate should be reported in the two columns above. The current table's `S1-only` row makes this worse: `2/2`, `2/2`, `1/1` updates look like retrieval success, but all of those update items are in the seen set.

`run004` has a different problem: its MANIFEST says **`split: DEV`**, yet the REPORT is titled “Cross-Repo Zero-Shot.” It is a clean, unseen-domain DEV run, not a blind confirmation. Its `0/21 in any training pool` claim is not recorded in the run MANIFEST or pack (no `in_v31_train_pool` field), so it is not auditable from the run folder. Treat `run004` as a **promising DEV result**; do not cite it as blind. The `RH-R18` regression (S1 6.33 vs Control 7.00) also shows the effect is not uniform.

## 3. The `SKIP_DUPLICATE` failure is an interface bug, not just model judgment

In `BLIND-BUG-L77` r2, System 1 surfaces the exact target `INV-1ZKP4R`, the verdict is `CONFLICT_OR_REPLACE`, and its guidance says “Update INV-1ZKP4R with effect=replace or resolve.” The S1 arm nevertheless emits `SKIP_DUPLICATE` and the reasoning says the existing invariant “already guarantees the exact same” policy. Control r2 emits `UPDATE_EXISTING` and is correct.

The prompt builder explains why this is not a fair test of S2:

- `format_preflight_clean()` prints only `c["existing_statement"][:220]`. `INV-1ZKP4R` is a very long paragraph; the 220-character window is the identical opening. The changed clauses (provider reset/scheduler and related lifecycle text) are outside the window. S2 sees a near-verbatim opening and reasonably calls it a duplicate.
- The builder does not print `pf["guidance"]` at all. S2 sees `rel=CONTRADICTS` and probabilities, but not the explicit “replace” recommendation. The human-readable guidance exists in the pack; the model prompt drops it.

This is an information asymmetry: System 1 scored the full pair, while System 2 got a truncated old statement and no recommendation. `BLIND-BUG-L32-3` has the same S1 target/relation and the S1 arm correctly updates; that difference is model nondeterminism, not evidence that the changed material was inside the 220-character window — its first textual difference is also beyond 220 (at 1,421). The fix is not a more forceful prompt; it is to give S2 the same evidence:

1. Show the full old statement or a **diff/changed-span summary**, not `[:220]`.
2. Show the S1 **recommended action** (or a structured `recommended_action`) with the relation confidence; keep it a hint, not a command.
3. Consider forbidding `SKIP_DUPLICATE` when `rel` is `CONTRADICTS`/`DRAFT_STRONGER`/`EXISTING_STRONGER` and relation confidence is above a calibrated floor (for example 0.65), unless S2 quotes the exact unchanged clause as counterevidence. This would not have rescued `-9` (`CONTRADICTS` confidence 0.593), which is the right behavior.

## 4. Family IDs are still a live anchoring channel

`BLIND-POST-10-5` and `-6` are both historical mints. The S1 surface shows:

- `Family Router v2 (high confidence): JOIN_FAMILY -> FAM-8P577R (P=0.850, shared_files=0)`
- `Family Router v2 (high confidence): JOIN_FAMILY -> FAM-98S8TF (P=0.861, shared_files=1)`

The S1 arm outputs `UPDATE_EXISTING INV-8P577R` and `UPDATE_EXISTING INV-98S8TF`. Those `INV-` IDs do not exist; they are the family IDs with the prefix changed. This is the same class of failure as AGENTS.md rule 10, but at the **high-confidence** end: the rule only suppresses below-threshold IDs, and `FAM-8P577R` is exactly at the 0.85 threshold. The family router is wrong on both items (historical truth has no family), so the display is not merely risky — it is false.

Also, in `format_preflight_clean()` the “high confidence” branch checks only `rec_prob >= 0.85`, not `fd["action"] == "JOIN_FAMILY"`. A top family with high probability under `UNGROUPED_OR_NEW` is still rendered as `JOIN_FAMILY`. That is a display bug independent of the model.

Recommended interface change, to be A/B tested in its own run:

- Never surface a raw `FAM-ID` to `flash_lite` (or any weak S2) in the action prompt. Show the family **title/guarantee** and an explicit label “family suggestion, not an invariant ID”; require S2 to find the ID in the snapshot if it joins.
- If IDs must be shown for exact-output reasons, put them in a separate family block and never in the same visual grammar as `INV-*`; require `family_action` to justify a join.
- Gate the family display on `P >= 0.93` **and** a margin over the second family **and** `shared_files >= 1`; `0.85` and even `0.861` are not high precision.
- Train a binary family gate with hard negatives (pure mints, same-file families, `BLIND-POST`-style mints), not just top-1 softmax. The current top-1 69.3% is not a precision guarantee.
- Fix the `fd["action"]` check in the formatter.

The `FAM-83BTBD` over-join across `BLIND-BUG-L77` r1 is the same channel: S1's family suggestion caused the weak model to collapse several distinct mints/updates into one family. `RH` in `run004` shows family hints can work on a small, obvious family space; the AR result shows they are not safe globally.

## 5. Scoring is not as strict as the report says

`AGENTS.md` rule 3 requires scoring on `action`, `target_inv_id`, `secondary_target_inv_ids`, and `family_id`, with no substring crediting. The run003 `score_strict()`:

- never reads or scores `secondary_target_inv_ids`;
- never scores `family_action`;
- computes `ungrouped_kept` from `family_id is None` alone, so `PROPOSE_NEW_FAMILY` with a null ID is credited as “ungrouped preserved” even though the model proposed a new family;
- does not penalize extra decisions, duplicate item IDs, or invalid `secondary` IDs.

`clean_blind_eval/blind_protocol.py::score_blind_strict()` is better: it records `pred_secondary` and `pred_family_action`, but still does **not** score either one. So the “strict” claim is only true for action/target and validity. A model can miss a stale secondary invariant, or output `family_action=PROPOSE_NEW_FAMILY` with `family_id=None`, and the headline is unaffected. This matters because the whole point of S1 is collision/stale detection, and `secondary_target_inv_ids` is the field that carries it.

Fix before the next run: add explicit score components for `secondary` recall/precision (or at least a hard violation count for nonexistent/retired secondary IDs), and for `family_action` consistency (`JOIN_EXISTING` requires a live ID; `UNGROUPED` requires null; `PROPOSE_NEW_FAMILY` requires null). Recompute the existing tables rather than hand-editing them.

## 6. `n=3` is too small for the claims being made

Run003's S1 run scores are `[19, 24, 25]` against Control `[21, 21, 20]`. One of three S1 runs is worse than every Control run; the mean gain is carried by two runs. There is no confidence interval, no item-level paired analysis, and no pre-registered primary endpoint beyond the prose hypothesis. The 15 S1-blind items contain only 2 wins / 3 losses / 10 ties — the sign test is not significant.

`run004` is worse for stability: Control `[13, 15, 21]`, S1 `[21, 19, 21]`. The Control's `21` in r3 shows the task is highly run-sensitive; the `RH-R06` effect (3.67 → 8.00) is large but `n=3`.

Use `flash_lite` with **n=10** on the clean S1-blind set (it is cheap), report all runs, paired item-level bootstrap or a sign/McNemar test, and pre-register the primary endpoint (strict Action+Target) plus guardrails (no suite regression, ungrouped preservation, family precision). A mean without a CI is not a result at this sample size.

## 7. Binary vs 4-class v4 head

**Yes, go binary — but do not simply threshold the existing 4-class sum.** The 4-class head is overloaded: `p_action = 1 − P(COEXISTS)` treats `EQUIVALENT`, `DRAFT_STRONGER`, `EXISTING_STRONGER`, and `CONTRADICTS` as one action. That is why `BLIND-POST-10-9` can have `P(COEXISTS)=0.141`, `P(CONTRADICTS)=0.593`, and `P_act=0.859` while the draft is actually an expansion, not a conflict. `val_live_57` at 40.4% 4-class accuracy and COEXISTS F1 0.581 is not a strong basis for a routing threshold.

A direct binary head should be trained as:

- **positive:** the draft belongs to the same existing guarantee (equivalent, clarifies, strengthens, weakens, or replaces it);
- **negative:** distinct coexisting rule (different key, actor, lifecycle phase, branch, or a genuinely new guarantee).

Then let S2 choose `UPDATE_EXISTING` vs `SKIP_DUPLICATE` vs `MINT_NEW` from the text/diff; the binary head only routes attention. Train with hard negatives from the same family/file and from pure-mint suites like `BLIND-POST`; keep `val_live_57` as validation, not blind; evaluate on a post-cutoff blind set. Calibrate and expose an abstention band, not a raw probability. `SAME` must still carry the exact target; a binary “same” without a correct target is not useful.

Keep family membership as a **separate** binary/gated head. A binary same-existing head will not fix family over-grouping.

## 8. CPU latency: the current ONNX path is not a speed win

The benchmark says it plainly:

- ONNX weight-only INT8: **4.51 s/query**;
- PyTorch CPU: **3.22 s/query**;
- GPU: **0.139 s/query**;
- dynamic INT8: collapsed agreement; not usable.

Weight-only quantization preserves parity but is **slower** on CPU, and 1.67 GB is not a meaningful win for a 4.5 s query. Drop the claim that ONNX INT8 is a CPU optimization; either use PyTorch CPU (3.22 s) or GPU.

To approach <1 s on CPU you need a smaller student, not another 8-bit wrapper:

- family router is the bottleneck at **2.59 s**; bge is only 0.44 s, spec is 1.47 s;
- distill the family classifier and the spec cross-encoder to small/base students, batch all candidates, cache family/invariant embeddings, and cascade (top-4/6 candidates only);
- validate distillation on exact replay and a clean blind set, not just logit parity;
- use GPU when present (0.139 s) and treat CPU as fallback.

There is also a measurement mismatch: the run003/run004/clean-blind S1 preflights are **GPU** (run003 reports ~147 ms for a 10-item suite; clean-blind reports 1.66 s GPU for 12 items). The CPU 4.51 s/query is not what the S1 arm wall times include. On CPU, 26 items would add ~117 s; for `deepseek` at 465 s, S1 would be net slower. Do not quote the S1 arm wall time as a CPU deployment result.

## 9. Strong models: efficiency, not accuracy

`clean_blind_eval` is honest here and the brief should keep that framing:

- **`flash`:** 17/18 both arms; wall 543.2 → 481.7 s (−11.3%); no family/ungrouped regression. This is a modest time win, not an accuracy win.
- **`deepseek-v4.1-flash` high:** 17/18 both arms; tools 77.0 → 56.5 (−26.6%); uncached in+out 261,225 → 237,086 (−9.2%); total tokens 4,146,921 → 2,669,086 (−35.6%); wall 464.4 → 465.1 s (+0.2%); family 2/2 → 1/2 `[2,0]` — a real regression on `DEP-L8` r2. The total-token figure is mostly cache; the uncached saving is single-digit.
- **`flash_lite`:** 16/18 vs 15/18 overall, but ungrouped 13.3 → 7.3/16 and `DEP-L8` 6.0 → 4.67/6. The +1 is not a safe deployment signal.

So: strong models get **no accuracy lift**; `flash` gets a small wall-time win; `deepseek` gets tool/token savings with flat wall and a family regression. Do not run S1 for strong models as an accuracy feature. If you run it, use it only as a retrieval/tool-call shortcut, strip raw family IDs, and gate on collision confidence. It is not worth the preflight cost on CPU.

## 10. Concrete next steps, in order

1. **Rename/report the split.** Add `S1-seen` vs `S1-blind` columns to `run003` and the brief; the current headline is not valid without them. Fix `run004`'s MANIFEST/report mismatch (`split: DEV` vs “zero-shot”; record `0/21` or drop it).
2. **Fix the surface before another efficacy claim.** Full statement/diff instead of `[:220]`; show recommended action; never show raw FAM-ID to weak S2 (title/guarantee only, or a separate family block); gate family on precision, margin, shared files; fix the `fd["action"]` check.
3. **Fix the scorer.** Score `secondary_target_inv_ids` and `family_action`; hard-penalize invalid/retired secondary IDs; record all fields in `rows`.
4. **Run a clean S1-blind A/B** on `BLIND-POST-10` plus post-cutoff mints/updates with `n=10`; primary endpoint strict Action+Target; pre-register; report all runs, CI, and every regression. Include an S1-seen column separately.
5. **Train the v4 binary head** with hard negatives; keep family as a separate gate; evaluate on post-cutoff blind data; do not use `val_live_57` as blind.
6. **Do not optimize CPU quantization further.** Distill the family/spec models or use GPU; the current ONNX weight-only path is slower than PyTorch CPU.
7. **Keep `run004` as DEV evidence** that S1 can help cross-repo updates; do not promote it. Its `RH-R06` 7/7 update result is the most interesting positive signal and deserves a blind rerun.

## 11. What I would say in one paragraph

The experiment has produced a useful negative result and a useful interface diagnosis, but not a validated S1 win. The apparent AR gain is concentrated entirely in the 11 items S1 trained on; on the 15 S1-blind items it is flat-to-negative, and the one fully clean suite regresses because the surface leaks family IDs and truncates the existing statement. Fix the split, the surface, and the scorer; run n=10 on clean S1-blind data; and treat `run004` as DEV until it is rerun blind. The binary head is the right direction; the CPU ONNX path is not.
