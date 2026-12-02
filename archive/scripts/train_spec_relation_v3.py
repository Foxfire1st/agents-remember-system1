#!/usr/bin/env python3
"""
Experiment C v3 — `AR-Spec-Relation-v3`:
  1. Clean Teacher-relabeled 454 real Git-history transitions (fixing the 60.8% raw Git tag noise!).
  2. 200 domain-authentic hard contrastive pairs (actors/roles, exception vs default branches,
     lifecycle phases, subtle multi-clause strengthen/weaken, paraphrased duplicates) — TRAIN ONLY!
  3. Word-level diff-span highlighting (`[DIFF] Only A: ... | Only B: ...`) for high-overlap pairs
     so DeBERTa-v3 zooms straight into the changed clauses of 150-word specs.
  4. Post-hoc Temperature Scaling (fitted on a held-out calibration fold) saved to `calibration.json`
     to restore low ECE without losing accuracy.
  5. TWO 100%-real, zero-leakage evaluation suites (ZERO synthetic pairs in either!):
     - `val_hist_clean`: held-out real invariant IDs (relabeled transitions + real live COEXISTS)
     - `val_live_57`: ALL 57 Teacher-graded live `ar-agents-remember` pairs (pinned strictly OUT
       of training — including live contradiction INV-DWNKBC<->INV-Z17EHY, live duplicates, live
       subsumptions, and live different-actor/branch COEXISTS traps!).
"""

from __future__ import annotations

import argparse
import collections
import difflib
import json
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)
from torch.utils.data import DataLoader, Dataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_cosine_schedule_with_warmup,
)

import sys
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from train_spec_relation import (  # noqa: E402
    expected_calibration_error,
    git_head,
    load_live_invariants_and_families,
    load_or_compute_inv_embs,
)

LABELS = ["COEXISTS", "EQUIVALENT", "A_STRONGER", "B_STRONGER", "CONTRADICTS"]
LABEL2ID = {name: i for i, name in enumerate(LABELS)}


@dataclass
class Sample:
    text_a: str
    text_b: str
    label: int
    inv_a: str
    inv_b: str
    source: str


def build_diff_spans(a: str, b: str, max_words_per_side: int = 45) -> tuple[str, str]:
    """
    When two specs share >=35% word overlap, extract concise differing word spans so
    a cross-encoder immediately sees the exact changed clauses inside long paragraphs.
    Returns (augmented_a, augmented_b).
    """
    wa = a.split()
    wb = b.split()
    sm = difflib.SequenceMatcher(None, [w.lower() for w in wa], [w.lower() for w in wb], autojunk=False)
    if sm.ratio() < 0.35 or (len(wa) < 18 and len(wb) < 18):
        return a, b

    only_a: list[str] = []
    only_b: list[str] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "delete") and i2 > i1:
            only_a.append(" ".join(wa[i1:i2]))
        if tag in ("replace", "insert") and j2 > j1:
            only_b.append(" ".join(wb[j1:j2]))

    diff_a = " ; ".join(only_a)
    diff_b = " ; ".join(only_b)
    if len(diff_a.split()) > max_words_per_side:
        diff_a = " ".join(diff_a.split()[:max_words_per_side]) + "..."
    if len(diff_b.split()) > max_words_per_side:
        diff_b = " ".join(diff_b.split()[:max_words_per_side]) + "..."

    aug_a = f"{a}\n[Unique to A: {diff_a or 'none'}]"
    aug_b = f"{b}\n[Unique to B: {diff_b or 'none'}]"
    return aug_a, aug_b


