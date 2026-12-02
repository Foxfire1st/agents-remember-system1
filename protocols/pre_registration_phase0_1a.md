# Pre-Registration — Plan 002 Phase 0 Option 1a (Write-Enabled Full-Curation Replay)

- **Date:** `2026-12-03`
- **Status:** **`PRE-REGISTERED — LOCKED BEFORE ANY OPTION 1a LLM RUN`**
- **Parent Plan:** `tasks/002-plan-v1-diff-to-dossier-curator.md` (`Active`, `D1140`)
- **Motivation:** Both Opus (`reviews/runs/phase0_a1_vs_a2/opus.md`, G1) and Riemann (`reviews/runs/phase0_a1_vs_a2/riemann.md`) established that read-only `--mode plan` Phase 0 could not directly measure real `triage / (triage + authoring + gates)` because authoring was only a closing JSON turn and `gates == 0`. Following `D1142`/`D1145` (`FEA-R05` compact `curation_bundle` landed on `agents-remember` `main @ 1e01b7e9a`, cutting Markdown bytes `-48.9%` across the 8 Phase 0 leaves while adding inline invariant prose and `[retired]` status badges), Option 1a directly measures **real end-to-end write-enabled curation** with **zero scaling factor**.

---

## 1. Slice & Zero-Burn Policy

- **Leaves (3 size-stratified leaves ALREADY permanently spent in Phase 0 — `0` fresh Phase 3 leaves burned; `protocols/phase0_1a_slice.json` SHA-256 `f3c4cbc0356bd5e2d8eca407601a97427ffff862097e61b6a2046c07e86710af`):**
  1. `261125-DEP-L21` (small: `26` open worklist items, `59.3 KB` `FEA-R05` bundle, `11.08s` build)
  2. `261128-LRL-L3` (medium-bundle / large-history: `85` open worklist items, retired `INV-WC3BS4`, `105.4 KB` `FEA-R05` bundle, `11.59s` build)
  3. `261112-BUG-L76` (large: `135` open worklist items, `346.9 KB` `FEA-R05` bundle, `12.70s` build)
- **Arm:** `A2_fea_r05_full` (single arm measuring today's post-`FEA-R05` AR Curator end-to-end).
- **Model & Mode:** `gemini-4-neon-high` (`effort=high`, matching production AR Curators under `D1129`), `agy --mode auto --dangerously-skip-permissions --disable-slash-commands --output-format stream-json`.
- **Replicates:** `2` independent seeds/runs per leaf (`3 × 2 = 6` write-enabled runs total), each in its own freshly materialized writable `/tmp/phase0_1a_sandboxes/runs/<leaf_id>__rep<r>/` directory.

---

## 2. Isolation, Leakage & Gate Closure Rules

- **Ref-pruned sandboxes:** `code_repo` pruned at `code_head` (`rev-list --all == rev-list code_head`); `memory_repo` pruned at `mem_base` (`rev-list --all == rev-list mem_base`, `0` future commits, `0` `knowledge/history/<leaf_id>*` files).
- **Real AR tools inside `/tmp`:** Synthetic valid leaf `series-contract.md` + `task.json` pointing strictly to `<run_dir>/{code_repo,memory_repo}`; read-only AR Curator manuals copied into `<run_dir>/curator_docs/`.
- **Independent post-run verification (`fully_closed`):** Harness independently re-runs `agents-remember knowledge-worklist --contract ... --no-persist` and `agents-remember knowledge-validate --code ... --base <mem_base> --json ...` and checks `code_repo` cleanliness (`git status --porcelain == ""` and `HEAD == code_head`). A run is `fully_closed == true` iff:
  - `worklist_state == "complete"` AND `worklist_open_items == 0`,
  - `validator_ok == true` AND `validator_refusal_count == 0`, AND
  - `code_repo_clean == true`.

---

## 3. Dual-Definition Phase-Time Accounting & Hard Gate Rule (Zero Scaling Factor)

Every streamed `agy` NDJSON event is stamped with monotonic `_rx_ts` in real time. Both definitions are reported side by side:

1. **Definition A (Primary — Per-Turn Tool-Class Attribution, Plan 002 §5 Opus R2-6):**
   - `triage`: read/inspect tools and read-only shell commands + attributed reasoning time.
   - `authoring`: file writes/edits, `knowledge-ingest --commit`, `memory-citations --fix`, mutating format/brief commands + attributed reasoning time.
   - `gates`: `knowledge-worklist`, `knowledge-validate`, `knowledge-ingest` dry-run (no `--commit`), read-only check commands + attributed reasoning time.
   - `bundle_build`: pre-run deterministic `FEA-R05` `curation-bundle` build seconds (incompressible by ML).
2. **Definition B (Milestone Boundary — Time-to-First-Write):**
   - `triage_ttfw_sec`: elapsed LLM wall-time until the first mutating tool or `knowledge-ingest` call.

**Primary Gate Metric (ML-Compressible Triage Share of Real E2E Curation):**
$$\text{triage\_share\_e2e} = \frac{\text{triage\_sec}}{\text{bundle\_build\_sec} + \text{triage\_sec} + \text{authoring\_sec} + \text{gates\_sec}}$$

**Locked Gate Decision Rule (`D1140`):**
- **`INCOMPLETE_RUNS`:** fewer than `4/6` runs reach `fully_closed == true`.
- **`PASS_CLEAR`:** BOTH pooled and median `triage_share_e2e >= 25.0%` across `fully_closed` runs -> proceed to Plan 002 Phase 1–2!
- **`FAIL_CEILING`:** pooled `triage_share_e2e < 20.0%` AND median `triage_share_e2e < 20.0%` AND pooled `triage_ttfw_share_e2e < 20.0%` -> **STOP Plan 002 Phase 1–2 triage ML training** (post-`FEA-R05` triage is already too small to clear the `>= 20%` net E2E shipping bar); pivot GPU effort to Track A (Whole-Memory Consolidator) or authoring/gate acceleration!
- **`BORDERLINE`:** otherwise -> present full wall-time, token, and quality trade-off to the Developer before any GPU spend.
