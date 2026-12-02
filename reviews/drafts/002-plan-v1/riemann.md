# Peer Review — Plan 002 (v1 DRAFT) & AR Ticket Draft `FEA-R04@v1` — Riemann Architect

- **Reviewer:** Riemann Architect (`98c9ab3e-ab72-448c-b7d0-614a8b8a127e`)
- **Date:** `2026-12-02`
- **Audited Artifacts:**
  - `tasks/002-plan-v1-diff-to-dossier-curator.md` (Plan 002 v1 DRAFT)
  - `tasks/002-ar-small-feature-ticket-draft.md` (`FEA-R04@v1` / `261130-FEA-L4` DRAFT)
  - `reports/phase1/upstream_hunk_data_inventory.md` & `.json`
  - Direct read-only verification against `agents-remember @ 6ac80c9f5`, `ar-agents-remember @ d1c038ea4`, and `261130_small-features/{task.json,notes/FEATURE-REQUESTS.md}`
- **Verdict:** **`CHANGES_REQUESTED`** *(Strong architectural endorsement of the upstream Diff-to-Dossier paradigm, the strictly ML-free AR seam, and Phase-0-first sequencing; **2 focused spec tightenings** below should be folded into both drafts before ratifying Plan 002 v1 and dispatching `FEA-R04@v1`.)*

---

## 1. Audit of (a) Seams 1–4, Schema Alignment & ML-Free Boundary

### Verified Clean
- **ML-free boundary is airtight:** `agents-remember` takes zero ML dependencies, zero imports/mentions of `agents-remember-system1`, and zero semantic verdicts (`INV-PPGGTW`). Graceful fallback straight to `curation-bundle.md` (`A2_worklist_bundle`) gives standalone day-one product value even if Phase 2/3 ML later hits the stop rule.
- **Zero silent drops & write authority (`Seam 2`–`Seam 4`):** Enforcing `100%` `worklist_item_id` conservation between Seam 1 and Seam 2, keeping all writes inside `knowledge_write(commit=true)` (`INV-AG8G8C`), and tying closed-loop drift monitoring (`Seam 4`) to committed `knowledge/history/<leaf>.json` + `Code-Commit:` trailers is clean and fail-closed.
- **Cross-document schema parity:** `ar-curation-bundle/v1` and the 4-seam architecture match verbatim across both drafts.

### Blocking Spec Tightening #1 — `linked_items[]` Granularity Mismatch (`(inv, hunk)` vs `worklist_item_id` + `hunks[]`)
- **Catch:** In `ar-curation-bundle/v1` (§2.1 / Ticket §3.2), `linked_items[]` emits one object per `(invariant_id, single_hunk)` pair (`pair_id`), repeating the full verbatim `invariant` object and `anchors[]` array for every hunk touching that invariant. Meanwhile:
  1. `MIK-R08` (`knowledge-worklist.json`) and `knowledge/history/*.json` emit **one disposition per `(leaf, invariant_id)`** (not per hunk), AND
  2. `upstream_hunk_data_inventory.md` §2.C's `n = 5,998` token distribution (`77.49% > 512`, `90.1% <= 8k`) is computed at the **invariant level** (all scoped hunks of `INV-*` combined).
- **Why this matters for both AR and Plan 002:**
  - *AR budget impact:* Duplicating verbatim `invariant` prose and `anchors[]` $M$ times per invariant needlessly bloats `<enclosure>/reports/` JSON and Markdown size on multi-hunk invariants.
  - *Plan 002 label-noise impact:* If `INV-X` intersects 4 hunks (3 trivial line shifts + 1 real semantic change) and gets `changed:replace` in history, training `T1` on individual `(hunk_i, INV-X)` pairs assigns false-positive `AFFECTED` labels to the 3 trivial hunks.
