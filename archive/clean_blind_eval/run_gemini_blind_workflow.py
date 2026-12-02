#!/usr/bin/env python3
"""
Clean Blind Evaluation — Gemini `flash` (n=2 repeats) and `flash_lite` (n=3 repeats)
in the EXACT same symmetric harness on `TEMPORAL-12` (100% post-training temporal hold-out)
and `DEP-L8` (untouched historical leaf).

Total parallel agents:
  - `flash`:      2 suites x 2 arms x 2 repeats =  8 agents
  - `flash_lite`: 2 suites x 2 arms x 3 repeats = 12 agents
"""

import json
import sys
import time
from pathlib import Path

EVAL_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval")
sys.path.insert(0, str(EVAL_DIR))
from blind_protocol import OUTPUT_SCHEMA, build_symmetric_prompt, score_blind_strict  # noqa: E402

BUNDLE = json.loads((EVAL_DIR / "blind_eval_bundle.json").read_text(encoding="utf-8"))
SUITES = ["TEMPORAL-12", "DEP-L8"]


async def run_one(model_tier: str, suite_key: str, use_s1: bool, rep: int) -> dict:
    pack = BUNDLE["suites"][suite_key]
    arm_lbl = "S1" if use_s1 else "Ctrl"
    role = f"{model_tier} {suite_key} {arm_lbl} r{rep}"
    t0 = time.perf_counter()
    res = await agent(
        build_symmetric_prompt(pack, include_system1=use_s1, require_json_block=False),
        schema=OUTPUT_SCHEMA,
        role=role,
        type_name="research",
        model=model_tier,
    )
    elapsed = time.perf_counter() - t0
    sc = score_blind_strict(res["decisions"], pack)
    return {
        "model": model_tier,
        "suite_key": suite_key,
        "with_system1": use_s1,
        "repeat": rep,
        "elapsed_sec": round(elapsed, 2),
        "system1_preflight_ms": pack["system1_total_preflight_ms"] if use_s1 else 0.0,
        "scored": sc,
    }


phase("Run Clean Blind A/B for Gemini flash_lite (n=3) and flash (n=2) in Parallel")
jobs = []
for rep in (1, 2, 3):
    for sk in SUITES:
        jobs.append(("flash_lite", sk, False, rep))
        jobs.append(("flash_lite", sk, True, rep))
for rep in (1, 2):
    for sk in SUITES:
        jobs.append(("flash", sk, False, rep))
        jobs.append(("flash", sk, True, rep))

results = await parallel(jobs, lambda j: run_one(j[0], j[1], j[2], j[3]))

phase("Save Strict Scored Gemini Blind Results")
out_path = EVAL_DIR / "gemini_blind_results.json"
out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

# Quick console summary
for model_tier in ("flash", "flash_lite"):
    for use_s1 in (False, True):
        sub = [r for r in results if r["model"] == model_tier and r["with_system1"] == use_s1]
        reps = sorted({r["repeat"] for r in sub})
        rep_scores = []
        rep_times = []
        for rep in reps:
            rr = [r for r in sub if r["repeat"] == rep]
            rep_scores.append(sum(r["scored"]["strict_action_target"] for r in rr))
            rep_times.append(sum(r["elapsed_sec"] + r["system1_preflight_ms"] / 1000.0 for r in rr))
        mean_sc = sum(rep_scores) / len(rep_scores)
        mean_t = sum(rep_times) / len(rep_times)
        arm_s = "System1" if use_s1 else "Control"
        print(f"{model_tier:10s} {arm_s:7s} (n={len(reps)}): strict_18 mean={mean_sc:.2f}/18 (runs={rep_scores}) | mean_time={mean_t:.1f}s")
