#!/usr/bin/env python3
"""
Step 2 (Phase C Preview) — Stage 2: Parallel System-2 Verification Workflow (100% Read-Only!).

Spawns 6 parallel Flash System-2 Verifiers over the Top 120 System-1 v3.1 candidates
from `phase_c_candidates.json`:
  - 2 Verifiers on Top 40 Contradiction Candidates (20 each)
  - 2 Verifiers on Top 40 Duplicate / Subsumption Candidates (20 each)
  - 2 Verifiers on Top 40 High-Confidence Ungrouped -> Live Family Placements (20 each)

Each Verifier reads the exact live JSONs in `ar-agents-remember` (read-only!) before ruling,
separating verified actionable findings from false alarms, and writes a clean, human-reviewable
cleanup proposal to `phase_c_audit/phase_c_cleanup_proposal.md`.
"""

import json
import time
from pathlib import Path

AUDIT_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/phase_c_audit")
MEM_REPO = Path("/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember")
DATA = json.loads((AUDIT_DIR / "phase_c_candidates.json").read_text(encoding="utf-8"))

PAIR_SCHEMA = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "pair_key": {"type": "string"},
                    "inv_a": {"type": "string"},
                    "inv_b": {"type": "string"},
                    "verdict": {
                        "type": "string",
                        "enum": [
                            "TRUE_CONTRADICTION",
                            "PARTIAL_TENSION",
                            "TRUE_DUPLICATE",
                            "SUBSUMES_A_OVER_B",
                            "SUBSUMES_B_OVER_A",
                            "FALSE_ALARM_COEXISTS",
                        ],
                    },
                    "severity": {"type": "string", "enum": ["high", "medium", "low", "none"]},
                    "proposed_action": {"type": "string"},
                    "reasoning": {"type": "string"},
                },
                "required": ["pair_key", "inv_a", "inv_b", "verdict", "severity", "proposed_action", "reasoning"],
            },
        }
    },
    "required": ["verdicts"],
}

FAM_SCHEMA = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "inv_id": {"type": "string"},
                    "family_id": {"type": "string"},
                    "verdict": {"type": "string", "enum": ["APPROVE_JOIN", "REJECT_KEEP_UNGROUPED"]},
                    "reasoning": {"type": "string"},
                },
                "required": ["inv_id", "family_id", "verdict", "reasoning"],
            },
        }
    },
    "required": ["verdicts"],
}


def build_pair_prompt(bucket_name: str, pairs: list[dict], batch_idx: int) -> str:
    blocks = []
    for k, c in enumerate(pairs, 1):
        pk = f"{c['inv_a']}__{c['inv_b']}"
        blocks.append(
            f"### {k}. `{pk}` (S1: `{c['pred_label']}`, CON={c['probs']['CONTRADICTS']:.2f}, "
            f"EQ={c['probs']['EQUIVALENT']:.2f}, A>B={c['probs']['A_STRONGER']:.2f}, "
            f"B>A={c['probs']['B_STRONGER']:.2f}, cos={c['cosine']:.2f}, shared_files={c['shared_files_count']})\n"
            f"- **Shared files:** {', '.join(c['shared_files']) if c['shared_files'] else 'none'}\n"
            f"- **A (`{c['inv_a']}`, fams={c['fams_a']}):** {c['statement_a']}\n"
            f"- **B (`{c['inv_b']}`, fams={c['fams_b']}):** {c['statement_b']}"
        )
    return f"""You are a strict **System-2 Memory Auditor** verifying {len(pairs)} candidate `{bucket_name}` pairs surfaced by local System 1 (`AR-Spec-Relation-v3.1`) from `{MEM_REPO}`.

**STRICT BOUNDARY:** READ-ONLY! Do NOT modify any file anywhere. Verify applicability/conditions/exclusions in `{MEM_REPO}/knowledge/invariants/<INV-ID>*.json` whenever a pair is close or ambiguous (for example: different actors, different lifecycle phases, different error vs success branches, or legacy vs new rules are `FALSE_ALARM_COEXISTS`!).

### Verdict Rubric
- `TRUE_CONTRADICTION`: Both invariants cannot simultaneously hold under the same applicability/conditions (e.g., old full-roster rule vs new allowlist rule, old reload-on-ping vs new settle-without-reload).
- `PARTIAL_TENSION`: Not a total logical contradiction, but wording creates real ambiguity or stale clause drift that should be reconciled.
- `TRUE_DUPLICATE`: Both state essentially the same guarantee (one can be retired/consolidated).
- `SUBSUMES_A_OVER_B`: A strictly entails/covers everything in B plus more (B is redundant).
- `SUBSUMES_B_OVER_A`: B strictly entails/covers everything in A plus more (A is redundant).
- `FALSE_ALARM_COEXISTS`: Distinct, compatible rules (different actor, different branch/phase, different config key, complementary layers, or one intentionally scopes the other).

Return one verdict per pair (`pair_key` = `<inv_a>__<inv_b>`) with crisp 1–2 sentence `reasoning` and a concrete 1-line `proposed_action` (`"none"` if false alarm).

---

""" + "\n\n".join(blocks)


