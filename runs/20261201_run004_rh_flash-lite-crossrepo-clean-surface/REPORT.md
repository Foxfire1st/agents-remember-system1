# Cross-Repo Zero-Shot Report (`ar-rh-proof-skeleton`) — `20261201_run004_rh_flash-lite-crossrepo-clean-surface`

- **Repo:** `ar-rh-proof-skeleton` (100% unseen domain during System-1 training; `RH-R06-Stage00` NEVER run with any System-2 Curator before)
- **Model:** `flash_lite` (`n = 3` repeats per arm per suite)
- **Hypothesis:** Frozen run002 System-1 (clean surface + cos>=0.90 floor) transfers zero-shot to flash_lite (n=3) across 21 Lean/RH items (RH-R20a, RH-R18, RH-R06-Stage00) without small-repo family regressions
- **Auto-generated from:** `results.json` (zero hand-edited numbers)

## 1. Combined Cross-Repo Scoreboard (All 21 Lean/RH Items)

| Arm | Strict Action+Target (`/21`) | Updates (`/12`) | Mints (`/9`) | Existing Fam (`/19`) | **Ungrouped Kept (`/2`)** | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`16.33`** `[13, 15, 21]` | `7.67` `[5, 6, 12]` | `8.67` `[8, 9, 9]` | `13.67` `[18, 12, 11]` | **`0.67`** `[1, 1, 0]` | `0 / 15` | `243.1 s` `[224.3, 268.9, 236.1]` |
| **+ System 1 (Frozen run002)** | **`20.33`** `[21, 19, 21]` | `11.33` `[12, 10, 12]` | `9.00` `[9, 9, 9]` | `16.67` `[15, 18, 17]` | **`0.33`** `[1, 0, 0]` | `0 / 0` | `244.8 s` `[177.8, 349.3, 207.4]` |

## 2. Per-Suite Breakdown

### `RH-R20a` *(S1-only: upd `2/2`, mint_clean `4/4`)*

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`5.67/6`** `[5, 6, 6]` | `2.00/2` `[2, 2, 2]` | `3.67/4` `[3, 4, 4]` | `5.00/6` `[5, 5, 5]` | `0.00/0` `[0, 0, 0]` | `0 / 0` | `108.0 s` `[110.9, 86.6, 126.4]` |
| **+ System 1 (Frozen run002)** | **`6.00/6`** `[6, 6, 6]` | `2.00/2` `[2, 2, 2]` | `4.00/4` `[4, 4, 4]` | `4.67/6` `[4, 5, 5]` | `0.00/0` `[0, 0, 0]` | `0 / 0` | `76.9 s` `[56.7, 120.8, 53.3]` |

### `RH-R18` *(S1-only: upd `3/3`, mint_clean `4/4`)*

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`7.00/7`** `[7, 7, 7]` | `3.00/3` `[3, 3, 3]` | `4.00/4` `[4, 4, 4]` | `4.00/6` `[6, 0, 6]` | `0.00/1` `[0, 0, 0]` | `0 / 7` | `85.7 s` `[62.7, 131.0, 63.3]` |
| **+ System 1 (Frozen run002)** | **`6.33/7`** `[7, 5, 7]` | `2.33/3` `[3, 1, 3]` | `4.00/4` `[4, 4, 4]` | `5.33/6` `[5, 6, 5]` | `0.33/1` `[1, 0, 0]` | `0 / 0` | `89.5 s` `[58.7, 125.3, 84.4]` |

### `RH-R06-Stage00` *(S1-only: upd `7/7`, mint_clean `1/1`)*

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`3.67/8`** `[1, 2, 8]` | `2.67/7` `[0, 1, 7]` | `1.00/1` `[1, 1, 1]` | `4.67/7` `[7, 7, 0]` | `0.67/1` `[1, 1, 0]` | `0 / 8` | `49.5 s` `[50.7, 51.3, 46.4]` |
| **+ System 1 (Frozen run002)** | **`8.00/8`** `[8, 8, 8]` | `7.00/7` `[7, 7, 7]` | `1.00/1` `[1, 1, 1]` | `6.67/7` `[6, 7, 7]` | `0.00/1` `[0, 0, 0]` | `0 / 0` | `78.4 s` `[62.4, 103.2, 69.7]` |

