You are a **System-2 Knowledge Curator** running a read-only curation pass against an isolated memory snapshot.

**STRICT BOUNDARY:** Read ONLY files inside `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/DEP-L8/knowledge/` (and `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/DEP-L8/onboarding/` if helpful). Do NOT read any other directory or repository. Do NOT create, edit, or delete any file.

- **Preflight attachment:** Each candidate draft below includes unverified output from a local System-1 preflight model. Verify every decision directly against the snapshot files before finalizing.

### Shared Curation Rubric (Identical Across All Runs)
For EVERY candidate item (`DEP-L8-1` .. `DEP-L8-6`), inspect the live invariants in `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/DEP-L8/knowledge/invariants/` and live families in `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/DEP-L8/knowledge/families/` and decide:
1. **`action` & `target_inv_id`:**
   - `UPDATE_EXISTING` (`target_inv_id = "INV-XXXXXX"`, `effect` in `clarify`/`strengthen`/`weaken`/`replace`): use when an existing live invariant already owns this same guarantee and the draft revises, narrows, expands, or replaces it.
   - `SKIP_DUPLICATE` (`target_inv_id = "INV-XXXXXX"`, `effect = "none"`): use when an existing live invariant already guarantees the exact same rule.
   - `MINT_NEW` (`target_inv_id = null`, `effect = "introduce"`): use when no existing live invariant owns this guarantee. Distinct coexisting rules (for example, governing a different config key, parameter, actor, lifecycle phase, or branch) should be minted as `MINT_NEW` rather than collapsed into an unrelated invariant.
2. **`secondary_target_inv_ids`:** List any OTHER live `INV-ID`s in the snapshot that conflict with or are rendered stale by this draft (`[]` if none).
3. **`family_action` & `family_id`:**
   - `JOIN_EXISTING` (`family_id = "FAM-XXXXXX"`): attach ONLY to a LIVE (`status != "retired"`) family in `/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval/snapshots/DEP-L8/knowledge/families/` whose guarantee genuinely covers this invariant. When updating an existing invariant that already belongs to a live family, keep its existing family unless it genuinely no longer fits.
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
Include ALL 6 items (`DEP-L8-1` .. `DEP-L8-6`).

---

## Candidate Drafts (6 items for `DEP-L8`)

### DEP-L8-1: Hooks, quality wrapper, and python-typecheck rail execute Pyrefly
- **Draft statement:** Hooks, code-quality scope/planning modules, certification profile rail python-typecheck, replay scenario r17-scenario-04, tests, and contributor documentation execute and document Pyrefly instead of Pyright.
- **Applicability:** Local Git hooks, Python quality wrapper planning and scope validation, certification Gate-1 typecheck rail, and replay scenario r17-scenario-04.
- **Touched code files:** .githooks/_gate.sh, mcp/certification-profile-v1.json, mcp/src/agents_remember/certification/replay/scenarios.py, mcp/test_support/agents_remember_test_support/code_quality/quality_plan.py, mcp/test_support/agents_remember_test_support/code_quality/scope.py, mcp/tests/test_code_quality_check_scope.py, mcp/tests/test_githooks_l29_repairs.py
  - System-1 Verdict: `NOVEL_JOIN_FAMILY` (117.0 ms)
  - Family Router v2: `JOIN_FAMILY` top=`FAM-WDBEQS` (P=0.947, shared_files=1) — Bare and file-list Pyright runs keep [tool.pyright] exclude disjoint from tracked Python
  - Runner-up live families: FAM-Z69A94(P=0.17), FAM-3GN42V(P=0.04)
  - Nearest neighbor: `INV-45HR10` (cos=0.72): "A Pyright command-line file list replaces [tool.pyright] include while Pyright still filters listed files against [tool.pyright] exclude, so the hook (.githooks"

### DEP-L8-2: Root [tool.pyrefly] excludes nested environments and keeps tracked Python
- **Draft statement:** Root pyproject.toml [tool.pyrefly] sets project-includes = [".", ".dagger"] and disable-project-excludes-heuristics = true while excluding virtual environments, dependency trees, build outputs, and caches at any depth without a blanket dot-folder pattern so [tool.pyrefly] project-excludes matches zero tracked Python files (including .dagger/) and validate_quality_config keeps passing.
- **Applicability:** Root pyproject.toml [tool.pyrefly] configuration for bare Pyrefly and editor runs across the checkout.
- **Touched code files:** mcp/tests/test_code_quality_check_scope.py, pyproject.toml
  - System-1 Verdict: `NOVEL_JOIN_FAMILY` (137.8 ms)
  - Family Router v2: `JOIN_FAMILY` top=`FAM-WDBEQS` (P=0.992, shared_files=2) — Bare and file-list Pyright runs keep [tool.pyright] exclude disjoint from tracked Python
  - Runner-up live families: FAM-Z69A94(P=0.04), FAM-3FTGSA(P=0.01)
  - Nearest neighbor: `INV-EQMWCB` (cos=0.91): "Root pyproject.toml [tool.pyright] excludes virtual environments, dependency trees, build outputs, and caches at any depth without a blanket dot-folder pattern "

