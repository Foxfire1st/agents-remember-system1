# Round 2 — DeepSeek Architect review of `dataset_v4/` (`v2-round2`)

**Reviewer:** DeepSeek Architect `6697d147`  
**Date:** 2026-12-01  
**Scope:** read-only. I inspected `REVIEW_BRIEF_ROUND2.md`, `RECONCILIATION_ROUND1.md`, `MANIFEST.json`, `all_records.json`, `dropped_records.json`, and all four `audit_slices_round2/*.json`. I did not rerun the builder or modify any dataset file.

## 1. Verdict

**`CHANGES_REQUESTED`**

The structural R1 leak is fixed, the R1 pair reconciliation is complete, and the 24 new synthetic pairs pass. But Round 2 still has a material label-quality problem in the negative strata:

- **12 of the 30 lower-band “contamination spot-check” pairs are clear `SAME_GUARANTEE_TARGET` (`1`), not `0`.** These are in `train` and `val_hist`, so they are training/validation labels, not just audit noise.
- **14 of the 130 `val_live` negatives are clear `1`.** The expanded `val_live` is 100% “audited” in the manifest, but the audit labels are not correct on those pairs.

The structural claims are true: `overlap_val_hist_val_live = 0`, no leaf or exact-text overlap, and the cutoff is clean. The remaining issue is that “audited” has been treated as “correct.” It is not.

## 2. Blocking finding A — lower-band negative sample is contaminated (12/30)

`03_lower_band_neg_sample30.json` is the random check of the un-audited lower band. Twelve of its 30 proposed `0`s are the same guarantee:

| `pair_id` | Split | Why it is `1` |
|---|---|---|
| `V4R2-LOW-0677` | train | A checks every entity row against the candidate tree; B recomputes an edited row at closeout. Same catalog evidence obligation. |
| `V4R2-LOW-0716` | val_hist | Both govern a read observing the working tree and forwarding the resolved code tree; same read contract. |
| `V4R2-LOW-0644` | train | Both govern the explainer’s path-guarded authoring/publication boundary. |
| `V4R2-LOW-0664` | train | A is the sync-cancel path judgement; B is the cancellation save/rollback obligation; same cancel guarantee. |
| `V4R2-LOW-0684` | train | Same sync-cancel slot as `0664` (different wording). |
| `V4R2-LOW-0688` | train | Both govern the undeclared linked-checkout coordination binding and remedy. |
| `V4R2-LOW-0690` | train | Both govern family governing-row revision/currentness state. |
| `V4R2-LOW-0700` | train | A is the role-start rule; B is the launcher/caller documentation of the same no-sprint master admission. |
| `V4R2-LOW-0705` | train | A is the role-start rule; B is the dashboard launcher of the same no-sprint master admission. |
| `V4R2-LOW-0706` | train | A is the role-start rule; B is the launched-role binding of the same no-sprint master admission. |
| `V4R2-LOW-0713` | train | Both govern a declared wait/armed check shown as waiting; same wait-state guarantee. |
| `V4R2-LOW-0731` | val_hist | Both govern the Pyrefly file-list/hook behavior; same transition guarantee. |

```json
{"label": 1, "pair_ids": ["V4R2-LOW-0677","V4R2-LOW-0716","V4R2-LOW-0644","V4R2-LOW-0664","V4R2-LOW-0684","V4R2-LOW-0688","V4R2-LOW-0690","V4R2-LOW-0700","V4R2-LOW-0705","V4R2-LOW-0706","V4R2-LOW-0713","V4R2-LOW-0731"]}
```

This is **12/30 = 40%** clear contamination in a sample that is supposed to validate the 100 unaudited lower-band negatives. The lower band is not safe to keep as `0`. Either adjudicate every lower-band negative or drop the 12 above (and audit the remaining 88 before relying on the stratum). A 40% error rate in the sample means the un-audited remainder cannot be assumed clean.

## 3. Blocking finding B — `val_live` negatives still contain 14 clear `1`s

The expanded `val_live` is structurally clean (169 records, 39 `1` / 130 `0`, no ID or exact-text overlap with `val_hist`), and all 39 proposed positives are sound. But the following 14 negatives are the same guarantee/slot, not distinct coexisting rules:

| `pair_id` | Why it is `1` |
|---|---|
| `V4R2-LIV-0346` | A is the `evidence_lifecycle --write` canonical catalog rewrite; B is the loader/canonical-form refusal of the same catalogs. |
| `V4R2-LIV-0354` | Both define the bundled language catalog declaration/lock guarantee. |
| `V4R2-LIV-0355` | Both define the sprint Order preview ordering/wave guarantee. |
| `V4R2-LIV-0369` | Both define `worktree_sync` retry/sync-source behavior. |
| `V4R2-LIV-0372` | A is invariant-row reanchoring; B is the governing-row rule for the same changed invariant. |
| `V4R2-LIV-0373` | A is dashboard ensure’s daemon replacement; B is the help text documenting the same Python-digest restart cause. |
| `V4R2-LIV-0382` | Both govern terminal archive retry versus legacy `teardown_providers` preservation. |
| `V4R2-LIV-0399` | Both govern selection behavior during a load/readiness wait. |
| `V4R2-LIV-0403` | A is the `compact_tool_schema` helper; B is `list_tools` applying the same compaction. |
| `V4R2-LIV-0407` | A is direct task-document enumeration; B is the sprint census over the same direct documents. |
| `V4R2-LIV-0411` | A is resume/closed-session receipt behavior; B is receipt-address reuse; same request-receipt slot. |
| `V4R2-LIV-0412` | Both govern the language catalog/highlight-query pinning contract. |
| `V4R2-LIV-0424` | Both govern selection during a load ready wait and post-load ping fallback. |
| `V4R2-LIV-0428` | A is declared family effects; B is the governing-row effect for the same family. |