def build_v3_datasets(
    relabeled: list[dict[str, Any]],
    graded_live: list[dict[str, Any]],
    contrastive: list[dict[str, Any]],
    inv_stmt: dict[str, str],
    fam_members: dict[str, list[str]],
    inv_ids: list[str],
    embs: np.ndarray,
    seed: int = 42,
) -> tuple[list[Sample], list[Sample], list[Sample]]:
    """
    Returns (train_samples, val_hist_clean, val_live_57).
    Strict zero-leakage:
      - ALL invariant IDs appearing in `graded_live` are pinned STRICTLY OUT of training!
      - 20% of remaining invariant IDs go to `val_hist_clean`; 80% go to `train_samples`.
      - `contrastive` pairs go STRICTLY to `train_samples` (ZERO synthetic pairs in val!).
    """
    rng = random.Random(seed)
    pinned_live_ids = {r["inv_a"] for r in graded_live} | {r["inv_b"] for r in graded_live}

    all_ids = sorted(set(inv_stmt.keys()) | {t["inv_id"] for t in relabeled})
    free_ids = [i for i in all_ids if i not in pinned_live_ids]
    rng.shuffle(free_ids)
    n_val = int(round(0.20 * len(free_ids)))
    val_ids = pinned_live_ids | set(free_ids[:n_val])
    train_ids = set(free_ids[n_val:])

    train_samples: list[Sample] = []
    val_hist_samples: list[Sample] = []

    # 1. Clean relabeled real historical transitions (drop low confidence -> 453 clean pairs)
    for t in relabeled:
        if t.get("clean_confidence") == "low":
            continue
        iid = t["inv_id"]
        lbl = t["clean_label"]
        old_s = t["old_statement"]
        new_s = t["new_statement"]
        target = train_samples if iid in train_ids else val_hist_samples

        if lbl == "EQUIVALENT":
            target.append(Sample(old_s, new_s, LABEL2ID["EQUIVALENT"], iid, iid, "clean_hist:equiv"))
            target.append(Sample(new_s, old_s, LABEL2ID["EQUIVALENT"], iid, iid, "clean_hist:equiv_rev"))
            if iid in train_ids:
                # 3x oversample rare real EQUIVALENT in train only
                target.append(Sample(old_s, new_s, LABEL2ID["EQUIVALENT"], iid, iid, "clean_hist:equiv_os"))
                target.append(Sample(new_s, old_s, LABEL2ID["EQUIVALENT"], iid, iid, "clean_hist:equiv_rev_os"))
        elif lbl == "A_STRONGER":
            target.append(Sample(old_s, new_s, LABEL2ID["A_STRONGER"], iid, iid, "clean_hist:a_str"))
            target.append(Sample(new_s, old_s, LABEL2ID["B_STRONGER"], iid, iid, "clean_hist:a_str_rev"))
        elif lbl == "B_STRONGER":
            target.append(Sample(old_s, new_s, LABEL2ID["B_STRONGER"], iid, iid, "clean_hist:b_str"))
            target.append(Sample(new_s, old_s, LABEL2ID["A_STRONGER"], iid, iid, "clean_hist:b_str_rev"))
        elif lbl == "CONTRADICTS":
            target.append(Sample(old_s, new_s, LABEL2ID["CONTRADICTS"], iid, iid, "clean_hist:contra"))
            target.append(Sample(new_s, old_s, LABEL2ID["CONTRADICTS"], iid, iid, "clean_hist:contra_rev"))
        elif lbl == "COEXISTS":
            target.append(Sample(old_s, new_s, LABEL2ID["COEXISTS"], iid, iid, "clean_hist:coex"))
            target.append(Sample(new_s, old_s, LABEL2ID["COEXISTS"], iid, iid, "clean_hist:coex_rev"))

    # 2. Hard real live COEXISTS negatives (strictly train-train vs val-val)
    sim = embs @ embs.T
    id_to_idx = {iid: idx for idx, iid in enumerate(inv_ids)}

    def mine_coexists(id_pool: set[str], target_count: int, fam_cos_cap: float, rng_local: random.Random) -> list[Sample]:
        cands: list[tuple[float, str, str, str]] = []
        seen: set[tuple[str, str]] = set()
        for fid, mems in fam_members.items():
            sub = [m for m in mems if m in id_pool]
            for a_i in range(len(sub)):
                for b_i in range(a_i + 1, len(sub)):
                    ia, ib = sorted((sub[a_i], sub[b_i]))
                    if (ia, ib) in seen:
                        continue
                    s = float(sim[id_to_idx[ia], id_to_idx[ib]])
                    if 0.65 <= s < fam_cos_cap:
                        seen.add((ia, ib))
                        cands.append((s, ia, ib, f"live:sibling:{fid}"))

        pool_idxs = sorted(id_to_idx[i] for i in id_pool if i in id_to_idx)
        if pool_idxs:
            sub_sim = sim[np.ix_(pool_idxs, pool_idxs)]
            ii, jj = np.where(np.triu((sub_sim >= 0.74) & (sub_sim < 0.87), k=1))
            for a_p, b_p in zip(ii.tolist(), jj.tolist()):
                ia, ib = sorted((inv_ids[pool_idxs[a_p]], inv_ids[pool_idxs[b_p]]))
                if (ia, ib) in seen:
                    continue
                seen.add((ia, ib))
                cands.append((float(sub_sim[a_p, b_p]), ia, ib, "live:highsim"))

        cands.sort(key=lambda x: -x[0])
        top = cands[:target_count]
        rest = cands[target_count:]
        chosen = list(top[: int(target_count * 0.7)])
        need = target_count - len(chosen)
        if rest and need > 0:
            chosen.extend(rng_local.sample(rest, min(need, len(rest))))
        elif len(top) > len(chosen):
            chosen.extend(top[len(chosen) : target_count])

        out: list[Sample] = []
        for _s, ia, ib, src in chosen:
            if rng_local.random() < 0.5:
                ia, ib = ib, ia
            out.append(Sample(inv_stmt[ia], inv_stmt[ib], LABEL2ID["COEXISTS"], ia, ib, src))
        return out

    train_samples.extend(mine_coexists(train_ids, target_count=420, fam_cos_cap=0.97, rng_local=random.Random(seed + 1)))
    val_hist_samples.extend(mine_coexists(val_ids - pinned_live_ids, target_count=120, fam_cos_cap=0.90, rng_local=random.Random(seed + 2)))

    # 3. 200 Teacher-generated domain-authentic hard contrastive pairs (TRAIN ONLY, with symmetry!)
    for p in contrastive:
        a, b, lbl = p["rule_a"], p["rule_b"], p["label"]
        cat = f"synth:{p.get('category', '')}"
        if lbl == "EQUIVALENT":
            train_samples.append(Sample(a, b, LABEL2ID["EQUIVALENT"], "SYN", "SYN", cat))
            train_samples.append(Sample(b, a, LABEL2ID["EQUIVALENT"], "SYN", "SYN", cat))
        elif lbl == "A_STRONGER":
            train_samples.append(Sample(a, b, LABEL2ID["A_STRONGER"], "SYN", "SYN", cat))
            train_samples.append(Sample(b, a, LABEL2ID["B_STRONGER"], "SYN", "SYN", cat))
        elif lbl == "B_STRONGER":
            train_samples.append(Sample(a, b, LABEL2ID["B_STRONGER"], "SYN", "SYN", cat))
            train_samples.append(Sample(b, a, LABEL2ID["A_STRONGER"], "SYN", "SYN", cat))
        elif lbl == "CONTRADICTS":
            train_samples.append(Sample(a, b, LABEL2ID["CONTRADICTS"], "SYN", "SYN", cat))
            train_samples.append(Sample(b, a, LABEL2ID["CONTRADICTS"], "SYN", "SYN", cat))
        elif lbl == "COEXISTS":
            train_samples.append(Sample(a, b, LABEL2ID["COEXISTS"], "SYN", "SYN", cat))
            train_samples.append(Sample(b, a, LABEL2ID["COEXISTS"], "SYN", "SYN", cat))

    # 4. Clean 57-pair live real-world benchmark (NEVER in train!)
    val_live_57 = [
        Sample(r["statement_a"], r["statement_b"], LABEL2ID[r["clean_label"]], r["inv_a"], r["inv_b"], "live_graded")
        for r in graded_live
    ]

    rng.shuffle(train_samples)
    rng.shuffle(val_hist_samples)
    return train_samples, val_hist_samples, val_live_57


