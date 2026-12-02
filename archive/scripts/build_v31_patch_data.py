#!/usr/bin/env python3
"""
Build `datasets/dataset_v3/contrastive_patch_v31.json` — 120 targeted, zero-leakage
high-overlap contrastive minimal pairs addressing the exact System-1 v3 failure
modes observed on `val_live_57`, Sanity Case #6, and Phase A (`D3`/`INV-PDCN3H`):

  1. Same config file, DIFFERENT key/setting vs SAME key/different value
     (both short 1-sentence and longer diff-span-triggering specs!).
  2. Same tool / CLI command / HTTP router / module, DIFFERENT parameter/route/view
     vs SAME parameter/route/view with conflicting default or status code.
  3. High-overlap boilerplate with DIFFERENT actor/role, lifecycle phase, or
     execution branch vs SAME actor/phase/branch with incompatible requirement.
  4. Paraphrased / slightly reworded EQUIVALENT specs vs genuine A_STRONGER /
     B_STRONGER clause additions (fixing v3's 0.00 EQUIVALENT F1 on live pairs).

Zero leakage: uses fresh software-engineering identifiers completely disjoint
from `val_live_57`, `val_hist_clean`, and Phase A `D1`-`D6`.
"""

from __future__ import annotations

import collections
import json
from pathlib import Path

OUT_PATH = Path("/home/firefox/projects/ar-coordination/experiments/decision-model/datasets/dataset_v3/contrastive_patch_v31.json")

