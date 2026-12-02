You are a **System-2 Knowledge Curator** running a read-only curation pass for a completed leaf against an isolated memory snapshot.

**CRITICAL BOUNDARY:** Read ONLY files inside `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/BUG-L62/knowledge/` (and `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/BUG-L62/onboarding/` if helpful). Do NOT read any other directory or repo! Do NOT modify, create, or delete any files.

You have NO System-1 preflight hints. Inspect the memory snapshot directly under `knowledge/invariants/` and `knowledge/families/` using your read-only file/search tools to find any existing live invariants that each draft updates, duplicates, strengthens, replaces, or conflicts with, and check live (non-retired!) families under `knowledge/families/`.
- Watch for **secondary conflicting or duplicate invariants** too — list any extra conflicting/stale `INV-ID` in `secondary_target_inv_ids`!
- Never assign a retired family (`"status": "retired"`).


### Rules for Your Decisions
For EVERY candidate item (`BUG-L62-1` .. `BUG-L62-6`), decide:
1. `action`:
   - `UPDATE_EXISTING` if the draft modifies, clarifies, strengthens, weakens, or replaces an existing live invariant in `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/BUG-L62/knowledge/invariants/` (set `target_inv_id` to that primary `INV-ID`, `effect` in `clarify`/`strengthen`/`weaken`/`replace`).
   - `SKIP_DUPLICATE` if an existing live invariant already guarantees the exact same rule (set `target_inv_id`, `effect = "none"`).
   - `MINT_NEW` if no existing live invariant owns this guarantee (`target_inv_id = null`, `effect = "introduce"`).
2. `secondary_target_inv_ids`: List any OTHER live `INV-ID`s in the snapshot that ALSO conflict with, are rendered stale by, or duplicate this draft (`[]` if none).
3. `family_action` and `family_id`:
   - `JOIN_EXISTING`: attach to a LIVE (non-retired!) family in `/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1/snapshots/BUG-L62/knowledge/families/` (`family_id = "FAM-XXXXXX"`).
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

## Candidate Drafts (6 items for `BUG-L62`)

### BUG-L62-1: Timeout probes and truthful problem copy for load versus open silence
- **Draft statement:** Post-onLoad readiness timeout or agent-answer timeout sends ping. Only an unanswered open-request ping loads the URL fallback once and states whether it loaded the agent's page or already named it; an unanswered post-load ping or the 45 s cold-load cap settles unavailable without reloading and states whether the frame already named the agent or was kept open for a late answer. A pong preserves or reestablishes readiness; a slow answer remains a named waiting state with explicit Retry and no automatic load.
- **Applicability:** A wanted but unsettled selection whose post-onLoad ready report, 45 s cold-load cap, or open-request answer is overdue, on document and Chats pages.
- **Touched code files:** dashboard/src/cockpit/paseoFrameControl.ts, dashboard/src/cockpit/paseoFrameModel.ts

### BUG-L62-2: Persistent native chat frame and qualified reload and in-reach bounds
- **Draft statement:** Chats keeps one persistent native frame across dashboard view/result changes and supported ready-channel execution steering. It adds no stronger draft/scroll guarantee than native application behavior. Explicit Retry while unavailable (ready Retry resends ar.open without reload), host return, silence after an open-request deadline plus unanswered ping, subsequent unavailable selection after load timeout, and explicit lack of open-agent capability are the qualified new-generation paths; a responsive late answer, a post-onLoad readiness timeout, and the 45 s outer cold-load cap settle without reloading while accepting late ready or pong. When control is unavailable without an explicit plug-in report lacking open-agent, an unconfirmed URL-landed agent is not in reach and keeps the waiting notice with Retry.
- **Applicability:** Normal dashboard view switches, result reads, ready-channel execution changes, and unavailable-control wait/recovery handling on the embedded chat frame.
- **Touched code files:** dashboard/src/cockpit/Cockpit.tsx, dashboard/src/cockpit/PaseoChatFrame.tsx, dashboard/src/cockpit/RoleChats.tsx, dashboard/src/cockpit/paseoFrameControl.ts

### BUG-L62-3: showFrame gates explainer targeting; reveal and Retry recover cleanly
- **Draft statement:** Explainer frame targeting is gated on showFrame (Boolean(selectedRow) || phase === 'live' || phase === 'closed') so hidden phases with no non-explainer row selected never steer PaseoFrameControl, revealing an unshown target re-syncs via ar.open without reload when ready, and paseo-frame-agent-problem provides an explicit Retry button that re-sends ar.open when ready or reloads when unavailable while preserving INV-M71W78, INV-S3NMAZ, and INV-1PVR72.
- **Applicability:** Explainer column frame targeting in Review and Operations, reveal re-sync on PaseoChatFrame activation, and explicit Retry on paseo-frame-agent-problem.
- **Touched code files:** dashboard/src/cockpit/PaseoChatFrame.retry.test.tsx, dashboard/src/cockpit/PaseoChatFrame.tsx, dashboard/src/cockpit/document-chat/DocumentChat.tsx, dashboard/src/cockpit/paseoFrameControl.ts, dashboard/src/cockpit/reviewExplainerColumn.test.tsx, dashboard/src/explainer/ExplainerColumn.test.tsx, dashboard/src/explainer/ExplainerColumn.tsx, dashboard/src/explainer/columnState.ts

### BUG-L62-4: Unconfirmed URL-landed chat waits with Retry while control is unavailable
- **Draft statement:** When control is unavailable without an explicit plug-in report lacking open-agent capability, an unconfirmed URL-landed agent is not treated as in-reach and instead displays a bounded waiting notice with Retry while late ready still opens the chat and restores document-page mode via ar.page.
- **Applicability:** Embedded chat frame wait-state calculation whenever control is unavailable and the wanted agent has not been confirmed as shown.
- **Touched code files:** dashboard/src/cockpit/PaseoChatFrame.tsx, dashboard/src/cockpit/paseoFrameControl.ts, dashboard/src/cockpit/paseoFrameLateAnswer.test.tsx, dashboard/src/cockpit/paseoFrameModel.ts

### BUG-L62-5: Selections during load readiness wait are held for ready without reload
- **Draft statement:** A change of the selection made while a load's ready report is still awaited is held: it goes out by message at ready or pong, and if the post-load ping stays unanswered or the 45 s cold-load cap expires, control settles unavailable without reloading the in-flight frame while late ready or explicit Retry can still recover it.
- **Applicability:** Selection changes during the readiness wait started by a document load.
- **Touched code files:** dashboard/src/cockpit/paseoFrameControl.ts

### BUG-L62-6: Iframe onLoad anchors readiness and 45 s cold cap settles without reload
- **Draft statement:** Embedded chat readiness timing anchors its 10 s post-load window and ping to iframe onLoad events (resetting across bootstrap double-loads), bounds missing onLoad under a 45 s cold-load cap that settles to unavailable without destroying or reloading the in-flight iframe, keeps receiving late ready or pong messages, and clears stale timeout problem notices while re-attempting unshown wanted targets on ready.
- **Applicability:** Embedded chat iframe startup and reload readiness timing across Chats, Operations document chat, and Review explainer frames.
- **Touched code files:** dashboard/src/cockpit/PaseoChatFrame.test.tsx, dashboard/src/cockpit/PaseoChatFrame.tsx, dashboard/src/cockpit/paseoFrameControl.ts, dashboard/src/cockpit/paseoFrameLateAnswer.test.tsx, dashboard/src/cockpit/paseoFrameModel.ts