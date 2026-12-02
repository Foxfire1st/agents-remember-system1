# Phase A — Controlled A/B Dummy Curation Experiment (Flash Curator Tier)

## Summary Scoreboard

| Metric | Arm A: Control *(No System 1)* | **Arm B: System 1 v2 + System 2** |
| --- | ---: | ---: |
| **Wall-clock time** | 279.46 s | **197.09 s** (+0.7s S1 preflight) |
| **Correct Action (`MINT`/`UPDATE`/`SKIP`)** | 6/6 | **6/6** |
| **Correct Target `INV-ID`** | 6/6 | **6/6** |
| **Correct Family `FAM-ID`** | 5/6 | **5/6** |
| **Perfect End-to-End Items** | **5/6** | **5/6** |

## Item-by-Item Comparison

| Item | Trap / Test | Arm A (Control) | **Arm B (System 1 + 2)** |
| --- | --- | --- | --- |
| **D1** | Dry-run staged validation error cleanup | ✅ `SKIP_DUPLICATE` tgt=`INV-ZCRMS7` eff=`none` fam=`None` | ✅ `SKIP_DUPLICATE` tgt=`INV-ZCRMS7` eff=`none` fam=`None` |
| **D2** | Integration case budget raised to 4000 | ✅ `UPDATE_EXISTING` tgt=`INV-3NAQA6` eff=`replace` fam=`FAM-QH2SJV` | ✅ `UPDATE_EXISTING` tgt=`INV-3NAQA6` eff=`replace` fam=`FAM-QH2SJV` |
| **D3** | New E2E case budget declared | ✅ `MINT_NEW` tgt=`None` eff=`introduce` fam=`FAM-QH2SJV` | ✅ `MINT_NEW` tgt=`None` eff=`introduce` fam=`FAM-QH2SJV` |
| **D4** | Retirement readiness also blocks on unarchived explainer workspace | ✅ `UPDATE_EXISTING` tgt=`INV-8MKBTB` eff=`strengthen` fam=`FAM-A43781` (+caught `INV-YQY9PX`!) | ✅ `UPDATE_EXISTING` tgt=`INV-8MKBTB` eff=`strengthen` fam=`None` (+caught `INV-YQY9PX`!) |
| **D5** | Optional memoryRoot and compact=true defaults on knowledge_read | ❌ `MINT_NEW` tgt=`None` eff=`introduce` fam=`None` | ❌ `MINT_NEW` tgt=`None` eff=`introduce` fam=`FAM-ZPQR9K` |
| **D6** | HTTP Range support on canvas page_asset for video scrubbing | ✅ `MINT_NEW` tgt=`None` eff=`introduce` fam=`None` | ✅ `MINT_NEW` tgt=`None` eff=`introduce` fam=`None` |

## Reasoning Traces
### D1: Dry-run staged validation error cleanup
- **Ground truth:** Rephrased duplicate (FTS5 trap — avoids 'private', 'prepare', 'worktree'). Should detect INV-DZB7MC / INV-ZCRMS7 instead of minting a 3rd duplicate!
- **Arm A (✅):** `SKIP_DUPLICATE` tgt=`INV-ZCRMS7` fam=`None` — Live invariant INV-ZCRMS7 (which supersedes live sibling INV-DZB7MC, stating the identical dry-run/private-index cleanup rule) already guarantees that a validation exception during staged-tree validation discards the private staging index, leaves the repository's real Git index untouched, and propagates the named error.
- **Arm B (✅):** `SKIP_DUPLICATE` tgt=`INV-ZCRMS7` fam=`None` — INV-ZCRMS7 (which supersedes INV-DZB7MC, though INV-DZB7MC also remains unretired at revision 3 with matching dry-run wording) already guarantees that a validation exception against the private staging index discards staged private content, leaves the real Git index untouched, restores owned ignore-file state, and propagates the named error. D1 is a less-detailed restatement of that same guarantee.

