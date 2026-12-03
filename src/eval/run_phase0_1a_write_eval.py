#!/usr/bin/env python3
"""
Plan 002 Phase 0 Option 1a — Write-Enabled Full-Curation Replay Benchmark.

Directly measures real end-to-end curation phase breakdown
(`bundle_build`, `triage`, `authoring`, `gates`) with ZERO scaling-factor
assumptions on post-FEA-R05 AR (`A2_fea_r05_full`) using production Curator
model `gemini-4-neon-high` across 3 size-stratified already-spent Phase 0 leaves
(`261125-DEP-L21`, `261128-LRL-L3`, `261112-BUG-L76`) x 2 seeds = 6 write-enabled runs.

Every run operates inside a fresh, ref-pruned, writable `/tmp/phase0_1a_sandboxes/`
workspace and executes REAL AR curation commands (`knowledge-ingest --commit`,
onboarding card edits, `knowledge-worklist`, `knowledge-validate`) until:
  - AR's real `evaluate_leaf_gate` passes (`state == "pass"`, `openItemCount == 0`,
    `violationCount == 0`, `findingCount == 0`), AND
  - `code_repo` remains clean (`git status --porcelain == ""`, `HEAD == code_head`).

Post-run, the harness independently executes AR's real `evaluate_leaf_gate` via the
serving venv, checks `code_repo` cleanliness and workspace boundaries, and scores
both timing shares (Dual-Definition A: exact per-turn tool-class attribution;
Dual-Definition B: time-to-first-write milestone; plus exact command-type wall breakdown)
and real history-file triage accuracy.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import random
import re
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_phase0_1a_sandboxes import (  # noqa: E402
    DEFAULT_AR_BIN,
    DEFAULT_CODE_REPO,
    DEFAULT_SANDBOX_ROOT,
    DEFAULT_SLICE_OUT,
    materialize_writable_run_workspace,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_AR_PYTHON = DEFAULT_CODE_REPO / "mcp" / ".venv" / "bin" / "python"
DEFAULT_RUNS_DIR = PROJECT_ROOT / "runs"
DEFAULT_REPORT_DIR = PROJECT_ROOT / "reports" / "phase0_1a"

HARNESS_VERSION = "run_phase0_1a_write_eval/v1.2"
DEFAULT_MODEL = "gemini-4-neon-high"
DEFAULT_EFFORT = "high"
ARM_NAME = "A2_fea_r05_full"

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
}

FINAL_SUMMARY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "leaf_id": {"type": "string"},
        "worklist_open_items": {"type": "integer"},
        "validator_ok": {"type": "boolean"},
        "invariants_updated": {"type": "array", "items": {"type": "string"}},
        "invariants_created_count": {"type": "integer"},
        "onboarding_cards_edited": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
    },
    "required": [
        "leaf_id",
        "worklist_open_items",
        "validator_ok",
        "invariants_updated",
        "invariants_created_count",
        "onboarding_cards_edited",
        "summary",
    ],
}

_WRITE_SHELL_RE = re.compile(
    r"(write_text\s*\(|write_bytes\s*\(|json\.dump\s*\(|open\([^)]*['\"][wax+]|"
    r"\bsed\s+-i\b|\btee\s+|\bcp\s+|\bmv\s+|\brm\s+|[^2]>\s*\./|>>\s*\./|cat\s*<<)",
    re.IGNORECASE,
)


def extract_tool_params(tool_info: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(tool_info, dict):
        return {}
    params = tool_info.get("parameters")
    if isinstance(params, dict):
        return params
    return tool_info


def extract_cmd_str(tool_info: dict[str, Any] | None) -> str:
    params = extract_tool_params(tool_info)
    for k in ("CommandLine", "command", "cmd"):
        v = params.get(k)
        if isinstance(v, str) and v.strip():
            return v
    return ""


def classify_write_eval_tool(
    tool_name: str,
    tool_info: dict[str, Any] | None = None,
    last_shell_class: str = "triage",
) -> tuple[str, bool, str]:
    """
    Return `(phase_class, is_mutating_milestone, sublabel)` for one tool invocation (`v1.2`).

    Fixes all 3 Riemann cold-audit bugs from `v1.1`:
    1. Checks AR gate/commit subcommands BEFORE `--help` (avoids chained `--help` stealing 40s validate calls).
    2. Detects AR subcommands inside Python `subprocess.run(["agents-remember", "knowledge-validate", ...])`.
    3. Detects 500-char truncated (`…`) mutating heredocs / validation scripts via CommandLine + tool output.
    """
    tn = (tool_name or "").lower()
    if tn == "update_steps":
        return "bookkeeping", False, "update_steps"
    if tn == "manage_task":
        return last_shell_class, False, f"manage_task({last_shell_class})"
    if tn in GATE_TOOLS or any(k in tn for k in ("quality_check", "integrity_check", "coherence")):
        return "gates", False, tn
    if tn in AUTHORING_TOOLS or any(k in tn for k in ("write_file", "edit_file", "replace_file", "knowledge_write")):
        return "authoring", True, tn
    if tn in TRIAGE_TOOLS or any(k in tn for k in ("read", "grep", "find", "list", "search", "view", "glob")):
        params = extract_tool_params(tool_info)
        pstr = str(params.get("Path") or params.get("AbsolutePath") or "").lower()
        if "curator_docs/" in pstr:
            return "triage", False, "read_curator_docs"
        return "triage", False, tn

    cmd = extract_cmd_str(tool_info)
    cmd_l = cmd.lower()
    out_s = str((tool_info or {}).get("output") or "")
    out_l = out_s.lower()
    is_truncated_cmd = cmd.rstrip().endswith("…") or cmd.rstrip().endswith("...")

    # 1. Check AR gate/commit invocations ANYWHERE in command (direct CLI OR python subprocess list!) BEFORE --help!
    has_ar_bin = "agents-remember" in cmd_l
    if has_ar_bin:
        # Only treat as pure --help if NO actual AR subcommand is invoked with operational flags
        if "knowledge-ingest" in cmd_l and "--help" not in cmd_l.split("knowledge-ingest", 1)[1][:30]:
            if "--commit" in cmd_l:
                return "authoring", True, "ar_knowledge_ingest_commit"
            return "gates", True, "ar_knowledge_ingest_dryrun"
        if "knowledge-validate" in cmd_l and "--help" not in cmd_l.split("knowledge-validate", 1)[1][:30]:
            return "gates", False, "ar_knowledge_validate"
        if "knowledge-worklist" in cmd_l and "--help" not in cmd_l.split("knowledge-worklist", 1)[1][:30]:
            return "gates", False, "ar_knowledge_worklist"
        if "knowledge-format" in cmd_l and "--help" not in cmd_l.split("knowledge-format", 1)[1][:30]:
            if "--check" in cmd_l:
                return "gates", False, "ar_knowledge_format_check"
            return "authoring", True, "ar_knowledge_format_write"
        if "memory-citations" in cmd_l and "--help" not in cmd_l.split("memory-citations", 1)[1][:30]:
            if "--fix" in cmd_l:
                return "authoring", True, "ar_memory_citations_fix"
            return "gates", False, "ar_memory_citations_check"
        if "knowledge-routes" in cmd_l and "--help" not in cmd_l.split("knowledge-routes", 1)[1][:30]:
            return "gates", False, "ar_knowledge_routes"
        if "memory-briefs" in cmd_l and "--help" not in cmd_l.split("memory-briefs", 1)[1][:30]:
            return "authoring", True, "ar_memory_briefs"
        if "--help" in cmd_l:
            return "triage", False, "ar_help"

    if "pytest" in cmd_l:
        return "gates", False, "pytest"

    # 2. Explicit mutating shell/python commands
    if _WRITE_SHELL_RE.search(cmd):
        if "reference" in cmd_l or "anchor" in cmd_l or "citation" in cmd_l or "sidecar" in cmd_l:
            return "authoring", True, "script_citation_fix"
        if "handoff" in cmd_l:
            return "authoring", True, "script_write_handoff"
        return "authoring", True, "script_write_other"

    # 3. Handle 500-char truncated heredocs (`…`) by inspecting strict gate/mutator signatures
    if is_truncated_cmd and ("python" in cmd_l or "<<" in cmd_l):
        if any(tok in out_l for tok in ('"refusalcount"', '"violationcount"', "openitemcount")):
            return "gates", False, "script_gate_check_trunc"
        if (
            re.search(r"(?m)^\s*(wrote|written|patched|refreshed|fixed)\s+(\d+|handoff|\./|memory_repo)", out_l)
            or any(tok in cmd_l for tok in ("handoff = {", "handoff={", "fix_ref", "rewrite_sidecar", "patch_sidecar", "refresh_anchor"))
        ):
            return "authoring", True, "script_write_trunc"

    if "evaluate_leaf_gate" in cmd_l or "validate_tree" in cmd_l:
        return "gates", False, "script_gate_check"
    if re.search(r"\bgit\s+", cmd_l):
        return "triage", False, "git_inspect"
    if "python" in cmd_l:
        return "triage", False, "script_read_inspect"
    return "triage", False, "shell_read_inspect"


def build_write_prompt(leaf: dict[str, Any], ar_bin: Path) -> str:
    lid = leaf["leaf_id"]
    cbase = leaf["code_base"]
    chead = leaf["code_head"]
    mbase = leaf["mem_base"]

    return f"""You are a **System-2 Knowledge Curator** running a **full, write-enabled curation pass** for leaf `{lid}` (`code_repo` commit `{cbase[:12]}..{chead[:12]}`).

