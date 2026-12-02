# System-1 Curation Decision Models — Assessment, Weaknesses & CPU Notes (2026-12-01)

Captured after completing:
- **Stage 1:** Semantic audit (`BAAI/bge-large-en-v1.5`)
- **Experiment B:** `AR-Family-Router-v1` (`BAAI/bge-reranker-base`, 1.8 ms/pair GPU, 0.976 ROC-AUC seen / 0.927 unseen, ECE 0.034)
- **Experiment C v1 & v2:** `AR-Spec-Relation-v2` (`DeBERTa-v3-large-mnli`, ~7 ms/pair GPU fp16, Action Gate 0.979 PR-AUC / 0.932 F1, 5-class Macro-F1 0.479)
- **Live Prototype:** `curator_preflight.py` (~178 ms GPU / ~6.5 s unoptimized PyTorch CPU)

---

## 1. Diagnosed System-1 Weaknesses (To Discuss & Prioritize)

### W1. Fine-grained 4-way disposition ambiguity inside `NEEDS_ACTION`
- **Measured:** Binary Action Gate (`NEEDS_ACTION` vs `COEXISTS`) is very strong (`0.979` PR-AUC, `0.932` F1), whereas fine-grained classes lag: `CLARIFY_DUP` F1 `0.364`, `A_STRONGER` F1 `0.375`, `B_STRONGER` F1 `0.286`, `CONFLICTS_REPLACES` F1 `0.517`.
- **Root cause:**
  1. Real Git-history `effect` labels are noisy/overlapping (`replace` mixes true contradictions with ordinary re-scopings; `clarify` vs `strengthen`/`weaken` blurs on edge-case edits).
  2. Small directional sample count (`63` `strengthen`, `59` `weaken` real transitions).
- **Options:** (a) Treat System 1 primarily as a high-precision **Action Gate + Family Router** and let System 2 (LLM) decide the exact disposition on the 1–2 surfaced hits, OR (b) clean/re-label the 454 transitions + add targeted directional/contradiction training data so System 1 itself gets sharper on all 5 classes.

### W2. Pure text-only — blind to AR's free structural signals
- **Measured:** Models currently read only statement text (`statement A` vs `statement B`, or `statement` vs `family title + guarantee`), ignoring:
  - **Anchored file/symbol overlap** (real twins like `INV-DZB7MC` ↔ `INV-ZCRMS7` share 6/6 files; unrelated false hits share 0 files).
  - **Family routes & existing member files** (caused terse statements like `INV-NVWE26` to miss `FAM-V8AH28` when `applicability`/`conditions` were omitted).
  - **Full invariant metadata** (`applicability`, `conditions`, `exclusions`).
- **Fix:** Feed structured context (`Files: ... | Applicability: ...`) or fuse a tiny tabular feature combiner (cosine + file Jaccard + cross-encoder logit).

### W3. Stage-1 Retrieval Ceiling (`bge-large` misses ~6–13% before Stage 2 runs)
- **Measured:** `bge-large` Top-10 family recall was `87.4%` (`val_seen`) and `93.6%` (`val_unseen`); terse 13-word drafts can fall outside Top-15.
- **Fix:** **Hybrid Stage-1 retrieval** = `bge-large` semantic top-K ∪ `FTS5/BM25` lexical top-K ∪ **same-file/same-symbol neighbors** from the leaf's touched files.

### W4. Remaining `COEXISTS` boundary false positives (different actor / exception branch)
- **Measured:** `v2` conquered parallel config keys (`0.98`) and legacy-vs-new (`0.97`), but still tripped on:
  - **Different actor on same mechanism:** `INV-25E23P` (*Manager* follows `task-publication.md`) vs `INV-A6TJRJ` (*Architect* follows `task-publication.md`) → flagged `CONFLICTS_REPLACES 0.96`.
  - **Exception/fallback branch vs default branch:** `INV-QJANTP` (protocol mismatch → reload) vs `INV-QV56TX` (normal reconnect → no reload) → flagged `CONFLICTS_REPLACES 0.70`.
- **Fix:** Add targeted contrastive pairs for *different actor/role*, *exception vs default branch*, and *different lifecycle phase* on the same mechanism.

### W5. Multi-class calibration drift on `v2` (`ECE = 0.217`)
- **Measured:** `AR-Family-Router-v1` is razor-calibrated (`ECE 0.034`), while `AR-Spec-Relation-v2` drifted from `ECE 0.094` (epoch 1) to `0.217` (epoch 4) — overconfident softmax outputs.
- **Fix:** Post-hoc **temperature scaling** (`logits / T` fitted on a small held-out calibration split) — 10 lines of code, zero accuracy loss, restores calibrated probabilities.

### W6. Index cache granularity (operational)
- **Measured:** `preflight_index_cache.npz` re-embeds all 1,518 invariants (~33 s GPU) whenever `git HEAD` changes.
- **Fix:** Key embeddings by **Git blob SHA** (matching AR's content-addressed parse cache) so incremental updates after a leaf embed only the ~3–10 changed blobs (~25 ms).

---

## 2. CPU Deployment Optimization Notes (Saved for Later)

Measured baseline (`curator_preflight.py --demo --device cpu`, unoptimized PyTorch `fp32`, 20-core CPU):
- **Boot (cached index):** `6.9 s`
- **Per preflight query:** `~6.5 s` (`embed 0.29 s` + `family(15) 2.9 s` + `spec(8) 3.3 s`)

Planned optimizations to bring CPU preflight to **~0.5–1.0 s with zero PyTorch dependency**:
1. **Cosine pre-filter before Stage 2b:** Skip `DeBERTa` for neighbors with `cosine < 0.74` (typically 0–3 pairs instead of 8 → cuts Stage 2b CPU time by ~3× immediately, down to ~3–4 s total).
2. **ONNX Runtime + dynamic INT8 quantization (`onnxruntime` + `tokenizers`):**
   - ~3–4× CPU speedup via AVX2/AVX-512 INT8 matmuls.
   - ~4× smaller model footprint on disk (`AR-Family-Router-v1`: ~450 MB → ~110 MB; `AR-Spec-Relation-v2`: ~1.7 GB → ~430 MB).
   - Eliminates the ~4 GB PyTorch runtime dependency completely for end users.
3. **Knowledge distillation to smaller backbone (`DeBERTa-v3-small` / `base`, 44M–184M params):**
   - Distill `AR-Spec-Relation-v2` (435M) soft logits into a 44M–184M student → another ~3× CPU speedup → **~500–800 ms total CPU latency**.
4. **Blob-SHA embedding cache + optional small bi-encoder (`bge-small-en-v1.5`):** Keeps cold index build fast even on CPU.
