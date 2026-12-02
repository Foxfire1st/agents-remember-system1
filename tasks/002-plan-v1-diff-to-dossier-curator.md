# Plan 002 (v1 Rev 3) — Upstream Diff-to-Dossier Curator System 1 (`ar-curation-bundle/v1` → `ar-system1-dossier/v1`)

- **Date:** `2026-12-02`
- **Status:** **`Active` (Ratified `2026-12-02` — 3/3 Unanimous Architect Council `AGREE` [Riemann `98c9ab3e`, Opus `13432227`, DeepSeek `6697d147`] + Developer Approval `D1140`)**
- **Companion AR Ticket:** [`tasks/002-ar-small-feature-ticket-draft.md`](002-ar-small-feature-ticket-draft.md) (`FEA-R04@v1` / `261130-FEA-L4` on `agents-remember` small-features master `261130-FEA`, approved `D1140`)
- **Relationship to Plan 001 (v3):** [`tasks/001-plan-v3-fastpath-and-consolidator.md`](001-plan-v3-fastpath-and-consolidator.md)
  - **Plan 001 v3 Track A (Whole-Memory Consolidator)** remains **Active, independent, and unaffected** — repository-wide cross-file duplicate & missing-family consolidation solves memory debt invisible to any single-leaf diff view, and supplies the locked `T3`/`T4` checkpoints for Phase 2.
  - **Plan 001 v3 Track B (Downstream Fast-Path):** **Frozen / Superseded by Plan 002 (v1)** via same-lock amendment in Plan 001 v3 (`D1140`), so both plans never compete for the same small post-cutoff evaluation pool.
- **Grounded In:**
  - Upstream Hunk & History Data Inventory (Rev 2 with `gt_32768` & paired `T3`/`T4` bounds): [`reports/phase1/upstream_hunk_data_inventory.md`](../reports/phase1/upstream_hunk_data_inventory.md) & [`.json`](../reports/phase1/upstream_hunk_data_inventory.json)
  - Phase 1 Zero-LLM Ceilings & Track A Synthesis: [`research/03-phase1-and-track-a-empirical-findings.md`](../research/03-phase1-and-track-a-empirical-findings.md)
  - System-1 Models, Calibration & Tooling Research: [`research/01-system1-models-and-architectures.md`](../research/01-system1-models-and-architectures.md), [`research/02-training-calibration-and-tooling.md`](../research/02-training-calibration-and-tooling.md)
  - Architect Council Reviews (Rounds 1–3, 3/3 `AGREE`): [`reviews/drafts/002-plan-v1/{riemann,opus,deepseek}.md`](../reviews/drafts/002-plan-v1/)
  - Verified AR Baseline: `agents-remember @ 6ac80c9f5`, `ar-agents-remember @ d1c038ea4`, `ar-rh-proof-skeleton @ 23d47f061f93`

> [!IMPORTANT]
> ### Locked Developer Rulings (`D1140`, `2026-12-02`)
> All four Developer decisions are **locked**:
> 1. **Same-Lock Amendment to Plan 001 v3:** **Approved** — Plan 001 v3 **Track B** is formally frozen/superseded by Plan 002 (v1), while Plan 001 v3 **Track A (Whole-Memory Consolidator)** remains `Active` and independent.
> 2. **Unified Efficiency Stop-Rule Bar:** **Locked at `>= 20%` net reduction** in Curator wall time (including System-1 CPU time) + uncached tokens over `A2_worklist_bundle` (with non-inferiority recall guarantee), plus **`>= 25%`** remaining `A2` triage wall-time share for the Phase 0 triage-time gate.
> 3. **Explicit `"go"` on `FEA-R04@v1`:** **Approved (`intentReview: go`)** — [`FEA-R04@v1` / `261130-FEA-L4`](002-ar-small-feature-ticket-draft.md) dispatched on `261130-FEA` as a standalone ML-free AR small feature.
> 4. **`INV-QCMCJX` Report-Write Policy (`Opus R2-1`):** **Option (i) locked** — `curation_bundle` writes its atomic pair to `<enclosure>/reports/` (matching `writers` & `consolidation_proposal`), the real-view read-only sweep explicitly exempts only that report pair, and **`INV-QCMCJX` is updated in `FEA-R04@v1`'s `expectedKnowledgeEffects`** to document the declared report-artifact exception for `knowledge_read` report views (closing the existing `writers`/`consolidation_proposal` gap with the same wording).
> 5. **Future Distribution Note (Post-Validation):** Once a working model clears Phase 2/3 gates, weights are intended to be published on **HuggingFace** so `agents-remember` users have a simple download route to run the model locally. The exact pull/install mechanism is intentionally deferred until model efficacy is proven; `agents-remember` remains 100% ML-free and zero-external-ML-dependency throughout Phases 0–3.
> 6. **Non-Blocking Implementation Notes Adopted (`DeepSeek Round 3`):** Compute `bundleDigest` over the pre-insertion payload (with `bundleDigest` omitted or fixed placeholder, and Markdown rendered before insertion) so the digest is non-self-referential and tested for recomputability; guard against 16-hex filename collisions cleanly (or use full digest / collision refusal).

---

## 1. Executive Summary & Paradigm Shift

### 1.1 Why Plan 001 Track B Hit an E2E Ceiling — and Why Upstream Triage + Phase 0 Gate Are Required

Phase 1's empirical audits surfaced both an opportunity and an honest caveat:

1. **Downstream collision + family work is bounded to `10%–35%` of real Curator wall time** ([`research/03`](../research/03-phase1-and-track-a-empirical-findings.md)): production Curators run a median of **`102.2 min`** (`AR: 141.7 min`, `RH: 28.7 min`, pure single-pass leaves: `60.3 min`), where strict collision + family rows represent only **`12.8%–15.4%`** of history rows.
2. **Upstream curation items are `88.98%` pure noise — BUT item share is NOT automatically wall-time share (`Opus C5`):**
   - Across all `283` AR leaves (`23,990` combined Task 1 + Task 2 items in [`upstream_hunk_data_inventory.json`](../reports/phase1/upstream_hunk_data_inventory.json)):
     - **Task 1 (Pre-existing linked invariants, `N = 7,628`):** **`87.41%`** (`6,668/7,628`) are `UNCHANGED_OR_MOVED` (`4,307 no_impact` + `2,361 moved`) vs **`12.59%`** (`960/7,628`; `10.83%` excluding `134 extended`) actually `AFFECTED`.
     - **Task 2 (Unexplained code hunks vs newly minted invariants):** `14,678` `hunk:no_invariant` **hunks** vs `1,684` git-minted new **invariants** (`89.71%` / `8.72:1` at raw hunk-vs-invariant units — note hunk-level positive share is higher because one new invariant often spans multiple hunks, see §3.2!). Of resolved hunks, **`19.29%`** (`2,758/14,299`) are `deleteOnly` and **already deterministically `admits: ["no_invariant"]` in AR** (`MIK-R10` rule 4).
     - **Combined item share:** **`88.98%`** micro (`21,346/23,990`; per-leaf median **`84.85%`**, `p90 = 99.05%`) is noise vs **`11.02%`** (`2,644`) genuine invariant-authoring work (`affected + new`), with **`11.31%`** (`32/283`; post-cutoff **`21.95%`**) zero-authoring leaves.
   - **Honest Time-Headroom Disclosure:** In Phase 1.2's `n = 2` surviving worktree MCP logs, `knowledge_read` consumed **`0.0%–1.2%`** of wall span while verification/write gates (`MQC`/`KIC`/`knowledge_write`/`citation_fix`) consumed **`24.4%–39.4%`**. Many `moved`/`no_impact` rows may be batched cheaply by Curators, leaving most triage burden in `p90` leaves (`50.8+` linked invariants, `129.6+` hunks). **Therefore, Phase 0 MUST empirically measure Curator wall time split into `triage` vs `authoring` vs `gates` under `A2_worklist_bundle` (using a pre-registered deterministic wall-time classifier) before spending a single GPU hour on Phases 1–2!**

### 1.2 The Plan 002 Core Thesis (Three Staged Gates)

