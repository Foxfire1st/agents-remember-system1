# Cold Audit — Plan 002 Phase 2 (`9b3aae6`)

- **Reviewer:** Riemann Architect (`98c9ab3e`)
- **Commit Audited:** `9b3aae629d99e66cab16a3624e23dbda54ebcb97` (`agents-remember-system1`, built on `datasets/upstream_hunk_v2/` at `c811e7d`)
- **Artifacts Verified:**
  - `reports/phase2/plan002_phase2_report.{md,json}`, `src/eval/evaluate_plan002_phase2.py`, `src/eval/plan002_crc_metrics.py`
  - `reports/phase2/{t0_baseline_results,plan002_modernbert_large_t1_results,plan002_qwen3_06b_t1_results,plan002_modernbert_base_t2_results,latency_benchmark}.{md,json}` + `reports/phase2/preds/*_ensemble.npz`
  - `src/training/{train_plan002_t0_baseline,train_plan002_modernbert,train_plan002_qwen3_reranker}.py`, `src/eval/benchmark_plan002_latency.py`
  - `protocols/pre_registration_plan002.md` (`plan002-pre-reg/v2`)

---

## Executive Verdict

1. **Methodology & Leakage Audit (`9b3aae6`): `AGREE` (Clean & Leak-Free, with 3 Reporting Polish Items in §2)**
   - Every pre-registered split boundary, temperature/threshold fit, Split CRC calculation, and `preds/*_ensemble.npz` digest checks out 100% cleanly (`0` leakage, `0` local user home paths).
2. **Strategic Recommendation for the Developer: `STRICT PHASE 2 STOP` ON LIVE CURATOR ML**
   - Let the currently running `Qwen3-Reranker-0.6B` `T2` job finish purely to close the scientific record cleanly, fold the 3 minor reporting fixes below into the final Phase 2 report, and **honor the pre-registered Phase 2 `STOP` before Phase 3**.
   - **Ship the zero-ML deterministic stack (`FEA-R04` + `FEA-R05` + `FEA-R06`)** — `FEA-R06` alone delivers `~30%–35%` instant E2E Curator wall reduction on every CPU/GPU host with `0%` recall risk — and **pivot `agents-remember-system1` to Plan 001 v3 Track A (Whole-Memory Consolidator)**, where `Qwen3-Reranker-0.6B`'s remarkable code-to-invariant discrimination (`ROC 0.9325`, zero-shot RH `PR-AUC 0.8697`) shines without real-time CPU latency or high-severity silent-miss barriers.

---

## 1. Independent Verification of Phase 2 Code, Data & CRC Math

### 1.1 Leakage & Implementation Audit (`PASS`)
- **Dataset hygiene (`c811e7d`, `upstream_hunk_v2`, Manifest `7467ea97…`):** All Phase 1 `B1–B3` + §3 blockers cleanly resolved (`0` uncovered `T2` rows, `0` `delete_only` `T2` rows, `261125-DEP-L20` & `261125-DEP-L28` excluded, `<SELF_INV>` masked, `used_hitting_subset`/`base_covered`/`delete_only` removed from `features{}`). `T0-Struct-HGB` confirms zero residual shortcuts (`9.9%` `T1` / `21.1%` `T2` on `post_cutoff_blind_item_clean`).
- **Strict split separation across all trainers (`train_plan002_{t0_baseline,modernbert,qwen3_reranker}.py`):**
  - Model weights trained strictly on `train`.
  - Best epoch (by PR-AUC), 1-parameter scalar temperature $T$ (minimizing NLL), and `tau_action` (maximizing F1) fit strictly on `val`.
  - Leaf-Clustered Split CRC $\lambda^*$ fit strictly on `cal` (`K = 50` `T1`, `K = 51` `T2-All`, `K = 48` `T2-NonFile`).
  - `post_cutoff_blind` and `rh_ood` strictly score-only.
- **Exact CRC & metric reproducibility:** Independently re-ran `calibrate_leaf_crc` directly on `reports/phase2/preds/*_ensemble.npz` + `datasets/upstream_hunk_v2/*_cal.jsonl` — **100% bit-exact match** on all 3 neural runs:
  - `plan002_qwen3_06b_t1`: $\lambda^* = 0.044911$, $K = 50$, bound $= 0.0479$
  - `plan002_modernbert_large_t1`: $\lambda^* = 0.089987$, $K = 50$, bound $= 0.0466$
  - `plan002_modernbert_base_t2`: $\lambda^* = 0.202281$, $K = 51$, bound $= 0.0468$
- **Qwen3-Reranker-0.6B head & prompt verification:** Native `yes` (`9693`) minus `no` (`2152`) projection (`forward_yes_no_logits`), causal right-padding `last_pos = L - 1`, and full chat-template token counting in `raw_lens > eval_max_len` are mathematically exact. Zero-shot epoch-0 `val` logged cleanly (`PR-AUC 0.3232`, `ROC 0.7441`), with 3-seed fine-tuning delivering strong discrimination (`val PR-AUC 0.4673 / ROC 0.8164`, `post_cutoff_blind ROC 0.9325 / PR-AUC 0.5916`, `rh_ood` zero-shot `PR-AUC 0.8697 / ROC 0.8267`).
- **Public-repo path hygiene:** `0` local user home paths across all 9 audited report and script files at `9b3aae6`.

