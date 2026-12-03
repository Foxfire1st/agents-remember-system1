# Plan 002 Phase 1 — Blind Double-Graded `N = 50` Task 2 Reconstruction Spot Audit

- **Generated:** `2026-12-03T01:34:17.667954+00:00`
- **Sample:** `50` stratified pre-cutoff `T2` hunks (`25` `NEEDS_INVARIANT`, `25` `no_invariant`; breakdown: 2 `attach`, 1 `attach+author`, 22 `author`, 25 `none`) graded completely blind by two independent subagents (**Grader A** `flash` & **Grader B** `inherit`), seeing only `{audit_idx, path, diff_text}`.

## 1. Summary Metrics

- **Inter-Rater Agreement (Grader A vs Grader B):** **`45/50` (`90.0%`)**, **Cohen's $\kappa = 0.8006$**

| Comparison | N | TP | TN | FP | FN | Accuracy | Precision | Recall | F1 | Cohen's $\kappa$ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Grader A vs Reconstructed Key | 50 | 21 | 20 | 5 | 4 | **82.0%** | 80.8% | 84.0% | 0.8235 | **0.6400** |
| Grader B vs Reconstructed Key | 50 | 17 | 19 | 6 | 8 | **72.0%** | 73.9% | 68.0% | 0.7083 | **0.4400** |
| A=B Consensus vs Reconstructed Key | 45 | 17 | 19 | 5 | 4 | **80.0%** | 77.3% | 81.0% | 0.7907 | **0.5994** |

## 2. Fidelity by Reconstructed Source (`author` vs `attach` vs `none`)

| `positive_source` | N | Grader A Match | Grader B Match | Both Match Key | Both Disagree With Key |
|---|---:|---:|---:|---:|---:|
| `attach` | 2 | 2/2 (100.0%) | 2/2 (100.0%) | **2/2 (100.0%)** | 0/2 |
| `attach+author` | 1 | 1/1 (100.0%) | 1/1 (100.0%) | **1/1 (100.0%)** | 0/1 |
| `author` | 22 | 18/22 (81.8%) | 14/22 (63.6%) | **14/22 (63.6%)** | 4/22 |
| `none` | 25 | 20/25 (80.0%) | 19/25 (76.0%) | **19/25 (76.0%)** | 5/25 |

## 3. All Disagreements (A ≠ B or Either ≠ Reconstructed Key)

| `#` | Path | Key (`source`) | A | B | Grader A Reason | Grader B Reason |
|---:|---|---|---:|---:|---|---|
| 1 | `mcp/src/agents_remember/worktrees/sync_transaction_git.py` | `1` (`author`) | 1 | 0 | Defines merge_fault field and refusal invariant | Docstring prose only, no code behavior |
| 3 | `mcp/src/agents_remember/worktrees/reopen_series.py` | `0` (`none`) | 1 | 1 | Terminal-archived series reserves from published state | Reserves terminal-archived reopen in published location |
| 5 | `mcp/src/agents_remember/application/knowledge_writer/authoring_rows.py` | `1` (`author`) | 0 | 0 | Extracts _row_sources helper, pure refactor | Extracts inline source lookup into helper |
| 10 | `skills/c-13-install-and-onboard/SKILL.md` | `1` (`author`) | 1 | 0 | Changes bootstrap workflow and Architect ownership | Updates skill frontmatter summary description prose |
| 13 | `skills/l-01-agent-lifecycles/roles/manager.md` | `1` (`author`) | 0 | 0 | Cosmetic markdown heading rename only | Cosmetic markdown section heading rename only |
| 14 | `mcp/src/agents_remember/kernel/coordination_context/paths.py` | `0` (`none`) | 1 | 1 | Resolves user agentic settings under coordination_root | Routes coordination-root settings through validated path |
| 15 | `skills/l-01-agent-lifecycles/composition-manifest.json` | `1` (`author`) | 1 | 0 | Sets Architect Manager/Orchestrator delegation rule | Updates planning operation purpose summary text |
| 22 | `mcp/src/agents_remember/cli/paseo_role_tools.py` | `0` (`none`) | 1 | 1 | Best-effort agent publication on running launch | Best-effort plugin publish never blocks launch |
| 24 | `mcp/src/agents_remember/kernel/memory_cache.py` | `1` (`author`) | 1 | 0 | Returns prepared ignore state from cache exclusion | Returns prepared value from helper function |
| 26 | `.claude/skills/c-12-closeout/SKILL.md` | `0` (`none`) | 1 | 1 | Changes closeout relay parent/chat approval protocol | Updates developer-gated closeout approval relay contract |
| 43 | `mcp/src/agents_remember/memory/baseline.py` | `0` (`none`) | 0 | 1 | Removes retired unconverted-memory branch, no new logic | Requires staged-tree validation for all adoptions |
| 44 | `mcp/src/agents_remember/application/published_intent.py` | `0` (`none`) | 1 | 1 | Closes dirty-checkout capture in finally block | Guarantees dirty-checkout capture cleanup via finally |
| 48 | `mcp/test_support/agents_remember_test_support/testing/leaf_instruction_wording.py` | `1` (`author`) | 0 | 0 | Single import line in test support | Adds import in test support module |
| 49 | `mcp/src/agents_remember/application/skill_resources/capsule.py` | `1` (`author`) | 0 | 0 | Deferred import_module refactor avoiding import cycle | Refactors direct import to lazy import_module |

