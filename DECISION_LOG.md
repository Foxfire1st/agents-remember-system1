# Decision Log — `decision-model` Experiment

Chronological architectural, modeling, evaluation, and governance log for `~/projects/ar-coordination/experiments/decision-model/`.  
Timestamps use local `CET` (`UTC+1`), grounded in artifact creation times and review receipts. Every entry is append-only (superseded decisions stay visible with a `Superseded by DM-XXX` pointer so the GitHub history remains transparent).

---

## Log Entries

### `DM-001` — `2026-12-01 16:20 CET` — Initial v1 Baselines (`ar-family-router-v1`, `ar-spec-relation-v1`)
- **Status:** Superseded by `DM-003`
- **Decision:** Train initial local GPU (RX 7900 XTX ROCm) System-1 baselines on read-only git history of `ar-agents-remember`: a dual-encoder Family Router (`bge-large-en-v1.5`) and a 4-class NLI Spec-Relation cross-encoder (`DeBERTa-v3-large`).
- **Evidence:** `models/ar-family-router-v1/`, `models/ar-spec-relation-v1/`.

### `DM-002` — `2026-12-01 16:35 CET` — Live Memory NLI Pair Scan (~95%+ False Positives)
- **Status:** Corrected (`DM-007`)
- **Decision:** Run `ar-spec-relation-v1` over live `ar-agents-remember` invariant pairs (`ar_memory_nli_decisions_report.md`).
- **Finding:** Generated 196 flagged pairs, diagnosed at 16:35 as ~95%+ false positives because revision-history labels caused the 4-class model to equate textual edits with contradictions.
- **Correction (`DM-007`):** Added an explicit `CAUTION` banner warning against reading "Flagged Contradictions" / "Confirmed True Duplicates" as verified defects.

### `DM-003` — `2026-12-01 18:49 CET` — Upgrade to `ar-family-router-v2`, `ar-spec-relation-v3`, and `v3.1` (`19:33 CET`)
- **Status:** Active frozen baseline (pending v4 binary replacement in `DM-014`)
- **Decision:**
  - Trained `models/ar-family-router-v2/` (`T = 2.054`, `val_seen` Top-1 `81.9%`, `val_unseen` Top-1 `69.3%`, zero-shot LOO on `ar-rh-proof-skeleton` `24/27 = 88.9%`).
  - Trained `models/ar-spec-relation-v3/` (`18:43`) and `models/ar-spec-relation-v3.1/` (`19:33`, `T = 1.873`, +120 contrastive minimal pairs in `dataset_v3/contrastive_patch_v31.json`).
  - Wired tiered `shared_files` retrieval gate `(ov >= 2 and sim >= 0.45) or (ov >= 1 and sim >= 0.60)` and split-vote trigger in `curator_preflight_v2.py`.
- **Caveat (later logged in `DM-007`):** `v3.1` was patched after inspecting `CAP-L1` (`Z17EHY`), so `DUMMY-6` and `CAP-L1` are DEV suites, not blind tests; live 4-class accuracy on `val_live_57` remained `40.4%` (`COEXISTS` F1 `0.581`).

### `DM-004` — `2026-12-01 20:40 CET` — Initial Phase B2 System-1 + System-2 Harness Run
- **Status:** Superseded & corrected (`DM-007`)
- **Decision:** Evaluated `deepseek-v4.1-flash` and `flash_lite` (`n = 1`) on `DUMMY-6`, `CAP-L1`, and `BUG-L62`.
- **Evidence:** `system12_harness/phase_b2/phase_b2_summary.md`.
- **Postmortem (`DM-007`):** Mixed Phase A/B1 `flash` rows into B2 table, used asymmetric Control vs S1 prompt hints, inconsistent strict/generous counting, substring `in reason` scoring, and overstated real-leaf-only DeepSeek token savings.

### `DM-005` — `2026-12-01 21:23 CET` — Zero-PyTorch ONNX 8-Bit CPU Export & Honest Parity/Speed Benchmark
- **Status:** Executed (ONNX CPU speed claim dropped per `DM-013`)
- **Decision:** Exported `models_export/fp16/` (`1.38 GB`) and zero-PyTorch `models_export/onnx_int8/` (`1.67 GB`, Family Router Dynamic INT8 + DeBERTa & `bge-large` Weight-Only 8-bit `MatMulNBits` after Dynamic INT8 collapsed DeBERTa to `0–12%`).
- **Measured result (`cpu_onnx_benchmark_report.md`):** Exact `0.0%` parity drift vs RX 7900 XTX `bf16` across 45 items + `val_live_57`, **but** CPU speed is `4.51 s/query` ONNX WeightOnly-8bit (`2.59 s` Family Router + `1.47 s` Spec + `0.44 s` BGE) vs `3.22 s/query` PyTorch `fp32` CPU vs `0.139 s/query` GPU.
- **Takeaway:** `MatMulNBits` saves disk/RAM, not CPU FLOPs. Sub-second CPU requires smaller distilled models + fewer candidates, not further 8-bit wrapping.

### `DM-006` — `2026-12-01 21:45 CET` — Independent Cold Review #1 Accepted in Full
- **Status:** Executed
- **Trigger:** Developer brought an independent cold review checking every Phase B2 table cell and report against raw JSONs.
- **Decision:** Verified all 10 findings against raw data; accepted every correction without spin. Parked Phase C live audit until reporting and evaluation methodology were clean.

### `DM-007` — `2026-12-01 21:58 CET` — Report Corrections & Multi-Model Clean Blind Eval (`22:20 CET`)
- **Status:** Executed
- **Decision:**
  - Rewrote `system12_harness/phase_b2/phase_b2_summary.md` with uniform strict scoring, upfront methodology warning, uncached + 3-suite aggregate DeepSeek tokens (`-0.6%` uncached IO, `-19.8%` total, `+29.8%` wall), and removed unmeasured mixed-phase `flash` rows.
  - Added ~95%+ FP `CAUTION` warning to `ar_memory_nli_decisions_report.md`.
  - Ran `clean_blind_eval/CLEAN_BLIND_REPORT.md` (28 symmetric runs on `TEMPORAL-12` + `DEP-L8`): `flash` (`n=2`) `17.0→17.0/18` (`-11.3%` time), `deepseek-v4.1-flash` (`n=2`) `17.0→17.0/18` (`-26.6%` tools, `-9.2%` uncached IO, `-35.6%` total tokens, flat wall, `DEP-L8 r2` fam slipped `0/2`), `flash_lite` (`n=3`) `15.0→16.0/18` but `ungrouped_kept` collapsed `13.3→7.3/16` due to weak-model ID anchoring.

### `DM-008` — `2026-12-01 22:31 CET` — Standing Experiment Discipline (`AGENTS.md` + Isolated `runs/` + Protocols)
- **Status:** Active (amended by `DM-013` / `DM-014`)
- **Decision:** Per developer instruction, created `AGENTS.md` (10-point postmortem & non-negotiable standing rules), `protocols/protocol_ar.md`, `protocols/protocol_rh.md`, and `protocols/new_run.py` enforcing one immutable folder per run (`runs/YYYYMMDD_runNNN_<repo>_<slug>/`) with `MANIFEST.json`, `pack.json`, `results.json`, and auto-generated `REPORT.md`. Focused next iteration on `flash_lite` (`n = 3`).

### `DM-009` — `2026-12-01 22:41 CET` — `run001` (AR DEV): Clean System-1 Surface on `flash_lite`
- **Status:** Executed (DEV)
- **Hypothesis:** Suppressing `Nearest neighbor: INV-...` on clean items and hiding `FAM-ID`s below `P = 0.85` stops `flash_lite` over-grouping.
- **Evidence:** `runs/20261201_run001_ar_flash-lite-clean-s1-surface/REPORT.md` (`14.00 → 16.00/18` strict AT, `ungrouped_kept` `10.33 → 14.67/16`, wall `-29.7%`).

### `DM-010` — `2026-12-01 22:53 CET` — `run002` (AR DEV): Near-Identical Floor (`cos >= 0.90 & p_action >= 0.25`)
- **Status:** Executed (DEV — in-sample tuning)
- **Decision:** Added `(cos >= 0.90 and p_action >= 0.25)` floor in `curator_preflight_v2.py` (and `curator_preflight_onnx.py`) to catch subtle verbatim updates (`INV-QQ8TQ7`, `INV-EQMWCB`) missed by DeBERTa's weak `EQUIVALENT` head.
- **Evidence:** `runs/20261201_run002_ar_flash-lite-near-identical-floor/REPORT.md` (`13.33 → 17.33/18` DEV, `7/7` updates, `14.00/16` ungrouped). Note (`DM-012`): Control `r1` (`9/18`) is a low outlier, and `16/18` of Control's raw "hallucinations" were `FAM-*-slug.json` formatting artifacts (`2` real `INV-` prefix-confusion hallucinations remain).

### `DM-011` — `2026-12-01 23:03 CET` — `run003` (AR) & `run004` (RH) Frozen-Model Runs
- **Status:** Executed; **reclassified as DEV / S1-contaminated per `DM-012` & `DM-013`**
- **Evidence:**
  - `runs/20261201_run003_ar_flash-lite-blind-verification/REPORT.md`: `20.67 → 22.67/26` overall (`p ≈ 0.39`), **but** only `BLIND-POST-10` (`0/10` in train pool) is truly post-cutoff (`10.00 → 8.67/10` regression); the 3 `BUG` suites (`11/16` in `v3.1` train pool, containing all `5/5` updates) predate cutoff.
  - `runs/20261201_run004_rh_flash-lite-crossrepo-clean-surface/REPORT.md`: `16.33 → 20.33/21`, `0/21` in training/calibration, **but** `RH-R20a`/`RH-R18` were previously inspected (DEV), and all `7/7` `RH-R06-Stage00` updates are extreme near-copies (`cos = 0.981–0.996`); excluding `R06` is `12.33 vs 12.67/13`.

### `DM-012` — `2026-12-01 23:23 CET` — Independent Cold Review #2 (Grok) Verified Against Raw Data
- **Status:** Executed & Confirmed
- **Findings verified from raw JSONs:**
  1. **Major scorer bug:** Control frequently wrote `FAM-XXXXXX-slug.json` filenames; exact string match counted them as hallucinations and family misses. Normalizing `FAM-[A-Z0-9]{6}` drops Control hallucinations `18→2` (`run002`), `13→0` (`run003`), `15→0` (`run004`) and flips `run004` RH Existing Family to **Control `17.67/19` vs System 1 `16.67/19`** (Control beats S1 on families in both `run003` and `run004`).
  2. **`run003` is not a clean blind hold-out:** `BLIND-BUG-*` commits predate training cutoff `071b9d0b7` (`2026-12-01 15:55`); `BLIND-POST-10` regresses (`8.67 vs 10.00`); overall `p ≈ 0.39`.
  3. **`run004` gain is entirely near-copy `RH-R06-Stage00` (`cos 0.981–0.996`)**; `RH-R20a + RH-R18` is `12.33 vs 12.67/13`.
  4. **Timing/tokens invalid in `run003`/`run004`:** Ran concurrently (~42 parallel agents) without token or exit-code logging.

