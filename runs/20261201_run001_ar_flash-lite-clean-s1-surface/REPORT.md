# Run Report — `20261201_run001_ar_flash-lite-clean-s1-surface`

- **Split:** `DEV` *(DEV iteration — NOT a blind validation claim!)*
- **Model:** `flash_lite` (`n = 3` repeats per arm per suite)
- **Hypothesis:** Suppressing Nearest-neighbor INV-ID on clean items and FAM-IDs below P=0.85 eliminates flash_lite DEP-L8 mint regressions and ungrouped over-grouping while preserving TEMPORAL-12 lift (n=3)
- **Surface change tested:** Suppress `Nearest neighbor` on clean items + suppress all `FAM-ID` strings when `P < 0.85`
- **Auto-generated from:** `results.json` (zero hand-edited numbers)

## 1. Combined Scoreboard (All 18 Items: `TEMPORAL-12` + `DEP-L8`)

| Arm | Strict Action+Target (`/18`) | Updates (`/7`) | Mints (`/11`) | Existing Fam (`/2`) | **Ungrouped Kept (`/16`)** | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`14.00`** `[13, 14, 15]` | `6.00` `[6, 6, 6]` | `8.00` `[7, 8, 9]` | `2.00` `[2, 2, 2]` | **`10.33`** `[13, 4, 14]` | `0 / 1` | `93.8 s` `[74.0, 89.8, 117.7]` |
| **+ System 1 (Clean Surface)** | **`16.00`** `[16, 14, 18]` | `6.00` `[5, 6, 7]` | `10.00` `[11, 8, 11]` | `2.00` `[2, 2, 2]` | **`14.67`** `[14, 14, 16]` | `0 / 0` | `65.9 s` `[69.7, 70.3, 57.6]` |

## 2. Per-Suite Breakdown

### `TEMPORAL-12`

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`9.67/12`** `[9, 10, 10]` | `3.00/4` `[3, 3, 3]` | `6.67/8` `[6, 7, 7]` | `0.00/0` `[0, 0, 0]` | `9.33/12` `[12, 4, 12]` | `0 / 0` | `77.6 s` `[55.7, 75.4, 101.8]` |
| **+ System 1 (Clean Surface)** | **`11.33/12`** `[12, 10, 12]` | `3.67/4` `[4, 3, 4]` | `7.67/8` `[8, 7, 8]` | `0.00/0` `[0, 0, 0]` | `12.00/12` `[12, 12, 12]` | `0 / 0` | `40.9 s` `[50.4, 43.3, 29.1]` |

### `DEP-L8`

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`4.33/6`** `[4, 4, 5]` | `3.00/3` `[3, 3, 3]` | `1.33/3` `[1, 1, 2]` | `2.00/2` `[2, 2, 2]` | `1.00/4` `[1, 0, 2]` | `0 / 1` | `16.2 s` `[18.3, 14.5, 15.9]` |
| **+ System 1 (Clean Surface)** | **`4.67/6`** `[4, 4, 6]` | `2.33/3` `[1, 3, 3]` | `2.33/3` `[3, 1, 3]` | `2.00/2` `[2, 2, 2]` | `2.67/4` `[2, 2, 4]` | `0 / 0` | `24.9 s` `[19.3, 27.0, 28.5]` |

## 3. Exact Misses & Over-Groupings (System-1 Arm)

- **`TEMPORAL-12` r1:** AT_misses=`[]` | over_grouped(`0`)=`[]`
- **`DEP-L8` r1:** AT_misses=`[('DEP-L8-2', 'UPDATE_EXISTING', 'INV-EQMWCB', '->', 'MINT_NEW', None), ('DEP-L8-3', 'UPDATE_EXISTING', 'INV-45HR10', '->', 'MINT_NEW', None)]` | over_grouped(`2`)=`[('DEP-L8-1', 'FAM-WDBEQS'), ('DEP-L8-5', 'FAM-WDBEQS')]`
- **`TEMPORAL-12` r2:** AT_misses=`[('TEMPORAL-12-10', 'MINT_NEW', 'INV-8QBF57', '->', 'SKIP_DUPLICATE', 'INV-7QYXJP'), ('TEMPORAL-12-12', 'UPDATE_EXISTING', 'INV-QQ8TQ7', '->', 'MINT_NEW', None)]` | over_grouped(`0`)=`[]`
- **`DEP-L8` r2:** AT_misses=`[('DEP-L8-1', 'MINT_NEW', 'INV-8B9XTK', '->', 'UPDATE_EXISTING', 'INV-45HR10'), ('DEP-L8-5', 'MINT_NEW', 'INV-Y212FN', '->', 'UPDATE_EXISTING', 'INV-EQMWCB')]` | over_grouped(`2`)=`[('DEP-L8-1', 'FAM-WDBEQS'), ('DEP-L8-5', 'FAM-WDBEQS')]`
- **`TEMPORAL-12` r3:** AT_misses=`[]` | over_grouped(`0`)=`[]`
- **`DEP-L8` r3:** AT_misses=`[]` | over_grouped(`0`)=`[]`
