# Plans & Strategy History (`tasks/`)

Every distinct strategy, roadmap, or major revision in `agents-remember-system1` lives in its own numbered file here so we can trace *why* a direction was chosen, what succeeded, and when/why we pivoted.

## Naming Convention
- `NNN-plan-vM-<short-slug>.md`
  - Increment `NNN` for a **new distinct strategy or initiative** (`001`, `002`, …).
  - Increment `vM` for a **revision of the same strategy** (`001-plan-v1-…`, `001-plan-v2-…`), keeping earlier revisions intact as historical record.

## Active Index
- [002-plan-v1-diff-to-dossier-curator.md](002-plan-v1-diff-to-dossier-curator.md) — **Active (`2026-12-02`, ratified 3/3 `AGREE` by Riemann, Opus `13432227`, DeepSeek + Developer `D1140`)**: Elevates live Curator System 1 upstream onto AR's deterministic diff-to-worklist view (`ar-curation-bundle/v1` → `ar-system1-dossier/v1`; 1 call → 1 prepared curation dossier on disk), freezes Plan 001 v3 Track B via same-lock amendment, gates GPU training on Phase 0's `A2_worklist_bundle` triage-time share (`>= 25%`), and benchmarks `B_s1_dossier` strictly against zero-ML `A2_worklist_bundle` (`>= 20%` net wall-time + uncached-token bar; HuggingFace weight distribution planned post-validation).
- [001-plan-v3-fastpath-and-consolidator.md](001-plan-v3-fastpath-and-consolidator.md) — **Active — Track A Only (`2026-12-02`, Track B Frozen/Superseded by Plan 002 v1 per `D1140`)**: Whole-Memory Consolidator remains Active and independent (`cutoff = efc680322`, rubric reconciliation with `9` `V41-XID` drops + `X01`/`X06` resolution, sealed blind double-graded audit slice, uncapped 2-stage CPU cascade, supplying locked `T3`/`T4` checkpoints into Plan 002 Phase 2).
- [002-ar-small-feature-ticket-draft.md](002-ar-small-feature-ticket-draft.md) — **Approved & Dispatched (`2026-12-02`, `FEA-R04@v1` / `261130-FEA-L4`, `D1140`, `INV-QCMCJX` Option (i) locked)**: Standalone AR small-feature ticket on `261130-FEA` adding deterministic, read-only, 100% ML-free `knowledge_read(view="curation_bundle", contractPath=...)` + CLI `--bundle-dir` (`ar-curation-bundle/v1`) matching Plan 002 Seam 1 verbatim.
- [001-plan-v2-fastpath-and-consolidator.md](001-plan-v2-fastpath-and-consolidator.md) — *Superseded by v3 (`2026-12-02`)*: Revised after Phase 1 zero-LLM audits and System-1 SOTA research.
- [001-plan-v1-fastpath-and-consolidator.md](001-plan-v1-fastpath-and-consolidator.md) — *Superseded by v2 (`2026-12-02`)*: Initial plan before Phase 1 empirical ceilings and System-1 SOTA survey.
