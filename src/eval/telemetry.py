#!/usr/bin/env python3
"""
Gate 4 — Fail-Closed Per-Run & Per-Item Telemetry Schema (`src/eval/telemetry.py`, v2).

Enforces DeepSeek + Opus + Riemann + Grok requirements:
  - Per-run `RunRecord` AND per-item `ItemRecord` schemas.
  - Truly fail-closed `assert_valid_for_comparison()`: rejects missing/malformed
    `dataset_sha256`, `holdout_sha256` (on blind runs), `prompt_sha256`,
    `raw_output_path`, `raw_output_sha256`, `scorer_version`, `snapshot_ref`,
    `seed`, `temperature`, `exit_code != 0`, `parse_error`, or `concurrency < 1`.
  - When `fail_closed=True`, writes invalid records to a `.FAILED.json` sidecar before
    raising so evidence of a crashed run is never silently discarded.
"""

from __future__ import annotations

import datetime
import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

HEX_SHA_RE = re.compile(r"^[0-9a-f]{12,64}$")


@dataclass
class TokenUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_read_tokens: int | None = None
    total_tokens: int | None = None

    @property
    def uncached_in_plus_out(self) -> int | None:
        if self.input_tokens is None or self.output_tokens is None:
            return None
        return self.input_tokens + self.output_tokens


@dataclass
class ItemRecord:
    item_id: str
    suite_key: str
    arm: str
    repeat: int
    strict_at_ok: bool
    missing: bool
    parse_error: bool
    valid_id: bool
    target_origin: str | None = None
    hist_action: str | None = None
    pred_action: str | None = None
    hist_inv_id: str | None = None
    pred_target: str | None = None
    pred_family_action: str | None = None
    pred_family_id: str | None = None


@dataclass
class RunRecord:
    run_id: str
    suite_key: str
    arm: str  # "A1_control_raw" | "A2_product_baseline" | "B2_product_plus_s1"
    repeat: int
    provider: str
    model: str
    model_version: str
    effort: str | None
    dataset_sha256: str | None
    holdout_sha256: str | None
    prompt_sha256: str | None
    model_checkpoint_sha256: str | None
    s1_output_sha256: str | None
    scorer_version: str
    harness_version: str
    snapshot_ref: str
    seed: int | None
    temperature: float | None
    concurrency: int
    retry_count: int
    exit_code: int
    wall_sec: float
    preflight_sec: float
    preflight_device: str  # "none" | "cpu" | "cuda"
    tool_calls: int | None
    is_blind_holdout: bool = True
    tokens: TokenUsage = field(default_factory=TokenUsage)
    parse_error: str | None = None
    raw_output_path: str | None = None
    raw_output_sha256: str | None = None
    scored: dict[str, Any] = field(default_factory=dict)
    items: list[ItemRecord] = field(default_factory=list)
    recorded_at: str = field(default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).isoformat())

    def assert_valid_for_comparison(self) -> None:
        tag = f"{self.run_id}/{self.suite_key}/{self.arm}/r{self.repeat}"
        if self.exit_code != 0:
            raise RuntimeError(f"Non-zero exit_code={self.exit_code} in {tag}")
        if self.parse_error:
            raise RuntimeError(f"Parse error in {tag}: {self.parse_error}")
        if self.concurrency < 1:
            raise ValueError(f"concurrency must be >= 1 in {tag}")
        if not self.dataset_sha256 or not HEX_SHA_RE.match(self.dataset_sha256.lower()):
            raise ValueError(f"Missing or malformed dataset_sha256 in {tag}: {self.dataset_sha256!r}")
        if self.is_blind_holdout and (not self.holdout_sha256 or not HEX_SHA_RE.match(self.holdout_sha256.lower())):
            raise ValueError(f"Missing or malformed holdout_sha256 for blind run in {tag}: {self.holdout_sha256!r}")
        if not self.prompt_sha256 or not HEX_SHA_RE.match(self.prompt_sha256.lower()):
            raise ValueError(f"Missing or malformed prompt_sha256 in {tag}: {self.prompt_sha256!r}")
        if not self.raw_output_path:
            raise ValueError(f"Missing raw_output_path in {tag}")
        if not self.raw_output_sha256 or not HEX_SHA_RE.match(self.raw_output_sha256.lower()):
            raise ValueError(f"Missing or malformed raw_output_sha256 in {tag}")
        if not self.scorer_version or not self.snapshot_ref:
            raise ValueError(f"Missing scorer_version or snapshot_ref in {tag}")
        if self.seed is None or self.temperature is None:
            raise ValueError(f"Missing seed or temperature in {tag}")

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["tokens"]["uncached_in_plus_out"] = self.tokens.uncached_in_plus_out
        return d


def write_telemetry(records: list[RunRecord], out_path: Path, fail_closed: bool = True) -> None:
    payload = [r.to_dict() for r in records]
    if fail_closed:
        errs = []
        for r in records:
            try:
                r.assert_valid_for_comparison()
            except Exception as exc:
                errs.append(str(exc))
        if errs:
            failed_path = out_path.with_suffix(".FAILED.json")
            failed_path.write_text(
                json.dumps({"validation_errors": errs, "records": payload}, indent=2) + "\n",
                encoding="utf-8",
            )
            raise RuntimeError(f"Telemetry validation failed ({len(errs)} error(s)); saved diagnostics to {failed_path}: {errs[0]}")
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