- **Required Fix:** Structure `linked_items[]` at **`worklist_item_id` granularity** (one entry per linked invariant carrying `hunks: [...]` ordered deterministically by `(path, base_span)`) — matching `MIK-R08` 1:1, deduplicating invariant/anchor bytes in JSON & Markdown, and aligning Seam 1 directly with `T1`'s invariant-level training unit (or, if keeping pair-level scoring for mega-diffs, explicitly defining the MIL `max_hunk` aggregation + per-invariant CRC loss $L_{\text{inv}} = \mathbb{1}\{\max_h \hat{p}(h, \text{inv}) < \lambda\}$ in Plan 002 §4.4).

---

## 2. Audit of (b) AR Invariants & `261130-FEA` Procedure (`agents-remember @ 6ac80c9f5`)

### Independently Verified Against `agents-remember @ 6ac80c9f5`
- `PUBLIC_TOOLS` count: **44** (`models/tools/public_roster.py`).
- `knowledge_read` raw docstring length: **491 chars** (`mcp/registration/knowledge.py`), leaving only `9` chars below `INV-06MGX9`'s `500`-char ceiling; tightening ~25 redundant parenthetical chars is required and must preserve all pinned substring tests.
- `mcp/read_only.py` L47 lists `"knowledge_read"` (`readOnlyHint: true`).
- `application/worktree_code_state.py::capture_worktree` + `application/knowledge_worklist/code.py::CodeTrees.open(..., object_inputs=...)` exist and support scratch `GIT_OBJECT_DIRECTORY` with `0` writes to `.git/objects`.
- `mcp/tools/knowledge_views/record_views.py` L53 defines `SINGLE_RECORD_VIEWS = ("record", "weakness", "dependent", "writers", PROPOSAL_VIEW)`.
- `261130_small-features/task.json` is `inProgress`, links Issue `#335`, has `01`–`03` `Completed`, and `notes/FEATURE-REQUESTS.md` confirms the Developer-gated Row 4 workflow (`D231`, `D236`). *(Minor factual nit: `task.json` currently has `landing: null`; PR workflow is in the master charter rather than a JSON `landing.workflow` field — adjust Ticket §1.1 wording.)*

### Blocking Spec Tightening #2 — Two-File Report Atomicity & Budget Admission (`MIK-R109` Rules 2–3)
- **Catch:** Verified directly in `application/knowledge_reports.py`: `write_report(stem, payload)` accepts **one JSON `Mapping[str, Any]`**, checks `usage + size + margin <= budget` for that single file, streams `.part`, and atomically `os.replace`s it.
- If `run_curation_bundle_view(...)` calls `write_report(...)` for `.json` and writes a companion `.md` afterward:
  1. An over-budget or failed `.md` write would leave an already-published `.json` file on disk — violating `MIK-R109` (*"An over-budget report is refused before any file is created... leaving nothing partial behind"*).
  2. Writing full diffs + verbatim prose in **both** JSON and Markdown doubles byte consumption inside `<enclosure>/reports/`, which shares the live enclosure's byte budget with tool logs.
- **Required Fix in `FEA-R04@v1`:** Specify a single combined-admission helper (e.g., `write_report_pair` in `knowledge_reports.py`) that measures `size_json + size_md` upfront, admits `usage + size_json + size_md + margin <= budget` **before** creating either `.part` file, writes both `.part` files before renaming, and unlinks any staged `.part` cleanly on error (`report-unwritable` with zero partial files). Also explicitly assert in the dirty-worktree read-only test that the **entire `knowledge_read` call path** (including outer `selected` code-tree resolution before `run_curation_bundle_view`) writes `0` bytes to `.git/objects`.

---

## 3. Audit of (c) Plan 002 Data, Backbones, Leakage/CRC & Stop Rule