1. **Phase 0 (Zero-ML Standalone AR Win + Triage-Time Gate):** Land [`FEA-R04@v1` / `261130-FEA-L4`](002-ar-small-feature-ticket-draft.md) (`Seam 1`) — `knowledge_read(view="curation_bundle", contractPath=...)` + CLI `--bundle-dir` — exporting ONE normalized, deterministic, 100% ML-free JSON + Markdown bundle (`ar-curation-bundle/v1`) surfacing **all** AR deterministic facts (`deleteOnly` → `admits: ["no_invariant"]`, `coverageState`, `identicalGroupId`, unique-match `moved`). Measure `A2_worklist_bundle` vs `A1_current_curator`, and **gate Phases 1–2 on remaining `A2` triage wall-time share**.
2. **Phases 1–2 (Calibrated External System-1 Sidecar `Seam 2`):** Only if Phase 0 confirms sufficient triage headroom, train & calibrate long-context code-aware `T1` (`linked_hunk_impact`) and `T2` (`unexplained_hunk_triage`) + integrate locked Plan 001 v3 `T3`/`T4` checkpoints behind leaf-clustered Split Conformal Risk Control ($\alpha_{\text{FN}} = 0.05$) + OOD guards + small-leaf/cold-repo bypasses, emitting ONE prepared dossier (`ar-system1-dossier/v1`) with **zero silent drops**.
3. **Phase 3 (Strict `B_s1_dossier` vs Fair `A2_worklist_bundle` Stop Rule):** Judge live ML strictly against the full ML-free baseline (`A2_worklist_bundle` / `A2+T0_heuristics`) on a disjoint fresh leaf pool with a pre-registered **non-inferiority margin $\delta$** on recall AND the Developer-set net wall-time (including System-1 CPU time!) + uncached-token efficiency bar.

---

## 2. End-to-End Architecture & Explicit Hand-Off Seams

