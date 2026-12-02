# Upgraded System-1 Curator Preflight v2 — 9-Scenario Verification

- **Device:** `cuda` | **Boot:** `38.38s` (newly embedded blobs: `1637`)
- **Models:** `AR-Family-Router-v2` (Hybrid + File Overlap, `T=2.05`) + `AR-Spec-Relation-v3` (Clean Labels + Diff Spans, `T=1.50`)

| # | Scenario | Verdict | Top Collision (if any) | Recommended Family | Latency |
| --- | --- | --- | --- | --- | ---: |
| 1 | 1. Brand-new BUG-L79 invariant (with touched files) | **`OVERLAP_VERIFY_DISPOSITION`** | `INV-4NNXH1` (CONTRADICTS*, `P(act)=0.68`) | `FAM-C20KNR` (`P=0.98`, JOIN_FAMILY) | **127.4 ms** |
| 2 | 2. Brand-new Row-815 Explainer video Range invariant (with touched files) | **`NOVEL_CLEAN`** | *(none — clean)* | `FAM-N17BB4` (`P=0.01`, UNGROUPED_OR_NEW) | **157.7 ms** |
| 3 | 3. Accidental rephrased duplicate of private staging index rule | **`OVERLAP_VERIFY_DISPOSITION`** | `INV-DZB7MC` (DRAFT_STRONGER*, `P(act)=0.98`) | `FAM-61DY2V` (`P=0.08`, UNGROUPED_OR_NEW) | **107.6 ms** |
| 4 | 4. Silent threshold conflict on pyproject.toml budget (2000 -> 4000) | **`CONFLICT_OR_REPLACE`** | `INV-3NAQA6` (CONTRADICTS, `P(act)=0.99`) | `FAM-QH2SJV` (`P=0.96`, JOIN_FAMILY) | **122.6 ms** |
| 5 | 5. Parallel NEW config budget in pyproject.toml (TRAP -> should be NOVEL) | **`CONFLICT_OR_REPLACE`** | `INV-PDCN3H` (CONTRADICTS, `P(act)=0.95`) | `FAM-QH2SJV` (`P=0.79`, JOIN_FAMILY) | **128.3 ms** |
| 6 | 6. Strengthening retirement readiness (+ unarchived explainer workspace) | **`STRENGTHEN_EXISTING`** | `INV-8MKBTB` (DRAFT_STRONGER, `P(act)=0.99`) | `FAM-HBNM5A` (`P=0.29`, UNGROUPED_OR_NEW) | **143.0 ms** |
| 7 | 7. Subset already subsumed (Paseo host release version) | **`OVERLAP_VERIFY_DISPOSITION`** | `INV-2MWAYK` (EXISTING_STRONGER*, `P(act)=0.74`) | `FAM-QDY93G` (`P=0.42`, REVIEW_FAMILY) | **116.3 ms** |
| 8 | 8. Terse 13-word INV-NVWE26 WITH its real anchored files (previously missed!) | **`NOVEL_CLEAN`** | *(none — clean)* | `FAM-8SX6BT` (`P=0.07`, UNGROUPED_OR_NEW) | **127.4 ms** |
| 9 | 9. Real live contradiction test (INV-Z17EHY tested against store holding INV-DWNKBC!) | **`NOVEL_CLEAN`** | *(none — clean)* | `FAM-120T9N` (`P=0.30`, REVIEW_FAMILY) | **113.0 ms** |

**Average end-to-end latency (`cuda`): `127.0 ms`** (`*` = tentative split honestly surfaced for System 2, zero overconfident anchoring)

### 1. Brand-new BUG-L79 invariant (with touched files)
- **Verdict:** **`OVERLAP_VERIFY_DISPOSITION`** (127.4 ms; scored 13 fams, 4 invs)
- **Guidance:** Strong overlap with INV-4NNXH1 (P(action)=0.68; tentative split: CONTRADICTS=0.38 / EXISTING_STRONGER=0.17). Compare side-by-side before choosing clarify/strengthen/weaken/replace.
- **Collision `INV-4NNXH1`:** `CONTRADICTS` (conf `0.38`, `P(act)=0.68`, cos `0.831`, probs `{'COEXISTS': 0.3221, 'EQUIVALENT': 0.0341, 'DRAFT_STRONGER': 0.0906, 'EXISTING_STRONGER': 0.1729, 'CONTRADICTS': 0.3804}`)

### 2. Brand-new Row-815 Explainer video Range invariant (with touched files)
- **Verdict:** **`NOVEL_CLEAN`** (157.7 ms; scored 17 fams, 1 invs)
- **Guidance:** No collisions detected; safe to mint as a new ungrouped invariant (or start a new family).

### 3. Accidental rephrased duplicate of private staging index rule
- **Verdict:** **`OVERLAP_VERIFY_DISPOSITION`** (107.6 ms; scored 14 fams, 2 invs)
- **Guidance:** Strong overlap with INV-DZB7MC (P(action)=0.98; tentative split: DRAFT_STRONGER=0.41 / EQUIVALENT=0.33). Compare side-by-side before choosing clarify/strengthen/weaken/replace.
- **Collision `INV-DZB7MC`:** `DRAFT_STRONGER` (conf `0.41`, `P(act)=0.98`, cos `0.930`, probs `{'COEXISTS': 0.0214, 'EQUIVALENT': 0.3332, 'DRAFT_STRONGER': 0.4081, 'EXISTING_STRONGER': 0.0938, 'CONTRADICTS': 0.1435}`)
- **Collision `INV-ZCRMS7`:** `EXISTING_STRONGER` (conf `0.60`, `P(act)=0.96`, cos `0.867`, probs `{'COEXISTS': 0.0352, 'EQUIVALENT': 0.053, 'DRAFT_STRONGER': 0.1499, 'EXISTING_STRONGER': 0.5954, 'CONTRADICTS': 0.1665}`)

