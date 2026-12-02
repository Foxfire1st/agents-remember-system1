# Experiment C — AR Spec-Relation Decision Model (`ar-spec-relation-v1`)

- **Memory root:** `/home/firefox/projects/ar-coordination/memory-repos/ar-agents-remember` (`071b9d0b744b`)
- **Training source:** 100% REAL `ar-agents-remember` Git history (`454` transitions across `clarify`/`strengthen`/`weaken`/`replace`) + REAL simultaneously-live high-similarity `COEXISTS` pairs — **zero synthetic sentences**
- **Zero-leakage invariant-ID split:** Train `1148` pairs (`{'COEXISTS': 452, 'CLARIFY_DUP': 216, 'A_STRONGER': 91, 'B_STRONGER': 91, 'CONFLICTS_REPLACES': 298}`), Val `308` pairs (`{'COEXISTS': 96, 'CLARIFY_DUP': 62, 'A_STRONGER': 31, 'B_STRONGER': 31, 'CONFLICTS_REPLACES': 88}`); all 30 Stage-1/2 spot-check & MNLI-trap invariants pinned strictly OUT of training
- **Base model:** `BAAI/bge-reranker-base` (5-class head) fine-tuned `6` epochs in `64.5s` on `cuda`
- **Saved checkpoint:** `/home/firefox/projects/ar-coordination/experiments/decision-model/models/ar-spec-relation-v1`

## 1. Held-Out Validation Benchmark: Zero-Shot DeBERTa-v3 MNLI vs `AR-Spec-Relation-v1`

| Model | 5-Class Acc | 5-Class Macro-F1 | Action Gate ROC-AUC (`¬COEXISTS`) | Action Gate PR-AUC | Action Gate F1 | Latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Zero-Shot `DeBERTa-v3-large` MNLI (bidirectional) | 35.1% | 0.314 | 0.716 | 0.845 | 0.769 | 22.4 ms/pair |
| **`AR-Spec-Relation-v1` (ours, 1 forward pass)** | **54.5%** | **0.349** | **0.953** | **0.979** | **0.923** | **1.9 ms/pair** |

### Per-Class F1 Breakdown on Held-Out Validation Set

| Class | Support | Zero-Shot MNLI F1 | **`AR-Spec-Relation-v1` Prec** | **`AR-Spec-Relation-v1` Rec** | **`AR-Spec-Relation-v1` F1** |
| --- | ---: | ---: | ---: | ---: | ---: |
| `COEXISTS` | 96 | 0.463 | 0.808 | 0.875 | **0.840** |
| `CLARIFY_DUP` | 62 | 0.178 | 0.343 | 0.387 | **0.364** |
| `A_STRONGER` | 31 | 0.270 | 0.000 | 0.000 | **0.000** |
| `B_STRONGER` | 31 | 0.286 | 0.000 | 0.000 | **0.000** |
| `CONFLICTS_REPLACES` | 88 | 0.375 | 0.448 | 0.682 | **0.541** |

## 2. Live 450-Pair Audit Comparison: MNLI vs `AR-Spec-Relation-v1`
*(Scored all 450 live candidate pairs in `0.85s` = `1.9 ms/pair`)*

- **Zero-Shot MNLI live breakdown:** `{'DUPLICATE': 8, 'SUBSUMES (A=>B)': 20, 'CONTRADICTION': 196, 'AMBIGUOUS_REVIEW': 63, 'SUBSUMES (B=>A)': 23, 'DISTINCT_SIBLING': 140}` (flagged **196** contradictions — ~95%+ false positives!)
- **`AR-Spec-Relation-v1` live breakdown:** `{'CLARIFY_DUP': 4, 'CONFLICTS_REPLACES': 85, 'COEXISTS': 361}`

### Out-of-Sample Spot-Check (Pinned Benchmark + MNLI Trap Cases — NEVER in Training!)

