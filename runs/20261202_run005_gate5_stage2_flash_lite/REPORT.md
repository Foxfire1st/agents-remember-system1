# Gate 5 Stage 2 Blind Hold-Out Evaluation — `20261202_run005_gate5_stage2_flash_lite` (`flash_lite`, `n=3`)

- **Dataset SHA-256:** `d161c9b8b5d56e2510fd7907289ca8dd8584e328deac508aef76d20db95757eb` | **Pre-Reg SHA-256:** `a7737b81895c36d0…`
- **System-1 Checkpoints:** spec `5d84ac73468b023a…` | family `c0fa4af5a4ff54ee…` (`<= efc680322`)
- **Scorer:** `strict_scorer/v2.0` | **Concurrency:** `6` (symmetric across all 3 arms) | **Telemetry:** `telemetry.json` (fail-closed verified)
- **Pre-Registered Verdict (`B2: A2 + S1` vs `A2: Product Baseline`):** **`NOT_SHOWN_OR_GUARDRAIL_UNMET`** (pooled majority `B2 - A2 = +1`, exact McNemar `p = 1.0`, guards: safety=`True`, mints=`True`, fams=`True`)

## 1. Aggregate Pooled Results (`35` Item-Clean Blind Items across `14` Suites, `n=3`)

| Arm | Strict Action+Target (mean & `[r1,r2,r3]`) | Updates (`/15`) | Mints (`/20`) | Existing Fam | Ungrouped Strict | Halluc (`tot3`) | Retired (`tot3`) | Normalized (`tot3`) | Raw Writer-Refused | Wall Sec/Rep (incl. preflight) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `A1_control_raw` | **25.00/35** `[23, 25, 27]` | 9.33/15 | 15.67/20 | 8.33/13 | 6.67/18 | 0 | 0 | 7 | 7 | 321.5s |
| `A2_product_baseline` | **26.33/35** `[28, 24, 27]` | 11.00/15 | 15.33/20 | 12.33/13 | 4.33/18 | 1 | 0 | 0 | 0 | 320.6s |
| `B2_product_plus_s1` | **28.00/35** `[30, 27, 27]` | 12.00/15 | 16.00/20 | 12.33/13 | 3.00/18 | 1 | 0 | 0 | 1 | 340.8s |

## 2. Pre-Registered Stratified Slices (`B2` vs `A2` Exact Binomial McNemar + Leaf-Clustered 95% CI)

| Slice | N (Clusters) | `A1` Maj | `A2` Maj | `B2` Maj | `B2 - A2` Maj (Wins/Losses) | Exact McNemar `p` | Leaf-Clustered `B2-A2` Mean Diff 95% CI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| POOLED_ALL_BLIND (35) | 35 (14) | 25 | 28 | **29** | **+1** (`+4/-3`) | `1.0` | `+0.0476` `[-0.1138, 0.2037]` |
| AR-BLIND_ALL (24) | 24 (6) | 16 | 18 | **18** | **+0** (`+3/-3`) | `1.0` | `+0.0139` `[-0.2105, 0.2133]` |
| AR-BLIND_UNSEEN_TARGET_ONLY (23) | 23 (6) | 15 | 17 | **17** | **+0** (`+3/-3`) | `1.0` | `+0.0145` `[-0.2353, 0.2133]` |
| AR-BLIND_UPDATES_ALL (9) | 9 (3) | 5 | 7 | **6** | **-1** (`+0/-1`) | `1.0` | `+0.0000` `[-0.1667, 0.1667]` |
| AR-BLIND_UPDATES_NON_NEAR_COPY (cos<0.94) | 5 (3) | 3 | 4 | **3** | **-1** (`+0/-1`) | `1.0` | `-0.0667` `[-0.6667, 0.1111]` |
| AR-BLIND_MINTS (15) | 15 (5) | 11 | 11 | **12** | **+1** (`+3/-2`) | `1.0` | `+0.0222` `[-0.3611, 0.2963]` |
| RH-BLIND-POST-R18 (4) | 4 (4) | 3 | 3 | **4** | **+1** (`+1/-0`) | `1.0` | `+0.0833` `[0.0, 0.25]` |
| RH-ZERO-SHOT-PRE-R18_ALL (7) | 7 (4) | 6 | 7 | **7** | **+0** (`+0/-0`) | `1.0` | `+0.1429` `[0.0256, 0.3333]` |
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
