# Peer review — Plan 002 v1 (Diff-to-Dossier Curator) + FEA-R04@v1 DRAFT

**Verdict: CHANGES_REQUESTED**

Read-only review. Checked against `agents-remember@6ac80c9f5`, `ar-agents-remember@d1c038ea4`, and `reports/phase1/upstream_hunk_data_inventory.{md,json}`. No repository files were changed outside this review.

## What holds

- **The Plan 002 data block is materially accurate.** I recomputed the headline counts from the inventory: 283 AR leaves (`242/41/8/33`), 44,090 history rows, 23,990 items, 21,346 noise (`88.98%`), 2,644 authoring items (`11.02%`), 7,628 Task 1 rows with 960 affected (`960/7,628 = 12.59%`), 14,678 Task 2 hunks, 1,684 `git_minted` new invariants (`1,535` pre / `149` post), 5,998 fully joined Task 1 pairs, 5,280 pre-cutoff pairs, 14,299 resolved Task 2 hunks, `19.29%` delete-only, `66.11%` RH noise, and the `54.55%` RH `AFFECTED` base rate. The `13,368` pre-cutoff `unified=3` hunks and the `33` commit-clean / `8` strictly leaf-clean slices also match.
- **Leakage and split design is sound.** Training/validation/calibration are restricted to `pre_cutoff <= efc680322`; splits are leaf-grouped; the post-cutoff pool distinguishes item-clean from strictly leaf-clean; RH is a true cross-repo zero-shot set; the nine `V41-XID-*` false-positive pairs from the v4.1 review are explicitly excluded from the Plan 001 Track A data path. The failure to include a post-cutoff quarantine beyond the DEV registry is not hidden.
- **The stop rule is correct and well framed.** `B_s1_dossier` is compared against `A2_worklist_bundle`, not just `A1_current`; the efficiency bar includes System-1 CPU time; the fallback keeps AR's deterministic bundle in production; and the 20% target is explicitly provisional pending Council/Developer approval. This is the right shape for a live Curator experiment.
- **Seam 1–4 are broadly coherent.** The bundle schema carries `schema`, `state`, `incomplete`, `git_meta`, `summary`, `linked_items`, `unexplained_hunks`, `family_catalog`, and `worklist_digest`; the dossier carries buckets, `bundle_sha256`, `dossier_sha256`, and `knowledgeAnswers`; `knowledge_write` rejects a non-empty projection without `knowledgeAnswers`; and the four bucket names are consistent across the diagrams and schema. The AR side remains deterministic and ML-free.
- **Most AR invariants are correctly preserved in the ticket.** `PUBLIC_TOOLS` is 44; the raw `knowledge_read` docstring is currently 491 characters; `knowledge_read` is marked `readOnlyHint: true`; the view adds no parameter; the scratch `capture_worktree` path is the right way to keep `.git/objects` untouched; `write_report` is the existing report path; and `261130-FEA` currently has rows 1–3 completed, so row 4 / `261130-FEA-L4` is the next slot, with `#335` still open.
- **The FEA workflow shape follows the existing master procedure.** Requirement packet, SHA-256 registration, `task_doc`, issue publication, Manager dispatch, Worker/Reviewer/Curator sequencing, closeout, landing, and post-landing `server_info` check are all in the right order.

## Blockers

### B1 — `view="curation_bundle"` is refused before the builder runs

The ticket says to add `CURATION_BUNDLE_VIEW` only to `SINGLE_RECORD_VIEWS` (`tasks/002-ar-small-feature-ticket-draft.md:86`; actual tuple at `mcp/src/agents_remember/mcp/tools/knowledge_views/record_views.py:53`). But `knowledge_read` has two other view gates:

- `_ADMITTED_VIEWS` at `mcp/src/agents_remember/mcp/tools/knowledge.py:498-510`; an unlisted view is refused as `unknown_view` at `:524-529`.
- The dispatch branch at `mcp/src/agents_remember/mcp/tools/knowledge.py:864`; only the listed views reach `_one_view` / `_read_result`.

As written, a caller asking for `curation_bundle` is rejected before `build_curation_bundle` is ever called. Add the view to all three places and test (a) an admitted `curation_bundle` request, (b) the `unknown_view` refusal for a genuinely unknown view, and (c) the `_read_result` dispatch path.

### B2 — `write_report` cannot produce the required Markdown or an “atomic” pair