### Verified Clean
- All corpus counts, token cliff percentiles (`77.49% > 512` AR scoped T1, `82.35%` RH, `90.1% <= 8k`, `99.74% <= 8k` T2), boundary leaf placement (`261125-DEP-L28.json` in `post_cutoff`), and `dev_inspected_registry.json` v3 overlap counts match `reports/phase1/upstream_hunk_data_inventory.md` verbatim.
- `DeBERTa-v3` (512 tok) disqualification for `T1` is empirically airtight; the overflow-to-`UNCERTAIN_VERIFY` rule for `tokens > model_max_length` or `diff_truncated == true` is sound.
- `B_s1_dossier` vs `A2_worklist_bundle` (NOT `A1_current`) as the decisive Phase 3 stop rule is exactly right.

### Two Plan 002 Refinements Needed Before Ratification
1. **Task 2 Unit Hygiene (Hunks vs Invariants):** §1.1 & §3.2 quote `14,678` `hunk:no_invariant` rows vs `1,684` `git_minted` invariants (`89.71%` / `8.72:1`). Clarify explicitly that `14,678` counts **hunks** while `1,684` counts **invariants**: because a single newly minted invariant typically anchors to `2–6` code hunks, the reconstructed hunk-level `NEEDS_INVARIANT` positive share will be higher (ratio narrower than `8.72:1`), and multi-hunk attribution noise must be bounded in Phase 1's `N = 50` blind double-graded audit before training.
2. **Cross-Repo Base-Rate Shift & Small-Leaf Safety Gate (RH Perspective):** RH Task 1 has **`54.55%` `AFFECTED`** (`30/55`, `0` `no_impact`) vs AR's **`12.59%`** — a **`4.3×` base-rate shift** where Split CRC's exchangeability assumption does **not** hold automatically! Add two explicit safeguards to §4.4 / Phase 2–3:
   - **Small-leaf bypass:** On tiny leaves (`<= 10` total worklist items), `A2_worklist_bundle` is already compact; skip low-risk appendix demotion (show full items) so System 1 never adds overhead or silent FN risk on small/greenfield repos like RH.
   - **Cold-repo calibration gate:** On a new repo without `>= 30` Seam 4 calibrated leaves, default to conservative escalation (or require passing the RH zero-shot OOD recall check with zero silent FNs on `30` RH `AFFECTED` items before enabling appendix demotion cross-repo).
   - **Phase 3 E2E pool clarity:** Explicitly state in `pre_registration_plan002.md` that Phase 3's `15–20` leaf E2E pool draws from the `33` AR post-cutoff **commit-clean** leaves + newly landed post-`d1c038ea4` leaves (since strictly leaf-clean has only `8` leaves, `5` of which are zero-authoring!), and stratify Phase 3 metrics by leaf size (`small <= 15` vs `medium/large > 15`) and document the exact appendix-handling rubric in the `B_s1_dossier` prompt to guard against automation bias.

---

## 4. Direct Answers to the 5 Council Review Questions (Plan 002 §7)

1. **Q1 (Supersede Plan 001 v3 Track B while keeping Track A):** **AGREE.** Plan 002 directly attacks the `88.98%` upstream noise workload rather than Plan 001 Track B's `10%–35%` downstream ceiling, while Plan 001 v3 **Track A (Whole-Memory Consolidator)** remains active and supplies `T3`/`T4` checkpoints into Seam 2.
2. **Q2 (Dispatch `FEA-R04@v1` immediately as Phase 0):** **AGREE once Tightening #1 (`linked_items[]` granularity) and Tightening #2 (`write_report_pair` combined budget/atomicity + outer `knowledge_read` zero-`.git/objects` check) are folded in** and the Developer gives `"go"` per `261130-FEA`'s `FEATURE-REQUESTS.md` charter.
3. **Q3 (`extended` disposition in Task 1):** **AGREE — keep `extended` in `AFFECTED`** (`134/7,628 = 1.76%`). Missing a needed anchor extension fails AR's `memory_quality_check` gate; keeping it in `AFFECTED` is conservative and aligned with Asymmetric Risk.
4. **Q4 (CRC $\alpha_{\text{FN}}$ & `>= 20%` efficiency bar):** **AGREE with refinement.** Use **leaf-clustered $\alpha_{\text{FN}} = 0.05$** as the primary guarantee (with `inv_id`-clustered `0.02` as secondary only if $K_{\text{pos,cal}} \ge 100$ independent clusters), and keep **`>= 20%` full-suite net reduction** in wall time + uncached tokens over `A2_worklist_bundle` as the shipping bar while pre-registering leaf-size stratification (`<= 15` vs `> 15` items).
5. **Q5 (Lean 2-backbone Phase 2 shootout):** **AGREE.** **`ModernBERT-large` (8k)** vs **`Qwen3-Reranker-0.6B` (32k)** (with `Qwen3-1.7B` LoRA strictly as an optional GPU ceiling diagnostic and Tier-0 `delete_only` + heuristics baseline for `T2`) is lean, well-justified by the `512`-token cliff proof, and avoids boiling the ocean.

