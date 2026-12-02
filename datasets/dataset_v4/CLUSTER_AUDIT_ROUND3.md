# Round 3 Full Cluster Consistency Audit (`1`s and `0`s Across All Splits)

- **Multi-node `label == 1` clusters checked:** `45`
- **Intra-cluster `0`-edge conflicts found & resolved to `-1`:** `1`
- **Residual intra-cluster `0`-edge conflicts after cleanup:** **`0`** (asserted fail-closed)
- **Short-form cluster (`V4R2-RPO-0366`, `RNG-0383`, `RNG-0388`, `RNG-0415`):** harmonized cleanly (all 4 dropped to `-1`, 0 internal conflicts).
- **Standalone-master cluster (`V4R2-LOW-0706` = `1`; `0700`, `0705` = `-1`):** harmonized cleanly (0 internal conflicts).

## Conflicts Resolved to `-1`

| `pair_id` | Key | Split | Cluster Nodes |
| --- | --- | --- | --- |
| `V4R2-LIV-0620` | `INV-C4PDDP__INV-CD2A7H` | `val_live` | `INV-6S505X, INV-C4PDDP, INV-CD2A7H` |
