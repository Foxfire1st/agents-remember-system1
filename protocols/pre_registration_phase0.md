# Pre-Registration — Plan 002 Phase 0 (`A1_current_curator` vs Zero-ML `A2_worklist_bundle`)

- **Date:** `2026-12-02`
- **Plan:** [`tasks/002-plan-v1-diff-to-dossier-curator.md`](../tasks/002-plan-v1-diff-to-dossier-curator.md) (Active, `D1140`)
- **Purpose:** Measure the standalone zero-ML impact of AR's landed `FEA-R04` `curation_bundle` (`main @ b8c568711`) against multi-hop `A1_current_curator`, and evaluate the hard **Phase 0 Triage-Time Gate** (`>= 25%` remaining `A2_worklist_bundle` triage wall-time share) before any Phase 1–2 GPU training begins.

## 1. Locked Experimental Configuration

- **Harness:** `src/eval/run_phase0_curator_eval.py` (`run_phase0_curator_eval/v1.0`)
- **Sandbox Builder:** `src/eval/prepare_phase0_sandboxes.py` (ref-pruned base-cutoff git repos, physically separated `arm_a1_workspace` [no `bundle/`] vs `arm_a2_workspace` [with `bundle/`], fail-closed `state == "complete"`, `all(satisfiedBy is None)`, `0` leaf history files, `0` post-base commits reachable)
- **Model:** `Gemini 4 Hydrogen (Medium)` via `agy --output-format stream-json --disable-slash-commands --mode plan --dangerously-skip-permissions --sandbox --json-schema`
- **Design:** `8` leaves × `2` arms (`A1_current_curator`, `A2_worklist_bundle`) × `n = 2` repeats = **`32` isolated calls** (`concurrency = 4`, `timeout = 300s`, `max_retries = 2`)
- **Slice File:** [`protocols/phase0_slice.json`](phase0_slice.json)
  - **SHA-256:** `48c55ce9f1e52c6a6b7d6a1d494074d22bccdf7c2dd72d7bf7fe3cfe1e243c84`
  - **Era:** Strictly post-cutoff `efc680322..d1c038ea4`, `0` commit overlap with `protocols/registry/dev_inspected_registry.json` v3, excluding `261130-FEA-L4`.
  - **Pool Separation Lock:** All 8 leaves below are **permanently spent on Phase 0** and excluded from Phase 3.

| Leaf | Size Bucket | AR Bundle Build (s) | Bundle MD Size | Linked Items | Unexplained Hunks | GT `AFFECTED` | GT New INVs |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `261125-DEP-L21` | `small` | `11.28s` | `272 KB` | `8` | `4` | `0` | `0` |
| `261125-DEP-L17` | `small` | `11.16s` | `176 KB` | `7` | `44` | `0` | `2` |
| `261125-DEP-L18` | `medium` | `10.95s` | `238 KB` | `9` | `69` | `1` | `1` |
| `261128-LRL-L2` | `medium` | `10.47s` | `149 KB` | `6` | `43` | `1` | `0` |
| `261130-FEA-L2` | `medium` | `10.91s` | `143 KB` | `8` | `36` | `0` | `4` |
| `261112-BUG-L76` | `large` | `11.28s` | `540 KB` | `41` | `38` | `8` | `2` |
| `261128-LRL-L6` | `large` | `12.06s` | `263 KB` | `21` | `43` | `0` | `5` |
| `261128-LRL-L3` | `large` | `12.21s` | `148 KB` | `12` | `49` | `0` | `9` |

## 2. Pre-Registered Wall-Time Split Classifier (`Opus R2-6`)

- Every streamed NDJSON event from `agy` is stamped live with monotonic `_rx_ts = time.perf_counter() - t0`.
- Each tool step is classified deterministically into `triage` (file/diff/memory/bundle inspection), `authoring` (write/drafting tools), or `gates` (verification/coherence/quality checks).
- Each turn's preceding model thinking + generation duration is attributed evenly across the distinct tool classes executed in that turn; pure-reasoning turns (`0` tools) attribute to the next turn's tool class, or to `authoring` if the final turn (synthesizing the structured disposition JSON).
- **Honest E2E Accounting:** `100%` of AR's deterministic `bundle_build_sec` (`~11s/leaf`) is added to `A2_worklist_bundle`'s `triage` and total `wall_sec`.

## 3. Hard Phase 0 Triage-Time Gate (`D1140`)

- Because this read-only `--mode plan` replay omits live disk writes & verification gates, we report BOTH raw in-harness `triage` share AND E2E-adjusted `triage` share scaled by Phase 1.2's empirical `24.4%–39.4%` verification gate overhead:
  - **`PASS_CLEAR`:** Remaining `A2_worklist_bundle` E2E `triage` share `>= 25%` even at `39.4%` gate overhead -> proceed to Plan 002 Phase 1 (dataset builder + native tokenizer audit).
  - **`PASS_CONDITIONAL`:** Straddles `25%` between `24.4%` and `39.4%` gate overhead -> inspect size-bucket stratification before committing GPU compute.
  - **`STOP_SHIP_ZERO_ML_A2`:** Remaining `A2_worklist_bundle` E2E `triage` share `< 25%` even at `24.4%` gate overhead -> declare victory on Phase 0, keep deterministic `curation_bundle` (`A2`) in production, and stop Plan 002 ML!
