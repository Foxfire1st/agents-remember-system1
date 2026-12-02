"""
Dynamic workflow: Build clean, frontier-teacher-labeled Dataset v3 inside
experiments/decision-model/datasets/dataset_v3/ (zero mutation to ar-agents-remember).

Phases:
  1. Blind-relabel all 454 real historical transitions from mined_transitions.json
     under one strict 5-class logical rubric (hiding the noisy original Git effect tag).
  2. Grade the 60 highest-signal live candidate pairs from ar-agents-remember
     (including all 50 pairs flagged by v2 + top spot-check pairs) as a clean real-world eval set.
  3. Generate ~240 realistic, domain-authentic AR contrastive pairs targeting the exact
     System-1 blind spots (different actor/role, exception vs default branch, different
     lifecycle phase, parallel config keys, and subtle 1-clause strengthen/weaken on long specs).
"""

import json
from pathlib import Path

WORK_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model")
OUT_DIR = WORK_DIR / "datasets" / "dataset_v3"
OUT_DIR.mkdir(parents=True, exist_ok=True)

RUBRIC = """You are labeling pairs of software specification invariants (Rule A, Rule B) from the `agents-remember` codebase under ONE strict logical rubric. Ignore authoring history; judge PURELY from the logical meaning of A and B:

1. `EQUIVALENT` — A and B express the exact same behavioral obligations, preconditions, and scope (pure rephrasing, terminology cleanup, or clarifying wording that adds no real new obligation or exception).
2. `A_STRONGER` — Every system obeying A automatically obeys B, AND A strictly adds a real extra obligation, stricter bound, wider scope, or fewer exceptions than B (i.e., A subsumes B / B weakens A). They do NOT contradict.
3. `B_STRONGER` — Every system obeying B automatically obeys A, AND B strictly adds a real extra obligation, stricter bound, wider scope, or fewer exceptions than A (i.e., B subsumes A / B strengthens A). They do NOT contradict.
4. `CONTRADICTS` — A and B make mutually incompatible guarantees on overlapping scope: a single system CANNOT satisfy both at once (e.g., different required constant/path/authority for the SAME key/setting/event, or one requires refusal where the other requires admission on the SAME input, or one removes a mandatory guarantee that the other strictly requires). Note: if B changes a concrete required behavior/version/path/policy from X to Y on the same scope, that is `CONTRADICTS`.
5. `COEXISTS` — A and B govern DIFFERENT scopes, actors/roles (e.g., Manager vs Architect), config keys (e.g., unit_case_budget vs integration_case_budget), branches/preconditions (e.g., protocol mismatch vs normal reconnect; legacy v1 vs newly written v2), or mechanisms — both rules can hold simultaneously without contradicting or subsuming each other.

Be strict and consistent! Do NOT label different actors, different config keys, or complementary branches as `CONTRADICTS`."""

LABEL_ITEM_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "idx": {"type": "integer"},
                    "label": {
                        "type": "string",
                        "enum": ["EQUIVALENT", "A_STRONGER", "B_STRONGER", "CONTRADICTS", "COEXISTS"],
                    },
                    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                    "why": {"type": "string"},
                },
                "required": ["idx", "label", "confidence", "why"],
            },
        }
    },
    "required": ["items"],
}

SYNTH_SCHEMA = {
    "type": "object",
    "properties": {
        "pairs": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "rule_a": {"type": "string"},
                    "rule_b": {"type": "string"},
                    "label": {
                        "type": "string",
                        "enum": ["EQUIVALENT", "A_STRONGER", "B_STRONGER", "CONTRADICTS", "COEXISTS"],
                    },
                    "category": {"type": "string"},
                },
                "required": ["rule_a", "rule_b", "label", "category"],
            },
        }
    },
    "required": ["pairs"],
}

# --- Phase 1: Blind-relabel all 454 real historical transitions ---
phase("1. Relabel 454 Real Historical Transitions")
transitions = json.loads((WORK_DIR / "mined_transitions.json").read_text(encoding="utf-8"))
CHUNK = 46
chunks = [
    (c_idx, list(range(start, min(start + CHUNK, len(transitions)))))
    for c_idx, start in enumerate(range(0, len(transitions), CHUNK))
]
log(f"Fanning out {len(transitions)} historical transitions across {len(chunks)} parallel teacher agents...")


def make_relabel_prompt(chunk_info):
    c_idx, idxs = chunk_info
    lines = [
        RUBRIC,
        "",
        f"Grade EVERY pair below (batch {c_idx+1}, {len(idxs)} pairs). Return ALL {len(idxs)} items in `items` with exact `idx`, `label`, `confidence`, and a concise <=15-word `why`. Call `finish` with the result.",
        "",
    ]
    for idx in idxs:
        t = transitions[idx]
        lines.append(f"### Pair idx={idx}")
        lines.append(f"Rule A: {t['old_statement']}")
        lines.append(f"Rule B: {t['new_statement']}")
        lines.append("")
    return "\n".join(lines)


