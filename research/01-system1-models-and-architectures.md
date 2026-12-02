# System-1 Models & Architectures for `agents-remember` (2025–2026 Research Report)

> **Scope:** Practical architecture and model-selection guide for upgrading `agents-remember-system1`'s local screening stack (`BAAI/bge-large-en-v1.5` + `DeBERTa-v3-large` + `BAAI/bge-reranker-base`) across three Plan 001 workloads: **(a)** Curator fast-path collision / `NO_OP` gating, **(b)** calibrated family grouping, and **(c)** whole-memory background Consolidation — running locally on **AMD RX 7900 XTX (24 GB, RDNA 3 / `gfx1100`, ROCm 6.4)** and **x86 CPU (ONNX Runtime / GGUF)**.
>
> **Repo grounding:** Anchored to the measured baselines and failure modes in [`README.md`](../README.md), [`tasks/001-plan-v1-fastpath-and-consolidator.md`](../tasks/001-plan-v1-fastpath-and-consolidator.md), and [`reports/benchmarks/v41_cpu_onnx_benchmark.json`](../reports/benchmarks/v41_cpu_onnx_benchmark.json).

---

## Executive Summary

1. **System 1 in 2025–2026 is a calibrated abstention gate, not a mini-agent.** Modern dual-process architectures pair fast local scoring with explicit **deferral + abstention thresholds** (cascade routing, conformal risk control, and typed judgment primitives). Under `agents-remember`'s **asymmetric risk** rule (*extra System-2 calls are cheap; missed collisions or bad edits are data loss*), System 1's job is to filter confident `NO_OP` / novel items and surface cross-file candidates while **never silently mutating memory**.
2. **Do not blindly replace cross-encoders with generic "decision-tuned" LLMs.** Controlled 2026 evidence ([Dinzinger et al., arXiv:2610.32318](https://arxiv.org/abs/2610.32318)) and paired encoder-vs-decoder scaling studies ([Ettin, arXiv:2507.11412](https://arxiv.org/abs/2507.11412)) confirm that **purpose-trained encoders and rerankers beat small generative decoders on pairwise ranking and classification** up to ~9B parameters. Small decoders shine only where instruction-following or semantic-delta judgment (separating `NO_OP` paraphrases from `UPDATE_EXISTING` semantic shifts) is required.
3. **Our current `DeBERTa-v3-large` bottleneck is architectural, not fundamental to encoders.** Disentangled content-position attention causes severe activation outliers that collapse dynamic INT8 ONNX (`val_live` F1 `0.7209 → 0.2545`). Modern RoPE encoders (`ModernBERT`, `Ettin`, `NeoBERT`, `GTE-multilingual-reranker`) remove disentangled attention, extend context from 512 to 4K–8K tokens, include heavy code pretraining, and quantize far more cleanly on CPU.
4. **Top 3 benchmark candidates** (detailed in [Section 4](#4-top-3-concrete-candidate-upgrades-to-benchmark)):
   - **Candidate 1 (Encoder Drop-In + CPU Speedup):** `answerdotai/ModernBERT-large` (or `jhu-clsp/ettin-encoder-400m`) fine-tuned on `dataset_v4.1` with mixed-precision ONNX INT8 export.
   - **Candidate 2 (Instruction-Aware Reranker + Semantic-Delta Gate):** `Qwen/Qwen3-Reranker-0.6B` (and `4B` GPU ceiling) / `mixedbread-ai/mxbai-rerank-base-v2` (0.5B) via ROCm 6.4 or `llama.cpp` `Q4_K_M` / ONNX INT8, tested for both collision/family scoring and `NO_OP` vs `UPDATE_EXISTING` separation.
   - **Candidate 3 (Consolidator Retrieval + Cross-File Recall Upgrade):** `Alibaba-NLP/gte-modernbert-base` + `lightonai/GTE-ModernColBERT-v1` (via PyLate) or `Qwen/Qwen3-Embedding-0.6B` (Matryoshka coarse-to-fine) to replace `bge-large-en-v1.5` for whole-memory candidate generation.

---

## 1. What "System 1" Means in Modern AI Systems (2025–2026)

Inspired by Daniel Kahneman's dual-process framework (*System 1*: fast, automatic, pattern-matching; *System 2*: slow, deliberate, expensive verification), modern AI engineering has moved past simple "small vs. large model" heuristics toward formal **cost-aware routing, cascading, and selective abstention**.

### 1.1 Routing vs. Cascading vs. Self-Verification
| Paradigm | Core Mechanism | Landmark Work | Relevance to `agents-remember` |
| :--- | :--- | :--- | :--- |
| **Direct Routing** | Predicts query difficulty *before* generation using a lightweight classifier or preference model; dispatches straight to System 1 or System 2. | **RouteLLM** ([Ong et al., ICLR 2025, arXiv:2406.18665](https://arxiv.org/abs/2406.18665)); **HybridLLM** ([Ding et al., arXiv:2404.14618](https://arxiv.org/abs/2404.14618)) | Matches our **Fast-Path Gate**: score candidate rules before invoking the Curator LLM, avoiding System-2 collision search on confident `NO_OP` or clearly novel rules. |
| **Sequential Cascades** | Runs cheap models first and escalates upward only when confidence falls in an uncertainty band. | **FrugalGPT** ([Chen et al., arXiv:2305.05176](https://arxiv.org/abs/2305.05176)); **Unified Cascade Routing** ([Dekoninck et al., arXiv:2410.10347](https://arxiv.org/abs/2410.10347)) | Dekoninck et al. prove that unifying routing and cascading is strictly superior to either alone—and that **quality estimator calibration is the #1 bottleneck** on the cost-accuracy frontier. |
| **Self-Verification + POMDP** | Small model drafts an answer, self-verifies via few-shot checks, and a POMDP meta-router escalates if incremental value exceeds cost. | **AutoMix** ([Madaan & Aggarwal et al., NeurIPS 2024, arXiv:2310.12963](https://arxiv.org/abs/2310.12963)) | Useful framing for our **uncertain band** (`0.15 ≤ P < 0.85` in `run009`), though our System 1 does not author final memory prose—it only routes and retrieves. |
| **Early Abstention & Conformal Risk Control** | Uses dual thresholds (defer vs. abstain) or distribution-free **Conformal Prediction (CP)** to bound error rates below a target risk level $\alpha$ on finite samples. | **Conformal Abstention** ([Abbasi-Yadkori et al., arXiv:2405.01563](https://arxiv.org/abs/2405.01563)); **Early-Abstention Cascades** ([Zellinger et al., arXiv:2502.09054](https://arxiv.org/abs/2502.09054)); **Routing, Cascades & User Choice** ([arXiv:2602.09902](https://arxiv.org/abs/2602.09902)) | **Direct mathematical match for our asymmetric-risk rule.** Instead of picking an arbitrary `thr = 0.50`, we can calibrate split-conformal lower/upper probability thresholds on a held-out calibration slice so that the false-skip rate on real `UPDATE_EXISTING` collisions is statistically bounded (e.g., $\le 2\%$). |

### 1.2 Programmable "System One" Judgment Primitives (2026)
A major 2026 architectural trend treats small AI models not as chatbots that emit fragile JSON, but as **non-generative, typed decision primitives** embedded inside deterministic control flow:

- **TypeSafe AI's Jev (September 2026):** Founded by former OpenAI researcher Diogo Almeida, TypeSafe AI introduced [Jev](https://typesafe.ai/) as a commercial **"System One Model"** trained via *Reinforcement Learning for Calibrated Decisions (RLCD)*. Instead of autoregressive text generation, developers pass unstructured application state plus parallel typed questions—`Choice` (categorical distribution), `Score` (rubric grade), `Noul` (boolean probability in $[0, 1]$), and `Box` (coordinates)—and receive schema-guaranteed, calibrated probabilities in ~100 ms while deterministic code retains full control flow.
- **What we should adopt vs. avoid:**
  - **Adopt the interface pattern:** `agents-remember-system1` is already spiritually a local, open-weight implementation of this exact architecture—turning `(candidate_rule, existing_invariant, file_anchors)` into calibrated typed judgments (`P(same_guarantee)`, `P(semantic_delta)`, `P(join_family)`) while deterministic code + System 2 own every write.
  - **Heed the empirical caution ("System One Models Are Not Better Rerankers"):** In October 2026, [Dinzinger, Dastidar & Granitzer (arXiv:2610.32318)](https://arxiv.org/abs/2610.32318) benchmarked decision-style ("System One") fine-tuning against dedicated reranker fine-tuning on identical Qwen backbones (0.6B–27B) across TREC DL and BEIR. **Dedicated reranker fine-tuning beat decision fine-tuning by 5 to 29 nDCG@10 points from 0.6B to 9B**, tying only at 27B. Their takeaway—*"calibration does not make up for poor ranking; if you need a reranker, fine-tune a reranker"*—directly validates keeping **task-specific fine-tuned cross-encoders/rerankers** (plus post-hoc calibration/conformal thresholds) for our local 0.15B–4B tier rather than expecting an off-the-shelf calibrated decision API to beat a domain-trained pair classifier.

---

## 2. Up-to-Date Base Models for Pair Classification, Reranking & Retrieval (2025–2026)

Our current stack uses three 2021–2023 models:
- **Retrieval:** `BAAI/bge-large-en-v1.5` (335M, 512 ctx)
- **Pair Classifier:** `microsoft/deberta-v3-large` (435M, 512 ctx, 1.67 GB FP32 ONNX, ~203 ms/pair CPU, **broken under dynamic INT8**)
- **Family Router:** `BAAI/bge-reranker-base` (278M, 512 ctx, 1.08 GB FP32 ONNX)

Between late 2024 and late 2026, four model families fundamentally upgraded this stack.

### 2.1 Modern Encoder Backbones (Replacing `DeBERTa-v3`)

#### Why `DeBERTa-v3` Fails Dynamic INT8 Quantization—and Why Modern Encoders Fare Better
In our local benchmark ([`reports/benchmarks/v41_cpu_onnx_benchmark.json`](../reports/benchmarks/v41_cpu_onnx_benchmark.json)), uncalibrated dynamic INT8 ONNX quantization collapsed `DeBERTa-v3-large` `val_live` F1 from **0.7209 → 0.2545** (`mean_abs_prob_diff = 0.2081`, `max_abs_prob_diff = 0.7469`), while saving almost no latency (`192.1 ms` vs `202.8 ms` p50).
- **Root cause:** Unlike standard BERT/RoBERTa, `DeBERTa-v3` ([arXiv:2111.09543](https://arxiv.org/abs/2111.09543)) computes **disentangled attention** across separate content and relative-position projection matrices ($C \times C$, $C \times P$, $P \times C$). Those separate projections amplify channel-wise activation outliers. Under default per-tensor dynamic INT8 quantization, a single large outlier expands the linear scale factor $s = \max(|x|)/127$, crushing normal attention activations into 1–2 integer bins. Even mitigations (per-channel weight quantization, static percentile/entropy QDQ calibration via ONNX Runtime/Olive, keeping attention/LayerNorm in FP32) add pipeline complexity and still carry DeBERTa's slow relative-position gathering overhead on CPU.
- **How 2024–2025 RoPE encoders change the game:** `ModernBERT`, `Ettin`, `NeoBERT`, and `EuroBERT` replace disentangled attention with **Rotary Positional Embeddings (RoPE)**, **Pre-Norm (LayerNorm/RMSNorm)**, **GeGLU/SwiGLU FFNs**, and **unpadded flash/SDPA attention**. Because RoPE applies orthogonal rotations without extra relative-position projection matrices, standard dynamic or mixed-precision INT8 ONNX (keeping the classification head and norm layers in FP32, quantizing MHA/FFN linear ops) routinely retains **98–99%+ of FP32 F1** while cutting memory ~50% and meaningfully speeding up CPU inference. *(Caveat: naive global INT8 on GeGLU/SwiGLU models can still degrade if the classifier head or norm/projection layers are blindly quantized—always validate mixed-precision QDQ against FP32 logit parity on `val_live`.)*

#### Leading Modern Encoder Backbones
1. **ModernBERT (`answerdotai/ModernBERT-base` 149M / `ModernBERT-large` 395M)** — Released Dec 2024 by Answer.AI & LightOn ([arXiv:2412.13663](https://arxiv.org/abs/2412.13663)), **Apache 2.0**, **8,192 tokens**.
   - **Why it fits `agents-remember`:** Pretrained on **2 trillion tokens including extensive source code and technical text**—critical because our invariants contain file paths, symbols (`INV-VGNZKV`, `.FAILED.json`), SQL/API semantics, and code rules. Alternating local (sliding-window) and global attention keeps long pairs fast; official ONNX exports exist on Hugging Face.
2. **Ettin (`jhu-clsp/ettin-encoder-17m` / `32m` / `68m` / `150m` / `400m` / `1b`)** — Released July 2025 by Johns Hopkins CLSP (*"Seq vs Seq"*, [arXiv:2507.11412](https://arxiv.org/abs/2507.11412)), **MIT License**, **8,192 tokens**.
   - **Why it matters:** Built on the ModernBERT architecture (RoPE, unpadding, GeGLU) as an open-data suite of strictly paired encoders and decoders up to 2T tokens. Crucially, `ettin-encoder-150m` and `ettin-encoder-400m` **outperform baseline ModernBERT on GLUE and MTEB v2**, and the study proves that smaller encoders consistently beat larger decoders trained on identical data for classification and retrieval. Also provides an ultra-fast `68m` / `150m` tier for CPU Consolidator sweeps and a `1b` encoder ceiling for GPU.
3. **NeoBERT (`chandar-lab/NeoBERT`, 250M)** — Released Feb 2025 by Mila / Polytechnique Montréal / Cornell ([arXiv:2502.19587](https://arxiv.org/abs/2502.19587)), **MIT License**, **4,096 tokens**.
   - **Why it matters:** Depth-to-width optimized English encoder using RoPE, RMSNorm, and SwiGLU; sits cleanly between base (150M) and large (400M) sizes as a plug-and-play BERT replacement, though ModernBERT/Ettin have stronger code pretraining and 8K context.
4. **EuroBERT (`EuroBERT/EuroBERT-210m` / `610m` / `2.1B`)** — Released March 2025 ([arXiv:2503.05500](https://arxiv.org/abs/2503.05500)), **CC BY 4.0** (with Apache 2.0 code), **8,192 tokens**.
   - **Why it matters:** Strong multilingual + code + math encoder scaling up to 2.1B parameters. Less necessary if `agents-remember` memories remain English/code-centric (where ModernBERT/Ettin waste less vocabulary capacity), but strong if multilingual engineering repos become a target.

---

### 2.2 State-of-the-Art Neural Rerankers (Replacing `bge-reranker-base` and/or Pair Classifier)

Modern 2025–2026 rerankers split into three distinct architectural styles: **encoder cross-encoders**, **decoder pointwise yes/no logprob rerankers**, and **listwise shared-context rerankers**.

1. **Qwen3-Reranker (`Qwen/Qwen3-Reranker-0.6B`, `4B`, `8B`)** — Released June 5, 2025 by the Qwen Team ([arXiv:2506.05176](https://arxiv.org/abs/2506.05176)), **Apache 2.0**, **32,768 tokens**, 100+ languages + strong code support.
   - **Architecture:** Decoder-based pointwise reranker scoring the logprob ratio of `yes` vs `no` tokens given a custom task instruction (`Instruct: <task>\nQuery: ...\nDocument: ...`).
   - **Why it is compelling for us:** Custom instructions let a **single checkpoint** serve multiple typed System-1 judgments zero-shot or LoRA-tuned—e.g., *"Determine if Candidate updates the exact same engineering invariant as Existing"* vs. *"Determine if Candidate introduces a semantic behavior change vs. pure rephrasing (`NO_OP`)"* vs. *"Determine if Candidate belongs in Family X."*
   - **CPU quantization sweet spot:** Unlike `DeBERTa-v3`, `Qwen3-Reranker-0.6B` quantizes cleanly in GGUF `Q4_K_M` (~0.37 GB, only **~0.3% nDCG@10 drop** vs FP16) or `Q8_0` / ONNX INT8 (~0.57–0.60 GB, virtually lossless), running via `llama.cpp` (`llama-server --reranking`) or `qwen3-embed` ONNX without PyTorch.
2. **Mixedbread `mxbai-rerank-v2` (`mixedbread-ai/mxbai-rerank-base-v2` 0.5B / `large-v2` 1.5B)** — Released March 2025 ([HF `mxbai-rerank-base-v2`](https://huggingface.co/mixedbread-ai/mxbai-rerank-base-v2)), **Apache 2.0**, **8,192 tokens** native (up to 32K).
   - **Architecture:** Built on Qwen2 and post-trained with **reinforcement learning (RL)** specifically for relevance ranking, code/SQL snippets, and function-calling/tool retrieval. Integrates directly with `sentence-transformers` `CrossEncoder`.
   - **Why it fits:** Strong code/technical precision at 0.5B–1.5B scale with permissive Apache 2.0 licensing and faster throughput than `bge-reranker-v2-m3`.
3. **Jina Reranker v2 (`jina-reranker-v2-base-multilingual`, 278M) & v3 / v3.5 (`jina-reranker-v3`, 0.6B)** — v2 released June 2024 (XLM-RoBERTa cross-encoder, 1K ctx); **v3** released Oct 1, 2025 ([arXiv:2509.25085](https://arxiv.org/abs/2509.25085)); **v3.5** released July 27, 2026 (hybrid sliding-window + global attention for legal/structured domains).
   - **Architecture breakthrough (v3):** **"Last but Not Late" (LBNL) listwise interaction** on a `Qwen3-0.6B` backbone with **131K context**, scoring up to **64 candidate documents simultaneously in one forward pass** so candidates attend to each other (61.94 BEIR nDCG@10, 70.64 CoIR code retrieval).
   - **Why listwise matters for our Family Router:** Standalone `bge-reranker-base` over-joined ungrouped rules (`5/18` in `run009`) partly because pointwise scoring evaluates each family in isolation without seeing whether a candidate is clearly closer to *no* family or comparing competing families side-by-side. Listwise interaction naturally compares all candidate families at once.
   - **Hard caveat — License:** Both Jina v2 and v3 weights carry **CC-BY-NC-4.0 (Non-Commercial)**, which blocks commercial redistribution of `agents-remember` unless using paid Jina licensing. Use as a research reference/ceiling or replicate the listwise architecture on Apache-licensed `Qwen3-0.6B` / `ModernBERT`.
4. **Alibaba `Alibaba-NLP/gte-multilingual-reranker-base` (306M)** — Released July 2024 by Alibaba Tongyi Lab (mGTE, [arXiv:2407.19669](https://arxiv.org/abs/2407.19669)), **Apache 2.0**, **8,192 tokens**.
   - **Architecture:** Pure **encoder-only** transformer with RoPE and unpadding. Roughly **10× faster** than decoder-based rerankers on CPU/GPU while beating older XLM-RoBERTa cross-encoders like `bge-reranker-base` at nearly identical parameter count (306M vs 278M). Very strong drop-in upgrade candidate for `bge-reranker-base` in the Family Router.
5. **BAAI BGE Reranker v2 (`bge-reranker-v2-m3` 568M / `v2-gemma` 2.51B / `v2-minicpm-layerwise` 2.72B)** — **Apache 2.0**, **8K tokens** (`v2-m3` and `v2-gemma`; 4K–8K for `minicpm`).
   - `v2-m3` (XLM-RoBERTa-Large) is a solid multilingual baseline, though slower than `gte-multilingual-reranker-base` and `mxbai-rerank-base-v2`. `v2-minicpm-layerwise` lets you exit early at layer 28/40 for speed/quality trade-offs, but in 2025–2026 `Qwen3-Reranker-0.6B/4B` and `mxbai-rerank-v2` generally surpass the older BGE-v2 LLM rerankers in code/technical domains.

---

### 2.3 Bi-Encoders & Late Interaction for Fast Retrieval + Whole-Memory Consolidator Sweeps

For **Track A (Whole-Memory Consolidator)**, running a cross-encoder on all $\binom{N}{2}$ pairs of a 1,000-invariant repository requires ~500,000 pair evaluations (~28 hours at 203 ms/pair on CPU). Even for live curation, our Stage-1 retriever (`BAAI/bge-large-en-v1.5`, 512 ctx, fixed 1024-dim) determines the **recall ceiling** of what System 1 ever inspects.

Modern retrieval upgrades cut Consolidator sweep cost by 10–100× while tightening precision in the hard `0.75–0.90` cosine band:

1. **Matryoshka Representation Learning (MRL) ([arXiv:2205.13147](https://arxiv.org/abs/2205.13147)):**
   - Models trained with MRL pack the most salient semantic information into the first $k$ dimensions (e.g., 128 or 256 dims out of 1024–4096).
   - **Consolidator win:** Compute an ultra-fast coarse all-pairs similarity matrix in 128-dim FP16/binary vectors, rescore the top-$K$ candidates in full 1024-dim, and send only the top cross-file shortlist to the cross-encoder/reranker.
2. **Modern Bi-Encoders:**
   - **`Qwen/Qwen3-Embedding-0.6B` / `4B` / `8B`** ([arXiv:2506.05176](https://arxiv.org/abs/2506.05176), **Apache 2.0**, **32K ctx**, **MRL**): Top of the 2025–2026 MTEB leaderboards; instruction-aware (`Instruct: Find invariants governing the same software guarantee`) so we can steer embeddings *away* from surface file/topic similarity and *toward* behavioral-guarantee similarity.
   - **`BAAI/bge-m3`** (568M, [arXiv:2402.03216](https://arxiv.org/abs/2402.03216), **MIT**, **8K ctx**, no MRL): Uniquely produces **dense + learned sparse (lexical weights) + multi-vector (ColBERT-style)** representations in a single forward pass—useful if we want hybrid dense+lexical scoring without maintaining separate FTS5/BM25 logic.
   - **`Alibaba-NLP/gte-modernbert-base`** (149M, **Apache 2.0**, **8K ctx**): Ultra-fast ModernBERT-based English/code bi-encoder; trivial CPU deployment and native drop-in upgrade over `bge-large-en-v1.5` at less than half the parameter count.
   - **`nomic-ai/nomic-embed-text-v2-moe`** (475M total / 305M active MoE, [arXiv:2502.07972](https://arxiv.org/abs/2502.07972), **Apache 2.0**, **MRL**, **512 ctx**): Fast sparse-MoE multilingual embedder, though its 512-token limit (down from `nomic-embed-text-v1.5`'s 8,192 tokens) makes it less attractive than `gte-modernbert-base` or `Qwen3-Embedding-0.6B` for long multi-clause invariants with file anchors.
3. **Late Interaction (`ColBERTv2` / `PyLate` / `GTE-ModernColBERT-v1`):**
   - **How it works:** Instead of compressing an entire invariant into one vector (which blurs *"reject null tokens"* and *"reject malformed SHAs"* into the same neighborhood when both mention `.FAILED.json`), **late interaction** ([ColBERTv2, arXiv:2112.01488](https://arxiv.org/abs/2112.01488)) stores one compact 128-dim vector per token and scores pairs via fast token-level **MaxSim**.
   - **2025 tooling breakthrough — PyLate & `GTE-ModernColBERT-v1`:** LightOn's **PyLate** (Aug 2025, [arXiv:2508.03555](https://arxiv.org/abs/2508.03555)) runs natively on `sentence-transformers` with lightweight PLAID/Voyager HNSW indexes. **`lightonai/GTE-ModernColBERT-v1`** (149M, **Apache 2.0**, built on `gte-modernbert-base`, generalizes to 8K–32K tokens) beat single-vector baselines on BEIR and LongEmbed by ~10 points.
   - **Why it is tailor-made for `agents-remember` Consolidator sweeps:** You encode all $N$ invariants **once** (linear $O(N)$ forward passes, seconds on CPU/GPU) and then compute fine-grained token-level MaxSim across all candidate pairs—preserving clause-level distinctions (like *"null token counts"* vs *"run reports"*) that single-vector cosine collapses, at a tiny fraction of cross-encoder $O(N^2)$ cost.

---

### 2.4 Small Generative & Reasoning-Distilled Classifiers (`0.5B–4B`)

The 2025 small language model (SLM) wave produced fast, Apache/open-weight decoders that fit comfortably inside a fraction of our RX 7900 XTX's 24 GB VRAM (or CPU via GGUF `Q4_K_M`):

- **Qwen3 Dense (`Qwen/Qwen3-0.6B`, `1.7B`, `4B`)** — Released April 28, 2025 ([arXiv:2505.09388](https://arxiv.org/abs/2505.09388)), **Apache 2.0**, **32K ctx**. Supports native toggleable **`/no_think` vs `/think`** modes—meaning we can run 1-token logprob classification in `/no_think` mode for speed, or escalate borderline cases to short thinking traces on GPU.
- **Gemma 3 (`google/gemma-3-1b-it` 32K text-only / `gemma-3-4b-it` 128K multimodal)** — Released March 12, 2025 ([arXiv:2503.19786](https://arxiv.org/abs/2503.19786)), **Gemma Terms of Use** (permissive open weights, not OSI Apache/MIT). Strong distillation quality and memory-efficient local/global attention ratio.
- **SmolLM2 (`135M`/`360M`/`1.7B`, Feb 2025, [arXiv:2502.02737](https://arxiv.org/abs/2502.02737)) & SmolLM3 (`HuggingFaceTB/SmolLM3-3B`, July 8, 2025, 128K via YaRN)** — **Apache 2.0**, fully open data/recipes (`FineMath`, `Stack-Edu`, `SmolTalk`), dual reasoning/no-reasoning mode in SmolLM3-3B.

#### When a Small Decoder with Constrained / Logprob Scoring Beats an Encoder Cross-Encoder—and When It Loses

| Dimension | Encoder Cross-Encoder / Dedicated Reranker (`ModernBERT`, `Ettin`, `GTE-reranker`) | Small Decoder with Constrained / Logprob Scoring (`Qwen3-1.7B/4B`, `SmolLM3-3B`) |
| :--- | :--- | :--- |
| **Pure Pairwise Similarity / Ranking** | **Wins decisively** on speed and accuracy per parameter ([Ettin, arXiv:2507.11412](https://arxiv.org/abs/2507.11412); [Dinzinger et al., arXiv:2610.32318](https://arxiv.org/abs/2610.32318)). Bidirectional full attention sees both rules symmetrically without causal masking bias. | Loses on raw ranking at equal size unless specifically reranker-finetuned (`Qwen3-Reranker`, `mxbai-rerank-v2`). |
| **3-Way Semantic-Delta Judgment (`NO_OP` vs `UPDATE_EXISTING` vs `MINT_NEW`)** | Struggles zero-shot; requires dedicated labeled training data for every new relation boundary (as seen when `DeBERTa-v3` scored both `NO_OP` and `UPDATE_EXISTING` at `P ≈ 0.95+`). | **Wins in low-label / zero-shot regimes.** A single forward pass computing constrained logprobs over `{NO_OP, UPDATE, DISTINCT}` (with `/no_think` and temperature scaling) distinguishes *"same meaning rephrased"* from *"tightened threshold / new failure mode"* using pretrained code/logic knowledge. |
| **Multi-Candidate Context (Listwise Family Decision)** | Classic cross-encoders score 1 pair at a time, causing over-joining when no family fits. | **Wins when packing top-5 candidate families + explicit `NONE` option** into one 1–2K prompt and reading calibrated probabilities across `{FAM_1..FAM_5, UNGROUPED}`. |
| **Probability Calibration Pitfall** | Smooth logits; easily calibrated with Platt / temperature scaling or split conformal prediction. | **Overconfidence & polarization warning:** Reasoning/CoT logprob rerankers tend to push probabilities toward `0.0` or `1.0` (losing partial-relevance gradation) and exhibit prompt/order bias—requiring symmetric order averaging and post-hoc calibration (Task Calibration Error / temperature scaling). |
| **CPU Throughput** | **5–20× faster** on CPU ONNX (149M–400M bidirectional encoder). | Viable at `0.6B` `Q4_K_M` (~low-tens of ms/pair via `llama.cpp`), but `1.7B–4B` is primarily a **GPU (RX 7900 XTX)** fast-path tier rather than a CPU Consolidator workhorse. |

---

## 3. Comparison Matrix for Our Exact Hardware & Use Cases

### Hardware Notes (AMD RX 7900 XTX 24 GB / ROCm 6.4 & x86 CPU ONNX)
- **ROCm 6.4 (`gfx1100` / RDNA 3) Caveat:** Native NVIDIA `flash-attn` wheels fail to compile or target CDNA (`MI250`/`MI300X`) MFMA instructions. For `ModernBERT`, `Ettin`, `Qwen3`, and `Gemma 3` on RX 7900 XTX, **always use PyTorch wheels built for ROCm 6.4 with `attn_implementation="sdpa"`** (which dispatches to ROCm 6.4 Triton/CK fused kernels without CUDA `flash_attn`). Note that RDNA 3 fused-attention backward passes can still hit edge-case slowdowns during full fine-tuning—test `sdpa` + `bf16` (or `eager` fallback on short 512-token pairs) before committing to multi-seed sweeps.
- **CPU Runtime Choice:** For encoder models (`ModernBERT`, `Ettin`, `gte-multilingual-reranker`), **ONNX Runtime (FP32 or mixed-precision INT8 QDQ)** is ideal. For decoder-based rerankers/SLMs (`Qwen3-Reranker-0.6B`, `Qwen3-1.7B/4B`), **`llama.cpp` GGUF `Q4_K_M` / `Q8_0`** (or `qwen3-embed` ONNX) dramatically outperforms PyTorch CPU because CPU decoding is memory-bandwidth-bound.

### Full Model Comparison Matrix

| Model Family | Params | Context | License | CPU / ONNX Quantization | ROCm 6.4 / PyTorch (`gfx1100`) | (a) Curator Fast-Path (`NO_OP` / Collision) | (b) Family Grouping | (c) Consolidator Sweep (Whole-Memory) |
| :--- | :---: | :---: | :---: | :--- | :--- | :---: | :---: | :---: |
| **`DeBERTa-v3-large`** *(Current Pair Baseline)* | 435M | 512 | MIT | **Poor** — dynamic INT8 collapsed F1 `0.72→0.25`; FP32 ~203 ms/pair | Native PyTorch (eager/SDPA; no FlashAttn needed) | Strong fine-tuned collision; **cannot separate `NO_OP` vs `UPDATE`** | Overkill / slow | Too slow on CPU FP32 for large $N^2$ |
| **`bge-reranker-base`** *(Current Family Baseline)* | 278M | 512 | MIT | Good (XLM-R ONNX FP32/INT8) | Native PyTorch | Moderate | **Baseline** (over-joins standalone `5/18` uncalibrated) | Moderate |
| **`bge-large-en-v1.5`** *(Current Retriever Baseline)* | 335M | 512 | MIT | Good (ONNX FP32/INT8) | Native PyTorch | Stage-1 retrieval only (hard-pair PR-AUC `0.443`) | Stage-1 retrieval | Fast, but noisy in `0.75–0.90` cosine band |
| **`ModernBERT-base / large`** *(Answer.AI / LightOn)* | 149M / 395M | 8,192 | Apache 2.0 | **Good** — RoPE avoids DeBERTa outliers; mixed-precision INT8 retains ~99% F1; official ONNX | Works via `attn_implementation="sdpa"` (avoid CUDA `flash_attn`) | **High** (code-pretrained; drop-in fine-tune for `dataset_v4.1`) | **High** (fast fine-tuned router) | **High** (`base` INT8 ~35 ms/pair CPU) |
| **`Ettin-encoder`** (`68m`/`150m`/`400m`/`1b`, JHU) | 17M–1B | 8,192 | MIT | **Good** (ModernBERT arch; `68m`/`150m` ultra-fast CPU ONNX) | Works via `sdpa` (same ModernBERT stack) | **High** (`400m` beats ModernBERT-large on GLUE/MTEB; `1b` GPU ceiling) | **High** (`150m` fast router) | **Very High** (`68m`/`150m` CPU sweep) |
| **`NeoBERT`** (Mila) | 250M | 4,096 | MIT | Good (RoPE + SwiGLU; verify head in FP32) | Works via `sdpa` | Medium-High (English-focused; less code pretraining than ModernBERT) | Medium-High | Medium-High |
| **`EuroBERT`** (`210m`/`610m`/`2.1B`) | 210M–2.1B | 8,192 | CC BY 4.0 | Good (RoPE encoder; 2.1B GPU-only) | Works via `sdpa` | Medium (multilingual overhead unused on English repos) | Medium | Low-Medium |
| **`Qwen3-Reranker`** (`0.6B` / `4B` / `8B`) | 0.6B / 4B / 8B | 32,768 | Apache 2.0 | **Excellent at 0.6B** via GGUF `Q4_K_M` (-0.3% nDCG, 0.37 GB) or ONNX INT8 | **Excellent** (`bf16`/`sdpa` or vLLM ROCm; 4B fits easily in 24 GB) | **Very High** (instruction-steerable for collision *and* `NO_OP` vs `UPDATE`) | **Very High** (instruction-aware family fit) | **High** (`0.6B` GGUF/ONNX on shortlist) |
| **`mxbai-rerank-v2`** (`base` 0.5B / `large` 1.5B) | 0.5B / 1.5B | 8,192 (32K) | Apache 2.0 | **Good** (`0.5B` GGUF/ONNX; Qwen2 backbone) | **Excellent** (`sdpa`, `sentence-transformers`) | **High** (RL-tuned on code/SQL/tools) | **High** | **High** (`0.5B` shortlist reranking) |
| **`gte-multilingual-reranker-base`** (Alibaba) | 306M | 8,192 | Apache 2.0 | **Very Good** (pure RoPE encoder; ~10× faster than LLM rerankers) | **Excellent** (`sdpa`) | High (fast encoder baseline) | **Very High** (clean drop-in upgrade for `bge-reranker-base`) | **Very High** (fast CPU rescoring) |
| **`jina-reranker-v3` / `v3.5`** (Jina AI) | 597M | 131,072 | **CC-BY-NC-4.0** *(Non-Comm!)* | Good (`Qwen3-0.6B` backbone; custom LBNL projector) | Works via PyTorch ROCm | Research ceiling only *(license blocker)* | **Architectural gold standard** (listwise 64-doc scoring; replicate on Apache base) | Research ceiling only |
| **`BGE-reranker-v2-m3` / `gemma` / `minicpm`** | 568M / 2.5B / 2.7B | 8,192 | Apache 2.0 | `v2-m3` decent ONNX; `2.5B+` heavy on CPU | Native PyTorch / `sdpa` | Medium (superseded by Qwen3/mxbai-v2 for code) | Medium | Low-Medium (slower than `gte-reranker`) |
| **`Qwen3-Embedding`** (`0.6B` / `4B`) | 0.6B / 4B | 32,768 | Apache 2.0 | **Excellent** (`0.6B` GGUF/ONNX + **MRL** 128–1024 dim) | **Excellent** (`bf16`/`sdpa`) | Stage-1 instruction-steered retrieval | Stage-1 family retrieval | **Very High** (MRL coarse-to-fine all-pairs) |
| **`gte-modernbert-base` + `GTE-ModernColBERT-v1`** (PyLate) | 149M | 8,192 | Apache 2.0 | **Excellent** (149M encoder; linear $O(N)$ encode + MaxSim CPU index) | **Excellent** (`sdpa` + PyLate) | Stage-1 high-precision retrieval | Strong candidate shortlist | **Best-in-Class** (token MaxSim catches clause diffs without $O(N^2)$ cross-encoding) |
| **`BGE-M3`** (BAAI) | 568M | 8,192 | MIT | Good (ONNX; no MRL) | Native PyTorch | Stage-1 hybrid dense+sparse | Stage-1 hybrid | High (built-in lexical + dense + multi-vector) |
| **`nomic-embed-text-v2-moe`** | 475M (305M act.) | 512 | Apache 2.0 | Good (MRL; MoE routing overhead on CPU) | Native PyTorch | Stage-1 (512-ctx limit) | Stage-1 | Medium (512-ctx + MoE less ideal than ModernBERT) |
| **`Qwen3-1.7B / 4B`**, **`Gemma-3-1B / 4B`**, **`SmolLM3-3B`** | 1B–4B | 32K–128K | Apache 2.0 *(Gemma: ToU)* | GGUF `Q4_K_M` viable on CPU for 1B; **GPU-first** for 3B–4B | **Excellent** (`bf16`/`sdpa` or vLLM/llama.cpp ROCm; <10 GB VRAM) | **High for `NO_OP` vs `UPDATE` semantic-delta & uncertain-band triage** (constrained logprobs, `/no_think`) | **High** (listwise `FAM_1..K` + `UNGROUPED` prompt) | Low for full sweep; **High as Stage-3 GPU proposal filter** |

---

## 4. Top 3 Concrete Candidate Upgrades to Benchmark

All three candidates follow Plan 001's discipline: **pre-registered in Git before running**, evaluated on `dataset_v4.1` (`val_live` 164 hard pairs + CPU ONNX parity) and Plan 001 Track A (Consolidator precision) / Track B (fresh v2 blind batched fast-path with full `telemetry.py` v3 wall/tool/token accounting).

### Upgrade 1 — Modern Code-Aware Encoder Backbone: `ModernBERT-large` (395M) & `Ettin-encoder-400m` (400M) for Spec-Relation + `gte-multilingual-reranker-base` (306M) for Family Routing
- **Replaces:** `DeBERTa-v3-large` (435M) and `bge-reranker-base` (278M).
- **Deployment Target:** PyTorch `bf16` + `attn_implementation="sdpa"` on RX 7900 XTX; **mixed-precision ONNX INT8** (MHA/FFN in INT8, pooling/classifier head + LayerNorm in FP32) on CPU.
- **Hypothesis:**
  1. Heavy code/technical pretraining (2T tokens) and 8K RoPE context will improve `val_live` hard-pair discrimination over `DeBERTa-v3-large` (currently `0.699` F1 / `0.774` PR-AUC for 3-seed `T3`) without truncation on long anchored invariants.
  2. Eliminating disentangled attention will make **CPU ONNX INT8 viable without accuracy collapse**, cutting CPU pair latency from **~203 ms/pair (FP32)** to **<80 ms/pair** with `<0.02` F1 drop and `<0.02` `mean_abs_prob_diff` vs PyTorch FP32—unlocking practical CPU-only Consolidator sweeps and laptop deployment.
  3. Replacing `bge-reranker-base` with `gte-multilingual-reranker-base` (or `ettin-encoder-150m`) plus a calibrated `UNGROUPED` abstention threshold will fix `run009`'s standalone over-joining (`5/18` → matching System 2's `≥8/18`).
- **What Would Falsify It:**
  - 3-seed cluster-bootstrap `val_live` PR-AUC drops below `DeBERTa-v3-large` (`0.774`) by `>0.015` (i.e., `DeBERTa-v3`'s ELECTRA-RTD objective still wins on small `n=509` fine-tuning data), **OR**
  - Mixed-precision INT8 ONNX degrades `val_live` F1 by `>0.03` or fails to beat `120 ms/pair` p50 on CPU (8 threads).

### Upgrade 2 — Instruction-Steerable Reranker + Semantic-Delta Gate: `Qwen3-Reranker-0.6B` (CPU/GPU) & `Qwen3-Reranker-4B` / `Qwen3-1.7B` Constrained Logprob Gate (GPU)
- **Replaces / Augments:** Single-task `DeBERTa-v3` pair head (which conflates `NO_OP` with `UPDATE_EXISTING` at `P ≈ 0.95+`) and pointwise `bge-reranker-base`.
- **Deployment Target:** `Qwen3-Reranker-0.6B` via `llama.cpp` `Q4_K_M` / ONNX INT8 on CPU (and `bf16` on RX 7900 XTX); `Qwen3-Reranker-4B` or LoRA-tuned `Qwen3-1.7B` (`/no_think`, constrained `{NO_OP, UPDATE, DISTINCT}` logprobs + split-conformal calibration) on RX 7900 XTX.
- **Hypothesis:**
  1. Adding a deterministic `<0.1 ms` normalized-diff check followed by **instruction-steered `Qwen3-Reranker-0.6B/4B`** (or constrained 3-way logprob scoring on `Qwen3-1.7B`) will cleanly separate **paraphrased unchanged haystack items (`SKIP_DUPLICATE` / `NO_OP`)** from **substantive invariant revisions (`UPDATE_EXISTING`)**, driving Track B false-action rate on unchanged items near zero without dropping changed-item recall.
  2. For family grouping, scoring all top-5 candidate families together with an explicit `UNGROUPED` choice (inspired by Jina v3's listwise paradigm, built on Apache-2.0 `Qwen3`) will cut false family joins without sacrificing existing-family recall (`12–13/13`).
  3. On CPU, `Qwen3-Reranker-0.6B` (`Q4_K_M`, 0.37 GB) will maintain within `0.5%` of FP16 F1 while matching or beating `DeBERTa-v3` FP32 latency.
- **What Would Falsify It:**
  - Zero-shot or LoRA-tuned `Qwen3-Reranker-0.6B` underperforms fine-tuned `DeBERTa-v3-large` / `ModernBERT-large` on `val_live` PR-AUC by `>0.03`, **OR**
  - Constrained logprob probabilities exhibit severe overconfidence/polarization (failing calibration so that a `≤2%` false-skip conformal band escalates `>70%` of items to System 2, erasing Track B token/wall-time savings), **OR**
  - Adding the neural semantic-delta check fails to beat **deterministic `A2 + normalized diff`** on Track B unchanged-item false-action rate and net wall time.

### Upgrade 3 — Late-Interaction & Matryoshka Stage-1 Retriever for Whole-Memory Consolidation: `lightonai/GTE-ModernColBERT-v1` (PyLate, 149M) vs. `Qwen3-Embedding-0.6B` (MRL)
- **Replaces:** `BAAI/bge-large-en-v1.5` (335M, single-vector 512-ctx cosine retrieval, `val_live` PR-AUC `0.443`).
- **Deployment Target:** CPU or ROCm 6.4 (`sentence-transformers` + `PyLate` PLAID/HNSW index for `GTE-ModernColBERT-v1`; Matryoshka 128→1024-dim funnel for `Qwen3-Embedding-0.6B`).
- **Hypothesis:**
  1. Single-vector cosine similarity fails in the `0.75–0.90` band because shared filenames and domain vocabulary dominate one pooled vector. **Token-level MaxSim (`GTE-ModernColBERT-v1`)** and **instruction-steered Matryoshka embeddings (`Qwen3-Embedding-0.6B`)** will raise Stage-1 hard-pair PR-AUC substantially above `bge-large-en-v1.5`'s `0.443` and increase top-$K$ cross-file collision recall in Track A.
  2. Encoding an entire live memory repository once ($O(N)$) and running MaxSim / 128-dim MRL pre-filtering before the Stage-2 pair classifier will cut total **Track A Consolidator CPU sweep wall time by ≥5×** while raising top-50 cross-file duplicate proposal precision.
- **What Would Falsify It:**
  - Neither `GTE-ModernColBERT-v1` nor `Qwen3-Embedding-0.6B` beats `bge-large-en-v1.5` on `val_live` PR-AUC (`0.443`) by at least `+0.05` or improves Recall@10 on historical cross-file `impact(files)` misses (Plan 001 Phase 1), **OR**
  - Multi-vector token index memory/latency overhead on CPU exceeds the cross-encoder compute it saves on repositories of 500–2,000 invariants.

---

## References & Verified Sources

### Dual-Process Routing, Cascades, Abstention & System-One Primitives
- Ong et al. (ICLR 2025). *RouteLLM: Learning to Route LLMs with Preference Data.* [arXiv:2406.18665](https://arxiv.org/abs/2406.18665)
- Chen et al. (2023). *FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance.* [arXiv:2305.05176](https://arxiv.org/abs/2305.05176)
- Ding et al. (2024). *Hybrid LLM: Cost-Efficient and Quality-Aware Query Routing.* [arXiv:2404.14618](https://arxiv.org/abs/2404.14618)
- Madaan, Aggarwal et al. (NeurIPS 2024). *AutoMix: Automatically Mixing Language Models.* [arXiv:2310.12963](https://arxiv.org/abs/2310.12963)
- Dekoninck et al. (2024/2025). *A Unified Approach to Routing and Cascading for LLMs.* [arXiv:2410.10347](https://arxiv.org/abs/2410.10347)
- Abbasi-Yadkori et al. (2024). *Mitigating LLM Hallucinations via Conformal Abstention.* [arXiv:2405.01563](https://arxiv.org/abs/2405.01563)
- Zellinger, Liu & Thomson (2025). *Cost-Saving LLM Cascades with Early Abstention.* [arXiv:2502.09054](https://arxiv.org/abs/2502.09054)
- *Routing, Cascades, and User Choice for LLMs* (2026). [arXiv:2602.09902](https://arxiv.org/abs/2602.09902)
- TypeSafe AI (Sep 2026). *Jev — System One Models & Programmable Typed Judgments (RLCD).* [https://typesafe.ai/](https://typesafe.ai/)
- Dinzinger, Dastidar & Granitzer (Oct 2026). *System One Models Are Not Better Rerankers.* [arXiv:2610.32318](https://arxiv.org/abs/2610.32318)

### Modern Encoders, Rerankers, Bi-Encoders & Late Interaction
- Microsoft Research (2021). *DeBERTaV3: Improving DeBERTa using ELECTRA-Style Pre-Training with Gradient-Disentangled Embedding Sharing.* [arXiv:2111.09543](https://arxiv.org/abs/2111.09543)
- Answer.AI & LightOn (Dec 2024). *Smarter, Better, Faster, Longer: A Modern Bidirectional Encoder for Fast, Memory Efficient, and Long Context Finetuning and Inference (ModernBERT).* [arXiv:2412.13663](https://arxiv.org/abs/2412.13663) · [HF `answerdotai/ModernBERT-large`](https://huggingface.co/answerdotai/ModernBERT-large)
- JHU-CLSP (July 2025). *Seq vs Seq: An Open Suite of Paired Encoders and Decoders (Ettin).* [arXiv:2507.11412](https://arxiv.org/abs/2507.11412) · [GitHub `JHU-CLSP/ettin-encoder-vs-decoder`](https://github.com/JHU-CLSP/ettin-encoder-vs-decoder)
- Mila / Polytechnique Montréal / Cornell (Feb 2025). *NeoBERT: A Next-Generation BERT.* [arXiv:2502.19587](https://arxiv.org/abs/2502.19587)
- EuroBERT Consortium (Mar 2025). *EuroBERT: Scaling Multilingual Encoders for European Languages.* [arXiv:2503.05500](https://arxiv.org/abs/2503.05500)
- Qwen Team (June 2025). *Qwen3 Embedding: Advancing Text Embedding and Reranking Through Foundation Models.* [arXiv:2506.05176](https://arxiv.org/abs/2506.05176) · [HF `Qwen/Qwen3-Reranker-0.6B`](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B)
- Mixedbread AI (Mar 2025). *mxbai-rerank-v2 (`base-v2` 0.5B / `large-v2` 1.5B).* [HF `mixedbread-ai/mxbai-rerank-base-v2`](https://huggingface.co/mixedbread-ai/mxbai-rerank-base-v2)
- Alibaba Tongyi Lab (July 2024). *mGTE: Generalized Long-Context Text Representation and Reranking Models for Multilingual Text Retrieval.* [arXiv:2407.19669](https://arxiv.org/abs/2407.19669) · [HF `Alibaba-NLP/gte-multilingual-reranker-base`](https://huggingface.co/Alibaba-NLP/gte-multilingual-reranker-base)
- Jina AI (Sep/Oct 2025). *jina-reranker-v3: Last but Not Late Interaction for Listwise Document Reranking.* [arXiv:2509.25085](https://arxiv.org/abs/2509.25085)
- BAAI (Feb 2024). *M3-Embedding: Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation (BGE-M3).* [arXiv:2402.03216](https://arxiv.org/abs/2402.03216)
- Nomic AI (Feb 2025). *Training Sparse Mixture Of Experts Text Embedding Models (`nomic-embed-text-v2-moe`).* [arXiv:2502.07972](https://arxiv.org/abs/2502.07972)
- *Matryoshka Representation Learning* (2022). [arXiv:2205.13147](https://arxiv.org/abs/2205.13147)
- *ColBERTv2: Effective and Efficient Retrieval via Lightweight Late Interaction* (2021/2022). [arXiv:2112.01488](https://arxiv.org/abs/2112.01488)
- LightOn (Aug 2025). *PyLate: Flexible Training and Retrieval for Late Interaction Models.* [arXiv:2508.03555](https://arxiv.org/abs/2508.03555) · [HF `lightonai/GTE-ModernColBERT-v1`](https://huggingface.co/lightonai/GTE-ModernColBERT-v1)

### Small Generative Models (`0.5B–4B`)
- Qwen Team (Apr/May 2025). *Qwen3 Technical Report.* [arXiv:2505.09388](https://arxiv.org/abs/2505.09388)
- Gemma Team (Mar 2025). *Gemma 3 Technical Report.* [arXiv:2503.19786](https://arxiv.org/abs/2503.19786)
- HuggingFaceTB (Feb 2025). *SmolLM2: When Smol Goes Big — Data-Centric Training of a Small Language Model.* [arXiv:2502.02737](https://arxiv.org/abs/2502.02737)
- HuggingFaceTB (July 2025). *SmolLM3-3B.* [HF `HuggingFaceTB/SmolLM3-3B`](https://huggingface.co/HuggingFaceTB/SmolLM3-3B)
