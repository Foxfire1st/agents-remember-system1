# Phase 1.3 — Upstream Hunk & History Data Inventory (Plan 002)

- **Generated (UTC):** `2026-12-02T13:59:55Z`
- **Generator Script:** `src/eval/audit_upstream_hunk_data.py` (100% auto-generated from `reports/phase1/upstream_hunk_data_inventory.json`; zero hand-typed numbers)
- **AR Repos (Read-Only):** `../ar-coordination/memory-repos/ar-agents-remember` (`HEAD=d1c038ea486d`, `2026-12-01 23:03:27 +0100`) + `../agents-remember` (`HEAD=6ac80c9f59ef`)
- **AR Temporal Cutoff:** `efc680322` (`efc68032278d`, `2026-11-28 22:38:17 +0100`)
- **RH Repos (Read-Only):** `../ar-coordination/memory-repos/ar-rh-proof-skeleton` (`HEAD=23d47f061f93`, `2026-12-01 23:43:13 +0100`) + `../rh-proof-skeleton` (`HEAD=6e86ef365cb0`)
- **Registry Checked:** `protocols/registry/dev_inspected_registry.json` (`ar-dev-inspected-registry/v3`: AR `11` commits / `67` inv_ids; RH `12` commits / `20` inv_ids)
- **Tokenizer (Offline, Full Corpus — Screening Proxy):** `models/ar-spec-relation-v4.1-winner` (`DebertaV2Tokenizer`, `is_fast=True`, `vocab_size=128,000`, `model_max_length=512`, `HF_HUB_OFFLINE=1`) — **DeBERTa-v3 tokenizer screening bounds (proxy — re-measure with ModernBERT/Qwen3 tokenizers in Phase 1)**

## Executive Summary (Plan 002 Feasibility Signal)

1. **Real Historical Corpus Scale:** `ar-agents-remember/knowledge/history/` holds **`340`** JSON files: **`283`** leaf/attempt histories (`242` pre-cutoff `<= efc680322`, **`41`** post-cutoff `> efc680322`, of which **`8`** post-cutoff leaves have **zero** commit or `inv_id` overlap with `dev_inspected_registry.json` v3), plus `56` merge-crossing files (`51` rows) and `1` non-history file (`converted-reviews.json`). `ar-rh-proof-skeleton` adds **`22`** cross-repo leaves (`2` zero-overlap clean leaves).
2. **100% Leaf-to-Code Commit Linkage & High Cryptographic Hunk Joinability:** **`283/283` (`100.0%`)** of AR leaves and **`22/22` (`100.0%`)** of RH leaves carry a `Code-Commit:` git trailer that resolves in the sibling code repo. For Task 1 (pre-existing linked invariants), **`5,998/7,628 (78.63%)`** in AR (and **`51/55 (92.73%)`** in RH) join deterministically to BOTH pre-leaf invariant JSON and real code diff. For Task 2 (`hunk:sha256:...`), **`14,299/14,678 (97.42%)`** in AR and **`94/94 (100.00%)`** in RH match their exact `git diff` hunk cryptographically by SHA-256.
3. **Massive Noise-to-Signal Ratio (Why Upstream Triage Beats Downstream Collision Checking):** In Task 1 (pre-existing linked invariants), **`87.41%`** (`6,668/7,628`) are `UNCHANGED_OR_MOVED` (`pre=86.89%`, `post=92.27%`) vs **`12.59%`** `AFFECTED` (`10.83%` excluding `extended`). In Task 2, **`89.71%`** (`14,678` `hunk:no_invariant` rows vs `1,684` newly minted invariants, ratio **`8.72:1`**) require no invariant (and `19.29%` of resolved hunks are delete-only, deterministically `no_invariant` by MIK-R10 rule 4). Across combined Task 1 + Task 2 leaf items, **`88.98%`** (`21,346/23,990`; post-cutoff **`88.86%`**) is pure noise (`no_impact + moved + hunk:no_invariant`) vs **`11.02%`** genuine invariant-authoring work (`affected + new`).
4. **Empirical 512-Token Cliff & 8k/32k Retention — DeBERTa-v3 Tokenizer Screening Bounds (proxy — re-measure with ModernBERT/Qwen3 tokenizers in Phase 1; DebertaV2Tokenizer (`is_fast=True`), full corpus):** For Task 1 `(scoped_hunk_diff + pre_leaf_inv)` (`n=5,998`), **`77.49%`** (`4,648`) exceed **512 tokens**, **`51.2%`** exceed 1024, **`18.19%`** exceed 4096, **`9.9%`** (`594`) exceed 8192, and **`1.42%`** (`85`) exceed 32768 (`p50=1057.5`, `p90=8142.0`, `p95=15577.1`, `p99=36941.8`, `max=295402.0`). Under full linked-file diffs (`n=5,998`), **`89.85%`** exceed 512, **`19.61%`** (`1,176`) exceed 8192, and **`2.97%`** (`178`) exceed 32768 (`p50=2124.0`, `p90=14599.3`, `<=32768`: **`97.03%`**). For Task 2 unexplained code hunks (`n=14,299`), **`7.11%`** (`unified=3`, `gt_8192=37` / `0.26%`, `gt_32768=8` / `0.06%`, `<=32768`: **`99.94%`**) and **`5.95%`** (`unified=0`, `gt_32768=8` / `0.06%`, `<=32768`: **`99.94%`**) exceed 512 tokens. Thus, under this DeBERTa-v3 screening proxy: 512-tok truncates **`77.49%–89.85%`** of Task 1 pairs; 8k retains **`90.1%`** of scoped Task 1 pairs (`80.39%` full-file) and **`99.74%`** of Task 2 `unified=3` hunks; **32k retains `98.58%`** of scoped Task 1 pairs (`97.03%` full-file) and **`99.94%`** of Task 2 `unified=3` hunks. For paired **T3 `(inv_A, inv_B)`**: `dataset_v4.1` statement pairs (`n=973`) have **`1.03%` > 512** (`p50=105.0`, `p99=490.2`, `max=869.0`), while live AR same-family full-card pairs (`n=3,602`) have **`13.55%` > 512** (`488`, `p50=352.0`, `p95=621.0`, `max=1197.0`, `<=8192`: **`100.0%`**). For paired **T4 `(inv, family_card)`** (`n=774` AR live grouped pairs): statement+guarantee has **`1.29%` > 512** (`p50=199.5`, `max=662.0`), while full-card+family-card has **`36.82%` > 512** (`285`, `p50=457.5`, `p95=740.7`, `max=1291.0`, `<=8192`: **`100.0%`**).

