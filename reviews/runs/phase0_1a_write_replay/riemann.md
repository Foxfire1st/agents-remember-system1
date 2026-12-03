# Cold Audit — Plan 002 Phase 0 Option 1a (`2c24a27`) & `FEA-R06` Draft — Riemann Architect

- **Reviewer:** Riemann Architect (`98c9ab3e-ab72-448c-b7d0-614a8b8a127e`)
- **Date:** `2026-12-03`
- **Audited Artifacts (`2c24a27`, 6/6 write-enabled `gemini-4-neon-high` runs, 5/6 `evaluate_leaf_gate == pass`):**
  - `protocols/pre_registration_phase0_1a.md`, `protocols/phase0_1a_slice.json`
  - `src/eval/run_phase0_1a_write_eval.py` (`v1.1`)
  - `reports/phase0_1a/phase0_1a_write_replay_report.{md,json}`
  - Raw stream logs under `runs/20261203_phase0_1a_neon_write/raw/*.stream.jsonl`
  - `tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md` (verified directly against `agents-remember @ 1e01b7e9a`)
- **Verdict:** **`AGREE WITH CONDITIONS`** *(Proceed to Plan 002 **Phase 1** data/tokenizer work tonight; fix 3 real classifier bugs offline in `v1.2` before publishing the permanent Option 1a report, and prioritize **`FEA-R06`** first as an even bigger zero-ML win!)*

---

## 1. Forensic Audit of Methodology, Arithmetic & `classify_write_eval_tool`

### Verified Clean
- **Real write-enabled closure & zero-burn policy:** Using the 3 already-spent Phase 0 leaves (`261125-DEP-L21`, `261128-LRL-L3`, `261112-BUG-L76`) burns `0` fresh Phase 3 leaves. Real `evaluate_leaf_gate` verification (`5/6` full pass, `0` boundary warnings across all 6 runs, `8/8` `AFFECTED` TP with `0` FN on closed runs) and `6eb7eb6` pre-registration before execution are clean.

### Critical Catch — 3 Classifier Bugs Materially Inflated `triageA` (`49.2%`) and Undercounted `gates` (`24.6%`)
Forensic inspection of every slow (`>= 5s`) `triage`-labeled tool call across the 5 closed `.stream.jsonl` files uncovered **three concrete misclassification bugs** in `run_phase0_1a_write_eval.py:162-204`:

1. **Bug 1 — Chained `--help` checked BEFORE `knowledge-validate` (`L164`):**
   - `if " --help" in cmd_l: return "triage", False, "ar_help"` short-circuits before checking `knowledge-validate`.
   - In `261128-LRL-L3 rep2`, two `~40s` `knowledge-validate` gate runs (`t=153.9s [40.4s]`, `t=199.6s [38.7s]`) — and `t=297.2s [41.4s]` in `BUG-L76 rep1` — were chained with `--help` and misclassified as `triage (ar_help)`.
2. **Bug 2 — `is_ar_cli` regex misses Python `subprocess.run(["agents-remember", "knowledge-validate", ...])` (`L162`):**
   - `r"(^|[\s;&|/])agents-remember\s+"` never matches quoted list arguments inside `subprocess.run(...)`.
   - In `261128-LRL-L3 rep2`, **five** `~36s` `knowledge-validate` gate runs (`t=244.8s, 294.2s, 364.7s, 412.3s, 968.3s` = **`180.5s` of pure gate time**) fell through to `triage (script_read_inspect)`. *(Note: 6 of those `knowledge-validate` calls also ran BEFORE first write, artificially inflating `TTFW B = 493.8s` on `LRL-L3 rep2`!)*
3. **Bug 3 — `agy` stream-json truncates `CommandLine` at `~500` chars (`…`), hiding heredoc writes & CLI calls:**
   - Multi-line Python heredocs mutating `handoff.json` / `memory_repo/onboarding/*.json` and invoking `knowledge-ingest`/`knowledge-validate` at the bottom (`BUG-L76 rep2`: `t=1155.2s [36.1s]`, `t=1392.9s [35.2s]`, `t=1635.7s [42.9s]`; `LRL-L3 rep2`: `t=1049.3s [37.3s]`) had their `write`/`dump`/`subprocess` tail truncated with `…`, missing `_WRITE_SHELL_RE` and misclassifying **`~150s+` of authoring/gate work** as `triage (script_read_inspect)`.
   - Additionally, in `BUG-L76 rep2` (`t=649s–792s`), multiple post-first-write `read_file`/`grep` calls inspected AR's own CLI/writer source (`cli/memory_citations.py`, `runtime_config.py`, `weakness_authoring.py`, `deferrals.py`) to debug authoring schemas rather than triaging the leaf diff.

### Recomputed True Phase Breakdown (Offline Re-Parse of the Exact Same 5 Closed `.stream.jsonl` Files)

