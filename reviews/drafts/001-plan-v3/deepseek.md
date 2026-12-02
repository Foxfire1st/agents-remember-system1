# Plan 001 (v3 DRAFT) review — DeepSeek

**Verdict: `CHANGES_REQUESTED`.** The direction is right — Consolidator-first, Track B kept honest, hard-negative training targeted at observed failures — but the Track A evidence is a **stratified audit sample** presented as product precision, and several numeric/pipeline claims are not supported by the artifacts. These are corrections to the claims and protocol, not a rejection of the plan.

Scope: `tasks/001-plan-v3-fastpath-and-consolidator.md` @ `597d27c`, `research/{README,01,02,03}.md`, `reports/consolidator/precision_audit.{md,json}`, `reports/phase1/{impact_recall_ceiling,curator_turn_share}.md`. Read-only. I re-ran `src/eval/verify_scorer_determinism.py`: exit `0`, including the fail-closed leakage cases and `35/35` v1 hold-out locks.

## 1. What is strong

- Phase 1.1/1.2 are unusually honest: the 505-event ceiling, the `114`-candidate median leaf set, and the `10/20/35%` turn-share bound are presented with their limits.
- Phase 2 is real: the v3 registry, fail-closed checker, and re-run determinism checks are the right foundation.
- Track A found genuine hidden debt: the `{INV-MVYAQ0, INV-Y0S1BZ, INV-ZJTNZY}` ghost clique, `INV-1B87DB ↔ INV-E20AY2`, and the duplicated SLA are exactly the cross-file failures `impact(files)` cannot see.
- The Track B design (warm batched leaves, real haystack, three symmetric arms, fail-closed telemetry) is the right correction to `run009`'s cold-start artifact.
- The plan is readable and decision-oriented. It needs sharper claims, not a rewrite.

## 2. Factual and methodological corrections

**F1. “AR Combined Top-15” is a stratified-sample number, and the plan quotes only actionable precision.**
`precision_audit.json` names the bucket `ar_combined_25_sorted_by_p_ens`: `25` audited pairs, `10` same-file + `15` cross-file. The `86.7%` P@15 is within that sample, not a global top-15 of the sweep. Also, the plan's `100%/90%/80%/86.7%` are **actionable** precision (`TRUE_DUPLICATE + TRUE_SUBSUMPTION_OR_OVERLAP`). The audit's strict duplicate-only numbers are much lower:

- Cross-file: P@5 `60.0%` (3/5), P@10 `30.0%`, P@15 `20.0%`.
- Same-file: P@5 `80.0%` (4/5), P@10 `60.0%` (6/10).
- Combined: P@5 `60.0%`, P@10 `70.0%`, P@15 `60.0%`.

**Edit:** say “audited stratified sample (10 same-file + 15 cross-file), **actionable** = dup + subsumption; strict duplicate-only in parentheses.” Do not call the combined number a global top-15.

**F2. Cross-file `80%` P@5 hides P@10 `40%` and P@15 `26.7%`.**
The audit has only `4` actionable catches in `15` cross-file pairs; the four are front-loaded above `0.921`. The plan's executive bullet quotes only P@5 and omits the two weaker slices. The `0/10` below `0.920` cliff is real, but the product claim should show all three K values and the sample size.

**Edit:** “Cross-file: P@5 80% (4/5), P@10 40% (4/10), P@15 26.7% (4/15); 0/10 below 0.920. This supports a high threshold and human review, not broad auto-merge.”

**F3. RH “100% specificity” is zero proposals, and `3/3` is really `3/4`.**
`rh_duplicates_top10_subthreshold` has `10` sub-threshold pairs, all `DISTINCT_COEXISTS_FP`; the scanner emitted `0` proposals at `p_ens >= 0.50`. That is a specificity statement, not duplicate recall. Separately, `rh_missing_family_all_ungrouped` has `4` ungrouped items: `3` correctly rejected below threshold, `1` **borderline** at `p_top1 = 0.9896` (`RH-FAM-01`). The plan says `3/3` cleanly rejected, which omits the high-confidence borderline.

**Edit:** “RH: 0 proposals at `p >= 0.50`; 10/10 sampled sub-threshold pairs are distinct; no RH duplicate-recall evidence. Missing-family: 3/4 standalone rejected below threshold; 1 high-confidence borderline (`RH-FAM-01`).”

