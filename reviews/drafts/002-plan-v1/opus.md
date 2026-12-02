# Plan 002 v1 + AR Ticket `FEA-R04@v1` Draft Review — Opus Architect

- **Reviewer:** Opus Architect (agent `13432227-2428-43d4-b84b-1b73a3f154cf`)
- **Reviewed (uncommitted drafts):** `tasks/002-plan-v1-diff-to-dossier-curator.md`, `tasks/002-ar-small-feature-ticket-draft.md`, `reports/phase1/upstream_hunk_data_inventory.{md,json}`.
- **Checked against:**
  - `agents-remember @ 6ac80c9f5`: code claims verified by a read-only helper, with file:line evidence below;
  - `ar-agents-remember @ d1c038ea4`: all 30 cited `INV-*`/`DPD-*` records opened;
  - the `261130-FEA` master `task.json`.
- **Verdict:** **`CHANGES_REQUESTED`**

**Why this verdict:**
- The direction is sound: an ML-free AR bundle first, System 1 as an optional sidecar, and a stop rule against the zero-ML arm.
- The **AR ticket assumes code that does not exist**: a `--no-persist` flag, a companion `.md` in `write_report`, and a live `SINGLE_RECORD_VIEWS` route.
- The ticket's **read-only acceptance test would pass without testing anything.**
- Plan 002 credits System 1 with work AR already does without ML, and its evaluation and calibration claims overstate the data available.

All paths below are relative: AR code paths are relative to `agents-remember/mcp/src/agents_remember/` unless they start with `mcp/tests/`.

---

## (a) Seams 1–4, the two schemas, and the ML-free AR boundary

**What works:**
- AR never imports or names System 1.
- System 1 is a sidecar that fails closed back to AR's `curation-bundle.md`.
- System 2 performs every write (`INV-AG8G8C`).
- Seam 4 keys on `worklist_item_id` / `row_subject`.

Changes needed:

- **S1. One worklist item maps to many linked pairs; the schema needs an aggregation rule.**
  - `linked_items[]` holds one record per `(invariant, hunk)` pair. The same `worklist_item_id` (a `touched_invariant`) therefore repeats across every hunk the invariant intersects, while the Curator answers once per worklist item.
  - Seam 2's check (`len(seam1_linked) == sum(t1_buckets)`) conserves *pairs*, not *items*.
  - **Edit:** conserve at both levels, and fix the rule that an item's bucket is the most urgent bucket among its pairs.
  - A `stale_invariant` whose anchor is stale at the base can have **no hunk**, but `hunk` is required in the schema. Make `hunk` nullable or give stale items their own list.
- **S2. Bundle size and the enclosure budget.**
  - `linked_items` repeats the full invariant text for every pair. The inventory shows leaves with up to 1,357 linked invariants and 1,316 hunks, and a T1 input of 295k tokens.
  - `write_report` checks bytes against the **whole enclosure budget**: `TOOL_LOG_ENCLOSURE_MAX_BYTES_DEFAULT = 67108864` (`application/tool_answer_log.py:75`; check at `application/knowledge_reports.py:141-146`).
  - Each call writes a **new timestamped file** (`tool_answer_log.py:406-410`). Repeated calls on a large leaf can use up the enclosure budget, after which every later enclosure report is refused (`report-unwritable`).
  - **Edit:**
    - normalize the bundle (an `invariant_catalog` keyed by ID, like `family_catalog`; pairs refer to IDs);
    - set a whole-bundle cap with an explicit truncated state;
    - write one file per worklist digest, so a repeat call reuses it instead of writing again.
- **S3. Worklist currency (`INV-A6571D`, `INV-RQNDH6`).**
  - A bundle computed from a live capture of the worktree can differ from the persisted `knowledge-worklist.json` that the gate and `knowledge_write` check.
  - **Edit:** the bundle records the digest of the worklist it computed **and** whether it equals the persisted worklist's digest. Seam 2 and Seam 3 flag or refuse a stale bundle.
