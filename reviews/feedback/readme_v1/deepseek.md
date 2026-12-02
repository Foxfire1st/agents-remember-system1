# README review — DeepSeek

**Verdict: `CHANGES_REQUESTED`.** The rewrite has the right shape and voice — it reads like a lab notebook rather than a directory dump — but several headline claims are materially stronger than the underlying artifacts, and one internal contradiction undermines the “honest results” promise. Fix the factual points below and this is a strong public front page.

Scope: `README.md` at `5d18de5`, plus `tasks/001-plan-v1-fastpath-and-consolidator.md`; read-only. I checked the claims against `datasets/dataset_v4.1/all_records.json`, `runs/20261202_run009_s1_isolated_telemetry_hydrogen/{REPORT.md,MANIFEST.json,telemetry.json}`, `v41_stage1_unbiased_ci.json`, `v41_stage1_ablations.md`, `v41_cpu_onnx_benchmark.json`, `family_router_v2_efc680322.json`, `protocols/registry/dev_inspected_registry.json`, `DECISION_LOG.md`, and `telemetry.py` v3.

## 1. Human readability & flow

### What works
- The opening names the problem before the architecture. A first-time reader knows why the project exists by paragraph three.
- `System 1` / `System 2` are introduced cleanly, and the Mermaid diagram matches the prose.
- “What Didn't Work” is the best section: it reports the `run007`/`run008` null, the `run009` fast-path result, and the roadmap consequence in one place.
- The “no hidden regressions” framing is exactly the right promise for this audience. The problem is that the text does not yet meet its own promise in two places.

### First-time-reader problems
1. **The Quickstart is not runnable from a fresh clone.** It assumes `.venv-rocm`, `agy`, `sentence-transformers`, and the five checkpoints under `models/`; the README says `models/` is gitignored but gives no download path or setup command. A reader cannot reproduce even `verify_scorer_determinism.py` without already having the private environment. Either add a prerequisites block and a weights link, or label the section “Maintainer quickstart” and state that the lab artifacts are private.
2. **The `run009` table is wide and mixes measured arms with a model.** The `Counterfactual Fast-Path` row is a counterfactual calculation, not an executed arm; it sits in the same table as `A1`/`B1` with a dash in `ungrouped`. Add a one-line note above the table: “A1/B1 are measured; the counterfactual row is recomputed from the same runs.”
3. **The `4/6 ... difflib` sentence is too dense for the section it lives in.** It is a forensic finding that needs its own short paragraph or a link to `DECISION_LOG` DM-029; as one bullet it reads as an unsupported aside. It is also not quite the finding in DM-029 (see F7).
4. **The roadmap and the results section disagree about DEV status.** The results section calls the 35 items “DEV”; the roadmap says to “Register all 35 v1 items permanently as DEV.” A reader will notice that the future task is already described as done.
5. **The Active Roadmap is four dense paragraphs.** It is readable, but the move from “measure the ceiling” to “tighten guardrails” to “fix S1” to “build the Consolidator” is easier to follow as a numbered list with one sentence per step.

## 2. Factual & methodological findings

### Blocking — fix before publishing

**F1. “973 audited pairs” is not true; 745 of the 973 records are audited.**
`all_records.json` has `973` rows, `745` with `audited: true`, `228` with `audited: false`; the 228 are `199` train and `29` `val_hist`. All `438` negatives are audited, but the dataset as a whole is not. The headline and the section title (“`973` audited pairs”) overstate coverage.
**Edit:** “`973`-pair dataset (`745` audited: `509` train, `72/101` `val_hist`, `164/164` `val_live`; all `438` negatives audited).”

**F2. “35 DEV items” is premature; `run009`'s own manifest marks the run `BLIND`.**
`runs/20261202_run009_s1_isolated_telemetry_hydrogen/MANIFEST.json` says `"split": "BLIND"`. `protocols/registry/dev_inspected_registry.json` contains `44` AR + `21` RH items, none of the 35 v1 hold-out items; its mtime is `03:36`, before `run009` at `07:49`. The roadmap itself says “Register all 35 v1 items permanently as DEV” as future work. So the 35 are reused blind items whose hold-out value is burned, not registered DEV items.
**Edit:** call them “the 35 re-used v1 blind items (now burned; DEV registration is roadmap step 2)”, and either update the manifest to `DEV` with a registry entry or keep it `BLIND` and stop calling the run DEV. The current state cannot support both labels.

