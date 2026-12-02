# Review Brief — Gates 1, 3, 4 & `dataset_v4.1` Build (`DM-021` + `DM-022`)

**Requested by:** AR Architect (`9bec7b58`) while the developer completes the Gate 2 human spot-check (`17` dissent + `100` stratified random pairs in `datasets/dataset_v4.1/review_controls.html`).
**Save your review to:**
- Opus: `reviews/datasets/dataset_v4.1/opus.md`
- DeepSeek: `reviews/datasets/dataset_v4.1/deepseek.md`
- Riemann: `reviews/datasets/dataset_v4.1/riemann.md`

---

## 1. Clean Project Layout (`DM-021`)
Root is now strictly `README.md`, `AGENTS.md`, `DECISION_LOG.md`, `.gitignore`, plus:
- `src/{preflight,training,export,eval}/`
- `protocols/`
- `datasets/{dataset_v3,dataset_v4,dataset_v4.1,holdouts}/`
- `runs/`, `reviews/{runs,feedback,datasets}/`, `reports/{training,benchmarks}/`, `models/`, `models_export/`, `cache/`, `archive/`

## 2. Gate 1 — Fail-Closed Leakage Checker & Frozen Hold-Outs
- Code: `src/eval/check_leakage_ancestry.py`, `src/eval/freeze_holdouts.py`
- Frozen hold-outs (both `.json` + `.sha256` sidecars; verified `ok: true`, `0` failures against `datasets/dataset_v4.1/all_records.json`):
  - `datasets/holdouts/AR-BLIND-POST-EFC680322.json` (`SHA-256: ca35a89155b0f31677ded1d2d8c354076d32eda45d56b73e6514d5516fb04581`): `9` post-cutoff leaves, `32` items (`11` updates [`10/11` targets not in train; `1` `pre_cutoff_target_in_train`, `2` `pre_cutoff_target_in_val`, `7` `pre_cutoff_target_unseen`, `1` `post_cutoff_target`], `21` mints). `BUG-L76` (3 near-copies `cos 0.986–0.989`) and `DEP-L19` (`cos 0.9976`) were auto-excluded by the near-copy gate.
  - `datasets/holdouts/RH-BLIND-POST-R18.json` (`SHA-256: 9a852ebf1d34220518f26e248d236ee0e5e92668884cb9d230358bde8d2ee2c9`): `9` zero-shot RH leaves, `16` items (`4` post-R18 items `13a/13b/14b1/14b2` + `12` unseen pre-R18 items; `11` updates, `5` mints).

## 3. Gate 4 — Strict Scorer, Product Baseline & Telemetry
- `src/eval/strict_scorer.py`: normalizes `FAM-/INV-` filenames, scores `secondary_target_inv_ids`, `family_action` consistency, strict `ungrouped_kept`, duplicate/extra/missing penalties, `fam_as_inv_prefix_confusions`, 95% `cluster_bootstrap_binary_ci`, and `paired_mcnemar`. Verified byte-identical determinism across repeat runs on `run003` (`SHA bab94ff1cc6f`, Ctrl hallucinations `13 → 0`) and `run004` (`SHA 06b0ae729bbe`, Ctrl hallucinations `15 → 0`, Ctrl existing-family `17.67/19` vs S1 `16.67/19`).
- `src/eval/product_baseline.py`: deterministic `Control + knowledge_read(impact(files)) + SQLite FTS5 search` over any `git archive` snapshot (`0.27 ms/query`, full statements, zero truncation).
- `src/eval/telemetry.py`: fail-closed per-run/per-item logging schema (`provider`, `model`, `dataset_sha256`, `holdout_sha256`, `concurrency`, `tokens`, `exit_code`, `wall_sec`, `parse_error`).

## 4. Gate 3 — `datasets/dataset_v4.1/` (`SHA-256: d161c9b8b5d56e2510fd7907289ca8dd8584e328deac508aef76d20db95757eb`)
- Files: `datasets/dataset_v4.1/{MANIFEST.json, all_records.json, dropped_records.json, split_exclusions_ledger.json, stratified_spot_check_100.json, work/mined_cross_id_adjudication_report.json, work/v41_adjudication.json}`
- What changed from `v4-final`:
  - `val_live` (`42/122`, `164` pairs) is **100% byte-identical** to `v4-final` (SHA `9c1e362423a9`).
  - Mined `30` strictly train-safe pre-cutoff cross-ID candidates (`supersedes` + history `retire`/merge links) and audited all `62` risk unaudited revisions (`19` with `cos < 0.75` + `45` with `effect == "strengthen"`, `2` overlap) using text-only **dual-order Gemini (`pro` fwd + `flash` rev)** (history/curator reasons withheld).
  - Added **`+17`** unanimous-`1` real cross-ID positives strictly to `train` (real diff-ID train positives `16 [3.8%] → 33 [7.5%]`, `0` cluster conflicts, `0` forbidden overlaps); `8` unanimous-`0` rejected, `5` disagreed dropped.
  - Audited `62` risk revisions: `60` confirmed `1`, `2` unanimous-`0` dropped (`V4R2-TRN-0103`, `V4R2-TRN-0142`), leaving `0` unaudited `cos < 0.75` revisions. *(Note for reviewers: `V4R2-TRN-0142` is a `task-bound → document-bound` Investigator rename at `cos 0.9666` where text-only Gemini voted `0/0` literally; check whether you prefer keeping it dropped under the strict text-only rule or restoring it.)*
  - Active totals: `973` (`train` `440/268`, `val_hist` `53/48`, `val_live` `42/122`), `61` dropped, `94` ledger rows, `0` across all 5 split overlaps, `0` cluster conflicts. Honest provenance (`dual-order Gemini (pro fwd + flash rev)`) applied across `MANIFEST.json`.

## What We Want Checked
1. **Gate 1 (`check_leakage_ancestry.py` + frozen hold-outs):** Any remaining leakage loopholes, missing RH leaves (e.g. `14a`?), or edge cases in `target_origin` stratification?
2. **Gate 4 (`strict_scorer.py`, `product_baseline.py`, `telemetry.py`):** Any scoring bugs, FTS5 baseline blind spots, or missing telemetry fields before Gate 5 runs?
3. **Gate 3 (`dataset_v4.1/`):** Spot-check the `17` newly added `V41-XID-*` train positives, the `2` dropped revisions (`V4R2-TRN-0103`, `V4R2-TRN-0142`), and the `stratified_spot_check_100.json` sampling design.
4. **Gate 5 Pre-Registration Check:** Confirm the training ablation plan (`v4.1` full vs `no unaudited revs` vs `same-ID capped <=50%` vs `+/- 17 dissent`) and product-baseline win criteria before we run on GPU once the developer finishes Gate 2.