`application/knowledge_reports.py::write_report` takes a `Mapping`, serializes it as JSON through `_stream_report_payload`, and publishes one file through `detail_file_for` (`mcp/src/agents_remember/application/knowledge_reports.py:78-152`). It has no format, filename, sibling, or pair API.

The ticket nevertheless requires “JSON via `write_report` and companion `.md` atomically” at `tasks/002-ar-small-feature-ticket-draft.md:47,84,258`. Plan 002 Phase 0 then depends on the Markdown file: `tasks/002-plan-v1-diff-to-dossier-curator.md:400` says the zero-ML arm reads `curation-bundle.md`. Dropping the Markdown is therefore not a free choice unless Plan 002 A2 changes to read the JSON (and its dossier renderer changes with it).

Choose one and make it explicit before dispatch:

1. **Add a budget-checked sibling writer** (name it, define its directory and atomic/cleanup behavior, and test JSON-failure and Markdown-failure separately), or
2. **Make the FEA bundle JSON-only** and change Plan 002 `A2_worklist_bundle` to consume the JSON path; the Markdown becomes a System-1 rendering, not an AR artifact.

Either way, the current “`write_report` plus companion `.md` atomically” sentence is not implementable against the verified API, and `report-unwritable` is currently tested only for JSON.

### B3 — The 8k/32k token evidence is a tokenizer proxy, not the feature input

The inventory tokenizer is `DebertaV2Tokenizer` from `models/ar-spec-relation-v4.1-winner`, `model_max_length=512` (`reports/phase1/upstream_hunk_data_inventory.json`; disclosed at `tasks/002-plan-v1-diff-to-dossier-curator.md:271` and `src/eval/audit_upstream_hunk_data.py:9/15`). The plan then uses `90.1%` for ModernBERT-large and `99.74%` for ModernBERT/Qwen3 as if those were the final backbones (`tasks/002-plan-v1-diff-to-dossier-curator.md:324,347,348`). ModernBERT and Qwen3 tokenizers do not tokenize code the same way; a 90.1% retention measured with a 128k-vocab DeBERTa tokenizer is a proxy, not a ModernBERT/Qwen3 measurement.

The same problem is worse for T3/T4. `T3` is `(candidate_inv, existing_inv)` — **two** invariant cards — while the inventory’s `97.75% <=512` figure is `pre_leaf_inv_card_only`, **one** card (`tasks/002-plan-v1-diff-to-dossier-curator.md:349`; inventory table `Pre-Leaf Invariant Card Only`). `T4` is `(inv, family_card)` and its `<=512` claim is not measured at all (`:350`). The single-card figure cannot justify the pair input.

Fix: tokenize the actual `(diff + invariant)`, `(inv, inv)`, and `(inv, family_card)` prompts with the tokenizer of each shortlisted checkpoint; report retention per backbone; and add an explicit over-cap rule for T3/T4. If that measurement is deferred, label every 90.1/99.74/97.75 figure as a DeBERTa-tokenizer proxy and reserve it as a screening bound, not a fit claim.

### B4 — `~99% <= 32k` is not measured

The inventory records `gt_8192` but not `gt_32768`. The pre-cutoff Task 1 scoped distribution has `p99 = 36,941.8` (`reports/phase1/upstream_hunk_data_inventory.json`), so **more than 1%** of inputs exceed 32,768 tokens; “~99%” is an inference from the p99, not a count. Add a direct `gt_32768` count (or state the measured bound and the residual tail) before using the number to choose Qwen3-1.7B over the 8k option.

### B5 — T3/T4 are wired before Plan 001 v3 can supply them, and T3 does not state that it inherits the nine XID removals

Plan 002 Phase 2 says “Integrate T3 + T4: Wire Plan 001 v3’s calibrated Spec-Relation v5 and Family Router v3” (`tasks/002-plan-v1-diff-to-dossier-curator.md:421`). Plan 001 v3 is Active, not built: its Phase 3.1/3.2 checkpoints and calibration do not yet exist. Phase 2 therefore has a hidden dependency on a different plan’s training phase.

Add a hard gate: Phase 2 starts only after Plan 001 v3’s Phase 3.1/3.2 checkpoints and calibration are locked, or Phase 2 uses a frozen fallback and Phase 3 swaps in the Plan 001 checkpoints. Also state explicitly that T3 inherits Plan 001 v3 Rev 2’s nine `V41-XID-*` removals and item-level lock. Otherwise T3 can be trained on the nine bug-report/fixed-guarantee pairs that the v4.1 review identified as false duplicate positives.

## Should-fix

