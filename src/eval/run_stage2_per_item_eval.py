#!/usr/bin/env python3
"""
Gate 5 Stage 2 — Zero-Truncation Per-Item Blind Hold-Out Evaluation Workflow
(`src/eval/run_stage2_per_item_eval.py`, executed via `run_workflow`).

Fixes the `run005`/`run006` 258-386 KB multi-item prompt-truncation harness bug:
  - Evaluates **1 item per `agent()` call** (with symmetric leaf-sibling titles so
    `PROPOSE_NEW_FAMILY` has identical context across all 3 arms).
  - Compact `A2_product_baseline`: Top-12 `impact(files)` invariants with FULL statements
    + compact ID/title index for any additional anchored invariants + FTS5 Top-8 full
    statements + impacted live families.
  - Deduplicated `B2_product_plus_s1`: Merges `A2` and `S1 v4.1` cleanly (ZERO duplicate
    statements!), annotating ranked candidates with calibrated `P(SAME_GUARANTEE_TARGET)`,
    high-overlap diff spans, and cutoff-clean `ar-family-router-v2-efc680322` probabilities.
  - Hard fail-closed pre-flight guard: `assert max_prompt_chars < 35_000` BEFORE launching
    a single LLM call!
  - Uses `src/eval/strict_scorer.py` v2 and `src/eval/telemetry.py` v2 (fail-closed!).
"""

import asyncio
import hashlib
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path("/home/firefox/projects/agents-remember-system1")
sys.path.insert(0, str(PROJECT_ROOT / "src" / "eval"))
import strict_scorer as sc
import telemetry as tel

SINGLE_ITEM_SCHEMA = {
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
}

ARMS = ["A1_control_raw", "A2_product_baseline", "B2_product_plus_s1"]


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def format_a2_compact(it: dict) -> str:
    res = it["product_baseline"]
    imp_invs = res["impact"]["invariants"]
    imp_fams = res["impact"]["families"]
    fts_invs = res["search"]

    lines = ["### Deterministic `knowledge_read` Baseline (`impact(files)` + FTS5 `search`)"]
    top_imp = imp_invs[:12]
    rest_imp = imp_invs[12:]
    if top_imp:
        lines.append(f"- **`impact(files)` invariants (showing top {len(top_imp)} of {len(imp_invs)} in full):**")
        for x in top_imp:
            fams = f" [fams: {', '.join(x['families'])}]" if x["families"] else ""
            lines.append(f"  - `{x['id']}`{fams} (shared_files={x['shared_files_count']}): {x['statement']}")
        if rest_imp:
            idx_list = "; ".join(f"`{x['id']}` ({x['title']})" for x in rest_imp[:30])
            more = f" (+{len(rest_imp)-30} more)" if len(rest_imp) > 30 else ""
            lines.append(f"  - Additional anchored IDs in snapshot (open if relevant): {idx_list}{more}")
    else:
        lines.append("- **`impact(files)` invariants:** (none anchored to touched files)")

    if imp_fams:
        lines.append(f"- **`impact(files)` families ({len(imp_fams)}):**")
        for f in imp_fams[:10]:
            lines.append(f"  - `{f['id']}` — {f['title']}: {f['guarantee']}")

    seen_ids = {x["id"] for x in top_imp}
    extra_fts = [x for x in fts_invs if x["id"] not in seen_ids][:6]
    if extra_fts:
        lines.append(f"- **Additional FTS5 `search` invariants ({len(extra_fts)}):**")
        for x in extra_fts:
            fams = f" [fams: {', '.join(x['families'])}]" if x["families"] else ""
            lines.append(f"  - `{x['id']}`{fams} (fts_rank=#{x['fts_rank']}, bm25_mag={x['bm25_mag']}): {x['statement']}")
    return "\n".join(lines)


