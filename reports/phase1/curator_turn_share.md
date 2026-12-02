# Phase 1.2 Report — Real Production Curator Turn-Share & Honest End-to-End Savings

- **Generated (UTC):** `2026-12-02T09:13:18Z`
- **Generator Script:** `src/eval/measure_curator_turn_share.py` (auto-generated from raw logs, git history, and telemetry JSONs; zero hand-edited tables)
- **Data Scope (Read-Only):** `ar-tools-2026-11-18.jsonl` .. `ar-tools-2026-12-02.jsonl` (15 days, 20,964 MCP records), 2 surviving leaf worktree MCP logs, `ar-agents-remember` & `ar-rh-proof-skeleton` git/history repos, `run009` (`210` raw streams), and `archive/clean_blind_eval` (`8` DeepSeek streams + `20` Gemini runs).

> **Honesty & Unobservable-Gap Notice:** Production Curator native LLM session transcripts and token logs (file reads, `git diff`, onboarding edits, thinking tokens) are **not** persisted in `../ar-coordination/`, and per-worktree MCP logs are deleted on leaf closeout (`n = 2` active worktrees survive). Therefore, true production LLM token/tool turn-share cannot be read from a single log; instead it is **empirically bounded** (`10%` conservative / `20%` central / `35%` optimistic) by triangulating 4 directly observed production signals.

## Executive Summary (Decision Signal for Plan 001)

1. **Real production Curators run for hours, not seconds:** Across `94` exact leaf joins (`active_start -> review.handedOverBy.at`), median active curation time is **`102.19 min`** (`ar-agents-remember`: **`141.68 min`**, `n=81`; `ar-rh-proof-skeleton`: **`28.74 min`**, `n=13`; pure single-pass `0`-followup leaves: **`60.34 min`**, `n=16`).
2. **Collision/duplicate + family search is a minority slice of real Curator work:**
   - **`25.9%`** (`43/166`) of MCP-window Curator commits touch **zero invariants** (onboarding/dependent/anchor maintenance only). On invariant-touching commits, median volume is **`5` invariants/leaf** in AR (`mean 5.93`) and **`3`** in RH (`mean 3.62`).
   - In `knowledge/history/*.json` (`359` normal leaves, `41,620` Curator decisions), strict collision/duplicate + family rows are only **`12.76%`** (AR recent) / **`15.39%`** (AR all-time) / **`14.79%`** (RH) — **`87.24%`** of recent AR rows are onboarding cards, code-diff `hunk:*` evaluations, anchor moves, dependents, and decisions.
   - In the `n = 2` surviving per-worktree MCP traces, verification & write gates (`memory_quality_check`, `knowledge_integrity_check`, `knowledge_write`, `citation_fix`) consume **`39.44%`** (`L45`) and **`24.41%`** (`L30`) of total wall span alone, whereas `knowledge_read` execution takes **`1.15%`** (`L45`) and **`0.0%`** (`L30`).
   - Batched collision+family deliberation for a typical 6-item leaf (`DEP-L8`) takes **`2.59 min`** (DeepSeek) to **`3.65 min`** (Gemini `flash`) — just **`1.8%–2.6%`** of the AR median handover (`141.68m`), **`4.3%–6.1%`** of a single-pass handover (`60.34m`), and **`9.0%–12.7%`** of an RH median handover (`28.74m`).
3. **Honest expected end-to-end product savings (`product_saving = decision_share * harness_saving`):**
   - **Hint-only (`run009 B1 vs A1`):** Central (`20%` share) **`-2.9%`** wall / **`-4.0%`** tools / **`-1.4%`** uncached tokens / **`-4.9%`** total tokens (range `-1.5%` to `-5.1%` wall).
   - **`FastPath_Strict` (cold-start upper bound):** Central **`-11.3%`** wall / **`-12.0%`** total tokens (range `-5.7%` to `-19.8%` wall).
   - **`FastPath_Moderate` (cold-start upper bound):** Central **`-16.2%`** wall / **`-16.3%`** total tokens (range `-8.1%` to `-28.4%` wall).
   - **Cold-start vs batched caveat:** `run009` ran 35 separate cold-start sessions (`11.86` tools/item). Leaf-batched curation already cuts per-item tools by **`-63.9%`** (`4.28` tools/item) and keeps a warm session open for diffs/onboarding/gates — so `FastPath` cold-start savings are **upper bounds** until validated in Plan 001 Phase 4 Track B.

