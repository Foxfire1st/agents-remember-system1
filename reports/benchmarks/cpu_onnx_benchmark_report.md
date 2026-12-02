# Step 1 — CPU ONNX Runtime + Dynamic INT8 Benchmark (Zero PyTorch Dependency)

## 1. Disk Footprint Reduction

| Model | Trained `fp32` | HF `fp16` | ONNX `fp32` | **ONNX `INT8` *(w/ Gather)*** |
| --- | ---: | ---: | ---: | ---: |
| `AR-Family-Router-v2` (278M) | `1077.0 MB` | `546.7 MB` | `1077.2 MB` | **`282.3 MB`** |
| `AR-Spec-Relation-v3.1` (435M) | `1667.6 MB` | `837.8 MB` | `1669.3 MB` | **`1006.4 MB`** |
| **Trained System-1 Subtotal** | **`2744.6 MB`** | **`1384.5 MB`** | `2746.5 MB` | **`1288.7 MB`** *(`2.1×` smaller!)* |
| `bge-large-en-v1.5` (Stage-1) | `~1280 MB` | `~640 MB` | `1275.6 MB` | **`420.6 MB`** *(cos parity `0.971954`)* |
| **Full 3-Model Stack** | `~4.0 GB` | `~2.0 GB` | `~4.0 GB` | **`1709.3 MB` (`1.67 GB`)** |

## 2. Speed Benchmark (`D1`–`D6` on 20-Core CPU vs RX 7900 XTX GPU)

| Runtime | PyTorch Required? | Cold Boot *(cached blobs)* | **Avg Latency / Query** | Breakdown (`emb / fam / spec`) | Speedup vs PyTorch CPU |
| --- | :---: | ---: | ---: | :---: | ---: |
| PyTorch `fp32` CPU | Yes (~4 GB) | `3.93 s` | `3220.7 ms` | — | `1.0×` |
| ONNX Runtime `fp32` CPU | **NO** | `14.49 s` | `4621.2 ms` | `253.5 / 3150.3 / 1217.2 ms` | `0.70×` |
| **ONNX Runtime `INT8` CPU** | **NO** | **`5.85 s`** | **`4512.1 ms`** | `443.8 / 2593.8 / 1474.3 ms` | **`0.71×`** |
| RX 7900 XTX GPU (`bf16` ref) | Yes (ROCm) | `7.30 s` | `138.9 ms` | — | *(GPU ref)* |

## 3. Accuracy & Parity Check (ONNX `INT8` CPU vs GPU `bf16` Reference)

- **AR 19-Item Suite (`DUMMY-6` + `CAP-L1` + `BUG-L62`):**
  - Top-1 Collision `INV-ID` exact match: **`19/19`**
  - Top-1 Family `FAM-ID` exact match: **`17/19`**
  - Verdict exact match: **`18/19`**
- **Cross-Repo Lean/RH 26-Item Replay (`ar-rh-proof-skeleton`):**
  - Top-1 Collision exact match vs GPU: **`26/26`**
  - Updates Top-1 Hit: **`17/17`** | Mints Zero-FP Clean: **`9/9`**
- **`val_live_57` (`57` hardest live `ar-agents-remember` pairs):**
  - 5-Class Acc: **`40.4%`** *(GPU `bf16` ref: `40.4%`)*
  - `COEXISTS` F1: **`0.581`** *(GPU `bf16` ref: `0.581`)*
  - True-Finding Action Recall: **`13/13`** *(GPU ref: `13/13`)*

### Any Parity Diffs Observed
- AR `CAP-L1-5`: ref=('NOVEL_CLEAN', None, 'FAM-SDS92V') vs int8=('NOVEL_CLEAN', None, 'FAM-CR0HHJ')
- AR `BUG-L62-4`: ref=('NOVEL_JOIN_FAMILY', None, 'FAM-JY9AN3') vs int8=('NOVEL_CLEAN', None, 'FAM-JY9AN3')
- AR `BUG-L62-6`: ref=('NOVEL_CLEAN', None, 'FAM-0W20JV') vs int8=('NOVEL_CLEAN', None, 'FAM-VZ9C23')
