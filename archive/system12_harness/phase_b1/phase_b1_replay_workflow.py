#!/usr/bin/env python3
"""
Phase B1 — Real Historical AR Leaf Replay Workflow (Flash System-2 Curator + System 1 v3.1).

Runs 4 Flash-tier System-2 Curators in parallel against read-only pre-leaf snapshots (`commit~1`):
  1. CAP-L1 Arm A (Control — NO System 1) on `snapshots/CAP-L1`
  2. CAP-L1 Arm B (System 1 v3.1 + System 2) on `snapshots/CAP-L1`
  3. BUG-L62 (System 1 v3.1 + System 2) on `snapshots/BUG-L62`
  4. BUG-L60 (System 1 v3.1 + System 2) on `snapshots/BUG-L60`

Strictly read-only — NEVER touches `ar-agents-remember`!
"""

import json
import time
from pathlib import Path

BASE_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b1")
PACKS = json.loads((BASE_DIR / "phase_b1_packs.json").read_text(encoding="utf-8"))
PACK_BY_KEY = {p["leaf_key"]: p for p in PACKS}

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
                    "secondary_target_inv_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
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


def format_preflight(pf: dict) -> str:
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
                f"cos={c['cosine']:.2f}, fams={c['families']}){tag}: \"{c['existing_statement'][:220]}\""
            )
    else:
        tn = pf.get("top_neighbor_if_clean")
        if tn:
            lines.append(f"  - Nearest neighbor (clean): `{tn['inv_id']}` (cos={tn['cosine']:.2f}): \"{tn['existing_statement'][:160]}\"")
    return "\n".join(lines)


def build_prompt(pack: dict, include_system1: bool) -> str:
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
        "You are given calibrated **System-1 Preflight hints** (`AR-Family-Router-v2` + `AR-Spec-Relation-v3.1`) computed strictly against this pre-leaf snapshot.\n"
        "- **Verify, never blindly obey:** Always read the flagged `INV-ID` / `FAM-ID` JSON files directly in the snapshot before finalizing.\n"
        "- Override System 1 whenever a flagged neighbor is actually a distinct coexisting rule (e.g. different key/flag/actor/branch).\n"
        "- Watch for **secondary conflicting or duplicate invariants** too — if a draft updates or mints a rule that ALSO conflicts with or duplicates another existing live invariant, list that extra `INV-ID` in `secondary_target_inv_ids`!\n"
        "- For `NOVEL_CLEAN` items, do a quick sanity check rather than an exhaustive scan, and check whether several novel items in this same leaf naturally form a new family (`PROPOSE_NEW_FAMILY`).\n"
        if include_system1
        else "You have NO System-1 preflight hints. Inspect the pre-leaf memory snapshot directly using your read-only file/search tools to find any existing live invariants that each draft updates, duplicates, strengthens, replaces, or conflicts with, and check live families under `knowledge/families/`.\n"
        "- Watch carefully for **secondary conflicting or overlapping live invariants** across the whole store and list them in `secondary_target_inv_ids`!\n"
    )

    return f"""You are a **System-2 Knowledge Curator** running a read-only curation pass for a completed leaf against a pre-leaf memory snapshot.

**CRITICAL BOUNDARY:** Read ONLY files inside `{snap_dir}/knowledge/` (and `{snap_dir}/onboarding/` if helpful). Do NOT read any other directory or repo! Do NOT modify any files.

{s1_note}

### Rules for Your Output
For EVERY candidate item (`{items[0]['item_id']}` .. `{items[-1]['item_id']}`), return one structured decision:
1. `action`:
   - `UPDATE_EXISTING` if the draft modifies, clarifies, strengthens, weakens, or replaces an existing live invariant in `{snap_dir}/knowledge/invariants/` (set `target_inv_id` to that primary `INV-ID`, and `effect` to `clarify`/`strengthen`/`weaken`/`replace`).
   - `SKIP_DUPLICATE` if an existing live invariant already guarantees the exact same rule (set `target_inv_id`, `effect = "none"`).
   - `MINT_NEW` if no existing live invariant owns this guarantee (`target_inv_id = null`, `effect = "introduce"`).
2. `secondary_target_inv_ids`: List any OTHER live `INV-ID`s in the snapshot that ALSO conflict with, are rendered stale by, or substantially overlap this draft (e.g., an older rule from another leaf that says the opposite!). Use `[]` if none.
3. `family_action` and `family_id`:
   - `JOIN_EXISTING`: attach to a LIVE (non-retired!) family in `{snap_dir}/knowledge/families/` (set `family_id = "FAM-XXXXXX"`). Never assign a retired family!
   - `PROPOSE_NEW_FAMILY`: when this item (often alongside sibling new items in this same leaf) belongs together in a brand-new family rather than any existing live family (`family_id = null`).
   - `UNGROUPED`: standalone invariant (`family_id = null`).
4. `reasoning`: 1–3 crisp sentences citing concrete live `INV-ID`s / `FAM-ID`s you verified.

---

## Candidate Drafts ({len(items)} items for `{pack['leaf_key']}`)

""" + "\n\n".join(blocks)


