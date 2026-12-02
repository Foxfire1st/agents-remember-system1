#!/usr/bin/env python3
"""
Export System-1 models to:
  1. Compact `fp16` safetensors (for HuggingFace Hub GPU users — half the disk size!)
  2. Standalone ONNX `fp32` + Dynamic `INT8` quantized ONNX (for PyTorch-free CPU users!)

Models exported:
  - `AR-Family-Router-v2` (BAAI/bge-reranker-base fine-tuned, XLM-RoBERTa)
  - `AR-Spec-Relation-v3.1` (DeBERTa-v3-large fine-tuned)
  - `BAAI/bge-large-en-v1.5` (Stage-1 bi-encoder, BERT-large — ONNX + INT8 only)

All artifacts saved strictly inside:
  `/home/firefox/projects/agents-remember-system1/models_export/`
"""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
import torch.nn as nn
from onnxruntime.quantization import QuantType, quantize_dynamic
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer

EXP_DIR = Path(__file__).resolve().parents[2]
EXPORT_ROOT = EXP_DIR / "models_export"

FAM_DIR = EXP_DIR / "models" / "ar-family-router-v2"
SPEC_DIR = EXP_DIR / "models" / "ar-spec-relation-v3.1"
EMB_NAME = "BAAI/bge-large-en-v1.5"


def dir_size_mb(p: Path) -> float:
    if p.is_file():
        return p.stat().st_size / (1024 * 1024)
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / (1024 * 1024)


def copy_tokenizer_and_meta(src_dir: Path, dst_dir: Path, tok: AutoTokenizer) -> None:
    dst_dir.mkdir(parents=True, exist_ok=True)
    tok.save_pretrained(dst_dir)
    for fname in ("calibration.json", "config.json"):
        f = src_dir / fname
        if f.exists():
            shutil.copy2(f, dst_dir / fname)


