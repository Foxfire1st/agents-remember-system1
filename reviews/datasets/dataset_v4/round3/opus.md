# dataset_v4 Round 3 delta review: Opus Architect (f8972358)

**Date:** 2026-12-02T00:49:47+01:00
**Verdict:** `SATISFIED`, conditional on one mechanical change, C1 below. It needs no further review from me. Apply it and count this as my sign-off.

**Scope read:**
- `DELTA_ROUND2_TO_ROUND3.md`, `CLUSTER_AUDIT_ROUND3.md`, `dropped_records.json` and `split_exclusions_ledger.json`.
- My own checks over `all_records.json`.
- The full texts of the 11 `val_live` pairs dropped as "DeepSeek R2 flag vs prior 0; 3rd-judge=0".

## 1. My Round 2 asks: all met

- **R2-B1.** The resolvable disagreements are restored: 7 clear 1s, 2 lean pairs resolved to 1 by the third judge, and 2 clear 0s.
- **R2-B2.** All 100 lower-band negatives are two-pass adjudicated.
- **R2-B3.** The cluster check now covers 1s and 0s. The short-form and standalone-master clusters are harmonised, and no conflict remains.
- **The 16 overrides are applied.** I checked LIV-0454, LOW-0644, LOW-0683 and LOW-0706 as 1, and LIV-0440 and RPO-0366 out of the active set.
- **Separation holds.** I measured zero shared invariant ids and zero shared history files between every pair of splits.
- **Counts:** train 425/263, `val_hist` 54/46, `val_live` 42/112.

## 2. C1: one new asymmetry, introduced in Round 3

Disputed positives are resolved by majority: a third judge decides, and a 1 stays. Disputed negatives are dropped even when the majority says 0:
- **11 `val_live` pairs:** two passes said 0, the third judge said 0, and only the DeepSeek R2 flag said 1. All 11 sit at cosine 0.79–0.87, the hard band.
- **7 lower-band pairs** (LOW-0677, 0684, 0688, 0690, 0713, 0716, 0731): both passes said 0, and only the DeepSeek flag said 1.

Dropping them removes exactly the near-duplicate-looking negatives that validation should keep. `val_live` gets easier for cosine: cosine-only F1 is 0.559 now, and 0.500 with the 11 restored as 0.

I read the 11 in full. 10 are clearly 0; one is genuinely ambiguous.

| Pair | Mine | Why |
| --- | :---: | --- |
| LIV-0346 | 0 | The `--write` command's rewrite against the loaders' refusal and report: writer vs validator, distinct obligations over one canonical form. |
| LIV-0354 | 0 | Where languages are declared, and the lock's fields, vs which languages the catalog admits and the dependency policy. |
| LIV-0369 | 0 | A retry hint carries sync_source before a journal exists, vs what a repository-default sync does. |
| LIV-0372 | 0 | Reanchoring with cover.path vs the governing-row rule. |
| LIV-0373 | 0 | The ensure behaviour vs the `--daemon` help text naming the cause. A help-text obligation is its own rule. |
| LIV-0382 | **-1** | A's secondary clause (accept legacy teardown_providers when comparing) is part of B's main rule (legacy archives validate, new ones omit it). Partial overlap. |
| LIV-0403 | 0 | The `compact_tool_schema` function vs where `list_tools` applies compaction. |
| LIV-0407 | 0 | The task-document enumeration vs the sprint census: different consumers and scopes. |
| LIV-0411 | 0 | The resume-refusal receipt vs idempotent request replay. |
| LIV-0412 | 0 | Language declaration vs pinned highlight queries. |
| LIV-0428 | 0 | Matching declared family effects vs the governing-row rule. |

**C1:**
- Restore the 10 above as 0 in `val_live`, and keep LIV-0382 at -1.
- For the 7 lower-band pairs, apply the same majority rule as for positives. Both passes said 0, so restore them as 0, unless DeepSeek gives a pair-specific reason that a third judge accepts.
- State the rule once in the manifest: "disputes are resolved by majority, the same way for 1 and 0; only a split with no majority is dropped".

## 3. For later (not conditions)

These Round 2 tightenings still stand for the next dataset version:
- the rubric's "secondary on both sides" wording;
- matched negatives for the v4-hard numeric and long-tail positives;
- cross-record positives for train mined from history merges and supersessions.

Report `val_live` metrics with a cluster bootstrap.