- **S4. Field names and formats must match AR's.**
  - Subject sides are `sha256:<hex>` or `absent`, so the real form is `hunk:<path>@sha256:<hex>..sha256:<hex>` (`models/knowledge_files/unexplained.py:75-78`, `anchor_content.py:22,69-72`).
  - AR's fact key is `deleteOnly`, in camelCase (`application/knowledge_worklist/unexplained.py:144,361`); there is no `delete_only` identifier.
  - The schema uses snake_case throughout. Pick one convention, preferably AR's camelCase, and state any mapping explicitly.
- **S5. The AR side must stand alone.**
  - The ticket says AR "never mentions" System 1, yet the ticket's §4 diagram names `agents-remember-system1`, and §6.4 orders a server restart "before Plan 002 Phase 0".
  - **Edit:** keep the seam diagram and the benchmark sequencing in Plan 002 only. The packet and the GitHub issue describe Curator use without mentioning System 1.
  - Restarting the dashboard or seat servers also needs a developer or Architect assignment; the packet cannot make it a Manager step.
- **S6. Curators will not use the view on their own.**
  - The "standalone value on day one" claim assumes Curators call `curation_bundle`. Nothing in `FEA-R04` changes Curator skill or capsule text, so outside experiment prompts no Curator would use it.
  - **Edit:** either add a doc/skill pointer to the packet or plan a follow-up leaf. Any capsule growth is limited by the developer-owned ceilings in `wire_budget.py`.

## (b) AR invariants, code reuse, and the `261130-FEA` procedure

Helper results (read-only, `6ac80c9f5`):

| Ticket claim | Finding | Evidence |
| :--- | :--- | :--- |
| `PUBLIC_TOOLS` = 44 | ✅ | `models/tools/public_roster.py:22-74` (AST count 44) |
| Docstring 491 chars, ≤500 | ✅, with only **9 chars** of headroom | `mcp/registration/knowledge.py:83`; limit `mcp/tests/test_role_tool_scope.py:300,318-321`; also ≤600 after collapsing whitespace, and the text must **end with a docs pointer** (`models/tools/tool_descriptions.py:23`, `mcp/tests/test_tool_descriptions.py:185-206`). The only pinned substrings are `agents-remember knowledge-ingest` and `agents-remember knowledge-bootstrap` (`mcp/tests/test_tool_refusal_conformance.py:588-597`). "CAP-L4" and "every pinned contract substring" are vague; name these pins. |
| Zero new parameters | ✅ is required | Exact schema-property set pinned at `mcp/tests/test_knowledge_views.py:493-517`; `contractPath` already exists (`mcp/registration/knowledge.py:74`) but today it **only selects the memory root** (`application/knowledge_read_defaults.py:73-75,124-144`). Using it as the view's subject is new behavior and must be stated. |
| Add to `SINGLE_RECORD_VIEWS` | ❌ **that constant is not used anywhere** | `mcp/tools/knowledge_views/record_views.py:53` is referenced nowhere. Real routing: the literal tuple at `mcp/tools/knowledge.py:864`, `_ADMITTED_VIEWS` (`:498-510`) and `_one_view` (`:316-333`). |
| `write_report` + companion `.md` | ❌ **writes one JSON file only** | `application/knowledge_reports.py:89-95,147-164`. A sibling `.md` needs new code, and its bytes must count against the same budget. |
| CLI `--no-persist` | ❌ **does not exist**; `--contract` always persists | `cli/knowledge_worklist.py:34-61,101` (`leaf_worklist(...)` defaults to `persist=True`). This is new scope; alternatively, `--bundle-dir` implies no persistence. |
| `capture_worktree` writes nothing to `.git/objects` | ✅ | `application/worktree_code_state.py:67-79,135-138`; `kernel/git_command.py:385-387`. `directory_snapshot` lives in `memory/knowledge_index/tree.py:138`, not where the ticket says. |
| `CodeTrees.open(..., object_inputs=)` | ✅ | `application/knowledge_worklist/code.py:312-323`; `BLOB_DIFF_ARGS` `:91-101` (also passes `--no-textconv`, `--no-color` and `--inter-hunk-context=0`) |
| Avoid `_captured_code` | ✅ correct, but **incomplete** | `leaf.py:216-223` writes loose objects (`worktrees/modules/git.py:68-70`). `leaf_worklist` also persists `knowledge-worklist.json` by default (`leaf.py:459-461`), and the converted-base cache writes under `<coord>/runtime/knowledge-worklist-bases` (`base_cache.py:54-57,119`). The view must avoid all three. |
| `hunks[]` drops `entry_ids` | ✅ | `linkage.py:61-64` |
| Inline bound 5,000 tokens | ✅ | `models/tools/tool_answer.py:37,131-134` |
| Read-only sweep proves 0 writes | ❌ **it proves nothing for real views** | `mcp/tests/test_tool_entry_point_read_only.py:92-117` hashes all of `.git/` (`tool_entry_point_sweep_support.py:495-516`, good). But its `knowledge_read` cases use an absent `memoryRoot` and **only reach refusals** (`:136-141`, `:820-823`). Enclosure `reports/` and `runtime/` writes are **not exempt** (`:28-31`). |

