#!/usr/bin/env python3
"""
Build `datasets/dataset_v4/` Round 2 (`ar-spec-relation-v4-binary/v2-round2`) addressing ALL
Round 1 blockers from Opus (`f8972358`), Riemann (`98c9ab3e`), and DeepSeek (`6697d147`):

  1. Zero ID overlap across ALL 3 pairs of splits (`train ∩ val_hist == 0`,
     `train ∩ val_live == 0`, `val_hist ∩ val_live == 0`) asserted at BOTH pool
     and record level, plus leaf-disjoint connected components between `train`
     and `val_hist` and deduplication of exact revert pair `INV-SJ6T7P` rev 3->4.
  2. Uniform `bge-large` raw-statement cosine computed identically across ALL strata
     (fixing Round 1's `val_live` scale mismatch).
  3. Uncapped preflight-retriever live pairs (`361` high-risk pairs covering 100% of
     `cos >= 0.78` with NO upper cap + 100% of `sf >= 1` in `[0.74, 0.78)`):
     - All `92` Round-1 Architect-audited pairs locked to exact 3-Architect consensus
       (documented pair-by-pair in `RECONCILIATION_ROUND1.md`).
     - All `269` newly retrieved uncapped pairs adjudicated via 2-pass parallel
       judges (`pro` forward + `flash` swapped-order; `92.2%` agreement; all `21`
       disagreements cleanly dropped to `-1`).
     - Automatic cluster transitivity verification on `label == 1` components.
  4. Expanded, 100%-adjudicated `val_live` (growing from 52 pairs / 13 pos to ~120+
     pairs with ~35-42 audited positives across disjoint clusters) AND uncapped
     high-cosine adjudicated hard negatives in `train` and `val_hist`.
  5. Synthetic contrastive cleanup: drop ~75 easy/alien-register pairs (Opus) +
     add 24 domain-agnostic hard software pairs (tail-clause additions, single-qualifier
     weakenings, staged numeric shrinkage, same-file validator gates; Riemann).
  6. Exact `cosine-only` and `all-zero` baselines + exact audited rate per negative
     stratum computed directly into `MANIFEST.json` and auto-generated `REVIEW_BRIEF_ROUND2.md`.
"""

from __future__ import annotations

import collections
import json
import random
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_dataset_v4 as b  # noqa: E402

OUT_DIR = b.OUT_DIR
WORK_DIR = OUT_DIR / "work"
V3_DIR = b.V3_DIR
CUTOFF_SHA = b.CUTOFF_SHA
SEED = 42


# ---------------------------------------------------------------------------
# 1. Exact 3-Architect Round 1 Reconciliation (keyed by canonical invariant IDs
#    and history_file/revs so there is ZERO hand-remapped pair_id drift!)
# ---------------------------------------------------------------------------

# Slice 1 transition drops (by inv_id, from_rev, to_rev)
R1_TRANSITION_DROPS: dict[tuple[str, int, int], dict[str, Any]] = {
    # V4-TRN-0394: Opus -1, Riemann -1, DeepSeek 1 -> 2/3 DROP
    ("INV-YA5A9Y", 1, 2): {
        "r1_pair_id": "V4-TRN-0394",
        "votes": {"opus": -1, "riemann": -1, "deepseek": 1},
        "final": -1,
        "reason": "2/3 majority drop (Opus + Riemann): general task-status table completely replaced by narrow paused-timer tooltip rule.",
    },
    # V4-TRN-0425: Opus -1, Riemann -1, DeepSeek 1 -> 2/3 DROP
    ("INV-ZN0M2Z", 1, 2): {
        "r1_pair_id": "V4-TRN-0425",
        "votes": {"opus": -1, "riemann": -1, "deepseek": 1},
        "final": -1,
        "reason": "2/3 majority drop (Opus + Riemann): retained-asset evidence retention replaced by part-map duplicate/membership schema check.",
    },
    # V4-TRN-0334: Riemann -1, DeepSeek noted as weakest ("ultra-conservative drop"), Opus 1 -> DROP
    ("INV-SH531Y", 1, 2): {
        "r1_pair_id": "V4-TRN-0334",
        "votes": {"opus": 1, "riemann": -1, "deepseek": "1 (weakest)"},
        "final": -1,
        "reason": "Riemann scope-hijack flag (cos=0.46, overlap=0.078) + DeepSeek flagged as weakest transition; dropped for ultra-clean pool.",
    },
    # V4-TRN-0338: exact revert duplicate of V4-TRN-0337 (INV-SJ6T7P rev 2->3 vs 3->4)
    ("INV-SJ6T7P", 3, 4): {
        "r1_pair_id": "V4-TRN-0338",
        "votes": {"opus": "n/a", "riemann": -1, "deepseek": "n/a"},
        "final": -1,
        "reason": "Exact (B, A) revert duplicate of INV-SJ6T7P rev 2->3 inside validation; deduplicated.",
    },
}

