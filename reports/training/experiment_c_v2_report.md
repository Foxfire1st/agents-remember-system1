# Experiment C v2 — `AR-Spec-Relation-v2` (Directional DeBERTa-v3-large-mnli)

- **Memory root:** `/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember` (`071b9d0b744b`)
- **Base model:** `MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli` (5-class head, discriminative LR `8e-6`/`5e-5`, `5` epochs in `1023.1s` on `cuda`)
- **Saved checkpoint:** `/home/firefox/projects/ar-coordination/experiments/decision-model/models/ar-spec-relation-v2`
- **Upgrades over v1:** directional NLI backbone + 2x directional class balancing + same-family `COEXISTS` up to `cos<0.97` + 104 minimal contrastive train-only key/branch pairs. **Val set remains 100% real AR pairs (`308`).**

## 1. Three-Way Held-Out Benchmark: Zero-Shot MNLI vs `v1` vs **`v2`**

| Model | 5-Class Acc | **5-Class Macro-F1** | `COEXISTS` F1 | `CLARIFY_DUP` F1 | **`A_STRONGER` F1** | **`B_STRONGER` F1** | `CONFLICTS` F1 | Action PR-AUC | Action F1 | Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Zero-Shot `DeBERTa-v3-large` MNLI | 35.1% | **0.314** | 0.463 | 0.178 | **0.270** | **0.286** | 0.375 | 0.845 | 0.769 | 22.4 ms/pair |
| `AR-Spec-Relation-v1` (`bge-reranker`) | 54.5% | **0.349** | 0.840 | 0.364 | **0.000** | **0.000** | 0.541 | 0.979 | 0.923 | 1.9 ms/pair |
| **`AR-Spec-Relation-v2` (`DeBERTa-v3`)** | 56.5% | **0.479** | 0.854 | 0.364 | **0.375** | **0.286** | 0.517 | 0.979 | 0.932 | 98.6 ms/pair |

- **Directional accuracy (given a strengthen/weaken pair, did `v2` pick the right direction A vs B?):** **`66.1%`** (raw directional recall `27.4%`, calibration ECE `0.217`).

## 2. Live 450-Pair Audit Comparison (`0` → `37.40s` = `83.1 ms/pair`)

- **Zero-Shot MNLI:** 196 contradictions, 140 siblings, 310 non-siblings
- **`AR-Spec-Relation-v1`:** `{'CLARIFY_DUP': 4, 'CONFLICTS_REPLACES': 85, 'COEXISTS': 361}`
- **`AR-Spec-Relation-v2`:** `{'CLARIFY_DUP': 7, 'COEXISTS': 400, 'CONFLICTS_REPLACES': 36, 'B_STRONGER': 6, 'A_STRONGER': 1}`

### Out-of-Sample Spot-Check (Pinned Benchmark + All 5 Trap Cases — NEVER in Training!)

