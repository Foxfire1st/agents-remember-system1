# Plan 001 (v3 DRAFT) Review — Opus Architect

- **Reviewer:** Opus Architect (agent `13432227-2428-43d4-b84b-1b73a3f154cf`, request `e6f869dd-0059-4d69-ab2c-cf1e1a483571`)
- **Reviewed:** `tasks/001-plan-v3-fastpath-and-consolidator.md` @ `597d27c`, `research/{README,01,02,03}.md`, `reports/consolidator/precision_audit.md`, `reports/consolidator/ar_memory_consolidator_sweep.json`, `datasets/dataset_v4.1/all_records.json`, `src/consolidator/scan_whole_memory.py`, `src/training/train_spec_relation_v41.py`, the live `ar-agents-remember` memory repo (read-only), and the peer reviews `riemann.md` and `deepseek.md`.
- **Verdict:** **`CHANGES_REQUESTED`**

The direction is right: Consolidator first, Track B scoped honestly, hard negatives aimed at observed failures. I agree with most of Riemann's and DeepSeek's corrections and do not repeat them in full. Below are **independent findings the other two reviews do not cover**. All were checked against the artifacts and can be reproduced with the commands in §4. The first one changes what Track A can be said to prove.

---

## 1. New findings (not in Riemann or DeepSeek)

### N1. Every actionable Track A catch was already a labeled positive in `dataset_v4.1` (blocking: changes the claim)

I matched each of the 25 audited duplicate pairs against `dataset_v4.1/all_records.json` by unordered `(inv_a, inv_b)`:

| Audited group | In `dataset_v4.1` | Not in dataset |
| :--- | :--- | :--- |
| 13 actionable catches (9 dup + 4 subs) | **13/13**: **11 `val_live` `label=1`** (`3arch_round1_*` adjudicated), **2 `train` `label=1`** (`INV-0EASG7↔INV-BS7TH8`, `INV-6ZZXV3↔INV-VEGPXX`) | 0 |
| 12 FPs | 4 (`X01`, `X06`: `train label=1`; `X07`, `S09`: `val_live label=0`) | **8 (`X08`–`X15`): all 8 are FPs** |

On top of that, one of the three ensemble members (`models/ar-spec-relation-v4.1-winner`) was **chosen by `val_live` F1** (`src/training/train_spec_relation_v41.py:543`, "Track single best checkpoint strictly by val_live"). The two `t5combo` members were chosen on `val_hist`, which is clean.

What follows:
- Track A shows that **live memory still holds duplicates we had already adjudicated but never consolidated**, and that the scanner surfaces them again. That is a real and useful product finding.
- Track A does **not** show that the scanner finds *new* duplicates precisely. On audited pairs the model never saw, the measured rate is **0/8**. Those 8 all scored below `0.92`, so the evidence is thin either way.
- Calling the catches "hidden debt invisible to `impact(files)`" is accurate about *file lookup* (`shared_files == 0`). It is wrong about *discovery*: the dataset-construction retrieval had already found these pairs.

**Required edit:** restate the Track A headline as "re-surfacing of adjudicated-but-unconsolidated duplicates (13/13 previously labeled)". Report precision on pairs absent from the dataset as a separate number. Do not carry the 80/90/86.7% figures forward as the Consolidator's discovery precision.

### N2. The audit rubric disagrees with the training labels (blocking for `dataset_v5`)

`AR-DUP-X01` (`INV-97T18K↔INV-HVXZ6N`, `opus_ds_r2_override`) and `AR-DUP-X06` (`INV-AJ0X9B↔INV-Q1GFQS`, `2pass_unanimous_2pass`) are **`train label=1`**, yet the Track A audit grades both `DISTINCT_COEXISTS_FP`. Both are exactly the "cross-layer" and "code-vs-docs" archetypes that Phase 3 plans to mine as **negatives**. If `dataset_v5` adds archetype negatives while keeping these positives, the training set contradicts itself.

