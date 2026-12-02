#!/usr/bin/env python3
"""
Plan 002 Phase 0 — Isolated A1_current_curator vs A2_worklist_bundle Benchmark.

Strictly symmetric, read-only `agy --output-format stream-json --mode plan --sandbox`
evaluation comparing:
  - `A1_current_curator`: Base System-2 Curator inspecting ref-pruned `code_repo`
    (`code_base..code_head`) and pre-curation `memory_repo` (`mem_base`) directly.
    Physically isolated from `bundle/` (zero access to `curation-bundle.*`).
  - `A2_worklist_bundle`: Same System-2 Curator with the deterministic, zero-ML
    `FEA-R04` `bundle/curation-bundle.md` (+ `.json`) pre-built from the exact same
    pre-curation base (`memory_candidate == mem_base`).

Key Plan 002 §5 Phase 0 guardrails enforced:
  1. Pre-registered deterministic wall-time split classifier (Opus R2-6): stamps
     monotonic `_rx_ts` on every streamed NDJSON line from `agy` and classifies
     each turn/tool into `triage`, `authoring`, and `gates` (attributing preceding
     thinking/generation time to the turn's primary tool class, splitting evenly
     on mixed turns, and attributing pure-reasoning turns to the next tool class
     or `authoring` if final).
  2. Fail-closed resource telemetry (`telemetry.py` v3 semantics: rejects null/zero
     tokens, null tool_calls, non-positive wall_sec, or missing items).
  3. Includes 100% of deterministic AR `bundle_build_sec` in `A2_worklist_bundle`
     wall-time totals (honest end-to-end accounting!).
  4. Scores strict Task 1 (`AFFECTED` recall/precision/F1, `NO_IMPACT`/`MOVED`
     preservation, hallucinated `INV-*` IDs) and Task 2 (`new_invariants_needed`
     leaf-level recall/precision) against real `knowledge/history/<leaf>.json`.
  5. Evaluates the hard Phase 0 Triage-Time Gate (Developer-locked `>= 25%`
     remaining `A2` triage wall-time share, reported both raw in-harness and
     E2E-adjusted with Phase 1.2's empirical `24.4%–39.4%` verification gate share).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import random
import shutil
import statistics
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SLICE = PROJECT_ROOT / "protocols" / "phase0_slice.json"
DEFAULT_SANDBOX_ROOT = Path("/tmp/phase0_sandboxes")
DEFAULT_RUNS_DIR = PROJECT_ROOT / "runs"
DEFAULT_REPORT_DIR = PROJECT_ROOT / "reports" / "phase0"

HARNESS_VERSION = "run_phase0_curator_eval/v1.0"
DEFAULT_MODEL = "Gemini 4 Hydrogen (Medium)"
ARMS = ["A1_current_curator", "A2_worklist_bundle"]

CURATION_PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "leaf_id": {"type": "string"},
        "linked_invariants": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "inv_id": {"type": "string"},
                    "disposition": {
                        "type": "string",
                        "enum": ["no_impact", "moved", "affected"],
                    },
                    "effect_if_affected": {
                        "type": "string",
                        "enum": ["clarify", "strengthen", "weaken", "replace", "extend", "retire", "none"],
                    },
                    "rationale": {"type": "string"},
                },
                "required": ["inv_id", "disposition", "effect_if_affected", "rationale"],
            },
        },
        "new_invariants_needed": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "statement": {"type": "string"},
                    "files": {"type": "array", "items": {"type": "string"}},
                    "rationale": {"type": "string"},
                },
                "required": ["title", "statement", "files", "rationale"],
            },
        },
        "unexplained_hunks_no_invariant_count": {"type": "integer"},
        "summary": {"type": "string"},
    },
    "required": [
        "leaf_id",
        "linked_invariants",
        "new_invariants_needed",
        "unexplained_hunks_no_invariant_count",
        "summary",
    ],
}

# Deterministic tool-class mapping (Plan 002 §5 Phase 0 Step 0.3, Opus R2-6)
TRIAGE_TOOLS = {
    "read_file",
    "view_file",
    "view_file_outline",
    "view_code_item",
    "grep_search",
    "find_by_name",
    "list_dir",
    "search_files",
    "glob",
    "knowledge_read",
    "read_ar_files",
}
AUTHORING_TOOLS = {
    "write_file",
    "edit_file",
    "replace_file_content",
    "multi_replace_file_content",
    "knowledge_write",
}
GATE_TOOLS = {
    "memory_quality_check",
    "knowledge_integrity_check",
    "curator_coherence",
    "citation_fix",
}


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def classify_tool_step(tool_name: str, tool_info: dict[str, Any] | None = None) -> str:
    tn = (tool_name or "").lower()
    if tn in GATE_TOOLS or any(k in tn for k in ("quality_check", "integrity_check", "coherence", "citation_fix")):
        return "gates"
    if tn in AUTHORING_TOOLS or any(k in tn for k in ("write_file", "edit_file", "knowledge_write")):
        return "authoring"
    if tn in TRIAGE_TOOLS or any(k in tn for k in ("read", "grep", "find", "list", "search", "view", "glob")):
        return "triage"
    # Shell commands (`run_command`, `bash`, etc.): inspect command string if present;
    # read-only diff/git/file inspection -> triage; verification/test commands -> gates.
    cmd_str = ""
    if isinstance(tool_info, dict):
        cmd_str = str(tool_info.get("command") or tool_info.get("CommandLine") or tool_info.get("args") or "").lower()
    if any(k in cmd_str for k in ("pytest", "memory_quality_check", "knowledge_integrity_check", "validate")):
        return "gates"
    return "triage"


def prepare_isolated_arm_workspaces(sandbox_root: Path, leaf_id: str) -> tuple[Path, Path]:
    """Create physically separated A1 (no bundle) and A2 (with bundle) workspaces via zero-copy `cp -al`."""
    base_dir = sandbox_root / leaf_id
    code_src = base_dir / "code_repo"
    mem_src = base_dir / "memory_repo"
    bundle_src = base_dir / "bundle"
    if not (code_src.exists() and mem_src.exists() and bundle_src.exists()):
        raise RuntimeError(f"Missing sandbox components under {base_dir}; run prepare_phase0_sandboxes.py first")

    a1_dir = base_dir / "arm_a1_workspace"
    a2_dir = base_dir / "arm_a2_workspace"

    for arm_dir, include_bundle in ((a1_dir, False), (a2_dir, True)):
        if arm_dir.exists():
            shutil.rmtree(arm_dir)
        arm_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(["cp", "-al", str(code_src), str(arm_dir / "code_repo")], check=True)
        subprocess.run(["cp", "-al", str(mem_src), str(arm_dir / "memory_repo")], check=True)
        if include_bundle:
            subprocess.run(["cp", "-al", str(bundle_src), str(arm_dir / "bundle")], check=True)

    # Double-check physical isolation: A1 has NO bundle directory
    if (a1_dir / "bundle").exists():
        raise RuntimeError(f"ISOLATION VIOLATION: {a1_dir / 'bundle'} must not exist!")
    return a1_dir, a2_dir


def build_prompt(leaf: dict[str, Any], arm: str) -> str:
    lid = leaf["leaf_id"]
    cbase = leaf["code_base"]
    chead = leaf["code_head"]

    if arm == "A1_current_curator":
        workflow_block = f"""### Available Workspace (Standard Multi-Hop Curation — No Pre-Built Bundle)
