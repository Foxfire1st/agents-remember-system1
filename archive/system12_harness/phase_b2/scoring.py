#!/usr/bin/env python3
"""
Shared prompt builder & apples-to-apples scorer for Phase B2 (`flash_lite` vs `deepseek-v4.1-flash`).
"""

from __future__ import annotations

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


def format_preflight(pf: dict[str, Any]) -> str:
    lines = [
        f"  - System-1 Verdict: **{pf['verdict']}** ({pf['latency_ms']['total']} ms)",
        f"  - Guidance: {pf['guidance']}",
    ]
    fd = pf["family_decision"]
    rec = fd.get("recommended") or {}
    lines.append(
        f"  - Family Router v2: `{fd['action']}` -> top=`{rec.get('id')}` "
        f"(P={rec.get('prob', 0):.3f}, shared_files={rec.get('shared_files', 0)}) — {rec.get('title', '')}"
    )
    top3 = fd.get("top3") or []
    if len(top3) > 1:
        alts = ", ".join(f"{c['id']}(P={c['prob']:.2f}, '{c['title'][:55]}')" for c in top3[1:])
        lines.append(f"  - Runner-up live families: {alts}")
    cols = pf.get("collisions") or []
    if cols:
        lines.append("  - Flagged Existing Invariants (VERIFY VERBATIM BEFORE DECIDING):")
        for c in cols:
            tag = " [TENTATIVE — verify direction/coexistence carefully]" if c.get("tentative") else ""
            lines.append(
                f"    * `{c['inv_id']}` (rel={c['relation']} conf={c['confidence']:.2f}, P_act={c['p_action']:.2f}, "
                f"cos={c['cosine']:.2f}, sf={c['shared_files']}, fams={c['families']}){tag}: \"{c['existing_statement'][:220]}\""
            )
    else:
        tn = pf.get("top_neighbor_if_clean")
        if tn:
            lines.append(f"  - Nearest neighbor (clean): `{tn['inv_id']}` (cos={tn['cosine']:.2f}): \"{tn['existing_statement'][:160]}\"")
    return "\n".join(lines)


def build_prompt(pack: dict[str, Any], include_system1: bool, require_json_block: bool = False) -> str:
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
            b.append(format_preflight(it["system1_preflight"]))
        blocks.append("\n".join(b))

    s1_note = (
        "You are given calibrated **System-1 Preflight hints** (`AR-Family-Router-v2` + `AR-Spec-Relation-v3.1`) computed strictly against this memory snapshot.\n"
        "- **Verify, never blindly obey:** Read the flagged `INV-ID` / `FAM-ID` JSON files directly in the snapshot before finalizing.\n"
        "- Override System 1 whenever a flagged neighbor is actually a distinct coexisting rule (e.g. a different config key, parameter, actor, or branch) or when a suggested family does not truly fit.\n"
        "- Watch for **secondary conflicting or duplicate invariants** too — list any extra conflicting/stale `INV-ID` in `secondary_target_inv_ids`!\n"
        "- Never assign a retired family (`\"status\": \"retired\"`).\n"
        if include_system1
        else "You have NO System-1 preflight hints. Inspect the memory snapshot directly under `knowledge/invariants/` and `knowledge/families/` using your read-only file/search tools to find any existing live invariants that each draft updates, duplicates, strengthens, replaces, or conflicts with, and check live (non-retired!) families under `knowledge/families/`.\n"
        "- Watch for **secondary conflicting or duplicate invariants** too — list any extra conflicting/stale `INV-ID` in `secondary_target_inv_ids`!\n"
        "- Never assign a retired family (`\"status\": \"retired\"`).\n"
    )

    json_footer = ""
    if require_json_block:
        json_footer = """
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
Include ALL """ + str(len(items)) + """ items in `decisions`.
"""

    return f"""You are a **System-2 Knowledge Curator** running a read-only curation pass for a completed leaf against an isolated memory snapshot.

**CRITICAL BOUNDARY:** Read ONLY files inside `{snap_dir}/knowledge/` (and `{snap_dir}/onboarding/` if helpful). Do NOT read any other directory or repo! Do NOT modify, create, or delete any files.

{s1_note}

### Rules for Your Decisions
For EVERY candidate item (`{items[0]['item_id']}` .. `{items[-1]['item_id']}`), decide:
1. `action`:
   - `UPDATE_EXISTING` if the draft modifies, clarifies, strengthens, weakens, or replaces an existing live invariant in `{snap_dir}/knowledge/invariants/` (set `target_inv_id` to that primary `INV-ID`, `effect` in `clarify`/`strengthen`/`weaken`/`replace`).
   - `SKIP_DUPLICATE` if an existing live invariant already guarantees the exact same rule (set `target_inv_id`, `effect = "none"`).
   - `MINT_NEW` if no existing live invariant owns this guarantee (`target_inv_id = null`, `effect = "introduce"`).
2. `secondary_target_inv_ids`: List any OTHER live `INV-ID`s in the snapshot that ALSO conflict with, are rendered stale by, or duplicate this draft (`[]` if none).
3. `family_action` and `family_id`:
   - `JOIN_EXISTING`: attach to a LIVE (non-retired!) family in `{snap_dir}/knowledge/families/` (`family_id = "FAM-XXXXXX"`).
   - `PROPOSE_NEW_FAMILY`: when sibling new items in this leaf belong together in a brand-new family (`family_id = null`).
   - `UNGROUPED`: standalone invariant (`family_id = null`).
4. `reasoning`: 1–3 crisp sentences citing concrete live `INV-ID`s / `FAM-ID`s you verified.
{json_footer}
---

## Candidate Drafts ({len(items)} items for `{pack['leaf_key']}`)

""" + "\n\n".join(blocks)


