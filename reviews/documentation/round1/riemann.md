# README & Plan 001 Review — Riemann Architect

- **Reviewer:** Riemann Architect (`98c9ab3e-ab72-448c-b7d0-614a8b8a127e`)
- **Reviewed:** `README.md` (`21/21` internal links + `8/8` Quickstart paths verified live; numbers cross-checked against `v41_stage1_unbiased_ci.json`, `v41_cpu_onnx_benchmark.json`, `run007`–`run009`), plus `tasks/001-plan-v1-fastpath-and-consolidator.md`.
- **Overall Assessment:** **Strong, readable, and refreshingly honest** — already miles ahead of a directory listing. Putting *"What Didn't Work"* right before *"What Did Move the Needle"* and framing the Asymmetric Risk principle builds immediate engineering credibility. Below are **targeted polish & factual-tightening edits** to make it truly airtight for a cold GitHub visitor.

---

## 1. Cold-Visitor Readability & Narrative Clarity

1. **Add one 6-line concrete input → output example right under "The Two Local Models":**
   - A cold visitor still has to imagine what an "invariant", a "family", and a System-1 score look like in practice. One compact box showing a draft rule vs two real-style candidates — e.g. Candidate A (`cos 0.88`, `P(same) = 0.94` → `UPDATE_EXISTING` with diff spans) vs Candidate B (`cos 0.81`, `P(same) = 0.08` → `DISTINCT_COEXISTS`) — makes why cosine fails and why DeBERTa helps click in 10 seconds.
2. **Translate internal jargon in the headline prose (keep IDs as hyperlinks/parentheticals):**
   - Cold visitors don't know what `Gate 5`, `T3`, `T5_combo`, `INV-VGNZKV`, `run007`, or `v1 items` mean.
   - Example swaps:
     - `Pre-registered T3 3-seed ensemble` → `Same-ID-capped (≤50%) 3-seed ensemble (T3)`
     - `In Gate 5 (run007 on flash_lite…)` → `In our first blind hold-out runs (run007/run008)…`
     - `15/17 dissent majority` (line 48) → `15/17 agreed with the panel majority, 2/17 dropped as ambiguous` (so nobody misreads `15/17` as two label errors).
3. **Reconcile GPU `9.5s` vs CPU `~203 ms/pair` visibly:**
   - Line 57 quotes `~203 ms/pair` on 8 CPU threads while line 71 shows `9.5s` total for 35 items. Label line 71 explicitly as `9.5s (GPU preflight)` (and note typical `~1.2s/item` CPU if helpful), plus mention model disk footprint (`~1.67 GB` / `~1.08 GB` FP32; `~838 MB` / `~547 MB` FP16) so "lightweight local models" is calibrated honestly.
4. **Fix Quickstart Command #3 so copy-paste doesn't collide with immutable `run009`:**
   - Line 117 passes `--run-id 20261202_run009_s1_isolated_telemetry_hydrogen`, which conflicts with line 148 (*"Every run folder under `runs/` is immutable once completed"*). Swap to `--run-id YYYYMMDD_runNNN_my_eval`.

---

## 2. Factual Accuracy & Scientific Honesty Tighteners

Every cited table value matches the JSON/report sources — just **four subtle precision tighteners** will eliminate any cold-audit nitpicks:

1. **Line 57 (ONNX quantization note — 2 tiny precision fixes):**
   - `v41_cpu_onnx_benchmark.json` measured **logit parity (`0.000005` max logit diff)**, not probability parity — write `exact logit parity (0.000005 max diff)`.
   - Clarify `0.72 → 0.25` as `(single-seed single-order val_live F1: 0.721 → 0.255)` so readers don't wonder why `0.72` exceeds the 3-seed ensemble table right above (`0.699`).
2. **Line 74 (`run009` Counterfactual Fast-Path row — avoid cherry-picking the most aggressive post-hoc threshold):**
   - Right now the table shows only `FastPath_Moderate (0.25 ≤ P < 0.80, 6/35 to S2, -81.1% wall)` — the most aggressive of the 3 post-hoc DEV counterfactuals in `run009/REPORT.md`.
   - To align with your own **Asymmetric Risk** principle, show **`FastPath_Strict (0.15 ≤ P < 0.85, 14/35 to S2: -56.6% wall / -60.2% total tokens)`** alongside `FastPath_Moderate (-81.1% / -81.7%)` (or display the range `-57% to -81%`), AND explicitly label the row **`post-hoc DEV counterfactual (not yet run live)`** (with a brief note that `Ungrouped` is `—` because standalone S1 family calibration is still pending).
3. **Section 3 Caveat #3 (Don't lose sight of `A2` `knowledge_read`):**
   - `run009` intentionally dropped `A2` (`impact` + FTS5) to isolate `B1` vs `A1` (`-14.7%` wall), whereas in `run008` zero-ML `A2` alone saved `-28.5%` wall vs `A1`. Add one short sentence under the `run009` caveats noting that `run009` omitted `impact(files)`+FTS5 for isolation and that Plan 001's live v2 benchmark will compare against **both** Base System 2 and deterministic `knowledge_read` (`A2+diff`).
4. **Public-repo check on model/tool names (Lines 67 & 118):**
   - If this repo is going **public on GitHub**, double-check with the developer whether `"Gemini 4 Hydrogen"` and `agy` CLI flags are meant to appear verbatim in a public README or should be anonymized/linked appropriately.

---

## 3. Quick Notes on `tasks/001-plan-v1-fastpath-and-consolidator.md`

`Plan 001 (v1)` is crisp, well-sequenced, and cleanly addresses every Round 3 audit lesson (Phase 1 free ceiling measurement first, Phase 2 DEV-locking + fail-closed leakage checker, Phase 3 family calibration + `SKIP_DUPLICATE`/`NO_OP` separation, Phase 4 Consolidator + Batched Fast-Path). Two small additions:
1. **Include `A2+diff` (`impact(files)` + FTS5 + deterministic Python word-diff spans)** as an explicit comparator arm in Phase 4 Track B alongside `Base S2` and `Live S1-Gated S2`, so we verify System-1 gating beats both raw System 2 and zero-ML retrieval.
2. **In Phase 3 (#2, `SKIP_DUPLICATE` / `NO_OP` separation):** Put a `< 0.1 ms` deterministic normalized-text/diff pre-check *in front of* DeBERTa so exact unchanged haystack items are caught before neural inference, letting DeBERTa focus on semantic paraphrases.
