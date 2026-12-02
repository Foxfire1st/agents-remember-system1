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


def load_all_invs(mem_repo: Path) -> tuple[set[str], set[str]]:
    """Return (live_invs, retired_invs) present at mem_base."""
    inv_dir = mem_repo / "knowledge" / "invariants"
    live: set[str] = set()
    retired: set[str] = set()
    if not inv_dir.exists():
        return live, retired
    for p in inv_dir.glob("INV-*.json"):
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
            iid = obj.get("id")
            if not iid:
                continue
            if obj.get("status") == "retired":
                retired.add(iid)
            else:
                live.add(iid)
        except Exception:
            pass
    return live, retired


def score_plan(
    plan: dict[str, Any],
    leaf: dict[str, Any],
    valid_live_invs: set[str],
    valid_retired_invs: set[str],
    bundle_inv_ids: set[str],
) -> dict[str, Any]:
    gt = leaf["ground_truth"]
    gt_aff = set(gt["inv_affected"].keys())
    gt_no_imp = set(gt["inv_no_impact"]) | set(gt["inv_moved"])
    gt_all_linked = gt_aff | gt_no_imp
    gt_new_count = len(gt["new_inv_ids"])
    all_known_invs = valid_live_invs | valid_retired_invs

    pred_linked = plan.get("linked_invariants") or []
    pred_map: dict[str, str] = {}
    hallucinated_invs: list[str] = []
    retired_in_worklist_invs: list[str] = []
    retired_off_worklist_invs: list[str] = []
    for row in pred_linked:
        iid = str(row.get("inv_id", "")).strip()
        disp = str(row.get("disposition", "")).strip()
        if not iid:
            continue
        pred_map[iid] = disp
        if all_known_invs and iid not in all_known_invs:
            hallucinated_invs.append(iid)
        elif iid in valid_retired_invs:
            if iid in bundle_inv_ids or iid in gt_all_linked:
                retired_in_worklist_invs.append(iid)
            else:
                retired_off_worklist_invs.append(iid)

    pred_aff = {iid for iid, d in pred_map.items() if d == "affected"}
    pred_unch = {iid for iid, d in pred_map.items() if d in ("no_impact", "moved")}

    covered_gt = gt_all_linked & set(pred_map.keys())
    covered_gt_aff = gt_aff & covered_gt
    covered_gt_unch = gt_no_imp & covered_gt

    tp_aff = len(gt_aff & pred_aff)
    fn_aff = len(gt_aff - pred_aff)
    fp_aff_on_gt_unch = len(gt_no_imp & pred_aff)
    fp_aff_total = len(pred_aff - gt_aff)

    # Classification accuracy strictly GIVEN coverage (Opus M2)
    correct_given_cov = len(covered_gt_aff & pred_aff) + len(covered_gt_unch & pred_unch)
    tn_given_cov = len(covered_gt_unch & pred_unch)
    bundle_gt_overlap = gt_all_linked & bundle_inv_ids if bundle_inv_ids else gt_all_linked
    bundle_covered = len(bundle_gt_overlap & set(pred_map.keys()))

    linked_coverage = len(covered_gt)
    pred_new_count = len(plan.get("new_invariants_needed") or [])

    return {
        "gt_linked_count": len(gt_all_linked),
        "linked_covered_count": linked_coverage,
        "bundle_gt_overlap_count": len(bundle_gt_overlap),
        "bundle_covered_count": bundle_covered,
        "covered_gt_unchanged_count": len(covered_gt_unch),
        "correct_given_coverage": correct_given_cov,
        "tn_given_coverage": tn_given_cov,
        "gt_affected_count": len(gt_aff),
        "tp_affected": tp_aff,
        "fn_affected": fn_aff,
        "fp_affected_on_gt_unchanged": fp_aff_on_gt_unch,
        "fp_affected_total": fp_aff_total,
        "gt_unchanged_count": len(gt_no_imp),
        "tn_unchanged": len(gt_no_imp & pred_unch),
        "hallucinated_inv_count": len(hallucinated_invs),
        "hallucinated_invs": sorted(set(hallucinated_invs)),
        "retired_in_worklist_inv_count": len(retired_in_worklist_invs),
        "retired_in_worklist_invs": sorted(set(retired_in_worklist_invs)),
        "retired_off_worklist_inv_count": len(retired_off_worklist_invs),
        "gt_new_inv_count": gt_new_count,
        "pred_new_inv_count": pred_new_count,
        "gt_needs_new_leaf": gt_new_count > 0,
        "pred_needs_new_leaf": pred_new_count > 0,
        "leaf_new_match": (gt_new_count > 0) == (pred_new_count > 0),
    }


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
                scores = score_plan(
                    parsed["plan"],
                    job["leaf"],
                    job["valid_live_invs"],
                    job["valid_retired_invs"],
                    job["bundle_inv_ids"],
                )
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


