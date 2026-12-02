# Isolated S1 vs Base S2 Eval (Full Resource Telemetry) — `20261202_run009_s1_isolated_telemetry_hydrogen`

- **Model:** `Gemini 4 Hydrogen (Medium)` via `agy --output-format stream-json` (`n=3` repeats, `concurrency=6`, `35` items across `14` suites)
- **Classification:** `ISOLATED_S1_DIAGNOSTIC_RERUN` (same 35 v1 items from Round 3, now permanently DEV; **NO `A2` `knowledge_read` dump attached** — pure `S1` vs `Base S2` vs `Pure S1 + S2`)
- **Max Prompt Chars:** `{'A1_base_s2': 4983, 'B1_s1_plus_s2': 12946}` | **Scorer:** `strict_scorer/v2.0` | **Telemetry:** `telemetry.json` (`v3` fail-closed verified: `0` null tokens, `0` null tool_calls, `0` missing items)
- **Checkpoints:** spec `5d84ac73468b023a…` | family `c0fa4af5a4ff54ee…` | dataset `d161c9b8b5d56e25…`
- **Headline (`B1: Pure S1 + S2` vs `A1: Base S2`):** Pooled majority `+0` (`+0/-0`, exact McNemar `p = 1.0`) | Wall `-14.7%` | Tool calls `-20.1%` | Uncached In+Out `-6.9%` | Total incl. cache `-24.4%`

## 1. Combined Accuracy Scoreboard (Mean per Repeat & `[r1..rn]`)

| Arm | Strict Action+Target (`/35`) | Updates (`/15`) | Mints (`/20`) | Existing Fam (`/13`) | Ungrouped (`/18`) | Skip-Dup on Upd (`tot`) | Missing / Halluc / Retired (`tot`) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | :---: |
| `S1_only` *(zero-LLM)* | **32/35** | 14/15 | 18/20 | 12/13 | 5/18 | 0 | 0 / 0 / 0 |
| `A1_base_s2` | **32.33/35** `[33, 32, 32]` | 13.33/15 | 19.00/20 | 13.00/13 | 8.33/18 | 2 | 0 / 1 / 0 |
| `B1_s1_plus_s2` | **32.33/35** `[33, 32, 32]` | 13.33/15 | 19.00/20 | 13.00/13 | 8.67/18 | 2 | 0 / 0 / 0 |

## 2. Full Resource Accounting (Mean per Repeat — Mandatory Telemetry)

| Arm | Total Wall Sec *(Preflight + LLM)* | Tool Calls | Turns | Uncached Input | Output *(Thinking)* | **Uncached In + Out** | `cache_read` | **Total Tokens (incl. cache)** | Retries (`tot`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `S1_only` *(zero-LLM)* | **9.5s** *(9.5s + 0.0s)* | **0.0** | 0.0 | 0 | 0 *(0)* | **0** | 0 | **0** | 0 |
| `A1_base_s2` | **1206.2s** *(0.0s + 1206.2s)* | **415.0** `[418, 407, 420]` | 36.0 | 1,411,794 | 124,947 *(79,828)* | **1,536,741** | 6,535,405 | **8,072,146** | 0 |
| `B1_s1_plus_s2` | **1028.5s** *(9.5s + 1019.0s)* | **331.7** `[334, 317, 344]` | 38.7 | 1,310,536 | 120,183 *(75,497)* | **1,430,719** | 4,675,310 | **6,106,029** | 0 |
| **Delta (`B1` vs `A1`)** | **-14.7%** | **-20.1%** | +7.4% | -7.2% | -3.8% | **-6.9%** | -28.5% | **-24.4%** | — |

- **Tool breakdown (mean/repeat):** `A1_base_s2` = `{'run_command': 215.0, 'read_file': 200.0}` | `B1_s1_plus_s2` = `{'read_file': 167.67, 'run_command': 164.0}`

## 3. What `S1` Passed to `S2` (Confidence Bands & Counterfactual Fast-Path Gate)

| S1 Top-1 `P(same_guarantee)` Band | Items | Gold Upd / Mint | `S1_only` Correct | `A1_base_s2` Maj | `B1_s1_plus_s2` Maj |
| --- | ---: | :---: | ---: | ---: | ---: |
| HIGH_MATCH (P >= 0.70) | 15 | 14 / 1 | 14/15 | 14/15 | 14/15 |
| BORDERLINE (0.40 <= P < 0.70) | 2 | 0 / 2 | 1/2 | 2/2 | 2/2 |
| LOW_UNCERTAIN (0.15 <= P < 0.40) | 11 | 1 / 10 | 10/11 | 9/11 | 9/11 |
| CONFIDENT_MINT (P < 0.15) | 7 | 0 / 7 | 7/7 | 7/7 | 7/7 |

### Counterfactual S1 Fast-Path Routing (Auto-resolve confident items with S1; invoke S2 ONLY on uncertain band)

| Routing Policy | Items Sent to S2 (`/35`) | Strict AT Mean (`/35`) | Existing Fam Mean (`/13`) | Wall Sec (`vs A1`) | Tool Calls (`vs A1`) | Uncached In+Out (`vs A1`) | Total Tokens incl. Cache (`vs A1`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FastPath_Strict (S2 only if 0.15 <= P < 0.85) | **14/35** *(skip 21)* | **33.00/35** | 13.00/13 | 523.2s (-56.6%) | 177.7 (-57.2%) | 656,470 (-57.3%) | 3,213,740 (-60.2%) |
| FastPath_Moderate (S2 only if 0.25 <= P < 0.80) | **6/35** *(skip 29)* | **33.00/35** | 13.00/13 | 228.2s (-81.1%) | 82.7 (-80.1%) | 295,536 (-80.8%) | 1,474,440 (-81.7%) |
| FastPath_ActionOnly (S2 only if P >= 0.20, skip confident mints) | **22/35** *(skip 13)* | **33.33/35** | 13.00/13 | 615.8s (-48.9%) | 187.0 (-54.9%) | 880,226 (-42.7%) | 3,464,158 (-57.1%) |

## 4. Stratified Accuracy Slices (`B1: Pure S1 + S2` vs `A1: Base S2`)

| Slice | N (Clusters) | `A1` Maj | `B1` Maj | `B1 - A1` Maj (Wins/Losses) | Exact McNemar `p` | Leaf-Clustered Mean Diff 95% CI |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| POOLED_ALL (35) | 35 (14) | 32 | **32** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
| AR_ALL | 24 (6) | 21 | **21** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
| AR_UPDATES | 9 (3) | 7 | **7** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
| AR_UPDATES_NON_NEAR_COPY | 5 (3) | 3 | **3** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
| AR_MINTS | 15 (5) | 14 | **14** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
| RH_POST_R18 | 4 (4) | 4 | **4** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
| RH_PRE_R18_ALL | 7 (4) | 7 | **7** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
| RH_PRE_R18_DEDUP_INV | 4 (1) | 4 | **4** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