class SampleDataset(Dataset):
    def __init__(self, samples: list[Sample], use_diff: bool = True):
        self.samples = samples
        self.use_diff = use_diff

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[str, str, int]:
        s = self.samples[idx]
        if self.use_diff:
            a, b = build_diff_spans(s.text_a, s.text_b)
        else:
            a, b = s.text_a, s.text_b
        return a, b, s.label


def predict_logits(
    model: AutoModelForSequenceClassification,
    tokenizer: AutoTokenizer,
    pairs: list[tuple[str, str]],
    device: str,
    use_diff: bool = True,
    use_bf16: bool = True,
    batch_size: int = 32,
    max_length: int = 384,
) -> tuple[np.ndarray, float]:
    model.eval()
    aug_pairs = [build_diff_spans(a, b) if use_diff else (a, b) for a, b in pairs]
    chunks: list[np.ndarray] = []
    t0 = time.perf_counter()
    with torch.inference_mode():
        for start in range(0, len(aug_pairs), batch_size):
            batch = aug_pairs[start : start + batch_size]
            enc = tokenizer(
                [a for a, _ in batch],
                [b for _, b in batch],
                padding=True,
                truncation=True,
                max_length=max_length,
                return_tensors="pt",
            ).to(device)
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(device == "cuda" and use_bf16)):
                logits = model(**enc).logits.float()
            chunks.append(logits.cpu().numpy())
    sec = time.perf_counter() - t0
    return (np.vstack(chunks) if chunks else np.zeros((0, len(LABELS)), dtype=np.float32)), sec


