# Gate 5 Stage 2 Per-Item Zero-Truncation Blind Eval — `20261202_run007_gate5_stage2_peritem_flash_lite` (`flash_lite`, `n=3`)

- **Classification:** `HARNESS_REPAIR_RERUN` (repairs `run005`/`run006` 386 KB multi-item prompt truncation; weights & thresholds unchanged, frozen prior to `run005`; `max_prompt_chars = {'A1_control_raw': 5083, 'A2_product_baseline': 23065, 'B2_product_plus_s1': 24975}`)
- **Dataset SHA-256:** `d161c9b8b5d56e2510fd7907289ca8dd8584e328deac508aef76d20db95757eb` | **Pre-Reg SHA-256:** `a7737b81895c36d0…`
- **System-1 Checkpoints:** spec `5d84ac73468b023a…` | family `c0fa4af5a4ff54ee…` (`<= efc680322`)
- **Scorer:** `strict_scorer/v2.0` | **Concurrency:** `4` (symmetric across all 3 arms) | **Telemetry:** `telemetry.json` (fail-closed verified)
- **Pre-Registered Verdict (`B2: A2 + S1` vs `A2: Product Baseline`):** **`NOT_SHOWN_OR_GUARDRAIL_UNMET`** (pooled majority `B2 - A2 = +4`, exact McNemar `p = 0.289062`, wall vs `A2`: `-0.5%`, guards: safety=`True`, mints=`False`, fams=`True`)

## 1. Aggregate Pooled Results (`35` Item-Clean Blind Items across `14` Suites, `n=3`)

| Arm | Strict Action+Target (mean & `[r1,r2,r3]`) | Updates (`/15`) | Mints (`/20`) | Existing Fam | Ungrouped Strict | Missing (`tot3`) | Halluc (`tot3`) | Retired (`tot3`) | Normalized (`tot3`) | Wall Sec/Rep (incl. preflight) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `A1_control_raw` | **26.33/35** `[27, 26, 26]` | 9.33/15 | 17.00/20 | 11.33/13 | 5.00/18 | 0 | 0 | 0 | 2 | 493.8s |
| `A2_product_baseline` | **25.67/35** `[26, 23, 28]` | 9.67/15 | 16.00/20 | 12.67/13 | 9.00/18 | 0 | 0 | 0 | 0 | 492.3s |
| `B2_product_plus_s1` | **27.00/35** `[26, 26, 29]` | 13.00/15 | 14.00/20 | 13.00/13 | 5.67/18 | 0 | 0 | 0 | 0 | 494.7s |

## 2. Pre-Registered Stratified Slices (`B2` vs `A2` Exact Binomial McNemar + Leaf-Clustered 95% CI)

| Slice | N (Clusters) | `A1` Maj | `A2` Maj | `B2` Maj | `B2 - A2` Maj (Wins/Losses) | Exact McNemar `p` | Leaf-Clustered `B2-A2` Mean Diff 95% CI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| POOLED_ALL_BLIND (35) | 35 (14) | 26 | 24 | **28** | **+4** (`+6/-2`) | `0.289062` | `+0.0381` `[-0.037, 0.1733]` |
| AR-BLIND_ALL (24) | 24 (6) | 19 | 18 | **18** | **+0** (`+2/-2`) | `1.0` | `-0.0417` `[-0.1, 0.0175]` |
| AR-BLIND_UNSEEN_TARGET_ONLY (23) | 23 (6) | 18 | 17 | **17** | **+0** (`+2/-2`) | `1.0` | `-0.0435` `[-0.1, 0.0196]` |
| AR-BLIND_UPDATES_ALL (9) | 9 (3) | 6 | 7 | **8** | **+1** (`+1/-0`) | `1.0` | `+0.0741` `[0.0, 0.0833]` |
| AR-BLIND_UPDATES_NON_NEAR_COPY (cos<0.94) | 5 (3) | 4 | 3 | **4** | **+1** (`+1/-0`) | `1.0` | `+0.0667` `[0.0, 0.1111]` |
| AR-BLIND_MINTS (15) | 15 (5) | 13 | 11 | **10** | **-1** (`+1/-2`) | `1.0` | `-0.1111` `[-0.2222, -0.0333]` |
| RH-BLIND-POST-R18 (4) | 4 (4) | 3 | 2 | **3** | **+1** (`+1/-0`) | `1.0` | `+0.0833` `[-0.1667, 0.3333]` |
| RH-ZERO-SHOT-PRE-R18_ALL (7) | 7 (4) | 4 | 4 | **7** | **+3** (`+3/-0`) | `0.25` | `+0.2857` `[0.0513, 0.6667]` |
| RH-ZERO-SHOT-PRE-R18_DEDUP_INV (4) | 4 (1) | 4 | 4 | **4** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |

## 3. Retrieval Recall Diagnostics (Zero-LLM Preflight Layer)

```json
{
  "updates_total": 15,
  "a2_impact_or_fts_target_recall": 15,
  "s1_top6_target_recall": 14,
  "s1_top1_target_hit": 14,
  "s1_top1_target_p_ge_050": 14,
  "mints_total": 20,
  "s1_mint_top1_p_ge_070_fp": 1,
  "s1_mint_top1_p_ge_050_fp": 2
}
```