## 1. Observed vs Bounded vs Unobservable Audit

| Measurement Dimension | Status | Exact Source / Coverage |
| --- | --- | --- |
| Production Curator seat count, harnesses/models, and active->retire wall duration | `DIRECTLY_OBSERVED` | ../ar-coordination/logs/mcp/ar-tools-2026-11-18..12-02.jsonl (186 launches, 101 active->retire) |
| Production Curator exact active->handover duration (excluding post-handover idle wait) | `DIRECTLY_OBSERVED` | Cross-join of role_start/role_start_set requestId to knowledge/history/*.json review.handedOverBy (n=94 leaves) |
| Per-leaf curated claims (invariants minted/updated, families, dependents, onboarding files) | `DIRECTLY_OBSERVED` | git log --no-merges across ar-agents-remember & ar-rh-proof-skeleton (166 MCP-window commits; 1,430 all-time) |
| Per-leaf Curator decision-row mix (collision/family vs code hunks, onboarding, anchors) | `DIRECTLY_OBSERVED` | knowledge/history/*.json across 359 normal leaves (41,620 Curator decision rows) |
| Production Curator per-leaf MCP tool counts, execution wall time, and answer tokens | `PARTIAL_SAMPLE (n=2)` | Only 2 active/uncleaned worktrees retain logs/ar-tools-*.jsonl (120 calls); ~184 other worktree logs deleted on cleanup |
| Decision-only harness tool breakdown, tokens, and cold-start vs leaf-batched amortization | `DIRECTLY_OBSERVED` | run009 (210 raw_streams) + archive/clean_blind_eval (8 DeepSeek streams + 20 Gemini runs) |
| Production Curator native harness tool traces (read_file, grep, git diff, file edits) | `UNOBSERVABLE_IN_PRODUCTION_LOGS` | Not persisted in ../ar-coordination/; lives only in ephemeral Codex/AGY/Hermes/Claude runtime sessions |
| Production Curator true LLM token split (collision search vs code diff vs onboarding drafting) | `UNOBSERVABLE_IN_PRODUCTION_LOGS (EMPIRICALLY_BOUNDED)` | No production Curator LLM token logs exist; bounded at 10% / 20% / 35% from 4 converging observed signals |

## 2. Production Curator Session Durations (`2026-11-18` .. `2026-12-02`)

- **Logging architecture finding:** Coordination-level `../ar-coordination/logs/mcp/ar-tools-*.jsonl` contains **`0`** Curator-called MCP tools (all `20,964` records are from `manager`, `architect`, `investigator`, or `None`), because leaf Curators talk to per-worktree `agents-remember-task` MCP servers. However, coordination logs record **`186`** Curator seat launches (`122` direct `role_start` + `64` held `role_start_set`), **`1,106`** `role_message` deliveries to Curators, and **`111`** `retire_child(curator)` calls (`109` matched start->retire; `8` held seats retired without ever being activated).
- **Held-seat correction:** `role_start_set` creates the Curator in `held=True` state while Worker/Reviewer run; active start is measured from the **first `role_message`** delivered to that seat (preventing hours of pre-activation idle wait from inflating curation duration).
- **Exact handover join (`requestId == review.handedOverBy.seat`):** `94/100` stamped leaves matched directly, isolating active curation time up to handover (median handover/retire ratio **`0.851`**, `n=68`).

| Duration Slice | `n` | Min | P25 | **Median** | Mean | P75 | P90 | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Active start -> **Handover** (All matched leaves) | 94 | 10.14m | 58.3m | **102.19m** | 205.65m | 249.81m | 465.77m | 1633.35m |
| Active start -> **Handover** (`ar-agents-remember`) | 81 | 14.06m | 75.0m | **141.68m** | 233.59m | 294.47m | 467.33m | 1633.35m |
| Active start -> **Handover** (`ar-rh-proof-skeleton`) | 13 | 10.14m | 17.66m | **28.74m** | 31.58m | 44.43m | 58.3m | 65.08m |
| Active start -> **Handover** (Pure single-pass, `0` follow-ups) | 16 | 15.95m | 30.12m | **60.34m** | 58.21m | 76.31m | 94.33m | 129.38m |
| Active start -> **Handover** (Multi-round, `>=1` follow-up) | 78 | 10.14m | 65.08m | **153.59m** | 235.89m | 300.67m | 507.93m | 1633.35m |
| Active start -> `retire_child` (All active retired seats) | 101 | 13.01m | 63.48m | **128.91m** | 329.53m | 315.03m | 757.17m | 7622.8m |
| Active start -> `retire_child` (Single-pass, `<=1` follow-up) | 36 | 13.01m | 34.68m | **60.37m** | 290.56m | 91.55m | 128.91m | 7622.8m |
| Active start -> `retire_child` (Multi-round, `>=2` follow-ups) | 65 | 18.42m | 123.39m | **230.56m** | 351.12m | 451.63m | 826.91m | 1725.61m |
| `role_start_set` created -> `retire_child` *(incl. held wait)* | 47 | 1.77m | 130.16m | **272.24m** | 534.33m | 533.42m | 891.17m | 7695.61m |

- **Production Curator fleet mix (`n=186`):** Repos `{'agents-remember': 161, 'rh-proof-skeleton': 25}` | Harnesses `{'unspecified': 64, 'codex': 41, 'antigravity-acp': 36, 'hermes': 35, 'claude': 10}` | Models `{'unspecified': 84, 'gpt-6.2-sol': 40, 'gemini-4-neon-high': 36, 'opencode-go:deepseek-v4.1-flash': 17, 'deepseek:deepseek-flash': 5, 'claude-opus-5-5': 4}` | Effort `{'unspecified': 99, 'high': 86, 'xhigh': 1}`.

## 3. Surviving Per-Worktree Curator MCP Tool Traces (`n = 2` Uncleaned Worktrees)

> **Survivorship Caveat:** Per-leaf Curator MCP logs live inside each leaf worktree and are deleted on worktree cleanup. Only 2 active/uncleaned worktrees retain Curator MCP logs (120 calls total). Native harness tool calls (file reads/edits, grep, git diff) and LLM token usage are not recorded in ar-tools logs.

| Worktree (`agent`) | Span | Total MCP Calls | `knowledge_read` (Calls / Exec / % Span) | Gates & Writes (`MQC`/`KIC`/`write`/`cit`/`coh`) | Setup & Msg | **Unlogged Native + Wait (% Span)** |
| --- | ---: | ---: | --- | --- | --- | --- |
| `30_tests-that-fail-by-timing-or-by-setting-are-made-reliable-ar` (`bd35f0fe`) | `132.04m` (`7922.4s`) | 90 | 0 (0.0%) / `0s` (**0.0%**) | 68 (75.56%) / `1933.87s` (**24.41%**) | 22 / `16.99s` (0.21%) | `5971.5s` (**75.38%**) |
| `45_the-settings-reference-tells-each-ha-l45-ar` (`b39e12e5`) | `17.27m` (`1036.5s`) | 30 | 9 (30.0%) / `11.95s` (**1.15%**) | 13 (43.33%) / `408.79s` (**39.44%**) | 8 / `4.42s` (0.43%) | `611.3s` (**58.98%**) |

### Per-Tool Breakdown: `30_tests-that-fail-by-timing-or-by-setting-are-made-reliable-ar` (`132.04m`, `90` MCP calls)

| MCP Tool | Category | Calls (`ok`) | Exec Sec | % of Wall Span | Answer Tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| `memory_quality_check` | `verification_anchoring_and_writes` | 14 (6) | 1284.2s | 16.21% | 10,149 |
| `knowledge_write` | `verification_anchoring_and_writes` | 15 (11) | 511.1s | 6.45% | 11,175 |
| `citation_fix` | `verification_anchoring_and_writes` | 17 (17) | 127.48s | 1.61% | 1,831 |
| `role_message` | `session_setup_and_messaging` | 18 (13) | 14.95s | 0.19% | 5,500 |
| `curator_coherence` | `verification_anchoring_and_writes` | 18 (16) | 6.75s | 0.09% | 10,499 |
| `route_index_refresh` | `verification_anchoring_and_writes` | 4 (4) | 4.33s | 0.05% | 684 |
| `server_info` | `session_setup_and_messaging` | 1 (1) | 1.18s | 0.01% | 337 |
| `read_ar_files` | `session_setup_and_messaging` | 1 (1) | 0.8s | 0.01% | 937 |
| `worktree_status` | `session_setup_and_messaging` | 2 (1) | 0.07s | 0.0% | 285 |

### Per-Tool Breakdown: `45_the-settings-reference-tells-each-ha-l45-ar` (`17.27m`, `30` MCP calls)

| MCP Tool | Category | Calls (`ok`) | Exec Sec | % of Wall Span | Answer Tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| `memory_quality_check` | `verification_anchoring_and_writes` | 3 (1) | 227.11s | 21.91% | 1,691 |
| `knowledge_integrity_check` | `verification_anchoring_and_writes` | 3 (3) | 117.66s | 11.35% | 975 |
| `knowledge_write` | `verification_anchoring_and_writes` | 2 (2) | 62.03s | 5.98% | 722 |
| `knowledge_read` | `collision_and_kb_lookup` | 9 (9) | 11.95s | 1.15% | 13,673 |
| `role_message` | `session_setup_and_messaging` | 2 (2) | 1.98s | 0.19% | 612 |
| `server_info` | `session_setup_and_messaging` | 1 (1) | 1.97s | 0.19% | 381 |
| `citation_fix` | `verification_anchoring_and_writes` | 2 (2) | 1.07s | 0.1% | 205 |
| `curator_coherence` | `verification_anchoring_and_writes` | 3 (3) | 0.91s | 0.09% | 1,735 |
| `worktree_status` | `session_setup_and_messaging` | 2 (2) | 0.16s | 0.02% | 495 |
| `context_packet` | `session_setup_and_messaging` | 1 (1) | 0.12s | 0.01% | 318 |
| `read_ar_files` | `session_setup_and_messaging` | 1 (1) | 0.12s | 0.01% | 246 |
| `knowledge_diff` | `session_setup_and_messaging` | 1 (1) | 0.07s | 0.01% | 439 |

- `knowledge_read` views: `{'dependent': 4, 'source_context': 3, 'record': 2}` (note: `dependent` + `source_context` + `record`, not only invariant collision search).

- **Corroboration from archived Paseo Curator handovers (`51` messages, `20261017..20261128`):** Keyword prevalence across messages is `{'stale': 22, 'mqc': 15, 'records': 14, 'coherence': 10, 'onboarding': 8, 'impact': 7, 'dependents': 7, 'kic': 7, 'families': 6, 'citation': 5, 'knowledge_write': 5, 'search': 5, 'invariants': 4, 're-anchor': 2}` — confirming that real Curator reports center heavily on stale anchors, `MQC`, `KIC`, coherence publication, dependents, and onboarding updates alongside `impact`/`search`.

## 4. Claims Curated per Leaf & Full Work Composition (`git --no-merges` + `knowledge/history/*.json`)

### A. Landed Leaf Commits (`--no-merges`, excluding bulk schema migrations `>100` invariants)

| Repo & Window | Curation Commits | Zero-Inv Leaves | Invs Total (`Mint` / `Upd`) | Invs / Curation Commit (Med / Mean / P90) | Invs / Inv-Commit (Med / Mean / P90) | Fam / Commit | Dpd / Commit | Onboarding `.md` / `.json` Med |
| --- | ---: | ---: | --- | --- | --- | ---: | ---: | --- |
| `ar-agents-remember` (MCP window `>=2026-11-18`) | 144 | 37 (25.7%) | 635 (395 / 240) | 3.0 / 4.41 / 9.0 | 5.0 / 5.93 / 10.0 | 0.53 | 7.44 | 16.0 / 96.0 |
| `ar-agents-remember` (All-time normal) | 1408 | 1158 (82.2%) | 2370 (1627 / 739) | 0.0 / 1.68 / 5.0 | 6.0 / 9.48 / 21.0 | 0.22 | 0.89 | 19.0 / 3.0 |
| `ar-rh-proof-skeleton` (MCP window / All-time) | 22 | 6 (27.3%) | 58 (31 / 27) | 1.0 / 2.64 / 6.0 | 3.0 / 3.62 / 8.0 | 0.64 | 0.14 | 2.0 / 3.5 |

- Excluded bulk migrations (`>100` invs): `ca6af91c1` (2026-11-26, 1A/1356M), `709e8e95b` (2026-11-10, 29A/97M).

### B. Per-Leaf Curator Decision-Row Composition (`knowledge/history/*.json`)

| Slice | Leaves | Total Rows (Mean/Leaf) | **Collision + Family Strict (%)** | Incl. `INV:moved` Anchors (%) | `onboarding:*` (%) | `hunk:*` Code Diffs (%) | `DPD`/`DEC`/Other (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ar-agents-remember` (All-time normal) | 337 | 41,167 (122.2) | **15.39%** | 21.01% | 39.79% | 34.72% | 4.48% |
| `ar-agents-remember` (Recent stamped `>=2026-11-18`) | 82 | 8,824 (107.6) | **12.76%** | 29.05% | 33.7% | 27.45% | 9.8% |
| `ar-rh-proof-skeleton` (All-time normal) | 22 | 453 (20.6) | **14.79%** | 20.31% | 52.98% | 20.75% | 5.96% |

## 5. Decision-Only Harness Traces: Single-Item Cold-Start (`run009`) vs Leaf-Batched (`clean_blind_eval`)

| Harness & Arm | Format | Items (Repeats) | Collision+Family Tool Share | Wall / Item | Tools / Item | Uncached Tok / Item | Total Tok / Item |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `run009` `A1_base_s2` (`Hydrogen Med`) | Single-item cold-start | 35 (`n=3`) | **99.84%** | 34.46s | 11.86 | 43,907 | 230,633 |
| `run009` `B1_s1_plus_s2` (`Hydrogen Med`) | Single-item cold-start | 35 (`n=3`) | **100.0%** | 29.38s | 9.48 | 40,878 | 174,458 |
| `clean_blind_eval` DeepSeek Control | **Leaf-batched** (`12` + `6`) | 18 (`n=2`) | **96.75%** | 25.8s | 4.28 | 14,512 | 230,384 |
| `clean_blind_eval` DeepSeek + System 1 | **Leaf-batched** (`12` + `6`) | 18 (`n=2`) | **85.84%** | 25.83s | 3.14 | 13,171 | 148,283 |
| `clean_blind_eval` Gemini `flash` Control | **Leaf-batched** (`12` + `6`) | 18 (`n=2`) | *(no stream log)* | 30.18s | n/a | n/a | n/a |
| `clean_blind_eval` Gemini `flash` + S1 | **Leaf-batched** (`12` + `6`) | 18 (`n=2`) | *(no stream log)* | 26.76s | n/a | n/a | n/a |

- **Cold-start inflation measured directly:** Leaf-batched curation (`clean_blind_eval` DeepSeek Control) uses **`4.28` tools/item** vs **`11.86` tools/item** in `run009` (`-63.9%` fewer tools/item purely from batching!). Both harnesses are almost purely collision+family lookup (`99.84%` in `run009`; `96.75%` in DeepSeek Control), with zero code-diff reading, zero onboarding authoring, and zero `MQC`/`KIC`/`knowledge_write` gates.

### Implied Wall-Time Decision Share Cross-Check (6-Item Leaf Search vs Real Curator Handover)

| Production Curator Benchmark | Production Duration | DeepSeek 6-Item Batched (`2.59m`) Share | Gemini `flash` 6-Item Batched (`3.65m`) Share | `run009` 5-Item Cold-Start (`2.87m`) Share |
| --- | ---: | ---: | ---: | ---: |
| `ar-agents-remember` Median Handover (`n=81`) | 141.68m | 1.8% | 2.6% | 2.0% |
| All-Leaves Median Handover (`n=94`) | 102.19m | 2.5% | 3.6% | 2.8% |
| Pure Single-Pass Median Handover (`n=16`) | 60.34m | 4.3% | 6.1% | 4.8% |
| `ar-rh-proof-skeleton` Median Handover (`n=13`) | 28.74m | 9.0% | 12.7% | 10.0% |
| Surviving Fast Leaf `261112-BUG-L45` Span (`n=1`) | 17.27m | 15.0% | 21.2% | 16.6% |

## 6. Expected End-to-End Product Savings (`product_saving = decision_share * harness_saving`)

### Decision-Share Bounds Used

- **Conservative (10%):** Typical full ar-agents-remember leaf dominated by onboarding cards/sidecars, MQC/KIC/knowledge_write gates (24%-39% of wall span alone in surviving worktree traces), code-diff hunk auditing, dependents, and multi-round re-anchoring; matches AR recent collision+family row share (12.8%) x invariant-bearing leaf rate (74.3%) = 9.5% and batched 6-item search (2.6-3.7m) / 30-60m single-pass handover.
- **Central (20%):** Clean single-pass invariant-bearing leaf with light re-anchoring or lighter onboarding (e.g., ar-rh-proof-skeleton median 28.7m handover or fast AR leaves); aligns with all-INV+FAM history share including moved anchors (20%-29%) and 3-6m of collision/family deliberation within a 20-30m active Curator pass.
- **Optimistic (35%):** Upper bound for a pure knowledge-dense leaf with minimal onboarding/MQC churn and heavy invariant/family lookup; envelopes the 30.0% knowledge_read MCP call share observed in surviving single-pass leaf L45 plus associated LLM collision reasoning.

### End-to-End Product Savings Matrix

| Policy & Regime | Harness Delta *(Wall / Tools / Uncached / Total Tok)* | **Conservative (`10%`)** *(Wall / Tools / Unc / Tot)* | **Central (`20%`)** *(Wall / Tools / Unc / Tot)* | **Optimistic (`35%`)** *(Wall / Tools / Unc / Tot)* |
| --- | --- | --- | --- | --- |
| run009 B1 vs A1 (Hint-only, 35/35 to S2) | `-14.7% / -20.1% / -6.9% / -24.4%` | `-1.5% / -2.0% / -0.7% / -2.4%` | **`-2.9% / -4.0% / -1.4% / -4.9%`** | `-5.1% / -7.0% / -2.4% / -8.5%` |
| run009 FastPath_Strict (S2 only if 0.15 <= P < 0.85) | `-56.6% / -57.2% / -57.3% / -60.2%` | `-5.7% / -5.7% / -5.7% / -6.0%` | **`-11.3% / -11.4% / -11.5% / -12.0%`** | `-19.8% / -20.0% / -20.1% / -21.1%` |
| run009 FastPath_Moderate (S2 only if 0.25 <= P < 0.80) | `-81.1% / -80.1% / -80.8% / -81.7%` | `-8.1% / -8.0% / -8.1% / -8.2%` | **`-16.2% / -16.0% / -16.2% / -16.3%`** | `-28.4% / -28.0% / -28.3% / -28.6%` |
| run009 FastPath_ActionOnly (S2 only if P >= 0.20, skip confident mints) | `-48.9% / -54.9% / -42.7% / -57.1%` | `-4.9% / -5.5% / -4.3% / -5.7%` | **`-9.8% / -11.0% / -8.5% / -11.4%`** | `-17.1% / -19.2% / -14.9% / -20.0%` |
| clean_blind_eval DeepSeek v4.1-flash (Leaf-batched, Hint-only) | `+0.1% / -26.6% / -9.2% / -35.6%` | `+0.0% / -2.7% / -0.9% / -3.6%` | **`+0.0% / -5.3% / -1.8% / -7.1%`** | `+0.0% / -9.3% / -3.2% / -12.5%` |
| clean_blind_eval Gemini flash (Leaf-batched, Hint-only) | `-11.3% / n/a / n/a / n/a` | `-1.1% / n/a / n/a / n/a` | **`-2.3% / n/a / n/a / n/a`** | `-4.0% / n/a / n/a / n/a` |

### Crucial Distinction: Single-Item Cold-Start vs Leaf-Batched Curation

1. **`run009` `FastPath_Strict` (`-56.6%` wall) and `FastPath_Moderate` (`-81.1%` wall) are cold-start upper bounds:** In `run009`, skipping an item skips an *entire* isolated LLM session (boot + system prompt + repo listing + search). In a **warm leaf-batched Curator session**, the session is already open for code diffs, onboarding, `MQC`/`KIC`/`knowledge_write`, and the remaining items — so skipping 60–83% of invariant collision checks only removes *marginal* per-item lookups, not fixed session overhead.
2. **Hint-only (`B1 vs A1`) has modest end-to-end ROI (`-1.5%` to `-5.1%` wall; `-0.7%` to `-2.4%` uncached tokens):** Even if System 1 hints work cleanly in batched curation, hint-only injection cannot move the needle on full Curator turn wall time because 65%–90% of a real Curator turn is non-collision work (and 25.9% of leaves touch zero invariants!).
3. **Where System 1 *does* pay off (Plan 001 Phase 4):**
   - **Track A (Whole-Memory Consolidator):** Zero-LLM background sweep across the entire live memory repo — value is *cross-file duplicate/family cleanup* (independent of live Curator turn share).
   - **Track B (Warm Batched Fast-Path):** Must be evaluated in a realistic warm leaf-batched session mixing real changed items with real unchanged (`NO_OP`) haystack items (e.g., the `inv_no_impact` rows that make up ~4–7% of history rows), measuring actual marginal savings rather than extrapolating cold-start `run009` deltas.
