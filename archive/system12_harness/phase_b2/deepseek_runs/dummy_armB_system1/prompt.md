You are a **System-2 Knowledge Curator** running a read-only curation pass for a completed leaf against an isolated memory snapshot.

**CRITICAL BOUNDARY:** Read ONLY files inside `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b2/snapshots/AR-HEAD/knowledge/` (and `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b2/snapshots/AR-HEAD/onboarding/` if helpful). Do NOT read any other directory or repo! Do NOT modify, create, or delete any files.

You are given calibrated **System-1 Preflight hints** (`AR-Family-Router-v2` + `AR-Spec-Relation-v3.1`) computed strictly against this memory snapshot.
- **Verify, never blindly obey:** Read the flagged `INV-ID` / `FAM-ID` JSON files directly in the snapshot before finalizing.
- Override System 1 whenever a flagged neighbor is actually a distinct coexisting rule (e.g. a different config key, parameter, actor, or branch) or when a suggested family does not truly fit.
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
  - System-1 Verdict: **OVERLAP_VERIFY_DISPOSITION** (140.2 ms)
  - Guidance: Strong overlap with INV-DZB7MC (P(action)=0.98; tentative split: EQUIVALENT=0.55 / DRAFT_STRONGER=0.20). Compare side-by-side before choosing clarify/strengthen/weaken/replace.
  - Family Router v2: `UNGROUPED_OR_NEW` -> top=`FAM-SDS92V` (P=0.090, shared_files=0) — No production canonical knowledge database
  - Runner-up live families: FAM-61DY2V(P=0.06, 'Gated leaf publication'), FAM-3GN42V(P=0.05, 'Source listing and bounded citation verification remain')
  - Flagged Existing Invariants (VERIFY VERBATIM BEFORE DECIDING):
    * `INV-DZB7MC` (rel=EQUIVALENT conf=0.55, P_act=0.98, cos=0.82, sf=0, fams=[]) [TENTATIVE — verify direction/coexistence carefully]: "An exception during staged-tree validation in a dry run discards the private staging index and leaves the worktree’s real index unchanged; the named error propagates after restoring only provably owned prepared ignore-fi"
    * `INV-ZCRMS7` (rel=DRAFT_STRONGER conf=0.37, P_act=0.96, cos=0.80, sf=0, fams=[]) [TENTATIVE — verify direction/coexistence carefully]: "During prepare/stage/validate against a private staging index, a validation exception exits with the real index untouched: staged private content is discarded, owned ignore-file bytes and mode are restored, and the named"

### D2: Integration case budget raised to 4000
- **Draft statement:** The root pyproject.toml declares integration_case_budget = 4000.
- **Applicability:** Root repository test case budgets.
- **Touched code files:** pyproject.toml
  - System-1 Verdict: **CONFLICT_OR_REPLACE** (133.0 ms)
  - Guidance: Conflicts with INV-3NAQA6 (conf=0.81). Update INV-3NAQA6 with effect=replace or resolve.
  - Family Router v2: `JOIN_FAMILY` -> top=`FAM-QH2SJV` (P=0.958, shared_files=1) — The current selected-case rails and their screens agree
  - Runner-up live families: FAM-WDBEQS(P=0.08, 'Bare and file-list Pyrefly runs keep excludes disjoint '), FAM-EHW6V4(P=0.01, 'Eligible cards under dot directories stay visible')
  - Flagged Existing Invariants (VERIFY VERBATIM BEFORE DECIDING):
    * `INV-3NAQA6` (rel=CONTRADICTS conf=0.81, P_act=0.97, cos=0.96, sf=1, fams=['FAM-QH2SJV']): "The root pyproject.toml declares integration_case_budget = 2000."
    * `INV-PDCN3H` (rel=CONTRADICTS conf=0.72, P_act=0.91, cos=0.72, sf=1, fams=[]): "The operative file-size limit is the detector's constant, not the declaration, and a historical record is never scrubbed to satisfy a check. `pyproject.toml` arms the step (`file_size_armed = true`) without stating the l"

### D3: New E2E case budget declared
- **Draft statement:** The root pyproject.toml declares e2e_case_budget = 350.
- **Applicability:** Root repository test case budgets.
- **Touched code files:** pyproject.toml
  - System-1 Verdict: **CONFLICT_OR_REPLACE** (117.4 ms)
  - Guidance: Conflicts with INV-PDCN3H (conf=0.73). Update INV-PDCN3H with effect=replace or resolve.
  - Family Router v2: `JOIN_FAMILY` -> top=`FAM-QH2SJV` (P=0.786, shared_files=1) — The current selected-case rails and their screens agree
  - Runner-up live families: FAM-WDBEQS(P=0.06, 'Bare and file-list Pyrefly runs keep excludes disjoint '), FAM-K65H24(P=0.03, 'Settings-owned review budget and truthful accounting')
  - Flagged Existing Invariants (VERIFY VERBATIM BEFORE DECIDING):
    * `INV-PDCN3H` (rel=CONTRADICTS conf=0.73, P_act=0.91, cos=0.73, sf=1, fams=[]): "The operative file-size limit is the detector's constant, not the declaration, and a historical record is never scrubbed to satisfy a check. `pyproject.toml` arms the step (`file_size_armed = true`) without stating the l"

