#!/usr/bin/env python3
"""
Gate 1 — Strictly Fail-Closed Git-Ancestry, Component-Cutoff, DEV-Registry &
Answer-Text Leakage Checker (`src/eval/check_leakage_ancestry.py`).

Enforces Plan 001 v2 Phase 2 & Round 3 audit guardrails:
  1. Required audit inputs (strictly fail-closed):
     - BOTH `--components` (non-empty S1 component manifest) AND `--dev-registry`
       (pointing to an existing registry JSON) are REQUIRED for `ok: true`.
     - Omitting either appends a hard failure, forces `ok: false`, and exits non-zero.
     - Optional `--allow-incomplete-audit` debug flag allows inspecting remaining
       diagnostics, but STILL forces `ok: false` and non-zero exit.
  2. Git commit & ancestry verification (BOTH AR and RH, fail-closed on git errors):
     - Every git subprocess error (`rc != 0` on `rev-parse`/`archive`, `rc not in (0, 1)`
       on `merge-base --is-ancestor`, missing repo, or invalid SHA) is a HARD FAILURE —
       never treated as "not an ancestor".
     - For `era in ("post_cutoff", "post_r18")`, `git merge-base --is-ancestor <commit> <cutoff_sha>`
       MUST return `rc == 1` (false) for BOTH AR and RH, and for every matching S1 component cutoff.
     - `era == "unseen_pre_r18"` is permitted ONLY when explicitly declared on a separate
       zero-shot pre-cutoff manifest (`allow_pre_cutoff_era: true`), and still checked
       fail-closed against git commit validity, the DEV registry, dataset texts, and near-copy cosine.
  3. Multi-component S1 cutoff & dataset check:
     - Accepts `--components` JSON (list of `{name, repo_key, cutoff_sha, dataset_path?}`).
     - Fails closed if ANY hold-out suite commit is an ancestor of ANY matching S1 component's
       training cutoff or if any answer text appears in any component's training data.
  4. DEV-inspected registry check (commit, statement SHA-256, item_id, AND inv_id on BOTH AR & RH):
     - Fails closed if ANY hold-out suite commit, statement SHA-256, `item_id`, OR target/minted
       `inv_id` (both `MINT_NEW` and `UPDATE_EXISTING`) was previously inspected or evaluated
       in `protocols/registry/dev_inspected_registry.json` (`v3`) on EITHER `ar` OR `rh`.
  5. Answer-text & cutoff-memory near-copy check (BOTH AR and RH):
     - Compares against BOTH `dataset/all_records.json` AND every live/retired invariant
       statement at any applicable `cutoff_sha` (hold-out `cutoff_sha` and/or matching
       component `cutoff_sha` on BOTH `ar` AND `rh`), exact normalized SHA-256 AND BGE
       near-copy (`cos >= 0.98`).
     - `near_copy_checked == True` is MANDATORY for `ok: true` even when `--no-cos --allow-skip-cos`
       is passed.
     - Respects `HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1` cleanly using the local HF cache.
  6. SHA-256 sidecar verification:
     - Fails closed if `.json.sha256` sidecar is missing or mismatched (unless `--no-require-sidecar`
       is explicitly used during initial freeze prior to writing the lock).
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
BGE_MODEL_NAME = "BAAI/bge-large-en-v1.5"

_EMB_MODEL_CACHE: dict[tuple[str, str], Any] = {}
_TRAIN_EMB_CACHE: dict[tuple[str, str, str], np.ndarray] = {}


class GitCheckError(RuntimeError):
    """Raised whenever a git inspection subprocess fails (missing repo, bad SHA, rc != 0)."""

    def __init__(self, message: str, *, returncode: int, cmd: list[str], stderr: str = "") -> None:
        super().__init__(message)
        self.returncode = returncode
        self.cmd = cmd
        self.stderr = stderr


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _hf_offline_requested() -> bool:
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        if os.environ.get(key, "").strip().lower() in ("1", "true", "yes", "on"):
            return True
    return False


def _load_bge_model(device: str | None = None) -> Any:
    """Load BGE-large with clean HF_HUB_OFFLINE=1 support and in-process caching."""
    from sentence_transformers import SentenceTransformer
    import torch

    resolved_device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    cache_key = (BGE_MODEL_NAME, resolved_device)
    if cache_key in _EMB_MODEL_CACHE:
        return _EMB_MODEL_CACHE[cache_key]

    offline = _hf_offline_requested()
    try:
        model = SentenceTransformer(
            BGE_MODEL_NAME,
            device=resolved_device,
            local_files_only=offline,
        )
    except Exception:
        if offline:
            raise
        model = SentenceTransformer(
            BGE_MODEL_NAME,
            device=resolved_device,
            local_files_only=True,
        )
    _EMB_MODEL_CACHE[cache_key] = model
    return model


def resolve_git_commit(repo: Path, ref: str) -> str:
    """Resolve `ref` to a 40-char commit SHA, raising GitCheckError on any failure."""
    if not repo.is_dir():
        raise GitCheckError(
            f"Git repository directory does not exist: {repo}",
            returncode=-1,
            cmd=[],
            stderr=f"missing repository directory: {repo}",
        )
    cmd = ["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as exc:
        raise GitCheckError(f"Failed to invoke git: {exc}", returncode=-1, cmd=cmd, stderr=str(exc)) from exc
    if proc.returncode != 0:
        err = proc.stderr.strip() or f"invalid or unknown commit ref: {ref}"
        raise GitCheckError(
            f"git rev-parse failed (rc={proc.returncode}) for {ref} in {repo}: {err}",
            returncode=proc.returncode,
            cmd=cmd,
            stderr=err,
        )
    full_sha = proc.stdout.strip()
    if not full_sha:
        raise GitCheckError(
            f"git rev-parse returned empty SHA for {ref} in {repo}",
            returncode=1,
            cmd=cmd,
            stderr="empty rev-parse output",
        )
    return full_sha


def is_git_ancestor(repo: Path, maybe_ancestor: str, descendant: str) -> bool:
    """
    Return True iff `maybe_ancestor` is an ancestor of `descendant`.
    Raises GitCheckError on ANY git error (missing repo, invalid SHA, rc not in (0, 1))
    — NEVER treats an error as "not an ancestor".
    """
    anc_sha = resolve_git_commit(repo, maybe_ancestor)
    desc_sha = resolve_git_commit(repo, descendant)
    cmd = ["git", "-C", str(repo), "merge-base", "--is-ancestor", anc_sha, desc_sha]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True)
    except OSError as exc:
        raise GitCheckError(f"Failed to invoke git: {exc}", returncode=-1, cmd=cmd, stderr=str(exc)) from exc
    if proc.returncode == 0:
        return True
    if proc.returncode == 1:
        return False
    err = proc.stderr.strip() or f"unexpected git merge-base exit code {proc.returncode}"
    raise GitCheckError(
        f"git merge-base --is-ancestor failed (rc={proc.returncode}): {err}",
        returncode=proc.returncode,
        cmd=cmd,
        stderr=err,
    )


def load_invs_at_ref(repo: Path, ref: str) -> tuple[set[str], set[str], list[str]]:
    """Return (inv_ids, norm_statements, raw_statements) at a git ref (read-only archive)."""
    resolved = resolve_git_commit(repo, ref)
    ids: set[str] = set()
    norms: set[str] = set()
    raws: list[str] = []
    with tempfile.TemporaryDirectory(prefix="cla_cut_") as td:
        tp = Path(td) / "s.tar"
        cmd = ["git", "-C", str(repo), "archive", "--format=tar", "-o", str(tp), resolved, "knowledge/invariants"]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True)
        except OSError as exc:
            raise GitCheckError(f"Failed to invoke git archive: {exc}", returncode=-1, cmd=cmd, stderr=str(exc)) from exc
        if proc.returncode != 0:
            err = proc.stderr.strip() or f"git archive failed with rc={proc.returncode}"
            raise GitCheckError(
                f"git archive failed (rc={proc.returncode}) at {resolved} in {repo}: {err}",
                returncode=proc.returncode,
                cmd=cmd,
                stderr=err,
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
                m = INV_RE.search(p.name)
                iid = d.get("id") or (m.group(0) if m else None)
                if iid:
                    ids.add(iid)
                stmt = (d.get("statement") or "").strip()
                if stmt:
                    norms.add(norm_text(stmt))
                    raws.append(stmt)
    return ids, norms, raws


def _match_dev_commit(commit_sha: str, dev_commits: dict[str, str]) -> str | None:
    c_l = commit_sha.lower()
    if c_l in dev_commits:
        return dev_commits[c_l]
    if len(c_l) >= 7:
        for d_sha, suite_name in dev_commits.items():
            if len(d_sha) >= 7 and (c_l.startswith(d_sha) or d_sha.startswith(c_l)):
                return suite_name
    return None


def check_holdout(
    holdout_path: Path,
    dataset_records_path: Path = DEFAULT_DATASET,
    check_near_copy_cos: bool = True,
    near_copy_thr: float = 0.98,
    require_sidecar: bool = True,
    dev_registry_path: Path | None = None,
    components: list[dict[str, Any]] | None = None,
    allow_skip_cos: bool = False,
    allow_incomplete_audit: bool = False,
    components_load_error: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    ho = json.loads(holdout_path.read_text(encoding="utf-8"))
    ds_recs = json.loads(dataset_records_path.read_text(encoding="utf-8"))
    ds_sha = sha256_file(dataset_records_path)

    _repo_raw = Path(ho["repo_path"]).expanduser()
    repo = _repo_raw if _repo_raw.is_absolute() else (PROJECT_ROOT / _repo_raw).resolve()
    cutoff_sha = ho.get("cutoff_sha")
    repo_key = ho["repo_key"]
    allow_pre_cutoff_era = bool(ho.get("allow_pre_cutoff_era", False))

    failures: list[dict[str, Any]] = []

    if allow_incomplete_audit:
        failures.append({
            "kind": "incomplete_audit_debug_flag_forces_fail",
            "detail": "--allow-incomplete-audit is debug-only and never permits ok: true.",
        })

    # Near-copy check is MANDATORY for ok: true, even when --allow-skip-cos is passed.
    if not check_near_copy_cos:
        if allow_skip_cos:
            failures.append({
                "kind": "near_copy_check_skipped_with_override",
                "detail": "near_copy_checked must be true for ok: true even when --allow-skip-cos is passed.",
            })
        else:
            failures.append({"kind": "near_copy_check_skipped_without_override"})

    # Required audit pillar 1: --components
    components_checked_ok = False
    comp_list: list[dict[str, Any]] = []
    if components_load_error:
        failures.append({"kind": "components_load_error", "detail": components_load_error})
    elif components is None:
        failures.append({
            "kind": "missing_components_audit",
            "detail": "--components is required for ok: true.",
        })
    elif not isinstance(components, list) or len(components) == 0:
        failures.append({
            "kind": "empty_or_invalid_components_audit",
            "detail": "--components must be a non-empty JSON list of S1 components.",
        })
    else:
        comp_list = list(components)
        components_checked_ok = True

    # Required audit pillar 2: --dev-registry (commit, text, item_id, AND inv_id on BOTH AR & RH)
    dev_registry_checked_ok = False
    reg_schema: str | None = None
    dev_commits: dict[str, str] = {}
    dev_item_shas: dict[str, dict[str, Any]] = {}
    dev_item_ids: dict[str, dict[str, Any]] = {}
    dev_inv_ids: dict[str, dict[str, Any]] = {}
    if dev_registry_path is None:
        failures.append({
            "kind": "missing_dev_registry_audit",
            "detail": "--dev-registry is required for ok: true.",
        })
    elif not dev_registry_path.exists():
        failures.append({
            "kind": "dev_registry_not_found",
            "path": str(dev_registry_path),
        })
    else:
        reg = json.loads(dev_registry_path.read_text(encoding="utf-8"))
        reg_schema = reg.get("schema")
        dev_registry_checked_ok = True
        for entry in reg.get(repo_key, []):
            dev_commits[str(entry["commit_sha"]).lower()] = str(entry.get("suite") or entry.get("suite_key") or "DEV")
        for it_entry in reg.get(f"{repo_key}_items", []):
            if it_entry.get("statement_sha256"):
                dev_item_shas.setdefault(str(it_entry["statement_sha256"]).lower(), it_entry)
            for id_key in ("item_id", "first_seen_item_id"):
                if it_entry.get(id_key):
                    dev_item_ids.setdefault(str(it_entry[id_key]), it_entry)
            if it_entry.get("inv_id"):
                # Enforce inv_id-level DEV exclusion for BOTH MINT_NEW and UPDATE_EXISTING on BOTH ar and rh!
                dev_inv_ids.setdefault(str(it_entry["inv_id"]), it_entry)
        for ex_inv_id in reg.get(f"{repo_key}_excluded_inv_ids", []):
            dev_inv_ids.setdefault(
                str(ex_inv_id),
                {"inv_id": str(ex_inv_id), "first_seen_item_id": f"{repo_key}_excluded_inv_ids"},
            )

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
    comp_norm_texts: set[str] = set()
    for comp in comp_list:
        cpath = comp.get("dataset_path")
        cp = Path(cpath).expanduser() if cpath else None
        if cp and not cp.is_absolute():
            cp = (PROJECT_ROOT / cp).resolve()
        if cp:
            if not cp.exists():
                failures.append({
                    "kind": "component_dataset_not_found",
                    "component": comp.get("name"),
                    "dataset_path": str(cpath),
                })
                continue
            raw = json.loads(cp.read_text(encoding="utf-8"))
            rows = raw if isinstance(raw, list) else raw.get("records", raw.get("items", []))
            for r in rows:
                if not isinstance(r, dict):
                    continue
                for k in ("text", "text_a", "text_b", "statement", "draft_statement"):
                    if r.get(k):
                        comp_norm_texts.add(norm_text(str(r[k])))

    # Collect all applicable cutoff SHAs for this repo_key (BOTH ar AND rh!):
    # hold-out cutoff_sha AND any matching component cutoff_sha in --components.
    candidate_cutoff_refs: list[str] = []
    if cutoff_sha:
        candidate_cutoff_refs.append(str(cutoff_sha))
    for comp in comp_list:
        if comp.get("repo_key", "ar") == repo_key and comp.get("cutoff_sha"):
            cref = str(comp["cutoff_sha"])
            if cref not in candidate_cutoff_refs:
                candidate_cutoff_refs.append(cref)

    resolved_cutoff_shas: list[str] = []
    cut_invs: set[str] = set()
    cut_norm_texts: set[str] = set()
    cut_raw_texts: list[str] = []
    for cref in candidate_cutoff_refs:
        try:
            full_cref = resolve_git_commit(repo, cref)
        except GitCheckError as exc:
            failures.append({
                "kind": "git_cutoff_ref_error",
                "repo_key": repo_key,
                "cutoff": cref,
                "returncode": exc.returncode,
                "stderr": exc.stderr,
            })
            continue
        if full_cref in resolved_cutoff_shas:
            continue
        resolved_cutoff_shas.append(full_cref)
        try:
            c_ids, c_norms, c_raws = load_invs_at_ref(repo, full_cref)
        except GitCheckError as exc:
            failures.append({
                "kind": "git_cutoff_archive_error",
                "repo_key": repo_key,
                "cutoff": full_cref,
                "returncode": exc.returncode,
                "stderr": exc.stderr,
            })
            continue
        cut_invs.update(c_ids)
        cut_norm_texts.update(c_norms)
        cut_raw_texts.extend(c_raws)

    # BGE near-copy cosine check vs train texts AND cutoff memory texts (BOTH ar AND rh!)
    max_cos_vs_train: dict[str, float] = {}
    max_cos_vs_cutoff: dict[str, float] = {}
    near_copy_checked = False
    all_items = [it for s in ho["suites"] for it in s["items"]]
    if check_near_copy_cos:
        if all_items and not ds_train_texts:
            failures.append({"kind": "empty_dataset_train_texts_for_near_copy"})
        elif all_items:
            emb_model = _load_bge_model()
            ho_texts = [it["draft_statement"] for it in all_items]
            ho_embs = np.asarray(
                emb_model.encode(ho_texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False),
                dtype=np.float32,
            )

            uniq_train = sorted(set(ds_train_texts))
            tr_cache_key = (ds_sha, BGE_MODEL_NAME, str(emb_model.device))
            tr_embs = _TRAIN_EMB_CACHE.get(tr_cache_key)
            if tr_embs is None or tr_embs.shape[0] != len(uniq_train):
                tr_embs = np.asarray(
                    emb_model.encode(uniq_train, batch_size=64, normalize_embeddings=True, show_progress_bar=False),
                    dtype=np.float32,
                )
                _TRAIN_EMB_CACHE[tr_cache_key] = tr_embs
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
            near_copy_checked = True
        else:
            failures.append({"kind": "empty_holdout_items"})

    target_origin_counts: dict[str, int] = {}
    total_items = 0

    for suite in ho["suites"]:
        csha = str(suite["commit_sha"])
        era = str(suite.get("era") or "post_cutoff")

        # 0. DEV-inspected registry check (commit level, HARD FAIL)
        matched_dev_suite = _match_dev_commit(csha, dev_commits)
        if matched_dev_suite is not None:
            failures.append({
                "suite": suite["suite_key"],
                "kind": "commit_in_dev_inspected_registry",
                "commit": csha,
                "dev_suite": matched_dev_suite,
            })

        # 0b. Verify commit_sha (and optional base_sha) resolve in repo (fail closed on bad repo/SHA)
        try:
            resolve_git_commit(repo, csha)
        except GitCheckError as exc:
            failures.append({
                "suite": suite["suite_key"],
                "kind": "git_commit_verify_error",
                "commit": csha,
                "repo_key": repo_key,
                "returncode": exc.returncode,
                "stderr": exc.stderr,
            })
        if suite.get("base_sha"):
            try:
                resolve_git_commit(repo, str(suite["base_sha"]))
            except GitCheckError as exc:
                failures.append({
                    "suite": suite["suite_key"],
                    "kind": "git_base_commit_verify_error",
                    "base_sha": str(suite["base_sha"]),
                    "repo_key": repo_key,
                    "returncode": exc.returncode,
                    "stderr": exc.stderr,
                })

        # 1. Ancestry check for BOTH AR and RH (git errors are HARD FAILURES!)
        if era in ("post_cutoff", "post_r18"):
            if not cutoff_sha:
                failures.append({"suite": suite["suite_key"], "kind": "missing_cutoff_sha"})
            else:
                try:
                    if is_git_ancestor(repo, csha, str(cutoff_sha)):
                        failures.append({
                            "suite": suite["suite_key"],
                            "kind": "commit_is_ancestor_of_cutoff",
                            "commit": csha,
                            "cutoff": cutoff_sha,
                            "repo_key": repo_key,
                        })
                except GitCheckError as exc:
                    failures.append({
                        "suite": suite["suite_key"],
                        "kind": "git_ancestry_check_error",
                        "commit": csha,
                        "cutoff": cutoff_sha,
                        "repo_key": repo_key,
                        "returncode": exc.returncode,
                        "stderr": exc.stderr,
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

        # 2. Multi-component S1 cutoff check (git errors are HARD FAILURES!)
        for comp in comp_list:
            if comp.get("repo_key", "ar") == repo_key and comp.get("cutoff_sha"):
                try:
                    if is_git_ancestor(repo, csha, str(comp["cutoff_sha"])):
                        failures.append({
                            "suite": suite["suite_key"],
                            "kind": "commit_is_ancestor_of_component_cutoff",
                            "component": comp.get("name"),
                            "commit": csha,
                            "component_cutoff": comp["cutoff_sha"],
                        })
                except GitCheckError as exc:
                    failures.append({
                        "suite": suite["suite_key"],
                        "kind": "git_component_ancestry_check_error",
                        "component": comp.get("name"),
                        "commit": csha,
                        "component_cutoff": comp["cutoff_sha"],
                        "returncode": exc.returncode,
                        "stderr": exc.stderr,
                    })

        for it in suite["items"]:
            total_items += 1
            iid = it["historical_truth"]["inv_id"]
            act = it["historical_truth"]["action"]
            to_rev = it["historical_truth"].get("to_rev")
            nt = norm_text(it["draft_statement"])
            mcos = max_cos_vs_train.get(it["item_id"])
            mcos_cut = max_cos_vs_cutoff.get(it["item_id"])

            # 3. Candidate / answer-text / inv_id leakage checks (HARD FAIL)
            it_sha = sha256_str(nt)
            if it_sha in dev_item_shas:
                failures.append({
                    "item_id": it["item_id"],
                    "kind": "item_exact_text_in_dev_inspected_registry",
                    "inv_id": iid,
                    "dev_item": dev_item_shas[it_sha].get("first_seen_item_id") or dev_item_shas[it_sha].get("item_id"),
                })
            if it["item_id"] in dev_item_ids:
                failures.append({
                    "item_id": it["item_id"],
                    "kind": "item_id_in_dev_inspected_registry",
                    "inv_id": iid,
                    "dev_item": dev_item_ids[it["item_id"]].get("first_seen_item_id") or dev_item_ids[it["item_id"]].get("item_id"),
                })
            if iid in dev_inv_ids:
                dev_ref = dev_inv_ids[iid]
                failures.append({
                    "item_id": it["item_id"],
                    "kind": "inv_id_in_dev_inspected_registry",
                    "inv_id": iid,
                    "action": act,
                    "repo_key": repo_key,
                    "dev_item": dev_ref.get("first_seen_item_id") or dev_ref.get("item_id"),
                    "dev_action": dev_ref.get("action"),
                    "dev_run": dev_ref.get("first_seen_run"),
                })

            if act == "MINT_NEW":
                if era != "unseen_pre_r18" and iid in cut_invs:
                    failures.append({
                        "item_id": it["item_id"],
                        "kind": "mint_id_existed_at_cutoff",
                        "inv_id": iid,
                        "repo_key": repo_key,
                    })
                if iid in ds_all_ids:
                    failures.append({"item_id": it["item_id"], "kind": "mint_id_in_dataset", "inv_id": iid})
            else:
                if to_rev is not None and (iid, int(to_rev)) in ds_all_rev_keys:
                    failures.append({"item_id": it["item_id"], "kind": "update_rev_in_dataset", "inv_id": iid, "to_rev": to_rev})

            if nt in ds_all_norm_texts:
                failures.append({"item_id": it["item_id"], "kind": "exact_answer_text_in_dataset", "inv_id": iid})
            if nt in comp_norm_texts:
                failures.append({"item_id": it["item_id"], "kind": "exact_answer_text_in_component_data", "inv_id": iid})
            if cut_norm_texts and nt in cut_norm_texts:
                failures.append({
                    "item_id": it["item_id"],
                    "kind": "exact_answer_text_existed_at_cutoff",
                    "inv_id": iid,
                    "repo_key": repo_key,
                })
            if mcos is not None and mcos >= near_copy_thr:
                failures.append({"item_id": it["item_id"], "kind": "near_copy_answer_text_in_train", "inv_id": iid, "max_cos": mcos})
            if mcos_cut is not None and mcos_cut >= near_copy_thr:
                failures.append({
                    "item_id": it["item_id"],
                    "kind": "near_copy_answer_text_at_cutoff",
                    "inv_id": iid,
                    "repo_key": repo_key,
                    "max_cos_cutoff": mcos_cut,
                })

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

    ok = (
        len(failures) == 0
        and near_copy_checked
        and components_checked_ok
        and dev_registry_checked_ok
        and not allow_incomplete_audit
    )

    report = {
        "holdout": str(holdout_path),
        "dataset": str(dataset_records_path),
        "dataset_sha256": ds_sha,
        "ok": ok,
        "near_copy_checked": near_copy_checked,
        "cutoff_memory_checked": bool(resolved_cutoff_shas),
        "cutoff_memory_near_copy_checked": bool(near_copy_checked and bool(cut_raw_texts)),
        "cutoff_refs_checked": resolved_cutoff_shas,
        "components_checked": [c.get("name") for c in comp_list],
        "components_audit_ok": components_checked_ok,
        "dev_registry_checked": dev_registry_checked_ok,
        "dev_registry_schema": reg_schema,
        "allow_incomplete_audit": bool(allow_incomplete_audit),
        "total_suites": len(ho["suites"]),
        "total_items": total_items,
        "manifest_sha256": actual_sha,
        "sha256_sidecar_verified": sha_match,
        "target_origin_counts": target_origin_counts,
        "failures": failures,
    }
    return report, ho


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fail-closed leakage, ancestry, DEV-registry, and near-copy checker."
    )
    parser.add_argument("--holdout", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument(
        "--components",
        type=Path,
        default=None,
        help="REQUIRED for ok: true. JSON list of S1 components {name, repo_key, cutoff_sha, dataset_path?}",
    )
    parser.add_argument(
        "--dev-registry",
        type=Path,
        default=None,
        help="REQUIRED for ok: true. Path to dev_inspected_registry.json (v3).",
    )
    parser.add_argument("--no-cos", action="store_true", help="Skip BGE near-copy check (forces ok: false).")
    parser.add_argument(
        "--allow-skip-cos",
        action="store_true",
        help="Diagnostic override alongside --no-cos; still forces ok: false because near_copy_checked is false.",
    )
    parser.add_argument(
        "--allow-incomplete-audit",
        action="store_true",
        help="Debug-only flag when omitting --components or --dev-registry; still forces ok: false.",
    )
    parser.add_argument("--no-require-sidecar", action="store_true")
    args = parser.parse_args()

    comps: list[dict[str, Any]] | None = None
    comp_err: str | None = None
    if args.components is not None:
        if not args.components.exists():
            comp_err = f"components file not found: {args.components}"
        else:
            try:
                comps = json.loads(args.components.read_text(encoding="utf-8"))
            except Exception as exc:
                comp_err = f"failed to parse components JSON {args.components}: {exc}"

    report, _ = check_holdout(
        args.holdout,
        args.dataset,
        check_near_copy_cos=not args.no_cos,
        require_sidecar=not args.no_require_sidecar,
        dev_registry_path=args.dev_registry,
        components=comps,
        allow_skip_cos=args.allow_skip_cos,
        allow_incomplete_audit=args.allow_incomplete_audit,
        components_load_error=comp_err,
    )
    print(json.dumps(report, indent=2))
    if not report["ok"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