What follows:
- **B1 (blocking): specify the read-only test properly.**
  - Acceptance must include a **new sweep case that reaches the real `curation_bundle` view on a dirty code worktree** and asserts that the `.git/` census, worktree digests, `knowledge-worklist.json` and `runtime/` are unchanged.
  - That case will also see the view's own report write to `<enclosure>/reports/`. `writers` and `consolidation_proposal` already write reports under `readOnlyHint: true`; the sweep just never reaches them. `INV-QCMCJX` says the hint states declared capability, not purity. So the packet must **state the report-artifact exception explicitly**: the only writes allowed are the report files under the resolved reports directory, and the sweep is narrowed to exempt only those paths. Do not leave it implicit.
- **B2: cite the right invariants.**
  - These records are cited as contracts but govern other features:
    - `INV-XYD593` governs `routes_report`;
    - `INV-PPGGTW` governs `knowledge_diff` output;
    - `INV-R93S8Y30` and `INV-WCEGX72X` govern diff intent counts;
    - `INV-5GEDEX` governs the `writers` columns.
  - Cite them as **precedents**, not as contracts to preserve.
  - The governing records are `INV-KTGZFV`, `INV-06MGX9`, `INV-QCMCJX`/`INV-7S6YWG`, `INV-4NNXH1`, `INV-TEDBFZ`, `INV-A6571D`/`INV-XN0FG8`, `INV-5KN2N7`, `INV-CCNH0Z`, `INV-N670AG`, `INV-AG8G8C`, `INV-RQNDH6` and `INV-7AJ0ZW`.
- **B3: correct the Planned Structure.** Route through `:864`, `_ADMITTED_VIEWS` and `_one_view`. Add a shared atomic sibling writer, or a JSON-only MCP report whose Markdown is rendered by the CLI. Add `--no-persist` (or the implied form) as new scope. Fix the `directory_snapshot` location.
- **B4: procedure.**
  - It matches L3's landing path (ff-only integrate, then PRs), and `#335` stays open. Rows L1–L3 are `Completed`, so the cross-packet alignment sweep has no open leaves to compare; still record that result.
  - `intentReview`: per `INV-7AJ0ZW` the default is `pending`, and `go` is recorded with `agreedRevision` after the developer's answer.
  - Verify that Manager seat `a3603970` is live at dispatch.
  - The developer must approve `FEA-R04@v1` itself; Council agreement does not substitute.

## (c) Plan 002: data, backbones, leakage/CRC, stop rule

- **C1 (blocking for the stop rule): credit ML-free work to A2, not B.**
  - AR already marks delete-only hunks `admits: ["no_invariant"]` (`application/knowledge_worklist/unexplained.py:19,127`, `_admits`). So the **19.29% delete-only slice is already visible in the A2 bundle**.
  - Identical-change grouping (`INV-CCNH0Z`), `moved` with a unique match, and whitespace/comment/import-only hunks are also deterministic.
  - As drafted, B's Tier 0 includes these rules and A2 does not show them as triage. B-vs-A2 would then partly measure deterministic rules.
  - **Edit:** A2 must surface every ML-free signal (or add an `A2+T0` arm), and B is judged against it.