relabel_results = await parallel(
    chunks,
    lambda ch: agent(
        make_relabel_prompt(ch),
        schema=LABEL_ITEM_SCHEMA,
        role=f"Relabel hist batch {ch[0]+1}/{len(chunks)}",
        type_name="research",
    ),
)

relabeled_map = {}
for res in relabel_results:
    for item in res["items"]:
        relabeled_map[int(item["idx"])] = item

relabeled_transitions = []
for idx, t in enumerate(transitions):
    lbl = relabeled_map.get(idx)
    if lbl is None:
        continue
    relabeled_transitions.append({
        **t,
        "clean_label": lbl["label"],
        "clean_confidence": lbl["confidence"],
        "clean_why": lbl["why"],
    })

(OUT_DIR / "relabeled_transitions.json").write_text(
    json.dumps(relabeled_transitions, indent=2), encoding="utf-8"
)
log(f"Relabeled {len(relabeled_transitions)}/{len(transitions)} transitions -> datasets/dataset_v3/relabeled_transitions.json")

# --- Phase 2: Grade 60 highest-signal live pairs (clean live evaluation benchmark) ---
phase("2. Grade 60 Live Candidate Pairs")
v2_res = json.loads((WORK_DIR / "experiment_c_v2_results.json").read_text(encoding="utf-8"))
live_flagged = v2_res["live_flagged_top50"]
# Also pull pinned trap pairs from ar_memory_nli_decisions.json if not in top50
nli_live = json.loads((WORK_DIR / "ar_memory_nli_decisions.json").read_text(encoding="utf-8"))
seen_pairs = {(r["inv_a"], r["inv_b"]) for r in live_flagged}
extra_traps = []
trap_keys = {
    ("INV-3NAQA6", "INV-Q2VTFP"),
    ("INV-EF52CQ", "INV-HC2KB7"),
    ("INV-HC2KB7", "INV-KBXRZC"),
    ("INV-PB6BZ0", "INV-TDHAD1"),
    ("INV-QJANTP", "INV-QV56TX"),
    ("INV-4T6KSE", "INV-BCXFH9"),
    ("INV-B1DZ6W", "INV-KA3FAN"),
    ("INV-FQWZBE", "INV-T1ZJXG"),
    ("INV-MVYAQ0", "INV-ZJTNZY"),
    ("INV-CD2A7H", "INV-6S505X"),
}
for r in nli_live:
    k = (r["inv_a"], r["inv_b"])
    kr = (r["inv_b"], r["inv_a"])
    if (k in trap_keys or kr in trap_keys) and k not in seen_pairs and kr not in seen_pairs:
        extra_traps.append({
            "inv_a": r["inv_a"],
            "inv_b": r["inv_b"],
            "cosine": r["cosine"],
            "shared_files": r["shared_files"],
            "statement_a": r["statement_a"],
            "statement_b": r["statement_b"],
        })
        seen_pairs.add(k)

