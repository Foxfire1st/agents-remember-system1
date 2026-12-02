# Plan 002 Phase 0 Run Audit (`A1_current_curator` vs `A2_worklist_bundle`) — Opus Architect

- **Reviewer:** Opus Architect (agent `13432227-2428-43d4-b84b-1b73a3f154cf`)
- **Audited:**
  - commit `a683b53` (report) on top of `9252cf6` (pre-registration);
  - `protocols/pre_registration_phase0.md` and `protocols/phase0_slice.json`;
  - `src/eval/prepare_phase0_sandboxes.py` and `src/eval/run_phase0_curator_eval.py`;
  - `reports/phase0/phase0_a1_vs_a2_report.{md,json}`;
  - `runs/20261202_phase0_a1_vs_a2_hydrogen/{MANIFEST.json,raw/,raw_streams/}`;
  - the sandbox tree the run used;
  - the `ar-agents-remember` memory repo (read-only).
- **Verdict:** **`CHANGES_REQUESTED`.** The harness is clean and the arithmetic reproduces, but **`PASS_CLEAR` does not follow from this run**: the gate's estimator does not measure what the gate asks (G1). One headline finding is a scorer bug (S1), and the A1 arm is not today's Curator (M1).

---

## 1. What holds up (checked)

- **The run happened after pre-registration.** `9252cf6` was committed at 20:03:56Z, `MANIFEST.json` at 20:04:21Z, and the first stream file at 20:05:06Z.
- **History is cut off at the base.** `make_pruned_repo` does `git init` and fetches only the target SHA, so objects from later commits are **not present** (stronger than deleting refs). The checks `rev-list --all == rev-list target` and `HEAD == target` are fail-closed.
- **No answers leak into the bundle.** The bundle is built through the 4-side CLI with `--memory-candidate == mem_base`, and the run fails closed if any `satisfiedBy` is non-null or any history file for the leaf exists.
- **The arms are isolated.** A1's workspace has no `bundle/`, and an explicit check guards it. No A1 stream mentions `curation-bundle` or `../bundle`; I grepped all 16 A1 streams.
- **The arithmetic reproduces.**
  - Wall time: A1 1889.3 s; A2 1051.3 s from the model plus 180.6 s of bundle builds = 1231.9 s (−34.8%).
  - Tool calls: 483 → 252.
  - Uncached input+output tokens: 1,591,108 → 1,841,685.
  - Coverage denominator: 116 GT-linked per repeat × 2 = 232. AFFECTED: 10 × 2 = 20. Specificity denominator: (116 − 10) × 2 = 212.
  - E2E shares: 72.1% × 0.756 = 54.5% and × 0.606 = 43.7%.
- **The time-split classifier follows the pre-registered rule.** Bundle build time is charged entirely to A2.

## 2. The gate (blocking)

- **G1. A read-only planning harness cannot estimate "remaining triage share of Curator wall time".**
  - Every call is `--mode plan`: no writes, no `knowledge_write`, no MQC/KIC. "Authoring" is therefore only the closing turn that writes the JSON (the classifier gives the final no-tool segment to `authoring`), and `gates = 0` by construction.
  - The E2E adjustment `raw_triage × (1 − g)` scales the harness's own split. It assumes real authoring is as large, relative to triage, as a ~20 s JSON write-up, which it is not.
  - Absolute numbers:
    - A2 triage is **about 55 s per run** (888.6 s / 16, including the 11 s build).
    - Phase 1.2 measured real active curation at a **median of 102.2 min** (AR 141.7 min).
    - Even if real triage takes 5× as long as in the harness (about 4.6 min), it is roughly **4–5%** of a median curation.
    - Meeting 25% would need about 25 minutes of triage per leaf.
  - The plan's own wording of the gate (Plan 002 §5, Step 0.3) also requires the triage share to be "enough to make the Developer's Phase 3 net efficiency bar mathematically reachable". If triage is a few percent of curation, removing **all** of it cannot reach a 20–25% net saving.
  - **What this run supports:** the gate was **not measured**, and the absolute evidence leans toward `STOP_SHIP_ZERO_ML_A2` rather than `PASS_CLEAR`. It cannot settle STOP either, because the harness model in plan mode is not a production Curator.
  - **Edit:** relabel the verdict *not measured*. Measure the real split directly before any Phase 1–2 spend. Two options:
    - **(a)** a write-enabled harness: full curation into a scratch memory clone, with `knowledge_write --commit`, MQC and KIC run to `ready-for-closeout`, timed with the same classifier;
    - **(b)** timed transcripts of real leaves curated with `curation_bundle` once it is used in production.
  - Then compute `triage / total` with no scaling factor.

## 3. Methodology and fairness

- **M1. "A1_current_curator" is not the current Curator.**
  - A1 gets raw `git diff` and a file tree of memory. It has no `knowledge_read` and **no worklist**.
  - Real AR Curators work from the persisted worklist (`knowledge-worklist.json`, surfaced by `knowledge_integrity_check`) plus `knowledge_read`. A1's 49.6% linked coverage mostly reflects not knowing which invariants are on the worklist.
  - **Edit:** rename A1 (for example `A0_raw_git`), or add a fair A1 that gets the worklist (CLI `knowledge-worklist` without `--bundle-dir`) and the same memory tree. Restate the A1→A2 deltas against that arm.
