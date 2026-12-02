# Clean Blind A/B Evaluation Report (`clean_blind_v1`)

**Purpose:** Audit-ready, strictly blind, symmetric, multi-run evaluation of frozen System 1 (`AR-Family-Router-v2` + `AR-Spec-Relation-v3.1`) paired with 3 System-2 Curator models, correcting all methodological flaws identified in earlier exploratory Phase A/B1/B2 runs.

---

## 1. Protocol Guarantees (Zero Confounders)

1. **Strictly Blind Suites (18 items total; ZERO overlap with `DUMMY-6`, `CAP-L1`, `BUG-L62`, `BUG-L60`):**
   - **`TEMPORAL-12` (`12` items: `4` updates + `8` seeded mints, `seed=20261201`):** Every item landed strictly **after** training cutoff `071b9d0b744b` (`071b9d0b744b..13b501e30`). Zero bytes were ever seen during System-1 training, validation, or retrieval tuning.
   - **`DEP-L8` (`6` items: `3` updates + `3` mints, commit `dd778a792`):** Untouched historical Pyrefly-replacement leaf never used in Phase A/B1/B2.
2. **Frozen System 1:** Zero model, threshold, or retrieval edits before or during the benchmark (`curator_preflight_v2.py` as-is).
   - Frozen System-1-only hit rate before System 2 ran:
     - `TEMPORAL-12`: updates Top-1 **`3/4`**, mints clean **`8/8`** (`1.66 s` GPU)
     - `DEP-L8`: updates Top-1 **`1/3`**, mints clean **`3/3`** (`0.82 s` GPU)
3. **Word-for-Word Identical Prompts (`blind_protocol.py`):** Control and System-1 arms share the exact same instructions, coexistence rubric, and family rules. Arm B adds only the neutral System-1 preflight summary + one sentence disclosing it as an unverified hint.
4. **Uniform Strict Deterministic Scoring (`score_blind_strict`):** Zero generous re-counting, zero `in reason` substring matching, hard checks for retired family assignment (`retired_fam_violations`) and nonexistent IDs (`hallucinated_id_violations`).
5. **All 3 Models in One Harness, Multi-Run Repeats:**
   - Gemini `flash`: `n = 2` repeats × 2 suites × 2 arms = `8` runs (`gemini_blind_results.json`)
   - Gemini `flash_lite`: `n = 3` repeats × 2 suites × 2 arms = `12` runs (`gemini_blind_results.json`)
   - `opencode-go:deepseek-v4.1-flash` (`reasoning=high`, `hermes --safe-mode`): `n = 2` repeats × 2 suites × 2 arms = `8` runs (`deepseek_blind_results.json`)

---

## 2. Combined 3-Model Blind Scoreboard (All 18 Items: `TEMPORAL-12` + `DEP-L8`)

| Model (`n` repeats) | Arm | **Strict Action+Target (`/18`)** | Runs (`r1..rn`) | Existing Fam (`/2`) | Ungrouped Kept (`/16`) | Retired / Halluc. Viol. | Mean Wall Time *(incl. S1)* |
| --- | --- | :---: | :---: | :---: | :---: | :---: | ---: |
| **Gemini `flash`** (`n=2`) | Control | **`17.00 / 18`** *(94.4%)* | `[17, 17]` | `2.0 / 2` `[2, 2]` | `16.0 / 16` `[16, 16]` | `0 / 0` | `543.2 s` |
| **Gemini `flash`** (`n=2`) | + System 1 | **`17.00 / 18`** *(94.4%, `±0.0`)* | `[17, 17]` | `2.0 / 2` `[2, 2]` | `16.0 / 16` `[16, 16]` | `0 / 0` | **`481.7 s`** *(`-11.3%`)* |
| **DeepSeek `v4.1-flash` (`high`)** (`n=2`) | Control | **`17.00 / 18`** *(94.4%)* | `[17, 17]` | `2.0 / 2` `[2, 2]` | `14.5 / 16` `[15, 14]` | `0 / 0` | `464.4 s` |
| **DeepSeek `v4.1-flash` (`high`)** (`n=2`) | + System 1 | **`17.00 / 18`** *(94.4%, `±0.0`)* | `[17, 17]` | `1.0 / 2` `[2, 0]` *(regressed)* | `14.0 / 16` `[14, 14]` | `0 / 0` | `465.1 s` *(`+0.2%`, flat)* |
| **Gemini `flash_lite`** (`n=3`) | Control | **`15.00 / 18`** *(83.3%)* | `[14, 16, 15]` | `2.0 / 2` `[2, 2, 2]` | `13.3 / 16` `[10, 14, 16]` | `0 / 6` *(in `r1`)* | `91.4 s` |
| **Gemini `flash_lite`** (`n=3`) | + System 1 | **`16.00 / 18`** *(88.9%, **`+1.0`**)* | `[15, 18, 15]` | `2.0 / 2` `[2, 2, 2]` | **`7.3 / 16`** `[6, 7, 9]` *(regressed)* | `0 / 0` | `95.6 s` *(`+4.6%`)* |

