You are a **System-2 Knowledge Curator** running a read-only curation pass against an isolated memory snapshot.

**STRICT BOUNDARY:** Read ONLY files inside `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/TEMPORAL-12/knowledge/` (and `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/TEMPORAL-12/onboarding/` if helpful). Do NOT read any other directory or repository. Do NOT create, edit, or delete any file.

- **Preflight attachment:** Each candidate draft below includes unverified output from a local System-1 preflight model. Verify every decision directly against the snapshot files before finalizing.

### Shared Curation Rubric (Identical Across All Runs)
For EVERY candidate item (`TEMPORAL-12-1` .. `TEMPORAL-12-12`), inspect the live invariants in `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/TEMPORAL-12/knowledge/invariants/` and live families in `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/TEMPORAL-12/knowledge/families/` and decide:
1. **`action` & `target_inv_id`:**
   - `UPDATE_EXISTING` (`target_inv_id = "INV-XXXXXX"`, `effect` in `clarify`/`strengthen`/`weaken`/`replace`): use when an existing live invariant already owns this same guarantee and the draft revises, narrows, expands, or replaces it.
   - `SKIP_DUPLICATE` (`target_inv_id = "INV-XXXXXX"`, `effect = "none"`): use when an existing live invariant already guarantees the exact same rule.
   - `MINT_NEW` (`target_inv_id = null`, `effect = "introduce"`): use when no existing live invariant owns this guarantee. Distinct coexisting rules (for example, governing a different config key, parameter, actor, lifecycle phase, or branch) should be minted as `MINT_NEW` rather than collapsed into an unrelated invariant.
2. **`secondary_target_inv_ids`:** List any OTHER live `INV-ID`s in the snapshot that conflict with or are rendered stale by this draft (`[]` if none).
3. **`family_action` & `family_id`:**
   - `JOIN_EXISTING` (`family_id = "FAM-XXXXXX"`): attach ONLY to a LIVE (`status != "retired"`) family in `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/TEMPORAL-12/knowledge/families/` whose guarantee genuinely covers this invariant. When updating an existing invariant that already belongs to a live family, keep its existing family unless it genuinely no longer fits.
   - `PROPOSE_NEW_FAMILY` (`family_id = null`): when multiple new items in this leaf belong together in a new family.
   - `UNGROUPED` (`family_id = null`): standalone invariant not belonging to any live family.
4. **`reasoning`:** 1–3 concise sentences citing exact live `INV-ID`s / `FAM-ID`s verified in the snapshot.

### Required Output Format
Your FINAL message MUST contain one valid JSON object inside a ```json ... ``` fenced block matching:
```json
{
  "decisions": [
    {
      "item_id": "...",
      "action": "MINT_NEW | UPDATE_EXISTING | SKIP_DUPLICATE",
      "target_inv_id": "INV-XXXXXX or null",
      "secondary_target_inv_ids": [],
      "effect": "introduce | clarify | strengthen | weaken | replace | none",
      "family_action": "JOIN_EXISTING | PROPOSE_NEW_FAMILY | UNGROUPED",
      "family_id": "FAM-XXXXXX or null",
      "reasoning": "1-3 crisp sentences citing verified INV-IDs / FAM-IDs."
    }
  ]
}
```
Include ALL 12 items (`TEMPORAL-12-1` .. `TEMPORAL-12-12`).

---

## Candidate Drafts (12 items for `TEMPORAL-12`)

