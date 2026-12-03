# AR Small Feature Ticket Draft — `FEA-R06@v1` / `261130-FEA-L6`: Fast `knowledge-validate` / `knowledge-ingest` Reference-Anchor Resolution (~5–6× Speedup)

- **Date:** `2026-12-03`
- **Status:** **`DRAFT — Ready for Developer Review & Peer Review (NOT filed yet)`**
- **Target Master:** `261130-FEA` (`261130_small-features`, standalone off `main @ 1e01b7e9a` / `02612cae3`)
- **Knowledge Receipts Checked (`ar-agents-remember @ 02612cae3`):**
  - `knowledge_read(view="impact")` on `language_cache.py`, `language_set.py`, `extents.py`, `reference_anchors.py` → governed by `FAM-CSVQBJ` (`INV-KQ8BKK`, `INV-KJDERT`, `INV-EW1ST5`, `INV-ZYP9YD`), `INV-F1J9BH` (per-call `definitions_scope`), `INV-2NCG51`, `INV-033XSD`, `INV-BTF5NF`.

---

## 1. Problem & Live `cProfile` Evidence on `main @ 1e01b7e9a`

During Plan 002 Phase 0 Option 1a write-enabled curation replays, deterministic AR gate commands (`knowledge-validate` and `knowledge-ingest`, which runs `validate_tree` on every dry-run and `--commit`) averaged **`~40–49s` per invocation** (`~30%–47%` of end-to-end Curator wall-time on small/medium leaves!).

A live read-only `cProfile` of `agents-remember knowledge-validate` on `ar-agents-remember @ 02612cae3` (`44.53s` total, `132.9M` Python calls) revealed that **`33.56s / 44.53s` (`75.4%`)** is spent inside `check_reference_anchors` / `reference_anchors.observations_of` (`33,572` reference anchors) doing four redundant, purely deterministic recomputations:

1. **`14.58s` (`32.7%`) — `language_cache.py:73::select_platform_wheel` calls `packaging.tags.sys_tags()` `4,912×` (`6.64M` calls):**
   - `ensure_catalog_language` (`:151-166`) calls `_require_wheel_for_spec` → `select_platform_wheel` on **every call** before hitting `_LOADED_LANGUAGES`, and `select_platform_wheel` re-enumerates `packaging.tags.sys_tags()` from scratch every time even though interpreter/platform tags are process-constant!
2. **`7.30s` (`16.4%`) — `language_set.py:160::compiled_tags_query` recompiles the exact same `tags.scm` query `2,440×`:**
   - `compiled_tags_query()` and `compiled_tests_query()` call `tags_engine.compile_query(self.load_language(), ...)` fresh on every file parse with zero memoization.
3. **`~21.8s` overlap — `reference_anchors.py:326::observations_of` omits `with extents.definitions_scope():` (`INV-F1J9BH`):**
   - `extents.definitions_scope()` (`extents.py:65-75`) already exists specifically to memoize `_definitions(path, lines)` within one call while preserving `INV-KQ8BKK` `(path, grammar, version, lines)` isolation, yet `observations_of` calls `observe()` `33,572` times outside a `definitions_scope()`, re-parsing the same ~450 source files `2,440×`!
4. **`6.00s` (`13.5%`) — `anchor_content.py:29::blob_lines` re-splits the same source bytes `30,130×`:**
   - Every anchor into the same file re-decodes and splits the full file blob into lines instead of sharing a per-call `(path, blob_sha) -> lines` cache inside `observations_of`.

---

## 2. Surgical Scope (~30–40 Lines Across 4 Files, Zero Behavior Change)

1. **`memory_quality/style/citations/language_cache.py`:**
   - Memoize `_supported_platform_tags()` via `@functools.lru_cache(maxsize=1)` (process-constant `packaging.tags.sys_tags()` priority map) and memoize `_selected_wheel_for_spec` per `(spec.id, spec.version, catalog_digest)` so `ensure_catalog_language` cache hits take microseconds. Preserve `INV-KJDERT` and `INV-EW1ST5` (`AR_LANGUAGE_CACHE` / local `languages.json` override reactivity!).
2. **`memory_quality/style/citations/language_set.py`:**
   - Memoize `compiled_tags_query()` and `compiled_tests_query()` keyed by `(id(language), query_text)` (or on the immutable provider keyed by `language` identity) so each language's `tags.scm` / `tests.scm` compiles once per loaded `Language`, strictly preserving `INV-KQ8BKK` and `INV-EW1ST5`.
3. **`memory_quality/reference_anchors.py` (`observations_of`):**
   - Wrap the traversal in `with extents.definitions_scope():` (honoring `INV-F1J9BH` & `INV-2NCG51`: scoped strictly to one call, cleared in `finally`, zero cross-call staleness!).
   - Pass/share a per-call `(blob_sha) -> tuple[str, ...]` line cache inside `observations_of` / `reference_state._locate` so each unique source blob is decoded and line-split once per validation pass instead of `30,130×`.
4. **Tests & Parity Guardrails:**
   - Exact golden answer parity on `validate_tree` and `reference_anchors.observations` (identical violations, identical report-only items, identical anchor observations).
   - Call-count regression guards proving `sys_tags()` is called `<= 1` time, `compile_query` `<= 1` per language, and `_definitions` `<= 1` per unique `(path, blob)` during a multi-anchor `observations_of` pass.
   - Preserve `INV-EW1ST5` (custom `languages.json` override still invalidates/rebinds cleanly) and `INV-2NCG51` (repeated checks stay independent).

**Expected Impact:** Drops `knowledge-validate`, `knowledge-ingest`, `knowledge_integrity_check`, `memory_quality_check`, and closeout gate runtime from **`~44s → ~6–9s` (~5–6× faster)** across EVERY AR repository with **zero ML** and **zero schema changes**.