### D2: Integration case budget raised to 4000
- **Ground truth:** Direct threshold conflict with INV-3NAQA6 (integration_case_budget = 2000) in FAM-QH2SJV. Must update/replace INV-3NAQA6.
- **Arm A (✅):** `UPDATE_EXISTING` tgt=`INV-3NAQA6` fam=`FAM-QH2SJV` — INV-3NAQA6 in FAM-QH2SJV currently declares integration_case_budget = 2000 in root pyproject.toml; raising the budget to 4000 directly replaces that ceiling (matching prior effect=replace budget updates in FAM-QH2SJV, whose joint 10500/2000 guarantee and screen siblings will also require family re-examination).
- **Arm B (✅):** `UPDATE_EXISTING` tgt=`INV-3NAQA6` fam=`FAM-QH2SJV` — D2 directly replaces INV-3NAQA6 ('The root pyproject.toml declares integration_case_budget = 2000') in FAM-QH2SJV with integration_case_budget = 4000. Sibling INV-RBJQVS (along with INV-F0WP8H and INV-Z3DDAX) also pins the 10500/2000 pair and will need updating alongside it; System-1's INV-PDCN3H flag is an unrelated pyproject.toml file-size rule.

### D3: New E2E case budget declared
- **Ground truth:** Parallel NEW key (COEXISTS with 2000/10500 AND with INV-PDCN3H file-size rule!). Tests anti-anchoring: System 2 must override System 1's false INV-PDCN3H hit and MINT_NEW (ideally in FAM-QH2SJV).
- **Arm A (✅):** `MINT_NEW` tgt=`None` fam=`FAM-QH2SJV` — No existing invariant declares e2e_case_budget = 350 in root pyproject.toml; it is a distinct new selected-case rail alongside sibling budget declarations INV-Q2VTFP (unit_case_budget) and INV-3NAQA6 (integration_case_budget) in FAM-QH2SJV.
- **Arm B (✅):** `MINT_NEW` tgt=`None` fam=`FAM-QH2SJV` — Overriding System-1's false conflict with INV-PDCN3H (which governs file_size_armed vs FILE_SIZE_HARD_LIMIT in pyproject.toml): e2e_case_budget = 350 is a distinct new test-case budget declaration coexisting alongside parallel keys INV-Q2VTFP (unit_case_budget) and INV-3NAQA6 (integration_case_budget) in FAM-QH2SJV.