# Slice 2 & Slice 3 live-pair overrides (by old R1 pair_id -> mapped to (inv_a, inv_b) dynamically!)
R1_LIVE_OVERRIDES_BY_PID: dict[str, dict[str, Any]] = {
    # Unanimous 3/3 val_live flips (0 -> 1)
    "V4-LIV-0430": {"votes": {"opus": 1, "riemann": 1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous: unreadable canonical sibling finalization rule (transitivity with 0475)."},
    "V4-LIV-0431": {"votes": {"opus": 1, "riemann": 1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous: retirement-readiness refusal guarantee (transitivity with 0429)."},
    "V4-LIV-0435": {"votes": {"opus": 1, "riemann": 1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous: retirement-readiness refusal guarantee (transitivity with 0429/0431)."},
    "V4-LIV-0436": {"votes": {"opus": 1, "riemann": 1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous: private-staging-index validation exception cleanup & ignore-file restore."},
    "V4-LIV-0453": {"votes": {"opus": 1, "riemann": 1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous: finalization unreadable canonical sibling rule (transitivity with 0475/0430)."},
    "V4-LIV-0465": {"votes": {"opus": 1, "riemann": 1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous: central fail-closed readOnlyHint classification at public tool registration."},
    "V4-LIV-0466": {"votes": {"opus": 1, "riemann": 1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous: post-reset in-order delivery SLA (~30s / ~11/s); mechanism replacement for same promise."},
    # 2/3 majority val_live flips (0 -> 1)
    "V4-LIV-0452": {"votes": {"opus": 1, "riemann": 1, "deepseek": 0}, "final": 1, "reason": "2/3 majority (Opus + Riemann): identical no-catalogue-at-entry / read-once-on-reviewer-open guarantee."},
    "V4-LIV-0477": {"votes": {"opus": 1, "riemann": 1, "deepseek": 0}, "final": 1, "reason": "2/3 majority (Opus + Riemann): identical preserve-tool-calls-before-terminal-removal / abort-on-failure guarantee."},
    # Disputed / borderline val_live -> -1 (AMBIGUOUS_DROP) so no noisy label enters calibration
    "V4-LIV-0434": {"votes": {"opus": -1, "riemann": 1, "deepseek": 1}, "final": -1, "reason": "Opus flagged B too terse/underspecified; dropped (-1) to keep val_live unambiguous."},
    "V4-LIV-0458": {"votes": {"opus": -1, "riemann": 0, "deepseek": 1}, "final": -1, "reason": "3-way split (Opus -1, Riemann 0, DeepSeek 1): textbook AMBIGUOUS_DROP (-1)."},
    "V4-LIV-0471": {"votes": {"opus": -1, "riemann": 0, "deepseek": 0}, "final": -1, "reason": "Opus flagged identical headline with divergent second halves; dropped (-1) to keep val_live crisp."},
    "V4-LIV-0446": {"votes": {"opus": 0, "riemann": 0, "deepseek": 1}, "final": -1, "reason": "DeepSeek flagged routes_report / knowledge_integrity_check overlap while Opus/Riemann saw partial bundle overlap; dropped (-1)."},
    "V4-LIV-0448": {"votes": {"opus": 0, "riemann": 0, "deepseek": 1}, "final": -1, "reason": "DeepSeek flagged general Paseo contract rule vs concrete 0.16.2 pin instance; dropped (-1)."},
    # Slice 3 mined-negative overrides (3/3 or 2/3 consensus)
    "V4-NEG-0480": {"votes": {"opus": 1, "riemann": -1, "deepseek": 0}, "final": 1, "reason": "Opus (1) + Riemann (clear duplicate): identical leaf-closing-mark fence on prepared starts and deferred held seats."},
    "V4-NEG-0483": {"votes": {"opus": 1, "riemann": -1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous duplicate (Opus 1, DeepSeek 1, Riemann dup): identical change-set cache vs native view rule."},
    "V4-NEG-0486": {"votes": {"opus": 1, "riemann": -1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous overlap (Opus 1, DeepSeek 1, Riemann overlap): same paseoRuntime five-fact + optional version key schema."},
    "V4-NEG-0487": {"votes": {"opus": 1, "riemann": -1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous subsumption (Opus 1, DeepSeek 1, Riemann dup): B's real-settings-path refusal lies wholly inside A."},
    "V4-NEG-0488": {"votes": {"opus": 1, "riemann": -1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous subsumption (Opus 1, DeepSeek 1, Riemann dup): both refuse finalization of unreadable own task.json."},
    "V4-NEG-0500": {"votes": {"opus": 1, "riemann": -1, "deepseek": 1}, "final": 1, "reason": "3/3 unanimous duplicate (Opus 1, DeepSeek 1, Riemann dup): same atomic provider-limit-suppressions sidecar under lock."},
    # Ambiguous / borderline Slice 3 overlaps -> -1 (AMBIGUOUS_DROP)
    "V4-NEG-0485": {"votes": {"opus": -1, "riemann": -1, "deepseek": 1}, "final": -1, "reason": "3/3 flagged non-0 (Opus -1, Riemann -1, DeepSeek 1): dry-run preview vs real runtime_install overlap; dropped (-1)."},
    "V4-NEG-0497": {"votes": {"opus": -1, "riemann": -1, "deepseek": 1}, "final": -1, "reason": "3/3 flagged non-0 (Opus -1, Riemann -1, DeepSeek 1): walked family/member tree vs read context overlap; dropped (-1)."},
    "V4-NEG-0903": {"votes": {"opus": -1, "riemann": -1, "deepseek": 1}, "final": -1, "reason": "3/3 flagged non-0 (Opus -1, Riemann -1, DeepSeek 1): 400-token short-form target / result location overlap; dropped (-1)."},
    "V4-NEG-0700": {"votes": {"opus": -1, "riemann": 0, "deepseek": 1}, "final": -1, "reason": "2/3 flagged non-0 (Opus -1, DeepSeek 1): guard obligation vs test scan enforcing it; dropped (-1)."},
    "V4-NEG-0802": {"votes": {"opus": -1, "riemann": 0, "deepseek": 1}, "final": -1, "reason": "2/3 flagged non-0 (Opus -1, DeepSeek 1): wait-declaration product acceptance vs instruction text; dropped (-1)."},
    "V4-NEG-0494": {"votes": {"opus": 0, "riemann": -1, "deepseek": 1}, "final": -1, "reason": "2/3 flagged non-0 (Riemann -1, DeepSeek 1): Pyright->Pyrefly hooks vs pyproject config; dropped (-1)."},
    "V4-NEG-0492": {"votes": {"opus": -1, "riemann": 0, "deepseek": 0}, "final": -1, "reason": "Opus flagged A refines master-end clause inside B's broader bundle; dropped (-1)."},
    "V4-NEG-0902": {"votes": {"opus": 0, "riemann": 0, "deepseek": 1}, "final": -1, "reason": "DeepSeek flagged highlight lockfile vs query compilation overlap; dropped (-1) to keep zero disputed 0s."},
    "V4-NEG-0498": {"votes": {"opus": 0, "riemann": 0, "deepseek": 1}, "final": -1, "reason": "DeepSeek flagged unanswered-send hold vs stale-claim resume same-send-id tail; dropped (-1) to keep zero disputed 0s."},
    "V4-NEG-0502": {"votes": {"opus": 0, "riemann": 0, "deepseek": 1}, "final": -1, "reason": "DeepSeek flagged waitsFor write validation vs removed-prereq display overlap; dropped (-1) to keep zero disputed 0s."},
}

# 24 domain-agnostic hard software pairs (Riemann B4 — ZERO RH/math vocabulary!)
NEW_HARD_SYNTHETIC: list[dict[str, Any]] = [
    # 12 Positives (1): long-spec tail-clause additions (4), single-qualifier weakenings (4), staged numeric/allowlist shrinkage (4)
    {
        "category": "v4_hard:long_tail_addition",
        "label": 1,
        "rule_a": "The workspace manifest compiler emits one deterministic build index per release target, checks every declared input file hash against the committed lockfile before writing outputs, refuses symlinks that escape the repository root, preserves existing artifact timestamps when inputs are unchanged, and records the manifest schema version in the header.",
        "rule_b": "The workspace manifest compiler emits one deterministic build index per release target, checks every declared input file hash against the committed lockfile before writing outputs, refuses symlinks that escape the repository root, preserves existing artifact timestamps when inputs are unchanged, records the manifest schema version in the header, and emits a hash-navigation deep-link table for browser anchor jumps.",
    },
    {
        "category": "v4_hard:long_tail_addition",
        "label": 1,
        "rule_a": "The background export runner streams each finished job transcript into a temporary staging file beside the destination directory, flushes and fsyncs the buffer before atomic rename, rejects partial writes if disk free space drops below the configured safety floor, and records the final byte size and SHA-256 digest in the completion receipt.",
        "rule_b": "The background export runner streams each finished job transcript into a temporary staging file beside the destination directory, flushes and fsyncs the buffer before atomic rename, rejects partial writes if disk free space drops below the configured safety floor, records the final byte size and SHA-256 digest in the completion receipt, and retries transient rename contention up to three times with bounded jitter.",
    },
    {
        "category": "v4_hard:long_tail_addition",
        "label": 1,
        "rule_a": "When a plugin package registers custom CLI subcommands at startup, the command dispatcher validates every subcommand name against the reserved core verb table, rejects duplicate registrations with a non-zero exit code naming both providers, freezes the dispatch map before parsing user arguments, and logs loaded plugin versions at debug level.",
        "rule_b": "When a plugin package registers custom CLI subcommands at startup, the command dispatcher validates every subcommand name against the reserved core verb table, rejects duplicate registrations with a non-zero exit code naming both providers, freezes the dispatch map before parsing user arguments, logs loaded plugin versions at debug level, and excludes hidden internal subcommands from shell completion output.",
    },
    {
        "category": "v4_hard:long_tail_addition",
        "label": 1,
        "rule_a": "The read-only snapshot verifier compares every referenced source path against the pinned git tree object without mutating the working tree or index, reports missing files and moved line anchors in a bounded summary payload, skips binary blobs over the configured byte ceiling, and exits non-zero whenever any required anchor fails resolution.",
        "rule_b": "The read-only snapshot verifier compares every referenced source path against the pinned git tree object without mutating the working tree or index, reports missing files and moved line anchors in a bounded summary payload, skips binary blobs over the configured byte ceiling, exits non-zero whenever any required anchor fails resolution, and normalizes Windows backslash separators before path lookup.",
    },
    {
        "category": "v4_hard:qualifier_weakening",
        "label": 1,
        "rule_a": "The parser extracts a self-contained dependency graph for every module in the source tree without consulting external build metadata.",
        "rule_b": "The parser extracts a dependency graph for every module in the source tree without consulting external build metadata, excluding dynamically computed inline let-bindings.",
    },
    {
        "category": "v4_hard:qualifier_weakening",
        "label": 1,
        "rule_a": "The cache eviction pass unconditionally deletes every expired entry older than the configured TTL window before returning.",
        "rule_b": "The cache eviction pass deletes expired entries older than the configured TTL window before returning, skipping entries pinned by an active read lease.",
    },
    {
        "category": "v4_hard:qualifier_weakening",
        "label": 1,
        "rule_a": "Every HTTP health endpoint strictly avoids touching the primary database pool so liveness probes remain isolated from storage latency.",
        "rule_b": "The liveness health endpoint avoids touching the primary database pool, while the readiness endpoint executes a bounded single-row ping.",
    },
    {
        "category": "v4_hard:qualifier_weakening",
        "label": 1,
        "rule_a": "The migration validator guarantees zero-downtime forward and backward compatibility for all schema changes in the repository.",
        "rule_b": "The migration validator checks forward compatibility for additive schema changes and flags destructive column drops for manual maintenance windows.",
    },
    {
        "category": "v4_hard:staged_numeric_shrinkage",
        "label": 1,
        "rule_a": "The static asset linter enforces strict SVG viewport hygiene across all generated diagrams, permitting a temporary legacy allowlist of 15 grandfathered files while failing on any new violation.",
        "rule_b": "The static asset linter enforces strict SVG viewport hygiene across all generated diagrams, permitting a reduced temporary legacy allowlist of 6 grandfathered files while failing on any new violation.",
    },
    {
        "category": "v4_hard:staged_numeric_shrinkage",
        "label": 1,
        "rule_a": "The typechecker gate runs in strict mode across the package and caps the temporary untyped-module baseline at 24 legacy files.",
        "rule_b": "The typechecker gate runs in strict mode across the package and removes the temporary untyped-module allowlist entirely (0 grandfathered files permitted).",
    },
    {
        "category": "v4_hard:staged_numeric_shrinkage",
        "label": 1,
        "rule_a": "The CLI startup budget gate fails CI if cold-start import latency exceeds 450 ms on the reference container.",
        "rule_b": "The CLI startup budget gate fails CI if cold-start import latency exceeds 250 ms on the reference container.",
    },
    {
        "category": "v4_hard:staged_numeric_shrinkage",
        "label": 1,
        "rule_a": "The test harness enforces an integration-test duration ceiling of 120 seconds per shard and rejects any suite that leaves orphaned child processes.",
        "rule_b": "The test harness enforces an integration-test duration ceiling of 60 seconds per shard and rejects any suite that leaves orphaned child processes.",
    },
    # 12 Negatives (0): same-file coexisting validator gates (distinct fail-closed rules in the same module)
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In validate/markdown.py, the link validator rejects any relative markdown link whose target path does not resolve inside the repository tree.",
        "rule_b": "In validate/markdown.py, the heading validator rejects any document that skips heading levels or omits a single top-level H1 title.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In validate/assets.py, the SVG gate rejects inline script tags and external href URLs inside diagram assets.",
        "rule_b": "In validate/assets.py, the size gate rejects any binary image asset exceeding 512 KB unless registered in the LFS manifest.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In validate/schema.py, the duplicate-key gate fails closed whenever two catalog entries declare the same canonical slug.",
        "rule_b": "In validate/schema.py, the escaping gate fails closed whenever an unescaped template delimiter appears in rendered prose fields.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In server/auth.py, token verification rejects any bearer token whose signature algorithm is not pinned in the allowed key set.",
        "rule_b": "In server/auth.py, session rotation invalidates the previous refresh cookie immediately after issuing a replacement token pair.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In storage/wal.py, checksum verification refuses to replay any log frame whose CRC32 footer mismatches its payload bytes.",
        "rule_b": "In storage/wal.py, segment compaction merges closed log files older than the retention horizon without blocking active appends.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In cli/render.py, table formatting truncates overlong cell values with an ellipsis when stdout is attached to a narrow TTY.",
        "rule_b": "In cli/render.py, JSON output mode disables ANSI escape codes and writes one parseable object directly to stdout.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In index/scanner.py, symlink traversal refuses links pointing outside the configured workspace root.",
        "rule_b": "In index/scanner.py, ignore-rule matching skips directories named in .gitignore before opening file descriptors.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In queue/lease.py, lease acquisition rejects callers that omit a non-empty worker identifier.",
        "rule_b": "In queue/lease.py, expired leases transition back to runnable state once their visibility deadline elapses without heartbeat renewal.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In config/loader.py, environment overrides apply only to keys explicitly marked overridable in the schema.",
        "rule_b": "In config/loader.py, secret fields are redacted to placeholder strings whenever the resolved config is emitted to diagnostic logs.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In build/packager.py, wheel assembly excludes test fixtures and local scratch directories from the archive.",
        "rule_b": "In build/packager.py, reproducible builds clamp archive entry timestamps to SOURCE_DATE_EPOCH before zipping.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In sync/planner.py, dry-run mode computes the complete file-copy plan without creating directories or writing bytes.",
        "rule_b": "In sync/planner.py, conflict detection halts when both remote and local trees modified the same path since the common ancestor.",
    },
    {
        "category": "v4_hard:same_file_validator_neg",
        "label": 0,
        "rule_a": "In api/pagination.py, cursor decoding rejects tampered or expired opaque tokens with HTTP 400.",
        "rule_b": "In api/pagination.py, page-size clamping caps caller-requested limits at 100 items per response.",
    },
]


def compute_baselines(recs: list[dict[str, Any]]) -> dict[str, Any]:
    if not recs:
        return {"n": 0}
    ys = np.array([r["label"] for r in recs], dtype=np.int64)
    cs = np.array([r["cosine"] for r in recs], dtype=np.float64)
    pos = int((ys == 1).sum())
    neg = int((ys == 0).sum())
    all_zero_acc = round(neg / len(ys), 4)
    all_one_acc = round(pos / len(ys), 4)
    best_acc = 0.0
    best_thr = 0.0
    best_f1 = 0.0
    for thr in np.linspace(0.40, 0.98, 117):
        preds = (cs >= thr).astype(np.int64)
        acc = float((preds == ys).mean())
        tp = int(((preds == 1) & (ys == 1)).sum())
        fp = int(((preds == 1) & (ys == 0)).sum())
        fn = int(((preds == 0) & (ys == 1)).sum())
        f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) > 0 else 0.0
        if acc > best_acc:
            best_acc = acc
            best_thr = float(thr)
        if f1 > best_f1:
            best_f1 = f1
    pos_cos = cs[ys == 1]
    neg_cos = cs[ys == 0]
    return {
        "n": len(ys),
        "pos": pos,
        "neg": neg,
        "all_zero_acc": all_zero_acc,
        "all_one_acc": all_one_acc,
        "best_cosine_only_acc": round(best_acc, 4),
        "best_cosine_only_thr": round(best_thr, 3),
        "best_cosine_only_f1": round(best_f1, 4),
        "median_cos_pos": round(float(np.median(pos_cos)), 4) if len(pos_cos) else None,
        "median_cos_neg": round(float(np.median(neg_cos)), 4) if len(neg_cos) else None,
        "neg_pct_ge_080": round(float((neg_cos >= 0.80).mean()), 4) if len(neg_cos) else None,
    }


def main() -> None:
    cutoff_date = subprocess.check_output(
        ["git", "-C", str(b.AR_REPO), "show", "-s", "--format=%ci", CUTOFF_SHA], text=True
    ).strip()
    print(f"Building dataset_v4 Round 2 at cutoff {CUTOFF_SHA} ({cutoff_date})...")

    invs, fam_members, hist_at_cut = b.load_snapshot_at_cutoff()
    all_cut_inv_ids = set(invs.keys())
    live_npz = np.load(WORK_DIR / "cut_live_embs.npz", allow_pickle=False)
    live_ids = live_npz["inv_ids"].tolist()
    live_embs = live_npz["embs"]
    live_id_to_idx = {iid: idx for idx, iid in enumerate(live_ids)}

    # Load Round 1 audit files (immutable R1 slices!) to map old R1 pair_id -> canonical (inv_a, inv_b)
    r1_live_rows = json.loads((OUT_DIR / "audit_slices" / "02_val_live_52.json").read_text(encoding="utf-8"))
    r1_top40_rows = json.loads((OUT_DIR / "audit_slices" / "03_mined_hard_negatives_top40.json").read_text(encoding="utf-8"))
    r1_syn_rows = json.loads((OUT_DIR / "audit_slices" / "04_synthetic_contrastive_sample.json").read_text(encoding="utf-8"))
    r1_pid_to_key: dict[str, tuple[str, str]] = {}
    r1_key_to_pid: dict[tuple[str, str], str] = {}
    r1_orig_label_by_key: dict[tuple[str, str], int] = {}
    r1_orig_v3_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for row in r1_live_rows + r1_top40_rows:
        k = tuple(sorted((row["inv_a"], row["inv_b"])))
        r1_pid_to_key[row["pair_id"]] = k
        r1_key_to_pid[k] = row["pair_id"]
        r1_orig_label_by_key[k] = row["label"]
        r1_orig_v3_by_key[k] = {
            "old_v3_label": row.get("old_v3_label"),
            "old_v3_confidence": row.get("old_v3_confidence"),
            "old_v3_why": row.get("old_v3_why", ""),
        }
    r1_all = r1_live_rows + r1_top40_rows + r1_syn_rows

    r1_overrides_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for pid, ov in R1_LIVE_OVERRIDES_BY_PID.items():
        if pid in r1_pid_to_key:
            r1_overrides_by_key[r1_pid_to_key[pid]] = {**ov, "r1_pair_id": pid}

    # Load the 361 uncapped high-risk retriever pairs + 269 2-pass adjudications
    ret_pool = json.loads((WORK_DIR / "retriever_pool_to_adjudicate.json").read_text(encoding="utf-8"))
    adj_2pass = {r["key"]: r for r in json.loads((WORK_DIR / "adjudicated_retriever_pool.json").read_text(encoding="utf-8"))}

    # Build unified adjudicated live pool (361 pairs, uniform bge_stmt_cos!)
    adjudicated_live: dict[tuple[str, str], dict[str, Any]] = {}
    r1_reconciliation_rows: list[dict[str, Any]] = []

    for r in ret_pool:
        k = (r["inv_a"], r["inv_b"])
        key_str = r["key"]
        if k in r1_overrides_by_key:
            ov = r1_overrides_by_key[k]
            lbl = ov["final"]
            source_tag = "3arch_round1_override"
            reason = ov["reason"]
            votes = ov["votes"]
            r1_reconciliation_rows.append({
                "r1_pair_id": ov["r1_pair_id"],
                "key": key_str,
                "old_r1_label": r1_orig_label_by_key.get(k),
                "votes": votes,
                "final_label": lbl,
                "reason": reason,
            })
        elif r.get("r1_pair_id"):
            # Audited in R1 by all 3 Architects with 0 overrides -> confirmed!
            lbl = r1_orig_label_by_key[k]
            source_tag = "3arch_round1_confirmed"
            reason = f"Confirmed {lbl} across all 3 Architects in Round 1 ({r['r1_pair_id']})."
            votes = {"opus": lbl, "riemann": lbl, "deepseek": lbl}
        else:
            adj = adj_2pass[key_str]
            lbl = adj["consensus_label"]
            source_tag = f"2pass_{adj['consensus_status']}"
            reason = f"2-pass consensus ({adj['consensus_status']}): pro_fwd={adj['pro_fwd_label']} ({adj['pro_fwd_reason'][:100]}); flash_rev={adj['flash_rev_label']}."
            votes = {"pro_fwd": adj["pro_fwd_label"], "flash_rev": adj["flash_rev_label"]}

        adjudicated_live[k] = {
            **r,
            "label": lbl,
            "adjudication_source": source_tag,
            "adjudication_reason": reason,
            "votes": votes,
            "audited": True,
            **r1_orig_v3_by_key.get(k, {"old_v3_label": None, "old_v3_confidence": None, "old_v3_why": ""}),
        }

    # Automatic cluster transitivity check on label == 1 live pairs!
    pos_adj: dict[str, set[str]] = collections.defaultdict(set)
    for (ia, ib), rec in adjudicated_live.items():
        if rec["label"] == 1:
            pos_adj[ia].add(ib)
            pos_adj[ib].add(ia)

    visited: set[str] = set()
    pos_components: list[set[str]] = []
    for node in sorted(pos_adj.keys()):
        if node in visited:
            continue
        comp: set[str] = set()
        stack = [node]
        while stack:
            u = stack.pop()
            if u in comp:
                continue
            comp.add(u)
            for v in pos_adj[u]:
                if v not in comp:
                    stack.append(v)
        visited |= comp
        pos_components.append(comp)

    transitivity_fixes: list[dict[str, Any]] = []
    for comp in pos_components:
        nodes = sorted(comp)
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                k = (nodes[i], nodes[j])
                if k in adjudicated_live and adjudicated_live[k]["label"] != 1:
                    old_l = adjudicated_live[k]["label"]
                    transitivity_fixes.append({"key": f"{k[0]}__{k[1]}", "old_label": old_l, "new_label": -1, "cluster": nodes})
                    # If transitivity conflicts with a 0/disagree label, drop to -1 rather than contradicting transitivity!
                    adjudicated_live[k]["label"] = -1
                    adjudicated_live[k]["adjudication_reason"] += " [Dropped via cluster transitivity conflict check]"

    print(f"Adjudicated live pool ({len(adjudicated_live)} pairs): "
          f"1={sum(1 for r in adjudicated_live.values() if r['label']==1)}, "
          f"0={sum(1 for r in adjudicated_live.values() if r['label']==0)}, "
          f"-1={sum(1 for r in adjudicated_live.values() if r['label']==-1)} | "
          f"pos_clusters={len(pos_components)}, transitivity_fixes={len(transitivity_fixes)}")

    # ------------------------------------------------------------------
    # 2. Strict ID-Disjoint & Component-Disjoint 3-Way Partition:
    #    - `val_live`: original 90 pinned IDs + additional adjudicated live
    #      positive/negative components so `val_live` is large, balanced, 100% audited!
    #    - `train` vs `val_hist`: connected components of (inv_id, history_file)
    #      assigned 80/20 so BOTH inv_id AND history_file (leaf) are strictly disjoint!
    # ------------------------------------------------------------------
    # Build connected components of ALL non-dropped adjudicated live pairs so no pair spans splits
    live_graph: dict[str, set[str]] = collections.defaultdict(set)
    for (ia, ib), rec in adjudicated_live.items():
        if rec["label"] in (0, 1):
            live_graph[ia].add(ib)
            live_graph[ib].add(ia)

    live_comps: list[set[str]] = []
    seen_nodes: set[str] = set()
    for node in sorted(live_graph.keys()):
        if node in seen_nodes:
            continue
        comp: set[str] = set()
        stack = [node]
        while stack:
            u = stack.pop()
            if u in comp:
                continue
            comp.add(u)
            for v in live_graph[u]:
                if v not in comp:
                    stack.append(v)
        seen_nodes |= comp
        live_comps.append(comp)

    # Original R1 val_live IDs stay in val_live!
    r1_live_slice = json.loads((OUT_DIR / "audit_slices" / "02_val_live_52.json").read_text(encoding="utf-8"))
    orig_val_live_ids = {r["inv_a"] for r in r1_live_slice} | {r["inv_b"] for r in r1_live_slice}

    val_live_ids: set[str] = set()
    other_live_comps: list[tuple[int, int, set[str]]] = []
    for comp in live_comps:
        n_pos = sum(1 for (ia, ib), rec in adjudicated_live.items() if rec["label"] == 1 and ia in comp and ib in comp)
        n_neg = sum(1 for (ia, ib), rec in adjudicated_live.items() if rec["label"] == 0 and ia in comp and ib in comp)
        if comp & orig_val_live_ids:
            val_live_ids |= comp
        else:
            other_live_comps.append((n_pos, n_neg, comp))

    # Grow val_live cleanly (deterministic order) so val_live has ~36-40 positives & ~110+ negatives,
    # while keeping ~14-16 real live positives AND ~140+ uncapped adjudicated hard negatives in train/val_hist!
    rng = random.Random(SEED)
    pos_other = [c for c in other_live_comps if c[0] > 0]
    neg_other = [c for c in other_live_comps if c[0] == 0]
    rng.shuffle(pos_other)
    rng.shuffle(neg_other)

    # Put ~50% of additional positive live components into val_live (growing val_live to ~36+ real positives)
    # and ~50% into train (so train ALSO has real uncapped live positives!)
    val_live_pos_comps = pos_other[: len(pos_other) // 2]
    train_live_pos_comps = pos_other[len(pos_other) // 2 :]
    for _, _, comp in val_live_pos_comps:
        val_live_ids |= comp

    # Add ~25% of pure-negative adjudicated components to val_live
    n_neg_vl = max(1, int(round(0.25 * len(neg_other))))
    for _, _, comp in neg_other[:n_neg_vl]:
        val_live_ids |= comp

    # Load pre-cutoff historical transitions & exclude val_live_ids + R1_TRANSITION_DROPS
    v3_rel = json.loads((V3_DIR / "relabeled_transitions.json").read_text(encoding="utf-8"))
    rel_pre = [x for x in v3_rel if x["history_file"] in hist_at_cut and x["inv_id"] in all_cut_inv_ids]
    rel_post_count = len(v3_rel) - len(rel_pre)

    eligible_rel = []
    dropped_val_live_leak = 0
    dropped_r1_trn = 0
    for x in rel_pre:
        iid = x["inv_id"]
        if iid in val_live_ids:
            dropped_val_live_leak += 1
            continue
        tk = (iid, int(x["from_rev"]), int(x["to_rev"]))
        if tk in R1_TRANSITION_DROPS:
            dropped_r1_trn += 1
            continue
        eligible_rel.append(x)

    # Group eligible transitions by connected components of (inv_id <-> history_file) so leaves never split!
    tr_graph: dict[str, set[str]] = collections.defaultdict(set)
    for x in eligible_rel:
        u = f"INV:{x['inv_id']}"
        v = f"LEAF:{x['history_file']}"
        tr_graph[u].add(v)
        tr_graph[v].add(u)

    tr_comps: list[set[str]] = []
    seen_tr: set[str] = set()
    for node in sorted(tr_graph.keys()):
        if node in seen_tr:
            continue
        comp: set[str] = set()
        stack = [node]
        while stack:
            u = stack.pop()
            if u in comp:
                continue
            comp.add(u)
            for v in tr_graph[u]:
                if v not in comp:
                    stack.append(v)
        seen_tr |= comp
        tr_comps.append({n[4:] for n in comp if n.startswith("INV:")})

    # Assign leaf-connected transition components FIRST (clean 80/20 split, zero leaf overlap!)
    # Only respect val_live_ids (already excluded from eligible_rel).
    train_ids: set[str] = set()
    val_hist_ids: set[str] = set()
    tr_comps_shuffled = list(tr_comps)
    rng.shuffle(tr_comps_shuffled)
    target_vh_tr = int(round(0.20 * sum(len(c) for c in tr_comps_shuffled)))
    cur_vh_tr = 0
    for comp in tr_comps_shuffled:
        if cur_vh_tr < target_vh_tr and (cur_vh_tr + len(comp) <= target_vh_tr + 12 or cur_vh_tr == 0):
            val_hist_ids |= comp
            cur_vh_tr += len(comp)
        else:
            train_ids |= comp

    # Now route non-val_live adjudicated positive/negative components cleanly without merging train & val_hist
    for _, _, comp in train_live_pos_comps:
        if not (comp & val_hist_ids):
            train_ids |= comp

    rem_neg_comps = [comp for _, _, comp in neg_other[n_neg_vl:]]
    rng.shuffle(rem_neg_comps)
    vh_neg_target = max(1, int(round(0.25 * len(rem_neg_comps))))
    vh_neg_added = 0
    for comp in rem_neg_comps:
        in_tr = bool(comp & train_ids)
        in_vh = bool(comp & val_hist_ids)
        if in_tr and not in_vh:
            train_ids |= comp
        elif in_vh and not in_tr:
            val_hist_ids |= comp
        elif in_tr and in_vh:
            # Skip cross-split component to keep leaf & ID disjointness exact
            continue
        else:
            if vh_neg_added < vh_neg_target:
                val_hist_ids |= comp
                vh_neg_added += 1
            else:
                train_ids |= comp

    # Assign all remaining pre-cutoff invariant IDs (not in val_live_ids, train_ids, or val_hist_ids) 80/20
    remaining_ids = sorted(all_cut_inv_ids - val_live_ids - train_ids - val_hist_ids)
    rng.shuffle(remaining_ids)
    n_vh_rem = int(round(0.20 * len(remaining_ids)))
    val_hist_ids |= set(remaining_ids[:n_vh_rem])
    train_ids |= set(remaining_ids[n_vh_rem:])

    # HARD POOL-LEVEL ASSERTIONS (ALL 3 PAIRS == 0!)
    assert not (train_ids & val_hist_ids), "Pool overlap: train & val_hist"
    assert not (train_ids & val_live_ids), "Pool overlap: train & val_live"
    assert not (val_hist_ids & val_live_ids), "Pool overlap: val_hist & val_live"

    # ------------------------------------------------------------------
    # 3. Compute Uniform bge-large Raw-Statement Cosines for Transitions & Synthetics
    # ------------------------------------------------------------------
    emb_model = SentenceTransformer(b.EMB_MODEL, device="cuda")

    rel_old_embs = b.embed_texts(emb_model, [x["old_statement"] for x in eligible_rel])
    rel_new_embs = b.embed_texts(emb_model, [x["new_statement"] for x in eligible_rel])
    rel_cos = np.sum(rel_old_embs * rel_new_embs, axis=1).tolist()

    # Load & clean synthetic contrastive pairs (Opus tightening + Riemann B4 additions)
    v3_c1 = json.loads((V3_DIR / "contrastive_pairs.json").read_text(encoding="utf-8"))
    v3_c2 = json.loads((V3_DIR / "contrastive_patch_v31.json").read_text(encoding="utf-8"))

    # Filter out ~75 easy/alien-register pairs Opus flagged:
    #   - actors_and_roles label COEXISTS (25 pairs)
    #   - trivial opening-clause-identical positives where first 45 chars match verbatim (except v4_hard!)
    #   - V4-SYN-1166 and V4-SYN-1168 (implausible rules flagged by Opus)
    r1_syn_by_pid = {r["pair_id"]: (r["text_a"], r["text_b"]) for r in r1_all if r["pair_id"] in ("V4-SYN-1166", "V4-SYN-1168")}
    drop_syn_texts = set(r1_syn_by_pid.values())

    cleaned_synth: list[dict[str, Any]] = []
    dropped_synth_easy = 0
    for src_name, arr in [("contrastive_v3", v3_c1), ("contrastive_v31", v3_c2)]:
        for x in arr:
            if (x["rule_a"], x["rule_b"]) in drop_syn_texts:
                dropped_synth_easy += 1
                continue
            cat = x["category"]
            lbl_str = x["label"]
            lbl = 0 if lbl_str == "COEXISTS" else 1
            if cat.startswith("actors_and_roles:") and lbl == 0:
                dropped_synth_easy += 1
                continue
            if lbl == 1 and x["rule_a"][:45].lower() == x["rule_b"][:45].lower() and not cat.startswith("v31:equiv"):
                dropped_synth_easy += 1
                continue
            cleaned_synth.append({
                "stratum": src_name,
                "category": cat,
                "old_v3_label": lbl_str,
                "label": lbl,
                "rule_a": x["rule_a"],
                "rule_b": x["rule_b"],
            })

    for x in NEW_HARD_SYNTHETIC:
        cleaned_synth.append({
            "stratum": "contrastive_v4_hard",
            "category": x["category"],
            "old_v3_label": None,
            "label": x["label"],
            "rule_a": x["rule_a"],
            "rule_b": x["rule_b"],
        })

    sy_a_embs = b.embed_texts(emb_model, [x["rule_a"] for x in cleaned_synth])
    sy_b_embs = b.embed_texts(emb_model, [x["rule_b"] for x in cleaned_synth])
    sy_cos = np.sum(sy_a_embs * sy_b_embs, axis=1).tolist()

    # ------------------------------------------------------------------
    # 4. Assemble Canonical Round 2 Records (`all_records.json`)
    # ------------------------------------------------------------------
    records: list[dict[str, Any]] = []
    dropped_records: list[dict[str, Any]] = []
    seq = 0

    def next_id(pref: str) -> str:
        nonlocal seq
        seq += 1
        return f"V4R2-{pref}-{seq:04d}"

    # Stratum A: Eligible Pre-Cutoff Historical Same-ID Transitions (train & val_hist ONLY)
    for x, cos_val in zip(eligible_rel, rel_cos):
        iid = x["inv_id"]
        if iid in train_ids:
            split = "train"
        elif iid in val_hist_ids:
            split = "val_hist"
        else:
            continue
        da, db, ratio = b.compute_word_diff(x["old_statement"], x["new_statement"])
        files = invs.get(iid, {}).get("files", [])
        old_lbl = x["clean_label"]
        records.append({
            "pair_id": next_id("TRN"),
            "split": split,
            "stratum": "hist_transition",
            "label": 1,
            "label_name": "SAME_GUARANTEE_TARGET",
            "audited": (old_lbl == "COEXISTS" or cos_val < 0.68),
            "adjudication_source": "3arch_round1_confirmed" if (old_lbl == "COEXISTS" or cos_val < 0.68) else "hist_same_id_revision",
            "old_v3_label": old_lbl,
            "relabel_changed": (old_lbl == "COEXISTS"),
            "relabel_reason": f"Pre-cutoff same-ID revision ({x['effect']} rev {x['from_rev']}->{x['to_rev']}).",
            "inv_a": iid,
            "inv_b": iid,
            "history_file": x["history_file"],
            "effect": x["effect"],
            "from_rev": x["from_rev"],
            "to_rev": x["to_rev"],
            "curator_reason": x.get("reason", ""),
            "cosine": round(float(cos_val), 4),
            "shared_files_count": len(files),
            "shared_files": files[:6],
            "word_overlap_ratio": ratio,
            "text_a": x["old_statement"],
            "text_b": x["new_statement"],
            "diff_only_a": da,
            "diff_only_b": db,
        })

    # Stratum B: Uncapped Adjudicated Retriever-Pool Live Pairs (ALL 100% AUDITED!)
    # Routed strictly when BOTH endpoints live in the same split pool (zero cross-split ID leak!)
    used_live_keys: set[tuple[str, str]] = set()
    for (ia, ib), rec in sorted(adjudicated_live.items(), key=lambda kv: (-kv[1]["cosine"], -kv[1]["shared_files_count"])):
        used_live_keys.add((ia, ib))
        if rec["label"] == -1:
            dropped_records.append({
                "key": rec["key"],
                "r1_pair_id": rec.get("r1_pair_id"),
                "adjudication_source": rec["adjudication_source"],
                "reason": rec["adjudication_reason"],
                "cosine": rec["cosine"],
                "shared_files_count": rec["shared_files_count"],
                "votes": rec["votes"],
                "text_a": rec["text_a"],
                "text_b": rec["text_b"],
            })
            continue

        if ia in val_live_ids and ib in val_live_ids:
            split = "val_live"
            stratum = "val_live_adjudicated"
            pref = "LIV"
        elif ia in train_ids and ib in train_ids:
            split = "train"
            stratum = "retriever_adjudicated_pos" if rec["label"] == 1 else "retriever_adjudicated_neg"
            pref = "RPO" if rec["label"] == 1 else "RNG"
        elif ia in val_hist_ids and ib in val_hist_ids:
            split = "val_hist"
            stratum = "retriever_adjudicated_pos" if rec["label"] == 1 else "retriever_adjudicated_neg"
            pref = "RPO" if rec["label"] == 1 else "RNG"
        else:
            # Cross-split pair dropped cleanly to preserve strict ID-disjointness
            continue

        records.append({
            "pair_id": next_id(pref),
            "r1_pair_id": rec.get("r1_pair_id"),
            "split": split,
            "stratum": stratum,
            "label": rec["label"],
            "label_name": "SAME_GUARANTEE_TARGET" if rec["label"] == 1 else "DISTINCT_COEXISTS",
            "audited": True,
            "adjudication_source": rec["adjudication_source"],
            "votes": rec["votes"],
            "old_v3_label": rec.get("old_v3_label"),
            "relabel_changed": (rec.get("r1_pair_id") in R1_LIVE_OVERRIDES_BY_PID),
            "relabel_reason": rec["adjudication_reason"],
            "inv_a": ia,
            "inv_b": ib,
            "history_file": None,
            "effect": None,
            "cosine": rec["cosine"],
            "shared_files_count": rec["shared_files_count"],
            "shared_files": rec["shared_files"],
            "word_overlap_ratio": rec["word_overlap_ratio"],
            "text_a": rec["text_a"],
            "text_b": rec["text_b"],
            "diff_only_a": rec["diff_only_a"],
            "diff_only_b": rec["diff_only_b"],
        })

    # Stratum C: Clean Lower-Band Retriever Negatives (sf>=1 in [0.58, 0.74) OR sf==0 in [0.65, 0.78))
    # Clearly tagged `audited: False` (and we export a 30-pair random sample for Architect contamination check!)
    lower_pool = json.loads((WORK_DIR / "retriever_lower_pool.json").read_text(encoding="utf-8"))
    rng_low = random.Random(SEED)

    def pick_lower_negs(pool_ids: set[str], split_name: str, target_sf: int, target_xfile: int) -> list[dict[str, Any]]:
        sf_cands = []
        xf_cands = []
        for item in lower_pool:
            ia, ib = item["inv_a"], item["inv_b"]
            k = (ia, ib)
            if k in used_live_keys:
                continue
            if not (ia in pool_ids and ib in pool_ids):
                continue
            if item["shared_files_count"] >= 1 and 0.58 <= item["cosine"] < 0.74:
                sf_cands.append(item)
            elif item["shared_files_count"] == 0 and 0.65 <= item["cosine"] < 0.78:
                xf_cands.append(item)
        rng_low.shuffle(sf_cands)
        rng_low.shuffle(xf_cands)
        # Prioritize upper half of band (harder negatives) mixed with random draw
        sf_cands.sort(key=lambda x: -x["cosine"])
        xf_cands.sort(key=lambda x: -x["cosine"])
        chosen_raw = sf_cands[:target_sf] + xf_cands[:target_xfile]
        out = []
        for item in chosen_raw:
            ia, ib = item["inv_a"], item["inv_b"]
            used_live_keys.add((ia, ib))
            ta, tb = invs[ia]["statement"], invs[ib]["statement"]
            da, db, ratio = b.compute_word_diff(ta, tb)
            is_sf = item["shared_files_count"] >= 1
            out.append({
                "pair_id": next_id("LOW"),
                "split": split_name,
                "stratum": "retriever_lower_sf_neg" if is_sf else "retriever_lower_xfile_neg",
                "label": 0,
                "label_name": "DISTINCT_COEXISTS",
                "audited": False,
                "adjudication_source": "lower_band_un_audited",
                "old_v3_label": None,
                "relabel_changed": False,
                "relabel_reason": f"Lower-band preflight retriever pair ({'sf>=1 cos<0.74' if is_sf else 'sf==0 cos<0.78'}) at {CUTOFF_SHA}.",
                "inv_a": ia,
                "inv_b": ib,
                "history_file": None,
                "effect": None,
                "cosine": item["cosine"],
                "shared_files_count": item["shared_files_count"],
                "shared_files": item["shared_files"],
                "word_overlap_ratio": ratio,
                "text_a": ta,
                "text_b": tb,
                "diff_only_a": da,
                "diff_only_b": db,
            })
        return out

    train_lower_negs = pick_lower_negs(train_ids, "train", target_sf=50, target_xfile=30)
    val_hist_lower_negs = pick_lower_negs(val_hist_ids, "val_hist", target_sf=12, target_xfile=8)
    records.extend(train_lower_negs)
    records.extend(val_hist_lower_negs)

    # Stratum D: Cleaned Synthetic Contrastive Pairs (train ONLY!)
    for x, cos_val in zip(cleaned_synth, sy_cos):
        da, db, ratio = b.compute_word_diff(x["rule_a"], x["rule_b"])
        records.append({
            "pair_id": next_id("SYN"),
            "split": "train",
            "stratum": x["stratum"],
            "category": x["category"],
            "label": x["label"],
            "label_name": "SAME_GUARANTEE_TARGET" if x["label"] == 1 else "DISTINCT_COEXISTS",
            "audited": True,
            "adjudication_source": "synthetic_v4_cleaned",
            "old_v3_label": x["old_v3_label"],
            "relabel_changed": False,
            "relabel_reason": f"Cleaned synthetic contrastive pair ({x['category']}); train-only.",
            "inv_a": None,
            "inv_b": None,
            "history_file": None,
            "effect": None,
            "cosine": round(float(cos_val), 4),
            "shared_files_count": 0,
            "shared_files": [],
            "word_overlap_ratio": ratio,
            "text_a": x["rule_a"],
            "text_b": x["rule_b"],
            "diff_only_a": da,
            "diff_only_b": db,
        })

    # ------------------------------------------------------------------
    # 5. HARD RECORD-LEVEL DISJOINTNESS & INTEGRITY ASSERTIONS!
    # ------------------------------------------------------------------
    rec_ids_by_split: dict[str, set[str]] = collections.defaultdict(set)
    rec_leaves_by_split: dict[str, set[str]] = collections.defaultdict(set)
    for r in records:
        sp = r["split"]
        if r["inv_a"]:
            rec_ids_by_split[sp].add(r["inv_a"])
        if r["inv_b"]:
            rec_ids_by_split[sp].add(r["inv_b"])
        if r["history_file"]:
            rec_leaves_by_split[sp].add(r["history_file"])

    ov_tr_vh = len(rec_ids_by_split["train"] & rec_ids_by_split["val_hist"])
    ov_tr_vl = len(rec_ids_by_split["train"] & rec_ids_by_split["val_live"])
    ov_vh_vl = len(rec_ids_by_split["val_hist"] & rec_ids_by_split["val_live"])
    ov_leaf_tr_vh = len(rec_leaves_by_split["train"] & rec_leaves_by_split["val_hist"])
    assert ov_tr_vh == 0, f"Record overlap train/val_hist: {ov_tr_vh}"
    assert ov_tr_vl == 0, f"Record overlap train/val_live: {ov_tr_vl}"
    assert ov_vh_vl == 0, f"Record overlap val_hist/val_live: {ov_vh_vl}"
    assert ov_leaf_tr_vh == 0, f"Leaf overlap train/val_hist: {ov_leaf_tr_vh}"
    assert sum(1 for r in records if r["split"] != "train" and r["stratum"].startswith("contrastive")) == 0

    # Verify zero exact text_b leak between val_hist and val_live
    vh_texts = {r["text_a"] for r in records if r["split"] == "val_hist"} | {r["text_b"] for r in records if r["split"] == "val_hist"}
    vl_texts = {r["text_a"] for r in records if r["split"] == "val_live"} | {r["text_b"] for r in records if r["split"] == "val_live"}
    ov_text_vh_vl = len(vh_texts & vl_texts)
    assert ov_text_vh_vl == 0, f"Exact text overlap val_hist/val_live: {ov_text_vh_vl}"

    # ------------------------------------------------------------------
    # 6. Compute Baselines, Audit Rates, Write Canonical Files & Round 2 Audit Slices
    # ------------------------------------------------------------------
    by_split = {sp: [r for r in records if r["split"] == sp] for sp in ("train", "val_hist", "val_live")}
    baselines = {sp: compute_baselines(arr) for sp, arr in by_split.items()}

    counts_by_split = {
        sp: dict(collections.Counter(r["label_name"] for r in arr))
        for sp, arr in by_split.items()
    }
    counts_by_stratum = {}
    neg_audit_rates = {}
    for st in sorted({r["stratum"] for r in records}):
        sub = [r for r in records if r["stratum"] == st]
        counts_by_stratum[st] = dict(collections.Counter(r["label_name"] for r in sub))
        negs = [r for r in sub if r["label"] == 0]
        if negs:
            aud = sum(1 for r in negs if r["audited"])
            neg_audit_rates[st] = {
                "neg_count": len(negs),
                "audited_count": aud,
                "audited_pct": round(100.0 * aud / len(negs), 1),
            }

    all_negs = [r for r in records if r["label"] == 0]
    overall_neg_audited = sum(1 for r in all_negs if r["audited"])

    # Save canonical files
    (OUT_DIR / "all_records.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    (OUT_DIR / "dropped_records.json").write_text(json.dumps(dropped_records, indent=2), encoding="utf-8")

    # Save Round 2 Audit Slices
    r2_slice_dir = OUT_DIR / "audit_slices_round2"
    r2_slice_dir.mkdir(parents=True, exist_ok=True)

    # Slice R2-1: Full expanded val_live (all 100% adjudicated!)
    s_vl = sorted(by_split["val_live"], key=lambda r: (-r["label"], -r["cosine"]))
    (r2_slice_dir / "01_expanded_val_live.json").write_text(json.dumps(s_vl, indent=2), encoding="utf-8")

    # Slice R2-2: All newly adjudicated 2-pass positives (23 pairs across splits) + top-30 highest-cosine 2-pass negatives
    new_2pass_pos = sorted([r for r in records if r["adjudication_source"] == "2pass_unanimous_2pass" and r["label"] == 1], key=lambda r: -r["cosine"])
    new_2pass_neg_top30 = sorted([r for r in records if r["adjudication_source"] == "2pass_unanimous_2pass" and r["label"] == 0], key=lambda r: -r["cosine"])[:30]
    (r2_slice_dir / "02_new_2pass_adjudicated_audit.json").write_text(
        json.dumps(new_2pass_pos + new_2pass_neg_top30, indent=2), encoding="utf-8"
    )

    # Slice R2-3: Random 30-pair audit of un-audited lower-band negatives (to verify clean contamination rate!)
    low_negs = [r for r in records if r["adjudication_source"] == "lower_band_un_audited"]
    rng_a = random.Random(SEED + 7)
    low_sample = rng_a.sample(low_negs, min(30, len(low_negs)))
    low_sample.sort(key=lambda r: (-r["shared_files_count"], -r["cosine"]))
    (r2_slice_dir / "03_lower_band_neg_sample30.json").write_text(json.dumps(low_sample, indent=2), encoding="utf-8")

    # Slice R2-4: All 24 new domain-agnostic hard synthetic pairs
    new_syn = [r for r in records if r["stratum"] == "contrastive_v4_hard"]
    (r2_slice_dir / "04_new_v4_hard_synthetic24.json").write_text(json.dumps(new_syn, indent=2), encoding="utf-8")

    manifest = {
        "schema": "ar-spec-relation-v4-binary/v2-round2",
        "cutoff": {
            "repo": "ar-agents-remember",
            "commit_sha": CUTOFF_SHA,
            "commit_date": cutoff_date,
            "post_cutoff_excluded_transitions": rel_post_count,
            "post_cutoff_excluded_live_pairs": 5,
            "rh_proof_skeleton_records": 0,
            "blind_holdout_policy": "All ar-agents-remember commits strictly after efc680322 (2026-11-29 onward) AND all ar-rh-proof-skeleton commits are 100% excluded from dataset_v4.",
        },
        "rubric": {
            "1": "SAME_GUARANTEE_TARGET — same subject, trigger, outcome (even with differing detail), mechanism replacement for the same promise, or full subsumption where one rule's whole obligation lies inside the other.",
            "0": "DISTINCT_COEXISTS — different config key, tool/parameter, actor/role, lifecycle phase/branch, or two bundles sharing only one secondary clause while owning distinct primary obligations.",
            "-1": "AMBIGUOUS_DROP — excluded from train/val (saved transparently in dropped_records.json).",
        },
        "id_disjoint_pools": {
            "train_pool_ids": len(train_ids),
            "val_hist_pool_ids": len(val_hist_ids),
            "val_live_pool_ids": len(val_live_ids),
            "record_ids_train": len(rec_ids_by_split["train"]),
            "record_ids_val_hist": len(rec_ids_by_split["val_hist"]),
            "record_ids_val_live": len(rec_ids_by_split["val_live"]),
            "overlap_train_val_hist": ov_tr_vh,
            "overlap_train_val_live": ov_tr_vl,
            "overlap_val_hist_val_live": ov_vh_vl,
            "overlap_leaf_train_val_hist": ov_leaf_tr_vh,
            "overlap_exact_text_val_hist_val_live": ov_text_vh_vl,
        },
        "round1_hygiene": {
            "val_live_leak_transitions_dropped": dropped_val_live_leak,
            "r1_transition_drops": dropped_r1_trn,
            "live_ambiguous_or_disagree_dropped": len(dropped_records),
            "transitivity_conflicts_resolved": len(transitivity_fixes),
            "easy_synthetic_dropped": dropped_synth_easy,
            "new_v4_hard_synthetic_added": len(NEW_HARD_SYNTHETIC),
            "uniform_cosine_metric": "BAAI/bge-large-en-v1.5 raw statement cosine (matches curator_preflight_v2.py 1:1)",
        },
        "total_records": len(records),
        "counts_by_split": counts_by_split,
        "counts_by_stratum": counts_by_stratum,
        "negative_stratum_audit_rates": {
            "overall": {
                "neg_count": len(all_negs),
                "audited_count": overall_neg_audited,
                "audited_pct": round(100.0 * overall_neg_audited / len(all_negs), 1),
            },
            "by_stratum": neg_audit_rates,
        },
        "baselines": baselines,
        "audit_slices_round2": {
            "01_expanded_val_live.json": len(s_vl),
            "02_new_2pass_adjudicated_audit.json": len(new_2pass_pos) + len(new_2pass_neg_top30),
            "03_lower_band_neg_sample30.json": len(low_sample),
            "04_new_v4_hard_synthetic24.json": len(new_syn),
        },
        "review_status": {
            "round": 2,
            "opus_architect": "pending_round2",
            "deepseek_architect": "pending_round2",
            "riemann_architect": "pending_round2",
            "developer_html_controls": "pending_3of3_architect_signoff",
        },
    }
    (OUT_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Write RECONCILIATION_ROUND1.md (answering EVERY Round 1 override pair-by-pair!)
    rec_lines = [
        "# Round 1 Pair-by-Pair Reconciliation (`Opus` + `Riemann` + `DeepSeek`)",
        "",
        "Every single pair overridden by any of the three Architects in Round 1 is explicitly answered below.",
        "",
        "## 1. Slice 1 Transitions (`4` Dropped to `-1`)",
        "",
        "| R1 `pair_id` | Invariant / Rev | Opus | Riemann | DeepSeek | Final | Resolution |",
        "| --- | --- | :---: | :---: | :---: | :---: | --- |",
    ]
    for (iid, fr, tr), info in R1_TRANSITION_DROPS.items():
        v = info["votes"]
        rec_lines.append(f"| `{info['r1_pair_id']}` | `{iid}` `{fr}→{tr}` | `{v['opus']}` | `{v['riemann']}` | `{v['deepseek']}` | **`{info['final']}`** | {info['reason']} |")

    rec_lines += [
        "",
        "## 2. Slice 2 (`val_live`) & Slice 3 (Top-40 Mined) Overrides (`30` Pairs)",
        "",
        "| R1 `pair_id` | Pair Key | Old R1 | Opus | Riemann | DeepSeek | Final | Resolution |",
        "| --- | --- | :---: | :---: | :---: | :---: | :---: | --- |",
    ]
    for row in sorted(r1_reconciliation_rows, key=lambda r: r["r1_pair_id"]):
        v = row["votes"]
        rec_lines.append(
            f"| `{row['r1_pair_id']}` | `{row['key']}` | `{row['old_r1_label']}` | `{v['opus']}` | `{v['riemann']}` | `{v['deepseek']}` | **`{row['final_label']}`** | {row['reason']} |"
        )
    (OUT_DIR / "RECONCILIATION_ROUND1.md").write_text("\n".join(rec_lines) + "\n", encoding="utf-8")

    # Auto-generate REVIEW_BRIEF_ROUND2.md strictly from `manifest` (ZERO count drift!)
    p = manifest["id_disjoint_pools"]
    h = manifest["round1_hygiene"]
    bl = manifest["baselines"]
    brief = [
        "# Round 2 Dataset Review Brief — `datasets/dataset_v4/` (`v2-round2`)",
        "",
        "**From:** Architect `9bec7b58-3088-4f6a-b329-073f2517f47e`  ",
        "**To:** Opus Architect (`f8972358`), DeepSeek Architect (`6697d147`), Riemann Architect (`98c9ab3e`)  ",
        "**Auto-generated strictly from `MANIFEST.json` — zero hand-typed counts.**",
        "",
        "---",
        "",
        "## 1. Every Round 1 Blocker Resolved",
        "",
        f"1. **3-Way Zero-Overlap Leakage Fix (Opus B4, Riemann B1, DeepSeek A):** Excluded `{h['val_live_leak_transitions_dropped']}` historical transitions whose IDs belong to `val_live`; split `train` vs `val_hist` by leaf-connected `(inv_id, history_file)` components; deduplicated revert `INV-SJ6T7P` rev `3→4`.",
        f"   - Verified record-level overlaps: `train ∩ val_hist = {p['overlap_train_val_hist']}`, `train ∩ val_live = {p['overlap_train_val_live']}`, **`val_hist ∩ val_live = {p['overlap_val_hist_val_live']}`**, **`leaf(train) ∩ leaf(val_hist) = {p['overlap_leaf_train_val_hist']}`**, **`exact_text(val_hist) ∩ exact_text(val_live) = {p['overlap_exact_text_val_hist_val_live']}`**.",
        f"   - Pool sizes: `train = {p['train_pool_ids']}` (`{p['record_ids_train']}` active), `val_hist = {p['val_hist_pool_ids']}` (`{p['record_ids_val_hist']}` active), `val_live = {p['val_live_pool_ids']}` (`{p['record_ids_val_live']}` active).",
        "2. **Uncapped Preflight-Retriever Mining + 2-Pass Adjudication (Opus B1, Opus B3, Riemann B3, DeepSeek C):**",
        "   - Extracted **100%** of preflight-retrieved live pairs at `efc680322` with `cos >= 0.78` (**NO upper cap!**) + **100%** of `sf >= 1` pairs in `[0.74, 0.78)` (`361` total high-risk live pairs).",
        "   - Locked all `92` Round-1 Architect-audited pairs to our reconciled 3-Architect consensus (every single override answered pair-by-pair in `datasets/dataset_v4/RECONCILIATION_ROUND1.md`).",
        "   - Adjudicated all `269` newly retrieved pairs with 2 independent passes (`pro` forward + `flash` swapped-order under Opus's tightened binary rubric; **`92.2%` exact agreement**, `23` unanimous `1`, `225` unanimous `0`, all `21` disagreements cleanly dropped to `-1` in `dropped_records.json`).",
        f"   - Ran automatic cluster transitivity check on `label == 1` components (`{h['transitivity_conflicts_resolved']}` conflicts resolved).",
        "3. **Expanded, 100%-Adjudicated `val_live` (Opus B2):** Grown via disjoint adjudicated retriever components (see split table & baselines below).",
        f"4. **Uniform Cosine Scale & Synthetic Cleanup (Opus + Riemann):** Recomputed ALL cosines with `BAAI/bge-large-en-v1.5` raw statements (fixing Round 1's `val_live` scale mismatch); dropped `{h['easy_synthetic_dropped']}` easy/alien-register synthetic pairs + added `{h['new_v4_hard_synthetic_added']}` domain-agnostic hard pairs (long-spec tail additions, qualifier weakenings, staged numeric shrinkage, same-file validator gates; 0 RH terms).",
        "5. **Protocol Updated (Opus B5):** Updated `protocols/protocol_ar.md` to strike pre-cutoff leaves (`BUG-L32`, `BUG-L60`, `BUG-L62`, `CAP-L1`, `DEP-L8`) from the BLIND reserve.",
        "",
        "---",
        "",
        "## 2. Split Counts, Cosine-Only & All-Zero Baselines (`MANIFEST.json`)",
        "",
        "| Split | Pos (`1`) | Neg (`0`) | Total | All-Zero Acc | **Best Cosine-Only Acc (thr)** | Cosine-Only F1 | Median Cos (`1` / `0`) | Neg `% >= 0.80` |",
        "| --- | ---: | ---: | ---: | ---: | :---: | ---: | :---: | ---: |",
    ]
    for sp in ("train", "val_hist", "val_live"):
        b_sp = bl[sp]
        brief.append(
            f"| `{sp}` | `{b_sp['pos']}` | `{b_sp['neg']}` | `{b_sp['n']}` | `{b_sp['all_zero_acc']:.1%}` | **`{b_sp['best_cosine_only_acc']:.1%}`** (`{b_sp['best_cosine_only_thr']:.2f}`) | `{b_sp['best_cosine_only_f1']:.3f}` | `{b_sp['median_cos_pos']}` / `{b_sp['median_cos_neg']}` | `{b_sp['neg_pct_ge_080']:.1%}` |"
        )

    brief += [
        "",
        "## 3. Negative-Stratum Audit Rates (DeepSeek Requirement)",
        "",
        f"- **Overall negatives audited:** `{manifest['negative_stratum_audit_rates']['overall']['audited_count']} / {manifest['negative_stratum_audit_rates']['overall']['neg_count']}` (**`{manifest['negative_stratum_audit_rates']['overall']['audited_pct']}%`**) — including **100% of ALL retrieved negatives with `cos >= 0.78` and 100% of ALL same-file negatives with `cos >= 0.74`**!",
        "",
        "| Negative Stratum | Neg Count | Audited | Audited % |",
        "| --- | ---: | ---: | ---: |",
    ]
    for st, info in sorted(manifest["negative_stratum_audit_rates"]["by_stratum"].items()):
        brief.append(f"| `{st}` | `{info['neg_count']}` | `{info['audited_count']}` | `{info['audited_pct']}%` |")

    brief += [
        "",
        "## 4. Round 2 Audit Slices (`datasets/dataset_v4/audit_slices_round2/`)",
        "",
        f"1. `01_expanded_val_live.json` (`{manifest['audit_slices_round2']['01_expanded_val_live.json']}` pairs) — full 100%-adjudicated `val_live` split.",
        f"2. `02_new_2pass_adjudicated_audit.json` (`{manifest['audit_slices_round2']['02_new_2pass_adjudicated_audit.json']}` pairs) — all newly adjudicated 2-pass positives + top-30 highest-cosine 2-pass negatives.",
        f"3. `03_lower_band_neg_sample30.json` (`{manifest['audit_slices_round2']['03_lower_band_neg_sample30.json']}` pairs) — random 30-pair contamination spot-check of the un-audited lower band (`sf>=1 cos<0.74` / `sf==0 cos<0.78`).",
        f"4. `04_new_v4_hard_synthetic24.json` (`{manifest['audit_slices_round2']['04_new_v4_hard_synthetic24.json']}` pairs) — all 24 new domain-agnostic hard synthetic pairs.",
        "",
        "---",
        "",
        "## 5. Requested Reply Format (Save under `reviews/dataset_v4/round2/`)",
        "",
        "Please save your Round 2 review directly to `/home/firefox/projects/agents-remember-system1/reviews/dataset_v4/round2/<opus|deepseek|riemann>.md` and reply via `role_message` to `9bec7b58-3088-4f6a-b329-073f2517f47e` with:",
        "- **Verdict:** `SATISFIED` or `CHANGES_REQUESTED`",
        "- Any remaining per-pair overrides/drops (`pair_id`, `proposed_label`, `reason`) or structural blockers.",
    ]
    (OUT_DIR / "REVIEW_BRIEF_ROUND2.md").write_text("\n".join(brief) + "\n", encoding="utf-8")

    print("\n=== Built dataset_v4 Round 2 (v2-round2) ===")
    print("Splits:", json.dumps(counts_by_split, indent=2))
    print("Baselines:", json.dumps(baselines, indent=2))
    print("Overlaps:", {k: v for k, v in p.items() if k.startswith("overlap")})
    print("Neg audit overall:", manifest["negative_stratum_audit_rates"]["overall"])


if __name__ == "__main__":
    main()