---

## 2. Three Reporting Polish Items Before Finalizing Phase 2 Report

1. **Correct the §1.2 `Qwen3-0.6B` `cal` outlier diagnosis & add `item_clean` / `unseen_inv` rows (`evaluate_plan002_phase2.py:153-169`):**
   - The brief & report currently attribute $\lambda^* = 0.0449$ to *"2–3 `cal` outlier leaves (`extended`/edge)"*.
   - Direct forensic inspection of `t1_cal.jsonl` + `plan002_qwen3_06b_t1_ensemble.npz` shows that **8 of the 15 lowest-scoring `cal` positives (`p <= 0.1077`) — and 8 of the 14 `cal` positives demoted at diagnostic $\alpha_{\text{FN}} = 0.08$ — are `is_high_severity == True` (`deleted` / `replace` / `weaken`)**:
     - `#2` lowest positive on all of `cal`: `261112-BUG-L22` (`INV-760TKM`, `deleted`, `n_pos = 1`, `p = 0.0264`, `docs/reference/mcp-tools.md`) — alone contributes **`1.00` full leaf-loss unit out of `1.55` allowed** at $\alpha_{\text{FN}} = 0.05$!
     - Plus `260928-MIK-L88` (`INV-43CXH6`, `changed:replace`, `p = 0.0428`; `INV-BCEZZM`, `changed:replace`, `p = 0.0963`), `260928-MIK-L97` (`INV-3HQNH1`/`INV-NY15B8`/`INV-R1E181`, `deleted`, `p = 0.0620–0.1077`), `260928-MIK-L202` (`INV-6SGHBB`, `weaken`, `p = 0.0798`), and `261112-BUG-L15` (`INV-H1BCMX`, `replace`, `p = 0.1063`).
   - Also add `post_cutoff_blind_item_clean` (**`59.7%`**, `1/16` FN, `0` HS) and `post_cutoff_blind_unseen_inv` (**`41.3%`**, `1/6` FN, `0` HS) at $\alpha_{\text{FN}} = 0.08$, and explicitly name the `val` High-Severity miss (`260928-MIK-L98` `INV-8AMSGV`, `changed:replace`, `p = 0.0940`).

2. **Add `T0-TFIDF-LR` to §2.2 (`T2-NonFile` companion table) for apples-to-apples fairness (`Opus C1`):**
   - `evaluate_plan002_phase2.py` currently evaluates `T2-NonFile` (`K = 48`) only for `neural_runs["t2"]`, omitting `T0-TFIDF-LR`.
   - Independently running `T0-TFIDF-LR` on the exact `T2-NonFile` `K = 48` calibration split ($\lambda^*_{\text{nf}} = 0.2284$) yields:
     - `post_cutoff_blind_item_clean`: **`33.8%`** compression (`3.3%` micro FNR `[0.1%, 17.2%]`, `1.8%` macro FNR) — vs `ModernBERT-base` **`53.5%`** (`+19.7pp` neural margin!).
     - `val`: **`22.2%`** (`1.7%` micro FNR) — vs `ModernBERT-base` **`37.2%`** (`+15.0pp`).
     - `rh_ood`: **`10.8%`** (`15.8%` micro FNR) — vs `ModernBERT-base` **`31.1%`** (`5.3%` micro FNR).
   - Adding `T0-TFIDF-LR` to §2.2 makes the baseline comparison symmetric and actually shows `ModernBERT-base`'s `T2-NonFile` lift much more cleanly than `T2-All` (`46.5%` vs `45.1%`).

3. **Include the Per-Leaf Dossier Latency Projection in §3 (`pre_registration_plan002.md` §4, `evaluate_plan002_phase2.py:18`):**
   - `plan002_phase2_report.md` §3 reports per-item bucket latencies but omits the promised median and `p90` per-leaf dossier wall-time projection. Computing it across all `238` AR leaves (`T1 p50 = 12 / p90 = 55` items; `T2 p50 = 16 / p90 = 120` items) from `latency_benchmark.json`:

| Stack (`T1` + `T2`) | Device | 1-Seed p50 / p90 Leaf | **3-Seed Ensemble p50 / p90 Leaf** |
|---|---|---:|---:|
| `Qwen3-Reranker-0.6B` + `ModernBERT-base` | **RX 7900 XTX (`bf16`)** | `1.53s` / `10.63s` | **`4.60s` / `31.90s`** |
| `ModernBERT-large` + `ModernBERT-base` | **RX 7900 XTX (`bf16`)** | `1.10s` / `4.82s` | **`3.30s` / `14.45s`** |
| `Qwen3-Reranker-0.6B` + `ModernBERT-base` | **i7-12700K CPU (`FP32`)** | `65.81s` / `340.40s` | **`197.43s` / `1,021.19s`** |
| `ModernBERT-large` + `ModernBERT-base` | **i7-12700K CPU (`FP32`)** | `51.19s` / `256.40s` | **`153.56s` / `769.20s`** |

