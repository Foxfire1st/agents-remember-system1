# Track A — Strict Precision Audit & Phase 2 Verification (`precision_audit.md`)

- **Auto-generated directly from:** `reports/consolidator/precision_audit.json` (zero hand-edited tables)
- **Audited at:** `2026-12-02T09:52:31.557854+00:00` | **Auditor:** `phase2a-verifier`
- **Source Sweeps:** `ar-agents-remember` @ `d1c038ea4` (`1,547` live invs, `119` live fams) & `ar-rh-proof-skeleton` @ `23d47f0` (`31` live invs, `4` live fams)

> [!IMPORTANT]
> **Strict, Conservative Grading Policy:**
> - Duplicate/subsumption proposals count as actionable true catches ONLY when graded `TRUE_DUPLICATE` or `TRUE_SUBSUMPTION_OR_OVERLAP`. Same-feature siblings across different layers, actors, lifecycle phases, or code-vs-docs boundaries are strictly penalized as `DISTINCT_COEXISTS_FP`.
> - Missing-family proposals are scored strictly on `TRUE_FAMILY_FIT` alone (`BORDERLINE` is reported in a separate column, never folded into strict precision).
> - All `10` audited RH duplicate pairs are **sub-threshold (`p_ens <= 0.3760 < 0.50`)** because the consolidator emitted **0** in-distribution proposals at `p_ens >= 0.50` on RH (acting as a false-negative / specificity check).

---

## 1. Headline Precision@K Summary

### 1.1 Duplicate / Subsumption Proposals (Actionable = `TRUE_DUPLICATE` + `TRUE_SUBSUMPTION_OR_OVERLAP`)

| Proposal Bucket | Audited `N` | `TRUE_DUP` | `TRUE_SUBS` | `FP` | Precision@5 | Precision@10 | Precision@15 | Precision@25 |
| :--- | ---: | ---: | ---: | ---: | :---: | :---: | :---: | :---: |
| **AR Cross-File (`shared_files == 0`)** | 15 | 3 | 1 | 11 | **80.0%** (4/5) | **40.0%** (4/10) | **26.7%** (4/15) | — |
| **AR Same-File (`shared_files > 0`)** | 10 | 6 | 3 | 1 | **100.0%** (5/5) | **90.0%** (9/10) | — | — |
| **AR Combined Top-25 (`p_ens`-sorted within stratified sample)** | 25 | 9 | 4 | 12 | **80.0%** (4/5) | **90.0%** (9/10) | **86.7%** (13/15) | **52.0%** (13/25) |
| **RH Top-10 (all sub-threshold `p_ens <= 0.3760`; `0` proposed >=0.50)** | 10 | 0 | 0 | 10 | **0.0%** (0/5) | **0.0%** (0/10) | — | — |

**Strict `TRUE_DUPLICATE`-only sensitivity (excluding `TRUE_SUBSUMPTION_OR_OVERLAP`):**
- AR Cross-File (`shared_files == 0`): P@5=**60.0%** (3/5) | P@10=**30.0%** (3/10) | P@15=**20.0%** (3/15)
- AR Same-File (`shared_files > 0`): P@5=**80.0%** (4/5) | P@10=**60.0%** (6/10)
- AR Combined Top-25 (`p_ens`-sorted): P@5=**60.0%** (3/5) | P@10=**70.0%** (7/10) | P@15=**60.0%** (9/15) | P@25=**36.0%** (9/25)

- **RH thresholded specificity (`p_ens >= 0.50`):** **0** in-distribution proposals emitted (`0` FPs; `100%` specificity on 31 clean invariants). The **1** pair above `0.50` (`INV-4QG397` ↔ `INV-QDCDJD`, `p_ens=0.5259`) is a confirmed `DISTINCT_COEXISTS_FP` and was **caught and demoted** by BOTH `ood_low_cos` (`cos=0.6636 < 0.68`) and `high_delta_sym` (`delta_sym=0.3703`).

### 1.2 Missing-Family Proposals (Currently Ungrouped Live Invariants)

| Proposal Bucket | Audited `N` | High-Conf Proposed | `TRUE_FIT` | `BORDERLINE` | `FP` | Strict P@5 (`TRUE_FIT`) | Strict P@10 | Strict P@15 | Inclusive P@15 (`FIT+BORDERLINE`) |
| :--- | ---: | ---: | ---: | ---: | ---: | :---: | :---: | :---: | :---: |
| **AR Missing-Family Top-15** | 15 | 15 | 10 | 3 | 2 | **80.0%** (4/5) | **70.0%** (7/10) | **66.7%** (10/15) | **86.7%** (13/15) |
| **RH All Ungrouped (`N=4`)** | 4 | 1 (`BORDERLINE`) | 0 | 1 | 3 (all 3 rejected!) | — | — | — | — |