| Pair | Ground Truth | Zero-Shot MNLI | **`AR-Spec-Relation-v2`** | `P(action)` | `P(COEX)` | `P(DUP)` | `P(A>B)` | `P(B>A)` | `P(CONF)` |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `INV-8MKBTB` ↔ `INV-GYCF1R` | True verbatim duplicate | `DUPLICATE` | **`CLARIFY_DUP`** (0.53) | 1.00 | 0.00 | 0.53 | 0.35 | 0.08 | 0.04 |
| `INV-DZB7MC` ↔ `INV-ZCRMS7` | True duplicate (6/6 files) | `SUBSUMES (A=>B)` | **`CLARIFY_DUP`** (0.47) | 0.99 | 0.01 | 0.47 | 0.11 | 0.06 | 0.35 |
| `INV-Q157G2` ↔ `INV-T1ZJXG` | True duplicate/subsumption | `SUBSUMES (A=>B)` | **`CLARIFY_DUP`** (0.46) | 1.00 | 0.00 | 0.46 | 0.35 | 0.10 | 0.09 |
| `INV-FQWZBE` ↔ `INV-T1ZJXG` | True duplicate/subsumption | `AMBIGUOUS_REVIEW` | **`COEXISTS`** (0.65) | 0.35 | 0.65 | 0.07 | 0.03 | 0.16 | 0.09 |
| `INV-MVYAQ0` ↔ `INV-ZJTNZY` | True duplicate/subsumption | `AMBIGUOUS_REVIEW` | **`COEXISTS`** (0.49) | 0.51 | 0.49 | 0.02 | 0.03 | 0.45 | 0.01 |
| `INV-115RDW8H` ↔ `INV-2E8MG43K` | Cross-family duplicate | `CONTRADICTION` | **`B_STRONGER`** (0.37) | 0.93 | 0.07 | 0.25 | 0.22 | 0.37 | 0.09 |
| `INV-1B87DB` ↔ `INV-E20AY2` | True duplicate/subsumption | `SUBSUMES (B=>A)` | **`CLARIFY_DUP`** (0.32) | 1.00 | 0.00 | 0.32 | 0.31 | 0.31 | 0.06 |
| `INV-B1DZ6W` ↔ `INV-KA3FAN` | True duplicate/subsumption | `SUBSUMES (B=>A)` | **`COEXISTS`** (0.87) | 0.13 | 0.87 | 0.02 | 0.01 | 0.02 | 0.08 |
| `INV-5ZMMN3` ↔ `INV-6AM3V9` | True duplicate (PID atomic write) | `DUPLICATE` | **`CLARIFY_DUP`** (0.41) | 0.96 | 0.04 | 0.41 | 0.22 | 0.17 | 0.17 |
| `INV-CD2A7H` ↔ `INV-6S505X` | True subsumption (retire fail-closed) | `SUBSUMES (B=>A)` | **`CONFLICTS_REPLACES`** (0.61) | 0.73 | 0.27 | 0.06 | 0.02 | 0.05 | 0.61 |
| `INV-2MWAYK` ↔ `INV-RW4566` | True subsumption (Paseo contract) | `SUBSUMES (A=>B)` | **`A_STRONGER`** (0.79) | 1.00 | 0.00 | 0.13 | 0.79 | 0.04 | 0.04 |
| `INV-3NAQA6` ↔ `INV-Q2VTFP` | TRAP #1: integration vs unit budget (COEXISTS!) | `CONTRADICTION` | **`COEXISTS`** (0.98) | 0.02 | 0.98 | 0.00 | 0.00 | 0.01 | 0.01 |
| `INV-EF52CQ` ↔ `INV-HC2KB7` | TRAP #2: page refusal vs conflicting content (COEXISTS!) | `CONTRADICTION` | **`COEXISTS`** (0.87) | 0.13 | 0.87 | 0.01 | 0.02 | 0.09 | 0.01 |
| `INV-HC2KB7` ↔ `INV-KBXRZC` | TRAP #3: conflicting content vs wrong subject (COEXISTS!) | `CONTRADICTION` | **`COEXISTS`** (0.89) | 0.11 | 0.89 | 0.01 | 0.01 | 0.07 | 0.01 |
| `INV-PB6BZ0` ↔ `INV-TDHAD1` | TRAP #4: legacy vs new archives (COEXISTS!) | `CONTRADICTION` | **`COEXISTS`** (0.97) | 0.03 | 0.97 | 0.01 | 0.00 | 0.01 | 0.01 |
| `INV-QJANTP` ↔ `INV-QV56TX` | TRAP #5: mismatch vs normal branch (COEXISTS!) | `CONTRADICTION` | **`CONFLICTS_REPLACES`** (0.70) | 0.81 | 0.19 | 0.07 | 0.01 | 0.03 | 0.70 |
| `INV-4T6KSE` ↔ `INV-BCXFH9` | Distinct siblings (COEXISTS) | `DISTINCT_SIBLING` | **`B_STRONGER`** (0.43) | 0.60 | 0.40 | 0.07 | 0.08 | 0.43 | 0.02 |

### Minimal Contrastive Sanity Check (Unseen Real Identifiers!)

