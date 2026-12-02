# Repeatable Evaluation Protocol — `ar-rh-proof-skeleton` (`protocol_rh.md`)

Use this template for every clean **cross-domain zero-shot** A/B run against `/home/firefox/projects/ar-coordination/memory-repos/ar-rh-proof-skeleton` (Lean 4 extractor, 8-stage Riemann Hypothesis proof skeleton, VitePress site, Concept Cards, SVG gates).

> **Why this repo matters:** Zero tokens from `ar-rh-proof-skeleton` exist in System 1's training data (`ar-agents-remember` only). It tests **domain generalization** AND **small-repo behavior** (`~20–31` invariants, `4` families), where Family Router calibration and anchoring behave very differently from a 1,500-invariant / 119-family store.

---

## 1. Suite Catalog (Strict DEV vs BLIND Separation)

- **Already inspected `DEV` commits on `ar-rh-proof-skeleton`:**
  - `RH-R20a` (`f998b22`, 6 items: 2 updates + 4 mints, 2 families) — inspected in `cross_repo_rh`
  - `RH-R18` (`02aeddc`, 7 items: 3 updates + 4 mints, 3 families) — inspected in `cross_repo_rh`
  - `RH-R07-Journey` (`9a1334f`, 5 statement updates) — S1-only inspected in `cross_repo_rh`
  - `RH-R06-Stage00` (`9becc52`, 7 statement updates + 1 mint) — S1-only inspected in `cross_repo_rh`
- **Untouched / future `BLIND` reserve on `ar-rh-proof-skeleton`:**
  - Any new curation commits landing on `ar-rh-proof-skeleton` after `f998b22` (`2026-12-01`)!
  - *(For pre-`f998b22` commits not yet replayed with System 2: `9a1334f` and `9becc52` have NEVER been run with System 2, though S1-only was inspected; always tag them explicitly as `DEV-S2-FIRST` rather than pure `BLIND`.)*

---

## 2. Standard Run Folder Setup (`runs/YYYYMMDD_runNNN_rh_<slug>/`)

1. Scaffold cleanly:
   ```bash
   python3 src/eval/new_run.py --repo rh --slug <slug> --split <DEV|BLIND> --hypothesis "<one-line change>"
   ```
2. Export **isolated read-only snapshots** via `git archive <commit>~1 knowledge onboarding` strictly into `runs/<run_id>/snapshots/<suite>/`. Never point any agent at `/home/firefox/projects/ar-coordination/memory-repos/ar-rh-proof-skeleton` directly.
3. Freeze System 1 and record exact commit SHAs, model hashes, and prompt SHA-256s in `MANIFEST.json`.

---

## 3. Symmetric Prompt Contract

Identical to `protocol_ar.md`:
- Word-for-word identical instructions, coexistence rubric, family rules, and output schema in Arm A (Control) and Arm B (System 1).
- Arm B adds **only** the neutral System-1 disclosure line + structured System-1 output block.
- **No repo-specific prompt hacks** (same prompt code as `ar-agents-remember` so cross-repo results measure real generalization!).

---

## 4. Required Repeats & Small-Repo Specific Checks

- **Fast iteration tier:** `flash_lite`, **`n = 3` repeats** per suite per arm (`Control` vs `System 1`).
- **Full promotion tier:** `flash_lite` (`n = 3`), `flash` (`n = 2`), optionally `deepseek-v4.1-flash` (`n = 2`).
- **Mandatory Small-Repo Checks (specifically testing known failure modes on 4-family repos):**
  1. **Cross-boundary file anchoring check:** Does Arm B beat or match Control on existing-family accuracy (`RH-R20a` was `4/6` vs Control's `6/6` previously)?
  2. **Brand-new module (`shared_files = 0`) check:** Does Arm B avoid false `UNGROUPED` when a brand-new module genuinely belongs in one of the 4 live families?
  3. **Ungrouped preservation check:** Does Arm B still keep genuine cross-cutting utilities ungrouped (e.g., `INV-6RS2X5` in `RH-R18`)?

---

## 5. Mandatory Strict Metrics (Auto-Generated from `results.json` -> `REPORT.md`)

Same uniform strict deterministic schema as `protocol_ar.md`:
- `Strict Action+Target` (`mean [r1..rn]`), `Updates Strict`, `Mints Strict`
- `Existing Family Exact` (`mean [r1..rn]`), `Ungrouped Preserved`
- `Retired / Hallucinated ID Violations`
- `System-1-Only` Top-1 update hit, zero-FP mint clean, LOO family Top-1/Top-2
- `Mean Wall Time` (including System-1 preflight seconds) + aggregate tokens/tool calls where logged.