1. **FEA scope estimate is understated.** “~4 focused Python files” at `tasks/002-ar-small-feature-ticket-draft.md:33` counts the four new package files, not the five touched wiring files plus tests. Say “4 new + 5 touched + tests” so the 2.5-day budget is credible.
2. **T3/T4 overflow rule is missing.** The plan notes `97.75% <=512` but gives no disposition for the 2.25% tail; apply the same `UNCERTAIN_VERIFY` rule used for T1/T2.
3. **Q4 `K>=39` is borderline.** With zero observed misses, `1/40 = .025`; with one miss, `2/40 = .05` exactly. If `K=39` is the plan, pre-register zero-miss acceptance, or raise the strict-leaf minimum to `K>=49` for headroom.
4. **Q1 needs a Plan 001 amendment.** If Track B is superseded, amend Plan 001 v3’s Active text in the same lock; do not leave an Active Track B that Plan 002 silently contradicts.
5. **Pin the `write_report` failure behavior.** Add tests for JSON-success/Markdown-failure and Markdown-success/JSON-failure, including zero residual `.part` files, once B2’s writer is named.
6. **Test the docstring boundary.** `491 + curation_bundle` plus the parenthetical leaves very little room; pin the exact `<=500` test and the required substrings rather than assuming the 25-character trim is enough.
7. **Label the `~99%` number.** If B4 is not fixed first, change the claim to “p99 36.9k; ~1% over 32k” and do not report it as a measured retention rate.
8. **Keep the Markdown name explicit.** `write_report` uses a timestamped JSON stem; the view’s `markdownReport` must name the actual sibling file, not a guessed `curation-bundle.md` unless the writer guarantees that name.

## Answers to the five open questions

1. **Q1 (Track B supersession):** Yes, supersede Track B — but only with a same-lock amendment to Plan 001 v3’s Active text. Track A stays Active and independent. Do not run both.
2. **Q2 (FEA first):** Yes, dispatch FEA-R04 as Phase 0 **after B1 and B2 are fixed**. The zero-ML bundle is the correct baseline and should land before GPU work.
3. **Q3 (T4 backbone shift):** Yes to `bge-reranker-v2-m3` / `gte-reranker-modernbert-base` as 8k fallbacks, but keep Plan 001 v3’s Family Router v3 as primary and do not retrain T4 on AR alone; the RH base-rate shift is the test.
4. **Q4 (CRC and efficiency):** `alpha_FN = .05` leaf-clustered / `.02` inv-clustered is defensible, but use `K>=49` for `.05` (or a zero-miss pre-registration) and keep `K>=100` for `.02`. The 20% efficiency bar is a reasonable provisional target once the CPU-inclusive measurement is specified; add a power calculation before locking it.
5. **Q5 (backbone scope):** Yes to the lean two-backbone shootout, with `ModernBERT-base` as the CPU speed fallback and Qwen3-1.7B only as a ceiling diagnostic. No four-way expansion before the tokenizer and T3/T4 pair measurements in B3.

## Verdict

**CHANGES_REQUESTED.** The plan’s data core, leakage design, stop rule, and AR boundary are sound. B1 and B2 are concrete implementation blockers in the coupled FEA ticket; B3 and B4 undermine the token-budget basis for the chosen backbones; B5 is a cross-plan readiness and label-hygiene blocker. After those are fixed, this is an `AGREE` candidate.

---

## Round 2 — 2026-12-02

**Round 2 verdict: CHANGES_REQUESTED**

Round 2 closes most of the Round 1 findings. Verified against the uncommitted Rev 2 drafts, the regenerated inventory, and `agents-remember@6ac80c9f5`:

