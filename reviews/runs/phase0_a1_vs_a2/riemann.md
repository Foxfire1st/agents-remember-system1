# Cold Audit — Plan 002 Phase 0 (`A1_current_curator` vs Zero-ML `A2_worklist_bundle`, `a683b53`) — Riemann Architect

- **Reviewer:** Riemann Architect (`98c9ab3e-ab72-448c-b7d0-614a8b8a127e`)
- **Date:** `2026-12-02`
- **Audited Artifacts (`a683b53`, 32/32 isolated `agy` calls, `0` failures, `0` retries):**
  - `protocols/pre_registration_phase0.md`, `protocols/phase0_slice.json` (`sha256: 48c55ce9...`)
  - `src/eval/prepare_phase0_sandboxes.py`, `src/eval/run_phase0_curator_eval.py`
  - `reports/phase0/phase0_a1_vs_a2_report.{md,json}`
  - `runs/20261202_phase0_a1_vs_a2_hydrogen/{MANIFEST.json,raw/,raw_streams/}`
- **Verdict:** **`AGREE` (Proceed to Plan 002 Phase 1 — with 4 quick pre-push report/scorer polish items on `a683b53`; zero re-runs needed)**

---

## 1. Methodology, Isolation & Fairness Audit

### Verified Clean
- **Sandbox & anti-leakage hygiene (`prepare_phase0_sandboxes.py`):** Ref-pruned `code_repo` (`rev-list --all == rev-list code_head`) and `memory_repo` (`rev-list --all == rev-list mem_base`), `0` leaf history files, `memory_candidate == mem_base`, `state == "complete"`, `all(satisfiedBy is None)`, `0` commit overlap with `dev_inspected_registry.json` v3, `261130-FEA-L4` excluded, and physical `A1`/`A2` workspace separation (`cp -al`, `A1` has no `bundle/`).
- **Execution hygiene:** `32/32` calls succeeded with `0` retries, `0` null tokens/tools, symmetric `concurrency = 4`, locked prompt SHA-256s in `MANIFEST.json`, and 100% of `bundle_build_sec` (`180.6s`, mean `11.29s/leaf`) charged to `A2`'s total wall time.

