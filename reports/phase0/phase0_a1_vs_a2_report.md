# Plan 002 Phase 0 Report (Audited Rev 2) — `A1_raw_repo_no_mcp` vs Zero-ML `A2_worklist_bundle` (`FEA-R04`)

- **Generated (UTC):** `2026-12-02T20:59:54Z` *(re-scored cleanly from saved `runs/20261202_phase0_a1_vs_a2_hydrogen/` raw artifacts after Riemann & Opus cold audits — zero new API calls)*
- **Model:** `Gemini 4 Hydrogen (Medium)` (`n = 2` repeats × `8` leaves × `2` arms = `32` isolated `agy --mode plan` calls; `0` failures, `0` retries)
- **Harness:** `run_phase0_curator_eval/v1.0` (ref-pruned base-cutoff sandboxes, physically isolated `A1` vs `A2`, fail-closed `satisfiedBy is None` + zero-future-commit verified, AR `bundle_build_sec` included 100% in `A2` wall time)
- **Slice:** `protocols/phase0_slice.json` (`sha256: 48c55ce9f1e52c6a...`, permanently spent on Phase 0)
- **Council Cold Audits Folded In:** [`reviews/runs/phase0_a1_vs_a2/opus.md`](../../reviews/runs/phase0_a1_vs_a2/opus.md) (G1, M1–M4, S1–S4) & [`reviews/runs/phase0_a1_vs_a2/riemann.md`](../../reviews/runs/phase0_a1_vs_a2/riemann.md)

> [!WARNING]
> **Phase 0 Triage-Time Gate Verdict: `NOT_MEASURED_PLAN_MODE_ONLY` (`Opus G1`)**
> Read-only `--mode plan` omits real `knowledge_write` authoring, onboarding edits, and verification gates (`gates=0`), so `raw_triage * (1 - g)` cannot estimate real E2E Curator triage share. In absolute terms, A2 ML-compressible LLM triage averaged `44.2s/run` (`55.5s` incl. build) vs Phase 1.2's `102.2 min` median active curation (roughly `4–5%` even at `5x` slower real triage). Measure `triage / total` directly in a write-enabled full-curation replay or real production `curation_bundle` transcripts before committing Phase 1–2 GPU training.

## 1. Headline Resource & Quality Comparison (Full 8-Leaf Read-Only Plan-Mode Suite)

> **Scope Disclosure (`Opus M1/M2/S3/S4`, `Riemann §1`):** Arm `A1` ran on raw `git diff` + `./memory_repo` **without** MCP `knowledge_read` or `knowledge-worklist.json` (`A1_raw_repo_no_mcp`, not a live MCP-equipped Curator). `A2`'s `95.7%` linked coverage (`100.0%` of the `222/222` bundle-present items; `10/232` gap is single-parent replay-base mismatch on `DEP-L18` & `LRL-L6`) is largely built in by the worklist; classification accuracy **given coverage** is therefore reported separately below. `AFFECTED` (`10` distinct items, `8` in `BUG-L76`) and leaf-level `needs_new_invariant` (`16` runs) are too small to claim quality direction.

