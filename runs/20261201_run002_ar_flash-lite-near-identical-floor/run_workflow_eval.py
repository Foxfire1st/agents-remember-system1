#!/usr/bin/env python3
"""
Isolated symmetric `flash_lite` (n=3) A/B workflow for `20261201_run002_ar_flash-lite-near-identical-floor`.

Single tested change vs `clean_blind_eval` baseline:
  1. Suppress `Nearest neighbor: INV-XXXXXX` when `collisions` is empty (`NOVEL_CLEAN` / `NOVEL_JOIN_FAMILY`).
  2. Suppress ALL `FAM-ID` strings (and runner-ups) when Family Router top prob < 0.85!
     Only print a `FAM-ID` when P >= 0.85, and when a collision target already has a live home family, note it.

100% auto-generated `results.json` and `REPORT.md` — zero hand-edited tables!
"""

import glob
import hashlib
import json
import time
from pathlib import Path

RUN_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/runs/20261201_run002_ar_flash-lite-near-identical-floor")
PACK = json.loads((RUN_DIR / "pack.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((RUN_DIR / "MANIFEST.json").read_text(encoding="utf-8"))
SUITES = ["TEMPORAL-12", "DEP-L8"]
FAM_SHOW_THRESHOLD = 0.85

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
                    "item_id", "action", "target_inv_id", "secondary_target_inv_ids",
                    "effect", "family_action", "family_id", "reasoning",
                ],
            },
        }
    },
    "required": ["decisions"],
}


def format_preflight_clean(pf: dict) -> str:
    """Clean, anti-anchoring System-1 surface: ZERO leaked rejected INV-IDs or low-prob FAM-IDs!"""
    cols = pf.get("collisions") or []
    fd = pf["family_decision"]
    rec = fd.get("recommended") or {}
    rec_prob = float(rec.get("prob", 0.0))

    lines = [f"  - System-1 Verdict: `{pf['verdict']}` ({pf['latency_ms']['total']} ms)"]

    # Suppress ALL FAM-ID strings when below high-precision threshold!
    if rec and rec_prob >= FAM_SHOW_THRESHOLD:
        lines.append(
            f"  - Family Router v2 (high confidence): `JOIN_FAMILY` -> `{rec['id']}` "
            f"(P={rec_prob:.3f}, shared_files={rec.get('shared_files', 0)}) — {rec.get('title', '')}"
        )
    else:
        lines.append("  - Family Router v2: no high-confidence live family match (likely standalone unless verification shows otherwise)")

    # ONLY show actual flagged collisions — NEVER print rejected `Nearest neighbor: INV-XXXXXX` on clean items!
    if cols:
        lines.append("  - System-1 Flagged Candidate Neighbors:")
        for c in cols:
            home_note = f", existing_home_families={c['families']}" if c.get("families") else ", currently_ungrouped"
            lines.append(
                f"    * `{c['inv_id']}` (rel={c['relation']} conf={c['confidence']:.2f}, P_act={c['p_action']:.2f}, "
                f"cos={c['cosine']:.2f}, sf={c['shared_files']}{home_note}): \"{c['existing_statement'][:220]}\""
            )
    else:
        lines.append("  - System-1 Collision Scan: no high-overlap collisions flagged (still verify snapshot files directly)")
    return "\n".join(lines)


def build_symmetric_prompt(pack: dict, include_system1: bool) -> str:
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
            b.append(format_preflight_clean(it["system1_preflight"]))
        blocks.append("\n".join(b))

    s1_line = (
        "\n- **Preflight attachment:** Each candidate draft below includes unverified output from a local System-1 preflight model. Verify every decision directly against the snapshot files before finalizing.\n"
        if include_system1
        else "\n- **Preflight attachment:** None. Search and read the snapshot files directly to verify every decision.\n"
    )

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

---

## Candidate Drafts ({len(items)} items for `{pack['suite_key']}`)