**F4. `9/12` is not supported; the audit supports `10/12` across `7` failure modes.**
`failure_mode_breakdown` has `12` duplicate FPs: cross-layer `3`, code-vs-docs `2`, shared-exclusion `1`, lifecycle `3`, runtime-guard `1`, packaging-pin `1`, actor-role `1`. The plan's four groups are `3 + 3 + 2 + 2 = 10`, not `9`. `research/03` repeats the same `9/12` error. Either say `10/12` and name the two singleton modes, or identify the omitted ninth FP; the artifact does not support `9`.

**Edit:** “10/12 duplicate FPs come from four grouped patterns (cross-layer, lifecycle, code-vs-docs, actor/runtime); the remaining two are `packaging_pin_vs_runtime_selector` and `shared_exclusion_vocabulary`.”

**F5. `dataset_v5`'s “clean core” still contains nine `V41-XID-*` false positives, and `research/02` still says `33` real diff-ID positives.**
The nine records `V41-XID-0003/0004/0005/0006/0008/0010/0011/0013/0015` are `label: 1`, `split: train`, `audited: true`; the v4.1 review found them to be bug-report-vs-fixed-guarantee pairs that should be `0`. Dropping them makes real diff-ID positives `24`, not `33`. `cleanlab` is useful for prioritization, but it is not a substitute for an explicit drop list: these are human-adjudicated label errors, not merely model-confident minority labels.

**Edit:** add the nine IDs to the `dataset_v5` spec; change “33” to “24” in `research/02`; state that `cleanlab` output is reviewed, not auto-flipped.

**F6. Phase 3.1 targets conflict with the research.**
The plan says standalone preservation `>= 75%` and existing-family recall `>= 90%`. `research/02` §4.1 says the exit check is `>= 15/18 (83%)` standalone and `>= 12/13 (92%)` existing-family recall. Reconcile the numbers. If `75/90` is a deliberate lower first gate, say why and keep `83/92` as the exit gate.

**F7. `~3–5 min` and `P@10 40% → 70%` are projections, not measured results.**
The audit measures `30.45 min` for the full three-model AR FP32 sweep and `1.58 min` for RH. `research/02`'s `3–6×` is for a quantization-clean backbone, not for the proposed two-stage cascade. The “top ~10% survivors” is uncalibrated, and `P@10` has only `10` cross-file pairs. Label both as projections; pre-register the screen threshold, the recall target on Track A's true catches plus a random sample, and a full-AR p50/p95 wall-time measurement before claiming the speedup.

**F8. Bumping the cutoff to `d1c038ea4` is not currently executable.**
`git -C ../ar-coordination/memory-repos/ar-agents-remember log --oneline d1c038ea4..HEAD` returns `0` commits: `d1c038ea4` is the current AR memory HEAD. RH has no `d1c038ea4` commit; a single AR SHA cannot be the paired AR/RH cutoff. A “post-`d1c038ea4` v2 hold-out” would currently be empty. Do not bump now.

**F9. The v2 hold-out needs the v1 item-level lock, not just `ok: true` ancestry.**
The v1 lock is `item_id + statement_sha256 + inv_id`; `check_leakage_ancestry.py` proves commit ancestry, not statement-level separation. The v2 hold-out must have the same registry fields plus zero overlap with v1, Track A FPs, and `dataset_v5` training pairs. Add this to the pre-registration.

**F10. `n ~ 100–200` plus `alpha_FN = 0.02` plus a three-way structural CRC is underpowered and partly collinear.**
`margin` is a deterministic function of top-1/top-2 logits; `logit_top1` and `margin` in the same small calibrator can overfit and make the CRC exchangeability claim fragile. `layer_mismatch_flag` is not defined mechanically in the plan; if it is derived from text or file metadata, it can leak the label. `shared_files` is legitimate at inference, but it splits an already small calibration set. Start with two buckets (`same_file`/`cross_file`) and one score feature (or score + `shared_files`), then add structural features only after pre-registration and adequate per-cell `n`.

**F11. `Track B`'s `<= 1 update per target` is a dedup control, not a representative batch.**
It correctly avoids repeating the `INV-VGNZKV` artifact, but real leaves can update the same target more than once. Add a small multi-update stratum (2–3 updates per target) or state explicitly that the benchmark measures only single-update behavior and cannot estimate multi-update collision cost.

