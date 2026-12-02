# agents-remember-system1

**Local "System 1" screening models and fail-closed evaluation harness for [`agents-remember`](https://github.com/Foxfire1st/agents-remember).**

> **Status: Active research workbench.** Nothing here runs inside `agents-remember` yet.
> So far, the local pair classifier outperforms cosine similarity on hard pairs (with overlapping confidence intervals at n = 164), while inside the live Curator loop no accuracy benefit over file-scoped lookup has been shown.
> Next: reconcile the v5 label rubric, seal a blind double-graded Consolidator audit slice, run the uncapped 2-stage CPU Consolidator cascade (`ModernBERT-large`), and test warm batched fast-path gating against `A2_diff` ([Plan 001 v3](tasks/001-plan-v3-fastpath-and-consolidator.md)).

---

## Why This Exists

In plain terms, `agents-remember` maintains a persistent knowledge base alongside a codebase:
- An **invariant** is a durable engineering rule or guarantee (for example, *"telemetry writes fail closed on null tokens"*).
- A **family** is a named group of closely related invariants.
- A **Curator (System 2)** is an LLM agent that updates this memory after code changes: deciding whether a candidate rule is already covered, revises an existing rule, or should be added as new, and whether it belongs in a family.
- **System 1** is a fast local classifier that runs before (or alongside) the LLM at zero API token cost.

Today, the Curator already uses deterministic file-scoped lookup (`knowledge_read` impact on touched files plus full-text search), which works well when an updated rule lives on the same files. Two product gaps remain:
1. **Cross-file duplicates and missed updates:** File-scoped lookup cannot easily catch a near-duplicate written against different files or rephrased without shared keywords.
2. **Family grouping and screening cost:** Family grouping is inconsistent, and asking a full LLM Curator to search and verify large batches of candidate or unchanged rules burns significant wall time and tokens.

This repository tests whether local neural models (`BAAI/bge-large-en-v1.5` retrieval, a `DeBERTa-v3-large` pair classifier, and a `BAAI/bge-reranker-base` family router) can close those gaps honestly and measurably.

---

## Proposed Architecture (Plan 001 — Not Yet Integrated)

```mermaid
flowchart LR
    C["Candidate Rule(s) or<br/>Full Memory Sweep"] --> S1["System 1 (Local, $0 tokens)<br/>Spec-Relation + Family Router"]
    S1 -->|"Clear no-op / confident new rule<br/>(skip collision search)"| FP["Fast Path<br/>S2 writes record directly<br/>or skips unchanged item"]
    S1 -->|"Uncertain collision or<br/>ambiguous family join"| S2["System 2 (LLM Curator)<br/>Full reasoning & verification"]
    S1 -->|"Whole-memory batch<br/>(cross-file scan)"| CON["Consolidator Proposals<br/>Cross-file duplicates &<br/>missing family groupings"]
```

*Caption: Proposed design under [Plan 001 v3](tasks/001-plan-v3-fastpath-and-consolidator.md). Not yet running inside `agents-remember`.*

### The Two Local Models
1. **Spec-Relation Classifier (`DeBERTa-v3-large`, ~838 MB FP16 / ~1.67 GB FP32):** Scores `(candidate, existing_invariant)` pairs on `P(same_guarantee)` — separating *"same core rule being revised"* from *"related but distinct coexisting rule."*
2. **Family Router (`BAAI/bge-reranker-base` + structural features, ~547 MB FP16 / ~1.08 GB FP32):** Ranks candidate live families (`P(join)`) using semantic similarity and file-anchor overlap. Candidate retrieval uses `BAAI/bge-large-en-v1.5` embeddings.

Measured local speed: roughly **0.27 s/item on GPU** (9.5 s total for 35 items in `run009`), and **~203 ms/pair on CPU** (ONNX FP32, so ~1–2 s per item across multiple candidates).

### Concrete Example: Why Cosine Similarity Isn't Enough
```text
Draft rule:  "Telemetry validation must reject null token counts and write a .FAILED.json sidecar."
Candidate A: "Telemetry validation fails closed on malformed SHAs and writes a .FAILED.json sidecar."
             -> cosine 0.88 | System-1 P(same) = 0.94 -> UPDATE existing rule
Candidate B: "Run reports are generated directly from results.json without hand-editing."
             -> cosine 0.81 | System-1 P(same) = 0.08 -> DISTINCT coexisting rule (mint new)
```
Plain embedding similarity struggles in the 0.75–0.90 band where two rules share the same file and vocabulary but govern different guarantees.

### Guiding Principle: Asymmetric Risk
> **Calling System 2 slightly more often is cheap and correctable. Missing a real collision or silently making a bad edit is data loss.**

System 1 is **advisory today**. If adopted, a fast path would let System 1 skip System 2's collision *search* on confident unchanged or clearly novel items, while **System 2 still authors every memory write**. Gating thresholds are biased toward high recall and zero data loss rather than aggressive skipping.

---

## Where We Are Today (Honest Results)

We treat this repository like a lab notebook: every win, failed run, and regression is recorded in [`DECISION_LOG.md`](DECISION_LOG.md) and cold-audited by **four independent AI reviewers** (three peer Architect agents — Opus, DeepSeek, and Riemann — plus Grok, archived verbatim under [`reviews/`](reviews/)).

### 1. Offline Pair Classification (`dataset_v4.1`)
`dataset_v4.1` contains **973 labelled pairs** (745 LLM-adjudicated: 509 train, 72/101 `val_hist`, 164/164 `val_live`, including all 438 negatives; 228 historical revisions remain unaudited). Human spot-checking so far covers **14 of 100** stratified pairs judged blind (14/14 agreement; lower 95% Wilson bound ~77%) plus **17/17** panel-dissent pairs (15 agreed with the panel majority, 2 rejected as ambiguous).

On the 164 hard high-cosine `val_live` pairs (unbiased cluster-bootstrap estimates from [`v41_stage1_unbiased_ci.json`](reports/training/v41_stage1_unbiased_ci.json) and [`v41_t5_combo.json`](reports/training/v41_t5_combo.json)), `DeBERTa-v3-large` outperforms cosine similarity, though confidence intervals still overlap at n = 164:

| Model (`val_live`, 164 hard pairs, thr = 0.50) | F1 [95% CI] | PR-AUC | Accuracy |
| --- | :---: | :---: | :---: |
| `bge-large` cosine baseline (thr = 0.805) | 0.500 [0.293, 0.677] | 0.443 | 76.8% |
| Same-ID-capped (≤50%) 3-seed ensemble (`T3`) | 0.699 [0.546, 0.832] | 0.774 | 84.8% |
| Audited-only 3-seed ensemble (`T2`) | 0.691 [0.544, 0.822] | 0.786 | 84.2% |
| Exploratory combined 3-seed ensemble (`T5_combo`) | 0.695 [0.564, 0.800] | 0.775 | 82.3% |

*Methodological caveats:* `protocols/pre_registration_gate5.md` was edited after Stage 1 results to update hold-out SHA digests and was not yet under Git control, so this is not a clean confirmatory test. In addition, the Stage 2 runs (`run005`–`run009`) used a single exploratory checkpoint (`T5_combo` seed 137, chosen outside the pre-registered rule — see [`reviews/runs/round3/opus.md`](reviews/runs/round3/opus.md) and [`grok.md`](reviews/runs/round3/grok.md)).

*CPU quantization catch:* Uncalibrated dynamic INT8 ONNX quantization collapsed single-seed single-order `val_live` F1 from 0.721 to 0.255 (`mean_abs_prob_diff` 0.2081) due to disentangled-attention activation outliers and is **not used**. ONNX FP32 preserves exact **logit parity** (0.000005 max diff vs PyTorch) at **~203 ms/pair on CPU** (8 threads in `src/export/export_v41_onnx_int8.py`; see [`v41_cpu_onnx_benchmark.json`](reports/benchmarks/v41_cpu_onnx_benchmark.json)).

### 2. What Didn't Work: Pasting Hints Onto an LLM That Still Runs on 100% of Items
In our first end-to-end hold-out runs (`run005`–`run008`), we tested attaching System-1 hints alongside a deterministic `knowledge_read` (`impact` + FTS5) dump while still invoking the LLM on **all 35 items**:
- **Verdict: `NOT_SHOWN`** — no product integration claim.
- **Harness bugs caught and preserved:** `run005` (`5/3` missing items, exit code 0) and `run006` (`21/24` missing items) exposed 258–386 KB multi-item prompt truncation; `run007`'s first attempt hit 227/315 HTTP 429 errors (saved in `telemetry.FAILED.json`) and resumed 95 cached calls; and `run005`–`run008` had null token and tool-call fields under the old workflow runner.
- **No accuracy gain over file-scoped lookup:** On the repaired per-item runs, `flash` (`run008`) tied across all three arms at 32/35 (+0 net majority, p = 1.0) because file-scoped `impact` already found 15/15 anchored update targets. On `flash_lite` (`run007`), surfacing low-confidence System-1 neighbors regressed mint precision (-2.0) and ungrouped preservation (9.00 to 5.67/18). Forensic review ([`DM-029`](DECISION_LOG.md#L295-L313)) showed that 4 of 6 apparent `B2` update wins were repeated updates to one invariant (`INV-VGNZKV`), and 5 of 6 occurred where `A2` had already found the right ID and the comparison was confounded by layout changes and `difflib` word-diff spans; on clean AR items, `B2 - A2 = +0`.

### 3. Promising DEV Diagnostic — Isolated Telemetry & Fast-Path Gating (`run009`, Not Yet Tested Blind)
To isolate System 1 cleanly and fix missing resource telemetry, [`run009`](runs/20261202_run009_s1_isolated_telemetry_hydrogen/REPORT.md) replaced the opaque workflow runner with direct CLI JSON-stream capture (`telemetry.py` v3 fail-closed: 0 null tokens, 0 null tool calls, 0 missing items across 210 calls, 3 repeats) and **removed the `knowledge_read` dump** to compare pure System 1 + System 2 against raw Base System 2.

**Read this table with three caveats upfront:**
1. **Reused items (not blind):** `run009` ran on the 35 reused v1 items (now burned from blind status; formal DEV-registry lock is Plan 001 Phase 2, and `run009/MANIFEST.json` still carries the pack script's legacy `BLIND` tag).
2. **Measured vs post-hoc counterfactuals:** `A1_base_s2` and `B1_s1_plus_s2` are measured end-to-end runs. The two `FastPath_*` rows below are **post-hoc DEV counterfactuals** recomputed from those same runs' per-item telemetry (not yet run live).
3. **Replay harness ≠ full Curator turn:** `run009` measures only the per-item collision/family decision step (and intentionally omitted `knowledge_read` `A2` for isolation). In production, a Curator also reads code diffs and writes/anchors records, so end-to-end product savings equal `(collision-decision share of a real turn) × (harness saving)`.

| Setup *(mean/repeat, 35 reused v1 items)* | Strict Action+Target | Existing Fam | Ungrouped | Wall Time *(incl. GPU S1)* | Tool Calls | Uncached In+Out | Total Tokens *(incl. cache)* |
| --- | :---: | :---: | :---: | ---: | ---: | ---: | ---: |
| `S1_only` *(zero-LLM, GPU preflight)* | 32/35 | 12/13 | 5/18 *(over-joins)* | 9.5s *(GPU)* | 0 | 0 | 0 |
| `A1_base_s2` *(Base S2, measured)* | 32.33/35 | 13/13 | 8.33/18 | 1,206.2s | 415.0 | 1.54M | 8.07M |
| `B1_s1_plus_s2` *(Pure S1+S2, measured)* | 32.33/35 | 13/13 | 8.67/18 | 1,028.5s (-14.7%) | 331.7 (-20.1%) | 1.43M (-6.9%) | 6.11M (-24.4%) |
| *Post-hoc DEV counterfactual: Strict (0.15 ≤ P < 0.85, 14/35 to S2)* | 33.00/35 | 13/13 | — | 523.2s (-56.6%) | 177.7 (-57.2%) | 0.66M (-57.3%) | 3.21M (-60.2%) |
| *Post-hoc DEV counterfactual: Moderate (0.25 ≤ P < 0.80, 6/35 to S2)* | 33.00/35 | 13/13 | — | 228.2s (-81.1%) | 82.7 (-80.1%) | 0.30M (-80.8%) | 1.47M (-81.7%) |

*Safety & remaining flaw:* `B1_s1_plus_s2` eliminated `A1`'s 1 hallucinated ID and 1 family-consistency violation (0 vs 1 each). However, standalone `S1_only` over-joined ungrouped rules (5/18 vs System 2's 8.33–8.67/18), which is why `Ungrouped` is omitted on the counterfactual rows until family calibration is fixed.

---

## Active Roadmap

Every strategy and its revisions are tracked as standalone documents under [`tasks/`](tasks/README.md). Our current plan — [**Plan 001 (v3)**](tasks/001-plan-v3-fastpath-and-consolidator.md), ratified unanimously by all three peer Architects ([`reviews/drafts/001-plan-v3/`](reviews/drafts/001-plan-v3/)) — has four steps:

1. **Phases 1, 2 & Track A v1 *(Done)*:** Confirmed full uncapped `A2` hits 100% recall on 505 historical single-leaf updates (while `impact(leaf_files)` dumps a median of 114 candidates/leaf with 65.5% top-12 truncation), bounded real Curator collision/family turn share at 10–35% (`20%` central), locked all 35 reused v1 items in `dev_inspected_registry.json` v3 with a fail-closed leakage checker, and completed the first whole-memory Consolidator sweep (`13/13` known unconsolidated duplicates re-surfaced; `0/8` unseen audited pairs; `67%` Stage-3 cap exposed).
2. **Pre-Phase-3 Gates *(Next)*:** Pin one unified `protocols/label_rubric_v5.md` with an explicit drop/flip list (including the 9 `V41-XID-*` pairs and contradicted `X01`/`X06`), seal a fresh blind double-graded Consolidator audit slice (`CONSOLIDATOR-AUDIT-V2-SEALED.json`, two-way `inv_id`-cluster disjoint from training & calibration), and export the immediate zero-ML live known-debt candidate queue.
3. **Phase 3 — Lean Retraining, Uncapped Cascade & Split Calibration:** Retrain Family Router v3 with standalone negatives (`bge-reranker-base` vs `gte-multilingual-reranker-base`), benchmark `ModernBERT-large` (`Ettin-encoder-400m` fallback) in an uncapped 2-stage CPU cascade (`4,595+` eligible pairs vs `~93 min` FP32 baseline), and separate **Consolidator FDR control** (proposal-only AR contract) from **Track B reachable finite-sample $\alpha_{\text{FN}}$** via 2-bucket (`same_file` vs `cross_file`) Platt calibration.
4. **Track B — Fresh v2 Blind Warm Batched-Transaction Benchmark:** Freeze untouched `efc680322..d1c038ea4` AR leaves (locked at `item_id + statement_sha256 + inv_id`), compare `A1_base_s2` vs `A2_diff` vs `B_conformal_s1_gated` on mixed changed + unchanged haystack items under a pre-registered `B` vs `A2_diff` stop rule.

---

## Maintainer Quickstart

> **Prerequisites (not bundled in this repository):** Reproducing training or live benchmarks requires local checkouts of the two read-only memory repositories, the gitignored model checkpoints under `models/` (tracked by SHA-256 in [`s1_components_gate5.json`](protocols/registry/s1_components_gate5.json)), a Python 3.12 environment (tested on AMD RX 7900 XTX / ROCm 6.4 or x86 CPU ONNX), and the local LLM CLI harness (`agy` or `hermes`). Visitors on a fresh clone can inspect all datasets, frozen hold-outs, scored `results.json`, `telemetry.json`, reports, and cold audits directly.

```bash
# 1. Verify deterministic scoring, McNemar stats, and fail-closed telemetry v3
.venv-rocm/bin/python src/eval/verify_scorer_determinism.py

# 2. Audit a hold-out for training, DEV-registry, git-ancestry, and near-copy leakage
.venv-rocm/bin/python src/eval/check_leakage_ancestry.py \
  --holdout datasets/holdouts/AR-BLIND-POST-EFC680322.json \
  --dataset datasets/dataset_v4.1/all_records.json \
  --dev-registry protocols/registry/dev_inspected_registry.json \
  --components protocols/registry/s1_components_gate5.json

# 3. Run a new isolated Base S2 vs Pure S1+S2 benchmark with full wall/tool/token telemetry
.venv-rocm/bin/python src/eval/run_agy_isolated_eval.py \
  --run-id YYYYMMDD_runNNN_my_eval \
  --model "Gemini 4 Hydrogen (Medium)" \
  --repeats 3 --concurrency 6
```

---

## Repository Map

| Path | What lives here |
| --- | --- |
| [`tasks/`](tasks/) | Versioned strategy plans and roadmap revisions (`001-plan-v1-…`). |
| [`research/`](research/) | Cited 2025–2026 System-1 models, training/calibration, conformal gating, and local serving research. |
| [`src/preflight/`](src/preflight/) | System-1 inference engines (PyTorch GPU/CPU and ONNX Runtime CPU). |
| [`src/training/`](src/training/) | Training scripts (`DeBERTa-v3-large`, `bge-reranker-base` family router) and history miners. |
| [`src/export/`](src/export/) | FP16 / ONNX export scripts and CPU parity + latency benchmarks. |
| [`src/eval/`](src/eval/) | Fail-closed evaluation suite: leakage checker, strict deterministic scorer, `telemetry.py` v3, and CLI runner. |
| [`datasets/`](datasets/) | Versioned datasets (`dataset_v3`, `dataset_v4`, `dataset_v4.1` + browser human spot-check UI) and SHA-256-locked `holdouts/`. |
| [`protocols/`](protocols/) | Evaluation protocols, pre-registration docs, and component/DEV registries (`protocols/registry/`). |
| [`runs/`](runs/) | Immutable timestamped benchmark folders (`run001`–`run009`, including failed or invalidated attempts, which are marked). |
| [`reviews/`](reviews/) | Archived cold audits from peer AI Architects (`Opus`, `DeepSeek`, `Riemann`) and `Grok`. |
| [`reports/`](reports/) | Generated training ablation tables (`reports/training/`) and CPU/ONNX hardware benchmarks (`reports/benchmarks/`). |
| [`DECISION_LOG.md`](DECISION_LOG.md) | Append-only chronological lab log (`DM-001` onward) documenting every pivot and audit result. |
| [`AGENTS.md`](AGENTS.md) | Standing experiment discipline (read-only memory repos, zero hand-edited tables, fail-closed telemetry, DEV/BLIND wall). |

---

## Engineering & Evaluation Discipline

All work in this repository follows [`AGENTS.md`](AGENTS.md):
- Memory repositories are **100% read-only** — every run exports isolated `git archive` snapshots.
- Every run folder under `runs/` is **immutable** once created (including failed attempts), and every `REPORT.md` is generated directly by code from `results.json` and `telemetry.json`.
- **Mandatory resource telemetry (`run009` onward):** `telemetry.py` v3 fails closed unless every LLM call records wall time (including preflight), tool calls, uncached + cached token usage, and zero missing items. Earlier runs (`run005`–`run008`) are preserved immutable with their missing telemetry fields and truncation/429 failures documented openly.