live_eval_pool = live_flagged + extra_traps
live_chunks = [
    (0, list(range(0, len(live_eval_pool) // 2))),
    (1, list(range(len(live_eval_pool) // 2, len(live_eval_pool)))),
]


def make_live_prompt(ch):
    c_idx, idxs = ch
    lines = [
        RUBRIC,
        "",
        f"Grade EVERY live invariant pair below (batch {c_idx+1}, {len(idxs)} pairs). Return ALL {len(idxs)} items in `items` with exact `idx`, `label`, `confidence`, and concise `why`. Call `finish`.",
        "",
    ]
    for idx in idxs:
        r = live_eval_pool[idx]
        lines.append(f"### Pair idx={idx} ({r['inv_a']} vs {r['inv_b']}, shared_files={r['shared_files']})")
        lines.append(f"Rule A: {r['statement_a']}")
        lines.append(f"Rule B: {r['statement_b']}")
        lines.append("")
    return "\n".join(lines)


live_grade_results = await parallel(
    live_chunks,
    lambda ch: agent(
        make_live_prompt(ch),
        schema=LABEL_ITEM_SCHEMA,
        role=f"Grade live pairs {ch[0]+1}/2",
        type_name="research",
    ),
)

live_map = {}
for res in live_grade_results:
    for item in res["items"]:
        live_map[int(item["idx"])] = item

graded_live = []
for idx, r in enumerate(live_eval_pool):
    lbl = live_map.get(idx)
    if lbl is None:
        continue
    graded_live.append({
        "inv_a": r["inv_a"],
        "inv_b": r["inv_b"],
        "cosine": r["cosine"],
        "shared_files": r["shared_files"],
        "statement_a": r["statement_a"],
        "statement_b": r["statement_b"],
        "clean_label": lbl["label"],
        "clean_confidence": lbl["confidence"],
        "clean_why": lbl["why"],
    })

(OUT_DIR / "graded_live_pairs.json").write_text(
    json.dumps(graded_live, indent=2), encoding="utf-8"
)
log(f"Graded {len(graded_live)}/{len(live_eval_pool)} live pairs -> datasets/dataset_v3/graded_live_pairs.json")

# --- Phase 3: Generate 200 domain-authentic contrastive AR pairs for the exact blind spots ---
phase("3. Generate Targeted Hard Contrastive AR Pairs")
synth_specs = [
    (
        "actors_and_roles",
        """Generate 50 realistic software-specification invariant pairs styled like an agent/worktree/Git/MCP tool system (20-80 words each, crisp engineering prose, varied phrasing — NEVER use the words integration_case_budget, unit_case_budget, task-publication.md, or teardown_providers).
Mix:
- 25 `COEXISTS` pairs where TWO DIFFERENT ACTORS/ROLES govern the same shared file or workflow (e.g., Scheduler vs Worker, Reviewer vs Publisher, Client vs Gateway, Auditor vs Operator, Admin vs Read-only Viewer — both rules can hold at once!).
- 25 `CONTRADICTS` pairs where the EXACT SAME ACTOR/ROLE on the exact same event has mutually incompatible obligations or prohibitions (e.g., one forbids writing before lock, the other writes before lock; one requires refusal, the other silently succeeds).
Return all 50 pairs via `finish`.""",
    ),
    (
        "branches_and_lifecycles",
        """Generate 50 realistic software-specification invariant pairs styled like a distributed developer-tool / Git / HTTP server / cache system (20-80 words each, crisp engineering prose — NEVER mention Paseo, integration_case_budget, unit_case_budget, or teardown_providers).
Mix:
- 25 `COEXISTS` pairs covering: (a) exception/fallback branch vs normal/happy-path branch (e.g., when protocol mismatches reload vs when connection drops reconnect transparently), (b) legacy/migrated records vs newly written records, (c) different lifecycle phases (preview vs apply, init vs teardown, dry-run vs commit).
- 25 `CONTRADICTS` pairs on the EXACT SAME branch/condition/phase with directly incompatible behavior, return code, state transition, or side effect.
Return all 50 pairs via `finish`.""",
    ),
    (
        "directional_strengthen_weaken",
        """Generate 50 realistic software-specification invariant pairs styled like a developer-tool / MCP / cache / database / CLI system (30-100 words each, realistic multi-clause technical prose — NEVER mention integration_case_budget, unit_case_budget, or Paseo).
Mix:
- 25 `A_STRONGER` pairs: Rule A and Rule B describe the same mechanism, and Rule A strictly adds an extra mandatory check, tighter numeric ceiling, broader refusal condition, or removes an exception that Rule B leaves unstated (so obeying A guarantees obeying B, with zero contradiction). Vary length and phrasing — don't just append one sentence to identical text every time; paraphrase naturally on at least half!
- 25 `B_STRONGER` pairs: Rule B strictly strengthens/subsumes Rule A in the same natural, realistic way.
Return all 50 pairs via `finish`.""",
    ),
    (
        "paraphrased_equiv_and_keys",
        """Generate 50 realistic software-specification invariant pairs styled like a developer-tool / build / CI / API / storage system (15-80 words each — NEVER mention integration_case_budget, unit_case_budget, or Paseo).
Mix:
- 25 `EQUIVALENT` pairs: genuinely rephrased duplicates expressing the EXACT SAME technical guarantee using different sentence structure and synonyms (not trivial 1-word edits!).
- 13 `COEXISTS` pairs: near-identical sentence templates naming DIFFERENT config keys, HTTP endpoints, error codes, or file paths (so both hold simultaneously).
- 12 `CONTRADICTS` pairs: near-identical sentence templates naming the EXACT SAME config key, HTTP endpoint, or threshold with conflicting values or rules.
Return all 50 pairs via `finish`.""",
    ),
]

synth_results = await parallel(
    synth_specs,
    lambda sp: agent(
        sp[1],
        schema=SYNTH_SCHEMA,
        role=f"Generate contrastive {sp[0]}",
        type_name="research",
    ),
)

all_synth = []
for (cat, _), res in zip(synth_specs, synth_results):
    for p in res["pairs"]:
        all_synth.append({
            "rule_a": p["rule_a"].strip(),
            "rule_b": p["rule_b"].strip(),
            "label": p["label"],
            "category": f"{cat}:{p.get('category', '')}",
        })

(OUT_DIR / "contrastive_pairs.json").write_text(
    json.dumps(all_synth, indent=2), encoding="utf-8"
)
log(f"Generated {len(all_synth)} targeted contrastive pairs -> datasets/dataset_v3/contrastive_pairs.json")

# Summary counts
from collections import Counter
c_rel = Counter(x["clean_label"] for x in relabeled_transitions)
c_live = Counter(x["clean_label"] for x in graded_live)
c_syn = Counter(x["label"] for x in all_synth)
print(f"DONE! Relabeled hist ({len(relabeled_transitions)}): {dict(c_rel)}")
print(f"Graded live ({len(graded_live)}): {dict(c_live)}")
print(f"Contrastive synth ({len(all_synth)}): {dict(c_syn)}")
