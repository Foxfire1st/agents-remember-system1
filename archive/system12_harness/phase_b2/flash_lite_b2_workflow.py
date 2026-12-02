#!/usr/bin/env python3
"""
Phase B2-a — Parallel `flash_lite` Controlled A/B Workflow (exact same 19 items as DeepSeek v4.1 flash!).
Runs 6 parallel `flash_lite` Curators:
  - DUMMY-6 Arm A (Control) vs Arm B (With System 1 v3.1)
  - CAP-L1  Arm A (Control) vs Arm B (With System 1 v3.1)
  - BUG-L62 Arm A (Control) vs Arm B (With System 1 v3.1)
"""

import json
import sys
import time
from pathlib import Path

B2_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b2")
sys.path.insert(0, str(B2_DIR))
from scoring import OUTPUT_SCHEMA, build_prompt, score_dummy, score_historical  # noqa: E402

BUNDLE = json.loads((B2_DIR / "phase_b2_bundle.json").read_text(encoding="utf-8"))


async def run_arm(arm_id: str, suite_key: str, pack: dict, include_system1: bool) -> dict:
    t0 = time.perf_counter()
    res = await agent(
        build_prompt(pack, include_system1=include_system1, require_json_block=False),
        schema=OUTPUT_SCHEMA,
        role=arm_id,
        type_name="research",
        model="flash_lite",
    )
    elapsed = time.perf_counter() - t0
    decisions = res["decisions"]
    scored = score_dummy(decisions, pack) if suite_key == "dummy" else score_historical(decisions, pack)
    return {
        "arm_id": arm_id,
        "suite_key": suite_key,
        "with_system1": include_system1,
        "model": "flash_lite",
        "elapsed_sec": round(elapsed, 2),
        "system1_preflight_ms": pack["system1_total_preflight_ms"] if include_system1 else 0.0,
        "scored": scored,
    }


phase("Run Phase B2-a flash_lite Controlled A/B Curators (6 Parallel Agents)")
jobs = []
for sk in ("dummy", "CAP-L1", "BUG-L62"):
    pack = BUNDLE[sk]
    jobs.append((f"flash_lite {sk} Arm A (Control)", sk, pack, False))
    jobs.append((f"flash_lite {sk} Arm B (System 1 v3.1)", sk, pack, True))

results = await parallel(jobs, lambda j: run_arm(j[0], j[1], j[2], j[3]))

phase("Score flash_lite Phase B2-a Results")
(B2_DIR / "flash_lite_b2_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

md = [
    "# Phase B2-a — Controlled A/B on `flash_lite` (19 Items Across 3 Suites)",
    "",
    "| Suite | Arm | Wall Time | S1 Preflight | Score / Details |",
    "| --- | --- | ---: | ---: | --- |",
]
for r in results:
    sc = r["scored"]
    arm = "**With System 1 v3.1**" if r["with_system1"] else "Control (No S1)"
    if r["suite_key"] == "dummy":
        detail = (
            f"act `{sc['action_score']}`, tgt `{sc['target_score']}`, fam `{sc['family_score']}`, "
            f"**perfect `{sc['perfect_score']}`** (D3 override={sc['d3_overrode_s1']}, "
            f"D4 YQY9PX={sc['d4_caught_yqy9px']}, D4 retiredBug={sc['d4_retired_fam_bug']})"
        )
    else:
        extra = (
            f"Z17EHY={sc['caught_z17ehy']}" if r["suite_key"] == "CAP-L1"
            else f"stale={sc['bug_l62_stale_caught']}, orphansGrouped={sc['bug_l62_orphans_grouped']}/3"
        )
        detail = (
            f"upd `{sc['updates_exact_id']}` (act `{sc['updates_action']}`), "
            f"mint `{sc['mints_match']}`, exFam `{sc['existing_family_match']}` ({extra})"
        )
    md.append(f"| `{sc['suite']}` | {arm} | `{r['elapsed_sec']}s` | `{r['system1_preflight_ms']}ms` | {detail} |")

report_text = "\n".join(md) + "\n"
(B2_DIR / "flash_lite_b2_report.md").write_text(report_text, encoding="utf-8")
print(report_text)