**F3. “Pre-registered T3/T2” omits the pre-registration timing caveat.**
The T3/T2 3-seed ensembles are the pre-registered arms, and their numbers are the unbiased estimates. But `DECISION_LOG` DM-029 records that `protocols/pre_registration_gate5.md` was edited at `03:43` after the Stage 1 report at `03:32` and was not under Git version control. A reader is entitled to know that the document was not frozen before the result. Add one sentence after the table: “The pre-registration file was edited after Stage 1 to update hold-out SHAs and was not git-versioned; T3/T2 are the named 3-seed arms, but this is not a clean confirmatory test.”
Also state that the table uses the **unbiased** `v41_stage1_unbiased_ci.json` estimates; the Stage 1 report gives T3 `.7000 [.5361,.8471]` and T2 `.6905 [.5476,.8169]`, which differ from the README's `.699 [.546,.832]` / `.691 [.544,.822]`. Both are defensible, but a reader comparing the two artifacts will think one is wrong.

**F4. The human spot-check is 14 of 100, not “100%”, and the 15/17 dissent result hides two drops.**
The blind sample was `14/100` stratified pairs, with `14/14` agreement; the dissent set was `17/17` judged, `15` kept at `0` and `2` dropped to `-1`. “human spot-checked at 100% blind agreement on 14/14 stratified pairs and 15/17 dissent majority” is literally about 14 pairs but reads as if the 164-pair `val_live` set were fully human-checked.
**Edit:** “`14` of `100` stratified pairs were blind-judged (`14/14` agreement); all `17` dissent pairs were judged (`15` kept at `0`, `2` rejected to `-1`).”

**F5. “Every run reports ... tokens” contradicts the README's own earlier admission.**
`run005`–`run008` have null `tokens` and/or `tool_calls`; `run007` also has a failed first attempt in `telemetry.FAILED.json` with `227/315` HTTP `429`s. The README says this at “Earlier run005–run008 also suffered from missing token/tool telemetry,” then later says “every run reports ... tool calls, uncached + cached tokens side-by-side.” Both cannot be true.
**Edit:** “`run009` onward reports ...; `run005`–`run008` are retained as invalidated evidence and are labelled as such.” Also disclose the `run007` failed first attempt and the resumed `95` calls; “no silent regressions” is not credible without it.

**F6. The Family Router is `bge-reranker-base`, not `bge-large`.**
`reports/training/family_router_v2_efc680322.json` records `"base_model": "BAAI/bge-reranker-base"`. `bge-large` is the retrieval embedding model. The architecture bullet says `Family Router (`bge-large` + structural features)`, which a reader will take as the model identity.
**Edit:** `Family Router (`bge-reranker-base` + structural features)` and, if useful, “retrieval uses `bge-large` embeddings.”

**F7. “4/6 ... plus difflib” is not the finding in DM-029.**
DM-029 says **4 of 6 wins** were consecutive updates to one invariant (`INV-VGNZKV`, already DEV-evaluated), and **5 of 6 wins** were cases where `A2` already had the right ID and `B2` only flipped `SKIP_DUPLICATE → UPDATE_EXISTING` because it printed a deterministic `difflib` diff. The README collapses these into “4/6 ... plus deterministic difflib word spans,” which is neither count.
**Edit:** “`4/6` apparent wins were repeated updates to `INV-VGNZKV`; `5/6` were cases where `A2` already had the right ID and `B2` only flipped the decision because it printed a `difflib` word diff. On clean AR, `B2 − A2 = +0`.”

**F8. “0.000005 probability parity” should be logit parity.**
`v41_cpu_onnx_benchmark.json` says “Exact 0.000005 logit parity vs PyTorch fp32”; the INT8 row separately records `mean_abs_prob_diff 0.2081`. Calling the FP32 result “probability parity” conflates the two.
**Edit:** “ONNX FP32 preserves exact `0.000005` logit parity with PyTorch (INT8 does not: `mean_abs_prob_diff 0.2081` and F1 `0.2545`).”