### D4: Retirement readiness also blocks on unarchived explainer workspace
- **Draft statement:** Retirement readiness refuses open work of the master's leaves, unfinished or unreadable operations of the master's own enclosure, and any unarchived explainer workspace under that master, while older-layout reports remain facts with status and phase.
- **Applicability:** Master retirement readiness checks.
- **Touched code files:** none
  - System-1 Verdict: **STRENGTHEN_EXISTING** (122.6 ms)
  - Guidance: Draft strengthens INV-8MKBTB (conf=0.74). Update INV-8MKBTB with effect=strengthen.
  - Family Router v2: `UNGROUPED_OR_NEW` -> top=`FAM-HBNM5A` (P=0.294, shared_files=0) — A master retirement is one recoverable operation
  - Runner-up live families: FAM-SDS92V(P=0.10, 'No production canonical knowledge database'), FAM-E5BHSB(P=0.06, 'Abandoned-row truth at master completion')
  - Flagged Existing Invariants (VERIFY VERBATIM BEFORE DECIDING):
    * `INV-8MKBTB` (rel=DRAFT_STRONGER conf=0.74, P_act=0.97, cos=0.96, sf=0, fams=[]): "Retirement readiness refuses open work of the master leaves and unfinished or unreadable operations of the master own enclosure, while older-layout reports remain facts with status and phase."
    * `INV-YQY9PX` (rel=CONTRADICTS conf=0.76, P_act=0.96, cos=0.83, sf=0, fams=[]): "The readiness of a retirement refuses only for open work of the master, which is a leaf worktree directory that exists, a leaf branch with commits its landing line does not reach, and an operation record that is unfinish"
    * `INV-GYCF1R` (rel=DRAFT_STRONGER conf=0.40, P_act=0.82, cos=0.93, sf=0, fams=[]) [TENTATIVE — verify direction/coexistence carefully]: "Retirement readiness refuses open work of the master's leaves, and an unfinished or unreadable operation of the master's own enclosure, and an operation report that an older layout kept elsewhere is a fact with its statu"

### D5: Optional memoryRoot and compact=true defaults on knowledge_read
- **Draft statement:** knowledge_read accepts an omitted memoryRoot whenever repo_id or contractPath is supplied, resolving the configured or contract-paired memory root server-side while keeping explicit memoryRoot as an override, and defaults compact=true on impact and dependent views.
- **Applicability:** MCP knowledge_read tool defaults and root resolution.
- **Touched code files:** mcp/src/agents_remember/mcp/tools/knowledge.py, mcp/src/agents_remember/application/knowledge_impact.py
  - System-1 Verdict: **NOVEL_JOIN_FAMILY** (163.0 ms)
  - Guidance: No collisions detected. Mint new invariant in FAM-C20KNR ('Single-open, pre-filtered, per-call-cached dependent and impact reads', P=0.98).
  - Family Router v2: `JOIN_FAMILY` -> top=`FAM-C20KNR` (P=0.981, shared_files=2) — Single-open, pre-filtered, per-call-cached dependent and impact reads
  - Runner-up live families: FAM-TBXG7G(P=0.96, 'Automatic code-tree pairing and working-tree propagatio'), FAM-ZPQR9K(P=0.93, 'Bounded drafting and verification queries on knowledge_')
  - Nearest neighbor (clean): `INV-4NNXH1` (cos=0.83): "knowledge_read automatically pairs memoryRoot to its code repository on every fresh and continuation page using explicit-argument, leaf-enclosure, configured-re"

### D6: HTTP Range support on canvas page_asset for video scrubbing
- **Draft statement:** The canvas page_asset route advertises Accept-Ranges: bytes and serves HTTP 206 Partial Content or 416 Range Not Satisfiable using serving.media.parse_range while preserving every security header from canvas.policy.asset_headers.
- **Applicability:** Canvas explainer page asset serving for video/media seeking.
- **Touched code files:** mcp/src/agents_remember/serving/canvas.py, mcp/src/agents_remember/serving/media.py
  - System-1 Verdict: **NOVEL_CLEAN** (137.7 ms)
  - Guidance: No collisions detected; safe to mint as a new ungrouped invariant (or start a new family).
  - Family Router v2: `UNGROUPED_OR_NEW` -> top=`FAM-N17BB4` (P=0.007, shared_files=0) — launch-choices-resolve-against-host-offerings
  - Runner-up live families: FAM-CAG581(P=0.01, 'Truthful paced dashboard background work'), FAM-DB8S4B(P=0.01, 'Attributable developer Send and recoverable picked payl')
  - Nearest neighbor (clean): `INV-P7EFQT` (cos=0.67): "Media reads use confined paths and fixed types, validate server-resolved change-set sides before Git access, enforce the named byte bound, answer byte ranges, a"