---

## 2. Key Findings: Top True Catches & Exact False-Positive Failure Modes

### 2.1 High-Value Real Memory Debt Surfaced (Zero-LLM Scan)
1. **Cross-File 3-Way Duplicate Clique Invisible to `impact(files)` (`AR-DUP-X02`, `AR-DUP-X04`, `AR-DUP-S03`):** Three separate ungrouped invariants (`INV-MVYAQ0` in `tasks/document.py`, `INV-Y0S1BZ` and `INV-ZJTNZY` in `tasks/master_sync.py`) state the exact same retired-master seat-document read-allowed / `task_doc` write-refused guarantee. Two of the three edges have `shared_files == 0`.
2. **Cross-File Abandoned-Row Finalization Clone (`AR-DUP-X03` + `AR-FAM-11`):** Ungrouped `INV-1B87DB` (`worktrees/abandoned_row_landing.py`) is a near-verbatim paraphrase of `FAM-E5BHSB` member `INV-E20AY2` (`worktrees/modules/finalize_task_documents.py`) with `shared_files == 0` — simultaneously caught by the duplicate scanner (`p_ens=0.9345`) AND matched to `FAM-E5BHSB` by the missing-family router (`p_top1=0.9902`).
3. **Cross-File Duplicated Quantitative SLA (`AR-DUP-X05`):** `INV-6NJ5ZH` and `INV-E27J2R` repeat the exact post-reset throughput numbers (`<=30s` for `<=300` recipients, `~11/sec` above) across disjoint anchor files.
4. **Same-File Duplicate & Subsumption Debt (`9/10 = 90.0%` at P@10, `5/5 = 100.0%` at P@5):** Caught 6 unmistakable same-file clones (`INV-8MKBTB`↔`INV-GYCF1R` at `cos=0.9393`, `INV-Q157G2`↔`INV-T1ZJXG`, `INV-Y0S1BZ`↔`INV-ZJTNZY`, `INV-2MWAYK`↔`INV-RW4566`, `INV-DZB7MC`↔`INV-ZCRMS7` sharing 6/6 files, `INV-5ZMMN3`↔`INV-6AM3V9`), 1 strict subsumption (`INV-6S505X` subsumed by `INV-CD2A7H`), and 2 overlapping pairs (`INV-0EASG7`↔`INV-BS7TH8`, `INV-6ZZXV3`↔`INV-VEGPXX`).
5. **Verbatim-Clause & Cross-File Missing-Family Catches (`10/15 = 66.7%` strict `TRUE_FAMILY_FIT`):** Three ungrouped invariants (`INV-2ANNY5`→`FAM-14NZRC`, `INV-JZD1F5`→`FAM-61DY2V`, `INV-R8BBQC`→`FAM-57TZPE`) are already stated almost word-for-word inside their proposed family's guarantee, and three true catches (`INV-Q1GFQS`→`FAM-MEH3SB`, `INV-TYY2XF`→`FAM-8DPMB4`, `INV-1B87DB`→`FAM-E5BHSB`) had `shared_files == 0`.

### 2.2 Sharp Precision Cliff & Exact False-Positive Failure Modes
- **Cross-File Precision Cliff at `p_ens ≈ 0.92`:** Cross-file precision is **80.0% (`4/5`)** above `p_ens >= 0.9211` (`X01..X05`) and drops abruptly to **0.0% (`0/10`)** in `X06..X15` (`p_ens = 0.8241–0.9204`). For a production whole-memory consolidator, cross-file auto-proposals should either use a **higher threshold (`p_ens >= 0.92`)** or add a layer/phase/actor incompatibility check.
- **Exact Duplicate FP Failure Modes (`12` total across AR 25):**
  - **`cross_layer_same_feature` (3):** `AR-DUP-X01`, `AR-DUP-X12`, `AR-DUP-X15` — Same feature at different stack layers (frontend UI vs backend binding/tool server, or authoring vs rendering).
  - **`different_lifecycle_phase` (3):** `AR-DUP-X08`, `AR-DUP-X13`, `AR-DUP-X14` — Different lifecycle phases of the same entity (retirement write vs post-retirement guard; cache key vs git-ancestry read check).
  - **`code_vs_docs_parity` (2):** `AR-DUP-X06`, `AR-DUP-X09` — Implementation behavior vs Markdown documentation parity invariant.
  - **`different_actor_role` (1):** `AR-DUP-S09` — Different actor roles sharing one gating policy file (Manager claim/close vs Architect leaf registration under `system/task-publication.md`).
  - **`packaging_pin_vs_runtime_selector` (1):** `AR-DUP-X11` — Concrete packaging/SDK version pin (`0.17.4` / `>=0.15.0`) vs runtime settings selector.
  - **`runtime_guard_vs_static_test` (1):** `AR-DUP-X10` — Runtime pytest guard behavior vs static AST/source regression scanner.
  - **`shared_exclusion_vocabulary` (1):** `AR-DUP-X07` — Shared exclusion phrasing (`0_archive`, `enclosures`, symlinks) across distinct components (`*.json` snapshot vs `task.json` sprint census).