### `DM-013` — `2026-12-01 23:23–23:38 CET` — 3-Architect Peer Council (Opus, Riemann, DeepSeek)
- **Status:** Completed — Feedback received & archived
- **Artifacts:**
  - Brief: `ARCHITECT_FEEDBACK_BRIEF.md`
  - Opus (`f8972358`, `23:23 CET`): `feedback/opus-feedback.md`
  - Riemann (`98c9ab3e`, `23:24 CET`): `feedback/riemann-feedback.md`
  - DeepSeek (`6697d147`, `23:38 CET`): `feedback/deepseek-feedback.md`
- **Key Cross-Reviewer Discoveries:**
  1. **S1-seen vs S1-blind decomposition of `run003` (DeepSeek):** On the `11/26` `S1-seen` items (containing all `5/5` updates), S1 jumps `63.6% → 84.8%` (`+21.2 pts`); on the `15/26` `S1-blind` items, S1 is **`88.9%` vs Control `91.1%` (`-2.2 pts`)** with **zero blind update hits**.
  2. **Missing product baseline (Opus):** Control had no `knowledge_read(view="impact", files=[...])` or `view="search"` (FTS5). Must add a **`Control + impact + search`** arm on production Curator models (`gemini-4-neon-high` / `deepseek-v4.1-flash`) before any integration claim.
  3. **Concrete surface bugs explaining BOTH `SKIP_DUPLICATE` AND `BLIND-POST-10` FP rubber-stamping (Riemann + DeepSeek + Opus):**
     - `format_preflight_clean()` truncates `existing_statement[:220]` — hiding edits past char 220 (`INV-VGNZKV` first diff at char 648; `INV-1ZKP4R`, `INV-0SYK8A`, `INV-GXDXCT` edits past char 220!) while discarding `build_diff_spans()` already computed in `curator_preflight_v2.py:396`, dropping `pf["guidance"]`, and printing `rel=EXISTING_STRONGER` (priming `SKIP_DUPLICATE`).
     - `format_preflight_clean()` checks `rec_prob >= 0.85` without checking `fd["action"] == "JOIN_FAMILY"`, and prints `JOIN_FAMILY -> FAM-...` right above an existing collision (`RH-R06-Stage00-1` / `INV-V207JN`) — directly causing `BLIND-POST-10-5/-6` `FAM→INV` prefix hallucinations (`INV-8P577R`, `INV-98S8TF`) and family flips.
     - `_family_files` includes catch-all `"."` on RH, and `< 0.85` prints `"(likely standalone...)"` nudging small repos into false `UNGROUPED`.
  4. **Scorer gaps (Grok + DeepSeek):** Must normalize `FAM-[A-Z0-9]{6}` / `INV-[A-Z0-9]{6}` AND actually score `secondary_target_inv_ids` and `family_action` (not just `family_id is None`).
  5. **Historical proxy noise (Opus + Riemann):** `RH-R06-Stage00-8` (`INV-AXWQKZ → FAM-AWJSBW`, `P=0.9806`) was a real S1 win mis-scored against stale Leaf-01 history (remediated into `FAM-AWJSBW` in Leaf 12). Better ground truth: historical **Reviewer memory-review findings** (*"surfaced before the Reviewer"*).
  6. **Unanimous model & product direction (3/3 Architects):**
     - **v4 Spec-Relation:** Drop 4-class NLI → calibrated **binary** `SAME_GUARANTEE_TARGET` vs `DISTINCT_COEXISTS` trained with same-file coexisting hard negatives; hand System 2 the **clause/token diff** (evidence, not a verdict).
     - **CPU `< 1 s`:** Drop ONNX WeightOnly-8bit speed claim; distill Family Router (`2.59 s` bottleneck) + binary Spec model to small/base students, cache embeddings, cap cross-encoder candidates at `top 4–6`, skip Family Router on live-family update hits.
     - **Product rollout (Opus):** Consolidator offline batch first → advisory `knowledge_read(view="similar", ...)` second (optional extra `agents-remember-mcp[semantic]`, shown to Curator + Reviewer, **never** in a closeout/landing gate).

### `DM-014` — `2026-12-01 23:39 CET` — Decision Log Instituted & Unified Remediation Plan Queued
- **Status:** Proposed / Awaiting Developer Go
- **Decision:** Created this append-only `DECISION_LOG.md` and added Decision Log discipline to `AGENTS.md`. Before launching any new experiment run, propose executing the unified Grok + Opus + Riemann + DeepSeek remediation sequence:
  1. **Governance & Scorer Hygiene (zero GPU cost):** Relabel `run003` (`S2-BLIND / S1-SEEN 11/26`) and `run004` (`DEV — Unseen Domain`) honestly; build a shared strict scorer normalizing `FAM-/INV-` IDs AND scoring `secondary_target_inv_ids` + `family_action`; log tokens/exit codes & enforce equal concurrency; annotate `RH-R06-Stage00-8`.
  2. **Surface Fixes (zero retraining):** Replace `[:220]` with `build_diff_spans()` clause/token diff; drop tentative `EXISTING_STRONGER`/`CONTRADICTS` disposition badges; require System 2 to quote shared clause before `UPDATE`/`SKIP`; suppress `JOIN_FAMILY` banner on live-family updates; fix `fd["action"]` check; strip `"."` from `_family_files`; drop `"(likely standalone...)"`; gate family hints on margin `P1 - P2` + title-only display for weak models.
  3. **True Product-Baseline & Hold-Out Benchmark:** Add **`Control + knowledge_read(impact + search)`** arm; mine **historical Reviewer memory-review findings** + strictly post-cutoff AR / unseen RH commits (0% S1 train overlap); run `flash_lite` (`n = 10` with paired CI/McNemar) AND production Curator models (`deepseek-v4.1-flash` / `flash` or `gemini-4-neon-high`).
  4. **v4 Binary Distilled Models (only if Step 3 proves semantic headroom over `impact + search`):** Train calibrated binary `SAME_GUARANTEE_TARGET` cross-encoder (`DeBERTa-v3-small`/base) + separate binary family-membership gate with same-file hard negatives → target `< 1 s/query` CPU.
  5. **Product Prototype (Opus path):** Offline Consolidator batch scan over live AR memory judged by strong model / developer before designing any advisory `knowledge_read(view="similar")` extra.

### `DM-015` — `2026-12-02 00:00 CET` — `dataset_v4/` Binary Relabeling Draft & Round 1 3-Architect Review Gate
- **Status:** In Progress (Round 1 accepted & started by Opus, DeepSeek, Riemann)
- **Developer Direction (`2026-12-01 23:51–23:53 CET`):** Create a new isolated folder (`dataset_v4/`), iterate training-data relabeling review across all 3 peer Architect seats until all 3 are explicitly satisfied, then generate an interactive browser HTML viewer for manual developer spot-check controls.
- **Built (`dataset_v4/build_dataset_v4.py`, `dataset_v4/MANIFEST.json`, `dataset_v4/REVIEW_BRIEF_ROUND1.md`):**
  - Binary schema: `1 = SAME_GUARANTEE_TARGET`, `0 = DISTINCT_COEXISTS`, `-1 = AMBIGUOUS_DROP`.
  - Hard chronological cutoff at `ar-agents-remember` commit `efc680322` (`2026-11-28 22:38 CET`): excludes `27` post-cutoff transitions & `5` post-cutoff live pairs; `0` `ar-rh-proof-skeleton` records.
  - Strict ID-disjoint pools: `train` (`1,046`: `502` pos / `544` neg incl. `220` real pre-cutoff same-file hard negatives via `onboarding/**/*.json`), `val_hist` (`196`: `121` pos / `75` neg, 0 synthetic), `val_live` (`52`: `13` pos / `39` neg, pinned strictly out of train/val_hist).
  - Exported 4 high-priority audit slices (`191` pairs total: all `49` transitions where v3 NLI teacher said `COEXISTS` + `14` low-cos `< 0.68` transitions, all `52` pre-cutoff live pairs, top-40 highest-cosine mined negatives `< 0.84`, and `36` synthetic sample pairs) under `dataset_v4/audit_slices/`.

### `DM-016` — `2026-12-02 00:30 CET` — `dataset_v4/` Round 2 Rebuild & Reconciliation Dispatch
- **Status:** In Progress (Round 2 dispatched to Opus, DeepSeek, Riemann under `reviews/dataset_v4/round2/`)
- **Round 1 Reviews Archived:** `reviews/dataset_v4/round1/{opus,deepseek,riemann}.md` (all 3 `CHANGES_REQUESTED`, remarkably high inter-seat agreement: `9/9` Opus/Riemann exact match on missed `val_live` duplicates, `9/10` overlap on top-40 mined negatives, 3/3 caught `val_hist`/`val_live` 30-ID leak & brief drift, Opus proved `<0.84` cosine shortcut).
- **Round 2 Changes Built (`dataset_v4/build_dataset_v4_round2.py`, `dataset_v4/RECONCILIATION_ROUND1.md`, `dataset_v4/REVIEW_BRIEF_ROUND2.md`):**
  - Enforced 3-way zero overlap at pool & record level (`train ∩ val_hist = 0`, `train ∩ val_live = 0`, `val_hist ∩ val_live = 0`, `leaf(train) ∩ leaf(val_hist) = 0`, `exact_text(val_hist) ∩ exact_text(val_live) = 0`); deduplicated revert `INV-SJ6T7P` rev `3→4`; updated `protocols/protocol_ar.md` BLIND reserve.
  - Extracted 100% of uncapped preflight-retrieved live pairs (`cos >= 0.78` all + `sf >= 1` in `[0.74, 0.78)` = `361` pairs), locked all `92` Round-1 Architect-audited pairs to reconciled 3-Architect consensus, adjudicated all `269` newly retrieved pairs via 2-pass parallel judges (`pro` fwd + `flash` rev; `92.2%` agreement: `23` pos, `225` neg, `21` disagreements dropped to `-1`), and ran automatic cluster transitivity check (`4` conflicts resolved).
  - Uniform `bge-large` raw-statement cosines across all strata; expanded `val_live` (`52 → 169` pairs: `39` audited pos / `130` audited neg, `cosine-only F1 = 0.507`); `78.4%` (`362/462`) overall negative audit coverage (`100%` of `cos >= 0.78` & `sf >= 1` `>= 0.74`); dropped easy/alien synthetic pairs + added `24` domain-agnostic hard software pairs (`0` RH terms).