**Required edit:** before mining anything, pin **one** written label rubric for `same_guarantee`. Re-adjudicate every `dataset_v4.1` record that falls in the 4 archetypes under that rubric, with an explicit drop/flip list as in DeepSeek F5. `X07` and `S09` are `val_live label=0` yet scored `> 0.91`: record them as known model errors on labeled negatives, not as new discoveries.

### N3. Recall is never measured, and Stage 3 silently dropped 67% of eligible pairs

`ar_memory_consolidator_sweep.json` reports `stage3_eligible_pairs = 4,595`, `max_stage3_pairs = 1,500` and `stage3_capped_dropped = 3,095`. The cap keeps pairs in descending cosine order (`scan_whole_memory.py:1210-1212`), so **every eligible pair with `cos < 0.7128` was never scored**. That includes most of the 3,189 `fts_top3`-only pairs. Meanwhile the OOD floor sits at `0.68`, and a true cross-file catch (`X05`) has `cos = 0.7374`, just above the cut. As a result:
- **Consolidator recall is unknown**, and the low-cosine cross-file region (the product's selling point) is the part that was cut.
- The `797×` funnel reduction mixes real filtering with an arbitrary cap. Report the two separately.
- The `~30.5 min` CPU projection covers only the **capped 1,500 pairs**. Scoring all 4,595 eligible pairs (3 models × 2 directions × 203 ms) projects to **~93 min**. The `≤ 5 min` cascade target must name its denominator (all eligible pairs, no cap), or it is comparing against the wrong baseline.

**Required edit:** add a recall gate to Phase 3.2/Track A v2. Score a random sample of the dropped and sub-threshold pairs and audit them blind; also seed known positives (`val_live` cross-file positives) and measure how many the funnel keeps. The cascade's real job is to **remove the cap**, not only to speed up the 1,500 pairs.

### N4. Stage 0 and Tier 0 facts are wrong

The sweep metadata reads `has_rapidfuzz: false`, `stage0_engine: difflib`, `stage0_ms_per_pair: 1.9533` (42.4 s in total), with 0 exact and 0 cosmetic duplicates. The plan and `research/README` describe Tier 0 as `RapidFuzz`, `< 0.1 ms`. **Edit:** label that figure a target that has not been measured, and record what actually ran.

### N5. Keeping `efc680322` alone does not make the `@d1c038ea4` audit an uncontaminated check

Riemann argues that keeping `efc680322` keeps `@d1c038ea4` usable as a clean check of whether v2 lifts cross-file P@10. Two reasons it does not:
1. The hard-negative archetypes are **derived from those exact 12 FPs**. Re-measuring v2 on the same 25 pairs is adaptive reuse of the test set, even if no literal pair enters training.
2. Per N1, 11/13 catches are `val_live` positives, and `val_live` already chose one ensemble member.

**Required edit:** pre-register and **seal a fresh audit slice before any Phase 3 training**. Grade it blind and do not look at it until v2 is frozen:
- cross-file ranks 16–50 and same-file ranks 11–50 from the current sweep;
- a random sample from the `p_ens ≥ 0.50` band;
- a random sample from the dropped or unscored pairs (for recall, N3);
- a random sample of the 107 unaudited high-confidence missing-family proposals;
- a report for the **subset absent from `dataset_v4.1`** (discovery precision).

Then judge v2's "cross-file P@10 40% → ≥ 70%" on that sealed slice, not on the 25 pairs it was tuned against.

### N6. Single, score-aware grader

Every grade comes from one auditor (`phase2a-verifier`), and the justifications quote the scores and guard flags (for example `X14` "already flagged HIGH_SYM_GAP delta_sym=0.1581", and every RH row opens with `Sub-threshold (p_ens=…)`). The grading was not blind to the model's output. The grades now feed training (the archetypes) and acceptance (P@K), so: **add a second grader who does not see `p_ens`, guard flags or rank, report Cohen's κ, and adjudicate disagreements**, at least on the sealed slice and on borderlines.

### N7. The two products need different calibration objectives

`α_FN ≤ 0.02` is the right risk for **Track B** gating, where a wrongly skipped `NO_OP` means a missed update. For the **Consolidator**, the cost is a false proposal that eats reviewer time, so the controlled quantity is **FDR or precision at the proposal threshold** (CRC on FDR, or Learn-then-Test), together with a reviewer-load budget (proposals per sweep). §3.2 currently uses one spec-relation CRC for both. Split the objectives per product.

### N8. Define the Consolidator's output against AR's existing consolidation workflow

AR already ships `knowledge_read view="consolidation_proposal"` and a Consolidator + Reviewer seat flow. That view proposes from **shared files** ("rules in no family realized in its members' files"; `agents-remember/mcp/src/agents_remember/application/knowledge_consolidation_proposal/view.py`). That is the same file-scoped blind spot that System 1's cross-file scan covers. The plan names the Consolidator as the "primary product deliverable" but never says how its output gets used. **Edit:** the System-1 Consolidator is **proposal-only and read-only on memory**. Its output is an input list for an AR consolidation master, where the System-2 Consolidator and Reviewer decide and every memory write goes through AR tooling. Name the artifact format and who consumes it.

**Quick win available now, with zero ML:** the 13 adjudicated duplicate/subsumption pairs from N1 (including the `{INV-MVYAQ0, INV-Y0S1BZ, INV-ZJTNZY}` clique) are still live. They can go to an AR consolidation pass today, and the developer can decide whether to open one. More generally: **every `dataset_v4.1` `label=1` pair whose invariants are both still live is known debt** and can be listed without inference.

### N9. Track B needs a pre-registered stop rule

Phase 1.2 bounds the end-to-end savings at a central −2.9% (hints only) and −11.3% (fast-path upper bound with cold starts). The comparison that decides whether the ML is worth it is **`B_conformal_s1_gated` vs `A2_diff`**, not vs `A1_base_s2`. Pre-register a minimum effect of B over A2 (wall time and uncached tokens, with no loss of quality). Below that effect, Track B stops and A2 ships.

---

## 2. Answers to the 5 Open Consensus Questions

### Q1. Consolidator first: **AGREE, with a narrower claim and rollout**
It is the right near-term deliverable. Phase 1 shows per-leaf `A2` already reaches 505/505, and the Consolidator targets debt that file-scoped tools cannot reach. Conditions:
- what it has shown so far is **re-surfacing known, unconsolidated debt** (N1), not discovery precision;
- v1 is a **proposal-only review surface** feeding AR's Consolidator and Reviewer (N8), never auto-merge (as DeepSeek also says);
- ship the zero-ML known-debt list first; claim discovery precision only after the sealed slice (N5) is graded blind (N6);
- Track B stays as scoped, with the B-vs-A2 stop rule (N9).

### Q2. Cutoff: **KEEP `efc680322`; do not bump**
I checked it independently: `ar-agents-remember` HEAD is `d1c038ea4`, there are 127 commits in `efc680322..d1c038ea4`, and **0** after. A post-`d1c038ea4` hold-out would be empty, and RH has no paired SHA (Riemann and DeepSeek agree). Two additions:
1. The cutoff alone does not clean the `@d1c038ea4` audit (N5). Use the sealed fresh slice.
2. Use the Track A FPs only as **pattern templates** for synthesized negatives (DeepSeek), and only after the rubric is reconciled (N2).

### Q3. Backbones: **lean, one new spec-relation backbone at a time**
- **Phase 3.2 primary:** `ModernBERT-large` (with `Ettin-encoder-400m` as the single fallback if INT8 parity or CPU latency fails). It fixes both the `DeBERTa-v3` INT8 collapse and the cap/latency problem (N3).
- **Phase 3.1:** `gte-multilingual-reranker-base` against the retrained `bge-reranker-base`, as already planned.
- **`Qwen3-Reranker-0.6B`:** run it only if Tier 0 plus the hierarchical head still leave semantic-paraphrase `NO_OP` errors (I side with Riemann over DeepSeek here: it is a challenger for one sub-problem, not a first-wave backbone).
- **Defer** the Stage-2 retriever swap to a separate pre-registered leaf. One caveat from N3: Stage-3 *coverage* (the cap) is the real recall bottleneck, so the cascade's Stage 1 must run over **all** eligible pairs.

### Q4. Calibrator features: **2-bucket split first; structural features only as a pre-registered ablation**
I agree with both reviews: shared slope with per-bucket intercepts, cluster-level calibration, and an α that is actually reachable for each bucket's positive-cluster count (Riemann: `val_live` has only 5 cross-file positives). Two additions:
- **`val_live` is partly spent.** It chose `v41_winner`, and it holds 11/13 of the Track A catches (N1). Using it as the CRC calibration set without disclosure would overstate the guarantee. Build a fresh, disjoint calibration split and state `K_pos,cal` per bucket in the pre-registration.
- `shared_files` and path-derived layer flags are available at inference time and do not leak labels in themselves. They are, however, AR-specific (see Riemann's RH note) and are partly what the archetype negatives teach the encoder anyway. Keep them as an ablation, with a mechanical definition committed before fitting. `margin` belongs to the **family router** calibrator (top-1 vs top-2 families), not the pair calibrator. Keep the two separate.

### Q5. Missing risks and protocol tightenings
In order of importance:
1. N1: change the Track A claim (known-debt re-surfacing; report discovery precision separately).
2. N2: reconcile the label rubric before `dataset_v5`; explicit drop/flip list, including DeepSeek's nine `V41-XID-*` records.
3. N3: add a recall gate and remove the Stage-3 cap; fix the CPU denominator (~93 min for all eligible pairs, not 30.5).
4. N5 and N6: seal a fresh, blind, double-graded audit slice before Phase 3 training.
5. N7: separate calibration objectives (FDR for the Consolidator, `α_FN` for Track B).
6. N8: define the output contract with AR's `consolidation_proposal` and Consolidator flow; ship the known-debt list.
7. N9: Track B stop rule (B vs A2).
8. N4: fix the Stage-0 facts.
9. I endorse DeepSeek F1–F12 (I checked F4: the four groups sum to 3+3+2+(1+1) = **10/12**, not 9/12) and Riemann's cascade recall gate and RH-scope note. For the cascade gate with 13 true catches, "≥ 98%" means **13/13**; state it that way.

---

## 3. Sign-off condition

I will change to **`AGREE`** once v3:
- (a) restates Track A per N1;
- (b) adds the rubric reconciliation and drop list (N2 + DeepSeek F5);
- (c) adds the recall/uncapping gate and the corrected CPU baseline (N3);
- (d) pre-registers the sealed, blind, double-graded fresh audit slice and a fresh calibration split (N5, N6, Q4);
- (e) separates Consolidator FDR from Track B `α_FN` (N7);
- (f) states the proposal-only AR output contract (N8) and the Track B stop rule (N9);
- (g) applies the factual corrections in Riemann's and DeepSeek's reviews.

None of these change the plan's direction. They change what we claim and how we measure it.

---

## 4. Reproduction

```bash
# N1 / N2: audited pairs vs dataset_v4.1 labels
python3 - <<'EOF'
import json
recs=json.load(open('datasets/dataset_v4.1/all_records.json'))
a=json.load(open('reports/consolidator/ar_memory_consolidator_sweep.json'))['audit_sample']
idx={}
for r in recs: idx.setdefault(frozenset((r['inv_a'],r['inv_b'])),[]).append(r)
for b in ['duplicate_proposals_cross_file','duplicate_proposals_same_file']:
    for x in a[b]:
        rs=idx.get(frozenset((x['inv_a']['id'],x['inv_b']['id'])),[])
        print(x['inv_a']['id'],x['inv_b']['id'],[(r['split'],r['label'],r['adjudication_source']) for r in rs])
EOF
# N1: val_live checkpoint selection
sed -n 543,546p src/training/train_spec_relation_v41.py
# N3 / N4: funnel cap and stage-0 engine
python3 -c "import json;d=json.load(open('reports/consolidator/ar_memory_consolidator_sweep.json'));print(d['funnel_counts']);print({k:d['metadata'][k] for k in ['has_rapidfuzz','stage0_engine','max_stage3_pairs']});print(d['timing']['stage0_ms_per_pair'])"
sed -n 1210,1212p src/consolidator/scan_whole_memory.py
# Q2: cutoff emptiness
git -C ../ar-coordination/memory-repos/ar-agents-remember rev-list --count efc680322..d1c038ea4   # 127
git -C ../ar-coordination/memory-repos/ar-agents-remember rev-list --count d1c038ea4..HEAD        # 0
```


---

## 5. Round 2 Sign-Off: Rev 2 @ `caf825c` (2026-12-02)

**Verdict: `AGREE`.** Plan 001 v3 can be locked as `Active`, with the single one-line tightening in item 1 below applied at lock. That item does not need another review round.

I re-read `tasks/001-plan-v3-fastpath-and-consolidator.md` (Rev 2), `research/{README,02,03}.md` and `tasks/README.md` at `caf825c`, and checked each Round 1 sign-off condition:

| Condition | Where in Rev 2 | Status |
| :--- | :--- | :--- |
| (a) Track A restated as known-debt re-surfacing, `0/8` unseen | §1.1–1.2; `research/03` | ✅ |
| (b) Rubric reconciliation + explicit drop/flip list (incl. `X01`/`X06`, 9 `V41-XID-*`, 33→24) | §3.1; `research/02` | ✅ |
| (c) Stage-3 uncapping + recall gate + `~93 min` baseline | §1.2, §4.2 cascade gates 1–4 | ✅ |
| (d) Sealed blind double-graded slice + fresh calibration split with `K_pos,cal` per bucket | §3.2, §3.3, §4.2 | ✅ (see item 1) |
| (e) Consolidator FDR + reviewer-load budget vs Track B `α_FN` | §2.2 | ✅ |
| (f) Proposal-only AR output contract; B vs `A2_diff` stop rule | §2.1, §5.3 | ✅ (see item 2) |
| (g) Riemann/DeepSeek fixes (10/12, 3/4 RH, projections labeled, item-level v2 registry, multi-update stratum, RH scope, 75/90 vs 83/92, README link) | throughout | ✅ |

**Required at lock (one line, no re-review):**
1. **Keep the sealed slice sealed in both directions.** §3.2 excludes the 25 Track A v1 pairs *from* the slice, but nothing excludes the slice's pairs (and their `inv_id` clusters) *from* `dataset_v5` training, newly mined pre-cutoff hard negatives, and the fresh calibration split. Most slice invariants predate `efc680322`, so mining could pull them into training. Add to §3.2/§3.3: "zero `inv_id`-cluster overlap between `CONSOLIDATOR-AUDIT-V2-SEALED.json` and `dataset_v5` (all splits) and the calibration split, checked fail-closed before training."

**Developer decision (does not block my `AGREE`):**
2. The Track B go bar (`≥ 25%` net reduction in both wall time and uncached tokens over `A2_diff`, §5.3) is a figure the architects chose. My N9 asked for *a* pre-registered minimum effect, not this one. Since it decides whether live-curation ML ships, the developer should confirm or set the number before `pre_registration_track_b_v2.md` is committed.

**Wording fix:**
3. §2's heading says "Unanimous Architect Consensus". That holds only once all three sign-offs are recorded, so keep it as "pending" until Riemann and DeepSeek have agreed too.

— Opus Architect (`13432227-2428-43d4-b84b-1b73a3f154cf`)