- **Exact Missing-Family Non-Strict Failure Modes (`2` FPs + `3` Borderline across AR 15):**
  - **`SHOULD_STAY_UNGROUPED_FP` (`2`):** `AR-FAM-03` (`INV-310NFF`→`FAM-FD58VB`, hexagonal layering/no-bridge-import rule pulled into behavioral limit-reset family via shared test name) and `AR-FAM-10` (`INV-GWMA1V`→`FAM-MS7NC5`, workspace path/symlink security & frame-store readiness pulled into editorial essay/figure family).
  - **`BORDERLINE` (`3`):** `AR-FAM-07` (`INV-Y212FN`→`FAM-WDBEQS`), `AR-FAM-12` (`INV-G2A0YM`→`FAM-26BYAY`), `AR-FAM-13` (`INV-CB2QY3`→`FAM-8GST1A`) — all share anchor files and subsystem with the proposed family, but the family's stated guarantee is narrower than the invariant. Confirms Phase 3.1 standalone-negative training + Platt/Beta calibration + CRC is still necessary before automated grouping.

---

## 3. Complete Item-by-Item Audit Tables

### 3.1 AR Cross-File Duplicate / Subsumption Proposals (`shared_files == 0`, N=15)

| Audit ID | Pair | `p_ens` | `cos` | Shared | Grade | Justification |
| :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| `AR-DUP-X01` | `INV-97T18K` ↔ `INV-HVXZ6N` | 0.9363 | 0.7574 | 0 | **`DISTINCT_COEXISTS_FP`** | INV-97T18K governs the role-launch route omitting a sprint reference, whereas INV-HVXZ6N governs the post-launch persisted agent binding and MCP tool-server acceptance; both appropriately coexist inside FAM-MEH3SB. |
| `AR-DUP-X02` | `INV-MVYAQ0` ↔ `INV-Y0S1BZ` | 0.9362 | 0.8705 | 0 | **`TRUE_DUPLICATE`** | Both ungrouped invariants state the exact same rule across disjoint anchor files (document.py vs master_sync.py): a retired master seat document whose file cell was retained remains readable while task_doc writes syncing its retired row are refused. |
| `AR-DUP-X03` | `INV-1B87DB` ↔ `INV-E20AY2` | 0.9345 | 0.8124 | 0 | **`TRUE_DUPLICATE`** | INV-1B87DB (ungrouped, abandoned_row_landing.py) is a near-verbatim paraphrase of INV-E20AY2 (FAM-E5BHSB, finalize_task_documents.py), stating the identical rule that master finalization refuses an abandoned-but-landed row by name for both master natures. |
| `AR-DUP-X04` | `INV-MVYAQ0` ↔ `INV-ZJTNZY` | 0.9324 | 0.8645 | 0 | **`TRUE_DUPLICATE`** | Forms a 3-way duplicate clique with AR-DUP-X02 and AR-DUP-S03: INV-MVYAQ0 and INV-ZJTNZY share the exact same applicability string word-for-word and state the identical retired-row read-allowed / task_doc write-refused rule across document.py and master_sync.py. |
| `AR-DUP-X05` | `INV-6NJ5ZH` ↔ `INV-E27J2R` | 0.9211 | 0.7374 | 0 | **`TRUE_SUBSUMPTION_OR_OVERLAP`** | Although INV-E27J2R adds initial hold-until-reset semantics, both invariants duplicate the exact same quantitative post-reset delivery SLA (in-order delivery within ~30s for <=300 recipients and ~11 recipients/sec above that) across disjoint anchor files, creating drift risk. |
| `AR-DUP-X06` | `INV-AJ0X9B` ↔ `INV-Q1GFQS` | 0.9204 | 0.8168 | 0 | **`DISTINCT_COEXISTS_FP`** | INV-AJ0X9B specifies dashboard React launcher UI behavior ('No sprint' field choice and standalone master list), whereas INV-Q1GFQS enforces documentation parity across docs/dashboard.md and tool-details.md (including coherence caller docs). |
| `AR-DUP-X07` | `INV-P0YZDCS9` ↔ `INV-SGG6XQ` | 0.9175 | 0.7930 | 0 | **`DISTINCT_COEXISTS_FP`** | Despite shared exclusion phrasing (0_archive, enclosures, symlinks), INV-P0YZDCS9 governs serving snapshot enumeration of *.json via _iter_task_json whereas INV-SGG6XQ governs sprint census reading direct task.json files excluding the master's own document with caller-owned unreadable-file policies. |
| `AR-DUP-X08` | `INV-K79KP8` ↔ `INV-MVYAQ0` | 0.9138 | 0.7145 | 0 | **`DISTINCT_COEXISTS_FP`** | INV-K79KP8 governs what happens during retirement (retaining the legacy seat row's file cell and linkage attribution), whereas INV-MVYAQ0 governs post-retirement task_doc read/write protection on that retained seat document. |
| `AR-DUP-X09` | `INV-HVXZ6N` ↔ `INV-Q1GFQS` | 0.9003 | 0.7469 | 0 | **`DISTINCT_COEXISTS_FP`** | INV-HVXZ6N governs runtime agent-binding structure and MCP tool-server acceptance for standalone masters, whereas INV-Q1GFQS governs Markdown documentation coverage in docs/dashboard.md and tool-details.md. |
| `AR-DUP-X10` | `INV-9E86TC` ↔ `INV-R4DZS7` | 0.8934 | 0.8400 | 0 | **`DISTINCT_COEXISTS_FP`** | INV-9E86TC specifies the runtime pytest settings-path guard behavior (refusing real account writes under cleared env, stopped patches, and child processes), whereas INV-R4DZS7 specifies the static repository source scan over mcp/tests failing on direct writes. |
| `AR-DUP-X11` | `INV-2MWAYK` ↔ `INV-JS6GJ7` | 0.8904 | 0.7690 | 0 | **`DISTINCT_COEXISTS_FP`** | INV-JS6GJ7 pins the concrete packaged release artifacts (@getpaseo/cli 0.17.4, plugin SDK pin, and plugin manifest >=0.15.0), whereas INV-2MWAYK governs runtime readers ignoring retired settings-selected versions (and is instead a duplicate of INV-RW4566 in AR-DUP-S05). |
| `AR-DUP-X12` | `INV-AJ0X9B` ↔ `INV-HVXZ6N` | 0.8893 | 0.7445 | 0 | **`DISTINCT_COEXISTS_FP`** | INV-AJ0X9B governs frontend Dashboard launcher UI controls for standalone masters, whereas INV-HVXZ6N governs backend agent-binding serialization and MCP tool-server acceptance. |
| `AR-DUP-X13` | `INV-CV043K` ↔ `INV-YV48D0` | 0.8380 | 0.7252 | 0 | **`DISTINCT_COEXISTS_FP`** | INV-CV043K states a memoization/cache-reuse key equality rule (same recorded base commit and comparison trees), whereas INV-YV48D0 states a read-time validity precondition (recorded base must be readable and an ancestor of the judged commit or live HEAD). |
| `AR-DUP-X14` | `INV-K79KP8` ↔ `INV-Y0S1BZ` | 0.8243 | 0.7398 | 0 | **`DISTINCT_COEXISTS_FP`** | Same lifecycle split as AR-DUP-X08: INV-K79KP8 governs retirement-time file-cell retention and linkage reporting while INV-Y0S1BZ governs post-retirement task_doc write refusal (and was already flagged HIGH_SYM_GAP delta_sym=0.1581). |
| `AR-DUP-X15` | `INV-2JVAWJ` ↔ `INV-ANN2YJ` | 0.8241 | 0.7324 | 0 | **`DISTINCT_COEXISTS_FP`** | INV-2JVAWJ governs task-issue text authoring (consolidating requirement amendments without adding or altering substance), whereas INV-ANN2YJ governs Dashboard UI page layout deduplication in TaskNotes.tsx and docHead.tsx. |

### 3.2 AR Same-File Duplicate / Subsumption Proposals (`shared_files > 0`, N=10)

| Audit ID | Pair | `p_ens` | `cos` | Shared | Grade | Justification |
| :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| `AR-DUP-S01` | `INV-8MKBTB` ↔ `INV-GYCF1R` | 0.9443 | 0.9393 | 1 | **`TRUE_DUPLICATE`** | Near-verbatim clone (cos=0.9393) anchored to task_retirement.py: both ungrouped invariants state the exact same three-part retirement readiness rule (refuse open leaf work, refuse unfinished/unreadable own-enclosure operations, preserve older-layout reports as facts with status and phase). |
| `AR-DUP-S02` | `INV-Q157G2` ↔ `INV-T1ZJXG` | 0.9404 | 0.8799 | 1 | **`TRUE_DUPLICATE`** | Both ungrouped invariants share the identical applicability string and anchor file (finalize_task_documents.py) and state the exact same two-part guarantee: report unreadable admitted canonical siblings without dropping membership and refuse unbound titles/IDs with named unresolved identity. |
| `AR-DUP-S03` | `INV-Y0S1BZ` ↔ `INV-ZJTNZY` | 0.9398 | 0.8339 | 1 | **`TRUE_DUPLICATE`** | Same-file edge of the 3-way duplicate clique {INV-MVYAQ0, INV-Y0S1BZ, INV-ZJTNZY} anchored to master_sync.py: both state that a retired master seat document stays readable while task_doc writes touching its retired row refuse with 'the master is retired'. |
| `AR-DUP-S04` | `INV-0EASG7` ↔ `INV-BS7TH8` | 0.9369 | 0.8717 | 3 | **`TRUE_SUBSUMPTION_OR_OVERLAP`** | Both invariants live in FAM-3NG1K9 sharing three backend files and directly duplicate the core completed-Investigator selection-slot acquisition rule (while INV-0EASG7 adds steering/replay slot reuse and INV-BS7TH8 adds UI request-ID preservation), warranting clean boundary consolidation. |
| `AR-DUP-S05` | `INV-2MWAYK` ↔ `INV-RW4566` | 0.9360 | 0.8286 | 1 | **`TRUE_DUPLICATE`** | INV-2MWAYK (ungrouped) duplicates INV-RW4566 (FAM-QDY93G) across nearly identical applicability and shared test_paseo_install_contract.py, stating the exact same rule that the packaged contract and whole npm lock fix the host release and retired settings selectors never change it. |
| `AR-DUP-S06` | `INV-DZB7MC` ↔ `INV-ZCRMS7` | 0.9358 | 0.8870 | 6 | **`TRUE_DUPLICATE`** | Identical 6/6 anchor files and word-for-word identical applicability: both ungrouped invariants state the exact same rollback guarantee that a validation exception against the private staging index leaves the real index untouched, restores owned ignore-file state, and propagates the named error. |
| `AR-DUP-S07` | `INV-6ZZXV3` ↔ `INV-VEGPXX` | 0.9351 | 0.7612 | 2 | **`TRUE_SUBSUMPTION_OR_OVERLAP`** | Both doc-parity invariants in FAM-FD58VB share docs/reference/mcp-tools.md and docs/reference/runtime-layout.md and overlap heavily on provider-limit-suppressions.json, window-scoped automatic/operator suppressions, and release semantics, making them clear consolidation candidates. |
| `AR-DUP-S08` | `INV-5ZMMN3` ↔ `INV-6AM3V9` | 0.9325 | 0.7892 | 1 | **`TRUE_DUPLICATE`** | Both ungrouped invariants anchored to atomic_write.py state the exact same cleanup guarantee: a sibling temp file carrying an impossible OS PID is not treated as a dead leftover and cannot fail an already-published atomic write. |
| `AR-DUP-S09` | `INV-25E23P` ↔ `INV-A6TJRJ` | 0.9267 | 0.8565 | 1 | **`DISTINCT_COEXISTS_FP`** | Classic different-actor coexistence pair: INV-25E23P governs the Manager role's claim/close issue lifecycle (manager.md) whereas INV-A6TJRJ governs the Architect role's leaf-registration issue creation (architect.md), sharing only the gating policy filename and policy test file. |
| `AR-DUP-S10` | `INV-6S505X` ↔ `INV-CD2A7H` | 0.9251 | 0.7367 | 1 | **`TRUE_SUBSUMPTION_OR_OVERLAP`** | Strict subsumption anchored to sprint_rows.py: INV-CD2A7H completely subsumes INV-6S505X's brief statement that the retire route's fail-closed rule covers every direct task document outside 0_archive and enclosures, adding exact request modes, decode/parse failure triggers, and named-file refusal. |

### 3.3 RH Duplicate / Subsumption Top-10 (All Sub-Threshold `p_ens <= 0.3760`, N=10)

| Audit ID | Pair | `p_ens` | `cos` | Shared | Grade | Justification |
| :--- | :--- | ---: | ---: | ---: | :--- | :--- |
| `RH-DUP-01` | `INV-CDQEJK` ↔ `INV-T2XTNN` | 0.3760 | 0.7702 | 6 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.3760, HIGH_SIGMA, HIGH_SYM_GAP): INV-CDQEJK enforces plain-text LaTeX rejection on Concept Card attributes and display overrides, whereas INV-T2XTNN enforces shared concept_variants normalization and cross-card collision failure. |
| `RH-DUP-02` | `INV-BEGWB0` ↔ `INV-VAZE4Y` | 0.2615 | 0.8372 | 0 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.2615): INV-BEGWB0 governs Phase 1 Lean/DAG frozen dataclasses (dag.py, lean.py) whereas INV-VAZE4Y governs Phase 0 audit frozen dataclasses (audit.py); parallel design pattern across distinct pipeline phases. |
| `RH-DUP-03` | `INV-BEGWB0` ↔ `INV-EWYG1N` | 0.2243 | 0.6878 | 0 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.2243): INV-BEGWB0 defines Phase 1 Lean/DAG dataclass schemas whereas INV-EWYG1N defines validate_repo_artifacts cross-artifact schema and upstream_commit consistency checking. |
| `RH-DUP-04` | `INV-CDQEJK` ↔ `INV-HK005W` | 0.1714 | 0.7510 | 1 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.1714): INV-CDQEJK validates plain-text LaTeX hygiene in Concept Card attributes whereas INV-HK005W compiles {{concept:...}}/{{term:...}} Markdown directives into Vue components in markdown_transforms.py. |
| `RH-DUP-05` | `INV-GXDXCT` ↔ `INV-V207JN` | 0.1625 | 0.7370 | 0 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.1625): INV-GXDXCT governs CI quality.yml checks, .gitignore, and dual-repo GitHub Pages deployment ownership whereas INV-V207JN governs in-memory atomic compile_site static-site compilation. |
| `RH-DUP-06` | `INV-D1FB14` ↔ `INV-H9CTX9` | 0.1416 | 0.6899 | 0 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.1416): INV-D1FB14 defines ValidationFinding formatting and pure zero-I/O YAML frontmatter parsing whereas INV-H9CTX9 defines rh-validate CLI registration, PyYAML packaging, and check-quality.sh wiring. |
| `RH-DUP-07` | `INV-GXDXCT` ↔ `INV-VGNZKV` | 0.1383 | 0.7350 | 0 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.1383): INV-GXDXCT governs CI workflow and dual-repo Pages deployment split whereas INV-VGNZKV governs VitePress frontend shell configuration, MathJax 3 math, sidebars, tokens, and Vue components. |
| `RH-DUP-08` | `INV-9NDAGK` ↔ `INV-CDQEJK` | 0.1339 | 0.7075 | 2 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.1339): INV-9NDAGK enforces Level-1 jargon-before-reveal ordering across explainer docs whereas INV-CDQEJK enforces plain-text LaTeX rejection in card attributes and term display overrides. |
| `RH-DUP-09` | `INV-VAZE4Y` ↔ `INV-ZSMC71` | 0.1103 | 0.7045 | 1 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.1103): INV-VAZE4Y defines Phase 0 audit dataclasses and canonical JSON serialization whereas INV-ZSMC71 defines VerificationStatus assembly and atomic two-file disk replacement. |
| `RH-DUP-10` | `INV-D1FB14` ↔ `INV-ZN8F2W` | 0.1081 | 0.6978 | 1 | **`DISTINCT_COEXISTS_FP`** | Sub-threshold (p_ens=0.1081): INV-D1FB14 defines pure zero-I/O single-card YAML parsing whereas INV-ZN8F2W defines corpus-level sourcing, child-graph cycle checks, Lean-anchor resolution, and visual_ref existence validation. |

