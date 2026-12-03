# Plan 002 Phase 0 Option 1a — Write-Enabled Full-Curation Replay Report

- **Generated:** `2026-12-03T01:20:03.605183+00:00` (`run_phase0_1a_write_eval/v1.2`)
- **Model:** `gemini-4-neon-high` (effort `high`), Arm `A2_fea_r05_full` (post-`FEA-R05` AR @ `1e01b7e9a`)
- **Runs:** `6/6` succeeded, **`5/6` passed real AR `evaluate_leaf_gate`** (`state == pass`, `openItemCount == 0`, `violationCount == 0`, `code_repo_clean == true`)
- **Phase 0 Triage-Time Gate Verdict:** **`PASS_CLEAR`** — Real E2E ML-compressible triage share clears >=25% bar on BOTH pooled (41.2%) and median (38.3%) across 5 fully-closed write-enabled runs (time-to-first-write pooled=39.6%).

## 1. Real End-to-End Phase Breakdown (Zero Scaling Factor!)

*(Computed over `5` fully-closed runs; total E2E wall = `5323.8s` [`88.7 min`], mean = `1064.8s`/run, median = `1050.5s`/run.)*

| Phase | Pooled Wall (s) | Reasoning / Tool (s) | Pooled E2E Share | Notes |
|---|---:|---:|---:|---|
| **Bundle build (`FEA-R05`)** | `58.0s` | `— / 58.0s` | `1.1%` | Deterministic CPU (incompressible by ML) |
| **Triage (Def A — tool-class)** | **`2195.7s`** | `1633.5s / 562.2s` | **`41.2%`** | Median `38.3%` (range `25.5%–53.9%`); pre-1st-write `24.1%` |
| **Triage (Def B — time-to-first-write)** | `2107.5s` | `—` | `39.6%` | Median `41.4%` |
| **Authoring (writes, `--commit`, citations)** | `1478.3s` | `704.8s / 773.5s` | `27.8%` | Real handoff JSON + card edits + `knowledge-ingest --commit` + citation refreshes |
| **Gates (`validate`, `worklist`, dry-runs)** | `1591.8s` | `350.7s / 1241.1s` | `29.9%` | Real AR verification loops to `evaluate_leaf_gate == pass` |

- **Tokens (pooled):** input=`2,003,226`, output=`313,675`, thinking=`131,091`, total=`2,316,901`; mean tools/run=`117.2`.
- **History accuracy vs ground truth:** `AFFECTED` TP=`8`, FN=`0`, FP-on-unchanged=`2`.

### Top Tool-Execution Wall-Time Drivers (Pooled Direct Tool Seconds)

| Tool Sublabel | Calls | Direct Tool Wall (s) |
|---|---:|---:|
| `ar_knowledge_validate` | `25` | `971.3s` |
| `edit_file` | `52` | `459.5s` |
| `ar_knowledge_ingest_commit` | `8` | `360.0s` |
| `ar_knowledge_ingest_dryrun` | `10` | `307.9s` |
| `script_read_inspect` | `98` | `280.9s` |
| `ar_knowledge_worklist` | `13` | `194.3s` |
| `read_file` | `183` | `182.3s` |
| `update_steps` | `23` | `111.5s` |
| `write_file` | `17` | `94.2s` |
| `git_inspect` | `36` | `88.6s` |
| `ar_help` | `12` | `51.1s` |
| `read_curator_docs` | `28` | `30.9s` |

## 2. Per-Run Breakdown

| Leaf | Bucket | Rep | Gate Pass? | Open WL | Viol | E2E (s) | Build (s) | Triage A (s / %) | TTFW B (s / %) | Author (s / %) | Gates (s / %) | Tools | Total Tok | New Invs |
|---|---|---:|:---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `261125-DEP-L21` | small | 1 | PASS | 0/26 | 0 | 741.0 | 11.1 | 283.6 (38.3%) | 348.0 (47.0%) | 98.3 (13.3%) | 348.1 (47.0%) | 98 | 427,086 | 0 |
| `261128-LRL-L3` | large | 1 | PASS | 0/65 | 0 | 1050.5 | 11.6 | 355.3 (33.8%) | 373.7 (35.6%) | 364.3 (34.7%) | 319.3 (30.4%) | 139 | 482,736 | 1 |
| `261112-BUG-L76` | large | 1 | FAIL | 0/127 | 0 | 1383.0 | 12.7 | 650.6 (47.0%) | 382.9 (27.7%) | 503.4 (36.4%) | 216.2 (15.6%) | 165 | 559,325 | 2 |
| `261125-DEP-L21` | small | 2 | PASS | 0/26 | 0 | 631.7 | 11.1 | 331.4 (52.5%) | 362.9 (57.5%) | 87.6 (13.9%) | 201.6 (31.9%) | 86 | 331,241 | 0 |
| `261128-LRL-L3` | large | 2 | PASS | 0/63 | 0 | 1192.3 | 11.6 | 303.9 (25.5%) | 493.8 (41.4%) | 362.0 (30.4%) | 514.8 (43.2%) | 122 | 508,852 | 1 |
| `261112-BUG-L76` | large | 2 | PASS | 0/125 | 0 | 1708.3 | 12.7 | 921.5 (53.9%) | 529.1 (31.0%) | 566.1 (33.1%) | 208.0 (12.2%) | 141 | 566,986 | 2 |