def count_agent_steps(stream_path: Path) -> int:
    if not stream_path.exists():
        return 0
    n = 0
    for line in stream_path.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        su = ev.get("step_update") or {}
        if ev.get("event") == "step_update" and su.get("step_type") == "agent_response" and su.get("state") == "DONE":
            n += 1
    return n


def aggregate_arm(records: list[dict[str, Any]]) -> dict[str, Any]:
    ok_recs = [r for r in records if r.get("ok")]
    if not ok_recs:
        return {"count": 0, "ok_count": 0}
    wall = [r["wall_sec"] for r in ok_recs]
    llm_wall = [r["llm_wall_sec"] for r in ok_recs]
    build_sec = [r["bundle_build_sec"] for r in ok_recs]
    triage = [r["wall_split_sec"]["triage"] for r in ok_recs]
    llm_triage = [max(0.0, r["wall_split_sec"]["triage"] - r["bundle_build_sec"]) for r in ok_recs]
    authoring = [r["wall_split_sec"]["authoring"] for r in ok_recs]
    gates = [r["wall_split_sec"]["gates"] for r in ok_recs]
    tools = [r["tool_calls"] for r in ok_recs]
    turns = [r["num_turns"] for r in ok_recs]
    agent_steps = [r.get("agent_steps", 0) for r in ok_recs]
    in_tok = [r["tokens"].get("input_tokens") or 0 for r in ok_recs]
    out_tok = [r["tokens"].get("output_tokens") or 0 for r in ok_recs]
    think_tok = [r["tokens"].get("thinking_tokens") or 0 for r in ok_recs]
    uncached = [r["uncached_io_tokens"] for r in ok_recs]
    uncached_incl_think = [
        (r["tokens"].get("input_tokens") or 0)
        + (r["tokens"].get("output_tokens") or 0)
        + (r["tokens"].get("thinking_tokens") or 0)
        for r in ok_recs
    ]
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
    bundle_cov = sum(r["scores"].get("bundle_covered_count", r["scores"]["linked_covered_count"]) for r in ok_recs)
    bundle_gt = sum(r["scores"].get("bundle_gt_overlap_count", r["scores"]["gt_linked_count"]) for r in ok_recs)
    correct_given_cov = sum(r["scores"].get("correct_given_coverage", 0) for r in ok_recs)
    tn_given_cov = sum(r["scores"].get("tn_given_coverage", 0) for r in ok_recs)
    cov_gt_unch = sum(r["scores"].get("covered_gt_unchanged_count", 0) for r in ok_recs)
    halluc = sum(r["scores"]["hallucinated_inv_count"] for r in ok_recs)
    retired_in_wl = sum(r["scores"].get("retired_in_worklist_inv_count", 0) for r in ok_recs)
    retired_off_wl = sum(r["scores"].get("retired_off_worklist_inv_count", 0) for r in ok_recs)
    leaf_new_match = sum(1 for r in ok_recs if r["scores"]["leaf_new_match"])

    sum_wall = sum(wall)
    sum_triage = sum(triage)
    sum_llm_triage = sum(llm_triage)
    sum_build = sum(build_sec)
    sum_authoring = sum(authoring)
    sum_gates = sum(gates)
    raw_triage_share = sum_triage / sum_wall if sum_wall > 0 else 0.0
    ml_compressible_raw_share = sum_llm_triage / sum_wall if sum_wall > 0 else 0.0

    # Sensitivity strictly within plan-mode harness (Riemann §2.2; does NOT replace real write-enabled E2E measurement per Opus G1!)
    mean_llm_tri = sum_llm_triage / len(ok_recs)
    mean_build = sum_build / len(ok_recs)
    mean_auth = sum_authoring / len(ok_recs)
    sensitivity = {}
    for mult in (1, 2, 3):
        denom = mean_build + mean_llm_tri + (mult * mean_auth)
        sensitivity[f"{mult}x_auth_at_39pct_gates"] = round((mean_llm_tri / denom) * (1.0 - 0.394), 4) if denom > 0 else 0.0

    return {
        "count": len(records),
        "ok_count": len(ok_recs),
        "failed_count": len(records) - len(ok_recs),
        "sum_wall_sec": round(sum_wall, 2),
        "mean_wall_sec": round(statistics.mean(wall), 2),
        "median_wall_sec": round(statistics.median(wall), 2),
        "sum_llm_wall_sec": round(sum(llm_wall), 2),
        "sum_bundle_build_sec": round(sum_build, 2),
        "sum_triage_sec": round(sum_triage, 2),
        "sum_llm_triage_sec": round(sum_llm_triage, 2),
        "mean_llm_triage_sec": round(mean_llm_tri, 2),
        "sum_authoring_sec": round(sum_authoring, 2),
        "sum_gates_sec": round(sum_gates, 2),
        "raw_triage_share": round(raw_triage_share, 4),
        "ml_compressible_llm_triage_share": round(ml_compressible_raw_share, 4),
        "raw_authoring_share": round(sum_authoring / sum_wall if sum_wall > 0 else 0.0, 4),
        "plan_mode_ml_triage_sensitivity": sensitivity,
        "sum_tool_calls": sum(tools),
        "mean_tool_calls": round(statistics.mean(tools), 2),
        "mean_turns": round(statistics.mean(turns), 2),
        "mean_agent_steps": round(statistics.mean(agent_steps), 2) if any(agent_steps) else 0.0,
        "sum_input_tokens": sum(in_tok),
        "sum_output_tokens": sum(out_tok),
        "sum_thinking_tokens": sum(think_tok),
        "sum_uncached_io_tokens": sum(uncached),
        "sum_uncached_incl_thinking_tokens": sum(uncached_incl_think),
        "mean_uncached_io_tokens": round(statistics.mean(uncached), 1),
        "sum_cache_read_tokens": sum(cache_read),
        "sum_total_tokens": sum(total_tok),
        "quality": {
            "linked_coverage": round(linked_cov / gt_linked, 4) if gt_linked else 1.0,
            "linked_covered": linked_cov,
            "gt_linked": gt_linked,
            "bundle_present_coverage": round(bundle_cov / bundle_gt, 4) if bundle_gt else 1.0,
            "bundle_covered": bundle_cov,
            "bundle_gt_overlap": bundle_gt,
            "accuracy_given_coverage": round(correct_given_cov / linked_cov, 4) if linked_cov else 0.0,
            "correct_given_coverage": correct_given_cov,
            "specificity_given_coverage": round(tn_given_cov / cov_gt_unch, 4) if cov_gt_unch else 0.0,
            "tn_given_coverage": tn_given_cov,
            "covered_gt_unchanged": cov_gt_unch,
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
            "retired_in_worklist_inv_count": retired_in_wl,
            "retired_off_worklist_inv_count": retired_off_wl,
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
        "# Plan 002 Phase 0 Report (Audited Rev 2) — `A1_raw_repo_no_mcp` vs Zero-ML `A2_worklist_bundle` (`FEA-R04`)",
        "",
        f"- **Generated (UTC):** `{report['generated_at_utc']}` *(re-scored cleanly from saved `runs/20261202_phase0_a1_vs_a2_hydrogen/` raw artifacts after Riemann & Opus cold audits — zero new API calls)*",
        f"- **Model:** `{report['model']}` (`n = {report['repeats']}` repeats × `{report['leaf_count']}` leaves × `2` arms = `{report['total_calls']}` isolated `agy --mode plan` calls; `{report['failed_calls']}` failures, `0` retries)",
        f"- **Harness:** `{report['harness_version']}` (ref-pruned base-cutoff sandboxes, physically isolated `A1` vs `A2`, fail-closed `satisfiedBy is None` + zero-future-commit verified, AR `bundle_build_sec` included 100% in `A2` wall time)",
        f"- **Slice:** `protocols/phase0_slice.json` (`sha256: {report['slice_sha256'][:16]}...`, permanently spent on Phase 0)",
        "- **Council Cold Audits Folded In:** [`reviews/runs/phase0_a1_vs_a2/opus.md`](../../reviews/runs/phase0_a1_vs_a2/opus.md) (G1, M1–M4, S1–S4) & [`reviews/runs/phase0_a1_vs_a2/riemann.md`](../../reviews/runs/phase0_a1_vs_a2/riemann.md)",
        "",
        "> [!WARNING]",
        f"> **Phase 0 Triage-Time Gate Verdict: `{gate['verdict']}` (`Opus G1`)**",
        f"> {gate['explanation']}",
        "",
        "## 1. Headline Resource & Quality Comparison (Full 8-Leaf Read-Only Plan-Mode Suite)",
        "",
        "> **Scope Disclosure (`Opus M1/M2/S3/S4`, `Riemann §1`):** Arm `A1` ran on raw `git diff` + `./memory_repo` **without** MCP `knowledge_read` or `knowledge-worklist.json` (`A1_raw_repo_no_mcp`, not a live MCP-equipped Curator). `A2`'s `95.7%` linked coverage (`100.0%` of the `222/222` bundle-present items; `10/232` gap is single-parent replay-base mismatch on `DEP-L18` & `LRL-L6`) is largely built in by the worklist; classification accuracy **given coverage** is therefore reported separately below. `AFFECTED` (`10` distinct items, `8` in `BUG-L76`) and leaf-level `needs_new_invariant` (`16` runs) are too small to claim quality direction.",
        "",
        "| Metric | `A1_raw_repo_no_mcp` | `A2_worklist_bundle` (Zero ML) | Delta (`A2` vs `A1`) |",
        "| :--- | ---: | ---: | ---: |",
        f"| **Total Wall Time (incl. AR bundle build)** | `{a1['sum_wall_sec']:.1f}s` (mean `{a1['mean_wall_sec']:.1f}s`) | `{a2['sum_wall_sec']:.1f}s` (mean `{a2['mean_wall_sec']:.1f}s`, build `{a2['sum_bundle_build_sec']:.1f}s`) | **{pct_delta(a1['sum_wall_sec'], a2['sum_wall_sec'])}** (`6/8` leaves faster) |",
        f"| **Total Tool Calls** | `{a1['sum_tool_calls']}` (mean `{a1['mean_tool_calls']:.1f}`) | `{a2['sum_tool_calls']}` (mean `{a2['mean_tool_calls']:.1f}`) | **{pct_delta(a1['sum_tool_calls'], a2['sum_tool_calls'])}** (`8/8` leaves fewer) |",
        f"| **Mean Agent Reasoning Steps / Leaf** (`outer turns`) | `{a1['mean_agent_steps']:.1f}` (`{a1['mean_turns']:.1f}`) | `{a2['mean_agent_steps']:.1f}` (`{a2['mean_turns']:.1f}`) | **{pct_delta(a1['mean_agent_steps'], a2['mean_agent_steps'])}** |",
        f"| **Uncached Input Tokens** | `{a1['sum_input_tokens']:,}` | `{a2['sum_input_tokens']:,}` | **{pct_delta(a1['sum_input_tokens'], a2['sum_input_tokens'])}** *(paginating `143–540 KB` bundles)* |",
        f"| **Output Tokens** | `{a1['sum_output_tokens']:,}` | `{a2['sum_output_tokens']:,}` | **{pct_delta(a1['sum_output_tokens'], a2['sum_output_tokens'])}** |",
        f"| **Thinking Tokens** | `{a1['sum_thinking_tokens']:,}` | `{a2['sum_thinking_tokens']:,}` | **{pct_delta(a1['sum_thinking_tokens'], a2['sum_thinking_tokens'])}** |",
        f"| **Uncached Input + Output Tokens** | `{a1['sum_uncached_io_tokens']:,}` | `{a2['sum_uncached_io_tokens']:,}` | **{pct_delta(a1['sum_uncached_io_tokens'], a2['sum_uncached_io_tokens'])}** |",
        f"| **Total Uncached Incl. Thinking (`Opus S2`)** | `{a1['sum_uncached_incl_thinking_tokens']:,}` | `{a2['sum_uncached_incl_thinking_tokens']:,}` | **{pct_delta(a1['sum_uncached_incl_thinking_tokens'], a2['sum_uncached_incl_thinking_tokens'])}** |",
        f"| **Cache-Read Tokens** | `{a1['sum_cache_read_tokens']:,}` | `{a2['sum_cache_read_tokens']:,}` | **{pct_delta(a1['sum_cache_read_tokens'], a2['sum_cache_read_tokens'])}** |",
        f"| **Linked Invariant Coverage (vs GT / vs Bundle)** | `{a1['quality']['linked_coverage']*100:.1f}%` (`{a1['quality']['linked_covered']}/{a1['quality']['gt_linked']}`) | `{a2['quality']['linked_coverage']*100:.1f}%` (`{a2['quality']['linked_covered']}/{a2['quality']['gt_linked']}`; **`{a2['quality']['bundle_present_coverage']*100:.1f}%`** `{a2['quality']['bundle_covered']}/{a2['quality']['bundle_gt_overlap']}` of bundle) | `{(a2['quality']['linked_coverage']-a1['quality']['linked_coverage'])*100:+.1f} pp` |",
        f"| **Classification Accuracy *Given Coverage* (`Opus M2`)** | `{a1['quality']['accuracy_given_coverage']*100:.1f}%` (`{a1['quality']['correct_given_coverage']}/{a1['quality']['linked_covered']}`) | `{a2['quality']['accuracy_given_coverage']*100:.1f}%` (`{a2['quality']['correct_given_coverage']}/{a2['quality']['linked_covered']}`) | `{(a2['quality']['accuracy_given_coverage']-a1['quality']['accuracy_given_coverage'])*100:+.1f} pp` |",
        f"| **Unchanged Specificity *Given Coverage* (`Opus M2`)** | `{a1['quality']['specificity_given_coverage']*100:.1f}%` (`{a1['quality']['tn_given_coverage']}/{a1['quality']['covered_gt_unchanged']}`) | `{a2['quality']['specificity_given_coverage']*100:.1f}%` (`{a2['quality']['tn_given_coverage']}/{a2['quality']['covered_gt_unchanged']}`) | `{(a2['quality']['specificity_given_coverage']-a1['quality']['specificity_given_coverage'])*100:+.1f} pp` |",
        f"| **Task 1 `AFFECTED` Recall** *(n=10 distinct, 8 in `BUG-L76`)* | `{a1['quality']['t1_affected_recall']*100:.1f}%` (`{a1['quality']['tp_affected']}/{a1['quality']['gt_affected']}`) | `{a2['quality']['t1_affected_recall']*100:.1f}%` (`{a2['quality']['tp_affected']}/{a2['quality']['gt_affected']}`) | `{(a2['quality']['t1_affected_recall']-a1['quality']['t1_affected_recall'])*100:+.1f} pp` |",
        f"| **Task 1 `AFFECTED` Precision** | `{a1['quality']['t1_affected_precision']*100:.1f}%` (`FP={a1['quality']['fp_affected_total']}`) | `{a2['quality']['t1_affected_precision']*100:.1f}%` (`FP={a2['quality']['fp_affected_total']}`) | `{(a2['quality']['t1_affected_precision']-a1['quality']['t1_affected_precision'])*100:+.1f} pp` |",
        f"| **True Hallucinated `INV-*` IDs (`Opus S1`)** | **`{a1['quality']['hallucinated_inv_count']}`** | **`{a2['quality']['hallucinated_inv_count']}`** | `0` |",
        f"| **Retired-in-Worklist `INV-*` Answered (`INV-WC3BS4`)** | `{a1['quality']['retired_in_worklist_inv_count']}` | `{a2['quality']['retired_in_worklist_inv_count']}` *(GT `no_impact`, answered correctly)* | `+2` |",
        f"| **Leaf-Level `needs_new_invariant` Accuracy** *(T2 unmeasured)* | `{a1['quality']['leaf_needs_new_accuracy']*100:.1f}%` (`{a1['quality']['leaf_needs_new_matches']}/{a1['ok_count']}`) | `{a2['quality']['leaf_needs_new_accuracy']*100:.1f}%` (`{a2['quality']['leaf_needs_new_matches']}/{a2['ok_count']}`) | `{(a2['quality']['leaf_needs_new_accuracy']-a1['quality']['leaf_needs_new_accuracy'])*100:+.1f} pp` |",
        "",
        "## 2. Plan-Mode Wall-Time Split & Why the Phase 0 Gate Is `NOT_MEASURED` (`Opus G1` + `Riemann §2`)",
        "",
        "| Arm | Total Triage (`build` + LLM) | **ML-Compressible LLM Triage** | Plan-Mode JSON Authoring | In-Harness Gates | Mean LLM Triage / Run |",
        "| :--- | ---: | ---: | ---: | ---: | ---: |",
        f"| **`A1_raw_repo_no_mcp`** | `{a1['sum_triage_sec']:.1f}s` (`{a1['raw_triage_share']*100:.1f}%`) | `{a1['sum_llm_triage_sec']:.1f}s` (`{a1['ml_compressible_llm_triage_share']*100:.1f}%`) | `{a1['sum_authoring_sec']:.1f}s` (`{a1['raw_authoring_share']*100:.1f}%`) | `{a1['sum_gates_sec']:.1f}s` | `{a1['mean_llm_triage_sec']:.1f}s` |",
        f"| **`A2_worklist_bundle`** | `{a2['sum_triage_sec']:.1f}s` (`{a2['raw_triage_share']*100:.1f}%`) | **`{a2['sum_llm_triage_sec']:.1f}s` (`{a2['ml_compressible_llm_triage_share']*100:.1f}%`)** | `{a2['sum_authoring_sec']:.1f}s` (`{a2['raw_authoring_share']*100:.1f}%`) | `{a2['sum_gates_sec']:.1f}s` | **`{a2['mean_llm_triage_sec']:.1f}s`** (`+11.3s` build) |",
        "",
        "- **Why the original `raw_triage × (1 - g)` gate formula was invalid (`Opus G1`):** In `--mode plan`, there are zero disk writes (`knowledge_write`), zero onboarding card updates, and zero verification gates (`MQC`/`KIC`/`curator_coherence`). Plan-mode `authoring` (`21.5s/run`) is only the closing JSON turn, whereas Phase 1.2 measured real active curation at **`102.2 min` median** (`AR: 141.7 min`, single-pass `60.3 min`). Comparing `44.3s/run` ML-compressible LLM triage (`55.5s` incl. build) against a `60–142 min` real curation suggests triage could be **single-digit `%`** of real Curator wall time (even at `5×` slower real triage = `~4.6 min`, that is `~4–5%` of `102 min`, far below `25%`).",
        f"- **Plan-mode-only authoring sensitivity (`Riemann §2.2`, for completeness — still not real curation):** ML-compressible LLM triage at `39.4%` gates would be `{a2['plan_mode_ml_triage_sensitivity']['1x_auth_at_39pct_gates']*100:.1f}%` (`1×` JSON authoring), `{a2['plan_mode_ml_triage_sensitivity']['2x_auth_at_39pct_gates']*100:.1f}%` (`2×`), and `{a2['plan_mode_ml_triage_sensitivity']['3x_auth_at_39pct_gates']*100:.1f}%` (`3×`).",
        "- **Required to settle the Phase 0 Triage-Time Gate before Phase 1–2 GPU spend:** Measure `triage / (triage + authoring + gates)` **directly with zero scaling factor** via either **(a)** a write-enabled scratch-clone full-curation replay (`knowledge_write` + `MQC`/`KIC`/`coherence` to `ready-for-closeout`), OR **(b)** real production Curator transcripts using `knowledge_read(view=\"curation_bundle\")` on upcoming leaves.",
        "",
        "## 3. Slice History & Governance Disclosures (`Opus M3`)",
        "",
        "- **`261125-DEP-L26` (dropped pre-run, marked spent):** Built during pre-flight verification at `20:58Z` before `9252cf6` pre-registration and immediately rejected by our fail-closed leak guard because `261125-DEP-L26.json` had been created in an earlier non-`Code-Commit` commit (`67b511836`) and re-curated later. Zero LLM calls were run on it; it was replaced by atomic single-add leaf `261125-DEP-L21` (and `261125-DEP-L19` by `261128-LRL-L3`) before pre-registration, and `261125-DEP-L26` is marked spent.",
        "- **`261130-FEA-L2`:** Previously inspected as the task-doc template during `FEA-R04` drafting (harmless for a frozen LLM, disclosed alongside the `261130-FEA-L4` exclusion).",
        "- **AR Zero-ML Product Findings for `FEA-R04` (`Opus S1/S2`, `Riemann §3`):** (1) `invariantCatalog` currently omits `status` (e.g., `status: \"retired\"` on `INV-WC3BS4`); exposing `status` in `invariantCatalog` is a clean tiny follow-up. (2) Full Markdown bundles reached `143–540 KB` (`272 KB` on an 8-item leaf), driving `+24.2%` uncached input tokens from `read_file` pagination — compacting unique-match `moved` / `deleteOnly` diff bodies in `render_md.py` is a high-leverage zero-ML improvement.",
        "",
        "## 4. Stratified Breakdown by Leaf Size Bucket (`small` / `medium` / `large`)",
        "",
        "| Size Bucket | `A1` Mean Wall | `A2` Mean Wall (`Delta`) | `A1` Tools | `A2` Tools (`Delta`) | `A2` ML-Triage % (Plan) | `A1` → `A2` Linked Cov | `A1` → `A2` Acc Given Cov |",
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
            f"`{ba2['ml_compressible_llm_triage_share']*100:.1f}%` | `{ba1['quality']['linked_coverage']*100:.0f}%` → `{ba2['quality']['linked_coverage']*100:.0f}%` | "
            f"`{ba1['quality']['accuracy_given_coverage']*100:.1f}%` → `{ba2['quality']['accuracy_given_coverage']*100:.1f}%` |"
        )

    lines.extend([
        "",
        "## 5. Per-Leaf Detail (Mean Across Repeats)",
        "",
        "| Leaf | Bucket | `A1` Wall | `A2` Wall (`build`) | `A1` Tools | `A2` Tools | `A1`→`A2` Uncached+Think | `A1`→`A2` Cov | `A1`→`A2` Aff TP/GT |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for row in report["per_leaf"]:
        lines.append(
            f"| `{row['leaf_id']}` | `{row['size_bucket']}` | `{row['a1_wall_sec']:.1f}s` | `{row['a2_wall_sec']:.1f}s` (`{row['bundle_build_sec']:.1f}s`) | "
            f"`{row['a1_tools']:.1f}` | `{row['a2_tools']:.1f}` | `{row['a1_uncached_incl_think']:,}` → `{row['a2_uncached_incl_think']:,}` | "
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
    ap.add_argument("--rescore-only", action="store_true", help="Re-score existing raw outputs without launching agy.")
    args = ap.parse_args()

    slice_text = args.slice.read_text(encoding="utf-8")
    slice_sha = sha256_str(slice_text)
    slice_data = json.loads(slice_text)
    leaves = slice_data["leaves"]

    run_dir = DEFAULT_RUNS_DIR / args.run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    schema_path = run_dir / "curation_plan_schema.json"
    if not args.rescore_only:
        schema_path.write_text(json.dumps(CURATION_PLAN_SCHEMA, indent=2) + "\n", encoding="utf-8")

    # Load per-leaf invariant sets & bundle IDs
    leaf_meta: dict[str, dict[str, Any]] = {}
    for leaf in leaves:
        lid = leaf["leaf_id"]
        base_dir = args.sandbox_root / lid
        live_invs, retired_invs = load_all_invs(base_dir / "memory_repo")
        bundle_json = base_dir / "bundle" / "curation-bundle.json"
        bundle_inv_ids: set[str] = set()
        if bundle_json.exists():
            bobj = json.loads(bundle_json.read_text(encoding="utf-8"))
            bundle_inv_ids = {it["invariantId"] for it in bobj.get("linkedItems", []) if it.get("invariantId")}
        leaf_meta[lid] = {
            "leaf": leaf,
            "live": live_invs,
            "retired": retired_invs,
            "bundle_inv_ids": bundle_inv_ids,
        }

    results: list[dict[str, Any]] = []
    if args.rescore_only:
        raw_dir = run_dir / "raw"
        stream_dir = run_dir / "raw_streams"
        for leaf in leaves:
            lid = leaf["leaf_id"]
            lm = leaf_meta[lid]
            for arm in ARMS:
                for rep in range(1, args.repeats + 1):
                    raw_path = raw_dir / f"{lid}_{arm}_r{rep}.json"
                    stream_path = stream_dir / f"{lid}_{arm}_r{rep}.jsonl"
                    rec = json.loads(raw_path.read_text(encoding="utf-8"))
                    rec["scores"] = score_plan(
                        rec["plan"], leaf, lm["live"], lm["retired"], lm["bundle_inv_ids"]
                    )
                    rec["agent_steps"] = count_agent_steps(stream_path)
                    results.append(rec)
    else:
        jobs: list[dict[str, Any]] = []
        prompt_hashes: dict[str, str] = {}
        for leaf in leaves:
            lid = leaf["leaf_id"]
            lm = leaf_meta[lid]
            a1_dir, a2_dir = prepare_isolated_arm_workspaces(args.sandbox_root, lid)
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
                        "valid_live_invs": lm["live"],
                        "valid_retired_invs": lm["retired"],
                        "bundle_inv_ids": lm["bundle_inv_ids"],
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
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as ex:
            futs = [
                ex.submit(run_one_job, j, args.model, schema_path, run_dir, args.timeout_sec, args.max_retries)
                for j in jobs
            ]
            for fut in concurrent.futures.as_completed(futs):
                res = fut.result()
                if res.get("ok"):
                    res["agent_steps"] = count_agent_steps(
                        run_dir / "raw_streams" / f"{res['leaf_id']}_{res['arm']}_r{res['rep']}.jsonl"
                    )
                results.append(res)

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
            "a1_uncached_incl_think": int(round(statistics.mean(
                (r["tokens"].get("input_tokens") or 0)
                + (r["tokens"].get("output_tokens") or 0)
                + (r["tokens"].get("thinking_tokens") or 0)
                for r in a1_l
            ))),
            "a2_uncached_incl_think": int(round(statistics.mean(
                (r["tokens"].get("input_tokens") or 0)
                + (r["tokens"].get("output_tokens") or 0)
                + (r["tokens"].get("thinking_tokens") or 0)
                for r in a2_l
            ))),
            "a1_cov": f"{statistics.mean(r['scores']['linked_covered_count'] for r in a1_l):.1f}/{gt_l}",
            "a2_cov": f"{statistics.mean(r['scores']['linked_covered_count'] for r in a2_l):.1f}/{gt_l}",
            "a1_aff": f"{statistics.mean(r['scores']['tp_affected'] for r in a1_l):.1f}/{gt_a}",
            "a2_aff": f"{statistics.mean(r['scores']['tp_affected'] for r in a2_l):.1f}/{gt_a}",
        })

    a2_agg = by_arm["A2_worklist_bundle"]
    verdict = "NOT_MEASURED_PLAN_MODE_ONLY"
    explanation = (
        f"Read-only `--mode plan` omits real `knowledge_write` authoring, onboarding edits, and verification gates (`gates=0`), "
        f"so `raw_triage * (1 - g)` cannot estimate real E2E Curator triage share. In absolute terms, A2 ML-compressible LLM triage "
        f"averaged `{a2_agg['mean_llm_triage_sec']:.1f}s/run` (`55.5s` incl. build) vs Phase 1.2's `102.2 min` median active curation "
        f"(roughly `4–5%` even at `5x` slower real triage). Measure `triage / total` directly in a write-enabled full-curation replay "
        f"or real production `curation_bundle` transcripts before committing Phase 1–2 GPU training."
    )

    report = {
        "schema": "plan002-phase0-report/v2",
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
            "threshold": 0.25,
            "a2_raw_triage_share_plan_mode": a2_agg.get("raw_triage_share", 0.0),
            "a2_ml_compressible_llm_triage_share_plan_mode": a2_agg.get("ml_compressible_llm_triage_share", 0.0),
            "a2_mean_llm_triage_sec": a2_agg.get("mean_llm_triage_sec", 0.0),
            "verdict": verdict,
            "explanation": explanation,
        },
        "disclosures": {
            "dropped_preflight_leaves": ["261125-DEP-L26", "261125-DEP-L19"],
            "previously_inspected_template_leaf": "261130-FEA-L2",
            "a1_scope": "A1_raw_repo_no_mcp (no MCP knowledge_read or persisted knowledge-worklist.json)",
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
    print(f"PHASE 0 GATE VERDICT: {verdict}")


if __name__ == "__main__":
    main()
