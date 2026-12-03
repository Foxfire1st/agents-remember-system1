# Plan 002 Phase 1 (v2) — Strictly Blind Double-Graded `N = 50` Task 2 Reconstruction Spot Audit

- **Generated:** `2026-12-03T01:57:28.258199+00:00`
- **Blindness Guarantee (`Opus B3`):** Input file `datasets/upstream_hunk_v2/t2_reconstruction_audit_50_blind.json` contains **ONLY `{audit_idx, path, diff_text}`** (0 IDs, 0 features, 0 metadata).
- **Sample:** `50` symmetrically filtered (covered, non-`deleteOnly`) pre-cutoff `T2` hunks (`25` `NEEDS_INVARIANT` sampled proportionally across strata, `25` `no_invariant`; breakdown: 1 `attach`, 7 `author (file_locator_only)`, 17 `author (symbol/line)`, 25 `none`) graded independently by **Grader A** (`flash`) and **Grader B** (`inherit`).

## 1. Headline Label-Fidelity & Inter-Rater Metrics (`Opus C10`)

- **Headline Label Fidelity (A=B Consensus vs Reconstructed Key, `n=49`):** **`63.3%` accuracy**, **Cohen's $\kappa = 0.2711$** (Grader A vs Key: `64.0%`, $\kappa = 0.2800$; Grader B vs Key: `62.0%`, $\kappa = 0.2400$).
- **Inter-Rater Agreement (Grader A vs Grader B):** `49/50` (`98.0%`), Cohen's $\kappa = 0.9533$.

| Comparison | N | TP | TN | FP | FN | Accuracy | Precision | Recall | F1 | Cohen's $\kappa$ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Grader A vs Reconstructed Key | 50 | 11 | 21 | 4 | 14 | **64.0%** | 73.3% | 44.0% | 0.5500 | **0.2800** |
| Grader B vs Reconstructed Key | 50 | 11 | 20 | 5 | 14 | **62.0%** | 68.8% | 44.0% | 0.5366 | **0.2400** |
| A=B Consensus vs Reconstructed Key | 49 | 11 | 20 | 4 | 14 | **63.3%** | 73.3% | 44.0% | 0.5500 | **0.2711** |

## 2. Fidelity by Reconstructed Source (`author` vs `attach` vs `none`)

| `positive_source` | N | Grader A Match | Grader B Match | Both Match Key | Both Disagree With Key |
|---|---:|---:|---:|---:|---:|
| `attach` | 1 | 0/1 (0.0%) | 0/1 (0.0%) | **0/1 (0.0%)** | 1/1 |
| `author (file_locator_only)` | 7 | 1/7 (14.3%) | 1/7 (14.3%) | **1/7 (14.3%)** | 6/7 |
| `author (symbol/line)` | 17 | 10/17 (58.8%) | 10/17 (58.8%) | **10/17 (58.8%)** | 7/17 |
| `none` | 25 | 21/25 (84.0%) | 20/25 (80.0%) | **20/25 (80.0%)** | 4/25 |

## 3. All Disagreements (A ≠ B or Either ≠ Reconstructed Key)

