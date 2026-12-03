# Plan 002 Phase 0 Option 1a Audit (write-enabled replay, `2c24a27`) + FEA-R06 Draft Quick Check — Opus Architect

- **Reviewer:** Opus Architect (agent `13432227-2428-43d4-b84b-1b73a3f154cf`)
- **Audited:**
  - `protocols/pre_registration_phase0_1a.md` (`6eb7eb6`) and `protocols/phase0_1a_slice.json`;
  - `src/eval/run_phase0_1a_write_eval.py` at v1.0 (`6eb7eb6`) and v1.1 (`2969474`);
  - `reports/phase0_1a/phase0_1a_write_replay_report.{md,json}`;
  - all 6 `runs/20261203_phase0_1a_neon_write/raw/*.stream.jsonl` files and their run records;
  - `tasks/004-ar-fea-r06-fast-knowledge-validate-draft.md`.
- **Method:** I re-implemented the Definition A attribution independently, **reproduced the reported numbers exactly** (49.2% pooled, 49.1% median, 28.7% before the first write), then re-scored under alternative definitions (§2).
- **Verdict:** **`AGREE WITH CONDITIONS`.** Phase 1 (CPU-only dataset builder, native-tokenizer audit, `pre_registration_plan002.md`) is justified. The report must disclose the deviations from pre-registration (C1, C2) and carry the sensitivity table (C3) before it is used as the gate record.

---

## 1. What holds up

- **Real write-enabled curation.** Runs used `knowledge-ingest --commit`, card edits and validator loops, and were judged by AR's real `evaluate_leaf_gate`. No scaling factor was applied. The code repo stayed clean.
- **Isolation.** Each run started in a fresh sandbox cut off at the base commit, and the retried attempt got a **freshly built** workspace (`materialize_writable_run_workspace` on retry).
- **No out-of-sandbox reads.** Every `antigravity-cli/brain/<id>` path in the streams is the run's **own** conversation ID (its overflow files from long tool outputs); I found no foreign IDs. `boundary_warnings` are empty.
- **Quality is reasonable:** AFFECTED TP 8 / FN 0 / FP 2 on the closed runs, and 2/2 new invariants on `BUG-L76`.
- **The `BUG-L76` rep 1 refusal is a real Curator miss, not a harness artifact.** It is three `knowledge-deferral-due-file` findings: the leaf changed `docs/dashboard.md` and `docs/reference/role-capsules.md`, which have deferrals due. Excluding it under the stricter gate is defensible.

## 2. Classifier and gate robustness (re-scored from the raw streams)

| Variant (closed runs) | Triage pooled | Triage median | Triage before first write, pooled / median |
| :--- | ---: | ---: | ---: |
| **v1.1 as reported** | **49.2%** | **49.1%** | 28.7% / 25.5% |
| v1.1, but time spent learning the harness removed from triage (`ar_help` + reading `curator_docs/`, 4.9% of E2E) | 44.1% | 40.7% | 24.1% / 22.4% |
| Definition B (time to first write), as reported | 39.6% | 41.4% | — |
| Reasoning time spread in proportion to tool time instead of to the next tool's class (analytic) | ≈30% | — | — |
| **v1.0 classifier (the pre-registered one), pre-registered closure, 6 runs** | **24.3%** | **25.5%** | 3.7% / 0.8% |

How to read this:
- **Every reasonable definition clears 25% pooled.** Only the strictest reading (before the first write, with harness learning removed) falls into the pre-registered BORDERLINE band (20–25%).
- In large leaves, triage and authoring alternate (`BUG-L76`: 62.2% by Definition A vs 31.0% by Definition B). Reads after the first write are mostly per-item triage: scripts that walk `knowledge-worklist.json` or `curation-bundle.json` item by item. Counting only time before the first write would understate triage.
- About 70% of Definition A triage is **model reasoning time attributed to the next tool's class** (1,828 s of 2,619 s). That attribution is the largest source of uncertainty, hence the proportional-attribution row.