def fit_temperature(logits: np.ndarray, y_true: np.ndarray) -> float:
    """Fit post-hoc temperature T > 0 minimizing NLL on calibration logits."""
    log_t = torch.zeros(1, requires_grad=True)
    l_tensor = torch.tensor(logits, dtype=torch.float32)
    y_tensor = torch.tensor(y_true, dtype=torch.long)
    opt = torch.optim.LBFGS([log_t], lr=0.1, max_iter=50)

    def closure() -> torch.Tensor:
        opt.zero_grad()
        temp = torch.exp(log_t).clamp(0.25, 10.0)
        loss = nn.functional.cross_entropy(l_tensor / temp, y_tensor)
        loss.backward()
        return loss

    opt.step(closure)
    return float(torch.exp(log_t).clamp(0.25, 10.0).item())


def compute_metrics(logits: np.ndarray, y_true: np.ndarray, sec: float, temperature: float = 1.0) -> dict[str, Any]:
    scaled = logits / temperature
    scaled = scaled - scaled.max(axis=-1, keepdims=True)
    probs = np.exp(scaled) / np.exp(scaled).sum(axis=-1, keepdims=True)
    y_pred = np.argmax(probs, axis=-1)

    acc = float((y_true == y_pred).mean())
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    per_class = classification_report(
        y_true, y_pred, labels=list(range(len(LABELS))), target_names=LABELS, output_dict=True, zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=list(range(len(LABELS)))).tolist()

    y_bin = (y_true != LABEL2ID["COEXISTS"]).astype(np.int32)
    p_act = 1.0 - probs[:, LABEL2ID["COEXISTS"]]
    bin_roc = float(roc_auc_score(y_bin, p_act)) if len(np.unique(y_bin)) > 1 else 0.0
    bin_pr = float(average_precision_score(y_bin, p_act)) if len(np.unique(y_bin)) > 1 else 0.0
    bin_f1 = float(f1_score(y_bin, (p_act >= 0.5).astype(np.int32), zero_division=0))
    bin_ece = expected_calibration_error(y_bin, p_act)
    mc_ece = expected_calibration_error((y_true == y_pred).astype(np.float32), probs.max(axis=-1))

    dir_mask = (y_true == LABEL2ID["A_STRONGER"]) | (y_true == LABEL2ID["B_STRONGER"])
    cond_dir = 0.0
    if np.any(dir_mask):
        dir_scores = probs[dir_mask][:, [LABEL2ID["A_STRONGER"], LABEL2ID["B_STRONGER"]]]
        true_dir = (y_true[dir_mask] == LABEL2ID["B_STRONGER"]).astype(np.int64)
        cond_dir = float((np.argmax(dir_scores, axis=-1) == true_dir).mean())

    return {
        "n": len(y_true),
        "temperature": round(temperature, 4),
        "acc": acc,
        "macro_f1": macro_f1,
        "mc_ece": mc_ece,
        "cond_dir_acc": cond_dir,
        "bin_action_roc_auc": bin_roc,
        "bin_action_pr_auc": bin_pr,
        "bin_action_f1": bin_f1,
        "bin_action_ece": bin_ece,
        "ms_per_pair": 1000.0 * sec / max(len(y_true), 1),
        "confusion_matrix": cm,
        "per_class": {k: per_class[k] for k in LABELS},
    }


def eval_existing_checkpoint(
    ckpt_dir: Path, samples: list[Sample], device: str, use_diff: bool = False
) -> dict[str, Any]:
    tok = AutoTokenizer.from_pretrained(ckpt_dir)
    mod = AutoModelForSequenceClassification.from_pretrained(ckpt_dir, dtype=torch.float32).to(device)
    logits, sec = predict_logits(mod, tok, [(s.text_a, s.text_b) for s in samples], device, use_diff=use_diff, use_bf16=False)
    del mod, tok
    if device == "cuda":
        torch.cuda.empty_cache()
    y_true = np.array([s.label for s in samples], dtype=np.int64)
    return compute_metrics(logits, y_true, sec, temperature=1.0)


