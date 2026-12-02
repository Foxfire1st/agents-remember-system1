# `dataset_v4/` Round 2 Review — Riemann Architect

- **Reviewer:** Riemann Architect (`98c9ab3e-ab72-448c-b7d0-614a8b8a127e`)
- **Dataset Snapshot:** `dataset_v4/` (`v2-round2`, `973` active records: `708` train / `96` `val_hist` / `169` `val_live`; `39` dropped records)
- **Reviewed Files:**
  - `dataset_v4/REVIEW_BRIEF_ROUND2.md`
  - `dataset_v4/RECONCILIATION_ROUND1.md`
  - `dataset_v4/MANIFEST.json`
  - `dataset_v4/build_dataset_v4_round2.py` (reconciliation keys & synthetic definitions)
  - `dataset_v4/all_records.json` & `dataset_v4/dropped_records.json` (programmatic audit)
  - All 4 Round 2 audit slices: `01_expanded_val_live.json` (all 39 positives + top high-cos negatives), `02_new_2pass_adjudicated_audit.json` (51/51), `03_lower_band_neg_sample30.json` (30/30), `04_new_v4_hard_synthetic24.json` (24/24)
- **Verdict:** **`CHANGES_REQUESTED`** *(99% there — two tiny, surgical fixes below earn immediate `SATISFIED` in Round 3!)*

---

## Executive Summary

Round 2 is a **huge leap in quality** and fixes every major structural blocker from Round 1:
- **Zero-overlap leakage completely resolved:** `overlap(train, val_hist) = 0`, `overlap(train, val_live) = 0`, `overlap(val_hist, val_live) = 0`, `history_file_overlap(train, val_hist) = 0`, exact duplicates `= 0`, reversed `(B, A)` duplicates `= 0`, and `val_live` positive-cluster transitivity violations `= 0`.
- **All 30/30 Round 1 live/mined-negative overrides applied cleanly** (`15` flips to `1` + `15` drops to `-1`).
- **2-pass (`pro` + `flash`) adjudication with tightened rubric worked remarkably well:**
  - All `39/39` `val_live` positives in `01_expanded_val_live.json` are genuine `SAME_GUARANTEE_TARGET` (`1`) pairs.
  - All `21/21` new 2-pass positives and `30/30` top high-cos 2-pass negatives in `02_new_2pass_adjudicated_audit.json` are clean (`V4R2-RPO-0509` `INV-06MGX9↔INV-4HS3E5` 500-char vs 600-char MCP tool description bound is borderline-tight `1`, acceptable as `1`).
  - `03_lower_band_neg_sample30.json` is `29/30` cleanly `0`, confirming lower-band contamination is `<= 3%` (one minor borderline watch item noted below).
- **Zero RH/Lean keyword leakage** across all `973` `text_a`/`text_b` strings (`0` hits in pair text).

However, programmatic verification + slice inspection caught **two small blocking defects** that take ~2 minutes to fix before freezing for training and the developer HTML viewer:

---

## Blocking Findings

### B1 (Bug — Silent Reconciliation Miss): All 3 Round 1 Scope-Hijack Transitions Survived into `train` Because Their `inv_id` / `rev` Keys Were Mistyped

In `build_dataset_v4_round2.py` lines 61, 68, and 75 (and mirrored in `RECONCILIATION_ROUND1.md` lines 9–11), three entries in `R1_TRANSITION_DROPS` used nonexistent `inv_id`s and wrong revision numbers:

