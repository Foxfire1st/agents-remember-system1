# Plan 002 Phase 0 Option 1a — Write-Enabled Full-Curation Replay Report

- **Generated:** `2026-12-03T01:12:35.450085+00:00` (`run_phase0_1a_write_eval/v1.1`)
- **Model:** `gemini-4-neon-high` (effort `high`), Arm `A2_fea_r05_full` (post-`FEA-R05` AR @ `1e01b7e9a`)
- **Runs:** `6/6` succeeded, **`5/6` passed real AR `evaluate_leaf_gate`** (`state == pass`, `openItemCount == 0`, `violationCount == 0`, `code_repo_clean == true`)
- **Phase 0 Triage-Time Gate Verdict:** **`PASS_CLEAR`** — Real E2E ML-compressible triage share clears >=25% bar on BOTH pooled (49.2%) and median (49.1%) across 5 fully-closed write-enabled runs (time-to-first-write pooled=39.6%).

## 1. Real End-to-End Phase Breakdown (Zero Scaling Factor!)

*(Computed over `5` fully-closed runs; total E2E wall = `5323.8s` [`88.7 min`], mean = `1064.8s`/run, median = `1050.5s`/run.)*

| Phase | Pooled Wall (s) | Reasoning / Tool (s) | Pooled E2E Share | Notes |
|---|---:|---:|---:|---|
| **Bundle build (`FEA-R05`)** | `58.0s` | `— / 58.0s` | `1.1%` | Deterministic CPU (incompressible by ML) |
| **Triage (Def A — tool-class)** | **`2619.1s`** | `1828.4s / 790.7s` | **`49.2%`** | Median `49.1%` (range `33.8%–62.2%`); pre-1st-write `28.7%` |
| **Triage (Def B — time-to-first-write)** | `2107.5s` | `—` | `39.6%` | Median `41.4%` |
| **Authoring (writes, `--commit`, citations)** | `1336.7s` | `568.2s / 768.5s` | `25.1%` | Real handoff JSON + card edits + `knowledge-ingest --commit` + citation refreshes |
| **Gates (`validate`, `worklist`, dry-runs)** | `1310.0s` | `292.3s / 1017.7s` | `24.6%` | Real AR verification loops to `evaluate_leaf_gate == pass` |

- **Tokens (pooled):** input=`2,003,226`, output=`313,675`, thinking=`131,091`, total=`2,316,901`; mean tools/run=`117.2`.
- **History accuracy vs ground truth:** `AFFECTED` TP=`8`, FN=`0`, FP-on-unchanged=`2`.

### Top Tool-Execution Wall-Time Drivers (Pooled Direct Tool Seconds)

| Tool Sublabel | Calls | Direct Tool Wall (s) |
|---|---:|---:|
| `ar_knowledge_validate` | `18` | `711.8s` |
| `script_read_inspect` | `105` | `467.2s` |
| `edit_file` | `52` | `459.5s` |
| `ar_knowledge_ingest_commit` | `8` | `360.0s` |
| `ar_knowledge_ingest_dryrun` | `10` | `307.9s` |
| `read_file` | `211` | `213.2s` |
| `ar_knowledge_worklist` | `13` | `194.3s` |
| `ar_help` | `14` | `130.2s` |
| `update_steps` | `23` | `111.5s` |
| `write_file` | `17` | `94.2s` |
| `git_inspect` | `36` | `88.6s` |
| `shell_read_inspect` | `39` | `28.1s` |

## 2. Per-Run Breakdown

| Leaf | Bucket | Rep | Gate Pass? | Open WL | Viol | E2E (s) | Build (s) | Triage A (s / %) | TTFW B (s / %) | Author (s / %) | Gates (s / %) | Tools | Total Tok | New Invs |
|---|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `261125-DEP-L21` | small | 1 | PASS | 0/26 | 0 | 741.0 | 11.1 | 283.6 (38.3%) | 348.0 (47.0%) | 98.3 (13.3%) | 348.1 (47.0%) | 98 | 427,086 | 0 |
| `261125-DEP-L21` | small | 2 | PASS | 0/26 | 0 | 631.7 | 11.1 | 331.4 (52.5%) | 362.9 (57.5%) | 87.6 (13.9%) | 201.6 (31.9%) | 86 | 331,241 | 0 |
| `261128-LRL-L3` | large | 1 | PASS | 0/65 | 0 | 1050.5 | 11.6 | 355.3 (33.8%) | 373.7 (35.6%) | 364.3 (34.7%) | 319.3 (30.4%) | 139 | 482,736 | 1 |
| `261128-LRL-L3` | large | 2 | PASS | 0/63 | 0 | 1192.3 | 11.6 | 585.7 (49.1%) | 493.8 (41.4%) | 362.0 (30.4%) | 233.0 (19.5%) | 122 | 508,852 | 1 |
| `261112-BUG-L76` | large | 1 | FAIL | 0/127 | 0 | 1383.0 | 12.7 | 808.6 (58.5%) | 382.9 (27.7%) | 388.8 (28.1%) | 172.9 (12.5%) | 165 | 559,325 | 2 |
| `261112-BUG-L76` | large | 2 | PASS | 0/125 | 0 | 1708.3 | 12.7 | 1063.1 (62.2%) | 529.1 (31.0%) | 424.5 (24.9%) | 208.0 (12.2%) | 141 | 566,986 | 2 |