---

## 3. Strategic Recommendation: Why Strict Phase 2 `STOP` Beats an `alpha_FN = 0.08` Amendment

Under `protocols/pre_registration_plan002.md` §3.3 (`alpha_FN = 0.05`, `>= 50%` non-`deleteOnly` compression on `post_cutoff_blind_item_clean`, `0` HS misses on `val` & `post_cutoff_blind`), **every `T1` model fails** (`Qwen3-0.6B` `18.2%`, `ModernBERT-large` `32.0%`, `T0-TFIDF-LR` `22.7%`) and **`ModernBERT-base` `T2` fails primary `T2-All`** (`46.5%`; `53.5%` on `T2-NonFile` rests on just `6` blind leaves / `2` positive leaves, with `val = 37.2%`).

Four independent facts argue **against** amending the gate to `alpha_FN = 0.08` for `Qwen3-0.6B` right now:

1. **The `alpha_FN = 0.08` Operating Point Violates the High-Severity Zero-Silent-Miss Gate:**
   - At $\alpha_{\text{FN}} = 0.08$ ($\lambda^* = 0.1077$), `Qwen3-0.6B` produces **`1` High-Severity silent miss on `val`** (`INV-8AMSGV`, `changed:replace`, `p = 0.0940`) and silently demotes **`8` High-Severity (`deleted`/`replace`/`weaken`) positives on `cal`**. These are not harmless `extended` edge cases — they are real doc/config/UI removals where isolated hunks look benign.
2. **Even at `alpha_FN = 0.08`, Generalization Slices Stay Below `50%`:**
   - `val` compression (`498` rows, `27` leaves) is only **`43.8%`** (`< 50%`), and `post_cutoff_blind_unseen_inv` (`84` rows) is only **`41.3%`** (`1/6 = 16.7%` FNR). Treating `post_cutoff_blind`'s `58.2%` (`59.7%` clean, `16` leaves) as sufficient after inspecting the diagnostic curve on `post_cutoff_blind` would be classic post-hoc goalpost moving.
3. **End-to-End Wall-Time Economics Don't Clear `D1140` (`>= 20%` Net E2E):**
   - **CPU-host portability breaks completely:** `66s–197s` median (`340s–1,021s` p90) on a 20-thread `i7-12700K` is longer than the Curator triage it is trying to save!
   - **Even on RX 7900 XTX GPU:** Post-`FEA-R06`, clearing `>= 20%` net E2E requires removing `36%–51%` of total triage wall time *including System-1 dossier latency*. Because Seam 2 is a zero-drop appendix (the Curator still authors `no_impact`/`moved`/`no_invariant` rows for demoted items), demoting `~45%–55%` of negatives realistically trims `~25%–35%` of triage time — and subtracting `5s–32s` of 3-seed GPU inference puts net E2E savings in the **`~10%–18%` danger zone**, short of `>= 20%` while adding a heavy 24 GB GPU serving dependency.
4. **The Zero-ML Stack Already Delivers the High-ROI Production Win:**
   - Landing **`FEA-R04` + `FEA-R05` + `FEA-R06`** cuts `41.6%` gate wall time by `~5–6×` → **`~30%–35%` deterministic E2E Curator wall reduction** across every CPU and GPU machine, with `0%` recall risk and `0` calibration maintenance.

### Recommended Next Steps for the Developer
1. **Close Phase 2 cleanly:** Finish the running `Qwen3-Reranker-0.6B` `T2` job, fold §2 items 1–3 into `plan002_phase2_report.md`, and **record an honest Phase 2 `STOP` on live Curator ML** (zero-ML `A2` = `FEA-R04` + `FEA-R05` + `FEA-R06` wins production).
2. **Focus `agents-remember-system1` on Plan 001 v3 Track A (Whole-Memory Consolidator):** `Qwen3-Reranker-0.6B`'s **`ROC 0.9325` / zero-shot RH `PR-AUC 0.8697`** is a major scientific win — exploit it in batch/offline whole-memory consolidation (`T3`/`T4`), where GPU batching is free, CPU latency doesn't block live Curator loops, and there is no `alpha_FN = 0.05` high-severity demotion cliff.
3. **Optional Future Re-Entry (Fresh Pre-Reg `Plan 002b`, Only If Needed Post-`FEA-R06`):** If large GPU-hosted AR leaves still suffer slow Curator triage *after* `FEA-R06` ships, test a **pure priority-ordering dossier** (1-seed `Qwen3-0.6B` ranking items high→low with **zero appendix demotion / zero FNR risk**, or `5×` HS-upweighted training) on **brand-new post-`1e01b7e9a` leaves** (since `t1_post_cutoff_blind` is now spent by diagnostic sweeps).