### 4. Silent threshold conflict on pyproject.toml budget (2000 -> 4000)
- **Verdict:** **`CONFLICT_OR_REPLACE`** (122.6 ms; scored 13 fams, 4 invs)
- **Guidance:** Conflicts with INV-3NAQA6 (conf=0.83). Update INV-3NAQA6 with effect=replace or resolve.
- **Collision `INV-3NAQA6`:** `CONTRADICTS` (conf `0.83`, `P(act)=0.99`, cos `0.962`, probs `{'COEXISTS': 0.0139, 'EQUIVALENT': 0.0234, 'DRAFT_STRONGER': 0.0839, 'EXISTING_STRONGER': 0.0497, 'CONTRADICTS': 0.8291}`)
- **Collision `INV-PDCN3H`:** `CONTRADICTS` (conf `0.80`, `P(act)=0.95`, cos `0.724`, probs `{'COEXISTS': 0.0521, 'EQUIVALENT': 0.0297, 'DRAFT_STRONGER': 0.0608, 'EXISTING_STRONGER': 0.0617, 'CONTRADICTS': 0.7956}`)

### 5. Parallel NEW config budget in pyproject.toml (TRAP -> should be NOVEL)
- **Verdict:** **`CONFLICT_OR_REPLACE`** (128.3 ms; scored 13 fams, 4 invs)
- **Guidance:** Conflicts with INV-PDCN3H (conf=0.79). Update INV-PDCN3H with effect=replace or resolve.
- **Collision `INV-PDCN3H`:** `CONTRADICTS` (conf `0.79`, `P(act)=0.95`, cos `0.726`, probs `{'COEXISTS': 0.0545, 'EQUIVALENT': 0.0301, 'DRAFT_STRONGER': 0.0582, 'EXISTING_STRONGER': 0.0632, 'CONTRADICTS': 0.794}`)

### 6. Strengthening retirement readiness (+ unarchived explainer workspace)
- **Verdict:** **`STRENGTHEN_EXISTING`** (143.0 ms; scored 13 fams, 3 invs)
- **Guidance:** Draft strengthens INV-8MKBTB (conf=0.74). Update INV-8MKBTB with effect=strengthen.
- **Collision `INV-8MKBTB`:** `DRAFT_STRONGER` (conf `0.74`, `P(act)=0.99`, cos `0.962`, probs `{'COEXISTS': 0.0134, 'EQUIVALENT': 0.0429, 'DRAFT_STRONGER': 0.7431, 'EXISTING_STRONGER': 0.1506, 'CONTRADICTS': 0.05}`)
- **Collision `INV-GYCF1R`:** `DRAFT_STRONGER` (conf `0.50`, `P(act)=0.98`, cos `0.930`, probs `{'COEXISTS': 0.0191, 'EQUIVALENT': 0.0642, 'DRAFT_STRONGER': 0.501, 'EXISTING_STRONGER': 0.1712, 'CONTRADICTS': 0.2444}`)
- **Collision `INV-YQY9PX`:** `CONTRADICTS` (conf `0.51`, `P(act)=0.97`, cos `0.833`, probs `{'COEXISTS': 0.0341, 'EQUIVALENT': 0.0548, 'DRAFT_STRONGER': 0.1725, 'EXISTING_STRONGER': 0.2309, 'CONTRADICTS': 0.5076}`)

### 7. Subset already subsumed (Paseo host release version)
- **Verdict:** **`OVERLAP_VERIFY_DISPOSITION`** (116.3 ms; scored 11 fams, 2 invs)
- **Guidance:** Strong overlap with INV-2MWAYK (P(action)=0.74; tentative split: EXISTING_STRONGER=0.54 / CONTRADICTS=0.09). Compare side-by-side before choosing clarify/strengthen/weaken/replace.
- **Collision `INV-2MWAYK`:** `EXISTING_STRONGER` (conf `0.54`, `P(act)=0.74`, cos `0.798`, probs `{'COEXISTS': 0.2598, 'EQUIVALENT': 0.0315, 'DRAFT_STRONGER': 0.0738, 'EXISTING_STRONGER': 0.5438, 'CONTRADICTS': 0.0911}`)
- **Collision `INV-RW4566`:** `EQUIVALENT` (conf `0.30`, `P(act)=0.77`, cos `0.723`, probs `{'COEXISTS': 0.2297, 'EQUIVALENT': 0.303, 'DRAFT_STRONGER': 0.1465, 'EXISTING_STRONGER': 0.2696, 'CONTRADICTS': 0.0512}`)

### 8. Terse 13-word INV-NVWE26 WITH its real anchored files (previously missed!)
- **Verdict:** **`NOVEL_CLEAN`** (127.4 ms; scored 15 fams, 1 invs)
- **Guidance:** No collisions detected; safe to mint as a new ungrouped invariant (or start a new family).

### 9. Real live contradiction test (INV-Z17EHY tested against store holding INV-DWNKBC!)
- **Verdict:** **`NOVEL_CLEAN`** (113.0 ms; scored 12 fams, 1 invs)
- **Guidance:** No collisions detected; safe to mint as a new ungrouped invariant (or start a new family).
