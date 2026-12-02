# AGENTS.md — Experiment Discipline & Standing Rules (`decision-model`)

> **Scope:** Applies to every agent working inside `~/projects/agents-remember-system1/`.
> **Workspace safety:** All memory repos (`ar-agents-remember`, `ar-rh-proof-skeleton`) are **100% READ-ONLY**. Never modify, commit, checkout, or clean them; always export isolated snapshots via `git archive <ref> knowledge onboarding` into the current run folder.

---

## 1. Postmortem: Everything That Went Wrong on 2026-12-01

An independent cold review + a clean blind re-run exposed **10 concrete failures** in our first day of experiments. Never repeat any of them:

1. **Inconsistent / generous counting in summary tables:**
   - *What happened:* Phase B2 reported `19/19` for System-1 arms by generously crediting `CAP-L1-2` (`UPDATE INV-Z17EHY` instead of historical `MINT_NEW`), while scoring DeepSeek Control strictly (`16/19`) and `flash_lite` Control inconsistently (`12/19` by mixing a family miss into an action+target column when strict was `13/19`).
   - *Rule instead:* **One single strict deterministic scorer** computes every cell from raw JSONs. Never hand-edit or hand-sum scoreboard tables. Any alternative curation judgment (e.g., superseding a real historical contradiction instead of minting) MUST be reported in a **separate column**, never folded into strict history match.
2. **Mixing phases & extrapolating unmeasured cells:**
   - *What happened:* Earlier `phase_b2_summary.md` copied Gemini `flash` rows from Phase A (`System 1 v2`) and Phase B1 (pre-`shared_files` fix) into the Phase B2 table — and wrote `19/19` for `flash` Control even though **no `flash` Control run existed for `BUG-L62`**.
   - *Rule instead:* **Every row in a comparison table must come from the exact same run folder, prompt version, System-1 snapshot, and harness.** Never extrapolate or import cells across runs.
3. **Overclaiming `"ALL ✅"` and substring `in reason` scoring:**
   - *What happened:* `flash_lite + S1` caught only `2/3` stale `BUG-L62` invariants (missed `INV-ZJ2JX8`), yet the table said `"ALL ✅"`. Also, `scoring.py` credited stale catches via substring match (`inv_id in reasoning`), not structured disposition fields.
   - *Rule instead:* **Zero substring `in reason` scoring.** Score strictly on structured JSON fields (`action`, `target_inv_id`, `secondary_target_inv_ids`, `family_id`). Generate every status badge programmatically from the JSON.
4. **Prompt asymmetry favoring Arm B:**
   - *What happened:* In Phase B2, only Arm B's prompt included *"Override System 1 whenever a flagged neighbor is actually a distinct coexisting rule (e.g. a different config key, parameter, actor, or branch)"*, directly priming Arm B for `D3`/`D5` traps while Arm A lacked that rule.
   - *Rule instead:* **Control and Treatment prompts must be word-for-word identical** on instructions, coexistence rubric, family rules, and output schema. Arm B may add **only** the System-1 output block plus one neutral disclosure line (*"Unverified System-1 preflight hints are attached below; verify against the snapshot files before deciding."*). Record SHA-256 hashes of both prompt templates in `MANIFEST.json`.
5. **Dev-set leakage presented as blind validation:**
   - *What happened:* `AR-Spec-Relation-v3.1` and the tiered `shared_files` retrieval gate were iterated *after* inspecting `DUMMY-6` (`D3`) and `CAP-L1` (`INV-Z17EHY`), then re-tested on `DUMMY-6` and `CAP-L1`.
   - *Rule instead:* **Maintain a strict wall between `DEV` sets and `BLIND` test sets.** Once you inspect error traces on a suite (`DUMMY-6`, `CAP-L1`, `BUG-L62`, `DEP-L8`, `TEMPORAL-12`), that suite is **permanently `DEV`** and may NEVER be claimed as blind again. Blind evaluation requires untouched commits (ideally temporally after training cutoff `071b9d0b744b`) selected *before* running System 1 and scored with System 1 frozen.
6. **Cherry-picking token/tool savings from a subset of suites & ignoring cache vs uncached tokens:**
   - *What happened:* Highlighted `-44% / -46%` DeepSeek token savings from `CAP-L1` and `BUG-L62` while omitting `DUMMY-6` (which went *up* `843K → 1.43M` and `25 → 42` tool calls), and did not lead with **uncached `input + output`** (`310K → 308K`, flat `-0.6%`) or wall-clock time (`+29.8%` slower).
   - *Rule instead:* **Always lead with full-suite aggregate metrics first**, separating `uncached_input`, `output`, `uncached_in_plus_out`, `cache_read`, `total_tokens`, `tool_calls`, and `wall_time_sec` (including System-1 preflight time!). Per-suite breakdowns go second.
