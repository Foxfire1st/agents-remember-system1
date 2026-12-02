#!/usr/bin/env python3
"""
Gate 5 Stage 2 — Prepare Frozen Blind Hold-Out Evaluation Pack
(`src/eval/prepare_stage2_pack.py`).

1. Runs fail-closed `check_leakage_ancestry.py` (with `--components` + DEV registry +
   BGE near-copy + `.sha256` sidecars) on ALL 3 frozen blind hold-outs before exporting
   a single snapshot.
2. Exports isolated read-only `git archive` snapshots (`knowledge` + `onboarding`) into
   `runs/<run_id>/snapshots/<suite_key>/`.
3. Computes & caches:
   - `A2_product_baseline` (`ProductBaselineIndex.query`, full statements)
   - `B2_product_plus_s1` (`System1PreflightV41.query`, full statements, using the frozen
     `val_hist`-median v4.1 checkpoint + cutoff-clean `ar-family-router-v2-efc680322`).
4. Reports deterministic retrieval recall diagnostics (`A2` vs `S1` gold-target recall
   and mint high-confidence FP rate) and writes `pack.json` + `MANIFEST.json`.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "eval"))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "preflight"))

import check_leakage_ancestry as cla  # noqa: E402
import curator_preflight_v41 as pf41  # noqa: E402
import product_baseline as pb  # noqa: E402
import strict_scorer as sc  # noqa: E402

HOLDOUT_FILES = [
    ("AR-BLIND-POST-EFC680322", PROJECT_ROOT / "datasets" / "holdouts" / "AR-BLIND-POST-EFC680322.json"),
    ("RH-BLIND-POST-R18", PROJECT_ROOT / "datasets" / "holdouts" / "RH-BLIND-POST-R18.json"),
    ("RH-ZERO-SHOT-PRE-R18-UNSEEN", PROJECT_ROOT / "datasets" / "holdouts" / "RH-ZERO-SHOT-PRE-R18-UNSEEN.json"),
]
COMPONENTS_PATH = PROJECT_ROOT / "protocols" / "registry" / "s1_components_gate5.json"
DEV_REG_PATH = PROJECT_ROOT / "protocols" / "registry" / "dev_inspected_registry.json"
DATASET_PATH = PROJECT_ROOT / "datasets" / "dataset_v4.1" / "all_records.json"
PREREG_PATH = PROJECT_ROOT / "protocols" / "pre_registration_gate5.md"


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def export_snapshot(repo: Path, base_sha: str, dest: Path) -> None:
    if dest.exists():
        return
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="snap_tar_") as td:
        tp = Path(td) / "s.tar"
        subprocess.run(
            ["git", "-C", str(repo), "archive", "--format=tar", "-o", str(tp), base_sha, "knowledge", "onboarding"],
            check=True,
        )
        with tarfile.open(tp) as tf:
            tf.extractall(dest, filter="data")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--spec-model-dir", type=Path, required=True)
    parser.add_argument("--fam-model-dir", type=Path, default=PROJECT_ROOT / "models" / "ar-family-router-v2-efc680322")
    args = parser.parse_args()

    run_dir = PROJECT_ROOT / "runs" / args.run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "raw").mkdir(exist_ok=True)
    (run_dir / "snapshots").mkdir(exist_ok=True)

    # 1. Fail-closed leakage + component + DEV-registry check on ALL 3 frozen hold-outs!
    comps = json.loads(COMPONENTS_PATH.read_text(encoding="utf-8"))
    holdout_checks: dict[str, Any] = {}
    loaded_holdouts: list[tuple[str, dict[str, Any], str]] = []
    for hname, hpath in HOLDOUT_FILES:
        rep, _ = cla.check_holdout(
            hpath,
            DATASET_PATH,
            check_near_copy_cos=True,
            near_copy_thr=0.98,
            require_sidecar=True,
            dev_registry_path=DEV_REG_PATH,
            components=comps,
        )
        if not rep["ok"]:
            print(f"FATAL: Leakage check failed for {hname}: {json.dumps(rep['failures'], indent=2)}", file=sys.stderr)
            sys.exit(2)
        holdout_checks[hname] = {
            "manifest_sha256": rep["manifest_sha256"],
            "total_suites": rep["total_suites"],
            "total_items": rep["total_items"],
            "target_origin_counts": rep["target_origin_counts"],
            "ok": True,
        }
        loaded_holdouts.append((hname, json.loads(hpath.read_text(encoding="utf-8")), rep["manifest_sha256"]))
        print(f"[LEAKAGE OK] {hname}: SHA={rep['manifest_sha256'][:12]} | suites={rep['total_suites']} | items={rep['total_items']}", flush=True)

    # 2. Load System-1 v4.1 models once on GPU
    s1 = pf41.System1PreflightV41(spec_model_dir=args.spec_model_dir, fam_model_dir=args.fam_model_dir)
    spec_meta = json.loads((args.spec_model_dir / "metadata.json").read_text(encoding="utf-8"))
    fam_meta = json.loads((args.fam_model_dir / "metadata.json").read_text(encoding="utf-8"))

    suites_pack: dict[str, Any] = {}
    diag = {
        "updates_total": 0,
        "a2_impact_or_fts_target_recall": 0,
        "s1_top6_target_recall": 0,
        "s1_top1_target_hit": 0,
        "s1_top1_target_p_ge_050": 0,
        "mints_total": 0,
        "s1_mint_top1_p_ge_070_fp": 0,
        "s1_mint_top1_p_ge_050_fp": 0,
    }

    for hname, ho, hsha in loaded_holdouts:
        _repo_raw = Path(ho["repo_path"]).expanduser()
        repo = _repo_raw if _repo_raw.is_absolute() else (PROJECT_ROOT / _repo_raw).resolve()
        repo_key = ho["repo_key"]
        for s in ho["suites"]:
            skey = s["suite_key"]
            snap_dir = run_dir / "snapshots" / skey
            export_snapshot(repo, s["base_sha"], snap_dir)

            pb_idx = pb.ProductBaselineIndex(snap_dir)
            s1_idx = s1.index_snapshot(snap_dir)

            pack_items = []
            a2_total_ms = 0.0
            s1_total_ms = 0.0
            for it in s["items"]:
                a2_res = pb_idx.query(it["draft_statement"], it["touched_files"])
                s1_res = s1.query(s1_idx, it["draft_statement"], it["touched_files"])
                a2_total_ms += a2_res["latency_ms"]
                s1_total_ms += s1_res["latency_ms"]

                a2_block = pb.format_product_baseline_block(a2_res)
                s1_block = pf41.format_v41_advisory_block(s1_res)

                ht = it["historical_truth"]
                if ht["action"] == "UPDATE_EXISTING":
                    diag["updates_total"] += 1
                    a2_ids = {x["id"] for x in a2_res["impact"]["invariants"]} | {x["id"] for x in a2_res["search"]}
                    if ht["inv_id"] in a2_ids:
                        diag["a2_impact_or_fts_target_recall"] += 1
                    s1_ids = [x["id"] for x in s1_res["invariants"]]
                    if ht["inv_id"] in s1_ids:
                        diag["s1_top6_target_recall"] += 1
                    if s1_ids and s1_ids[0] == ht["inv_id"]:
                        diag["s1_top1_target_hit"] += 1
                        if s1_res["invariants"][0]["p_same_guarantee"] >= 0.50:
                            diag["s1_top1_target_p_ge_050"] += 1
                else:
                    diag["mints_total"] += 1
                    if s1_res["invariants"]:
                        top_p = s1_res["invariants"][0]["p_same_guarantee"]
                        if top_p >= 0.70:
                            diag["s1_mint_top1_p_ge_070_fp"] += 1
                        if top_p >= 0.50:
                            diag["s1_mint_top1_p_ge_050_fp"] += 1

                pack_items.append({
                    **it,
                    "product_baseline": a2_res,
                    "product_baseline_block": a2_block,
                    "system1_v41": s1_res,
                    "system1_v41_block": s1_block,
                })

            suites_pack[skey] = {
                "suite_key": skey,
                "holdout_name": hname,
                "holdout_sha256": hsha,
                "repo_key": repo_key,
                "era": s["era"],
                "commit_sha": s["commit_sha"],
                "base_sha": s["base_sha"],
                "snapshot_dir": snap_dir.relative_to(PROJECT_ROOT).as_posix(),
                "a2_preflight_total_ms": round(a2_total_ms, 2),
                "s1_preflight_total_ms": round(s1_total_ms, 2),
                "items": pack_items,
            }

    pack_payload = {
        "schema": "ar-stage2-blind-eval-pack/v1",
        "run_id": args.run_id,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "dataset_sha256": cla.sha256_file(DATASET_PATH),
        "prereg_sha256": cla.sha256_file(PREREG_PATH),
        "spec_model_dir": str(args.spec_model_dir),
        "spec_model_checkpoint_sha256": spec_meta["model_checkpoint_sha256"],
        "fam_model_dir": str(args.fam_model_dir),
        "fam_model_checkpoint_sha256": fam_meta["model_checkpoint_sha256"],
        "scorer_version": sc.SCORER_VERSION,
        "holdout_checks": holdout_checks,
        "retrieval_diagnostics": diag,
        "suites": suites_pack,
    }
    pack_bytes = (json.dumps(pack_payload, indent=2) + "\n").encode("utf-8")
    (run_dir / "pack.json").write_bytes(pack_bytes)
    s1_out_sha = hashlib.sha256(pack_bytes).hexdigest()

    manifest = {
        "schema": "ar-stage2-blind-eval-manifest/v1",
        "run_id": args.run_id,
        "split": "BLIND",
        "created_at": pack_payload["created_at"],
        "dataset_sha256": pack_payload["dataset_sha256"],
        "prereg_sha256": pack_payload["prereg_sha256"],
        "spec_model_dir": str(args.spec_model_dir),
        "spec_model_checkpoint_sha256": spec_meta["model_checkpoint_sha256"],
        "fam_model_dir": str(args.fam_model_dir),
        "fam_model_checkpoint_sha256": fam_meta["model_checkpoint_sha256"],
        "pack_sha256": s1_out_sha,
        "scorer_version": sc.SCORER_VERSION,
        "preflight_device": s1.device,
        "holdouts": holdout_checks,
        "retrieval_diagnostics": diag,
    }
    (run_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"\nPrepared Stage 2 pack -> {run_dir / 'pack.json'} (SHA={s1_out_sha[:12]})")
    print(f"Retrieval Diagnostics (S1-only vs A2-only, zero LLM calls yet):")
    print(json.dumps(diag, indent=2))


if __name__ == "__main__":
    main()
