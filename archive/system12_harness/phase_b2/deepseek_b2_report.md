# Phase B2-a — Controlled A/B on `opencode-go:deepseek-v4.1-flash` (reasoning=`high`)

## Summary Scoreboard

| Suite | Arm | Wall Time | S1 Preflight | Tool Calls | Items | Score / Details |
| --- | --- | ---: | ---: | ---: | :---: | --- |
| `DUMMY-6` | Control (No S1) | `193.77s` | `0.0ms` | `0` | `6` | act `6/6`, tgt `6/6`, fam `4/6`, **perfect `4/6`** (D3 override=True, D4 YQY9PX=False, D4 retiredBug=False) |
| `DUMMY-6` | **With System 1 v3.1** | `260.37s` | `813.9ms` | `0` | `6` | act `6/6`, tgt `6/6`, fam `6/6`, **perfect `6/6`** (D3 override=True, D4 YQY9PX=True, D4 retiredBug=False) |
| `CAP-L1` | Control (No S1) | `175.67s` | `0.0ms` | `0` | `7` | upd `1/1` (act `1/1`), mint `3/6`, exFam `1/1` (Z17EHY=True) |
| `CAP-L1` | **With System 1 v3.1** | `218.08s` | `952.6ms` | `0` | `7` | upd `1/1` (act `1/1`), mint `5/6`, exFam `0/1` (Z17EHY=True) |
| `BUG-L62` | Control (No S1) | `248.21s` | `0.0ms` | `0` | `6` | upd `3/3` (act `3/3`), mint `3/3`, exFam `1/1` (stale=['INV-8P06Y0', 'INV-Y7WR54', 'INV-ZJ2JX8'], orphansGrouped=3/3) |
| `BUG-L62` | **With System 1 v3.1** | `321.85s` | `1131.7ms` | `0` | `6` | upd `3/3` (act `3/3`), mint `3/3`, exFam `1/1` (stale=['INV-8P06Y0', 'INV-Y7WR54', 'INV-ZJ2JX8'], orphansGrouped=3/3) |