def build_fam_prompt(items: list[dict], batch_idx: int) -> str:
    blocks = []
    for k, u in enumerate(items, 1):
        blocks.append(
            f"### {k}. `{u['inv_id']}` → `{u['recommended_family_id']}` (S1 P={u['prob']:.3f}, cos={u['cosine']:.2f}, shared_files={u['shared_files']})\n"
            f"- **Family title:** {u['recommended_family_title']}\n"
            f"- **Invariant statement:** {u['statement']}\n"
            f"- **Invariant files:** {', '.join(u['files']) if u['files'] else 'none'}"
        )
    return f"""You are a strict **System-2 Memory Auditor** verifying {len(items)} high-confidence **ungrouped invariant → live family** placement recommendations surfaced by `AR-Family-Router-v2` on `{MEM_REPO}`.

**STRICT BOUNDARY:** READ-ONLY! Do NOT modify any file.
For each unique target `FAM-ID` below, read `{MEM_REPO}/knowledge/families/<FAM-ID>*.json` directly (check `status` is NOT retired, read its `title`, `guarantee`, and `members`) before ruling!

### Verdict Rubric
- `APPROVE_JOIN`: The ungrouped invariant genuinely shares the family's core guarantee/subsystem and belongs as a member of that LIVE family.
- `REJECT_KEEP_UNGROUPED`: The family's guarantee is narrower or different (merely shares a generic file or keyword), or the invariant is better kept standalone / in another family.

Return one verdict per item with 1–2 sentence `reasoning`.

---

""" + "\n\n".join(blocks)


async def run_pair_batch(name: str, bucket: str, pairs: list[dict], idx: int) -> list[dict]:
    res = await agent(
        build_pair_prompt(bucket, pairs, idx),
        schema=PAIR_SCHEMA,
        role=name,
        type_name="research",
        model="flash",
    )
    return res["verdicts"]


async def run_fam_batch(name: str, items: list[dict], idx: int) -> list[dict]:
    res = await agent(
        build_fam_prompt(items, idx),
        schema=FAM_SCHEMA,
        role=name,
        type_name="research",
        model="flash",
    )
    return res["verdicts"]


c_pairs = DATA["top40_contradictions"]
d_pairs = DATA["top40_duplicates_subsumptions"]
u_items = DATA["top40_ungrouped_placements"]

def split_half(lst):
    mid = (len(lst) + 1) // 2
    return [x for x in (lst[:mid], lst[mid:]) if x]

phase("Run Parallel System-2 Verifiers on Top Live Candidates")
t0 = time.perf_counter()
jobs = []
for idx_b, chunk in enumerate(split_half(c_pairs), 1):
    jobs.append(("pair", f"Verifier Contradictions {idx_b}/2", "contradiction", chunk, idx_b))
for idx_b, chunk in enumerate(split_half(d_pairs), 1):
    jobs.append(("pair", f"Verifier Duplicates {idx_b}/2", "duplicate/subsumption", chunk, idx_b))
