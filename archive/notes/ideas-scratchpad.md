# GPU / Google Colab Ideas Scratchpad for `agents-remember`

**Created:** 2026-12-01 (Developer + Lead Architect `9bec7b58`)  
**Compute available:** Google AI Ultra — bundled Google Colab (`2,000` compute units/month, T4 / L4 / A100, up to 24h background execution, CLI/VS Code/MCP access).  
**Standing guardrail:** `agents-remember` itself stays **100% CPU and deterministic at runtime** (no GPU or PyTorch dependency for users). Everything here is offline R&D, auditing, evaluation, or optional developer-side acceleration.

---

## 1. Semantic duplicate, family-gap & contradiction audit of live memory *(First experiment — script ready)*

- **Motivation:** Live `ar-agents-remember` currently holds **1,514 live invariants** and **118 live families** — and **755 of the 1,514 live invariants (50%) are ungrouped**.
- **Experiment:** Clone `Foxfire1st/ar-agents-remember` in Colab, embed all live `INV-*` statements/applicability + `FAM-*` guarantees with a strong open embedding model (`BAAI/bge-large-en-v1.5`, ~5–10s on T4/L4/A100), and compute:
  1. **Near-duplicate invariant pairs** (cosine ≥ 0.85, noting whether they share realized files or sit in different families);
  2. **Ungrouped invariants matching existing families** (cosine ≥ 0.78 against family guarantee + member centroid → direct `Consolidator` input);
  3. **Possible mis-grouped family members / outliers** (rules much closer to another family than their assigned family);
  4. **Candidate contradiction / tension pairs** (high topical similarity with opposing polarity/refusal wording);
  5. **Natural ungrouped clusters** (agglomerative clustering of the 755 ungrouped invariants to spot missing families!).
- **Artifacts:**
  - Notebook: `notes/colab/ar_memory_semantic_audit.ipynb`
  - Standalone script: `notes/colab/ar_memory_semantic_audit.py`

## 2. Hybrid retrieval benchmark (`FTS5` vs. `FTS5` + tiny local embeddings / reranker)

- **Motivation:** `knowledge_read(view="search")` uses SQLite FTS5 Porter stemming (fast, deterministic, ~280 ms), which misses conceptual queries whose words don't overlap (e.g., *"seat stuck after crash"* vs. *"orphaned launch receipt"*).
- **Experiment:** Build a real query/relevance benchmark from our actual `ar-tools-*.jsonl` search/investigator logs. Benchmark FTS5 alone vs. lightweight CPU-runnable ONNX embedding + cross-encoder reranker models (`bge-small`, `e5-small`, `nomic-embed`, `jina-reranker-tiny`) on recall@5 / recall@10 / MRR and latency. Only consider an optional semantic layer if measured gain clearly justifies it.

## 3. Running open-weight models on Colab GPU for curation & lightweight roles *(Developer idea)*

- **Motivation:** Curation (`knowledge_write` handoffs, anchor repairs, worklist reconciliation) and future `Routine keeper` checks consume significant frontier-model turns and quota, yet much of the work is structured and repetitive.
- **Experiment:** Serve open coding models (e.g. Qwen3-Coder / DeepSeek / GLM variants via vLLM or SGLang on L4/A100) and benchmark them against real AR curation tasks (replaying closed leaf worklists and `benchmarks/` scenarios) to measure first-try `knowledge_write` pass rate, refusal recovery, and quality vs. Neon/Opus.
- **Stretch (LoRA fine-tuning):** AR's Git history (`knowledge/history/*.json`, `knowledge/invariants/*.json`, `onboarding/**/*.json`) and `ar-tools-*.jsonl` logs already form a clean labeled corpus of valid `knowledge_write` handoffs and dispositions. Fine-tuning a small 7B–14B LoRA specialist specifically for AR curation schemas could make routine curation fast and cheap.

## 4. Decision models for curation work *(Developer idea)*

- **Motivation:** Much of a Curator's turn consists of discrete, repeatable **typed judgments** rather than open-ended prose generation:
  - **Disposition classification** per worklist item (`no_impact` vs. `moved` vs. `extended` vs. `changed` vs. `deleted` vs. `no_invariant`);
  - **Admission / invariant-worthiness triage** (does a code hunk express a durable system invariant, or is it an ordinary implementation detail?);
  - **Family placement & routing** (which existing `FAM-*` does a new/edited invariant belong to, or does it need a new family?);
  - **Dependent-document staleness triage** (did a code edit actually invalidate a doc claim, or is it cosmetic/version-only?).
- **Experiment:** Evaluate small trained classifiers / cross-encoders / System-One decision models (calibrated probabilities + confidence thresholds, escalating low-confidence items to the full LLM Curator) on historical `knowledge/history/*.json` rows as ground truth. Even a high-precision pre-filter that accurately labels obvious `no_impact` / `no_invariant` hunks or suggests top-3 families with confidence scores could cut Curator context size and turn count dramatically while keeping the LLM Curator in charge of final authoring and edge cases.
