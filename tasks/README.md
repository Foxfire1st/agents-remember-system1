# Plans & Strategy History (`tasks/`)

Every distinct strategy, roadmap, or major revision in `agents-remember-system1` lives in its own numbered file here so we can trace *why* a direction was chosen, what succeeded, and when/why we pivoted.

## Naming Convention
- `NNN-plan-vM-<short-slug>.md`
  - Increment `NNN` for a **new distinct strategy or initiative** (`001`, `002`, …).
  - Increment `vM` for a **revision of the same strategy** (`001-plan-v1-…`, `001-plan-v2-…`), keeping earlier revisions intact as historical record.

## Active Index
- [001-plan-v3-fastpath-and-consolidator.md](001-plan-v3-fastpath-and-consolidator.md) — **Active (`2026-12-02`, ratified 3/3 `AGREE` by Opus `13432227`, Riemann, DeepSeek)**: Locks `cutoff = efc680322`, separates Consolidator FDR (proposal-only AR contract) from Track B reachable finite-sample $\alpha_{\text{FN}}$, requires pre-Phase-3 rubric reconciliation (`9` `V41-XID` drops + `X01`/`X06` resolution) + two-way sealed blind double-graded audit slice + uncapped 2-stage CPU cascade (`~93 min` FP32 baseline), and adds a `B` vs `A2_diff` stop rule.
- [002-plan-v1-diff-to-dossier-curator.md](002-plan-v1-diff-to-dossier-curator.md) — **DRAFT (`2026-12-02`, Pending Architect Council & User Review)**: Elevates live Curator System 1 upstream onto AR's deterministic diff-to-worklist view (`ar-curation-bundle/v1` → `ar-system1-dossier/v1`; 1 call → 1 prepared curation dossier on disk, keeping Plan 001 v3 Track A Consolidator active and benchmarking `B_s1_dossier` strictly against zero-ML `A2_worklist_bundle`).
- [002-ar-small-feature-ticket-draft.md](002-ar-small-feature-ticket-draft.md) — **DRAFT (`2026-12-02`, Pending Architect Council & User Review)**: Ready-to-dispatch AR small-feature ticket (`FEA-R04@v1` / `261130-FEA-L4` on `261130-FEA`) adding deterministic, read-only, 100% ML-free `knowledge_read(view="curation_bundle", contractPath=...)` + CLI `--bundle-dir` (`ar-curation-bundle/v1`) matching Plan 002 Seam 1 verbatim.
- [001-plan-v2-fastpath-and-consolidator.md](001-plan-v2-fastpath-and-consolidator.md) — *Superseded by v3 (`2026-12-02`)*: Revised after Phase 1 zero-LLM audits and System-1 SOTA research.
- [001-plan-v1-fastpath-and-consolidator.md](001-plan-v1-fastpath-and-consolidator.md) — *Superseded by v2 (`2026-12-02`)*: Initial plan before Phase 1 empirical ceilings and System-1 SOTA survey.
