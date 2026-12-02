#!/usr/bin/env python3
"""
Create a fresh, isolated, immutable run folder under `experiments/decision-model/runs/`
so no two runs ever overwrite or cross-read each other.

Usage:
  python3 src/eval/new_run.py --repo ar --slug flash-lite-no-noisy-ids --split DEV --hypothesis "Suppressing Nearest-neighbor on clean items and FAM-IDs below 0.70 improves flash_lite DEP-L8 & ungrouped preservation"
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import subprocess
from pathlib import Path

EXP_DIR = Path(__file__).resolve().parents[2]
RUNS_DIR = EXP_DIR / "runs"

REPO_PATHS = {
    "ar": Path(__file__).resolve().parents[3] / "ar-coordination/memory-repos/ar-agents-remember",
    "rh": Path(__file__).resolve().parents[3] / "ar-coordination/memory-repos/ar-rh-proof-skeleton",
}


def sha256_file(p: Path) -> str | None:
    if not p.exists():
        return None
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def git_head(repo: Path) -> str:
    return subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()


def next_run_number() -> int:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    nums = []
    for d in RUNS_DIR.iterdir():
        if d.is_dir():
            for part in d.name.split("_"):
                if part.startswith("run") and part[3:].isdigit():
                    nums.append(int(part[3:]))
    return max(nums, default=0) + 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", choices=["ar", "rh"], required=True)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--split", choices=["DEV", "BLIND"], required=True)
    parser.add_argument("--hypothesis", required=True)
    args = parser.parse_args()

    today = datetime.datetime.now().strftime("%Y%m%d")
    num = next_run_number()
    clean_slug = "".join(c if c.isalnum() or c == "-" else "-" for c in args.slug.lower()).strip("-")
    run_id = f"{today}_run{num:03d}_{args.repo}_{clean_slug}"
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    (run_dir / "snapshots").mkdir()
    (run_dir / "raw").mkdir()

    repo_path = REPO_PATHS[args.repo]
    manifest = {
        "run_id": run_id,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repo_key": args.repo,
        "repo_path": str(repo_path),
        "repo_head_at_creation": git_head(repo_path),
        "split": args.split,
        "hypothesis": args.hypothesis,
        "protocol": f"protocols/protocol_{args.repo}.md",
        "system1_artifacts": {
            "preflight_script_sha16": sha256_file(EXP_DIR / "src" / "preflight" / "curator_preflight_v2.py"),
            "family_router_cal_sha16": sha256_file(EXP_DIR / "models" / "ar-family-router-v2" / "calibration.json"),
            "spec_relation_cal_sha16": sha256_file(EXP_DIR / "models" / "ar-spec-relation-v3.1" / "calibration.json"),
        },
        "status": "initialized",
    }
    (run_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Created isolated run folder: {run_dir}")


if __name__ == "__main__":
    main()
