# AR Small Feature Ticket Draft — `FEA-R06@v1` / `261130-FEA-L6`: Fast `knowledge-validate` / `knowledge-ingest` Reference-Anchor Resolution (~5–6× Speedup)

- **Date:** `2026-12-03`
- **Status:** **`DRAFT — Peer-Reviewed 2/2 AGREE (Riemann 98c9ab3e + Opus 13432227; all nits & R6-1..R6-4 folded) — Ready for Developer Approval`**
- **Target Master:** `261130-FEA` (`261130_small-features`, standalone off `main @ 1e01b7e9a` / `02612cae3`)
- **Knowledge Receipts Checked (`ar-agents-remember @ 02612cae3`):**
  - `knowledge_read(view="impact")` on `language_cache.py`, `language_set.py`, `extents.py`, `reference_anchors.py` → governed by `FAM-CSVQBJ` (`INV-KQ8BKK`, `INV-KJDERT`, `INV-EW1ST5`, `INV-ZYP9YD`), `INV-F1J9BH` (per-call `definition_scope`), `INV-2NCG51`, `INV-033XSD`, `INV-BTF5NF`.

---

## 1. Problem & Live `cProfile` Evidence on `main @ 1e01b7e9a`

During Plan 002 Phase 0 Option 1a write-enabled curation replays (`gemini-4-neon-high`, post-`FEA-R05`), deterministic AR gate commands (`knowledge-validate` and `knowledge-ingest`, which invokes `validate_tree` on every dry-run and `--commit`) averaged **`~40–49s` per invocation**, representing **`~41.6%` of pooled end-to-end Curator wall-time** (and `31.9%–47.0%` on small leaves like `DEP-L21`).

A live read-only `cProfile` of `agents-remember knowledge-validate` on `ar-agents-remember @ 02612cae3` (`44.53s` total, `132.9M` Python calls) revealed that **`33.56s / 44.53s` (`75.4%`)** is spent inside `check_reference_anchors` / `reference_anchors.observations_of` (`33,572` reference anchors) doing four redundant, purely deterministic recomputations:

1. **`14.58s` (`32.7%`) — `memory_quality/style/citations/language_cache.py:73::select_platform_wheel` calls `packaging.tags.sys_tags()` `4,912×` (`6.64M` calls):**
   - `ensure_catalog_language` (`:151-166`) calls `_require_wheel_for_spec` → `select_platform_wheel` on **every call** before hitting `_LOADED_LANGUAGES`, and `select_platform_wheel` re-enumerates `packaging.tags.sys_tags()` from scratch every time even though interpreter/platform tags are process-constant.
2. **`7.30s` (`16.4%`) — `memory_quality/style/citations/language_set.py:160::compiled_tags_query` recompiles the exact same `tags.scm` query `2,440×`:**
   - `compiled_tags_query()` (`:160-161`) and `compiled_tests_query()` (`:163-166`) call `tags_engine.compile_query(self.load_language(), ...)` fresh on every file parse with zero memoization.
3. **`~21.8s` overlap — `memory_quality/reference_anchors.py:326::observations_of` omits `with extents.definition_scope():` (`INV-F1J9BH`):**
   - `extents.definition_scope()` (singular, at `memory_quality/style/citations/extents.py:58-75`, which also enters `grammars.parsing_scope()`) already exists specifically to memoize `_definitions(path, lines)` within one call while preserving `INV-KQ8BKK` `(path, grammar, version, lines)` isolation — yet `observations_of` calls `observe()` `33,572` times outside a `definition_scope()`, re-parsing the same ~450 source files `2,440×`.
4. **`6.00s` (`13.5%`) — `models/knowledge_files/anchor_content.py:29::blob_lines` re-splits the same source bytes `30,130×`:**
   - Every anchor into the same file re-decodes and splits the full file blob into lines instead of sharing a per-call `(path, blob_sha) -> lines` cache inside `observations_of`.

---

## 2. Surgical Scope (~30–40 Lines Across 4 Files, Zero Behavior Change)

1. **`mcp/src/agents_remember/memory_quality/style/citations/language_cache.py`:**
   - Memoize `_supported_platform_tags()` via `@functools.lru_cache(maxsize=1)` (process-constant `packaging.tags.sys_tags()` priority map).
   - Memoize `_selected_wheel_for_spec` keyed by the **full reactive catalog identity**: `(spec.id, spec.version, effective_catalog_digest, str(resolved_cache_root))` — explicitly including any local `languages.json` override and `AR_LANGUAGE_CACHE` path so long-lived MCP servers immediately rebind whenever overrides change (`INV-EW1ST5`, `INV-KJDERT`).
2. **`mcp/src/agents_remember/memory_quality/style/citations/language_set.py`:**
   - Memoize `compiled_tags_query()` and `compiled_tests_query()` **without** raw `id(language)` keys (preventing GC ID-reuse staleness — Opus R6-1, Riemann #3): cache on the immutable `LanguageProvider` instance keyed by live `(language_obj, query_text)` via a `WeakKeyDictionary` or bounded `(spec_id, version, language_obj, query_text)` map, strictly preserving `INV-KQ8BKK` and `INV-EW1ST5`.
3. **`mcp/src/agents_remember/memory_quality/reference_anchors.py` (`observations_of`):**
   - Wrap the anchor-observation traversal in `with extents.definition_scope():` (`extents.py:58-75`, honoring `INV-F1J9BH` & `INV-2NCG51`: scoped strictly to one call, cleared in `finally`, zero cross-call staleness).
   - Share a per-call `(blob_sha) -> tuple[str, ...]` line cache inside `observations_of` / `reference_state._locate` so each unique source blob is decoded and line-split once per validation pass instead of `30,130×`.
4. **Tests & Real-Tree Golden Parity Guardrails (Opus R6-3):**
   - **Real-tree golden parity:** Assert byte-identical `validate_tree` output (every violation and every report-only item) on the real `ar-agents-remember` tree at a pinned commit before vs after.
   - **Call-count regression guards:** Assert `sys_tags()` is called `<= 1` time, `compile_query` `<= 1` per language, and `_definitions` `<= 1` per unique `(path, blob)` during a multi-anchor `observations_of` pass.
   - **Override & independence guards:** Verify `INV-EW1ST5` (mutating local `languages.json` or `AR_LANGUAGE_CACHE` invalidates and rebinds cleanly) and `INV-2NCG51` (repeated validation/census calls stay independent).

---

## 3. Measured vs Projected Impact (Opus R6-4)

- **Directly measured profile (`knowledge-validate` on `ar-agents-remember @ 02612cae3`):** `44.53s` → projected **`~6–9s` (~5–6× faster)** by eliminating the `33.56s` (`75.4%`) redundant reference-anchor work.
- **Projected downstream impact (not yet individually profiled):** Because `knowledge-ingest`, `knowledge_integrity_check`, `memory_quality_check`, and closeout all invoke `validate_tree` / `check_reference_anchors`, they are projected to see a comparable speedup (~`30–35%` reduction in pooled end-to-end Curator wall-time across all AR repositories) with **zero ML** and **zero schema changes**.
