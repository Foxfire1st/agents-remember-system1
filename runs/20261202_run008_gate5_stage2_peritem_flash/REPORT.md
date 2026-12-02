# Gate 5 Stage 2 Per-Item Zero-Truncation Blind Eval — `20261202_run008_gate5_stage2_peritem_flash` (`flash`, `n=3`)

- **Classification:** `HARNESS_REPAIR_RERUN` (repairs `run005`/`run006` 386 KB multi-item prompt truncation; weights & thresholds unchanged, frozen prior to `run005`; `max_prompt_chars = {'A1_control_raw': 5058, 'A2_product_baseline': 23040, 'B2_product_plus_s1': 24950}`)
- **Dataset SHA-256:** `d161c9b8b5d56e2510fd7907289ca8dd8584e328deac508aef76d20db95757eb` | **Pre-Reg SHA-256:** `a7737b81895c36d0…`
- **System-1 Checkpoints:** spec `5d84ac73468b023a…` | family `c0fa4af5a4ff54ee…` (`<= efc680322`)
- **Scorer:** `strict_scorer/v2.0` | **Concurrency:** `10` (symmetric across all 3 arms) | **Telemetry:** `telemetry.json` (fail-closed verified)
- **Pre-Registered Verdict (`B2: A2 + S1` vs `A2: Product Baseline`):** **`NOT_SHOWN_OR_GUARDRAIL_UNMET`** (pooled majority `B2 - A2 = +0`, exact McNemar `p = 1.0`, wall vs `A2`: `+3.5%`, guards: safety=`True`, mints=`True`, fams=`True`)

## 1. Aggregate Pooled Results (`35` Item-Clean Blind Items across `14` Suites, `n=3`)

| Arm | Strict Action+Target (mean & `[r1,r2,r3]`) | Updates (`/15`) | Mints (`/20`) | Existing Fam | Ungrouped Strict | Missing (`tot3`) | Halluc (`tot3`) | Retired (`tot3`) | Normalized (`tot3`) | Wall Sec/Rep (incl. preflight) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `A1_control_raw` | **32.33/35** `[33, 32, 32]` | 13.33/15 | 19.00/20 | 12.67/13 | 7.33/18 | 0 | 0 | 0 | 0 | 3459.3s |
| `A2_product_baseline` | **32.00/35** `[32, 32, 32]` | 13.00/15 | 19.00/20 | 12.00/13 | 7.33/18 | 0 | 0 | 0 | 0 | 2472.1s |
| `B2_product_plus_s1` | **32.33/35** `[33, 32, 32]` | 13.33/15 | 19.00/20 | 13.00/13 | 7.67/18 | 0 | 0 | 0 | 0 | 2386.3s |

## 2. Pre-Registered Stratified Slices (`B2` vs `A2` Exact Binomial McNemar + Leaf-Clustered 95% CI)

| Slice | N (Clusters) | `A1` Maj | `A2` Maj | `B2` Maj | `B2 - A2` Maj (Wins/Losses) | Exact McNemar `p` | Leaf-Clustered `B2-A2` Mean Diff 95% CI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| POOLED_ALL_BLIND (35) | 35 (14) | 32 | 32 | **32** | **+0** (`+0/-0`) | `1.0` | `+0.0095` `[0.0, 0.0278]` |
| AR-BLIND_ALL (24) | 24 (6) | 21 | 21 | **21** | **+0** (`+0/-0`) | `1.0` | `+0.0139` `[0.0, 0.0392]` |
| AR-BLIND_UNSEEN_TARGET_ONLY (23) | 23 (6) | 20 | 20 | **20** | **+0** (`+0/-0`) | `1.0` | `+0.0145` `[0.0, 0.0392]` |
| AR-BLIND_UPDATES_ALL (9) | 9 (3) | 7 | 7 | **7** | **+0** (`+0/-0`) | `1.0` | `+0.0370` `[0.0, 0.0833]` |
| AR-BLIND_UPDATES_NON_NEAR_COPY (cos<0.94) | 5 (3) | 3 | 3 | **3** | **+0** (`+0/-0`) | `1.0` | `+0.0667` `[0.0, 0.1111]` |
| AR-BLIND_MINTS (15) | 15 (5) | 14 | 14 | **14** | **+0** (`+0/-0`) | `1.0` | `+0.0000` `[0.0, 0.0]` |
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