---

## 3. Council Audit Disclosures & Sensitivity Analysis (Opus C1–C4 & Riemann Conditions)

### 3.1 Pre-Registration Deviations & Scope Disclosures (Opus C1, C2, C3)
1. **Instrument-fix timing (`v1.0` → `v1.1` → `v1.2`, Opus C1):** Pre-registration (`6eb7eb6`) shipped `v1.0`, whose `extract_cmd_str` looked for top-level `command`/`CommandLine` instead of `agy`'s nested `tool_info.parameters.CommandLine` and fell back to `json.dumps(tool_info)`, falsely matching `open(`/`handoff` inside read-only inspection calls (producing an absurd `0.8%` median pre-first-write triage and `BORDERLINE` `24.3%` pooled / `25.5%` median). `v1.1` (`2969474`) fixed nested `CommandLine` parsing after 4/6 streams existed; `v1.2` fixed 3 additional Riemann cold-audit catches (chained `--help` before `knowledge-validate`, Python `subprocess.run(["agents-remember", ...])`, and strict 500-char truncated heredoc detection) offline on all 6 saved streams. Both Council seats accepted the instrument fix with full disclosure.
2. **Closure-rule tightening (Opus C2):** Pre-registration checked raw `worklist_open_items == 0` + `knowledge-validate ok=true`; `v1.1`/`v1.2` upgraded verification to AR's real closeout gate `evaluate_leaf_gate == pass`. All `6/6` runs hit `openItemCount == 0` and `violationCount == 0`; `261112-BUG-L76 rep1` (`triageA=47.0%`) was excluded from the 5-run closed set solely for 3 due `knowledge-deferral-due-file` items (`DFR-82832Z`, `DFR-NDPEXV`, `DFR-69Y75A`). Including `BUG-L76 rep1` (pre-registered rule) raises pooled `triageA` from `41.2%` to `42.4%` — verdict unchanged.
3. **Excluded timed-out attempt & scope (Opus C3):** `261112-BUG-L76 rep2` timed out on attempt 1 (`1,800s`) before passing cleanly on a fresh sandbox in attempt 2 (`1,708.3s`); excluding timed-out attempt 1 biases mean E2E wall slightly downward. Scope is 3 already-spent leaves (`5` fully-closed runs, `6` total), 1 model (`gemini-4-neon-high`), and AR CLI commands rather than mounted MCP tools.

### 3.2 Sensitivity Table Across Attribution & Baseline Definitions (5 Fully-Closed Runs)

| Definition / Sensitivity Variant | Triage Pooled | Triage Median | Gates Pooled | Gate Reading (`>= 25%`) |
| :--- | ---: | ---: | ---: | :--- |
| **`v1.2` as reported (Riemann Bugs 1–3 fixed)** | **`41.2%`** | **`38.3%`** | **`29.9%`** | **`PASS_CLEAR`** |
| Riemann strict truncated-heredoc re-parse (`reviews/.../riemann.md`) | `26.2%–32.2%` | `30.8%–34.7%` | `41.6%` | **`PASS_CLEAR`** |
| Opus `v1.1` minus harness learning (`ar_help` + `curator_docs/`, `-4.9%`) | `44.1%` | `40.7%` | `24.6%` | **`PASS_CLEAR`** |
| Definition B (time-to-first-write milestone) | `39.6%` | `41.4%` | — | **`PASS_CLEAR`** |
| Analytic proportional reasoning attribution (Opus) | `~30%` | — | — | **`PASS_CLEAR`** |
| Strictest lower bound (`v1.1` pre-1st-write minus learning, Opus) | `24.1%` | `22.4%` | — | `BORDERLINE` (20–25%) |
| Pre-registered broken `v1.0` (`json.dumps` fallback, 6 runs) | `24.3%` | `25.5%` | `44.0%` | `BORDERLINE` (broken instrument) |
| **Post-`FEA-R06` projection (`validate`/`ingest` ~5.5× faster)** | **`~39%–55%`** | — | **`~8%–11%`** | **`PASS_CLEAR` (wide headroom)** |

### 3.3 Phase 3 Headroom & `FEA-R06` Baseline Pinning (Opus C4 & Riemann Condition 2)
- At current post-`FEA-R05` shares (`triage ~30%–41%`), clearing Plan 002's unified **`>= 20%` net E2E reduction** over `A2` requires System 1 to remove **`~49%–67%` of triage time** (including System 1's own dossier runtime).
- Landing **`FEA-R06`** (`tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md`, cutting `knowledge-validate`/`knowledge-ingest` `~44.5s → ~7s`) first delivers an immediate free zero-ML E2E win and lifts post-`FEA-R06` triage share to **`~39%–55%`** (requiring `~36%–51%` triage compression in Phase 3). `protocols/pre_registration_plan002.md` explicitly pins whether `FEA-R06` is included in the Phase 3 `A2` baseline.
- **Council Cold Audits Archived:** `reviews/runs/phase0_1a_write_replay/opus.md` (`AGREE WITH CONDITIONS`) and `reviews/runs/phase0_1a_write_replay/riemann.md` (`AGREE WITH CONDITIONS`) — **2/2 unanimous clearance to execute Plan 002 Phase 1**.
