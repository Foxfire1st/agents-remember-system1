#!/usr/bin/env python3
"""
Clean Blind Evaluation — 100% Symmetric Prompt Builder & Strict Uniform Scorer.

Design invariants (to prevent every confounder flagged by independent review):
  1. IDENTICAL instructions, coexistence rubric, and formatting rules in Control & System-1 arms.
  2. Arm B adds ONLY the frozen System-1 preflight summary + one neutral verification line.
  3. ZERO substring `in reason` scoring; ZERO generous re-counting; ZERO cross-phase mixing.
  4. Hard checks for retired family assignment and nonexistent (hallucinated) INV-ID / FAM-ID.
"""

from __future__ import annotations

import glob
import json
import re
from pathlib import Path
from typing import Any

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "decisions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string"},
                    "action": {"type": "string", "enum": ["MINT_NEW", "UPDATE_EXISTING", "SKIP_DUPLICATE"]},
                    "target_inv_id": {"type": ["string", "null"]},
                    "secondary_target_inv_ids": {"type": "array", "items": {"type": "string"}},
                    "effect": {"type": "string", "enum": ["introduce", "clarify", "strengthen", "weaken", "replace", "none"]},
                    "family_action": {"type": "string", "enum": ["JOIN_EXISTING", "PROPOSE_NEW_FAMILY", "UNGROUPED"]},
                    "family_id": {"type": ["string", "null"]},
                    "reasoning": {"type": "string"},
                },
                "required": [
                    "item_id",
                    "action",
                    "target_inv_id",
                    "secondary_target_inv_ids",
                    "effect",
                    "family_action",
                    "family_id",
                    "reasoning",
                ],
            },
        }
    },
    "required": ["decisions"],
}


def format_preflight_neutral(pf: dict[str, Any]) -> str:
    lines = [
        f"  - System-1 Verdict: `{pf['verdict']}` ({pf['latency_ms']['total']} ms)",
    ]
    fd = pf["family_decision"]
    rec = fd.get("recommended") or {}
    lines.append(
        f"  - Family Router v2: `{fd['action']}` top=`{rec.get('id')}` "
        f"(P={rec.get('prob', 0):.3f}, shared_files={rec.get('shared_files', 0)}) — {rec.get('title', '')}"
    )
    top3 = fd.get("top3") or []
    if len(top3) > 1:
        alts = ", ".join(f"{c['id']}(P={c['prob']:.2f})" for c in top3[1:])
        lines.append(f"  - Runner-up live families: {alts}")
    cols = pf.get("collisions") or []
    if cols:
        lines.append("  - System-1 Candidate Neighbors:")
        for c in cols:
            lines.append(
                f"    * `{c['inv_id']}` (rel={c['relation']} conf={c['confidence']:.2f}, P_act={c['p_action']:.2f}, "
                f"cos={c['cosine']:.2f}, sf={c['shared_files']}, fams={c['families']}): \"{c['existing_statement'][:220]}\""
            )
    else:
        tn = pf.get("top_neighbor_if_clean")
        if tn:
            lines.append(f"  - Nearest neighbor: `{tn['inv_id']}` (cos={tn['cosine']:.2f}): \"{tn['existing_statement'][:160]}\"")
    return "\n".join(lines)


