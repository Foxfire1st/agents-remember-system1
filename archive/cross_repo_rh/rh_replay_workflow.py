#!/usr/bin/env python3
"""
Cross-Repo End-to-End A/B Historical Replay on `ar-rh-proof-skeleton`
(100% UNSEEN DOMAIN: Lean 4 extractor, RH 8-stage proof skeleton, VitePress site, SVG gates!).

Runs 4 parallel Flash-tier System-2 Curators against read-only `commit~1` snapshots:
  1. RH-R20a Arm A (Control - No System 1) on `snapshots/RH-R20a` (`f998b22~1`)
  2. RH-R20a Arm B (With System 1 v3.1)    on `snapshots/RH-R20a` (`f998b22~1`)
  3. RH-R18  Arm A (Control - No System 1) on `snapshots/RH-R18`  (`02aeddc~1`)
  4. RH-R18  Arm B (With System 1 v3.1)    on `snapshots/RH-R18`  (`02aeddc~1`)

Strictly read-only — NEVER touches `ar-rh-proof-skeleton`!
"""

import json
import time
from pathlib import Path

BASE_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/cross_repo_rh")
PACKS = json.loads((BASE_DIR / "rh_replay_packs.json").read_text(encoding="utf-8"))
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
                f"cos={c['cosine']:.2f}, sf={c['shared_files']}, fams={c['families']}){tag}: \"{c['existing_statement'][:220]}\""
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
        "You are given calibrated **System-1 Preflight hints** (`AR-Family-Router-v2` + `AR-Spec-Relation-v3.1`, trained on a DIFFERENT repo and applied zero-shot here) computed strictly against this pre-leaf snapshot.\n"
        "- **Verify, never blindly obey:** Read the flagged `INV-ID` / `FAM-ID` JSON files directly in the snapshot before finalizing.\n"
        "- Override System 1 whenever a flagged neighbor is actually distinct/coexisting OR whenever a different live family in `knowledge/families/` is a better thematic fit.\n"
        if include_system1
        else "You have NO System-1 preflight hints. Inspect the pre-leaf memory snapshot directly under `knowledge/invariants/` and `knowledge/families/` using your read-only tools.\n"
    )

    return f"""You are a **System-2 Knowledge Curator** running a read-only curation pass for a completed leaf against a pre-leaf memory snapshot of `ar-rh-proof-skeleton`.

**CRITICAL BOUNDARY:** Read ONLY files inside `{snap_dir}/knowledge/` (and `{snap_dir}/onboarding/` if helpful). Do NOT read any other directory or repo! Do NOT modify any files.

{s1_note}

### Rules for Your Output
For EVERY candidate item (`{items[0]['item_id']}` .. `{items[-1]['item_id']}`), return one structured decision:
1. `action`: `UPDATE_EXISTING` (set `target_inv_id`, `effect` in `clarify`/`strengthen`/`weaken`/`replace`), `SKIP_DUPLICATE` (set `target_inv_id`, `effect="none"`), or `MINT_NEW` (`target_inv_id=null`, `effect="introduce"`).
2. `secondary_target_inv_ids`: Any OTHER live `INV-ID`s that also conflict with or substantially overlap this draft (`[]` if none).
3. `family_action` and `family_id`: `JOIN_EXISTING` (live `FAM-XXXXXX`), `PROPOSE_NEW_FAMILY` (`null`), or `UNGROUPED` (`null`).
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
    u_tot = u_hit = u_id = 0
    m_tot = m_hit = 0
    f_tot = f_hit = 0
    for it in pack["items"]:
        iid = it["item_id"]
        ht = it["historical_truth"]
        d = by_id.get(iid, {})
        act = d.get("action")
        tgt = d.get("target_inv_id")
        secs = d.get("secondary_target_inv_ids") or []
        fam_id = d.get("family_id")
        if ht["action"] == "UPDATE_EXISTING":
            u_tot += 1
            u_hit += int(act == "UPDATE_EXISTING")
            u_id += int(tgt == ht["inv_id"] or ht["inv_id"] in secs)
        else:
            m_tot += 1
            m_hit += int(act == "MINT_NEW")
        if ht["existing_target_fams"]:
            f_tot += 1
            f_hit += int(fam_id in ht["existing_target_fams"])
        rows.append({
            "item_id": iid,
            "hist_action": ht["action"],
            "hist_inv_id": ht["inv_id"],
            "hist_fams": ht["existing_target_fams"],
            "pred_action": act,
            "pred_target": tgt,
            "pred_secondary": secs,
            "pred_effect": d.get("effect"),
            "pred_family_action": d.get("family_action"),
            "pred_family_id": fam_id,
            "reasoning": d.get("reasoning", ""),
        })
    return {
        "arm_name": run["arm_name"],
        "leaf_key": run["leaf_key"],
        "with_system1": run["with_system1"],
        "elapsed_sec": run["elapsed_sec"],
        "system1_preflight_ms": pack["system1_total_preflight_ms"] if run["with_system1"] else 0.0,
        "updates_exact_id": f"{u_id}/{u_tot}",
        "updates_action": f"{u_hit}/{u_tot}",
        "mints_match": f"{m_hit}/{m_tot}",
        "family_match": f"{f_hit}/{f_tot}",
        "rows": rows,
    }


phase("Run Cross-Repo A/B Replay Curators on ar-rh-proof-skeleton (4 Parallel Flash Agents)")
arm_specs = [
    ("RH-R20a Arm A (Control - No S1)", PACK_BY_KEY["RH-R20a"], False),
    ("RH-R20a Arm B (With System 1 v3.1)", PACK_BY_KEY["RH-R20a"], True),
    ("RH-R18 Arm A (Control - No S1)", PACK_BY_KEY["RH-R18"], False),
    ("RH-R18 Arm B (With System 1 v3.1)", PACK_BY_KEY["RH-R18"], True),
]
runs = await parallel(arm_specs, lambda spec: run_arm(spec[0], spec[1], spec[2]))

phase("Score Cross-Repo A/B Replay Against ar-rh-proof-skeleton History")
scored = [score_run(r, PACK_BY_KEY[r["leaf_key"]]) for r in runs]
(BASE_DIR / "rh_replay_results.json").write_text(json.dumps(scored, indent=2), encoding="utf-8")

md = [
    "# Cross-Repo Zero-Shot A/B Historical Replay — `ar-rh-proof-skeleton`",
    "",
    "100% unseen Lean 4 / RH proof-skeleton + VitePress repo — System 1 (`AR-Family-Router-v2` + `AR-Spec-Relation-v3.1`) was trained solely on `ar-agents-remember`.",
    "",
    "## Summary Scoreboard",
    "",
    "| Run | Wall Time | S1 Preflight | Updates (`INV-ID` exact) | Mints matched | Existing Family match |",
    "| --- | ---: | ---: | :---: | :---: | :---: |",
]
for s in scored:
    md.append(
        f"| **{s['arm_name']}** | `{s['elapsed_sec']}s` | `{s['system1_preflight_ms']}ms` | "
        f"`{s['updates_exact_id']}` (act `{s['updates_action']}`) | `{s['mints_match']}` | `{s['family_match']}` |"
    )
md.append("")

for s in scored:
    md.append(f"## {s['arm_name']} (`{s['leaf_key']}`, `{s['elapsed_sec']}s`)")
    md.append("")
    md.append("| Item | Real History | Predicted Decision | Secondary `INV`s | Family |")
    md.append("| --- | --- | --- | --- | --- |")
    for r in s["rows"]:
        hist_str = f"`{r['hist_action']}` `{r['hist_inv_id']}` (fam={r['hist_fams']})"
        pred_str = f"`{r['pred_action']}` tgt=`{r['pred_target']}` eff=`{r['pred_effect']}`"
        fam_str = f"`{r['pred_family_action']}` `{r['pred_family_id']}`"
        md.append(f"| `{r['item_id']}` | {hist_str} | {pred_str} | `{r['pred_secondary']}` | {fam_str} |")
    md.append("")
    for r in s["rows"]:
        md.append(f"- **`{r['item_id']}`** (*hist `{r['hist_action']} {r['hist_inv_id']}`*): {r['reasoning']}")
    md.append("")

report_text = "\n".join(md)
(BASE_DIR / "rh_replay_report.md").write_text(report_text, encoding="utf-8")
print(report_text[:3500])