**F9. “leaf-batched sessions run ~2× faster per item” has no artifact in the repo.**
I could not find a measurement for this in `runs/`, `reports/`, or `DECISION_LOG.md`. It may be a production observation, but as written it is an unlabelled number in a caveat about reproducibility.
**Edit:** remove it, or cite the production log/measurement explicitly. Do not leave a bare `~2×` in the one paragraph that promises no missing numbers.

### Smaller but worth fixing

- **`5/18 ungrouped vs System 2's 8.67`** — `A1` is `8.33`, `B1` is `8.67`. Use “`8.33–8.67`” or say “B1's `8.67`”; the current comparison uses the treated arm, not the control.
- **`run005/run006 caught 386 KB prompt truncation (missing=21/24)`** — `run005` missed `5/3`, `run006` missed `21/24`. The README names only the `21/24`; disclose both, especially because `run005`'s exit code was `0`.
- **The `run009` table omits safety.** `run009` `REPORT.md` has `A1` one hallucination and one family-consistency violation; `B1` zero of each. Add a `Safety` row/column or a sentence: “B1 removed the one A1 hallucination and the one A1 family violation.” The table currently reads as if accuracy were the only outcome.
- **`8 CPU threads`** — `export_v41_onnx_int8.py:41` does set `intra_op_num_threads = 8`, so the README is right, but the benchmark JSON does not record the thread count. Put it in the benchmark artifact if the number is going to be quoted.
- **`runs/` immutable** — `run005`–`run008` include failed or invalidated evidence; say “immutable, including failed attempts, which are marked” so the map does not imply every folder is a clean run.
- **`1,400+ memory records`** — no source in the README. Either cite the memory-repo count or soften to “the production memory repo”; it is the only number in the intro that a reader cannot check from the linked files.
- **“Every strategy and its revisions is tracked”** — grammar: “are tracked.” Small, but this is the front page.
- **The intro says “milliseconds on local GPU or CPU”** — the CPU number is `~203 ms/pair` (`202.84` p50), which is hundreds of milliseconds, not “milliseconds” in the usual low-latency sense. Say “sub-second on CPU / milliseconds on GPU” or give the p50.

## 3. Concrete edit list (priority order)

1. Replace “973 audited pairs” with “973-pair dataset; 745 audited (509 train, 72/101 `val_hist`, 164/164 `val_live`; all 438 negatives).”
2. Replace “35 DEV items” with “35 re-used v1 blind items (burned; pending DEV registration)” and fix the `run009` manifest/report label, or register them and update the registry.
3. Add the pre-registration timing caveat and the “unbiased `v41_stage1_unbiased_ci.json`” source to the T3/T2/T5 table.
4. Replace the human-audit sentence with “14 of 100 blind-judged, 14/14 agreement; 15/17 dissent kept at 0, 2 rejected to -1.”
5. Replace “every run reports ... tokens” with “run009 onward; run005–run008 are retained as invalidated evidence,” and add the `run007` 429/resume note.
6. Change `Family Router (`bge-large` ...)` to `bge-reranker-base`.
7. Change “probability parity” to “logit parity”; add the INT8 `mean_abs_prob_diff 0.2081`.
8. Replace the `4/6 ... plus difflib` sentence with the exact DM-029 split: 4/6 `VGNZKV`, 5/6 A2-already-right + difflib, AR `+0`.
9. Add a one-line “measured vs counterfactual” note above the `run009` table.
10. Add a prerequisites block to Quickstart or label it “Maintainer quickstart”; link the checkpoint download or state that weights are private.
11. Change `8.67` to `8.33–8.67` (or “B1 8.67”).
12. Disclose `run005`'s `5/3` missing items alongside `run006`'s `21/24`.
13. Add a `Safety` row/column for `run009` (A1 1 hallucination/1 family violation; B1 0/0).
14. Fix “is tracked” → “are tracked”; consider “sub-second on CPU” for the CPU claim.

## 4. What must not be lost

The rewrite's core is right: it leads with the problem, separates the two systems, reports the negative `run007`/`run008` result, and gives the reader the next experiment. The fixes above are not a change of direction; they are the difference between a persuasive lab note and a public claim that survives a cold read. Keep the “What Didn't Work” section, the `run009` table, the `DECISION_LOG` trail, and the roadmap; tighten the numbers and add the missing caveats.