7. **Single runs (`n = 1`) treated as stable signal:**
   - *What happened:* Early A/B runs used `n = 1`. When we ran `n = 3` on `flash_lite` in `clean_blind_eval`, run-to-run variance was `[15, 18, 15]/18` and `[14, 16, 15]/18` — big enough to swallow a 1–2 item delta!
   - *Rule instead:* **Minimum `n = 3` repeats for `flash_lite`** (cheap and fast!), minimum `n = 2` for `flash` / DeepSeek (or larger case counts `>= 20` items). Always report all individual run scores alongside the mean (`mean [r1, r2, r3]`).
8. **Overconfident / unwarned raw reports left in folder:**
   - *What happened:* `ar_memory_nli_decisions_report.md` carried raw `"Flagged Contradictions"` / `"Confirmed True Duplicates"` headings despite ~95%+ false positives; chat text vs saved `.md` drifted.
   - *Rule instead:* Every report is **generated directly by code** from its run's `results.json` and includes upfront scope/caveat headers. Never report a number in chat that is not verbatim in that run's `REPORT.md`.
9. **Assuming quantization works without parity checks:**
   - *What happened:* Expected DeBERTa-v3-large Dynamic INT8 to shrink to `~430 MB` and speed up CPU `3–4×`. In reality, Dynamic INT8 collapsed DeBERTa-v3-large to `0–12%` agreement due to disentangled-attention activation outliers, and Weight-Only 8-bit (`MatMulNBits`) preserved `100%` parity at `1,006 MB` (`4.51 s/query` CPU vs `3.22 s` PyTorch CPU).
   - *Rule instead:* **Never cite expected size/speed before running an empirical parity + latency benchmark.** Always verify exact logit/prediction parity on held-out real pairs.
10. **Leaking noisy low-confidence IDs into weak System-2 prompts (`flash_lite` anchoring):**
    - *What happened:* In `clean_blind_eval`, printing `Nearest neighbor: INV-XXXXXX` on `NOVEL_CLEAN` items tricked `flash_lite` into false updates on `DEP-L8` (`6.0 → 4.7 / 6`), and printing `UNGROUPED_OR_NEW: FAM-XXXXXX (P=0.02)` tricked `flash_lite` into assigning those `P=0.02–0.29` families (`13.3 → 7.3 / 16` ungrouped preserved!).
    - *Rule instead:* **Never surface raw rejected IDs (`FAM-ID` when `P` is below threshold, or `Nearest neighbor` on clean items) to a weak System-2 model.** Test every System-1 → System-2 interface change in its own clean run folder!

---

## 2. Non-Negotiable Standing Rules for Every Future Run

1. **One Immutable Folder Per Attempt (Zero Cross-Reading):**
   - Create every new experiment run via `python3 protocols/new_run.py --repo <ar|rh> --slug <short-name> --hypothesis "<one-line hypothesis>"`.
   - Directory layout:
     ```
     runs/YYYYMMDD_runNNN_<repo>_<slug>/
       MANIFEST.json        # pre-registered hypothesis, git SHAs, model hashes, split tag (DEV vs BLIND), prompt SHA-256s
       snapshots/           # read-only git-archive exports scoped ONLY to this run
       pack.json            # blind drafts + frozen System-1 preflight outputs
       raw/                 # verbatim model outputs / stream.jsonl per arm & repeat
       results.json         # strict uniform deterministic scores for every arm & repeat
       REPORT.md            # auto-generated directly from results.json (never hand-edited!)
     ```
   - **Never modify a completed run folder.** To iterate, create `runNNN+1` with a new hypothesis.
   - **Agents in a run may ONLY read `runs/<this_run>/snapshots/<suite>/knowledge/` (and `onboarding/`).** Never point an agent at another run folder or at live memory repos.
2. **Pre-Register Before Running:**
   - Write the hypothesis, exact suite list (`DEV` vs `BLIND`), model(s), repeat count `n`, and frozen System-1 version into `MANIFEST.json` *before* launching any agent.
   - Never tune thresholds or swap cases after seeing results inside a run.
3. **Current Iteration Focus (`flash_lite` first):**
   - While iterating on System 1 + its System-2 interface, run fast **`flash_lite` (`n = 3`)** controlled A/B cycles (`~90s` per full cycle!) on **`DEV` suites** to isolate one hypothesis per run (e.g., suppressing low-confidence IDs, tightening family thresholds, fixing Stage-1 rename recall).
   - Only after a clear, reproducible `DEV` win (`n = 3`) across **both** accuracy AND ungrouped-preservation AND latency, promote the frozen candidate to a **brand-new untouched `BLIND` run** (both `ar-agents-remember` and `ar-rh-proof-skeleton`) and optionally re-test `flash` + `deepseek-v4.1-flash`.
