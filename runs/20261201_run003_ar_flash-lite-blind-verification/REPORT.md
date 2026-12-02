# BLIND Verification Report — `20261201_run003_ar_flash-lite-blind-verification`

- **Split:** `BLIND` — 0% overlap with `DUMMY-6`, `CAP-L1`, `BUG-L62`, `BUG-L60`, `TEMPORAL-12`, `DEP-L8`; frozen `run002` System 1 untouched!
- **Model:** `flash_lite` (`n = 3` repeats per arm per suite)
- **Hypothesis:** Frozen run002 System-1 (clean surface + cos>=0.90 floor) beats symmetric flash_lite Control on 26 completely untouched blind AR items across 4 suites (n=3) without over-grouping or regressions
- **Auto-generated from:** `results.json` (zero hand-edited numbers)

## 1. Combined BLIND Scoreboard (All 26 Untouched Items)

| Arm | Strict Action+Target (`/26`) | Updates (`/5`) | Mints (`/21`) | Existing Fam (`/5`) | **Ungrouped Kept (`/16`)** | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`20.67`** `[21, 21, 20]` | `2.00` `[1, 3, 2]` | `18.67` `[20, 18, 18]` | `4.00` `[4, 4, 4]` | **`10.67`** `[8, 12, 12]` | `0 / 13` | `390.5 s` `[281.1, 592.0, 298.5]` |
| **+ System 1 (Frozen run002)** | **`22.67`** `[19, 24, 25]` | `4.67` `[5, 4, 5]` | `18.00` `[14, 20, 20]` | `3.33` `[4, 3, 3]` | **`11.33`** `[9, 11, 14]` | `0 / 2` | `212.2 s` `[170.7, 146.8, 319.1]` |

## 2. Per-Suite Breakdown

### `BLIND-POST-10` *(in_v31_train_pool: `0/10`; S1-only: upd `0/0`, mint_clean `9/10`)*

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`10.00/10`** `[10, 10, 10]` | `0.00/0` `[0, 0, 0]` | `10.00/10` `[10, 10, 10]` | `0.00/0` `[0, 0, 0]` | `8.67/10` `[8, 10, 8]` | `0 / 0` | `160.3 s` `[132.0, 178.2, 170.6]` |
| **+ System 1 (Frozen run002)** | **`8.67/10`** `[7, 9, 10]` | `0.00/0` `[0, 0, 0]` | `8.67/10` `[7, 9, 10]` | `0.00/0` `[0, 0, 0]` | `7.33/10` `[7, 6, 9]` | `0 / 2` | `71.5 s` `[29.0, 15.2, 170.2]` |

### `BLIND-BUG-L77` *(in_v31_train_pool: `4/5`; S1-only: upd `2/2`, mint_clean `3/3`)*

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`2.33/5`** `[3, 2, 2]` | `0.67/2` `[0, 2, 0]` | `1.67/3` `[3, 0, 2]` | `0.00/1` `[0, 0, 0]` | `1.33/4` `[0, 0, 4]` | `0 / 5` | `76.5 s` `[4.3, 174.0, 51.2]` |
| **+ System 1 (Frozen run002)** | **`3.67/5`** `[2, 4, 5]` | `1.67/2` `[2, 1, 2]` | `2.00/3` `[0, 3, 3]` | `0.33/1` `[1, 0, 0]` | `2.00/4` `[0, 3, 3]` | `0 / 0` | `32.6 s` `[23.3, 51.5, 23.1]` |

### `BLIND-BUG-L32` *(in_v31_train_pool: `2/6`; S1-only: upd `2/2`, mint_clean `4/4`)*

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`4.00/6`** `[4, 4, 4]` | `1.00/2` `[1, 0, 2]` | `3.00/4` `[3, 4, 2]` | `0.00/0` `[0, 0, 0]` | `0.33/1` `[0, 1, 0]` | `0 / 8` | `43.7 s` `[17.0, 86.8, 27.4]` |
| **+ System 1 (Frozen run002)** | **`6.00/6`** `[6, 6, 6]` | `2.00/2` `[2, 2, 2]` | `4.00/4` `[4, 4, 4]` | `0.00/0` `[0, 0, 0]` | `1.00/1` `[1, 1, 1]` | `0 / 0` | `70.8 s` `[51.2, 47.4, 113.7]` |

### `BLIND-BUG-L78` *(in_v31_train_pool: `5/5`; S1-only: upd `1/1`, mint_clean `4/4`)*

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`4.33/5`** `[4, 5, 4]` | `0.33/1` `[0, 1, 0]` | `4.00/4` `[4, 4, 4]` | `4.00/4` `[4, 4, 4]` | `0.33/1` `[0, 1, 0]` | `0 / 0` | `110.1 s` `[127.8, 153.1, 49.3]` |
| **+ System 1 (Frozen run002)** | **`4.33/5`** `[4, 5, 4]` | `1.00/1` `[1, 1, 1]` | `3.33/4` `[3, 4, 3]` | `3.00/4` `[3, 3, 3]` | `1.00/1` `[1, 1, 1]` | `0 / 0` | `37.3 s` `[67.2, 32.7, 12.0]` |

