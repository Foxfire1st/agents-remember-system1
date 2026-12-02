# Curator Preflight Engine — Live End-to-End Prototype Demo

- **Device:** `cuda` | **Spec model dtype:** `torch.float16` | **Boot time:** `46.27s`
- **Indexed live store:** `1518` invariants, `119` families (`071b9d0b744b`)

## Summary Table

| # | Scenario | Verdict | Top Collision (if any) | Recommended Family | Total Latency |
| --- | --- | --- | --- | --- | ---: |
| 1 | 1. Brand-new BUG-L79 invariant | **`NOVEL_JOIN_FAMILY`** | *(none — clean)* | `FAM-C20KNR` (`P=1.00`, JOIN_FAMILY) | **175.0 ms** |
| 2 | 2. Brand-new Row-815 Explainer video Range invariant | **`NOVEL_CLEAN`** | *(none — clean)* | `FAM-EASWS6` (`P=0.00`, UNGROUPED_OR_NEW) | **184.5 ms** |
| 3 | 3. Accidental rephrased duplicate of existing private staging index rule | **`DUPLICATE_DO_NOT_MINT`** | `INV-DZB7MC` (CLARIFY_DUP, `P=1.00`) | `FAM-61DY2V` (`P=0.03`, UNGROUPED_OR_NEW) | **185.6 ms** |
| 4 | 4. Silent threshold conflict on pyproject.toml budget | **`CONFLICT_OR_REPLACE`** | `INV-3NAQA6` (CONFLICTS_REPLACES, `P=1.00`) | `FAM-QH2SJV` (`P=0.79`, JOIN_FAMILY) | **184.3 ms** |
| 5 | 5. Parallel NEW config budget in pyproject.toml | **`CONFLICT_OR_REPLACE`** | `INV-PDCN3H` (CONFLICTS_REPLACES, `P=0.80`) | `FAM-QH2SJV` (`P=0.02`, UNGROUPED_OR_NEW) | **223.6 ms** |
| 6 | 6. Strengthening an existing rule | **`STRENGTHEN_EXISTING`** | `INV-8MKBTB` (DRAFT_STRONGER, `P=1.00`) | `FAM-HBNM5A` (`P=0.14`, UNGROUPED_OR_NEW) | **161.8 ms** |
| 7 | 7. Weakening / subset already subsumed by existing rule | **`CONFLICT_OR_REPLACE`** | `INV-7VGMWY` (CONFLICTS_REPLACES, `P=0.95`) | `FAM-QDY93G` (`P=0.63`, REVIEW_FAMILY) | **142.2 ms** |
| 8 | 8. Real ungrouped invariant tested for family routing | **`NOVEL_CLEAN`** | *(none — clean)* | `FAM-8SX6BT` (`P=0.20`, UNGROUPED_OR_NEW) | **164.3 ms** |

**Average end-to-end preflight latency across all 8 scenarios: `177.7 ms`**

## Detailed Preflight Outputs

### 1. Brand-new BUG-L79 invariant (not in store yet — should be NOVEL / join knowledge_read family!)
- **Draft:** knowledge_read accepts an omitted memoryRoot whenever repo_id or contractPath is supplied, resolving the configured or contract-paired memory root server-side while keeping explicit memoryRoot as an override, and defaults compact=true on impact and dependent views.
- **Verdict:** **`NOVEL_JOIN_FAMILY`** (`175.0 ms` = embed `38.2` + family `71.6` + spec `65.2`)
- **Guidance:** No rule collisions detected (all top-8 neighbors COEXISTS). Mint new invariant and attach to FAM-C20KNR ('Single-open, pre-filtered, per-call-cached dependent and impact reads', P=1.00).
- **Top family:** `FAM-C20KNR` — *Single-open, pre-filtered, per-call-cached dependent and impact reads* (`P=0.996`, cos `0.697`, action `JOIN_FAMILY`)
- **Closest neighbor (cleared `COEXISTS`):** `INV-4NNXH1` (`P(COEX)=0.96`, cos `0.831`): knowledge_read automatically pairs memoryRoot to its code repository on every fresh and continuation page using explicit-argument, leaf-enclosure, configured-repository, and fallba

