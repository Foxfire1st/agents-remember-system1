# Run Report — `20261201_run002_ar_flash-lite-near-identical-floor`

- **Split:** `DEV` *(DEV iteration — NOT a blind validation claim!)*
- **Model:** `flash_lite` (`n = 3` repeats per arm per suite)
- **Hypothesis:** Adding cos>=0.90 & p_action>=0.25 near-identical floor surfaces subtle verbatim updates (TEMPORAL-12-12, DEP-L8-2) while keeping clean mints FP-free and improving flash_lite DEV strict AT (n=3)
- **Surface change tested:** Suppress `Nearest neighbor` on clean items + suppress all `FAM-ID` strings when `P < 0.85`
- **Auto-generated from:** `results.json` (zero hand-edited numbers)

## 1. Combined Scoreboard (All 18 Items: `TEMPORAL-12` + `DEP-L8`)

| Arm | Strict Action+Target (`/18`) | Updates (`/7`) | Mints (`/11`) | Existing Fam (`/2`) | **Ungrouped Kept (`/16`)** | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`13.33`** `[9, 15, 16]` | `5.33` `[6, 5, 5]` | `8.00` `[3, 10, 11]` | `1.33` `[2, 2, 0]` | **`10.33`** `[4, 16, 11]` | `0 / 18` | `73.7 s` `[47.6, 87.8, 85.6]` |
| **+ System 1 (Clean Surface)** | **`17.33`** `[18, 17, 17]` | `7.00` `[7, 7, 7]` | `10.33` `[11, 10, 10]` | `2.00` `[2, 2, 2]` | **`14.00`** `[16, 13, 13]` | `0 / 0` | `67.0 s` `[60.2, 62.1, 78.6]` |

## 2. Per-Suite Breakdown

### `TEMPORAL-12`

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`8.00/12`** `[3, 9, 12]` | `3.00/4` `[3, 2, 4]` | `5.00/8` `[0, 7, 8]` | `0.00/0` `[0, 0, 0]` | `6.67/12` `[0, 12, 8]` | `0 / 18` | `41.6 s` `[20.5, 54.8, 49.6]` |
| **+ System 1 (Clean Surface)** | **`11.33/12`** `[12, 11, 11]` | `4.00/4` `[4, 4, 4]` | `7.33/8` `[8, 7, 7]` | `0.00/0` `[0, 0, 0]` | `11.33/12` `[12, 11, 11]` | `0 / 0` | `29.1 s` `[26.8, 16.3, 44.1]` |

### `DEP-L8`

| Arm | Strict Action+Target | Updates | Mints | Existing Fam | Ungrouped Kept | Ret / Hal Viol. | Mean Time *(incl. S1)* |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | ---: |
| Control (No S1) | **`5.33/6`** `[6, 6, 4]` | `2.33/3` `[3, 3, 1]` | `3.00/3` `[3, 3, 3]` | `1.33/2` `[2, 2, 0]` | `3.67/4` `[4, 4, 3]` | `0 / 0` | `32.0 s` `[27.1, 33.0, 36.0]` |
| **+ System 1 (Clean Surface)** | **`6.00/6`** `[6, 6, 6]` | `3.00/3` `[3, 3, 3]` | `3.00/3` `[3, 3, 3]` | `2.00/2` `[2, 2, 2]` | `2.67/4` `[4, 2, 2]` | `0 / 0` | `37.9 s` `[33.4, 45.7, 34.5]` |

## 3. Exact Misses & Over-Groupings (System-1 Arm)

- **`TEMPORAL-12` r1:** AT_misses=`[]` | over_grouped(`0`)=`[]`
- **`DEP-L8` r1:** AT_misses=`[]` | over_grouped(`0`)=`[]`
- **`TEMPORAL-12` r2:** AT_misses=`[('TEMPORAL-12-3', 'MINT_NEW', 'INV-7WZB6F', '->', 'UPDATE_EXISTING', 'INV-4A68A2')]` | over_grouped(`1`)=`[('TEMPORAL-12-3', 'FAM-KYDGK6')]`
- **`DEP-L8` r2:** AT_misses=`[]` | over_grouped(`2`)=`[('DEP-L8-1', 'FAM-WDBEQS'), ('DEP-L8-5', 'FAM-WDBEQS')]`
- **`TEMPORAL-12` r3:** AT_misses=`[('TEMPORAL-12-10', 'MINT_NEW', 'INV-8QBF57', '->', 'SKIP_DUPLICATE', 'INV-7QYXJP')]` | over_grouped(`1`)=`[('TEMPORAL-12-3', 'FAM-KYDGK6')]`
- **`DEP-L8` r3:** AT_misses=`[]` | over_grouped(`2`)=`[('DEP-L8-1', 'FAM-WDBEQS'), ('DEP-L8-5', 'FAM-WDBEQS')]`
