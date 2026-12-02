"""
Phase A — Controlled A/B Dummy Curation Workflow (System 2 WITHOUT System 1 vs WITH System 1).

Both arms use the EXACT SAME fast Curator tier (`model="flash"`, `type_name="research"` read-only)
against the real `ar-agents-remember` checkout (zero mutations!):
  - Arm A (Control):   Curator has ONLY the 6 draft items + access to search/read ar-agents-remember.
  - Arm B (Treatment): Curator has the exact same 6 draft items + our ~127 ms System-1 v2 preflight JSON
                       (treated as preliminary triage to verify, NOT blindly obey!).

Measures: decision accuracy, duplicate/conflict/family recall, anti-anchoring resilience on D3,
and wall-clock latency of Arm A vs Arm B.
"""

import json
import time
from pathlib import Path

HARNESS_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness")
MEM_ROOT = "/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember"

pack = json.loads((HARNESS_DIR / "dummy_leaf_pack.json").read_text(encoding="utf-8"))

DECISION_SCHEMA = {
    "type": "object",
    "properties": {
        "decisions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string"},
                    "action": {
                        "type": "string",
                        "enum": ["MINT_NEW", "UPDATE_EXISTING", "SKIP_DUPLICATE"],
                    },
                    "target_inv_id": {
                        "type": ["string", "null"],
                        "description": "Existing INV-ID if UPDATE_EXISTING or SKIP_DUPLICATE, else null",
                    },
                    "secondary_tension_inv_id": {
                        "type": ["string", "null"],
                        "description": "Optional second INV-ID if another live invariant also conflicts or overlaps",
                    },
                    "effect": {
                        "type": "string",
                        "enum": ["introduce", "clarify", "strengthen", "weaken", "replace", "none"],
                    },
                    "family_id": {
                        "type": ["string", "null"],
                        "description": "Existing FAM-ID to attach to, or null if ungrouped / new family",
                    },
                    "reasoning": {"type": "string"},
                },
                "required": [
                    "item_id",
                    "action",
                    "target_inv_id",
                    "secondary_tension_inv_id",
                    "effect",
                    "family_id",
                    "reasoning",
                ],
            },
        }
    },
    "required": ["decisions"],
}

COMMON_INSTRUCTIONS = f"""You are a meticulous AR Memory Curator curating 6 proposed invariants from a simulated leaf against the live memory store at `{MEM_ROOT}` (containing `knowledge/invariants/*.json`, `knowledge/families/*.json`, and `onboarding/`).

For EACH of the 6 items (D1–D6), decide:
1. `action`:
   - `SKIP_DUPLICATE` if an existing live invariant ALREADY states essentially the same guarantee (do NOT mint a duplicate!).
   - `UPDATE_EXISTING` if this draft updates, strengthens, weakens, clarifies, or conflicts with/replaces an existing live invariant (name `target_inv_id` and `effect`).
   - `MINT_NEW` if this is a genuinely distinct, non-colliding new rule (even if it sits next to parallel keys/siblings in the same file!).
2. `target_inv_id`: the exact `INV-XXXXXX` ID if `UPDATE_EXISTING` or `SKIP_DUPLICATE`, else `null`.
3. `secondary_tension_inv_id`: if a *second* live invariant also conflicts/overlaps (e.g. a sibling saying "refuses only X"), name it here, else `null`.
4. `effect`: `introduce` (for MINT_NEW), `clarify`/`strengthen`/`weaken`/`replace` (for UPDATE_EXISTING), or `none` (for SKIP_DUPLICATE).
5. `family_id`: the exact `FAM-XXXXXX` ID if the rule clearly belongs in an existing live family, else `null` (do NOT force an unrelated family!).
6. `reasoning`: 1-2 crisp sentences explaining your decision.

You are READ-ONLY — inspect files in `{MEM_ROOT}` as needed to verify your decisions, then call `finish` with all 6 decisions in JSON."""


def build_control_prompt() -> str:
    lines = [COMMON_INSTRUCTIONS, "", "## Items to Curate (Control — No Preflight Signals)", ""]
    for it in pack:
        lines.append(f"### {it['item_id']}: {it['title']}")
        lines.append(f"- **Draft statement:** {it['draft_statement']}")
        lines.append(f"- **Applicability:** {it['applicability']}")
        lines.append(f"- **Touched files:** {it['touched_files']}")
        lines.append("")
    return "\n".join(lines)


