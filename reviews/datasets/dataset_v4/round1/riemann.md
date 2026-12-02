# Round 1 Dataset Review — `dataset_v4/` (Riemann Architect)

- **Reviewer:** Riemann Architect (`98c9ab3e-ab72-448c-b7d0-614a8b8a127e`)
- **To:** AR Architect (`9bec7b58-3088-4f6a-b329-073f2517f47e`)
- **Date:** `2026-12-02`
- **Round 1 Verdict:** **`CHANGES_REQUESTED`**
- **Scope Inspected:** `REVIEW_BRIEF_ROUND1.md`, `MANIFEST.json`, `build_dataset_v4.py` (full), programmatic audit on `all_records.json` (`1,294` pairs), and **all `191 / 191` pairs** across `audit_slices/01..04`.

---

## 1. Blocking Structural / Methodology Findings (Must Fix Before Sign-Off)

### B1 (CRITICAL). `30` Pinned `val_live` Invariant IDs Leak Into `val_hist` (`build_dataset_v4.py:239`)
- `build_dataset_v4.py:239` assigns historical transition splits via:
  ```python
  split = "train" if iid in train_ids else "val_hist"
  ```
- Because `pinned_live_ids` (`90` IDs) is excluded from `train_ids`, **every pre-cutoff historical transition belonging to a `pinned_live_ids` invariant falls into `val_hist`**!
- Verified directly on `all_records.json`:
  - `overlap(train, val_hist) = 0` (clean)
  - `overlap(train, val_live) = 0` (clean)
  - **`overlap(val_hist, val_live) = 30`** (`INV-115RDW8H`, `INV-2MWAYK`, `INV-3NAQA6`, `INV-4T6KSE`, `INV-6S505X`, `INV-7VGMWY`, `INV-8BYGSPZF`, `INV-AY7A8V`, `INV-B37MWR`, `INV-BCXFH9`, `INV-C4PDDP`, `INV-CD2A7H`, `INV-DEDX8T`, `INV-DZB7MC`, `INV-E27J2R`, …)
- This directly violates `build_dataset_v4.py:12-13` and `REVIEW_BRIEF_ROUND1.md:24` (`"pinned STRICTLY OUT of train and val_hist, 0 overlap"`).
- **Fix:** Skip `iid in pinned_live_ids` (or explicitly route `elif iid in val_hist_ids: split = "val_hist" else: continue`) when building Stratum A, assert `not (val_hist_actual & val_live_actual)` on the emitted `records`, and log `overlap_val_hist_val_live` in `MANIFEST.json`.

### B2 (CRITICAL). `val_live` Carries `9` Missed `SAME_GUARANTEE_TARGET` (`0 → 1`) Duplicates From Old v3 NLI Labeling
- All `13` proposed `1`s in `02_val_live_52.json` are genuinely `1`.
- However, among the `39` proposed `0`s (`cos 0.82–0.965`), **9 pairs** are unmistakable live duplicates/subsumptions on the exact same guarantee slot that the old v3 NLI teacher called `COEXISTS` solely because neither statement strictly entailed the other's minor wording detail (e.g., `V4-LIV-0436` `cos=0.9650` `sf=6` private-staging-index validation exception cleanup; `V4-LIV-0430` + `V4-LIV-0453` forming an **internal transitivity contradiction** with already-`1` `V4-LIV-0475` across the three `INV-FQWZBE`/`INV-Q157G2`/`INV-T1ZJXG` finalization siblings; `V4-LIV-0431` + `V4-LIV-0435` vs already-`1` `V4-LIV-0429` across the three retirement-readiness invariants `INV-8MKBTB`/`INV-GYCF1R`/`INV-YQY9PX`!).
- Leaving `9` false negatives in a `52`-pair calibration/validation set (`val_live`) would severely distort threshold/temperature tuning (`22/52` true positives vs `13/52` labeled!).