---

## Summary Sign-Off Condition
Once both drafts incorporate **Tightening #1** (`linked_items[]` aligned at `worklist_item_id` + `hunks[]` or explicit MIL aggregation), **Tightening #2** (`write_report_pair` combined atomic budget admission + full-path zero-`.git/objects` test), and the **Task 2 unit + small-leaf/cold-repo OOD safeguards**, I am an immediate **`AGREE`** on both Plan 002 (v1) and `FEA-R04@v1` Phase-0 dispatch.

---

## Round 2 Sign-Off (Plan 002 v1 Rev 2 & `FEA-R04@v1` Rev 2)

- **Verdict:** **`AGREE`** — Cleared from the Riemann Architect seat to present both **Plan 002 (v1 Rev 2)** and **`FEA-R04@v1` (`261130-FEA-L4`)** to the Developer for final sign-off and Phase-0 dispatch!
- **Independently Verified in Rev 2:**
  - **Tightening #1 (`ar-curation-bundle/v1` schema):** Byte-identical across both drafts, normalized to AR camelCase (`invariantCatalog`, `familyCatalog`, `linkedItems[]` grouped 1:1 per `worklistItemId` with deterministically ordered `hunks[]`, `hasDiffHunks: false` supported for `stale_invariant`), paired with dual-level conservation and MIL aggregation.
  - **Tightening #2 (`FEA-R04@v1` AR safety & routing):** Shared `write_report_pair` with digest-keyed dedup, upfront combined `size_json + size_md` budget admission (`MIK-R109` rules 2–3), and atomic `.part` cleanup; all 3 mutation paths avoided (`capture_worktree`, `persist=False`, no writable base cache) including outer `knowledge_read` code-tree selection; real routing wired at `_ADMITTED_VIEWS` / `knowledge.py:864` / `_one_view`; verified **468-char** raw docstring (`<= 500`, preserving both pinned CLI substrings); `261130-FEA` `landing: null` nit fixed; standalone AR purity preserved.
  - **Plan 002 Rev 2 refinements (+ Opus & DeepSeek catches):** Task 2 hunk-vs-invariant unit clarity + `attach` positives + `uncovered → ONBOARDING_REQUIRED`; leaf-clustered Split CRC ($\alpha_{\text{FN}} = 0.05$, $K_{\text{pos,leaves,cal}} \ge 49$) with honest drift framing; **small-leaf bypass (`<= 10` items)** and **cold-repo calibration gate (`< 30` Seam 4 leaves)** protecting RH's `4.3×` base-rate shift; hard Phase 0 Triage-Time Gate + fair `A2` / `A2+T0` credit; Phase 0/3 leaf pool separation + leaf-size stratification (`<= 15` vs `> 15`) + Clopper-Pearson power honesty + `T3`/`T4` readiness gate.
  - **Zero local user home paths** verified in both drafts and this review.
