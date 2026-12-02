#!/usr/bin/env python3
"""
Round 3 Delta Adjudication Workflow:
  1. 2-pass adjudication (`pro` forward + `flash` swapped-order) on ALL 100
     formerly un-audited lower-band negatives (`80` train + `20` val_hist).
  2. 3rd-judge (`pro` with explicit Opus subsumption + mechanism-replacement rubric)
     tie-breaker on:
     - Opus's 6 "lean" dropped disagreements from Round 2 (`lean_1` 5 + `lean_0` 1)
     - DeepSeek's 13 disputed `val_live` negatives (to cleanly separate `1` vs `-1`).
"""

import json
from pathlib import Path

OUT_DIR = Path("/home/firefox/projects/agents-remember-system1/datasets/dataset_v4")
WORK_DIR = OUT_DIR / "work"

RUBRIC = """You are adjudicating invariant pairs from `agents-remember` for a binary Curator collision dataset (`SAME_GUARANTEE_TARGET = 1`, `DISTINCT_COEXISTS = 0`, `AMBIGUOUS_DROP = -1`).

STRICT TIGHTENED BINARY RUBRIC (apply literally):
- `1` (`SAME_GUARANTEE_TARGET`):
  1. Same subject, same trigger, same outcome is `1`, even if each side adds different detail.
  2. A behaviour and the mechanism/replacement that implements the same promise are `1`.
  3. Opposite outcomes for the same trigger are a replacement, so `1`.
  4. Full subsumption is `1`: when one rule's whole primary obligation lies inside the other (even if the longer bundle adds extra clauses, or one is a concise restatement of the other's main rule).
- `0` (`DISTINCT_COEXISTS`):
  - Different config key, different tool/parameter, different actor/role, different lifecycle phase/branch, OR two bundles that share ONLY a secondary clause on BOTH sides while owning distinct primary obligations.
- `-1` (`AMBIGUOUS_DROP`):
  - Truly borderline partial overlap where two bundles share a main clause on one side and also carry substantial distinct duties, making neither `0` nor `1` clean.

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

OPUS_LEAN_KEYS = {
    "INV-5TT40M__INV-68QN0P",
    "INV-NW74GN__INV-VWRJR7",
    "INV-VPXD65__INV-ZD9BK1",
    "INV-1RWT3JRR__INV-RANN4DC0",
    "INV-0HTVY3__INV-8NGD56",
    "INV-CFECGB__INV-P0643N",
}

DEEPSEEK_VAL_LIVE_PIDS = {
    "V4R2-LIV-0346", "V4R2-LIV-0354", "V4R2-LIV-0369", "V4R2-LIV-0372",
    "V4R2-LIV-0373", "V4R2-LIV-0382", "V4R2-LIV-0399", "V4R2-LIV-0403",
    "V4R2-LIV-0407", "V4R2-LIV-0411", "V4R2-LIV-0412", "V4R2-LIV-0424",
    "V4R2-LIV-0428",
}


async def main() -> None:
    recs = json.loads((OUT_DIR / "all_records.json").read_text(encoding="utf-8"))
    dropped = json.loads((OUT_DIR / "dropped_records.json").read_text(encoding="utf-8"))

    lower_100 = [r for r in recs if r["adjudication_source"] == "lower_band_un_audited"]
    lean_items = [d for d in dropped if d["key"] in OPUS_LEAN_KEYS]
    ds_vl_items = [r for r in recs if r["pair_id"] in DEEPSEEK_VAL_LIVE_PIDS]

    phase(f"Round 3 Adjudication: {len(lower_100)} lower-band (2-pass) + {len(lean_items)} Opus-lean + {len(ds_vl_items)} DS val_live (3rd-judge)")

    jobs = []
    batch_size = 20
    for b_idx in range(0, len(lower_100), batch_size):
        batch = lower_100[b_idx : b_idx + batch_size]
        items = [
            {
                "key": f"{r['inv_a']}__{r['inv_b']}",
                "pair_id": r["pair_id"],
                "cosine": r["cosine"],
                "sf": r["shared_files_count"],
                "text_a": r["text_a"],
                "text_b": r["text_b"],
                "diff_a": r["diff_only_a"],
                "diff_b": r["diff_only_b"],
            }
            for r in batch
        ]
        jobs.append((f"low_{b_idx//batch_size+1}", "pro_fwd", "pro", False, items))
        jobs.append((f"low_{b_idx//batch_size+1}", "flash_rev", "flash", True, items))

    tie_items = []
    for d in lean_items:
        tie_items.append({
            "key": d["key"],
            "pair_id": d.get("r1_pair_id") or d["key"],
            "cosine": d["cosine"],
            "sf": d["shared_files_count"],
            "text_a": d["text_a"],
            "text_b": d["text_b"],
            "diff_a": "",
            "diff_b": "",
        })
    for r in ds_vl_items:
        tie_items.append({
            "key": f"{r['inv_a']}__{r['inv_b']}",
            "pair_id": r["pair_id"],
            "cosine": r["cosine"],
            "sf": r["shared_files_count"],
            "text_a": r["text_a"],
            "text_b": r["text_b"],
            "diff_a": r["diff_only_a"],
            "diff_b": r["diff_only_b"],
        })
    jobs.append(("tiebreak", "pro_3rd", "pro", False, tie_items))

    async def run_job(job):
        bname, tag, model_name, swap, items = job
        lines = [RUBRIC, "", f"=== {bname} ({tag}, {len(items)} pairs) ==="]
        for it in items:
            ta, tb = (it["text_b"], it["text_a"]) if swap else (it["text_a"], it["text_b"])
            da, db = (it["diff_b"], it["diff_a"]) if swap else (it["diff_a"], it["diff_b"])
            lines.append(
                f"\n---\nkey: {it['key']} ({it['pair_id']}) | cos={it['cosine']} | sf={it['sf']}\n"
                f"Existing (A): {ta}\n"
                f"Draft (B):    {tb}\n"
                f"Unique to A:  {da or '(none)'}\n"
                f"Unique to B:  {db or '(none)'}"
            )
        res = await agent(
            "\n".join(lines),
            schema=SCHEMA,
            role=f"R3 adj {bname} {tag}",
            type_name="research",
            model=model_name,
        )
        parsed = json.loads(res) if isinstance(res, str) else res
        return (bname, tag, parsed.get("decisions", []))

    results = await parallel(jobs, run_job)

    low_votes = {}
    tie_votes = {}
    for bname, tag, decs in results:
        for d in decs:
            k = d["key"]
            if bname == "tiebreak":
                tie_votes[k] = {"label": int(d["label"]), "reason": d["reason"]}
            else:
                low_votes.setdefault(k, {})[tag] = {"label": int(d["label"]), "reason": d["reason"]}

    low_out = []
    lc = {1: 0, 0: 0, -1: 0}
    for r in lower_100:
        k = f"{r['inv_a']}__{r['inv_b']}"
        v = low_votes.get(k, {})
        la = v.get("pro_fwd", {}).get("label", -1)
        lb = v.get("flash_rev", {}).get("label", -1)
        cons = la if (la == lb and la in (0, 1)) else -1
        lc[cons] += 1
        low_out.append({
            "key": k,
            "r2_pair_id": r["pair_id"],
            "split": r["split"],
            "pro_fwd_label": la,
            "pro_fwd_reason": v.get("pro_fwd", {}).get("reason", ""),
            "flash_rev_label": lb,
            "flash_rev_reason": v.get("flash_rev", {}).get("reason", ""),
            "consensus_label": cons,
        })

    out_payload = {"lower_100": low_out, "tiebreak": tie_votes}
    out_path = WORK_DIR / "round3_delta_adjudication.json"
    out_path.write_text(json.dumps(out_payload, indent=2), encoding="utf-8")
    print(f"Saved Round 3 delta adjudications -> {out_path}")
    print(f"Lower-100 2-pass consensus: 1={lc[1]}, 0={lc[0]}, -1={lc[-1]}")
    print(f"Tiebreak ({len(tie_votes)} pairs):", {k: v["label"] for k, v in tie_votes.items()})


await main()