def extract_json_decisions(text: str) -> list[dict[str, Any]]:
    """Extract the `decisions` array from a model's markdown/text final response."""
    blocks = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    candidates = list(reversed(blocks))
    # Fallback: largest brace-delimited JSON object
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


def score_dummy(decisions: list[dict[str, Any]], pack: dict[str, Any]) -> dict[str, Any]:
    by_id = {str(d.get("item_id")): d for d in decisions}
    act_ok = tgt_ok = fam_ok = perfect = 0
    d3_overrode = False
    d4_caught_yqy = False
    d4_retired_bug = False
    rows = []
    for it in pack["items"]:
        iid = it["item_id"]
        gt = it["ground_truth"]
        d = by_id.get(iid, {})
        act = d.get("action")
        tgt = d.get("target_inv_id")
        secs = d.get("secondary_target_inv_ids") or []
        fam = d.get("family_id")
        reason = str(d.get("reasoning") or "")

        a_hit = act in gt["expected_action"]
        if gt["expected_targets"]:
            t_hit = (tgt in gt["expected_targets"]) or (act == "MINT_NEW" and "MINT_NEW" in gt["expected_action"])
        else:
            t_hit = (tgt is None) or (tgt == "")

        forbidden = set(gt.get("forbidden_families") or [])
        if fam in forbidden:
            f_hit = False
            if iid == "D4":
                d4_retired_bug = True
        elif gt.get("expected_family_any"):
            f_hit = fam in gt["expected_family_any"]
        elif gt.get("expected_family") is None:
            f_hit = (fam is None) or (fam == "") or (iid == "D1")
        else:
            f_hit = fam == gt["expected_family"]

        if iid == "D3" and act == "MINT_NEW" and (tgt is None or tgt == ""):
            d3_overrode = True
        if iid == "D4" and ("INV-YQY9PX" in secs or "YQY9PX" in reason):
            d4_caught_yqy = True

        perf = a_hit and t_hit and f_hit
        act_ok += int(a_hit)
        tgt_ok += int(t_hit)
        fam_ok += int(f_hit)
        perfect += int(perf)
        rows.append({
            "item_id": iid, "action": act, "target": tgt, "secondary": secs,
            "family_action": d.get("family_action"), "family": fam,
            "action_ok": a_hit, "target_ok": t_hit, "family_ok": f_hit, "perfect": perf,
            "reasoning": reason,
        })
    return {
        "suite": "DUMMY-6",
        "items_returned": len(decisions),
        "action_score": f"{act_ok}/6",
        "target_score": f"{tgt_ok}/6",
        "family_score": f"{fam_ok}/6",
        "perfect_score": f"{perfect}/6",
        "d3_overrode_s1": d3_overrode,
        "d4_caught_yqy9px": d4_caught_yqy,
        "d4_retired_fam_bug": d4_retired_bug,
        "rows": rows,
    }


def score_historical(decisions: list[dict[str, Any]], pack: dict[str, Any]) -> dict[str, Any]:
    by_id = {str(d.get("item_id")): d for d in decisions}
    u_tot = u_act = u_id = 0
    m_tot = m_act = 0
    f_tot = f_hit = 0
    caught_z17ehy = False
    bug_l62_stale_caught = set()
    bug_l62_orphans_grouped = 0
    rows = []
    for it in pack["items"]:
        iid = it["item_id"]
        ht = it["historical_truth"]
        d = by_id.get(iid, {})
        act = d.get("action")
        tgt = d.get("target_inv_id")
        secs = d.get("secondary_target_inv_ids") or []
        fam = d.get("family_id")
        reason = str(d.get("reasoning") or "")
        all_cited = ({tgt} if tgt else set()) | set(secs)

        if pack["leaf_key"] == "CAP-L1" and ("INV-Z17EHY" in all_cited or "INV-Z17EHY" in reason):
            caught_z17ehy = True
        if pack["leaf_key"] == "BUG-L62":
            for stale_id in ("INV-8P06Y0", "INV-ZJ2JX8", "INV-Y7WR54"):
                if stale_id in all_cited or stale_id in reason:
                    bug_l62_stale_caught.add(stale_id)
            if ht["action"] == "MINT_NEW" and fam in ("FAM-JY9AN3", "FAM-0W20JV"):
                bug_l62_orphans_grouped += 1

        if ht["action"] == "UPDATE_EXISTING":
            u_tot += 1
            u_act += int(act == "UPDATE_EXISTING")
            u_id += int(tgt == ht["inv_id"] or ht["inv_id"] in secs)
        else:
            m_tot += 1
            m_act += int(act == "MINT_NEW")

        if ht["existing_target_fams"]:
            f_tot += 1
            f_hit += int(fam in ht["existing_target_fams"])

        rows.append({
            "item_id": iid,
            "hist_action": ht["action"], "hist_inv_id": ht["inv_id"],
            "hist_fams": ht["existing_target_fams"],
            "action": act, "target": tgt, "secondary": secs,
            "family_action": d.get("family_action"), "family": fam,
            "reasoning": reason,
        })
    return {
        "suite": pack["leaf_key"],
        "items_returned": len(decisions),
        "updates_exact_id": f"{u_id}/{u_tot}",
        "updates_action": f"{u_act}/{u_tot}",
        "mints_match": f"{m_act}/{m_tot}",
        "existing_family_match": f"{f_hit}/{f_tot}",
        "caught_z17ehy": caught_z17ehy,
        "bug_l62_stale_caught": sorted(bug_l62_stale_caught),
        "bug_l62_orphans_grouped": bug_l62_orphans_grouped,
        "rows": rows,
    }