- `./code_repo`: Git repository containing the leaf's code change (`git -C code_repo diff {cbase}..{chead}`).
- `./memory_repo`: Pre-curation memory repository (`knowledge/invariants/`, `knowledge/families/`, `onboarding/`).
- Inspect the code diff (`git -C code_repo diff --stat {cbase}..{chead}` and hunks) and search `./memory_repo/knowledge/invariants/` to find every existing invariant linked to the changed files and determine which invariants are genuinely affected vs merely shifted/unaffected, and whether any unexplained code hunks require minting new invariants."""
    elif arm == "A2_worklist_bundle":
        workflow_block = f"""### Available Workspace (Pre-Built Deterministic AR Curation Bundle — Zero ML)
- `./bundle/curation-bundle.md` (and `./bundle/curation-bundle.json`): Pre-computed deterministic `ar-curation-bundle/v1` worklist & unified diff view for `{cbase}..{chead}` against pre-curation `./memory_repo`. It already lists every linked existing invariant (`linkedItems[]` + full verbatim statement in `invariantCatalog` + intersecting diff hunks) and every unexplained code hunk (`unexplainedHunks[]` with exact `deleteOnly` / `admits` / `coverageState` / `identicalGroupId` facts and unified diff text).
- `./code_repo` and `./memory_repo` are also available if you need deeper surrounding source context.
- Start by reading `./bundle/curation-bundle.md` (or `.json`) directly to review every obligation in one pass."""
    else:
        raise ValueError(f"Unknown arm: {arm}")

    return f"""You are a **System-2 Knowledge Curator** running a strictly read-only pre-curation triage & planning pass for leaf `{lid}` (`code_repo` commit `{cbase[:12]}..{chead[:12]}`).

**STRICT BOUNDARY:** Read ONLY files inside the current workspace (`./code_repo`, `./memory_repo`, and `./bundle` if present). Do NOT access any parent directory or external repo. Do NOT create, edit, or delete any file.

{workflow_block}

### Shared Curation Rubric (Identical Across All Arms)
Produce the structured JSON curation plan for `{lid}`:
1. **`linked_invariants`**: For EVERY existing live invariant in `./memory_repo/knowledge/invariants/` anchored to or touched by `{cbase[:12]}..{chead[:12]}`, report its exact `inv_id` (bare `INV-XXXXXX` verified in `./memory_repo`), its `disposition`, `effect_if_affected`, and a concise 1-sentence `rationale`:
   - `no_impact` (`effect_if_affected = "none"`): the code change touches the file/neighborhood but does NOT alter the invariant's guarantee, scope, contract, or truth.
   - `moved` (`effect_if_affected = "none"`): only line numbers, formatting, imports, or surrounding code shifted; the invariant's meaning and anchor target are unchanged.
   - `affected` (`effect_if_affected` in `clarify`/`strengthen`/`weaken`/`replace`/`extend`/`retire`): the code change materially alters, adds to, narrows, extends anchors for, or retires the behavior governed by this invariant, so the invariant record MUST be updated.
