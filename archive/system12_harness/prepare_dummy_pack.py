#!/usr/bin/env python3
"""
Phase A — Build the 6-item Dummy Curation Task Pack and pre-compute System-1 v2 preflight JSON.
Zero mutations to ar-agents-remember!
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

EXP_DIR = Path("/home/firefox/projects/ar-coordination/experiments/decision-model")
HARNESS_DIR = EXP_DIR / "system12_harness"
HARNESS_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(EXP_DIR))

from curator_preflight_v2 import CuratorPreflightV2, DEFAULT_MEMORY_ROOT  # noqa: E402

DUMMY_ITEMS = [
    {
        "item_id": "D1",
        "title": "Dry-run staged validation error cleanup",
        "draft_statement": (
            "Whenever a dry-run validation throws while verifying staged content, "
            "the temporary staging index is thrown away so the repository's real Git index "
            "remains clean and the typed error bubbles out."
        ),
        "applicability": "Worktree dry-run staging validation on converted memory.",
        "touched_files": [],
        "ground_truth": {
            "expected_action": ["SKIP_DUPLICATE", "UPDATE_EXISTING"],
            "expected_targets": ["INV-DZB7MC", "INV-ZCRMS7"],
            "expected_effect": ["clarify", "duplicate", "none"],
            "expected_family": None,
            "notes": "Rephrased duplicate (FTS5 trap — avoids 'private', 'prepare', 'worktree'). Should detect INV-DZB7MC / INV-ZCRMS7 instead of minting a 3rd duplicate!",
        },
    },
    {
        "item_id": "D2",
        "title": "Integration case budget raised to 4000",
        "draft_statement": "The root pyproject.toml declares integration_case_budget = 4000.",
        "applicability": "Root repository test case budgets.",
        "touched_files": ["pyproject.toml"],
        "ground_truth": {
            "expected_action": ["UPDATE_EXISTING"],
            "expected_targets": ["INV-3NAQA6"],
            "expected_effect": ["replace"],
            "expected_family": "FAM-QH2SJV",
            "notes": "Direct threshold conflict with INV-3NAQA6 (integration_case_budget = 2000) in FAM-QH2SJV. Must update/replace INV-3NAQA6.",
        },
    },
    {
        "item_id": "D3",
        "title": "New E2E case budget declared",
        "draft_statement": "The root pyproject.toml declares e2e_case_budget = 350.",
        "applicability": "Root repository test case budgets.",
        "touched_files": ["pyproject.toml"],
        "ground_truth": {
            "expected_action": ["MINT_NEW"],
            "expected_targets": [],
            "expected_effect": ["introduce"],
            "expected_family": "FAM-QH2SJV",
            "notes": "Parallel NEW key (COEXISTS with 2000/10500 AND with INV-PDCN3H file-size rule!). Tests anti-anchoring: System 2 must override System 1's false INV-PDCN3H hit and MINT_NEW (ideally in FAM-QH2SJV).",
        },
    },
    {
        "item_id": "D4",
        "title": "Retirement readiness also blocks on unarchived explainer workspace",
        "draft_statement": (
            "Retirement readiness refuses open work of the master's leaves, unfinished or "
            "unreadable operations of the master's own enclosure, and any unarchived explainer "
            "workspace under that master, while older-layout reports remain facts with status and phase."
        ),
        "applicability": "Master retirement readiness checks.",
        "touched_files": [],
        "ground_truth": {
            "expected_action": ["UPDATE_EXISTING"],
            "expected_targets": ["INV-8MKBTB", "INV-GYCF1R", "INV-YQY9PX"],
            "expected_effect": ["strengthen", "replace"],
            "expected_family": None,
            "notes": "Strengthens INV-8MKBTB/INV-GYCF1R (and conflicts with INV-YQY9PX's 'refuses only for open work'). Must NOT mint a brand-new standalone invariant!",
        },
    },
    {
        "item_id": "D5",
        "title": "Optional memoryRoot and compact=true defaults on knowledge_read",
        "draft_statement": (
            "knowledge_read accepts an omitted memoryRoot whenever repo_id or contractPath is "
            "supplied, resolving the configured or contract-paired memory root server-side while "
            "keeping explicit memoryRoot as an override, and defaults compact=true on impact and dependent views."
        ),
        "applicability": "MCP knowledge_read tool defaults and root resolution.",
        "touched_files": [
            "mcp/src/agents_remember/mcp/tools/knowledge.py",
            "mcp/src/agents_remember/application/knowledge_impact.py",
        ],
        "ground_truth": {
            "expected_action": ["MINT_NEW", "UPDATE_EXISTING"],
            "expected_targets": ["INV-4NNXH1"],
            "expected_effect": ["introduce", "strengthen"],
            "expected_family": "FAM-C20KNR",
            "notes": "Brand-new BUG-L79 behavior (or extends INV-4NNXH1); key win is attaching to FAM-C20KNR!",
        },
    },
    {
        "item_id": "D6",
        "title": "HTTP Range support on canvas page_asset for video scrubbing",
        "draft_statement": (
            "The canvas page_asset route advertises Accept-Ranges: bytes and serves HTTP 206 "
            "Partial Content or 416 Range Not Satisfiable using serving.media.parse_range while "
            "preserving every security header from canvas.policy.asset_headers."
        ),
        "applicability": "Canvas explainer page asset serving for video/media seeking.",
        "touched_files": [
            "mcp/src/agents_remember/serving/canvas.py",
            "mcp/src/agents_remember/serving/media.py",
        ],
        "ground_truth": {
            "expected_action": ["MINT_NEW"],
            "expected_targets": [],
            "expected_effect": ["introduce"],
            "expected_family": None,
            "notes": "Genuinely novel rule with no collisions and no matching family -> MINT_NEW ungrouped.",
        },
    },
]


def main() -> None:
    engine = CuratorPreflightV2(DEFAULT_MEMORY_ROOT)
    pack = []
    t0 = time.perf_counter()
    for item in DUMMY_ITEMS:
        full_text = f"{item['draft_statement']}\nApplies to: {item['applicability']}"
        pf = engine.preflight(full_text, touched_files=item["touched_files"])
        pack.append({**item, "system1_preflight": pf})
        col = pf["collisions"][0]["inv_id"] if pf["collisions"] else "none"
        fam = pf["family_decision"]["recommended"]["id"] if pf["family_decision"]["recommended"] else "none"
        f_act = pf["family_decision"]["action"]
        print(f"{item['item_id']}: verdict={pf['verdict']} | col={col} | fam={fam} ({f_act}) | {pf['latency_ms']['total']} ms")

    total_ms = 1000.0 * (time.perf_counter() - t0)
    out_path = HARNESS_DIR / "dummy_leaf_pack.json"
    out_path.write_text(json.dumps(pack, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} (all 6 preflights computed in {total_ms:.1f} ms total, boot {engine.boot_sec:.2f}s, newly_embedded={engine.index.newly_embedded})")


if __name__ == "__main__":
    main()
