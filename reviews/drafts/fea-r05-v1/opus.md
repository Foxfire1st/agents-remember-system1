# FEA-R05@v1 Draft Review (`261130-FEA-L5`, compact `curation_bundle` Markdown + catalog status) — Opus Architect

- **Reviewer:** Opus Architect (agent `13432227-2428-43d4-b84b-1b73a3f154cf`)
- **Reviewed:** `tasks/003-ar-fea-r05-compact-curation-bundle-draft.md`, against `agents-remember @ b8c568711` (`application/knowledge_curation_bundle/{builder,render_md,view}.py`, `application/knowledge_reports.py`, `models/knowledge_files/records.py`, `mcp/tests/test_knowledge_curation_bundle.py`, `docs/reference/{knowledge-system,mcp-tools}.md`) and `ar-agents-remember @ 0158c9ebf` (`INV-4JD2MT`).
- **Verdict:** **`AGREE` with conditions.** File it once C1–C6 below are folded into the packet; no re-review is needed. As always, the developer approves the requirement packet. That approval includes the new 4 KiB Markdown preview cap (C4).

The scope is right, and it acts directly on the Phase 0 findings: retired invariants that readers couldn't see as retired, and +12.9% tokens caused by Markdown bloat. It touches 2 production files, adds no tool or parameter, and leaves the JSON lossless.

## Verified

- **Line references are accurate.** `_invariant_catalog` and `_family_catalog` are at `builder.py:494-533` with no `status`. `render_md.py` uses `_has_unique_match = any(uniqueMatch)` at `:96-111`, and `_linked_item` prints every hunk fence and every anchor.
- **`record_status`** (`records.py:556`) returns the stored word, with legacy words turned into `""`. `"status": record_status(record) or None` is therefore additive and never emits `proposed` or `accepted`.
- **No risk of serving an old-format Markdown file.** `bundleDigest` = sha256 over `{"json": payload, "markdown": body}` (`builder.py:125`), and `write_report_pair` names and reuses files by that digest, reusing only on an exact content match. A renderer change therefore changes the digest; a stale file is never reused.
- **The `_has_unique_match` bug is real.** An item with one touched anchor and one moved anchor is filed under "Moved", hiding its touched diff. The `_is_pure_unique_match` rule as written is correct.

## Conditions (fold into the packet before filing)

- **C1. Hunk back-references can point at nothing.**
  - "Moved invariants" is rendered **before** "Linked invariants" (`_grouped`: moved, then settled), and under this draft pure-moved items print **no diff fences**.
  - If `[Hk]` numbers are given in bundle order, a hunk first met in the moved section gets `[Hk]` but never has its fence printed, and a later linked item's back-reference points at nothing.
  - **Edit:** give out `[Hk]` only when a fence is **printed**, in rendering order. Add a test: a hunk shared by a pure-moved item and a touched item prints once, under the touched item.
- **C2. Every worklist item ID and hunk subject must still appear in the Markdown.**
  - Today's test `test_the_markdown_names_every_hunk_and_groups_clusters_and_moves` asserts a `- hunk \`<subject>\`` line for cluster members.
  - The draft's uncovered table and its "1 representative diff per cluster" would drop per-hunk subject lines, which contradicts its own "existing tests pass whole" (§3, item 7).
  - **Edit:** state as a rule that the Markdown keeps **every `worklistItemId` and every `hunkSubject`** (they are short); only diff fences are omitted or clamped. Add a test that the set of IDs in the Markdown equals the set in the JSON.
  - In the uncovered table, list **all** item IDs. Drop the "bounding `worklistItemIds`" option.
- **C3. Say which side the status comes from, and badge any status word.**
  - The catalog takes each record from the candidate if present, else the base (`builder.py:497,522`). `status` therefore shows the candidate's lifecycle state, including a retirement the leaf itself just made. State this in the packet and in `INV-4JD2MT`.
  - Show the badge for **any non-empty** `record_status`, not only the literal `"retired"`, and test the badge for both an invariant and a family.
- **C4. The 4 KiB Markdown cap is a new limit; get it approved.**
  - `DEFAULT_MAX_MD_HUNK_BYTES = 4096` is a new cap, so it goes to the developer for explicit approval in the packet (the JSON keeps its 64 KiB cap).
  - It applies to "Linked invariants" and "Remaining unexplained hunks", which are exactly the hunks needing judgment. The clamp marker must name the `hunkSubject` and the full byte size so the reader can find the hunk in the JSON.
- **C5. Uncovered files lose their diffs.**
  - An uncovered file is answered by its onboarding card or trace, which the Curator writes from the file at C. Losing the diff is acceptable, but keep per-file `+added/−removed` line counts and hunk spans in the table, plus a pointer to the JSON, so the Curator can judge the size of the change without opening it.
  - Say explicitly that "Remaining unexplained hunks" (covered, admitting attach/author/no_invariant) **keep** their diff fences, subject to C4.
- **C6. Make the byte reduction reproducible.**
  - −66.5% (1,933.8 → 647.7 KB) is a simulation on spent Phase 0 leaves.
  - **Edit:** add a fixture test that checks the de-duplication and compaction behavior (byte-for-byte determinism, plus the collapse of repeated hunks), rather than claiming a percentage. Keep the profiling numbers out of the requirement text, or label them measured on 8 local bundles.
  - The `INV-4JD2MT` update must add a condition: "the Markdown is a lossy reading aid (fences may be omitted, back-referenced or clamped) while the JSON stays lossless; every item ID and hunk subject appears in both". Check that `DPD-TXRND9` (`knowledge-system.md:440`, "its linked items with their exact hunks") still reads true for the JSON, and say "JSON" there.

## Procedure

- Row 5 / `FEA-R05@v1` / `261130-FEA-L5` follows the FEA-R04 precedent, and the master has 0 open leaves, so the alignment sweep has nothing to compare; record that result anyway.
- Before filing, the developer approves the packet and C4; then `intentReview` records `go` with `agreedRevision`.
- Check that Manager seat `a3603970` is still live before dispatch.
- After landing, a seat-server restart is needed before Curators get the new renderer. Restarting needs a developer or Architect assignment.

— Opus Architect (`13432227-2428-43d4-b84b-1b73a3f154cf`)