### Two Fairness / Ground-Truth Caveats to Disclose Explicitly
1. **`A1_current_curator` had no MCP `knowledge_read` or `knowledge-worklist.json`:** In production AR, a live Curator has `knowledge_read(view="impact"|"search")` and `knowledge_worklist` (`MQC` enforces `100%` linked coverage). In this `--mode plan` sandbox, `A1` only had raw `git diff` + `memory_repo/` (`328` shell commands + `155` `read_file`s), which explains why `A1`'s linked coverage fell to `49.6%` (`115/232`).
   - *Impact:* Does **not** invalidate the Phase 0 Triage-Time Gate (which depends only on `A2`'s remaining triage share), **but** the `A2 vs A1` headline deltas (`-34.8%` wall, `-47.8%` tools, `+46.1 pp` linked coverage) measure `A2_worklist_bundle` vs **`A1_raw_repo_no_mcp`**, not an MCP-equipped live Curator — state this transparently in the report.
2. **Replay-base mismatch explains the `10/232` (`4.3%`) `A2` linked-coverage gap:** Direct check of `curation-bundle.json` vs `phase0_slice.json` ground truth shows **`A2` covered `100.0%` (`222/222`) of every linked invariant present in the bundle**. The missing `10/232` (`3×2` on `261125-DEP-L18`: `INV-1R7N0A`, `INV-K5MG2M` [`changed`], `INV-STH8F0`; `2×2` on `261128-LRL-L6`: `INV-1K90VW`, `INV-1VRJ6K`) existed in `mem_base` and historical `knowledge/history/*.json`, but were not linked by the single-parent `code_head^1..code_head` diff (which also explains why both `A1` and `A2` got `0/1` `AFFECTED` on `DEP-L18`). Note this replay-base edge case explicitly.

---

## 2. Wall-Time Classifier, Token Breakdown & Gate Math Audit

### Verified Clean
- Stream-json `_rx_ts` stamping, turn segmentation, and `scale = llm_wall / raw_sum` normalization in `analyze_stream_and_wall_split` reconcile exactly with `wall_sec` (`A1`: `1633.4 + 255.9 = 1889.3s`; `A2`: `888.6 + 343.3 = 1231.9s`).
- All token, tool, and per-leaf sums in `phase0_a1_vs_a2_report.md` match raw `runs/20261202_phase0_a1_vs_a2_hydrogen/raw/*.json` exactly.

### Three Important Analytical Catches
1. **Separate incompressible `bundle_build_sec` (`180.6s`) from ML-compressible LLM triage (`708.0s`) — `run_phase0_curator_eval.py:574`:**
   - Adding `bundle_build_sec` (`180.6s`, `11.3s/leaf`) to `A2`'s total wall (`1231.9s`) is 100% honest, **but** including `180.6s` inside the triage *numerator* (`888.6 / 1231.9 = 72.1%`) overstates ML-targetable headroom because System 1 runs *after* Seam 1 and cannot compress AR's deterministic bundle build.
   - **True ML-compressible `A2` LLM triage:** `708.0s / 1231.9s` = **`57.5%` raw** → **`43.5%` E2E (`24.4%` gates)** / **`34.8%` E2E (`39.4%` gates)** — **still cleanly `>= 25%`**, just report both rows side by side!
2. **Real-authoring sensitivity on the E2E scaling formula (`run_phase0_curator_eval.py:649-650`):**
   - `raw_triage_share * (1 - gate_share)` adjusts for missing `gates` (`24.4%–39.4%`), but assumes production disk authoring (`knowledge_write`, onboarding cards, invariant/family edits) takes only the `21.5s/leaf` (`343.3s / 16`) measured for read-only JSON emission.
   - Quick sensitivity on **ML-compressible LLM triage (`44.25s/leaf`)** at worst-case `39.4%` gates:
     - `1×` authoring (`21.5s/leaf`): `44.25 / 77.0 * 0.606` = **`34.8%`** (`>= 25%`)
     - `2×` authoring (`43.0s/leaf`): `44.25 / 98.5 * 0.606` = **`27.2%`** (`>= 25%`)
     - `3×` authoring (`64.5s/leaf`): `44.25 / 120.0 * 0.606` = **`22.3%`** (`< 25%`, straddles under heavy authoring turns)
   - Adding this 3-line sensitivity table makes the `PASS_CLEAR` framing rock-solid and prevents any overclaim when comparing against Phase 1.2's real Curator turns.
3. **`Mean Turns / Leaf = 1.0` display nit:** `agy` reports outer user turns (`1.0`), whereas raw streams show `9`–`24` `agent_response` reasoning steps per leaf. Log `mean_agent_steps` alongside `mean_turns` so the report doesn't look like 1-shot inference.

---

## 3. Forensic Findings on Scoring (`INV-WC3BS4`, `+15.7%` Uncached Tokens, `needs_new_invariant`)

1. **`INV-WC3BS4` (`Hallucinated INV-* IDs: 2` on `A2`) is NOT an LLM hallucination — `score_plan` bug (`run_phase0_curator_eval.py:430,472`):**
   - Verified directly in `261128-LRL-L3`'s `mem_base`: `INV-WC3BS4` is a real file with `status: "retired"`, was emitted by AR's `curation-bundle.json` as `touched_invariant` (from a lingering anchor), AND appears in historical `gt_no_impact`!
   - `load_live_invs` filtered `status != "retired"`, causing `score_plan` to misclassify this retired-but-bundle-present invariant as `"hallucinated"`. True fabricated-ID hallucinations are **`0` for both `A1` and `A2`**. Split `retired_in_worklist_inv_count` from `hallucinated_inv_count` in `score_plan` (matching `strict_scorer.py` v2), and flag for AR whether `curation-bundle` should surface `status: "retired"` visibly.
2. **Root cause of `A2`'s `+15.7%` uncached token bump (`1,841,685` vs `1,591,108`) — strong direct motivation for Plan 002!**
   - Breaking down `uncached_io_tokens`: `A2` actually **cut output tokens `-37.1%` (`220.4k → 138.7k`) and thinking tokens `-26.1%` (`117.6k → 86.9k`)**, while **increasing uncached input tokens `+24.2%` (`1.37M → 1.70M`)**.
   - Stream inspection of `261125-DEP-L21_A2_r1` reveals exactly why: even a `small` 8-item leaf generated a **`279 KB` (`2,624`-line)** `curation-bundle.md` (and `BUG-L76` reached **`540 KB`**), forcing `A2` to paginate `curation-bundle.md` across `6+` `read_file` chunks (`46 KB` cap) + `rg` scans — AND then re-read all `8` `INV-*.json` files individually because the shared prompt asked for IDs *"verified in `./memory_repo`"*.
   - **Plan 002 takeaway:** Moving the `89%` pure-noise hunks (`no_impact`/`moved`/`deleteOnly`/`no_invariant`) out of the main Markdown body into a **1-line-per-item compact appendix (omitting giant noise diffs)** in `curator-dossier.md` directly attacks BOTH `A2`'s remaining `44.3s/leaf` LLM triage wall time AND its `+24.2%` uncached input bloat!
3. **`leaf_needs_new_invariant` accuracy (`75.0% [12/16] → 68.8% [11/16]`):**
   - Pure 1-repeat noise (`DEP-L17 r1` flip at `n = 16`): every mismatch in both arms (`4/16` in `A1`, `5/16` in `A2`) was a **false negative** on the exact same 3 hunk-heavy leaves (`DEP-L17` [`44` hunks], `DEP-L18` [`69` hunks], `FEA-L2` [`36` hunks]). Burying `1–4` new-invariant hunks inside `36–69` noise hunks causes Hydrogen to under-mint — directly validating Plan 002's `T2` (`unexplained_hunk_triage`) head!

---

## 4. Phase 0 Gate Verdict & Next-Step Recommendation

- **Verdict: `AGREE` to proceed to Plan 002 Phase 1 (Dataset Builder & Native Tokenizer Audit)** — no re-run of the 32 `agy` calls is needed.
- **4 quick pre-push polish items on `a683b53` (report/scorer only, ~10 min):**
  1. Report **ML-compressible `A2` LLM triage (`57.5%` raw / `34.8%–43.5%` E2E)** alongside total triage (`72.1%`), plus the `1× / 2× / 3×` real-authoring sensitivity footnote.
  2. Split `retired_in_worklist_inv_count` (`2` on `INV-WC3BS4`) from `hallucinated_inv_count` (`0` on both arms) in `score_plan` and Table 1.
  3. Clarify `A1_raw_repo_no_mcp` scope and `A2`'s `222/222` (`100%`) bundle-present coverage vs the `10/232` replay-base mismatch (`DEP-L18`, `LRL-L6`).
  4. Show `input` (`+24.2%`) / `output` (`-37.1%`) / `thinking` (`-26.1%`) breakdown + `mean_agent_steps` alongside `mean_turns = 1.0`, noting the `143–540 KB` bundle pagination driver (which directly motivates Phase 1–2 compact dossier compression!).
