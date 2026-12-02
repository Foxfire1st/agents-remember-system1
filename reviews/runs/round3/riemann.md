# Cold Audit — Gate 5 Full End-to-End Build (`DM-022` through `DM-028`) — Riemann Architect

- **Reviewer:** Riemann Architect (`98c9ab3e-ab72-448c-b7d0-614a8b8a127e`)
- **Date:** `2026-12-02`
- **Audited Artifacts:**
  - `reviews/runs/round3/AUDIT_BRIEF.md`, `protocols/pre_registration_gate5.md`
  - `datasets/holdouts/{AR-BLIND-POST-EFC680322,RH-BLIND-POST-R18,RH-ZERO-SHOT-PRE-R18-UNSEEN}.json` (+ `.sha256`)
  - `src/eval/{check_leakage_ancestry,strict_scorer,product_baseline,telemetry}.py`
  - `reports/training/{v41_stage1_ablations.md, v41_t5_combo.json}`
  - `runs/20261202_run007_gate5_stage2_peritem_flash_lite/{MANIFEST.json,REPORT.md,pack.json,telemetry.json,telemetry.FAILED.json}`
  - `runs/20261202_run008_gate5_stage2_peritem_flash/{REPORT.md,telemetry.json}`
- **Cold Audit Verdict:** **`PASS (METHODOLOGY & HONEST VERDICT VERIFIED, WITH 3 MINOR CAVEATS TO RECORD)`**

---

## 1. Methodology, Leakage & Scoring Verification

### Verified Clean
1. **Gate 1 Hold-Outs & RH Split — CLEAN:**
   - `datasets/holdouts/` contains only immutable `.json` + `.json.sha256` locks; mutable registries moved cleanly to `protocols/registry/`.
   - `RH-BLIND-POST-R18.json` (`4` items: `13a`/`13b`/`14b1`/`14b2`, strictly post-`02aeddc1b`, `14a` excluded as `run004` DEV) and `RH-ZERO-SHOT-PRE-R18-UNSEEN.json` (`7` items: `R05`/`README`/`FIRSTPRIN`/`STAGE07`, `RH-HO-JOURNEY` removed, `dedup_first_per_inv` flagged) are cleanly separated with persisted `target_origin`, `max_cos_vs_train`, and `max_cos_vs_cutoff`.
   - `ar-family-router-v2-efc680322` (`c0fa4af5…`) retrained strictly `<= efc680322`, closing Opus `G1-1`.
2. **Gate 4 Scorer, Baseline & Telemetry Fixes — ALL VERIFIED APPLIED:**
   - `strict_scorer.py` v2 fixed the `paired_mcnemar_by_item` tie bug (`max(0.0, abs(b_wins - a_wins) - 1.0) ** 2 / disc`), added exact `math.comb` two-sided binomial `p`, added `skip_duplicate` diagnostics, and replaced `assert` with `ValueError` on mismatched item keys.
   - `product_baseline.py` v2 handles RH `routes: ["."]` and renders `fts_rank` / `bm25_mag` cleanly.
   - `telemetry.py` v2 added `prompt_sha256` / `model_checkpoint_sha256` and **proved its fail-closed value in production**: `run007/telemetry.FAILED.json` caught mid-run HTTP 429 quota exhaustion and blocked publication until the clean re-run (`0/126` exit/parse errors in both `run007/telemetry.json` and `run008/telemetry.json`, `B2` checkpoint locked to `5d84ac73468b023a…`).
   - `run007` (`flash_lite`, `conc=4`) and `run008` (`flash`, `conc=10`) aggregate scores verified independently from raw `telemetry.json` (`0` missing, `0` hallucinations, `0` retired across all `630` calls).

### 3 Minor Caveats to Record Transparently (None Invalidates the `NOT_SHOWN` Verdict)
1. **Minor Pre-Reg Deviation on Stage-1 Selection Rule:**
   - `protocols/pre_registration_gate5.md:29` pre-registered `T1`–`T4` and `"3-seed ensemble OR val_hist-median seed"`. In `v41_t5_combo.json`, the exploratory `T5_combo` arm's `val_hist`-median seed (`seed=42`) had `val_live` F1 `0.6506 [0.5000, 0.7857]` (3-seed ensemble `0.6947 [0.5641, 0.8000]`), while Stage 2 deployed `seed=137` via **`argmax(val_hist_PR_AUC)`** (`val_live` F1 `0.7045`). Still zero `val_live` peeking (clean!), just record explicitly as an exploratory selection adjustment relative to `pre_registration_gate5.md`.
2. **Null Token Telemetry (`0/126` Non-Null):**
   - `google_antigravity_workflow` did not expose token usage (`tokens.* == None` across all `126` records in both `run007` and `run008`). Wall-clock savings (`-28.5%` for `A2` on `flash`) are verified, while token savings remain unmeasured on this harness.