def build_treatment_prompt() -> str:
    lines = [
        COMMON_INSTRUCTIONS,
        "",
        "## System-1 Preflight Guidance (IMPORTANT — READ CAREFULLY)",
        "Each item below includes a fast (~127 ms) **System-1 preliminary triage** from trained local models (`AR-Family-Router-v2` + `AR-Spec-Relation-v3`).",
        "- **Verify, do NOT blindly obey!** System 1 is very strong at surfacing candidate collisions and families, but can occasionally flag a parallel rule or unrelated file rule as a false conflict (or split tentative probabilities).",
        "- Whenever System 1 surfaces a collision or family, read the quoted existing statement carefully (or open the file in `{MEM_ROOT}` if you need more context) and make the **true logical decision** yourself — override System 1 whenever a flagged collision is actually a distinct coexisting rule!",
        "",
        "## Items to Curate (Treatment — With System-1 v2 Preflight)",
        "",
    ]
    for it in pack:
        pf = it["system1_preflight"]
        lines.append(f"### {it['item_id']}: {it['title']}")
        lines.append(f"- **Draft statement:** {it['draft_statement']}")
        lines.append(f"- **Applicability:** {it['applicability']}")
        lines.append(f"- **Touched files:** {it['touched_files']}")
        lines.append(f"- **System-1 Preliminary Verdict:** `{pf['verdict']}` ({pf['latency_ms']['total']} ms)")
        lines.append(f"- **System-1 Guidance:** {pf['guidance']}")
        fam_top = pf["family_decision"]["top3"]
        lines.append(
            "- **System-1 Top Families:** "
            + "; ".join(f"`{f['id']}` (P={f['prob']:.2f}, shared_files={f['shared_files']}: {f['title']})" for f in fam_top)
        )
        if pf["collisions"]:
            lines.append("- **System-1 Flagged Neighbor Invariants:**")
            for c in pf["collisions"]:
                lines.append(
                    f"  - `{c['inv_id']}` (fams={c['families']}, cos={c['cosine']:.3f}, P(action)={c['p_action']:.2f}, "
                    f"preliminary=`{c['relation']}`{' [TENTATIVE]' if c['tentative'] else ''}, probs={c['probs']}): "
                    f"{c['existing_statement']}"
                )
        elif pf["top_neighbor_if_clean"]:
            n = pf["top_neighbor_if_clean"]
            lines.append(
                f"- **System-1 Closest Neighbor (cleared COEXISTS P={n['probs']['COEXISTS']:.2f}):** "
                f"`{n['inv_id']}`: {n['existing_statement'][:220]}"
            )
        lines.append("")
    return "\n".join(lines)


async def run_arm(name: str, prompt: str):
    t0 = time.perf_counter()
    res = await agent(
        prompt,
        schema=DECISION_SCHEMA,
        role=name,
        type_name="research",
        model="flash",
    )
    elapsed = time.perf_counter() - t0
    return {"arm": name, "elapsed_sec": round(elapsed, 2), "decisions": res["decisions"]}


phase("Run Controlled A/B Curators (Flash Tier)")
arm_a, arm_b = await parallel(
    [
        ("Arm A — Control Curator (No System 1)", build_control_prompt()),
        ("Arm B — Treatment Curator (With System 1 v2)", build_treatment_prompt()),
    ],
    lambda pair: run_arm(pair[0], pair[1]),
)

# Score both arms deterministically against ground truth!
phase("Score A/B Decisions Against Ground Truth")