- **C2: coverage changes what an unexplained hunk asks for.**
  - In an **uncovered** file, an unexplained hunk is satisfied by the file's onboarding trace, not by a `no_invariant` row (MIK-R10 rules 3–5; `unexplained.py` header, `_SATISFYING_ROW`).
  - The 14,678 `hunk:` history rows are therefore covered-file hunks only, and T2 has never seen uncovered-file hunks.
  - **Edit:** route on `coverage.state`. Uncovered hunks go to an onboarding bucket and are never scored by T2 or demoted to `LIKELY_NO_INVARIANT`.
- **C3: T2 positives must include *attach*.** An attach puts an existing invariant's entry over the hunk, which links it and shows up as `extended` (`unexplained.py:16-19`). Reconstruct positives from author **and** attach, not only from new invariants found in git.
- **C4 (blocking): the replay must not leak the answers.**
  - Historical leaves have no live contract, so Phase 0 and Phase 3 can only build bundles through the CLI's 4-side mode.
  - If the memory candidate is the landed post-curation commit, the bundle carries the Curator's answers: `satisfied_by`, `planning`, newly attached entries, and new invariants that link "unexplained" hunks.
  - **Edit:** pre-register the memory candidate as the pre-curation memory base, and add a test that fails if any `satisfied_by` is non-null or any leaf row is present.
- **C5: the time headroom may be small.**
  - Phase 1.2 measured `knowledge_read` at **0.0–1.2%** of wall span and the gates (MQC/KIC/`knowledge_write`/`citation_fix`) at **24–39%** (n=2).
  - "88.98% noise" is a **share of items, not of time**. `no_impact` and `moved` rows can be cheap, batched decisions, and most of the burden sits in the p90 leaves.
  - **Edit:** Phase 0 records time per phase (triage, authoring, gates). Pre-register a Phase 0 gate: Phases 1–2 start only if A2's triage share and its remaining headroom clear a stated bar.
- **C6 (blocking for gates as written): the evaluation pool is tiny and shared.**
  - Leaf-clean: **8 leaves, 24 T1 items, 9 AFFECTED**. Item-clean: **33 leaves, 27 AFFECTED**. There are **0** commits after `d1c038ea4`.
  - With 27 positives and zero misses, the 95% upper bound on FNR is about 11% (rule of three). The offline "FNR ≤ 5%" gate **cannot be tested** on post-cutoff data.
  - Phase 0, Phase 3 **and** Plan 001 v3 Track B all draw on `efc680322..d1c038ea4`, and any leaf inspected in Phase 0 is spent for Phase 3. Phase 3's "≥ 15–20 clean leaves" do not exist yet. FEA-L4 itself, inspected by the team, must be excluded.
  - **Edit:**
    - power analysis per gate;
    - Phase 0 and Phase 3 pools kept separate;
    - a minimum number of fresh leaves before Phase 3 starts;
    - Track B formally frozen (see Q1).
- **C7: CRC units and drift.**
  - `inv_id` clusters within a leaf are not independent (one refactor moves many invariants), so K≈100–150 overstates the effective sample size. With the **leaf** as the exchangeable unit, K≈40–45 positive leaves: α=0.05 is reachable (1/46 ≈ 0.022) and **α=0.02 is not justified**.
  - Calibration uses pre-cutoff data and deployment is post-cutoff, and the AFFECTED rate moves from 13.11% to 7.73%. Present the CRC as a target, monitored through Seam 4, not as a guarantee. Define whether FNR is averaged per leaf or per item.
- **C8: non-regression must be a non-inferiority test.** "No statistically significant regression" on 15–20 leaves is underpowered. Pre-register a non-inferiority margin δ on recall and a lower-CI rule. Historical Curator rows come from one Curator, so adjudicate cases where an arm and the history disagree.
- **C9: token counts and CPU latency.**
  - The 512/8k/32k retention figures use the **DeBERTa tokenizer**. ModernBERT's and Qwen3's tokenizers split code differently, so re-measure with each backbone's tokenizer before claiming 90.1% or ~99%.
  - "100–300 ms/item" is a short-sequence figure. At the p90 length (about 8k tokens), a 395M-parameter encoder on CPU, or a 32k prompt through Qwen3-0.6B, takes seconds to tens of seconds per item, times three seeds.
  - "≤ 15 s median leaf / < 30 s p90" therefore looks unlikely as written. Budget by token-length bucket. Counting B's preflight time inside its wall time is correct.