def export_seq_cls(name: str, src_dir: Path, max_len: int = 384) -> dict:
    print(f"\n=== Exporting {name} from {src_dir} ===", flush=True)
    t0 = time.perf_counter()
    tok = AutoTokenizer.from_pretrained(src_dir)
    mod = AutoModelForSequenceClassification.from_pretrained(src_dir, dtype=torch.float32)
    mod.eval()

    # 1. Save fp16 safetensors for HF GPU release
    fp16_dir = EXPORT_ROOT / "fp16" / name
    fp16_dir.mkdir(parents=True, exist_ok=True)
    mod_fp16 = AutoModelForSequenceClassification.from_pretrained(src_dir, dtype=torch.float16)
    mod_fp16.save_pretrained(fp16_dir)
    copy_tokenizer_and_meta(src_dir, fp16_dir, tok)
    del mod_fp16
    fp16_mb = dir_size_mb(fp16_dir)
    print(f"  [fp16] saved -> {fp16_dir} ({fp16_mb:.1f} MB)", flush=True)

    # 2. Export ONNX fp32 (legacy TorchScript exporter for rock-solid DeBERTa/XLMR compatibility + single-file external data check)
    onnx_fp32_dir = EXPORT_ROOT / "onnx_fp32" / name
    onnx_fp32_dir.mkdir(parents=True, exist_ok=True)
    copy_tokenizer_and_meta(src_dir, onnx_fp32_dir, tok)
    fp32_path = onnx_fp32_dir / "model.onnx"

    dummy = tok(
        ["Sample invariant statement A about configuration and file budgets."],
        ["Sample invariant statement B about parallel configuration rules."],
        padding="max_length",
        truncation=True,
        max_length=64,
        return_tensors="pt",
    )
    has_tti = "token_type_ids" in dummy and dummy["token_type_ids"] is not None

    class Wrapper(nn.Module):
        def __init__(self, m: nn.Module, use_tti: bool):
            super().__init__()
            self.m = m
            self.use_tti = use_tti

        def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor, token_type_ids: torch.Tensor | None = None) -> torch.Tensor:
            if self.use_tti and token_type_ids is not None:
                return self.m(input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids).logits
            return self.m(input_ids=input_ids, attention_mask=attention_mask).logits

    wrapper = Wrapper(mod, has_tti)
    wrapper.eval()
    if has_tti:
        args = (dummy["input_ids"], dummy["attention_mask"], dummy["token_type_ids"])
        in_names = ["input_ids", "attention_mask", "token_type_ids"]
        dyn_axes = {
            "input_ids": {0: "batch", 1: "seq"},
            "attention_mask": {0: "batch", 1: "seq"},
            "token_type_ids": {0: "batch", 1: "seq"},
            "logits": {0: "batch"},
        }
    else:
        args = (dummy["input_ids"], dummy["attention_mask"])
        in_names = ["input_ids", "attention_mask"]
        dyn_axes = {
            "input_ids": {0: "batch", 1: "seq"},
            "attention_mask": {0: "batch", 1: "seq"},
            "logits": {0: "batch"},
        }

    with torch.no_grad():
        torch.onnx.export(
            wrapper,
            args,
            str(fp32_path),
            input_names=in_names,
            output_names=["logits"],
            dynamic_axes=dyn_axes,
            opset_version=17,
            do_constant_folding=True,
            dynamo=False,
        )
    onnx_fp32_mb = dir_size_mb(onnx_fp32_dir)
    print(f"  [onnx_fp32] exported -> {fp32_path} ({onnx_fp32_mb:.1f} MB)", flush=True)

    # 3. Dynamic INT8 Quantization (MatMul + Gemm + Gather embedding tables -> QUInt8)
    onnx_int8_dir = EXPORT_ROOT / "onnx_int8" / name
    onnx_int8_dir.mkdir(parents=True, exist_ok=True)
    copy_tokenizer_and_meta(src_dir, onnx_int8_dir, tok)
    int8_path = onnx_int8_dir / "model.onnx"
    quantize_dynamic(
        model_input=str(fp32_path),
        model_output=str(int8_path),
        weight_type=QuantType.QUInt8,
        op_types_to_quantize=["MatMul", "Gemm", "Gather"],
    )
    onnx_int8_mb = dir_size_mb(onnx_int8_dir)
    print(f"  [onnx_int8] quantized -> {int8_path} ({onnx_int8_mb:.1f} MB)", flush=True)

    # Quick parity check on dummy input (respecting pruned inputs like DeBERTa token_type_ids)
    with torch.no_grad():
        pt_logits = wrapper(*args).numpy()
    sess_fp32 = ort.InferenceSession(str(fp32_path), providers=["CPUExecutionProvider"])
    sess_int8 = ort.InferenceSession(str(int8_path), providers=["CPUExecutionProvider"])
    fp32_feed = {i.name: dummy[i.name].numpy() for i in sess_fp32.get_inputs()}
    int8_feed = {i.name: dummy[i.name].numpy() for i in sess_int8.get_inputs()}
    o_fp32 = sess_fp32.run(["logits"], fp32_feed)[0]
    o_int8 = sess_int8.run(["logits"], int8_feed)[0]
    print(
        f"  Parity max|pt - onnx_fp32|={float(np.max(np.abs(pt_logits - o_fp32))):.6f}, "
        f"max|pt - onnx_int8|={float(np.max(np.abs(pt_logits - o_int8))):.4f} "
        f"(elapsed {time.perf_counter()-t0:.1f}s)",
        flush=True,
    )
    return {
        "name": name,
        "src_fp32_mb": round(dir_size_mb(src_dir), 1),
        "fp16_mb": round(fp16_mb, 1),
        "onnx_fp32_mb": round(onnx_fp32_mb, 1),
        "onnx_int8_mb": round(onnx_int8_mb, 1),
        "has_token_type_ids": has_tti,
    }