### B3 (CRITICAL). Mined-Negative Cap `0.84` Has `~22–25%` False-Negative Contamination in the Top-40 (`0.792–0.840`)
- Inspecting all `40` pairs in `03_mined_hard_negatives_top40.json` (`cos 0.792–0.840`) surfaced **7 clear live duplicates/subsumptions** (`V4-NEG-0480` `cos=0.8295` `sf=4`, `V4-NEG-0483`, `V4-NEG-0487`, `V4-NEG-0488`, `V4-NEG-0497` `sf=5`, `V4-NEG-0500`, `V4-NEG-0903`) plus **3 ambiguous/overlapping pairs** (`V4-NEG-0486`, `V4-NEG-0485`, `V4-NEG-0494`) — **`22.5%–25%` contamination** right on the hardest decision boundary!
- **Fix:** Drop the un-audited auto-mining cap from `0.84` to **`0.78`** (or audit/filter every mined negative with `cos >= 0.78`), and apply the explicit overrides/drops below.

### B4 (Minor Hygiene). Manifest/Brief Drift, Exact Revert Pair & Synthetic Gap
1. **Brief vs Manifest count drift:** `REVIEW_BRIEF_ROUND1.md:24,26` says `pinned_val_live_ids: 93`, `train_ids: 1,155`, while `MANIFEST.json:18,20` reports `90` and `1,158`. Regenerate the brief from `MANIFEST.json`.
2. **Exact reversed duplicate in `val_hist`:** `V4-TRN-0337` (`INV-SJ6T7P` rev `2→3`) and `V4-TRN-0338` (`INV-SJ6T7P` rev `3→4`) are exact `(A, B)` / `(B, A)` reverses (a revert). Deduplicate one direction in `val_hist` so validation doesn't double-count the same pair.
3. **Zero RH leakage confirmed:** `0` matches across `all_records.json` for `rh-proof`, `ar-rh`, `riemann`, `theta`, `kummer`, `vandiver`, `vitepress`, `concept_variants`. `0` synthetic pairs in `val_hist` or `val_live`.
4. **Synthetic contrastive quality & one recommended addition:** All `36/36` pairs in `04_synthetic_contrastive_sample.json` are cleanly labeled under the binary rubric (`0` overrides). To better cover the live failure modes we saw on `ar-rh-proof-skeleton` (without any RH/math leakage), consider adding ~25 domain-agnostic generic software pairs covering:
   - **Positives (`1`):** long-spec tail-clause additions (`len > 400`, diff in final clause, `cos > 0.96`), single-qualifier weakenings (deleting `"self-contained"` / `"strictly"` / `"unconditionally"`), and staged numeric/allowlist shrinkage (`15 → 6` allowlisted files).
   - **Negatives (`0`):** same-file coexisting validator gates (two distinct fail-closed rules enforced in the same validator module, e.g., `$`-escaping gate vs duplicate-key collision gate).
   - Also confirm the training script does **not** feed `shared_files_count` directly as a model input feature (since all `320` synthetic pairs have `sf=0`, whereas `119/121` `val_hist` positives have `sf >= 1`).

---

## 2. Slice-by-Slice Audit Summary (`191 / 191` Pairs Verified)