### 2. Brand-new Row-815 Explainer video Range invariant (not in store yet — should be NOVEL_JOIN_FAMILY canvas/media!)
- **Draft:** The canvas page_asset route advertises Accept-Ranges: bytes and serves HTTP 206 Partial Content or 416 Range Not Satisfiable using serving.media.parse_range while preserving every security header from canvas.policy.asset_headers.
- **Verdict:** **`NOVEL_CLEAN`** (`184.5 ms` = embed `43.0` + family `76.7` + spec `64.6`)
- **Guidance:** No rule collisions detected; safe to mint as a new ungrouped invariant (or open a new family).
- **Top family:** `FAM-EASWS6` — *Bounded generation-qualified content reuse* (`P=0.000`, cos `0.560`, action `UNGROUPED_OR_NEW`)
- **Closest neighbor (cleared `COEXISTS`):** `INV-R38XGA` (`P(COEX)=0.98`, cos `0.672`): The pinned kit is the presenter's offline toolbox, not a boundary: a page names a kit file by its contract path inside its own revision, the bytes are compared with the shipped man

### 3. Accidental rephrased duplicate of existing private staging index rule (should catch INV-DZB7MC / INV-ZCRMS7!)
- **Draft:** If validation raises an exception while validating a staged tree in a dry run, the private staging index is discarded so the real Git index stays untouched and the named error propagates.
- **Verdict:** **`DUPLICATE_DO_NOT_MINT`** (`185.6 ms` = embed `32.8` + family `87.3` + spec `65.4`)
- **Guidance:** Likely duplicate of INV-DZB7MC (P(action)=1.00, dup=0.71). Revise/clarify INV-DZB7MC instead of minting a new invariant.
- **Top family:** `FAM-61DY2V` — *Gated leaf publication* (`P=0.031`, cos `0.665`, action `UNGROUPED_OR_NEW`)
- **Collision `INV-DZB7MC`:** `CLARIFY_DUP` (`conf=0.71`, `P(action)=1.00`, cos `0.930`, fams `[]`)
  - Existing: An exception during staged-tree validation in a dry run discards the private staging index and leaves the worktree’s real index unchanged; the named error propagates after restoring only provably owned prepared ignore-fi
- **Collision `INV-ZCRMS7`:** `CLARIFY_DUP` (`conf=0.28`, `P(action)=0.78`, cos `0.867`, fams `[]`)
  - Existing: During prepare/stage/validate against a private staging index, a validation exception exits with the real index untouched: staged private content is discarded, owned ignore-file bytes and mode are restored, and the named

### 4. Silent threshold conflict on pyproject.toml budget (should catch CONFLICT with INV-3NAQA6!)
- **Draft:** The root pyproject.toml declares integration_case_budget = 4000.
- **Verdict:** **`CONFLICT_OR_REPLACE`** (`184.3 ms` = embed `34.4` + family `55.8` + spec `93.9`)
- **Guidance:** Conflicts with / replaces INV-3NAQA6 (P(action)=1.00, conf=0.98). Either update INV-3NAQA6 with effect=replace or resolve the conflict.
- **Top family:** `FAM-QH2SJV` — *The current selected-case rails and their screens agree* (`P=0.792`, cos `0.613`, action `JOIN_FAMILY`)
- **Collision `INV-3NAQA6`:** `CONFLICTS_REPLACES` (`conf=0.98`, `P(action)=1.00`, cos `0.962`, fams `['FAM-QH2SJV']`)
  - Existing: The root pyproject.toml declares integration_case_budget = 2000.
- **Collision `INV-PDCN3H`:** `CONFLICTS_REPLACES` (`conf=0.78`, `P(action)=0.88`, cos `0.724`, fams `[]`)
  - Existing: The operative file-size limit is the detector's constant, not the declaration, and a historical record is never scrubbed to satisfy a check. `pyproject.toml` arms the step (`file_size_armed = true`) without stating the l

### 5. Parallel NEW config budget in pyproject.toml (TRAP — should be NOVEL / COEXISTS with 10500/2000!)
- **Draft:** The root pyproject.toml declares e2e_case_budget = 350.
- **Verdict:** **`CONFLICT_OR_REPLACE`** (`223.6 ms` = embed `81.1` + family `87.6` + spec `54.9`)
- **Guidance:** Conflicts with / replaces INV-PDCN3H (P(action)=0.80, conf=0.68). Either update INV-PDCN3H with effect=replace or resolve the conflict.
- **Top family:** `FAM-QH2SJV` — *The current selected-case rails and their screens agree* (`P=0.017`, cos `0.589`, action `UNGROUPED_OR_NEW`)
- **Collision `INV-PDCN3H`:** `CONFLICTS_REPLACES` (`conf=0.68`, `P(action)=0.80`, cos `0.726`, fams `[]`)
  - Existing: The operative file-size limit is the detector's constant, not the declaration, and a historical record is never scrubbed to satisfy a check. `pyproject.toml` arms the step (`file_size_armed = true`) without stating the l

