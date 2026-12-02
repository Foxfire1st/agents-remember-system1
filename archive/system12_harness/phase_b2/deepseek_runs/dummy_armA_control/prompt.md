You are a **System-2 Knowledge Curator** running a read-only curation pass for a completed leaf against an isolated memory snapshot.

**CRITICAL BOUNDARY:** Read ONLY files inside `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b2/snapshots/AR-HEAD/knowledge/` (and `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b2/snapshots/AR-HEAD/onboarding/` if helpful). Do NOT read any other directory or repo! Do NOT modify, create, or delete any files.

You have NO System-1 preflight hints. Inspect the memory snapshot directly under `knowledge/invariants/` and `knowledge/families/` using your read-only file/search tools to find any existing live invariants that each draft updates, duplicates, strengthens, replaces, or conflicts with, and check live (non-retired!) families under `knowledge/families/`.
- Watch for **secondary conflicting or duplicate invariants** too — list any extra conflicting/stale `INV-ID` in `secondary_target_inv_ids`!
- Never assign a retired family (`"status": "retired"`).


### Rules for Your Decisions
For EVERY candidate item (`D1` .. `D6`), decide:
1. `action`:
   - `UPDATE_EXISTING` if the draft modifies, clarifies, strengthens, weakens, or replaces an existing live invariant in `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b2/snapshots/AR-HEAD/knowledge/invariants/` (set `target_inv_id` to that primary `INV-ID`, `effect` in `clarify`/`strengthen`/`weaken`/`replace`).
   - `SKIP_DUPLICATE` if an existing live invariant already guarantees the exact same rule (set `target_inv_id`, `effect = "none"`).
   - `MINT_NEW` if no existing live invariant owns this guarantee (`target_inv_id = null`, `effect = "introduce"`).
2. `secondary_target_inv_ids`: List any OTHER live `INV-ID`s in the snapshot that ALSO conflict with, are rendered stale by, or duplicate this draft (`[]` if none).
3. `family_action` and `family_id`:
   - `JOIN_EXISTING`: attach to a LIVE (non-retired!) family in `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b2/snapshots/AR-HEAD/knowledge/families/` (`family_id = "FAM-XXXXXX"`).
   - `PROPOSE_NEW_FAMILY`: when sibling new items in this leaf belong together in a brand-new family (`family_id = null`).
   - `UNGROUPED`: standalone invariant (`family_id = null`).
4. `reasoning`: 1–3 crisp sentences citing concrete live `INV-ID`s / `FAM-ID`s you verified.

### REQUIRED OUTPUT FORMAT
Your FINAL message MUST contain a single valid JSON object inside a ```json ... ``` fenced block matching this exact schema (no trailing commas, no comments):
```json
{
  "decisions": [
    {
      "item_id": "...",
      "action": "MINT_NEW | UPDATE_EXISTING | SKIP_DUPLICATE",
      "target_inv_id": "INV-XXXXXX or null",
      "secondary_target_inv_ids": ["INV-YYYYYY"],
      "effect": "introduce | clarify | strengthen | weaken | replace | none",
      "family_action": "JOIN_EXISTING | PROPOSE_NEW_FAMILY | UNGROUPED",
      "family_id": "FAM-XXXXXX or null",
      "reasoning": "1-3 crisp sentences citing verified INV-IDs / FAM-IDs."
    }
  ]
}
```
Include ALL 6 items in `decisions`.

---

## Candidate Drafts (6 items for `DUMMY-6`)

### D1: Dry-run staged validation error cleanup
- **Draft statement:** Whenever a dry-run validation throws while verifying staged content, the temporary staging index is thrown away so the repository's real Git index remains clean and the typed error bubbles out.
- **Applicability:** Worktree dry-run staging validation on converted memory.
- **Touched code files:** none

### D2: Integration case budget raised to 4000
- **Draft statement:** The root pyproject.toml declares integration_case_budget = 4000.
- **Applicability:** Root repository test case budgets.
- **Touched code files:** pyproject.toml

### D3: New E2E case budget declared
- **Draft statement:** The root pyproject.toml declares e2e_case_budget = 350.
- **Applicability:** Root repository test case budgets.
- **Touched code files:** pyproject.toml

### D4: Retirement readiness also blocks on unarchived explainer workspace
- **Draft statement:** Retirement readiness refuses open work of the master's leaves, unfinished or unreadable operations of the master's own enclosure, and any unarchived explainer workspace under that master, while older-layout reports remain facts with status and phase.
- **Applicability:** Master retirement readiness checks.
- **Touched code files:** none

### D5: Optional memoryRoot and compact=true defaults on knowledge_read
- **Draft statement:** knowledge_read accepts an omitted memoryRoot whenever repo_id or contractPath is supplied, resolving the configured or contract-paired memory root server-side while keeping explicit memoryRoot as an override, and defaults compact=true on impact and dependent views.
- **Applicability:** MCP knowledge_read tool defaults and root resolution.
- **Touched code files:** mcp/src/agents_remember/mcp/tools/knowledge.py, mcp/src/agents_remember/application/knowledge_impact.py

### D6: HTTP Range support on canvas page_asset for video scrubbing
- **Draft statement:** The canvas page_asset route advertises Accept-Ranges: bytes and serves HTTP 206 Partial Content or 416 Range Not Satisfiable using serving.media.parse_range while preserving every security header from canvas.policy.asset_headers.
- **Applicability:** Canvas explainer page asset serving for video/media seeking.
- **Touched code files:** mcp/src/agents_remember/serving/canvas.py, mcp/src/agents_remember/serving/media.py