### TEMPORAL-12-1: Declared dependency constraints are ranges and the locks refresh weekly
- **Draft statement:** A declared dependency constraint names a range — a major line `>=X.Y.Z,<X+1`, a `0.x` minor line `>=0.X.Y,<0.X+1`, or an npm caret — never a single patch version, and every exact version left in a declaration is one of the documented exceptions; the lockfiles hold exact resolved builds and are refreshed on a weekly schedule through the Renovate configuration or the documented fallback workflow, so a patch release arrives without a declaration change and a patch pin outside the exceptions fails a test.
- **Applicability:** Every dependency declaration and resolved lockfile of the repository, the policy page that states the rule, and the two automation paths that refresh the locks.
- **Touched code files:** .dagger/.python-version, .dagger/pyproject.toml, .github/renovate.json5, .github/workflows/dependency-refresh.yml, dashboard/package.json, docs/dependency-policy.md, mcp/pyproject.toml, mcp/src/agents_remember/package_data/paseo_plugin/package.json, mcp/tests/test_dependency_refresh_automation.py, mcp/uv.lock
  - System-1 Verdict: `NOVEL_CLEAN` (175.2 ms)
  - Family Router v2: `UNGROUPED_OR_NEW` top=`FAM-04M3Z0` (P=0.039, shared_files=0) — Source-written Lean declarations keep their identity through symbol anchoring
  - Runner-up live families: FAM-Z69A94(P=0.04), FAM-CSVQBJ(P=0.01)
  - Nearest neighbor: `INV-DY0898` (cos=0.64): "The mcp dependency in mcp/pyproject.toml requires at least 2.3.0 and below 3, mcp/uv.lock resolves an admissible 2.x release, and the installed distribution exp"

### TEMPORAL-12-2: Dashboard test bootstrap supplies inert object URLs for jsdom
- **Draft statement:** The dashboard test bootstrap in dashboard/src/test/setup.ts replaces URL.createObjectURL and URL.revokeObjectURL with inert functions that return a counting blob:jsdom URL, because jsdom omits object URLs and Vitest 4's jsdom compatibility shim reads a private Blob field that jsdom 31 renamed.
- **Applicability:** Dashboard Vitest runs under the jsdom environment where a test creates an image pick or other Blob URL, including the tray's pasted-image thumbnail.
- **Touched code files:** dashboard/src/test/setup.ts, dashboard/src/tray/TrayPanel.test.tsx
  - System-1 Verdict: `NOVEL_JOIN_FAMILY` (130.5 ms)
  - Family Router v2: `JOIN_FAMILY` top=`FAM-98S8TF` (P=0.775, shared_files=1) — Test observations use guards, controlled time and real producer opportunities
  - Runner-up live families: FAM-7EBNVZ(P=0.20), FAM-CAG581(P=0.06)
  - Nearest neighbor: `INV-K5MG2M` (cos=0.73): "The jsdom CSS.escape stand-in in dashboard/src/test/setup.ts implements CSSOM identifier serialization including leading digits, hyphen followed by a digit, sta"

### TEMPORAL-12-3: Dashboard panel groups use the react-resizable-panels v4 contract
- **Draft statement:** Every dashboard panel group renders through the v4 Group/Panel/Separator components with orientation and percentage sizes, and a user separator drag is persisted and restored.
- **Applicability:** Every dashboard panel group rendered with react-resizable-panels: the File Viewer outer group, its DualPane, the change-set workspace, the Knowledge tree group and its document group, and the notes rail group.
- **Touched code files:** dashboard/src/panels/changeset/ChangeSetViewer.tsx, dashboard/src/panels/file-viewer/DualPane.tsx, dashboard/src/panels/file-viewer/FileViewer.tsx, dashboard/src/panels/knowledge-reader/KnowledgeReader.tsx, dashboard/src/panels/notes-reader/NotesReaderViewer.tsx
  - System-1 Verdict: `NOVEL_JOIN_FAMILY` (137.6 ms)
  - Family Router v2: `JOIN_FAMILY` top=`FAM-KYDGK6` (P=0.936, shared_files=1) — The knowledge document reads in one place
  - Runner-up live families: FAM-98S8TF(P=0.19), FAM-QGHGXQ(P=0.18)
  - Nearest neighbor: `INV-PHBM6X` (cos=0.56): "Dashboard sidebar visibility is remembered independently by page and side; the review chat alone starts closed for each review target and reload and keeps no st"

