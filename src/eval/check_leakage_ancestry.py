#!/usr/bin/env python3
"""
Gate 1 — Fail-Closed Git-Ancestry, Component-Cutoff, DEV-Registry & Answer-Text
Leakage Checker (`src/eval/check_leakage_ancestry.py`).

Enforces Grok + Opus + DeepSeek + Riemann leakage definitions:
  1. Git commit ancestry (BOTH AR and RH):
     - For `era in ("post_cutoff", "post_r18")`, `git merge-base --is-ancestor <commit> <cutoff_sha>`
       MUST be FALSE for BOTH AR (`efc680322`) and RH (`02aeddc1b`).
     - `era == "unseen_pre_r18"` is permitted ONLY when explicitly declared on a separate
       zero-shot pre-cutoff manifest (`allow_pre_cutoff_era: true`), and still checked
       fail-closed against the DEV-inspected registry, dataset texts, and near-copy cosine.
  2. Multi-component S1 cutoff check (Opus G1-1):
     - Accepts `--components` JSON (list of `{name, repo_key, cutoff_sha, dataset_path?}`).
     - Fails closed if ANY hold-out suite commit is an ancestor of ANY S1 component's
       training cutoff (e.g. catches `family-router-v2` trained at `071b9d0b744b`!) or
       if any answer text appears in any component's training data.
  3. DEV-inspected registry check:
     - Checks `datasets/holdouts/dev_inspected_registry.json`; fails closed if ANY
       hold-out suite commit was previously inspected or evaluated in `run001`–`run004`
       or `cross_repo_rh` (e.g. `RH-R07-Journey`, `RH-R20a / 14a`).
  4. Answer-text & candidate origin (HARD FAIL on any leak):
     - Compares against BOTH `dataset/all_records.json` AND every live/retired invariant
       statement at `cutoff_sha` (AR), exact normalized SHA-256 AND BGE near-copy (`cos >= 0.98`).
     - `near_copy_checked` MUST be True for `ok: True` (passing `--no-cos` sets
       `near_copy_checked: False` and fails closed unless `--allow-skip-cos` is explicit).
  5. SHA-256 sidecar verification:
     - Fails closed if `.json.sha256` sidecar is missing or mismatched (unless `--no-require-sidecar`
       is explicitly used during initial freeze prior to writing the lock).
  6. Target-side provenance stratification:
     - Attaches `target_origin` and `max_cos_vs_train` to every item and returns the
       enriched hold-out structure so `freeze_holdouts.py` persists them BEFORE hashing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATASET = PROJECT_ROOT / "datasets" / "dataset_v4.1" / "all_records.json"
DEFAULT_DEV_REGISTRY = PROJECT_ROOT / "protocols" / "registry" / "dev_inspected_registry.json"
INV_RE = re.compile(r"INV-[A-Z0-9]{6,10}")


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def is_git_ancestor(repo: Path, maybe_ancestor: str, descendant: str) -> bool:
    rc = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", maybe_ancestor, descendant],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode
    return rc == 0


def load_invs_at_ref(repo: Path, ref: str) -> tuple[set[str], set[str], list[str]]:
    """Return (inv_ids, norm_statements, raw_statements) at a git ref (read-only archive)."""
    ids: set[str] = set()
    norms: set[str] = set()
    raws: list[str] = []
    with tempfile.TemporaryDirectory(prefix="cla_cut_") as td:
        tp = Path(td) / "s.tar"
        subprocess.run(
            ["git", "-C", str(repo), "archive", "--format=tar", "-o", str(tp), ref, "knowledge/invariants"],
            check=True,
        )
        with tarfile.open(tp) as tf:
            tf.extractall(td, filter="data")
        inv_dir = Path(td) / "knowledge" / "invariants"
        if inv_dir.is_dir():
            for p in sorted(inv_dir.glob("*.json")):
                try:
                    d = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    continue
                iid = d.get("id") or (INV_RE.search(p.name).group(0) if INV_RE.search(p.name) else None)
                if iid:
                    ids.add(iid)
                stmt = (d.get("statement") or "").strip()
                if stmt:
                    norms.add(norm_text(stmt))
                    raws.append(stmt)
    return ids, norms, raws


def check_holdout(
    holdout_path: Path,
    dataset_records_path: Path = DEFAULT_DATASET,
    check_near_copy_cos: bool = True,
    near_copy_thr: float = 0.98,
    require_sidecar: bool = True,
    dev_registry_path: Path | None = DEFAULT_DEV_REGISTRY,
    components: list[dict[str, Any]] | None = None,
    allow_skip_cos: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    ho = json.loads(holdout_path.read_text(encoding="utf-8"))
    ds_recs = json.loads(dataset_records_path.read_text(encoding="utf-8"))
    ds_sha = sha256_file(dataset_records_path)

    _repo_raw = Path(ho["repo_path"]).expanduser()
    repo = _repo_raw if _repo_raw.is_absolute() else (Path(__file__).resolve().parents[2] / _repo_raw).resolve()
    cutoff_sha = ho.get("cutoff_sha")
    repo_key = ho["repo_key"]
    allow_pre_cutoff_era = bool(ho.get("allow_pre_cutoff_era", False))

    failures: list[dict[str, Any]] = []

    if not check_near_copy_cos and not allow_skip_cos:
        failures.append({"kind": "near_copy_check_skipped_without_override"})

    # Load DEV-inspected registry (commit-level AND item-level per Grok B1!)
    dev_commits: dict[str, str] = {}
    dev_item_shas: dict[str, dict[str, Any]] = {}
    dev_minted_ids: dict[str, dict[str, Any]] = {}
    if dev_registry_path and dev_registry_path.exists():
        reg = json.loads(dev_registry_path.read_text(encoding="utf-8"))
        for entry in reg.get(repo_key, []):
            dev_commits[str(entry["commit_sha"]).lower()] = str(entry.get("suite") or "DEV")
        for it_entry in reg.get(f"{repo_key}_items", []):
            dev_item_shas[str(it_entry["statement_sha256"]).lower()] = it_entry
            if it_entry.get("action") == "MINT_NEW":
                dev_minted_ids[str(it_entry["inv_id"])] = it_entry

    # Index dataset IDs, texts, and revisions by split
    ds_ids_by_split: dict[str, set[str]] = {"train": set(), "val_hist": set(), "val_live": set()}
    ds_all_ids: set[str] = set()
    ds_all_norm_texts: set[str] = set()
    ds_train_texts: list[str] = []
    ds_all_rev_keys: set[tuple[str, int]] = set()

    for r in ds_recs:
        sp = r["split"]
        for side in ("inv_a", "inv_b"):
            iid = r.get(side)
            if iid:
                ds_ids_by_split.setdefault(sp, set()).add(iid)
                ds_all_ids.add(iid)
        for side in ("text_a", "text_b"):
            t = r.get(side) or ""
            if t:
                ds_all_norm_texts.add(norm_text(t))
                if sp == "train":
                    ds_train_texts.append(t)
        if r.get("inv_a") and r.get("to_rev") is not None:
            ds_all_rev_keys.add((r["inv_a"], int(r["to_rev"])))

    # Optional extra S1 component training texts & cutoffs (Opus G1-1)
    comp_list = list(components or [])
    comp_norm_texts: set[str] = set()
    for comp in comp_list:
        cpath = comp.get("dataset_path")
        cp = Path(cpath).expanduser() if cpath else None
        if cp and not cp.is_absolute():
            cp = (Path(__file__).resolve().parents[2] / cp).resolve()
        if cp and cp.exists():
            raw = json.loads(cp.read_text(encoding="utf-8"))
            rows = raw if isinstance(raw, list) else raw.get("records", raw.get("items", []))
            for r in rows:
                if not isinstance(r, dict):
                    continue
                for k in ("text", "text_a", "text_b", "statement", "draft_statement"):
                    if r.get(k):
                        comp_norm_texts.add(norm_text(str(r[k])))

    # Load cutoff memory statements (for AR cutoff efc680322)
    cut_invs: set[str] = set()
    cut_norm_texts: set[str] = set()
    cut_raw_texts: list[str] = []
    if cutoff_sha and repo_key == "ar":
        cut_invs, cut_norm_texts, cut_raw_texts = load_invs_at_ref(repo, cutoff_sha)

    # BGE near-copy cosine check vs train texts AND (for AR) cutoff memory texts
    max_cos_vs_train: dict[str, float] = {}
    max_cos_vs_cutoff: dict[str, float] = {}
    if check_near_copy_cos and ds_train_texts:
        from sentence_transformers import SentenceTransformer
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
        emb_model = SentenceTransformer("BAAI/bge-large-en-v1.5", device=device)
        all_items = [it for s in ho["suites"] for it in s["items"]]
        ho_texts = [it["draft_statement"] for it in all_items]
        ho_embs = np.asarray(
            emb_model.encode(ho_texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False),
            dtype=np.float32,
        )

        uniq_train = sorted(set(ds_train_texts))
        tr_embs = np.asarray(
            emb_model.encode(uniq_train, batch_size=64, normalize_embeddings=True, show_progress_bar=False),
            dtype=np.float32,
        )
        sims_tr = ho_embs @ tr_embs.T
        for it, row in zip(all_items, sims_tr):
            max_cos_vs_train[it["item_id"]] = round(float(row.max()), 4)

        if cut_raw_texts:
            uniq_cut = sorted(set(cut_raw_texts))
            cut_embs = np.asarray(
                emb_model.encode(uniq_cut, batch_size=64, normalize_embeddings=True, show_progress_bar=False),
                dtype=np.float32,
            )
            sims_cut = ho_embs @ cut_embs.T
            for it, row in zip(all_items, sims_cut):
                max_cos_vs_cutoff[it["item_id"]] = round(float(row.max()), 4)

    target_origin_counts: dict[str, int] = {}
    total_items = 0

    for suite in ho["suites"]:
        csha = str(suite["commit_sha"])
        era = str(suite.get("era") or "post_cutoff")

        # 0. DEV-inspected registry check (HARD FAIL)
        if csha.lower() in dev_commits:
            failures.append({
                "suite": suite["suite_key"],
                "kind": "commit_in_dev_inspected_registry",
                "commit": csha,
                "dev_suite": dev_commits[csha.lower()],
            })

        # 1. Ancestry check for BOTH AR and RH
        if era in ("post_cutoff", "post_r18"):
            if not cutoff_sha:
                failures.append({"suite": suite["suite_key"], "kind": "missing_cutoff_sha"})
            elif is_git_ancestor(repo, csha, cutoff_sha):
                failures.append({
                    "suite": suite["suite_key"],
                    "kind": "commit_is_ancestor_of_cutoff",
                    "commit": csha,
                    "cutoff": cutoff_sha,
                    "repo_key": repo_key,
                })
        elif era == "unseen_pre_r18":
            if not allow_pre_cutoff_era:
                failures.append({
                    "suite": suite["suite_key"],
                    "kind": "pre_cutoff_era_disallowed_in_post_cutoff_manifest",
                    "commit": csha,
                    "era": era,
                })
        else:
            failures.append({"suite": suite["suite_key"], "kind": "unknown_era", "era": era})

        # 2. Multi-component S1 cutoff check (Opus G1-1)
        for comp in comp_list:
            if comp.get("repo_key", "ar") == repo_key and comp.get("cutoff_sha"):
                if is_git_ancestor(repo, csha, str(comp["cutoff_sha"])):
                    failures.append({
                        "suite": suite["suite_key"],
                        "kind": "commit_is_ancestor_of_component_cutoff",
                        "component": comp["name"],
                        "commit": csha,
                        "component_cutoff": comp["cutoff_sha"],
                    })

        for it in suite["items"]:
            total_items += 1
            iid = it["historical_truth"]["inv_id"]
            act = it["historical_truth"]["action"]
            to_rev = it["historical_truth"].get("to_rev")
            nt = norm_text(it["draft_statement"])
            mcos = max_cos_vs_train.get(it["item_id"])
            mcos_cut = max_cos_vs_cutoff.get(it["item_id"])

            # 3. Candidate / answer-text leakage checks (HARD FAIL)
            it_sha = sha256_str(nt)
            if it_sha in dev_item_shas:
                failures.append({
                    "item_id": it["item_id"],
                    "kind": "item_exact_text_in_dev_inspected_registry",
                    "inv_id": iid,
                    "dev_item": dev_item_shas[it_sha]["first_seen_item_id"],
                })
            if act == "MINT_NEW" and iid in dev_minted_ids:
                failures.append({
                    "item_id": it["item_id"],
                    "kind": "mint_id_already_evaluated_in_dev_registry",
                    "inv_id": iid,
                    "dev_item": dev_minted_ids[iid]["first_seen_item_id"],
                })
            if act == "MINT_NEW":
                if repo_key == "ar" and iid in cut_invs:
                    failures.append({"item_id": it["item_id"], "kind": "mint_id_existed_at_cutoff", "inv_id": iid})
                if iid in ds_all_ids:
                    failures.append({"item_id": it["item_id"], "kind": "mint_id_in_dataset", "inv_id": iid})
            else:
                if to_rev is not None and (iid, int(to_rev)) in ds_all_rev_keys:
                    failures.append({"item_id": it["item_id"], "kind": "update_rev_in_dataset", "inv_id": iid, "to_rev": to_rev})

            if nt in ds_all_norm_texts:
                failures.append({"item_id": it["item_id"], "kind": "exact_answer_text_in_dataset", "inv_id": iid})
            if nt in comp_norm_texts:
                failures.append({"item_id": it["item_id"], "kind": "exact_answer_text_in_component_data", "inv_id": iid})
            if repo_key == "ar" and nt in cut_norm_texts:
                failures.append({"item_id": it["item_id"], "kind": "exact_answer_text_existed_at_cutoff", "inv_id": iid})
            if mcos is not None and mcos >= near_copy_thr:
                failures.append({"item_id": it["item_id"], "kind": "near_copy_answer_text_in_train", "inv_id": iid, "max_cos": mcos})
            if mcos_cut is not None and mcos_cut >= near_copy_thr:
                failures.append({"item_id": it["item_id"], "kind": "near_copy_answer_text_at_cutoff", "inv_id": iid, "max_cos_cutoff": mcos_cut})

            # 4. Target-side origin stratification
            if act == "MINT_NEW":
                t_orig = "new_mint_no_target"
            else:
                if repo_key == "rh":
                    t_orig = "rh_zero_shot_unseen_target"
                elif iid not in cut_invs:
                    t_orig = "post_cutoff_target"
                elif iid in ds_ids_by_split["train"]:
                    t_orig = "pre_cutoff_target_in_train"
                elif iid in ds_ids_by_split["val_hist"] or iid in ds_ids_by_split["val_live"]:
                    t_orig = "pre_cutoff_target_in_val"
                else:
                    t_orig = "pre_cutoff_target_unseen"
            it["target_origin"] = t_orig
            if mcos is not None:
                it["max_cos_vs_train"] = mcos
            if mcos_cut is not None:
                it["max_cos_vs_cutoff"] = mcos_cut
                it["near_copy_cutoff_ge_094"] = bool(act != "MINT_NEW" and mcos_cut >= 0.94)
            target_origin_counts[t_orig] = target_origin_counts.get(t_orig, 0) + 1

    # 5. SHA-256 sidecar verification (fail-closed when require_sidecar=True)
    sha_sidecar = holdout_path.with_suffix(".json.sha256")
    actual_sha = sha256_file(holdout_path)
    sha_match: bool | None = None
    if sha_sidecar.exists():
        expected_sha = sha_sidecar.read_text(encoding="utf-8").strip().split()[0]
        sha_match = (actual_sha == expected_sha)
        if not sha_match:
            failures.append({"kind": "manifest_sha256_mismatch", "expected": expected_sha, "actual": actual_sha})
    elif require_sidecar:
        sha_match = False
        failures.append({"kind": "missing_sha256_sidecar", "expected_path": str(sha_sidecar)})

    ho["verified_against_dataset"] = str(dataset_records_path)
    ho["verified_against_dataset_sha256"] = ds_sha
    ho["target_origin_counts"] = target_origin_counts

    report = {
        "holdout": str(holdout_path),
        "dataset": str(dataset_records_path),
        "dataset_sha256": ds_sha,
        "ok": len(failures) == 0,
        "near_copy_checked": bool(check_near_copy_cos),
        "components_checked": [c.get("name") for c in comp_list],
        "dev_registry_checked": bool(dev_registry_path and dev_registry_path.exists()),
        "total_suites": len(ho["suites"]),
        "total_items": total_items,
        "manifest_sha256": actual_sha,
        "sha256_sidecar_verified": sha_match,
        "target_origin_counts": target_origin_counts,
        "failures": failures,
    }
    return report, ho


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--holdout", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--components", type=Path, default=None, help="JSON list of S1 components {name, repo_key, cutoff_sha, dataset_path?}")
    parser.add_argument("--dev-registry", type=Path, default=DEFAULT_DEV_REGISTRY)
    parser.add_argument("--no-cos", action="store_true")
    parser.add_argument("--allow-skip-cos", action="store_true")
    parser.add_argument("--no-require-sidecar", action="store_true")
    args = parser.parse_args()

    comps = json.loads(args.components.read_text(encoding="utf-8")) if args.components else None
    report, _ = check_holdout(
        args.holdout,
        args.dataset,
        check_near_copy_cos=not args.no_cos,
        require_sidecar=not args.no_require_sidecar,
        dev_registry_path=args.dev_registry,
        components=comps,
        allow_skip_cos=args.allow_skip_cos,
    )
    print(json.dumps(report, indent=2))
    if not report["ok"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