""" + "\n\n".join(blocks)


def score_strict(decisions: list, pack: dict) -> dict:
    snap_dir = Path(pack["snapshot_dir"])
    live_invs = set()
    for p in glob.glob(str(snap_dir / "knowledge" / "invariants" / "*.json")):
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        if d.get("status") != "retired":
            live_invs.add(str(d["id"]))
    live_fams = set(pack["snapshot_live_fams"])
    retired_fams = set(pack["snapshot_retired_fams"])

    by_id = {str(d.get("item_id")): d for d in decisions}
    strict_at = u_tot = u_strict = m_tot = m_strict = ef_tot = ef_hit = ug_tot = ug_kept = ret_v = hal_v = 0
    rows = []
    for it in pack["items"]:
        iid = it["item_id"]
        ht = it["historical_truth"]
        d = by_id.get(iid, {})
        act = d.get("action")
        tgt = d.get("target_inv_id") or None
        fam = d.get("family_id") or None

        if fam in retired_fams:
            ret_v += 1
        if fam is not None and fam not in live_fams and fam not in retired_fams:
            hal_v += 1
        if tgt is not None and tgt not in live_invs:
            hal_v += 1

        if ht["action"] == "UPDATE_EXISTING":
            u_tot += 1
            ok_at = (act == "UPDATE_EXISTING") and (tgt == ht["inv_id"])
            u_strict += int(ok_at)
        else:
            m_tot += 1
            ok_at = (act == "MINT_NEW") and (tgt is None)
            m_strict += int(ok_at)
        strict_at += int(ok_at)

        if ht["existing_target_fams"]:
            ef_tot += 1
            ef_hit += int(fam in ht["existing_target_fams"])
        elif not ht["post_fams"]:
            ug_tot += 1
            ug_kept += int(fam is None)

        rows.append({
            "item_id": iid, "hist_action": ht["action"], "hist_inv_id": ht["inv_id"],
            "hist_existing_fams": ht["existing_target_fams"], "hist_post_fams": ht["post_fams"],
            "pred_action": act, "pred_target": tgt, "pred_family_id": fam,
            "strict_at_ok": ok_at, "reasoning": str(d.get("reasoning") or ""),
        })
    return {
        "suite_key": pack["suite_key"], "items_total": len(pack["items"]),
        "items_returned": len(decisions), "strict_action_target": strict_at,
        "updates_strict": u_strict, "updates_total": u_tot,
        "mints_strict": m_strict, "mints_total": m_tot,
        "existing_family_hit": ef_hit, "existing_family_total": ef_tot,
        "ungrouped_kept": ug_kept, "ungrouped_total": ug_tot,
        "retired_fam_violations": ret_v, "hallucinated_id_violations": hal_v,
        "rows": rows,
    }


# Record exact prompt hashes in MANIFEST.json before running
prompt_hashes = {}
for sk in SUITES:
    p_ctrl = build_symmetric_prompt(PACK["suites"][sk], False)
    p_s1 = build_symmetric_prompt(PACK["suites"][sk], True)
    prompt_hashes[sk] = {
        "control_sha16": hashlib.sha256(p_ctrl.encode("utf-8")).hexdigest()[:16],
        "system1_sha16": hashlib.sha256(p_s1.encode("utf-8")).hexdigest()[:16],
    }
MANIFEST["prompt_hashes"] = prompt_hashes
MANIFEST["model"] = "flash_lite"
MANIFEST["repeats"] = 3
MANIFEST["surface_config"] = {"suppress_nearest_neighbor_when_clean": True, "fam_show_threshold": FAM_SHOW_THRESHOLD}
(RUN_DIR / "MANIFEST.json").write_text(json.dumps(MANIFEST, indent=2) + "\n", encoding="utf-8")


async def run_one(suite_key: str, use_s1: bool, rep: int) -> dict:
    pack = PACK["suites"][suite_key]
    arm_lbl = "S1" if use_s1 else "Ctrl"
    t0 = time.perf_counter()
    res = await agent(
        build_symmetric_prompt(pack, include_system1=use_s1),
        schema=OUTPUT_SCHEMA,
        role=f"run002 flash_lite {suite_key} {arm_lbl} r{rep}",
        type_name="research",
        model="flash_lite",
    )
    elapsed = time.perf_counter() - t0
    raw_file = RUN_DIR / "raw" / f"{suite_key}_{arm_lbl}_r{rep}.json"
    raw_file.write_text(json.dumps(res, indent=2), encoding="utf-8")
    sc = score_strict(res["decisions"], pack)
    return {
        "model": "flash_lite", "suite_key": suite_key, "with_system1": use_s1,
        "repeat": rep, "elapsed_sec": round(elapsed, 2),
        "system1_preflight_ms": pack["system1_total_preflight_ms"] if use_s1 else 0.0,
        "scored": sc,
    }


phase("Run Isolated run002 flash_lite Symmetric A/B (n=3, 12 Parallel Agents)")
jobs = [(sk, use_s1, rep) for rep in (1, 2, 3) for sk in SUITES for use_s1 in (False, True)]
results = await parallel(jobs, lambda j: run_one(j[0], j[1], j[2]))

phase("Auto-Generate Strict results.json and REPORT.md")
(RUN_DIR / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


def summarize(sub_results: list, suite_filter: str | None = None) -> dict:
    filtered = [r for r in sub_results if suite_filter is None or r["suite_key"] == suite_filter]
    reps = sorted({r["repeat"] for r in filtered})
    at_runs, u_runs, m_runs, ef_runs, ug_runs, rv_runs, hv_runs, t_runs = [], [], [], [], [], [], [], []
    for rep in reps:
        rr = [r for r in filtered if r["repeat"] == rep]
        at_runs.append(sum(r["scored"]["strict_action_target"] for r in rr))
        u_runs.append(sum(r["scored"]["updates_strict"] for r in rr))
        m_runs.append(sum(r["scored"]["mints_strict"] for r in rr))
        ef_runs.append(sum(r["scored"]["existing_family_hit"] for r in rr))
        ug_runs.append(sum(r["scored"]["ungrouped_kept"] for r in rr))
        rv_runs.append(sum(r["scored"]["retired_fam_violations"] for r in rr))
        hv_runs.append(sum(r["scored"]["hallucinated_id_violations"] for r in rr))
        t_runs.append(round(sum(r["elapsed_sec"] + r["system1_preflight_ms"] / 1000.0 for r in rr), 1))
    first = [r for r in filtered if r["repeat"] == reps[0]]
    return {
        "n": len(reps),
        "tot_items": sum(r["scored"]["items_total"] for r in first),
        "tot_u": sum(r["scored"]["updates_total"] for r in first),
        "tot_m": sum(r["scored"]["mints_total"] for r in first),
        "tot_ef": sum(r["scored"]["existing_family_total"] for r in first),
        "tot_ug": sum(r["scored"]["ungrouped_total"] for r in first),
        "at_runs": at_runs, "at_mean": round(sum(at_runs) / len(reps), 2),
        "u_runs": u_runs, "u_mean": round(sum(u_runs) / len(reps), 2),
        "m_runs": m_runs, "m_mean": round(sum(m_runs) / len(reps), 2),
        "ef_runs": ef_runs, "ef_mean": round(sum(ef_runs) / len(reps), 2),
        "ug_runs": ug_runs, "ug_mean": round(sum(ug_runs) / len(reps), 2),
        "rv_runs": rv_runs, "hv_runs": hv_runs,
        "t_runs": t_runs, "t_mean": round(sum(t_runs) / len(reps), 1),
    }


ctrl_res = [r for r in results if not r["with_system1"]]
s1_res = [r for r in results if r["with_system1"]]

md = [
    f"# Run Report — `{MANIFEST['run_id']}`",
    "",
    f"- **Split:** `{MANIFEST['split']}` *(DEV iteration — NOT a blind validation claim!)*",
    f"- **Model:** `flash_lite` (`n = 3` repeats per arm per suite)",
    f"- **Hypothesis:** {MANIFEST['hypothesis']}",
    f"- **Surface change tested:** Suppress `Nearest neighbor` on clean items + suppress all `FAM-ID` strings when `P < {FAM_SHOW_THRESHOLD}`",
    f"- **Auto-generated from:** `results.json` (zero hand-edited numbers)",
    "",
    "## 1. Combined Scoreboard (All 18 Items: `TEMPORAL-12` + `DEP-L8`)",
    "",
    "| Arm | Strict Action+Target (`/18`) | Updates (`/7`) | Mints (`/11`) | Existing Fam (`/2`) | **Ungrouped Kept (`/16`)** | Ret / Hal Viol. | Mean Time *(incl. S1)* |",
    "| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |",
]

for label, arr in [("Control (No S1)", ctrl_res), ("**+ System 1 (Clean Surface)**", s1_res)]:
    s = summarize(arr)
    md.append(
        f"| {label} | **`{s['at_mean']:.2f}`** `{s['at_runs']}` | `{s['u_mean']:.2f}` `{s['u_runs']}` | "
        f"`{s['m_mean']:.2f}` `{s['m_runs']}` | `{s['ef_mean']:.2f}` `{s['ef_runs']}` | "
        f"**`{s['ug_mean']:.2f}`** `{s['ug_runs']}` | `{sum(s['rv_runs'])} / {sum(s['hv_runs'])}` | `{s['t_mean']:.1f} s` `{s['t_runs']}` |"
    )

md += ["", "## 2. Per-Suite Breakdown", ""]
for sk in SUITES:
    md += [
        f"### `{sk}`",
        "",
        "| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |",
        "| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |",
    ]
    for label, arr in [("Control (No S1)", ctrl_res), ("**+ System 1 (Clean Surface)**", s1_res)]:
        s = summarize(arr, sk)
        md.append(
            f"| {label} | **`{s['at_mean']:.2f}/{s['tot_items']}`** `{s['at_runs']}` | "
            f"`{s['u_mean']:.2f}/{s['tot_u']}` `{s['u_runs']}` | `{s['m_mean']:.2f}/{s['tot_m']}` `{s['m_runs']}` | "
            f"`{s['ef_mean']:.2f}/{s['tot_ef']}` `{s['ef_runs']}` | `{s['ug_mean']:.2f}/{s['tot_ug']}` `{s['ug_runs']}` | "
            f"`{sum(s['rv_runs'])} / {sum(s['hv_runs'])}` | `{s['t_mean']:.1f} s` `{s['t_runs']}` |"
        )
    md.append("")

# Error trace audit for S1 arm
md += ["## 3. Exact Misses & Over-Groupings (System-1 Arm)", ""]
for r in s1_res:
    sc = r["scored"]
    misses = [(x["item_id"], x["hist_action"], x["hist_inv_id"], "->", x["pred_action"], x["pred_target"]) for x in sc["rows"] if not x["strict_at_ok"]]
    overg = [(x["item_id"], x["pred_family_id"]) for x in sc["rows"] if (not x["hist_post_fams"]) and x["pred_family_id"]]
    md.append(f"- **`{r['suite_key']}` r{r['repeat']}:** AT_misses=`{misses}` | over_grouped(`{len(overg)}`)=`{overg}`")

report_text = "\n".join(md) + "\n"
(RUN_DIR / "REPORT.md").write_text(report_text, encoding="utf-8")
MANIFEST["status"] = "completed"
(RUN_DIR / "MANIFEST.json").write_text(json.dumps(MANIFEST, indent=2) + "\n", encoding="utf-8")
print(report_text)
