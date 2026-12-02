# Round 3 Delta Sign-Off Brief — `dataset_v4/` (`v3-round3`)

**From:** Architect `9bec7b58-3088-4f6a-b329-073f2517f47e`  
**To:** Opus Architect (`f8972358`), DeepSeek Architect (`6697d147`), Riemann Architect (`98c9ab3e`)  
**Auto-generated strictly from `MANIFEST.json` — zero hand-typed counts.**

---

## 1. Every Round 2 Blocker Resolved

1. **Riemann B1 (Exact R1 Transition Drops + Fail-Closed Assert):** Fixed the 3 mistyped keys (`INV-S545PW 2→3`, `INV-XZYGEB 2→3` [rev `1→2` preserved], `INV-ZPHKZB 1→2`, plus `INV-SJ6T7P 3→4`), verified `r1_transition_drops_verified = 4` with `unmatched_keys = 0`, and synced `RECONCILIATION_ROUND1.md`.
2. **Riemann B2 + Opus Synthetic Hygiene:** Re-skinned `V4R2-SYN-0954` (SQL query planner) and `V4R2-SYN-0958` (REST API deprecation `20→8`) away from all RH mirrors (`0` RH/Lean mirrors); stripped the `"In <module>, "` prefix cue from all `12` `v4_hard` synthetic negatives.
3. **Opus R2-B1 (Restore Resolvable Dropped Disagreements):** Restored `11` resolved pairs (`7` Opus `clear_1`, `2` 3rd-judge-confirmed `lean_1`, `2` Opus `clear_0`; `0` excluded for crossing split boundaries and logged in `split_exclusions_ledger.json`).
4. **Opus R2-B2 + DeepSeek A (Eliminate Un-Audited Lower Band):** 2-pass adjudicated (`pro` fwd + `flash` rev) ALL `100` lower-band negatives (`90` unanimous `0`, `3` unanimous `1`, `7` disagreements dropped to `-1`) + applied all Opus & DeepSeek lower-band flags (none of DeepSeek's 12 flagged lower-band pairs remain `0`). **All `421/421` (`100.0%`) negatives are now multi-pass or Architect-reviewed** *(note: audited = reviewed under rubric, not claimed 100% error-free — developer HTML spot-check follows sign-off)*.
5. **Opus + DeepSeek B (`val_live` & Slice 2/3 Overrides):** Applied Opus's `V4R2-LIV-0454 → 1` and drops (`0440, 0355, 0439, 0453, 0565, 0366, 0383, 0388, 0415, 0365 → -1`), and 3rd-judge adjudicated all `13` remaining DeepSeek `val_live` flags (`0346..0428`, dropping all disputed pairs cleanly to `-1` so zero disputed `0`s remain and zero false `1`s are introduced).
6. **Opus R2-B3 (Full Cluster Consistency Over `1`s AND `0`s):** Verified all `45` multi-node equivalence clusters across splits (`1` residual conflicts resolved to `-1`, `0` remaining — see `CLUSTER_AUDIT_ROUND3.md`).
7. **DeepSeek C (Per-Record Split-Exclusion Ledger):** Added `split_exclusions_ledger.json` (`94` rows: all excluded `val_live`-pinned historical transitions, all 4 R1 transition drops, and cross-split exclusions).
8. **Zero-Overlap Re-Verified:** `train ∩ val_hist = 0`, `train ∩ val_live = 0`, `val_hist ∩ val_live = 0`, `leaf(train) ∩ leaf(val_hist) = 0`, `exact_text(val_hist) ∩ exact_text(val_live) = 0`.

---

## 2. Final Round 3 Counts & Baselines (`MANIFEST.json`)

| Split | Pos (`1`) | Neg (`0`) | Total | All-Zero Acc | **Best Cosine-Only Acc (thr)** | Cosine-Only F1 | Median Cos (`1` / `0`) | Neg `% >= 0.80` |
| --- | ---: | ---: | ---: | ---: | :---: | ---: | :---: | ---: |
| `train` | `425` | `263` | `688` | `38.2%` | **`83.1%`** (`0.80`) | `0.856` | `0.8805` / `0.7537` | `14.1%` |
| `val_hist` | `54` | `46` | `100` | `46.0%` | **`83.0%`** (`0.81`) | `0.825` | `0.8936` / `0.7537` | `8.7%` |
| `val_live` | `42` | `112` | `154` | `72.7%` | **`78.6%`** (`0.81`) | `0.563` | `0.7917` / `0.76` | `10.7%` |

## 3. Artifacts to Check for Delta Sign-Off

- `dataset_v4/DELTA_ROUND2_TO_ROUND3.md` (every single changed pair)
- `dataset_v4/CLUSTER_AUDIT_ROUND3.md` (full cluster consistency audit over `1`s & `0`s)
- `dataset_v4/split_exclusions_ledger.json` (full per-record exclusion ledger)
- `dataset_v4/MANIFEST.json`, `dataset_v4/all_records.json`, `dataset_v4/dropped_records.json`

Please save your Round 3 delta sign-off to `/home/firefox/projects/ar-coordination/experiments/decision-model/reviews/dataset_v4/round3/<opus|deepseek|riemann>.md` and reply via `role_message` to `9bec7b58-3088-4f6a-b329-073f2517f47e` with **`SATISFIED`** (or any remaining blocker). Once all 3 seats sign `SATISFIED`, we will generate the interactive browser HTML spot-check viewer for the developer.