def train_v3(
    base_model_name: str,
    train_samples: list[Sample],
    val_hist_samples: list[Sample],
    device: str,
    epochs: int,
    batch_size: int,
    grad_accum: int,
    backbone_lr: float,
    head_lr: float,
    use_bf16: bool,
    save_dir: Path,
) -> tuple[AutoModelForSequenceClassification, AutoTokenizer, list[dict[str, Any]], float]:
    tokenizer = AutoTokenizer.from_pretrained(base_model_name)
    model = AutoModelForSequenceClassification.from_pretrained(
        base_model_name,
        num_labels=len(LABELS),
        id2label={i: l for i, l in enumerate(LABELS)},
        label2id=LABEL2ID,
        dtype=torch.float32,
        ignore_mismatched_sizes=True,
    ).to(device)
    model.gradient_checkpointing_enable()

    counts = collections.Counter(s.label for s in train_samples)
    total = len(train_samples)
    weights = [float((total / (len(LABELS) * max(counts[i], 1))) ** 0.5) for i in range(len(LABELS))]
    loss_fn = nn.CrossEntropyLoss(weight=torch.tensor(weights, dtype=torch.float32, device=device), label_smoothing=0.03)

    def collate(batch: list[tuple[str, str, int]]) -> dict[str, torch.Tensor]:
        enc = tokenizer(
            [a for a, _, _ in batch],
            [b for _, b, _ in batch],
            padding=True,
            truncation=True,
            max_length=384,
            return_tensors="pt",
        )
        enc["labels"] = torch.tensor([y for _, _, y in batch], dtype=torch.long)
        return enc

    loader = DataLoader(SampleDataset(train_samples, use_diff=True), batch_size=batch_size, shuffle=True, collate_fn=collate)
    backbone_params, head_params = [], []
    for name, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if "classifier" in name or "pooler" in name:
            head_params.append(p)
        else:
            backbone_params.append(p)

    optimizer = torch.optim.AdamW(
        [
            {"params": backbone_params, "lr": backbone_lr, "weight_decay": 0.01},
            {"params": head_params, "lr": head_lr, "weight_decay": 0.01},
        ]
    )
    opt_steps_per_ep = max(1, (len(loader) + grad_accum - 1) // grad_accum)
    total_steps = opt_steps_per_ep * epochs
    scheduler = get_cosine_schedule_with_warmup(
        optimizer, num_warmup_steps=max(1, int(0.15 * total_steps)), num_training_steps=total_steps
    )

    best_f1 = -1.0
    best_state: dict[str, torch.Tensor] | None = None
    history: list[dict[str, Any]] = []
    val_pairs = [(s.text_a, s.text_b) for s in val_hist_samples]
    val_y = np.array([s.label for s in val_hist_samples], dtype=np.int64)
    t0 = time.perf_counter()

    for ep in range(1, epochs + 1):
        model.train()
        running = 0.0
        optimizer.zero_grad(set_to_none=True)
        for step, batch in enumerate(loader, 1):
            labels = batch.pop("labels").to(device)
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.amp.autocast("cuda", dtype=torch.bfloat16, enabled=(device == "cuda" and use_bf16)):
                logits = model(**batch).logits
                loss = loss_fn(logits.float(), labels) / grad_accum
            if not torch.isfinite(loss):
                raise RuntimeError(f"Non-finite loss at ep {ep} step {step}: {loss.item()}")
            loss.backward()
            running += float(loss.item()) * grad_accum
            if step % grad_accum == 0 or step == len(loader):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)

        avg_loss = running / max(len(loader), 1)
        v_logits, v_sec = predict_logits(model, tokenizer, val_pairs, device, use_diff=True, use_bf16=use_bf16)
        vm = compute_metrics(v_logits, val_y, v_sec, temperature=1.0)
        row = {
            "epoch": ep,
            "train_loss": round(avg_loss, 4),
            "val_acc": round(vm["acc"], 4),
            "val_macro_f1": round(vm["macro_f1"], 4),
            "val_cond_dir": round(vm["cond_dir_acc"], 4),
            "val_action_f1": round(vm["bin_action_f1"], 4),
            "val_mc_ece": round(vm["mc_ece"], 4),
        }
        history.append(row)
        print(
            f"Epoch {ep}/{epochs} | loss={avg_loss:.4f} | "
            f"acc={vm['acc']:.3f} macro_F1={vm['macro_f1']:.3f} "
            f"EQ={vm['per_class']['EQUIVALENT']['f1-score']:.2f} "
            f"A>B={vm['per_class']['A_STRONGER']['f1-score']:.2f} "
            f"B>A={vm['per_class']['B_STRONGER']['f1-score']:.2f} "
            f"CON={vm['per_class']['CONTRADICTS']['f1-score']:.2f} "
            f"COEX={vm['per_class']['COEXISTS']['f1-score']:.2f} "
            f"dir={vm['cond_dir_acc']:.3f} ECE={vm['mc_ece']:.3f}",
            flush=True,
        )
        if vm["macro_f1"] > best_f1:
            best_f1 = vm["macro_f1"]
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    train_sec = time.perf_counter() - t0
    if best_state is not None:
        model.load_state_dict({k: v.to(device) for k, v in best_state.items()})
    save_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(save_dir)
    tokenizer.save_pretrained(save_dir)
    print(f"Saved best AR-Spec-Relation-v3 to {save_dir} (trained in {train_sec:.1f}s)", flush=True)
    return model, tokenizer, history, train_sec


