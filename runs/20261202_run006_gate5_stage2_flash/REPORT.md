# Gate 5 Stage 2 Blind Hold-Out Evaluation — `20261202_run006_gate5_stage2_flash` (`flash`, `n=3`)

- **Dataset SHA-256:** `d161c9b8b5d56e2510fd7907289ca8dd8584e328deac508aef76d20db95757eb` | **Pre-Reg SHA-256:** `a7737b81895c36d0…`
- **System-1 Checkpoints:** spec `5d84ac73468b023a…` | family `c0fa4af5a4ff54ee…` (`<= efc680322`)
- **Scorer:** `strict_scorer/v2.0` | **Concurrency:** `6` (symmetric across all 3 arms) | **Telemetry:** `telemetry.json` (fail-closed verified)
- **Pre-Registered Verdict (`B2: A2 + S1` vs `A2: Product Baseline`):** **`NOT_SHOWN_OR_GUARDRAIL_UNMET`** (pooled majority `B2 - A2 = -1`, exact McNemar `p = 1.0`, guards: safety=`True`, mints=`True`, fams=`True`)

## 1. Aggregate Pooled Results (`35` Item-Clean Blind Items across `14` Suites, `n=3`)

| Arm | Strict Action+Target (mean & `[r1,r2,r3]`) | Updates (`/15`) | Mints (`/20`) | Existing Fam | Ungrouped Strict | Halluc (`tot3`) | Retired (`tot3`) | Normalized (`tot3`) | Raw Writer-Refused | Wall Sec/Rep (incl. preflight) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `A1_control_raw` | **32.67/35** `[33, 33, 32]` | 13.67/15 | 19.00/20 | 11.00/13 | 8.00/18 | 0 | 0 | 0 | 0 | 1385.4s |
| `A2_product_baseline` | **25.67/35** `[26, 26, 25]` | 10.67/15 | 15.00/20 | 11.00/13 | 5.00/18 | 0 | 0 | 0 | 0 | 932.0s |
| `B2_product_plus_s1` | **25.00/35** `[25, 25, 25]` | 11.00/15 | 14.00/20 | 11.00/13 | 4.33/18 | 0 | 0 | 0 | 0 | 873.9s |

## 2. Pre-Registered Stratified Slices (`B2` vs `A2` Exact Binomial McNemar + Leaf-Clustered 95% CI)

| Slice | N (Clusters) | `A1` Maj | `A2` Maj | `B2` Maj | `B2 - A2` Maj (Wins/Losses) | Exact McNemar `p` | Leaf-Clustered `B2-A2` Mean Diff 95% CI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| POOLED_ALL_BLIND (35) | 35 (14) | 33 | 26 | **25** | **-1** (`+0/-1`) | `1.0` | `-0.0190` `[-0.0741, 0.0267]` |
| AR-BLIND_ALL (24) | 24 (6) | 22 | 15 | **14** | **-1** (`+0/-1`) | `1.0` | `-0.0278` `[-0.1053, 0.0392]` |
| AR-BLIND_UNSEEN_TARGET_ONLY (23) | 23 (6) | 21 | 15 | **14** | **-1** (`+0/-1`) | `1.0` | `-0.0290` `[-0.1053, 0.0392]` |
| AR-BLIND_UPDATES_ALL (9) | 9 (3) | 8 | 5 | **5** | **+0** (`+0/-0`) | `1.0` | `+0.0370` `[0.0, 0.0833]` |
| AR-BLIND_UPDATES_NON_NEAR_COPY (cos<0.94) | 5 (3) | 4 | 3 | **3** | **+0** (`+0/-0`) | `1.0` | `+0.0667` `[0.0, 0.1111]` |
| AR-BLIND_MINTS (15) | 15 (5) | 14 | 10 | **9** | **-1** (`+0/-1`) | `1.0` | `-0.0667` `[-0.125, 0.0]` |
| RH-BLIND-POST-R18 (4) | 4 (4) | 4 | 4 | **4** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
| RH-ZERO-SHOT-PRE-R18_ALL (7) | 7 (4) | 7 | 7 | **7** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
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
