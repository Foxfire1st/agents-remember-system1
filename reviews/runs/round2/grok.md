# Independent Run Review — Round 2 (`run002`, `run003`, `run004`)

- **Reviewer:** Grok (Independent Reviewer)
- **Date:** `2026-12-01` (`23:23 CET`)
- **Scope:** Isolated `flash_lite` (`n = 3`) runs `run002` (AR DEV), `run003` (AR), and `run004` (RH).
- **Resolution:** Verified directly against raw JSONs and confirmed in `DM-012` (including the `FAM-XXXXXX-slug.json` normalization bug flipping RH Existing Family to Control `17.67/19` vs System 1 `16.67/19`, plus footnote that `run002` Control retains `2` and `run003` S1 retains `2` real `FAM→INV` prefix-confusion target hallucinations, and confirmed zero RH data in calibration files).

---

## Verbatim Review

> All three runs finished by 23:03 CET with nothing missing and no parse failures, and my recount from the raw files matches every reported number. But none of the three is clean evidence that System 1 helps.
>
> - **Run 002 (AR, 18 items):** labelled DEV, which is correct, but System 1 was tuned on these exact items. That makes 17.3 vs 13.3 an in-sample result, and the control's first repeat looks like an outlier at 9/18.
> - **Run 003 ("BLIND", 26 items):** the blind label is wrong. All three BUG commits come before the System 1 training cutoff, and most of their items are in the training pool or the relabel set. The only true hold-out is BLIND-POST-10, and there System 1 does **worse** (8.7 vs 10.0 out of 10, with 2 hallucinated targets). Across all 26 items, 22.7 vs 20.7 isn't significant (p ≈ 0.39).
> - **Run 004 (Riemann repo, 21 items):** correctly labelled DEV, since R20a and R18 were looked at before. The report's "100% unseen" goes too far: I found no RH data in the training files I searched, but I didn't check the calibration files. The whole gain, 20.3 vs 16.3, comes from R06, where the drafts are near-copies of existing entries. Without R06 it's a tie (12.3 vs 12.7 out of 13).
>
> There's also a scoring bug that affects all three runs and tilts them against the control. The control often writes the family as a file name, like `FAM-6VTYRH-canonical-….json`. The scorer counts that as a hallucination and a family miss. Every control "hallucination" (18, 13 and 15) is this formatting artifact. Once the IDs are cleaned up, hallucinations are 0 in every arm, and on the Riemann repo the control actually beats System 1 on families (17.7 vs 16.7 out of 19). The reports don't mention this.
>
> Time and tokens can't be compared this time. Runs 003 and 004 ran at the same time with about 42 agents, and no tokens or exit codes were logged.
>
> The honest summary: System 1 reliably helps when a draft nearly duplicates an existing entry. It doesn't beat the control on the one clean hold-out, or on the Riemann repo once R06 is excluded, and on families it ties or does slightly worse. To fix it, the family IDs need cleaning before scoring, run 003's BUG suites should be relabelled as contaminated DEV, a real hold-out needs building from post-cutoff or fresh RH commits, tokens and exit codes need logging, and both arms should run at equal concurrency.