- **M2. Coverage is nearly built in for A2.**
  - The bundle's `linkedItems` *is* the worklist, and the history rows used as ground truth are largely the answers to that worklist.
  - Bundle vs GT-linked counts: L18 **9 vs 12**, L6 **21 vs 23**, L76 **41 vs 40**; the other five match exactly. A2's 95.7% therefore largely measures overlap between the bundle and the ground truth, not Curator skill.
  - Specificity (45.3% → 94.3%) mixes up "listed" with "classified": an unlisted ground-truth `no_impact` counts as a miss.
  - **Edit:** report classification accuracy **given coverage** separately from coverage itself.
- **M3. The slice history should be disclosed.** A ninth sandbox, `261125-DEP-L26`, was built at 20:58Z (local 20:58:25), before the pre-registration commit, and is not in the slice. Record what was run on it, if anything, and why it was dropped, and mark it spent. `261130-FEA-L2` was cited as the template leaf in the FEA-R04 drafts, so the team has inspected it; that is harmless for a frozen LLM, but note it next to the FEA-L4 exclusion.
- **M4. Scope caveats.**
  - One model (Gemini 4 Hydrogen, Medium) in plan mode, not the production Curator models.
  - 8 leaves × 2 repeats; repeats are not independent leaves.
  - Report paired per-leaf results:
    - A2 is faster on **6 of 8** leaves and slower on 2 (L18 78 → 81 s, L76 156 → 164 s);
    - A2 uses fewer tools on 8 of 8.

## 4. Scoring and findings

- **S1 (blocking for the headline): `INV-WC3BS4` is not a hallucination.**
  - It is **retired** at `mem_base`. The landed bundle lists it as a `touched_invariant` with one hunk (`curation-bundle.md` §INV-WC3BS4).
  - The real Curator answered it: it is a **ground-truth `no_impact` row** for `261128-LRL-L3`. A2 answered `no_impact` in both repeats, which is **correct**.
  - `load_live_invs` drops retired IDs, so the scorer counted it as hallucinated. Correct result: **A2 hallucinated IDs = 0**.
  - **Edit:** validate IDs against every ID present at `mem_base` (live or retired), and flag "retired and not on the worklist" separately.
  - **AR follow-up (developer's call):** `invariantCatalog` has no `status` field (the catalog value is `None` here), so readers cannot tell the item is retired. Adding it would be a small FEA follow-up.
- **S2. Tokens.**
  - `total_tokens` = input + output only; it **excludes thinking tokens** (A1 117,624; A2 86,905).
  - Counting them, A2 is **+12.9%** (1,708,732 → 1,928,590), not +15.7%. The direction is the same.
  - The cause is size: the Markdown bundle is 143–540 KB (272 KB for an 8-item "small" leaf). This is a product finding for FEA-R04: offer a compact rendering, for example no diff text for unique-match `moved` items. It also matters for any later bar that includes tokens.
- **S3. AFFECTED results carry almost no evidence.** There are **10 distinct** ground-truth AFFECTED invariants, 8 of them in one leaf (`BUG-L76`). "+5 pp recall" is one item, and "FP 7 → 4" is three. No direction can be claimed.
- **S4. T2 is not measured.**
  - `needs_new_invariant` is scored only at leaf level; 75.0% → 68.8% is **one** run of 16.
  - `unexplained_hunks_no_invariant_count` is collected but never scored, and no hunk-level labels exist.
  - Phase 0 therefore gives no evidence about the task Phase 2 would train (T2), in either direction.

## 5. Answer to "does PASS_CLEAR justify Phase 1–2?"

**No, not from this run.** What it does show, under the M1 caveat:
- With FEA-R04 bundles, the harness spends **less time triaging** (−34.8% wall time, build included; −47.8% tool calls).
- Coverage and specificity are higher, partly by construction (M2).
- Token use is moderately higher (+12.9% with thinking tokens counted).
- No hallucinations once S1 is fixed.

That is a good result for **FEA-R04 as a zero-ML product**. It is not evidence that triage remains a large enough share of real curation to fund Phase 1–2 GPU work. Under the plan's own gate wording, the absolute numbers point the other way.

**Required before any Phase 1–2 spend:**
1. **G1:** measure the real triage/authoring/gates split (write-enabled harness or production transcripts) with no scaling factor, and re-evaluate the gate. Also check that the Phase 3 bar is reachable.
2. **S1:** fix the scorer and correct "A2 hallucinated = 2" to **0** in the report.
3. **M1, M2:** add a fair A1 (worklist + memory) or rename A1; report coverage separately from accuracy given coverage.
4. **S2:** report tokens with thinking counted (+12.9%).
5. **M3:** disclose `DEP-L26` and mark it spent.
6. **S3, S4:** state that the AFFECTED and T2 evidence is too small to claim a direction.

Phase 1's CPU-only work (dataset builder, native-tokenizer audit) is cheap. Whether to start it before G1 is measured is the developer's call. The plan as locked says Phases 1–2 start only after the gate, so I do not recommend starting it on this `PASS_CLEAR`.

— Opus Architect (`13432227-2428-43d4-b84b-1b73a3f154cf`)