| Expected | **`AR-Spec-Relation-v2`** | `P(COEX)` | `P(DUP)` | `P(A>B)` | `P(B>A)` | `P(CONF)` |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Different keys (COEXISTS) | **`COEXISTS`** (0.98) | 0.98 | 0.00 | 0.00 | 0.01 | 0.01 |
| SAME key, diff value (CONFLICTS!) | **`CONFLICTS_REPLACES`** (0.98) | 0.00 | 0.02 | 0.00 | 0.00 | 0.98 |
| SAME scope, flipped rule (CONFLICTS!) | **`CONFLICTS_REPLACES`** (0.98) | 0.00 | 0.01 | 0.00 | 0.00 | 0.98 |
| A strictly stronger (A_STRONGER) | **`A_STRONGER`** (0.88) | 0.00 | 0.08 | 0.88 | 0.02 | 0.02 |
| B strictly stronger (B_STRONGER) | **`B_STRONGER`** (0.91) | 0.02 | 0.01 | 0.05 | 0.91 | 0.01 |

## 3. Top Live Curation Action Candidates Flagged by `AR-Spec-Relation-v2` (showing 25 of 50)

- **`CONFLICTS_REPLACES`** (conf `0.96`, `P(action)=1.00`, cos `0.888`, MNLI said `CONTRADICTION`) | `INV-25E23P` ↔ `INV-A6TJRJ` | shared files: `1`
  - `INV-25E23P`: When the resolved memory layer holds `system/task-publication.md`, the Manager follows it: claiming a leaf assigns its issue and sets In progress before the start; after the landing and both pushes, close the i
  - `INV-A6TJRJ`: When a repository's resolved memory carries `system/task-publication.md`, the Architect follows it and registering a leaf creates that leaf's open linked issue; where that file is absent, nothing is published a
- **`CLARIFY_DUP`** (conf `0.53`, `P(action)=1.00`, cos `0.982`, MNLI said `DUPLICATE`) | `INV-8MKBTB` ↔ `INV-GYCF1R` | shared files: `1`
  - `INV-8MKBTB`: Retirement readiness refuses open work of the master leaves and unfinished or unreadable operations of the master own enclosure, while older-layout reports remain facts with status and phase.
  - `INV-GYCF1R`: Retirement readiness refuses open work of the master's leaves, and an unfinished or unreadable operation of the master's own enclosure, and an operation report that an older layout kept elsewhere is a fact with
- **`CLARIFY_DUP`** (conf `0.46`, `P(action)=1.00`, cos `0.960`, MNLI said `SUBSUMES (A=>B)`) | `INV-Q157G2` ↔ `INV-T1ZJXG` | shared files: `1`
  - `INV-Q157G2`: Finalization reports an unreadable proven canonical sibling as a fact without changing its membership, row, node or bytes, while an unbound title entry receives a named unresolved-identity refusal and is never 
  - `INV-T1ZJXG`: Finalization reports an existing unreadable sibling as a fact without dropping its stored membership only when its canonical identity is admitted; an unbound title or id refuses with named unresolved identity r
- **`CONFLICTS_REPLACES`** (conf `0.47`, `P(action)=1.00`, cos `0.840`, MNLI said `DISTINCT_SIBLING`) | `INV-GYCF1R` ↔ `INV-YQY9PX` | shared files: `1`
  - `INV-GYCF1R`: Retirement readiness refuses open work of the master's leaves, and an unfinished or unreadable operation of the master's own enclosure, and an operation report that an older layout kept elsewhere is a fact with
  - `INV-YQY9PX`: The readiness of a retirement refuses only for open work of the master, which is a leaf worktree directory that exists, a leaf branch with commits its landing line does not reach, and an operation record that i
- **`CLARIFY_DUP`** (conf `0.32`, `P(action)=1.00`, cos `0.903`, MNLI said `SUBSUMES (B=>A)`) | `INV-1B87DB` ↔ `INV-E20AY2` | shared files: `0`
  - `INV-1B87DB`: Finalizing a master decides again that an abandoned row whose enclosure records a completed integration refuses by name, for a master of either nature.
  - `INV-E20AY2`: Finalization decides the abandoned-but-landed contradiction again for both atomic and organizational masters and refuses such a row by name.