| Metric | `A1_raw_repo_no_mcp` | `A2_worklist_bundle` (Zero ML) | Delta (`A2` vs `A1`) |
| :--- | ---: | ---: | ---: |
| **Total Wall Time (incl. AR bundle build)** | `1889.3s` (mean `118.1s`) | `1231.9s` (mean `77.0s`, build `180.6s`) | **-34.8%** (`6/8` leaves faster) |
| **Total Tool Calls** | `483` (mean `30.2`) | `252` (mean `15.8`) | **-47.8%** (`8/8` leaves fewer) |
| **Mean Agent Reasoning Steps / Leaf** (`outer turns`) | `17.9` (`1.0`) | `11.8` (`1.0`) | **-34.3%** |
| **Uncached Input Tokens** | `1,370,686` | `1,702,974` | **+24.2%** *(paginating `143–540 KB` bundles)* |
| **Output Tokens** | `220,422` | `138,711` | **-37.1%** |
| **Thinking Tokens** | `117,624` | `86,905` | **-26.1%** |
| **Uncached Input + Output Tokens** | `1,591,108` | `1,841,685` | **+15.7%** |
| **Total Uncached Incl. Thinking (`Opus S2`)** | `1,708,732` | `1,928,590` | **+12.9%** |
| **Cache-Read Tokens** | `11,025,559` | `10,471,449` | **-5.0%** |
| **Linked Invariant Coverage (vs GT / vs Bundle)** | `49.6%` (`115/232`) | `95.7%` (`222/232`; **`100.0%`** `222/222` of bundle) | `+46.1 pp` |
| **Classification Accuracy *Given Coverage* (`Opus M2`)** | `96.5%` (`111/115`) | `97.3%` (`216/222`) | `+0.8 pp` |
| **Unchanged Specificity *Given Coverage* (`Opus M2`)** | `98.0%` (`96/98`) | `98.0%` (`200/204`) | `+0.1 pp` |
| **Task 1 `AFFECTED` Recall** *(n=10 distinct, 8 in `BUG-L76`)* | `75.0%` (`15/20`) | `80.0%` (`16/20`) | `+5.0 pp` |
| **Task 1 `AFFECTED` Precision** | `68.2%` (`FP=7`) | `80.0%` (`FP=4`) | `+11.8 pp` |
| **True Hallucinated `INV-*` IDs (`Opus S1`)** | **`0`** | **`0`** | `0` |
| **Retired-in-Worklist `INV-*` Answered (`INV-WC3BS4`)** | `0` | `2` *(GT `no_impact`, answered correctly)* | `+2` |
| **Leaf-Level `needs_new_invariant` Accuracy** *(T2 unmeasured)* | `75.0%` (`12/16`) | `68.8%` (`11/16`) | `-6.2 pp` |

## 2. Plan-Mode Wall-Time Split & Why the Phase 0 Gate Is `NOT_MEASURED` (`Opus G1` + `Riemann §2`)

| Arm | Total Triage (`build` + LLM) | **ML-Compressible LLM Triage** | Plan-Mode JSON Authoring | In-Harness Gates | Mean LLM Triage / Run |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **`A1_raw_repo_no_mcp`** | `1633.4s` (`86.5%`) | `1633.4s` (`86.5%`) | `255.9s` (`13.6%`) | `0.0s` | `102.1s` |
| **`A2_worklist_bundle`** | `888.6s` (`72.1%`) | **`708.0s` (`57.5%`)** | `343.3s` (`27.9%`) | `0.0s` | **`44.2s`** (`+11.3s` build) |

- **Why the original `raw_triage × (1 - g)` gate formula was invalid (`Opus G1`):** In `--mode plan`, there are zero disk writes (`knowledge_write`), zero onboarding card updates, and zero verification gates (`MQC`/`KIC`/`curator_coherence`). Plan-mode `authoring` (`21.5s/run`) is only the closing JSON turn, whereas Phase 1.2 measured real active curation at **`102.2 min` median** (`AR: 141.7 min`, single-pass `60.3 min`). Comparing `44.3s/run` ML-compressible LLM triage (`55.5s` incl. build) against a `60–142 min` real curation suggests triage could be **single-digit `%`** of real Curator wall time (even at `5×` slower real triage = `~4.6 min`, that is `~4–5%` of `102 min`, far below `25%`).
- **Plan-mode-only authoring sensitivity (`Riemann §2.2`, for completeness — still not real curation):** ML-compressible LLM triage at `39.4%` gates would be `34.8%` (`1×` JSON authoring), `27.2%` (`2×`), and `22.4%` (`3×`).
- **Required to settle the Phase 0 Triage-Time Gate before Phase 1–2 GPU spend:** Measure `triage / (triage + authoring + gates)` **directly with zero scaling factor** via either **(a)** a write-enabled scratch-clone full-curation replay (`knowledge_write` + `MQC`/`KIC`/`coherence` to `ready-for-closeout`), OR **(b)** real production Curator transcripts using `knowledge_read(view="curation_bundle")` on upcoming leaves.

## 3. Slice History & Governance Disclosures (`Opus M3`)