### 6. Strengthening an existing rule (adding a new refusal condition to retirement — should catch DRAFT_STRONGER!)
- **Draft:** Retirement readiness refuses open work of the master's leaves, unfinished or unreadable operations of the master's own enclosure, and any unarchived explainer workspace under that master, while older-layout reports remain facts with status and phase.
- **Verdict:** **`STRENGTHEN_EXISTING`** (`161.8 ms` = embed `37.7` + family `73.0` + spec `51.0`)
- **Guidance:** Your draft strengthens INV-8MKBTB (P(action)=1.00, draft>existing=0.70). Revise INV-8MKBTB with effect=strengthen instead of creating a sibling.
- **Top family:** `FAM-HBNM5A` — *A master retirement is one recoverable operation* (`P=0.143`, cos `0.635`, action `UNGROUPED_OR_NEW`)
- **Collision `INV-8MKBTB`:** `DRAFT_STRONGER` (`conf=0.70`, `P(action)=1.00`, cos `0.962`, fams `[]`)
  - Existing: Retirement readiness refuses open work of the master leaves and unfinished or unreadable operations of the master own enclosure, while older-layout reports remain facts with status and phase.
- **Collision `INV-GYCF1R`:** `CLARIFY_DUP` (`conf=0.49`, `P(action)=1.00`, cos `0.930`, fams `[]`)
  - Existing: Retirement readiness refuses open work of the master's leaves, and an unfinished or unreadable operation of the master's own enclosure, and an operation report that an older layout kept elsewhere is a fact with its statu
- **Collision `INV-YQY9PX`:** `CONFLICTS_REPLACES` (`conf=0.93`, `P(action)=1.00`, cos `0.833`, fams `[]`)
  - Existing: The readiness of a retirement refuses only for open work of the master, which is a leaf worktree directory that exists, a leaf branch with commits its landing line does not reach, and an operation record that is unfinish

### 7. Weakening / subset already subsumed by existing rule (should catch EXISTING_STRONGER / DUPLICATE!)
- **Draft:** The packaged contract selects the Paseo host release version.
- **Verdict:** **`CONFLICT_OR_REPLACE`** (`142.2 ms` = embed `23.4` + family `74.4` + spec `44.3`)
- **Guidance:** Conflicts with / replaces INV-7VGMWY (P(action)=0.95, conf=0.88). Either update INV-7VGMWY with effect=replace or resolve the conflict.
- **Top family:** `FAM-QDY93G` — *One build-owned host lifecycle* (`P=0.631`, cos `0.693`, action `REVIEW_FAMILY`)
- **Collision `INV-7VGMWY`:** `CONFLICTS_REPLACES` (`conf=0.88`, `P(action)=0.95`, cos `0.633`, fams `['FAM-Z69A94']`)
  - Existing: The built package admits every Python 3.14 release (>=3.14,<3.15) while development, CI, and Dagger select uv-managed Python 3.14 from the canonical runtime contract without pinning an exact patch; the package metadata a
- **Collision `INV-RW4566`:** `EXISTING_STRONGER` (`conf=0.89`, `P(action)=0.94`, cos `0.723`, fams `['FAM-QDY93G']`)
  - Existing: The packaged contract selects the host release and whole npm lock, and retired settings selectors never change that release.
- **Collision `INV-2MWAYK`:** `EXISTING_STRONGER` (`conf=0.76`, `P(action)=0.87`, cos `0.798`, fams `[]`)
  - Existing: The Paseo host release is one exact version named by the packaged build contract together with the whole npm lock, every reader takes that version from the contract, and the retired settings-selected version never change

### 8. Real ungrouped invariant tested for family routing (INV-NVWE26 — low cosine 0.68 to FAM-V8AH28!)
- **Draft:** Rule-8 row: caller context, done/refused(code)/state outcome, target role, unknown values as-is.
- **Verdict:** **`NOVEL_CLEAN`** (`164.3 ms` = embed `36.7` + family `79.5` + spec `48.0`)
- **Guidance:** No rule collisions detected; safe to mint as a new ungrouped invariant (or open a new family).
- **Top family:** `FAM-8SX6BT` — *One bounded answer with its record* (`P=0.196`, cos `0.653`, action `UNGROUPED_OR_NEW`)
- **Closest neighbor (cleared `COEXISTS`):** `INV-G8AX2H` (`P(COEX)=0.99`, cos `0.703`): A new or advanced knowledge revision carries the writer's stamp with role, harness, model, effort, seat, task, owner and time. The product resolves it from the caller's launch bind