### `DM-017` — `2026-12-02 00:48 CET` — `dataset_v4/` Round 3 Delta Rebuild & Final Sign-Off Dispatch
- **Status:** In Progress (Round 3 delta sign-off dispatched to Opus, DeepSeek, Riemann under `reviews/dataset_v4/round3/`)
- **Round 2 Reviews Archived:** `reviews/dataset_v4/round2/{opus,deepseek,riemann}.md` (all 3 verified zero overlap across all 5 checks & `39/39` `val_live` positives clean; narrow blockers remained).
- **Round 3 Changes Built (`dataset_v4/build_dataset_v4_round3.py`, `DELTA_ROUND2_TO_ROUND3.md`, `CLUSTER_AUDIT_ROUND3.md`, `split_exclusions_ledger.json`):**
  - Fixed all 3 mistyped `R1_TRANSITION_DROPS` keys (`INV-S545PW 2→3`, `INV-XZYGEB 2→3` keeping `1→2`, `INV-ZPHKZB 1→2`, plus `INV-SJ6T7P 3→4`) with fail-closed unmatched-key assertion (`r1_transition_drops_verified = 4`).
  - Re-skinned `V4R2-SYN-0954` & `V4R2-SYN-0958` to neutral software domains (zero RH mirrors) and stripped `"In <module>, "` prefix cues from all 12 `v4_hard` synthetic negatives.
  - Restored `11` resolved Opus R2-B1 dropped disagreements (`7` `clear_1`, `2` 3rd-judge `lean_1`, `2` `clear_0`; `0` cross-split).
  - 2-pass adjudicated ALL `100` formerly un-audited lower-band negatives (`90` unanimous `0`, `3` unanimous `1`, `7` disagreements dropped to `-1`) + reconciled all Opus & DeepSeek `val_live` / lower-band overrides (`421/421` = `100.0%` of negatives multi-pass or Architect-reviewed).
  - Ran full cluster consistency audit over BOTH `1`s and `0`s across splits (`1` residual intra-cluster `0`-edge resolved to `-1`; `0` remaining).
  - Exported `split_exclusions_ledger.json` (`94` rows: `90` `val_live`-pinned transition exclusions + `4` R1 transition drops).
  - Final Round 3 counts (`942` active records): `train` `425`/`263` (`688`), `val_hist` `54`/`46` (`100`), `val_live` `42`/`112` (`154`, `cosine-only F1 = 0.563`), all 5 overlaps `= 0`.

### `DM-018` — `2026-12-02 01:02 CET` — `dataset_v4/` Unanimous 3/3 Architect Sign-Off & Browser HTML Control Viewer
- **Status:** Executed (`3/3 SATISFIED`, ready for Developer HTML spot-check controls)
- **Sign-Offs Archived:**
  - Riemann (`98c9ab3e`): `SATISFIED` (`reviews/dataset_v4/round3/riemann.md`)
  - Opus (`f8972358`): `SATISFIED` (`reviews/dataset_v4/round3/opus.md`, conditional on C1 applied in `v4-final`)
  - DeepSeek (`6697d147`): `SATISFIED` (`reviews/dataset_v4/round3/deepseek_final.md`)
- **Final `v4-final` Snapshot (`dataset_v4/MANIFEST.json`, `dataset_v4/all_records.json`):**
  - `958` active pairs (`520` `SAME_GUARANTEE_TARGET` / `438` `DISTINCT_COEXISTS`), `54` dropped (`dropped_records.json`), `94` split-exclusion ledger rows (`split_exclusions_ledger.json`, unique `key`s).
  - Splits: `train` `424/268` (`692`), `val_hist` `54/48` (`102`), `val_live` `42/122` (`164`, `all_zero_acc = 74.4%`, `best_cosine_only_acc = 76.8%`, `cosine-only F1 = 0.513`, `median cos 0.792 vs 0.764`).
  - Verified `0` across all 5 overlap checks (ID, leaf, exact text), `0` cluster consistency conflicts across `1`s and `0`s, `438/438` (`100.0%`) negatives multi-pass or Architect-reviewed, `0` post-`efc680322` records, `0` RH records/mirrors.
  - Uniform majority adjudication rule documented in `MANIFEST.adjudication_rule`; all `17` C1 supermajority-`0` pairs with lone DeepSeek dissent tagged `architect_dissent: true` and surfaced first in the browser viewer.
- **Interactive Browser Control Viewer Generated:** `dataset_v4/review_controls.html` (self-contained HTML/JS, zero external dependencies, inline word-level diff, `localStorage` persistence, 1-click JSON export `developer_controls_v4.json`).

### `DM-019` — `2026-12-02 01:14 CET` — Grok Round 3 Review Verified, `datasets/` Reorganization & Peer Architect Discussion
- **Status:** In Progress (Grok Round 3 archived & verified; `datasets/` move complete; discussion dispatched to Opus, DeepSeek, Riemann)
- **Folder Reorganization (per developer):** Moved `dataset_v3/` → `datasets/dataset_v3/` and `dataset_v4/` → `datasets/dataset_v4/`, updated all active scripts (`datasets/dataset_v4/*.py`, `train_spec_relation_v3*.py`, `benchmark_cpu_onnx.py`, `build_dataset_v3_workflow.py`, `build_v31_patch_data.py`, `system12_harness/phase_b1/prepare_phase_b1.py`), living docs (`AGENTS.md`, `protocols/protocol_ar.md`), and regenerated `datasets/dataset_v4/review_controls.html`. Historical/immutable `reviews/` and `runs/` left untouched.
- **Grok Round 3 Review (`reviews/dataset_v4/round3/grok.md`) — 100% Verified Against Raw Data & Git Ancestry:**
  - Confirmed wins: `958` counts match, `0` overlaps, `0` RH data, `0` near-duplicate cross-split texts; Grok judged `24` random labels and agreed `22/24` (`92%`, `22/22` on non-dissent pairs; both flips were already inside the `17` dissent bucket!).
  - Verified open gaps:
    1. Train positive mix (`424`): `281` (`66.3%`) same-ID revisions, `127` (`30.0%`) synthetic, only `16` (`3.8%`) real different-ID pairs (pre-cutoff `efc680322` has `17` explicit `supersedes` pairs + `135` history files mentioning supersede/merge/consolidation to mine!).
    2. `290/333` `hist_transition` revisions (`250` train, `40` `val_hist`; `19` with `cos < 0.75`) are un-audited in v4 (`audited=False`).
    3. Ancestry check confirmed `TEMPORAL-12-1` (`INV-41H1CS`), `BLIND-POST-10-4` (`INV-VGWQF7`, inside `datasets/dataset_v4`!), and `BLIND-POST-10-6` (`INV-1R7N0A`) already existed at `efc680322`, AND `3/4` `TEMPORAL-12` update targets appear in `datasets/dataset_v4` (target-side exposure).
    4. Same-family 2-pass caveat (`pro` + `flash` are both Gemini family) and no human export recorded yet; scorer/logging/holdout-freezer still pending implementation.
- **Peer Architect Discussion Dispatched:** Asked Opus, DeepSeek, and Riemann to weigh in on Grok's 5 pre-result gates (ancestry leakage checker + hashed frozen hold-out, mining real different-ID positives for `train`, auditing the `290` un-audited revisions / ablation with vs without doubtful pairs, `val_live`-only reporting with cluster-bootstrap CI vs `76.8%` cosine baseline, and exact execution order once the developer exports HTML controls).

### `DM-020` — `2026-12-02 01:18 CET` — 3-Architect Consensus on Grok's 5 Pre-Result Gates
- **Status:** Completed — Ready for Developer Execution Direction
- **Archived Responses:** `reviews/feedback/round2/{opus,riemann,deepseek}.md`
- **Unanimous 4-Way Verdict (`Grok` + `Opus` + `Riemann` + `DeepSeek`):** `datasets/dataset_v4/` (`v4-final`) is clean for a first experimental training baseline, NOT yet for any evaluation or product claim until the 5 pre-result gates land.
- **Unified 5-Gate Consensus Sequence:**
  1. **Gate 1 — Ancestry Leakage Checker & SHA-256 Frozen Hold-Outs:** Build fail-closed `check_leakage_ancestry.py` (`git merge-base --is-ancestor` against `efc680322` + exact/near-copy text hash + explicit `candidate_origin` vs `target_origin` stratification); reclassify all prior AR & `run004` RH suites as `DEV`; freeze SHA-256-hashed **`AR-BLIND-POST-EFC680322`** + **`RH-BLIND-POST-R18`** (`5` completely unseen `2026-12-01` RH leaves `f24d1cf..23d47f0`: Leaves `13a`, `13b`, `14a`, `14b1`, `14b2`) before any v4 training.
  2. **Gate 2 — Human Spot-Check & Honest Provenance:** Developer exports `developer_controls_v4.json` from `datasets/dataset_v4/review_controls.html` (`17` dissent + `19` unaudited `cos < 0.75` revisions + `~100` stratified random pairs; escalate if disagreement > 5%); score each judge (`pro`, `flash`, Opus, DeepSeek, Grok) against the human gold sample; relabel `"multi-pass"` honestly as `"dual-order Gemini (pro fwd + flash rev)"`.
  3. **Gate 3 — Mine Real Different-ID Train Positives + Risk-Based Revision Audit:** Mine pre-cutoff `17` `supersedes` pairs + `135` merge/consolidation history files at `<= efc680322` (strictly disjoint from `val_live` and frozen hold-out; cap same-ID revisions `<= 50%` of train positives); audit the `19` unaudited `cos < 0.75` revisions + `strengthen` / misleading-reason revisions.
  4. **Gate 4 — Shared Scorer, Telemetry & Product-Baseline Arm:** Ship unified strict scorer (normalized `FAM-/INV-` IDs, `secondary_target_inv_ids`, `family_action`, writer-refused hallucination semantics) + per-item token/cache/exit-code/wall/concurrency logging + **`Control + knowledge_read(impact + search)`** product baseline; pre-register the integration decision criteria before running.
  5. **Gate 5 — Ablation Training & `val_live`-Only / Frozen-Holdout Reporting:** Train 3 arms (`v4-final` base, `without unaudited revisions`, `with mined real diff-ID positives`, plus `+/- 17 dissent` sensitivity); treat `val_hist` strictly as training sanity check; report **`val_live`** (and frozen hold-outs) with **95% cluster-bootstrap CIs** against the `76.8%` cosine-only (`F1 0.513`) and `74.4%` all-zero baselines.