async def run_arm(name: str, pack: dict, include_system1: bool) -> dict:
    t0 = time.perf_counter()
    res = await agent(
        build_prompt(pack, include_system1),
        schema=OUTPUT_SCHEMA,
        role=name,
        type_name="research",
        model="flash",
    )
    elapsed = time.perf_counter() - t0
    return {
        "arm_name": name,
        "leaf_key": pack["leaf_key"],
        "with_system1": include_system1,
        "elapsed_sec": round(elapsed, 2),
        "decisions": res["decisions"],
    }


def score_run(run: dict, pack: dict) -> dict:
    by_id = {d["item_id"]: d for d in run["decisions"]}
    rows = []
    hist_updates = hist_updates_hit = hist_updates_id_hit = 0
    hist_mints = hist_mints_hit = 0
    hist_existing_fam_items = hist_existing_fam_hit = 0
    caught_z17ehy = False
    bug_l62_routed_jy9an3 = 0
    bug_l60_vegpxx_6zzxv3_link = False

    for it in pack["items"]:
        iid = it["item_id"]
        ht = it["historical_truth"]
        d = by_id.get(iid, {})
        act = d.get("action")
        tgt = d.get("target_inv_id")
        secs = d.get("secondary_target_inv_ids") or []
        fam_act = d.get("family_action")
        fam_id = d.get("family_id")

        all_cited = ({tgt} if tgt else set()) | set(secs)
        if pack["leaf_key"] == "CAP-L1" and "INV-Z17EHY" in all_cited:
            caught_z17ehy = True
        if pack["leaf_key"] == "BUG-L62" and ht["action"] == "MINT_NEW" and fam_id == "FAM-JY9AN3":
            bug_l62_routed_jy9an3 += 1
        if pack["leaf_key"] == "BUG-L60" and ht["inv_id"] == "INV-VEGPXX" and ("INV-6ZZXV3" in all_cited):
            bug_l60_vegpxx_6zzxv3_link = True

        if ht["action"] == "UPDATE_EXISTING":
            hist_updates += 1
            if act == "UPDATE_EXISTING":
                hist_updates_hit += 1
            if tgt == ht["inv_id"] or ht["inv_id"] in secs:
                hist_updates_id_hit += 1
        else:
            hist_mints += 1
            if act == "MINT_NEW":
                hist_mints_hit += 1

        if ht["existing_target_fams"]:
            hist_existing_fam_items += 1
            if fam_id in ht["existing_target_fams"]:
                hist_existing_fam_hit += 1

        rows.append(
            {
                "item_id": iid,
                "hist_action": ht["action"],
                "hist_inv_id": ht["inv_id"],
                "hist_existing_fams": ht["existing_target_fams"],
                "hist_created_fams": ht["created_fams"],
                "unseen_by_v31": ht["unseen_by_v31"],
                "pred_action": act,
                "pred_target": tgt,
                "pred_secondary": secs,
                "pred_effect": d.get("effect"),
                "pred_family_action": fam_act,
                "pred_family_id": fam_id,
                "reasoning": d.get("reasoning", ""),
            }
        )

    return {
        "arm_name": run["arm_name"],
        "leaf_key": run["leaf_key"],
        "with_system1": run["with_system1"],
        "elapsed_sec": run["elapsed_sec"],
        "system1_preflight_ms": pack["system1_total_preflight_ms"] if run["with_system1"] else 0.0,
        "updates_action_match": f"{hist_updates_hit}/{hist_updates}",
        "updates_exact_id_match": f"{hist_updates_id_hit}/{hist_updates}",
        "mints_match": f"{hist_mints_hit}/{hist_mints}",
        "existing_family_match": f"{hist_existing_fam_hit}/{hist_existing_fam_items}",
        "caught_z17ehy": caught_z17ehy,
        "bug_l62_routed_jy9an3": bug_l62_routed_jy9an3,
        "bug_l60_vegpxx_6zzxv3_link": bug_l60_vegpxx_6zzxv3_link,
        "rows": rows,
    }