### 3.4 RH OOD-Guarded Pair (`p_ens >= 0.50` Demoted by Guards, N=1)

| Pair | `p_ens` | `cos` | `delta_sym` | Shared | Grade | Guard Outcome | Justification |
| :--- | ---: | ---: | ---: | ---: | :--- | :--- | :--- |
| `INV-4QG397` ↔ `INV-QDCDJD` | 0.5259 | 0.6636 | 0.3703 | 1 | **`DISTINCT_COEXISTS_FP`** | `CAUGHT_AND_DEMOTED_BY_OOD_AND_SYM_GUARDS` | INV-4QG397 governs inline SVG stage-minimap rendering in renderers.py whereas INV-QDCDJD governs XML validation of docs/assets/**/*.svg; both the cosine<0.68 floor (0.6636) and symmetry-gap guard (delta_sym=0.3703) rightly demoted this false positive. |

### 3.5 AR Missing-Family Proposals (Top 15)

| Audit ID | Invariant → Family | `p_top1` | `margin` | Shared | High-Conf | Grade | Justification |
| :--- | :--- | ---: | ---: | ---: | :---: | :--- | :--- |
| `AR-FAM-01` | `INV-R1R0Q8` → `FAM-04M3Z0` | 0.9955 | 0.8206 | 2 | YES | **`TRUE_FAMILY_FIT`** | INV-R1R0Q8 specifies how the live Lean citation scanner binds source-written alias names (sharing lean_declarations.py and test_lean_symbol_anchors.py), directly covered by FAM-04M3Z0's live-citation source-declaration identity guarantee. |
| `AR-FAM-02` | `INV-Q1GFQS` → `FAM-MEH3SB` | 0.9951 | 0.3776 | 0 | YES | **`TRUE_FAMILY_FIT`** | INV-Q1GFQS enforces launcher and coherence-caller documentation for standalone masters, directly covering the documentation side of FAM-MEH3SB (a zero-shared-file cross-file missing-family catch). |
| `AR-FAM-03` | `INV-310NFF` → `FAM-FD58VB` | 0.9948 | 0.5658 | 2 | YES | **`SHOULD_STAY_UNGROUPED_FP`** | INV-310NFF is a hexagonal/dependency-injection layering rule (injected host port, no bridge import) rather than early-reset or window-suppression behavior; FAM-FD58VB's guarantee does not cover module layering despite shared test/lifespan files. |
| `AR-FAM-04` | `INV-4T6KSE` → `FAM-FD58VB` | 0.9944 | 0.9823 | 3 | YES | **`TRUE_FAMILY_FIT`** | INV-4T6KSE directly states the single-place host usage reader and unsuppressed-window v1 projection rule explicitly guaranteed by FAM-FD58VB (3 shared anchor files). |
| `AR-FAM-05` | `INV-X1ADJP` → `FAM-KYDGK6` | 0.9934 | 0.9304 | 2 | YES | **`TRUE_FAMILY_FIT`** | INV-X1ADJP enforces one shared tree, Markdown renderer, and code primitive for Knowledge (sharing Markdown.tsx and FilePane.tsx), directly matching FAM-KYDGK6's shared-renderer and side-by-side cited-code guarantee. |
| `AR-FAM-06` | `INV-2ANNY5` → `FAM-14NZRC` | 0.9934 | 0.8753 | 2 | YES | **`TRUE_FAMILY_FIT`** | INV-2ANNY5's running-provider-subagent activity and age rule is literally stated verbatim inside FAM-14NZRC's guarantee and shares both host_activity.ts and subagents.test.ts. |
| `AR-FAM-07` | `INV-Y212FN` → `FAM-WDBEQS` | 0.9934 | 0.5972 | 2 | YES | **`BORDERLINE`** | INV-Y212FN shares root [tool.pyrefly] and test_code_quality_check_scope.py with FAM-WDBEQS, but governs Pyright replacement and type-checking flags whereas FAM-WDBEQS's stated guarantee is narrower (bare vs file-list exclude disjointness). |
| `AR-FAM-08` | `INV-TYY2XF` → `FAM-8DPMB4` | 0.9925 | 0.8988 | 0 | YES | **`TRUE_FAMILY_FIT`** | INV-TYY2XF's skill section-link resolution and l-01 curator-handoff-ingestion.md pointer rule is directly covered by the opening clause of FAM-8DPMB4 (a zero-shared-file cross-file catch). |
| `AR-FAM-09` | `INV-JZD1F5` → `FAM-61DY2V` | 0.9922 | 0.8504 | 2 | YES | **`TRUE_FAMILY_FIT`** | INV-JZD1F5's partial-publication failed-takeback and post-return proof-failure restoration rule is literally stated verbatim inside FAM-61DY2V's guarantee (sharing closeout_external.py and git.py). |
| `AR-FAM-10` | `INV-GWMA1V` → `FAM-MS7NC5` | 0.9909 | 0.9857 | 2 | YES | **`SHOULD_STAY_UNGROUPED_FP`** | INV-GWMA1V governs explainer workspace filesystem isolation, symlink/path-escape admission, and frame-store prospective-revision readiness, whereas FAM-MS7NC5's guarantee is purely about evidence-bearing essays, reader-driven figures, and still markup. |
| `AR-FAM-11` | `INV-1B87DB` → `FAM-E5BHSB` | 0.9902 | 0.3824 | 0 | YES | **`TRUE_FAMILY_FIT`** | INV-1B87DB's master-finalization abandoned-but-landed refusal is explicitly covered by FAM-E5BHSB (and is a cross-file duplicate of existing FAM-E5BHSB member INV-E20AY2; zero shared files). |
| `AR-FAM-12` | `INV-G2A0YM` → `FAM-26BYAY` | 0.9894 | 0.9359 | 1 | YES | **`BORDERLINE`** | INV-G2A0YM comes from the same L111 bounded-answer test suite (test_task_doc_ordinary_l111.py) as FAM-26BYAY, but governs set_field/set_status/set_step update-phrase formatting whereas FAM-26BYAY's stated guarantee centers on blockers and executable addressed recovery. |
| `AR-FAM-13` | `INV-CB2QY3` → `FAM-8GST1A` | 0.9892 | 0.7833 | 3 | YES | **`BORDERLINE`** | INV-CB2QY3 shares all three retained-frame files (PaseoChatFrame.tsx, paseoFrameControl.ts, bridge.ts) with FAM-8GST1A, but governs selection-switch non-blanking and click-locking UX not explicitly stated in FAM-8GST1A's navigation/sidebar/menu guarantee. |
| `AR-FAM-14` | `INV-R8BBQC` → `FAM-57TZPE` | 0.9888 | 0.5584 | 1 | YES | **`TRUE_FAMILY_FIT`** | INV-R8BBQC's Operations attention-queue ordering, action/notice tagging, once-per-occurrence acknowledgment, and exact-subject opening are stated almost verbatim inside FAM-57TZPE's guarantee. |
| `AR-FAM-15` | `INV-BCXFH9` → `FAM-FD58VB` | 0.9886 | 0.9735 | 2 | YES | **`TRUE_FAMILY_FIT`** | INV-BCXFH9 directly states the sole-limit-creator and locked provider-limits.json / provider-limit-suppressions.json file-pair rule explicitly guaranteed by FAM-FD58VB. |