*(Note on `17/18` ceiling: across all 8 `flash` and `deepseek` runs, every single run flagged `TEMPORAL-12-10` (`INV-8QBF57`, historical `MINT_NEW`) as a duplicate/update of existing `INV-7QYXJP`. Strict scoring counts this as `0/1` uniformly across all arms.)*

---

## 3. Suite-by-Suite Breakdown (`TEMPORAL-12` vs `DEP-L8`)

### A. `TEMPORAL-12` (100% Post-Training Temporal Hold-Out: `4` updates + `8` mints)

| Model (`n`) | Arm | Strict AT (`/12`) | Updates (`/4`) | Mints (`/8`) | Ungrouped (`/12`) | Mean Time *(incl. S1)* |
| --- | --- | :---: | :---: | :---: | :---: | ---: |
| `flash` (`n=2`) | Control | `11.00` `[11, 11]` | `4, 4` | `7, 7` | `12, 12` | `324.0 s` |
| `flash` (`n=2`) | + System 1 | `11.00` `[11, 11]` | `4, 4` | `7, 7` | `12, 12` | `305.1 s` *(-5.8%)* |
| `deepseek` (`n=2`) | Control | `11.00` `[11, 11]` | `4, 4` | `7, 7` | `11, 10` | `308.6 s` *(r1 hit `rc=1`, 65 tools)* |
| `deepseek` (`n=2`) | + System 1 | `11.00` `[11, 11]` | `4, 4` | `7, 7` | `10, 10` | `270.4 s` *(-12.4%, 37 tools)* |
| `flash_lite` (`n=3`) | Control | `9.00` `[8, 10, 9]` | `3, 3, 2` | `5, 7, 7` | `6, 10, 12` | `60.9 s` *(6 halluc. IDs in `r1`)* |
| `flash_lite` (`n=3`) | + System 1 | **`11.33`** `[11, 12, 11]` *(**`+2.33`**)* | **`4, 4, 4`** | `7, 8, 7` | `4, 5, 8` *(over-grouped)* | `58.5 s` *(-3.9%, 0 halluc.)* |

### B. `DEP-L8` (Untouched Historical Leaf `dd778a792`: `3` updates + `3` mints; S1-only hit `1/3` updates!)

| Model (`n`) | Arm | Strict AT (`/6`) | Updates (`/3`) | Mints (`/3`) | Existing Fam (`/2`) | Ungrouped (`/4`) | Mean Time *(incl. S1)* |
| --- | --- | :---: | :---: | :---: | :---: | :---: | ---: |
| `flash` (`n=2`) | Control | `6.00` `[6, 6]` | `3, 3` | `3, 3` | `2, 2` | `4, 4` | `219.2 s` |
| `flash` (`n=2`) | + System 1 | `6.00` `[6, 6]` | `3, 3` | `3, 3` | `2, 2` | `4, 4` | `176.5 s` *(-19.5%)* |
| `deepseek` (`n=2`) | Control | `6.00` `[6, 6]` | `3, 3` | `3, 3` | `2, 2` | `4, 4` | `155.7 s` |
| `deepseek` (`n=2`) | + System 1 | `6.00` `[6, 6]` | `3, 3` | `3, 3` | `2, 0` *(r2 regressed)* | `4, 4` | `194.6 s` *(+25.0%)* |
| `flash_lite` (`n=3`) | Control | **`6.00`** `[6, 6, 6]` | `3, 3, 3` | `3, 3, 3` | `2, 2, 2` | `4, 4, 4` | `30.5 s` |
| `flash_lite` (`n=3`) | + System 1 | `4.67` `[4, 6, 4]` *(**`-1.33` worse**)* | `2, 3, 3` | `2, 3, 1` | `2, 2, 2` | `2, 2, 1` *(over-grouped)* | `37.1 s` *(+21.6%)* |

