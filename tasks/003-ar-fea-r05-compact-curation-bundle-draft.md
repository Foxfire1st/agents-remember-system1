# AR Small Feature Ticket Draft — `FEA-R05@v1` / `261130-FEA-L5`: Compact Self-Contained `curation_bundle` Markdown & Catalog Lifecycle Status

- **Date:** `2026-12-02`
- **Status:** **`Peer-Reviewed 2/2 AGREE (Opus 13432227 + Neon cb520b1d; C1–C6 & N1–N5 folded) — Filed as canonical FEA-R05@v1 / 261130-FEA-L5`**
- **Target Master:** `261130-FEA` (`261130_small-features`, standalone off `main`, synced on `b8c568711` / `0158c9ebf`, `0` open leaves, rows 1–4 `Completed`)
- **Slot:** Backlog Row `5` / Requirement `FEA-R05@v1` / Leaf `261130-FEA-L5` (`05_compact-curation-bundle-markdown-and-status`)
- **Knowledge Receipts Checked (`ar-agents-remember @ 0158c9ebf`):**
  - `knowledge_read(view="impact")` on `builder.py`, `render_md.py`, `view.py` → governed by **`INV-4JD2MT`** (rev 1, 37/37 current) + dependents **`DPD-TXRND9`** (`docs/reference/knowledge-system.md`) and **`DPD-X6G7K3`** (`docs/reference/mcp-tools.md`).
  - `knowledge_read(view="record", recordId="INV-4JD2MT")` + source read of `builder.py`, `render_md.py`, `models/knowledge_files/records.py:556::record_status`, and `mcp/tests/test_knowledge_curation_bundle.py:439-476`.
- **Peer Reviews Archived:**
  - `reviews/drafts/fea-r05-v1/opus.md` — **Opus Architect (`13432227`)**: `AGREE` with conditions `C1–C6` (all folded below).
  - `reviews/drafts/fea-r05-v1/neon.md` — **Neon Lead Project Architect (`cb520b1d`)**: `AGREE` with tightenings `N1–N5` (all folded below).

---

## 1. Problem & Measured Evidence on `main @ b8c568711`

Profiling real `curation-bundle.{json,md}` pairs produced by `FEA-R04` (`main @ b8c568711`) across 8 local Phase 0 bundles (`1,933.8 KB` total Markdown, `143–540 KB` per leaf) surfaced **two high-leverage zero-ML defects** in `builder.py` and `render_md.py`:

1. **Missing candidate-first lifecycle `status` and missing inline invariant prose force extra reads and hide retired items:**
   - `builder.py::_invariant_catalog` (`:494-515`) and `_family_catalog` (`:518-533`) omit lifecycle status (`record_status(record)` at `models/knowledge_files/records.py:556-570`, which returns the canonical lifecycle word such as `"retired"` and `""` otherwise, stripping legacy `"proposed"`/`"accepted"` words per `MIK-R118`/`MIK-R124`). When a retired invariant appears on a leaf worklist (e.g., `INV-WC3BS4` on `261128-LRL-L3`), neither JSON nor Markdown shows that it is retired.
   - `render_md.py::_catalog_appendix` (`:239-255`) prints only `- INV-XXXX rN — <title>`, omitting `statement`, `applicability`, `conditions`, and `exclusions`. Curators reading `curation-bundle.md` therefore still must open `curation-bundle.json` or individual `INV-*.json` files to inspect what each linked invariant actually guarantees.
2. **Mechanical Markdown bloat (`143–540 KB`, `272 KB` on an 8-item small leaf) causes heavy pagination and `+12.9%` total token overhead:**
   - **Cross-item and within-item identical hunk repetition:** In `261125-DEP-L21`, a `0.7 KB` hunk in `mcp/certification-profile-v1.json` is printed `28×` inside `INV-8B9XTK` and `84×` across linked items (`55.0 KB` of one 1-line edit); `mcp/uv.lock` diffs (`75 KB`) are printed `2×` (`149 KB`). In `261112-BUG-L76` (`540 KB` MD), `187 KB` of `## Linked invariants` repeats identical `hunkSubject` diffs `4–7×`.
   - **Raw diff dumps for uncovered files (`42%–60%` of total Markdown):** `## Uncovered changes (onboarding trace answers)` consumes `93.3 KB` (`52.7%`) on `DEP-L17`, `142.4 KB` (`59.7%`) on `DEP-L18`, `63.1 KB` (`42.2%`) on `LRL-L2`, and `63.5 KB` (`42.8%`) on `LRL-L3`, even though uncovered files are answered by file-level onboarding cards/traces (`MIK-R10` rules 3–5).
   - **Verbose passive anchors & mechanical-only diff fences:** `BUG-L76` prints `211` passive anchor lines (`108 carried + 103 untouched`), and `render_md.py` prints full diff fences for `admits == ["no_invariant"]`, `deleteOnly`, every member of an identical-change cluster, and pure unique-match moved invariants.
   - **`_has_unique_match` grouping bug (`render_md.py:96,109`):** Today `_has_unique_match` moves a linked item into `## Moved invariants (unique match)` if *any* anchor has `uniqueMatch`, even if another anchor on the same invariant is `touched` or `stale_at_base`, hiding its touched diff!