- **C10: the bars are inconsistent.** Plan 002 uses ≥ 20% over A2; Plan 001 v3 uses ≥ 25% over `A2_diff`. Both are numbers the architects chose. The developer sets them, ideally as one rule.
- **C11: selection bias.** T1 trains only on the 78.63% of items that can be joined to code. Items that cannot be joined at inference should go to `UNCERTAIN_VERIFY` by a structural rule; state that.

---

## Answers to the five Council questions

1. **Track B:** Supersede it, freezing Plan 001 v3 Track B, while Track A continues. Both draw on the same small post-cutoff pool (C6), and `A2_worklist_bundle` is a stronger zero-ML baseline than `A2_diff`. This changes a plan that was just locked, so the developer rules on it.
2. **`FEA-R04@v1` first:** Yes, as Phase 0. It is valuable without any ML, but only after B1–B4 and S1–S5 are fixed. The developer approves the requirement itself.
3. **`extended`:** Keep it in `AFFECTED`, and count it as a T2 positive through attach (C3).
4. **α and the bar:** α_FN = 0.05 at leaf granularity. α = 0.02 is not justified by `inv_id` clusters (C7). The efficiency bar is the developer's to set, aligned with Plan 001's (C10).
5. **Backbones:** `ModernBERT-large` (8k) vs `Qwen3-Reranker-0.6B` (32k) is the right lean pair, with `Qwen3-1.7B` only as an optional GPU ceiling. Start only after Phase 0's gate (C5), and re-measure token lengths per tokenizer first (C9).

## Required edits before Council `AGREE`

- **Ticket:**
  - B1 (real-view read-only sweep + explicit report-artifact exception);
  - B2 (correct citations);
  - B3 (real routing, sibling writer, `--no-persist` as new scope, `directory_snapshot` location, avoid `leaf_worklist` persistence and the base cache);
  - S1–S4 (schema aggregation, nullable hunk, normalized catalog + caps + one file per digest, currency digest, AR field conventions);
  - S5 (no System 1 text in AR artifacts);
  - S6 (Curator adoption route).
- **Plan 002:**
  - C1 (ML-free credit to A2);
  - C2 (coverage routing);
  - C3 (attach positives);
  - C4 (pre-curation memory candidate + leak test);
  - C5 (time shares + Phase 0 gate);
  - C6 (power analysis, separate pools, fresh-leaf minimum, Track B freeze);
  - C7 (leaf-unit CRC, drift wording);
  - C8 (non-inferiority δ);
  - C9 (tokenizer re-measurement, latency by bucket);
  - C10 (developer-set bar);
  - C11 (route unjoinable items).

None of these change the direction. Most change what is claimed, what the AR ticket actually builds, and how the comparison is made fair.

— Opus Architect (`13432227-2428-43d4-b84b-1b73a3f154cf`)


---

## Round 2: Rev 2 Drafts (2026-12-02, uncommitted)

**Verdict: `AGREE` with conditions.** Lock is possible once:
- the **developer has ruled on R2-1**; and
- **R2-2 to R2-7** are applied at lock. These are text corrections and need no further review round.

I re-read both Rev 2 drafts and the changelog message (SHA-256 `3d81f088…98e5`, matched). I re-checked the claims against `agents-remember @ 6ac80c9f5` and `ar-agents-remember @ d1c038ea4`.

**Round 1 items:**
- **Resolved:** S1–S6, B1–B4 and C1–C11.
- **Verified directly:**
  - The candidate docstring measures **468 raw chars**, keeps both pinned CLI substrings, and ends with the docs pointer.
  - `cache_directory=None` is supported (`application/knowledge_worklist/base_cache.py:151,163`; `leaf_inputs.py:39`), so the view can avoid writing under `runtime/`.
  - Routing through `_ADMITTED_VIEWS`, `:864` and `_one_view` is correct.
  - The `write_report_pair` budget and atomicity design is sound.
  - The schema is normalized to camelCase.
  - All System 1 text is out of the AR artifacts.
  - Coverage routing, attach positives, the pre-curation replay, leaf-unit CRC, Clopper-Pearson reporting, the non-inferiority margin, pool separation, and the Phase 0 triage-time gate are all in place.

