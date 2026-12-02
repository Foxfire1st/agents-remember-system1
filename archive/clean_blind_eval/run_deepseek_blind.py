#!/usr/bin/env python3
"""
Clean Blind Evaluation — `opencode-go:deepseek-v4.1-flash` (`hermes --safe-mode`, `n=2` repeats)
in the EXACT same symmetric protocol on `TEMPORAL-12` and `DEP-L8`.

Logs wall-clock time, tool_use count, uncached input, output, cache_read, and total tokens
for EVERY single run so aggregate accounting has zero gaps!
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

EVAL_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/clean_blind_eval")
sys.path.insert(0, str(EVAL_DIR))
from blind_protocol import build_symmetric_prompt, extract_json_decisions, score_blind_strict  # noqa: E402

HERMES_BIN = "/home/firefox/.local/bin/hermes"


def run_one(
    suite_key: str,
    pack: dict[str, Any],
    use_s1: bool,
    rep: int,
    provider: str,
    model: str,
    reasoning: str,
    run_budget: int,
    max_turns: int,
) -> dict[str, Any]:
    arm_tag = "armB_system1" if use_s1 else "armA_control"
    run_id = f"{suite_key}_{arm_tag}_r{rep}"
    run_dir = EVAL_DIR / "deepseek_runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    prompt_file = run_dir / "prompt.md"
    stdout_file = run_dir / "stream.jsonl"
    stderr_file = run_dir / "stderr.log"

    prompt = build_symmetric_prompt(pack, include_system1=use_s1, require_json_block=True)
    prompt_file.write_text(prompt, encoding="utf-8")

    cmd = [
        HERMES_BIN,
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

    print(f"[START] {run_id}", flush=True)
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=run_budget + 120)
    elapsed = time.perf_counter() - t0
    stdout_file.write_text(proc.stdout or "", encoding="utf-8")
    stderr_file.write_text(proc.stderr or "", encoding="utf-8")

    tool_calls = 0
    tokens = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "total": 0}
    duration_ms = int(elapsed * 1000)
    text_chunks: list[str] = []
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        et = ev.get("type")
        if et == "tool_use":
            tool_calls += 1
        elif et == "text" and isinstance(ev.get("text"), str):
            text_chunks.append(ev["text"])
        elif et == "result":
            if isinstance(ev.get("tokens"), dict):
                tokens = ev["tokens"]
            if isinstance(ev.get("duration_ms"), (int, float)):
                duration_ms = int(ev["duration_ms"])
            for k in ("result", "content", "text"):
                if isinstance(ev.get(k), str) and ev[k].strip():
                    text_chunks.append(ev[k])

    joined = "".join(text_chunks)
    decisions = extract_json_decisions(joined)
    if not decisions and proc.stdout:
        decisions = extract_json_decisions(proc.stdout)

    sc = score_blind_strict(decisions, pack)
    out = {
        "run_id": run_id,
        "model": f"{provider}:{model}",
        "reasoning": reasoning,
        "suite_key": suite_key,
        "with_system1": use_s1,
        "repeat": rep,
        "returncode": proc.returncode,
        "elapsed_sec": round(elapsed, 2),
        "duration_ms": duration_ms,
        "system1_preflight_ms": pack["system1_total_preflight_ms"] if use_s1 else 0.0,
        "tool_calls": tool_calls,
        "tokens": tokens,
        "scored": sc,
    }
    (run_dir / "result.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(
        f"[DONE ] {run_id} rc={proc.returncode} dur={duration_ms/1000:.1f}s tools={tool_calls} "
        f"strict={sc['strict_action_target']}/{sc['items_total']} uncached_io={tokens.get('input',0)+tokens.get('output',0):,}",
        flush=True,
    )
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", default="opencode-go")
    parser.add_argument("--model", default="deepseek-v4.1-flash")
    parser.add_argument("--reasoning", default="high")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--run-budget", type=int, default=420)
    parser.add_argument("--max-turns", type=int, default=55)
    args = parser.parse_args()

    bundle = json.loads((EVAL_DIR / "blind_eval_bundle.json").read_text(encoding="utf-8"))
    jobs = []
    for rep in range(1, args.repeats + 1):
        for sk in ("TEMPORAL-12", "DEP-L8"):
            pack = bundle["suites"][sk]
            jobs.append((sk, pack, False, rep))
            jobs.append((sk, pack, True, rep))

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = [
            pool.submit(
                run_one, sk, pack, use_s1, rep,
                args.provider, args.model, args.reasoning, args.run_budget, args.max_turns,
            )
            for sk, pack, use_s1, rep in jobs
        ]
        for fut in futs:
            results.append(fut.result())

    out_path = EVAL_DIR / "deepseek_blind_results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nSaved {len(results)} DeepSeek blind runs -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
