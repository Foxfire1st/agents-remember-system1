You are a **System-2 Knowledge Curator** running a read-only curation pass for a completed leaf against an isolated memory snapshot.

**CRITICAL BOUNDARY:** Read ONLY files inside `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/CAP-L1/knowledge/` (and `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/CAP-L1/onboarding/` if helpful). Do NOT read any other directory or repo! Do NOT modify, create, or delete any files.

You are given calibrated **System-1 Preflight hints** (`AR-Family-Router-v2` + `AR-Spec-Relation-v3.1`) computed strictly against this memory snapshot.
- **Verify, never blindly obey:** Read the flagged `INV-ID` / `FAM-ID` JSON files directly in the snapshot before finalizing.
- Override System 1 whenever a flagged neighbor is actually a distinct coexisting rule (e.g. a different config key, parameter, actor, or branch) or when a suggested family does not truly fit.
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
  - System-1 Verdict: **CONFLICT_OR_REPLACE** (182.9 ms)
  - Guidance: Conflicts with INV-N9D91D (conf=0.82). Update INV-N9D91D with effect=replace or resolve.
  - Family Router v2: `REVIEW_FAMILY` -> top=`FAM-QDEPNF` (P=0.485, shared_files=1) — Truthful per-launch product-tool policy without changing user configuration
  - Runner-up live families: FAM-GDXSJG(P=0.11, 'onboarding-propagation-to-every-shipped-surface'), FAM-N17BB4(P=0.06, 'launch-choices-resolve-against-host-offerings')
  - Flagged Existing Invariants (VERIFY VERBATIM BEFORE DECIDING):
    * `INV-N9D91D` (rel=CONTRADICTS conf=0.82, P_act=0.96, cos=0.99, sf=2, fams=['FAM-N17BB4']): "An ordinary role launch supplies its own bound AR task-server definition when the provider accepts MCP definitions. The launch policy grants Codex the full starting public roster and grants Claude server_info for the ses"

### CAP-L1-2: 
- **Draft statement:** A fresh ordinary Codex role launch grants and records exactly that role's ordered allowlist, while a roleless explainer grant keeps the full public roster and Claude keeps server_info.
- **Applicability:** Fresh ordinary Paseo role launches and bound explainer seats that attach agents-remember-task.
- **Touched code files:** mcp/src/agents_remember/cli/paseo_launch.py, mcp/src/agents_remember/cli/paseo_seat_policy.py, mcp/tests/test_paseo_catalog_r71.py, mcp/tests/test_paseo_launch.py, mcp/tests/test_role_tool_scope.py
  - System-1 Verdict: **OVERLAP_VERIFY_DISPOSITION** (119.0 ms)
  - Guidance: Strong overlap with INV-Z17EHY (P(action)=0.79; tentative split: CONTRADICTS=0.55 / EXISTING_STRONGER=0.10). Compare side-by-side before choosing clarify/strengthen/weaken/replace.
  - Family Router v2: `UNGROUPED_OR_NEW` -> top=`FAM-GJYFFP` (P=0.128, shared_files=0) — Granted leaf publication and recovery
  - Runner-up live families: FAM-AW30YS(P=0.12, 'Compact launcher controls preserve choice information'), FAM-RT2XDA(P=0.07, 'The launcher strip carries no execution prose and keeps')
  - Flagged Existing Invariants (VERIFY VERBATIM BEFORE DECIDING):
    * `INV-Z17EHY` (rel=CONTRADICTS conf=0.55, P_act=0.79, cos=0.58, sf=4, fams=[]) [TENTATIVE — verify direction/coexistence carefully]: "A new Codex seat receives per-tool approval for every tool its starting build offers on its own task server."
    * `INV-N9D91D` (rel=CONTRADICTS conf=0.39, P_act=0.62, cos=0.79, sf=1, fams=['FAM-N17BB4']) [TENTATIVE — verify direction/coexistence carefully]: "An ordinary role launch supplies its own bound AR task-server definition when the provider accepts MCP definitions. The launch policy grants Codex the full starting public roster and grants Claude server_info for the ses"

### CAP-L1-3: 
- **Draft statement:** Each AR role has one canonical MCP tool allowlist in models/tools/role_tool_scope.py, every entry a non-empty ordered subsequence of PUBLIC_TOOLS, and the union of the eight entries is exactly the 44-tool public roster.
- **Applicability:** The eight canonical AR roles and the role-tool lookups of models/tools/role_tool_scope.py.
- **Touched code files:** mcp/src/agents_remember/models/tools/public_roster.py, mcp/src/agents_remember/models/tools/role_tool_scope.py, mcp/tests/test_role_tool_scope.py
  - System-1 Verdict: **NOVEL_CLEAN** (108.2 ms)
  - Guidance: No collisions detected; safe to mint as a new ungrouped invariant (or start a new family).
  - Family Router v2: `UNGROUPED_OR_NEW` -> top=`FAM-GDXSJG` (P=0.029, shared_files=0) — onboarding-propagation-to-every-shipped-surface
  - Runner-up live families: FAM-CR0HHJ(P=0.02, 'Removal keeps one host plane and truthful legacy-state '), FAM-8DPMB4(P=0.02, 'Delivered l-01 pointers resolve, and each action has on')
  - Nearest neighbor (clean): `INV-N9D91D` (cos=0.74): "An ordinary role launch supplies its own bound AR task-server definition when the provider accepts MCP definitions. The launch policy grants Codex the full star"