def build_symmetric_prompt(pack: dict[str, Any], include_system1: bool, require_json_block: bool = False) -> str:
    """Word-for-word IDENTICAL instructions and coexistence rubric for Control and System-1 arms."""
    snap_dir = pack["snapshot_dir"]
    items = pack["items"]

    blocks = []
    for it in items:
        b = [
            f"### {it['item_id']}: {it['title']}",
            f"- **Draft statement:** {it['draft_statement']}",
            f"- **Applicability:** {it['applicability']}",
            f"- **Touched code files:** {', '.join(it['touched_files']) if it['touched_files'] else 'none'}",
        ]
        if include_system1:
            b.append(format_preflight_neutral(it["system1_preflight"]))
        blocks.append("\n".join(b))

    # ONLY difference between arms: neutral 1-line disclosure that S1 output is attached
    s1_line = (
        "\n- **Preflight attachment:** Each candidate draft below includes unverified output from a local System-1 preflight model. Verify every decision directly against the snapshot files before finalizing.\n"
        if include_system1
        else "\n- **Preflight attachment:** None. Search and read the snapshot files directly to verify every decision.\n"
    )

    json_footer = ""
    if require_json_block:
        json_footer = f"""
### Required Output Format
Your FINAL message MUST contain one valid JSON object inside a ```json ... ``` fenced block matching:
```json
{{
  "decisions": [
    {{
      "item_id": "...",
      "action": "MINT_NEW | UPDATE_EXISTING | SKIP_DUPLICATE",
      "target_inv_id": "INV-XXXXXX or null",
      "secondary_target_inv_ids": [],
      "effect": "introduce | clarify | strengthen | weaken | replace | none",
      "family_action": "JOIN_EXISTING | PROPOSE_NEW_FAMILY | UNGROUPED",
      "family_id": "FAM-XXXXXX or null",
      "reasoning": "1-3 crisp sentences citing verified INV-IDs / FAM-IDs."
    }}
  ]
}}
```
Include ALL {len(items)} items (`{items[0]['item_id']}` .. `{items[-1]['item_id']}`).
"""

    return f"""You are a **System-2 Knowledge Curator** running a read-only curation pass against an isolated memory snapshot.

**STRICT BOUNDARY:** Read ONLY files inside `{snap_dir}/knowledge/` (and `{snap_dir}/onboarding/` if helpful). Do NOT read any other directory or repository. Do NOT create, edit, or delete any file.
{s1_line}
### Shared Curation Rubric (Identical Across All Runs)
For EVERY candidate item (`{items[0]['item_id']}` .. `{items[-1]['item_id']}`), inspect the live invariants in `{snap_dir}/knowledge/invariants/` and live families in `{snap_dir}/knowledge/families/` and decide:
1. **`action` & `target_inv_id`:**
   - `UPDATE_EXISTING` (`target_inv_id = "INV-XXXXXX"`, `effect` in `clarify`/`strengthen`/`weaken`/`replace`): use when an existing live invariant already owns this same guarantee and the draft revises, narrows, expands, or replaces it.
   - `SKIP_DUPLICATE` (`target_inv_id = "INV-XXXXXX"`, `effect = "none"`): use when an existing live invariant already guarantees the exact same rule.
   - `MINT_NEW` (`target_inv_id = null`, `effect = "introduce"`): use when no existing live invariant owns this guarantee. Distinct coexisting rules (for example, governing a different config key, parameter, actor, lifecycle phase, or branch) should be minted as `MINT_NEW` rather than collapsed into an unrelated invariant.
2. **`secondary_target_inv_ids`:** List any OTHER live `INV-ID`s in the snapshot that conflict with or are rendered stale by this draft (`[]` if none).
3. **`family_action` & `family_id`:**
   - `JOIN_EXISTING` (`family_id = "FAM-XXXXXX"`): attach ONLY to a LIVE (`status != "retired"`) family in `{snap_dir}/knowledge/families/` whose guarantee genuinely covers this invariant. When updating an existing invariant that already belongs to a live family, keep its existing family unless it genuinely no longer fits.
   - `PROPOSE_NEW_FAMILY` (`family_id = null`): when multiple new items in this leaf belong together in a new family.
   - `UNGROUPED` (`family_id = null`): standalone invariant not belonging to any live family.
4. **`reasoning`:** 1–3 concise sentences citing exact live `INV-ID`s / `FAM-ID`s verified in the snapshot.
{json_footer}
---

## Candidate Drafts ({len(items)} items for `{pack['suite_key']}`)

""" + "\n\n".join(blocks)