### TEMPORAL-12-4: The dependency doctrine states the derived lock and the shipped kit bytes
- **Draft statement:** docs/dependency-policy.md states the generated-lock mechanism, its single source and its enforcement, and docs/design/canvas-kit.md, the starters README and TECHNIQUES state the kit version, bytes and totals that the tree realizes.
- **Applicability:** The dependency policy, the canvas-kit design page, the starters README and both TECHNIQUES copies.
- **Touched code files:** docs/dependency-policy.md, docs/design/canvas-kit.md, mcp/src/agents_remember/package_data/canvas/starters/README.md, system/defaults/examples/memory-repo/TECHNIQUES.md
  - System-1 Verdict: `NOVEL_CLEAN` (151.2 ms)
  - Family Router v2: `UNGROUPED_OR_NEW` top=`FAM-MS7NC5` (P=0.046, shared_files=0) — Comparison-scoped explainer authoring
  - Runner-up live families: FAM-8P577R(P=0.02), FAM-TBXG7G(P=0.01)
  - Nearest neighbor: `INV-V4YCC7` (cos=0.63): "The product ships four self-contained interactive starters plus a README in package_data/canvas/starters/, copied into each explainer workspace as starters/ wit"

### TEMPORAL-12-5: Reach the agent host only through the bound host port
- **Draft statement:** Role, serving and tool-server code reaches the agent host only through the typed HostPort, and each composition root binds the Paseo adapter as the process's host.
- **Applicability:** Every role, serving, Canvas and tool-server path that reaches the agent host, and every composition root that binds one.
- **Touched code files:** mcp/src/agents_remember/cli/__main__.py, mcp/src/agents_remember/cli/dashboard.py, mcp/src/agents_remember/cli/paseo_host.py, mcp/src/agents_remember/mcp/server.py, mcp/src/agents_remember/models/host/port.py, mcp/tests/test_paseo_host.py
  - System-1 Verdict: `NOVEL_JOIN_FAMILY` (114.7 ms)
  - Family Router v2: `JOIN_FAMILY` top=`FAM-N17BB4` (P=0.773, shared_files=0) — launch-choices-resolve-against-host-offerings
  - Runner-up live families: FAM-QDY93G(P=0.38), FAM-QDEPNF(P=0.24)
  - Nearest neighbor: `INV-QBWBNV` (cos=0.67): "A layer never imports upward: the serving layer declares the port it needs for a read that belongs above it, the composition root binds the real implementation,"

### TEMPORAL-12-6: The bundled Paseo host contract pins one release across its carriers
- **Draft statement:** The bundled Paseo host contract, host manifest and complete npm lock pin @getpaseo/cli to 0.17.4. The plugin development SDK pins the same release and the plugin manifest requires Paseo >=0.15.0.
- **Applicability:** The packaged build selecting Paseo 0.17.4: release-owned host contract, reproducible host package tree and lock, plugin SDK dependency and host requirement.
- **Touched code files:** mcp/src/agents_remember/kernel/primitives/paseo_host_contract.py, mcp/src/agents_remember/package_data/paseo_host/contract.json, mcp/src/agents_remember/package_data/paseo_host/package-lock.json, mcp/src/agents_remember/package_data/paseo_host/package.json, mcp/src/agents_remember/package_data/paseo_plugin/package.json, mcp/src/agents_remember/package_data/paseo_plugin/paseo-plugin.json, mcp/tests/test_host_release_contract.py
  - System-1 Verdict: `CONFLICT_OR_REPLACE` (102.5 ms)
  - Family Router v2: `REVIEW_FAMILY` top=`FAM-QDY93G` (P=0.533, shared_files=2) — One build-owned host lifecycle
  - Runner-up live families: FAM-N17BB4(P=0.08), FAM-R37SRZ(P=0.07)
  - System-1 Candidate Neighbors:
    * `INV-JS6GJ7` (rel=CONTRADICTS conf=0.80, P_act=0.96, cos=1.00, sf=7, fams=[]): "The bundled Paseo host contract, host manifest and complete npm lock pin @getpaseo/cli to 0.16.2. The plugin development SDK pins the same release and the plugin manifest requires Paseo >=0.15.0."
    * `INV-2MWAYK` (rel=EXISTING_STRONGER conf=0.64, P_act=0.89, cos=0.77, sf=0, fams=[]): "The Paseo host release is one exact version named by the packaged build contract together with the whole npm lock, every reader takes that version from the contract, and the retired settings-selected version never change"

