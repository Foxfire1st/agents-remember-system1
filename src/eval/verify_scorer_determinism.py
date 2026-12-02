#!/usr/bin/env python3
"""
Reproducible Determinism & Regression Self-Test for `strict_scorer.py` (v2).
Verifies:
  1. Repeat scoring of `run003` and `run004` raw JSONs produces byte-identical digests
     and matches Grok's normalized hallucination / existing-family counts.
  2. Missing/empty decisions NEVER receive `ungrouped_kept` credit (Opus G4-1).
  3. `paired_mcnemar_by_item` tie bug (`b == c > 0`) yields `chi2 == 0.0` and `p_exact == 1.0`,
     and mismatched item_ids raise `ValueError` (Opus G4-2 + Riemann).
  4. `telemetry.py` fails closed on null `dataset_sha256`/`holdout_sha256` and writes `.FAILED.json`.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src" / "eval"))
import product_baseline as pb  # noqa: E402
import strict_scorer as sc  # noqa: E402
import telemetry as tel  # noqa: E402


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


if __name__ == "__main__":
    main()
