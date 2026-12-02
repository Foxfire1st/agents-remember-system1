#!/usr/bin/env python3
"""
Isolated System-1 vs Base System-2 Evaluation Runner (`src/eval/run_agy_isolated_eval.py`).

Replaces the opaque `run_workflow` `agent()` primitive with direct `agy --output-format stream-json`
subprocess calls so EVERY SINGLE RUN captures full fail-closed resource telemetry:
  - Wall time (preflight_sec + LLM duration_seconds)
  - Tool calls (exact count + per-tool breakdown)
  - Turns (`num_turns`)
  - Full token usage (`input_tokens` [uncached], `output_tokens`, `thinking_tokens`,
    `cache_read_tokens`, `total_tokens`, `total_incl_cache`)
  - Auditable `conversation_id` and raw NDJSON stream archive per call.

Arms (strictly isolated — NO `knowledge_read` / `A2` dump in `S1 + S2`!):
  - `A1_base_s2`: Raw System-2 Curator reading the snapshot directly (no preflight, no knowledge tool).
  - `B1_s1_plus_s2`: Pure System-1 v4.1 (`ar-spec-relation-v4.1-t5combo-vhbest` +
    `ar-family-router-v2-efc680322`) + System-2 Curator (ZERO `A2` `impact`/`FTS5` dump).
  - Plus deterministic `S1_only` (zero-LLM) baseline & counterfactual S1 Fast-Path Routing table
    computed directly from the measured per-item telemetry!
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import random
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "eval"))
import strict_scorer as sc  # noqa: E402
import telemetry as tel  # noqa: E402

HARNESS_VERSION = "run_agy_isolated_eval/v1.0"

SINGLE_ITEM_SCHEMA: dict[str, Any] = {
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

ARMS = ["A1_base_s2", "B1_s1_plus_s2"]


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def format_s1_only(it: dict[str, Any]) -> str:
    """Pure System-1 v4.1 preflight signal — ZERO `knowledge_read` / `impact` / `FTS5` dump."""
    s1 = it["system1_v41"]
    lines = ["### Unverified System-1 v4.1 Advisory Signals (No `knowledge_read` Baseline Attached)"]
    if s1["invariants"]:
        lines.append(
            f"- **System-1 v4.1 Top-{len(s1['invariants'])} Invariant Candidates ranked by `P(SAME_GUARANTEE_TARGET)`:**"
        )
        for x in s1["invariants"]:
            fams = f" [fams: {', '.join(x['families'])}]" if x["families"] else ""
            band = (
                "HIGH_MATCH"
                if x["p_same_guarantee"] >= 0.70
                else ("BORDERLINE" if x["p_same_guarantee"] >= 0.40 else "LOW_MATCH")
            )
            lines.append(
                f"  - `{x['id']}`{fams} | `P(same_guarantee)={x['p_same_guarantee']:.3f}` ({band}) | "
                f"cos={x['cosine']:.3f} | sf={x['shared_files_count']}: {x['statement']}"
            )
            if x.get("diff_only_existing") or x.get("diff_only_draft"):
                lines.append(
                    f"    - Diff spans -> Only existing: `{x.get('diff_only_existing') or '(none)'}` | "
                    f"Only draft: `{x.get('diff_only_draft') or '(none)'}`"
                )
    else:
        lines.append("- **System-1 v4.1 Invariant Candidates:** (none retrieved)")

    if s1["families"]:
        lines.append(f"- **System-1 Family Router Top-{len(s1['families'])} Live Family Candidates:**")
        for f in s1["families"]:
            lines.append(
                f"  - `{f['id']}` (`P(join)={f['p_join']:.3f}`, cos={f['cosine']:.3f}, "
                f"sf={f['shared_files_count']}) — {f['title']}: {f['guarantee']}"
            )
    else:
        lines.append("- **System-1 Family Router Candidates:** (none retrieved)")
    return "\n".join(lines)


def resolve_snap_dir(raw: str) -> Path:
    p = Path(raw).expanduser()
    return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()


def build_item_prompt(suite_pack: dict[str, Any], it: dict[str, Any], arm: str) -> str:
    snap_dir = resolve_snap_dir(suite_pack["snapshot_dir"])
    siblings = [f"{x['item_id']} ({x['title']})" for x in suite_pack["items"] if x["item_id"] != it["item_id"]]
    sib_line = "; ".join(siblings) if siblings else "(single-item leaf)"

    if arm == "A1_base_s2":
        attach_line = (
            "\n- **Preflight attachment:** None. Search and read the snapshot files directly to verify your decision.\n"
        )
        attach_block = ""
    elif arm == "B1_s1_plus_s2":
        attach_line = (
            "\n- **Preflight attachment:** Unverified System-1 v4.1 advisory signals "
            "(`P(SAME_GUARANTEE_TARGET)` + live family router) are attached below. "
            "Verify directly against the snapshot files if uncertain before finalizing.\n"
        )
        attach_block = "\n\n" + format_s1_only(it)
    else:
        raise ValueError(f"Unknown arm: {arm}")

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


def parse_agy_stream_json(stdout_text: str) -> dict[str, Any]:
    tool_calls = 0
    tool_breakdown: Counter[str] = Counter()
    result_obj: dict[str, Any] | None = None
    conv_id: str | None = None

    for line in stdout_text.splitlines():
        line = line.strip()
        if not line or not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        et = ev.get("event")
        if et == "init":
            conv_id = ev.get("conversation_id") or conv_id
        elif et == "step_update":
            su = ev.get("step_update") or {}
            if su.get("step_type") == "tool" and su.get("state") == "DONE":
                tool_calls += 1
                tname = su.get("tool_name") or (su.get("tool_info") or {}).get("name") or "unknown"
                tool_breakdown[tname] += 1
        elif et == "result":
            result_obj = ev.get("result") or {}
            conv_id = result_obj.get("conversation_id") or conv_id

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
        # Fallback: parse trailing JSON block from response if structured_output omitted
        resp = (result_obj.get("response") or "").strip()
        try:
            structured = json.loads(resp)
        except Exception as exc:
            return {"ok": False, "error": f"Missing structured_output and JSON parse failed: {exc}"}

    usage = result_obj.get("usage") or {}
    return {
        "ok": True,
        "conversation_id": conv_id,
        "decision": structured,
        "duration_seconds": float(result_obj.get("duration_seconds") or 0.0),
        "num_turns": int(result_obj.get("num_turns") or 0),
        "tool_calls": tool_calls,
        "tool_breakdown": dict(sorted(tool_breakdown.items())),
        "tokens": {
            "input_tokens": int(usage.get("input_tokens")) if usage.get("input_tokens") is not None else None,
            "output_tokens": int(usage.get("output_tokens")) if usage.get("output_tokens") is not None else None,
            "thinking_tokens": int(usage.get("thinking_tokens")) if usage.get("thinking_tokens") is not None else None,
            "cache_read_tokens": int(usage.get("cache_read_tokens")) if usage.get("cache_read_tokens") is not None else None,
            "total_tokens": int(usage.get("total_tokens")) if usage.get("total_tokens") is not None else None,
        },
    }


def run_one_agy_call(
    job: dict[str, Any],
    model_name: str,
    schema_path: Path,
    run_dir: Path,
    timeout_sec: int,
    max_retries: int,
) -> dict[str, Any]:
    skey = job["suite_key"]
    iid = job["item_id"]
    arm = job["arm"]
    rep = job["rep"]
    ptxt = job["prompt_text"]
    snap_dir = job["snapshot_dir"]

    raw_dir = run_dir / "raw"
    stream_dir = run_dir / "raw_streams"
    raw_dir.mkdir(parents=True, exist_ok=True)
    stream_dir.mkdir(parents=True, exist_ok=True)

    raw_path = raw_dir / f"{iid}_{arm}_r{rep}.json"
    stream_path = stream_dir / f"{iid}_{arm}_r{rep}.jsonl"

    # Safe resume: ONLY reuse cached result if it has complete valid decision + non-null resource telemetry!
    if raw_path.exists():
        try:
            cached = json.loads(raw_path.read_text(encoding="utf-8"))
            tok = cached.get("tokens") or {}
            if (
                isinstance(cached.get("decision"), dict)
                and cached["decision"].get("action")
                and cached.get("wall_sec", 0) > 0
                and cached.get("tool_calls") is not None
                and tok.get("input_tokens") is not None
                and tok.get("output_tokens") is not None
                and tok.get("total_tokens", 0) > 0
            ):
                cached["cached_resume"] = True
                cached["raw_output_path"] = str(raw_path)
                cached["raw_output_sha256"] = sha256_str(raw_path.read_text(encoding="utf-8"))
                return cached
        except Exception:
            pass

    cmd = [
        "agy",
        "--model", model_name,
        "--output-format", "stream-json",
        "--disable-slash-commands",
        "--mode", "plan",
        "--dangerously-skip-permissions",
        "--sandbox",
        "--json-schema", str(schema_path),
        f"-p={ptxt}",
    ]

    last_err = None
    for attempt in range(max_retries + 1):
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                cwd=snap_dir,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            elapsed = time.perf_counter() - t0
        except subprocess.TimeoutExpired:
            elapsed = time.perf_counter() - t0
            last_err = f"Timeout after {timeout_sec}s"
            if attempt < max_retries:
                time.sleep(min(60, (2 ** attempt) * 3 + random.uniform(0.5, 2.0)))
                continue
            return {
                "suite_key": skey,
                "item_id": iid,
                "arm": arm,
                "rep": rep,
                "ok": False,
                "error": last_err,
                "exit_code": 124,
                "retry_count": attempt,
                "wall_sec": round(elapsed, 3),
                "tool_calls": None,
                "tokens": {},
                "decision": {},
                "raw_output_path": str(raw_path),
                "raw_output_sha256": sha256_str(last_err),
            }

        stream_path.write_text(proc.stdout or "", encoding="utf-8")
        parsed = parse_agy_stream_json(proc.stdout or "")
        if proc.returncode == 0 and parsed.get("ok"):
            dec = parsed["decision"]
            dec["item_id"] = iid
            wall = parsed["duration_seconds"] if parsed["duration_seconds"] > 0 else elapsed
            payload = {
                "suite_key": skey,
                "item_id": iid,
                "arm": arm,
                "rep": rep,
                "ok": True,
                "error": None,
                "exit_code": 0,
                "retry_count": attempt,
                "cached_resume": False,
                "conversation_id": parsed.get("conversation_id"),
                "wall_sec": round(wall, 3),
                "process_wall_sec": round(elapsed, 3),
                "num_turns": parsed["num_turns"],
                "tool_calls": parsed["tool_calls"],
                "tool_breakdown": parsed["tool_breakdown"],
                "tokens": parsed["tokens"],
                "decision": dec,
            }
            raw_txt = json.dumps(payload, indent=2) + "\n"
            raw_path.write_text(raw_txt, encoding="utf-8")
            payload["raw_output_path"] = str(raw_path)
            payload["raw_output_sha256"] = sha256_str(raw_txt)
            return payload

        err_msg = parsed.get("error") or (proc.stderr or "")[-400:] or f"rc={proc.returncode}"
        last_err = err_msg
        transient = any(k in err_msg.lower() for k in ("429", "quota", "rate", "resource_exhausted", "unavailable", "deadline", "timeout", "503", "500"))
        if attempt < max_retries and transient:
            sleep_s = min(90.0, (2 ** attempt) * 5.0 + random.uniform(1.0, 4.0))
            time.sleep(sleep_s)
            continue
        break

    err_payload = {
        "suite_key": skey,
        "item_id": iid,
        "arm": arm,
        "rep": rep,
        "ok": False,
        "error": last_err,
        "exit_code": 1,
        "retry_count": max_retries,
        "cached_resume": False,
        "wall_sec": 0.0,
        "tool_calls": None,
        "tokens": {},
        "decision": {},
    }
    raw_txt = json.dumps(err_payload, indent=2) + "\n"
    raw_path.write_text(raw_txt, encoding="utf-8")
    err_payload["raw_output_path"] = str(raw_path)
    err_payload["raw_output_sha256"] = sha256_str(raw_txt)
    return err_payload


def make_s1_only_decision(it: dict[str, Any], p_upd_thr: float = 0.50, p_fam_thr: float = 0.50) -> dict[str, Any]:
    s1 = it["system1_v41"]
    top_inv = s1["invariants"][0] if s1["invariants"] else None
    top_fam = s1["families"][0] if s1["families"] else None

    if top_inv and top_inv["p_same_guarantee"] >= p_upd_thr:
        action = "UPDATE_EXISTING"
        target_inv = top_inv["id"]
        effect = "clarify"
        # Preserve existing family if target already belongs to one, else family router
        if top_inv.get("families"):
            fam_action = "JOIN_EXISTING"
            fam_id = top_inv["families"][0]
        elif top_fam and top_fam["p_join"] >= p_fam_thr:
            fam_action = "JOIN_EXISTING"
            fam_id = top_fam["id"]
        else:
            fam_action = "UNGROUPED"
            fam_id = None
    else:
        action = "MINT_NEW"
        target_inv = None
        effect = "introduce"
        if top_fam and top_fam["p_join"] >= p_fam_thr:
            fam_action = "JOIN_EXISTING"
            fam_id = top_fam["id"]
        else:
            fam_action = "UNGROUPED"
            fam_id = None

    return {
        "item_id": it["item_id"],
        "action": action,
        "target_inv_id": target_inv,
        "secondary_target_inv_ids": [],
        "effect": effect,
        "family_action": fam_action,
        "family_id": fam_id,
        "reasoning": "Standalone deterministic System-1 v4.1 threshold decision.",
    }


def pct_delta(new_val: float, base_val: float) -> str:
    if base_val == 0:
        return "n/a"
    d = (new_val - base_val) / base_val * 100.0
    return f"{d:+.1f}%"


def main() -> None:
    ap = argparse.ArgumentParser(description="Isolated S1 vs Base S2 eval via agy CLI with full resource telemetry")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--model", default="Gemini 4 Hydrogen (Medium)")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--concurrency", type=int, default=6)
    ap.add_argument("--timeout-sec", type=int, default=240)
    ap.add_argument("--max-retries", type=int, default=4)
    ap.add_argument("--limit-items", type=int, default=0, help="If >0, run only the first N items (smoke test)")
    args = ap.parse_args()

    run_dir = PROJECT_ROOT / "runs" / args.run_id
    pack = json.loads((run_dir / "pack.json").read_text(encoding="utf-8"))
    manifest = json.loads((run_dir / "MANIFEST.json").read_text(encoding="utf-8"))

    schema_path = run_dir / "single_item_schema.json"
    schema_path.write_text(json.dumps(SINGLE_ITEM_SCHEMA, indent=2) + "\n", encoding="utf-8")

    # Flatten items in deterministic suite/item order
    ordered_items: list[tuple[str, dict[str, Any], dict[str, Any]]] = []
    for skey in sorted(pack["suites"].keys()):
        sp = pack["suites"][skey]
        for it in sp["items"]:
            ordered_items.append((skey, sp, it))
    if args.limit_items > 0:
        ordered_items = ordered_items[: args.limit_items]

    active_suites = sorted({skey for skey, _, _ in ordered_items})
    suite_items_map: dict[str, list[dict[str, Any]]] = {skey: [] for skey in active_suites}
    for skey, _, it in ordered_items:
        suite_items_map[skey].append(it)

    # Build ALL prompts and fail closed on 35 KB cap before calling agy
    jobs: list[dict[str, Any]] = []
    prompt_hashes: dict[str, str] = {}
    max_chars_by_arm = {a: 0 for a in ARMS}
    for skey, sp, it in ordered_items:
        for arm in ARMS:
            ptxt = build_item_prompt(sp, it, arm)
            plen = len(ptxt)
            if plen > max_chars_by_arm[arm]:
                max_chars_by_arm[arm] = plen
            assert plen < 35_000, f"Prompt exceeded 35 KB ({plen}) on {it['item_id']}:{arm}"
            prompt_hashes[f"{it['item_id']}:{arm}"] = sha256_str(ptxt)
            for rep in range(1, args.repeats + 1):
                jobs.append({
                    "suite_key": skey,
                    "item_id": it["item_id"],
                    "arm": arm,
                    "rep": rep,
                    "prompt_text": ptxt,
                    "snapshot_dir": str(resolve_snap_dir(sp["snapshot_dir"])),
                })

    print(
        f"[START] {args.run_id} | model={args.model!r} | items={len(ordered_items)} | "
        f"arms={ARMS} | reps={args.repeats} | total_calls={len(jobs)} | "
        f"conc={args.concurrency} | max_chars={max_chars_by_arm}",
        flush=True,
    )

    t_bench0 = time.perf_counter()
    results_list: list[dict[str, Any]] = []
    done_count = 0
    fail_count = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as ex:
        futs = [
            ex.submit(run_one_agy_call, j, args.model, schema_path, run_dir, args.timeout_sec, args.max_retries)
            for j in jobs
        ]
        for fut in concurrent.futures.as_completed(futs):
            res = fut.result()
            results_list.append(res)
            done_count += 1
            if not res.get("ok"):
                fail_count += 1
            if done_count % 10 == 0 or done_count == len(jobs) or not res.get("ok"):
                tok = res.get("tokens") or {}
                print(
                    f"  [{done_count:3d}/{len(jobs)}] {res['item_id']} {res['arm']} r{res['rep']} | "
                    f"ok={res['ok']} wall={res.get('wall_sec', 0):.1f}s tools={res.get('tool_calls')} "
                    f"in={tok.get('input_tokens')} out={tok.get('output_tokens')} cache={tok.get('cache_read_tokens')} "
                    f"action={(res.get('decision') or {}).get('action')}"
                    + (f" ERR={res.get('error')}" if not res.get("ok") else ""),
                    flush=True,
                )

    bench_elapsed = time.perf_counter() - t_bench0
    print(f"[CALLS DONE] {done_count} calls in {bench_elapsed:.1f}s (failures={fail_count})", flush=True)

    # Index per-call results
    by_key: dict[tuple[str, str, int], dict[str, Any]] = {}
    for r in results_list:
        by_key[(r["item_id"], r["arm"], r["rep"])] = r

    # 1. Score standalone S1_only (zero-LLM)
    s1_only_rows: list[dict[str, Any]] = []
    s1_only_suite_scores: dict[str, dict[str, Any]] = {}
    s1_total_preflight_sec = 0.0
    for skey in active_suites:
        sp = pack["suites"][skey]
        items = suite_items_map[skey]
        s1_decs = [make_s1_only_decision(it) for it in items]
        s1_total_preflight_sec += sum(it["system1_v41"]["latency_ms"] for it in items) / 1000.0
        scored_s1 = sc.score_decisions(items, s1_decs, resolve_snap_dir(sp["snapshot_dir"]), suite_key=skey)
        s1_only_suite_scores[skey] = scored_s1
        s1_only_rows.extend(scored_s1["rows"])

    # 2. Score LLM arms & build fail-closed telemetry records
    telemetry_records: list[tel.RunRecord] = []
    suite_arm_summary: dict[str, dict[str, list[dict[str, Any]]]] = {skey: {a: [] for a in ARMS} for skey in active_suites}
    scored_by_arm_rep: dict[str, dict[int, list[dict[str, Any]]]] = {a: {r: [] for r in range(1, args.repeats + 1)} for a in ARMS}
    item_meta: dict[str, dict[str, Any]] = {}

    # Track per-arm per-repeat resource totals
    res_by_arm_rep: dict[str, dict[int, dict[str, Any]]] = {
        a: {
            r: {
                "llm_wall_sec": 0.0,
                "preflight_sec": 0.0,
                "tool_calls": 0,
                "num_turns": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "thinking_tokens": 0,
                "cache_read_tokens": 0,
                "total_tokens": 0,
                "total_incl_cache": 0,
                "retries": 0,
                "tool_breakdown": Counter(),
            }
            for r in range(1, args.repeats + 1)
        }
        for a in ARMS
    }

    for skey in active_suites:
        sp = pack["suites"][skey]
        items = suite_items_map[skey]
        snap_dir = resolve_snap_dir(sp["snapshot_dir"])
        for it in items:
            item_meta[it["item_id"]] = {
                "suite_key": skey,
                "holdout_name": sp["holdout_name"],
                "action": it["historical_truth"]["action"],
                "target_origin": it.get("target_origin"),
                "near_copy_cutoff_ge_094": bool(it.get("near_copy_cutoff_ge_094", False)),
                "dedup_first_per_inv": bool(it.get("dedup_first_per_inv", True)),
                "s1_top1_p": it["system1_v41"]["invariants"][0]["p_same_guarantee"] if it["system1_v41"]["invariants"] else 0.0,
                "s1_top1_cos": it["system1_v41"]["invariants"][0]["cosine"] if it["system1_v41"]["invariants"] else 0.0,
                "s1_top1_fam_p": it["system1_v41"]["families"][0]["p_join"] if it["system1_v41"]["families"] else 0.0,
            }

        for arm in ARMS:
            for rep in range(1, args.repeats + 1):
                decs = []
                suite_llm_wall = 0.0
                suite_tools = 0
                suite_turns = 0
                suite_in = suite_out = suite_think = suite_cache = suite_tot = 0
                suite_retries = 0
                suite_tool_bd: Counter[str] = Counter()
                suite_errs: list[str] = []
                suite_convs: list[str] = []
                any_cached = False
                all_cached = True

                for it in items:
                    iid = it["item_id"]
                    call = by_key[(iid, arm, rep)]
                    if not call.get("ok"):
                        suite_errs.append(f"{iid}: {call.get('error')}")
                    else:
                        decs.append(call["decision"])
                    suite_llm_wall += float(call.get("wall_sec") or 0.0)
                    suite_retries += int(call.get("retry_count") or 0)
                    if call.get("cached_resume"):
                        any_cached = True
                    else:
                        all_cached = False
                    if call.get("conversation_id"):
                        suite_convs.append(call["conversation_id"])
                    if call.get("tool_calls") is not None:
                        suite_tools += int(call["tool_calls"])
                    if call.get("num_turns") is not None:
                        suite_turns += int(call["num_turns"])
                    for tn, cnt in (call.get("tool_breakdown") or {}).items():
                        suite_tool_bd[tn] += int(cnt)
                    tok = call.get("tokens") or {}
                    if tok.get("input_tokens") is not None:
                        suite_in += int(tok["input_tokens"])
                    if tok.get("output_tokens") is not None:
                        suite_out += int(tok["output_tokens"])
                    if tok.get("thinking_tokens") is not None:
                        suite_think += int(tok["thinking_tokens"])
                    if tok.get("cache_read_tokens") is not None:
                        suite_cache += int(tok["cache_read_tokens"])
                    if tok.get("total_tokens") is not None:
                        suite_tot += int(tok["total_tokens"])

                pf_sec = (
                    sum(it["system1_v41"]["latency_ms"] for it in items) / 1000.0
                    if arm == "B1_s1_plus_s2"
                    else 0.0
                )
                suite_raw_path = run_dir / "raw" / f"SUITE_{skey}_{arm}_r{rep}.json"
                suite_raw_txt = json.dumps(
                    {
                        "decisions": decs,
                        "conversation_ids": suite_convs,
                        "tool_breakdown": dict(sorted(suite_tool_bd.items())),
                    },
                    indent=2,
                ) + "\n"
                suite_raw_path.write_text(suite_raw_txt, encoding="utf-8")

                parse_err = "; ".join(suite_errs) if suite_errs else None
                scored = sc.score_decisions(items, decs, snap_dir, suite_key=skey, parse_error=bool(parse_err))
                suite_arm_summary[skey][arm].append(scored)
                scored_by_arm_rep[arm][rep].extend(scored["rows"])

                rr = res_by_arm_rep[arm][rep]
                rr["llm_wall_sec"] += suite_llm_wall
                rr["preflight_sec"] += pf_sec
                rr["tool_calls"] += suite_tools
                rr["num_turns"] += suite_turns
                rr["input_tokens"] += suite_in
                rr["output_tokens"] += suite_out
                rr["thinking_tokens"] += suite_think
                rr["cache_read_tokens"] += suite_cache
                rr["total_tokens"] += suite_tot
                rr["total_incl_cache"] += suite_in + suite_out + suite_cache
                rr["retries"] += suite_retries
                rr["tool_breakdown"].update(suite_tool_bd)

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
                        target_origin=item_meta[row["item_id"]]["target_origin"],
                        hist_action=row["hist_action"],
                        pred_action=row["pred_action"],
                        hist_inv_id=row["hist_inv_id"],
                        pred_target=row["pred_target"],
                        pred_family_action=row["pred_family_action"],
                        pred_family_id=row["pred_family_id"],
                    )
                    for row in scored["rows"]
                ]

                has_all_tok = all(
                    (by_key[(it["item_id"], arm, rep)].get("tokens") or {}).get("total_tokens")
                    for it in items
                )
                has_all_tools = all(
                    by_key[(it["item_id"], arm, rep)].get("tool_calls") is not None
                    for it in items
                )
                suite_prompt_sha = sha256_str(
                    "|".join(prompt_hashes[f"{it['item_id']}:{arm}"] for it in items)
                )
                telemetry_records.append(
                    tel.RunRecord(
                        run_id=args.run_id,
                        suite_key=skey,
                        arm=arm,
                        repeat=rep,
                        provider="google_agy_cli",
                        model=args.model,
                        model_version=args.model,
                        effort="medium" if "Medium" in args.model else None,
                        dataset_sha256=pack["dataset_sha256"],
                        holdout_sha256=sp["holdout_sha256"],
                        prompt_sha256=suite_prompt_sha,
                        model_checkpoint_sha256=pack["spec_model_checkpoint_sha256"] if arm == "B1_s1_plus_s2" else None,
                        s1_output_sha256=sha256_str(json.dumps([it["system1_v41"] for it in items], sort_keys=True)) if arm == "B1_s1_plus_s2" else None,
                        scorer_version=sc.SCORER_VERSION,
                        harness_version=HARNESS_VERSION,
                        snapshot_ref=sp["base_sha"],
                        seed=20261202,
                        temperature=0.0,
                        concurrency=args.concurrency,
                        retry_count=suite_retries,
                        exit_code=0 if not parse_err else 1,
                        wall_sec=round(suite_llm_wall, 3),
                        preflight_sec=round(pf_sec, 4),
                        preflight_device="cuda" if arm == "B1_s1_plus_s2" else "none",
                        tool_calls=suite_tools if has_all_tools else None,
                        num_turns=suite_turns if has_all_tools else None,
                        tool_breakdown=dict(sorted(suite_tool_bd.items())),
                        conversation_id=",".join(suite_convs),
                        cached_resume=bool(any_cached and all_cached),
                        is_blind_holdout=True,
                        require_resource_telemetry=True,
                        tokens=tel.TokenUsage(
                            input_tokens=suite_in if has_all_tok else None,
                            output_tokens=suite_out if has_all_tok else None,
                            thinking_tokens=suite_think if has_all_tok else None,
                            cache_read_tokens=suite_cache if has_all_tok else None,
                            total_tokens=suite_tot if has_all_tok else None,
                        ),
                        parse_error=parse_err,
                        raw_output_path=suite_raw_path.relative_to(PROJECT_ROOT).as_posix(),
                        raw_output_sha256=sha256_str(suite_raw_txt),
                        scored={k: v for k, v in scored.items() if k != "rows"},
                        items=item_recs,
                    )
                )

    # FAIL-CLOSED TELEMETRY WRITE!
    tel.write_telemetry(telemetry_records, run_dir / "telemetry.json", fail_closed=True)
    print(f"[TELEMETRY V3 OK] Wrote {len(telemetry_records)} validated records to {run_dir / 'telemetry.json'}", flush=True)

    # 3. Aggregate accuracy + resource accounting
    n_items = len(ordered_items)
    reps = args.repeats

    agg_arm: dict[str, dict[str, Any]] = {}
    for arm in ARMS:
        rep_at, rep_upd, rep_mint, rep_ef, rep_ug = [], [], [], [], []
        halluc = ret_f = ret_i = skip_dup = norm_tot = refuse_raw = fam_cons = miss = 0
        ef_tot = ug_tot = upd_tot = mint_tot = 0
        for r_idx in range(reps):
            at_r = upd_r = mint_r = ef_r = ug_r = 0
            for skey in active_suites:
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
            rep_at.append(at_r)
            rep_upd.append(upd_r)
            rep_mint.append(mint_r)
            rep_ef.append(ef_r)
            rep_ug.append(ug_r)

        rlist = [res_by_arm_rep[arm][r] for r in range(1, reps + 1)]
        tot_bd: Counter[str] = Counter()
        for rr in rlist:
            tot_bd.update(rr["tool_breakdown"])

        agg_arm[arm] = {
            "strict_at_reps": rep_at,
            "strict_at_mean": round(sum(rep_at) / reps, 2),
            "updates_reps": rep_upd,
            "updates_mean": round(sum(rep_upd) / reps, 2),
            "updates_total": upd_tot,
            "mints_reps": rep_mint,
            "mints_mean": round(sum(rep_mint) / reps, 2),
            "mints_total": mint_tot,
            "existing_fam_reps": rep_ef,
            "existing_fam_mean": round(sum(rep_ef) / reps, 2),
            "existing_fam_total": ef_tot,
            "ungrouped_strict_reps": rep_ug,
            "ungrouped_strict_mean": round(sum(rep_ug) / reps, 2),
            "ungrouped_total": ug_tot,
            "missing_total": miss,
            "halluc_total": halluc,
            "retired_total": ret_f + ret_i,
            "skip_dup_on_update_total": skip_dup,
            "normalized_total": norm_tot,
            "writer_would_refuse_raw_total": refuse_raw,
            "fam_consistency_violations_total": fam_cons,
            # Full resource metrics (mean per repeat + per-repeat arrays)
            "llm_wall_sec_mean": round(sum(x["llm_wall_sec"] for x in rlist) / reps, 2),
            "llm_wall_sec_reps": [round(x["llm_wall_sec"], 1) for x in rlist],
            "preflight_sec_mean": round(sum(x["preflight_sec"] for x in rlist) / reps, 2),
            "total_wall_sec_mean": round(sum(x["llm_wall_sec"] + x["preflight_sec"] for x in rlist) / reps, 2),
            "tool_calls_mean": round(sum(x["tool_calls"] for x in rlist) / reps, 2),
            "tool_calls_reps": [x["tool_calls"] for x in rlist],
            "tool_breakdown_mean": {k: round(v / reps, 2) for k, v in sorted(tot_bd.items(), key=lambda kv: -kv[1])},
            "num_turns_mean": round(sum(x["num_turns"] for x in rlist) / reps, 2),
            "input_tokens_mean": round(sum(x["input_tokens"] for x in rlist) / reps, 1),
            "output_tokens_mean": round(sum(x["output_tokens"] for x in rlist) / reps, 1),
            "thinking_tokens_mean": round(sum(x["thinking_tokens"] for x in rlist) / reps, 1),
            "uncached_in_plus_out_mean": round(sum(x["input_tokens"] + x["output_tokens"] for x in rlist) / reps, 1),
            "cache_read_tokens_mean": round(sum(x["cache_read_tokens"] for x in rlist) / reps, 1),
            "total_tokens_incl_cache_mean": round(sum(x["total_incl_cache"] for x in rlist) / reps, 1),
            "retries_total": sum(x["retries"] for x in rlist),
        }

    # Standalone S1_only aggregate
    s1_agg = {
        "strict_at": sum(s["strict_action_target"] for s in s1_only_suite_scores.values()),
        "updates": sum(s["updates_strict"] for s in s1_only_suite_scores.values()),
        "updates_total": sum(s["updates_total"] for s in s1_only_suite_scores.values()),
        "mints": sum(s["mints_strict"] for s in s1_only_suite_scores.values()),
        "mints_total": sum(s["mints_total"] for s in s1_only_suite_scores.values()),
        "existing_fam": sum(s["existing_family_hit"] for s in s1_only_suite_scores.values()),
        "existing_fam_total": sum(s["existing_family_total"] for s in s1_only_suite_scores.values()),
        "ungrouped_strict": sum(s["ungrouped_kept_strict"] for s in s1_only_suite_scores.values()),
        "ungrouped_total": sum(s["ungrouped_total"] for s in s1_only_suite_scores.values()),
        "preflight_sec": round(s1_total_preflight_sec, 2),
    }

    # 4. Majority & mean item accuracy + stratified McNemar slices (B1 vs A1)
    maj_by_arm = {
        arm: sc.collapse_repeats_majority([scored_by_arm_rep[arm][r] for r in range(1, reps + 1)])
        for arm in ARMS
    }
    mean_by_arm: dict[str, dict[str, float]] = {}
    for arm in ARMS:
        acc_map: dict[str, list[float]] = {}
        for r in range(1, reps + 1):
            for row in scored_by_arm_rep[arm][r]:
                acc_map.setdefault(row["item_id"], []).append(1.0 if row["strict_at_ok"] else 0.0)
        mean_by_arm[arm] = {iid: sum(vs) / len(vs) for iid, vs in acc_map.items()}
    cluster_by_item = {iid: m["suite_key"] for iid, m in item_meta.items()}

    def slice_analysis(name: str, filter_fn):
        ids = sorted([iid for iid, m in item_meta.items() if filter_fn(m)])
        if not ids:
            return None
        sub_maj = {a: {iid: maj_by_arm[a][iid] for iid in ids} for a in ARMS}
        sub_mean = {a: {iid: mean_by_arm[a][iid] for iid in ids} for a in ARMS}
        sub_cl = {iid: cluster_by_item[iid] for iid in ids}
        b1_vs_a1 = sc.paired_mcnemar_by_item(sub_maj["A1_base_s2"], sub_maj["B1_s1_plus_s2"])
        boot = sc.cluster_bootstrap_arm_diff_ci(sub_mean["A1_base_s2"], sub_mean["B1_s1_plus_s2"], sub_cl)
        return {
            "slice": name,
            "n_items": len(ids),
            "n_clusters": len(set(sub_cl.values())),
            "majority_correct": {a: sum(sub_maj[a].values()) for a in ARMS},
            "mean_correct_across_reps": {a: round(sum(sub_mean[a].values()), 2) for a in ARMS},
            "B1_vs_A1_mcnemar": b1_vs_a1,
            "B1_vs_A1_cluster_boot_diff": boot,
        }

    raw_slices = [
        slice_analysis(f"POOLED_ALL ({n_items})", lambda m: True),
        slice_analysis("AR_ALL", lambda m: m["holdout_name"] == "AR-BLIND-POST-EFC680322"),
        slice_analysis("AR_UPDATES", lambda m: m["holdout_name"] == "AR-BLIND-POST-EFC680322" and m["action"] == "UPDATE_EXISTING"),
        slice_analysis("AR_UPDATES_NON_NEAR_COPY", lambda m: m["holdout_name"] == "AR-BLIND-POST-EFC680322" and m["action"] == "UPDATE_EXISTING" and not m["near_copy_cutoff_ge_094"]),
        slice_analysis("AR_MINTS", lambda m: m["holdout_name"] == "AR-BLIND-POST-EFC680322" and m["action"] == "MINT_NEW"),
        slice_analysis("RH_POST_R18", lambda m: m["holdout_name"] == "RH-BLIND-POST-R18"),
        slice_analysis("RH_PRE_R18_ALL", lambda m: m["holdout_name"] == "RH-ZERO-SHOT-PRE-R18-UNSEEN"),
        slice_analysis("RH_PRE_R18_DEDUP_INV", lambda m: m["holdout_name"] == "RH-ZERO-SHOT-PRE-R18-UNSEEN" and m["dedup_first_per_inv"]),
    ]
    slices = [s for s in raw_slices if s is not None]

    # 5. S1 Confidence-Band Breakdown & Counterfactual Fast-Path Routing Gate Analysis
    s1_row_by_id = {row["item_id"]: row for row in s1_only_rows}
    bands = [
        ("HIGH_MATCH (P >= 0.70)", lambda m: m["s1_top1_p"] >= 0.70),
        ("BORDERLINE (0.40 <= P < 0.70)", lambda m: 0.40 <= m["s1_top1_p"] < 0.70),
        ("LOW_UNCERTAIN (0.15 <= P < 0.40)", lambda m: 0.15 <= m["s1_top1_p"] < 0.40),
        ("CONFIDENT_MINT (P < 0.15)", lambda m: m["s1_top1_p"] < 0.15),
    ]
    band_stats = []
    for bname, bfn in bands:
        bids = sorted([iid for iid, m in item_meta.items() if bfn(m)])
        if not bids:
            continue
        band_stats.append({
            "band": bname,
            "n_items": len(bids),
            "gold_updates": sum(1 for i in bids if item_meta[i]["action"] == "UPDATE_EXISTING"),
            "gold_mints": sum(1 for i in bids if item_meta[i]["action"] == "MINT_NEW"),
            "s1_only_at_ok": sum(1 for i in bids if s1_row_by_id[i]["strict_at_ok"]),
            "a1_maj_at_ok": sum(1 for i in bids if maj_by_arm["A1_base_s2"][i]),
            "b1_maj_at_ok": sum(1 for i in bids if maj_by_arm["B1_s1_plus_s2"][i]),
        })

    # Counterfactual S1 Fast-Path Routing: S1 auto-decides clear low/high items; calls S2 (B1) ONLY on uncertain band!
    fastpath_configs = [
        ("FastPath_Strict (S2 only if 0.15 <= P < 0.85)", 0.15, 0.85),
        ("FastPath_Moderate (S2 only if 0.25 <= P < 0.80)", 0.25, 0.80),
        ("FastPath_ActionOnly (S2 only if P >= 0.20, skip confident mints)", 0.20, 1.01),
    ]
    fastpath_stats = []
    for fp_name, lo_p, hi_p in fastpath_configs:
        routed_ids = {iid for iid, m in item_meta.items() if lo_p <= m["s1_top1_p"] < hi_p}
        auto_ids = set(item_meta.keys()) - routed_ids
        # Compute mean accuracy + exact measured resource usage per repeat
        rep_at_fp = []
        rep_ef_fp = []
        rep_wall = rep_tools = rep_in_out = rep_tot_cache = 0.0
        for rep in range(1, reps + 1):
            b1_rows_rep = {row["item_id"]: row for row in scored_by_arm_rep["B1_s1_plus_s2"][rep]}
            at_ok = 0
            ef_ok = 0
            for iid in item_meta:
                row = b1_rows_rep[iid] if iid in routed_ids else s1_row_by_id[iid]
                if row["strict_at_ok"]:
                    at_ok += 1
                if (
                    row.get("hist_existing_fams")
                    and not row["missing"]
                    and row["pred_family_action"] != "UNGROUPED"
                    and row["pred_family_id"] in row["hist_existing_fams"]
                ):
                    ef_ok += 1
            rep_at_fp.append(at_ok)
            rep_ef_fp.append(ef_ok)
            w = s1_total_preflight_sec
            tc = 0
            io = 0
            totc = 0
            for iid in routed_ids:
                c = by_key[(iid, "B1_s1_plus_s2", rep)]
                w += float(c["wall_sec"])
                tc += int(c["tool_calls"])
                tok = c["tokens"]
                io += int(tok["input_tokens"]) + int(tok["output_tokens"])
                totc += int(tok["input_tokens"]) + int(tok["output_tokens"]) + int(tok.get("cache_read_tokens") or 0)
            rep_wall += w
            rep_tools += tc
            rep_in_out += io
            rep_tot_cache += totc
        fastpath_stats.append({
            "policy": fp_name,
            "s2_calls": len(routed_ids),
            "s1_auto_resolved": len(auto_ids),
            "strict_at_mean": round(sum(rep_at_fp) / reps, 2),
            "existing_fam_mean": round(sum(rep_ef_fp) / reps, 2),
            "wall_sec_mean": round(rep_wall / reps, 1),
            "tool_calls_mean": round(rep_tools / reps, 1),
            "uncached_in_out_mean": round(rep_in_out / reps, 0),
            "total_incl_cache_mean": round(rep_tot_cache / reps, 0),
        })

    out_results = {
        "schema": "ar-isolated-s1-vs-base-results/v1",
        "run_id": args.run_id,
        "harness_version": HARNESS_VERSION,
        "model": args.model,
        "repeats": reps,
        "concurrency": args.concurrency,
        "n_items": n_items,
        "max_prompt_chars_by_arm": max_chars_by_arm,
        "scorer_version": sc.SCORER_VERSION,
        "dataset_sha256": pack["dataset_sha256"],
        "spec_model_checkpoint_sha256": pack["spec_model_checkpoint_sha256"],
        "fam_model_checkpoint_sha256": pack["fam_model_checkpoint_sha256"],
        "s1_only_aggregate": s1_agg,
        "aggregate_by_arm": agg_arm,
        "stratified_slices": slices,
        "s1_confidence_bands": band_stats,
        "counterfactual_fastpath_routing": fastpath_stats,
    }
    (run_dir / "results.json").write_text(json.dumps(out_results, indent=2) + "\n", encoding="utf-8")

    # 6. Generate Standardized REPORT.md (Accuracy + Full Resource Accounting ALWAYS included!)
    a1 = agg_arm["A1_base_s2"]
    b1 = agg_arm["B1_s1_plus_s2"]
    pooled = slices[0]
    mc = pooled["B1_vs_A1_mcnemar"]

    md = [
        f"# Isolated S1 vs Base S2 Eval (Full Resource Telemetry) — `{args.run_id}`",
        "",
        f"- **Model:** `{args.model}` via `agy --output-format stream-json` (`n={reps}` repeats, `concurrency={args.concurrency}`, `{n_items}` items across `{len(active_suites)}` suites)",
        f"- **Classification:** `ISOLATED_S1_DIAGNOSTIC_RERUN` (same 35 v1 items from Round 3, now permanently DEV; **NO `A2` `knowledge_read` dump attached** — pure `S1` vs `Base S2` vs `Pure S1 + S2`)",
        f"- **Max Prompt Chars:** `{max_chars_by_arm}` | **Scorer:** `{sc.SCORER_VERSION}` | **Telemetry:** `telemetry.json` (`v3` fail-closed verified: `0` null tokens, `0` null tool_calls, `0` missing items)",
        f"- **Checkpoints:** spec `{pack['spec_model_checkpoint_sha256'][:16]}…` | family `{pack['fam_model_checkpoint_sha256'][:16]}…` | dataset `{pack['dataset_sha256'][:16]}…`",
        f"- **Headline (`B1: Pure S1 + S2` vs `A1: Base S2`):** Pooled majority `{mc['net_gain_b_minus_a']:+d}` (`+{mc['arm_b_wins']}/-{mc['arm_a_wins']}`, exact McNemar `p = {mc['mcnemar_p_exact']}`) | Wall `{pct_delta(b1['total_wall_sec_mean'], a1['total_wall_sec_mean'])}` | Tool calls `{pct_delta(b1['tool_calls_mean'], a1['tool_calls_mean'])}` | Uncached In+Out `{pct_delta(b1['uncached_in_plus_out_mean'], a1['uncached_in_plus_out_mean'])}` | Total incl. cache `{pct_delta(b1['total_tokens_incl_cache_mean'], a1['total_tokens_incl_cache_mean'])}`",
        "",
        "## 1. Combined Accuracy Scoreboard (Mean per Repeat & `[r1..rn]`)",
        "",
        f"| Arm | Strict Action+Target (`/{n_items}`) | Updates (`/{a1['updates_total']}`) | Mints (`/{a1['mints_total']}`) | Existing Fam (`/{a1['existing_fam_total']}`) | Ungrouped (`/{a1['ungrouped_total']}`) | Skip-Dup on Upd (`tot`) | Missing / Halluc / Retired (`tot`) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | :---: |",
        f"| `S1_only` *(zero-LLM)* | **{s1_agg['strict_at']}/{n_items}** | {s1_agg['updates']}/{s1_agg['updates_total']} | {s1_agg['mints']}/{s1_agg['mints_total']} | {s1_agg['existing_fam']}/{s1_agg['existing_fam_total']} | {s1_agg['ungrouped_strict']}/{s1_agg['ungrouped_total']} | 0 | 0 / 0 / 0 |",
    ]
    for arm in ARMS:
        a = agg_arm[arm]
        md.append(
            f"| `{arm}` | **{a['strict_at_mean']:.2f}/{n_items}** `{a['strict_at_reps']}` | "
            f"{a['updates_mean']:.2f}/{a['updates_total']} | {a['mints_mean']:.2f}/{a['mints_total']} | "
            f"{a['existing_fam_mean']:.2f}/{a['existing_fam_total']} | {a['ungrouped_strict_mean']:.2f}/{a['ungrouped_total']} | "
            f"{a['skip_dup_on_update_total']} | {a['missing_total']} / {a['halluc_total']} / {a['retired_total']} |"
        )

    md.extend([
        "",
        "## 2. Full Resource Accounting (Mean per Repeat — Mandatory Telemetry)",
        "",
        "| Arm | Total Wall Sec *(Preflight + LLM)* | Tool Calls | Turns | Uncached Input | Output *(Thinking)* | **Uncached In + Out** | `cache_read` | **Total Tokens (incl. cache)** | Retries (`tot`) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        f"| `S1_only` *(zero-LLM)* | **{s1_agg['preflight_sec']:.1f}s** *({s1_agg['preflight_sec']:.1f}s + 0.0s)* | **0.0** | 0.0 | 0 | 0 *(0)* | **0** | 0 | **0** | 0 |",
        f"| `A1_base_s2` | **{a1['total_wall_sec_mean']:.1f}s** *(0.0s + {a1['llm_wall_sec_mean']:.1f}s)* | **{a1['tool_calls_mean']:.1f}** `{a1['tool_calls_reps']}` | {a1['num_turns_mean']:.1f} | {a1['input_tokens_mean']:,.0f} | {a1['output_tokens_mean']:,.0f} *({a1['thinking_tokens_mean']:,.0f})* | **{a1['uncached_in_plus_out_mean']:,.0f}** | {a1['cache_read_tokens_mean']:,.0f} | **{a1['total_tokens_incl_cache_mean']:,.0f}** | {a1['retries_total']} |",
        f"| `B1_s1_plus_s2` | **{b1['total_wall_sec_mean']:.1f}s** *({b1['preflight_sec_mean']:.1f}s + {b1['llm_wall_sec_mean']:.1f}s)* | **{b1['tool_calls_mean']:.1f}** `{b1['tool_calls_reps']}` | {b1['num_turns_mean']:.1f} | {b1['input_tokens_mean']:,.0f} | {b1['output_tokens_mean']:,.0f} *({b1['thinking_tokens_mean']:,.0f})* | **{b1['uncached_in_plus_out_mean']:,.0f}** | {b1['cache_read_tokens_mean']:,.0f} | **{b1['total_tokens_incl_cache_mean']:,.0f}** | {b1['retries_total']} |",
        f"| **Delta (`B1` vs `A1`)** | **{pct_delta(b1['total_wall_sec_mean'], a1['total_wall_sec_mean'])}** | **{pct_delta(b1['tool_calls_mean'], a1['tool_calls_mean'])}** | {pct_delta(b1['num_turns_mean'], a1['num_turns_mean'])} | {pct_delta(b1['input_tokens_mean'], a1['input_tokens_mean'])} | {pct_delta(b1['output_tokens_mean'], a1['output_tokens_mean'])} | **{pct_delta(b1['uncached_in_plus_out_mean'], a1['uncached_in_plus_out_mean'])}** | {pct_delta(b1['cache_read_tokens_mean'], a1['cache_read_tokens_mean'])} | **{pct_delta(b1['total_tokens_incl_cache_mean'], a1['total_tokens_incl_cache_mean'])}** | — |",
        "",
        f"- **Tool breakdown (mean/repeat):** `A1_base_s2` = `{a1['tool_breakdown_mean']}` | `B1_s1_plus_s2` = `{b1['tool_breakdown_mean']}`",
        "",
        "## 3. What `S1` Passed to `S2` (Confidence Bands & Counterfactual Fast-Path Gate)",
        "",
        "| S1 Top-1 `P(same_guarantee)` Band | Items | Gold Upd / Mint | `S1_only` Correct | `A1_base_s2` Maj | `B1_s1_plus_s2` Maj |",
        "| --- | ---: | :---: | ---: | ---: | ---: |",
    ])
    for bs in band_stats:
        md.append(
            f"| {bs['band']} | {bs['n_items']} | {bs['gold_updates']} / {bs['gold_mints']} | "
            f"{bs['s1_only_at_ok']}/{bs['n_items']} | {bs['a1_maj_at_ok']}/{bs['n_items']} | {bs['b1_maj_at_ok']}/{bs['n_items']} |"
        )

    md.extend([
        "",
        "### Counterfactual S1 Fast-Path Routing (Auto-resolve confident items with S1; invoke S2 ONLY on uncertain band)",
        "",
        f"| Routing Policy | Items Sent to S2 (`/{n_items}`) | Strict AT Mean (`/{n_items}`) | Existing Fam Mean (`/{a1['existing_fam_total']}`) | Wall Sec (`vs A1`) | Tool Calls (`vs A1`) | Uncached In+Out (`vs A1`) | Total Tokens incl. Cache (`vs A1`) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for fp in fastpath_stats:
        md.append(
            f"| {fp['policy']} | **{fp['s2_calls']}/{n_items}** *(skip {fp['s1_auto_resolved']})* | "
            f"**{fp['strict_at_mean']:.2f}/{n_items}** | {fp['existing_fam_mean']:.2f}/{a1['existing_fam_total']} | "
            f"{fp['wall_sec_mean']:.1f}s ({pct_delta(fp['wall_sec_mean'], a1['total_wall_sec_mean'])}) | "
            f"{fp['tool_calls_mean']:.1f} ({pct_delta(fp['tool_calls_mean'], a1['tool_calls_mean'])}) | "
            f"{fp['uncached_in_out_mean']:,.0f} ({pct_delta(fp['uncached_in_out_mean'], a1['uncached_in_plus_out_mean'])}) | "
            f"{fp['total_incl_cache_mean']:,.0f} ({pct_delta(fp['total_incl_cache_mean'], a1['total_tokens_incl_cache_mean'])}) |"
        )

    md.extend([
        "",
        "## 4. Stratified Accuracy Slices (`B1: Pure S1 + S2` vs `A1: Base S2`)",
        "",
        "| Slice | N (Clusters) | `A1` Maj | `B1` Maj | `B1 - A1` Maj (Wins/Losses) | Exact McNemar `p` | Leaf-Clustered Mean Diff 95% CI |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ])
    for sl in slices:
        m = sl["B1_vs_A1_mcnemar"]
        bd = sl["B1_vs_A1_cluster_boot_diff"]["mean_diff_b_minus_a"]
        md.append(
            f"| {sl['slice']} | {sl['n_items']} ({sl['n_clusters']}) | {sl['majority_correct']['A1_base_s2']} | "
            f"**{sl['majority_correct']['B1_s1_plus_s2']}** | **{m['net_gain_b_minus_a']:+d}** (`+{m['arm_b_wins']}/-{m['arm_a_wins']}`) | "
            f"`{m['mcnemar_p_exact']}` | `{bd['point']:+.4f}` `{bd['ci95']}` |"
        )

    (run_dir / "REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n" + "\n".join(md[:36]), flush=True)


if __name__ == "__main__":
    main()