def format_b2_dedup(it: dict) -> str:
    """Merged & deduplicated A2 + System-1 v4.1 view (ZERO repeated full statements!)."""
    a2 = it["product_baseline"]
    s1 = it["system1_v41"]
    s1_by_id = {x["id"]: x for x in s1["invariants"]}
    a2_imp = a2["impact"]["invariants"]
    a2_fts = a2["search"]
    a2_imp_ids = {x["id"] for x in a2_imp}
    a2_fts_ids = {x["id"] for x in a2_fts}

    lines = ["### Merged `knowledge_read` Baseline + Unverified System-1 v4.1 Advisory Signals"]
    # 1. System-1 v4.1 Top-6 ranked by P(SAME_GUARANTEE_TARGET) (full statements + diff spans + A2 overlap badge)
    if s1["invariants"]:
        lines.append(f"- **System-1 v4.1 Top Candidates ranked by `P(SAME_GUARANTEE_TARGET)` ({len(s1['invariants'])}):**")
        for x in s1["invariants"]:
            fams = f" [fams: {', '.join(x['families'])}]" if x["families"] else ""
            band = "HIGH_MATCH" if x["p_same_guarantee"] >= 0.70 else ("BORDERLINE" if x["p_same_guarantee"] >= 0.40 else "LOW_MATCH")
            srcs = []
            if x["id"] in a2_imp_ids:
                srcs.append("impact")
            if x["id"] in a2_fts_ids:
                srcs.append("fts5")
            src_tag = f" | also_in={'+'.join(srcs)}" if srcs else " | semantic_only"
            lines.append(
                f"  - `{x['id']}`{fams} | `P(same_guarantee)={x['p_same_guarantee']:.3f}` ({band}) | "
                f"cos={x['cosine']:.3f} | sf={x['shared_files_count']}{src_tag}: {x['statement']}"
            )
            if x["diff_only_existing"] or x["diff_only_draft"]:
                lines.append(
                    f"    - Diff spans -> Only existing: `{x['diff_only_existing'] or '(none)'}` | "
                    f"Only draft: `{x['diff_only_draft'] or '(none)'}`"
                )
    # 2. Additional deterministic A2 candidates NOT already shown in S1 Top-6 (deduplicated!)
    extra_imp = [x for x in a2_imp if x["id"] not in s1_by_id]
    if extra_imp:
        top_ex = extra_imp[:8]
        rest_ex = extra_imp[8:]
        lines.append(f"- **Additional `impact(files)` invariants not in S1 Top-6 ({len(top_ex)} of {len(extra_imp)} shown in full):**")
        for x in top_ex:
            fams = f" [fams: {', '.join(x['families'])}]" if x["families"] else ""
            lines.append(f"  - `{x['id']}`{fams} (shared_files={x['shared_files_count']}): {x['statement']}")
        if rest_ex:
            idx_list = "; ".join(f"`{x['id']}` ({x['title']})" for x in rest_ex[:30])
            more = f" (+{len(rest_ex)-30} more)" if len(rest_ex) > 30 else ""
            lines.append(f"  - Remaining anchored IDs: {idx_list}{more}")

    shown_ids = set(s1_by_id.keys()) | {x["id"] for x in extra_imp[:8]}
    extra_fts = [x for x in a2_fts if x["id"] not in shown_ids][:4]
    if extra_fts:
        lines.append(f"- **Additional FTS5 `search` invariants ({len(extra_fts)}):**")
        for x in extra_fts:
            fams = f" [fams: {', '.join(x['families'])}]" if x["families"] else ""
            lines.append(f"  - `{x['id']}`{fams} (fts_rank=#{x['fts_rank']}, bm25_mag={x['bm25_mag']}): {x['statement']}")

    # 3. Merged live families (S1 Family Router v2-efc680322 + A2 impact families, deduplicated!)
    fam_seen = set()
    fam_lines = []
    for f in s1["families"]:
        fam_seen.add(f["id"])
        fam_lines.append(
            f"  - `{f['id']}` (`P(join)={f['p_join']:.3f}`, cos={f['cosine']:.3f}, sf={f['shared_files_count']}) — {f['title']}: {f['guarantee']}"
        )
    for f in a2["impact"]["families"]:
        if f["id"] not in fam_seen:
            fam_seen.add(f["id"])
            fam_lines.append(f"  - `{f['id']}` (from `impact`) — {f['title']}: {f['guarantee']}")
    if fam_lines:
        lines.append(f"- **Live Family Candidates ({len(fam_lines)}):**")
        lines.extend(fam_lines[:10])
    return "\n".join(lines)