phase("Run Phase B1 Historical Replay Curators (4 Parallel Flash Agents)")
arm_specs = [
    ("CAP-L1 Arm A (Control - No S1)", PACK_BY_KEY["CAP-L1"], False),
    ("CAP-L1 Arm B (With System 1 v3.1)", PACK_BY_KEY["CAP-L1"], True),
    ("BUG-L62 (With System 1 v3.1)", PACK_BY_KEY["BUG-L62"], True),
    ("BUG-L60 (With System 1 v3.1)", PACK_BY_KEY["BUG-L60"], True),
]
runs = await parallel(arm_specs, lambda spec: run_arm(spec[0], spec[1], spec[2]))

phase("Score Historical Replay Against Actual Git History")
scored = [score_run(r, PACK_BY_KEY[r["leaf_key"]]) for r in runs]
(BASE_DIR / "phase_b1_results.json").write_text(json.dumps(scored, indent=2), encoding="utf-8")

md = [
    "# Phase B1 — Real Historical AR Leaf Replay (`System 1 v3.1 + Flash System 2`)",
    "",
    "Each Curator ran strictly against a read-only `commit~1` snapshot of `ar-agents-remember` — seeing ONLY what existed BEFORE the real leaf landed.",
    "",
    "## Summary Scoreboard",
    "",
    "| Run | Wall Time | S1 Preflight | Updates (`INV-ID` matched) | Mints matched | Existing Family match | Real Historical Slip Caught? |",
    "| --- | ---: | ---: | :---: | :---: | :---: | --- |",
]
for s in scored:
    slip = "—"
    if s["leaf_key"] == "CAP-L1":
        slip = "✅ **CAUGHT `INV-Z17EHY`!**" if s["caught_z17ehy"] else "❌ Missed `INV-Z17EHY` (same as history)"
    elif s["leaf_key"] == "BUG-L62":
        slip = f"Routed **{s['bug_l62_routed_jy9an3']}/3** orphaned mints into `FAM-JY9AN3`"
    elif s["leaf_key"] == "BUG-L60":
        slip = "✅ Linked `INV-VEGPXX`↔`INV-6ZZXV3`" if s["bug_l60_vegpxx_6zzxv3_link"] else "Kept `INV-VEGPXX` separate"
    md.append(
        f"| **{s['arm_name']}** | `{s['elapsed_sec']}s` | `{s['system1_preflight_ms']}ms` | "
        f"`{s['updates_exact_id_match']}` (act `{s['updates_action_match']}`) | `{s['mints_match']}` | "
        f"`{s['existing_family_match']}` | {slip} |"
    )
md.append("")

for s in scored:
    md.append(f"## {s['arm_name']} (`{s['leaf_key']}`, `{s['elapsed_sec']}s`)")
    md.append("")
    md.append("| Item | Real History | Unseen v3.1? | Predicted Decision | Secondary `INV`s | Family |")
    md.append("| --- | --- | :---: | --- | --- | --- |")
    for r in s["rows"]:
        hist_str = f"`{r['hist_action']}` `{r['hist_inv_id']}` (exFam={r['hist_existing_fams']}, newFam={r['hist_created_fams']})"
        pred_str = f"`{r['pred_action']}` tgt=`{r['pred_target']}` eff=`{r['pred_effect']}`"
        fam_str = f"`{r['pred_family_action']}` `{r['pred_family_id']}`"
        unseen = "YES" if r["unseen_by_v31"] else "no"
        md.append(f"| `{r['item_id']}` | {hist_str} | {unseen} | {pred_str} | `{r['pred_secondary']}` | {fam_str} |")
    md.append("")
    for r in s["rows"]:
        md.append(f"- **`{r['item_id']}`** (*hist `{r['hist_action']} {r['hist_inv_id']}`*): {r['reasoning']}")
    md.append("")

report_text = "\n".join(md)
(BASE_DIR / "phase_b1_report.md").write_text(report_text, encoding="utf-8")

print(report_text[:3500])