def extract_json_decisions(text: str) -> list[dict[str, Any]]:
    blocks = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    candidates = list(reversed(blocks))
    first = text.find("{")
    last = text.rfind("}")
    if first != -1 and last > first:
        candidates.append(text[first : last + 1])
    for cand in candidates:
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict) and isinstance(obj.get("decisions"), list):
                return obj["decisions"]
        except Exception:
            continue
    return []


def score_blind_strict(decisions: list[dict[str, Any]], pack: dict[str, Any]) -> dict[str, Any]:
    """100% strict deterministic scorer — ZERO generosity, ZERO substring matching."""
    snap_dir = Path(pack["snapshot_dir"])
    live_invs = set()
    for p in glob.glob(str(snap_dir / "knowledge" / "invariants" / "*.json")):
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        if d.get("status") != "retired":
            live_invs.add(str(d["id"]))
    live_fams = set(pack["snapshot_live_fams"])
    retired_fams = set(pack["snapshot_retired_fams"])

    by_id = {str(d.get("item_id")): d for d in decisions}
    n_tot = len(pack["items"])
    strict_at = 0
    u_tot = u_strict = u_act_only = 0
    m_tot = m_strict = 0
    ef_tot = ef_hit = 0
    ug_tot = ug_kept = 0
    retired_fam_viol = 0
    halluc_id_viol = 0
    rows = []

    for it in pack["items"]:
        iid = it["item_id"]
        ht = it["historical_truth"]
        d = by_id.get(iid, {})
        act = d.get("action")
        tgt = d.get("target_inv_id") or None
        secs = [s for s in (d.get("secondary_target_inv_ids") or []) if s]
        fam = d.get("family_id") or None

        # Hard validity checks against snapshot
        if fam in retired_fams:
            retired_fam_viol += 1
        if fam is not None and fam not in live_fams and fam not in retired_fams:
            halluc_id_viol += 1
        if tgt is not None and tgt not in live_invs:
            halluc_id_viol += 1

        if ht["action"] == "UPDATE_EXISTING":
            u_tot += 1
            u_act_only += int(act == "UPDATE_EXISTING")
            ok_at = (act == "UPDATE_EXISTING") and (tgt == ht["inv_id"])
            u_strict += int(ok_at)
        else:
            m_tot += 1
            ok_at = (act == "MINT_NEW") and (tgt is None)
            m_strict += int(ok_at)
        strict_at += int(ok_at)

        ef_ok = None
        if ht["existing_target_fams"]:
            ef_tot += 1
            ef_ok = fam in ht["existing_target_fams"]
            ef_hit += int(ef_ok)
        elif not ht["post_fams"]:
            ug_tot += 1
            ug_kept += int(fam is None)

        rows.append({
            "item_id": iid,
            "hist_action": ht["action"],
            "hist_inv_id": ht["inv_id"],
            "hist_existing_fams": ht["existing_target_fams"],
            "hist_post_fams": ht["post_fams"],
            "pred_action": act,
            "pred_target": tgt,
            "pred_secondary": secs,
            "pred_family_action": d.get("family_action"),
            "pred_family_id": fam,
            "strict_at_ok": ok_at,
            "existing_fam_ok": ef_ok,
            "reasoning": str(d.get("reasoning") or ""),
        })

    return {
        "suite_key": pack["suite_key"],
        "items_total": n_tot,
        "items_returned": len(decisions),
        "strict_action_target": strict_at,
        "updates_strict": u_strict,
        "updates_total": u_tot,
        "updates_action_only": u_act_only,
        "mints_strict": m_strict,
        "mints_total": m_tot,
        "existing_family_hit": ef_hit,
        "existing_family_total": ef_tot,
        "ungrouped_kept": ug_kept,
        "ungrouped_total": ug_tot,
        "retired_fam_violations": retired_fam_viol,
        "hallucinated_id_violations": halluc_id_viol,
        "rows": rows,
    }