### 3.6 RH All Ungrouped Live Invariants (N=4: 1 High-Conf, 3 Correctly Rejected)

| Audit ID | Invariant → Family | `p_top1` | `margin` | Shared | High-Conf | Grade | Justification |
| :--- | :--- | ---: | ---: | ---: | :---: | :--- | :--- |
| `RH-FAM-01` | `INV-PGRGZP` → `FAM-S1B3TM` | 0.9896 | 0.8999 | 1 | YES | **`BORDERLINE`** | High-confidence proposal (p_top1=0.9896): INV-PGRGZP's first clause (full memory validation via cli/validate.py) matches FAM-S1B3TM, but its Stage 05-07 ledger and VitePress sidebar clauses span content and site-compilation families outside FAM-S1B3TM. |
| `RH-FAM-02` | `INV-N55EQ7` → `FAM-AWJSBW` | 0.0146 | 0.0046 | 0 | no | **`SHOULD_STAY_UNGROUPED_FP`** | Sub-threshold (p_top1=0.0146, NOT proposed): package-wide single-responsibility ownership rule rightly stays ungrouped; family router cleanly rejected FAM-AWJSBW. |
| `RH-FAM-03` | `INV-SVRW7Z` → `FAM-S1B3TM` | 0.0042 | 0.0022 | 0 | no | **`SHOULD_STAY_UNGROUPED_FP`** | Sub-threshold (p_top1=0.0042, NOT proposed): Python five-band file-size gate rightly stays ungrouped; family router cleanly rejected FAM-S1B3TM. |
| `RH-FAM-04` | `INV-6RS2X5` → `FAM-ZD4QRG` | 0.0020 | 0.0000 | 0 | no | **`SHOULD_STAY_UNGROUPED_FP`** | Sub-threshold (p_top1=0.0020, NOT proposed): shared neutral markdown_mask primitive below both validate and site rightly stays ungrouped; family router cleanly rejected FAM-ZD4QRG. |