PAIRS: list[dict[str, str]] = [
    # =========================================================================
    # 1. SAME CONFIG FILE: DIFFERENT KEY (COEXISTS) vs SAME KEY (CONTRADICTS)
    #    Short single-sentence + longer multi-clause pairs
    # =========================================================================
    # Short pyproject.toml / settings.json / package.json / yaml / env pairs
    {
        "rule_a": "The root pyproject.toml declares smoke_timeout_seconds = 120.",
        "rule_b": "The root pyproject.toml declares max_line_length = 100.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The root pyproject.toml declares smoke_timeout_seconds = 120.",
        "rule_b": "The root pyproject.toml declares smoke_timeout_seconds = 300.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_short",
    },
    {
        "rule_a": "The root pyproject.toml sets benchmark_case_limit = 450 for nightly suites.",
        "rule_b": "The root pyproject.toml sets source_file_byte_cap = 65536 for tracked modules.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The root pyproject.toml sets benchmark_case_limit = 450 for nightly suites.",
        "rule_b": "The root pyproject.toml sets benchmark_case_limit = 900 for nightly suites.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_short",
    },
    {
        "rule_a": "The workspace settings.json sets max_concurrent_workers = 4.",
        "rule_b": "The workspace settings.json sets log_retention_days = 30.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The workspace settings.json sets max_concurrent_workers = 4.",
        "rule_b": "The workspace settings.json sets max_concurrent_workers = 12.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_short",
    },
    {
        "rule_a": "The service config.toml declares rpc_connect_timeout_ms = 2500.",
        "rule_b": "The service config.toml declares rpc_max_payload_kb = 512.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The service config.toml declares rpc_connect_timeout_ms = 2500.",
        "rule_b": "The service config.toml declares rpc_connect_timeout_ms = 10000.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_short",
    },
    {
        "rule_a": "The root package.json pins engines.node to >=20.11.0.",
        "rule_b": "The root package.json sets sideEffects to false for tree-shaking.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The root package.json pins engines.node to >=20.11.0.",
        "rule_b": "The root package.json pins engines.node to >=22.0.0.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_short",
    },
    {
        "rule_a": "The CI workflow file declares lint_job_timeout_minutes = 10.",
        "rule_b": "The CI workflow file declares coverage_floor_percent = 85.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The CI workflow file declares lint_job_timeout_minutes = 10.",
        "rule_b": "The CI workflow file declares lint_job_timeout_minutes = 25.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_short",
    },
    {
        "rule_a": "The runtime manifest declares heartbeat_interval_sec = 15 for live sessions.",
        "rule_b": "The runtime manifest declares max_snapshot_count = 8 per project.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The runtime manifest declares heartbeat_interval_sec = 15 for live sessions.",
        "rule_b": "The runtime manifest declares heartbeat_interval_sec = 60 for live sessions.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_short",
    },
    {
        "rule_a": "The root pytest.ini sets slow_test_threshold_sec = 3.0.",
        "rule_b": "The root pytest.ini sets xfail_strict = true.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The root pytest.ini sets xfail_strict = true.",
        "rule_b": "The root pytest.ini sets xfail_strict = false.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_short",
    },
    {
        "rule_a": "The project ruff.toml sets target-version = py312.",
        "rule_b": "The project ruff.toml sets line-length = 110.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The database config sets pool_min_connections = 2 for background workers.",
        "rule_b": "The database config sets statement_timeout_ms = 15000 for read replicas.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The root pyproject.toml declares fuzz_corpus_budget = 600 for property tests.",
        "rule_b": "The root pyproject.toml declares module_line_hard_cap = 1200 when size_guard_enabled is true.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The root pyproject.toml declares contract_test_budget = 800 for API contract runs.",
        "rule_b": "The root pyproject.toml declares import_cycle_strict = true under the static checker table.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    # Longer same-file config pairs (triggering diff spans!)
    {
        "rule_a": "In the repository root pyproject.toml, the [tool.quality] table declares regression_suite_budget = 1400 and enforces that the nightly regression runner fails whenever collected cases exceed that budget.",
        "rule_b": "In the repository root pyproject.toml, the [tool.quality] table declares file_size_warning_lines = 750 and enforces that the static guard warns whenever a tracked source file exceeds that limit.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_long",
    },
    {
        "rule_a": "In the repository root pyproject.toml, the [tool.quality] table declares regression_suite_budget = 1400 and enforces that the nightly regression runner fails whenever collected cases exceed that budget.",
        "rule_b": "In the repository root pyproject.toml, the [tool.quality] table declares regression_suite_budget = 2200 and enforces that the nightly regression runner fails whenever collected cases exceed that budget.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_long",
    },
    {
        "rule_a": "The deployment Helm values.yaml configures ingress.maxBodySizeMiB = 16 for external uploads while keeping HTTP/2 enabled on the public gateway listener.",
        "rule_b": "The deployment Helm values.yaml configures metrics.scrapeIntervalSeconds = 30 for Prometheus pods while keeping HTTP/2 enabled on the public gateway listener.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_long",
    },
    {
        "rule_a": "The deployment Helm values.yaml configures ingress.maxBodySizeMiB = 16 for external uploads while keeping HTTP/2 enabled on the public gateway listener.",
        "rule_b": "The deployment Helm values.yaml configures ingress.maxBodySizeMiB = 64 for external uploads while keeping HTTP/2 enabled on the public gateway listener.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_long",
    },
    {
        "rule_a": "The root tsconfig.json enables strictNullChecks = true so nullable properties require explicit narrowing across all workspace packages.",
        "rule_b": "The root tsconfig.json enables noUnusedLocals = true so dead local variables fail compilation across all workspace packages.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_long",
    },
    {
        "rule_a": "The root tsconfig.json enables strictNullChecks = true so nullable properties require explicit narrowing across all workspace packages.",
        "rule_b": "The root tsconfig.json disables strictNullChecks = false so legacy workspace packages compile without null narrowing.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_long",
    },
    {
        "rule_a": "The task manifest schema requires schemaVersion = 3 as an integer field at the root of every persisted task document.",
        "rule_b": "The task manifest schema requires maxRetryAttempts = 5 as an integer field inside the execution policy block of every persisted task document.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_long",
    },
    {
        "rule_a": "The task manifest schema requires schemaVersion = 3 as an integer field at the root of every persisted task document.",
        "rule_b": "The task manifest schema requires schemaVersion = 4 as an integer field at the root of every persisted task document.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_long",
    },
    {
        "rule_a": "The cluster redis.conf sets maxmemory-policy = allkeys-lru on ephemeral cache nodes so least-recently-used keys evict under memory pressure.",
        "rule_b": "The cluster redis.conf sets slowlog-log-slower-than = 10000 on ephemeral cache nodes so commands slower than 10ms appear in diagnostics.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_long",
    },
    {
        "rule_a": "The server environment file defines AUTH_TOKEN_TTL_SECONDS = 3600 for signed bearer sessions issued by the identity service.",
        "rule_b": "The server environment file defines RATE_LIMIT_BURST_CAP = 120 for anonymous requests accepted by the identity service.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_long",
    },
    {
        "rule_a": "The build.gradle file declares compileSdk = 35 for the Android application module.",
        "rule_b": "The build.gradle file declares minSdk = 26 for the Android application module.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The build.gradle file declares minSdk = 26 for the Android application module.",
        "rule_b": "The build.gradle file declares minSdk = 29 for the Android application module.",
        "label": "CONTRADICTS",
        "category": "v31:same_file_same_key_short",
    },
    {
        "rule_a": "The cargo workspace Cargo.toml sets resolver = 2 for dependency feature unification.",
        "rule_b": "The cargo workspace Cargo.toml sets rust-version = 1.81 as the minimum supported toolchain.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The docker-compose.yml sets shm_size = 2g for the browser runner container.",
        "rule_b": "The docker-compose.yml sets restart = unless-stopped for the browser runner container.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The scheduler config declares poll_interval_ms = 500 for queue dispatchers.",
        "rule_b": "The scheduler config declares lease_expiry_sec = 90 for queue dispatchers.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },
    {
        "rule_a": "The backup policy JSON sets daily_snapshot_keep = 14 for primary volumes.",
        "rule_b": "The backup policy JSON sets weekly_snapshot_keep = 8 for primary volumes.",
        "label": "COEXISTS",
        "category": "v31:same_file_diff_key_short",
    },

    # =========================================================================
    # 2. SAME TOOL / MODULE / ROUTER: DIFFERENT PARAM/ROUTE (COEXISTS) vs
    #    SAME PARAM/ROUTE CONFLICT (CONTRADICTS)
    # =========================================================================
    {
        "rule_a": "The query_index tool resolves an omitted workspace_id parameter from the active session binding instead of rejecting the call.",
        "rule_b": "The query_index tool defaults include_archived to false on summary and timeline views unless the caller explicitly sets it to true.",
        "label": "COEXISTS",
        "category": "v31:same_tool_diff_param",
    },
    {
        "rule_a": "The query_index tool defaults include_archived to false on summary and timeline views unless the caller explicitly sets it to true.",
        "rule_b": "The query_index tool defaults include_archived to true on summary and timeline views so archived rows appear unless excluded.",
        "label": "CONTRADICTS",
        "category": "v31:same_tool_same_param",
    },
    {
        "rule_a": "The query_index tool auto-pairs the target store with the matching source checkout using a 3-tier lookup and binds refusal payloads to the raw store_id.",
        "rule_b": "The query_index tool accepts an optional store_path when project_slug or manifest_path is supplied, and defaults brief_mode = true on graph and reverse_deps views.",
        "label": "COEXISTS",
        "category": "v31:same_tool_diff_param",
    },
    {
        "rule_a": "The query_index tool rejects calls that omit store_path even when project_slug or manifest_path is provided.",
        "rule_b": "The query_index tool accepts an optional store_path when project_slug or manifest_path is supplied and resolves the store server-side.",
        "label": "CONTRADICTS",
        "category": "v31:same_tool_same_param",
    },
    {
        "rule_a": "The HTTP /assets/{id} route sets Content-Security-Policy and X-Content-Type-Options: nosniff on every response.",
        "rule_b": "The HTTP /assets/{id} route advertises Accept-Ranges: bytes and returns HTTP 206 or 416 for valid or unsatisfiable Range headers.",
        "label": "COEXISTS",
        "category": "v31:same_route_diff_concern",
    },
    {
        "rule_a": "The HTTP /assets/{id} route advertises Accept-Ranges: bytes and returns HTTP 206 for partial byte ranges.",
        "rule_b": "The HTTP /assets/{id} route ignores Range headers and always streams the full payload with HTTP 200.",
        "label": "CONTRADICTS",
        "category": "v31:same_route_same_concern",
    },
    {
        "rule_a": "The HTTP /exports/{id} route streams CSV attachments using UTF-8 with BOM for spreadsheet compatibility.",
        "rule_b": "The HTTP /assets/{id} route supports conditional ETag validation returning HTTP 304 when If-None-Match matches.",
        "label": "COEXISTS",
        "category": "v31:diff_route_same_server",
    },
    {
        "rule_a": "The CLI sync command accepts --dry-run to preview ref updates without writing to the local Git directory.",
        "rule_b": "The CLI sync command accepts --json to emit machine-readable status objects to stdout instead of tables.",
        "label": "COEXISTS",
        "category": "v31:same_cli_diff_flag",
    },
    {
        "rule_a": "The CLI sync command defaults --format to text tables unless --json is passed.",
        "rule_b": "The CLI sync command always emits JSON to stdout and refuses plain text formatting.",
        "label": "CONTRADICTS",
        "category": "v31:same_cli_same_flag",
    },
    {
        "rule_a": "The search_records RPC caps limit at 100 rows and returns next_cursor when additional pages exist.",
        "rule_b": "The search_records RPC normalizes query tokens with Unicode NFKC before executing the inverted-index lookup.",
        "label": "COEXISTS",
        "category": "v31:same_tool_diff_param",
    },
    {
        "rule_a": "The search_records RPC caps limit at 100 rows and rejects any limit above 100 with INVALID_ARGUMENT.",
        "rule_b": "The search_records RPC silently clamps limit values above 500 down to 500 without returning an error.",
        "label": "CONTRADICTS",
        "category": "v31:same_tool_same_param",
    },
    {
        "rule_a": "The billing webhook handler verifies the HMAC-SHA256 signature header before parsing the JSON body.",
        "rule_b": "The billing webhook handler deduplicates event IDs in PostgreSQL for 72 hours to guarantee idempotent processing.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },
    {
        "rule_a": "The audit logger redacts Authorization and Cookie headers before writing request metadata to disk.",
        "rule_b": "The audit logger rotates daily JSONL files at 00:00 UTC and compresses files older than 24 hours with gzip.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },
    {
        "rule_a": "The job_submit tool validates cron_expression against standard 5-field syntax when schedule_mode is recurring.",
        "rule_b": "The job_submit tool enforces priority in the range 1..10 and defaults omitted priority to 5.",
        "label": "COEXISTS",
        "category": "v31:same_tool_diff_param",
    },
    {
        "rule_a": "The job_submit tool defaults omitted priority to 5 on a 1..10 scale.",
        "rule_b": "The job_submit tool requires priority to be supplied explicitly and rejects requests that omit it.",
        "label": "CONTRADICTS",
        "category": "v31:same_tool_same_param",
    },
    {
        "rule_a": "The storage.snapshot module writes snapshots to a temporary sibling file and uses atomic rename onto the final path.",
        "rule_b": "The storage.snapshot module records a SHA-256 digest sidecar alongside every committed snapshot archive.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },
    {
        "rule_a": "The dashboard /api/runs endpoint supports cursor pagination via after_id with a default page size of 25.",
        "rule_b": "The dashboard /api/runs endpoint filters by status when the optional state query parameter is supplied.",
        "label": "COEXISTS",
        "category": "v31:same_route_diff_concern",
    },
    {
        "rule_a": "The dashboard /api/runs endpoint uses a default page size of 25 when limit is omitted.",
        "rule_b": "The dashboard /api/runs endpoint returns all matching runs unbounded when limit is omitted.",
        "label": "CONTRADICTS",
        "category": "v31:same_route_same_concern",
    },
    {
        "rule_a": "The artifact_upload tool rejects files larger than 50 MiB with HTTP 413 Payload Too Large.",
        "rule_b": "The artifact_upload tool strips EXIF GPS coordinates from uploaded JPEG and PNG images before persistence.",
        "label": "COEXISTS",
        "category": "v31:same_tool_diff_param",
    },
    {
        "rule_a": "The index_builder module excludes hidden dotfiles and symlink loops during directory traversal.",
        "rule_b": "The index_builder module writes progress checkpoints every 1000 indexed files so interrupted runs resume cleanly.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },
    {
        "rule_a": "The session_start tool pins the requested model identifier in the session ledger before launching the worker.",
        "rule_b": "The session_start tool attaches the parent correlation_id header so downstream traces link back to the caller.",
        "label": "COEXISTS",
        "category": "v31:same_tool_diff_param",
    },
    {
        "rule_a": "The metrics exporter exposes process_resident_memory_bytes on /metrics in Prometheus text exposition format.",
        "rule_b": "The metrics exporter binds exclusively to 127.0.0.1 unless METRICS_BIND_ADDR is explicitly overridden.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },
    {
        "rule_a": "The metrics exporter binds exclusively to 127.0.0.1 by default.",
        "rule_b": "The metrics exporter binds to 0.0.0.0 by default so external scrapers can connect without configuration.",
        "label": "CONTRADICTS",
        "category": "v31:same_module_same_concern",
    },
    {
        "rule_a": "The cache.reader module parses integer TTLs from Cache-Control max-age directives in seconds.",
        "rule_b": "The cache.reader module bypasses cached entries whenever the request carries an X-No-Cache: 1 debug header.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },
    {
        "rule_a": "The markdown_renderer strips raw <script> and <iframe> tags during HTML sanitization.",
        "rule_b": "The markdown_renderer rewrites relative image URLs against the document's base asset prefix.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },
    {
        "rule_a": "The token_verifier rejects JWTs whose exp claim is more than 30 seconds in the past.",
        "rule_b": "The token_verifier checks the kid header against the active JWKS cache before falling back to a single refresh.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },
    {
        "rule_a": "The diff_viewer component highlights added lines using the green semantic token from the active theme.",
        "rule_b": "The diff_viewer component collapses unchanged hunks longer than 20 lines behind an expandable toggle.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },
    {
        "rule_a": "The git_helper module passes --no-verify only when explicitly permitted by the caller's policy flags.",
        "rule_b": "The git_helper module captures stderr in UTF-8 with replacement characters so binary hook output never crashes parsing.",
        "label": "COEXISTS",
        "category": "v31:same_module_diff_concern",
    },

    # =========================================================================
    # 3. HIGH-OVERLAP DIFFERENT ACTOR / ROLE / PHASE / BRANCH (COEXISTS) vs
    #    SAME ACTOR/PHASE/BRANCH CONFLICT (CONTRADICTS)
    # =========================================================================
    {
        "rule_a": "When board-sync.md exists in the project, the Dispatcher assigns the task ticket and moves its column to In Progress.",
        "rule_b": "When board-sync.md exists in the project, the Planner creates the open linked ticket when the task is first registered.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_actor",
    },
    {
        "rule_a": "When board-sync.md exists in the project, the Dispatcher moves the task ticket to In Progress on launch.",
        "rule_b": "When board-sync.md exists in the project, the Dispatcher leaves the task ticket in Backlog until the worker finishes.",
        "label": "CONTRADICTS",
        "category": "v31:high_overlap_same_actor",
    },
    {
        "rule_a": "During release cutover, the Release Manager freezes the default branch and tags the release candidate commit.",
        "rule_b": "During release cutover, the QA Verifier runs the smoke matrix against the staged artifact and posts the sign-off report.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_actor",
    },
    {
        "rule_a": "During release cutover, the Release Manager freezes the default branch until the release tag is pushed.",
        "rule_b": "During release cutover, the Release Manager keeps the default branch open to normal feature merges before tagging.",
        "label": "CONTRADICTS",
        "category": "v31:high_overlap_same_actor",
    },
    {
        "rule_a": "On worktree creation, the Supervisor records the base commit hash and branch name in the contract file.",
        "rule_b": "On worktree cleanup, the Supervisor deletes the temporary checkout directory after verifying no uncommitted changes remain.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_phase",
    },
    {
        "rule_a": "On worktree cleanup, the Supervisor refuses to delete the checkout directory if untracked files remain.",
        "rule_b": "On worktree cleanup, the Supervisor force-deletes the checkout directory regardless of untracked files.",
        "label": "CONTRADICTS",
        "category": "v31:high_overlap_same_phase",
    },
    {
        "rule_a": "When review_status is changes_requested, the Implementer updates the branch and appends a resolution note.",
        "rule_b": "When review_status is approved, the Integrator fast-forwards the target branch and marks the contract landed.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "When review_status is approved, the Integrator fast-forwards the target branch without creating a merge commit.",
        "rule_b": "When review_status is approved, the Integrator always creates an explicit --no-ff merge commit on the target branch.",
        "label": "CONTRADICTS",
        "category": "v31:high_overlap_same_branch",
    },
    {
        "rule_a": "For interactive terminal invocations, the CLI prompts the operator for confirmation before pruning stale caches.",
        "rule_b": "For non-interactive CI invocations, the CLI requires --yes and exits with status 2 instead of waiting for stdin.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "For non-interactive CI invocations, the CLI requires --yes and exits with status 2 if omitted.",
        "rule_b": "For non-interactive CI invocations, the CLI assumes yes automatically and prunes stale caches without --yes.",
        "label": "CONTRADICTS",
        "category": "v31:high_overlap_same_branch",
    },
    {
        "rule_a": "When an external plugin runs in read-only mode, the Host denies filesystem mutations outside the temp scratch directory.",
        "rule_b": "When an external plugin runs in elevated mode, the Host logs every write operation to the signed audit trail.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "When the upstream provider returns HTTP 429, the Client backs off exponentially with jitter up to 5 attempts.",
        "rule_b": "When the upstream provider returns HTTP 400, the Client fails immediately without retrying the request.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "When the upstream provider returns HTTP 400, the Client fails immediately without retrying.",
        "rule_b": "When the upstream provider returns HTTP 400, the Client retries up to 3 times with a 1-second delay.",
        "label": "CONTRADICTS",
        "category": "v31:high_overlap_same_branch",
    },
    {
        "rule_a": "During startup hydration, the Coordinator loads existing ledger snapshots from disk before accepting new messages.",
        "rule_b": "During graceful shutdown, the Coordinator flushes buffered telemetry events and closes open SQLite handles.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_phase",
    },
    {
        "rule_a": "In single-tenant mode, the Auth middleware maps every local loopback call to the default admin principal.",
        "rule_b": "In multi-tenant mode, the Auth middleware requires a signed tenant_id claim on every API request.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "When migrating v1 archives, the Importer preserves legacy UUIDs verbatim inside the imported_from field.",
        "rule_b": "When creating new v2 archives, the Exporter generates fresh ULIDs and writes schema_version = 2.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "For public read routes, the Gateway serves responses from the edge CDN cache for up to 60 seconds.",
        "rule_b": "For authenticated write routes, the Gateway sets Cache-Control: no-store and forwards directly to the origin.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "When a scheduled job succeeds, the Runner clears its consecutive_failure_count back to zero.",
        "rule_b": "When a scheduled job exceeds its deadline, the Runner sends SIGTERM followed by SIGKILL after 10 seconds.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "The Auditor role can read every workspace log and contract file without acquiring a write lock.",
        "rule_b": "The Builder role must hold an exclusive branch lock before committing changes to the target workspace.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_actor",
    },
    {
        "rule_a": "In offline mode, the Package Resolver reads exclusively from the local wheelhouse cache without opening sockets.",
        "rule_b": "In online mode, the Package Resolver verifies SHA-256 hashes of downloaded wheels against the lockfile.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "On cold cache miss, the Embedding Service computes vectors in batches of 32 and writes them to the content-addressed cache.",
        "rule_b": "On warm cache hit, the Embedding Service loads precomputed float16 vectors directly by blob hash without invoking the encoder.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "When a child task is cancelled, the Parent preserves the child's execution log and marks its status cancelled.",
        "rule_b": "When a child task is completed, the Parent archives the child's scratch directory and records its summary artifact.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "For Python source files, the Formatter enforces double quotes and 4-space indentation.",
        "rule_b": "For YAML configuration files, the Formatter enforces 2-space indentation and forbids tab characters.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_branch",
    },
    {
        "rule_a": "When a client disconnects mid-stream, the Server cancels the upstream database cursor within 1 second.",
        "rule_b": "When a client opens a new stream, the Server validates the bearer token before allocating a worker slot.",
        "label": "COEXISTS",
        "category": "v31:high_overlap_diff_phase",
    },

    # =========================================================================
    # 4. PARAPHRASED / MINOR-REWORDING EQUIVALENT vs GENUINE A_STRONGER / B_STRONGER
    #    (Fixes v3's 0.00 EQUIVALENT F1 on live near-duplicate pairs!)
    # =========================================================================
    {
        "rule_a": "If validation fails while staging a dry-run tree, the private staging index is discarded, the real Git index remains untouched, and the validation error is raised.",
        "rule_b": "When staged dry-run validation raises an exception, the temporary private index is thrown away without altering the repository's real Git index and the named error propagates.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "Archive readiness refuses when open child workspaces or unfinished operations exist under the project while keeping legacy layout notes informational.",
        "rule_b": "Before archiving a project, the readiness check blocks if any child workspace is still open or any operation record is unfinished, treating older-layout notes as non-blocking facts.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "All password reset tokens expire after 15 minutes and can be redeemed at most once.",
        "rule_b": "Password reset tokens are single-use and become invalid 15 minutes after issuance.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The healthz endpoint responds with HTTP 200 without querying external third-party APIs.",
        "rule_b": "Calling /healthz returns status 200 locally without making outbound calls to third-party services.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "Deleting a project soft-marks its database row with deleted_at instead of removing the row physically.",
        "rule_b": "Project deletion sets the deleted_at timestamp on the record rather than issuing a hard SQL DELETE.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "Configuration keys loaded from environment variables take precedence over values in the local config.toml file.",
        "rule_b": "Environment variable settings override matching keys read from local config.toml.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The background worker releases its row lock automatically if the heartbeat is missed for 60 seconds.",
        "rule_b": "A worker's leased row lock expires automatically after 60 seconds without a heartbeat.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "Exported JSONL audit files omit stack traces and store only structured error codes and messages.",
        "rule_b": "JSONL audit exports contain structured error codes and messages while excluding raw stack traces.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The retry helper skips retries on HTTP 4xx client errors except HTTP 429 Too Many Requests.",
        "rule_b": "HTTP 4xx responses are not retried by the retry helper, with the sole exception of 429 rate-limit responses.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "Every database migration script must run inside a single transaction so partial schema changes roll back on error.",
        "rule_b": "Schema migrations execute atomically in one transaction, rolling back completely if any statement fails.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The search index excludes soft-deleted and draft documents so only published items are returned.",
        "rule_b": "Only published items are indexed for search; draft and soft-deleted records are excluded.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The CLI exits with code 0 when --check finds zero formatting diffs and code 1 otherwise.",
        "rule_b": "Running the CLI with --check returns exit status 0 if formatting is clean and 1 if any file differs.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "Uploaded CSV files must be valid UTF-8 and are rejected with HTTP 400 if decoding fails.",
        "rule_b": "If an uploaded CSV cannot be decoded as valid UTF-8, the server rejects it with status 400.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The queue consumer commits offsets only after the downstream sink acknowledges persistence.",
        "rule_b": "Offsets are committed by the consumer strictly after the sink confirms the batch is durably stored.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "API responses omit null optional fields from serialized JSON payloads.",
        "rule_b": "Optional fields whose value is null are excluded when serializing API JSON responses.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The TLS client refuses self-signed certificates unless ALLOW_INSECURE_TLS=1 is explicitly set in development.",
        "rule_b": "Self-signed TLS certificates are rejected by the client unless development mode explicitly sets ALLOW_INSECURE_TLS=1.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The cache key includes both the schema major version and the normalized query hash.",
        "rule_b": "Cache keys are composed from the major schema version combined with the normalized query hash.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The scheduler enforces at most one active run per workflow_id at any point in time.",
        "rule_b": "No more than a single concurrent execution may run for the same workflow_id.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "Path parameters containing '..' segments are rejected before any filesystem lookup occurs.",
        "rule_b": "Before touching the filesystem, the router rejects any path parameter that includes '..' traversal segments.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    {
        "rule_a": "The lockfile generator sorts dependency entries alphabetically so repeated runs produce byte-identical output.",
        "rule_b": "Dependency records in the generated lockfile are sorted alphabetically to keep output deterministic across runs.",
        "label": "EQUIVALENT",
        "category": "v31:equiv_paraphrase",
    },
    # Genuine directional A_STRONGER / B_STRONGER minimal pairs (contrast against EQUIVALENT!)
    {
        "rule_a": "Archive readiness refuses open child workspaces, unfinished operations, and any unarchived preview sandboxes under the project.",
        "rule_b": "Archive readiness refuses open child workspaces and unfinished operations under the project.",
        "label": "A_STRONGER",
        "category": "v31:directional_extra_refusal",
    },
    {
        "rule_a": "All password reset tokens expire after 15 minutes, are single-use, and are invalidated immediately if the user changes their email address.",
        "rule_b": "All password reset tokens expire after 15 minutes and can be redeemed at most once.",
        "label": "A_STRONGER",
        "category": "v31:directional_extra_clause",
    },
    {
        "rule_a": "The retry helper skips retries on HTTP 4xx errors except 429, and caps total retry wall-clock duration at 30 seconds.",
        "rule_b": "The retry helper skips retries on HTTP 4xx errors except HTTP 429.",
        "label": "A_STRONGER",
        "category": "v31:directional_extra_bound",
    },
    {
        "rule_a": "Path parameters containing '..', symlinks, or null bytes are rejected before any filesystem lookup occurs.",
        "rule_b": "Path parameters containing '..' segments are rejected before any filesystem lookup occurs.",
        "label": "A_STRONGER",
        "category": "v31:directional_extra_refusal",
    },
    {
        "rule_a": "Every database migration script must run inside a single transaction and acquire a schema advisory lock before executing.",
        "rule_b": "Every database migration script must run inside a single transaction.",
        "label": "A_STRONGER",
        "category": "v31:directional_extra_clause",
    },
    {
        "rule_a": "Exported JSONL audit files omit stack traces, redact bearer tokens, and sign each file with an HMAC footer.",
        "rule_b": "Exported JSONL audit files omit stack traces and store only structured error codes and messages.",
        "label": "A_STRONGER",
        "category": "v31:directional_extra_clause",
    },
    {
        "rule_a": "The search index excludes soft-deleted documents so only published items are returned.",
        "rule_b": "The search index excludes soft-deleted, draft, and expired documents so only currently active published items are returned.",
        "label": "B_STRONGER",
        "category": "v31:directional_extra_refusal",
    },
    {
        "rule_a": "Uploaded CSV files must be valid UTF-8 and are rejected with HTTP 400 if decoding fails.",
        "rule_b": "Uploaded CSV files must be valid UTF-8, under 10 MiB, and contain a recognized header row or are rejected with HTTP 400.",
        "label": "B_STRONGER",
        "category": "v31:directional_extra_refusal",
    },
    {
        "rule_a": "The cache key includes the normalized query hash.",
        "rule_b": "The cache key includes the tenant ID, schema major version, and normalized query hash.",
        "label": "B_STRONGER",
        "category": "v31:directional_extra_clause",
    },
    {
        "rule_a": "The healthz endpoint responds with HTTP 200 without querying external APIs.",
        "rule_b": "The healthz endpoint responds with HTTP 200 within 50ms without querying external APIs and includes the running build SHA.",
        "label": "B_STRONGER",
        "category": "v31:directional_extra_bound",
    },
    {
        "rule_a": "The queue consumer commits offsets only after the downstream sink acknowledges persistence.",
        "rule_b": "The queue consumer commits offsets only after the downstream sink acknowledges persistence and verifies row checksums.",
        "label": "B_STRONGER",
        "category": "v31:directional_extra_clause",
    },
    {
        "rule_a": "The CLI exits with code 0 when --check finds zero formatting diffs.",
        "rule_b": "The CLI exits with code 0 when --check finds zero formatting diffs and prints a unified diff to stderr for every offending file before exiting 1.",
        "label": "B_STRONGER",
        "category": "v31:directional_extra_clause",
    },
]

OUT_PATH.write_text(json.dumps(PAIRS, indent=2) + "\n", encoding="utf-8")
print(f"Wrote {len(PAIRS)} v3.1 patch pairs -> {OUT_PATH}")
print("Label distribution:", dict(collections.Counter(p["label"] for p in PAIRS)))
print("Category distribution:", dict(collections.Counter(p["category"] for p in PAIRS)))