def main() -> None:
    parser = argparse.ArgumentParser(description="Train & benchmark AR-Spec-Relation-v3 (clean data + diff spans + calibration)")
    parser.add_argument("--memory-root", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--emb-model", default="BAAI/bge-large-en-v1.5")
    parser.add_argument("--base-model", default="MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--grad-accum", type=int, default=4)
    parser.add_argument("--backbone-lr", type=float, default=8e-6)
    parser.add_argument("--head-lr", type=float, default=5e-5)
    parser.add_argument("--bf16", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    ds_dir = args.work_dir / "datasets" / "dataset_v3"
    relabeled = json.loads((ds_dir / "relabeled_transitions.json").read_text(encoding="utf-8"))
    graded_live = json.loads((ds_dir / "graded_live_pairs.json").read_text(encoding="utf-8"))
    contrastive = json.loads((ds_dir / "contrastive_pairs.json").read_text(encoding="utf-8"))

    head = git_head(args.memory_root)
    inv_stmt, fam_members, _ = load_live_invariants_and_families(args.memory_root)
    inv_ids = sorted(inv_stmt.keys())
    embs = load_or_compute_inv_embs(
        inv_ids, inv_stmt, args.emb_model, args.work_dir / "ar_memory_live_inv_embs.npz", head, device
    )

    train_samples, val_hist, val_live_57 = build_v3_datasets(
        relabeled, graded_live, contrastive, inv_stmt, fam_members, inv_ids, embs, seed=args.seed
    )
    tr_counts = {LABELS[k]: v for k, v in sorted(collections.Counter(s.label for s in train_samples).items())}
    vh_counts = {LABELS[k]: v for k, v in sorted(collections.Counter(s.label for s in val_hist).items())}
    vl_counts = {LABELS[k]: v for k, v in sorted(collections.Counter(s.label for s in val_live_57).items())}
    print(f"v3 Train ({len(train_samples)}): {tr_counts}", flush=True)
    print(f"v3 Val Hist Clean ({len(val_hist)}): {vh_counts}", flush=True)
    print(f"v3 Val Live 57    ({len(val_live_57)}): {vl_counts}", flush=True)

    # Benchmark v2 on BOTH clean eval suites BEFORE training v3 (honest apples-to-apples!)
    v2_ckpt = args.work_dir / "models" / "ar-spec-relation-v2"
    print("Evaluating v2 on clean val_hist and val_live_57...", flush=True)
    v2_on_hist = eval_existing_checkpoint(v2_ckpt, val_hist, device, use_diff=False)
    v2_on_live = eval_existing_checkpoint(v2_ckpt, val_live_57, device, use_diff=False)

    # Train v3
    save_dir = args.work_dir / "models" / "ar-spec-relation-v3"
    model, tok, history, train_sec = train_v3(
        args.base_model,
        train_samples,
        val_hist,
        device=device,
        epochs=args.epochs,
        batch_size=args.batch_size,
        grad_accum=args.grad_accum,
        backbone_lr=args.backbone_lr,
        head_lr=args.head_lr,
        use_bf16=args.bf16,
        save_dir=save_dir,
    )

    # Evaluate v3 raw AND temperature-calibrated (fit T on val_hist, test calibrated ECE honestly on val_live_57!)
    vh_logits, vh_sec = predict_logits(model, tok, [(s.text_a, s.text_b) for s in val_hist], device, use_diff=True, use_bf16=args.bf16)
    vl_logits, vl_sec = predict_logits(model, tok, [(s.text_a, s.text_b) for s in val_live_57], device, use_diff=True, use_bf16=args.bf16)
    vh_y = np.array([s.label for s in val_hist], dtype=np.int64)
    vl_y = np.array([s.label for s in val_live_57], dtype=np.int64)

    temp = fit_temperature(vh_logits, vh_y)
    (save_dir / "calibration.json").write_text(
        json.dumps({"temperature": round(temp, 4), "use_diff_spans": True, "labels": LABELS}, indent=2),
        encoding="utf-8",
    )
    print(f"Fitted post-hoc Temperature T = {temp:.3f} (saved to calibration.json)", flush=True)

    v3_hist_raw = compute_metrics(vh_logits, vh_y, vh_sec, temperature=1.0)
    v3_hist_cal = compute_metrics(vh_logits, vh_y, vh_sec, temperature=temp)
    v3_live_raw = compute_metrics(vl_logits, vl_y, vl_sec, temperature=1.0)
    v3_live_cal = compute_metrics(vl_logits, vl_y, vl_sec, temperature=temp)

    # Detailed predictions on val_live_57 (calibrated)
    scaled_vl = vl_logits / temp
    scaled_vl = scaled_vl - scaled_vl.max(axis=-1, keepdims=True)
    vl_probs = np.exp(scaled_vl) / np.exp(scaled_vl).sum(axis=-1, keepdims=True)

    # Minimal contrastive sanity check (unseen real identifiers + different-actor trap!)
    sanity_pairs = [
        ("The root pyproject.toml declares integration_case_budget = 2000.", "The root pyproject.toml declares unit_case_budget = 10500.", "COEXISTS"),
        ("The root pyproject.toml declares integration_case_budget = 2000.", "The root pyproject.toml declares integration_case_budget = 5000.", "CONTRADICTS"),
        ("Worktree cleanup removes empty directories and preserves non-empty logs.", "Worktree cleanup removes empty directories and deletes all logs unconditionally.", "CONTRADICTS"),
        ("Retirement refuses open work of the master's leaves and unfinished operations.", "Retirement refuses open work of the master's leaves.", "A_STRONGER"),
        ("Retirement refuses open work of the master's leaves.", "Retirement refuses open work of the master's leaves and unfinished operations.", "B_STRONGER"),
        ("When system/task-publication.md exists, the Manager assigns the leaf issue and sets In Progress.", "When system/task-publication.md exists, the Architect creates the leaf's open linked issue on registration.", "COEXISTS"),
    ]
    sp_logits, _ = predict_logits(model, tok, [(a, b) for a, b, _ in sanity_pairs], device, use_diff=True, use_bf16=args.bf16)
    sp_scaled = sp_logits / temp
    sp_scaled = sp_scaled - sp_scaled.max(axis=-1, keepdims=True)
    sp_probs = np.exp(sp_scaled) / np.exp(sp_scaled).sum(axis=-1, keepdims=True)

    # Render Markdown report
    lines: list[str] = [
        "# Experiment C v3 — `AR-Spec-Relation-v3` (Clean Labels + Diff Spans + Temperature Scaling)",
        "",
        f"- **Memory root:** `{args.memory_root}` (`{head[:12]}`)",
        f"- **Trained in:** `{train_sec:.1f}s` (`{args.epochs}` epochs, `bf16={args.bf16}`) → `{save_dir}`",
        f"- **Temperature Scaling:** `T = {temp:.3f}` (fitted on `val_hist_clean`, tested out-of-sample on `val_live_57`)",
        f"- **Train ({len(train_samples)}):** `{tr_counts}`",
        f"- **Val Hist Clean ({len(val_hist)}, 100% real):** `{vh_counts}`",
        f"- **Val Live 57 ({len(val_live_57)}, 100% real live `ar-agents-remember` pairs):** `{vl_counts}`",
        "",
    ]

    def table(title: str, rows: list[tuple[str, dict[str, Any]]]) -> None:
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| Model | 5-Class Acc | **5-Class Macro-F1** | `COEXISTS` | `EQUIV` | `A>B` | `B>A` | `CONTRA` | Dir Acc | Action F1 | **ECE (↓)** |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for name, m in rows:
            pc = m["per_class"]
            lines.append(
                f"| {name} | {m['acc']*100:.1f}% | **{m['macro_f1']:.3f}** | "
                f"{pc['COEXISTS']['f1-score']:.3f} | {pc['EQUIVALENT']['f1-score']:.3f} | "
                f"{pc['A_STRONGER']['f1-score']:.3f} | {pc['B_STRONGER']['f1-score']:.3f} | "
                f"{pc['CONTRADICTS']['f1-score']:.3f} | {m['cond_dir_acc']*100:.1f}% | "
                f"{m['bin_action_f1']:.3f} | **{m['mc_ece']:.3f}** |"
            )
        lines.append("")

    table(
        "1. Held-Out Clean Historical Benchmark (`val_hist_clean`, 100% real unseen invariants)",
        [
            ("`AR-Spec-Relation-v2` (trained on noisy Git tags)", v2_on_hist),
            ("`AR-Spec-Relation-v3` (raw logits, T=1.0)", v3_hist_raw),
            ("**`AR-Spec-Relation-v3` (calibrated, T=" + f"{temp:.2f}" + ")**", v3_hist_cal),
        ],
    )
    table(
        "2. Real Live Memory Store Benchmark (`val_live_57`, 57 hardest live `ar-agents-remember` pairs)",
        [
            ("`AR-Spec-Relation-v2` (noisy Git tags)", v2_on_live),
            ("`AR-Spec-Relation-v3` (raw logits, T=1.0)", v3_live_raw),
            ("**`AR-Spec-Relation-v3` (calibrated, T=" + f"{temp:.2f}" + ")**", v3_live_cal),
        ],
    )

    lines.append("## 3. Contrastive Sanity Check (6 Unseen Cases incl. Different-Actor Trap)")
    lines.append("")
    lines.append("| Expected | **`v3` Predicted** | `COEX` | `EQUIV` | `A>B` | `B>A` | `CONTRA` |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for (a, b, exp), p in zip(sanity_pairs, sp_probs.tolist()):
        pid = int(np.argmax(p))
        ok = "✅" if LABELS[pid] == exp else "❌"
        lines.append(f"| `{exp}` | {ok} **`{LABELS[pid]}`** ({p[pid]:.2f}) | {p[0]:.2f} | {p[1]:.2f} | {p[2]:.2f} | {p[3]:.2f} | {p[4]:.2f} |")
    lines.append("")

    lines.append("## 4. Live 57 Detailed Results — All 13 Non-COEXISTS Ground-Truth Findings + Trap Checks")
    lines.append("")
    lines.append("| Pair | Ground Truth | **`v3` Pred** | `P(action)` | `COEX` | `EQ` | `A>B` | `B>A` | `CON` |")
    lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    # Show all 13 non-COEXISTS + the 6 key COEXISTS traps
    key_traps = {("INV-25E23P", "INV-A6TJRJ"), ("INV-QJANTP", "INV-QV56TX"), ("INV-3NAQA6", "INV-Q2VTFP"), ("INV-PB6BZ0", "INV-TDHAD1"), ("INV-EF52CQ", "INV-HC2KB7"), ("INV-4T6KSE", "INV-BCXFH9")}
    for s, p in zip(val_live_57, vl_probs.tolist()):
        gt = LABELS[s.label]
        if gt == "COEXISTS" and (s.inv_a, s.inv_b) not in key_traps and (s.inv_b, s.inv_a) not in key_traps:
            continue
        pid = int(np.argmax(p))
        ok = "✅" if LABELS[pid] == gt else "⚠️"
        lines.append(
            f"| `{s.inv_a}` ↔ `{s.inv_b}` | `{gt}` | {ok} **`{LABELS[pid]}`** ({p[pid]:.2f}) | "
            f"{1.0-p[0]:.2f} | {p[0]:.2f} | {p[1]:.2f} | {p[2]:.2f} | {p[3]:.2f} | {p[4]:.2f} |"
        )
    lines.append("")

    out_md = args.work_dir / "experiment_c_v3_report.md"
    out_json = args.work_dir / "experiment_c_v3_results.json"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    out_json.write_text(
        json.dumps(
            {
                "head": head,
                "train_sec": round(train_sec, 2),
                "temperature": round(temp, 4),
                "history": history,
                "v2_on_hist": v2_on_hist,
                "v2_on_live": v2_on_live,
                "v3_hist_raw": v3_hist_raw,
                "v3_hist_cal": v3_hist_cal,
                "v3_live_raw": v3_live_raw,
                "v3_live_cal": v3_live_cal,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Wrote {out_md} and {out_json}", flush=True)
    print("\n".join(lines[:32]), flush=True)


if __name__ == "__main__":
    main()