---

## 4. Independent Phase 2 & Track A Verification Log

- **`@phase2-guardrails`:**
  - `.venv-rocm/bin/python src/eval/verify_scorer_determinism.py` re-run independently -> **exit 0 (100% PASS)** including `positive_control=PASS`, `missing_components=FAIL`, `missing_dev_registry=FAIL`, `allow_skip_cos=FAIL`, `bad_repo_and_sha=FAIL`, `rh_inv_id_and_cutoff_near_copy=FAIL`, and `burned_v1_holdouts=3/3_BLOCKED`.
  - `protocols/registry/dev_inspected_registry.json` (`ar-dev-inspected-registry/v3`) independently cross-checked against all 3 hold-out JSONs: **24/24** `AR-BLIND-POST-EFC680322`, **4/4** `RH-BLIND-POST-R18`, and **7/7** `RH-ZERO-SHOT-PRE-R18-UNSEEN` (`35/35` total) verified with `statement_sha256` and `inv_id` in `ar_excluded_inv_ids` / `rh_excluded_inv_ids`.
  - `python3 tools/local_scrub_paths.py --check` + grep on modified/untracked files -> **0** local user home paths.
- **`@consolidator-scanner`:**
  - `git status --short` on `../ar-coordination/memory-repos/ar-agents-remember` and `../ar-coordination/memory-repos/ar-rh-proof-skeleton` -> **100% clean** (read-only respected).
  - `py_compile` on `src/consolidator/scan_whole_memory.py` -> **PASS**; bidirectional score math (`fwd`/`rev` -> `sym_avg` -> `p_ens`, `sigma_ens`, `delta_sym`, `margin`), CPU ONNX FP32 projections (`30.45 min` AR, `1.58 min` RH), and JSON↔MD table parity -> **0 mismatches**.
  - Local home path scan across `src/consolidator/` and `reports/consolidator/` -> **0** local user home paths.
