# AR Small Feature Ticket Draft — `FEA-R04@v1` / `261130-FEA-L4`: Deterministic Pre-Curation Diff-to-Worklist Bundle (`knowledge_read view="curation_bundle"` & CLI `--bundle-dir`)

- **Date:** `2026-12-02`
- **Status:** **`DRAFT (Rev 3 — Final Council Lock Polish) — Pending Developer Ruling on Decision #4 & Explicit "go"`** *(DO NOT execute `task_doc`, GitHub issue creation, or `role_message` dispatch until Council + Developer sign-off!)*
- **Verified Target Baseline (Read-Only Check):**
  - `agents-remember` `main` HEAD: `6ac80c9f5` (`clean git status`)
  - `ar-agents-remember` `main` HEAD: `d1c038ea4` (`indexState: complete`, `memoryDirty: false`)
  - Active Small-Features Master: **`261130-FEA`** (`../ar-coordination/tasks/agents-remember/261130_small-features/task.json`, branch `ar/261130_small-features`, `landing: null` in JSON with PR landing workflow defined in the master charter; rows 1–3 `261130-FEA-L1`..`L3` all `Completed` and landed on `main`)
  - Next Available Slot: **Backlog Row `4` / Requirement `FEA-R04@v1` / Leaf `261130-FEA-L4`**

> *External companion note (NOT part of the AR requirement packet or GitHub issue — keep AR artifacts 100% standalone):* This draft also serves as Phase 0 of [`tasks/002-plan-v1-diff-to-dossier-curator.md`](002-plan-v1-diff-to-dossier-curator.md), where cross-repo downstream consumption is documented separately. Inside `agents-remember`, `FEA-R04@v1` stands 100% on its own as a deterministic, read-only Curator workflow improvement with zero external dependencies.

---

## 1. AR Ticket Metadata, Scope Qualification & Preserved Invariants

### 1.1 Exact `task_doc` Metadata (`ar-task-document/v1`, matching `261130-FEA-L2`)

| Field | Value |
| :--- | :--- |
| **Master** | `261130-FEA` (`261130_small-features`, standalone off `main`; `task.json` has `landing: null`, PR landing workflow governed by master charter) |
| **Backlog Row** | Row `4` in `../ar-coordination/tasks/agents-remember/261130_small-features/notes/FEATURE-REQUESTS.md` |
| **Requirement Packet** | `FEA-R04@v1` → `requirements/FEA-R04-v1-curation-bundle-view.md` (registered with SHA-256 + updated `corpus_digest` in `requirements/manifest.json` [`ar-requirement-corpus-manifest/v1`] and `requirements/README.md`) |
| **`task_doc` Target** | `repo_id="agents-remember"`, `task_name="261130_small-features"`, `slug="04_curation-bundle-view"` |
| **Leaf `id` / `kind` / `type`** | `id="261130-FEA-L4"`, `kind="subTask"`, `repo="agents-remember"`, `type="SubTask"` |
| **`workflow_kind` / Route** | Standard leaf (`worktree_start` default `workflow_kind="light-task"`; NOT a consolidation task; no `direct_execution_grant`) |
| **`intentReview`** | Auto-defaults to `{"state": "pending"}` on `task_doc(operation="create")` (`INV-7AJ0ZW`); records `{"state": "go", "decisionRef": "D...", "agreedRevision": ...}` only after explicit Developer approval of `FEA-R04@v1` |
| **GitHub Publication** | `Foxfire1st/agents-remember` issue, label `kind:leaf`, sub-issue of `#335` (stays open), Project board `Todo`, plain external prose (ZERO local paths, D-numbers, agent IDs, commit hashes, or external-repo references) |

### 1.2 Why This Strictly Qualifies as an AR Small Feature (`261130-FEA`)

Per `261130_small-features/task.json` charter (*"build them one small task at a time. Each feature lands on main by pull request... larger changes that need several leaves get a master of their own"*):
- **1 primary requirement (`FEA-R04@v1`), 1 leaf (`261130-FEA-L4`)**, matching completed `261130-FEA-L2` (`02_fast-knowledge-read-impact-and-dependent-queries.json`).
- **4 new package files + 5 touched wiring files + tests** (`application/knowledge_curation_bundle/{__init__,builder,render_md,view}.py`; touched: `application/knowledge_worklist/compute.py` [or `linkage.py`], `application/knowledge_reports.py`, `mcp/tools/knowledge.py`, `mcp/registration/knowledge.py`, `cli/knowledge_worklist.py`, plus focused unit/contract/read-only/budget tests and docs).
- **0 new MCP tools** (`PUBLIC_TOOLS` stays pinned at `44`), **0 new `knowledge_read` parameters**, **0 SQLite schema bumps**, **0 external Python dependencies**.

### 1.3 Verified Impacted Modules, Governing Contracts & Design Precedents

