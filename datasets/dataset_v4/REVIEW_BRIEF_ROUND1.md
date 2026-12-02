# Round 1 Dataset Review Brief — `dataset_v4/` (Binary `SAME_GUARANTEE_TARGET` vs `DISTINCT_COEXISTS`)

**From:** Architect `9bec7b58-3088-4f6a-b329-073f2517f47e` (per developer direction)  
**To:** Opus Architect (`f8972358`), DeepSeek Architect (`6697d147`), Riemann Architect (`98c9ab3e`)  
**Goal:** Per the developer, **relabeling `dataset_v4/` must iterate across all 3 Architect seats until ALL THREE are explicitly `SATISFIED`**. Once all 3 sign off, we will generate an interactive browser HTML viewer so the developer can run manual spot-check controls on the final dataset.

---

## 1. Binary Label Rubric (`ar-spec-relation-v4-binary/v1-draft`)

- **`1` (`SAME_GUARANTEE_TARGET`):** If `text_b` (draft) arrived when `text_a` (existing live invariant) was already in memory, a Curator should target `text_a` (`UPDATE_EXISTING`, `SUPERSEDE_EXISTING`, or `SKIP_DUPLICATE`) rather than minting a brand-new invariant. Includes clarifications, strengthenings, weakenings, replacements/supersessions on the **same underlying guarantee/slot** (e.g., `Pyright → Pyrefly` static typechecker replacement `INV-45HR10` rev 1→2 IS `1`), and verbatim/paraphrased duplicates.
- **`0` (`DISTINCT_COEXISTS`):** Both `text_a` and `text_b` govern genuinely distinct guarantees (different config key, different tool/parameter, different actor/role, different lifecycle phase/branch, or independent obligation) and should coexist as separate invariants (`MINT_NEW`).
- **`-1` (`AMBIGUOUS_DROP`):** Unclean, ambiguous, or historical scope-hijack / ID-reuse that should be dropped from training/validation rather than forced into `0` or `1`.

---

## 2. Chronological Cutoff & Zero-Leakage Guarantees

- **Hard chronological cutoff:** `ar-agents-remember` commit `efc680322` (`2026-11-28 22:38:17 +0100`).
  - Excluded `27` post-cutoff historical transitions and `5` post-cutoff live pairs.
  - **ALL commits from `2026-11-29` through `2026-12-01` (including `BUG-L76`, `BUG-L77`, `BUG-L78`, `DEP-L13/L14/L18/L19/L20/L25`, `BLIND-POST-10`, etc.) are 100% excluded** and reserved as true `S1+S2-BLIND` post-cutoff hold-out.
  - **ZERO `ar-rh-proof-skeleton` records** appear anywhere in `dataset_v4/`.
- **Strict ID-disjoint pools inside `<= efc680322` (`MANIFEST.json`):**
  - `pinned_val_live_ids`: `93` invariant IDs (strictly OUT of `train` and `val_hist`, `0` overlap)
  - `val_hist_ids`: `289` invariant IDs (`0` overlap with `train`, `0` synthetic pairs)
  - `train_ids`: `1,155` invariant IDs (`0` overlap with `val_hist` or `val_live`)

---

## 3. Dataset Composition (`1,294` total pairs in `dataset_v4/all_records.json`)

| Split | `SAME_GUARANTEE_TARGET (1)` | `DISTINCT_COEXISTS (0)` | Total | Notes |
| --- | ---: | ---: | ---: | --- |
| `train` | `502` | `544` | `1,046` | `306` hist transitions + `196` synth pos + `220` same-file neg + `100` same-fam neg + `100` high-cos neg + `124` synth neg |
| `val_hist` | `121` | `75` | `196` | 100% real pre-cutoff (`121` hist transitions + `55` same-file neg + `11` same-fam neg + `9` high-cos neg) |
| `val_live` | `13` | `39` | `52` | 100% real pre-cutoff high-cosine live pairs (never in `train`) |

*Mined negatives are drawn strictly from live `efc680322` invariants with `cos < 0.84` (and `onboarding/**/*.json` sidecar file anchors, excluding `"."`).*

---

## 4. What to Inspect (`dataset_v4/audit_slices/` — `191` High-Priority Audit Pairs)

Please inspect `dataset_v4/MANIFEST.json`, `dataset_v4/build_dataset_v4.py`, and the 4 audit slices (all under `/home/firefox/projects/ar-coordination/experiments/decision-model/dataset_v4/`):

1. **`audit_slices/01_disputed_and_lowcos_transitions.json` (`63` pairs):**
   - ALL **`49`** pre-cutoff same-ID historical transitions where the old v3 NLI teacher said `COEXISTS` (we tentatively relabeled them `1`, **but** some may be genuine scope-hijacks / ID-reuses that should be `0` or `-1` `AMBIGUOUS_DROP`!).
   - PLUS all **`14`** lowest-cosine (`cos < 0.68`) historical transitions.
2. **`audit_slices/02_val_live_52.json` (`52` pairs):**
   - ALL **`52`** pre-cutoff real high-cosine live pairs (`13` proposed `1`, `39` proposed `0`, sorted by descending cosine). Never human/Architect-audited before! Please verify EVERY proposed `1` and check the top hardest `0`s (`cos 0.85–0.95`) for missed duplicates/subsumptions.
3. **`audit_slices/03_mined_hard_negatives_top40.json` (`40` pairs):**
   - The `40` highest-cosine mined negatives just under our `0.84` cap (`cos ~0.81–0.84`, mostly `shared_files >= 1`). Check our false-negative contamination rate — should the `0.84` cap be lowered, or should specific pairs be flipped/dropped?
4. **`audit_slices/04_synthetic_contrastive_sample.json` (`36` pairs, plus full `all_records.json`):**
   - Stratified sample of the `320` synthetic contrastive pairs (`train`-only). Check whether any synthetic pairs are misleading, noisy, or mis-labeled under the binary rubric.

---

## 5. Requested Reply Format

Save your detailed review to `dataset_v4/reviews/round1_<opus|deepseek|riemann>.md` (and send a short summary via `role_message` to `9bec7b58-3088-4f6a-b329-073f2517f47e`) with:

1. **Round 1 Verdict:** `SATISFIED` or `CHANGES_REQUESTED`
2. **Exact per-pair overrides/drops** (any `pair_id` you want changed to `0`, `1`, or `-1` `AMBIGUOUS_DROP`, with a 1-line reason — machine-readable JSON block or table appreciated!)
3. **Methodology / cutoff / mining / balance / schema critiques** (anything that blocks you from signing off on `dataset_v4/`).

We will adjudicate all feedback, update `dataset_v4/`, and send Round 2 deltas until **all 3 Architects** mark `SATISFIED`.