> **Cross-Document Schema Guarantee:** The `ar-curation-bundle/v1` JSON schema in §2.1 below is **100% character-for-character identical** to [`tasks/002-ar-small-feature-ticket-draft.md`](002-ar-small-feature-ticket-draft.md) §3.2. All cross-repo System-1 orchestration and seam diagrams live strictly here in Plan 002 (never inside AR's standalone requirement packet or GitHub issue).

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│  REPO 1: agents-remember (100% ML-Free, Deterministic, Read-Only, CPU-Only) │
│  --------------------------------------------------------------------------  │
│  Code B..C (capture_worktree scratch GIT_OBJECT_DIRECTORY, 0 .git writes)    │
│  Memory B..C (KnowledgeSide + directory_snapshot; 0 runtime/worklist writes) │
│         │                                                                    │
│         ▼                                                                    │
│  knowledge_worklist (compute_worklist + linkage + unexplained_items)         │
│  + knowledge_curation_bundle (build_curation_bundle + render_md)             │
│  + knowledge_reports::write_report_pair (content-addressed bundleDigest,     │
│    portable colon-free filename, upfront combined cap, diffText-only clamp)  │
│         │                                                                    │
│   MCP:  knowledge_read(view="curation_bundle", contractPath=...)             │
│   CLI:  agents-remember knowledge-worklist ... --bundle-dir <dir>            │
└─────────┼────────────────────────────────────────────────────────────────────┘
          │
          ▼  ═══ SEAM 1: Deterministic On-Disk Pre-Curation Bundle ═══
             • Exact paths returned by AR: `report` (.json) & `markdownReport`
               (.md), keyed by stripped bundleDigest (`...-<16hex>.{json,md}`)
             • schema: "ar-curation-bundle/v1" | state: "complete|incomplete"
             • Normalized invariantCatalog/familyCatalog; linkedItems[] grouped
               1:1 by worklistItemId + ordered hunks[]; persistedWorklistStatus
               ("matches"|"absent"|"stale"); zero dropped items on complete
             • ZERO ML verdicts, ZERO probabilities, ZERO System-1 coupling
          │
          ├──────────────────────────► (Fallback / Zero-ML mode: Curator reads
          │                             AR's exact `markdownReport` = Arm A2)
          ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│  REPO 2: agents-remember-system1 (Optional External Sidecar CLI)             │
│  --------------------------------------------------------------------------  │
│  1. Validate schema=="ar-curation-bundle/v1", state=="complete", exact       │
│     counts (len(linkedItems)==summary.linkedItemCount & len(unexplainedHunks)│
│     ==summary.unexplainedHunkCount), AND persistedWorklistStatus != "stale"  │
│     ("absent" proceeds cleanly; "stale"/incomplete fails closed to AR's      │
│     exact `markdownReport`!).                                                │
│  2. Structural & Bypass Gates (zero neural risk):                            │
│       • Small-leaf bypass (<= 10 total items) -> show full items (no demote) │
│       • Cold-repo gate (< 30 Seam 4 leaves) -> conservative escalate only    │
│       • coverageState=="uncovered" -> ONBOARDING_REQUIRED (NEVER T2-scored!) │
│       • hasDiffHunks==false / unjoinable / diffTruncated==true ->            │
│         UNCERTAIN_VERIFY                                                     │
│       • AR deterministic deleteOnly (admits==["no_invariant"]) ->            │
│         LIKELY_NO_INVARIANT (labeled deterministic AR fact, credited to A2!) │
│  3. Calibrated Neural Heads + Leaf-Clustered CRC + OOD Guards:               │
│       • T1: linked_hunk_impact        -> worklistItemId + hunks[] (MIL max)  │
│       • T2: unexplained_hunk_triage   -> covered unexplained hunks           │
│       • T3: duplicate_collision       -> locked Plan 001 v3 Spec-Relation v5 │
│       • T4: family_membership         -> locked Plan 001 v3 Family Router v3 │
└─────────┼────────────────────────────────────────────────────────────────────┘
          │
          ▼  ═══ SEAM 2: Prepared Curator Dossier on Disk ═══
             • <out_dir>/curator-dossier.json  (schema: "ar-system1-dossier/v1")
             • <out_dir>/curator-dossier.md    (1 file for Curator to read)
             • Buckets: ACTION_REQUIRED | ONBOARDING_REQUIRED |
               UNCERTAIN_VERIFY | LIKELY_UNCHANGED_OR_MOVED (appendix) |
               LIKELY_NO_INVARIANT (appendix)
             • Conserves 100% of BOTH worklistItemIds AND hunks (0 silent drops)
             • Carries sourceBundleDigest, worklistDigest, modelManifest
          │
          ▼  ═══ SEAM 3: System-2 Curator Consumption & Write Authority ═══
┌──────────────────────────────────────────────────────────────────────────────┐
│  System-2 Curator (LLM Agent)                                                │
│  • Reads ONE prepared dossier on disk (or AR `markdownReport` on fallback).  │
│  • Retains 100% authority over ALL dispositions & knowledge_write(commit=    │
│    true) writes (INV-AG8G8C, INV-A6571D). System 1 NEVER mutates memory.     │
└─────────┼────────────────────────────────────────────────────────────────────┘
          │
          ▼  ═══ SEAM 4: Closed-Loop Ground-Truth Harvest & Drift Monitoring ═══
             • Committed knowledge/history/<leaf>.json records final INV-* and
               hunk:<item_id> dispositions keyed identically to Seam 1's
               worklistItemId / rowSubject + Code-Commit trailer.
             • Offline post-hoc grader tracks realized per-leaf & per-item FNR
               vs CRC alpha_FN target and base-rate drift — STRICTLY separated
               from frozen pre-cutoff training splits (cutoff = efc680322).
```

### 2.1 Seam 1 — AR Deterministic Pre-Curation Bundle (`schema: "ar-curation-bundle/v1"`)

- **Producers:**
  - **MCP:** `knowledge_read(view="curation_bundle", contractPath="<leaf-series-contract>")` wired into `_ADMITTED_VIEWS` (`mcp/tools/knowledge.py:498-510`), dispatch tuple (`:864`), and `_one_view` (`:316-333`), writing atomically via shared `application/knowledge_reports.py::write_report_pair(...)` (content-addressed `bundleDigest` reuse with colon-free portable filenames + upfront combined `json + md` budget admission) and returning exact `report` and `markdownReport` paths.
  - **CLI:** `agents-remember knowledge-worklist (--contract <path> [--no-persist] | --code ... --base ... --candidate/--code-worktree ... --memory ... --memory-base ... --memory-candidate/--memory-worktree ...) --bundle-dir <dir>` (`--bundle-dir` implies non-persistence, passes `cache_directory=None`, and captures `--code-worktree` via `capture_worktree` with zero `.git/objects` writes).
- **Whole-Bundle Cap Semantics (`DeepSeek R2-B2/SF3`):** The whole-bundle byte cap **ONLY clamps `diffText` strings** (`diffTruncated: true` on clamped hunks + top-level `truncated: true`, `truncationReason: "diff_text_clamped"`) and **NEVER drops `linkedItems[]` or `unexplainedHunks[]` records**. If metadata-only serialization still exceeds the hard cap, AR emits `state: "incomplete"` (never `complete` with missing items!).
- **Canonical JSON Schema (`ar-curation-bundle/v1`) — 100% Byte-Identical to AR Ticket Draft §3.2:**

```json
{
  "schema": "ar-curation-bundle/v1",
  "state": "complete | incomplete",
  "incomplete": [{"input": "...", "detail": "..."}],
  "truncated": false,
  "truncationReason": null,
  "bundleDigest": "sha256:...",
  "gitMeta": {
    "owner": "<leaf_id or null>",
    "codeRepository": "<repo_rel_or_basename>",
    "baseCommit": "<40-hex>",
    "baseTree": "<40-hex>",
    "candidateTree": "<40-hex>",
    "codeState": "commit | working-tree",
    "memoryRepository": "<repo_rel_or_basename>",
    "memoryBaseCommit": "<40-hex>",
    "memoryBaseTree": "<40-hex>",
    "memoryCandidateTree": "<40-hex>",
    "worklistDigest": "sha256:...",
    "persistedWorklistDigest": "sha256:... | null",
    "persistedWorklistStatus": "matches | absent | stale"
  },
  "summary": {
    "changedFiles": 0,
    "totalHunks": 0,
    "linkedHunks": 0,
    "unexplainedHunkCount": 0,
    "unexplainedFileCount": 0,
    "touchedInvariants": 0,
    "staleInvariants": 0,
    "reachedFamilies": 0,
    "linkedItemCount": 0
  },
  "invariantCatalog": {
    "INV-...": {
      "id": "INV-...",
      "revision": 1,
      "title": "<string or null>",
      "statement": "<verbatim full text>",
      "applicability": "<verbatim text>",
      "conditions": ["..."],
      "exclusions": ["..."],
      "familyIds": ["FAM-..."]
    }
  },
  "familyCatalog": {
    "FAM-...": {
      "id": "FAM-...",
      "revision": 1,
      "title": "...",
      "guarantee": "<verbatim full guarantee>",
      "members": ["INV-..."],
      "routes": ["..."],
      "reachedBy": ["touched:INV-..."]
    }
  },
  "linkedItems": [
    {
      "worklistItemId": "<exact MIK-R08 item id>",
      "worklistItemKind": "touched_invariant | stale_invariant",
      "invariantId": "INV-...",
      "planning": "planned | unplanned | null",
      "satisfiedBy": "<history row id or null>",
      "hasDiffHunks": true,
      "anchors": [
        {
          "entryId": "<entry id>",
          "entryKind": "realization | proof",
          "path": "<repo-relative path>",
          "entryClass": "touched | moved_or_absent | stale_at_base | carried | untouched",
          "locator": {"kind": "symbol | line_range | file"},
          "recordedBlob": "<40-hex>",
          "recordedBlobMatchesBase": true,
          "baseSpan": [10, 42],
          "candidateSpan": [10, 45],
          "renamedTo": null,
          "uniqueMatch": null
        }
      ],
      "hunks": [
        {
          "path": "<repo-relative path>",
          "status": "modified | added | deleted | type_changed",
          "hunkSubject": "hunk:<path>@sha256:<hex>..sha256:<hex>",
          "baseSpan": [20, 5],
          "candidateSpan": [20, 8],
          "baseSha256": "sha256:... | absent",
          "candidateSha256": "sha256:... | absent",
          "deleteOnly": false,
          "diffText": "@@ -20,5 +20,8 @@\n...",
          "contextLines": 3,
          "diffTruncated": false
        }
      ]
    }
  ],
  "unexplainedHunks": [
    {
      "worklistItemId": "<exact MIK-R10 item id>",
      "worklistItemKind": "unexplained_hunk | unexplained_file",
      "subject": "hunk:<path>@sha256:<hex>..sha256:<hex> | file:<path>@<blob>",
      "rowSubject": "hunk:<item_id> | file:<path>@<blob>",
      "path": "<repo-relative path>",
      "status": "modified | added | deleted | type_changed",
      "content": "text | binary | symlink | submodule",
      "coverageState": "covered | uncovered",
      "realizationEntries": 0,
      "route": "<route or null>",
      "routeStatus": "migrated | pending",
      "admits": ["attach", "author", "no_invariant"],
      "deleteOnly": false,
      "baseSpan": [1, 0],
      "candidateSpan": [1, 14],
      "baseSha256": "sha256:... | absent",
      "candidateSha256": "sha256:... | absent",
      "diffText": "@@ -0,0 +1,14 @@\n...",
      "contextLines": 3,
      "diffTruncated": false,
      "satisfiedBy": "<history row id or null>",
      "identicalGroupId": "<stable digest or null>",
      "identicalGroupMembers": ["<path>"]
    }
  ]
}
```

### 2.2 Seam 2 — System-1 Sidecar Scorer (`schema: "ar-system1-dossier/v1"`) & Exact Conservation Rules

- **Strict Validation, Count Conservation & Staleness Rules (`Opus R2-4`, `DeepSeek R2-B2/R2-B3`):**
  - Validates `schema == "ar-curation-bundle/v1"`, `state == "complete"`, **`len(linkedItems) == summary.linkedItemCount`**, and **`len(unexplainedHunks) == summary.unexplainedHunkCount`**. On any mismatch or `state == "incomplete"`, **fails closed** straight to AR's exact returned `markdownReport` path!
  - Checks `gitMeta.persistedWorklistStatus`: **`"matches"`** and **`"absent"`** (`persistedWorklistDigest: null` on a fresh leaf before first worklist persistence) proceed cleanly without warning/refusal; **`"stale"`** (live worktree drifted from persisted `knowledge-worklist.json`) emits an explicit **STALE_WORKLIST_WARNING** and fails closed in strict Curator mode (`INV-A6571D`).
  - Whenever `truncated == true` (`truncationReason: "diff_text_clamped"`), all records are still intact (`0` dropped items) and **every item carrying any `diffTruncated == true` hunk is unconditionally escalated to `UNCERTAIN_VERIFY`**.
- **Dual-Level Conservation & MIL Aggregation (`Riemann #1`, `Opus S1/C11`):**
  - `linkedItems[]` is keyed 1:1 per `worklistItemId`. When `T1` scores an invariant across its `hunks[]` (concatenated when `<= model_max_length`, or per-hunk MIL when chunking mega-diffs), the invariant's bucket is **strictly the most urgent bucket across its hunks**: `item_bucket = max_urgency(hunk_buckets)` (`ACTION_REQUIRED > UNCERTAIN_VERIFY > LIKELY_UNCHANGED_OR_MOVED`), with per-item MIL score $\hat{p}_{\text{item}} = \max_{h \in \text{hunks}} \hat{p}(h, \text{inv})$.
  - Automated assertion enforces **100% conservation at BOTH levels**: every `worklistItemId` AND every individual hunk from Seam 1 appears in Seam 2's JSON and Markdown (`0` silent drops).
  - **Unjoinable / No-Hunk Structural Rule (`Opus S1/C11`):** Because `T1` trains only on the `78.63%` of historical items joinable to code diffs, any item with `hasDiffHunks == false` (e.g., `stale_invariant` with `hunks: []`) or unjoinable code/text is **routed deterministically to `UNCERTAIN_VERIFY`**.
- **Coverage Routing (`Opus C2`):** Under AR's `MIK-R10` rules 3–5 (`unexplained.py`), hunks in **`coverageState == "uncovered"`** files are satisfied by onboarding traces, NOT by `hunk:no_invariant` rows (`T2` has zero training exposure to uncovered files!). Seam 2 routes every `coverageState == "uncovered"` item strictly to **`ONBOARDING_REQUIRED`** — never scored by `T2` and never demoted to `LIKELY_NO_INVARIANT`.
- **Deterministic AR Facts vs Neural Scores (`Opus C1`):** AR's deterministic `deleteOnly == true` (`admits == ["no_invariant"]`) and `identicalGroupId` clusters are **already exposed in Seam 1 (`A2_worklist_bundle`)**. Seam 2 renders deterministic `deleteOnly` hunks in a separate sub-section of `LIKELY_NO_INVARIANT` clearly tagged `deterministic_ar_fact` (never credited as ML lift over `A2_worklist_bundle`!).
- **High-Confidence `T3`/`T4` Hints Only (`AGENTS.md` Rule #10):** `T3` and `T4` run only on `ACTION_REQUIRED` / `UNCERTAIN_VERIFY` items, suppress all below-threshold `INV-*`/`FAM-*` IDs, and escalate any `T3`/`T4` pair exceeding its active model's `model_max_length` to `UNCERTAIN_VERIFY`.

### 2.3 Seam 3 (Write Authority) & Seam 4 (Closed-Loop Drift Monitoring)

- **Seam 3:** System-2 Curator reads ONE prepared dossier (`curator-dossier.md`, or AR's exact `markdownReport` on fallback), verifies `ACTION_REQUIRED`, `ONBOARDING_REQUIRED`, and `UNCERTAIN_VERIFY`, spot-checks compact appendices, and retains **100% authority** for all `knowledge_write(commit=true)` writes (`INV-AG8G8C`, `INV-A6571D`). System 1 never mutates memory.
- **Seam 4:** Committed `knowledge/history/<leaf>.json` (with `Code-Commit:` trailer) grades System-1 dossier predictions post-hoc by exact `worklistItemId` / `rowSubject`, tracking empirical per-leaf and per-item FNR against our CRC target and flagging base-rate drift — **strictly quarantined from frozen pre-cutoff training splits**.

---

## 3. Empirical Data Inventory & Feasibility (Rev 3 — Exact `gt_32768`, Paired `T3`/`T4` & Pre-Cutoff vs All Distinction)

> **Data Source:** 100% verbatim from [`reports/phase1/upstream_hunk_data_inventory.json`](../reports/phase1/upstream_hunk_data_inventory.json) & [`.md`](../reports/phase1/upstream_hunk_data_inventory.md) (generated `2026-12-02T13:59:55Z` by `src/eval/audit_upstream_hunk_data.py`; AR HEAD `d1c038ea486d` / code `6ac80c9f59ef`, cutoff `efc68032278d`; RH HEAD `23d47f061f93` / code `6e86ef365cb0`).
> **Tokenizer Screening Proxy Disclosure (`DeepSeek B3`, `Opus C9`):** ALL token counts below are **DeBERTa-v3 tokenizer screening bounds** (`models/ar-spec-relation-v4.1-winner`, `DebertaV2Tokenizer`, SentencePiece 128k, `is_fast=True`, `HF_HUB_OFFLINE=1`). They serve strictly as **screening proxies** — exact retention for `ModernBERT-large` and `Qwen3-Reranker-0.6B` MUST be re-measured with each target backbone's native tokenizer in Phase 1 before locking sequence caps.

### 3.1 Corpus Scale, Temporal Split & `dev_inspected_registry.json` v3 Overlap

| Slice | Leaf/Attempt Files | Regular / Attempts | `Code-Commit:` Joinable | Touches Reg Commit | Touches Reg `inv_id` | **Clean Zero-Overlap Leaves** | Total History Rows |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AR Pre-Cutoff (`<= efc680322`) | 242 | 230 / 12 | **242 (100.0%)** | 2 | 94 | **148** | 40,819 |
| AR Post-Cutoff (`> efc680322`) | 41 | 36 / 5 | **41 (100.0%)** | 8 | 33 | **8** | 3,271 |
| AR Post-Cutoff Commit-Clean | 33 | 28 / 5 | **33 (100.0%)** | 0 | 25 | **8** *(strict leaf-clean)* | 1,987 |
| AR Post-Cutoff Strictly Leaf-Clean | 8 | 4 / 4 | **8 (100.0%)** | 0 | 0 | **8** | 127 |
| **AR All Leaves (`ar-history/v1`)** | **283** | 266 / 17 | **283 (100.0%)** | 10 | 127 | **156** | 44,090 |
| RH All Leaves (`ar-rh-proof-skeleton`) | 22 | 17 / 5 | **22 (100.0%)** | 12 | 20 | **2** | 453 |
| RH Commit-Clean / Strictly Leaf-Clean | 10 / 2 | 9 & 1 / 2 & 0 | **10 / 2 (100.0%)** | 0 / 0 | 8 / 0 | **2** | 113 / 32 |

- **Other AR history files:** `56` merge-crossing files (`39` pre / `17` post; `51` rows, no `Code-Commit:`) + `1` `converted-reviews.json` (`340` total). Boundary leaf `261125-DEP-L28.json` (opened pre-cutoff, closed post-cutoff) is strictly placed in `post_cutoff`.

### 3.2 Task 1 & Task 2 Class Balance, Unit Hygiene & `attach` Positives

| Slice | Task 1 N *(Pre-Exist)* | T1 `UNCHANGED_OR_MOVED` | T1 `AFFECTED` *(Excl. `extended`)* | T1 Fully Joinable *(Inv + Diff)* | T2 `hunk:no_inv` *(Hunks)* | T2 New INVs *(Invariants)* | Raw Hunk-vs-Inv Share *(Unit Caveat Below)* | T2 `hunk:sha256` Resolved *(Delete-Only %)* |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AR Pre-Cutoff (`<= efc680322`) | 6,878 | 5,976 (**86.89%**) | 902 (**13.11%**; 772 / 11.22%) | **5,280 (76.77%)** | 13,719 | 1,535 | 89.94% *(8.94:1)* | **13,368 (97.44%)** *(19.46%)* |
| AR Post-Cutoff (`> efc680322`) | 750 | 692 (**92.27%**) | 58 (**7.73%**; 54 / 7.2%) | **718 (95.73%)** | 959 | 149 | 86.55% *(6.44:1)* | **931 (97.08%)** *(16.86%)* |
| AR Post-Cutoff Item-Clean (`33` leaves) | 349 | 322 (**92.26%**) | 27 (**7.74%**; 27 / 7.74%) | **322 (92.26%)** | 561 | 116 | 82.87% *(4.84:1)* | **545 (97.15%)** *(14.5%)* |
| AR Post-Cutoff Leaf-Clean (`8` leaves) | 24 | 15 (**62.5%**) | 9 (**37.5%**; 9 / 37.5%) | **24 (100.0%)** | 18 | 2 | 90.0% *(9.0:1)* | **18 (100.0%)** *(0.0%)* |
| **AR All Leaves (`283`)** | **7,628** | **6,668 (87.41%)** | **960 (12.59%; 826 / 10.83%)** | **5,998 (78.63%)** | **14,678** | **1,684** | **89.71%** *(8.72:1)* | **14,299 (97.42%)** *(19.29%)* |
| RH All Leaves (`22`, Zero-Shot OOD) | 55 | 25 (**45.45%**) | 30 (**54.55%**; 27 / 49.09%) | **51 (92.73%)** | 94 | 31 | 75.2% *(3.03:1)* | **94 (100.00%)** *(21.28%)* |

- **Task 2 Unit Hygiene (`Riemann §3.1`) & `attach` Positives (`Opus C3`):**
  1. **Hunks vs Invariants:** `14,678` counts individual **hunks**, whereas `1,684` counts newly minted **invariants**. Because one new invariant typically anchors to `2–6` code hunks, the true reconstructed **hunk-level** `NEEDS_INVARIANT` positive share will be materially higher than `10.29%` (negative:positive ratio narrower than `8.72:1`).
  2. **Covered-File Scope Only (`Opus C2`):** Per `MIK-R10` rules 3–5, the `14,678` `hunk:no_invariant` rows represent **covered-file** hunks only; uncovered files are handled by onboarding traces (`ONBOARDING_REQUIRED`).
  3. **Author + Attach Reconstruction (`Opus C3`):** Per `unexplained.py:16-19`, a covered unexplained hunk can be satisfied by `no_invariant`, **`author`** (minting a new invariant, `1,535` pre-cutoff), OR **`attach`** (attaching an existing invariant's new realization entry over the hunk, appearing in history as `extended` — `130` pre-cutoff / `4` post-cutoff pre-existing rows). Phase 1's dataset builder MUST reconstruct `NEEDS_INVARIANT` positive hunks from **BOTH `author` (git-minted new invariants) AND `attach` (`extended` anchor additions)**, excluding hunks already linked to pre-existing base anchors, and verify reconstruction fidelity in Phase 1's `N = 50` blind double-graded spot check before training.
- **Per-Leaf Workload (AR `n = 283`):** Linked `INV-*` med `12.0` (`p75=25.0`, `p90=50.8`, `max=1,357.0`); `hunk:no_inv` med `9.0` (`p75=43.5`, `p90=129.6`, `max=1,316.0`); New INVs med `3.0` (`p75=7.0`, `p90=14.0`, `max=95.0`). Combined micro pure-noise item share: **`88.98%`** (`21,346/23,990`; post `88.86%`; per-leaf median `84.85%`; zero-authoring leaves `11.31%` / post `21.95%`). RH micro noise share: `66.11%` (`119/180`). Unmatched AR `hunk:sha256` (`379/14,678 = 2.58%`) are stale pre-rebase rows.

### 3.3 Full-Corpus Token Distributions — DeBERTa-v3 Screening Bounds (`T1`, `T2`, Paired `T3` & Paired `T4`)

> *Screening Proxy Notice:* Measured with offline `DebertaV2Tokenizer` (`is_fast=True`, 128k SentencePiece). Re-measure with `ModernBERT-large` and `Qwen3-Reranker-0.6B` native tokenizers in Phase 1!

| Task & Input Representation | N | `p50` | `p90` | `p95` | `p99` | `max` | **`% > 512`** | **`% > 8192`** (`<= 8k`) | **`% > 32768`** (`<= 32k`) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **T1 AR All: Scoped Hunk Diff + Pre-Leaf Inv** | 5,998 | 1,057.5 | 8,142.0 | 15,577.1 | 36,941.8 | 295,402.0 | **77.49%** *(4,648)* | **9.90%** *(594; `90.10%`)* | **1.42%** *(85; `98.58%`)* |
| **T1 AR Pre-Cutoff (Train/Cal Pool): Scoped + Inv** | 5,280 | 1,079.5 | 8,160.2 | 15,105.1 | 36,958.3 | 295,402.0 | **77.65%** *(4,100)* | **9.94%** *(525; `90.06%`)* | **1.48%** *(78; `98.52%`)* |
| T1 AR Post-Cutoff: Scoped Hunk Diff + Inv | 718 | 922.5 | 7,581.4 | 19,623.2 | 24,663.8 | 119,060.0 | **76.32%** *(548)* | **9.61%** *(69; `90.39%`)* | **0.97%** *(7; `99.03%`)* |
| **T1 AR All: Full Linked-File Diff + Pre-Leaf Inv** | 5,998 | 2,124.0 | 14,599.3 | 23,953.1 | 50,762.1 | 294,990.0 | **89.85%** *(5,389)* | **19.61%** *(1,176; `80.39%`)* | **2.97%** *(178; `97.03%`)* |
| T1 RH All: Scoped Hunk Diff + Pre-Leaf Inv | 51 | 1,216.0 | 4,377.0 | 11,977.5 | 68,149.5 | 120,367.0 | **82.35%** *(42)* | **7.84%** *(4; `92.16%`)* | **1.96%** *(1; `98.04%`)* |
| **T2 AR All: Unexplained Hunk (`unified=3`)** | 14,299 | 180.0 | 413.0 | 683.3 | 2,978.1 | 433,938.0 | **7.11%** *(1,017)* | **0.26%** *(37; `99.74%`)* | **0.06%** *(8; `99.94%`)* |
| T2 AR Pre-Cutoff: Unexplained Hunk (`unified=3`) | 13,368 | 179.0 | 407.3 | 669.0 | 2,856.3 | 433,938.0 | **7.00%** *(936)* | **0.18%** *(24; `99.82%`)* | **0.01%** *(2; `99.99%`)* |
| T2 AR All: Unexplained Hunk (`unified=0`) | 14,299 | 111.0 | 351.0 | 603.1 | 2,922.1 | 433,938.0 | **5.95%** *(851)* | **0.26%** *(37; `99.74%`)* | **0.06%** *(8; `99.94%`)* |
| T2 RH All: Unexplained Hunk (`unified=3` / `0`) | 94 | 214.5 / 132.0 | 382.2 / 318.4 | 528.2 / 486.5 | 1,159.9 / 1,113.4 | 1,890 / 1,849 | **5.32%** *(5)* | **0.0%** *(0; `100.0%`)* | **0.0%** *(0; `100.0%`)* |
| **T3 Paired: `dataset_v4.1` Statement Pairs** | 973 | 105.0 | 215.0 | 262.0 | 490.2 | 869.0 | **1.03%** *(10)* | 0.0% *(`100.0%`)* | 0.0% *(`100.0%`)* |
| **T3 Paired: `dataset_v4.1` Live Full-Card Pairs** | 710 | 445.0 | 760.7 | 907.0 | 6,839.0 | 6,839.0 | **37.18%** *(264)* | 0.0% *(`100.0%`)* | 0.0% *(`100.0%`)* |
| **T3 Paired: AR / RH Same-Family Full-Card Pairs** | 3,602 / 81 | 352.0 / 681.0 | 551.0 / 990.0 | 621.0 / 1,197.0 | 784.0 / 1,286.0 | 1,197 / 1,450 | **13.55%** / **98.77%** | 0.0% *(`100.0%`)* | 0.0% *(`100.0%`)* |
| **T4 Paired: AR / RH Statement vs Fam Guarantee** | 774 / 27 | 199.5 / 266.0 | 357.7 / 307.8 | 383.0 / 327.7 | 525.6 / 412.4 | 662 / 442 | **1.29%** / **0.0%** | 0.0% *(`100.0%`)* | 0.0% *(`100.0%`)* |
| **T4 Paired: AR / RH Full Inv Card vs Full Fam Card** | 774 / 27 | 457.5 / 578.0 | 659.7 / 797.0 | 740.7 / 827.1 | 947.5 / 1,080.4 | 1,291 / 1,168 | **36.82%** / **81.48%** | 0.0% *(`100.0%`)* | 0.0% *(`100.0%`)* |

**Key Screening Conclusions (Pending Native-Tokenizer Re-Measurement in Phase 1):**
- **512-tok `DeBERTa-v3` is disqualified for `T1`** (`77.49%` AR All / `77.65%` AR Pre-Cutoff scoped; `89.85%` full-file exceed 512 tok under this proxy) AND for **full-card paired `T3`/`T4`** (`13.55%–37.18%` AR and `81.48%–98.77%` RH exceed 512 tok; only statement-only `T3`/`T4` stay **`98.71%–100.0%` `<= 512`**, with RH T4 at `27/27 = 100.0%` — `DeepSeek SF2`).
- **8k vs 32k exact measured proxy retention (`AR All` vs `AR Pre-Cutoff` explicitly distinguished — `DeepSeek SF1`):**
  - **8k:** retains **`90.10%` AR All / `90.06%` AR Pre-Cutoff** scoped `T1`, **`99.74%` AR All / `99.82%` AR Pre-Cutoff** `T2` (`unified=3`), and **`100.0%`** paired `T3`/`T4` full-card.
  - **32k:** retains **`98.58%` AR All** (`85/5,998` `> 32k`) / **`98.52%` AR Pre-Cutoff** (`78/5,280` `> 32k`) scoped `T1`, and **`99.94%` AR All** (`8/14,299` `> 32k`) / **`99.99%` AR Pre-Cutoff** (`2/13,368` `> 32k`) `T2` (`unified=3`).
- **Universal Overflow Rule (`T1`, `T2`, `T3`, `T4`):** Any input exceeding its active checkpoint's `model_max_length` — or any item carrying a `diffTruncated == true` hunk — **MUST escalate to `UNCERTAIN_VERIFY`** (never silently truncated into a low-risk bucket!).

### 3.4 Strict Leakage, Cutoff, Replay History Cutoff & Evaluation Pool Separation

1. **Frozen Cutoff (`cutoff = efc680322`) & Honest Calibration Allocation (`Opus R2-5`):** 100% of `T1`/`T2` training, validation, and calibration come strictly from AR `pre_cutoff <= efc680322` (`242` closed leaves, of which **at most `~170` contain any `changed`/`deleted`/`extended` `INV-*` row**). A standard `25%` leaf-grouped `cal` split yields **`~42` positive cal leaves** (`1/43 = 0.0233 <= 0.05` under the `39 <= K < 49` zero-miss rule); alternatively, Phase 1 may purposefully allocate **`~29%` of positive pre-cutoff leaves** to `cal` (`train` ~56% / `val` ~15% / `cal` ~29%) to achieve $K_{\text{pos,leaves,cal}} \ge 49$ with 1-miss finite-sample headroom (exact choice locked in `protocols/pre_registration_plan002.md` before training).
2. **Fail-Closed `DEV` Exclusion (`protocols/registry/dev_inspected_registry.json` v3):** Verified via `src/eval/check_leakage_ancestry.py`.
3. **Strict Phase 0 vs Phase 3 Pool Separation & Fresh-Leaf Minimum (`Opus C6`):**
   - Today's post-cutoff pool has `33` commit-clean leaves (`349` item-clean `T1` items, `27 AFFECTED`, `561` hunks, `116` new INVs) and `8` strictly leaf-clean leaves (`24` `T1`, `9 AFFECTED`, `5/8` zero-authoring), with **`0` commits after `d1c038ea4`**.
   - **Rule:** Any leaf inspected in **Phase 0** (e.g., `8–10` commit-clean post-cutoff leaves) is **permanently spent** and excluded from Phase 3. **`261130-FEA-L4` itself is excluded** (inspected by the team). **Phase 3 requires a pre-registered minimum of `>= 15` untouched leaves** drawn strictly from the remaining unspent commit-clean post-cutoff leaves PLUS fresh post-`d1c038ea4` AR leaves landed after Phase 0!
4. **Pre-Curation Replay Leak Guard & Full Git-History Cutoff for ALL Arms (`Opus C4`, `Opus R2-3`):**
   - Because historical leaves lack live worktree contracts, Phase 0 and Phase 3 replay builds Seam 1 bundles via the CLI 4-side mode with **`--memory-candidate` pinned strictly to the leaf's pre-curation `memory_base` commit** (NEVER the landed post-curation commit).
   - **Full Git-History Cutoff Across ALL Arms (`A1`, `A2`, `B` — `Opus R2-3`):** To prevent any arm (especially `A1_current_curator`) from reading post-base commits via `git log`, `git show`, or later `knowledge/history/<leaf>.json`, EVERY replay sandbox MUST run against **fresh ref-pruned clones/worktrees of BOTH the code repo and memory repo cut off strictly at the leaf's pre-curation base commits** (zero post-base commits, refs, tags, or history reachable!).
   - **Fail-Closed Harness Assertions (ALL Arms):** Before launching any agent, the replay harness verifies (a) `all(item["satisfiedBy"] is None)` across `linkedItems` and `unexplainedHunks`, (b) `0` leaf history rows exist in the sandbox memory repo, and (c) zero post-base commits or `knowledge/history/<leaf>.json` are reachable via `git rev-list --all`.
5. **100% Read-Only Sibling Repos:** Never mutate `../ar-coordination/memory-repos/*`, `../agents-remember`, or `../rh-proof-skeleton`.

---

## 4. Model, Bucketed CPU Latency & Leaf-Unit Conformal Architecture

### 4.1 Lean Task-to-Backbone Scope (Head-to-Head + Plan 001 v3 Readiness Gate)

| Task | Primary Candidates (Lean Scope) | Fallback / Diagnostic | Key Requirement |
| :--- | :--- | :--- | :--- |
| **`T1` (`linked_hunk_impact`)** | 1. **`answerdotai/ModernBERT-large`** (395M, Apache 2.0, 8k, code+text)<br>2. **`Qwen/Qwen3-Reranker-0.6B`** (0.6B, Apache 2.0, 32k, GGUF `Q8_0`/`Q4_K_M`) | `ModernBERT-base` (149M CPU speed fallback); `Qwen3-1.7B` LoRA strictly as optional GPU ceiling diagnostic | Re-measure native tokenizers in Phase 1; MIL `max_hunk` aggregation + `UNCERTAIN_VERIFY` on `> max_len`, `diffTruncated`, or `hasDiffHunks == false`. |
| **`T2` (`unexplained_hunk_triage`)** | 1. **`ModernBERT-large`** (or `ModernBERT-base` 149M)<br>2. **`Qwen3-Reranker-0.6B`** (32k) | **Fair baseline:** AR `deleteOnly` + deterministic `A2+T0` heuristics (credited to A2, never to B!) | Covered hunks only (`coverageState == "covered"`); train on **author + attach** positives; route `uncovered` to `ONBOARDING_REQUIRED`. |
| **`T3` (`duplicate_collision`)** | **Locked Plan 001 v3 Phase 3.2 Spec-Relation v5** (`ModernBERT-large` 8k challenger / `DeBERTa-v3-large` statement-only baseline) | **Readiness Gate (`DeepSeek B5`):** If Plan 001 v3 Phase 3.2 is not yet locked, ship `T1+T2` first and swap `T3` in once locked! | **Explicitly inherits Plan 001 v3's `9` `V41-XID-*` false-positive removals & item-level lock**; escalate pairs `> model_max_length` to `UNCERTAIN_VERIFY`. |
| **`T4` (`family_membership`)** | **Locked Plan 001 v3 Phase 3.1 Family Router v3** (`gte-multilingual-reranker-base` 8k / `bge-reranker-base` statement-only, Platt/Beta calibrated) | `bge-reranker-v2-m3` (8k fallback); do NOT retrain `T4` on AR alone (RH shift is the test); ship `T1+T2` first if not yet locked | Hide all below-threshold `FAM-*` IDs (`AGENTS.md` Rule #10); escalate pairs `> model_max_length` to `UNCERTAIN_VERIFY`. |

- **Dedicated vs Shared:** Train dedicated 3-seed ensembles for `T1` and `T2` (separate sequence-length batching, zero negative transfer); test a single shared instruction-prompted `Qwen3-Reranker-0.6B` checkpoint only as a pre-registered serving ablation.

### 4.2 Bucketed CPU Inference Latency Budget (`Opus C9` — Honest Long-Context Accounting)

Short-sequence `100–300 ms/item` figures do **not** apply to 8k–32k diffs on CPU! All CPU benchmarks will record host CPU, thread count, quantization parity (`mean_abs_prob_diff < 0.02`, PR-AUC drop `< 0.015`), and **p50/p95 latency stratified by token-length bucket** (unmeasured targets until empirically benchmarked per `AGENTS.md` Rule #9):

| Token-Length Bucket | Share of AR All Scoped `T1` / `T2` *(DeBERTa Proxy)* | Unmeasured Target CPU Latency / Item (1-Model / 3-Seed) | Serving Strategy |
| :--- | :---: | :---: | :--- |
| **`<= 512` tokens** | `22.51%` T1 / `92.89%` T2 | `~50–250 ms` / `~150–750 ms` | Full 3-seed CPU ONNX INT8 (`ModernBERT`) or GGUF (`Qwen3-0.6B`) |
| **`513 – 2,048` tokens** | `46.25%` T1 / `5.60%` T2 | `~0.3–1.5 s` / `~1–4.5 s` | Full 3-seed CPU (or Stage-1 fast screen → 3-seed on survivors) |
| **`2,049 – 8,192` tokens** | `21.34%` T1 / `1.25%` T2 | **`~2–12 s` / `~6–36 s`** | Single-model fast screen on CPU (escalating borderline/high-score items to 3-seed or `UNCERTAIN_VERIFY`), OR optional local GPU (RX 7900 XTX `bf16` `< 0.5 s`) |
| **`> 8,192` tokens** | `9.90%` T1 / `0.26%` T2 | **Escalate / 32k GPU-only** | `ModernBERT` (8k): **0 ms — direct structural route to `UNCERTAIN_VERIFY`!** `Qwen3-0.6B` (32k): benchmark CPU vs GPU explicitly; route `> 32k` (`1.42%` AR All / `1.48%` AR Pre T1) straight to `UNCERTAIN_VERIFY`. |

- **Hard Accounting Rule:** Every Phase 3 wall-time comparison **includes 100% of System-1 dossier generation time** (clearly labeled CPU vs GPU, equal arm concurrency).

### 4.3 Leaf-Clustered Split CRC, Small-Leaf Bypass & Cold-Repo Gate (`Riemann §3.2`, `Opus C7/R2-5`, `DeepSeek SF3`)

1. **Leaf-Unit Exchangeability & Honest Sample-Size Arithmetic (`Opus C7/R2-5`, `DeepSeek SF3`):**
   - `inv_id` items inside the same leaf are correlated (one refactor shifts many invariants together), so **`inv_id`-clustered $\alpha_{\text{FN}} = 0.02$ is NOT justified** and is dropped.
   - **Primary calibration unit = whole leaf:** Define both **per-leaf FNR (macro)** $L_{\text{leaf}}(\lambda) = \frac{1}{|P_{\text{leaf}}|} \sum_{i \in P_{\text{leaf}}} \mathbb{1}\{\hat{p}_i < \lambda\} \in [0, 1]$ (for leaves with $|P_{\text{leaf}}| \ge 1$) and **per-item FNR (micro)** separately.
   - **Honest $K_{\text{pos,leaves,cal}}$ arithmetic (`Opus R2-5`):** Because the `242` closed pre-cutoff leaves have at most `~170` positive leaves (`changed`/`deleted`/`extended` `INV-*`), a standard `25%` split yields **`~42` positive cal leaves** ($\frac{1}{43} = 0.0233 \le 0.05$, reaching $\alpha_{\text{FN}} = 0.05$ under the pre-registered $39 \le K < 49$ **zero-miss acceptance rule**); alternatively, purposefully allocating **`~29%` of positive pre-cutoff leaves** to `cal` achieves **$K_{\text{pos,leaves,cal}} \ge 49$** for 1-miss finite-sample headroom ($\frac{2}{50} = 0.040 \le 0.05$). Exact allocation is locked in `protocols/pre_registration_plan002.md` before calibration.
   - **Honest Drift Framing (`Opus C7`):** Because training/calibration are pre-cutoff (`13.11%` `AFFECTED`) while deployment is post-cutoff (`7.73%` AR; `54.55%` RH), Split CRC is presented honestly as a **finite-sample calibrated target under exchangeability, continuously monitored for covariate/base-rate drift via Seam 4** — not an unconditional post-shift guarantee.
2. **Small-Leaf Bypass (`<= 10` total worklist items — `Riemann §3.2`):** On compact leaves (`<= 10` combined linked + unexplained items), `A2_worklist_bundle` is already concise; **skip low-risk appendix demotion** (render full items directly) so System 1 never adds latency or FN risk on small leaves.
3. **Cold-Repo Calibration Gate (`< 30` Seam 4 leaves — `Riemann §3.2`):** On any new repository with `< 30` Seam 4 calibrated leaves (such as RH with its **`4.3×`** `54.55%` vs `12.59%` `AFFECTED` shift!), default to **conservative escalation only** (disable low-risk appendix demotion cross-repo unless zero silent FNs are verified on RH's `30` `AFFECTED` OOD items and `>= 30` Seam 4 leaves accumulate).
4. **Mandatory OOD & Structural Safety Overrides (Force `UNCERTAIN_VERIFY`):**
   - 3-seed spread $\sigma_{\text{ens}} > \tau_{\text{seed}}$ (pre-registered), penultimate Mahalanobis $d_M > \tau_{\text{OOD}}$, any `> model_max_length` or `diffTruncated == true` hunk, `hasDiffHunks == false`, `worklistItemKind == "stale_invariant"`, `entryClass == "moved_or_absent"` with `uniqueMatch is None`, and Plan 001 v3's `cos < 0.68` + $\Delta_{\text{sym}}$ guards on `T3`/`T4`.

---

## 5. Phased Delivery, Power-Aware Evaluation & Stop Rules

Every phase pre-registers its exact `MANIFEST.json` / `protocols/pre_registration_plan002.md` in Git before execution (`AGENTS.md` Standing Rules: single deterministic strict scorer, identical prompt rubric across arms, full-suite aggregate metrics first including uncached `input + output`, cache read, tool calls, and CPU-inclusive wall time).

### Phase 0 — Land `FEA-R04@v1` (`Seam 1`) + Fair `A2_worklist_bundle` Benchmark + **Triage-Time Gate**
- **Step 0.1:** After Developer ruling on Decision #4 and explicit `"go"`, land [`FEA-R04@v1` / `261130-FEA-L4`](002-ar-small-feature-ticket-draft.md) on `main` and have Developer/Architect restart MCP seat servers (`server_info` check).
- **Step 0.2 (Pre-Curation Replay Benchmark on Dedicated Phase-0 Slice):** Using `8–10` commit-clean post-cutoff leaves (**strictly separated from Phase 3**, replayed inside **ref-pruned git-history-cutoff sandboxes for ALL arms** with `memory_candidate = pre_curation_memory_base` + fail-closed `satisfiedBy is None` and zero post-base history assertions), compare:
  - **`A1_current_curator`** (multi-hop `knowledge_read` + `git diff`) vs
  - **`A2_worklist_bundle`** (1 call to `curation_bundle` → read `markdownReport`, surfacing ALL AR deterministic facts: `deleteOnly`/`admits`, `coverageState`, `identicalGroupId`, unique-match `moved` — **ZERO ML**).
- **Step 0.3 — Hard Phase 0 Triage-Time Gate with Pre-Registered Wall-Time Classifier (`Opus C5`, `Opus R2-6`):**
  - Classify every recorded agent turn and tool call deterministically into three mutually exclusive buckets (locked in `MANIFEST.json` before launching Phase 0):
    1. **`triage`:** All turns whose primary tool calls inspect diffs, source code, worklists, or existing memory (`knowledge_read`, `read_file`, `git diff`, `git show`, `grep`/`find`, reading `curation-bundle.md` / `curator-dossier.md`).
    2. **`authoring`:** All turns whose primary tool calls draft, edit, or ingest knowledge records (`knowledge_write`, `write_file`/`edit_file` on knowledge/doc artifacts, drafting final disposition payloads).
    3. **`gates`:** All turns whose primary tool calls execute verification, coherence, or closeout gates (`memory_quality_check`, `knowledge_integrity_check`, `curator_coherence`, `citation_fix`, review/handoff tools).
    - **Turn-boundary & thinking-time attribution rule:** Each turn's elapsed model-thinking + generation duration `[turn_start, tool_dispatch_end]` is attributed 100% to that turn's primary tool class (if a single turn mixes multiple classes, split evenly across distinct classes in that turn; pure-reasoning turns with `0` tool calls are attributed to the immediately following turn's tool class, or to `authoring` if the final turn).
  - **Go/Stop Gate:** **Phases 1–2 start ONLY IF** remaining `A2_worklist_bundle` `triage` share clears the Developer-confirmed headroom bar *(provisional Architect default: **`>= 25%` of total Curator wall time**, and enough to make the Developer's Phase 3 net efficiency bar mathematically reachable)*. If `A2_worklist_bundle` already shrinks triage below that bar, **declare victory on Phase 0, ship `curation_bundle` as a pure zero-ML AR win, and stop Plan 002 ML!**

### Phase 1 — Leakage-Audited `T1`/`T2` Dataset Builder, Native Tokenizer Audit & Pre-Registration
- Build immutable `datasets/upstream_hunk_v1/` (`.sha256` sidecars) strictly from `pre_cutoff <= efc680322` (`train` / `val` / disjoint `cal` with locked $K_{\text{pos,leaves,cal}}$ — `~42` at 25% under zero-miss rule OR `>= 49` via `~29%` positive-leaf allocation).
- Reconstruct Task 2 covered-hunk positives from **BOTH `author` (git-minted new INVs) AND `attach` (`extended` anchor additions)**, excluding uncovered files and pre-existing base anchors; conduct a **blind double-graded `N = 50` spot audit** (reporting Cohen's $\kappa$) before training.
- **Native Tokenizer Re-Measurement (`DeepSeek B3`, `Opus C9`):** Tokenize full `T1`, `T2`, paired `T3`, and paired `T4` prompts with the exact native tokenizers of `ModernBERT-large`, `Qwen3-Reranker-0.6B`, and locked Plan 001 v3 `T3`/`T4` checkpoints; report exact per-backbone retention at `512 / 8192 / 32768`.
- Commit `protocols/pre_registration_plan002.md` locking split SHAs, $K_{\text{pos,leaves,cal}}$, CRC $\alpha_{\text{FN}} = 0.05$, OOD thresholds, bucketed CPU latency budgets, non-inferiority margin $\delta$, Phase 3 fresh-leaf minimum, and Developer-set efficiency bar.

### Phase 2 — Train & Calibrate `T1`/`T2`, Power-Aware Offline Gate & `T3`/`T4` Readiness Gate
- Run the lean 2-backbone 3-seed shootout (`ModernBERT-large` 8k vs `Qwen3-Reranker-0.6B` 32k; `ModernBERT-base` CPU fallback; optional `Qwen3-1.7B` LoRA GPU ceiling diagnostic).
- **Power-Aware Offline Calibration & Coverage Gate (`Opus C6`):**
  - *Rule-of-three statistical honesty:* On the `27` post-cutoff item-clean `AFFECTED` positives, even `0/27` misses has a 95% Clopper-Pearson upper bound of **`~10.5%`** — so an offline `"FNR <= 5%"` pass/fail gate on `n = 27` is underpowered. Instead, report **exact Clopper-Pearson 95% CIs** for both per-leaf and per-item FNR on `val` + unspent post-cutoff blind items + RH zero-shot OOD (`30` `AFFECTED` items), require **0 silent misses on high-severity `deleted`/`retire`/`weaken`/`replace` updates**, and require **`>= 50%` triage compression** on true non-`deleteOnly` noise items (if CRC escalates `> 50%` of noise to `UNCERTAIN_VERIFY`, stop before Phase 3!).
- **Hard `T3`/`T4` Readiness Gate (`DeepSeek B5`):** Integrate Plan 001 v3 Phase 3.1/3.2 `T3`/`T4` checkpoints (inheriting the **`9` `V41-XID-*` removals** & item-level lock) **ONLY after Plan 001 v3 locks them**; alternatively, proceed into Phase 3 with `T1 + T2` standalone (`B_s1_t1t2_dossier`) and swap in locked `T3`/`T4` in a follow-up pre-registered run.

### Phase 3 — Isolated `agy` Curator Evaluation & Decisive Stop Rule (`B_s1_dossier` vs Fair `A2`)
- **Strictly Symmetric Arms (`MANIFEST.json` Prompt SHA-256s Locked; Ref-Pruned Base-Cutoff Sandboxes for ALL Arms; Explicit Appendix-Handling Rubric Documented):**
  - **`A1_current_curator`** (multi-hop baseline, reference only),
  - **`A2_worklist_bundle`** (deterministic AR `curation_bundle` surfacing all AR facts — **ZERO ML**; plus optional **`A2+T0_heuristics`** if whitespace/comment/import-only heuristics are used in `B`, so ML never takes credit for deterministic rules — `Opus C1`!),
  - **`B_s1_dossier`** (`Seam 1` → `Seam 2` calibrated System-1 dossier, CPU-inclusive wall time).
- **Disjoint Fresh Pool & Stratification (`Opus C6`, `Riemann §3.2`):**
  - Minimum **`>= 15–20` untouched leaves** drawn strictly from unspent commit-clean post-cutoff leaves PLUS fresh post-`d1c038ea4` AR leaves (excluding all Phase-0 leaves and `261130-FEA-L4`), stratified by leaf size (**`small <= 15`** vs **`medium/large > 15`** items) with `n >= 2–3` repeats per arm.
- **Decisive Go / Stop Rule (`B_s1_dossier` vs `A2_worklist_bundle` / `A2+T0`):**
  1. **Quality Non-Inferiority (`Opus C8`):** Pre-register an explicit **non-inferiority margin $\delta$** (e.g., lower 95% cluster-bootstrap CI of `Recall(B) - Recall(A2)` $> -\delta$, provisional $\delta = 0.03$) on `AFFECTED` (`T1`) and `NEEDS_INVARIANT` (`T2`), `0` hallucinated/retired IDs, non-inferior family preservation, AND **blind adjudication of every case where an arm disagrees with historical single-Curator labels** (never conflating historical single-Curator noise with model error!).
  2. **Developer-Set Efficiency Bar (`Opus C10`):** Clear the Developer-confirmed unified net reduction *(provisional Architect default: `>= 20%` — to be unified with Plan 001's `25%` by Developer decision)* in **both** full-suite Curator wall-clock time (**including 100% of System-1 dossier generation time**) AND uncached `input + output` tokens **over `A2_worklist_bundle` / `A2+T0`**.
  3. **Clean Stop Rule:** If `B_s1_dossier` fails either gate, **STOP live Curator ML, keep AR's deterministic `curation_bundle` (`A2_worklist_bundle`) in production, and focus `agents-remember-system1` exclusively on Plan 001 v3 Track A (Whole-Memory Consolidator)**.

---

## 6. Risks, Failure Modes & Explicit Non-Goals

| Risk / Failure Mode | Concrete Mitigation Built Into Plan 002 (Rev 3) |
| :--- | :--- |
| **Zero-ML Bundle Leaves Too Little Triage Time (`Opus C5/R2-6`)** | Hard **Phase 0 Triage-Time Gate** with pre-registered deterministic wall-time classifier (`triage` / `authoring` / `gates`) runs before any Phase 1–2 GPU work begins. |
| **Unfair Credit for Deterministic Rules (`Opus C1`)** | All ML-free signals (`deleteOnly`/`admits`, `identicalGroupId`, unique-match `moved`, whitespace/comment heuristics) are credited to `A2_worklist_bundle` / `A2+T0`, never to ML. |
| **Replay Answer / Git-History Leakage (`Opus C4/R2-3`)** | ALL arms (`A1`, `A2`, `B`) run inside ref-pruned code & memory clones cut off strictly at pre-curation base commits (`memory_candidate = pre_curation_memory_base`) + fail-closed checks (`all(satisfiedBy is None)`, `0` leaf history rows, `0` post-base commits reachable). |
| **Whole-Bundle Cap Dropping Items (`DeepSeek R2-B2`)** | Whole-bundle cap **only clamps `diffText`** (`truncated: true`, `truncationReason: "diff_text_clamped"`, zero dropped items); metadata overflow emits `state: "incomplete"`; Seam 2 asserts exact `linkedItemCount` & `unexplainedHunkCount` parity. |
| **Uncovered-File T2 Misrouting (`Opus C2`)** | `coverageState == "uncovered"` routes strictly to `ONBOARDING_REQUIRED` — never T2-scored or demoted to `LIKELY_NO_INVARIANT`. |
| **Automation Bias / Appendix Neglect / Tail Truncation** | Leaf-clustered CRC ($\alpha_{\text{FN}} = 0.05$, `~42` zero-miss or `>= 49` via `~29%` allocation), small-leaf bypass (`<= 10` items), cold-repo gate (`< 30` Seam 4 leaves), universal `> model_max_length` / `diffTruncated` / `hasDiffHunks == false` escalation to `UNCERTAIN_VERIFY`, explicit `B_s1_dossier` appendix rubric, and Phase 3 non-inferiority $\delta$ test. |
| **Tiny Post-Cutoff Pool & Shared Contention (`Opus C6`)** | Same-lock Plan 001 v3 Track B freeze; strict Phase 0 vs Phase 3 leaf pool separation; `261130-FEA-L4` excluded; fresh post-`d1c038ea4` minimum before Phase 3; Clopper-Pearson CIs (no underpowered `FNR <= 5%` claim on `n = 27`). |
| **Cross-Plan `T3`/`T4` Dependency & `V41-XID` Noise (`DeepSeek B5`)** | Hard Phase 2 `T3`/`T4` Readiness Gate tied to locked Plan 001 v3 Phase 3.1/3.2 checkpoints (explicitly inheriting all `9` `V41-XID-*` removals), or `T1+T2` standalone first. |

**Explicit Non-Goals:** No ML inside `agents-remember`; no autonomous memory writes; no silent omission of worklist items or hunks; no replacement of Plan 001 v3 Track A; no new MCP tools (`PUBLIC_TOOLS == 44`) or `knowledge_read` parameters; no training on post-`efc680322` data; no mutation of read-only sibling repos.

---

## 7. Council Resolution Status & Open Developer Decisions

All Round 1–2 Council questions (`Q1`–`Q5`) achieved unanimous 3/3 technical alignment (`Riemann` `AGREE`, `Opus` `AGREE` with R2-1..R2-7 applied in Rev 3, `DeepSeek` R2-B1..R2-B3 + SF1..SF4 applied in Rev 3):
- **Q1 (Supersede Track B, keep Track A Active):** Unanimous **YES** — with **mandatory same-lock amendment to Plan 001 v3** (Developer Decision #1).
- **Q2 (Dispatch `FEA-R04@v1` as Phase 0):** Unanimous **YES** — pending Developer Decision #3 (`"go"` on `FEA-R04@v1`) and Developer Decision #4 (`INV-QCMCJX` Option (i) vs Option (ii)).
- **Q3 (`extended` disposition):** Unanimous **YES** — keep `extended` in Task 1 **`AFFECTED`** AND reconstruct `attach` (`extended`) as Task 2 positive hunks.
- **Q4 (CRC $\alpha_{\text{FN}}$ & efficiency bar):** Unanimous **YES** on **leaf-clustered $\alpha_{\text{FN}} = 0.05$** (`~42` zero-miss or `~29%` allocation for $K \ge 49$; `0.02` dropped) as a Seam-4-monitored target under drift; **unified efficiency bar deferred to Developer Decision #2**.
- **Q5 (Lean 2-backbone Phase 2 shootout):** Unanimous **YES** on **`ModernBERT-large` (8k)** vs **`Qwen3-Reranker-0.6B` (32k)** (`ModernBERT-base` CPU fallback, `Qwen3-1.7B` LoRA strictly optional GPU ceiling diagnostic), gated behind Phase 0's Triage-Time Gate and Phase 1's native-tokenizer re-measurement.