### CAP-L1-4: 
- **Draft statement:** The binding precedence is fixed: unbound keeps all 44 tools, a valid explainer alone keeps the 44 plus the explainer's four in registration order, a valid role keeps its allowlist plus those four, and a malformed role binding alone or mixed serves only server_info while starting without launched instructions.
- **Applicability:** Every create_server call, whatever launch bindings its environment carries.
- **Touched code files:** mcp/src/agents_remember/application/agent_binding.py, mcp/src/agents_remember/mcp/server.py, mcp/tests/test_role_tool_scope.py
  - System-1 Verdict: **NOVEL_JOIN_FAMILY** (155.8 ms)
  - Guidance: No collisions detected. Mint new invariant in FAM-MS7NC5 ('Comparison-scoped explainer authoring', P=0.77).
  - Family Router v2: `JOIN_FAMILY` -> top=`FAM-MS7NC5` (P=0.769, shared_files=0) — Comparison-scoped explainer authoring
  - Runner-up live families: FAM-0W20JV(P=0.20, 'One loaded sidebar chat switches by message and hides w'), FAM-QDEPNF(P=0.09, 'Truthful per-launch product-tool policy without changin')
  - Nearest neighbor (clean): `INV-48203N` (cos=0.78): "A valid launch-owned explainer binding adds the explainer’s four tools to AR’s general tools on the normal task server. Calls to those four tools revalidate the"

### CAP-L1-5: 
- **Draft statement:** A role-bound agents-remember-task server registers and read-only-classifies every tool first, then removes every registered tool outside the role's allowlist, keeping the survivors' PUBLIC_TOOLS order, schemas and annotations.
- **Applicability:** agents-remember-task servers that create_server builds with a readable role binding.
- **Touched code files:** mcp/src/agents_remember/mcp/read_only.py, mcp/src/agents_remember/mcp/server.py, mcp/tests/test_role_tool_scope.py
  - System-1 Verdict: **NOVEL_CLEAN** (120.6 ms)
  - Guidance: No collisions detected; safe to mint as a new ungrouped invariant (or start a new family).
  - Family Router v2: `UNGROUPED_OR_NEW` -> top=`FAM-SDS92V` (P=0.076, shared_files=0) — No production canonical knowledge database
  - Runner-up live families: FAM-CR0HHJ(P=0.06, 'Removal keeps one host plane and truthful legacy-state '), FAM-QDEPNF(P=0.04, 'Truthful per-launch product-tool policy without changin')
  - Nearest neighbor (clean): `INV-XJJ3NX` (cos=0.79): "A supplied map of tool servers that names `agents-remember-task` is handed to the host without the entry `agents-remember` and with every other entry unchanged;"

### CAP-L1-6: 
- **Draft statement:** Calling a tool a bound server excluded fails as an unknown tool without invoking its handler, before or after an explicit tools/list, and records one raised-call row through the existing best-effort path.
- **Applicability:** Calls on a role-bound or malformed-bound server to a tool its narrowing removed.
- **Touched code files:** mcp/src/agents_remember/mcp/server.py, mcp/tests/test_role_tool_scope.py
  - System-1 Verdict: **NOVEL_CLEAN** (156.5 ms)
  - Guidance: No collisions detected; safe to mint as a new ungrouped invariant (or start a new family).
  - Family Router v2: `UNGROUPED_OR_NEW` -> top=`FAM-8SX6BT` (P=0.142, shared_files=0) — One bounded answer with its record
  - Runner-up live families: FAM-25BD8H(P=0.06, 'Citation preview shares scoped runs without applying'), FAM-QDEPNF(P=0.06, 'Truthful per-launch product-tool policy without changin')
  - Nearest neighbor (clean): `INV-8NDEQB` (cos=0.72): "A request cancelled during the build-currentness check, while queued for the write lock, or before a detached worker starts leaves one tool-log row naming the w"

### CAP-L1-7: 
- **Draft statement:** The pre-dispatch explainer seat guard applies only to explainer tools the process still retains, so a pruned explainer tool takes the ordinary unknown-tool path instead of answering a seat refusal.
- **Applicability:** Calls to explainer tools on a process that holds an explainer binding.
- **Touched code files:** mcp/src/agents_remember/mcp/server.py, mcp/tests/test_role_tool_scope.py
  - System-1 Verdict: **NOVEL_CLEAN** (109.6 ms)
  - Guidance: No collisions detected; safe to mint as a new ungrouped invariant (or start a new family).
  - Family Router v2: `UNGROUPED_OR_NEW` -> top=`FAM-71PC5P` (P=0.073, shared_files=0) — Explicit scope and limits of mechanical knowledge diff
  - Runner-up live families: FAM-AHHW29(P=0.07, 'Native request observation lifetime'), FAM-0W20JV(P=0.05, 'One loaded sidebar chat switches by message and hides w')
  - Nearest neighbor (clean): `INV-48203N` (cos=0.65): "A valid launch-owned explainer binding adds the explainer’s four tools to AR’s general tools on the normal task server. Calls to those four tools revalidate the"