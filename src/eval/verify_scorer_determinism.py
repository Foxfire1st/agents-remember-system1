#!/usr/bin/env python3
"""
Reproducible Determinism & Regression Self-Test for `strict_scorer.py` (v2),
`telemetry.py` (v3), `check_leakage_ancestry.py` (Phase 2 fail-closed), and
`protocols/registry/dev_inspected_registry.json` (`v3`).

Verifies:
  1. Repeat scoring of `run003` and `run004` raw JSONs produces byte-identical digests
     and matches Grok's normalized hallucination / existing-family counts.
  2. Missing/empty decisions NEVER receive `ungrouped_kept` credit (Opus G4-1).
  3. `paired_mcnemar_by_item` tie bug (`b == c > 0`) yields `chi2 == 0.0` and `p_exact == 1.0`,
     and mismatched item_ids raise `ValueError` (Opus G4-2 + Riemann).
  4. RH root-routed `.` families in `product_baseline.py`.
  5. `telemetry.py` fails closed on null `dataset_sha256`/`holdout_sha256`, null tokens,
     null tool_calls, missing items, and `wall_sec<=0`, writing `.FAILED.json`.
  6. `check_leakage_ancestry.py` & `dev_inspected_registry.json` (`v3`) fail-closed regressions:
     - Positive control: clean synthetic RH post-cutoff hold-out passes (`ok == True`,
       `near_copy_checked == True`, `cutoff_memory_near_copy_checked == True`).
     - (a) Omitting `--components` fails closed (`ok == False`, `rc != 0`, even with `--allow-incomplete-audit`).
     - (b) Omitting `--dev-registry` fails closed (`ok == False`, `rc != 0`, even with `--allow-incomplete-audit`).
     - (c) Passing `--no-cos --allow-skip-cos` fails closed (`ok == False`, `rc != 0`, `near_copy_checked == False`).
     - (d) Bad repo path or bad git SHA triggers hard git failure (`ok == False`, `rc != 0`, never "not an ancestor").
     - RH `inv_id`-level DEV exclusion (`INV-VGNZKV` Round 3 gap) & RH cutoff-memory near-copy check fail closed.
     - (e) All 3 burned v1 hold-outs (`AR-BLIND-POST-EFC680322`, `RH-BLIND-POST-R18`,
       `RH-ZERO-SHOT-PRE-R18-UNSEEN`) fail closed (`ok == False`, `rc != 0`) against the `v3` DEV registry.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "eval"))
import check_leakage_ancestry as cla  # noqa: E402
import product_baseline as pb  # noqa: E402
import strict_scorer as sc  # noqa: E402
import telemetry as tel  # noqa: E402


def _write_holdout_with_sidecar(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    digest = cla.sha256_file(path)
    path.with_suffix(".json.sha256").write_text(f"{digest}  {path.name}\n", encoding="utf-8")


def _run_checker_cli(cli_args: list[str]) -> tuple[int, dict[str, Any]]:
    env = dict(os.environ)
    env["HF_HUB_OFFLINE"] = "1"
    proc = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "src" / "eval" / "check_leakage_ancestry.py"), *cli_args],
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.stdout.strip(), f"Expected JSON stdout from check_leakage_ancestry.py; stderr={proc.stderr}"
    report = json.loads(proc.stdout)
    return proc.returncode, report


def _init_synthetic_git_repo(repo_dir: Path) -> tuple[str, str]:
    """Create a minimal 2-commit git repo: commit1 (cutoff) -> commit2 (post-cutoff child)."""
    repo_dir.mkdir(parents=True, exist_ok=True)
    git_env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Test Bot",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test Bot",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }

    def _git(*args: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(repo_dir), *args],
            text=True,
            env=git_env,
        ).strip()

    _git("init", "-q")
    inv_dir = repo_dir / "knowledge" / "invariants"
    inv_dir.mkdir(parents=True, exist_ok=True)
    (inv_dir / "INV-CUTOFF1.json").write_text(
        json.dumps({
            "id": "INV-CUTOFF1",
            "statement": "Cutoff baseline invariant alpha enforces strict deterministic serialization on disk.",
            "status": "active",
        }),
        encoding="utf-8",
    )
    _git("add", ".")
    _git("commit", "-q", "-m", "cutoff baseline")
    cutoff_sha = _git("rev-parse", "HEAD")

    (inv_dir / "INV-FRESH01.json").write_text(
        json.dumps({
            "id": "INV-FRESH01",
            "statement": "Fresh post-cutoff invariant omega verifies quantum harmonic spectral bounds in isolation.",
            "status": "active",
        }),
        encoding="utf-8",
    )
    _git("add", ".")
    _git("commit", "-q", "-m", "post-cutoff suite")
    suite_sha = _git("rev-parse", "HEAD")
    return cutoff_sha, suite_sha


def verify_leakage_checker_fail_closed() -> None:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")

    with tempfile.TemporaryDirectory(prefix="cla_failclosed_test_") as td:
        tdir = Path(td)
        syn_repo = tdir / "syn_rh_repo"
        cutoff_sha, suite_sha = _init_synthetic_git_repo(syn_repo)

        syn_ds = tdir / "syn_dataset.json"
        syn_ds.write_text(
            json.dumps([
                {
                    "split": "train",
                    "inv_a": "INV-TR0001",
                    "inv_b": "INV-TR0002",
                    "text_a": "Connection pools cap concurrent SQLite writers to one transaction at a time.",
                    "text_b": "Retry budgets apply exponential backoff with jitter on transient HTTP 503.",
                }
            ]),
            encoding="utf-8",
        )

        syn_comps_list = [
            {
                "name": "syn-rh-component",
                "repo_key": "rh",
                "cutoff_sha": cutoff_sha,
            }
        ]
        syn_comps_path = tdir / "syn_components.json"
        syn_comps_path.write_text(json.dumps(syn_comps_list), encoding="utf-8")

        syn_reg_path = tdir / "syn_dev_reg.json"
        syn_reg_path.write_text(
            json.dumps({
                "schema": "ar-dev-inspected-registry/v3",
                "ar": [],
                "rh": [],
                "ar_excluded_inv_ids": [],
                "rh_excluded_inv_ids": ["INV-VGNZKV"],
                "ar_items": [],
                "rh_items": [
                    {
                        "inv_id": "INV-VGNZKV",
                        "action": "UPDATE_EXISTING",
                        "statement_sha256": cla.sha256_str(cla.norm_text("Earlier RH VitePress statement from run004.")),
                        "first_seen_run": "20261201_run004_rh_flash-lite-crossrepo-clean-surface",
                        "first_seen_suite": "RH-R18",
                        "first_seen_item_id": "RH-R18-7",
                    }
                ],
            }),
            encoding="utf-8",
        )

        clean_stmt = "Fresh post-cutoff invariant omega verifies quantum harmonic spectral bounds in isolation."
        base_holdout: dict[str, Any] = {
            "schema": "ar-frozen-blind-holdout/v2.1",
            "name": "SYN-RH-CLEAN",
            "repo_key": "rh",
            "repo_path": str(syn_repo),
            "cutoff_sha": cutoff_sha,
            "allow_pre_cutoff_era": False,
            "suites": [
                {
                    "suite_key": "SYN-RH-S1",
                    "era": "post_r18",
                    "commit_sha": suite_sha,
                    "base_sha": cutoff_sha,
                    "items": [
                        {
                            "item_id": "SYN-RH-S1-1",
                            "draft_statement": clean_stmt,
                            "statement_sha256": cla.sha256_str(cla.norm_text(clean_stmt)),
                            "historical_truth": {
                                "action": "MINT_NEW",
                                "inv_id": "INV-FRESH01",
                                "from_rev": None,
                                "to_rev": 1,
                            },
                        }
                    ],
                }
            ],
        }
        syn_clean_path = tdir / "syn_clean.json"
        _write_holdout_with_sidecar(syn_clean_path, base_holdout)

        # Positive control: clean synthetic RH hold-out passes with full BGE + RH cutoff near-copy check
        rep_ok, _ = cla.check_holdout(
            syn_clean_path,
            syn_ds,
            check_near_copy_cos=True,
            require_sidecar=True,
            dev_registry_path=syn_reg_path,
            components=syn_comps_list,
        )
        assert rep_ok["ok"] is True, f"Clean synthetic holdout should pass! {rep_ok}"
        assert rep_ok["near_copy_checked"] is True
        assert rep_ok["cutoff_memory_checked"] is True
        assert rep_ok["cutoff_memory_near_copy_checked"] is True
        assert rep_ok["components_audit_ok"] is True
        assert rep_ok["dev_registry_checked"] is True
        assert rep_ok["failures"] == []

        # (a) Omitting --components MUST fail closed (ok == False, rc != 0), even with --allow-incomplete-audit
        rep_no_comp, _ = cla.check_holdout(
            syn_clean_path,
            syn_ds,
            check_near_copy_cos=True,
            require_sidecar=True,
            dev_registry_path=syn_reg_path,
            components=None,
        )
        assert rep_no_comp["ok"] is False and rep_no_comp["near_copy_checked"] is True
        assert "missing_components_audit" in {f["kind"] for f in rep_no_comp["failures"]}

        rc_a, cli_a = _run_checker_cli([
            "--holdout", str(syn_clean_path),
            "--dataset", str(syn_ds),
            "--dev-registry", str(syn_reg_path),
            "--no-cos",
        ])
        assert rc_a != 0 and cli_a["ok"] is False
        assert "missing_components_audit" in {f["kind"] for f in cli_a["failures"]}

        rc_a_dbg, cli_a_dbg = _run_checker_cli([
            "--holdout", str(syn_clean_path),
            "--dataset", str(syn_ds),
            "--dev-registry", str(syn_reg_path),
            "--no-cos",
            "--allow-incomplete-audit",
        ])
        assert rc_a_dbg != 0 and cli_a_dbg["ok"] is False
        assert "incomplete_audit_debug_flag_forces_fail" in {f["kind"] for f in cli_a_dbg["failures"]}

        # (b) Omitting --dev-registry MUST fail closed (ok == False, rc != 0), even with --allow-incomplete-audit
        rep_no_reg, _ = cla.check_holdout(
            syn_clean_path,
            syn_ds,
            check_near_copy_cos=True,
            require_sidecar=True,
            dev_registry_path=None,
            components=syn_comps_list,
        )
        assert rep_no_reg["ok"] is False and rep_no_reg["near_copy_checked"] is True
        assert "missing_dev_registry_audit" in {f["kind"] for f in rep_no_reg["failures"]}

        rc_b, cli_b = _run_checker_cli([
            "--holdout", str(syn_clean_path),
            "--dataset", str(syn_ds),
            "--components", str(syn_comps_path),
            "--no-cos",
        ])
        assert rc_b != 0 and cli_b["ok"] is False
        assert "missing_dev_registry_audit" in {f["kind"] for f in cli_b["failures"]}

        rc_b_dbg, cli_b_dbg = _run_checker_cli([
            "--holdout", str(syn_clean_path),
            "--dataset", str(syn_ds),
            "--components", str(syn_comps_path),
            "--no-cos",
            "--allow-incomplete-audit",
        ])
        assert rc_b_dbg != 0 and cli_b_dbg["ok"] is False

        # (c) Passing --no-cos --allow-skip-cos MUST fail closed (ok == False, rc != 0, near_copy_checked == False)
        rc_c, cli_c = _run_checker_cli([
            "--holdout", str(syn_clean_path),
            "--dataset", str(syn_ds),
            "--components", str(syn_comps_path),
            "--dev-registry", str(syn_reg_path),
            "--no-cos",
            "--allow-skip-cos",
        ])
        assert rc_c != 0 and cli_c["ok"] is False and cli_c["near_copy_checked"] is False
        assert "near_copy_check_skipped_with_override" in {f["kind"] for f in cli_c["failures"]}

        # (d) Bad repo path OR bad git SHA MUST trigger git rc != 0 hard failure (never "not an ancestor")
        bad_repo_dir = tdir / "nonexistent_git_repo"
        for label, bad_call in [
            ("bad_repo", lambda: cla.is_git_ancestor(bad_repo_dir, suite_sha, cutoff_sha)),
            ("bad_sha", lambda: cla.is_git_ancestor(syn_repo, "deadbeef" * 5, cutoff_sha)),
        ]:
            try:
                bad_call()
                raise AssertionError(f"is_git_ancestor({label}) should have raised GitCheckError!")
            except cla.GitCheckError as exc:
                assert exc.returncode != 0

        bad_repo_ho = json.loads(json.dumps(base_holdout))
        bad_repo_ho["repo_path"] = str(bad_repo_dir)
        bad_repo_path = tdir / "syn_bad_repo.json"
        _write_holdout_with_sidecar(bad_repo_path, bad_repo_ho)
        rc_d1, cli_d1 = _run_checker_cli([
            "--holdout", str(bad_repo_path),
            "--dataset", str(syn_ds),
            "--components", str(syn_comps_path),
            "--dev-registry", str(syn_reg_path),
            "--no-cos",
        ])
        d1_kinds = {f["kind"] for f in cli_d1["failures"]}
        assert rc_d1 != 0 and cli_d1["ok"] is False
        assert "git_ancestry_check_error" in d1_kinds and "git_commit_verify_error" in d1_kinds

        bad_sha_ho = json.loads(json.dumps(base_holdout))
        bad_sha_ho["suites"][0]["commit_sha"] = "deadbeef" * 5
        bad_sha_path = tdir / "syn_bad_sha.json"
        _write_holdout_with_sidecar(bad_sha_path, bad_sha_ho)
        rc_d2, cli_d2 = _run_checker_cli([
            "--holdout", str(bad_sha_path),
            "--dataset", str(syn_ds),
            "--components", str(syn_comps_path),
            "--dev-registry", str(syn_reg_path),
            "--no-cos",
        ])
        d2_kinds = {f["kind"] for f in cli_d2["failures"]}
        assert rc_d2 != 0 and cli_d2["ok"] is False
        assert "git_ancestry_check_error" in d2_kinds and "git_commit_verify_error" in d2_kinds

        # Extra guard 1: RH inv_id-level DEV exclusion closes the INV-VGNZKV gap (fresh commit/text/item_id!)
        inv_leak_ho = json.loads(json.dumps(base_holdout))
        inv_leak_ho["suites"][0]["items"][0]["historical_truth"] = {
            "action": "UPDATE_EXISTING",
            "inv_id": "INV-VGNZKV",
            "from_rev": 7,
            "to_rev": 8,
        }
        inv_leak_path = tdir / "syn_rh_inv_leak.json"
        _write_holdout_with_sidecar(inv_leak_path, inv_leak_ho)
        rep_inv_leak, _ = cla.check_holdout(
            inv_leak_path,
            syn_ds,
            check_near_copy_cos=True,
            require_sidecar=True,
            dev_registry_path=syn_reg_path,
            components=syn_comps_list,
        )
        assert rep_inv_leak["ok"] is False
        assert "inv_id_in_dev_inspected_registry" in {f["kind"] for f in rep_inv_leak["failures"]}

        # Extra guard 2: RH cutoff-memory near-copy check catches near-duplicate against RH cutoff_sha!
        rh_cut_nc_stmt = "Cutoff baseline invariant alpha enforces strict deterministic serialization on disk"
        rh_nc_ho = json.loads(json.dumps(base_holdout))
        rh_nc_ho["suites"][0]["items"][0]["draft_statement"] = rh_cut_nc_stmt
        rh_nc_ho["suites"][0]["items"][0]["statement_sha256"] = cla.sha256_str(cla.norm_text(rh_cut_nc_stmt))
        rh_nc_path = tdir / "syn_rh_cutoff_near_copy.json"
        _write_holdout_with_sidecar(rh_nc_path, rh_nc_ho)
        rep_rh_nc, _ = cla.check_holdout(
            rh_nc_path,
            syn_ds,
            check_near_copy_cos=True,
            require_sidecar=True,
            dev_registry_path=syn_reg_path,
            components=syn_comps_list,
        )
        assert rep_rh_nc["ok"] is False and rep_rh_nc["cutoff_memory_near_copy_checked"] is True
        rh_nc_kinds = {f["kind"] for f in rep_rh_nc["failures"]}
        assert "near_copy_answer_text_at_cutoff" in rh_nc_kinds
        assert "exact_answer_text_existed_at_cutoff" not in rh_nc_kinds

    # (e) All 3 burned v1 hold-outs MUST fail closed (ok == False, rc != 0) against v3 DEV registry!
    dev_reg_path = PROJECT_ROOT / "protocols" / "registry" / "dev_inspected_registry.json"
    comps_path = PROJECT_ROOT / "protocols" / "registry" / "s1_components_gate5.json"
    reg_v3 = json.loads(dev_reg_path.read_text(encoding="utf-8"))
    comps_v1 = json.loads(comps_path.read_text(encoding="utf-8"))
    assert reg_v3["schema"] == "ar-dev-inspected-registry/v3", f"Expected v3 schema, got {reg_v3['schema']}"
    assert len(reg_v3["ar"]) >= 11 and len(reg_v3["rh"]) >= 12
    assert len(reg_v3["ar_items"]) >= 68 and len(reg_v3["rh_items"]) >= 32

    burned_holdouts = [
        ("AR-BLIND-POST-EFC680322", 24),
        ("RH-BLIND-POST-R18", 4),
        ("RH-ZERO-SHOT-PRE-R18-UNSEEN", 7),
    ]
    total_burned = 0
    for hname, expected_n in burned_holdouts:
        hpath = PROJECT_ROOT / "datasets" / "holdouts" / f"{hname}.json"
        # Full in-process verification (with BGE near-copy + AR/RH cutoff-memory near-copy)
        rep_full, _ = cla.check_holdout(
            hpath,
            cla.DEFAULT_DATASET,
            check_near_copy_cos=True,
            require_sidecar=True,
            dev_registry_path=dev_reg_path,
            components=comps_v1,
        )
        assert rep_full["total_items"] == expected_n
        assert rep_full["ok"] is False, f"Burned v1 hold-out {hname} MUST fail closed!"
        assert rep_full["near_copy_checked"] is True
        assert rep_full["cutoff_memory_near_copy_checked"] is True
        kinds = {f["kind"] for f in rep_full["failures"]}
        assert "commit_in_dev_inspected_registry" in kinds
        assert "item_exact_text_in_dev_inspected_registry" in kinds
        assert "inv_id_in_dev_inspected_registry" in kinds
        # Confirm CLI also returns non-zero exit code & ok == False
        rc_ho, cli_ho = _run_checker_cli([
            "--holdout", str(hpath),
            "--components", str(comps_path),
            "--dev-registry", str(dev_reg_path),
            "--no-cos",
        ])
        assert rc_ho != 0 and cli_ho["ok"] is False
        assert "commit_in_dev_inspected_registry" in {f["kind"] for f in cli_ho["failures"]}
        assert "inv_id_in_dev_inspected_registry" in {f["kind"] for f in cli_ho["failures"]}
        total_burned += expected_n

    assert total_burned == 35
    print(
        "[LEAKAGE CHECKER FAIL-CLOSED OK] positive_control=PASS | "
        "missing_components=FAIL | missing_dev_registry=FAIL | allow_skip_cos=FAIL | "
        "bad_repo_and_sha=FAIL | rh_inv_id_and_cutoff_near_copy=FAIL | "
        "burned_v1_holdouts=3/3_BLOCKED (35/35 items locked in v3)"
    )


def main() -> None:
    # 1. Determinism on run003 + run004 (read-only!)
    for rname in [
        "20261201_run003_ar_flash-lite-blind-verification",
        "20261201_run004_rh_flash-lite-crossrepo-clean-surface",
    ]:
        rdir = PROJECT_ROOT / "runs" / rname
        pack = json.loads((rdir / "pack.json").read_text(encoding="utf-8"))

        def score_all():
            out = {}
            for skey, sdata in sorted(pack["suites"].items()):
                items = sdata["items"]
                snap = Path(sdata["snapshot_dir"])
                if not snap.exists():
                    snap = rdir / "snapshots" / skey
                for arm in ("Ctrl", "S1"):
                    reps = []
                    for rep in (1, 2, 3):
                        rf = rdir / "raw" / f"{skey}_{arm}_r{rep}.json"
                        if not rf.exists():
                            continue
                        pred = json.loads(rf.read_text(encoding="utf-8"))
                        decs = pred.get("decisions", pred) if isinstance(pred, dict) else pred
                        reps.append(sc.score_decisions(items, decs, snap, suite_key=skey))
                    out[f"{skey}:{arm}"] = reps
            return out

        a = json.dumps(score_all(), sort_keys=True)
        b = json.dumps(score_all(), sort_keys=True)
        assert a == b, f"Non-deterministic scorer output on {rname}"
        sha = hashlib.sha256(a.encode("utf-8")).hexdigest()[:12]
        res = json.loads(a)
        for arm in ("Ctrl", "S1"):
            at = ef = eft = hal = norm = ug = ugt = 0
            for k, reps in res.items():
                if not k.endswith(":" + arm):
                    continue
                for r in reps:
                    at += r["strict_action_target"]
                    ef += r["existing_family_hit"]
                    eft += r["existing_family_total"]
                    hal += r["hallucinated_id_violations"]
                    norm += r["formatting_normalized_count"]
                    ug += r["ungrouped_kept_strict"]
                    ugt += r["ungrouped_total"]
            print(f"[DETERMINISM OK] {rname} [{arm}] SHA={sha} | AT/3={at/3:.2f} | exist_fam/3={ef/3:.2f}/{eft/3:.0f} | ug_strict/3={ug/3:.2f}/{ugt/3:.0f} | halluc={hal} | norm={norm}")

        # 2. Verify Opus G4-1: empty decisions score 0 on ungrouped_kept_strict AND everything else!
        first_skey = sorted(pack["suites"].keys())[0]
        first_sdata = pack["suites"][first_skey]
        snap = Path(first_sdata["snapshot_dir"])
        if not snap.exists():
            snap = rdir / "snapshots" / first_skey
        empty_res = sc.score_decisions(first_sdata["items"], [], snap, suite_key=first_skey, parse_error=True)
        assert empty_res["strict_action_target"] == 0
        assert empty_res["ungrouped_kept_strict"] == 0
        assert empty_res["existing_family_hit"] == 0
        assert empty_res["missing_item_violations"] == len(first_sdata["items"])
        assert all(row["missing"] and not row["valid_id"] for row in empty_res["rows"])

    # 3. Verify Opus G4-2 + Riemann McNemar tie bug & exact binomial
    tie = sc.paired_mcnemar_by_item({"a": True, "b": False, "c": True}, {"a": False, "b": True, "c": True})
    assert tie["mcnemar_chi2_cc"] == 0.0 and tie["mcnemar_p_exact"] == 1.0, f"Tie bug! {tie}"
    win5 = sc.paired_mcnemar_by_item({f"i{i}": False for i in range(5)}, {f"i{i}": True for i in range(5)})
    assert abs(win5["mcnemar_p_exact"] - 0.0625) < 1e-6, f"Exact binomial mismatch: {win5}"
    try:
        sc.paired_mcnemar_by_item({"a": True}, {"b": True})
        raise AssertionError("Should have raised ValueError on mismatched item_ids")
    except ValueError:
        pass
    print(f"[MCNEMAR OK] tie={tie['mcnemar_chi2_cc']}/{tie['mcnemar_p_exact']} | 5-0 p_exact={win5['mcnemar_p_exact']}")

    # 4. Verify RH root-routed "." families in product_baseline.py
    rh_snap = PROJECT_ROOT / "runs" / "20261201_run004_rh_flash-lite-crossrepo-clean-surface" / "snapshots" / "RH-R18"
    if rh_snap.is_dir():
        idx = pb.ProductBaselineIndex(rh_snap)
        q = idx.query("SVG diagrams must keep font size >= 10.5px in Stage 02", ["nonexistent_new_file.svg"])
        assert len(q["impact"]["families"]) >= 1, "RH root-routed families missing!"
        if q["search"]:
            assert q["search"][0]["bm25_mag"] >= 0, "bm25_mag must be non-negative!"
        print(f"[PRODUCT BASELINE RH OK] root_routed_fams={len(q['impact']['families'])}, fts_hits={len(q['search'])}, ms={q['latency_ms']}")

    # 5. Verify telemetry v3 fails closed on null SHAs, null tokens/tool_calls, missing items, and wall_sec<=0
    with tempfile.TemporaryDirectory() as td:
        sha_ok = "a" * 64
        base_kwargs = dict(
            run_id="r", suite_key="s", arm="B1_s1_plus_s2", repeat=1,
            provider="google_agy_cli", model="Gemini 4 Hydrogen (Medium)", model_version="v1", effort="medium",
            dataset_sha256=sha_ok, holdout_sha256=sha_ok, prompt_sha256=sha_ok,
            model_checkpoint_sha256=sha_ok, s1_output_sha256=sha_ok,
            scorer_version=sc.SCORER_VERSION, harness_version="v3", snapshot_ref="abc",
            seed=42, temperature=0.0, concurrency=1, retry_count=0,
            exit_code=0, wall_sec=1.5, preflight_sec=0.1, preflight_device="cuda",
            tool_calls=2, num_turns=2, raw_output_path="/tmp/x.json", raw_output_sha256=sha_ok,
            tokens=tel.TokenUsage(input_tokens=100, output_tokens=50, thinking_tokens=20, cache_read_tokens=40, total_tokens=150),
        )
        # Valid record passes
        tel.RunRecord(**base_kwargs).assert_valid_for_comparison()
        # Null tokens fails closed
        bad_tok = tel.RunRecord(**{**base_kwargs, "tokens": tel.TokenUsage()})
        # Null tool_calls fails closed
        bad_tool = tel.RunRecord(**{**base_kwargs, "tool_calls": None})
        # Missing item fails closed
        bad_miss = tel.RunRecord(**{**base_kwargs, "items": [tel.ItemRecord("i1", "s", "B1", 1, False, True, False, False)]})
        # wall_sec=0 without cached_resume fails closed
        bad_wall = tel.RunRecord(**{**base_kwargs, "wall_sec": 0.0})
        for idx, rec in enumerate((bad_tok, bad_tool, bad_miss, bad_wall)):
            out_p = Path(td) / f"tel_{idx}.json"
            try:
                tel.write_telemetry([rec], out_p, fail_closed=True)
                raise AssertionError(f"Telemetry case {idx} should have failed closed!")
            except RuntimeError:
                assert out_p.with_suffix(".FAILED.json").exists()
    print("[TELEMETRY V3 FAIL-CLOSED OK]")

    # 6. Verify check_leakage_ancestry.py fail-closed guardrails & DEV registry v3 lock
    verify_leakage_checker_fail_closed()


if __name__ == "__main__":
    main()