- **Impacted Code Modules (`../agents-remember/mcp/src/agents_remember/`):**
  - *New (4 files):* `application/knowledge_curation_bundle/__init__.py`, `builder.py`, `render_md.py`, `view.py`
  - *Touched (5 files):* `application/knowledge_worklist/compute.py` (or `linkage.py` hook exposing per-hunk `HunkClassification` without duplicating hunk math), `application/knowledge_reports.py` (shared atomic two-file `write_report_pair`), `mcp/tools/knowledge.py` (`_ADMITTED_VIEWS` `:498-510`, dispatch tuple `:864`, `_one_view` `:316-333`), `mcp/registration/knowledge.py` (docstring at `:83`), `cli/knowledge_worklist.py` (`--bundle-dir` / non-persistence flag)
  - *Dependent Docs (`DPD-*`) & Curator Discovery:* `DPD-X6G7K3` (`docs/reference/mcp-tools.md`), `DPD-TXRND9` (`docs/reference/knowledge-system.md`), `DPD-XAARS1` (`docs/workflows.md`), plus Curator discovery/adoption route (see §3.3)
- **Governing AR Contracts to Preserve (verified via `knowledge_read` on `ar-agents-remember @ d1c038ea4`):**
  - **`INV-B06F1V` / `INV-4ZA9SH` (`FAM-0BVSZB`):** `PUBLIC_TOOLS` stays pinned to **44 tools** (`models/tools/public_roster.py:22-74`) in exact order; `ROLE_TOOL_ALLOWLISTS` already includes `knowledge_read` for `curator`, `reviewer`, `architect`, `manager`, `worker`, `consolidator`, and `investigator`.
  - **`INV-06MGX9` & `INV-KTGZFV` (`FAM-ZPQR9K`):** `knowledge_read` stays ONE read-only tool with **zero added parameters** (schema property set pinned at `mcp/tests/test_knowledge_views.py:493-517`), raw docstring **`<= 500` chars** (`mcp/tests/test_role_tool_scope.py:300,318-321`), collapsed-whitespace docstring **`<= 600` chars** ending with the docs pointer (`models/tools/tool_descriptions.py:23`, `mcp/tests/test_tool_descriptions.py:185-206`), pinned substrings `agents-remember knowledge-ingest` and `agents-remember knowledge-bootstrap` preserved (`mcp/tests/test_tool_refusal_conformance.py:588-597`), and `<= 5,000`-token inline answer bound (`models/tools/tool_answer.py:37,131-134`).
  - **`INV-QCMCJX` & `INV-7S6YWG` (`mcp/read_only.py:47`) — Developer Decision #4 Required Before Lock:** `knowledge_read` is marked `readOnlyHint: true`, whereas `INV-QCMCJX` currently marks report-writing `knowledge_diff` as `readOnlyHint: false` (`writers` and `consolidation_proposal` writing reports under `true` is an **existing unaddressed gap**, NOT an approved exception under `INV-QCMCJX`). Regardless of report destination, `curation_bundle` MUST NEVER mutate code repos, `.git/` / `.git/objects`, memory repos, worktrees, `knowledge-worklist.json`, or `<coord>/runtime/`. **Developer must choose between:**
    - **Option (i) *(Recommended if keeping `<enclosure>/reports/` parity with `writers`/`consolidation_proposal`)*:** Declare an explicit report-artifact exception for `knowledge_read` report views under `<enclosure>/reports/`, narrow the new real-view read-only sweep strictly to exempt only those report paths, AND **update `INV-QCMCJX` in `expectedKnowledgeEffects`** (closing the `writers`/`consolidation_proposal` gap with the same wording).
    - **Option (ii) *(Keep `INV-QCMCJX` untouched)*:** Route the bundle report pair to the sweep-exempt coordination `/logs/<day-detail>/` directory instead of `<enclosure>/reports/`, leaving `INV-QCMCJX` unchanged.
  - **`INV-4NNXH1` (`FAM-TBXG7G`):** Auto-pair `memoryRoot` from `contractPath` via the existing 4-tier precedence. *(Explicit new behavior: `contractPath` at `mcp/registration/knowledge.py:74` currently only selects the memory root in `application/knowledge_read_defaults.py:73-75,124-144`; for `view="curation_bundle"`, `contractPath` also serves as the view's leaf-contract subject.)*
  - **`INV-TEDBFZ`:** Unreadable comparison knowledge or code trees (or metadata-only serialization exceeding the hard bundle cap) MUST return typed `state: "incomplete"` with explicit `incomplete[]` entries — **never measured zero or `complete` with dropped items**.
  - **`INV-D0AHQA` & `INV-YV48D0`:** Compare candidate memory against the worktree contract's recorded `memory.base_commit` (readable ancestor check).
  - **`INV-A6571D` & `INV-XN0FG8` (`FAM-61DY2V`), `INV-5KN2N7`, `INV-CCNH0Z`, `INV-N670AG`, `INV-RQNDH6`:** Every `worklistItemId`, `rowSubject`, `hunkSubject`, `deleteOnly`, `admits`, `identicalGroupId`, concrete-path rename handling, and parse-problem `unknown` withholding agrees 1:1 with `knowledge_worklist` / `knowledgeGate`, without mutating persisted `knowledge-worklist.json`.
  - **`INV-AG8G8C`:** `knowledge_write` remains the single mounted writer; `curation_bundle` never writes memory.
  - **`INV-7AJ0ZW`:** `task_doc(create)` on a `subTask` defaults `intentReview.state` to `"pending"` until the Developer approves and the Architect records `"go"` with `agreedRevision` and `decisionRef`.
  - **`INV-K03WFZ` & `INV-JRV850`:** Enclosure report routing vs non-enclosure `/logs/<day-detail>/` routing (applied according to Developer Decision #4).
  - **`INV-990KQM`, `INV-5M9WY3`, `INV-BBPPS5`, `INV-1V9ARB`:** Lazy payload loading, no caching of failed reads, whole-population counts in bounded inline summaries.
- **Design Precedents Followed for Consistency *(govern other AR features; cited as precedents rather than direct contracts)*:**
  - `INV-XYD593` (`routes_report` precedent: one shared application builder backing both CLI and MCP).
  - `INV-PPGGTW` (`knowledge_diff` precedent: mechanical diff/report output names compared trees, counts, and report locations and never infers semantic verdicts).
  - `INV-R93S8Y30` & `INV-WCEGX72X` (`FAM-WEF4M4H1` diff-intent-count precedent: unreadable comparison knowledge is typed `unavailable`/`incomplete`, never measured zero).
  - `INV-5GEDEX` (`writers` report precedent) & `INV-4R5HAZ` (`consolidation_proposal` precedent): atomic, byte-budgeted report write (`MIK-R109` rules 2–3) plus compact bounded inline summary.

---

## 2. Problem Statement (Curator's Point of View)

- **`knowledge_read(view="impact")` solves planning, not finished-diff curation:** `impact` accepts a static file list, ignores exact `B..C` diff hunks and unexplained hunks, truncates invariant statements past 80 words in compact mode, and dumps a large unfiltered list of candidate invariants on multi-file leaves.
- **AR's worklist engine already computes both halves of the diff — but leaves the Curator assembling context by hand:**
  - `application/knowledge_worklist/` already computes every touched/stale invariant, every hunk-to-entry intersection (`linkage.py::change_linkage` / `HunkClassification`), every unexplained hunk (`unexplained.py::unexplained_items` with canonical `hunk:<path>@sha256:<hex>..sha256:<hex>` subjects, `deleteOnly`, `admits`, `coverageState`, and `identicalGroupId`), and every full invariant & family record (`KnowledgeSide`).
  - **The exact gap:** `knowledge-worklist.json` stores item IDs and `[start, count]` coordinates, but **no diff text**, **no verbatim invariant/family prose**, and **no joined `(worklistItem, anchors, hunks[])` records** (`changes[].hunks[]` drops intersecting `entry_ids` at `linkage.py:61-64`). Curators therefore spend many multi-hop `knowledge_read` + `git diff` + `read_file` calls reconstructing context AR already has in memory.
- **Desired Curator experience:** Pass the leaf contract once → **1 call (`knowledge_read(view="curation_bundle", contractPath=...)`) → 1 deterministic, self-contained JSON + Markdown pre-curation bundle on disk** listing every linked worklist item with its intersecting hunks, verbatim invariant/family catalogs, and every unexplained code hunk with exact unified diff text and AR's deterministic facts (`deleteOnly`, `admits`, `coverageState`, `identicalGroupId`).

---

## 3. Technical Specification (Real Routing, Atomic Pair Writer & `ar-curation-bundle/v1` Schema)

### 3.1 Exact Code Reuse & Verified Implementation Delta (`../agents-remember`)

1. **Reuse verbatim from `application/knowledge_worklist/`:**
   - `compute.py::compute_worklist(WorklistInputs)` + `recorded_base.py::recorded_memory_base`
   - `code.py::CodeTrees.open(repo, base_tree, candidate_tree, object_inputs=...)` (`code.py:312-323`), `change_hunks`, `BLOB_DIFF_ARGS` (`code.py:91-101`: pinned Myers, `--unified=0`, `--no-indent-heuristic`, `--no-ext-diff`, `--no-textconv`, `--no-color`, `--inter-hunk-context=0`), `Hunk`, `Resolved`, `hits_old`, `hits_new`, `CodeObjects.blob()`
   - `knowledge.py::KnowledgeSide` (`invariants`, `families`, `entries`, `entries_by_invariant`, `entries_by_path`, `families_of`, `linked_from`)
   - `classify.py::Classifier`, `linkage.py::change_linkage`, `classification_context.py::HunkClassification`, `unexplained.py::unexplained_items`
   - **Worklist-primary linkage with Reviewer metadata:** Use `linkage.py` diff-mapped hunk-to-entry intersections as primary (guaranteeing 1:1 agreement with `knowledgeGate` / `knowledge_write` per `INV-A6571D`), while recording `recordedBlobMatchesBase: bool` and `entryClass` on each anchor so Curators see exact-blob vs diff-mapped attribution.
2. **Avoid ALL 3 Side-Effect / Mutation Paths (Strict Read-Only Purity):**
   - **Mutation path 1 (`_captured_code` / `.git/objects`):** Do **NOT** call `leaf.py::_captured_code` (`leaf.py:216-223`, which writes loose objects via `worktrees/modules/git.py:68-70`). Capture uncommitted code worktrees using `application/worktree_code_state.py::capture_worktree(code_worktree)` (`:67-79,135-138`) and pass its temporary scratch `capture.object_directory` into `CodeTrees.open(..., object_inputs=capture.object_directory)`, cleaning up in a `finally` block. Capture uncommitted memory worktrees via `memory/knowledge_index/tree.py:138::directory_snapshot` (never mutating memory repos).
   - **Mutation path 2 (`leaf_worklist(..., persist=True)`):** Do **NOT** persist `knowledge-worklist.json` (`leaf.py:459-461`). Instead, read any existing persisted `knowledge-worklist.json` read-only solely to compute `persistedWorklistDigest` (`sha256:<hex>` or `null`) and **`persistedWorklistStatus: "matches" | "absent" | "stale"`** (`"absent"` when no persisted worklist exists yet on a fresh leaf; `"matches"` when equal; `"stale"` when persisted digest differs).
   - **Mutation path 3 (`<coord>/runtime/knowledge-worklist-bases` cache):** Pass `cache_directory=None` (supported at `base_cache.py:151,163` and `leaf_inputs.py:39`) during `knowledge_read(view="curation_bundle")` and CLI `--bundle-dir` so `<coord>/runtime/` receives **0 writes**.
3. **New Shared Builder Package (`application/knowledge_curation_bundle/` — 4 files):**
   - `__init__.py`, `builder.py::build_curation_bundle(...)`: Computes worklist via shared `compute_worklist` (exposing per-hunk `HunkClassification` — zero duplicate hunk math), normalizes verbatim invariants into `invariantCatalog` and families into `familyCatalog` (eliminating $M$-way prose duplication!), groups `linkedItems[]` 1:1 per `worklistItemId` with deterministically ordered `hunks: [...]` (`[]` allowed for `stale_invariant` / no-hunk items with `hasDiffHunks: false`), extracts unified hunk diffs (`contextLines = 3`), and computes content-addressed **`bundleDigest`** (`sha256:<64hex>`) over `(schema, worklistDigest, candidateTree, memoryCandidateTree, contextLines, byteCaps, serializedJson, serializedMd)`.
   - **Explicit Whole-Bundle Truncation Semantics (Zero Dropped Items):** The whole-bundle byte cap **ONLY clamps `diffText` strings** (marking each clamped hunk `diffTruncated: true` and setting top-level `truncated: true`, `truncationReason: "diff_text_clamped"`) and **NEVER drops any `linkedItems[]` or `unexplainedHunks[]` record** (`len(linkedItems) == summary.linkedItemCount` and `len(unexplainedHunks) == summary.unexplainedHunkCount` always hold on `state == "complete"`). If metadata-only serialization (with all `diffText` clamped) still exceeds the hard bundle cap, the builder MUST emit **`state: "incomplete"`** with an explicit `incomplete[]` entry — **never `state: "complete"` with missing items!**
   - `render_md.py::render_curation_bundle_markdown(bundle)`: Deterministic Markdown rendering organized by `gitMeta` & staleness banner (`persistedWorklistStatus`), summary counts, deterministic AR fact groupings (separating `coverageState == "uncovered"`, `deleteOnly` / `admits == ["no_invariant"]`, `identicalGroupId` clusters, unique-match `moved` anchors, and remaining linked/unexplained items), and compact catalog appendix.
   - `view.py::run_curation_bundle_view(...)`: Validates `contractPath` (refusing `invalid-input` if missing or non-leaf), invokes `build_curation_bundle` + `render_curation_bundle_markdown`, calls shared `write_report_pair(...)`, and returns the bounded inline payload (`<= 5,000` tokens): `{state, incomplete, truncated, truncationReason, bundleDigest, gitMeta, summary, report, markdownReport, readOn}` naming the exact published paths.
4. **Shared Content-Addressed Atomic Two-File Report Writer (`application/knowledge_reports.py::write_report_pair`):**
   - Replaces ad-hoc companion writes (`write_report` at `knowledge_reports.py:78-164` writes one JSON file only):
   - **Content-addressed `bundleDigest` filename & strict SHA-256 reuse:** Strips the `sha256:` prefix from `bundleDigest` to produce clean, portable filenames without colons (`knowledge-curation-bundle-<16hex>.json` and `knowledge-curation-bundle-<16hex>.md`) inside the resolved reports directory (per Developer Decision #4: `<enclosure>/reports/` under Option (i) or `<coord_log_dir>/<day-detail>/` under Option (ii)). Defines **"verified existing pair"** strictly as **both `.json` and `.md` existing on disk with exact SHA-256 content match against the freshly serialized bytes**; only then are the existing files reused (protecting `TOOL_LOG_ENCLOSURE_MAX_BYTES_DEFAULT = 67,108,864` bytes at `tool_answer_log.py:75` / `knowledge_reports.py:141-146` while preventing silent stale reuse if catalog, renderer, or diff text changed!).
   - **Upfront combined budget admission (`MIK-R109` rules 2–3):** Measures `size_json + size_md` upfront and verifies `usage + size_json + size_md + margin <= budget` **before creating either `.part` file**. Over-budget refuses cleanly with `report-unwritable` leaving zero files behind.
   - **Atomic staging & cleanup:** Stages both `.json.part` and `.md.part` first; if either write or rename fails, unlinks all staged `.part` files and any newly created sibling cleanly, leaving **zero partial or residual `.part` files** and returning `report-unwritable`.
   - Returns exact published `{report, markdownReport}` paths so callers never guess filenames.
5. **Real MCP Routing & Verified Docstring (`mcp/tools/knowledge.py`, `mcp/registration/knowledge.py`):**
   - **Do NOT rely on unused `SINGLE_RECORD_VIEWS` (`record_views.py:53` is unreferenced).** Wire `CURATION_BUNDLE_VIEW = "curation_bundle"` into all three real routing points:
     1. `_ADMITTED_VIEWS` (`mcp/tools/knowledge.py:498-510`),
     2. The view dispatch tuple (`mcp/tools/knowledge.py:864`),
     3. `_one_view` (`mcp/tools/knowledge.py:316-333`) calling `run_curation_bundle_view(...)` and ensuring outer code-tree selection also writes `0` bytes to `.git/objects`.
   - **Zero new MCP tools (`PUBLIC_TOOLS == 44`) and zero new `knowledge_read` parameters** (property schema pinned at `mcp/tests/test_knowledge_views.py:493-517`).
   - **Exact candidate docstring for `mcp/registration/knowledge.py:83`** *(verified in Python: **468 raw chars** `<= 500`, **468 collapsed chars** `<= 600`, ends with `Docs: docs/reference/mcp-tools.md.`, preserves both pinned substrings `agents-remember knowledge-ingest` and `agents-remember knowledge-bootstrap`)*:
     ```text
     Read memory. Views: source_context, invariant, family, record, records, impact (files/folder), search (FTS5), weakness, dependent, writers, consolidation_proposal (masterId), curation_bundle (contractPath). impact/dependent default compact. Auto-pairs code tree; memoryRoot optional via repo_id/contractPath. recordId/recordIds take INV-/WKN-/DPD-. Writes: `agents-remember knowledge-ingest` or `agents-remember knowledge-bootstrap`. Docs: docs/reference/mcp-tools.md.
     ```
6. **CLI Wiring (`cli/knowledge_worklist.py` — new scope, strictly zero `.git/objects` writes):**
   - Add `--bundle-dir DIR` (which implies non-persistence of `knowledge-worklist.json` and passes `cache_directory=None` to skip `<coord>/runtime/` mutation; also add explicit `--no-persist` flag for `--contract`, since `cli/knowledge_worklist.py:34-61,101` currently always calls `leaf_worklist(..., persist=True)`).
   - **Strict read-only CLI capture:** In BOTH `--contract --bundle-dir` AND explicit 4-side `--code-worktree --bundle-dir` modes, uncommitted code worktrees MUST be captured through `worktree_code_state.py::capture_worktree` (scratch `GIT_OBJECT_DIRECTORY`, NEVER `worktree_candidate_tree`), keeping the CLI path 100% free of `.git/objects` writes.
   - Supports **both** `--contract <leaf-series-contract> --bundle-dir <dir>` **and** explicit 4-side mode (`--code <repo> --base <ref> (--candidate <ref> | --code-worktree <dir>) --memory <repo> --memory-base <ref> (--memory-candidate <ref> | --memory-worktree <dir>) --bundle-dir <dir>`), writing `<dir>/curation-bundle.json` and `<dir>/curation-bundle.md` via the exact same `build_curation_bundle` + `render_curation_bundle_markdown` builder.

### 3.2 Canonical Bundle JSON Schema (`ar-curation-bundle/v1`)

All field names follow AR's camelCase convention (`deleteOnly`, `worklistDigest`, `bundleDigest`, `worklistItemId`, `rowSubject`). Canonical hunk subjects use AR's exact format `hunk:<path>@sha256:<hex>..sha256:<hex>` (with `absent` when a side is empty, per `models/knowledge_files/unexplained.py:75-78` and `anchor_content.py:22,69-72`). Full invariant and family text is normalized into `invariantCatalog` and `familyCatalog`; `linkedItems[]` is grouped 1:1 per `worklistItemId` with deterministically ordered `hunks[]` (`[]` allowed for `stale_invariant` / no-hunk items with `hasDiffHunks: false`).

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

*(Note on `summary` counts & `state == "incomplete"` per `INV-TEDBFZ`: `summary.linkedItemCount == len(linkedItems)` and `summary.unexplainedHunkCount == len(unexplainedHunks)` — where `unexplainedFileCount` counts the non-text `worklistItemKind == "unexplained_file"` subset of `unexplainedHunks[]`. When `state == "incomplete"`, emits empty `linkedItems` and `unexplainedHunks`, non-empty `incomplete[]`, and never fabricates zero obligations.)*

### 3.3 Curator Discovery & Adoption Route (Standalone Value)
- Document `knowledge_read(view="curation_bundle", contractPath=...)` in `DPD-X6G7K3` (`docs/reference/mcp-tools.md`) and `DPD-TXRND9` (`docs/reference/knowledge-system.md`), and confirm `DPD-XAARS1` (`docs/workflows.md`).
- To ensure production Curators actually discover and use the view (not only benchmark prompts), include a compact 1-line Curator workflow pointer in the Curator guide/skill — **strictly respecting developer-owned capsule byte ceilings in `wire_budget.py`** (or, if any capsule prompt approaches its `wire_budget.py` ceiling, register a tiny follow-up adoption leaf rather than relaxing `wire_budget.py`).

---

## 4. Acceptance Criteria, Automated Tests & Requirement Packet Outline (`FEA-R04@v1`)

### 4.1 Acceptance Criteria (All Required for Reviewer `PASS`)
1. **Real MCP Routing & View Contract (`knowledge_read(view="curation_bundle", contractPath=...)`):**
   - Admitted in `_ADMITTED_VIEWS` (`mcp/tools/knowledge.py:498-510`), dispatched via `knowledge.py:864` and `_one_view` (`:316-333`), while genuinely unknown views still fail with `unknown_view`.
   - Uses existing `contractPath` as the leaf subject (zero added parameters); missing or non-leaf `contractPath` refuses cleanly with `invalid-input`; unreadable comparison knowledge/code or metadata-cap overflow returns `state: "incomplete"` with explicit `incomplete[]` and zero fabricated counts (`INV-TEDBFZ`).
2. **Content-Addressed Atomic Two-File Report Writer (`write_report_pair`):**
   - Writes atomic JSON (`ar-curation-bundle/v1`) and companion Markdown via `write_report_pair(...)` keyed by content-addressed `bundleDigest` with `sha256:` prefix stripped (`knowledge-curation-bundle-<16hex>.{json,md}` — zero literal colons). Reuses existing pair ONLY when both files pass exact SHA-256 content verification against freshly serialized bytes.
   - Enforces upfront combined budget admission (`usage + size_json + size_md + margin <= budget` before creating either `.part` file per `MIK-R109` rules 2–3), whole-bundle `diffText`-only clamping (`truncated: true`, `truncationReason: "diff_text_clamped"`, zero dropped items; `state: "incomplete"` if metadata exceeds hard cap), clean `report-unwritable` refusal leaving `0` `.part` or half-published files on failure, and bounded inline summary (`<= 5,000` tokens) returning exact `report` and `markdownReport` paths.
3. **CLI Parity & Strict Zero-Object-Write Capture:**
   - `agents-remember knowledge-worklist ... --bundle-dir <dir>` supports both `--contract` (with `--bundle-dir` implying non-persistence + explicit `--no-persist` flag) and explicit 4-side mode (including `--code-worktree` captured strictly via `capture_worktree`, NEVER `worktree_candidate_tree`), sharing `build_curation_bundle` + `render_curation_bundle_markdown` and emitting byte-deterministic output without mutating `.git/objects`, `knowledge-worklist.json`, or `<coord>/runtime/`.
4. **1:1 Worklist Fidelity & Normalized Schema (`INV-A6571D`):**
   - Every `worklistItemId`, `rowSubject`, `hunkSubject`, `deleteOnly`, `admits`, `coverageState`, `identicalGroupId`, `worklistDigest`, `bundleDigest`, `persistedWorklistDigest`, and `persistedWorklistStatus` (`"matches" | "absent" | "stale"`) matches `compute_worklist` identically.
   - `invariantCatalog` and `familyCatalog` store full verbatim text once; `linkedItems[]` groups 1:1 per `worklistItemId` with deterministically ordered `hunks[]` (`[]` with `hasDiffHunks: false` for no-hunk `stale_invariant` items); `len(linkedItems) == summary.linkedItemCount` and `len(unexplainedHunks) == summary.unexplainedHunkCount`. Output is strictly mechanical (zero semantic verdicts).
5. **Strict Real-View Read-Only Sweep, Developer Decision #4 & Tool/Docstring Budgets:**
   - `PUBLIC_TOOLS == 44`; `knowledge_read` parameter schema unchanged (`test_knowledge_views.py:493-517`); raw docstring `<= 500` chars (`test_role_tool_scope.py:300,318-321`), collapsed `<= 600` chars ending with `Docs: docs/reference/mcp-tools.md.` (`test_tool_descriptions.py:185-206`), pinned substrings `agents-remember knowledge-ingest` & `agents-remember knowledge-bootstrap` intact (`test_tool_refusal_conformance.py:588-597`).
   - **New real-view dirty-worktree read-only sweep test** reaches `knowledge_read(view="curation_bundle", contractPath=...)` on an uncommitted dirty code worktree and asserts: `.git/` census (`0` bytes written to `.git/objects`, including outer code-tree selection), worktree digests, `knowledge-worklist.json`, and `<coord>/runtime/` are 100% unchanged. Report destination & sweep exemption follow **Developer Decision #4**: under Option (i), `<enclosure>/reports/` report pair is explicitly exempted and `INV-QCMCJX` is updated; under Option (ii), output routes to the already sweep-exempt `/logs/<day-detail>/` dir and `INV-QCMCJX` stays unchanged.
6. **Docs & Dependent-Doc Alignment:**
   - Updates `DPD-X6G7K3` (`docs/reference/mcp-tools.md`) and `DPD-TXRND9` (`docs/reference/knowledge-system.md`), confirms `DPD-XAARS1` (`docs/workflows.md`), and respects `wire_budget.py` if adding a Curator workflow pointer.

### 4.2 Required Automated Tests
- **Routing & Refusal Tests:** Admitted `view="curation_bundle"`, `unknown_view` refusal on bogus view, `invalid-input` on missing/non-leaf `contractPath`, `_read_result` dispatch path.
- **Builder & Schema Contract Tests:** Normalized `invariantCatalog`/`familyCatalog`, 1:1 `worklistItemId` grouping with multi-hunk `hunks[]` ordering, `stale_invariant` with `hunks: []` & `hasDiffHunks: false`, `recordedBlobMatchesBase` true/false, `unexplainedHunks` (`coverageState` covered vs uncovered, `deleteOnly`, `admits`, `identicalGroupId`, `unexplained_file`), `persistedWorklistStatus` **`"matches"`, `"absent"` (dedicated fresh-leaf test with `persistedWorklistDigest: null`), and `"stale"`**, `diffTruncated` per-hunk cap, whole-bundle `diffText`-only clamping (`truncated: true`, `truncationReason: "diff_text_clamped"`, zero dropped items), metadata-cap overflow emitting `state: "incomplete"`, unreadable-input `state: "incomplete"` refusal, deterministic Markdown rendering, and CLI 4-side (`--code-worktree` asserting `0` `.git/objects` writes via `capture_worktree`) + `--contract --no-persist` / `--bundle-dir` parity.
- **Content-Addressed Pair-Writer & Failure-Injection Tests (`write_report_pair`):**
  - Exact content-hash reuse on identical repeat call (clean colon-free filename `knowledge-curation-bundle-<16hex>.{json,md}`),
  - **Same `worklistDigest` / different catalog or renderer content** → distinct `bundleDigest` / fresh file pair (no silent stale reuse),
  - **Partial existing pair** (only `.json` or only `.md` present on disk) → cleanly rebuilds full verified pair,
  - **Stale/modified existing pair** (tampered bytes on disk) → fails SHA-256 verification and replaces atomically,
  - Upfront combined-budget `report-unwritable` rejection (`0` `.part` files),
  - **Injected JSON-write failure** (`0` residual `.part` / `.md` files) and **injected Markdown-write failure** (`0` residual `.part` / `.json` files).
- **Guardrail & Real-View Read-Only Sweep Tests:** `PUBLIC_TOOLS == 44`, `test_knowledge_views.py:493-517` parameter lock, `test_role_tool_scope.py` raw `<= 500` docstring, `test_tool_descriptions.py` collapsed `<= 600` + trailing docs pointer, `test_tool_refusal_conformance.py` pinned substrings, and **new real-view dirty-worktree read-only sweep** asserting `.git/`, worktree, `knowledge-worklist.json`, and `<coord>/runtime/` invariance per Developer Decision #4.

### 4.3 Requirement Packet Checklist (`FEA-R04-v1-curation-bundle-view.md`)
Author strictly from `skills/l-01-agent-lifecycles/templates/requirement-packet.md` (standalone AR prose — **zero references to external repos or ML**), containing all mandatory headings: `Stable ID: FEA-R04`, `Version: v1`, `Master: 261130-FEA`, `Leaf: 261130-FEA-L4`, `Normative Requirement`, `Problem`, `Rationale`, `Scope`, `Required Behavior`, `Preservation Boundaries`, `Forbidden Overreach`, `Failure And Recovery Behavior`, `Planned Structure` (placement + 1-line signatures), `Examples`, `Expected Evidence`, `Final Checks`, `Authority And Provenance`, `Dependencies`, `Open Truth Gaps`, and `Revision History`, plus the `FEA-R02`-style additions `Non-goals` and `What the knowledge store showed`.

### 4.4 `expectedKnowledgeEffects` (for `task_doc`)
- Update `INV-KTGZFV` (document `curation_bundle` view under zero-added-parameter `knowledge_read` using `contractPath` as leaf subject), confirm `INV-06MGX9`, update `DPD-X6G7K3` and `DPD-TXRND9`, confirm `DPD-XAARS1`.
- **Developer Decision #4 effect on `INV-QCMCJX`:** Under **Option (i)**, **update `INV-QCMCJX`** to explicitly declare the report-artifact exception for `knowledge_read` report views (`writers`, `consolidation_proposal`, `curation_bundle`) under `<enclosure>/reports/`; under **Option (ii)**, leave `INV-QCMCJX` unchanged and document `/logs/<day-detail>/` routing for `curation_bundle`.
- Introduce one new invariant pinning `curation_bundle`'s strict read-only contract (zero `.git/objects`/`knowledge-worklist.json`/`runtime/` writes in both MCP and CLI `--code-worktree`), `write_report_pair` content-addressed `bundleDigest` reuse + combined budget atomicity, `ar-curation-bundle/v1` normalized zero-drop schema, and `incomplete`-fail-closed semantics.

---

## 5. Exact Architect → Manager Handoff & Operational Rollout *(Execute ONLY After Council & Developer Sign-Off!)*

1. **Developer Approval & Architect Registration (`INV-7AJ0ZW`):**
   - **Mandatory Developer Gate:** Present `FEA-R04@v1` (including **Developer Decision #4** on `INV-QCMCJX` Option (i) vs Option (ii)) to the Developer; **Council agreement does not substitute for Developer approval of `FEA-R04@v1` itself.**
   - Append Row `4` to `../ar-coordination/tasks/agents-remember/261130_small-features/notes/FEATURE-REQUESTS.md`.
   - Write `requirements/FEA-R04-v1-curation-bundle-view.md`, compute SHA-256, and register in `requirements/manifest.json` (`ar-requirement-corpus-manifest/v1` + updated `corpus_digest`) and `requirements/README.md`.
   - Create leaf `261130-FEA-L4` via `task_doc(operation="create", repo_id="agents-remember", task_name="261130_small-features", slug="04_curation-bundle-view", fields=...)` (`intentReview` defaults to `{"state": "pending"}`).
   - Publish GitHub issue on `Foxfire1st/agents-remember` (`kind:leaf`, hidden `<!-- ar-task: 261130-FEA-L4 -->`, `<!-- ar-kind: leaf -->`, `<!-- ar-parent: 261130-FEA -->`, `<!-- ar-requirement: FEA-R04@v1 source-sha256:<64hex> -->`, plain external Curator-focused prose with ZERO local paths/D-numbers/agent IDs/SHAs/external-repo mentions, linked as sub-issue of `#335`, Project board `Todo`) and record issue URL in `references` via `task_doc(operation="set_field")`.
   - Run cross-packet alignment sweep on `261130-FEA` and explicitly record the result (`0` open sibling leaves — rows `L1`–`L3` are `Completed`).
   - Ask the Developer `"go, or review first?"`, and record `intentReview: {"state": "go", "decisionRef": "D...", "agreedRevision": <rev>}` via `task_doc`.
2. **Architect → Manager Handoff:**
   - Verify whether Manager seat `a3603970-c1d0-4b1a-9926-ce29595aef43` is live at dispatch (if archived/retired, launch a fresh Manager via `role_start(role="manager", master_ref=..., request_id=...)`).
   - Send `role_message` supplying leaf ID `261130-FEA-L4`, packet `FEA-R04@v1` + SHA-256, decision ref, GitHub issue `#`, and PR landing path (`ar/261130_small-features` → `main` via PR per master charter).
3. **Manager Leaf Execution (`operations/coordination.md` + `system/task-publication.md`):**
   - Assign GitHub issue (`Foxfire1st`), move board Status to `In progress`.
   - Start **Worker** (`role_start(role="worker", ...)`) → Worker runs `knowledge_read`, implements `FEA-R04@v1` + all unit/contract/pair-writer/real-view-read-only/budget tests, freezes candidate.
   - Start **Reviewer** (`role_start(role="reviewer", ...)`) + send intake → code review `PASS` → Worker runs `Final checks`.
   - Start **Curator** (`role_start(role="curator", ...)`) → updates memory via `knowledge_write(commit=true)`, updates/confirms `DPD-X6G7K3` / `DPD-TXRND9` / `DPD-XAARS1` (and `INV-QCMCJX` if Option (i)), passes leaf-scoped `memory_quality_check` (`curatorActionableCount=0`, `ready-for-closeout`) + `curator_coherence` (`prepare -> publish -> validate`) → Reviewer memory review `PASS`.
   - Execute `worktree_closeout_preview` → `worktree_closeout_apply` → `worktree_integrate(strategy="ff-only")` → open & merge PRs to `main` (code + memory with `Closes #<issue>`, keeping `#335` open) → `worktree_record_landing` → close issue + board `Done` → `lifecycle_finalize_task` → `worktree_cleanup` → `retire_child`.
4. **Developer / Architect Operational Rollout Note *(Post-Landing; Outside Manager Scope)*:**
   - Because local `agents-remember-mcp` seat servers serve the checkout active at startup, after `261130-FEA-L4` merges to `main`, the **Developer or Architect** restarts the local dashboard / MCP seat servers and verifies `server_info` reports the landed `main` commit SHA before live Curator seats call `view="curation_bundle"`.