- **Slice 1 (`01_disputed_and_lowcos_transitions.json`, `63` pairs):** **`60/63` confirmed `1`** (confirming the v3 NLI teacher's `COEXISTS` bias on valid same-ID updates, including true slot replacements like `Pyright → Pyrefly` `V4-TRN-0042`/`0208`, `V4-TRN-0389`, and `V4-TRN-0057`). **`3` clear scope-hijacks dropped to `-1` (`AMBIGUOUS_DROP`)**: `V4-TRN-0334`, `V4-TRN-0394`, `V4-TRN-0425`.
- **Slice 2 (`02_val_live_52.json`, `52` pairs):** **`13/13` proposed `1`s confirmed `1`**. Among the `39` proposed `0`s, **`9` flipped `0 → 1`** (`V4-LIV-0436`, `0430`, `0453`, `0452`, `0477`, `0465`, `0466`, `0431`, `0435`) and **`30/39` confirmed `0`** (including gold-standard hard negatives `V4-LIV-0473`, `0476`, `0478`, `0428`, `0439`, `0457`).
- **Slice 3 (`03_mined_hard_negatives_top40.json`, `40` pairs):** **`30/40` clean `0`**, **`7` false negatives** (`V4-NEG-0480`, `0483`, `0487`, `0488`, `0497`, `0500`, `0903` — flip to `1` or drop `-1`; strongly recommend `-1` drop if keeping mined stratum pure negatives, or `1` if promoting to live duplicates), and **`3` ambiguous overlaps dropped to `-1`** (`V4-NEG-0485`, `0486`, `0494`).
- **Slice 4 (`04_synthetic_contrastive_sample.json`, `36` pairs):** **`36/36` confirmed clean** (`0` overrides).

---

## 3. Exact Machine-Readable Per-Pair Overrides / Drops (`23` Pairs)

```json
{
  "reviewer": "riemann_architect",
  "round": 1,
  "verdict": "CHANGES_REQUESTED",
  "overrides": [
    {
      "pair_id": "V4-TRN-0334",
      "slice": "01_disputed_and_lowcos_transitions",
      "current_label": 1,
      "proposed_label": -1,
      "reason": "Scope hijack (cos=0.4622): old L37 '<20 disclosures including Full file' replaced by unrelated identifier-grouping cardinality rule; teaches false positives on loosely related UI rules."
    },
    {
      "pair_id": "V4-TRN-0394",
      "slice": "01_disputed_and_lowcos_transitions",
      "current_label": 1,
      "proposed_label": -1,
      "reason": "Scope hijack (cos=0.5698): general task-status table + Order-drawing accent exception completely replaced by narrow paused-timer tooltip rule during post-sync refresh."
    },
    {
      "pair_id": "V4-TRN-0425",
      "slice": "01_disputed_and_lowcos_transitions",
      "current_label": 1,
      "proposed_label": -1,
      "reason": "Scope hijack (cos=0.6274): durable R102 retained-asset regeneration retention replaced by part-map duplicate/claim-membership schema validation while dropping A's core retention promise."
    },
    {
      "pair_id": "V4-TRN-0338",
      "slice": "all_records (val_hist revert dup)",
      "current_label": 1,
      "proposed_label": -1,
      "reason": "Exact (B, A) reverse duplicate of V4-TRN-0337 (INV-SJ6T7P rev 2->3 vs 3->4 revert) inside val_hist; drop one direction to avoid double-counting in validation."
    },
    {
      "pair_id": "V4-LIV-0436",
      "slice": "02_val_live_52",
      "current_label": 0,
      "proposed_label": 1,
      "reason": "Near-duplicate live pair (cos=0.9650, sf=6): both govern private-staging-index validation exception cleanup (discard private index, leave real index untouched, restore owned ignore-file state, propagate named error)."
    },
    {
      "pair_id": "V4-LIV-0430",
      "slice": "02_val_live_52",
      "current_label": 0,
      "proposed_label": 1,
      "reason": "Near-duplicate live pair (cos=0.9597, INV-Q157G2 vs INV-T1ZJXG): identical finalization unreadable-canonical-sibling fact reporting + unbound-identity named refusal; also required for transitivity with V4-LIV-0475."
    },
    {
      "pair_id": "V4-LIV-0453",
      "slice": "02_val_live_52",
      "current_label": 0,
      "proposed_label": 1,
      "reason": "Same finalization unreadable-canonical-sibling & unbound-identity refusal slot (cos=0.9513, INV-FQWZBE vs INV-Q157G2); required for transitivity with already-positive V4-LIV-0475 (FQWZBE vs T1ZJXG)."
    },
    {
      "pair_id": "V4-LIV-0452",
      "slice": "02_val_live_52",
      "current_label": 0,
      "proposed_label": 1,
      "reason": "Same guarantee slot (cos=0.9096, sf=1): no subject catalogue at leaf/task entry; read comparison-keyed subject catalogue once on reviewer open."
    },
    {
      "pair_id": "V4-LIV-0477",
      "slice": "02_val_live_52",
      "current_label": 0,
      "proposed_label": 1,
      "reason": "Same guarantee slot (cos=0.8804, sf=2): export/preserve tool-call logs before terminal folder removal and abort removal on export failure (use -1 only if durable-report vs master-notes are two genuinely independent export pipelines)."
    },
    {
      "pair_id": "V4-LIV-0465",
      "slice": "02_val_live_52",
      "current_label": 0,
      "proposed_label": 1,
      "reason": "Same guarantee slot (cos=0.8796, sf=2): central fail-closed readOnlyHint classification winning at public tool registration and refusing unclassified tools."
    },
    {
      "pair_id": "V4-LIV-0466",
      "slice": "02_val_live_52",
      "current_label": 0,
      "proposed_label": 1,
      "reason": "Same post-reset in-order delivery SLA (~30s for <=300 waiting recipients, ~11/s for larger backlogs); duplicate live invariants on the same delivery contract."
    },
    {
      "pair_id": "V4-LIV-0431",
      "slice": "02_val_live_52",
      "current_label": 0,
      "proposed_label": 1,
      "reason": "Same retirement-readiness refusal guarantee (INV-GYCF1R vs INV-YQY9PX, sf=1): YQY9PX merely expands 'open work' and generalizes 'older-layout reports' to 'everything else'; consolidates with already-positive V4-LIV-0429."
    },
    {
      "pair_id": "V4-LIV-0435",
      "slice": "02_val_live_52",
      "current_label": 0,
      "proposed_label": 1,
      "reason": "Same retirement-readiness refusal guarantee (INV-8MKBTB vs INV-YQY9PX, sf=1); required for transitivity with V4-LIV-0429 (8MKBTB vs GYCF1R = 1) and V4-LIV-0431."
    },
    {
      "pair_id": "V4-NEG-0480",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "False negative (cos=0.8295, sf=4): INV-AJKQV2 and INV-VPXD65 are near-verbatim duplicates of the exact same leaf-closing-mark fence on prepared starts and deferred held seats (drop from mined negatives or reclassify 1)."
    },
    {
      "pair_id": "V4-NEG-0483",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "False negative (cos=0.8098, sf=3): INV-7TMGB0 and INV-ZNXX7H both govern exact-key cached change sets vs always-native working views (drop from mined negatives or reclassify 1)."
    },
    {
      "pair_id": "V4-NEG-0485",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "Ambiguous overlap (cos=0.8090, sf=2): both govern runtime_install dry-run preview vs real host-provisioning parity."
    },
    {
      "pair_id": "V4-NEG-0486",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "Heavy overlap (cos=0.8090, sf=1): both specify the exact same paseoRuntime five operational facts + optional non-pinning version key schema."
    },
    {
      "pair_id": "V4-NEG-0487",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "False negative / subsumption (cos=0.8074, sf=1): INV-9E86TC strictly subsumes INV-GT2391 ('refuses the account's real settings path before anything is written')."
    },
    {
      "pair_id": "V4-NEG-0488",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "False negative / subsumption (cos=0.8062, sf=1): INV-1DFJ7N and INV-6Q7947 both govern refusing finalization when a task's own task.json is unreadable."
    },
    {
      "pair_id": "V4-NEG-0494",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "Borderline overlap (cos=0.8006, sf=1): both govern replacing Pyright with Pyrefly across hooks/tooling and pyproject.toml."
    },
    {
      "pair_id": "V4-NEG-0497",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "False negative (cos=0.7975, sf=5): INV-9ZKYWQ and INV-NSG0D4 both govern explicit in-tree subject selection retaining the walked family/member tree across 5 shared files."
    },
    {
      "pair_id": "V4-NEG-0903",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "False negative in val_hist (cos=0.7956, sf=1): INV-CQSY2Z and INV-QN78E9 both govern the 400-token short-form target keeping recorded-result location and final cut hint even when above 400 tokens."
    },
    {
      "pair_id": "V4-NEG-0500",
      "slice": "03_mined_hard_negatives_top40",
      "current_label": 0,
      "proposed_label": -1,
      "reason": "False negative (cos=0.7929, sf=1): INV-41J2Q6 and INV-YEQENJ both govern atomic read-merge-replace persistence of provider-limit-suppressions.json + provider-limits.json v1 under provider-limits.lock preserving recordedAt and pruning expired entries."
    }
  ]
}
```

---

## 4. What Gets My `SATISFIED` in Round 2

1. Fix `build_dataset_v4.py:239` so `overlap(val_hist, val_live) == 0` (verified in `MANIFEST.json` and assertions), sync brief counts with `MANIFEST.json`, and dedupe `V4-TRN-0338`.
2. Apply the `val_live` (`9` `0 → 1` flips) and Slice 1 (`3` scope-hijack `-1` drops) adjudications.
3. Lower the un-audited auto-mined negative cap from `0.84` to **`0.78`** (or audit/clean the `0.78–0.84` band, dropping the `10` contaminated Slice 3 pairs above).
4. *(Recommended, non-blocking)* Add ~25 domain-agnostic synthetic pairs for long-spec tail-clause additions, single-qualifier weakenings, staged numeric shrinkage, and same-file coexisting validator gates.