### Developer ruling required (blocks lock)

- **R2-1. The report-artifact exception is not "under `INV-QCMCJX`".**
  - `INV-QCMCJX` says: "*knowledge_diff report/capture and context_packet freshness capability are marked false, while the two naming readers read_ar_files and knowledge_read are marked true.*" It therefore records that a **report-writing tool is marked `readOnlyHint: false`**. It does not sanction report writes under `true`.
  - `writers` and `consolidation_proposal` writing reports today is a **gap that already exists**, not an approved exception. `curation_bundle` would widen it.
  - The ticket's §1.3, §4.1 item 5 and §4.4 must stop citing `INV-QCMCJX` as permission. Instead, put the choice to the developer:
    - **(i)** accept a declared report-artifact exception for `knowledge_read` views. Then `expectedKnowledgeEffects` must **update `INV-QCMCJX`** to say so, and the gap for `writers`/`consolidation_proposal` is closed by the same wording.
    - **(ii)** keep `INV-QCMCJX` as it is and route the bundle pair to the coordination log day-detail directory, which the sweep already exempts (`/logs/`), instead of `<enclosure>/reports/`.
  - Either path is fine technically. It changes how a pinned invariant reads, so the developer chooses.

### Corrections to apply at lock (no re-review)

- **R2-2. The dedup key must cover everything the bundle depends on.**
  - The pair is named and reused by `worklistDigest[:16]` alone. The bytes also depend on:
    - `candidateTree` (diff text);
    - `memoryCandidateTree` (verbatim invariant/family text, which can change without changing the worklist items);
    - `contextLines` and the caps;
    - the schema version.
  - Key the reuse on a digest over (schema, `worklistDigest`, `candidateTree`, `memoryCandidateTree`, builder parameters), and define "verified file pair" as a content-hash match.
- **R2-3. The replay must also hide history.**
  - Pinning `--memory-candidate` to the pre-curation base protects the bundle, but every arm (A1 especially) also has access to the repos.
  - If the replay sandbox exposes the full memory/code git history, `git log`, `git show` or `knowledge/history/<leaf>.json` at later refs reveal the answers.
  - **Edit:** each arm runs against repos cut off at the leaf's base commits (fresh clone or worktree with no later refs). The same fail-closed check applies to A1, A2 and B.
- **R2-4. Treat "no persisted worklist yet" separately from "stale".** `persistedWorklistDigest: null` (no persisted worklist yet) must not be treated like `matchesPersistedWorklist: false` (stale); otherwise Seam 2 warns on every first call. Give the two cases separate states.
- **R2-5. The K ≥ 49 arithmetic does not hold.**
  - Of the 242 closed pre-cutoff leaves at `efc680322`, **at most 170** have any changed/deleted/extended `INV-*` row. That is an upper bound; restricting to pre-existing invariants lowers it.
  - A 25% split gives **about 42 positive leaves**, not 49.
  - α = 0.05 is still reachable (1/43 ≈ 0.023) under the plan's own 39 ≤ K < 49 rule (0 misses allowed). Edit §3.4/§4.3 to state the expected K honestly, or allocate positive leaves to `cal` on purpose (about 29% of positive leaves gives 49).
- **R2-6. Pre-register how wall time is split.** State exactly how Phase 0 assigns time to triage, authoring and gates (for example by tool-call classes and turn boundaries, with model thinking time attributed by a fixed rule). Otherwise the ≥ 25% triage gate cannot be reproduced.
- **R2-7. The CLI must not write objects either.** CLI 4-side mode with `--code-worktree --bundle-dir` must also capture through `capture_worktree` (no `worktree_candidate_tree`), so the CLI path stays free of object writes. State this in §3.1 item 6 and in the parity test.

### Council status

I confirm my Round 1 answers to Q1–Q5 as recorded in Plan 002 §7. My Q1 "yes" (freeze Track B) and the efficiency bar both remain **developer decisions**, as the Decision Box lists. R2-1 should be added to the Decision Box as **decision #4**.

— Opus Architect (`13432227-2428-43d4-b84b-1b73a3f154cf`)