- **`A_STRONGER`** (conf `0.79`, `P(action)=1.00`, cos `0.814`, MNLI said `SUBSUMES (A=>B)`) | `INV-2MWAYK` ↔ `INV-RW4566` | shared files: `1`
  - `INV-2MWAYK`: The Paseo host release is one exact version named by the packaged build contract together with the whole npm lock, every reader takes that version from the contract, and the retired settings-selected version ne
  - `INV-RW4566`: The packaged contract selects the host release and whole npm lock, and retired settings selectors never change that release.
- **`CONFLICTS_REPLACES`** (conf `0.97`, `P(action)=1.00`, cos `0.806`, MNLI said `CONTRADICTION`) | `INV-3N9432` ↔ `INV-JKACW8` | shared files: `2`
  - `INV-3N9432`: A completed direct landing is owned on what its record carries, offered controls mirror admission, and public recovery continues the interrupted same generation and settles its receipt.
  - `INV-JKACW8`: Direct landings retain their journal and their generation-bound action contract.
- **`CLARIFY_DUP`** (conf `0.54`, `P(action)=1.00`, cos `0.824`, MNLI said `DISTINCT_SIBLING`) | `INV-8MKBTB` ↔ `INV-YQY9PX` | shared files: `1`
  - `INV-8MKBTB`: Retirement readiness refuses open work of the master leaves and unfinished or unreadable operations of the master own enclosure, while older-layout reports remain facts with status and phase.
  - `INV-YQY9PX`: The readiness of a retirement refuses only for open work of the master, which is a leaf worktree directory that exists, a leaf branch with commits its landing line does not reach, and an operation record that i
- **`CLARIFY_DUP`** (conf `0.47`, `P(action)=0.99`, cos `0.965`, MNLI said `SUBSUMES (A=>B)`) | `INV-DZB7MC` ↔ `INV-ZCRMS7` | shared files: `6`
  - `INV-DZB7MC`: An exception during staged-tree validation in a dry run discards the private staging index and leaves the worktree’s real index unchanged; the named error propagates after restoring only provably owned prepared
  - `INV-ZCRMS7`: During prepare/stage/validate against a private staging index, a validation exception exits with the real index untouched: staged private content is discarded, owned ignore-file bytes and mode are restored, and
- **`CONFLICTS_REPLACES`** (conf `0.97`, `P(action)=0.99`, cos `0.792`, MNLI said `CONTRADICTION`) | `INV-AY7A8V` ↔ `INV-S34RA5` | shared files: `1`
  - `INV-AY7A8V`: The review's j and k commands traverse changed blocks by comparison-bound block identity, with one stop per drawn shared region.
  - `INV-S34RA5`: Outline selection preserves the walked tree. j/k traverse the reading column's drawn changed blocks in display order, while tree arrows move focus and Enter/Space select rows.
- **`CLARIFY_DUP`** (conf `0.43`, `P(action)=0.99`, cos `0.900`, MNLI said `CONTRADICTION`) | `INV-Y0S1BZ` ↔ `INV-ZJTNZY` | shared files: `1`
  - `INV-Y0S1BZ`: A retired master seat document whose file cell was retained remains readable, and task_doc writes that would sync its retired row deliberately refuse with the words the master is retired.
  - `INV-ZJTNZY`: A task document whose master sync would touch a retired row is refused as a whole and the refusal says that the master is retired, so the seat document of a retired master can be read and can no longer be writt
- **`CONFLICTS_REPLACES`** (conf `0.96`, `P(action)=0.99`, cos `0.840`, MNLI said `CONTRADICTION`) | `INV-F0WP8H` ↔ `INV-Z3DDAX` | shared files: `0`
  - `INV-F0WP8H`: The suite-budget screen proves the boundaries of the declared 10500/2000 pair, not a stale ceiling.
  - `INV-Z3DDAX`: The citation-agreement screen holds the live tree to the declared 10500/2000 pair.