```json
{"label": 1, "pair_ids": ["V4R2-LIV-0346","V4R2-LIV-0354","V4R2-LIV-0355","V4R2-LIV-0369","V4R2-LIV-0372","V4R2-LIV-0373","V4R2-LIV-0382","V4R2-LIV-0399","V4R2-LIV-0403","V4R2-LIV-0407","V4R2-LIV-0411","V4R2-LIV-0412","V4R2-LIV-0424","V4R2-LIV-0428"]}
```

I did not find a false positive among the 39 proposed `1`s. The problem is one-sided: the expanded negative pool is still being over-labeled `0` where the pair shares a slot but differs in mechanism or wording.

## 4. Blocking finding C — the 90 historical leak drops lack a per-record ledger

`MANIFEST.round1_hygiene.val_live_leak_transitions_dropped = 90`, and the structural fix is real: the final records have zero `train`/`val_hist`/`val_live` ID overlaps and zero exact-text overlaps. But `dropped_records.json` contains only **39** records, none of the R1 43 leak IDs. The 90 excluded historical transitions are not individually traceable.

That is acceptable as a split decision, but not as an audit trail: the developer’s HTML controls cannot inspect which 90 were removed, and I cannot verify that the 90 are exactly the intended set. Add a `round1_split_exclusions.json` (or extend `dropped_records.json`) with the 90 `(pair_id/key, inv_id, history_file, reason)` rows, even if they are not label `-1`.

## 5. What passes

### 5.1 Structural split / cutoff

- `train ∩ val_hist = 0`, `train ∩ val_live = 0`, `val_hist ∩ val_live = 0`.
- `leaf(train) ∩ leaf(val_hist) = 0` — I checked `(inv_a, history_file)`.
- `exact_text(val_hist) ∩ exact_text(val_live) = 0` — including both `text_a` and `text_b`.
- No duplicate exact rows within any split.
- Cutoff is clean: all `val_live` IDs are live at `efc680322`; no post-cutoff transitions/live pairs; zero RH records.

### 5.2 R1 reconciliation

`RECONCILIATION_ROUND1.md` answers all 34 R1 pair overrides, including the four slice-1 drops (`V4-TRN-0394`, `V4-TRN-0425`, `V4-TRN-0334`, `V4-TRN-0338`) and all 30 slice-2/3 pairs. I verified the R1 `val_live`/`val_hist` overrides are reflected in the new records (e.g. `V4-LIV-0430 → V4R2-LIV-0344`, `0431 → 0364`, `0435 → 0387`, `0436 → 0342`, `0453 → 0371`, `0465 → 0362`, `0466 → 0615`, `0477 → 0619`; the dropped ones are absent). No R1 override is unanswered.

The R1 49 reclassified transitions are also accepted; the four slice-1 drops above are majority decisions and do not disturb the rest.

### 5.3 New audit slices

- `02_new_2pass_adjudicated_audit.json`: the 21 proposed positives are sound under the binary rubric; I did not find a false positive. The 30 negatives were not individually overridden here, but they inherit the same risk as the lower band.
- `04_new_v4_hard_synthetic24.json`: all 24 pass. The long-tail-addition, qualifier-weakening, and staged-numeric pairs are correctly `1`; the same-file validator pairs are correctly `0`; the synthetic construction is domain-agnostic.
- `01_expanded_val_live.json`: all 39 positives pass; the 14 negatives above are the exceptions.

### 5.4 Baselines / class balance

The manifest correctly publishes all-zero and cosine-only baselines. `val_live` is deliberately hard and negative-heavy (all-zero 76.9%, best cosine-only 78.1%, cosine F1 0.507). That is not a blocker, but the final viewer should lead with balanced accuracy/F1 for `val_live`, not raw accuracy; 76.9% is available by always answering `0`.

## 6. Expected counts after the requested flips

If the 12 lower-band pairs and the 14 `val_live` pairs above are flipped to `1`:

| Split | `1` | `0` | Total |
|---|---:|---:|---:|
| `train` | 430 | 272 | 702 |
| `val_hist` | 54 | 48 | 102 |
| `val_live` | 53 | 116 | 169 |
| **Total** | **537** | **436** | **973** |

The builder should regenerate this, not hand-edit it. If any of the 12 lower-band pairs is judged `-1` instead, the total drops accordingly.

## 7. Sign-off conditions

I will mark Round 3 `SATISFIED` when:

1. The 12 lower-band pairs are `1` or `-1` (not `0`), and the remaining lower-band negatives have a real audit or a documented sampled estimate that does not rely on the contaminated 30.
2. The 14 `val_live` pairs are `1` or `-1` (not `0`); the 39 positives remain accepted.
3. The 90 historical leak drops have a per-record ledger.
4. The manifest and brief still show zero pool/record/leaf/exact-text overlap after the rebuild, and the class counts are machine-generated.
5. `REVIEW_BRIEF_ROUND3` carries the same all-zero/cosine baselines and does not describe “100% audited” as “100% correct.”

The remaining problems are label adjudication and audit traceability, not the cutoff or the split topology. The structural work in Round 2 is sound.