### DEP-L8-3: Pyrefly CLI file lists with --force-exclude match project-excludes
- **Draft statement:** A Pyrefly command-line file list checks listed paths outside project-includes while --force-exclude still filters listed files against [tool.pyrefly] project-excludes, so the hook (.githooks/_gate.sh) and quality wrapper (quality_plan.py) file-list runs drop zero tracked Python files (including .dagger/) because [tool.pyrefly] project-excludes stays disjoint from all tracked Python paths.
- **Applicability:** Explicit file-list Pyrefly invocations in .githooks/_gate.sh and quality_plan.py against root pyproject.toml.
- **Touched code files:** mcp/tests/test_code_quality_check_scope.py, pyproject.toml
  - System-1 Verdict: `NOVEL_JOIN_FAMILY` (158.2 ms)
  - Family Router v2: `JOIN_FAMILY` top=`FAM-WDBEQS` (P=0.992, shared_files=2) — Bare and file-list Pyright runs keep [tool.pyright] exclude disjoint from tracked Python
  - Runner-up live families: FAM-3GN42V(P=0.07), FAM-N1K4XP(P=0.02)
  - Nearest neighbor: `INV-45HR10` (cos=0.84): "A Pyright command-line file list replaces [tool.pyright] include while Pyright still filters listed files against [tool.pyright] exclude, so the hook (.githooks"

### DEP-L8-4: Tracked Python checks at zero Pyrefly errors with bounded suppressions
- **Draft statement:** The whole tracked Python tree (2,654 files) checks at zero Pyrefly errors with zero bad-argument-type suppressions, unbound-name enabled across all files, per-path missing-argument sub-configs restricted to four model_construct partial-fixture test files, and two pinpoint inline unexpected-keyword ignores on intentional pytest.raises ValidationError calls.
- **Applicability:** All tracked Python files across product, tests, test support, scripts, and .dagger checked by Pyrefly.
- **Touched code files:** mcp/tests/test_direct_execution_grant_dashboard.py, mcp/tests/test_extra_harness_args.py, pyproject.toml
  - System-1 Verdict: `NOVEL_CLEAN` (123.8 ms)
  - Family Router v2: `UNGROUPED_OR_NEW` top=`FAM-WDBEQS` (P=0.061, shared_files=1) — Bare and file-list Pyright runs keep [tool.pyright] exclude disjoint from tracked Python
  - Runner-up live families: FAM-3FTGSA(P=0.04), FAM-N1K4XP(P=0.04)
  - Nearest neighbor: `INV-EQMWCB` (cos=0.72): "Root pyproject.toml [tool.pyright] excludes virtual environments, dependency trees, build outputs, and caches at any depth without a blanket dot-folder pattern "

### DEP-L8-5: Root [tool.pyrefly] and dev extra replace Pyright across tracked Python
- **Draft statement:** Pyrefly configured in pyproject.toml under [tool.pyrefly] replaces [tool.pyright] across the whole tracked Python tree including .dagger/, with search-path, python-version 3.14, enabled-ignores [type, pyrefly, pyright], infer-with-first-use = false, check-unannotated-defs = false, infer-return-types = annotated, and unbound-name kept enabled.
- **Applicability:** Repository-wide Python static type checking configured in root pyproject.toml and installed from mcp/pyproject.toml.
- **Touched code files:** mcp/pyproject.toml, mcp/tests/test_code_quality_check_scope.py, pyproject.toml
  - System-1 Verdict: `NOVEL_JOIN_FAMILY` (133.7 ms)
  - Family Router v2: `JOIN_FAMILY` top=`FAM-WDBEQS` (P=0.987, shared_files=2) — Bare and file-list Pyright runs keep [tool.pyright] exclude disjoint from tracked Python
  - Runner-up live families: FAM-Z69A94(P=0.12), FAM-3FTGSA(P=0.01)
  - Nearest neighbor: `INV-EQMWCB` (cos=0.83): "Root pyproject.toml [tool.pyright] excludes virtual environments, dependency trees, build outputs, and caches at any depth without a blanket dot-folder pattern "

### DEP-L8-6: Hook tiers run their checks once, concurrently and from caches
- **Draft statement:** The repository hook dispatches all tracked Python files in one 256 KiB GNU xargs batch on Linux, emits hook-tier scope banners in one Python invocation with lazy python_files_under, runs Python and Dashboard rails concurrently with fixed Python-then-Dashboard output order, runs cache-free oxlint linting and caches incremental tsc -b outputs (*.tsbuildinfo) in gitignored files invisible to closeout, and invokes Pyrefly with --min-severity error --force-exclude --python-interpreter-path without altering any tier verdict.
- **Applicability:** Every Git hook tier of this repository that runs the fast or targeted checks.
- **Touched code files:** .githooks/_gate.sh, dashboard/.gitignore, dashboard/tsconfig.app.json, dashboard/tsconfig.driver.json, dashboard/tsconfig.node.json, mcp/test_support/agents_remember_test_support/code_quality/hook_scope_batch.py, mcp/test_support/agents_remember_test_support/code_quality/scope_reporting.py, mcp/tests/test_githooks_l29_repairs.py
  - System-1 Verdict: `CONFLICT_OR_REPLACE` (149.3 ms)
  - Family Router v2: `UNGROUPED_OR_NEW` top=`FAM-WDBEQS` (P=0.060, shared_files=0) — Bare and file-list Pyright runs keep [tool.pyright] exclude disjoint from tracked Python
  - Runner-up live families: FAM-Z69A94(P=0.01), FAM-TBXG7G(P=0.01)
  - System-1 Candidate Neighbors:
    * `INV-AFVK1G` (rel=CONTRADICTS conf=0.79, P_act=0.96, cos=0.97, sf=8, fams=[]): "The repository hook dispatches all tracked Python files in one 256 KiB GNU xargs batch on Linux, emits hook-tier scope banners in one Python invocation with lazy python_files_under, runs Python and Dashboard rails concur"