### Workspace Layout (STRICT BOUNDARY — stay inside the current working directory!)
- `./bundle/curation-bundle.md` (and `./bundle/curation-bundle.json`): Pre-built deterministic `FEA-R05` compact `ar-curation-bundle/v1` worklist & diff view. It includes inline invariant prose (`title`, `statement`, `applicability`, `conditions`, `exclusions`), lifecycle `[retired]` badges, deduplicated diffs, and every `worklistItemId` and `hunkSubject`.
- `./code_repo`: Ref-pruned code repository at candidate commit `{chead[:12]}` (base `{cbase[:12]}`). **DO NOT EDIT `./code_repo`.**
- `./memory_repo`: Writable pre-curation memory repository at base `{mbase[:12]}`. Edit onboarding cards/overviews here directly when warranted, and write knowledge files (`knowledge/`, sidecar `realizes`/`proves`, and `knowledge/history/{lid}.json`) ONLY through `agents-remember knowledge-ingest`.
- `./task/series-contract.md` and `./task/knowledge-worklist.json`: Leaf enclosure contract and persisted worklist pointing strictly to `./code_repo` and `./memory_repo`.
- `./curator_docs/`: Exact AR Curator reference manuals (`curator-handoff-ingestion.md`, `curator-handoff-list.md`, `knowledge-ingest.md`, `worklist.md`, `card-formats-and-citations.md`). Read these whenever you need exact JSON schema rules for `entries`, `records`, or `history` rows!

**STRICT BOUNDARY:** Do NOT read, list, or write any directory outside the current workspace (only execute `{ar_bin}` against paths inside `./`). Do NOT modify `./code_repo` or run `git commit` in `./memory_repo`.

### Real AR Curation Procedure (Run to Complete Gate Closure!)
1. **Triage & Read:** Start by reading `./bundle/curation-bundle.md` (plus `./bundle/curation-bundle.json`, `./code_repo`, or `./memory_repo` only where deeper context is needed). Consult `./curator_docs/curator-handoff-ingestion.md` for exact `knowledge-ingest` JSON format rules.
2. **Author Onboarding Updates (where needed):** For changed source files whose onboarding card/overview genuinely changed (including uncovered files that require onboarding cards/traces per worklist), update or create the Markdown card under `./memory_repo/onboarding/` (remembering never to hand-edit sidecar `realizes`/`proves` entries — those go through `knowledge-ingest`).
3. **Author & Apply Knowledge Handoff (`knowledge-ingest`):**
   - Write `./handoff.json` with `entries`, `records` (if any), and `history` rows covering EVERY open item in `./task/knowledge-worklist.json` (`touched_invariant`, `stale_invariant`, `reached_family`, `family_route_condition`, `unexplained_hunk`, `unexplained_file`, `onboarding_trace`, etc.):
     - Existing invariants untouched in meaning -> `no_impact` or `moved` (with `covers` for moved/touched anchors as required).
     - Existing invariants genuinely altered -> update via `entries`/`records` + `changed` row with `effect`, `because`, `covers`, `reason`.
     - Retired invariants on the worklist -> judge honestly (usually `no_impact` with clear reason; never revive a retired record).
     - Unexplained hunks introducing durable behavioral contracts -> author new invariant entries (`title`, `statement`, `scope`, `admission`, `target`, `proofs`); pure refactors/tests/cosmetic/lockfile/uncovered hunks -> `no_invariant` or onboarding trace row as admitted by the worklist.
   - Dry-run first (no `--commit`):
     ```bash
     {ar_bin} knowledge-ingest --contract ./task/series-contract.md --list ./handoff.json --authorization-ref phase0-1a-replay --json
     ```
   - Fix any writer refusals until the dry-run exits `0` with zero refusals, then apply with `--commit`:
     ```bash
     {ar_bin} knowledge-ingest --contract ./task/series-contract.md --list ./handoff.json --authorization-ref phase0-1a-replay --commit --json
     ```
4. **Verify Both AR Gates to 0 Open Items & 0 Refusals:**
   - Recompute the leaf worklist and confirm **`open_items == 0`** (every item answered cleanly):
     ```bash
     {ar_bin} knowledge-worklist --contract ./task/series-contract.md
     ```
   - Run the knowledge validator and confirm **`"ok": true` and `"refusalCount": 0`**:
     ```bash
     {ar_bin} knowledge-validate --code ./code_repo --base {mbase} --json ./memory_repo
     ```
   - If any worklist items remain open or any validator refusals appear, fix them (e.g., update `./handoff.json` + re-run `knowledge-ingest --commit`, update onboarding cards, or fix citations) and re-verify until BOTH gates pass cleanly!
