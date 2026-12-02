You are a **System-2 Knowledge Curator** running a read-only curation pass for a completed leaf against an isolated memory snapshot.

**CRITICAL BOUNDARY:** Read ONLY files inside `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/CAP-L1/knowledge/` (and `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/CAP-L1/onboarding/` if helpful). Do NOT read any other directory or repo! Do NOT modify, create, or delete any files.

You have NO System-1 preflight hints. Inspect the memory snapshot directly under `knowledge/invariants/` and `knowledge/families/` using your read-only file/search tools to find any existing live invariants that each draft updates, duplicates, strengthens, replaces, or conflicts with, and check live (non-retired!) families under `knowledge/families/`.
- Watch for **secondary conflicting or duplicate invariants** too — list any extra conflicting/stale `INV-ID` in `secondary_target_inv_ids`!
- Never assign a retired family (`"status": "retired"`).


### Rules for Your Decisions
For EVERY candidate item (`CAP-L1-1` .. `CAP-L1-7`), decide:
1. `action`:
   - `UPDATE_EXISTING` if the draft modifies, clarifies, strengthens, weakens, or replaces an existing live invariant in `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/CAP-L1/knowledge/invariants/` (set `target_inv_id` to that primary `INV-ID`, `effect` in `clarify`/`strengthen`/`weaken`/`replace`).
   - `SKIP_DUPLICATE` if an existing live invariant already guarantees the exact same rule (set `target_inv_id`, `effect = "none"`).
   - `MINT_NEW` if no existing live invariant owns this guarantee (`target_inv_id = null`, `effect = "introduce"`).
2. `secondary_target_inv_ids`: List any OTHER live `INV-ID`s in the snapshot that ALSO conflict with, are rendered stale by, or duplicate this draft (`[]` if none).
3. `family_action` and `family_id`:
   - `JOIN_EXISTING`: attach to a LIVE (non-retired!) family in `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/CAP-L1/knowledge/families/` (`family_id = "FAM-XXXXXX"`).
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
Include ALL 7 items in `decisions`.

---

## Candidate Drafts (7 items for `CAP-L1`)

### CAP-L1-1: 
- **Draft statement:** An ordinary role launch supplies its own bound AR task-server definition when the provider accepts MCP definitions. The launch policy grants Codex the ordered tool allowlist of the seat's role on that server and grants Claude server_info for the session. A provider that explicitly refuses tool servers receives no definition or harness-configuration fallback. The assignment_read tool and its former grant stay retired under D124.
- **Applicability:** Role launches under the runtime provider capability branch.
- **Touched code files:** mcp/src/agents_remember/cli/paseo_launch.py, mcp/src/agents_remember/mcp/registration/core.py

### CAP-L1-2: 
- **Draft statement:** A fresh ordinary Codex role launch grants and records exactly that role's ordered allowlist, while a roleless explainer grant keeps the full public roster and Claude keeps server_info.
- **Applicability:** Fresh ordinary Paseo role launches and bound explainer seats that attach agents-remember-task.
- **Touched code files:** mcp/src/agents_remember/cli/paseo_launch.py, mcp/src/agents_remember/cli/paseo_seat_policy.py, mcp/tests/test_paseo_catalog_r71.py, mcp/tests/test_paseo_launch.py, mcp/tests/test_role_tool_scope.py

### CAP-L1-3: 
- **Draft statement:** Each AR role has one canonical MCP tool allowlist in models/tools/role_tool_scope.py, every entry a non-empty ordered subsequence of PUBLIC_TOOLS, and the union of the eight entries is exactly the 44-tool public roster.
- **Applicability:** The eight canonical AR roles and the role-tool lookups of models/tools/role_tool_scope.py.
- **Touched code files:** mcp/src/agents_remember/models/tools/public_roster.py, mcp/src/agents_remember/models/tools/role_tool_scope.py, mcp/tests/test_role_tool_scope.py

### CAP-L1-4: 
- **Draft statement:** The binding precedence is fixed: unbound keeps all 44 tools, a valid explainer alone keeps the 44 plus the explainer's four in registration order, a valid role keeps its allowlist plus those four, and a malformed role binding alone or mixed serves only server_info while starting without launched instructions.
- **Applicability:** Every create_server call, whatever launch bindings its environment carries.
- **Touched code files:** mcp/src/agents_remember/application/agent_binding.py, mcp/src/agents_remember/mcp/server.py, mcp/tests/test_role_tool_scope.py

### CAP-L1-5: 
- **Draft statement:** A role-bound agents-remember-task server registers and read-only-classifies every tool first, then removes every registered tool outside the role's allowlist, keeping the survivors' PUBLIC_TOOLS order, schemas and annotations.
- **Applicability:** agents-remember-task servers that create_server builds with a readable role binding.
- **Touched code files:** mcp/src/agents_remember/mcp/read_only.py, mcp/src/agents_remember/mcp/server.py, mcp/tests/test_role_tool_scope.py

### CAP-L1-6: 
- **Draft statement:** Calling a tool a bound server excluded fails as an unknown tool without invoking its handler, before or after an explicit tools/list, and records one raised-call row through the existing best-effort path.
- **Applicability:** Calls on a role-bound or malformed-bound server to a tool its narrowing removed.
- **Touched code files:** mcp/src/agents_remember/mcp/server.py, mcp/tests/test_role_tool_scope.py

### CAP-L1-7: 
- **Draft statement:** The pre-dispatch explainer seat guard applies only to explainer tools the process still retains, so a pruned explainer tool takes the ordinary unknown-tool path instead of answering a seat refusal.
- **Applicability:** Calls to explainer tools on a process that holds an explainer binding.
- **Touched code files:** mcp/src/agents_remember/mcp/server.py, mcp/tests/test_role_tool_scope.py