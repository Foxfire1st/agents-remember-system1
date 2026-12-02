#!/usr/bin/env python3
"""
Dataset v4.1 Dual-Order Gemini Adjudication Workflow (`pro` forward + `flash` swapped-order):
  1. 30 strictly train-safe mined pre-cutoff cross-ID candidates
     (from explicit `supersedes` and history `retire`/duplicate/merge links)
  2. 62 risk-based unaudited `hist_transition` revisions
     (`cosine < 0.75` OR `effect == "strengthen"`)

Design rule:
  - Both passes see ONLY the two invariant texts, unique-span diffs, cosine,
    and shared_files_count — NO `mining_reason`, NO `curator_reason`, NO `effect`.
    This forces text-grounded adjudication matching real inference inputs and
    prevents rubber-stamping history metadata.
  - Provenance is honestly recorded as `"dual-order Gemini (pro fwd + flash rev)"`
    (same model family, swapped order — NOT independent cross-family).
"""

import json
from pathlib import Path

OUT_DIR = Path("/home/firefox/projects/agents-remember-system1/datasets/dataset_v4.1")
WORK_DIR = OUT_DIR / "work"

RUBRIC = """You are adjudicating invariant pairs from `agents-remember` for a binary Curator collision dataset (`SAME_GUARANTEE_TARGET = 1`, `DISTINCT_COEXISTS = 0`, `AMBIGUOUS_DROP = -1`).

STRICT TIGHTENED BINARY RUBRIC (apply literally to the two texts alone):
- `1` (`SAME_GUARANTEE_TARGET`):
  1. Same subject, same trigger, same outcome is `1`, even if each side adds different detail or refines wording.
  2. A behaviour and the mechanism/replacement that implements the same promise are `1`.
  3. Opposite outcomes for the same subject and trigger are a direct replacement/revision of the same rule, so `1`.
  4. Full subsumption is `1`: when one rule's whole primary obligation lies inside the other (e.g., an updated revision that preserves the original core obligation while adding new edge-case clauses, guards, or roles).
- `0` (`DISTINCT_COEXISTS`):
  - Different subject, different config key, different tool/parameter, different actor/role, different lifecycle phase/branch, OR topic drift / scope hijack where the two texts govern different guarantees, OR two bundles that share ONLY a minor secondary detail while owning distinct primary obligations.
- `-1` (`AMBIGUOUS_DROP`):
  - Truly borderline partial overlap where two bundles share one main clause on one side and also carry substantial distinct duties, making neither `0` nor `1` clean.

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


def chunk(lst, size):
    return [lst[i : i + size] for i in range(0, len(lst), size)]


async def main() -> None:
    mined = json.loads((WORK_DIR / "mined_cross_id_candidates.json").read_text(encoding="utf-8"))
    risk_revs = json.loads((WORK_DIR / "risk_revisions_to_audit.json").read_text(encoding="utf-8"))

    phase(
        f"v4.1 Dual-Order Gemini Adjudication: {len(mined)} mined cross-ID + "
        f"{len(risk_revs)} risk revisions (pro fwd + flash rev)"
    )

    jobs = []
    for i, batch in enumerate(chunk(mined, 15), 1):
        items = [
            {
                "key": it["key"],
                "cosine": it["cosine"],
                "sf": it["shared_files_count"],
                "text_a": it["text_a"],
                "text_b": it["text_b"],
                "diff_a": it["diff_only_a"],
                "diff_b": it["diff_only_b"],
            }
            for it in batch
        ]
        jobs.append(("mined", f"mined_{i}", "pro_fwd", "pro", False, items))
        jobs.append(("mined", f"mined_{i}", "flash_rev", "flash", True, items))

    for i, batch in enumerate(chunk(risk_revs, 16), 1):
        items = [
            {
                "key": it["key"],
                "cosine": it["cosine"],
                "sf": it["shared_files_count"],
                "text_a": it["text_a"],
                "text_b": it["text_b"],
                "diff_a": it["diff_only_a"],
                "diff_b": it["diff_only_b"],
            }
            for it in batch
        ]
        jobs.append(("risk_rev", f"rev_{i}", "pro_fwd", "pro", False, items))
        jobs.append(("risk_rev", f"rev_{i}", "flash_rev", "flash", True, items))

    async def run_job(job):
        group, bname, tag, model_name, swap, items = job
        lines = [RUBRIC, "", f"=== {bname} ({tag}, {len(items)} pairs) ==="]
        for it in items:
            ta, tb = (it["text_b"], it["text_a"]) if swap else (it["text_a"], it["text_b"])
            da, db = (it["diff_b"], it["diff_a"]) if swap else (it["diff_a"], it["diff_b"])
            lines.append(
                f"\n---\nkey: {it['key']} | cos={it['cosine']} | sf={it['sf']}\n"
                f"Existing (A): {ta}\n"
                f"Draft (B):    {tb}\n"
                f"Unique to A:  {da or '(none)'}\n"
                f"Unique to B:  {db or '(none)'}"
            )
        res = await agent(
            "\n".join(lines),
            schema=SCHEMA,
            role=f"v41 {bname} {tag}",
            type_name="research",
            model=model_name,
        )
        parsed = json.loads(res) if isinstance(res, str) else res
        return (group, bname, tag, parsed.get("decisions", []))

    results = await parallel(jobs, run_job)

    votes = {"mined": {}, "risk_rev": {}}
    for group, bname, tag, decs in results:
        for d in decs:
            votes[group].setdefault(d["key"], {})[tag] = {
                "label": int(d["label"]),
                "reason": d["reason"],
            }

    def summarize(src_list, group_name):
        out = []
        counts = {1: 0, 0: 0, -1: 0}
        missing = []
        for it in src_list:
            k = it["key"]
            v = votes[group_name].get(k, {})
            if "pro_fwd" not in v or "flash_rev" not in v:
                missing.append(k)
            la = v.get("pro_fwd", {}).get("label", -1)
            lb = v.get("flash_rev", {}).get("label", -1)
            cons = la if (la == lb and la in (0, 1)) else -1
            counts[cons] += 1
            out.append({
                "key": k,
                "pro_fwd_label": la,
                "pro_fwd_reason": v.get("pro_fwd", {}).get("reason", ""),
                "flash_rev_label": lb,
                "flash_rev_reason": v.get("flash_rev", {}).get("reason", ""),
                "consensus_label": cons,
                "adjudication_provenance": "dual-order Gemini (pro fwd + flash rev)",
            })
        return out, counts, missing

    mined_out, mined_counts, mined_missing = summarize(mined, "mined")
    rev_out, rev_counts, rev_missing = summarize(risk_revs, "risk_rev")

    payload = {
        "provenance": "dual-order Gemini (pro fwd + flash rev)",
        "mined_cross_id": mined_out,
        "risk_revisions": rev_out,
        "summary": {
            "mined_cross_id": mined_counts,
            "mined_missing": mined_missing,
            "risk_revisions": rev_counts,
            "risk_rev_missing": rev_missing,
        },
    }
    out_path = WORK_DIR / "v41_adjudication.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved -> {out_path}")
    print(f"Mined cross-ID (30): consensus 1={mined_counts[1]}, 0={mined_counts[0]}, -1={mined_counts[-1]} (missing={len(mined_missing)})")
    print(f"Risk revisions (62): consensus 1={rev_counts[1]}, 0={rev_counts[0]}, -1={rev_counts[-1]} (missing={len(rev_missing)})")


await main()