- **B1 resolved.** The ticket now names all three real routing points — `_ADMITTED_VIEWS` (`mcp/src/agents_remember/mcp/tools/knowledge.py:498-510`), the dispatch tuple (`:864`), and `_one_view` (`:315-333`). The unused `SINGLE_RECORD_VIEWS` is correctly left alone. No duplicate or dead routing path is introduced.
- **B3/B4 resolved at the screening level.** The inventory now records `gt_32768` and paired `T3`/`T4` full-card lengths. The plan labels the tokenizer as a DeBERTa-v3 screening proxy and requires native tokenizer re-measurement in Phase 1. `T1` scoped `AR All` is 85/5,998 `> 32k` (`1.42%`, `98.58% <= 32k`); `T1` pre-cutoff is 78/5,280 (`1.48%`, `98.52% <= 32k`). The paired `T3`/`T4` table matches the JSON.
- **B5 resolved.** The plan has an explicit Phase 2 `T3`/`T4` readiness gate tied to Plan 001 v3 Phase 3.1/3.2, inherits the nine `V41-XID-*` removals and item-level lock, and offers a `T1 + T2` standalone path.
- **SF1, SF3, SF4, SF6 resolved.** The ticket now says 4 new + 5 touched + tests; the plan uses leaf-unit CRC `alpha_FN = .05`, `K >= 49`, and drops the unjustified `.02`; the same-lock Plan 001 v3 Track B amendment is explicit; and the candidate docstring is exactly 468 raw/collapsed characters, ends with the docs pointer, and preserves both pinned command substrings.
- **SF8 resolved.** The ticket and plan bundle schemas are byte-identical (3,946 characters each), both use camelCase `worklistItemId`, `hunks[]`, `hasDiffHunks`, and exact `rowSubject`/`hunkSubject` keys, and the plan carries the matching `T1`/`T2`/conservation rules.

### Remaining Round 2 blockers

1. **R2-B1 — `write_report_pair` is keyed by the worklist digest, not the bundle content.** The ticket says the pair filename is `stem + worklistDigest[:16]` and repeated calls reuse “the existing verified file pair” (`tasks/002-ar-small-feature-ticket-draft.md:93`). But `worklist_digest()` returns `sha256:<hex>` over the worklist items, not over the rendered bundle (`mcp/src/agents_remember/application/knowledge_worklist/compute.py:183-184`); renderer-version and any catalog/format fields not carried in the worklist items are outside that key. Two calls can share a worklist digest while the bundle JSON/Markdown differ, and the old pair can be reused. In addition, `worklistDigest[:16]` includes the literal `sha256:` prefix, so the proposed filename is `knowledge-curation-bundle-sha256:<hex>.json` — not a clean, portable report name. Use a sanitized `bundleDigest` over the final bundle content (or explicitly verify the full rendered JSON/Markdown against current content before reuse), strip any digest prefix for the filename, and add tests for same-worklist/different-bundle, existing partial pair, and changed-pair content.

2. **R2-B2 — `truncated` is accepted as `complete` while zero-drop conservation is asserted.** The ticket permits a top-level `truncated: true` from the whole-bundle cap (`tasks/002-ar-small-feature-ticket-draft.md:88,257`), but the plan’s Seam 2 validation checks only `state == "complete"` and `matchesPersistedWorklist == true` (`tasks/002-plan-v1-diff-to-dossier-curator.md:260`) and then asserts 100% conservation of every Seam 1 item and hunk (`:263`). The `truncated` overflow rule (`:334`) can only escalate items that are still present; it cannot recover items dropped by the bundle cap. Require `truncated == false` for a `complete` bundle (or set `state: "incomplete"` / fail closed to the deterministic fallback), and prove item-level conservation before accepting the bundle. Otherwise the “zero silent drops” guarantee is false whenever the whole-bundle cap fires.

3. **R2-B3 — `matchesPersistedWorklist` is undefined when no persisted worklist exists.** The ticket reads “any existing” `knowledge-worklist.json` only to compute `persistedWorklistDigest` and `matchesPersistedWorklist` (`tasks/002-ar-small-feature-ticket-draft.md:85`), but the plan refuses scoring whenever `matchesPersistedWorklist == false` (`tasks/002-plan-v1-diff-to-dossier-curator.md:260`). A fresh leaf with no persisted worklist has no defined value; if it is treated as `false`, every fresh Curator run is refused. Define `true` with `persistedWorklistDigest: null` when none exists, or add an explicit `hasPersistedWorklist` field and test the no-persisted case.

### Round 2 should-fix

- **T1 summary mixes `AR All` and pre-cutoff.** The training/calibration split is `pre_cutoff`; the summary uses all leaves (`90.10%` at 8k, `98.58%` at 32k) while the pre-cutoff table is `90.06%` and `98.52%` (`tasks/002-plan-v1-diff-to-dossier-curator.md:319,333`). Use the pre-cutoff numbers for train/cal claims, or label all-vs-pre explicitly.
- **T3/T4 statement-only range is slightly wrong.** The plan says `98.71%–99.97% <= 512` (`:332`), but the RH `T4` statement-vs-guarantee pair is `0/27 > 512`, i.e. `100.0%`. The measured range is `98.71%–100.0%`.
- **Whole-bundle truncation semantics need one sentence.** If `truncated` only clamps `diffText` and keeps every item/hunk, say so; if it drops items, it cannot coexist with `state: complete` and the zero-drop assertion. The current schema and Seam 2 do not distinguish those cases.
- **Report pair verification should be tested against a stale existing pair.** “Reuse the existing verified file pair” needs a definition and a test; otherwise a previous pair with a matching worklist digest but different catalog/renderer content is reused silently.

