#!/usr/bin/env python3
"""
Run 2-pass parallel adjudication (`pro` forward + `flash` swapped-order) on all
newly extracted uncapped pre-cutoff retriever pairs (`datasets/dataset_v4/work/retriever_pool_to_adjudicate.json`)
that were NOT already audited by the 3 Architects in Round 1.
"""

import asyncio
import json
from pathlib import Path

WORK_DIR = Path("/home/firefox/projects/agents-remember-system1/datasets/dataset_v4/work")
POOL_PATH = WORK_DIR / "retriever_pool_to_adjudicate.json"
OUT_PATH = WORK_DIR / "adjudicated_retriever_pool.json"

RUBRIC = """You are adjudicating invariant pairs from `agents-remember` for a binary Curator collision dataset (`SAME_GUARANTEE_TARGET = 1`, `DISTINCT_COEXISTS = 0`, `AMBIGUOUS_DROP = -1`).

STRICT BINARY RUBRIC (apply literally):
- `1` (`SAME_GUARANTEE_TARGET`): If Draft arrived when Existing was already live, a Curator should target Existing (`UPDATE_EXISTING`, `SUPERSEDE_EXISTING`, or `SKIP_DUPLICATE`) rather than minting a separate invariant.
  1. Same subject, same trigger, same outcome is `1`, even if each side adds different detail; a mechanism replacement for the same promise is `1`.
  2. Subsumption is `1` when one rule's whole obligation lies inside the other (e.g., an enforcement test or tightened specialization of the exact same guard/refusal).
- `0` (`DISTINCT_COEXISTS`): Both govern genuinely distinct guarantees — different config key, different tool/parameter, different actor/role, different lifecycle phase/branch, or two bundles that merely share one secondary clause while owning distinct primary obligations. Should coexist (`MINT_NEW`).
- `-1` (`AMBIGUOUS_DROP`): Truly impossible to decide cleanly (e.g., one side too terse/underspecified or half-overlap where neither rule subsumes the other). Use `-1` sparingly only when genuinely ambiguous.

Return ONLY valid JSON matching the schema with one decision per input `key`."""

SCHEMA = {
    "type": "object",
    "properties": {
        "decisions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "key": {"type": "string"},
                    "label": {"type": "integer", "enum": [-1, 0, 1]},
                    "reason": {"type": "string"},
                },
                "required": ["key", "label", "reason"],
            },
        }
    },
    "required": ["decisions"],
}


async def main() -> None:
    pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))
    # Skip pairs already audited by all 3 Architects in Round 1 (r1_pair_id is not None)
    un_audited = [r for r in pool if not r.get("r1_pair_id")]
    phase(f"Adjudicate {len(un_audited)} uncapped retriever pairs (2-pass: pro forward + flash swapped)")

    batch_size = 20
    batches = [un_audited[i : i + batch_size] for i in range(0, len(un_audited), batch_size)]

    jobs = []
    for b_idx, batch in enumerate(batches):
        jobs.append((b_idx, "pro_fwd", "pro", False, batch))
        jobs.append((b_idx, "flash_rev", "flash", True, batch))

    async def run_job(job):
        b_idx, tag, model_name, swap, batch = job
        lines = [RUBRIC, "", f"=== BATCH {b_idx+1}/{len(batches)} ({len(batch)} pairs) ==="]
        for r in batch:
            ta, tb = (r["text_b"], r["text_a"]) if swap else (r["text_a"], r["text_b"])
            da, db = (r["diff_only_b"], r["diff_only_a"]) if swap else (r["diff_only_a"], r["diff_only_b"])
            lines.append(
                f"\n---\nkey: {r['key']} | cos={r['cosine']} | shared_files={r['shared_files_count']} ({', '.join(r['shared_files'][:3])})\n"
                f"Existing (A): {ta}\n"
                f"Draft (B):    {tb}\n"
                f"Unique to A:  {da or '(none)'}\n"
                f"Unique to B:  {db or '(none)'}"
            )
        prompt = "\n".join(lines)
        res = await agent(
            prompt,
            schema=SCHEMA,
            role=f"Adjudicate v4 batch {b_idx+1} {tag}",
            type_name="research",
            model=model_name,
        )
        parsed = json.loads(res) if isinstance(res, str) else res
        return (b_idx, tag, parsed.get("decisions", []))

    results = await parallel(jobs, run_job)

    by_key = {}
    for _b_idx, tag, decs in results:
        for d in decs:
            k = d["key"]
            by_key.setdefault(k, {})[tag] = {"label": int(d["label"]), "reason": d["reason"]}

    # Merge consensus
    out = []
    counts = {1: 0, 0: 0, -1: 0}
    disagree = 0
    for r in un_audited:
        k = r["key"]
        votes = by_key.get(k, {})
        la = votes.get("pro_fwd", {}).get("label", -1)
        lb = votes.get("flash_rev", {}).get("label", -1)
        ra = votes.get("pro_fwd", {}).get("reason", "")
        rb = votes.get("flash_rev", {}).get("reason", "")
        if la == lb and la in (0, 1):
            cons = la
            status = "unanimous_2pass"
        else:
            cons = -1
            status = "disagree_drop" if (la in (0, 1) and lb in (0, 1)) else "ambiguous_drop"
            if la != lb:
                disagree += 1
        counts[cons] += 1
        out.append({
            **r,
            "pro_fwd_label": la,
            "pro_fwd_reason": ra,
            "flash_rev_label": lb,
            "flash_rev_reason": rb,
            "consensus_label": cons,
            "consensus_status": status,
        })

    OUT_PATH.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Adjudicated {len(out)} pairs -> {OUT_PATH}")
    print(f"Consensus counts: 1 (SAME)={counts[1]}, 0 (DISTINCT)={counts[0]}, -1 (DROP/DISAGREE)={counts[-1]} (disagreements={disagree})")


await main()
