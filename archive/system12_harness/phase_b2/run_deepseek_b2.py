#!/usr/bin/env python3
"""
Phase B2-a — Controlled A/B Harness for `opencode-go/deepseek-v4.1-flash` via `hermes`.

Runs 6 headless isolated Hermes Curator sessions (`--safe-mode`, `--provider opencode-go`,
`-m deepseek-v4.1-flash`, `--source tool`, `--in <SNAPSHOT_DIR>`):
  - DUMMY-6 Arm A (Control) vs Arm B (With System 1 v3.1)
  - CAP-L1  Arm A (Control) vs Arm B (With System 1 v3.1)
  - BUG-L62 Arm A (Control) vs Arm B (With System 1 v3.1)

Captures wall-clock time, exact token usage (`--usage-file`), tool-call counts
(from `--format stream-json`), and scores every decision identically to `flash` / `flash_lite`!
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

B2_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/system12_harness/phase_b2")
sys.path.insert(0, str(B2_DIR))
from scoring import build_prompt, extract_json_decisions, score_dummy, score_historical  # noqa: E402

HERMES_BIN = "/home/firefox/.local/bin/hermes"


def run_single_hermes_arm(
    arm_id: str,
    suite_key: str,
    pack: dict[str, Any],
    include_system1: bool,
    model: str,
    provider: str,
    reasoning: str,
    run_budget: int,
    max_turns: int,
) -> dict[str, Any]:
    run_dir = B2_DIR / "deepseek_runs" / arm_id
    run_dir.mkdir(parents=True, exist_ok=True)
    prompt_file = run_dir / "prompt.md"
    usage_file = run_dir / "usage.json"
    stdout_file = run_dir / "stream.jsonl"
    stderr_file = run_dir / "stderr.log"

    prompt = build_prompt(pack, include_system1=include_system1, require_json_block=True)
    prompt_file.write_text(prompt, encoding="utf-8")

    cmd = [
        HERMES_BIN,
        "--usage-file", str(usage_file),
        "chat",
        "--query-file", str(prompt_file),
        "--oneshot",
        "--format", "stream-json",
        "--provider", provider,
        "-m", model,
        "--reasoning", reasoning,
        "--safe-mode",
        "--source", "tool",
        "--in", pack["snapshot_dir"],
        "--run-budget", str(run_budget),
        "--max-turns", str(max_turns),
    ]

    print(f"[START] {arm_id} ({suite_key}, S1={include_system1})", flush=True)
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=run_budget + 120,
    )
    elapsed = time.perf_counter() - t0
    stdout_file.write_text(proc.stdout or "", encoding="utf-8")
    stderr_file.write_text(proc.stderr or "", encoding="utf-8")

    # Parse stream-json events for final text and tool call count
    tool_calls = 0
    final_texts: list[str] = []
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except Exception:
            final_texts.append(line)
            continue
        etype = str(ev.get("type") or ev.get("event") or "").lower()
        if "tool" in etype and ("call" in etype or "start" in etype):
            tool_calls += 1
        # Collect assistant / final message text across Hermes stream-json shapes
        for key in ("content", "text", "response", "message", "final_response", "output"):
            val = ev.get(key)
            if isinstance(val, str) and val.strip():
                if etype in ("final", "result", "assistant", "message", "done", "complete", "response", ""):
                    final_texts.append(val)
            elif isinstance(val, dict) and isinstance(val.get("content"), str):
                final_texts.append(val["content"])

    combined_text = "\n\n".join(final_texts) if final_texts else (proc.stdout or "")
    decisions = extract_json_decisions(combined_text)
    if not decisions and proc.stdout:
        decisions = extract_json_decisions(proc.stdout)

    usage = {}
    if usage_file.exists():
        try:
            usage = json.loads(usage_file.read_text(encoding="utf-8"))
        except Exception:
            usage = {"raw": usage_file.read_text(encoding="utf-8")[:500]}

    if suite_key == "dummy":
        scored = score_dummy(decisions, pack)
    else:
        scored = score_historical(decisions, pack)

    result = {
        "arm_id": arm_id,
        "suite_key": suite_key,
        "with_system1": include_system1,
        "model": f"{provider}:{model}",
        "reasoning": reasoning,
        "returncode": proc.returncode,
        "elapsed_sec": round(elapsed, 2),
        "system1_preflight_ms": pack["system1_total_preflight_ms"] if include_system1 else 0.0,
        "tool_calls": tool_calls,
        "usage": usage,
        "scored": scored,
    }
    (run_dir / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        f"[DONE ] {arm_id} rc={proc.returncode} time={elapsed:.1f}s tools={tool_calls} "
        f"items={len(decisions)}/{len(pack['items'])}",
        flush=True,
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", default="opencode-go")
    parser.add_argument("--model", default="deepseek-v4.1-flash")
    parser.add_argument("--reasoning", default="high")
    parser.add_argument("--run-budget", type=int, default=360)
    parser.add_argument("--max-turns", type=int, default=45)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--suites", nargs="+", default=["dummy", "CAP-L1", "BUG-L62"])
    args = parser.parse_args()

    bundle = json.loads((B2_DIR / "phase_b2_bundle.json").read_text(encoding="utf-8"))
    jobs: list[tuple[str, str, dict[str, Any], bool]] = []
    for sk in args.suites:
        pack = bundle[sk]
        jobs.append((f"{sk}_armA_control", sk, pack, False))
        jobs.append((f"{sk}_armB_system1", sk, pack, True))

    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [
            pool.submit(
                run_single_hermes_arm,
                arm_id, sk, pack, use_s1,
                args.model, args.provider, args.reasoning, args.run_budget, args.max_turns,
            )
            for arm_id, sk, pack, use_s1 in jobs
        ]
        for fut in futs:
            results.append(fut.result())

    out_json = B2_DIR / "deepseek_b2_results.json"
    out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")

    md = [
        f"# Phase B2-a — Controlled A/B on `{args.provider}:{args.model}` (reasoning=`{args.reasoning}`)",
        "",
        "## Summary Scoreboard",
        "",
        "| Suite | Arm | Wall Time | S1 Preflight | Tool Calls | Items | Score / Details |",
        "| --- | --- | ---: | ---: | ---: | :---: | --- |",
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
        md.append(
            f"| `{sc['suite']}` | {arm} | `{r['elapsed_sec']}s` | `{r['system1_preflight_ms']}ms` | "
            f"`{r['tool_calls']}` | `{sc['items_returned']}` | {detail} |"
        )
    md.append("")
    out_md = B2_DIR / "deepseek_b2_report.md"
    out_md.write_text("\n".join(md), encoding="utf-8")
    print(f"\nWrote {out_md} and {out_json}", flush=True)
    print("\n".join(md), flush=True)


if __name__ == "__main__":
    main()