def export_bge_embedder() -> dict:
    name = "bge-large-en-v1.5"
    print(f"\n=== Exporting {name} (CLS-pooled normalized embeddings) ===", flush=True)
    t0 = time.perf_counter()
    tok = AutoTokenizer.from_pretrained(EMB_NAME)
    mod = AutoModel.from_pretrained(EMB_NAME, dtype=torch.float32)
    mod.eval()

    class BgeWrapper(nn.Module):
        def __init__(self, m: nn.Module):
            super().__init__()
            self.m = m

        def forward(self, input_ids: torch.Tensor, attention_mask: torch.Tensor, token_type_ids: torch.Tensor) -> torch.Tensor:
            out = self.m(input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids)
            cls = out.last_hidden_state[:, 0]
            return torch.nn.functional.normalize(cls, p=2, dim=-1)

    wrapper = BgeWrapper(mod)
    wrapper.eval()
    dummy = tok(["Sample invariant text for embedding."], padding=True, truncation=True, max_length=64, return_tensors="pt")
    args = (dummy["input_ids"], dummy["attention_mask"], dummy["token_type_ids"])
    in_names = ["input_ids", "attention_mask", "token_type_ids"]
    dyn_axes = {
        "input_ids": {0: "batch", 1: "seq"},
        "attention_mask": {0: "batch", 1: "seq"},
        "token_type_ids": {0: "batch", 1: "seq"},
        "embedding": {0: "batch"},
    }

    onnx_fp32_dir = EXPORT_ROOT / "onnx_fp32" / name
    onnx_fp32_dir.mkdir(parents=True, exist_ok=True)
    tok.save_pretrained(onnx_fp32_dir)
    fp32_path = onnx_fp32_dir / "model.onnx"
    with torch.no_grad():
        torch.onnx.export(
            wrapper,
            args,
            str(fp32_path),
            input_names=in_names,
            output_names=["embedding"],
            dynamic_axes=dyn_axes,
            opset_version=17,
            do_constant_folding=True,
            dynamo=False,
        )
    onnx_fp32_mb = dir_size_mb(onnx_fp32_dir)
    print(f"  [onnx_fp32] exported -> {fp32_path} ({onnx_fp32_mb:.1f} MB)", flush=True)

    onnx_int8_dir = EXPORT_ROOT / "onnx_int8" / name
    onnx_int8_dir.mkdir(parents=True, exist_ok=True)
    tok.save_pretrained(onnx_int8_dir)
    int8_path = onnx_int8_dir / "model.onnx"
    quantize_dynamic(
        model_input=str(fp32_path),
        model_output=str(int8_path),
        weight_type=QuantType.QUInt8,
        op_types_to_quantize=["MatMul", "Gemm", "Gather"],
    )
    onnx_int8_mb = dir_size_mb(onnx_int8_dir)
    print(f"  [onnx_int8] quantized -> {int8_path} ({onnx_int8_mb:.1f} MB)", flush=True)

    with torch.no_grad():
        pt_emb = wrapper(*args).numpy()
    sess_int8 = ort.InferenceSession(str(int8_path), providers=["CPUExecutionProvider"])
    o_int8 = sess_int8.run(["embedding"], {i.name: dummy[i.name].numpy() for i in sess_int8.get_inputs()})[0]
    cos = float((pt_emb[0] @ o_int8[0]))
    print(f"  Embedding cosine(pt_fp32, onnx_int8) = {cos:.6f} (elapsed {time.perf_counter()-t0:.1f}s)", flush=True)
    return {
        "name": name,
        "onnx_fp32_mb": round(onnx_fp32_mb, 1),
        "onnx_int8_mb": round(onnx_int8_mb, 1),
        "cos_parity": round(cos, 6),
    }


def main() -> None:
    EXPORT_ROOT.mkdir(parents=True, exist_ok=True)
    summary = {
        "family_router_v2": export_seq_cls("ar-family-router-v2", FAM_DIR),
        "spec_relation_v31": export_seq_cls("ar-spec-relation-v3.1", SPEC_DIR),
        "bge_embedder": export_bge_embedder(),
    }
    (EXPORT_ROOT / "export_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\n=== EXPORT SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