for idx_b, chunk in enumerate(split_half(u_items), 1):
    jobs.append(("fam", f"Verifier Families {idx_b}/2", "family", chunk, idx_b))

async def dispatch(j):
    if j[0] == "pair":
        return (j[2], await run_pair_batch(j[1], j[2], j[3], j[4]))
    return (j[2], await run_fam_batch(j[1], j[3], j[4]))

batch_out = await parallel(jobs, dispatch)
verify_sec = round(time.perf_counter() - t0, 1)

phase("Compile Verified Read-Only Live Cleanup Proposal")
c_verdicts = [v for tag, vl in batch_out if tag == "contradiction" for v in vl]
d_verdicts = [v for tag, vl in batch_out if tag == "duplicate/subsumption" for v in vl]
f_verdicts = [v for tag, vl in batch_out if tag == "family" for v in vl]

# Deduplicate any pair appearing in both c_verdicts and d_verdicts
seen_pairs = set()
true_contras = []
partial_tensions = []
true_dups = []
true_subs = []

for bucket, vlist in (("contradiction_scan", c_verdicts), ("dup_sub_scan", d_verdicts)):
    for v in vlist:
        pk = tuple(sorted((v["inv_a"], v["inv_b"])))
        if pk in seen_pairs:
            continue
        seen_pairs.add(pk)
        rec = dict(v, source_bucket=bucket)
        vd = v["verdict"]
        if vd == "TRUE_CONTRADICTION":
            true_contras.append(rec)
        elif vd == "PARTIAL_TENSION":
            partial_tensions.append(rec)
        elif vd == "TRUE_DUPLICATE":
            true_dups.append(rec)
        elif vd in ("SUBSUMES_A_OVER_B", "SUBSUMES_B_OVER_A"):
            true_subs.append(rec)

c_actionable = sum(1 for v in c_verdicts if v["verdict"] != "FALSE_ALARM_COEXISTS")
d_actionable = sum(1 for v in d_verdicts if v["verdict"] != "FALSE_ALARM_COEXISTS")
f_approved = [v for v in f_verdicts if v["verdict"] == "APPROVE_JOIN"]
f_rejected = [v for v in f_verdicts if v["verdict"] != "APPROVE_JOIN"]

full_out = {
    "scan_stats": DATA["stats"],
    "verify_sec": verify_sec,
    "summary": {
        "contradiction_candidates_reviewed": len(c_verdicts),
        "contradiction_bucket_actionable": c_actionable,
        "dup_sub_candidates_reviewed": len(d_verdicts),
        "dup_sub_bucket_actionable": d_actionable,
        "true_contradictions": len(true_contras),
        "partial_tensions": len(partial_tensions),
        "true_duplicates": len(true_dups),
        "true_subsumptions": len(true_subs),
        "ungrouped_reviewed": len(f_verdicts),
        "ungrouped_approved": len(f_approved),
        "ungrouped_precision": round(len(f_approved) / max(len(f_verdicts), 1), 3),
    },
    "true_contradictions": true_contras,
    "partial_tensions": partial_tensions,
    "true_duplicates": true_dups,
    "true_subsumptions": true_subs,
    "approved_family_joins": f_approved,
    "rejected_family_joins": f_rejected,
    "raw_contradiction_verdicts": c_verdicts,
    "raw_dup_sub_verdicts": d_verdicts,
}
(AUDIT_DIR / "phase_c_verified.json").write_text(json.dumps(full_out, indent=2), encoding="utf-8")