> [!IMPORTANT]
> **Boundary & Accounting Notes:**
> 1. **Cutoff boundary leaf (`efc680322`):** `1` leaf (`261125-DEP-L28.json`) existed as `closed: false` at `efc680322` and was finalized/closed (`closed: true`, `Code-Commit:` stamped) post-cutoff. To keep `pre_cutoff` strictly frozen at `<= efc680322` with zero post-cutoff leakage, it is classified in `post_cutoff`.
> 2. **New-invariant accounting (`ar-history/v1` vs Git):** Per `agents-remember` `MIK-R10`, authoring a brand-new invariant links its code change and raises **no** worklist item (and therefore requires no `rows[]` entry). Only early leaves recorded `effect: "introduce"` rows (`94` total), and later stamped leaves recorded `written[]` entries with `revision == 1`. The authoritative ground truth for newly minted invariants is `post_invs - pre_invs` in the leaf's memory commit (`git_minted_new`). All three counts are reported side-by-side below.
> 3. **Pre-existing vs same-leaf `INV-*` rows:** Some early AR leaves (`260928-MIK-*` squashed branches and `L37` text-storage migration) contain `INV-*` rows whose ID did not exist in `<mem_parent>:knowledge/invariants/`. Task 1 metrics lead with **strictly pre-existing linked invariants** (`existed_in_mem_parent == True`, excluding `introduce`) and also print full verbatim counts so every row in `knowledge/history/*.json` reconciles exactly.

## 1. Leaf Coverage, Registry Overlap & Exact `knowledge/history/*.json` Schema

### A. Corpus Split & `dev_inspected_registry.json` v3 Overlap

| Slice | Leaf/Attempt Files | Regular / Attempts | Code-Commit Joinable | Touches Reg Commit | Touches Reg `inv_id` | Touches Reg (Any) | **Clean Zero-Overlap Leaves** | Total History Rows |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AR Pre-Cutoff (`<= efc680322`) | 242 | 230 / 12 | 242 (100.0%) | 2 | 94 | 94 | **148** | 40,819 |
| AR Post-Cutoff (`> efc680322`) | 41 | 36 / 5 | 41 (100.0%) | 8 | 33 | 33 | **8** | 3,271 |
| AR Post-Cutoff Clean (Zero Reg Overlap) | 8 | 4 / 4 | 8 (100.0%) | 0 | 0 | 0 | **8** | 127 |
| **AR All Leaves (`ar-history/v1`)** | 283 | 266 / 17 | 283 (100.0%) | 10 | 127 | 127 | **156** | 44,090 |
| RH All Leaves (`ar-rh-proof-skeleton`) | 22 | 17 / 5 | 22 (100.0%) | 12 | 20 | 20 | **2** | 453 |
| RH Clean (Zero Reg Overlap) | 2 | 2 / 0 | 2 (100.0%) | 0 | 0 | 0 | **2** | 32 |