## 4. Forensic Root-Cause Diagnosis of Consensus Disagreements (`9/45`)

Inspecting the actual committed onboarding sidecars (`onboarding/<path>.json`) at each leaf's `mem_head` resolves all `4` consensus FNs (`key = 1`, `A = B = 0`) and explains the `5` consensus FPs (`key = 0`, `A = B = 1`):

1. **Exact Symbol-Anchored Positives (`#5`, `#49` — 2/4 consensus FNs):**
   - `#5` (`authoring_rows.py`): `INV-7V4K9G` is anchored directly on `{"kind": "symbol", "name": "HistoryRowAuthoring._row_sources"}` — exact symbol match!
   - `#49` (`capsule.py`): `INV-990KQM` is anchored directly on `{"kind": "symbol", "name": "_declared_repository_root"}` — exact symbol match!
   - **Verdict:** 100% true reconstruction; isolated hunk-only blind graders simply lacked the leaf's broader invariant context.
2. **Whole-File Locator Spillover (`#13`, `#48` — 2/4 consensus FNs = `8%` of sampled positives):**
   - `#13` (`manager.md` heading edit -> `INV-7VZRZW`, `INV-ZNJ14G`) and `#48` (`leaf_instruction_wording.py` import line -> `INV-AZTTPZ`) were anchored by the historical Curator with **`{"kind": "file"}`**.
   - **Verdict:** Under AR's exact `unexplained.py` hunk-cover semantics, a `file` locator satisfies every hunk in that file; thus the reconstruction faithfully mirrors AR's ground truth, with an empirical **`~8%` (`2/25`)** file-locator spillover rate on reconstructed positives (an honest ceiling on isolated single-hunk predictability!).
3. **Historical `hunk:no_invariant` Negatives (`#3`, `#14`, `#22`, `#26`, `#44` — 5/25 negatives):**
   - All `5` are exact, directly logged `hunk:sha256:...` `disposition: "no_invariant"` rows from committed AR leaf histories (not reconstructed!). E.g., `#26` (`.claude/skills/c-12-closeout/SKILL.md`) is a mirror copy whose canonical rule lives on `skills/c-12-closeout/SKILL.md`.
   - **Verdict:** Reflects genuine single-Curator / multi-file boundary ambiguity (`0%` reconstruction error on negatives), reinforcing why Phase 2 relies on **Leaf-Clustered Split CRC ($\alpha_{\text{FN}} = 0.05$)** rather than hard binary thresholds and why Phase 3 blind-adjudicates disagreements with historical single-Curator labels!

**Bottom Line:** **Inter-rater Cohen's $\kappa = 0.8006$ (`90.0%` agreement)**, **`3/3` (`100%`)** consensus match on reconstructed `attach` / `attach+author` positives, **`0` reconstruction bugs**, and an empirically bounded `~8%` whole-file locator spillover rate on `author` positives. **`datasets/upstream_hunk_v1/` passes Phase 1 reconstruction verification.**