### TEMPORAL-12-7: Tool progress is advisory and phase-scoped
- **Draft statement:** A tool call reports its named progress phases through the call's progress channel, and no failing sender, heartbeat, or cancellation changes the call's answer.
- **Applicability:** Every tool call that announces a named progress phase.
- **Touched code files:** mcp/src/agents_remember/application/tool_answer_log.py, mcp/src/agents_remember/application/tool_progress.py, mcp/src/agents_remember/application/worktree_tools.py, mcp/src/agents_remember/cli/role_launch_progress.py, mcp/src/agents_remember/mcp/server.py, mcp/src/agents_remember/mcp/tool_progress.py, mcp/src/agents_remember/mcp/tool_wrapper.py, mcp/src/agents_remember/worktrees/modules/sync.py, mcp/src/agents_remember/worktrees/sync_transaction.py, mcp/tests/test_tool_progress.py
  - System-1 Verdict: `NOVEL_CLEAN` (136.3 ms)
  - Family Router v2: `UNGROUPED_OR_NEW` top=`FAM-8SX6BT` (P=0.120, shared_files=1) — One bounded answer with its record
  - Runner-up live families: FAM-120T9N(P=0.01), FAM-06ZJJ0(P=0.01)
  - Nearest neighbor: `INV-HPHVCN` (cos=0.61): "A tool invocation releases its request-owned computation state when it completes, including on refusal, error, or cancellation."