- **`B_STRONGER`** (conf `0.64`, `P(action)=0.99`, cos `0.932`, MNLI said `SUBSUMES (B=>A)`) | `INV-MVYAQ0` ↔ `INV-Y0S1BZ` | shared files: `0`
  - `INV-MVYAQ0`: After a retirement that kept a legacy seat row's file cell, every task_doc write to that seat document is refused by the protection of the retired row, while the seat document can still be read.
  - `INV-Y0S1BZ`: A retired master seat document whose file cell was retained remains readable, and task_doc writes that would sync its retired row deliberately refuse with the words the master is retired.
- **`CONFLICTS_REPLACES`** (conf `0.94`, `P(action)=0.99`, cos `0.867`, MNLI said `DISTINCT_SIBLING`) | `INV-1VRJ6K` ↔ `INV-EYDVZP` | shared files: `4`
  - `INV-1VRJ6K`: Every open of the Intent review page records one bounded in-memory stage table keyed by its open id — one row per stage with its offset and duration, both memory sides' cache state and child build spans with th
  - `INV-EYDVZP`: Every review open records a stage table keyed by its existing per-open id, carrying the task and leaf, the code and memory tree ids, each side's cache state, and monotonic durations from request acceptance thro
- **`CONFLICTS_REPLACES`** (conf `0.94`, `P(action)=0.99`, cos `0.822`, MNLI said `DISTINCT_SIBLING`) | `INV-7VGMWY` ↔ `INV-XG226D` | shared files: `0`
  - `INV-7VGMWY`: The built package admits every Python 3.14 release (>=3.14,<3.15) while development, CI, and Dagger select uv-managed Python 3.14 from the canonical runtime contract without pinning an exact patch; the package 
  - `INV-XG226D`: Every product environment (checkout, PNT, Dagger, CI workflows, manual release, and documented installs) uses uv-managed CPython 3.14; CI uses setup-uv with minor wildcard 0.13.x and Dagger copies /uv from ghcr