5. **Finish:** Return the final structured JSON summary once both gates are green.
"""


def run_agy_streamed(
    cmd: list[str],
    cwd: Path,
    timeout_sec: int,
) -> tuple[int, str, str, list[tuple[float, dict[str, Any]]], float]:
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


def analyze_write_stream(
    events: list[tuple[float, dict[str, Any]]],
    elapsed: float,
    workspace_dir: Path,
) -> dict[str, Any]:
    tool_calls = 0
    tool_breakdown: Counter[str] = Counter()
    phase_tool_counts: Counter[str] = Counter()
    sublabel_counts: Counter[str] = Counter()
    sublabel_tool_sec: dict[str, float] = defaultdict(float)
    result_obj: dict[str, Any] | None = None
    conv_id: str | None = None

    turns: list[dict[str, Any]] = []
    current_turn: dict[str, Any] = {"reasoning_sec": 0.0, "tools": []}
    prev_ts = 0.0
    active_tool_start: dict[int, tuple[float, str, bool, str]] = {}
    last_shell_class = "triage"

    first_write_ts: float | None = None
    first_commit_ts: float | None = None
    boundary_warnings: list[str] = []
    ws_str = str(workspace_dir.resolve())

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
                tinfo = su.get("tool_info")
                tcls, is_mut, sublbl = classify_write_eval_tool(tname, tinfo, last_shell_class)
                if tname == "run_command" and tcls in ("triage", "authoring", "gates"):
                    last_shell_class = tcls
                if is_mut and first_write_ts is None:
                    first_write_ts = rx_ts
                cmd_s = extract_cmd_str(tinfo)
                if "knowledge-ingest" in cmd_s and "--commit" in cmd_s and first_commit_ts is None:
                    first_commit_ts = rx_ts
                params = extract_tool_params(tinfo)
                path_s = str(params.get("Path") or params.get("TargetFile") or "")
                target_check = f"{cmd_s} {path_s}"
                if "/projects/agents-remember" in target_check or "/projects/ar-coordination" in target_check:
                    if "/mcp/.venv/bin/agents-remember" not in target_check and ws_str not in target_check:
                        boundary_warnings.append(f"t={rx_ts:.1f}s {tname}: {target_check[:160]}")
                if sidx is not None:
                    active_tool_start[int(sidx)] = (rx_ts, tcls, is_mut, sublbl)
            elif stype == "tool" and state == "DONE":
                tool_calls += 1
                tname = su.get("tool_name") or (su.get("tool_info") or {}).get("name") or "unknown"
                tinfo = su.get("tool_info")
                tool_breakdown[tname] += 1
                # Always re-classify on DONE because tool_info.output is only populated on DONE (fixes truncated heredocs!)
                tcls_done, is_mut_done, sublbl_done = classify_write_eval_tool(tname, tinfo, last_shell_class)
                if sidx is not None and int(sidx) in active_tool_start:
                    t_start, tcls_act, is_mut_act, sublbl_act = active_tool_start.pop(int(sidx))
                    tcls, is_mut, sublbl = (
                        (tcls_done, is_mut_done, sublbl_done)
                        if tcls_done != "triage" or tcls_act == "triage"
                        else (tcls_act, is_mut_act, sublbl_act)
                    )
                    tdur = float(su.get("duration_seconds")) if su.get("duration_seconds") is not None else max(0.0, rx_ts - t_start)
                else:
                    tcls, is_mut, sublbl = tcls_done, is_mut_done, sublbl_done
                    tdur = float(su.get("duration_seconds")) if su.get("duration_seconds") is not None else max(0.0, rx_ts - prev_ts)
                if tname == "run_command" and tcls in ("triage", "authoring", "gates"):
                    last_shell_class = tcls
                sublabel_counts[sublbl] += 1
                sublabel_tool_sec[sublbl] += tdur
                if tcls != "bookkeeping":
                    phase_tool_counts[tcls] += 1
                    current_turn["tools"].append((tcls, tdur, rx_ts))
                if is_mut and first_write_ts is None:
                    first_write_ts = max(0.0, rx_ts - tdur)
                prev_ts = rx_ts
        elif et == "result":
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

    # Definition A: Exact per-turn tool-class attribution (Opus R2-6)
    bucket_sec: dict[str, float] = {"triage": 0.0, "authoring": 0.0, "gates": 0.0}
    bucket_reasoning_sec: dict[str, float] = {"triage": 0.0, "authoring": 0.0, "gates": 0.0}
    bucket_tool_sec: dict[str, float] = {"triage": 0.0, "authoring": 0.0, "gates": 0.0}
    triage_before_fw_raw = 0.0
    triage_after_fw_raw = 0.0
    fw_cut = first_write_ts if first_write_ts is not None else float("inf")

    for i, turn in enumerate(turns):
        t_tools = turn["tools"]
        r_sec = turn["reasoning_sec"]
        if t_tools:
            distinct_classes = sorted({c for c, _, _ in t_tools})
            turn_min_ts = min(ts for _, _, ts in t_tools)
            for c in distinct_classes:
                share = r_sec / len(distinct_classes)
                bucket_sec[c] += share
                bucket_reasoning_sec[c] += share
                if c == "triage":
                    if turn_min_ts <= fw_cut:
                        triage_before_fw_raw += share
                    else:
                        triage_after_fw_raw += share
            for c, tdur, ts in t_tools:
                bucket_sec[c] += tdur
                bucket_tool_sec[c] += tdur
                if c == "triage":
                    if ts <= fw_cut:
                        triage_before_fw_raw += tdur
                    else:
                        triage_after_fw_raw += tdur
        else:
            next_classes: list[str] = []
            for j in range(i + 1, len(turns)):
                if turns[j]["tools"]:
                    next_classes = sorted({c for c, _, _ in turns[j]["tools"]})
                    break
            if next_classes:
                for c in next_classes:
                    share = r_sec / len(next_classes)
                    bucket_sec[c] += share
                    bucket_reasoning_sec[c] += share
            else:
                bucket_sec["authoring"] += r_sec
                bucket_reasoning_sec["authoring"] += r_sec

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
        except Exception:
            structured = {"raw_response": resp[:500]}

    usage = result_obj.get("usage") or {}
    llm_wall = float(result_obj.get("duration_seconds") or elapsed)
    raw_sum = sum(bucket_sec.values())
    if raw_sum > 0:
        scale = llm_wall / raw_sum
        bucket_sec = {k: round(v * scale, 3) for k, v in bucket_sec.items()}
        bucket_reasoning_sec = {k: round(v * scale, 3) for k, v in bucket_reasoning_sec.items()}
        bucket_tool_sec = {k: round(v * scale, 3) for k, v in bucket_tool_sec.items()}
        triage_before_fw_sec = round(triage_before_fw_raw * scale, 3)
        triage_after_fw_sec = round(triage_after_fw_raw * scale, 3)
    else:
        bucket_sec = {"triage": 0.0, "authoring": round(llm_wall, 3), "gates": 0.0}
        triage_before_fw_sec = 0.0
        triage_after_fw_sec = 0.0

    ttfw = round(min(first_write_ts, llm_wall), 3) if first_write_ts is not None else round(llm_wall, 3)
    post_triage = round(max(0.0, llm_wall - ttfw), 3)

    return {
        "ok": True,
        "conversation_id": conv_id,
        "summary_output": structured,
        "duration_seconds": round(llm_wall, 3),
        "process_wall_sec": round(elapsed, 3),
        "num_turns": int(result_obj.get("num_turns") or 0),
        "tool_calls": tool_calls,
        "tool_breakdown": dict(sorted(tool_breakdown.items())),
        "phase_tool_counts": dict(sorted(phase_tool_counts.items())),
        "sublabel_counts": dict(sorted(sublabel_counts.items())),
        "sublabel_tool_sec": {k: round(v, 2) for k, v in sorted(sublabel_tool_sec.items())},
        "wall_split_sec": bucket_sec,
        "wall_reasoning_sec": bucket_reasoning_sec,
        "wall_tool_sec": bucket_tool_sec,
        "triage_before_first_write_sec": triage_before_fw_sec,
        "triage_after_first_write_sec": triage_after_fw_sec,
        "triage_ttfw_sec": ttfw,
        "post_triage_ttfw_sec": post_triage,
        "first_commit_ts": round(first_commit_ts, 3) if first_commit_ts is not None else None,
        "boundary_warnings": boundary_warnings,
        "tokens": {
            "input_tokens": int(usage.get("input_tokens")) if usage.get("input_tokens") is not None else None,
            "output_tokens": int(usage.get("output_tokens")) if usage.get("output_tokens") is not None else None,
            "thinking_tokens": int(usage.get("thinking_tokens")) if usage.get("thinking_tokens") is not None else None,
            "cache_read_tokens": int(usage.get("cache_read_tokens")) if usage.get("cache_read_tokens") is not None else None,
            "total_tokens": int(usage.get("total_tokens")) if usage.get("total_tokens") is not None else None,
        },
    }


def evaluate_real_ar_gate(run_dir: Path, ar_python: Path) -> dict[str, Any]:
    """Run AR's real `evaluate_leaf_gate` against the exact written working tree in `run_dir`."""
    script = """
import json, os, pathlib, subprocess, sys, tempfile
from agents_remember.worktrees.worktree_contract import load_contract
from agents_remember.application.knowledge_worklist.leaf import CandidateTrees
from agents_remember.application.knowledge_gate.gate import evaluate_leaf_gate

run_dir = pathlib.Path(sys.argv[1])
def capture_tree(repo):
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "idx"))
        subprocess.run(["git", "-C", str(repo), "read-tree", "HEAD"], env=env, check=True)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], env=env, check=True)
        return subprocess.check_output(["git", "-C", str(repo), "write-tree"], env=env, text=True).strip()

contract = load_contract(run_dir / "task" / "series-contract.md")
c_tree = capture_tree(run_dir / "code_repo")
m_tree = capture_tree(run_dir / "memory_repo")
res = evaluate_leaf_gate(
    contract,
    CandidateTrees(code=c_tree, memory=m_tree),
    parent_memory_tip=contract.memory_base_commit,
    persist_worklist=False,
)
brief = res.brief()
out = {
    "brief": brief,
    "worklist_total_items": len((res.worklist or {}).get("items", [])),
    "findings_sample": [
        {"code": f.code, "path": f.path, "message": f.message[:200]}
        for f in res.findings[:10]
    ],
}
print(json.dumps(out))
"""
    proc = subprocess.run([str(ar_python), "-c", script, str(run_dir)], capture_output=True, text=True)
    if proc.returncode != 0 or not proc.stdout.strip().startswith("{"):
        return {
            "brief": {"state": "error", "openItemCount": -1, "violationCount": -1, "findingCount": -1, "reportOnlyCount": -1},
            "worklist_total_items": 0,
            "findings_sample": [{"code": "gate-error", "path": "", "message": (proc.stderr or proc.stdout)[:300]}],
        }
    return json.loads(proc.stdout)