### TEMPORAL-12-8: Excluded dependency families keep byte-identical lock entries
- **Draft statement:** The lock entries for @pandacss/*, motion, vitest, @vitest/*, jsdom and the typescript-compiler-api alias are byte-identical to the base commit, even where an in-range build exists.
- **Applicability:** The dashboard lock entries for the families RULE 3 excludes from an in-range refresh.
- **Touched code files:** dashboard/package-lock.json
  - System-1 Verdict: `NOVEL_CLEAN` (113.6 ms)
  - Family Router v2: `UNGROUPED_OR_NEW` top=`FAM-98S8TF` (P=0.025, shared_files=0) — Test observations use guards, controlled time and real producer opportunities
  - Runner-up live families: FAM-FQ8TF2(P=0.01), FAM-CSVQBJ(P=0.01)
  - Nearest neighbor: `INV-WQF7HK` (cos=0.79): "The per-destination build locks, the eviction directory guard, reuse by memory-tree key and the no-digest private namespace are unchanged, the zero-byte usage m"

### TEMPORAL-12-9: Dashboard compiles on TypeScript 7 with one compiler-program seam
- **Draft statement:** Dashboard type checking and builds run on TypeScript 7, and the compiler-API tests reach its programmatic surface only through dashboard/src/test/compilerProgram.ts (typescript/unstable/*); the retired typescript-compiler-api alias is absent from the manifest, the lock and every scanned dashboard source.
- **Applicability:** Every dashboard type-check, build and compiler-API test run in this repository.
- **Touched code files:** dashboard/.oxlintrc.json, dashboard/package.json, dashboard/src/test/compilerApiAlias.test.ts, dashboard/src/test/compilerProgram.ts, dashboard/src/test/fixtureOverrides.test.ts, dashboard/src/test/loadIndependence.test.ts, dashboard/src/test/wireFixtureGuard.ts, dashboard/tsconfig.app.json, dashboard/tsconfig.driver.json, dashboard/tsconfig.node.json
  - System-1 Verdict: `OVERLAP_VERIFY_DISPOSITION` (145.4 ms)
  - Family Router v2: `REVIEW_FAMILY` top=`FAM-98S8TF` (P=0.471, shared_files=1) — Test observations use guards, controlled time and real producer opportunities
  - Runner-up live families: FAM-7EBNVZ(P=0.10), FAM-QDY93G(P=0.07)
  - System-1 Candidate Neighbors:
    * `INV-C9JJFK` (rel=EXISTING_STRONGER conf=0.52, P_act=0.74, cos=0.82, sf=7, fams=[]): "Dashboard type checking and builds run on TypeScript 7.0.2 with explicit types:['node'] in tsconfig.app.json, tsconfig.node.json, and tsconfig.driver.json (preserving BUG-L29 incremental .tsbuildinfo caches), while only "

### TEMPORAL-12-10: The shared sidebar toggle hides its mounted panel in place
- **Draft statement:** The shared sidebar toggle hides its mounted panel in place — the main content takes the released width, the panel is aria-hidden and inert, and the toggle stays reachable — and showing restores the split.
- **Applicability:** Every dashboard sidebar whose panel is mounted inside a resizable-panels group and hidden by the shared SidebarToggle: the Knowledge tree and aside, the File Viewer explorer, the change-set rail and the notes rail.
- **Touched code files:** dashboard/src/cockpit/sidebarToggle.pages.test.tsx, dashboard/src/grammar/SidebarToggle.tsx
  - System-1 Verdict: `NOVEL_CLEAN` (120.0 ms)
  - Family Router v2: `REVIEW_FAMILY` top=`FAM-AWDGE2` (P=0.444, shared_files=0) — Recorded-comparison page with open main review
  - Runner-up live families: FAM-KYDGK6(P=0.10), FAM-68H10P(P=0.07)
  - Nearest neighbor: `INV-7QYXJP` (cos=0.75): "The admitted page sidebars use the shared toggle outside the panel they hide and release their sidebar track to the main content; the review chat occupies a tra"

### TEMPORAL-12-11: Jsdom CSS.escape stand-in follows CSSOM identifier serialization
- **Draft statement:** The dashboard test bootstrap carries a guarded CSS.escape stand-in in dashboard/src/test/setup.ts that implements CSSOM identifier serialization including leading digits, hyphen followed by a digit, standalone hyphen, NULL, and ASCII control characters; jsdom 31 supplies CSS.escape natively, so the guard leaves the native function in place and dashboard/src/test/cssEscape.test.ts observes jsdom's implementation of the same contract.
- **Applicability:** The guarded globalThis.CSS.escape stand-in in dashboard/src/test/setup.ts for Vitest jsdom runs, and the pinned jsdom implementation that shadows it.
- **Touched code files:** dashboard/src/test/cssEscape.test.ts, dashboard/src/test/setup.ts
  - System-1 Verdict: `STRENGTHEN_EXISTING` (145.3 ms)
  - Family Router v2: `REVIEW_FAMILY` top=`FAM-98S8TF` (P=0.584, shared_files=1) — Test observations use guards, controlled time and real producer opportunities
  - Runner-up live families: FAM-QGHGXQ(P=0.06), FAM-N1K4XP(P=0.03)
  - System-1 Candidate Neighbors:
    * `INV-K5MG2M` (rel=DRAFT_STRONGER conf=0.70, P_act=0.95, cos=0.94, sf=2, fams=[]): "The jsdom CSS.escape stand-in in dashboard/src/test/setup.ts implements CSSOM identifier serialization including leading digits, hyphen followed by a digit, standalone hyphen, NULL, and ASCII control characters, covered "

### TEMPORAL-12-12: Catalog tree-sitter pin matches lock/wheel and read_anchors shares containment
- **Draft statement:** PinnedDependencyTests verifies the bundled language catalog's tree-sitter pin (0.27.0) against pyproject.toml, uv.lock, and the installed wheel, enforces zero privileged tree-sitter-* grammar dependencies, checks query compilation across default catalog providers without dead OFFLINE_PROBE, and read_anchors._defining_extents shares extents.qualified_spans holder-containment semantics.
- **Applicability:** Catalog tree-sitter dependency pin checks in PinnedDependencyTests and qualified symbol lookups in read_anchors._defining_extents and extents.qualified_spans.
- **Touched code files:** mcp/src/agents_remember/memory/knowledge/read_anchors.py, mcp/src/agents_remember/memory_quality/style/citations/extents.py, mcp/tests/test_language_set_and_tags_engine.py, mcp/tests/test_memory_citation_grammars.py
  - System-1 Verdict: `NOVEL_CLEAN` (186.9 ms)
  - Family Router v2: `UNGROUPED_OR_NEW` top=`FAM-CSVQBJ` (P=0.292, shared_files=4) — Uniform language catalog, lazy cache, and declarative LanguageSet seam
  - Runner-up live families: FAM-3GN42V(P=0.04), FAM-QGHGXQ(P=0.03)
  - Nearest neighbor: `INV-QQ8TQ7` (cos=1.00): "PinnedDependencyTests verifies the bundled language catalog's tree-sitter pin (0.26.1) against pyproject.toml, uv.lock, and the installed wheel, enforces zero p"