---

## 4. Full DeepSeek `v4.1-flash` (`reasoning=high`, `n=2`) Resource Accounting (Mean per Repeat)

| Suite | Arm | Mean Wall Time | Mean Tool Calls | Uncached Input | Output *(CoT+JSON)* | **Uncached `In + Out`** | `cache_read` | Total Tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `TEMPORAL-12` | Control | `308.6 s` | `51.5` `[65, 38]` | `158,154` | `26,136` | `184,290` | `3,291,456` | `3,475,746` |
| `TEMPORAL-12` | + System 1 | `270.4 s` *(-12.4%)* | `37.0` `[32, 42]` *(-28.2%)* | `111,208` | `26,432` | **`137,640`** *(-25.3%)* | `1,758,720` | `1,896,360` *(-45.4%)* |
| `DEP-L8` | Control | `155.7 s` | `25.5` `[22, 29]` | `63,010` | `13,926` | `76,935` | `594,240` | `671,175` |
| `DEP-L8` | + System 1 | `194.6 s` *(+25.0%)* | `19.5` `[25, 14]` *(-23.5%)* | `81,156` | `18,290` | `99,446` *(+29.3%)* | `673,280` | `772,726` *(+15.1%)* |
| **ALL 18 ITEMS** | **Control** | **`464.4 s`** | **`77.0`** `[87, 67]` | **`221,163`** | **`40,062`** | **`261,225`** | **`3,885,696`** | **`4,146,921`** |
| **ALL 18 ITEMS** | **+ System 1** | **`465.1 s`** *(`+0.2%`)* | **`56.5`** `[57, 56]` *(**`-26.6%`**)* | **`192,364`** | **`44,722`** | **`237,086`** *(**`-9.2%`**)* | **`2,432,000`** *(-37.4%)* | **`2,669,086`** *(**`-35.6%`**)* |

---

## 5. Honest Verdict: What Is Actually Proven vs What Needs Work

1. **On strong Curators (`flash`, `deepseek-v4.1-flash high`), System 1 did NOT improve blind accuracy** — both Control and System 1 scored identically (`17/18` across every repeat; `0` accuracy lift).
2. **Efficiency gains on strong Curators are real on `TEMPORAL-12` but modest overall and vanish when System 1 retrieval misses (`DEP-L8`):**
   - `flash`: `-11.3%` mean wall time (`543s → 482s`) with zero accuracy or family regressions.
   - `deepseek-v4.1-flash`: `-26.6%` tool calls (`77.0 → 56.5`), `-9.2%` uncached `in+out`, `-35.6%` total tokens, flat wall time (`+0.2%`) — with a real family regression in `DEP-L8 r2` (`0/2` vs `2/2`).
3. **On weak Curators (`flash_lite`), System 1 is a double-edged sword right now:**
   - **Real win when System 1 hits (`TEMPORAL-12`):** `9.0 → 11.3 / 12` (`+19.4 pts` across all 3 repeats), updates `67% → 100%`, eliminated `6` hallucinated IDs.
   - **Real regression when System 1 misses (`DEP-L8`) + systemic family over-grouping:** `6.0 → 4.7 / 6` on `DEP-L8` (anchoring on `Nearest neighbor:` lines) and `ungrouped_kept` dropped `13.3 → 7.3 / 16` across both suites. Net overall lift: only **`+1.0/18` (`+5.6 pts`)** at `+4.6%` wall time.
4. **Clear, actionable engineering next steps if we want System 1 to deliver net-positive blind value:**
   - Drop the `Nearest neighbor:` line on `NOVEL_CLEAN` items (it caused `flash_lite` false updates on `DEP-L8`).
   - Raise / tighten Family Router's display threshold (only show `JOIN_FAMILY` at high precision, e.g. `P >= 0.85`, and never suggest moving an existing grouped update target out of its live family).
   - Improve Stage-1 recall on tool/concept renames (like `DEP-L8` `1/3` update hit).