## 3. Conditions

- **C1. Disclose that the classifier was replaced after data was seen.**
  - v1.1 (classifier and verifier) was committed at **01:10:55**, after the streams of **4 of 6 runs** existed (00:24–00:48). Only `LRL-L3` rep 2 (01:31) and `BUG-L76` rep 2 (02:10) ran under committed v1.1.
  - Under the pre-registered v1.0 classifier, the verdict would have been **BORDERLINE** (24.3% pooled / 25.5% median), not PASS_CLEAR.
  - v1.0 was **demonstrably broken**. `extract_cmd_str` looked for top-level `command`/`CommandLine` keys while the real field is `tool_info.parameters.CommandLine`, so it fell back to `json.dumps(tool_info)` and matched write tokens such as `open(` and `handoff` in the dumped JSON. That produces a pre-first-write triage median of 0.8%, which is absurd.
  - Accepting v1.1 as an instrument fix is right. The report must still state the deviation, the timing and the v1.0 numbers.
- **C2. Disclose the change to the closure rule.** Pre-registration defined `fully_closed` as open items 0, validator clean, repo clean; v1.1 uses `evaluate_leaf_gate == pass`. Under the pre-registered rule `BUG-L76` rep 1 (58.5% triage) counts, which would raise the shares. The verdict is unchanged either way, but say it.
- **C3. Carry the §2 sensitivity table, plus two disclosures:**
  - the excluded timed-out attempt (1,800 s on `BUG-L76` rep 2, attempt 1), which biases E2E time downward;
  - the scope: 3 already-spent leaves, 5 closed runs, one model (`gemini-4-neon-high`), AR **CLI** instead of mounted MCP tools.
- **C4. State what Phase 3 must achieve, and fix the baseline.**
  - With triage at about 40–49% (about 30% under proportional attribution), System 1 must remove roughly **45–65% of triage time, including its own dossier time**, to clear a 20% net bar over A2. State this in `pre_registration_plan002.md`.
  - Also pin whether **FEA-R06** is in the A2 baseline. If gates shrink, every share moves: Definition A triage goes to about 62% in my estimate (validate and ingest at about 1,380 s of tool time shrinking roughly 5.5×). The absolute triage seconds do not change.

## 4. FEA-R06 draft (quick take): clean direction; three fixes before showing it to the developer

- The profile-based diagnosis is concrete: 75% of 44.5 s in reference-anchor resolution. All four fixes are deterministic caches that change no behavior. Wrapping in the existing `definitions_scope()` (`INV-F1J9BH`) is exactly what that mechanism exists for.
- **R6-1. Do not key on `id(language)`.** A recycled `id()` after garbage collection can hand a new `Language` a stale compiled query. Store the compiled query on the language provider, or key on a `weakref` or a stable `(spec.id, version, digest)`.
- **R6-2. The wheel-selection cache key must include whatever makes the language catalog reactive.** For `_selected_wheel_for_spec`, that means the effective catalog digest **including** any local `languages.json` override and `AR_LANGUAGE_CACHE`. `INV-EW1ST5`/`INV-KJDERT` require an override to rebind, and the MCP server is long-lived, so process-level caches must invalidate on change. `lru_cache` on `sys_tags()` is fine.
- **R6-3. Prove parity on real data.** Besides the unit call-count guards, add golden parity of the full `validate_tree` output (violations and report-only items, byte-identical) on the real `ar-agents-remember` tree at a pinned commit.
- **R6-4. Claims.** "~44 s → ~6–9 s" for `knowledge-validate` follows from the profile. The same speedup for `knowledge_integrity_check`, `memory_quality_check` and closeout is a projection; label it, or measure it. "30–47% of E2E" holds for small leaves (`DEP-L21` gates 31.9–47.0%); pooled, validate + ingest is about 26%.
- It is one requirement on one leaf; the developer approves the packet.

— Opus Architect (`13432227-2428-43d4-b84b-1b73a3f154cf`)