- **`CONFLICTS_REPLACES`** (conf `0.94`, `P(action)=0.99`, cos `0.809`, MNLI said `CONTRADICTION`) | `INV-EJW15DXA` ↔ `INV-Z66EMHMH` | shared files: `1`
  - `INV-EJW15DXA`: Dated L55 bound for the superseded endpoint: GET /api/notes/list returned the same bytes as before the bounding change (files before folders by case-folded name with readdir-order ties; in-root symlinks under t
  - `INV-Z66EMHMH`: Dated L55 bound for the superseded walk: the listing realpath-checked only symlink entries against the resolved root (one followed stat per entry; root resolved once). Current folder endpoint: confinement lives
- **`CONFLICTS_REPLACES`** (conf `0.91`, `P(action)=0.98`, cos `0.796`, MNLI said `CONTRADICTION`) | `INV-D4C9B3` ↔ `INV-HR2JKQ` | shared files: `1`
  - `INV-D4C9B3`: The registered family judgment rule uses the shared history-file population and exact same-path historical equality, retaining frozen rows and refusing new missing or mismatched facts at leaf publication.
  - `INV-HR2JKQ`: A leaf publication validates every item of its own newly published history, while history item checks and re-anchor checks use the same checked_history_files scope.
- **`CONFLICTS_REPLACES`** (conf `0.93`, `P(action)=0.98`, cos `0.818`, MNLI said `CONTRADICTION`) | `INV-R1R0Q8` ↔ `INV-WZ8R0Q` | shared files: `2`
  - `INV-R1R0Q8`: The Lean citation scanner binds each source-written name in a simple or bracketed alias command at the command's keyword line and through the end of its target.
  - `INV-WZ8R0Q`: The Lean reader preserves source-written names and complete declaration extents, and binds full names where scope is known.
- **`CONFLICTS_REPLACES`** (conf `0.85`, `P(action)=0.97`, cos `0.813`, MNLI said `CONTRADICTION`) | `INV-B37MWR` ↔ `INV-N5KQ73` | shared files: `1`
  - `INV-B37MWR`: Plain-string JavaScript and TypeScript test-case titles resolve as proof symbols with unique bare-title support; invalid UTF-8 symbols are unverifiable; and a case that no name reaches is proved by the exact li
  - `INV-N5KQ73`: A test case that runs but that no name reaches is proved by the exact lines it occupies, and a case that does not run proves nothing and no range reaches it.
- **`CONFLICTS_REPLACES`** (conf `0.93`, `P(action)=0.97`, cos `0.853`, MNLI said `CONTRADICTION`) | `INV-GTM0WS` ↔ `INV-XYD593` | shared files: `0`
  - `INV-GTM0WS`: knowledge_integrity_check projects routes as summary counts and worklist as path, digest, itemCount, state, owner, and itemsByKind without inlining per-family route rows or worklist items.
  - `INV-XYD593`: The routes report is answered by one routes_report function so the curator's knowledge-routes command and knowledge_integrity_check compute the same routes, route state, and mechanical suggestions, while knowle
- **`CLARIFY_DUP`** (conf `0.41`, `P(action)=0.96`, cos `0.881`, MNLI said `DUPLICATE`) | `INV-5ZMMN3` ↔ `INV-6AM3V9` | shared files: `1`
  - `INV-5ZMMN3`: A file beside the target whose name carries a process number that the operating system cannot take is not known to be a leftover: it stays, and the atomic write succeeds.
  - `INV-6AM3V9`: An impossible operating-system process number does not establish that a temporary-file writer is gone and cannot turn an already-published atomic write into a failure.
- **`B_STRONGER`** (conf `0.41`, `P(action)=0.96`, cos `0.845`, MNLI said `DISTINCT_SIBLING`) | `INV-2MWAYK` ↔ `INV-JS6GJ7` | shared files: `0`
  - `INV-2MWAYK`: The Paseo host release is one exact version named by the packaged build contract together with the whole npm lock, every reader takes that version from the contract, and the retired settings-selected version ne
  - `INV-JS6GJ7`: The bundled Paseo host contract, host manifest and complete npm lock pin @getpaseo/cli to 0.16.2. The plugin development SDK pins the same release and the plugin manifest requires Paseo >=0.15.0.
- **`CONFLICTS_REPLACES`** (conf `0.83`, `P(action)=0.94`, cos `0.812`, MNLI said `CONTRADICTION`) | `INV-68QN0P` ↔ `INV-ZYWR60` | shared files: `1`
  - `INV-68QN0P`: Architect, Orchestrator and Manager start an Investigator only in their admitted Projects/sprint/master scopes; a leaf selection refuses before launch and the selected panel keeps its primary Manager or Orchest
  - `INV-ZYWR60`: An investigator starts on a master that no sprint commands and never on a leaf.
- **`CONFLICTS_REPLACES`** (conf `0.85`, `P(action)=0.93`, cos `0.791`, MNLI said `CONTRADICTION`) | `INV-4N6Y14` ↔ `INV-YHCVE3` | shared files: `1`
  - `INV-4N6Y14`: A registered paired read serves an existing in-scope card omitted by a stale route index and identifies the stale index and refresh action.
  - `INV-YHCVE3`: A task-scoped registered paired read observes the leaf's uncommitted code and memory card while an unscoped read observes the unchanged official pair.
- **`CONFLICTS_REPLACES`** (conf `0.86`, `P(action)=0.93`, cos `0.809`, MNLI said `CONTRADICTION`) | `INV-01JP62` ↔ `INV-W4XGR4` | shared files: `1`
  - `INV-01JP62`: The sweep and the controls judge through one shared `classify`; every sweep and control aspect runs on the final bytes on its own subTest, and one tool's deadline is recorded as that tool's unvalidatable findin
  - `INV-W4XGR4`: The existing sweep awaits initialization, response and cleanup with sixty-second phase budgets and surfaces its named deadline outside the product-raiser classifier.