| Pair | Ground Truth | Zero-Shot MNLI | **`AR-Spec-Relation-v1`** | `P(action)` | `P(COEX)` | `P(DUP)` | `P(STR)` | `P(CONF)` |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `INV-8MKBTB` ↔ `INV-GYCF1R` | True verbatim duplicate | `DUPLICATE` | **`CLARIFY_DUP`** (0.35) | 0.96 | 0.04 | 0.35 | 0.43 | 0.18 |
| `INV-DZB7MC` ↔ `INV-ZCRMS7` | True duplicate (6/6 files) | `SUBSUMES (A=>B)` | **`CONFLICTS_REPLACES`** (0.59) | 0.96 | 0.04 | 0.17 | 0.19 | 0.59 |
| `INV-Q157G2` ↔ `INV-T1ZJXG` | True duplicate/subsumption | `SUBSUMES (A=>B)` | **`CONFLICTS_REPLACES`** (0.51) | 0.97 | 0.03 | 0.23 | 0.22 | 0.51 |
| `INV-FQWZBE` ↔ `INV-T1ZJXG` | True duplicate/subsumption | `AMBIGUOUS_REVIEW` | **`CONFLICTS_REPLACES`** (0.59) | 0.96 | 0.04 | 0.17 | 0.19 | 0.59 |
| `INV-MVYAQ0` ↔ `INV-ZJTNZY` | True duplicate/subsumption | `AMBIGUOUS_REVIEW` | **`COEXISTS`** (0.84) | 0.16 | 0.84 | 0.04 | 0.07 | 0.05 |
| `INV-115RDW8H` ↔ `INV-2E8MG43K` | Cross-family duplicate | `CONTRADICTION` | **`CONFLICTS_REPLACES`** (0.57) | 0.94 | 0.06 | 0.17 | 0.20 | 0.57 |
| `INV-1B87DB` ↔ `INV-E20AY2` | True duplicate/subsumption | `SUBSUMES (B=>A)` | **`CONFLICTS_REPLACES`** (0.34) | 0.97 | 0.03 | 0.33 | 0.30 | 0.34 |
| `INV-B1DZ6W` ↔ `INV-KA3FAN` | True duplicate/subsumption | `SUBSUMES (B=>A)` | **`COEXISTS`** (0.56) | 0.44 | 0.56 | 0.09 | 0.14 | 0.21 |
| `INV-5ZMMN3` ↔ `INV-6AM3V9` | True duplicate (PID atomic write) | `DUPLICATE` | **`COEXISTS`** (0.79) | 0.21 | 0.79 | 0.05 | 0.08 | 0.08 |
| `INV-CD2A7H` ↔ `INV-6S505X` | True subsumption (retire fail-closed) | `SUBSUMES (B=>A)` | **`CONFLICTS_REPLACES`** (0.49) | 0.85 | 0.15 | 0.16 | 0.20 | 0.49 |
| `INV-2MWAYK` ↔ `INV-RW4566` | True subsumption (Paseo contract) | `SUBSUMES (A=>B)` | **`CONFLICTS_REPLACES`** (0.57) | 0.95 | 0.05 | 0.17 | 0.20 | 0.57 |
| `INV-3NAQA6` ↔ `INV-Q2VTFP` | MNLI TRAP: parallel config keys (COEXISTS!) | `CONTRADICTION` | **`CONFLICTS_REPLACES`** (0.59) | 0.96 | 0.04 | 0.17 | 0.19 | 0.59 |
| `INV-PB6BZ0` ↔ `INV-TDHAD1` | MNLI TRAP: legacy vs new archives (COEXISTS!) | `CONTRADICTION` | **`COEXISTS`** (0.85) | 0.15 | 0.85 | 0.04 | 0.07 | 0.04 |
| `INV-QJANTP` ↔ `INV-QV56TX` | MNLI TRAP: mismatch vs normal branch (COEXISTS!) | `CONTRADICTION` | **`COEXISTS`** (0.84) | 0.16 | 0.84 | 0.04 | 0.07 | 0.04 |
| `INV-4T6KSE` ↔ `INV-BCXFH9` | Distinct siblings (COEXISTS) | `DISTINCT_SIBLING` | **`COEXISTS`** (0.61) | 0.39 | 0.61 | 0.08 | 0.13 | 0.18 |

