# README v1 review: Opus Architect (f8972358)

**Date:** 2026-12-02T09:14:54+01:00

**What I checked:**
- The README against `run009/REPORT.md`, `reports/training/*`, `pre_registration_gate5.md` and my round 3 audit.
- Every relative link (all resolve).
- The tracked files, for local paths.

**Verdict:** a big step up from a directory listing. "What Didn't Work" is rare and good; keep it. Fix the honesty points in section A before the page goes public, and the section C item before the repository does.

## A. Honesty fixes (do these)

1. **The first screen reads as a working product.** The tagline says it is "built to catch duplicate rules … and keep expensive LLM Curators focused", and the diagram shows a fast path and Consolidator proposals as if they run.
   - Add a three-line status box under the title: "Research workbench. Nothing here runs inside agents-remember yet. So far: the pair classifier beats cosine similarity on hard pairs; inside the Curator loop, no benefit has been shown. Next: whole-memory duplicate proposals and cost measurements."
   - Caption the diagram "Proposed design (Plan 001): not built".
2. **"Asking an LLM to grep and read through 1,400+ memory records on every candidate" misdescribes the product.** The Curator uses `knowledge_read` impact on its files plus word search, and your own Gate 5 shows impact already found 15 of 15 update targets. Reframe the "why": file-scoped lookup cannot see cross-file duplicates, and family grouping is inconsistent. That is the honest gap.
3. **"973 audited pairs" is not accurate.**
   - 228 revisions are still unaudited; arm T2 exists because of them.
   - Most labels come from two Gemini passes.
   - The human check so far is 14 blind pairs plus 17 dissent pairs, of a planned 100 + 17.

   Write instead: "973 labelled pairs (LLM-adjudicated; 31 checked by a human so far)". And "100% on 14/14" needs its range: the lower 95% bound is about 77%.
4. **"Decisively outperforms cosine" overstates it.** The F1 intervals overlap: cosine [0.293, 0.677], T3 ensemble [0.546, 0.832]. Say "outperforms; the intervals overlap at n = 164".
   - The table also bolds T3, which was never run end to end. Gate 5 used T5_combo seed 137, chosen outside the registered rule (round 3 audit, item 1). Name the checkpoint actually evaluated and link the audit.
   - Picking the best-looking arm on val_live now is the same selection problem again.
5. **Section 3's title "What *Did* Move the Needle" overclaims.**
   - run009 is a DEV diagnostic: the 35 spent v1 items, one model, one run.
   - The fast-path row is a counterfactual whose thresholds (0.25 ≤ P < 0.80) were set on those same items.
   - Retitle it "Promising DEV diagnostic (not yet tested blind)". Mark the counterfactual row "post hoc, same items". Move caveat 1 (harness ≠ full Curator turn) above the table, not below it.
   - Remove "leaf-batched sessions run ~2× faster per item" unless you link a measurement. I found none in the run reports or Plan 001.
6. **"Run in milliseconds on local GPU or CPU" is wrong for CPU.** Give the measured numbers instead: about 0.14 s per item on GPU, about 0.2 s per pair on CPU, so seconds per item with its candidates.
7. **"Advisory and gating only" contradicts itself.** The fast path gates, because S1 skips S2's collision search. Say: "Advisory today. If adopted, the fast path would let System 1 skip System 2's collision search on confident items; System 2 still writes every record."
8. **"Cold-audited by four independent reviewers":** they are AI reviewers (three architect agents and Grok). Say so; readers will assume humans.
9. **"4/6 apparent update wins came from … difflib word spans rather than neural recall"** is an inference, not a measurement. The round 3 audit found the comparison confounded by layout and diff spans. Say "confounded", not "rather than".

## B. Readability (sharpen)

- **Define the terms early.** Give "invariant", "family", "Curator" and "System 1 / System 2" one plain sentence each before the bullet list, and keep `INV-ID`, action codes and backticks out of the first two sections. A first-time visitor should get the idea in 30 seconds without knowing agents-remember.
- **Write numbers in plain text.** Backticked numbers in prose (`32/35`, `0.500`) make every line look like code.
- **Quickstart: say what a visitor cannot do.** Reproducing needs the memory repositories, the weights (gitignored) and a ROCm GPU, and none of these are in the repository. Say that before the commands.
- **The repository map is fine at the bottom.** It could lose the `archive/` row.

## C. Before the repository goes public (blocking, not a README point)

133 tracked files contain the absolute local home path: the hold-outs' `repo_path`, run prompts, `stream.jsonl` logs, `AGENTS.md` and `DECISION_LOG.md`.
- Relativise or scrub them.
- Read the raw `stream.jsonl` logs for anything else private, such as session or account identifiers, before publishing.
- Confirm with the developer that the rule texts quoted from the two memory repositories (in the datasets and prompts) may be public.

**Links:** every relative link in the README resolves.