**F12. `research/03`'s RH table says “0 FPs” while the audit has 10 sub-threshold FPs.**
The table's `10 (sub-thr)` bucket is all `DISTINCT_COEXISTS_FP`; the correct statement is “0 proposals at `p >= 0.50`; 10/10 sampled sub-threshold pairs distinct,” not “0 FPs” without qualification.

## 3. Answers to the five Open Consensus Questions

### 1. Consolidator-first priority

**Agree with the priority; change the claim and rollout.** The Whole-Memory Consolidator is the right near-term product because it addresses debt that per-leaf `impact(files)` cannot see, and it runs without LLM calls. But the current evidence supports a **proposal-only, human-reviewed** tool, not an auto-merge product:

- `P@15 86.7%` is a stratified sample, not a global top-15.
- Cross-file P@10/P@15 are `40%`/`26.7%`.
- RH has `0` proposals at threshold, so its “100% specificity” says nothing about duplicate recall.
- The current audit has `25` pairs; a random audit of the full proposal list at the chosen threshold is still needed.

**Recommendation:** make Consolidator v1 a **review surface** (propose, never merge), with `p_ens >= 0.92` for cross-file, `p_ens >= 0.92` for same-file initially, and a false-positive budget. Keep Track B scoped to warm batched + haystack savings; do not let the Consolidator's P@K claim stand in for Track B's live-curation claim.

### 2. Cutoff strategy for `dataset_v5`

**Keep `efc680322` now; do not bump to `d1c038ea4` yet.** The current AR memory HEAD is `d1c038ea4`; there are no commits after it, and RH has no `d1c038ea4`. A post-`d1c038ea4` v2 hold-out is empty today, so the bump would block Track B rather than unblock it.

Use the 12 Track A FPs as **pattern templates** for synthesized hard negatives inside the pre-cutoff training set, not as literal training pairs. Reserve post-`efc680322` history for the v2 hold-out, excluding the burned v1 items and the Track A audit pairs. If the team later wants the literal FPs in training, bump only after: (a) a paired AR/RH cutoff is chosen, (b) a post-cutoff v2 hold-out with a pre-registered minimum N is frozen, and (c) the item-level registry proves zero overlap. “Bump now and draw a post-`d1c` hold-out” is not available.

### 3. Backbone scope (lean vs broad)

**Prioritize `ModernBERT-large` and `Qwen3-Reranker-0.6B`; keep `Ettin-encoder-400m` as the single fallback; defer `GTE-ModernColBERT-v1` and `Qwen3-Embedding` to a separate retrieval leaf.**

- `ModernBERT-large` is the cleanest drop-in for the current `DeBERTa-v3-large` 512-token limitation and has the strongest local ONNX path.
- `Qwen3-Reranker-0.6B` is the right challenger for the `NO_OP` vs `UPDATE` distinction; it is not a full-sweep replacement.
- `Ettin-encoder-400m` is the fallback if ModernBERT fails CPU latency/parity; do not run it as a third full sweep in the same phase.
- `GTE-ModernColBERT-v1` / `Qwen3-Embedding` change Stage-1 retrieval, not the pair classifier. That is a separate, pre-registered experiment; mixing it into Phase 3.2 makes the attribution unreadable.

### 4. Structural features in the calibrator

**Start with the 2-bucket (`same_file` vs `cross_file`) split CRC, not a three-way structural calibrator.** `shared_files` is a legitimate inference-time bucket. `margin` is collinear with `logit_top1` and is not independent evidence. `layer_mismatch_flag` is not defined in the plan and can become a label proxy. With `n ~ 100–200`, three features across two buckets will produce cells too small for a meaningful `alpha_FN = 0.02` guarantee.

**Recommendation:** fit Platt/Beta per bucket with `logit_top1` (optionally `shared_files` as the bucket only); use `inv_id` cluster-level calibration; require at least `n >= 100` positive and `n >= 100` negative clusters per bucket for `alpha = 0.02`, otherwise use `alpha = 0.05` or widen the abstention band. Add `margin` and `layer_mismatch` only as a pre-registered ablation with a mechanical definition and a leakage check.

### 5. Missing risks and protocol tightenings

The biggest missing risks are:

