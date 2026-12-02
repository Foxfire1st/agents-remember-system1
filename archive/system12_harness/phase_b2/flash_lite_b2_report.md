# Phase B2-a — Controlled A/B on `flash_lite` (19 Items Across 3 Suites)

| Suite | Arm | Wall Time | S1 Preflight | Score / Details |
| --- | --- | ---: | ---: | --- |
| `DUMMY-6` | Control (No S1) | `57.25s` | `0.0ms` | act `5/6`, tgt `5/6`, fam `5/6`, **perfect `4/6`** (D3 override=True, D4 YQY9PX=False, D4 retiredBug=False) |
| `DUMMY-6` | **With System 1 v3.1** | `33.22s` | `813.9ms` | act `6/6`, tgt `6/6`, fam `5/6`, **perfect `5/6`** (D3 override=True, D4 YQY9PX=True, D4 retiredBug=False) |
| `CAP-L1` | Control (No S1) | `29.48s` | `0.0ms` | upd `1/1` (act `1/1`), mint `6/6`, exFam `1/1` (Z17EHY=False) |
| `CAP-L1` | **With System 1 v3.1** | `16.91s` | `952.6ms` | upd `1/1` (act `1/1`), mint `5/6`, exFam `1/1` (Z17EHY=True) |
| `BUG-L62` | Control (No S1) | `32.84s` | `0.0ms` | upd `1/3` (act `3/3`), mint `0/3`, exFam `1/1` (stale=['INV-Y7WR54', 'INV-ZJ2JX8'], orphansGrouped=3/3) |
| `BUG-L62` | **With System 1 v3.1** | `15.37s` | `1131.7ms` | upd `3/3` (act `3/3`), mint `3/3`, exFam `1/1` (stale=['INV-8P06Y0', 'INV-Y7WR54'], orphansGrouped=2/3) |