| `#` | Path | Key (`source`) | A | B | Grader A Reason | Grader B Reason |
|---:|---|---|---:|---:|---|---|
| 1 | `dashboard/src/data/reviewFamily.ts` | `1` (`author`) | 0 | 0 | Routine optional display-version fields on review selection type | Adds optional display version fields to TypeScript type. |
| 3 | `mcp/src/agents_remember/kernel/_agentic_settings_sections.py` | `1` (`author`) | 0 | 0 | Routine optional extraArgs config parsing with default | Routine settings field plumbing delegating parsing to helper. |
| 5 | `mcp/src/agents_remember/application/role_capsules/shared_block.py` | `0` (`none`) | 0 | 1 | Routine addition of role name to list | Adds consolidator role to shared capsule block roster. |
| 6 | `scripts/bootstrap-mcp-venv.sh` | `1` (`author`) | 0 | 0 | Comment-only update in bootstrap shell script | Header comment wording tweak in bootstrap script. |
| 9 | `mcp/uv.lock` | `1` (`author`) | 0 | 0 | Routine dependency version bump in lockfile | Lockfile dependency version bump for opentelemetry-instrumentation. |
| 10 | `mcp/test_support/agents_remember_test_support/testing/leaf_instruction_wording.py` | `1` (`attach`) | 0 | 0 | Test-support wording fixture extraction and updates | Test-support wording fixture constants for instruction tests. |
| 12 | `mcp/uv.lock` | `1` (`author`) | 0 | 0 | Routine pyright version bump in lockfile | Lockfile dev dependency version bump for pyright. |
| 14 | `docs/dashboard.md` | `1` (`author`) | 0 | 0 | Documentation update for dashboard launcher fallback | Product documentation update describing launcher pending-options behavior. |
| 15 | `mcp/src/agents_remember/memory/baseline.py` | `0` (`none`) | 1 | 1 | Unconverted memory root returns legacy-format without drift measurement | Returns legacy-format without measuring drift on unconverted memory. |
| 23 | `.cursor/skills/c-13-install-and-onboard/SKILL.md` | `0` (`none`) | 1 | 1 | Restricts curator seat creation to existing leaf tasks | Changes contract: curator seat requires a leaf task document. |
| 27 | `mcp/uv.lock` | `1` (`author`) | 0 | 0 | Routine lockfile hash and version updates | Lockfile sdist and wheel hash updates for pydantic_core. |
| 31 | `mcp/src/agents_remember/canvas/explainer_service.py` | `0` (`none`) | 1 | 1 | Retries seat creation once on explainer-seat-held under same generation | Retries seat creation once under same generation on seat-held. |
| 33 | `mcp/test_support/agents_remember_test_support/testing/leaf_instruction_wording.py` | `1` (`author`) | 0 | 0 | Test-support wording constant additions | Test-support wording expectation constants only. |
| 36 | `mcp/src/agents_remember/application/review_outline.py` | `1` (`author`) | 0 | 0 | Routine field assignment in outline builder | Routine field wiring into review outline entry constructor. |
| 39 | `mcp/src/agents_remember/worktrees/sync_transaction_git.py` | `1` (`author`) | 0 | 0 | Routine private helper signature refactoring | Private helper signature refactoring only. |
| 41 | `dashboard/src/cockpit/RoleChats.tsx` | `1` (`author`) | 0 | 0 | Import-only addition in React component | React hook import addition only. |
| 42 | `mcp/src/agents_remember/memory/knowledge_index/build.py` | `1` (`author`) | 0 | 0 | Routine helper extraction computing record standings | Thin helper wrappers delegating standing derivation to StandingDeriver. |
| 43 | `mcp/src/agents_remember/cli/role_launch_archive.py` | `0` (`none`) | 1 | 1 | Records retired target even for already-archived or gone seats | Records retired targets even for already-archived or gone agents. |
| 44 | `mcp/src/agents_remember/application/knowledge_write_command.py` | `1` (`author`) | 0 | 0 | Routine caller update dropping cwd argument | Call-site update dropping cwd argument from discover call. |

## 4. Scientific Diagnosis of Strictly-Blind v2 Audit Results

Re-running with a **100% stripped blind pack** (`{audit_idx, path, diff_text}` only, `Opus B3`) yielded near-perfect inter-rater agreement (**`49/50 = 98.0%`, $\kappa = 0.9533$**) and surfaced a crucial label-noise finding for Task 2 (`Opus C2/C10`):

1. **`author (file_locator_only)` is `85.7%` (`6/7`) spillover noise:** Three of the seven sampled `only_file_locator` positives (`#9`, `#12`, `#27`) are literally `mcp/uv.lock` dependency hash bumps swept up by a whole-file `{"kind": "file"}` anchor; `#6` (`scripts/bootstrap-mcp-venv.sh` comment) and `#41` (`RoleChats.tsx` import) are likewise non-behavioral hunks inside file-anchored files. Crucially, `t2_post_cutoff_blind` (`0/30`) and `t2_rh_ood` (`0/19`) contain **zero** `only_file_locator` positives, whereas `t2_cal` contains `264/617` (`42.8%`).
2. **`author (symbol/line)` (`10/17 = 58.8%`) & `none` (`20/25 = 80.0%`):** Remaining `symbol/line` disagreements (`#1`, `#3`, `#33`, `#36`, `#39`, `#42`, `#44`) are helper/type/plumbing hunks anchored inside a broader symbol span of a leaf's newly authored invariant (true AR `unexplained.py` coverage, though indistinguishable from routine plumbing without full-leaf context). The `4/25` `none` disagreements (`#15`, `#23`, `#31`, `#43`) are exact committed `hunk:no_invariant` rows (e.g., `#23` `.cursor/skills/...` mirror of `skills/...`).
3. **Phase 2 Action Locked:** Keep `datasets/upstream_hunk_v2/` intact with `label_meta.only_file_locator` flagged (`K_pos_leaves_cal_t2 = 51`), and report Phase 2 `T2` calibration BOTH on all v2 positives (`K = 51`, 1-miss `2/52 = 0.0385`) AND as a pre-registered `T2-NonFile` companion calibration excluding `only_file_locator` spillover (`K = 48`, 1-miss `2/49 = 0.0408 <= 0.05`).