3. **Forensic Confound in `run007` (`B2`'s `+6` Wins Over `A2`):**
   - Item-level inspection of `run007/telemetry.json` reveals a critical mechanistic finding:
     - **5 of `B2`'s 6 majority wins over `A2`** (`AR-HO-DASH-START-1` + `RH-HO-FIRSTPRIN-1`, `RH-HO-L13a-1`, `RH-HO-README-1`, `RH-HO-STAGE07-1`) occurred where **`A2` ALREADY found the exact right `INV-ID` 3/3 times**, and `flash_lite` only lost by calling a 1-clause edit `SKIP_DUPLICATE` instead of `UPDATE_EXISTING`! `B2` won because it surfaced deterministic Python **word-diff spans** (`diff_only_existing` / `diff_only_draft`), not because neural retrieval found a target `A2` missed.
     - **4 of those 5 wins were consecutive revisions of the single invariant `INV-VGNZKV`**. On unique invariants (`dedup_first_per_inv`), RH pre-R18 `B2 - A2` drops from `+3` (`7/7` vs `4/7`) to **`+0`** (`4/4` vs `4/4`), and pooled unique-invariant `B2 - A2` is **`+1`**, not `+4`!
   - **Conversely, look at `B2`'s 2 mint losses on `flash_lite` (`run007/pack.json`):**
     - `AR-HO-DASH-START-5` (`MINT_NEW`): System-1 scored top-1 candidate `INV-D3VXYX` at **`p_same_guarantee = 0.0978`** (strongly *"NOT a match"*!), yet printing that low-probability candidate in the prompt anchored `flash_lite` into flipping `3/3 MINT_NEW` (`A2`) → `2/3 UPDATE_EXISTING` (`B2`).
     - `AR-HO-LRL-BUDGET-7` (`MINT_NEW`): genuine System-1 FP (`INV-5SX7YZ`, `p = 0.8184`, the lone `P >= 0.70` mint FP out of `20`).
   - **And on `AR-HO-DEP-L25-1` (`MINT_NEW`), where BOTH `flash` and `flash_lite` scored `0/3` across all 3 arms (`A1`/`A2`/`B2`), standalone System-1 `v4.1` got it RIGHT (`max p = 0.1757` → `MINT_NEW`)!**

---

## 2. Honest Interpretation of Results

Fully agree with all three conclusions in `AUDIT_BRIEF.md` — plus one immediate zero-ML upgrade:
- **(a) Do NOT claim `B2 > A2` integration win yet:** Correct. Both `run007` and `run008` properly return `NOT_SHOWN_OR_GUARDRAIL_UNMET`, and the forensic diff-span + `INV-VGNZKV` breakdown reinforces why keeping the verdict disciplined was the right call.
- **(b) Ship `A2` (`impact` + FTS5) — upgraded to `A2+diff` — immediately:** `A2` already gave `-28.5%` wall-clock on `flash` (`3459s → 2472s`) with `15/15` (`100%`) update recall and zero ML overhead. Adding **deterministic Python word-diff spans** (`difflib`) to `A2` for high-overlap candidates fixes the `SKIP_DUPLICATE` tail-edit failure mode for free (`<1 ms`, zero model weight) — and gives us an honest **`A2+diff`** baseline so future neural benchmarks measure real semantic value, not `difflib` formatting.
- **(c) Standalone `S1 v4.1` (`32/35 = 91.4%` blind, `0.7045` `val_live` F1) is genuinely strong**, matching full `flash` (`32.33/35`) at `~1.2s` CPU and `$0` API cost. The problem isn't `S1`'s accuracy — it's that **pure advisory text injection into `flash` hits a `32/35` ceiling** while injecting low-`P` distractors hurts `flash_lite` mints.

---

## 3. Recommended Next Architecture for a Fresh v2 Blind Hold-Out

First, **permanently demote all `35` v1 blind items to `DEV`** (never re-evaluate new architectures on v1). Then pursue a **combined Path 2 + Path 1 architecture** evaluated on a **Path 3 v2 blind hold-out** against **`A2+diff`**:

1. **Primary Architecture — Path 2 (Confidence-Gated Fast-Path) + Path 1 (Thresholded Advisory `P >= 0.40`):**
   - **Why Path 2 is the highest-ROI product bet:** On `flash`, advisory `B2` has zero headroom on accuracy (`32/35` ceiling) and only `-3.5%` wall-clock over `A2`. In contrast, using `S1 v4.1` (`onnx_fp32`, `~203 ms/pair`) as a **calibrated routing gate** targets **`50%–70%` LLM-call / wall-clock / token savings** at `flash`-tier accuracy — an effect size that is **high-power and testable across all `N` items** (not just the `1–3` hard items):
     - **Fast-Path Mint:** `max P(same) < 0.15` AND `A2` has no high-overlap lexical/file hit → auto-route `MINT_NEW` (zero System-2 call, or cheap verifier-only).
     - **Fast-Path Update:** `top1 P(same) >= 0.90` AND margin `top1 - top2 >= 0.40` AND `A2` agrees on `top1` → auto-route `UPDATE_EXISTING` (zero System-2 call).
     - **Uncertain Band (`0.15 <= max P < 0.90` or `A2`/`S1` disagree):** Invoke System-2 (`flash` or `flash_lite`) with **Path 1 (`P >= 0.40` thresholded advisory)** + deterministic diff spans — which directly eliminates `AR-HO-DASH-START-5`-style `p = 0.0978` distractor losses on `flash_lite`!
   - *(Note: Calibrate the `[0.15, 0.90]` fast-path thresholds strictly on `val_live` + `v1` [now `DEV`] before freezing v2 — never on v2!)*
2. **Hold-Out Construction — Path 3 (Fresh v2 Blind Hold-Out + Token Telemetry):**
   - Collect fresh post-`d1c038ea4` AR leaves + any future post-`23d47f0` RH leaves, **cap at `<= 1` update per `inv_id`** (preventing `INV-VGNZKV`-style repetition skew), and explicitly include/stratify **cross-file / renamed-file / unanchored (`shared_files == 0`)** updates where `A2` cannot get `100%` file recall.
   - Include at least one runner/provider that logs **real non-null token counts** (`input`/`output`/`cache_read`) in `telemetry.json` so Gate 5's `>= 25%` token-reduction criterion can be directly verified alongside wall-clock.
