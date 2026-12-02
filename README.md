# agents-remember-system1

**A fast, local "System 1" screening layer for [`agents-remember`](https://github.com/Foxfire1st/agents-remember) — built to catch duplicate rules, suggest family groupings, and keep expensive LLM Curators focused only on decisions that genuinely need reasoning.**

---

## Why This Exists

`agents-remember` maintains a living memory of architectural guarantees ("invariants") and groups related guarantees into "families" as a codebase evolves. Whenever a coding task finishes, an LLM **System-2 Curator** has to check candidate rules against hundreds or thousands of existing ones to decide:

- **Is this already covered?** (`SKIP_DUPLICATE` / unchanged)
- **Does it revise an existing rule?** (`UPDATE_EXISTING` -> exact `INV-ID`)
- **Is it genuinely new?** (`MINT_NEW`)
- **Does it belong to an existing family, a new family, or stand alone?** (`JOIN_EXISTING` / `PROPOSE_NEW_FAMILY` / `UNGROUPED`)

Asking an LLM to grep and read through 1,400+ memory records on every candidate is slow, token-heavy, and still prone to two real product weaknesses: **minting near-duplicates** across files and **inconsistent family grouping**.

This repository is the research, training, and fail-closed evaluation workbench for **System 1** — lightweight local neural models (`bge-large` embeddings + `DeBERTa-v3-large` cross-encoder + structural family router) that run in milliseconds on local GPU or CPU with **zero API tokens**.

---

## How System 1 and System 2 Work Together

```mermaid
flowchart LR
    C["Candidate Rule(s) or<br/>Full Memory Sweep"] --> S1["System 1 (Local, $0 tokens)<br/>Spec-Relation + Family Router"]
    S1 -->|"Clear no-op / confident mint<br/>(skip collision search)"| FP["Fast Path<br/>S2 writes record directly<br/>or skips unchanged item"]
    S1 -->|"Uncertain collision or<br/>ambiguous family join"| S2["System 2 (LLM Curator)<br/>Full reasoning & verification"]
    S1 -->|"Whole-memory batch<br/>(cross-file scan)"| CON["Consolidator Proposals<br/>Cross-file duplicates &<br/>missing family groupings"]
```

### The Two Local Models
1. **Spec-Relation Classifier (`DeBERTa-v3-large`):** Scores `(candidate, existing_invariant)` pairs on `P(same_guarantee)` — distinguishing *"same core guarantee being updated"* from *"related but distinct coexisting rule"* (a subtle boundary where plain cosine similarity struggles).
2. **Family Router (`bge-large` + structural features):** Ranks live families (`P(join)`) that may cover an invariant based on semantic similarity, file-anchor overlap, and family guarantees.

### Guiding Principle: Asymmetric Risk
> **Calling System 2 slightly more often is cheap and correctable. Missing a real collision or silently making a bad edit is data loss.**

System 1 is **advisory and gating only** — System 2 always authors the final memory write. An overly cautious escalation costs a few extra seconds; failing to escalate a real duplicate silently fragments memory. We still work to sharpen System 1's precision (especially reducing eager family over-grouping), while keeping gating thresholds biased toward **high recall and zero data loss**.

---

## Where We Are Today (Honest Results)

We treat this repo like a lab notebook: every win, dead end, and regression is recorded verbatim in [`DECISION_LOG.md`](DECISION_LOG.md) and cold-audited by four independent reviewers ([`reviews/runs/round3/`](reviews/runs/round3/)).

### 1. Offline Pair Classification (`dataset_v4.1` — `973` audited pairs)
Inside the hard high-cosine ambiguity band (`val_live`, `164` pairs, human spot-checked at `100%` blind agreement on `14/14` stratified pairs and `15/17` dissent majority), `DeBERTa-v3-large` decisively outperforms cosine similarity:

| Model (`val_live`, 164 hard pairs) | F1 `[95% CI]` | PR-AUC | Accuracy |
| --- | :---: | :---: | :---: |
| `bge-large` cosine baseline (`>= 0.805`) | `0.500` `[0.293, 0.677]` | `0.443` | `76.8%` |
| **Pre-registered `T3` 3-seed ensemble** | **`0.699`** `[0.546, 0.832]` | `0.774` | **`84.8%`** |
| Pre-registered `T2` 3-seed ensemble | `0.691` `[0.544, 0.822]` | **`0.786`** | `84.2%` |
| Exploratory `T5_combo` 3-seed ensemble | `0.695` `[0.564, 0.800]` | `0.775` | `82.3%` |

*Note on quantization:* Uncalibrated dynamic `INT8` ONNX quantization collapsed `DeBERTa-v3-large` F1 from `0.72 → 0.25` due to disentangled-attention activation outliers and is **not used**. Full `onnx_fp32` preserves exact `0.000005` probability parity at **`~203 ms/pair` on 8 CPU threads** ([benchmark report](reports/benchmarks/v41_cpu_onnx_benchmark.json)).

### 2. What Didn't Work: Bolting Hints Onto a Full LLM That Already Runs on 100% of Items
In Gate 5 (`run007` on `flash_lite`, `run008` on `flash`), we tested pasting System-1 hints alongside a deterministic `knowledge_read` (`impact(files)` + FTS5) dump while still calling the LLM on **all 35 items**:
- **Verdict:** **`NOT_SHOWN`** — no product integration claim.
- On `flash`, all arms tied at the `32/35` ceiling (`+0` net majority, `p = 1.0`) because file-scoped `impact(files)` already retrieved `15/15` anchored update targets.
- On `flash_lite`, showing low-confidence System-1 neighbors regressed mint precision (`-2.0`) and ungrouped preservation (`9.00 → 5.67/18`), while `4/6` apparent update wins came from repeated copies of one invariant (`INV-VGNZKV`) plus deterministic `difflib` word spans rather than neural recall.
- Earlier `run005`–`run008` also suffered from missing token/tool telemetry under the old workflow runner — fixed permanently in `telemetry.py` v3 and `run009`.

### 3. What *Did* Move the Needle: Isolated Telemetry & Fast-Path Gating (`run009`)
In [`run009`](runs/20261202_run009_s1_isolated_telemetry_hydrogen/REPORT.md), we rebuilt the runner directly on `agy --output-format stream-json` with fail-closed wall time, tool-call, and token accounting (`0` nulls, `0` missing items across `210` calls on `Gemini 4 Hydrogen`, `35` DEV items × `3` repeats) and **removed the `knowledge_read` dump** to isolate System 1 cleanly against raw Base System 2:

| Setup *(mean per repeat, 35 DEV items)* | Strict Action+Target | Existing Fam | Ungrouped | Wall Time *(incl. S1)* | Tool Calls | Uncached `In+Out` | Total Tokens *(incl. cache)* |
| --- | :---: | :---: | :---: | ---: | ---: | ---: | ---: |
| `S1_only` *(zero-LLM)* | `32/35` | `12/13` | `5/18` *(over-joins)* | `9.5s` | `0` | `0` | `0` |
| `A1_base_s2` *(Base System 2)* | `32.33/35` | `13/13` | `8.33/18` | `1,206.2s` | `415.0` | `1.54M` | `8.07M` |
| `B1_s1_plus_s2` *(Pure S1 + S2, all 35)* | `32.33/35` | `13/13` | `8.67/18` | `1,028.5s` **(-14.7%)** | `331.7` **(-20.1%)** | `1.43M` **(-6.9%)** | `6.11M` **(-24.4%)** |
| *Counterfactual Fast-Path (`0.25 ≤ P < 0.80`, 6/35 to S2)* | `33.00/35` | `13/13` | — | `228.2s` **(-81.1%)** | `82.7` **(-80.1%)** | `0.30M` **(-80.8%)** | `1.47M` **(-81.7%)** |

**Two important caveats on `run009`:**
1. **Replay harness ≠ full Curator turn:** `run009` ran 35 cold single-item collision-decision sessions on already-audited DEV items. In real production curation, the Curator also reads code diffs and writes/anchors records — so end-to-end savings equal `(collision-decision share of a real turn) × (harness saving)`, and leaf-batched sessions run ~2× faster per item than cold single-item calls.
2. **Family router over-grouping:** Standalone `S1_only` over-joined standalone items (`5/18` ungrouped vs System 2's `8.67/18`). Fixing standalone family calibration — and routing uncertain family joins to System 2 — is an explicit priority before any fast-path integration.

---

## Active Roadmap

Every strategy and its revisions is tracked as a standalone document under [`tasks/`](tasks/README.md). Our current plan — [**Plan 001 (v1)**](tasks/001-plan-v1-fastpath-and-consolidator.md) — focuses on four steps:

1. **Measure real-world ceilings first *(zero LLM cost)*:** Measure how often deterministic `impact(files)` misses historical update targets across full repo history, and measure what fraction of a real Curator turn is spent on collision/family search vs reading code and writing records.
2. **Tighten eval guardrails:** Register all 35 v1 items permanently as `DEV`, make `check_leakage_ancestry.py` fail closed on every flag, and lock future pre-registrations in Git before training or running.
3. **Fix System 1's two concrete flaws:** Calibrate the family router to stop over-joining standalone rules, and separate unchanged `SKIP_DUPLICATE` / `NO_OP` items from meaningful `UPDATE_EXISTING` changes.
4. **Validate System 1 in its two natural product roles:**
   - **Whole-memory Consolidator batch:** Scan the full memory repository on CPU (`~200 ms/pair`) to propose cross-file duplicates and missing family groupings that file-scoped lookup cannot see.
   - **Batched-transaction fast-path benchmark (fresh v2 blind hold-out):** Evaluate warm batched curation sessions mixing real changes with unchanged "do nothing" haystack items, measuring exact wall time, tool calls, tokens, and accuracy.

---

## Quickstart

### Environment
- **Tested hardware:** AMD Radeon RX 7900 XTX (`24 GB` VRAM, ROCm 6.4) for training & GPU preflight; standard x86 CPU for ONNX FP32 inference (`~203 ms/pair` on 8 threads).
- **Python environment:** `.venv-rocm` (Python 3.12, `torch==2.9.1+rocm6.4`, `transformers`, `sentence-transformers`, `scikit-learn`, `onnxruntime`).
- **Model weights:** Trained checkpoints (`models/`) and ONNX exports (`models_export/`) are gitignored; exact checkpoint SHA-256 digests are recorded in [`protocols/registry/s1_components_gate5.json`](protocols/registry/s1_components_gate5.json) and each run's `MANIFEST.json`.

### Common Commands

```bash
# 1. Verify deterministic scoring, McNemar stats, and fail-closed telemetry v3
.venv-rocm/bin/python src/eval/verify_scorer_determinism.py

# 2. Audit hold-outs for training, DEV-registry, git-ancestry, and near-copy leakage
.venv-rocm/bin/python src/eval/check_leakage_ancestry.py \
  --holdout datasets/holdouts/AR-BLIND-POST-EFC680322.json \
  --dataset datasets/dataset_v4.1/all_records.json \
  --dev-registry protocols/registry/dev_inspected_registry.json \
  --components protocols/registry/s1_components_gate5.json

# 3. Run an isolated Base S2 vs Pure S1+S2 benchmark with full wall/tool/token telemetry
.venv-rocm/bin/python src/eval/run_agy_isolated_eval.py \
  --run-id 20261202_run009_s1_isolated_telemetry_hydrogen \
  --model "Gemini 4 Hydrogen (Medium)" \
  --repeats 3 --concurrency 6
```

---

## Repository Map

| Path | What lives here |
| --- | --- |
| [`tasks/`](tasks/) | Versioned strategy plans and roadmap revisions (`001-plan-v1-…`, etc.). |
| [`src/preflight/`](src/preflight/) | System-1 inference engines (PyTorch GPU/CPU and ONNX Runtime CPU). |
| [`src/training/`](src/training/) | Training scripts (`DeBERTa-v3-large` spec-relation & cutoff-clean family router) and history miners. |
| [`src/export/`](src/export/) | FP16 / ONNX export scripts and CPU parity + latency benchmarks. |
| [`src/eval/`](src/eval/) | Fail-closed evaluation suite: leakage checker, strict deterministic scorer, `telemetry.py` v3, and `agy` CLI runner. |
| [`datasets/`](datasets/) | Versioned datasets (`dataset_v3`, `dataset_v4`, `dataset_v4.1` + browser human spot-check UI) and SHA-256-locked `holdouts/`. |
| [`protocols/`](protocols/) | Evaluation protocols, pre-registration docs, and component/DEV registries (`protocols/registry/`). |
| [`runs/`](runs/) | Immutable timestamped benchmark runs (`run001`–`run009`), each with `MANIFEST.json`, `results.json`, `telemetry.json`, and auto-generated `REPORT.md`. |
| [`reviews/`](reviews/) | Archived independent cold audits from peer Architects (`Opus`, `DeepSeek`, `Riemann`) and `Grok`. |
| [`reports/`](reports/) | Generated training ablation tables (`reports/training/`) and CPU/ONNX hardware benchmarks (`reports/benchmarks/`). |
| [`DECISION_LOG.md`](DECISION_LOG.md) | Append-only chronological lab log (`DM-001` onward) documenting every pivot and audit result. |
| [`AGENTS.md`](AGENTS.md) | Non-negotiable experiment discipline (read-only memory repos, zero hand-edited tables, fail-closed telemetry, DEV/BLIND wall). |
| [`archive/`](archive/) | Preserved early Phase A/B/C exploratory harnesses and notes (never mixed with active runs). |

---

## Engineering & Evaluation Discipline

All experiments in this repository follow [`AGENTS.md`](AGENTS.md):
- Memory repositories (`ar-agents-remember`, `ar-rh-proof-skeleton`) are **100% read-only** — every run exports isolated `git archive` snapshots.
- Every run folder under `runs/` is **immutable** once completed, and every `REPORT.md` is generated directly by code from `results.json` and fail-closed `telemetry.json`.
- **No silent regressions or missing numbers:** every run reports accuracy, family precision, ungrouped preservation, safety violations, wall time (including preflight), tool calls, and uncached + cached token usage side-by-side.