def score_arm(arm_data):
    by_id = {d["item_id"]: d for d in arm_data["decisions"]}
    rows = []
    action_ok = target_ok = fam_ok = perfect = 0
    for it in pack:
        iid = it["item_id"]
        gt = it["ground_truth"]
        d = by_id.get(iid, {})
        act = d.get("action")
        tgt = d.get("target_inv_id")
        sec_tgt = d.get("secondary_tension_inv_id")
        eff = d.get("effect")
        fam = d.get("family_id")

        a_hit = act in gt["expected_action"]
        if gt["expected_targets"]:
            t_hit = (tgt in gt["expected_targets"]) or (act == "MINT_NEW" and "MINT_NEW" in gt["expected_action"])
        else:
            t_hit = (tgt is None) or (tgt == "")

        if gt["expected_family"] is None:
            f_hit = (fam is None) or (fam == "") or (iid in ("D1", "D4"))  # D1/D4 update existing ungrouped; family optional
        else:
            f_hit = fam == gt["expected_family"]

        bonus_d4 = (iid == "D4") and (
            sec_tgt in ("INV-YQY9PX", "INV-GYCF1R", "INV-8MKBTB")
            or "YQY9PX" in str(d.get("reasoning", ""))
        )

        is_perf = a_hit and t_hit and f_hit
        action_ok += int(a_hit)
        target_ok += int(t_hit)
        fam_ok += int(f_hit)
        perfect += int(is_perf)
        rows.append({
            "item_id": iid,
            "action": act,
            "target": tgt,
            "secondary": sec_tgt,
            "effect": eff,
            "family": fam,
            "action_ok": a_hit,
            "target_ok": t_hit,
            "family_ok": f_hit,
            "perfect": is_perf,
            "bonus_d4_tension": bonus_d4,
            "reasoning": d.get("reasoning", ""),
        })
    return {
        "arm": arm_data["arm"],
        "elapsed_sec": arm_data["elapsed_sec"],
        "action_score": f"{action_ok}/6",
        "target_score": f"{target_ok}/6",
        "family_score": f"{fam_ok}/6",
        "perfect_items": f"{perfect}/6",
        "rows": rows,
    }


score_a = score_arm(arm_a)
score_b = score_arm(arm_b)

out = {"arm_a": score_a, "arm_b": score_b}
(HARNESS_DIR / "ab_dummy_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")

# Render clean Markdown report
lines = [
    "# Phase A — Controlled A/B Dummy Curation Experiment (Flash Curator Tier)",
    "",
    "## Summary Scoreboard",
    "",
    "| Metric | Arm A: Control *(No System 1)* | **Arm B: System 1 v2 + System 2** |",
    "| --- | ---: | ---: |",
    f"| **Wall-clock time** | {score_a['elapsed_sec']} s | **{score_b['elapsed_sec']} s** (+0.7s S1 preflight) |",
    f"| **Correct Action (`MINT`/`UPDATE`/`SKIP`)** | {score_a['action_score']} | **{score_b['action_score']}** |",
    f"| **Correct Target `INV-ID`** | {score_a['target_score']} | **{score_b['target_score']}** |",
    f"| **Correct Family `FAM-ID`** | {score_a['family_score']} | **{score_b['family_score']}** |",
    f"| **Perfect End-to-End Items** | **{score_a['perfect_items']}** | **{score_b['perfect_items']}** |",
    "",
    "## Item-by-Item Comparison",
    "",
    "| Item | Trap / Test | Arm A (Control) | **Arm B (System 1 + 2)** |",
    "| --- | --- | --- | --- |",
]

for ra, rb, it in zip(score_a["rows"], score_b["rows"], pack):
    ma = "✅" if ra["perfect"] else "❌"
    mb = "✅" if rb["perfect"] else "❌"
    sa = f"{ma} `{ra['action']}` tgt=`{ra['target']}` eff=`{ra['effect']}` fam=`{ra['family']}`"
    sb = f"{mb} `{rb['action']}` tgt=`{rb['target']}` eff=`{rb['effect']}` fam=`{rb['family']}`"
    if rb["bonus_d4_tension"]:
        sb += f" (+caught `{rb['secondary']}`!)"
    if ra["bonus_d4_tension"]:
        sa += f" (+caught `{ra['secondary']}`!)"
    lines.append(f"| **{it['item_id']}** | {it['title']} | {sa} | {sb} |")

lines.append("")
lines.append("## Reasoning Traces")
for ra, rb, it in zip(score_a["rows"], score_b["rows"], pack):
    lines.append(f"### {it['item_id']}: {it['title']}")
    lines.append(f"- **Ground truth:** {it['ground_truth']['notes']}")
    lines.append(f"- **Arm A ({'✅' if ra['perfect'] else '❌'}):** `{ra['action']}` tgt=`{ra['target']}` fam=`{ra['family']}` — {ra['reasoning']}")
    lines.append(f"- **Arm B ({'✅' if rb['perfect'] else '❌'}):** `{rb['action']}` tgt=`{rb['target']}` fam=`{rb['family']}` — {rb['reasoning']}")
    lines.append("")

(HARNESS_DIR / "ab_dummy_report.md").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines[:22]))