### `DM-021` — `2026-12-02 01:31 CET` — Clean GitHub-Ready Project Layout & Ownership Boundaries
- **Status:** Executed (approved by developer)
- **Changes:** Reorganized `experiments/decision-model/` from 57 mixed root items down to 3 root docs (`README.md`, `AGENTS.md`, `DECISION_LOG.md`), `.gitignore`, and 10 cleanly owned folders: `src/{preflight,training,export,eval}/`, `protocols/`, `datasets/{dataset_v3,dataset_v4,holdouts}/`, `runs/`, `reviews/{runs,feedback,datasets}/`, `reports/{training,benchmarks}/`, `models/`, `models_export/`, `cache/`, and `archive/{system12_harness,clean_blind_eval,cross_repo_rh,phase_c_audit,scripts,notes}/`.
- **Verification:** Updated all active imports/path constants across `src/**` and `protocols/`, documented ownership in `AGENTS.md`, and smoke-tested every active module import cleanly under `.venv-rocm`.


### `DM-022` — `2026-12-02 01:52 CET` — Gates 1, 3, 4 Complete: Frozen Hold-Outs, Strict Scorer/Baseline/Telemetry, `dataset_v4.1` & Plain-English Spot-Check Viewer
- **Status:** Executed — Ready for Developer Gate 2 Human Spot-Check (`17 + 100`) before Gate 5 Training
- **Gate 1 — Fail-Closed Ancestry Leakage Checker & SHA-256 Frozen Hold-Outs (`src/eval/check_leakage_ancestry.py`, `src/eval/freeze_holdouts.py`):**
  - Enforces `git merge-base --is-ancestor` against cutoff (`efc680322` AR / `02aeddc1b` RH), exact candidate/answer-text SHA-256 checks, BGE near-copy (`cos >= 0.98`) checks, `.sha256` sidecar verification, and explicit `target_origin` stratification.
  - **`datasets/holdouts/AR-BLIND-POST-EFC680322.json`** (`SHA-256: ca35a89155b0f31677ded1d2d8c354076d32eda45d56b73e6514d5516fb04581`): `9` untouched post-cutoff leaves (`32` items: `11` updates [`10/11` targets not in train], `21` mints; `BUG-L76` and `DEP-L19` auto-excluded after failing near-copy `cos >= 0.98` check).
  - **`datasets/holdouts/RH-BLIND-POST-R18.json`** (`SHA-256: 9a852ebf1d34220518f26e248d236ee0e5e92668884cb9d230358bde8d2ee2c9`): `9` untouched zero-shot RH leaves (`16` items: `11` updates, `5` mints; `4` post-R18 items `13a/13b/14b1/14b2` + `12` unseen pre-R18 items).
  - Both frozen hold-outs verified **`ok: true` / `0` failures** against `datasets/dataset_v4.1/all_records.json`.
- **Gate 4 — Unified Strict Scorer, Product Baseline & Telemetry (`src/eval/{strict_scorer,product_baseline,telemetry}.py`):**
  - `strict_scorer.py` normalizes `FAM-/INV-` filenames, scores `secondary_target_inv_ids`, `family_action` consistency, strict `ungrouped_kept`, duplicate/extra/missing violations, 95% cluster-bootstrap CIs, and paired McNemar flips. Verified byte-identical determinism across repeat runs on `run003` (`SHA bab94ff1cc6f`, Ctrl hallucinations `13 -> 0`) and `run004` (`SHA 06b0ae729bbe`, Ctrl hallucinations `15 -> 0`, Ctrl existing-family `17.67/19` vs S1 `16.67/19`).
  - `product_baseline.py` implements deterministic `Control + knowledge_read(impact(files)) + SQLite FTS5 search` over any `git archive` snapshot (`0.27 ms/query`, full statements, zero truncation).
  - `telemetry.py` enforces per-run/per-item logging (`provider`, `model`, `dataset_sha256`, `holdout_sha256`, `concurrency`, `tokens`, `exit_code`, `wall_sec`, `parse_error`).
- **Gate 3 — `datasets/dataset_v4.1/` (`all_records.json` `SHA-256: d161c9b8b5d56e2510fd7907289ca8dd8584e328deac508aef76d20db95757eb`):**
  - Mined `30` strictly train-safe pre-cutoff cross-ID candidates (`supersedes` + history `retire`/duplicate/merge links) and audited all `62` risk unaudited revisions (`19` with `cos < 0.75` + `45` with `effect == "strengthen"`, `2` overlapping) via text-only dual-order Gemini (`pro` forward + `flash` swapped-order; `0` missing; history/curator reasons withheld to prevent metadata rubber-stamping).
  - Results: **`+17`** unanimous-`1` real cross-ID positives added strictly to `train` (more than doubling real diff-ID train positives from `16` [`3.8%`] → **`33` [`7.5%`]**, `0` cluster conflicts, `0` forbidden IDs); `8` rejected as `0`, `5` disagreed dropped. On the `62` risk revisions: `60` confirmed `1` (`audited=True`), `2` unanimous-`0` dropped (`V4R2-TRN-0103`, `V4R2-TRN-0142`), leaving **`0` unaudited `cos < 0.75` revisions**.
  - Counts: **`973` active** (`train` `440/268` [`708`], `val_hist` `53/48` [`101`], `val_live` `42/122` [`164`, **100% byte-identical** to `v4-final`, SHA `9c1e362423a9`]), `61` dropped, `94` ledger rows; all `5` split overlaps = `0`, cluster conflicts = `0`. Honest provenance (`dual-order Gemini (pro fwd + flash rev)`) applied across `MANIFEST.json`.
- **Gate 2 Ready — Upgraded Plain-English Browser Spot-Check Viewer (`datasets/dataset_v4.1/review_controls.html`):**
  - Added 3-bullet plain-English rubric banner, explicit 3-way verdict buttons (`Keep Separate (0)` · `Same Rule · Update (1)` · `Too Fuzzy · Drop (-1)` with `(current)` tag), optional **Blind Mode** toggle (`B`), fixed stratified 100-pair queue (`stratified_spot_check_100.json`) alongside `Seat Dissent (17)` with live scorecards, and 1-click export (`developer_controls_v41.json`).


### `DM-023` — `2026-12-02 02:18 CET` — 3-Architect Review of Gates 1/3/4 + All Gate 1/4 Hardening & Gate 5 Pre-Registration Shipped
- **Status:** Executed (all unanimous Gate 1 & Gate 4 bugs fixed and verified; `dataset_v4.1` left untouched during active developer Gate 2 spot-check)
- **Archived Peer Reviews:** `reviews/datasets/dataset_v4.1/{riemann,opus,deepseek}.md`
- **Gate 1 Hardening (`src/eval/{check_leakage_ancestry,freeze_holdouts}.py`, `datasets/holdouts/`):**
  - Added machine-readable `datasets/holdouts/dev_inspected_registry.json` covering all DEV runs (`run001`–`run004` + `cross_repo_rh`); checker fails closed on any overlap.
  - Added `--components` multi-component cutoff verification (Opus `G1-1`); verified probe fails closed (`rc=2`) catching legacy `family-router-v2 @ 071b9d0b744b` on `['AR-HO-LRL-BUDGET', 'AR-HO-BUG-L74', 'AR-HO-DASH-START']`. Retraining `family-router-v2` at `<= efc680322` is locked as a prerequisite in `s1_components_gate5.json` & `pre_registration_gate5.md`.
  - Enabled fail-closed git-ancestry checks on BOTH AR and RH, cutoff-memory statement exact + BGE near-copy (`cos >= 0.98`) checks, mandatory `.sha256` sidecars, and mandatory `near_copy_checked == True` for `ok: True`.
  - Re-froze and persisted `target_origin`, `max_cos_vs_train`, `max_cos_vs_cutoff`, `excluded_candidates`, and `verified_against_dataset_sha256` directly inside all 3 hold-out manifests BEFORE hashing:
    1. `datasets/holdouts/AR-BLIND-POST-EFC680322.json` (`SHA-256: 246d2a431786def0fde2f2c4922f42ff6ed6d2863ed04e962a37b51f59adfbd8`): `8` leaves, `31` items (`10` updates [`9/10` not in train], `21` mints; cutoff near-copy check auto-caught & excluded `AR-HO-DEP-L13` `INV-QQ8TQ7` version-bump `cos 0.9999`!).
    2. `datasets/holdouts/RH-BLIND-POST-R18.json` (`SHA-256: e88c6ce91b3a6198925d62f9499ca16961601a12ca8681db0a2c3be0f389ebb9`): `4` strictly post-`02aeddc1b` leaves (`13a/13b/14b1/14b2`), `4` items (`3` updates, `1` mint; `14a` / `f998b22` documented excluded as DEV from `run004`).
    3. `datasets/holdouts/RH-ZERO-SHOT-PRE-R18-UNSEEN.json` (`SHA-256: fa1f8fc3c8165ff82d2815debfccdc37ad048e8d30aad9cdb1c80e56b62c548b`): `4` untouched pre-R18 leaves (`R05/README/FIRSTPRIN/STAGE07`; `RH-HO-JOURNEY` removed per `protocol_rh.md:14`), `7` items (`3` updates, `4` mints, `4` unique `inv_id`s, `dedup_first_per_inv` flagged).
- **Gate 4 Hardening (`src/eval/{strict_scorer,product_baseline,telemetry,verify_scorer_determinism}.py`):**
  - `strict_scorer.py` v2: fixed missing-answer `ungrouped_kept` bug (`G4-1`), added `missing`/`parse_error`/`valid_id` per row, anchored ID normalization + per-field counts + `writer_would_refuse_raw_count`, added `SKIP_DUPLICATE` counters + `secondary_precision` + enum/null-pair checks, fixed `paired_mcnemar_by_item` tie bug (`max(0, |b-c|-1)`) + item-ID keying + exact two-sided binomial `p_exact` + `collapse_repeats_majority` + `cluster_bootstrap_arm_diff_ci` (`G4-2`).
  - `product_baseline.py` v2: supports RH root-routed `routes: ["."]` families, lifted `max_invs=12` cap, upgraded FTS5 code-identifier tokenization (24 OR terms), and renders positive `bm25_mag`.
  - `telemetry.py` v2: added `ItemRecord`, `prompt_sha256`, `model_checkpoint_sha256`, `s1_output_sha256`, `scorer_version`, `snapshot_ref`, `effort`, `harness_version`, `raw_output_sha256`; truly fail-closed on null/malformed hashes/seeds/paths with `.FAILED.json` sidecar.
  - Verified all checks via `src/eval/verify_scorer_determinism.py` (`run003` SHA `871c57f72c20`, `run004` SHA `54ab2cd0373f`, tie `0.0/1.0`, 5-0 `p_exact=0.0625`, RH root-routed fams `4`, telemetry fail-closed OK).