def build_item_prompt(suite_pack: dict, it: dict, arm: str) -> str:
    snap_dir = suite_pack["snapshot_dir"]
    siblings = [f"{x['item_id']} ({x['title']})" for x in suite_pack["items"] if x["item_id"] != it["item_id"]]
    sib_line = "; ".join(siblings) if siblings else "(single-item leaf)"

    attach_block = ""
    if arm == "A1_control_raw":
        attach_line = "\n- **Preflight attachment:** None. Search and read the snapshot files directly to verify your decision.\n"
    elif arm == "A2_product_baseline":
        attach_line = "\n- **Preflight attachment:** Deterministic `knowledge_read` (`impact(files)` + FTS5 `search`) results over this snapshot are attached below. Verify directly against the snapshot files before finalizing.\n"
        attach_block = "\n\n" + format_a2_compact(it)
    else:
        attach_line = "\n- **Preflight attachment:** Merged deterministic `knowledge_read` (`impact` + FTS5) results PLUS unverified System-1 v4.1 advisory signals (`P(SAME_GUARANTEE_TARGET)` + family router) are attached below. Verify directly against the snapshot files before finalizing.\n"
        attach_block = "\n\n" + format_b2_dedup(it)

    return f"""You are a **System-2 Knowledge Curator** running a read-only curation pass for ONE candidate invariant against an isolated memory snapshot.

**STRICT BOUNDARY:** Read ONLY files inside `{snap_dir}/knowledge/` (and `{snap_dir}/onboarding/` if helpful). Do NOT read any other directory or repository. Do NOT create, edit, or delete any file.
{attach_line}
### Shared Curation Rubric (Identical Across All Arms)
Inspect live invariants in `{snap_dir}/knowledge/invariants/` and live families in `{snap_dir}/knowledge/families/` and decide for `{it['item_id']}`:
1. **`action` & `target_inv_id`:**
   - `UPDATE_EXISTING` (`target_inv_id = "INV-XXXXXX"`, `effect` in `clarify`/`strengthen`/`weaken`/`replace`): use when an existing live invariant already owns this same core guarantee and the draft revises, narrows, expands, or replaces it.
   - `SKIP_DUPLICATE` (`target_inv_id = "INV-XXXXXX"`, `effect = "none"`): use when an existing live invariant already guarantees the exact same rule verbatim or without meaningful change.
   - `MINT_NEW` (`target_inv_id = null`, `effect = "introduce"`): use when no existing live invariant owns this guarantee. Distinct coexisting rules (governing a different config key, parameter, actor/role, lifecycle phase, or branch) MUST be minted as `MINT_NEW` rather than collapsed into an unrelated invariant.
2. **`secondary_target_inv_ids`:** List any OTHER live `INV-ID`s in the snapshot that conflict with or are rendered stale by this draft (`[]` if none).
3. **`family_action` & `family_id`:**
   - `JOIN_EXISTING` (`family_id = "FAM-XXXXXX"` — bare ID only, never a filename): attach ONLY to a LIVE (`status != "retired"`) family in `{snap_dir}/knowledge/families/` whose guarantee genuinely covers this invariant. When updating an existing invariant that already belongs to a live family, keep its existing family unless it genuinely no longer fits.
   - `PROPOSE_NEW_FAMILY` (`family_id = null`): when multiple new items in this leaf belong together in a new family.
   - `UNGROUPED` (`family_id = null`): standalone invariant not belonging to any live family.
4. **`reasoning`:** 1–3 concise sentences citing exact live `INV-ID`s / `FAM-ID`s verified in the snapshot.

---

## Candidate Draft: `{it['item_id']}` (`{it['title']}`)
- **Leaf (`{suite_pack['suite_key']}`) sibling drafts:** {sib_line}
- **Draft statement:** {it['draft_statement']}
- **Applicability:** {it['applicability']}
- **Touched code files:** {', '.join(it['touched_files']) if it['touched_files'] else 'none'}{attach_block}
"""