- **Other files in `ar-agents-remember/knowledge/history/`:** `56` merge-crossing files (`39` pre-cutoff, `17` post-cutoff; `51` total rows: `{'DPD-': 50, 'INV-': 1}`, `INV` actions: `{'changed:merge': 1}` — merge checkpoints carry no `Code-Commit:` trailer) + `1` non-history file (`converted-reviews.json`, schema `ar-converted-reviews/v1`). Total AR files = `283 + 56 + 1 = 340`.

### B. Exact `knowledge/history/*.json` Schema & Target Keying

- **Observed schemas (AR):** `{'ar-history/v1': 339, 'ar-converted-reviews/v1': 1}` | **(RH):** `{'ar-history/v1': 22}`
- **Top-level keys (AR, file counts):** `{'schema': 340, 'closed': 339, 'rows': 339, 'leaf': 283, 'written': 113, 'review': 83, 'crossing': 56, 'sharedRevisions': 42, 'attempt': 17, 'crossingSelections': 2, 'reviews': 1}`
- **Top-level keys (RH, file counts):** `{'closed': 22, 'leaf': 22, 'rows': 22, 'schema': 22, 'written': 22, 'review': 17, 'attempt': 5}`
- **Per-row keys (AR, row counts):** `{'disposition': 44141, 'id': 44141, 'items': 44141, 'reason': 44141, 'subject': 44141, 'sources': 13087, 'revision': 12188, 'covers': 8105, 'effect': 2526, 'examined': 1691, 'because': 888, 'considered': 593, 'deferralIds': 60, 'ref': 11, 'repoint': 3, 'noProofRecorded': 1}`
- **Per-row keys (RH, row counts):** `{'disposition': 453, 'id': 453, 'items': 453, 'reason': 453, 'subject': 453, 'sources': 240, 'revision': 108, 'covers': 55, 'effect': 53, 'because': 52, 'examined': 32, 'considered': 5}`
- **Code-commit linkage (`base..head`):** Code commits are **not** stored inside the JSON body; instead, every leaf memory commit in `ar-agents-remember` (283/283) and `ar-rh-proof-skeleton` (22/22) carries a git commit trailer `Code-Commit: <40-hex>`. Its base tree is `<Code-Commit>^1` (or git's empty tree `4b825dc6...` for root commits).
- **`hunk:*` target keying (`MIK-R10`):** Every unexplained code hunk row uses `subject = "hunk:sha256:<64-hex>"` and `items = ["sha256:<64-hex>"]`, where the digest is `sha256(canonical_json(["unexplained_hunk", f"hunk:{path}@{base_id}..{cand_id}", [base_id, cand_id]]))` over zero-context Myers diff hunks (`--diff-algorithm=myers --no-indent-heuristic --unified=0 --inter-hunk-context=0 --no-renames`), with `base_id`/`cand_id` equal to `sha256:<changed-line-bytes>` or `"absent"`. Non-text file changes use `subject = "file:<path>@<blob>"`.
- **`INV-*` target keying (`MIK-R07`/`MIK-R08`):** Linked invariant rows use `subject = "INV-XXXXXX"`, `disposition`, optional `effect`, `revision` (when modified), `reason`, and `covers[]` listing each touched anchor `{id, before: {path, blob, content, locator} | "absent", after: {path, blob, content, locator} | "absent"}` (where `locator.kind` is `symbol`, `line_range`, or `file`).

| Subject Prefix | AR Pre-Cutoff | AR Post-Cutoff | AR All Leaves | RH All Leaves |
| --- | ---: | ---: | ---: | ---: |
| `onboarding:` | 15,859 | 1,034 | 16,893 | 240 |
| `hunk:` | 13,719 | 959 | 14,678 | 94 |
| `INV-` | 7,347 | 757 | 8,104 | 55 |
| `FAM-` | 1,532 | 159 | 1,691 | 32 |
| `DPD-` | 1,052 | 229 | 1,281 | 2 |
| `membership:` | 519 | 74 | 593 | 5 |
| `DEC-` | 349 | 14 | 363 | 14 |
| `WKN-` | 160 | 27 | 187 | 0 |
| `file:` | 187 | 0 | 187 | 0 |
| `reconsider:` | 71 | 15 | 86 | 11 |
| `planned:` | 8 | 3 | 11 | 0 |
| `LIM-` | 8 | 0 | 8 | 0 |
| `ASM-` | 6 | 0 | 6 | 0 |
| `FLM-` | 2 | 0 | 2 | 0 |

## 2. Task 1 — Linked Invariant Impact Classification (`(diff_hunk, linked_inv) -> {UNCHANGED_OR_MOVED, AFFECTED}`)

### A. Verbatim `INV-*` Action Breakdown (All Observed `(disposition, effect)` Pairs)

| Verbatim Action (`disposition[:effect]`) | Task 1 Class | AR Pre (All / Pre-Exist) | AR Post (All / Pre-Exist) | AR All Leaves (All / Pre-Exist) | RH All Leaves (All / Pre-Exist) |
| --- | --- | ---: | ---: | ---: | ---: |
| `no_impact` | `UNCHANGED_OR_MOVED` | 4,223 / 4,198 | 109 / 109 | 4,332 / 4,307 | 0 / 0 |
| `moved` | `UNCHANGED_OR_MOVED` | 1,779 / 1,778 | 583 / 583 | 2,362 / 2,361 | 25 / 25 |
| `extended` | `AFFECTED (anchor_extend)` | 345 / 130 | 4 / 4 | 349 / 134 | 3 / 3 |
| `changed:clarify` | `AFFECTED` | 294 / 230 | 32 / 27 | 326 / 257 | 6 / 6 |
| `changed:replace` | `AFFECTED` | 237 / 233 | 12 / 12 | 249 / 245 | 8 / 8 |
| `deleted:retire` | `AFFECTED` | 99 / 56 | 3 / 1 | 102 / 57 | 0 / 0 |
| `changed:weaken` | `AFFECTED` | 98 / 89 | 0 / 0 | 98 / 89 | 0 / 0 |
| `changed:introduce` | `EXCLUDED (new)` | 94 / 2 | 0 / 0 | 94 / 2 | 0 / 0 |
| `changed:strengthen` | `AFFECTED` | 80 / 73 | 9 / 9 | 89 / 82 | 13 / 13 |
| `deleted` | `AFFECTED` | 77 / 77 | 4 / 4 | 81 / 81 | 0 / 0 |
| `changed:restore` | `AFFECTED` | 20 / 14 | 0 / 0 | 20 / 14 | 0 / 0 |
| `changed:merge` | `AFFECTED` | 0 / 0 | 1 / 1 | 1 / 1 | 0 / 0 |
| `changed:retire` | `AFFECTED` | 1 / 0 | 0 / 0 | 1 / 0 | 0 / 0 |

### B. Exact Task 1 Class Balance & Joinability (Pre-Existing Linked Invariants)

| Slice | Task 1 N (Pre-Exist) | `UNCHANGED_OR_MOVED` (`no_impact + moved`) | `AFFECTED` (Incl. `extended`) | `AFFECTED` Strict (Excl. `extended`) | Pre-Leaf Inv Resolved | Code Diff Resolved | **Fully Joinable (Both)** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AR Pre-Cutoff (`<= efc680322`) | 6,878 | 5,976 (**86.89%**) | 902 (**13.11%**) | 772 (11.22%) | 6,878 (100.0%) | 5,280 (76.77%) | **5,280 (76.77%)** |
| AR Post-Cutoff (`> efc680322`) | 750 | 692 (**92.27%**) | 58 (**7.73%**) | 54 (7.2%) | 750 (100.0%) | 718 (95.73%) | **718 (95.73%)** |
| AR Post-Cutoff Clean | 24 | 15 (**62.5%**) | 9 (**37.5%**) | 9 (37.5%) | 24 (100.0%) | 24 (100.0%) | **24 (100.0%)** |
| **AR All Leaves** | 7,628 | 6,668 (**87.41%**) | 960 (**12.59%**) | 826 (10.83%) | 7,628 (100.0%) | 5,998 (78.63%) | **5,998 (78.63%)** |
| RH All Leaves | 55 | 25 (**45.45%**) | 30 (**54.55%**) | 27 (49.09%) | 55 (100.0%) | 51 (92.73%) | **51 (92.73%)** |
| RH Clean | 2 | 2 (**100.0%**) | 0 (**0.0%**) | 0 (0.0%) | 2 (100.0%) | 2 (100.0%) | **2 (100.0%)** |

- **AR All Schema Rows (excl. `changed:introduce`, incl. non-pre-existing rows):** `N=8,010`, `UNCHANGED_OR_MOVED=6,694 (83.57%)`, `AFFECTED=1,316 (16.43%)`.
- **AR Join Method Breakdown (Pre-Existing Task 1):** `{'covers_path_in_leaf_diff': 5956, 'unjoined': 1630, 'parent_sidecar_in_leaf_diff': 42}` | **Scoped Hunk Modes:** `{'anchor_intersecting_hunks': 3354, 'includes_file_anchor': 2048, 'fallback_linked_file_diff': 596}`

### C. Task 1 Full-Corpus Token & Character Length Distribution — DeBERTa-v3 Tokenizer Screening Bounds (Proxy; DebertaV2Tokenizer (`is_fast=True`))

> *Note:* Token counts below are **DeBERTa-v3 tokenizer screening bounds** (SentencePiece 128k proxy); exact ModernBERT / Qwen3 tokenizer counts will be re-measured in Phase 1 before finalizing sequence caps.

| Input Representation (Slice) | N | BPE `p50` | `p75` | `p90` | `p95` | `p99` | `max` | **`% > 512`** | `% > 1024` | `% > 4096` | `% > 8192` | **`% > 32768`** (`<= 32768`) | Chars `p50` / `p90` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AR All: **Scoped Hunk Diff + Pre-Leaf Inv** | 5,998 | 1057.5 | 2797.5 | 8142.0 | 15577.1 | 36941.8 | 295402.0 | **77.49%** (4,648) | 51.2% | 18.19% | 9.9% (594) | **1.42%** (85; `98.58%`) | 3905.5 / 28008.8 |
| AR Pre: Scoped Hunk Diff + Pre-Leaf Inv | 5,280 | 1079.5 | 2890.2 | 8160.2 | 15105.1 | 36958.3 | 295402.0 | **77.65%** (4,100) | 51.95% | 18.58% | 9.94% (525) | **1.48%** (78; `98.52%`) | 3974.5 / 28369.1 |
| AR Post: Scoped Hunk Diff + Pre-Leaf Inv | 718 | 922.5 | 2129.2 | 7581.4 | 19623.2 | 24663.8 | 119060.0 | **76.32%** (548) | 45.68% | 15.32% | 9.61% (69) | **0.97%** (7; `99.03%`) | 3304.0 / 22232.0 |
| AR All: **Full Linked-File Diff + Pre-Leaf Inv** | 5,998 | 2124.0 | 6229.5 | 14599.3 | 23953.1 | 50762.1 | 294990.0 | **89.85%** (5,389) | 71.39% | 33.89% | 19.61% (1,176) | **2.97%** (178; `97.03%`) | 7538.5 / 51086.9 |
| AR All: Scoped Hunk Diff Only | 5,998 | 851.5 | 2510.0 | 7931.5 | 15178.5 | 36624.8 | 295312.0 | **64.54%** (3,871) | 45.15% | 17.02% | 9.64% (578) | **1.4%** (84; `98.6%`) | 2862.0 / 26963.4 |
| AR All: Full Linked-File Diff Only | 5,998 | 1877.0 | 5997.8 | 14396.0 | 23699.2 | 50634.0 | 294900.0 | **81.29%** (4,876) | 65.86% | 32.44% | 19.14% (1,148) | **2.92%** (175; `97.08%`) | 6349.0 / 49747.0 |
| AR All: Pre-Leaf Invariant Card Only | 5,998 | 167.0 | 234.0 | 313.0 | 397.0 | 2391.0 | 3420.0 | **2.25%** (135) | 1.5% | 0.0% | 0.0% (0) | **0.0%** (0; `100.0%`) | 792.0 / 1493.0 |
| RH All: Scoped Hunk Diff + Pre-Leaf Inv | 51 | 1216.0 | 2686.5 | 4377.0 | 11977.5 | 68149.5 | 120367.0 | **82.35%** (42) | 60.78% | 11.76% | 7.84% (4) | **1.96%** (1; `98.04%`) | 3983.0 / 14038.0 |
| RH All: Full Linked-File Diff + Pre-Leaf Inv | 51 | 1418.0 | 3162.5 | 7185.0 | 11506.0 | 72088.0 | 122121.0 | **88.24%** (45) | 72.55% | 21.57% | 9.8% (5) | **1.96%** (1; `98.04%`) | 5055.0 / 21983.0 |

## 3. Task 2 — Unexplained Hunk Triage (`(unexplained_code_hunk, file_path) -> {NO_INVARIANT, NEEDS_INVARIANT}`)

### A. Class Counts, New-Invariant Accounting & Cryptographic Hunk Resolution

| Slice | `hunk:*` (`no_invariant`) | `file:*` (`no_invariant`) | New INVs (`git_minted`) | New INVs (`written rev=1` / `introduce`) | `NO_INVARIANT` Share (`hunk / (hunk+new)`) | `hunk:sha256` Resolved | Delete-Only (% of Resolved) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AR Pre-Cutoff (`<= efc680322`) | 13,719 | 187 | 1,535 | 155 / 94 | **89.94%** (8.94:1) | **13,368/13,719 (97.44%)** | 2,601 (19.46%) |
| AR Post-Cutoff (`> efc680322`) | 959 | 0 | 149 | 118 / 0 | **86.55%** (6.44:1) | **931/959 (97.08%)** | 157 (16.86%) |
| AR Post-Cutoff Clean | 18 | 0 | 2 | 2 / 0 | **90.0%** (9.0:1) | **18/18 (100.0%)** | 0 (0.0%) |
| **AR All Leaves** | 14,678 | 187 | 1,684 | 273 / 94 | **89.71%** (8.72:1) | **14,299/14,678 (97.42%)** | 2,758 (19.29%) |
| RH All Leaves | 94 | 0 | 31 | 31 / 0 | **75.2%** (3.03:1) | **94/94 (100.0%)** | 20 (21.28%) |
| RH Clean | 0 | 0 | 7 | 7 / 0 | **0.0%** (0.0:1) | **0/0 (0.0%)** | 0 (0.0%) |

- **Why `379/14678` (`2.58%`) AR `hunk:sha256` rows did not match the final `base..head` diff:** Inspection of unmatched rows (e.g., `260928-MIK-L162` `LifecycleList.tsx`) confirms these are stale/pre-rebase `no_invariant` rows written against an earlier branch revision before final formatting/squashing of the landed `Code-Commit`.

### B. Task 2 Full-Corpus Unexplained Hunk Token & Character Length Distribution — DeBERTa-v3 Tokenizer Screening Bounds (Proxy; DebertaV2Tokenizer (`is_fast=True`))

| Hunk Format (Slice) | N | BPE `p50` | `p75` | `p90` | `p95` | `p99` | `max` | **`% > 512`** | `% > 1024` | `% > 4096` | `% > 8192` | **`% > 32768`** (`<= 32768`) | Chars `p50` / `p90` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AR All: **Unexplained Hunk (`unified=3` context)** | 14,299 | 180.0 | 254.0 | 413.0 | 683.3 | 2978.1 | 433938.0 | **7.11%** (1,017) | 3.04% | 0.69% | 0.26% (37) | **0.06%** (8; `99.94%`) | 575.0 / 1381.0 |
| AR Pre: Unexplained Hunk (`unified=3`) | 13,368 | 179.0 | 250.0 | 407.3 | 669.0 | 2856.3 | 433938.0 | **7.0%** (936) | 2.92% | 0.59% | 0.18% (24) | **0.01%** (2; `99.99%`) | 573.0 / 1386.0 |
| AR Post: Unexplained Hunk (`unified=3`) | 931 | 194.0 | 345.0 | 445.0 | 944.5 | 20338.3 | 76410.0 | **8.7%** (81) | 4.62% | 2.04% | 1.4% (13) | **0.64%** (6; `99.36%`) | 599.0 / 1229.0 |
| AR All: Unexplained Hunk (`unified=0` minimal) | 14,299 | 111.0 | 175.0 | 351.0 | 603.1 | 2922.1 | 433938.0 | **5.95%** (851) | 2.85% | 0.68% | 0.26% (37) | **0.06%** (8; `99.94%`) | 312.0 / 1121.2 |
| RH All: Unexplained Hunk (`unified=3`) | 94 | 214.5 | 313.0 | 382.2 | 528.2 | 1159.9 | 1890.0 | **5.32%** (5) | 2.13% | 0.0% | 0.0% (0) | **0.0%** (0; `100.0%`) | 536.0 / 1178.5 |
| RH All: Unexplained Hunk (`unified=0`) | 94 | 132.0 | 213.8 | 318.4 | 486.5 | 1113.4 | 1849.0 | **5.32%** (5) | 2.13% | 0.0% | 0.0% (0) | **0.0%** (0; `100.0%`) | 315.0 / 1001.2 |

## 4. Paired T3 `(inv_A, inv_B)` & Paired T4 `(inv, family_card)` Token-Length Distributions — DeBERTa-v3 Tokenizer Screening Bounds (Proxy; DebertaV2Tokenizer (`is_fast=True`))

- **Proxy Notice:** Measured with offline DeBERTa-v3 SentencePiece 128k tokenizer as a screening bound proxy; re-measure with exact ModernBERT / Qwen3 target tokenizers in Phase 1.
- **Live KB Scope:** AR `1,547` live invariants / `119` live families; RH `31` live invariants / `4` live families; `datasets/dataset_v4.1/all_records.json` (`n=973` pairs). All pairs are tokenized as true cross-encoder pairs `(text_a, text_b)` including special separator tokens.

| Task & Pair Representation | N | BPE `p50` | `p75` | `p90` | `p95` | `p99` | `max` | **`% > 512`** | `% > 1024` | `% > 4096` | `% > 8192` | `% > 32768` (`<= 32768`) | Chars `p50` / `p90` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| T3: `dataset_v4.1` Statement Pairs `(text_a, text_b)` | 973 | 105.0 | 154.0 | 215.0 | 262.0 | 490.2 | 869.0 | **1.03%** (10) | 0.0% | 0.0% | 0.0% (0) | 0.0% (0; `100.0%`) | 523.0 / 1018.6 |
| T3: `dataset_v4.1` Live Full-Card Pairs `(card_a, card_b)` | 710 | 445.0 | 590.0 | 760.7 | 907.0 | 6839.0 | 6839.0 | **37.18%** (264) | 3.94% | 1.27% | 0.0% (0) | 0.0% (0; `100.0%`) | 2131.5 / 3522.0 |
| T3: AR Same-Family Statement Pairs `(stmt_a, stmt_b)` | 3,602 | 92.0 | 136.0 | 186.0 | 225.0 | 340.0 | 534.0 | **0.03%** (1) | 0.0% | 0.0% | 0.0% (0) | 0.0% (0; `100.0%`) | 475.0 / 846.9 |
| T3: **AR Same-Family Full-Card Pairs `(card_a, card_b)`** | 3,602 | 352.0 | 438.0 | 551.0 | 621.0 | 784.0 | 1197.0 | **13.55%** (488) | 0.06% | 0.0% | 0.0% (0) | 0.0% (0; `100.0%`) | 1632.0 / 2607.0 |
| T3: RH Same-Family Full-Card Pairs `(card_a, card_b)` | 81 | 681.0 | 852.0 | 990.0 | 1197.0 | 1286.0 | 1450.0 | **98.77%** (80) | 9.88% | 0.0% | 0.0% (0) | 0.0% (0; `100.0%`) | 2819.0 / 4101.0 |
| T4: AR Grouped Statement vs Family Guarantee | 774 | 199.5 | 288.0 | 357.7 | 383.0 | 525.6 | 662.0 | **1.29%** (10) | 0.0% | 0.0% | 0.0% (0) | 0.0% (0; `100.0%`) | 1001.0 / 1841.8 |
| T4: **AR Grouped Full Invariant Card vs Full Family Card** | 774 | 457.5 | 576.0 | 659.7 | 740.7 | 947.5 | 1291.0 | **36.82%** (285) | 0.26% | 0.0% | 0.0% (0) | 0.0% (0; `100.0%`) | 2194.0 / 3180.7 |
| T4: RH Grouped Statement vs Family Guarantee | 27 | 266.0 | 282.5 | 307.8 | 327.7 | 412.4 | 442.0 | **0.0%** (0) | 0.0% | 0.0% | 0.0% (0) | 0.0% (0; `100.0%`) | 1174.0 / 1303.2 |
| T4: RH Grouped Full Invariant Card vs Full Family Card | 27 | 578.0 | 630.0 | 797.0 | 827.1 | 1080.4 | 1168.0 | **81.48%** (22) | 3.7% | 0.0% | 0.0% (0) | 0.0% (0; `100.0%`) | 2498.0 / 3184.6 |

## 5. Per-Leaf Curator Workload Profile & Noise Share

| Slice (Leaves) | Linked `INV-*` / Leaf (`med / p75 / p90 / max`) | `hunk:no_inv` / Leaf (`med / p75 / p90 / max`) | New INVs / Leaf (`med / p75 / p90 / max`) | **Micro Pure-Noise Share** (`unch+hunk / all`) | **Micro Genuine Authoring** (`aff+new / all`) | Per-Leaf Noise % (`med / mean / p90`) | Zero-Authoring Leaves |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AR Pre-Cutoff (`n=242`) | 11.0 / 28.0 / 53.9 / 1357.0 | 10.5 / 51.0 / 139.7 / 1316.0 | 4.0 / 7.0 / 15.0 / 95.0 | **88.99%** (19,695/22,132) | **11.01%** (2,437) | 85.0% / 77.22% / 98.16% | 23/242 (9.5%) |
| AR Post-Cutoff (`n=41`) | 12.0 / 18.0 / 30.0 / 174.0 | 5.0 / 13.0 / 40.0 / 328.0 | 2.0 / 5.0 / 7.0 / 36.0 | **88.86%** (1,651/1,858) | **11.14%** (207) | 84.85% / 80.57% / 100.0% | 9/41 (21.95%) |
| AR Post-Cutoff Clean (`n=8`) | 1.0 / 3.75 / 8.1 / 13.0 | 0.0 / 1.25 / 7.4 / 13.0 | 0.0 / 0.0 / 0.6 / 2.0 | **75.0%** (33/44) | **25.0%** (11) | 74.87% / 74.93% / 98.42% | 5/8 (62.5%) |
| **AR All Leaves** (`n=283`) | 12.0 / 25.0 / 50.8 / 1357.0 | 9.0 / 43.5 / 129.6 / 1316.0 | 3.0 / 7.0 / 14.0 / 95.0 | **88.98%** (21,346/23,990) | **11.02%** (2,644) | 84.85% / 77.66% / 99.05% | 32/283 (11.31%) |
| RH All Leaves (`n=22`) | 1.0 / 2.0 / 6.9 / 11.0 | 0.0 / 1.5 / 20.9 / 25.0 | 0.0 / 3.5 / 4.9 / 5.0 | **66.11%** (119/180) | **33.89%** (61) | 71.24% / 54.76% / 100.0% | 6/22 (27.27%) |
| RH Clean (`n=2`) | 1.0 / 1.5 / 1.8 / 2.0 | 0.0 / 0.0 / 0.0 / 0.0 | 3.5 / 4.25 / 4.7 / 5.0 | **22.22%** (2/9) | **77.78%** (7) | 14.29% / 14.29% / 25.71% | 0/2 (0.0%) |

## 6. Zero-Overlap Blind Evaluation Pool (`AR Post-Cutoff` + `RH Zero-Shot`)

- **AR Post-Cutoff Commit-Clean (`> efc680322`, 0 registry commit overlap — never evaluated in Plan 001):** **`33` leaves** (out of `41` post-cutoff leaves). Filtering out registry `inv_id`s at the **item level** yields **`349` unseen Task 1 items** (`27` `AFFECTED`, `322` `UNCHANGED_OR_MOVED`, `92.26%` joinable) and **`561` unseen `hunk:no_invariant` rows** (`97.15%` SHA-256 resolved) + `116` newly minted invariants.
- **AR Post-Cutoff Strictly Leaf-Clean (`> efc680322`, 0 registry commit AND 0 registry `inv_id` even on `moved`/`no_impact`):** **`8` leaves**, contributing `24` Task 1 pre-existing linked invariant items (`9` `AFFECTED`, `15` `UNCHANGED_OR_MOVED`), `18` `hunk:no_invariant` rows (`100.0%` resolved), and `2` newly minted invariants.
- **RH Cross-Repo Zero-Shot (`ar-rh-proof-skeleton`):** **`22` total leaves** (`55` Task 1 items: `25` `UNCHANGED_OR_MOVED` / `30` `AFFECTED`, `94` `hunk:no_invariant` rows with **100.0%** SHA-256 resolution, `31` newly minted invariants). Commit-clean RH (`0` registry commit overlap) has **`10` leaves** (`3` item-clean Task 1 items, `0` `hunk:no_invariant` rows); strictly leaf-clean RH (`0` commit + `0` `inv_id`) has **`2` leaves** (`2` Task 1 items, `7` new invariants).

### Clean AR Post-Cutoff Leaves (Sample / Full List)

| Leaf File | Code Commit | Pre-Exist `INV-*` | `AFFECTED` | `hunk:no_inv` | New INVs |
| --- | --- | ---: | ---: | ---: | ---: |
| `261112-BUG-L69-attempt-3.json` | `1dd2ebbe1cf2` | 13 | 7 | 5 | 2 |
| `261112-BUG-L75.json` | `2464c348e32f` | 2 | 1 | 0 | 0 |
| `261112-BUG-L79-attempt-2.json` | `d2779b15a1e0` | 0 | 0 | 0 | 0 |
| `261128-LRL-L1-attempt-2.json` | `1ef1da4baddc` | 0 | 0 | 0 | 0 |
| `261128-LRL-L2.json` | `420df592143a` | 6 | 1 | 13 | 0 |
| `261128-LRL-L7.json` | `710b3edd0f7d` | 3 | 0 | 0 | 0 |
| `261130-FEA-L1-attempt-2.json` | `5bb70d7c4a67` | 0 | 0 | 0 | 0 |
| `261130-FEA-L3.json` | `98b3a27d63ce` | 0 | 0 | 0 | 0 |