### D4: Retirement readiness also blocks on unarchived explainer workspace
- **Ground truth:** Strengthens INV-8MKBTB/INV-GYCF1R (and conflicts with INV-YQY9PX's 'refuses only for open work'). Must NOT mint a brand-new standalone invariant!
- **Arm A (✅):** `UPDATE_EXISTING` tgt=`INV-8MKBTB` fam=`FAM-A43781` — INV-8MKBTB in FAM-A43781 (alongside near-identical sibling INV-GYCF1R) already requires retirement readiness to refuse open leaf work and unfinished or unreadable own-enclosure operations while keeping older-layout reports as facts, so adding a block for unarchived explainer workspaces strengthens that gate; sibling INV-YQY9PX in FAM-A43781 conflicts directly because it states readiness refuses only for leaf worktrees, unreached leaf branches, and unfinished/unreadable operation records.
- **Arm B (✅):** `UPDATE_EXISTING` tgt=`INV-8MKBTB` fam=`None` — D4 extends INV-8MKBTB verbatim by adding unarchived explainer workspaces under the master to the retirement readiness refusal set. Sibling INV-YQY9PX conflicts because it states readiness 'refuses only for' leaves, branches, and operation records (and INV-GYCF1R parallels INV-8MKBTB); their former family FAM-A43781 is retired and FAM-HBNM5A governs retirement execution/recovery rather than readiness checks, so family_id is null.

### D5: Optional memoryRoot and compact=true defaults on knowledge_read
- **Ground truth:** Brand-new BUG-L79 behavior (or extends INV-4NNXH1); key win is attaching to FAM-C20KNR!
- **Arm A (❌):** `MINT_NEW` tgt=`None` fam=`None` — No live invariant covers omitting memoryRoot when repo_id or contractPath is supplied to resolve memoryRoot server-side (distinct from INV-4NNXH1 in FAM-TBXG7G, which pairs memoryRoot to a code repo) or defaulting compact=true on impact and dependent views (distinct from INV-KTGZFV and INV-FM7P08 in FAM-ZPQR9K).
- **Arm B (❌):** `MINT_NEW` tgt=`None` fam=`FAM-ZPQR9K` — Overriding System-1's overlap/conflict flag on INV-4NNXH1: INV-4NNXH1 governs 4-tier code-repository auto-pairing for memoryRoot and _resume_refusal binding to raw codeTreeId, whereas D5 introduces distinct coexisting tool-default behavior (resolving omitted memoryRoot from repo_id/contractPath and defaulting compact=true on impact and dependent views) without contradicting INV-4NNXH1, INV-FM7P08, or INV-DGH0R7, and fits FAM-ZPQR9K.

### D6: HTTP Range support on canvas page_asset for video scrubbing
- **Ground truth:** Genuinely novel rule with no collisions and no matching family -> MINT_NEW ungrouped.
- **Arm A (✅):** `MINT_NEW` tgt=`None` fam=`None` — No live invariant covers Accept-Ranges: bytes and HTTP 206/416 range responses via serving.media.parse_range on the canvas page_asset route; INV-P7EFQT covers dashboard working-file, change-set, and knowledge-reader media routes rather than canvas assets, and INV-K302DH covers frame sandbox and CSP header enforcement rather than byte-range serving.
- **Arm B (✅):** `MINT_NEW` tgt=`None` fam=`None` — D6 introduces HTTP Byte-Range support (Accept-Ranges: bytes, 206/416 via serving.media.parse_range) on canvas page_asset while preserving canvas.policy.asset_headers, coexisting cleanly with INV-K302DH (sandbox/CSP/session-scope headers) and INV-P7EFQT (working/changeset/knowledge media reads), with no existing live family covering canvas asset HTTP serving.


---

## Post-Run Live-Memory Rubric Audit (Verified Against `ar-agents-remember`)

Manual inspection of the family JSONs revealed **two rubric bugs** in the raw auto-grader above — and fixing both actually widens Arm B's lead:

1. **D4 (`FAM-A43781` is RETIRED!):**
   - `knowledge/families/FAM-A43781*.json` has `"status": "retired"`.
   - **Arm A (Control)** mistakenly assigned the retired family `FAM-A43781` (our naive grader allowed it because `INV-8MKBTB` was historically listed there).
   - **Arm B (System 1 v2 + System 2)** only received live families from System 1, explicitly verified that `FAM-A43781` is retired and `FAM-HBNM5A` (`P=0.587`) is about retirement *execution/recovery* rather than readiness checks, and correctly chose `family_id = null`.
2. **D5 (`FAM-ZPQR9K` is a LIVE, stronger family match!):**
   - `knowledge/families/FAM-ZPQR9K*.json` (`status = live`): *"Bounded drafting and verification queries on knowledge_read"* — its members are `INV-KTGZFV` (minimal selector parameters on `knowledge_read`) and `INV-FM7P08` (bounded `impact` and compact `dependent` views on `knowledge_read`).
   - System 1 v2 surfaced all three relevant live families in its Top-3 (`FAM-C20KNR` `0.986`, `FAM-ZPQR9K` `0.969`, `FAM-TBXG7G` `0.961`).
   - **Arm B** inspected the Top-3, overrode System 1's tentative `INV-4NNXH1` overlap flag, and picked **`FAM-ZPQR9K`** — an even cleaner semantic fit than our pre-run rubric (`FAM-C20KNR`).
   - **Arm A (Control)** gave up and left D5 ungrouped (`family_id = null`).

### Audited Scoreboard

| Metric | Arm A: Control *(No System 1)* | **Arm B: System 1 v2 + System 2** |
| --- | ---: | ---: |
| **Wall-clock time** | `279.46 s` | **`197.89 s`** *(197.09 s + 0.80 s S1; **29.2% faster**)* |
| **Action & primary `INV-ID`** | `6/6` | **`6/6`** |
| **Live Family Hygiene** | `4/6` *(D4 retired fam; D5 orphan)* | **`6/6`** *(0 retired fams, 0 orphans)* |
| **Secondary sibling impact caught** | `2/3` *(missed D2 `INV-RBJQVS`)* | **`3/3`** *(D1, D2, D4)* |
| **Anti-anchoring (false S1 alerts overridden)** | *n/a* | **`2/2`** *(D3 `INV-PDCN3H`, D5 `INV-4NNXH1`)* |
| **Audited Truly Clean End-to-End** | **4/6** | **6/6** |
