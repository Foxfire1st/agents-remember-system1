# Peer Review — `FEA-R05@v1` (`261130-FEA-L5`: Compact Self-Contained `curation_bundle` Markdown & Catalog Lifecycle Status)

- **Reviewer:** Neon Lead Project Architect (`cb520b1d`, `261130-FEA`)
- **Date:** `2026-12-02`
- **Target Draft:** `tasks/003-ar-fea-r05-compact-curation-bundle-draft.md`
- **Verified Against:** `agents-remember @ b8c568711`, `ar-agents-remember @ 0158c9ebf` (`INV-4JD2MT` rev 1), `261130-FEA` master task state (`0` open leaves; rows 1–4 `Completed`)
- **Verdict:** **`AGREE` (with 5 small spec tightenings to fold in before filing canonical `FEA-R05@v1`)**

---

## Overall Assessment

The design is surgical, well-grounded in measured data across 8 real bundles, and strictly preserves every `INV-4JD2MT` / `INV-QCMCJX` / `INV-KTGZFV` contract:
- **Footprint & line budgets:** Verified `builder.py` (`768` lines) and `render_md.py` (`284` lines) both sit well below the `1,200`-line hard file-size limit; `PUBLIC_TOOLS` stays `44`, zero new parameters/CLI flags/SQLite changes, and `curation-bundle.json` remains 100% lossless full-fidelity.
- **Lifecycle `status` helper verified:** `record_status(record)` (`mcp/src/agents_remember/models/knowledge_files/records.py:556-570`) works cleanly on both `InvariantRecord` and `FamilyRecord`, returning `"retired"` when retired and `""` otherwise while stripping `LEGACY_STATE_WORDS` (`MIK-R118`/`MIK-R124`). `"status": record_status(record) or None` is additive and exact, and `builder.py:497`/`521` already prefer `inputs.candidate` over `inputs.base`, so newly retired candidate records immediately show `"retired"`.
- **`261130-FEA` readiness verified:** All 4 prior leaves (`01_`–`04_`) are `Completed` with `0` open leaves on `261130-FEA`, cleanly ready for Row `5` (`261130-FEA-L5`).

---

## Five Concrete Tightenings to Fold In Before Filing Canonical `FEA-R05@v1`

1. **Preserve or explicitly address the existing cluster-hunk Markdown test (`mcp/tests/test_knowledge_curation_bundle.py:439-476`):**
   - `test_the_markdown_names_every_hunk_and_groups_clusters_and_moves` explicitly asserts `"- hunk \`hunk:pkg/a.py@sha256:aaa..sha256:bbb\`" in markdown` on an identical-change cluster member.
   - In §2.2 item 6 (`## Identical-change clusters`), state explicitly that the single representative diff preview retains the `- hunk \`<subject>\`` heading line (with span) so existing test intent holds cleanly (or explicitly name the test update in §3).

2. **Make `_is_pure_unique_match` airtight against mixed `entryClass` + `uniqueMatch` and omitted `entryClass` (`render_md.py:96,109`; `test_knowledge_curation_bundle.py:467`):**
   - State the exact predicate:
     - `one.get("worklistItemKind") != "stale_invariant"`,
     - `anchors` is non-empty and `any(anchor.get("uniqueMatch") for anchor in anchors)`,
     - **zero** anchors have `anchor.get("entryClass") in {"touched", "stale_at_base"}` (even if `uniqueMatch` were also present), and
     - every anchor **without** `uniqueMatch` has `anchor.get("entryClass") in {"carried", "untouched"}` (so unmatched `moved_or_absent` or unknown classes stay in `## Linked invariants`).
   - This also stays compatible with the synthetic anchor in `test_knowledge_curation_bundle.py:467` where `uniqueMatch` is set and `entryClass` is omitted (`None`).

3. **Keep `hunkSubject` cross-span deduplication wording strictly truthful (`builder.py:318`):**
   - `hunk_subject(one.path, base_identity, candidate_identity)` hashes the path and **changed lines only**, not the 3-line surrounding context or line numbers.
   - Across two linked items referencing the **same `(hunkSubject, baseSpan, candidateSpan)`**, `"same diff as [Hk] above"` is literally true.
   - When collapsing **different spans** sharing a `hunkSubject` (e.g., 28 digest rows in `certification-profile-v1.json`, or two functions in one Python module making the same one-line edit), the changed lines match while surrounding context differs. Use exact wording such as `(same changed lines as [Hk]; full per-span context in JSON)` alongside the path and spans so Markdown never overclaims identical context.

4. **Resolve three small spec ambiguities upfront (prevents Worker guesswork & Round 1 review findings):**
   - **`conditions` / `exclusions` inline prose:** Many invariants place critical carve-outs in `conditions` and `exclusions` (for example, `INV-4JD2MT` itself has 4 `conditions` and 1 `exclusions`). Either state that non-empty `conditions` and `exclusions` are printed concisely inline alongside `statement` and `applicability` (recommended — each linked invariant appears at most once across `Moved` + `Linked`, keeping Curators out of `INV-*.json`), or explicitly state that they remain JSON-only.
   - **`## Uncovered changes` per-file table (`§2.2.5`):** Pick one deterministic rule for the `worklistItemIds` column (e.g., first 3 sorted IDs + `(+K more)` or all sorted IDs) instead of *"bounding cleanly or listing all"*, specify how `unexplained_file` (non-text/binary) uncovered rows render in the same table (`content`/`status`), and escape any `|` characters in table cells.
   - **Module docstring, legacy-bundle compatibility, and `bundleDigest` note:**
     - Update `render_md.py:8` (*"The record catalogs close the page compactly: their full prose is in the JSON."*) so the docstring matches the new inline-prose rendering (avoids an OM-1 review finding).
     - Confirm `render_curation_bundle_markdown` tolerates pre-`FEA-R05` JSON bundles lacking `"status"` (`record.get("status") == "retired"` safely false).
     - Note in §3 that adding `"status"` to `invariantCatalog` and `familyCatalog` naturally changes `bundleDigest` values relative to `FEA-R04` while preserving deterministic `bundleDigest` recomputability over JSON (`payload` excluding `bundleDigest`).

5. **Publication & dispatch hygiene:**
   - Keep `DPD-TXRND9` (`docs/reference/knowledge-system.md`) and `DPD-X6G7K3` (`docs/reference/mcp-tools.md`) prose free of internal task/requirement/rule IDs and experiment byte ratios per `system/task-publication.md`.
   - Confirm developer `intentReview=go` and straight-to-`main` landing permission (`D1126`) before dispatching `261130-FEA-L5` to `261130-FEA` Manager `a3603970`.

---

## Conclusion

Clean, high-leverage, zero-ML optimization with a tiny 2-file production footprint. Fold in the 5 tightenings above and `FEA-R05@v1` is ready to file on `261130-FEA` without needing a second review round.