- **Gate 5 Pre-Registration Locked:** `protocols/pre_registration_gate5.md` (`SHA-256: 99bd9e19bf3640ef96395d7f3af071eba0ccc4158466269f2db123ed8c90530e`).
- **Gate 3 Note (2:1 Seat Split on `v4.1`):** Opus & Riemann confirmed `17/17` `V41-XID-*` as `1` (noting 2-leaf concentration `MIK-L26`/`MIK-L82`); DeepSeek argued the `9` `MIK-L82` defect↔guarantee `explicit_supersedes` pairs should be dropped (`33 -> 24`). Handled cleanly via `Arm T4a` ablation in `pre_registration_gate5.md` plus direct developer spot-check in Gate 2 (without mutating `dataset_v4.1` mid-session).


### `DM-024` — `2026-12-02 02:41 CET` — Gate 2 Human Spot-Check Export Recorded (`31` Pairs: `17/17` Dissent + `14/14` Blind)
- **Status:** Executed (`datasets/dataset_v4.1/developer_controls_v41.json`)
- **Developer Human Ground-Truth Results (`all_records_sha256: d161c9b8b5d5…`):**
  - **Seat Dissent (`17 / 17` judged, unblinded):**
    - Agreed with **Majority (`0 · Keep Separate` — Opus + Riemann + dual-order Gemini):** **`15 / 17` (`88.2%`)**
    - Marked **`-1 · Too Fuzzy (Drop)`:** **`2 / 17`** (`V4R2-LIV-0372`, `V4R2-LIV-0428` — tiny rule vs huge bundle ambiguity)
    - Agreed with **DeepSeek lone dissent (`1 · Same Rule`):** **`0 / 17` (`0.0%`)**
  - **Blind Stratified Spot-Check (`14 / 14` judged with `judged_in_blind_mode: true`):**
    - **100.0% (`14 / 14`) exact blind agreement with `dataset_v4.1`** (`0` overrides, `0` flips!): `5/5` `val_live_pos`, `1/1` `val_live_neg`, `3/3` `mined_cross_id` (including `V41-XID-0006`, one of the `MIK-L82` `explicit_supersedes` defect↔guarantee pairs DeepSeek wanted dropped), `2/2` `hist_rev_audited`, `1/1` `retriever_pos`, `2/2` `retriever_neg`.
  - **Overall across all `31` human-judged pairs:** `0` label flips (`0 ↔ 1`); `29/31` (`93.5%`) exact match (`29/29 = 100.0%` on non-dropped pairs); `2` borderline dissent pairs marked `-1`.
  - **Honest sample-size disclosure:** Developer chose to stop at `17` dissent + `14` blind random spot-check pairs (`N = 31`, citing cognitive density of full AR invariants) and will revisit if Stage 1 uncovers anomalies. Stage 1 reports `T4b` sensitivity with both `v4.1` as-is and with the `2` developer-dropped dissent pairs (`V4R2-LIV-0372`, `V4R2-LIV-0428`) removed from `val_live`.


### `DM-025` — `2026-12-02 03:34 CET` — Gate 5 Stage 1 Complete & PASSED (`ar-family-router-v2-efc680322` + `v4.1` Binary Spec-Relation Ablations)
- **Status:** Executed — **Stage 1 Go/No-Go Gate PASSED** (`reports/training/v41_stage1_ablations.{json,md}`)
- **Prerequisite — Clean Cutoff Family Router (`models/ar-family-router-v2-efc680322/`, `SHA-256: c0fa4af5a4ff54ee…`):**
  - Retrained strictly on `ar-agents-remember @ efc680322` (`1,435` invariants, `117` families, `134.2s`): `val_seen_hyb` Top-1 `87.4%` / Top-3 `95.0%` / PR-AUC `0.846` / F1 `0.797`; `val_unseen_hyb` Top-1 `73.3%` / Top-3 `91.8%` / PR-AUC `0.741` / F1 `0.718`.
  - Verified **`ok: true` / `0` failures** on `AR-BLIND-POST-EFC680322` via `check_leakage_ancestry.py --components datasets/holdouts/s1_components_gate5.json` (closes Opus `G1-1`).
- **Stage 1 Binary Spec-Relation Ablations (`src/training/train_spec_relation_v41.py`, `4` arms × `3` seeds `[42, 137, 2026]`, epoch & temperature fitted strictly on `val_hist`, zero `val_live` peeking):**
  - **Cosine-only baseline on `val_live` (`164` pairs, `thr=0.805`):** F1 `0.5000` `[0.2927, 0.6765]`, BalAcc `0.6647`, PR-AUC `0.4431`, Acc `76.8%` (all-zero `74.4%`).
  - **`T1_full`:** Mean F1 `0.6389 ± 0.0066`, BalAcc `0.7767`, PR-AUC `0.7555 ± 0.0078`, Acc `77.2% ± 2.2%`, 3-seed Ens F1 `0.6476` `[0.5067, 0.7674]`.
  - **`T2_no_unaudited` (drop `228` unaudited revs):** Mean F1 `0.6606 ± 0.0254`, BalAcc `0.7720`, PR-AUC `0.7702 ± 0.0263`, **Acc `82.7% ± 0.8%`**, 3-seed Ens F1 `0.6905` `[0.5476, 0.8169]`.
  - **`T3_same_id_cap50` (same-ID <= 50% + `2x` real diff-ID):** Mean F1 `0.6504 ± 0.0287`, BalAcc `0.7680`, PR-AUC `0.7621 ± 0.0188`, **Acc `82.5% ± 2.0%`**, **3-seed Ens F1 `0.7000` `[0.5361, 0.8471]`**.
  - **`T4a_drop9_mik_l82` (drop `9` defect↔guarantee `V41-XID-*`):** Mean F1 `0.6443 ± 0.0338`, **Mean BalAcc `0.7951 ± 0.0204`**, **Highest PR-AUC `0.7976 ± 0.0086`**, 3-seed Ens F1 `0.6780` `[0.5294, 0.7788]`.
- **Single Frozen Winning Checkpoint (`models/ar-spec-relation-v4.1-winner/`, `SHA-256: ded6b02e4e63d5a5056463aac76c04c0df9a7ebeac83c0be20ec88f8b31032d1`):**
  - `T3_same_id_cap50` (seed `2026`): **`val_live` (164) F1 `0.6857` `[0.5495, 0.8000]`** (lower 95% CI `0.5495 > 0.5133` pre-registered gate!), BalAcc `0.8179`, PR-AUC `0.7862`, Acc `79.9%` (`P=0.571`, `R=0.857`), Human-162 F1 `0.6857`, No-17-Dissent (147) F1 `0.7129`.


### `DM-026` — `2026-12-02 03:55 CET` — Grok Review Archived, Blockers B1/B2 Resolved & `T5_combo` Frozen for Stage 2
- **Status:** Executed (`reviews/datasets/dataset_v4.1/grok.md` copied from `reviews/grok_bot_mail_box/outbox/2026-12-02_0308_dataset_v4.1_review.md`)
- **Blocker B1 Closed (Item-Level DEV Registry + Mutable Files Moved Out of `datasets/holdouts/`):**
  - Moved mutable `dev_inspected_registry.json` and `s1_components_gate5.json` into `protocols/registry/` (`datasets/holdouts/` now holds ONLY immutable `.json` + `.json.sha256` hold-out locks).
  - Upgraded `dev_inspected_registry.json` (`v2`: `44` AR + `21` RH exact item `statement_sha256` + minted `inv_id`s from `run001`–`run004`) and `check_leakage_ancestry.py` to fail closed on any item-level DEV text or minted-ID overlap.
  - Re-froze `AR-BLIND-POST-EFC680322.json` (`SHA-256: f1e63a3a51b4f167cf399a42abb107874f68325c2681545bc747b8cd61f46801`): `6` leaves, **`24` 100%-item-clean items** (`9` updates [`8/9` targets not in train; `near_copy_cutoff_ge_094` tagged], `15` mints; all `7` DEV-overlapping items from `DEP-L14/L18/L25` auto-excluded & logged in `excluded_candidates`).
  - Re-froze `RH-BLIND-POST-R18.json` (`SHA-256: b7017ddcb30e51939cc841186f52fa9057523e3aeab2083aa50e4d70ea365403`, `4` items) and `RH-ZERO-SHOT-PRE-R18-UNSEEN.json` (`SHA-256: 4e77c5aa274f4decc070c5c84c7a0ada3da2c7166b9940c3891393638db6b8a9`, `7` items / `4` unique `inv_id`s). Pooled clean blind pool = **`35` items** (`15` updates, `20` mints).
- **Blocker B2 Closed (Zero-Selection-Bias `val_live` CIs + `n=154` Fix):**
  - `src/eval/analyze_stage1_nested_ci.py` (`reports/training/v41_stage1_unbiased_ci.json`) confirmed `val_live` has `10` dissent pairs (`n=154` non-dissent, fixing earlier `147` label) and computed zero-peeking CIs:
    - Pure `val_hist`-selected single model across `T1`–`T4a` (`T4a` seed `137`): `val_live` F1 `0.6552 [0.5116, 0.7532]`, BalAcc `0.8048`, PR-AUC `0.8061`.
    - 3-seed ensembles: `T2` `0.6905 [0.5439, 0.8219]`, `T3` `0.6988 [0.5455, 0.8315]`, `T4a` `0.6897 [0.5429, 0.7895]`.
- **Exploratory Combo Arm `T5_combo` (`T2_no_unaudited` + `T3_cap50/2x_diff` + `T4a_drop9_mik_l82`, `3` seeds `[42, 137, 2026]`, logged to `reports/training/logs/t5_combo.log`):**
  - Highest 3-seed mean F1 of all 5 arms (`0.6675 ± 0.0253`, Mean Acc `80.7%`, Mean PR-AUC `0.7686 ± 0.0136`); 3-seed ensemble F1 **`0.6947 [0.5641, 0.8000]`** (`human162 = 0.6947`, `nodis154 = 0.7253`).
  - Frozen Stage 2 single checkpoint selected strictly by `argmax(val_hist_PR_AUC)` (`0.9380`, zero `val_live` peeking!): **`models/ar-spec-relation-v4.1-t5combo-vhbest/`** (`seed=137`, `SHA-256: 5d84ac73468b023a…`) -> `val_live` (164) **`F1 = 0.7045 [0.5517, 0.8298]`**, **`PR-AUC = 0.7863`**, **`Acc = 84.2%`**.
- **Housekeeping Fixed:** Updated `README.md`, `protocols/protocol_ar.md`, `datasets/dataset_v4.1/MANIFEST.json`, and re-locked `protocols/pre_registration_gate5.md` (`SHA-256: a7737b81895c36d0…`).