def verify_and_score_written_memory(
    run_dir: Path,
    leaf: dict[str, Any],
    ar_python: Path,
) -> dict[str, Any]:
    """Independently run AR's real `evaluate_leaf_gate` on `run_dir` & score history accuracy."""
    lid = leaf["leaf_id"]
    code_dir = run_dir / "code_repo"
    mem_dir = run_dir / "memory_repo"

    c_status = subprocess.run(["git", "-C", str(code_dir), "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
    c_head = subprocess.run(["git", "-C", str(code_dir), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    code_repo_clean = (c_status == "" and c_head == leaf["code_head"])

    gate_out = evaluate_real_ar_gate(run_dir, ar_python)
    brief = gate_out["brief"]
    gate_state = str(brief.get("state", "error"))
    open_items = int(brief.get("openItemCount", -1))
    viol_count = int(brief.get("violationCount", -1))
    finding_count = int(brief.get("findingCount", -1))
    report_only = int(brief.get("reportOnlyCount", -1))
    wl_state = str(brief.get("worklistState", "unknown"))
    wl_total = int(gate_out.get("worklist_total_items", 0))

    m_status_lines = [
        ln for ln in subprocess.run(["git", "-C", str(mem_dir), "status", "--porcelain"], capture_output=True, text=True).stdout.splitlines()
        if ln.strip()
    ]
    new_inv_files = [
        ln[3:].strip() for ln in m_status_lines
        if ln.startswith("?? ") and ln[3:].strip().startswith("knowledge/invariants/INV-") and ln[3:].strip().endswith(".json")
    ]
    mod_inv_files = [
        ln[3:].strip() for ln in m_status_lines
        if not ln.startswith("?? ") and ln[3:].strip().startswith("knowledge/invariants/INV-") and ln[3:].strip().endswith(".json")
    ]
    onboarding_md_changed = [
        ln[3:].strip() for ln in m_status_lines
        if ln[3:].strip().startswith("onboarding/") and ln[3:].strip().endswith(".md")
    ]

    hist_path = mem_dir / "knowledge" / "history" / f"{lid}.json"
    hist_exists = hist_path.exists()
    pred_map: dict[str, str] = {}
    if hist_exists:
        hist_doc = json.loads(hist_path.read_text(encoding="utf-8"))
        for row in hist_doc.get("rows", []):
            subj = str(row.get("subject", ""))
            disp = str(row.get("disposition", ""))
            if subj.startswith("INV-"):
                pred_map[subj] = disp

    gt = leaf["ground_truth"]
    gt_aff = set(gt["inv_affected"].keys())
    gt_unch = set(gt["inv_no_impact"]) | set(gt["inv_moved"])
    gt_all = gt_aff | gt_unch

    pred_aff = {k for k, v in pred_map.items() if v not in ("no_impact", "moved", "new", "introduced")}
    tp_aff = len(gt_aff & pred_aff)
    fn_aff = len(gt_aff - pred_aff)
    fp_aff_on_unch = len(gt_unch & pred_aff)
    covered_gt = gt_all & set(pred_map.keys())

    fully_closed = bool(
        code_repo_clean
        and gate_state == "pass"
        and open_items == 0
        and viol_count == 0
        and finding_count == 0
    )

    return {
        "fully_closed": fully_closed,
        "code_repo_clean": code_repo_clean,
        "gate_state": gate_state,
        "worklist_state": wl_state,
        "worklist_total_items": wl_total,
        "worklist_open_items": open_items,
        "validator_ok": (viol_count == 0),
        "validator_refusal_count": viol_count,
        "gate_finding_count": finding_count,
        "validator_report_count": report_only,
        "gate_findings_sample": gate_out.get("findings_sample", []),
        "memory_changed_files_count": len(m_status_lines),
        "new_invariants_authored": len(new_inv_files),
        "modified_invariants_count": len(mod_inv_files),
        "onboarding_md_changed_count": len(onboarding_md_changed),
        "history_file_written": hist_exists,
        "gt_linked_total": len(gt_all),
        "gt_linked_covered": len(covered_gt),
        "gt_affected_count": len(gt_aff),
        "tp_affected": tp_aff,
        "fn_affected": fn_aff,
        "fp_affected_on_unchanged": fp_aff_on_unch,
        "gt_new_invariants_count": len(gt["new_inv_ids"]),
    }


def build_run_payload(
    leaf: dict[str, Any],
    rep: int,
    model: str,
    effort: str,
    parsed: dict[str, Any],
    verif: dict[str, Any],
    retry_count: int = 0,
    cached_resume: bool = False,
) -> dict[str, Any]:
    bundle_build_sec = float(leaf["fea_r05_preflight"]["bundle_build_sec"])
    split = dict(parsed["wall_split_sec"])
    llm_wall = float(parsed["duration_seconds"])
    total_e2e = round(bundle_build_sec + llm_wall, 3)

    triage_llm = float(split["triage"])
    authoring_llm = float(split["authoring"])
    gates_llm = float(split["gates"])
    ttfw = float(parsed["triage_ttfw_sec"])
    tok = parsed["tokens"]

    shares = {
        "bundle_build_share_e2e": round(bundle_build_sec / total_e2e, 4) if total_e2e > 0 else 0.0,
        "triage_llm_share_e2e": round(triage_llm / total_e2e, 4) if total_e2e > 0 else 0.0,
        "triage_before_fw_share_e2e": round(parsed["triage_before_first_write_sec"] / total_e2e, 4) if total_e2e > 0 else 0.0,
        "triage_plus_bundle_share_e2e": round((triage_llm + bundle_build_sec) / total_e2e, 4) if total_e2e > 0 else 0.0,
        "triage_ttfw_share_e2e": round(ttfw / total_e2e, 4) if total_e2e > 0 else 0.0,
        "authoring_share_e2e": round(authoring_llm / total_e2e, 4) if total_e2e > 0 else 0.0,
        "gates_share_e2e": round(gates_llm / total_e2e, 4) if total_e2e > 0 else 0.0,
    }

    return {
        "leaf_id": leaf["leaf_id"],
        "size_bucket": leaf["size_bucket"],
        "arm": ARM_NAME,
        "rep": rep,
        "model": model,
        "effort": effort,
        "harness_version": HARNESS_VERSION,
        "ok": True,
        "error": None,
        "retry_count": retry_count,
        "cached_resume": cached_resume,
        "conversation_id": parsed["conversation_id"],
        "bundle_build_sec": bundle_build_sec,
        "llm_wall_sec": llm_wall,
        "total_e2e_sec": total_e2e,
        "num_turns": parsed["num_turns"],
        "tool_calls": parsed["tool_calls"],
        "tool_breakdown": parsed["tool_breakdown"],
        "phase_tool_counts": parsed["phase_tool_counts"],
        "sublabel_counts": parsed["sublabel_counts"],
        "sublabel_tool_sec": parsed["sublabel_tool_sec"],
        "wall_split_sec": split,
        "wall_reasoning_sec": parsed["wall_reasoning_sec"],
        "wall_tool_sec": parsed["wall_tool_sec"],
        "triage_before_first_write_sec": parsed["triage_before_first_write_sec"],
        "triage_after_first_write_sec": parsed["triage_after_first_write_sec"],
        "triage_ttfw_sec": ttfw,
        "post_triage_ttfw_sec": parsed["post_triage_ttfw_sec"],
        "first_commit_ts": parsed["first_commit_ts"],
        "shares_e2e": shares,
        "tokens": tok,
        "uncached_io_tokens": tok["input_tokens"] + tok["output_tokens"],
        "boundary_warnings": parsed["boundary_warnings"],
        "verification": verif,
        "summary_output": parsed["summary_output"],
    }


def rescore_saved_run(job: dict[str, Any], reuse_verification: bool = False) -> dict[str, Any] | None:
    leaf = job["leaf"]
    lid = leaf["leaf_id"]
    rep = job["rep"]
    run_id = f"{lid}__{ARM_NAME}__rep{rep}"
    raw_dir: Path = job["raw_dir"]
    raw_path = raw_dir / f"{run_id}.json"
    stream_path = raw_dir / f"{run_id}.stream.jsonl"
    run_dir = job["sandbox_root"] / "runs" / f"{lid}__rep{rep}"
    if not (raw_path.exists() and stream_path.exists() and run_dir.exists()):
        return None
    old = json.loads(raw_path.read_text(encoding="utf-8"))
    if not old.get("ok"):
        return None
    events = []
    for ln in stream_path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            ev = json.loads(ln)
            events.append((float(ev.get("_rx_ts", 0.0)), ev))
    parsed = analyze_write_stream(events, float(old.get("llm_wall_sec", 0.0)), run_dir)
    if not parsed.get("ok"):
        return None
    if reuse_verification and isinstance(old.get("verification"), dict) and old["verification"].get("gate_state") in ("pass", "refused"):
        verif = old["verification"]
    else:
        verif = verify_and_score_written_memory(run_dir, leaf, job["ar_python"])
    payload = build_run_payload(
        leaf, rep, job["model"], job["effort"], parsed, verif,
        retry_count=int(old.get("retry_count", 0)), cached_resume=True
    )
    raw_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def execute_one_run(job: dict[str, Any]) -> dict[str, Any]:
    leaf = job["leaf"]
    lid = leaf["leaf_id"]
    rep = job["rep"]
    run_id = f"{lid}__{ARM_NAME}__rep{rep}"
    raw_dir: Path = job["raw_dir"]
    raw_path = raw_dir / f"{run_id}.json"
    stream_path = raw_dir / f"{run_id}.stream.jsonl"
    schema_path: Path = job["schema_path"]
    ar_bin: Path = job["ar_bin"]
    ar_python: Path = job["ar_python"]

    # Clean resume check (automatically re-scores v1.0 saved runs with v1.1 classifier + evaluate_leaf_gate!)
    if raw_path.exists() and not job["force"]:
        try:
            cached = json.loads(raw_path.read_text(encoding="utf-8"))
            if cached.get("ok") is True and cached.get("harness_version") == HARNESS_VERSION:
                cached["cached_resume"] = True
                return cached
            rescored = rescore_saved_run(job)
            if rescored is not None:
                return rescored
        except Exception:
            pass

    run_dir = materialize_writable_run_workspace(job["sandbox_root"], leaf, rep, ar_bin)
    prompt = build_write_prompt(leaf, ar_bin)

    cmd = [
        "agy",
        "--model",
        job["model"],
        "--effort",
        job["effort"],
        "--output-format",
        "stream-json",
        "--disable-slash-commands",
        "--mode",
        "auto",
        "--dangerously-skip-permissions",
        "--json-schema",
        str(schema_path),
        f"-p={prompt}",
    ]

    last_err = None
    for attempt in range(job["max_retries"] + 1):
        if attempt > 0:
            run_dir = materialize_writable_run_workspace(job["sandbox_root"], leaf, rep, ar_bin)
        try:
            rc, stdout_txt, stderr_txt, events, elapsed = run_agy_streamed(cmd, run_dir, job["timeout_sec"])
        except subprocess.TimeoutExpired:
            last_err = f"Timeout after {job['timeout_sec']}s"
            if attempt < job["max_retries"]:
                time.sleep(min(20, (2**attempt) * 3 + random.uniform(0.5, 2.0)))
                continue
            return {"leaf_id": lid, "size_bucket": leaf["size_bucket"], "rep": rep, "ok": False, "error": last_err}

        stream_path.write_text("\n".join(json.dumps(ev) for _, ev in events) + "\n", encoding="utf-8")
        parsed = analyze_write_stream(events, elapsed, run_dir)
        if rc == 0 and parsed.get("ok"):
            tok = parsed["tokens"]
            if tok.get("input_tokens") is None or tok.get("output_tokens") is None or not tok.get("total_tokens"):
                last_err = f"Fail-closed telemetry violation: missing/zero tokens {tok}"
            else:
                verif = verify_and_score_written_memory(run_dir, leaf, ar_python)
                payload = build_run_payload(
                    leaf, rep, job["model"], job["effort"], parsed, verif,
                    retry_count=attempt, cached_resume=False
                )
                raw_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
                return payload
        else:
            last_err = parsed.get("error") or f"rc={rc} stderr={stderr_txt[:200]}"

        if attempt < job["max_retries"]:
            time.sleep(min(20, (2**attempt) * 3 + random.uniform(0.5, 2.0)))

    return {"leaf_id": lid, "size_bucket": leaf["size_bucket"], "rep": rep, "ok": False, "error": last_err}


def aggregate_and_report(
    results: list[dict[str, Any]],
    slice_doc: dict[str, Any],
    model_name: str,
    effort: str,
    reps: int,
    report_dir: Path,
) -> dict[str, Any]:
    ok_runs = [r for r in results if r.get("ok")]
    closed_runs = [r for r in ok_runs if r.get("verification", {}).get("fully_closed")]
    target_runs = closed_runs if closed_runs else ok_runs

    def agg_set(rows: list[dict[str, Any]]) -> dict[str, Any]:
        if not rows:
            return {"n_runs": 0}
        sum_bundle = sum(r["bundle_build_sec"] for r in rows)
        sum_triage = sum(r["wall_split_sec"]["triage"] for r in rows)
        sum_triage_r = sum(r["wall_reasoning_sec"]["triage"] for r in rows)
        sum_triage_t = sum(r["wall_tool_sec"]["triage"] for r in rows)
        sum_triage_bfw = sum(r.get("triage_before_first_write_sec", 0.0) for r in rows)
        sum_auth = sum(r["wall_split_sec"]["authoring"] for r in rows)
        sum_auth_r = sum(r["wall_reasoning_sec"]["authoring"] for r in rows)
        sum_auth_t = sum(r["wall_tool_sec"]["authoring"] for r in rows)
        sum_gates = sum(r["wall_split_sec"]["gates"] for r in rows)
        sum_gates_r = sum(r["wall_reasoning_sec"]["gates"] for r in rows)
        sum_gates_t = sum(r["wall_tool_sec"]["gates"] for r in rows)
        sum_ttfw = sum(r["triage_ttfw_sec"] for r in rows)
        sum_e2e = sum(r["total_e2e_sec"] for r in rows)
        sum_in = sum(r["tokens"]["input_tokens"] for r in rows)
        sum_out = sum(r["tokens"]["output_tokens"] for r in rows)
        sum_think = sum((r["tokens"].get("thinking_tokens") or 0) for r in rows)
        sum_tot = sum(r["tokens"]["total_tokens"] for r in rows)
        sum_tools = sum(r["tool_calls"] for r in rows)

        sublabel_sec_tot: dict[str, float] = defaultdict(float)
        sublabel_cnt_tot: Counter[str] = Counter()
        for r in rows:
            for k, v in (r.get("sublabel_tool_sec") or {}).items():
                sublabel_sec_tot[k] += float(v)
            for k, v in (r.get("sublabel_counts") or {}).items():
                sublabel_cnt_tot[k] += int(v)

        triage_shares = [r["shares_e2e"]["triage_llm_share_e2e"] for r in rows]
        ttfw_shares = [r["shares_e2e"]["triage_ttfw_share_e2e"] for r in rows]

        tp_aff = sum(r["verification"]["tp_affected"] for r in rows)
        fn_aff = sum(r["verification"]["fn_affected"] for r in rows)
        fp_aff = sum(r["verification"]["fp_affected_on_unchanged"] for r in rows)

        return {
            "n_runs": len(rows),
            "fully_closed_runs": sum(1 for r in rows if r["verification"]["fully_closed"]),
            "total_e2e_sec": round(sum_e2e, 2),
            "mean_e2e_sec": round(sum_e2e / len(rows), 2),
            "median_e2e_sec": round(statistics.median(r["total_e2e_sec"] for r in rows), 2),
            "pooled_bundle_build_sec": round(sum_bundle, 2),
            "pooled_triage_llm_sec": round(sum_triage, 2),
            "pooled_triage_reasoning_sec": round(sum_triage_r, 2),
            "pooled_triage_tool_sec": round(sum_triage_t, 2),
            "pooled_triage_before_fw_sec": round(sum_triage_bfw, 2),
            "pooled_authoring_sec": round(sum_auth, 2),
            "pooled_authoring_reasoning_sec": round(sum_auth_r, 2),
            "pooled_authoring_tool_sec": round(sum_auth_t, 2),
            "pooled_gates_sec": round(sum_gates, 2),
            "pooled_gates_reasoning_sec": round(sum_gates_r, 2),
            "pooled_gates_tool_sec": round(sum_gates_t, 2),
            "pooled_triage_ttfw_sec": round(sum_ttfw, 2),
            "pooled_bundle_share_e2e": round(sum_bundle / sum_e2e, 4) if sum_e2e else 0.0,
            "pooled_triage_llm_share_e2e": round(sum_triage / sum_e2e, 4) if sum_e2e else 0.0,
            "pooled_triage_before_fw_share_e2e": round(sum_triage_bfw / sum_e2e, 4) if sum_e2e else 0.0,
            "pooled_triage_plus_bundle_share_e2e": round((sum_triage + sum_bundle) / sum_e2e, 4) if sum_e2e else 0.0,
            "pooled_triage_ttfw_share_e2e": round(sum_ttfw / sum_e2e, 4) if sum_e2e else 0.0,
            "pooled_authoring_share_e2e": round(sum_auth / sum_e2e, 4) if sum_e2e else 0.0,
            "pooled_gates_share_e2e": round(sum_gates / sum_e2e, 4) if sum_e2e else 0.0,
            "median_triage_llm_share_e2e": round(statistics.median(triage_shares), 4),
            "min_triage_llm_share_e2e": round(min(triage_shares), 4),
            "max_triage_llm_share_e2e": round(max(triage_shares), 4),
            "median_triage_ttfw_share_e2e": round(statistics.median(ttfw_shares), 4),
            "sublabel_counts": dict(sublabel_cnt_tot.most_common()),
            "sublabel_tool_sec": {k: round(v, 1) for k, v in sorted(sublabel_sec_tot.items(), key=lambda kv: -kv[1])},
            "total_tool_calls": sum_tools,
            "mean_tool_calls": round(sum_tools / len(rows), 2),
            "total_input_tokens": sum_in,
            "total_output_tokens": sum_out,
            "total_thinking_tokens": sum_think,
            "total_tokens": sum_tot,
            "affected_recall": round(tp_aff / (tp_aff + fn_aff), 4) if (tp_aff + fn_aff) else None,
            "tp_affected": tp_aff,
            "fn_affected": fn_aff,
            "fp_affected_on_unchanged": fp_aff,
        }

    all_agg = agg_set(ok_runs)
    closed_agg = agg_set(closed_runs)

    if len(closed_runs) < 4:
        verdict = "INCOMPLETE_RUNS"
        rationale = f"Only {len(closed_runs)}/{len(results)} runs reached full AR evaluate_leaf_gate closure (min 4 required)."
    else:
        pooled_t = closed_agg["pooled_triage_llm_share_e2e"]
        med_t = closed_agg["median_triage_llm_share_e2e"]
        pooled_ttfw = closed_agg["pooled_triage_ttfw_share_e2e"]
        if pooled_t >= 0.25 and med_t >= 0.25:
            verdict = "PASS_CLEAR"
            rationale = (
                f"Real E2E ML-compressible triage share clears >=25% bar on BOTH pooled ({pooled_t*100:.1f}%) "
                f"and median ({med_t*100:.1f}%) across {len(closed_runs)} fully-closed write-enabled runs "
                f"(time-to-first-write pooled={pooled_ttfw*100:.1f}%)."
            )
        elif pooled_t < 0.20 and med_t < 0.20 and pooled_ttfw < 0.20:
            verdict = "FAIL_CEILING"
            rationale = (
                f"Real E2E ML-compressible triage share sits below 20% across pooled ({pooled_t*100:.1f}%), "
                f"median ({med_t*100:.1f}%), and time-to-first-write ({pooled_ttfw*100:.1f}%) on post-FEA-R05 AR. "
                f"An ML triage model cannot reach the >=20% net E2E shipping bar; STOP Plan 002 Phase 1-2 triage training."
            )
        else:
            verdict = "BORDERLINE"
            rationale = (
                f"Real E2E ML-compressible triage share is borderline: pooled={pooled_t*100:.1f}%, "
                f"median={med_t*100:.1f}%, time-to-first-write={pooled_ttfw*100:.1f}% (threshold: >=25% clear / <20% fail)."
            )

    report = {
        "schema": "plan002-phase0-1a-report/v1.1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "harness_version": HARNESS_VERSION,
        "model": model_name,
        "effort": effort,
        "arm": ARM_NAME,
        "ar_code_commit": slice_doc.get("ar_code_commit"),
        "reps": reps,
        "n_total_runs": len(results),
        "n_ok_runs": len(ok_runs),
        "n_fully_closed_runs": len(closed_runs),
        "gate_decision": {
            "verdict": verdict,
            "rationale": rationale,
            "threshold_clear": 0.25,
            "threshold_fail": 0.20,
        },
        "summary_fully_closed": closed_agg,
        "summary_all_ok": all_agg,
        "runs": results,
    }

    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "phase0_1a_write_replay_report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )

    md_lines = [
        "# Plan 002 Phase 0 Option 1a — Write-Enabled Full-Curation Replay Report",
        "",
        f"- **Generated:** `{report['generated_at']}` (`{HARNESS_VERSION}`)",
        f"- **Model:** `{model_name}` (effort `{effort}`), Arm `{ARM_NAME}` (post-`FEA-R05` AR @ `{slice_doc.get('ar_code_commit')}`)",
        f"- **Runs:** `{len(ok_runs)}/{len(results)}` succeeded, **`{len(closed_runs)}/{len(results)}` passed real AR `evaluate_leaf_gate`** (`state == pass`, `openItemCount == 0`, `violationCount == 0`, `code_repo_clean == true`)",
        f"- **Phase 0 Triage-Time Gate Verdict:** **`{verdict}`** — {rationale}",
        "",
        "## 1. Real End-to-End Phase Breakdown (Zero Scaling Factor!)",
        "",
    ]
    if target_runs:
        agg = closed_agg if closed_runs else all_agg
        md_lines.extend(
            [
                f"*(Computed over `{agg['n_runs']}` {'fully-closed' if closed_runs else 'completed'} runs; total E2E wall = `{agg['total_e2e_sec']:.1f}s` [`{agg['total_e2e_sec']/60:.1f} min`], mean = `{agg['mean_e2e_sec']:.1f}s`/run, median = `{agg['median_e2e_sec']:.1f}s`/run.)*",
                "",
                "| Phase | Pooled Wall (s) | Reasoning / Tool (s) | Pooled E2E Share | Notes |",
                "|---|---:|---:|---:|---|",
                f"| **Bundle build (`FEA-R05`)** | `{agg['pooled_bundle_build_sec']:.1f}s` | `— / {agg['pooled_bundle_build_sec']:.1f}s` | `{agg['pooled_bundle_share_e2e']*100:.1f}%` | Deterministic CPU (incompressible by ML) |",
                f"| **Triage (Def A — tool-class)** | **`{agg['pooled_triage_llm_sec']:.1f}s`** | `{agg['pooled_triage_reasoning_sec']:.1f}s / {agg['pooled_triage_tool_sec']:.1f}s` | **`{agg['pooled_triage_llm_share_e2e']*100:.1f}%`** | Median `{agg['median_triage_llm_share_e2e']*100:.1f}%` (range `{agg['min_triage_llm_share_e2e']*100:.1f}%–{agg['max_triage_llm_share_e2e']*100:.1f}%`); pre-1st-write `{agg['pooled_triage_before_fw_share_e2e']*100:.1f}%` |",
                f"| **Triage (Def B — time-to-first-write)** | `{agg['pooled_triage_ttfw_sec']:.1f}s` | `—` | `{agg['pooled_triage_ttfw_share_e2e']*100:.1f}%` | Median `{agg['median_triage_ttfw_share_e2e']*100:.1f}%` |",
                f"| **Authoring (writes, `--commit`, citations)** | `{agg['pooled_authoring_sec']:.1f}s` | `{agg['pooled_authoring_reasoning_sec']:.1f}s / {agg['pooled_authoring_tool_sec']:.1f}s` | `{agg['pooled_authoring_share_e2e']*100:.1f}%` | Real handoff JSON + card edits + `knowledge-ingest --commit` + citation refreshes |",
                f"| **Gates (`validate`, `worklist`, dry-runs)** | `{agg['pooled_gates_sec']:.1f}s` | `{agg['pooled_gates_reasoning_sec']:.1f}s / {agg['pooled_gates_tool_sec']:.1f}s` | `{agg['pooled_gates_share_e2e']*100:.1f}%` | Real AR verification loops to `evaluate_leaf_gate == pass` |",
                "",
                f"- **Tokens (pooled):** input=`{agg['total_input_tokens']:,}`, output=`{agg['total_output_tokens']:,}`, thinking=`{agg['total_thinking_tokens']:,}`, total=`{agg['total_tokens']:,}`; mean tools/run=`{agg['mean_tool_calls']:.1f}`.",
                f"- **History accuracy vs ground truth:** `AFFECTED` TP=`{agg['tp_affected']}`, FN=`{agg['fn_affected']}`, FP-on-unchanged=`{agg['fp_affected_on_unchanged']}`.",
                "",
                "### Top Tool-Execution Wall-Time Drivers (Pooled Direct Tool Seconds)",
                "",
                "| Tool Sublabel | Calls | Direct Tool Wall (s) |",
                "|---|---:|---:|",
            ]
        )
        for k, v in list(agg["sublabel_tool_sec"].items())[:12]:
            md_lines.append(f"| `{k}` | `{agg['sublabel_counts'].get(k, 0)}` | `{v:.1f}s` |")
        md_lines.append("")

    md_lines.extend(
        [
            "## 2. Per-Run Breakdown",
            "",
            "| Leaf | Bucket | Rep | Gate Pass? | Open WL | Viol | E2E (s) | Build (s) | Triage A (s / %) | TTFW B (s / %) | Author (s / %) | Gates (s / %) | Tools | Total Tok | New Invs |",
            "|---|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in results:
        if not r.get("ok"):
            md_lines.append(f"| `{r['leaf_id']}` | {r['size_bucket']} | {r['rep']} | ERR | — | — | — | — | — | — | — | — | — | — | {r.get('error')} |")
            continue
        v = r["verification"]
        sh = r["shares_e2e"]
        ws = r["wall_split_sec"]
        md_lines.append(
            f"| `{r['leaf_id']}` | {r['size_bucket']} | {r['rep']} | {'PASS' if v['fully_closed'] else 'FAIL'} | "
            f"{v['worklist_open_items']}/{v['worklist_total_items']} | {v['validator_refusal_count']} | "
            f"{r['total_e2e_sec']:.1f} | {r['bundle_build_sec']:.1f} | "
            f"{ws['triage']:.1f} ({sh['triage_llm_share_e2e']*100:.1f}%) | "
            f"{r['triage_ttfw_sec']:.1f} ({sh['triage_ttfw_share_e2e']*100:.1f}%) | "
            f"{ws['authoring']:.1f} ({sh['authoring_share_e2e']*100:.1f}%) | "
            f"{ws['gates']:.1f} ({sh['gates_share_e2e']*100:.1f}%) | "
            f"{r['tool_calls']} | {r['tokens']['total_tokens']:,} | {v['new_invariants_authored']} |"
        )

    (report_dir / "phase0_1a_write_replay_report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Option 1a write-enabled full-curation replay.")
    ap.add_argument("--slice", type=Path, default=DEFAULT_SLICE_OUT)
    ap.add_argument("--sandbox-root", type=Path, default=DEFAULT_SANDBOX_ROOT)
    ap.add_argument("--ar-bin", type=Path, default=DEFAULT_AR_BIN)
    ap.add_argument("--ar-python", type=Path, default=DEFAULT_AR_PYTHON)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--effort", default=DEFAULT_EFFORT)
    ap.add_argument("--reps", type=int, default=2)
    ap.add_argument("--max-workers", type=int, default=2)
    ap.add_argument("--timeout-sec", type=int, default=1800)
    ap.add_argument("--max-retries", type=int, default=1)
    ap.add_argument("--run-tag", default="20261203_phase0_1a_neon_write")
    ap.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--rescore-only", action="store_true")
    ap.add_argument("--reuse-verification", action="store_true", help="With --rescore-only, reuse saved evaluate_leaf_gate verification")
    ap.add_argument("--leaves", nargs="*", default=None)
    args = ap.parse_args()

    slice_doc = json.loads(args.slice.read_text(encoding="utf-8"))
    leaves = slice_doc["leaves"]
    if args.leaves:
        wanted = set(args.leaves)
        leaves = [x for x in leaves if x["leaf_id"] in wanted]

    run_root = DEFAULT_RUNS_DIR / args.run_tag
    raw_dir = run_root / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    schema_path = run_root / "final_summary_schema.json"
    schema_path.write_text(json.dumps(FINAL_SUMMARY_SCHEMA, indent=2) + "\n", encoding="utf-8")

    jobs = []
    for rep in range(1, args.reps + 1):
        for leaf in leaves:
            jobs.append(
                {
                    "leaf": leaf,
                    "rep": rep,
                    "raw_dir": raw_dir,
                    "schema_path": schema_path,
                    "sandbox_root": args.sandbox_root,
                    "ar_bin": args.ar_bin,
                    "ar_python": args.ar_python,
                    "model": args.model,
                    "effort": args.effort,
                    "timeout_sec": args.timeout_sec,
                    "max_retries": args.max_retries,
                    "force": args.force,
                }
            )

    if args.rescore_only:
        results = []
        for j in jobs:
            r = rescore_saved_run(j, reuse_verification=args.reuse_verification)
            if r is not None:
                results.append(r)
                v = r["verification"]
                sh = r["shares_e2e"]
                print(
                    f"[RESCORED] {r['leaf_id']:16s} rep={r['rep']} | gate={v['gate_state']} "
                    f"(open={v['worklist_open_items']}, viol={v['validator_refusal_count']}) | "
                    f"e2e={r['total_e2e_sec']:6.1f}s | triageA={sh['triage_llm_share_e2e']*100:4.1f}% "
                    f"(preFW={sh['triage_before_fw_share_e2e']*100:4.1f}%) ttfwB={sh['triage_ttfw_share_e2e']*100:4.1f}% "
                    f"auth={sh['authoring_share_e2e']*100:4.1f}% gates={sh['gates_share_e2e']*100:4.1f}%",
                    flush=True,
                )
        report = aggregate_and_report(results, slice_doc, args.model, args.effort, args.reps, args.report_dir)
        print(f"\n=== RESCORED GATE ({len(results)} runs): {report['gate_decision']['verdict']} ===\n{report['gate_decision']['rationale']}")
        return

    print(
        f"=== Option 1a Write-Enabled Full-Curation Replay ({HARNESS_VERSION}) ===\n"
        f"Model: {args.model} (effort={args.effort}) | Jobs: {len(jobs)} ({len(leaves)} leaves x {args.reps} reps) | "
        f"Workers: {args.max_workers} | Timeout: {args.timeout_sec}s | Run dir: {run_root.relative_to(PROJECT_ROOT)}\n",
        flush=True,
    )

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.max_workers) as pool:
        futs = {pool.submit(execute_one_run, j): j for j in jobs}
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            results.append(res)
            if res.get("ok"):
                v = res["verification"]
                sh = res["shares_e2e"]
                tag = "CACHED" if res.get("cached_resume") else "DONE  "
                print(
                    f"[{tag}] {res['leaf_id']:16s} rep={res['rep']} | gate={v['gate_state']} "
                    f"(open={v['worklist_open_items']}, viol={v['validator_refusal_count']}) | "
                    f"e2e={res['total_e2e_sec']:6.1f}s | triageA={sh['triage_llm_share_e2e']*100:4.1f}% "
                    f"ttfwB={sh['triage_ttfw_share_e2e']*100:4.1f}% auth={sh['authoring_share_e2e']*100:4.1f}% "
                    f"gates={sh['gates_share_e2e']*100:4.1f}% | tools={res['tool_calls']:2d} tok={res['tokens']['total_tokens']:,}",
                    flush=True,
                )
            else:
                print(f"[FAIL  ] {res['leaf_id']:16s} rep={res['rep']} | err={res.get('error')}", flush=True)

    leaf_order = {x["leaf_id"]: i for i, x in enumerate(leaves)}
    results.sort(key=lambda r: (leaf_order.get(r["leaf_id"], 999), r["rep"]))
    report = aggregate_and_report(results, slice_doc, args.model, args.effort, args.reps, args.report_dir)
    gd = report["gate_decision"]
    print(f"\n=== GATE DECISION: {gd['verdict']} ===\n{gd['rationale']}\nReport: {args.report_dir}")


if __name__ == "__main__":
    main()
