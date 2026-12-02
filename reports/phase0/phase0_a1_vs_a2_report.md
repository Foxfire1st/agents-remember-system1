# Plan 002 Phase 0 Report — `A1_current_curator` vs Zero-ML `A2_worklist_bundle` (`FEA-R04`)

- **Generated (UTC):** `2026-12-02T20:17:11Z`
- **Model:** `Gemini 4 Hydrogen (Medium)` (`n = 2` repeats × `8` leaves × `2` arms = `32` isolated `agy` calls; `0` failures)
- **Harness:** `run_phase0_curator_eval/v1.0` (ref-pruned base-cutoff sandboxes, physically isolated `A1` vs `A2`, fail-closed `satisfiedBy is None` + zero-future-commit verified, AR `bundle_build_sec` included 100% in `A2` wall time)
- **Slice:** `protocols/phase0_slice.json` (`sha256: 48c55ce9f1e52c6a...`, permanently spent on Phase 0)

## 1. Headline Resource & Quality Comparison (Full 8-Leaf Suite)

| Metric | `A1_current_curator` | `A2_worklist_bundle` (Zero ML) | Delta (`A2` vs `A1`) |
| :--- | ---: | ---: | ---: |
| **Total Wall Time (incl. AR bundle build)** | `1889.3s` (mean `118.1s`) | `1231.9s` (mean `77.0s`, build `180.6s`) | **-34.8%** |
| **Total Tool Calls** | `483` (mean `30.2`) | `252` (mean `15.8`) | **-47.8%** |
| **Mean Turns / Leaf** | `1.0` | `1.0` | **+0.0%** |
| **Uncached Input + Output Tokens** | `1,591,108` | `1,841,685` | **+15.7%** |
| **Cache-Read Tokens** | `11,025,559` | `10,471,449` | **-5.0%** |
| **Linked Invariant Coverage** | `49.6%` (`115/232`) | `95.7%` (`222/232`) | `+46.1 pp` |
| **Task 1 `AFFECTED` Recall** | `75.0%` (`15/20`) | `80.0%` (`16/20`) | `+5.0 pp` |
| **Task 1 `AFFECTED` Precision** | `68.2%` (`FP=7`) | `80.0%` (`FP=4`) | `+11.8 pp` |
| **Task 1 `UNCHANGED/MOVED` Specificity** | `45.3%` (`96/212`) | `94.3%` (`200/212`) | `+49.1 pp` |
| **Hallucinated `INV-*` IDs** | `0` | `2` | `+2` |
| **Leaf-Level `needs_new_invariant` Accuracy** | `75.0%` (`12/16`) | `68.8%` (`11/16`) | `-6.2 pp` |

## 2. Deterministic Wall-Time Split & Hard Phase 0 Triage-Time Gate (`D1140` / `Opus C5 & R2-6`)

| Arm | `triage` (s / %) | `authoring` (s / %) | `gates` (in-harness) | E2E `triage` Share (`24.4%` gates) | E2E `triage` Share (`39.4%` gates) |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **`A1_current_curator`** | `1633.4s` (`86.5%`) | `255.9s` (`13.6%`) | `0.0s` | `65.4%` | `52.4%` |
| **`A2_worklist_bundle`** | `888.6s` (`72.1%`) | `343.3s` (`27.9%`) | `0.0s` | **`54.5%`** | **`43.7%`** |

- **Locked Phase 0 Gate Threshold (`D1140`):** Remaining `A2_worklist_bundle` triage share `>= 25%`.
- **Gate Verdict:** **`PASS_CLEAR`** — Remaining A2 triage share is 72.1% raw and 43.7%–54.5% E2E-adjusted (even at 39.4% gate overhead), clearing the >= 25% threshold — Phases 1–2 GPU training are justified.

## 3. Stratified Breakdown by Leaf Size Bucket (`small` / `medium` / `large`)

| Size Bucket | `A1` Mean Wall | `A2` Mean Wall (`Delta`) | `A1` Tools | `A2` Tools (`Delta`) | `A2` Raw Triage % | `A1` → `A2` Linked Cov | `A1` → `A2` Aff Recall |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`small`** | `97.9s` | `55.4s` (-43.4%) | `24.5` | `16.5` (-32.7%) | `78.1%` | `67%` → `100%` | `100%` → `100%` |
| **`medium`** | `110.9s` | `60.8s` (-45.2%) | `32.7` | `12.8` (-60.7%) | `73.4%` | `65%` → `88%` | `50%` → `50%` |
| **`large`** | `138.7s` | `107.6s` (-22.4%) | `31.5` | `18.2` (-42.3%) | `69.4%` | `41%` → `97%` | `81%` → `88%` |

## 4. Per-Leaf Detail (Mean Across Repeats)

| Leaf | Bucket | `A1` Wall | `A2` Wall (`build`) | `A1` Tools | `A2` Tools | `A1`→`A2` Uncached Tok | `A1`→`A2` Cov | `A1`→`A2` Aff TP/GT |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `261125-DEP-L21` | `small` | `94.1s` | `59.6s` (`11.3s`) | `21.0` | `19.5` | `78,322` → `101,448` | `4.0/8` → `8.0/8` | `0.0/0` → `0.0/0` |
| `261125-DEP-L17` | `small` | `101.7s` | `51.3s` (`11.2s`) | `28.0` | `13.5` | `78,764` → `104,444` | `6.0/7` → `7.0/7` | `0.0/0` → `0.0/0` |
| `261125-DEP-L18` | `medium` | `78.0s` | `81.0s` (`10.9s`) | `25.0` | `14.0` | `69,288` → `86,708` | `6.0/12` → `9.0/12` | `0.0/1` → `0.0/1` |
| `261128-LRL-L2` | `medium` | `123.4s` | `46.0s` (`10.5s`) | `30.5` | `13.0` | `128,899` → `105,020` | `6.0/6` → `6.0/6` | `1.0/1` → `1.0/1` |
| `261130-FEA-L2` | `medium` | `131.4s` | `55.4s` (`10.9s`) | `42.5` | `11.5` | `106,417` → `110,949` | `5.0/8` → `8.0/8` | `0.0/0` → `0.0/0` |
| `261112-BUG-L76` | `large` | `156.2s` | `163.8s` (`11.3s`) | `44.0` | `25.0` | `131,664` → `123,625` | `16.5/40` → `40.0/40` | `6.5/8` → `7.0/8` |
| `261128-LRL-L6` | `large` | `138.8s` | `85.8s` (`12.1s`) | `25.0` | `15.0` | `99,175` → `170,050` | `8.0/23` → `21.0/23` | `0.0/0` → `0.0/0` |
| `261128-LRL-L3` | `large` | `121.0s` | `73.2s` (`12.2s`) | `25.5` | `14.5` | `103,024` → `118,600` | `6.0/12` → `12.0/12` | `0.0/0` → `0.0/0` |