4. **Honesty Check Before Reporting:**
   - Every report must explicitly answer:
     1. Exact case count, commit SHAs, and whether suites are `DEV`, `S2-BLIND/S1-SEEN`, or strictly `S1+S2-BLIND` (0% training/relabel overlap, post-cutoff or verified unseen repo).
     2. Uniform strict Action+Target (`mean [r1..rn]` + paired item-level flips / CI when `n >= 5`), Updates, Mints, Existing Families (after normalizing `FAM-[A-Z0-9]{6}` / `INV-[A-Z0-9]{6}` filenames so neither arm is penalized for path formatting), **Ungrouped Preserved** (requiring `family_action == "UNGROUPED"` AND `family_id is None`), `secondary_target_inv_ids` recall/validity, and Retired/Hallucinated ID violations.
     3. Total wall-clock time (including System-1 preflight, clearly labeled GPU vs CPU and measured at equal arm concurrency — never overlapping runs), tool calls, exit codes, and (where available) uncached `in+out` vs `cache_read` vs total tokens across **all suites combined**.
     4. Every single regression — never bury a regression in a footnote.
5. **Maintain `DECISION_LOG.md` (Append-Only, Timestamped):**
   - Record every modeling, dataset, protocol, scorer, surface, or promotion decision in `DECISION_LOG.md` (`DM-NNN` — `YYYY-MM-DD HH:MM CET`) with status (`Executed`, `Superseded`, `Corrected`, `Proposed`) and relative artifact links. Never erase prior entries; supersede them explicitly so the full history is auditable once exported to GitHub.
6. **Archive Reviews in `reviews/`:**
   - Keep all external and peer-Architect reviews organized under `reviews/`:
     - `reviews/runs/roundN/<reviewer>.md` (e.g., `grok.md`)
     - `reviews/code/roundN/<seat>.md` (e.g., `opus.md`, `deepseek.md`, `riemann.md`, `neon.md`)
     - `reviews/documentation/roundN/<seat>.md` (documentation / README review rounds)
     - `reviews/drafts/<task-version>/<seat>.md` (task & plan draft reviews, e.g., `001-plan-v3/opus.md`)
     - `reviews/datasets/dataset_v4/roundN/<seat>.md` (dataset relabeling audit rounds until all seats are `SATISFIED`).
7. **No Local Home Paths in Tracked Files (Prefer Repo- & Sibling-Relative Paths):**
   - Never commit hardcoded local user home paths (`/home/<user>/` or `/Users/<user>/`) in code, configs, manifests, logs, or docs.
   - In Python scripts and configs, prefer **repo-relative paths** (`datasets/...`, `models/...`) and **sibling-relative paths** (`Path(__file__).resolve().parents[N] / "ar-coordination/..."` or `../ar-coordination/...`) rather than assuming `~/projects/`, so anyone cloning this repo beside `ar-coordination` can run scripts out of the box.
   - Enforced locally by `.git/hooks/pre-commit` (which blocks commits containing local home paths) and the gitignored helper `tools/local_scrub_paths.py --fix`.

---

## Directory Ownership Layout

Every file inside `~/projects/agents-remember-system1/` belongs in one clear home:

- `tasks/` — versioned strategy plans & revisions (`NNN-plan-vM-<slug>.md`)
- `research/` — cited System-1 literature surveys, model matrices, calibration & tooling playbooks
- `src/preflight/` — active System-1 inference engines (`curator_preflight_v41.py`, `curator_preflight_v2.py`, `curator_preflight_onnx.py`)
- `src/training/` — active model training & data-mining code
- `src/export/` — model export (`fp16`, ONNX) & CPU/GPU hardware benchmarks
- `src/eval/` — run scaffolding (`new_run.py`), shared strict scorer, & ancestry leakage checker
- `protocols/` — repeatable Markdown evaluation protocols (`protocol_ar.md`, `protocol_rh.md`)
- `datasets/` — versioned immutable datasets (`dataset_v3/`, `dataset_v4/`, `holdouts/`)
- `runs/` — isolated immutable A/B experiment folders (`YYYYMMDD_runNNN_<repo>_<slug>/`)
- `reviews/` — external & peer-Architect reviews (`runs/roundN/`, `code/roundN/`, `documentation/roundN/`, `drafts/<task-version>/`, `datasets/<ver>/`)
- `reports/` — standalone model training (`reports/training/`) & hardware benchmark (`reports/benchmarks/`) reports
- `models/`, `models_export/`, `cache/` — heavy weights, exports, & `.npz` caches (gitignored)
- `archive/` — superseded early Phase A/B/C harnesses, old scripts, & early scratchpads (never mixed with active runs)