### `DM-027` — `2026-12-02 04:31 CET` — Stage 2 `run005`/`run006` Prompt-Truncation Root Cause + CPU ONNX Benchmark Catch
- **Status:** Executed & Diagnosed (`run005` & `run006` preserved immutable; harness repaired for `run007`/`run008`)
- **CPU ONNX Export & Benchmark (`src/export/export_v41_onnx_int8.py`, `reports/benchmarks/v41_cpu_onnx_benchmark.json`):**
  - Exported both cutoff-clean models (`ar-family-router-v2-efc680322` `fp16 546.7 MB` / `onnx_fp32 1077.2 MB` / `onnx_int8 282.3 MB`; `ar-spec-relation-v4.1-t5combo-vhbest` `fp16 837.8 MB` / `onnx_fp32 1669.3 MB` / `onnx_int8 619.9 MB`).
  - **Empirical catch:** Uncalibrated dynamic `INT8` quantization collapsed `DeBERTa-v3-large` `val_live` F1 from `0.7209` → **`0.2545`** (`max_abs_prob_diff = 0.7469`) and MUST NOT be shipped. In contrast, `onnx_fp32` preserves exact `0.000005` logit parity at **`p50 = 202.8 ms/pair`** on 8 CPU threads (only `10 ms` slower than INT8's `192.1 ms/pair`).
- **Stage 2 Blind Eval `run005` (`flash_lite`, `n=3`) & `run006` (`flash`, `n=3`) — Honest Report & Harness Bug Caught Fail-Closed:**
  - **Zero-LLM Retrieval Diagnostics (`35` item-clean blind items):** `A2_product_baseline` recalled `15/15` (`100%`) update targets; standalone `System-1 v4.1` (`T5_combo` `val_hist`-best seed `137`) achieved **`14/15` (`93.3%`)** Top-1 exact update target hit (`P >= 0.50`), **`18/20` (`90.0%`)** clean mints (`19/20 = 95.0%` at `P < 0.70`) → **`32/35` (`91.4%`)** standalone blind accuracy.
  - **`run005` (`flash_lite`, `n=3`, `runs/20261202_run005_gate5_stage2_flash_lite/REPORT.md`):** `A1 25.00/35` → `A2 26.33/35` → `B2 28.00/35` (`RH 11/11` majority on `B2`, `Existing Fam 12.33/13` vs `A1 8.33/13`, pooled majority `B2 - A2 = +1`, `p = 1.0`, `NOT_SHOWN`).
  - **`run006` (`flash`, `n=3`, `runs/20261202_run006_gate5_stage2_flash/REPORT.md`):** `strict_scorer.py` v2's `missing_item_violations` caught a **fatal prompt-truncation harness bug** — lifting `max_invs` in `product_baseline.py` produced `258–386 KB` inline multi-item suite prompts (`AR-HO-DASH-START` `386 KB`, `AR-HO-KNO-COMPACT` `324 KB`, `AR-HO-LRL-BUDGET` `258 KB`), truncating items 4–7 off `A2` (`missing_tot3 = 21`) and `B2` (`missing_tot3 = 24`) while `A1` (`1.7–2.2 KB`, `missing_tot3 = 0`) scored **`32.67/35`** (`33/35` majority)!
  - **Root-Cause Fix for `run007`/`run008` (`src/eval/run_stage2_per_item_eval.py`):** Evaluate **`1` item per `agent()` call** (with symmetric leaf-sibling titles), compact `A2` (`top-12` full statements + ID/title index for remaining impacted invariants + FTS5 `top-8`), deduplicated `B2` (`A2` annotated in-place with `P(same_guarantee)` + diff spans + top S1 semantic additions), and hard fail-closed `assert len(prompt_txt) < 35_000` + `missing_item_violations == 0`! Both `run005`/`run006` remain untouched; `run007`/`run008` are transparently labeled **`HARNESS-REPAIR RE-RUN (frozen weights & thresholds unchanged prior to run005)`**.


### `DM-028` — `2026-12-02 05:16 CET` — Gate 5 Stage 2 Per-Item Zero-Truncation Results (`run007` `flash_lite` & `run008` `flash`) & Full Cold Audit Dispatched
- **Status:** Executed — **Honest Pre-Registered Verdict: `NOT_SHOWN_OR_GUARDRAIL_UNMET` (No Product Integration Claim Yet)**; full cold audit dispatched to Grok Bot + Opus + DeepSeek + Riemann (`reviews/runs/round3/`).
- **Runs (`35` 100%-item-clean blind items: `24` AR + `4` RH post-R18 + `7` RH pre-R18 unseen; `n=3` repeats × `3` arms = `315` calls per model; `0` missing items, `0` hallucinations, `0` retired violations across all `630` calls; `max_prompt_chars <= 24,975`):**
  - **`run007` (`flash_lite`, `concurrency=4`, `runs/20261202_run007_gate5_stage2_peritem_flash_lite/REPORT.md`):**
    - `A1_control_raw`: `26.33/35` (`26` maj) | Updates `9.33/15` | Mints `17.00/20` | Existing Fam `11.33/13` | Wall `493.8s`
    - `A2_product_baseline`: `25.67/35` (`24` maj) | Updates `9.67/15` | Mints `16.00/20` | Existing Fam `12.67/13` | Wall `492.3s`
    - `B2_product_plus_s1`: **`27.00/35` (`28` maj, `B2 - A2 = +4` net majority [`+6/-2`], `p = 0.289`)** | **Updates `13.00/15` (`+3.33` over `A2`)** | Mints `14.00/20` (`-2.00`, trips `guard_mints`!) | **Existing Fam `13.00/13` (`100%`)** | RH Pre-R18 `7/7` (`+3` over `A2`) | Wall `494.7s`
  - **`run008` (`flash`, `concurrency=10`, `runs/20261202_run008_gate5_stage2_peritem_flash/REPORT.md`):**
    - `A1_control_raw`: `32.33/35` (`32` maj) | Updates `13.33/15` | Mints `19.00/20` | Existing Fam `12.67/13` | Wall `3,459.3s`
    - `A2_product_baseline`: `32.00/35` (`32` maj) | Updates `13.00/15` | Mints `19.00/20` | Existing Fam `12.00/13` | Wall `2,472.1s` (`-28.5%` vs `A1`)
    - `B2_product_plus_s1`: **`32.33/35` (`32` maj, `B2 - A2 = +0`, `p = 1.0`)** | Updates `13.33/15` | Mints `19.00/20` | **Existing Fam `13.00/13` (`100%`)** | Ungrouped `7.67/18` | Wall `2,386.3s` (`-31.0%` vs `A1`, `-3.5%` vs `A2`)
- **Key Scientific Findings:**
  1. **Zero-LLM System-1 `v4.1` standalone (`T5_combo` `val_hist`-best seed `137`) achieved `32/35` (`91.4%`: `14/15` updates Top-1 + `18/20` mints clean; `19/20` at `P<0.70`) on blind hold-outs** — essentially matching Gemini `flash` (`32.33/35`) at `$0` API cost and `~1.2s/item` CPU `onnx_fp32` (`p50 202.8 ms/pair`).
  2. **Deterministic `A2` (`impact` + FTS5) is an immediate free win on `flash`:** `15/15` (`100%`) update target recall inside compact top-12, cutting `flash` wall-clock time `-28.5%` (`3,459s → 2,472s`) with zero ML overhead.
  3. **Why `B2` did not clear the pre-registered bar over `A2`:** On `flash`, all 3 arms hit the `32/35` ceiling (`11/11` RH, `19/20` mints; `B2` only edged `Existing Fam 12→13/13` and `-3.5%` wall over `A2`). On `flash_lite`, `B2` gained `+3.33` updates (`9.67→13.00/15`) and `+4` net majority (`p=0.289`) + `13/13` families, but surfacing Top-6 `LOW_MATCH (P<0.40)` neighbors tempted `flash_lite` into `-2.00` mint regressions (fixable by thresholding S1 hints to `P >= 0.40`, reserved for a future v2 hold-out).


### `DM-029` — `2026-12-02 05:36 CET` — Cold Audit Synthesis (`Grok Bot` + `Riemann`) & Crucial Standalone Cosine Check (`33/35` vs `32/35`)
- **Status:** Executed — **v1 Hold-Out Permanently Demoted to `DEV`; Zero Integration Claim; Crucial Product & Research Pivot Identified**
- **Archived Round 3 Cold Audits:**
  - Grok Bot (`reviews/runs/round3/grok.md`, copied from `reviews/grok_bot_mail_box/outbox/2026-12-02_0516_gate5_stage2_full_audit_request__review.md`): **`FAIL` as a clean pre-registered evaluation** (verdict `(a)` "no `B2 > A2` claim" confirmed even more strongly).
  - Riemann (`reviews/runs/round3/riemann.md`): **`PASS` on methodology & honest `NOT_SHOWN` verdict, with 3 forensic caveats**.
  - *(Opus & DeepSeek `reviews/runs/round3/{opus,deepseek}.md` pending delivery.)*
- **Four Crucial Forensic Findings Accepted & Recorded Transparently:**
  1. **Standalone `bge-large` Cosine-Only (`>= 0.805`, fixed from `val_live`) Beat `DeBERTa-v3-large` on v1 (`33/35` vs `32/35`!):**
     - Prompted by Grok's #5 check, running the exact same standalone comparison with `bge-large` cosine (`>= 0.805`) on the `35` v1 items yielded **`33/35` (`14/15` updates, `19/20` mints; `22/24` AR)** vs `DeBERTa-v3-large` `v4.1` **`32/35` (`14/15` updates, `18/20` mints; `21/24` AR)**!
     - **Why:** `DeBERTa-v3-large` genuinely crushes cosine inside the hard high-cosine ambiguity band (`val_live` `164` pairs: `F1 0.7045` vs `0.5000`, `PR-AUC 0.7863` vs `0.4431`), **but** most real end-to-end curation items in v1 fell outside that narrow ambiguity band (`14/15` updates had `cos >= 0.805`; `19/20` mints had `cos < 0.805`).
  2. **Forensic Confound in `run007` (`B2`'s `+4` Majority Edge Was `INV-VGNZKV` + `difflib`, NOT Neural Recall):**
     - Grok & Riemann independently verified that **4 of `B2`'s 6 wins** over `A2` on `flash_lite` were consecutive updates to a single invariant (`INV-VGNZKV`) that `run004` DEV had already evaluated (`inv_id`-level RH DEV check was missing), AND **5 of 6 wins** occurred where `A2` ALREADY found the exact right `INV-ID` `3/3` times and `flash_lite` only flipped `SKIP_DUPLICATE → UPDATE_EXISTING` because `B2` printed deterministic Python **`difflib` word-diff spans**! On clean AR alone, `B2 - A2 = +0` on BOTH `flash_lite` (`18` vs `18`) and `flash` (`21` vs `21`).
  3. **Process Hygiene Violations Recorded Honestly (Grok #1 & #2):**
     - `T5_combo` (`T2+T3+T4a`) and `argmax(val_hist)` (`vhbest`, seed `137`) were **exploratory deviations** after seeing Stage 1 `val_live` ablations; under the strict pre-registered single-seed `val_hist`-median rule, `T5_combo` seed `42` scored `0.6506 [0.5000, 0.7857]` (failing to strictly exceed `0.5000`), whereas the pre-registered **3-seed ensembles** (`T2` `0.6905 [0.5439, 0.8219]`, `T3` `0.6988 [0.5455, 0.8315]`, `T4a` `0.6897 [0.5429, 0.7895]`) and `T2` `val_hist`-median (`0.6824 [0.5417, 0.8085]`) passed cleanly. Also `protocols/pre_registration_gate5.md` was edited at `03:43` (to update v2.1 hold-out SHAs after Grok B1) without moving it under git version control.
     - `run007` had a failed first attempt (`telemetry.FAILED.json`, `227/315` HTTP `429`s), and resuming reused `95` completed calls (`34` suite rows with `wall_sec=0`, `retry_count=0`). `tokens.*` and `tool_calls` were `null` on `google_antigravity_workflow`, so `A2`'s `-28.5%` wall-clock drop on `flash` remains an **unverified hypothesis** (contradicted on `flash_lite` `-0.3%`).
  4. **Clear Path Forward for Next Cycle (Unanimous Grok + Riemann Direction):**
     - **Demote all `35` v1 blind items permanently to `DEV`**; put `experiments/decision-model/` under **git** before freezing v2.
     - **Zero-ML immediate upgrade:** Build **`A2 + difflib` + `bge-large` cosine baseline** (no DeBERTa required for easy `cos < 0.72` / `cos > 0.90` items!).
     - **Only deploy `DeBERTa-v3-large` (`v4.1` 3-seed ensemble or `T2` `val_hist`-median) inside the narrow borderline cosine band (`0.72 <= cos <= 0.90`) OR as a calibrated routing gate** — tested on a **fresh v2 blind hold-out** (post-`d1c038ea4` AR leaves, `<= 1` update per `inv_id`, `inv_id`-level DEV exclusion on BOTH AR & RH, plus cross-file/unanchored updates, with real per-call token & retry logging!).


### `DM-030` — `2026-12-02 05:40 CET` — DeepSeek Round 3 Cold Audit Archived (`reviews/runs/round3/deepseek.md`)
- **Status:** Archived (`SHA-256: fd61cadb…`, 94 lines; Gate 1 `PASS`, Gate 4/5 `CHANGES_REQUESTED`)
- **Convergence with Grok & Riemann:** Confirms Stage 2 (`run007`/`run008`) must be labeled **exploratory** (pre-reg `03:43` post-dates Stage 1 `03:32`, `T5_combo` & `vhbest` argmax not in pre-reg), confirms `run007`'s `+4` majority edge is `INV-VGNZKV` duplicate-driven (`AR = +0`, `RH-ZERO dedup = +0`, `B2` mints `-2` trips guardrail, `B2` also dropped `ungrouped_strict` `9.00 → 5.67/18`), and recommends **Path 3** (fresh harder unanchored/cross-file v2 hold-out) next.
- **Additional Hardening Items Adopted for v2:**
  - `telemetry.py`: fail closed on `ItemRecord.missing > 0`, forbid `wall_sec == 0` unless explicitly tagged cached/resumed with `retry_count`, require real tokens or `tokens_unavailable_reason`.
  - Rename `unseen_target_only` (`23`) to `targets_not_in_train` (strict unseen excluding `pre_cutoff_target_in_val` = `22`), bind `v41_cpu_onnx_benchmark.json` with thread count / host CPU / model SHA, and test high-confidence **`P >= 0.70` update-only** advisory (not `0.40`) if pursuing Path 1.


### `DM-031` — `2026-12-02 06:42 CET` — Promoted to Standalone Repository `agents-remember-system1` (Git Initialized & Pushed)
- **Status:** Executed (`~/projects/agents-remember-system1`, remote `https://github.com/Foxfire1st/agents-remember-system1`)
- **Action:** Moved project wholesale out of `ar-coordination/experiments/decision-model/` to `~/projects/agents-remember-system1` alongside `ar-coordination/` and `agents-remember/`. Updated active script/config path references (`17` files) while keeping immutable `runs/`, `reviews/`, `datasets/holdouts/*.json`, and `archive/` untouched. Re-verified `.venv-rocm` and `src/eval/verify_scorer_determinism.py` pass at the new path.
- **Version Control:** Initialized standalone Git repository (`main`), added `.gitignore` exclusions for `.venv-rocm/`, `models/`, `models_export/`, `cache/`, `**/snapshots/`, `*.npz`, `*.tar`, and `reviews/grok_bot_mail_box/`, and pushed initial import to `https://github.com/Foxfire1st/agents-remember-system1` (closing Grok's Round 3 git-versioning requirement before any v2 pre-registration or hold-out freeze).
- **Archive Note:** DeepSeek updated `reviews/runs/round3/deepseek.md` with two minor wording clarifications (`SHA-256: db7e1af3…`, 94 lines; verdict and evidence unchanged from `DM-030`).


### `DM-032` — `2026-12-02 08:18 CET` — Repaired Eval Runner (`telemetry.py` v3 + `agy stream-json`) & Isolated `run009` (`S1` vs `Base S2` vs `Pure S1 + S2`, Zero `A2` Knowledge Tool)
- **Status:** Executed & Fail-Closed Verified (`runs/20261202_run009_s1_isolated_telemetry_hydrogen/REPORT.md`)
- **Runner & Telemetry Upgrade (`src/eval/{telemetry,run_agy_isolated_eval,verify_scorer_determinism}.py`):**
  - Replaced opaque `run_workflow` `agent()` calls with direct `agy --output-format stream-json --mode plan --sandbox --json-schema` subprocess execution capturing exact per-call `wall_sec`, `tool_calls` + `tool_breakdown`, `num_turns`, `input_tokens` (uncached), `output_tokens`, `thinking_tokens`, `cache_read_tokens`, `total_tokens`, and `conversation_id`.
  - Hardened `telemetry.py` (`v3`) to fail closed on null `tool_calls`, null/zero `tokens`, non-positive `wall_sec` (unless `cached_resume=True`), or any `ItemRecord.missing == True`. Verified in `verify_scorer_determinism.py` (`[TELEMETRY V3 FAIL-CLOSED OK]`).
  - Standardized `REPORT.md` to ALWAYS publish both the Combined Accuracy Scoreboard and Full Resource Accounting table + S1 Confidence-Band & Counterfactual Fast-Path Routing analysis.
- **Isolated `run009` Results (`Gemini 4 Hydrogen (Medium)`, `35` DEV v1 items × `n=3` repeats = `210` calls, `0` failures, `0` retries, `0` missing; ZERO `A2` `knowledge_read` dump):**
  - **`S1_only` (zero-LLM):** `32/35` Strict AT (`14/15` upd, `18/20` mints, `12/13` Existing Fam, `5/18` Ungrouped) | `9.5s` preflight | `0` tools | `0` tokens.
  - **`A1_base_s2` (Base S2):** `32.33/35` `[33, 32, 32]` (`13.33/15` upd, `19.00/20` mints, `13.00/13` Existing Fam, `8.33/18` Ungrouped, `1` halluc) | **`1,206.2s` wall** | **`415.0` tools** (`215` cmd, `200` read) | **`1,536,741` uncached In+Out** | **`6,535,405` cache_read** | **`8,072,146` total tokens**.
  - **`B1_s1_plus_s2` (Pure S1 + S2, NO `A2`):** `32.33/35` `[33, 32, 32]` (`13.33/15` upd, `19.00/20` mints, `13.00/13` Existing Fam, `8.67/18` Ungrouped, `0` halluc) | **`1,028.5s` wall (`-14.7%`)** | **`331.7` tools (`-20.1%`)** | **`1,430,719` uncached In+Out (`-6.9%`)** | **`4,675,310` cache_read (`-28.5%`)** | **`6,106,029` total tokens (`-24.4%`)**.
  - **Counterfactual S1 Fast-Path Routing (measured per-item telemetry, skipping S2 on confident S1 bands):**
    - `FastPath_ActionOnly` (`S2` only if `P >= 0.20`, `22/35` calls): `33.33/35` Strict AT, `13.00/13` Fam, `-48.9%` wall, `-54.9%` tools, `-42.7%` uncached, `-57.1%` total tokens.
    - `FastPath_Strict` (`S2` only if `0.15 <= P < 0.85`, `14/35` calls): `33.00/35` Strict AT, `13.00/13` Fam, `-56.6%` wall, `-57.2%` tools, `-57.3%` uncached, `-60.2%` total tokens.
    - `FastPath_Moderate` (`S2` only if `0.25 <= P < 0.80`, `6/35` calls): `33.00/35` Strict AT, `13.00/13` Fam, `-81.1%` wall, `-80.1%` tools, `-80.8%` uncached, `-81.7%` total tokens.
  - **Key Diagnostic Catch:** `ar-family-router-v2` still over-joins standalone items when run standalone (`Ungrouped 5/18` at `p_fam >= 0.50` vs `S2` `8.33–8.67/18`), and both `S1` mint FPs (`AR-HO-LRL-BUDGET-4`/`7`) had `cos < 0.67` (caught `3/3` by `S2`).


### `DM-033` — `2026-12-02 08:52 CET` — Opus Round 3 Cold Audit Archived (`reviews/runs/round3/opus.md`) — All 4 Cold Audits Complete
- **Status:** Archived (`reviews/runs/round3/opus.md`, 104 lines; Gate 1 answer-leakage `PASS`, confirmatory status `EXPLORATORY_ONLY`, `NOT_SHOWN` verdict confirmed robust)
- **Key Findings & Adopted Process Fixes:**
  - Confirms zero answer leakage, exact re-score reproducibility on `run007`/`run008`, and clean `c0fa4af5` family-router retrain.
  - Flags same exploratory deviations as Grok/DeepSeek (`T5_combo` & seed `137` `argmax(val_hist)` not in pre-reg; pre-reg edited at `03:43` post-Stage 1; `B2` dropped `40` `A2` statements on `19/35` items so `B2-A2` confounded layout + S1; unreported `run007` ungrouped regression `9.00 → 5.67`; `A2 -28.5%` wall unverified without tokens).
  - Additional checker hardening queued before v2 freeze: make `check_leakage_ancestry.py` fail closed on omitted `--components`, omitted DEV registry, git rc=128, or `--allow-skip-cos`; add RH cutoff-memory check; add `run005`–`run009` (all 35 v1 items) to `protocols/registry/dev_inspected_registry.json`; log prompt-template SHA in every `MANIFEST.json`.
  - Recommends two high-leverage next steps: (1) zero-LLM measurement of historical `impact(files)` miss rate (exact accuracy ceiling for Curator S1), and (2) whole-memory **Consolidator batch** duplicate/subsumption/family proposals (where `impact` cannot help and S1's ~0.69 F1 on two-record pairs directly targets duplicate & family quality).


### `DM-034` — `2026-12-02 09:37 CET` — Local Home Path Scrub, Pre-Commit Guard & Standing Rule (`AGENTS.md` §2.7)
- **Status:** Executed (`0` local home paths remaining across all tracked files)
- **Changes:**
  - Replaced hardcoded local home paths across `9` active `src/` scripts with `Path.home()` / `Path(__file__).resolve()` and added `.expanduser()` + repo-relative path storage in `src/eval/{check_leakage_ancestry,prepare_stage2_pack,run_agy_isolated_eval}.py` so new runs never emit local user paths.
  - Added gitignored local scrub helper (`tools/local_scrub_paths.py`) and installed `.git/hooks/pre-commit` to block any future commit containing `/home/<user>/` or `/Users/<user>/`.
  - Scrubbed `124` historical tracked files (`~/...`) with zero semantic or label edits. The 3 burned v1 hold-out `.sha256` sidecars were refreshed solely for their `repo_path` / `verified_against_dataset` path scrub (`AR-BLIND-POST-EFC680322`: `f1e63a3a… -> 74e886b0…`; `RH-BLIND-POST-R18`: `b7017ddc… -> a3889523…`; `RH-ZERO-SHOT-PRE-R18-UNSEEN`: `4e77c5aa… -> d028c6f5…`).
  - Documented as Standing Rule #7 in `AGENTS.md`.


### `DM-035` — `2026-12-02 10:17 CET` — Plan 001 Phase 1 Zero-LLM Audits Complete, System-1 SOTA Research Added (`research/`) & `reviews/` Layout Cleaned
- **Status:** Executed & Independently Verified (`0` local paths, both memory repos clean, both Phase 1 scripts deterministically reproduced)
- **Phase 1.1 (`src/eval/measure_impact_ceiling.py`, `reports/phase1/impact_recall_ceiling.{json,md}`):**
  - Across `505` cross-commit historical target events (`444` AR pre-cutoff, `38` AR post-cutoff, `23` RH), full uncapped `A2` (`impact` + FTS5 top-8) reaches **`100.00%`** recall (`0/505` misses), while uncapped `impact(leaf_files)` misses `2.77%` (`14/505`, up to `10.53%` AR post-cutoff) and dumps a median of **`114` candidates/leaf** (`p90 = 316`, `max = 437`; naive top-12 truncation misses **`65.54%`**). Confirms System 1's real product leverage is **(1) collapsing bloated leaf candidate lists + `NO_OP` gating** and **(2) whole-memory background Consolidation** (catching cross-file duplicate debt invisible to per-leaf history).
- **Phase 1.2 (`src/eval/measure_curator_turn_share.py`, `reports/phase1/curator_turn_share.{json,md}`):**
  - Profiled `186` production Curator launches (`94` exact active→handover joins: median **`102.2 min`**, AR `141.7m`, RH `28.7m`, single-pass `60.3m`), `359` leaf histories (`41,620` rows: `12.8%–15.4%` strict collision+family share; `25.9%` of recent commits touch `0` invariants), and `2` surviving per-worktree MCP logs (`MQC`/`KIC`/writes `24.4%–39.4%` wall vs `knowledge_read` `0.0%–1.2%`). Native LLM traces are unobservable in production logs and explicitly flagged.
  - Empirically bounded E2E wall savings (`10% / 20% / 35%` decision share): hint-only `B1 vs A1` = **`-1.5% / -2.9% / -5.1%`**; `FastPath_Strict` cold-start UB = **`-5.7% / -11.3% / -19.8%`**; `FastPath_Moderate` UB = **`-8.1% / -16.2% / -28.4%`**.
- **System-1 SOTA Research (`research/{README,01-system1-models-and-architectures,02-training-calibration-and-tooling}.md`):**
  - Surveyed 2025–2026 models (`ModernBERT`/`Ettin`, `gte-multilingual-reranker-base`, `Qwen3-Reranker` GGUF, `GTE-ModernColBERT-v1` / `PyLate`, `Qwen3-Embedding` MRL), small-data distillation/hard-negative/counterfactual methods, Platt/Beta + **Split Conformal Risk Control (CRC)** + OOD gating (`cos < 0.68` + 3-seed/symmetry/Mahalanobis), and hybrid CPU Consolidator sweep funnels.
- **Reviews Hygiene:** Moved `reviews/feedback/readme_v1/` → `reviews/documentation/round1/` and renamed `reviews/feedback/` → `reviews/code/`; updated `AGENTS.md` and `README.md`.


### `DM-036` — `2026-12-02 10:54 CET` — Plan 001 v2 Phase 2 Guardrails Locked & Track A Whole-Memory Consolidator Proven on Live Memory
- **Status:** Executed & Independently Verified (`verify_scorer_determinism.py` 100% PASS, `0` local home paths, both memory repos clean read-only)
- **Phase 2 Guardrails (`protocols/registry/dev_inspected_registry.json` v3, `src/eval/{check_leakage_ancestry,verify_scorer_determinism}.py`):**
  - Permanently locked all `35/35` reused v1 items (`24` AR + `4` RH + `7` RH from `run005`–`run009`) in `dev_inspected_registry.json` `v3` (`68` AR + `32` RH items total, including `inv_id`-level exclusion on both AR and RH).
  - Hardened `check_leakage_ancestry.py` to fail closed on omitted `--components`, omitted `--dev-registry`, `--no-cos --allow-skip-cos`, bad repo / git `rc != 0`, RH `inv_id` DEV overlap, and RH cutoff-memory near-copy; added automated regression tests in `verify_scorer_determinism.py` verifying all 3 burned v1 hold-outs are now rejected.
- **Track A Whole-Memory Consolidator (`src/consolidator/scan_whole_memory.py`, `reports/consolidator/{ar,rh}_memory_consolidator_sweep.{json,md}`, `reports/consolidator/precision_audit.{json,md}`):**
  - Zero-LLM 4-stage sweep across live `ar-agents-remember @ d1c038ea4` (`1,547` live invs, `119` fams; `221s` GPU / `30.5 min` projected CPU ONNX FP32 vs `404.6 hr` brute force, `797×` reduction) and `ar-rh-proof-skeleton @ 23d47f0` (`31` live invs, `4` fams; `6.7s` GPU).
  - **Strict Precision Audit (`phase2a-verifier`):**
    - **AR Same-File Duplicates (`shared_files > 0`, N=10):** **P@5 = `100.0%` (`5/5`)**, **P@10 = `90.0%` (`9/10`)** (`6 TRUE_DUPLICATE` + `3 TRUE_SUBSUMPTION_OR_OVERLAP` + `1` FP).
    - **AR Cross-File Duplicates (`shared_files == 0`, invisible to `impact(files)`, N=15):** **P@5 = `80.0%` (`4/5`)** above `p_ens >= 0.9211` (3-way duplicate clique `{INV-MVYAQ0, INV-Y0S1BZ, INV-ZJTNZY}`, clone `INV-1B87DB`↔`INV-E20AY2`, duplicated SLA `INV-6NJ5ZH`↔`INV-E27J2R`), dropping sharply to **`0/10`** below `p_ens ≈ 0.92` (establishing `p_ens >= 0.92` as the clean cross-file operational cutoff).
    - **AR Combined Top-15 (`p_ens`-sorted):** **P@10 = `90.0%` (`9/10`)**, **P@15 = `86.7%` (`13/15`)**.
    - **RH Specificity:** **`0` in-distribution FPs at `p_ens >= 0.50` (`100%` specificity)**; the `1` low-cosine OOD pair (`cos=0.6636`, `delta_sym=0.3703`) was automatically caught and demoted by the OOD guards.
    - **AR Missing-Family Proposals (Top 15 of 122 high-conf `p >= 0.85, margin >= 0.25`):** Strict `TRUE_FAMILY_FIT` **P@5 = `80.0%` (`4/5`)**, **P@10 = `70.0%` (`7/10`)**, **P@15 = `66.7%` (`10/15`)** (`86.7%` incl. `3` borderline; `3` verbatim-clause + `3` zero-shared-file catches; RH rejected `3/3` standalone invariants cleanly).


### `DM-037` — `2026-12-02 11:51 CET` — Plan 001 (v3) Ratified Unanimously (3/3 Architect `AGREE`) & Locked as `Active`
- **Status:** Executed — **`Active`** (`tasks/001-plan-v3-fastpath-and-consolidator.md`, superseding `v2`)
- **Unanimous Architect Sign-Offs (`reviews/drafts/001-plan-v3/`):**
  - **Opus (`13432227`):** `AGREE` (with two-way `inv_id`-cluster disjoint sealing guard added at lock + Track B `>= 25%` go bar flagged for developer confirmation).
  - **Riemann (`98c9ab3e`):** `AGREE` (`research/README.md` link & `alpha_FN` wording polished at lock).
  - **DeepSeek (`6697d147`):** `AGREE` (zero-ML known-debt export marked candidate review queue excluding contradicted `AR-DUP-X01`/`AR-DUP-X06`; sealed audit slice & fresh disjoint calibration split locked as hard pre-Phase-3 gates).
- **Key Consensus Locks:** `cutoff = efc680322` retained; Track A v1 restated honestly as known-debt re-surfacing (`13/13` previously labeled in `dataset_v4.1`, `0/8` unseen); unified `label_rubric_v5.md` + explicit drop/flip list (incl. `9` `V41-XID-*` pairs) required before training; separate Consolidator FDR (proposal-only AR contract) vs Track B reachable finite-sample $\alpha_{\text{FN}}$ (`2`-bucket Platt calibration); uncapped Stage-3 2-stage CPU cascade (`4,595+` eligible pairs vs `~93 min` FP32 baseline); lean backbones (`ModernBERT-large` primary, `Ettin-encoder-400m` fallback, `gte-multilingual-reranker-base` for Family v3, conditional `Qwen3-Reranker-0.6B`); and `B_conformal_s1_gated` vs `A2_diff` stop rule.