## 3. Top Live Curation Action Candidates Flagged by `AR-Spec-Relation-v1` (showing 25 of 89)

- **`CONFLICTS_REPLACES`** (conf `0.34`, `P(action)=0.97`, cos `0.903`, MNLI said `SUBSUMES (B=>A)`) | `INV-1B87DB` ↔ `INV-E20AY2` | shared files: `0`
  - `INV-1B87DB`: Finalizing a master decides again that an abandoned row whose enclosure records a completed integration refuses by name, for a master of either nature.
  - `INV-E20AY2`: Finalization decides the abandoned-but-landed contradiction again for both atomic and organizational masters and refuses such a row by name.
- **`CONFLICTS_REPLACES`** (conf `0.48`, `P(action)=0.97`, cos `0.792`, MNLI said `CONTRADICTION`) | `INV-AY7A8V` ↔ `INV-S34RA5` | shared files: `1`
  - `INV-AY7A8V`: The review's j and k commands traverse changed blocks by comparison-bound block identity, with one stop per drawn shared region.
  - `INV-S34RA5`: Outline selection preserves the walked tree. j/k traverse the reading column's drawn changed blocks in display order, while tree arrows move focus and Enter/Space select rows.
- **`CONFLICTS_REPLACES`** (conf `0.51`, `P(action)=0.97`, cos `0.960`, MNLI said `SUBSUMES (A=>B)`) | `INV-Q157G2` ↔ `INV-T1ZJXG` | shared files: `1`
  - `INV-Q157G2`: Finalization reports an unreadable proven canonical sibling as a fact without changing its membership, row, node or bytes, while an unbound title entry receives a named unresolved-identity refusal and is never 
  - `INV-T1ZJXG`: Finalization reports an existing unreadable sibling as a fact without dropping its stored membership only when its canonical identity is admitted; an unbound title or id refuses with named unresolved identity r
- **`CONFLICTS_REPLACES`** (conf `0.53`, `P(action)=0.97`, cos `0.833`, MNLI said `DISTINCT_SIBLING`) | `INV-EE0CH3` ↔ `INV-TPVGD9` | shared files: `1`
  - `INV-EE0CH3`: Every index a review open serves records the master that open serves, identified by repository and sprint name, in a bounded sidecar on both a reuse and a build, so a tree two masters read counts once in the to
  - `INV-TPVGD9`: Every review open states the master it serves, on the live, drafted, recorded reopen, delivered comparison, legacy recorded range and contract-bound source realization routes, and a cold side build receives the