*(Measured on 8 local bundles before filing: simulated Markdown dropped `1,933.8 KB → 647.7 KB` while adding inline prose & status badges and keeping JSON 100% lossless. Profiling ratios stay out of normative AR requirements and public docs per Opus C6 / Neon N5.)*

---

## 2. Scope & Exact Technical Changes (`FEA-R05@v1` / `261130-FEA-L5`, with Opus `C1–C6` & Neon `N1–N5` Folded)

**Footprint:** **2 touched production files** (`builder.py`, `render_md.py`) + focused tests in `mcp/tests/test_knowledge_curation_bundle.py` + `INV-4JD2MT` & docs (`DPD-TXRND9`, `DPD-X6G7K3`). **Zero** new MCP tools (`PUBLIC_TOOLS == 44`), **zero** new parameters, **zero** `knowledge_read` docstring edits, **zero** SQLite/CLI flag changes, **zero** breaking JSON schema changes.

### 2.1 `mcp/src/agents_remember/application/knowledge_curation_bundle/builder.py`
1. **Candidate-first canonical lifecycle `status` in `invariantCatalog` and `familyCatalog` (Opus C3):**
   - Import `record_status` from `agents_remember.models.knowledge_files.records`.
   - In `_invariant_catalog` (`:494-515`) and `_family_catalog` (`:518-533`) — which already resolve candidate record first, else base (`:497,521`) so a retirement made by the leaf itself is immediately reflected — add additive field:
     - `"status": record_status(record) or None` (emits canonical non-empty lifecycle word such as `"retired"`, or `null` otherwise; strips legacy `"proposed"`/`"accepted"` words per `MIK-R118`/`MIK-R124`).
   - Keep `schema: "ar-curation-bundle/v1"` backward-compatible and keep all `linkedItems[]`, `unexplainedHunks[]`, and `64 KiB`-capped `diffText` in `curation-bundle.json` 100% lossless!

### 2.2 `mcp/src/agents_remember/application/knowledge_curation_bundle/render_md.py`
Strictly mechanical, deterministic Markdown compaction obeying the **lossy-Markdown / lossless-JSON rule (Opus C2/C6)**: **every `worklistItemId` and every `hunkSubject`/`subject` present in `curation-bundle.json` MUST appear in `curation-bundle.md`**; only diff fences may be omitted, back-referenced, or clamped (full lossless diffs remain verbatim in `curation-bundle.json`).

1. **Inline invariant prose + generic non-empty `[<status>]` badge (Opus C3, Neon N4a/N4c):**
   - Under each linked or moved invariant heading (`### INV-XXXX rN — <kind> (<M> hunks)` plus `[<status>]` for **any non-empty** `status` string from `invariantCatalog`), render `title`, `statement`, `applicability`, and concise non-empty `conditions` and `exclusions` inline from `invariantCatalog`.
   - In `## Catalog appendix`, append `[<status>]` on any invariant or family with a non-empty `status` string, and include reached family `guarantee` concisely.
   - Tolerate pre-`FEA-R05` JSON bundles lacking `"status"` (`record.get("status")` absent/`None`/`""` renders no badge).
   - Update `render_md.py:8` module docstring to accurately describe inline prose + lossy Markdown reading aid with lossless JSON companion.