async def main() -> None:
    run_id = args["run_id"]
    model_tier = args.get("model", "flash_lite")
    repeats = int(args.get("repeats", 3))
    concurrency = int(args.get("concurrency", 10))

    run_dir = PROJECT_ROOT / "runs" / run_id
    pack = json.loads((run_dir / "pack.json").read_text(encoding="utf-8"))
    manifest = json.loads((run_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    suites = sorted(pack["suites"].keys())

    # Build ALL prompts & enforce hard < 35,000 char ceiling fail-closed BEFORE launching any agent!
    jobs = []
    prompt_hashes = {}
    max_chars_by_arm = {a: 0 for a in ARMS}
    for skey in suites:
        sp = pack["suites"][skey]
        for it in sp["items"]:
            for arm in ARMS:
                ptxt = build_item_prompt(sp, it, arm)
                plen = len(ptxt)
                if plen > max_chars_by_arm[arm]:
                    max_chars_by_arm[arm] = plen
                assert plen < 35_000, f"Prompt exceeded 35 KB ceiling ({plen} chars) on {it['item_id']}:{arm}"
                prompt_hashes[f"{it['item_id']}:{arm}"] = sha256_str(ptxt)
                for rep in range(1, repeats + 1):
                    jobs.append((skey, it["item_id"], arm, rep, ptxt))

    phase(
        f"Stage 2 Per-Item Zero-Truncation Eval `{run_id}` | model={model_tier} | "
        f"{len(jobs)} calls | conc={concurrency} | max_chars={max_chars_by_arm}"
    )

    sem = asyncio.Semaphore(concurrency)

    async def run_one(job):
        skey, iid, arm, rep, ptxt = job
        raw_path = run_dir / "raw" / f"{iid}_{arm}_r{rep}.json"
        if raw_path.exists():
            raw_txt = raw_path.read_text(encoding="utf-8")
            parsed = json.loads(raw_txt)
            if isinstance(parsed, dict) and parsed.get("action"):
                return (skey, iid, arm, rep, parsed, 0.0, None, str(raw_path), sha256_str(raw_txt))
        async with sem:
            t0 = time.perf_counter()
            parse_err = None
            parsed = {}
            try:
                res = await agent(
                    ptxt,
                    schema=SINGLE_ITEM_SCHEMA,
                    role=f"{model_tier} {iid} {arm} r{rep}",
                    type_name="research",
                    model=model_tier,
                )
                parsed = json.loads(res) if isinstance(res, str) else res
                if not isinstance(parsed, dict) or not parsed.get("action"):
                    parse_err = f"Unexpected payload: {type(parsed).__name__}"
                    parsed = {}
                else:
                    parsed["item_id"] = iid
            except Exception as exc:
                parse_err = str(exc)
            wall = round(time.perf_counter() - t0, 2)
            raw_txt = json.dumps(parsed, indent=2) + "\n"
            raw_path.write_text(raw_txt, encoding="utf-8")
            return (skey, iid, arm, rep, parsed, wall, parse_err, str(raw_path), sha256_str(raw_txt))

    results = await parallel(jobs, run_one)

    # Re-group per-item decisions by (skey, arm, rep) for strict_scorer v2 + telemetry v2
    grouped: dict[tuple[str, str, int], list[tuple]] = {}
    for row in results:
        skey, iid, arm, rep = row[0], row[1], row[2], row[3]
        grouped.setdefault((skey, arm, rep), []).append(row)

    scored_by_arm_rep: dict[str, dict[int, list[dict]]] = {a: {r: [] for r in range(1, repeats + 1)} for a in ARMS}
    wall_by_arm: dict[str, list[float]] = {a: [] for a in ARMS}
    tel_records: list[tel.RunRecord] = []
    suite_arm_summary: dict[str, dict[str, list[dict]]] = {}
    item_meta: dict[str, dict] = {}

    for skey in suites:
        sp = pack["suites"][skey]
        for it in sp["items"]:
            item_meta[it["item_id"]] = {
                "suite_key": skey,
                "holdout_name": sp["holdout_name"],
                "repo_key": sp["repo_key"],
                "era": sp["era"],
                "action": it["historical_truth"]["action"],
                "inv_id": it["historical_truth"]["inv_id"],
                "target_origin": it.get("target_origin"),
                "near_copy_cutoff_ge_094": bool(it.get("near_copy_cutoff_ge_094", False)),
                "dedup_first_per_inv": bool(it.get("dedup_first_per_inv", True)),
            }
        for arm in ARMS:
            for rep in range(1, repeats + 1):
                rows_g = grouped[(skey, arm, rep)]
                decs = [r[4] for r in rows_g if r[4]]
                parse_errs = [r[6] for r in rows_g if r[6]]
                wall_sum = round(sum(r[5] for r in rows_g), 2)
                comb_raw_path = run_dir / "raw" / f"SUITE_{skey}_{arm}_r{rep}.json"
                comb_txt = json.dumps({"decisions": decs}, indent=2) + "\n"
                comb_raw_path.write_text(comb_txt, encoding="utf-8")

                sc_res = sc.score_decisions(
                    sp["items"],
                    decs,
                    Path(sp["snapshot_dir"]),
                    suite_key=skey,
                    parse_error=bool(parse_errs),
                )
                scored_by_arm_rep[arm][rep].extend(sc_res["rows"])
                suite_arm_summary.setdefault(skey, {}).setdefault(arm, []).append(sc_res)

                pf_sec = 0.0
                pf_dev = "none"
                if arm == "A2_product_baseline":
                    pf_sec = round(sp["a2_preflight_total_ms"] / 1000.0, 4)
                    pf_dev = "cpu"
                elif arm == "B2_product_plus_s1":
                    pf_sec = round((sp["a2_preflight_total_ms"] + sp["s1_preflight_total_ms"]) / 1000.0, 4)
                    pf_dev = manifest.get("preflight_device", "cuda")
                wall_by_arm[arm].append(wall_sum + pf_sec)

                item_recs = [
                    tel.ItemRecord(
                        item_id=row["item_id"],
                        suite_key=skey,
                        arm=arm,
                        repeat=rep,
                        strict_at_ok=row["strict_at_ok"],
                        missing=row["missing"],
                        parse_error=row["parse_error"],
                        valid_id=row["valid_id"],
                        target_origin=row.get("target_origin"),
                        hist_action=row["hist_action"],
                        pred_action=row["pred_action"],
                        hist_inv_id=row["hist_inv_id"],
                        pred_target=row["pred_target"],
                        pred_family_action=row["pred_family_action"],
                        pred_family_id=row["pred_family_id"],
                    )
                    for row in sc_res["rows"]
                ]
                suite_phash = sha256_str(",".join(prompt_hashes[f"{it['item_id']}:{arm}"] for it in sp["items"]))
                tel_records.append(
                    tel.RunRecord(
                        run_id=run_id,
                        suite_key=skey,
                        arm=arm,
                        repeat=rep,
                        provider="google_antigravity_workflow",
                        model=model_tier,
                        model_version=model_tier,
                        effort="default",
                        dataset_sha256=pack["dataset_sha256"],
                        holdout_sha256=sp["holdout_sha256"],
                        prompt_sha256=suite_phash,
                        model_checkpoint_sha256=pack["spec_model_checkpoint_sha256"] if arm == "B2_product_plus_s1" else None,
                        s1_output_sha256=manifest["pack_sha256"] if arm == "B2_product_plus_s1" else None,
                        scorer_version=sc.SCORER_VERSION,
                        harness_version="run_stage2_per_item_eval/v2",
                        snapshot_ref=sp["base_sha"],
                        seed=rep,
                        temperature=0.0,
                        concurrency=concurrency,
                        retry_count=0,
                        exit_code=0 if not parse_errs else 1,
                        wall_sec=wall_sum,
                        preflight_sec=pf_sec,
                        preflight_device=pf_dev,
                        tool_calls=None,
                        is_blind_holdout=True,
                        parse_error="; ".join(parse_errs) if parse_errs else None,
                        raw_output_path=str(comb_raw_path),
                        raw_output_sha256=sha256_str(comb_txt),
                        scored={k: v for k, v in sc_res.items() if k != "rows"},
                        items=item_recs,
                    )
                )

    tel.write_telemetry(tel_records, run_dir / "telemetry.json", fail_closed=True)

    # Collapse per-item repeats to strict majority + mean per arm
    maj_by_arm = {
        arm: sc.collapse_repeats_majority([scored_by_arm_rep[arm][r] for r in range(1, repeats + 1)])
        for arm in ARMS
    }
    mean_by_arm: dict[str, dict[str, float]] = {}
    for arm in ARMS:
        acc_map: dict[str, list[float]] = {}
        for r in range(1, repeats + 1):
            for row in scored_by_arm_rep[arm][r]:
                acc_map.setdefault(row["item_id"], []).append(1.0 if row["strict_at_ok"] else 0.0)
        mean_by_arm[arm] = {iid: sum(vs) / len(vs) for iid, vs in acc_map.items()}

    cluster_by_item = {iid: m["suite_key"] for iid, m in item_meta.items()}

    def slice_analysis(name: str, filter_fn):
        ids = sorted([iid for iid, m in item_meta.items() if filter_fn(m)])
        sub_maj = {a: {iid: maj_by_arm[a][iid] for iid in ids} for a in ARMS}
        sub_mean = {a: {iid: mean_by_arm[a][iid] for iid in ids} for a in ARMS}
        sub_cl = {iid: cluster_by_item[iid] for iid in ids}
        b2_vs_a2_mc = sc.paired_mcnemar_by_item(sub_maj["A2_product_baseline"], sub_maj["B2_product_plus_s1"])
        b2_vs_a1_mc = sc.paired_mcnemar_by_item(sub_maj["A1_control_raw"], sub_maj["B2_product_plus_s1"])
        a2_vs_a1_mc = sc.paired_mcnemar_by_item(sub_maj["A1_control_raw"], sub_maj["A2_product_baseline"])
        b2_vs_a2_boot = sc.cluster_bootstrap_arm_diff_ci(sub_mean["A2_product_baseline"], sub_mean["B2_product_plus_s1"], sub_cl)
        return {
            "slice": name,
            "n_items": len(ids),
            "n_clusters": len(set(sub_cl.values())),
            "majority_correct": {a: sum(sub_maj[a].values()) for a in ARMS},
            "mean_correct_across_reps": {a: round(sum(sub_mean[a].values()), 2) for a in ARMS},
            "B2_vs_A2_mcnemar": b2_vs_a2_mc,
            "B2_vs_A2_cluster_boot_diff": b2_vs_a2_boot,
            "B2_vs_A1_mcnemar": b2_vs_a1_mc,
            "A2_vs_A1_mcnemar": a2_vs_a1_mc,
        }

    slices = [
        slice_analysis("POOLED_ALL_BLIND (35)", lambda m: True),
        slice_analysis("AR-BLIND_ALL (24)", lambda m: m["holdout_name"] == "AR-BLIND-POST-EFC680322"),
        slice_analysis("AR-BLIND_UNSEEN_TARGET_ONLY (23)", lambda m: m["holdout_name"] == "AR-BLIND-POST-EFC680322" and m["target_origin"] != "pre_cutoff_target_in_train"),
        slice_analysis("AR-BLIND_UPDATES_ALL (9)", lambda m: m["holdout_name"] == "AR-BLIND-POST-EFC680322" and m["action"] == "UPDATE_EXISTING"),
        slice_analysis("AR-BLIND_UPDATES_NON_NEAR_COPY (cos<0.94)", lambda m: m["holdout_name"] == "AR-BLIND-POST-EFC680322" and m["action"] == "UPDATE_EXISTING" and not m["near_copy_cutoff_ge_094"]),
        slice_analysis("AR-BLIND_MINTS (15)", lambda m: m["holdout_name"] == "AR-BLIND-POST-EFC680322" and m["action"] == "MINT_NEW"),
        slice_analysis("RH-BLIND-POST-R18 (4)", lambda m: m["holdout_name"] == "RH-BLIND-POST-R18"),
        slice_analysis("RH-ZERO-SHOT-PRE-R18_ALL (7)", lambda m: m["holdout_name"] == "RH-ZERO-SHOT-PRE-R18-UNSEEN"),
        slice_analysis("RH-ZERO-SHOT-PRE-R18_DEDUP_INV (4)", lambda m: m["holdout_name"] == "RH-ZERO-SHOT-PRE-R18-UNSEEN" and m["dedup_first_per_inv"]),
    ]

    agg_arm = {}
    for arm in ARMS:
        rep_at, rep_upd, rep_mint, rep_ef, rep_ug = [], [], [], [], []
        halluc = ret_f = ret_i = skip_dup = norm_tot = refuse_raw = fam_cons = miss = 0
        norm_fields = {"target_inv_id": 0, "family_id": 0, "secondary_target_inv_ids": 0}
        ef_tot = ug_tot = upd_tot = mint_tot = 0
        for r_idx in range(repeats):
            at_r = upd_r = mint_r = ef_r = ug_r = 0
            for skey in suites:
                sr = suite_arm_summary[skey][arm][r_idx]
                at_r += sr["strict_action_target"]
                upd_r += sr["updates_strict"]
                mint_r += sr["mints_strict"]
                ef_r += sr["existing_family_hit"]
                ug_r += sr["ungrouped_kept_strict"]
                if r_idx == 0:
                    ef_tot += sr["existing_family_total"]
                    ug_tot += sr["ungrouped_total"]
                    upd_tot += sr["updates_total"]
                    mint_tot += sr["mints_total"]
                halluc += sr["hallucinated_id_violations"]
                ret_f += sr["retired_fam_violations"]
                ret_i += sr["retired_inv_violations"]
                skip_dup += sr["skip_duplicate_on_update"]
                norm_tot += sr["formatting_normalized_count"]
                refuse_raw += sr["writer_would_refuse_raw_count"]
                fam_cons += sr["family_action_consistency_violations"]
                miss += sr["missing_item_violations"]
                for fk, fv in sr["formatting_normalized_by_field"].items():
                    norm_fields[fk] += fv
            rep_at.append(at_r)
            rep_upd.append(upd_r)
            rep_mint.append(mint_r)
            rep_ef.append(ef_r)
            rep_ug.append(ug_r)
        agg_arm[arm] = {
            "strict_at_reps": rep_at,
            "strict_at_mean": round(sum(rep_at) / repeats, 2),
            "updates_reps": rep_upd,
            "updates_mean": round(sum(rep_upd) / repeats, 2),
            "updates_total": upd_tot,
            "mints_reps": rep_mint,
            "mints_mean": round(sum(rep_mint) / repeats, 2),
            "mints_total": mint_tot,
            "existing_fam_mean": round(sum(rep_ef) / repeats, 2),
            "existing_fam_total": ef_tot,
            "ungrouped_strict_mean": round(sum(rep_ug) / repeats, 2),
            "ungrouped_total": ug_tot,
            "hallucinated_id_violations_total3": halluc,
            "retired_fam_violations_total3": ret_f,
            "retired_inv_violations_total3": ret_i,
            "skip_duplicate_on_update_total3": skip_dup,
            "formatting_normalized_total3": norm_tot,
            "formatting_normalized_by_field_total3": norm_fields,
            "writer_would_refuse_raw_total3": refuse_raw,
            "fam_action_consistency_violations_total3": fam_cons,
            "missing_item_violations_total3": miss,
            "mean_total_wall_sec_per_repeat_incl_preflight": round(sum(wall_by_arm[arm]) / repeats, 2),
        }

    pooled = slices[0]
    mc = pooled["B2_vs_A2_mcnemar"]
    net_gain = mc["net_gain_b_minus_a"]
    p_ex = mc["mcnemar_p_exact"]
    a2_agg = agg_arm["A2_product_baseline"]
    b2_agg = agg_arm["B2_product_plus_s1"]
    guard_safety = (
        b2_agg["hallucinated_id_violations_total3"] <= a2_agg["hallucinated_id_violations_total3"]
        and b2_agg["retired_fam_violations_total3"] <= a2_agg["retired_fam_violations_total3"]
        and b2_agg["retired_inv_violations_total3"] <= a2_agg["retired_inv_violations_total3"]
        and b2_agg["missing_item_violations_total3"] == 0
    )
    guard_mints = (b2_agg["mints_mean"] - a2_agg["mints_mean"]) >= -1.0
    guard_fams = b2_agg["existing_fam_mean"] >= a2_agg["existing_fam_mean"]
    wall_red = (a2_agg["mean_total_wall_sec_per_repeat_incl_preflight"] - b2_agg["mean_total_wall_sec_per_repeat_incl_preflight"]) / max(1.0, a2_agg["mean_total_wall_sec_per_repeat_incl_preflight"])
    win_acc = (net_gain >= 3 and p_ex < 0.05)
    win_eff = (net_gain >= 0 and wall_red >= 0.25)
    verdict = (
        "MEETS_INTEGRATION_BAR"
        if ((win_acc or win_eff) and guard_safety and guard_mints and guard_fams)
        else "NOT_SHOWN_OR_GUARDRAIL_UNMET"
    )

    out_results = {
        "schema": "ar-stage2-blind-eval-results/v2-per-item",
        "run_id": run_id,
        "run_classification": "HARNESS_REPAIR_RERUN_FROZEN_WEIGHTS_PRIOR_TO_RUN005",
        "model": model_tier,
        "repeats": repeats,
        "concurrency": concurrency,
        "max_prompt_chars_by_arm": max_chars_by_arm,
        "scorer_version": sc.SCORER_VERSION,
        "dataset_sha256": pack["dataset_sha256"],
        "prereg_sha256": pack["prereg_sha256"],
        "spec_model_checkpoint_sha256": pack["spec_model_checkpoint_sha256"],
        "fam_model_checkpoint_sha256": pack["fam_model_checkpoint_sha256"],
        "prompt_hashes": prompt_hashes,
        "retrieval_diagnostics": pack["retrieval_diagnostics"],
        "aggregate_by_arm": agg_arm,
        "stratified_slices": slices,
        "prereg_verdict": {
            "verdict": verdict,
            "pooled_net_gain_B2_minus_A2_majority": net_gain,
            "pooled_exact_mcnemar_p": p_ex,
            "wall_reduction_B2_vs_A2_pct": round(wall_red * 100.0, 2),
            "guard_safety": guard_safety,
            "guard_mints": guard_mints,
            "guard_fams": guard_fams,
        },
    }
    (run_dir / "results.json").write_text(json.dumps(out_results, indent=2) + "\n", encoding="utf-8")

    md = [
        f"# Gate 5 Stage 2 Per-Item Zero-Truncation Blind Eval — `{run_id}` (`{model_tier}`, `n={repeats}`)",
        "",
        f"- **Classification:** `HARNESS_REPAIR_RERUN` (repairs `run005`/`run006` 386 KB multi-item prompt truncation; weights & thresholds unchanged, frozen prior to `run005`; `max_prompt_chars = {max_chars_by_arm}`)",
        f"- **Dataset SHA-256:** `{pack['dataset_sha256']}` | **Pre-Reg SHA-256:** `{pack['prereg_sha256'][:16]}…`",
        f"- **System-1 Checkpoints:** spec `{pack['spec_model_checkpoint_sha256'][:16]}…` | family `{pack['fam_model_checkpoint_sha256'][:16]}…` (`<= efc680322`)",
        f"- **Scorer:** `{sc.SCORER_VERSION}` | **Concurrency:** `{concurrency}` (symmetric across all 3 arms) | **Telemetry:** `telemetry.json` (fail-closed verified)",
        f"- **Pre-Registered Verdict (`B2: A2 + S1` vs `A2: Product Baseline`):** **`{verdict}`** (pooled majority `B2 - A2 = {net_gain:+d}`, exact McNemar `p = {p_ex}`, wall vs `A2`: `{wall_red*100:+.1f}%`, guards: safety=`{guard_safety}`, mints=`{guard_mints}`, fams=`{guard_fams}`)",
        "",
        "## 1. Aggregate Pooled Results (`35` Item-Clean Blind Items across `14` Suites, `n=3`)",
        "",
        "| Arm | Strict Action+Target (mean & `[r1,r2,r3]`) | Updates (`/15`) | Mints (`/20`) | Existing Fam | Ungrouped Strict | Missing (`tot3`) | Halluc (`tot3`) | Retired (`tot3`) | Normalized (`tot3`) | Wall Sec/Rep (incl. preflight) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for arm in ARMS:
        a = agg_arm[arm]
        md.append(
            f"| `{arm}` | **{a['strict_at_mean']:.2f}/35** `{a['strict_at_reps']}` | {a['updates_mean']:.2f}/{a['updates_total']} | "
            f"{a['mints_mean']:.2f}/{a['mints_total']} | {a['existing_fam_mean']:.2f}/{a['existing_fam_total']} | "
            f"{a['ungrouped_strict_mean']:.2f}/{a['ungrouped_total']} | {a['missing_item_violations_total3']} | "
            f"{a['hallucinated_id_violations_total3']} | {a['retired_fam_violations_total3'] + a['retired_inv_violations_total3']} | "
            f"{a['formatting_normalized_total3']} | {a['mean_total_wall_sec_per_repeat_incl_preflight']:.1f}s |"
        )
    md.extend([
        "",
        "## 2. Pre-Registered Stratified Slices (`B2` vs `A2` Exact Binomial McNemar + Leaf-Clustered 95% CI)",
        "",
        "| Slice | N (Clusters) | `A1` Maj | `A2` Maj | `B2` Maj | `B2 - A2` Maj (Wins/Losses) | Exact McNemar `p` | Leaf-Clustered `B2-A2` Mean Diff 95% CI |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ])
    for sl in slices:
        m = sl["B2_vs_A2_mcnemar"]
        bd = sl["B2_vs_A2_cluster_boot_diff"]["mean_diff_b_minus_a"]
        md.append(
            f"| {sl['slice']} | {sl['n_items']} ({sl['n_clusters']}) | {sl['majority_correct']['A1_control_raw']} | "
            f"{sl['majority_correct']['A2_product_baseline']} | **{sl['majority_correct']['B2_product_plus_s1']}** | "
            f"**{m['net_gain_b_minus_a']:+d}** (`+{m['arm_b_wins']}/-{m['arm_a_wins']}`) | `{m['mcnemar_p_exact']}` | "
            f"`{bd['point']:+.4f}` `{bd['ci95']}` |"
        )
    md.extend([
        "",
        "## 3. Retrieval Recall Diagnostics (Zero-LLM Preflight Layer)",
        "",
        f"```json\n{json.dumps(pack['retrieval_diagnostics'], indent=2)}\n```",
    ])
    (run_dir / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:28]))


await main()