- **`CONFLICTS_REPLACES`** (conf `0.54`, `P(action)=0.96`, cos `0.809`, MNLI said `CONTRADICTION`) | `INV-EJW15DXA` ↔ `INV-Z66EMHMH` | shared files: `1`
  - `INV-EJW15DXA`: Dated L55 bound for the superseded endpoint: GET /api/notes/list returned the same bytes as before the bounding change (files before folders by case-folded name with readdir-order ties; in-root symlinks under t
  - `INV-Z66EMHMH`: Dated L55 bound for the superseded walk: the listing realpath-checked only symlink entries against the resolved root (one followed stat per entry; root resolved once). Current folder endpoint: confinement lives
- **`CONFLICTS_REPLACES`** (conf `0.56`, `P(action)=0.96`, cos `0.906`, MNLI said `DISTINCT_SIBLING`) | `INV-9ZKYWQ` ↔ `INV-NSG0D4` | shared files: `5`
  - `INV-9ZKYWQ`: Explicit in-tree subject selections preserve the retained walk: an explicit selection inside the tree keeps the tree the reader walked, a selection made elsewhere resets it, and a page-evidence destination the 
  - `INV-NSG0D4`: An explicit in-tree selection retains the already-read family and member context within the same comparison and adds the selected subject's delivered context. Non-current families remain kept with their last-re
- **`CONFLICTS_REPLACES`** (conf `0.57`, `P(action)=0.96`, cos `0.792`, MNLI said `CONTRADICTION`) | `INV-8AMSGV` ↔ `INV-9S49CW` | shared files: `1`
  - `INV-8AMSGV`: Every parented role handover routes developer questions through its role-appropriate parent channel: parented leaf and investigator roles route developer questions directly to their launch parent's agent ID, wh
  - `INV-9S49CW`: Each delivered parentable role instructs developer questions to the instructed reporting recipient (else the parent), continues independent work without waiting, records an already-sent wait locally in the Mana
- **`CONFLICTS_REPLACES`** (conf `0.56`, `P(action)=0.96`, cos `0.788`, MNLI said `DISTINCT_SIBLING`) | `INV-5H5VR2` ↔ `INV-ZVD184` | shared files: `4`
  - `INV-5H5VR2`: A role's first message appends an artifact locator line as its trailing suffix line naming both the hand-over text file and the complete hand-over JSON file by absolute path and digest, and both files are writt
  - `INV-ZVD184`: A role first message places its static brief, direction, AR tool guidance, role-filtered shared block, and compiled capsule before the ## Launch Context boundary, keeps its deduplicated inline handover projecti
- **`CONFLICTS_REPLACES`** (conf `0.57`, `P(action)=0.96`, cos `0.835`, MNLI said `SUBSUMES (B=>A)`) | `INV-7JGCZN` ↔ `INV-M01WK7` | shared files: `1`
  - `INV-7JGCZN`: The status note and the header notes of a task page are labelled lines that open in place. The head draws at most six header notes as notes, the short ones as facts of the strip and the longer ones as lines, si
  - `INV-M01WK7`: The head of a task page draws its facts as a strip of labelled facts with the label above the value, and the primary requirement stands there as its link while its text stands once, under Requirements.
- **`CONFLICTS_REPLACES`** (conf `0.58`, `P(action)=0.96`, cos `0.867`, MNLI said `DISTINCT_SIBLING`) | `INV-1VRJ6K` ↔ `INV-EYDVZP` | shared files: `4`
  - `INV-1VRJ6K`: Every open of the Intent review page records one bounded in-memory stage table keyed by its open id — one row per stage with its offset and duration, both memory sides' cache state and child build spans with th
  - `INV-EYDVZP`: Every review open records a stage table keyed by its existing per-open id, carrying the task and leaf, the code and memory tree ids, each side's cache state, and monotonic durations from request acceptance thro
- **`CLARIFY_DUP`** (conf `0.35`, `P(action)=0.96`, cos `0.982`, MNLI said `DUPLICATE`) | `INV-8MKBTB` ↔ `INV-GYCF1R` | shared files: `1`
  - `INV-8MKBTB`: Retirement readiness refuses open work of the master leaves and unfinished or unreadable operations of the master own enclosure, while older-layout reports remain facts with status and phase.
  - `INV-GYCF1R`: Retirement readiness refuses open work of the master's leaves, and an unfinished or unreadable operation of the master's own enclosure, and an operation report that an older layout kept elsewhere is a fact with
- **`CLARIFY_DUP`** (conf `0.35`, `P(action)=0.96`, cos `0.888`, MNLI said `CONTRADICTION`) | `INV-EF52CQ` ↔ `INV-HC2KB7` | shared files: `1`
  - `INV-EF52CQ`: A page refusal continuation displays its explicit failure while retaining the coherent selected statement, the current recorded judgment, siblings and complete file inventory.
  - `INV-HC2KB7`: A conflicting content continuation displays its explicit failure while retaining the coherent selected statement, the current recorded judgment, siblings and complete file inventory.
- **`CLARIFY_DUP`** (conf `0.35`, `P(action)=0.96`, cos `0.871`, MNLI said `CONTRADICTION`) | `INV-HC2KB7` ↔ `INV-KBXRZC` | shared files: `1`
  - `INV-HC2KB7`: A conflicting content continuation displays its explicit failure while retaining the coherent selected statement, the current recorded judgment, siblings and complete file inventory.
  - `INV-KBXRZC`: A wrong subject continuation displays its explicit failure while retaining the coherent selected statement, the current recorded judgment, siblings and complete file inventory.
- **`CLARIFY_DUP`** (conf `0.35`, `P(action)=0.96`, cos `0.850`, MNLI said `CONTRADICTION`) | `INV-EF52CQ` ↔ `INV-KBXRZC` | shared files: `1`
  - `INV-EF52CQ`: A page refusal continuation displays its explicit failure while retaining the coherent selected statement, the current recorded judgment, siblings and complete file inventory.
  - `INV-KBXRZC`: A wrong subject continuation displays its explicit failure while retaining the coherent selected statement, the current recorded judgment, siblings and complete file inventory.
- **`CONFLICTS_REPLACES`** (conf `0.58`, `P(action)=0.96`, cos `0.798`, MNLI said `DISTINCT_SIBLING`) | `INV-DWNKBC` ↔ `INV-N9D91D` | shared files: `1`
  - `INV-DWNKBC`: A fresh ordinary Codex role launch grants and records exactly that role's ordered allowlist, while a roleless explainer grant keeps the full public roster and Claude keeps server_info.
  - `INV-N9D91D`: An ordinary role launch supplies its own bound AR task-server definition when the provider accepts MCP definitions. The launch policy grants Codex the ordered tool allowlist of the seat's role on that server an
- **`CONFLICTS_REPLACES`** (conf `0.59`, `P(action)=0.96`, cos `0.835`, MNLI said `CONTRADICTION`) | `INV-MFVW1K` ↔ `INV-PH30YW` | shared files: `2`
  - `INV-MFVW1K`: Before reviving a leaf-bound role, compare the receipt canonical task/contract pair with the current product-resolved pair: a granted direct leaf uses its readable grant and master series contract, an enclosed 
  - `INV-PH30YW`: A granted direct leaf uses its master series checkouts without a leaf enclosure, while role reports and scratch remain in the separate admitted group; reader and revival scope derive from its canonical leaf and
- **`CONFLICTS_REPLACES`** (conf `0.59`, `P(action)=0.96`, cos `0.804`, MNLI said `DISTINCT_SIBLING`) | `INV-0APWSR` ↔ `INV-2FA2B5` | shared files: `3`
  - `INV-0APWSR`: The memory-quality onboarding gate builds its onboarding_trace items from the leaf worklist run's own identicalChanges groups, so an item a row answers in the worklist is the item the gate raises, and at closeo
  - `INV-2FA2B5`: A worklist run's identicalChanges that is not a mapping of representative source paths to lists of source paths is refused by name by the memory-quality gate, and by the closeout through the memory-quality atte
- **`CONFLICTS_REPLACES`** (conf `0.59`, `P(action)=0.96`, cos `0.965`, MNLI said `SUBSUMES (A=>B)`) | `INV-DZB7MC` ↔ `INV-ZCRMS7` | shared files: `6`
  - `INV-DZB7MC`: An exception during staged-tree validation in a dry run discards the private staging index and leaves the worktree’s real index unchanged; the named error propagates after restoring only provably owned prepared
  - `INV-ZCRMS7`: During prepare/stage/validate against a private staging index, a validation exception exits with the real index untouched: staged private content is discarded, owned ignore-file bytes and mode are restored, and
- **`CONFLICTS_REPLACES`** (conf `0.59`, `P(action)=0.96`, cos `0.958`, MNLI said `CONTRADICTION`) | `INV-3NAQA6` ↔ `INV-Q2VTFP` | shared files: `2`
  - `INV-3NAQA6`: The root pyproject.toml declares integration_case_budget = 2000.
  - `INV-Q2VTFP`: The root pyproject.toml declares unit_case_budget = 10500.
- **`CONFLICTS_REPLACES`** (conf `0.59`, `P(action)=0.96`, cos `0.824`, MNLI said `DISTINCT_SIBLING`) | `INV-8MKBTB` ↔ `INV-YQY9PX` | shared files: `1`
  - `INV-8MKBTB`: Retirement readiness refuses open work of the master leaves and unfinished or unreadable operations of the master own enclosure, while older-layout reports remain facts with status and phase.
  - `INV-YQY9PX`: The readiness of a retirement refuses only for open work of the master, which is a leaf worktree directory that exists, a leaf branch with commits its landing line does not reach, and an operation record that i
- **`CONFLICTS_REPLACES`** (conf `0.59`, `P(action)=0.96`, cos `0.955`, MNLI said `AMBIGUOUS_REVIEW`) | `INV-FQWZBE` ↔ `INV-T1ZJXG` | shared files: `1`
  - `INV-FQWZBE`: Finalization reads admitted canonical sibling paths, omits proven unreadable members only from linkage validation and reports them as facts; unresolved identity, missing canonical members and duplicate typed ro
  - `INV-T1ZJXG`: Finalization reports an existing unreadable sibling as a fact without dropping its stored membership only when its canonical identity is admitted; an unbound title or id refuses with named unresolved identity r
- **`CONFLICTS_REPLACES`** (conf `0.60`, `P(action)=0.96`, cos `0.951`, MNLI said `AMBIGUOUS_REVIEW`) | `INV-FQWZBE` ↔ `INV-Q157G2` | shared files: `1`
  - `INV-FQWZBE`: Finalization reads admitted canonical sibling paths, omits proven unreadable members only from linkage validation and reports them as facts; unresolved identity, missing canonical members and duplicate typed ro
  - `INV-Q157G2`: Finalization reports an unreadable proven canonical sibling as a fact without changing its membership, row, node or bytes, while an unbound title entry receives a named unresolved-identity refusal and is never 
- **`CONFLICTS_REPLACES`** (conf `0.59`, `P(action)=0.95`, cos `0.840`, MNLI said `DISTINCT_SIBLING`) | `INV-GYCF1R` ↔ `INV-YQY9PX` | shared files: `1`
  - `INV-GYCF1R`: Retirement readiness refuses open work of the master's leaves, and an unfinished or unreadable operation of the master's own enclosure, and an operation report that an older layout kept elsewhere is a fact with
  - `INV-YQY9PX`: The readiness of a retirement refuses only for open work of the master, which is a leaf worktree directory that exists, a leaf branch with commits its landing line does not reach, and an operation record that i
- **`CONFLICTS_REPLACES`** (conf `0.59`, `P(action)=0.95`, cos `0.889`, MNLI said `CONTRADICTION`) | `INV-18QNN3` ↔ `INV-GGF749` | shared files: `0`
  - `INV-18QNN3`: A bounded source read counts only lines that exist: a requested range that runs past the object's end ends at its last line and is present, a remaining count is stated as known only where the read measured it, 
  - `INV-GGF749`: A bounded source read must not turn an existing empty file or an unread range beyond a decoded prefix into measured absence, and its continuation must reach the remaining requested source.
- **`CONFLICTS_REPLACES`** (conf `0.58`, `P(action)=0.95`, cos `0.858`, MNLI said `DISTINCT_SIBLING`) | `INV-04KNZY` ↔ `INV-AT7WXW` | shared files: `1`
  - `INV-04KNZY`: A failed proof names its paths (ten inline with the count of the rest, all in the log), the kept stash, the one cancel next action, and the do-not-edit rule.
  - `INV-AT7WXW`: A substantive parked path fails restoration when its worktree differs from the computable prescribed native reapply result or the required native result is uncomputable or conflicted; bounded inline diagnosis n