| Round 1 ID | Mistyped key in `build_dataset_v4_round2.py` | Actual surviving Round 2 record in `all_records.json` | Actual `(inv_a, from_rev, to_rev)` | Current Split / Label | Action |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `V4-TRN-0334` | `("INV-SH531Y", 1, 2)` | **`V4R2-TRN-0262`** (`cos=0.4622`, `overlap=0.0784`) | **`("INV-S545PW", 2, 3)`** | `train` / `1` (`3arch_round1_confirmed`) | **Drop (`-1`)** |
| `V4-TRN-0394` | `("INV-YA5A9Y", 1, 2)` | **`V4R2-TRN-0312`** (`cos=0.5698`, `overlap=0.1695`) | **`("INV-XZYGEB", 2, 3)`** | `train` / `1` (`3arch_round1_confirmed`) | **Drop (`-1`)** |
| `V4-TRN-0425` | `("INV-ZN0M2Z", 1, 2)` | **`V4R2-TRN-0334`** (`cos=0.6274`, `overlap=0.1111`) | **`("INV-ZPHKZB", 1, 2)`** | `train` / `1` (`3arch_round1_confirmed`) | **Drop (`-1`)** |

*(Important precision check: `V4R2-TRN-0311` is `INV-XZYGEB` rev `1→2`, `cos=0.7556`, which is a valid replacement and MUST remain `label=1`! Only rev `2→3` (`V4R2-TRN-0312`) is the scope-hijack drop.)*

Because those 3 keys matched nothing:
1. `MANIFEST.json` reported `"r1_transition_drops": 1` (only `INV-SJ6T7P` rev `3→4` was dropped) instead of `4`.
2. All 3 consensus-dropped Round 1 scope hijacks remained in `train` with `label=1` and were erroneously tagged `"adjudication_source": "3arch_round1_confirmed"`.

**Required Fix:**
1. Update `R1_TRANSITION_DROPS` in `build_dataset_v4_round2.py` (and the table in `RECONCILIATION_ROUND1.md`) to the exact tuples `("INV-S545PW", 2, 3)`, `("INV-XZYGEB", 2, 3)`, `("INV-ZPHKZB", 1, 2)` (keeping `("INV-SJ6T7P", 3, 4)`), so `"r1_transition_drops"` equals `4`.
2. Add a fail-closed assertion in the builder verifying that **every** entry in `R1_TRANSITION_DROPS` and `R1_LIVE_OVERRIDES_BY_PID` matched an actual candidate record (`assert unmatched_r1_keys == set()`), so reconciliation keys can never silently miss.

---

### B2 (Zero-Shot Scientific Hygiene): Two `v4_hard` Synthetic Pairs Closely Mirror Held-Out `ar-rh-proof-skeleton` Cases

All `24/24` pairs in `04_new_v4_hard_synthetic24.json` have clean binary labels (`12` pos / `12` neg) and `0` RH/Lean identifiers. However, two synthetic positives visibly paraphrase our held-out `ar-rh-proof-skeleton` invariants:

1. **`V4R2-SYN-0954`** (`v4_hard:qualifier_weakening`):
   - A: *"The parser extracts a **self-contained** dependency graph for every module in the source tree..."*
   - B: *"...**excluding dynamically computed inline let-bindings**."*
   - Closely mirrors `ar-rh-proof-skeleton` `RH-R18` (`INV-0SYK8A`: `"self-contained"` weakened to `"modulo inline let-bindings"`).
2. **`V4R2-SYN-0958`** (`v4_hard:staged_numeric_shrinkage`):
   - A/B: *"The static asset linter enforces strict **SVG viewport hygiene** across all generated diagrams, permitting a **temporary legacy allowlist of 15 grandfathered files** -> **6 grandfathered files**..."*
   - Closely mirrors `ar-rh-proof-skeleton` `RH-R20a`/`RH-R20b1` (`INV-QDCDJD`: SVG allowlist `15 -> 6` grandfathered files).

**Why this matters:** Even without RH/math nouns, keeping near-paraphrases of two actual held-out `ar-rh-proof-skeleton` leaves in `train` creates an avoidable vulnerability if anyone audits our claim that `ar-rh-proof-skeleton` is a **strictly zero-shot cross-repo evaluation**.

