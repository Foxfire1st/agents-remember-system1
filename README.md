# agents-remember-system1

Local GPU research, training, and fail-closed evaluation repository for System-1 Curator decision models (binary `SAME_GUARANTEE_TARGET` vs `DISTINCT_COEXISTS` collision detection, structural family routing, and deterministic `A2` / hybrid `B2` baselines) for `agents-remember`.

## Local GPU Environment
- **Venv:** `.venv-rocm` (Python 3.12, `torch==2.9.1+rocm6.4`, `sentence-transformers`, `transformers`, `scikit-learn`, `onnxruntime`, `optimum`)
- **Hardware:** AMD Radeon RX 7900 XTX (`25.71 GB` VRAM, ROCm 6.4)
- **Python:** `/home/firefox/projects/agents-remember-system1/.venv-rocm/bin/python`

## Directory Ownership (`DM-021`)
- [AGENTS.md](AGENTS.md) — Engineering & evaluation rules (chronological cutoffs, strict scoring, immutability, review archive).
- [DECISION_LOG.md](DECISION_LOG.md) — Append-only timestamped experiment decision log (`DM-001` onward).
- `src/preflight/` — Live System-1 advisory preflight scripts (`curator_preflight_v2.py`, `curator_preflight_onnx.py`).
- `src/training/` — Model training & dataset mining scripts (`train_spec_relation_v41.py`, `retrain_family_router_cutoff.py`, `train_family_router_v2.py`, `mine_curation_history.py`).
- `src/export/` — CPU INT8 ONNX export & latency benchmarking (`export_onnx_int8.py`, `benchmark_cpu_onnx.py`).
- `src/eval/` — Fail-closed evaluation infrastructure (`check_leakage_ancestry.py`, `freeze_holdouts.py`, `strict_scorer.py`, `product_baseline.py`, `telemetry.py`, `verify_scorer_determinism.py`, `analyze_stage1_nested_ci.py`, `new_run.py`).
- `protocols/` — Evaluation protocols (`protocol_ar.md`, `protocol_rh.md`), hashed Gate 5 pre-registration (`pre_registration_gate5.md`), and `registry/` (`dev_inspected_registry.json`, `s1_components_gate5.json`).
- `datasets/` — Versioned datasets (`dataset_v3/`, `dataset_v4/`, `dataset_v4.1/` including interactive browser spot-check viewer `review_controls.html` & human export `developer_controls_v41.json`) and immutable SHA-256-locked `holdouts/` (`AR-BLIND-POST-EFC680322.json`, `RH-BLIND-POST-R18.json`, `RH-ZERO-SHOT-PRE-R18-UNSEEN.json`).
- `runs/` — Immutable timestamped System-1/2 benchmark runs (`run001`–`run004` classified DEV; Gate 5 blind runs follow).
- `reviews/` — Archived cold reviews (`runs/`, `feedback/`, `datasets/`, and `grok_bot_mail_box/{inbox,outbox}/`).
- `reports/` — Generated training ablation reports (`reports/training/`) and CPU/ONNX benchmarks (`reports/benchmarks/`).
- `models/` & `models_export/` — Trained checkpoints (including cutoff-clean `ar-family-router-v2-efc680322/` and `ar-spec-relation-v4.1-winner/`) and ONNX exports.
- `archive/` — Superseded Phase A/B/C harnesses, scripts, and historical notes (preserved read-only).