2. **Airtight `_is_pure_unique_match` & compact `## Moved invariants (unique match)` (Neon N2, Opus C1):**
   - Replace `_has_unique_match` (`:96,109`) with `_is_pure_unique_match(one)` returning `True` ONLY when ALL hold:
     - `one.get("worklistItemKind") != "stale_invariant"`,
     - `anchors` is non-empty and `any(anchor.get("uniqueMatch") for anchor in anchors)`,
     - **zero** anchors have `anchor.get("entryClass") in {"touched", "stale_at_base"}` (even if `uniqueMatch` is also set), and
     - every anchor **without** `uniqueMatch` has `anchor.get("entryClass") in {"carried", "untouched"}` (preserving compatibility with synthetic anchors that set `uniqueMatch` with `entryClass=None`, e.g., `test_knowledge_curation_bundle.py:467`).
   - For pure-moved items in `## Moved invariants (unique match)`, render inline prose/`[<status>]`, `worklistItemId`, anchor `uniqueMatch` path/span summary, and compact hunk lines naming every `hunkSubject` + spans — **no diff fences**, and **do NOT register those omitted hunks in `seen_hunks`** (Opus C1).
3. **Render-order `[Hk]` diff deduplication with strictly truthful span wording (Opus C1, Neon N3):**
   - Maintain `seen_hunks` assigning `[H1]`, `[H2]`, ... **ONLY when a diff fence is actually printed, in rendering order** (guaranteeing zero dangling back-references even when a hunk appears in `Moved invariants` before `Linked invariants`).
   - Track `(id_tag, baseSpan, candidateSpan)` per printed `hunkSubject`:
     - Within one linked item, collapse multiple hunks sharing the same `hunkSubject` into one block showing the `hunkSubject`, up to 3 spans plus `(+N more spans)`, and **one** diff fence (or back-reference if already printed earlier).
     - On a back-reference, emit `same diff as [Hk] above` **ONLY** when `(hunkSubject, baseSpan, candidateSpan)` all match `[Hk]`; when a different `(baseSpan, candidateSpan)` shares the same `hunkSubject`, emit `same changed lines as [Hk]; full per-span context in JSON` alongside the path and spans (Neon N3).
4. **Collapse passive anchors (`carried` / `untouched`) onto one summary line per linked item:**
   - Render individual anchor bullets for actionable anchors (`touched`, `stale_at_base`, `moved_or_absent`, unknown/other non-passive classes, or any anchor carrying `renamedTo` or `uniqueMatch`).
   - Collapse `carried` and `untouched` anchors without `renamedTo`/`uniqueMatch` into one line: `- other anchors: <C> carried, <U> untouched` (omitted when both are 0).
5. **Compact `## Uncovered changes (onboarding trace answers)` per-file table (Opus C2/C5, Neon N4b):**
   - Group uncovered items (both `unexplained_hunk` and `unexplained_file`) by `path` into one deterministic Markdown table with `|` escaped in cell values:
     `| path | status | content | route | items | +/- | spans | worklistItemIds | subjects |`
   - Include per-file `+added/-removed` line counts (computed from text hunk `diffText`, or `—` for non-text `unexplained_file`), hunk spans, **ALL** sorted `worklistItemId`s, **ALL** sorted `subject`s (no bounding/dropping), and a one-line pointer to `curation-bundle.json` for full diffs — no raw diff fences in Markdown.
6. **Compact mechanical-only unexplained sections & preserve Remaining diffs (Opus C2/C5, Neon N1):**
   - `## Covered changes admitting only no_invariant` and `## Delete-only changes`: compact 1-line-per-item checklist containing `worklistItemId`, `subject`, `path`, `baseSpan -> candidateSpan`, `admits`, `satisfiedBy` — no diff fence in Markdown (full diff in JSON).
   - `## Identical-change clusters`: list shared `paths`, `records` count, every member's `worklistItemId` and `subject` (sorted), and **one representative diff preview** per `identicalGroupId` retaining the `- hunk \`<subject>\`` heading line (with span, preserving `test_knowledge_curation_bundle.py:472`) and clamped by C4.
   - `## Remaining unexplained hunks and non-text changes` (covered hunks admitting attach/author/no_invariant, plus covered non-text files): **explicitly KEEP** their diff fences, subject to C4 clamping.