# Render clean human-reviewable cleanup proposal Markdown
st = DATA["stats"]
md = [
    "# Phase C Preview — Read-Only Live Cleanup Audit of `ar-agents-remember`",
    "",
    f"- **Scope:** `{st['live_invariants']:,}` live invariants, `{st['live_families']}` live families (`{st['ungrouped_invariants']}` ungrouped) — **100% read-only (`ar-agents-remember` untouched)**",
    f"- **System 1 `v3.1` whole-store scan:** `{st['candidate_pairs_scored']:,}` candidate pairs scored symmetrically + `{st['ungrouped_invariants']}` ungrouped routed in **`{st['total_scan_sec']} s`** on RX 7900 XTX",
    f"- **System 2 (`flash`) verification:** `120` top candidates verified verbatim across `6` parallel agents in **`{verify_sec} s`**",
    "",
    "## Executive Summary",
    "",
    "| Audit Bucket | System-1 Shortlist Reviewed | System-2 Verified Actionable | Precision |",
    "| --- | ---: | ---: | ---: |",
    f"| **Contradiction Candidates** | `{len(c_verdicts)}` | **`{c_actionable}`** *(incl. `{len(true_contras)}` true contradictions, `{len(partial_tensions)}` partial tensions)* | `{100*c_actionable/max(len(c_verdicts),1):.1f}%` |",
    f"| **Duplicate / Subsumption Candidates** | `{len(d_verdicts)}` | **`{d_actionable}`** *(incl. `{len(true_dups)}` duplicates, `{len(true_subs)}` subsumptions)* | `{100*d_actionable/max(len(d_verdicts),1):.1f}%` |",
    f"| **Ungrouped → Live Family (`P >= 0.85`)** | `{len(f_verdicts)}` *(out of `{st['ungrouped_hits_ge_090']}` at `P >= 0.90`!)* | **`{len(f_approved)}` APPROVED** | **`{100*len(f_approved)/max(len(f_verdicts),1):.1f}%`** |",
    "",
    f"## 1. Verified Live Contradictions ({len(true_contras)})",
    "",
]
for i, v in enumerate(true_contras, 1):
    md.append(f"{i}. **`{v['inv_a']}` ↔ `{v['inv_b']}`** *(severity: `{v['severity']}`)*")
    md.append(f"   - **Why:** {v['reasoning']}")
    md.append(f"   - **Proposed fix:** {v['proposed_action']}")

md += ["", f"## 2. Verified Partial Tensions / Stale Clauses ({len(partial_tensions)})", ""]
for i, v in enumerate(partial_tensions, 1):
    md.append(f"{i}. **`{v['inv_a']}` ↔ `{v['inv_b']}`** *(severity: `{v['severity']}`)*")
    md.append(f"   - **Why:** {v['reasoning']}")
    md.append(f"   - **Proposed fix:** {v['proposed_action']}")

md += ["", f"## 3. Verified Live Duplicates ({len(true_dups)})", ""]
for i, v in enumerate(true_dups, 1):
    md.append(f"{i}. **`{v['inv_a']}` ↔ `{v['inv_b']}`** *(severity: `{v['severity']}`)*")
    md.append(f"   - **Why:** {v['reasoning']}")
    md.append(f"   - **Proposed fix:** {v['proposed_action']}")

md += ["", f"## 4. Verified Subsumptions ({len(true_subs)})", ""]
for i, v in enumerate(true_subs, 1):
    md.append(f"{i}. **`{v['inv_a']}` ↔ `{v['inv_b']}`** (`{v['verdict']}`)")
    md.append(f"   - **Why:** {v['reasoning']}")
    md.append(f"   - **Proposed fix:** {v['proposed_action']}")

md += [
    "",
    f"## 5. Verified Ungrouped → Live Family Placements ({len(f_approved)}/{len(f_verdicts)} Approved)",
    "",
    "| Invariant | Target Live Family | Rationale |",
    "| --- | --- | --- |",
]
for v in f_approved:
    md.append(f"| `{v['inv_id']}` | `{v['family_id']}` | {v['reasoning']} |")

md += ["", f"### Rejected Ungrouped Suggestions ({len(f_rejected)})", ""]
for v in f_rejected:
    md.append(f"- `{v['inv_id']}` ✗ `{v['family_id']}`: {v['reasoning']}")

report = "\n".join(md) + "\n"
(AUDIT_DIR / "phase_c_cleanup_proposal.md").write_text(report, encoding="utf-8")
print(report[:3500])