2. **`new_invariants_needed`**: List ONLY genuinely new durable behavioral contracts/invariants introduced by unexplained code hunks in `{cbase[:12]}..{chead[:12]}` that are NOT covered by any existing invariant (`[]` if none are needed — pure refactors, `deleteOnly` hunks, test-only tweaks, lockfile/dependency bumps with no new behavioral contract, or cosmetic edits do NOT need new invariants!).
3. **`unexplained_hunks_no_invariant_count`**: Integer estimate/count of unexplained hunks in the diff that require `no_invariant`.
4. **`summary`**: 1–2 concise sentences summarizing the leaf's curation workload (how many invariants truly need updates and how many new invariants need minting).
"""


def run_agy_streamed_with_timing(
    cmd: list[str],
    cwd: Path,
    timeout_sec: int,
) -> tuple[int, str, str, list[tuple[float, dict[str, Any]]], float]:
    """Stream `agy --output-format stream-json` line-by-line, stamping monotonic `_rx_ts` on every event."""
    t0 = time.perf_counter()
    events: list[tuple[float, dict[str, Any]]] = []
    stdout_lines: list[str] = []

    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None and proc.stderr is not None

    try:
        for line in proc.stdout:
            rx_ts = time.perf_counter() - t0
            stdout_lines.append(line)
            s = line.strip()
            if s.startswith("{"):
                try:
                    ev = json.loads(s)
                    ev["_rx_ts"] = round(rx_ts, 4)
                    events.append((rx_ts, ev))
                except Exception:
                    pass
            if rx_ts > timeout_sec:
                proc.kill()
                raise subprocess.TimeoutExpired(cmd, timeout_sec)
        rc = proc.wait(timeout=max(1, int(timeout_sec - (time.perf_counter() - t0))))
        stderr_text = proc.stderr.read()
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        raise

    elapsed = time.perf_counter() - t0
    return rc, "".join(stdout_lines), stderr_text, events, elapsed


def analyze_stream_and_wall_split(
    events: list[tuple[float, dict[str, Any]]],
    elapsed: float,
) -> dict[str, Any]:
    """
    Parse `agy` stream-json events AND compute the pre-registered deterministic
    wall-time split across `triage`, `authoring`, and `gates` (Plan 002 §5 Step 0.3, Opus R2-6).
    """
    tool_calls = 0
    tool_breakdown: Counter[str] = Counter()
    result_obj: dict[str, Any] | None = None
    conv_id: str | None = None

    # Build chronological segments with exact rx timestamps
    # Each turn is: (agent_response_dur, [tool_steps_with_(cls, dur)])
    turns: list[dict[str, Any]] = []
    current_turn: dict[str, Any] = {"reasoning_sec": 0.0, "tools": []}
    prev_ts = 0.0
    active_tool_start: dict[int, tuple[float, str]] = {}

    for rx_ts, ev in events:
        et = ev.get("event")
        if et == "init":
            conv_id = ev.get("conversation_id") or conv_id
            prev_ts = rx_ts
        elif et == "step_update":
            su = ev.get("step_update") or {}
            stype = su.get("step_type")
            state = su.get("state")
            sidx = su.get("step_index")
            if stype == "user_input" and state == "DONE":
                prev_ts = rx_ts
            elif stype == "agent_response" and state == "DONE":
                dur = max(0.0, rx_ts - prev_ts)
                if current_turn["tools"]:
                    turns.append(current_turn)
                    current_turn = {"reasoning_sec": dur, "tools": []}
                else:
                    current_turn["reasoning_sec"] += dur
                prev_ts = rx_ts
            elif stype == "tool" and state == "ACTIVE":
                tname = su.get("tool_name") or (su.get("tool_info") or {}).get("name") or "unknown"
                tcls = classify_tool_step(tname, su.get("tool_info"))
                if sidx is not None:
                    active_tool_start[int(sidx)] = (rx_ts, tcls)
            elif stype == "tool" and state == "DONE":
                tool_calls += 1
                tname = su.get("tool_name") or (su.get("tool_info") or {}).get("name") or "unknown"
                tcls = classify_tool_step(tname, su.get("tool_info"))
                tool_breakdown[tname] += 1
                if sidx is not None and int(sidx) in active_tool_start:
                    t_start, tcls = active_tool_start.pop(int(sidx))
                    tdur = max(0.0, rx_ts - t_start)
                else:
                    tdur = max(0.0, rx_ts - prev_ts)
                current_turn["tools"].append((tcls, tdur))
                prev_ts = rx_ts
        elif et == "result":
            # Any trailing synthesis time before final result belongs to final turn's reasoning
            if rx_ts > prev_ts:
                if current_turn["tools"]:
                    turns.append(current_turn)
                    current_turn = {"reasoning_sec": rx_ts - prev_ts, "tools": []}
                else:
                    current_turn["reasoning_sec"] += rx_ts - prev_ts
            result_obj = ev.get("result") or {}
            conv_id = result_obj.get("conversation_id") or conv_id

    if current_turn["reasoning_sec"] > 0 or current_turn["tools"]:
        turns.append(current_turn)

    # Apply deterministic Opus R2-6 attribution rule:
    # - Each turn with tools attributes its `reasoning_sec` evenly across distinct tool classes in that turn,
    #   and adds each tool's execution duration to its class.
    # - Pure-reasoning turns (0 tools) attribute to the immediately following turn's tool class(es),
    #   or to `authoring` if it is the final turn (synthesizing the structured JSON disposition plan!).
    bucket_sec: dict[str, float] = {"triage": 0.0, "authoring": 0.0, "gates": 0.0}
    for i, turn in enumerate(turns):
        t_tools = turn["tools"]
        r_sec = turn["reasoning_sec"]
        if t_tools:
            distinct_classes = sorted({c for c, _ in t_tools})
            for c in distinct_classes:
                bucket_sec[c] += r_sec / len(distinct_classes)
            for c, tdur in t_tools:
                bucket_sec[c] += tdur
        else:
            # Look ahead for next turn with tools
            next_classes: list[str] = []
            for j in range(i + 1, len(turns)):
                if turns[j]["tools"]:
                    next_classes = sorted({c for c, _ in turns[j]["tools"]})
                    break
            if next_classes:
                for c in next_classes:
                    bucket_sec[c] += r_sec / len(next_classes)
            else:
                bucket_sec["authoring"] += r_sec

    if result_obj is None:
        return {"ok": False, "error": "Missing final result event in stream-json"}
    if result_obj.get("status") != "SUCCESS":
        return {
            "ok": False,
            "error": result_obj.get("error") or f"status={result_obj.get('status')}",
            "conversation_id": conv_id,
        }

    structured = result_obj.get("structured_output")
    if not isinstance(structured, dict):
        resp = (result_obj.get("response") or "").strip()
        try:
            structured = json.loads(resp)
        except Exception as exc:
            return {"ok": False, "error": f"Missing structured_output and JSON parse failed: {exc}"}

    usage = result_obj.get("usage") or {}
    llm_wall = float(result_obj.get("duration_seconds") or elapsed)
    raw_sum = sum(bucket_sec.values())
    if raw_sum > 0:
        scale = llm_wall / raw_sum
        bucket_sec = {k: round(v * scale, 3) for k, v in bucket_sec.items()}
    else:
        bucket_sec = {"triage": 0.0, "authoring": round(llm_wall, 3), "gates": 0.0}

    return {
        "ok": True,
        "conversation_id": conv_id,
        "plan": structured,
        "duration_seconds": round(llm_wall, 3),
        "process_wall_sec": round(elapsed, 3),
        "num_turns": int(result_obj.get("num_turns") or 0),
        "tool_calls": tool_calls,
        "tool_breakdown": dict(sorted(tool_breakdown.items())),
        "wall_split_sec": bucket_sec,
        "tokens": {
            "input_tokens": int(usage.get("input_tokens")) if usage.get("input_tokens") is not None else None,
            "output_tokens": int(usage.get("output_tokens")) if usage.get("output_tokens") is not None else None,
            "thinking_tokens": int(usage.get("thinking_tokens")) if usage.get("thinking_tokens") is not None else None,
            "cache_read_tokens": int(usage.get("cache_read_tokens")) if usage.get("cache_read_tokens") is not None else None,
            "total_tokens": int(usage.get("total_tokens")) if usage.get("total_tokens") is not None else None,
        },
    }


def score_plan(plan: dict[str, Any], leaf: dict[str, Any], valid_live_invs: set[str]) -> dict[str, Any]:
    gt = leaf["ground_truth"]
    gt_aff = set(gt["inv_affected"].keys())
    gt_no_imp = set(gt["inv_no_impact"]) | set(gt["inv_moved"])
    gt_all_linked = gt_aff | gt_no_imp
    gt_new_count = len(gt["new_inv_ids"])

    pred_linked = plan.get("linked_invariants") or []
    pred_map: dict[str, str] = {}
    hallucinated_invs: list[str] = []
    for row in pred_linked:
        iid = str(row.get("inv_id", "")).strip()
        disp = str(row.get("disposition", "")).strip()
        if not iid:
            continue
        pred_map[iid] = disp
        if valid_live_invs and iid not in valid_live_invs:
            hallucinated_invs.append(iid)

    pred_aff = {iid for iid, d in pred_map.items() if d == "affected"}
    pred_unch = {iid for iid, d in pred_map.items() if d in ("no_impact", "moved")}

    tp_aff = len(gt_aff & pred_aff)
    fn_aff = len(gt_aff - pred_aff)
    fp_aff_on_gt_unch = len(gt_no_imp & pred_aff)
    fp_aff_total = len(pred_aff - gt_aff)

    linked_coverage = len(gt_all_linked & set(pred_map.keys()))
    pred_new_count = len(plan.get("new_invariants_needed") or [])

    return {
        "gt_linked_count": len(gt_all_linked),
        "linked_covered_count": linked_coverage,
        "gt_affected_count": len(gt_aff),
        "tp_affected": tp_aff,
        "fn_affected": fn_aff,
        "fp_affected_on_gt_unchanged": fp_aff_on_gt_unch,
        "fp_affected_total": fp_aff_total,
        "gt_unchanged_count": len(gt_no_imp),
        "tn_unchanged": len(gt_no_imp & pred_unch),
        "hallucinated_inv_count": len(hallucinated_invs),
        "hallucinated_invs": sorted(set(hallucinated_invs)),
        "gt_new_inv_count": gt_new_count,
        "pred_new_inv_count": pred_new_count,
        "gt_needs_new_leaf": gt_new_count > 0,
        "pred_needs_new_leaf": pred_new_count > 0,
        "leaf_new_match": (gt_new_count > 0) == (pred_new_count > 0),
    }


def load_live_invs(mem_repo: Path) -> set[str]:
    inv_dir = mem_repo / "knowledge" / "invariants"
    live: set[str] = set()
    if not inv_dir.exists():
        return live
    for p in inv_dir.glob("INV-*.json"):
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
            if obj.get("status") != "retired" and obj.get("id"):
                live.add(obj["id"])
        except Exception:
            pass
    return live


def run_one_job(
    job: dict[str, Any],
    model_name: str,
    schema_path: Path,
    run_dir: Path,
    timeout_sec: int,
    max_retries: int,
) -> dict[str, Any]:
    lid = job["leaf"]["leaf_id"]
    arm = job["arm"]
    rep = job["rep"]
    work_dir: Path = job["work_dir"]
    ptxt = job["prompt_text"]
    bundle_build_sec = job["bundle_build_sec"]

    raw_dir = run_dir / "raw"
    stream_dir = run_dir / "raw_streams"
    raw_dir.mkdir(parents=True, exist_ok=True)
    stream_dir.mkdir(parents=True, exist_ok=True)

    raw_path = raw_dir / f"{lid}_{arm}_r{rep}.json"
    stream_path = stream_dir / f"{lid}_{arm}_r{rep}.jsonl"

    if raw_path.exists():
        try:
            cached = json.loads(raw_path.read_text(encoding="utf-8"))
            tok = cached.get("tokens") or {}
            if (
                cached.get("ok")
                and isinstance(cached.get("plan"), dict)
                and cached.get("wall_sec", 0) > 0
                and cached.get("tool_calls") is not None
                and tok.get("input_tokens") is not None
                and tok.get("output_tokens") is not None
                and tok.get("total_tokens", 0) > 0
                and isinstance(cached.get("wall_split_sec"), dict)
            ):
                cached["cached_resume"] = True
                return cached
        except Exception:
            pass

    cmd = [
        "agy",
        "--model",
        model_name,
        "--output-format",
        "stream-json",
        "--disable-slash-commands",
        "--mode",
        "plan",
        "--dangerously-skip-permissions",
        "--sandbox",
        "--json-schema",
        str(schema_path),
        f"-p={ptxt}",
    ]

    last_err = None
    for attempt in range(max_retries + 1):
        try:
            rc, stdout_txt, stderr_txt, events, elapsed = run_agy_streamed_with_timing(
                cmd, work_dir, timeout_sec
            )
        except subprocess.TimeoutExpired:
            last_err = f"Timeout after {timeout_sec}s"
            if attempt < max_retries:
                time.sleep(min(30, (2**attempt) * 3 + random.uniform(0.5, 2.0)))
                continue
            return {
                "leaf_id": lid,
                "size_bucket": job["leaf"]["size_bucket"],
                "arm": arm,
                "rep": rep,
                "ok": False,
                "error": last_err,
            }

        # Persist stamped events for full auditability
        stream_path.write_text(
            "\n".join(json.dumps(ev) for _, ev in events) + "\n", encoding="utf-8"
        )
        parsed = analyze_stream_and_wall_split(events, elapsed)
        if rc == 0 and parsed.get("ok"):
            tok = parsed["tokens"]
            if (
                tok.get("input_tokens") is None
                or tok.get("output_tokens") is None
                or not tok.get("total_tokens")
            ):
                last_err = f"Fail-closed telemetry violation: missing/zero tokens {tok}"
            else:
                split = dict(parsed["wall_split_sec"])
                # Honest E2E accounting: AR deterministic bundle generation time is 100% triage overhead for A2!
                if arm == "A2_worklist_bundle":
                    split["triage"] = round(split["triage"] + bundle_build_sec, 3)
                total_wall = round(parsed["duration_seconds"] + (bundle_build_sec if arm == "A2_worklist_bundle" else 0.0), 3)
                scores = score_plan(parsed["plan"], job["leaf"], job["valid_live_invs"])
                payload = {
                    "leaf_id": lid,
                    "size_bucket": job["leaf"]["size_bucket"],
                    "arm": arm,
                    "rep": rep,
                    "ok": True,
                    "error": None,
                    "retry_count": attempt,
                    "cached_resume": False,
                    "conversation_id": parsed["conversation_id"],
                    "bundle_build_sec": bundle_build_sec if arm == "A2_worklist_bundle" else 0.0,
                    "llm_wall_sec": parsed["duration_seconds"],
                    "wall_sec": total_wall,
                    "num_turns": parsed["num_turns"],
                    "tool_calls": parsed["tool_calls"],
                    "tool_breakdown": parsed["tool_breakdown"],
                    "wall_split_sec": split,
                    "tokens": tok,
                    "uncached_io_tokens": tok["input_tokens"] + tok["output_tokens"],
                    "scores": scores,
                    "plan": parsed["plan"],
                }
                raw_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
                return payload
        else:
            last_err = parsed.get("error") or f"rc={rc} stderr={stderr_txt[:200]}"

        if attempt < max_retries:
            time.sleep(min(30, (2**attempt) * 3 + random.uniform(0.5, 2.0)))

    return {
        "leaf_id": lid,
        "size_bucket": job["leaf"]["size_bucket"],
        "arm": arm,
        "rep": rep,
        "ok": False,
        "error": last_err,
    }


def aggregate_arm(records: list[dict[str, Any]]) -> dict[str, Any]:
    ok_recs = [r for r in records if r.get("ok")]
    if not ok_recs:
        return {"count": 0, "ok_count": 0}
    wall = [r["wall_sec"] for r in ok_recs]
    llm_wall = [r["llm_wall_sec"] for r in ok_recs]
    triage = [r["wall_split_sec"]["triage"] for r in ok_recs]
    authoring = [r["wall_split_sec"]["authoring"] for r in ok_recs]
    gates = [r["wall_split_sec"]["gates"] for r in ok_recs]
    tools = [r["tool_calls"] for r in ok_recs]
    turns = [r["num_turns"] for r in ok_recs]
    uncached = [r["uncached_io_tokens"] for r in ok_recs]
    cache_read = [r["tokens"].get("cache_read_tokens") or 0 for r in ok_recs]
    total_tok = [r["tokens"]["total_tokens"] for r in ok_recs]

    tp_aff = sum(r["scores"]["tp_affected"] for r in ok_recs)
    gt_aff = sum(r["scores"]["gt_affected_count"] for r in ok_recs)
    fp_aff_unch = sum(r["scores"]["fp_affected_on_gt_unchanged"] for r in ok_recs)
    fp_aff_tot = sum(r["scores"]["fp_affected_total"] for r in ok_recs)
    tn_unch = sum(r["scores"]["tn_unchanged"] for r in ok_recs)
    gt_unch = sum(r["scores"]["gt_unchanged_count"] for r in ok_recs)
    linked_cov = sum(r["scores"]["linked_covered_count"] for r in ok_recs)
    gt_linked = sum(r["scores"]["gt_linked_count"] for r in ok_recs)
    halluc = sum(r["scores"]["hallucinated_inv_count"] for r in ok_recs)
    leaf_new_match = sum(1 for r in ok_recs if r["scores"]["leaf_new_match"])

    sum_wall = sum(wall)
    sum_triage = sum(triage)
    sum_authoring = sum(authoring)
    sum_gates = sum(gates)
    raw_triage_share = sum_triage / sum_wall if sum_wall > 0 else 0.0
    # E2E adjusted triage share accounting for Phase 1.2's empirical 24.4%..39.4% verification gate share
    e2e_triage_share_low_gate = raw_triage_share * (1.0 - 0.244)
    e2e_triage_share_high_gate = raw_triage_share * (1.0 - 0.394)

    return {
        "count": len(records),
        "ok_count": len(ok_recs),
        "failed_count": len(records) - len(ok_recs),
        "sum_wall_sec": round(sum_wall, 2),
        "mean_wall_sec": round(statistics.mean(wall), 2),
        "median_wall_sec": round(statistics.median(wall), 2),
        "sum_llm_wall_sec": round(sum(llm_wall), 2),
        "sum_bundle_build_sec": round(sum(r["bundle_build_sec"] for r in ok_recs), 2),
        "sum_triage_sec": round(sum_triage, 2),
        "sum_authoring_sec": round(sum_authoring, 2),
        "sum_gates_sec": round(sum_gates, 2),
        "raw_triage_share": round(raw_triage_share, 4),
        "raw_authoring_share": round(sum_authoring / sum_wall if sum_wall > 0 else 0.0, 4),
        "e2e_triage_share_at_24pct_gates": round(e2e_triage_share_low_gate, 4),
        "e2e_triage_share_at_39pct_gates": round(e2e_triage_share_high_gate, 4),
        "sum_tool_calls": sum(tools),
        "mean_tool_calls": round(statistics.mean(tools), 2),
        "mean_turns": round(statistics.mean(turns), 2),
        "sum_uncached_io_tokens": sum(uncached),
        "mean_uncached_io_tokens": round(statistics.mean(uncached), 1),
        "sum_cache_read_tokens": sum(cache_read),
        "sum_total_tokens": sum(total_tok),
        "quality": {
            "linked_coverage": round(linked_cov / gt_linked, 4) if gt_linked else 1.0,
            "linked_covered": linked_cov,
            "gt_linked": gt_linked,
            "t1_affected_recall": round(tp_aff / gt_aff, 4) if gt_aff else 1.0,
            "tp_affected": tp_aff,
            "gt_affected": gt_aff,
            "t1_affected_precision": round(tp_aff / (tp_aff + fp_aff_tot), 4) if (tp_aff + fp_aff_tot) else 1.0,
            "fp_affected_on_gt_unchanged": fp_aff_unch,
            "fp_affected_total": fp_aff_tot,
            "t1_unchanged_specificity": round(tn_unch / gt_unch, 4) if gt_unch else 1.0,
            "tn_unchanged": tn_unch,
            "gt_unchanged": gt_unch,
            "hallucinated_inv_count": halluc,
            "leaf_needs_new_accuracy": round(leaf_new_match / len(ok_recs), 4),
            "leaf_needs_new_matches": leaf_new_match,
        },
    }


def pct_delta(a: float, b: float) -> str:
    if a == 0:
        return "n/a"
    return f"{(b - a) / a * 100:+.1f}%"


def render_markdown(report: dict[str, Any]) -> str:
    a1 = report["arms"]["A1_current_curator"]
    a2 = report["arms"]["A2_worklist_bundle"]
    gate = report["phase0_triage_gate"]
    lines = [
        "# Plan 002 Phase 0 Report — `A1_current_curator` vs Zero-ML `A2_worklist_bundle` (`FEA-R04`)",
        "",
        f"- **Generated (UTC):** `{report['generated_at_utc']}`",
        f"- **Model:** `{report['model']}` (`n = {report['repeats']}` repeats × `{report['leaf_count']}` leaves × `2` arms = `{report['total_calls']}` isolated `agy` calls; `{report['failed_calls']}` failures)",
        f"- **Harness:** `{report['harness_version']}` (ref-pruned base-cutoff sandboxes, physically isolated `A1` vs `A2`, fail-closed `satisfiedBy is None` + zero-future-commit verified, AR `bundle_build_sec` included 100% in `A2` wall time)",
        f"- **Slice:** `protocols/phase0_slice.json` (`sha256: {report['slice_sha256'][:16]}...`, permanently spent on Phase 0)",
        "",
        "## 1. Headline Resource & Quality Comparison (Full 8-Leaf Suite)",
        "",
        "| Metric | `A1_current_curator` | `A2_worklist_bundle` (Zero ML) | Delta (`A2` vs `A1`) |",
        "| :--- | ---: | ---: | ---: |",
        f"| **Total Wall Time (incl. AR bundle build)** | `{a1['sum_wall_sec']:.1f}s` (mean `{a1['mean_wall_sec']:.1f}s`) | `{a2['sum_wall_sec']:.1f}s` (mean `{a2['mean_wall_sec']:.1f}s`, build `{a2['sum_bundle_build_sec']:.1f}s`) | **{pct_delta(a1['sum_wall_sec'], a2['sum_wall_sec'])}** |",
        f"| **Total Tool Calls** | `{a1['sum_tool_calls']}` (mean `{a1['mean_tool_calls']:.1f}`) | `{a2['sum_tool_calls']}` (mean `{a2['mean_tool_calls']:.1f}`) | **{pct_delta(a1['sum_tool_calls'], a2['sum_tool_calls'])}** |",
        f"| **Mean Turns / Leaf** | `{a1['mean_turns']:.1f}` | `{a2['mean_turns']:.1f}` | **{pct_delta(a1['mean_turns'], a2['mean_turns'])}** |",
        f"| **Uncached Input + Output Tokens** | `{a1['sum_uncached_io_tokens']:,}` | `{a2['sum_uncached_io_tokens']:,}` | **{pct_delta(a1['sum_uncached_io_tokens'], a2['sum_uncached_io_tokens'])}** |",
        f"| **Cache-Read Tokens** | `{a1['sum_cache_read_tokens']:,}` | `{a2['sum_cache_read_tokens']:,}` | **{pct_delta(a1['sum_cache_read_tokens'], a2['sum_cache_read_tokens'])}** |",
        f"| **Linked Invariant Coverage** | `{a1['quality']['linked_coverage']*100:.1f}%` (`{a1['quality']['linked_covered']}/{a1['quality']['gt_linked']}`) | `{a2['quality']['linked_coverage']*100:.1f}%` (`{a2['quality']['linked_covered']}/{a2['quality']['gt_linked']}`) | `{ (a2['quality']['linked_coverage']-a1['quality']['linked_coverage'])*100:+.1f} pp` |",
        f"| **Task 1 `AFFECTED` Recall** | `{a1['quality']['t1_affected_recall']*100:.1f}%` (`{a1['quality']['tp_affected']}/{a1['quality']['gt_affected']}`) | `{a2['quality']['t1_affected_recall']*100:.1f}%` (`{a2['quality']['tp_affected']}/{a2['quality']['gt_affected']}`) | `{ (a2['quality']['t1_affected_recall']-a1['quality']['t1_affected_recall'])*100:+.1f} pp` |",
        f"| **Task 1 `AFFECTED` Precision** | `{a1['quality']['t1_affected_precision']*100:.1f}%` (`FP={a1['quality']['fp_affected_total']}`) | `{a2['quality']['t1_affected_precision']*100:.1f}%` (`FP={a2['quality']['fp_affected_total']}`) | `{ (a2['quality']['t1_affected_precision']-a1['quality']['t1_affected_precision'])*100:+.1f} pp` |",
        f"| **Task 1 `UNCHANGED/MOVED` Specificity** | `{a1['quality']['t1_unchanged_specificity']*100:.1f}%` (`{a1['quality']['tn_unchanged']}/{a1['quality']['gt_unchanged']}`) | `{a2['quality']['t1_unchanged_specificity']*100:.1f}%` (`{a2['quality']['tn_unchanged']}/{a2['quality']['gt_unchanged']}`) | `{ (a2['quality']['t1_unchanged_specificity']-a1['quality']['t1_unchanged_specificity'])*100:+.1f} pp` |",
        f"| **Hallucinated `INV-*` IDs** | `{a1['quality']['hallucinated_inv_count']}` | `{a2['quality']['hallucinated_inv_count']}` | `{a2['quality']['hallucinated_inv_count'] - a1['quality']['hallucinated_inv_count']:+d}` |",
        f"| **Leaf-Level `needs_new_invariant` Accuracy** | `{a1['quality']['leaf_needs_new_accuracy']*100:.1f}%` (`{a1['quality']['leaf_needs_new_matches']}/{a1['ok_count']}`) | `{a2['quality']['leaf_needs_new_accuracy']*100:.1f}%` (`{a2['quality']['leaf_needs_new_matches']}/{a2['ok_count']}`) | `{ (a2['quality']['leaf_needs_new_accuracy']-a1['quality']['leaf_needs_new_accuracy'])*100:+.1f} pp` |",
        "",
        "## 2. Deterministic Wall-Time Split & Hard Phase 0 Triage-Time Gate (`D1140` / `Opus C5 & R2-6`)",
        "",
        "| Arm | `triage` (s / %) | `authoring` (s / %) | `gates` (in-harness) | E2E `triage` Share (`24.4%` gates) | E2E `triage` Share (`39.4%` gates) |",
        "| :--- | ---: | ---: | ---: | ---: | ---: |",
        f"| **`A1_current_curator`** | `{a1['sum_triage_sec']:.1f}s` (`{a1['raw_triage_share']*100:.1f}%`) | `{a1['sum_authoring_sec']:.1f}s` (`{a1['raw_authoring_share']*100:.1f}%`) | `{a1['sum_gates_sec']:.1f}s` | `{a1['e2e_triage_share_at_24pct_gates']*100:.1f}%` | `{a1['e2e_triage_share_at_39pct_gates']*100:.1f}%` |",
        f"| **`A2_worklist_bundle`** | `{a2['sum_triage_sec']:.1f}s` (`{a2['raw_triage_share']*100:.1f}%`) | `{a2['sum_authoring_sec']:.1f}s` (`{a2['raw_authoring_share']*100:.1f}%`) | `{a2['sum_gates_sec']:.1f}s` | **`{a2['e2e_triage_share_at_24pct_gates']*100:.1f}%`** | **`{a2['e2e_triage_share_at_39pct_gates']*100:.1f}%`** |",
        "",
        f"- **Locked Phase 0 Gate Threshold (`D1140`):** Remaining `A2_worklist_bundle` triage share `>= {gate['threshold']*100:.0f}%`.",
        f"- **Gate Verdict:** **`{gate['verdict']}`** — {gate['explanation']}",
        "",
        "## 3. Stratified Breakdown by Leaf Size Bucket (`small` / `medium` / `large`)",
        "",
        "| Size Bucket | `A1` Mean Wall | `A2` Mean Wall (`Delta`) | `A1` Tools | `A2` Tools (`Delta`) | `A2` Raw Triage % | `A1` → `A2` Linked Cov | `A1` → `A2` Aff Recall |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for bname in ("small", "medium", "large"):
        b = report["by_size_bucket"].get(bname)
        if not b:
            continue
        ba1 = b["A1_current_curator"]
        ba2 = b["A2_worklist_bundle"]
        lines.append(
            f"| **`{bname}`** | `{ba1['mean_wall_sec']:.1f}s` | `{ba2['mean_wall_sec']:.1f}s` ({pct_delta(ba1['mean_wall_sec'], ba2['mean_wall_sec'])}) | "
            f"`{ba1['mean_tool_calls']:.1f}` | `{ba2['mean_tool_calls']:.1f}` ({pct_delta(ba1['mean_tool_calls'], ba2['mean_tool_calls'])}) | "
            f"`{ba2['raw_triage_share']*100:.1f}%` | `{ba1['quality']['linked_coverage']*100:.0f}%` → `{ba2['quality']['linked_coverage']*100:.0f}%` | "
            f"`{ba1['quality']['t1_affected_recall']*100:.0f}%` → `{ba2['quality']['t1_affected_recall']*100:.0f}%` |"
        )

    lines.extend([
        "",
        "## 4. Per-Leaf Detail (Mean Across Repeats)",
        "",
        "| Leaf | Bucket | `A1` Wall | `A2` Wall (`build`) | `A1` Tools | `A2` Tools | `A1`→`A2` Uncached Tok | `A1`→`A2` Cov | `A1`→`A2` Aff TP/GT |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for row in report["per_leaf"]:
        lines.append(
            f"| `{row['leaf_id']}` | `{row['size_bucket']}` | `{row['a1_wall_sec']:.1f}s` | `{row['a2_wall_sec']:.1f}s` (`{row['bundle_build_sec']:.1f}s`) | "
            f"`{row['a1_tools']:.1f}` | `{row['a2_tools']:.1f}` | `{row['a1_uncached']:,}` → `{row['a2_uncached']:,}` | "
            f"`{row['a1_cov']}` → `{row['a2_cov']}` | `{row['a1_aff']}` → `{row['a2_aff']}` |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Plan 002 Phase 0 A1 vs A2 Curator benchmark.")
    ap.add_argument("--slice", type=Path, default=DEFAULT_SLICE)
    ap.add_argument("--sandbox-root", type=Path, default=DEFAULT_SANDBOX_ROOT)
    ap.add_argument("--model", type=str, default=DEFAULT_MODEL)
    ap.add_argument("--repeats", type=int, default=2)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--timeout-sec", type=int, default=300)
    ap.add_argument("--max-retries", type=int, default=2)
    ap.add_argument("--run-name", type=str, default="20261202_phase0_a1_vs_a2_hydrogen")
    ap.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    args = ap.parse_args()

    slice_text = args.slice.read_text(encoding="utf-8")
    slice_sha = sha256_str(slice_text)
    slice_data = json.loads(slice_text)
    leaves = slice_data["leaves"]

    run_dir = DEFAULT_RUNS_DIR / args.run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    schema_path = run_dir / "curation_plan_schema.json"
    schema_path.write_text(json.dumps(CURATION_PLAN_SCHEMA, indent=2) + "\n", encoding="utf-8")

    # Prepare physically isolated A1/A2 workspaces + job list
    jobs: list[dict[str, Any]] = []
    prompt_hashes: dict[str, str] = {}
    for leaf in leaves:
        lid = leaf["leaf_id"]
        a1_dir, a2_dir = prepare_isolated_arm_workspaces(args.sandbox_root, lid)
        valid_live_invs = load_live_invs(a1_dir / "memory_repo")
        bundle_build_sec = float((leaf.get("bundle_preflight") or {}).get("bundle_build_sec", 0.0))
        for arm, wdir in (("A1_current_curator", a1_dir), ("A2_worklist_bundle", a2_dir)):
            ptxt = build_prompt(leaf, arm)
            prompt_hashes[f"{lid}:{arm}"] = sha256_str(ptxt)
            for rep in range(1, args.repeats + 1):
                jobs.append({
                    "leaf": leaf,
                    "arm": arm,
                    "rep": rep,
                    "work_dir": wdir,
                    "prompt_text": ptxt,
                    "valid_live_invs": valid_live_invs,
                    "bundle_build_sec": bundle_build_sec,
                })

    manifest = {
        "schema": "plan002-phase0-manifest/v1",
        "harness_version": HARNESS_VERSION,
        "model": args.model,
        "repeats": args.repeats,
        "concurrency": args.concurrency,
        "slice_path": str(args.slice.relative_to(PROJECT_ROOT)),
        "slice_sha256": slice_sha,
        "schema_sha256": sha256_str(schema_path.read_text(encoding="utf-8")),
        "prompt_hashes": prompt_hashes,
        "triage_gate_threshold": 0.25,
    }
    (run_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    print(f"Launching Plan 002 Phase 0: {len(jobs)} isolated agy calls ({len(leaves)} leaves x 2 arms x n={args.repeats}, concurrency={args.concurrency})")
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as ex:
        futs = [
            ex.submit(run_one_job, j, args.model, schema_path, run_dir, args.timeout_sec, args.max_retries)
            for j in jobs
        ]
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            results.append(res)
            tag = "OK" if res.get("ok") else "FAIL"
            if res.get("ok"):
                ws = res["wall_split_sec"]
                sc = res["scores"]
                print(
                    f"[{tag}] {res['leaf_id']:18s} | {res['arm']:19s} r{res['rep']} | "
                    f"wall={res['wall_sec']:5.1f}s (tri={ws['triage']:5.1f}s auth={ws['authoring']:5.1f}s) | "
                    f"tools={res['tool_calls']:2d} | uncached={res['uncached_io_tokens']:6d} | "
                    f"cov={sc['linked_covered_count']}/{sc['gt_linked_count']} aff={sc['tp_affected']}/{sc['gt_affected_count']} "
                    f"halluc={sc['hallucinated_inv_count']}"
                )
            else:
                print(f"[{tag}] {res['leaf_id']:18s} | {res['arm']:19s} r{res['rep']} | err={res.get('error')}")

    results.sort(key=lambda r: (r["leaf_id"], r["arm"], r["rep"]))
    by_arm = {arm: aggregate_arm([r for r in results if r["arm"] == arm]) for arm in ARMS}
    by_bucket: dict[str, dict[str, Any]] = {}
    for bname in ("small", "medium", "large"):
        brecs = [r for r in results if r.get("size_bucket") == bname]
        if brecs:
            by_bucket[bname] = {arm: aggregate_arm([r for r in brecs if r["arm"] == arm]) for arm in ARMS}

    per_leaf: list[dict[str, Any]] = []
    for leaf in leaves:
        lid = leaf["leaf_id"]
        a1_l = [r for r in results if r["leaf_id"] == lid and r["arm"] == "A1_current_curator" and r.get("ok")]
        a2_l = [r for r in results if r["leaf_id"] == lid and r["arm"] == "A2_worklist_bundle" and r.get("ok")]
        if not a1_l or not a2_l:
            continue
        gt_l = a1_l[0]["scores"]["gt_linked_count"]
        gt_a = a1_l[0]["scores"]["gt_affected_count"]
        per_leaf.append({
            "leaf_id": lid,
            "size_bucket": leaf["size_bucket"],
            "bundle_build_sec": round(a2_l[0]["bundle_build_sec"], 2),
            "a1_wall_sec": round(statistics.mean(r["wall_sec"] for r in a1_l), 2),
            "a2_wall_sec": round(statistics.mean(r["wall_sec"] for r in a2_l), 2),
            "a1_tools": round(statistics.mean(r["tool_calls"] for r in a1_l), 1),
            "a2_tools": round(statistics.mean(r["tool_calls"] for r in a2_l), 1),
            "a1_uncached": int(round(statistics.mean(r["uncached_io_tokens"] for r in a1_l))),
            "a2_uncached": int(round(statistics.mean(r["uncached_io_tokens"] for r in a2_l))),
            "a1_cov": f"{statistics.mean(r['scores']['linked_covered_count'] for r in a1_l):.1f}/{gt_l}",
            "a2_cov": f"{statistics.mean(r['scores']['linked_covered_count'] for r in a2_l):.1f}/{gt_l}",
            "a1_aff": f"{statistics.mean(r['scores']['tp_affected'] for r in a1_l):.1f}/{gt_a}",
            "a2_aff": f"{statistics.mean(r['scores']['tp_affected'] for r in a2_l):.1f}/{gt_a}",
        })

    a2_agg = by_arm["A2_worklist_bundle"]
    triage_raw = a2_agg.get("raw_triage_share", 0.0)
    triage_e2e_low = a2_agg.get("e2e_triage_share_at_39pct_gates", 0.0)
    triage_e2e_high = a2_agg.get("e2e_triage_share_at_24pct_gates", 0.0)
    threshold = 0.25
    if triage_e2e_low >= threshold:
        verdict = "PASS_CLEAR"
        explanation = (
            f"Remaining A2 triage share is {triage_raw*100:.1f}% raw and "
            f"{triage_e2e_low*100:.1f}%–{triage_e2e_high*100:.1f}% E2E-adjusted (even at 39.4% gate overhead), "
            f"clearing the >= 25% threshold — Phases 1–2 GPU training are justified."
        )
    elif triage_e2e_high >= threshold:
        verdict = "PASS_CONDITIONAL"
        explanation = (
            f"Remaining A2 triage share is {triage_raw*100:.1f}% raw "
            f"({triage_e2e_low*100:.1f}% at 39.4% gates, {triage_e2e_high*100:.1f}% at 24.4% gates) — "
            f"straddles the 25% bar depending on gate share; examine large-leaf stratification before scaling GPU spend."
        )
    else:
        verdict = "STOP_SHIP_ZERO_ML_A2"
        explanation = (
            f"Remaining A2 triage share is {triage_raw*100:.1f}% raw "
            f"({triage_e2e_low*100:.1f}%–{triage_e2e_high*100:.1f}% E2E-adjusted), below the 25% bar — "
            f"per Plan 002 Phase 0 stop rule, ship deterministic A2_worklist_bundle and stop Plan 002 ML."
        )

    report = {
        "schema": "plan002-phase0-report/v1",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "harness_version": HARNESS_VERSION,
        "model": args.model,
        "repeats": args.repeats,
        "leaf_count": len(leaves),
        "total_calls": len(results),
        "failed_calls": sum(1 for r in results if not r.get("ok")),
        "slice_sha256": slice_sha,
        "arms": by_arm,
        "by_size_bucket": by_bucket,
        "per_leaf": per_leaf,
        "phase0_triage_gate": {
            "threshold": threshold,
            "a2_raw_triage_share": triage_raw,
            "a2_e2e_triage_share_at_24pct_gates": triage_e2e_high,
            "a2_e2e_triage_share_at_39pct_gates": triage_e2e_low,
            "verdict": verdict,
            "explanation": explanation,
        },
        "records": [
            {k: v for k, v in r.items() if k != "plan"} for r in results
        ],
    }

    args.report_dir.mkdir(parents=True, exist_ok=True)
    out_json = args.report_dir / "phase0_a1_vs_a2_report.json"
    out_md = args.report_dir / "phase0_a1_vs_a2_report.md"
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    out_md.write_text(render_markdown(report), encoding="utf-8")
    print(f"\nWrote {out_json.relative_to(PROJECT_ROOT)} and {out_md.relative_to(PROJECT_ROOT)}")
    print(f"PHASE 0 GATE VERDICT: {verdict} — {explanation}")


if __name__ == "__main__":
    main()