### Round 2 bottom line

The Round 1 blockers are substantially closed, and the remaining data issues are small. The report-pair writer is still not content-addressed, and the `truncated`/`complete` seam still permits missing items under the cap. Both are fixable within the FEA ticket; after R2-B1 and R2-B2 (and the R2-B3 definition), this is an `AGREE` candidate.

---

## Round 3 — 2026-12-02

**Round 3 verdict: AGREE** (supersedes the Round 1 and Round 2 verdicts for Rev 3)

Verified against the uncommitted Rev 3 drafts, the regenerated inventory, and `agents-remember@6ac80c9f5`:

- **R2-B1 closed.** `bundleDigest` is now in the bundle schema, `write_report_pair` strips the `sha256:` prefix for a colon-free `knowledge-curation-bundle-<16hex>.{json,md}` name, and “verified existing pair” is defined as exact SHA-256 content match on both files. The added same-worklist/different-content, partial-pair, and stale/modified-pair tests target the prior failure.
- **R2-B2 closed.** The whole-bundle cap only clamps `diffText` (`diffTruncated: true`, top-level `truncated`, `truncationReason: "diff_text_clamped"`) and never drops `linkedItems[]` or `unexplainedHunks[]`; metadata overflow emits `state: "incomplete"`. Seam 2 now checks `len(linkedItems) == summary.linkedItemCount` and `len(unexplainedHunks) == summary.unexplainedHunkCount`, and escalates every item carrying a `diffTruncated` hunk.
- **R2-B3 closed.** `persistedWorklistStatus` is now `matches | absent | stale`, `absent` proceeds with `persistedWorklistDigest: null`, and the fresh-leaf test is explicit.
- **SF1/SF2 closed.** The plan distinguishes `AR All` (`90.10%`/`98.58%`) from `AR Pre-Cutoff` (`90.06%`/`98.52%`), and the statement-only T3/T4 range is corrected to `98.71%–100.0%`.
- **SF3 closed honestly.** The plan now states the real choice: ~42 positive cal leaves at 25% under the zero-miss rule, or ~29% positive-leaf allocation for `K >= 49` with one-miss headroom; the pre-registration locks one.
- **SF4 and Opus R2-1..R2-7 are reflected.** The pair-writer tests now cover stale/partial pairs; Developer Decision #4 records the `INV-QCMCJX` choice; replay arms carry a full base-cutoff Git-history guard; the Phase 0 wall-time classifier is deterministic; and CLI `--code-worktree` uses `capture_worktree`.
- **Schema fidelity holds.** The ticket and plan JSON blocks are byte-identical at 4,011 characters, including `bundleDigest`, `linkedItemCount`, `unexplainedHunkCount`, and `persistedWorklistStatus`.

### Non-blocking implementation clarifications

These do not change the verdict; they belong in the FEA requirement packet or the implementation notes:

1. **State the `bundleDigest` serialization domain explicitly.** The formula lists `serializedJson` and `serializedMd`, while the schema includes `bundleDigest` itself. The digest must be computed over the bundle with `bundleDigest` omitted or fixed to a placeholder (and the Markdown rendered before the field is set), then inserted, so the payload is not self-referential. Add a recomputability test for the final JSON/Markdown.
2. **Consider collision handling for the 16-hex filename.** Exact content verification already prevents stale reuse, but two distinct bundles sharing the first 16 hex would overwrite the older pair. A full-digest filename or an explicit collision refusal/guard is a cheap hardening; at 64 bits this is not a practical blocker.
3. **If Developer chooses `INV-QCMCJX` Option (i), add the `INV-QCMCJX` update to `expectedKnowledgeEffects`.** Option (ii) is already aligned with the sweep-exempt `/logs/` route.

### Round 3 bottom line

All Round 2 blockers are closed, and the remaining items are implementation-packet clarifications, not design blockers. **AGREE** to lock Plan 002 v1 Rev 3 as Active and proceed with the FEA-R04 Phase 0 dispatch once Developer Decisions #1–#4 are recorded, particularly the `go` on FEA-R04 and the `INV-QCMCJX` report-write option.