| Phase (`5` fully-closed runs, `5,323.8s` E2E) | Reported `2c24a27` (`v1.1`) | Fix Bugs 1–2 (Subprocess/Chained `validate`) | Fix Bugs 1–3 (+ Truncated Heredoc Mutators) |
| :--- | ---: | ---: | ---: |
| **Bundle build (`FEA-R05`)** | `1.1%` (`58.0s`) | `1.1%` (`58.0s`) | `1.1%` (`58.0s`) |
| **Triage (Def A — pooled / median)** | `49.2%` / `49.1%` | **`32.2%`** / **`34.7%`** | **`26.2%`** / **`30.8%`** |
| **Triage pre-first-write (`preFW`)** | `28.7%` | `19.6%` | **`13.7%`** |
| **Triage (Def B — TTFW pooled)** | `39.6%` | `39.6%` *(incl. pre-write `validate`)* | **`27.1%`** |
| **Authoring** | `25.1%` (`1,336.7s`) | `25.1%` | **`31.1%`** |
| **Gates (`validate`, `worklist`, dry-runs)** | `24.6%` (`1,310.0s`) | **`41.6%`** (`2,216s`) | **`41.6%`** (`2,216s`) |

- **Per-run `triageA` after Bugs 1–3 fix:** `BUG-L76 rep2`: `30.8%` (down from `62.2%`), `DEP-L21 rep1`: `31.5%`, `DEP-L21 rep2`: `35.2%`, `LRL-L3 rep1`: `23.9%`, `LRL-L3 rep2`: `13.6%` (down from `49.1%`, while `gates` jumped from `19.5%` to `50.1%`!).

---

## 2. Gate Verdict & Plan 002 Phase 1 Readiness

- **Does `PASS_CLEAR` still hold after fixing all 3 bugs? YES — narrowly today (`26.2%` pooled / `30.8%` median `>= 25%`), and decisively (`~39%–47%`) once `FEA-R06` cuts gate latency `~5–6×`!**
  - Today, **`gates` (`41.6%`, `2,216s`) is actually the #1 Curator wall-time bottleneck** — larger than both `authoring` (`31.1%`) and `triage` (`26.2%–32.2%`).
  - Once `FEA-R06` cuts `2,216s` of `knowledge-validate`/`knowledge-ingest` down to `~500s`, total E2E wall shrinks from `5,324s` to `~3,600s`, pushing `triage` (`~1,400–1,700s`) up to **`~39%–47%`** of post-`FEA-R06` E2E wall time — giving Plan 002 real headroom to clear its `>= 20%` net Phase 3 E2E bar!
- **Decision (`AGREE WITH CONDITIONS`):**
  1. **Go ahead with Plan 002 Phase 1 tonight** (`datasets/upstream_hunk_v1/` builder + Task 2 `author`+`attach` reconstruction + native tokenizer audit + `pre_registration_plan002.md` — zero wasted effort, strictly CPU/data hygiene).
  2. **Condition 1 (Pre-publication report fix — 10 min, zero LLM re-runs):** Ship `run_phase0_1a_write_eval/v1.2` fixing Bugs 1–3 (check AR subcommands anywhere in `cmd` before `--help`, catch `subprocess.run` invocations, and classify truncated `…` mutating heredocs as `authoring`) and re-parse the 6 existing `.stream.jsonl` files offline so `phase0_1a_write_replay_report.{md,json}` preserves the honest `~26%–32%` triage / `~41.6%` gates split.
  3. **Condition 2 (Sequence `FEA-R06` before Phase 3 E2E benchmarking):** Present `FEA-R06` to the Developer in the morning and land it before Phase 3 E2E runs; otherwise `41.6%` slow-gate overhead makes any `>= 20%` net E2E triage win artificially hard to hit (and `FEA-R06` alone delivers a free `~30%–35%` E2E speedup across all AR repos!).

---

## 3. Quick Verification of `tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md`

- **Verdict: STRONG `AGREE` — Immediate #1 Zero-ML Product Win to Present in the Morning!**
  - Independently verified `language_cache.py:37,75` (`sys_tags()` re-enumerated on every `select_platform_wheel` call) and `language_set.py:161,166` (`compile_query` called fresh with zero memoization) in `agents-remember @ 1e01b7e9a`.
  - Combined with our Option 1a finding that `gates` is **`41.6%`** of real Neon Curator wall time (not `24.6%`), a `44.5s → ~7s` speedup on `knowledge-validate` / `knowledge-ingest` is a massive, zero-ML, zero-schema-change win for every AR repository (including `ar-rh-proof-skeleton`).
- **3 tiny code-accuracy fixes to apply to the draft before showing the Developer:**
  1. **Exact symbol name (§1.3 & §2.3):** `extents.definitions_scope()` (`extents.py:65-75`) does not exist — the actual context manager is singular **`extents.definition_scope()`** at **`memory_quality/style/citations/extents.py:58-75`** (which also enters `grammars.parsing_scope()` automatically!).
  2. **Exact file path (§1.4):** `memory_quality/anchor_content.py:29` → actual path is **`models/knowledge_files/anchor_content.py:29`**.
  3. **Cache-key safety in `language_set.py` (§2.2):** Do **not** key compiled-query memoization by raw `id(language)` (Python can reuse `id()` after GC); cache on the immutable `LanguageProvider` instance or via a `WeakKeyDictionary` / `(language, query_text)` tuple keyed by the live `Language` object itself.