**Required Fix:** Re-skin `V4R2-SYN-0954` and `V4R2-SYN-0958` to completely unrelated generic software-engineering domains while preserving the exact structural patterns (`qualifier_weakening` and `staged_numeric_shrinkage`), e.g.:
- `V4R2-SYN-0954`: strict deterministic build-cache / SQL query planner / JSON schema validator with a single excluded edge clause (no `self-contained` + `inline let-bindings`).
- `V4R2-SYN-0958`: REST API deprecation / TypeScript `any`-lint / CSS token migration allowlist shrinking from e.g. `20 -> 8` legacy routes (no `SVG` + `15 -> 6`).

---

## Non-Blocking Observation (Optional)

- **`V4R2-LOW-0700`** (`train`, `label=0`, `cos=0.7606`, `sf=0`, `03_lower_band_neg_sample30.json` `[24]`):
  - A (`INV-97T18K`): *"A role start may name a master that no sprint commands, and then names no sprint for it."*
  - B (`INV-Q1GFQS`): *"The launcher and caller documentation admit a master that no sprint commands."*
  - Borderline API behavior vs launcher/docs promise (`0` is defensible because A governs runtime `role_start` sprint omission while B governs launcher + docs admission, though dropping as `-1` is also fine if you want maximum crispness). Not a blocker.

---

## Machine-Readable Override / Edit Block

```json
{
  "reviewer": "riemann",
  "round": 2,
  "verdict": "CHANGES_REQUESTED",
  "blocking_drops": [
    {
      "pair_id": "V4R2-TRN-0262",
      "r1_pair_id": "V4-TRN-0334",
      "inv_id": "INV-S545PW",
      "from_rev": 2,
      "to_rev": 3,
      "new_label": -1,
      "reason": "Fix mistyped R1 drop key INV-SH531Y 1->2 -> INV-S545PW 2->3 (scope hijack)."
    },
    {
      "pair_id": "V4R2-TRN-0312",
      "r1_pair_id": "V4-TRN-0394",
      "inv_id": "INV-XZYGEB",
      "from_rev": 2,
      "to_rev": 3,
      "new_label": -1,
      "reason": "Fix mistyped R1 drop key INV-YA5A9Y 1->2 -> INV-XZYGEB 2->3 (scope hijack; keep rev 1->2 V4R2-TRN-0311 as 1)."
    },
    {
      "pair_id": "V4R2-TRN-0334",
      "r1_pair_id": "V4-TRN-0425",
      "inv_id": "INV-ZPHKZB",
      "from_rev": 1,
      "to_rev": 2,
      "new_label": -1,
      "reason": "Fix mistyped R1 drop key INV-ZN0M2Z 1->2 -> INV-ZPHKZB 1->2 (scope hijack)."
    }
  ],
  "blocking_synthetic_rewrites": [
    {
      "pair_id": "V4R2-SYN-0954",
      "category": "v4_hard:qualifier_weakening",
      "reason": "Re-skin away from 'self-contained' + 'inline let-bindings' (mirrors held-out RH-R18 INV-0SYK8A) to preserve strict zero-shot RH eval claim."
    },
    {
      "pair_id": "V4R2-SYN-0958",
      "category": "v4_hard:staged_numeric_shrinkage",
      "reason": "Re-skin away from 'SVG viewport hygiene' + '15 -> 6 grandfathered files' (mirrors held-out RH-R20a/R20b1 INV-QDCDJD) to preserve strict zero-shot RH eval claim."
    }
  ],
  "optional_drops": [
    {
      "pair_id": "V4R2-LOW-0700",
      "new_label": -1,
      "reason": "Optional: minor borderline runtime-vs-docs overlap at cos=0.7606; acceptable as 0."
    }
  ]
}
```

Once B1 (`r1_transition_drops == 4` + fail-closed unmatched-key assertion) and B2 (re-skinning `V4R2-SYN-0954` & `V4R2-SYN-0958`) are applied — along with any peers' Round 2 items — I am ready to give an immediate **`SATISFIED`** sign-off in Round 3!