- **`261125-DEP-L26` (dropped pre-run, marked spent):** Built during pre-flight verification at `20:58Z` before `9252cf6` pre-registration and immediately rejected by our fail-closed leak guard because `261125-DEP-L26.json` had been created in an earlier non-`Code-Commit` commit (`67b511836`) and re-curated later. Zero LLM calls were run on it; it was replaced by atomic single-add leaf `261125-DEP-L21` (and `261125-DEP-L19` by `261128-LRL-L3`) before pre-registration, and `261125-DEP-L26` is marked spent.
- **`261130-FEA-L2`:** Previously inspected as the task-doc template during `FEA-R04` drafting (harmless for a frozen LLM, disclosed alongside the `261130-FEA-L4` exclusion).
- **AR Zero-ML Product Findings for `FEA-R04` (`Opus S1/S2`, `Riemann §3`):** (1) `invariantCatalog` currently omits `status` (e.g., `status: "retired"` on `INV-WC3BS4`); exposing `status` in `invariantCatalog` is a clean tiny follow-up. (2) Full Markdown bundles reached `143–540 KB` (`272 KB` on an 8-item leaf), driving `+24.2%` uncached input tokens from `read_file` pagination — compacting unique-match `moved` / `deleteOnly` diff bodies in `render_md.py` is a high-leverage zero-ML improvement.

## 4. Stratified Breakdown by Leaf Size Bucket (`small` / `medium` / `large`)

| Size Bucket | `A1` Mean Wall | `A2` Mean Wall (`Delta`) | `A1` Tools | `A2` Tools (`Delta`) | `A2` ML-Triage % (Plan) | `A1` → `A2` Linked Cov | `A1` → `A2` Acc Given Cov |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`small`** | `97.9s` | `55.4s` (-43.4%) | `24.5` | `16.5` (-32.7%) | `57.8%` | `67%` → `100%` | `100.0%` → `100.0%` |
| **`medium`** | `110.9s` | `60.8s` (-45.2%) | `32.7` | `12.8` (-60.7%) | `55.7%` | `65%` → `88%` | `94.1%` → `100.0%` |
| **`large`** | `138.7s` | `107.6s` (-22.4%) | `31.5` | `18.2` (-42.3%) | `58.4%` | `41%` → `97%` | `96.7%` → `95.9%` |

## 5. Per-Leaf Detail (Mean Across Repeats)

| Leaf | Bucket | `A1` Wall | `A2` Wall (`build`) | `A1` Tools | `A2` Tools | `A1`→`A2` Uncached+Think | `A1`→`A2` Cov | `A1`→`A2` Aff TP/GT |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `261125-DEP-L21` | `small` | `94.1s` | `59.6s` (`11.3s`) | `21.0` | `19.5` | `84,417` → `105,018` | `4.0/8` → `8.0/8` | `0.0/0` → `0.0/0` |
| `261125-DEP-L17` | `small` | `101.7s` | `51.3s` (`11.2s`) | `28.0` | `13.5` | `84,712` → `107,100` | `6.0/7` → `7.0/7` | `0.0/0` → `0.0/0` |
| `261125-DEP-L18` | `medium` | `78.0s` | `81.0s` (`10.9s`) | `25.0` | `14.0` | `74,572` → `89,950` | `6.0/12` → `9.0/12` | `0.0/1` → `0.0/1` |
| `261128-LRL-L2` | `medium` | `123.4s` | `46.0s` (`10.5s`) | `30.5` | `13.0` | `136,312` → `109,326` | `6.0/6` → `6.0/6` | `1.0/1` → `1.0/1` |
| `261130-FEA-L2` | `medium` | `131.4s` | `55.4s` (`10.9s`) | `42.5` | `11.5` | `115,368` → `115,824` | `5.0/8` → `8.0/8` | `0.0/0` → `0.0/0` |
| `261112-BUG-L76` | `large` | `156.2s` | `163.8s` (`11.3s`) | `44.0` | `25.0` | `141,418` → `135,443` | `16.5/40` → `40.0/40` | `6.5/8` → `7.0/8` |
| `261128-LRL-L6` | `large` | `138.8s` | `85.8s` (`12.1s`) | `25.0` | `15.0` | `107,748` → `177,224` | `8.0/23` → `21.0/23` | `0.0/0` → `0.0/0` |
| `261128-LRL-L3` | `large` | `121.0s` | `73.2s` (`12.2s`) | `25.5` | `14.5` | `109,818` → `124,408` | `6.0/12` → `12.0/12` | `0.0/0` → `0.0/0` |