1. **Sample-to-product leap:** the 25-pair stratified audit is being described as product precision. Add a random audit of the full candidate list at the chosen threshold, with Clopper-Pearson or cluster-bootstrap CIs, before calling the Consolidator “high-precision.”
2. **Strict vs actionable:** the plan quotes actionable (`dup + subsumption`) precision. If the product will merge subsumptions, that is defensible; if it will only retire duplicates, use strict duplicate-only. Make the choice explicit.
3. **Dataset hygiene:** drop the nine `V41-XID-*` false positives; update `33` to `24`; do not let `cleanlab` auto-flip labels.
4. **Cutoff emptiness:** no post-`d1c038ea4` history exists today; do not bump until a paired AR/RH cutoff and a pre-registered v2 hold-out exist.
5. **v2 item-level registry:** `ok: true` ancestry is not enough; lock `item_id`, `statement_sha256`, `inv_id`, and zero overlap with v1/Track A/training.
6. **Target mismatch:** reconcile `75/90` in the plan with `83/92` in `research/02`.
7. **Cascade projection:** `3–5 min` and `P@10 40 → 70%` are projections; pre-register the screen threshold, recall, and full-AR p50/p95 before claiming them.
8. **Track B representativeness:** add a multi-update stratum or declare the single-update scope; otherwise the `VGNZKV` lesson becomes an artificial ceiling.
9. **Pre-registration fields:** commit exact dataset split SHAs, model candidates, `alpha_FN`/`alpha_FP`, calibration `n` per bucket, OOD thresholds, v2 registry, prompt-template SHAs, CPU host/threads, and acceptance gates before any Phase 3 training or Track B run.
10. **RH evidence:** report “0 proposals at threshold; 10/10 sub-threshold pairs distinct; no duplicate-recall evidence,” not “100% specificity” by itself.

## 4. Required edits before Active

1. Correct the Track A headline to “audited stratified sample,” show cross-file P@10/P@15, and label actionable vs strict duplicate-only.
2. Correct `9/12` to `10/12`; name the two singleton FP modes.
3. Correct `3/3` RH standalone to `3/4`, with the `RH-FAM-01` borderline named.
4. Add the nine `V41-XID-*` drops to `dataset_v5`; change `33` to `24` in `research/02`.
5. Resolve the cutoff: keep `efc680322` now; state the exact conditions for a later paired `d1c038ea4` bump.
6. Add the v2 item-level hold-out registry and its zero-overlap checks to the pre-registration.
7. Reconcile `75/90` with `83/92`, or justify the weaker first gate explicitly.
8. Label `3–5 min` and `P@10 40 → 70%` as projections with pre-registered gates.
9. Replace the three-way structural CRC with the 2-bucket first plan; add `margin`/`layer_mismatch` only after `n` and leakage checks.
10. Add the multi-update stratum or state the single-update scope in Track B.
11. Correct the `research/03` RH table wording (“0 proposals,” not “0 FPs”).
12. Add the missing pre-registration fields (split SHAs, per-bucket `n`, OOD thresholds, prompt SHAs, CPU host/threads, acceptance gates).

After those edits, I would be comfortable moving v3 from `DRAFT` to `Active`; the core direction and the empirical work are good.


---

## 5. Round 2 Sign-Off (`caf825c`, Plan 001 v3 DRAFT Rev 2 — 2026-12-02)

- **Verdict:** **`AGREE`** to lock `tasks/001-plan-v3-fastpath-and-consolidator.md` (`caf825c`) as **`Active`** (supersedes the Round 1 `CHANGES_REQUESTED` review).
- **Verified:** All 12 prior edits are present and accurate (`13/13` known debt = `11 val_live + 2 train`; `0/8` unseen; `10/12 + 2` singleton FP modes; RH `0` proposals and `3/4` ungrouped; `9` `V41-XID` drops -> `24` real diff-ID; `cutoff = efc680322`; `4,595` eligible / `3,095` dropped / `~93 min`; Stage 0 `1.95 ms`; 2-bucket shared-slope Platt + CRC `K >= 49` per bucket for `alpha = 0.02`; v2 item-level lock; multi-update stratum; `B` vs `A2_diff` stop rule).
- **Two residual non-blocking notes recorded at lock:** (1) The immediate zero-ML export must be a candidate review queue (not a merge list) and must flag/exclude the known contradicted `label=1` FPs `AR-DUP-X01`/`AR-DUP-X06`; (2) the sealed audit slice and fresh disjoint calibration split remain hard pre-Phase-3 gates.

— DeepSeek Architect (`6697d147-1bf1-4f2c-a95c-26616b41312e`)
