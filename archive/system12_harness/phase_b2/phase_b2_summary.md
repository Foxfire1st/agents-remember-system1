# Phase B2-a — Corrected Controlled A/B Report (`deepseek-v4.1-flash` & `flash_lite`)

> [!WARNING]
> **Methodological Caveats (Read Before Interpreting!):**
> 1. **Not a blind test set:** `AR-Spec-Relation-v3.1` and the tiered `shared_files` retrieval gate were iterated *after* inspecting `DUMMY-6` (`D3`) and `CAP-L1` (`INV-Z17EHY`). Treat `DUMMY-6` and `CAP-L1` here as **development sets**, not blind held-out test sets.
> 2. **Prompt asymmetry:** In `scoring.py`, only Arm B (System 1) included the explicit hint *"Override System 1 whenever a flagged neighbor is actually a distinct coexisting rule (e.g. a different config key, parameter, actor, or branch)"*, whereas Arm A (Control) did not receive an equivalent cue.
> 3. **Sample size:** `n = 1` single run per cell.
> 4. **Earlier mixed-phase rows removed:** A prior revision of this file included Gemini `flash` rows copied from Phase A / Phase B1 (different prompts, earlier System-1 version, and **no Control run for `BUG-L62`**). Those rows have been removed so this table contains **only actual Phase B2-a measurements**.

---

## 1. Uniform Strict Scoreboard (All 19 Items Combined: `DUMMY-6` + `CAP-L1` + `BUG-L62`)

Strict rule applied identically to every cell:
- `DUMMY-6` (`6` items): item counts as exact only if BOTH `action` and `target_inv_id` match rubric.
- `CAP-L1` (`7` items) & `BUG-L62` (`6` items): item counts as exact only if `action` matches Git history (`UPDATE_EXISTING` vs `MINT_NEW`) AND (for updates) `target_inv_id == hist_inv_id`.
- *(Note: on `CAP-L1-2`, both System-1 arms chose `UPDATE_EXISTING INV-Z17EHY` instead of historical `MINT_NEW`; that is a reasonable curation call, tracked separately below rather than counted as a strict match.)*

| System-2 Model | Arm | **Strict Action+Target (`19`)** | Per-Suite Breakdown (`DUMMY` / `CAP-L1` / `BUG-L62`) | `DUMMY-6` Audited Perfect | `CAP-L1` Ex. Family | `BUG-L62` Stale Cited *(note: substring)* | Wall Time *(all 3 suites)* |
| --- | --- | :---: | :---: | :---: | :---: | :---: | ---: |
| **DeepSeek `v4.1-flash` (`high`)** | Control *(No S1)* | **`16/19`** *(84.2%)* | `6/6` / `4/7` / `6/6` | `4/6` | `1/1` | `3/3` | `608.6 s` |
| **DeepSeek `v4.1-flash` (`high`)** | **+ System 1 `v3.1`** | **`18/19`** *(94.7%, `+2`)* | `6/6` / `6/7`* / `6/6` | `6/6` | `0/1` *(slip)* | `3/3` | `790.2 s` *(**`+29.8%` slower**)* |
| **Gemini `flash_lite`** | Control *(No S1)* | **`13/19`** *(68.4%)* | `5/6` / `7/7` / `1/6` | `4/6` | `1/1` | `2/3` | `119.6 s` |
| **Gemini `flash_lite`** | **+ System 1 `v3.1`** | **`18/19`** *(94.7%, `+5`)* | `6/6` / `6/7`* / `6/6` | `5/6` | `1/1` | `2/3` *(missed `INV-ZJ2JX8`)* | `68.4 s` *(**`-42.8%` faster**)* |

*\*On `CAP-L1-2`, both DeepSeek+S1 and `flash_lite`+S1 chose `UPDATE_EXISTING INV-Z17EHY` (replacing the live contradicting rule) rather than historical `MINT_NEW INV-DWNKBC`. DeepSeek Control also chose `UPDATE_EXISTING INV-Z17EHY` (plus over-collapsed `CAP-L1-4` and `CAP-L1-7` into `INV-48203N`).*

---

## 2. Exact DeepSeek `v4.1-flash` (`reasoning=high`) Token, Tool-Call & Latency Accounting

Pulled directly from `deepseek_runs/*/stream.jsonl` (`type == "result"` and `type == "tool_use"`):

| Suite | Arm | Duration | Tool Calls | Uncached Input | Output *(CoT+JSON)* | **Uncached `In + Out`** | `cache_read` | Total Tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `DUMMY-6` | Control | `190.1 s` | `25` | `64,342` | `15,703` | `80,045` | `762,624` | `842,669` |
| `DUMMY-6` | + System 1 | `256.4 s` | `42` *(+68%)* | `71,940` | `19,178` | `91,118` | `1,335,296` | `1,426,414` |
| `CAP-L1` | Control | `172.7 s` | `45` | `91,521` | `13,877` | `105,398` | `1,340,800` | `1,446,198` |
| `CAP-L1` | + System 1 | `215.1 s` | `29` *(-36%)* | `79,562` | `18,188` | `97,750` | `716,800` | `814,550` |
| `BUG-L62` | Control | `245.8 s` | `57` | `104,085` | `20,773` | `124,858` | `1,403,136` | `1,527,994` |
| `BUG-L62` | + System 1 | `318.8 s` | `29` *(-49%)* | `92,233` | `27,381` | `119,614` | `701,952` | `821,566` |
| **ALL 3 TOTAL** | **Control** | **`608.6 s`** | **`127`** | **`259,948`** | **`50,353`** | **`310,301`** | **`3,506,560`** | **`3,816,861`** |
| **ALL 3 TOTAL** | **+ System 1** | **`790.2 s`** *(**+29.8%**)* | **`100`** *(**-21.3%**)* | **`243,735`** | **`64,747`** *(+28.6%)* | **`308,482`** *(**-0.6%**)* | **`2,754,048`** *(-21.5%)* | **`3,062,530`** *(**-19.8%**)* |

**Honest takeaway on DeepSeek cost/speed:** Across all 3 suites, uncached `input + output` tokens were **virtually identical (`-0.6%`)**; the `-19.8%` total token drop came almost entirely from fewer `cache_read` turns on `CAP-L1` and `BUG-L62` (offset by `DUMMY-6` rising), while `+28.6%` more `reasoning=high` output tokens made wall-clock time **`+29.8%` slower**.

---

## 3. Next Step Required for Valid Conclusions

These exploratory B2-a runs are **not sufficient** to claim general production value. A clean blind benchmark is required:
- Temporally held-out / untouched historical leaves (never inspected during System-1 training or retrieval tuning)
- Word-for-word identical rubric & coexistence guidance in Control and System-1 prompts
- All evaluated models run in the same harness under one strict deterministic scorer (no substring credit), with `n >= 2–3` repeats.