7. **Per-hunk Markdown diff preview cap (`DEFAULT_MAX_MD_HUNK_BYTES = 4096`, whole-line cut — Opus C4):**
   - Keep `DEFAULT_MAX_HUNK_BYTES = 64 KiB` unchanged in `builder.py` (JSON stays lossless).
   - Cap printed Markdown diff fences (in `Linked invariants`, `Identical-change clusters` representative diff, and `Remaining unexplained hunks`) at `DEFAULT_MAX_MD_HUNK_BYTES = 4096` bytes on whole-line boundaries, emitting an explicit marker naming `hunkSubject`/`subject` and full original byte size:
     `[diff preview clamped at 4096/<N> B for <hunkSubject>; full diff in JSON]`
   - Keep `render_curation_bundle_markdown` 100% pure/deterministic over `payload`; note that adding `"status"` and compacting Markdown changes `bundleDigest` values relative to `FEA-R04` (preventing stale cached Markdown reuse) while preserving `bundleDigest` recomputability over `{"json": payload, "markdown": body}`.

---

## 3. Preservation Boundaries, Tests & Memory/Docs

- **Preserved Contracts (`INV-4JD2MT`, `INV-KTGZFV`, `INV-06MGX9`, `INV-QCMCJX`, `INV-TEDBFZ`, `INV-A6571D`, `INV-B06F1V`):**
  - `PUBLIC_TOOLS == 44`, `knowledge_read` parameters & 468-char docstring untouched, dirty-worktree read-only sweep green, `write_report_pair` atomicity & `bundleDigest` recomputability unchanged, JSON 100% lossless (`64 KiB` per hunk), zero semantic verdicts or ML logic.
- **Required Tests (`mcp/tests/test_knowledge_curation_bundle.py`, Opus C1–C6 & Neon N1–N4):**
  1. Candidate-first `invariantCatalog` & `familyCatalog` `status` (`"retired"` / `null`, legacy `"proposed"`/`"accepted"` stripped via `record_status`, candidate retirement overrides live base), generic non-empty `[<status>]` badge tested on both an invariant and a family, inline `statement`/`applicability`/`conditions`/`exclusions` + family `guarantee`, and tolerance for pre-`FEA-R05` bundles lacking `"status"`.
  2. Identifier & subject completeness test: `set(worklistItemIds_in_md) == set(worklistItemIds_in_json)` and every `hunkSubject`/`subject` in JSON appears in Markdown.
  3. Render-order `[Hk]` dedup & C1/N3 tests: hunk shared by pure-moved item + touched item prints once under touched item (no dangling back-ref); identical `(hunkSubject, baseSpan, candidateSpan)` uses `same diff as [Hk] above`; different spans with same `hunkSubject` use `same changed lines as [Hk]; full per-span context in JSON`; within-item repeated `hunkSubject` collapses to 1 fence.
  4. Airtight `_is_pure_unique_match`: pure unique-match (+ passive) -> compact `Moved invariants` (no diff fence); mixed `uniqueMatch` + `touched` or `stale_at_base` or unmatched `moved_or_absent` -> stays in `Linked invariants` WITH diff; synthetic `uniqueMatch` with `entryClass=None` still works.
  5. Passive `carried`/`untouched` anchor collapse (`- other anchors: C carried, U untouched`) while actionable anchors stay expanded.
  6. Uncovered per-file table (including `unexplained_file`, `+added/-removed` counts, spans, all sorted `worklistItemId`s & `subject`s, `|` escaping, no diff fences); compact `no_invariant`-only & `deleteOnly` checklists; identical-change cluster with 1 representative diff preserving `- hunk \`<subject>\``; `Remaining unexplained hunks` keeping diffs.
  7. Giant hunk (`> 4 KiB`) whole-line clamp in Markdown with `[diff preview clamped at 4096/<N> B for <hunkSubject>; full diff in JSON]` while JSON stays unclamped (up to `64 KiB`); deterministic fixture test for compaction + byte-for-byte equality + `bundleDigest` recomputability.
  8. Focused suites green (`test_knowledge_curation_bundle.py`, `test_knowledge_report_pair.py`, `test_tool_entry_point_read_only.py`, `test_knowledge_views.py`; update any existing Markdown-only test assertion that expected raw diff fences in omitted sections rather than weakening coverage).
- **Memory & Docs (Opus C6, Neon N5):**
  - Update `INV-4JD2MT` with candidate-first catalog `status` and the lossy-Markdown / lossless-JSON + every-ID-and-subject-present condition.
  - Update `DPD-TXRND9` (`docs/reference/knowledge-system.md:440`) to clarify exact hunks in JSON alongside the compact Markdown reading companion, and confirm/update `DPD-X6G7K3` (`docs/reference/mcp-tools.md`) with zero internal IDs or experiment ratios.
