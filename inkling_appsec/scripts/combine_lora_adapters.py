#!/usr/bin/env python3
"""Concatenate two same-target PEFT LoRA adapters (A1, B1) + (A2, B2) into an exact rank-(r1+r2) adapter."""

from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/scripts")
import peft_to_gguf_lora as p2g  # noqa: E402


def write_safetensors_f32(path: Path, tensors: dict[str, np.ndarray], metadata: dict[str, str] | None = None) -> None:
    """Write float32 tensors to a valid .safetensors file with zero external dependencies."""
    header: dict[str, object] = {}
    if metadata:
        header["__metadata__"] = metadata
    chunks: list[bytes] = []
    offset = 0
    for name in sorted(tensors):
        arr = np.ascontiguousarray(tensors[name], dtype="<f4")
        raw = arr.tobytes()
        header[name] = {
            "dtype": "F32",
            "shape": list(arr.shape),
            "data_offsets": [offset, offset + len(raw)],
        }
        chunks.append(raw)
        offset += len(raw)

    header_bytes = json.dumps(header, separators=(",", ":")).encode("utf-8")
    pad = (8 - (len(header_bytes) % 8)) % 8
    header_bytes += b" " * pad

    with path.open("wb") as f:
        f.write(struct.pack("<Q", len(header_bytes)))
        f.write(header_bytes)
        for chunk in chunks:
            f.write(chunk)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sft-dir", required=True, type=Path)
    parser.add_argument("--grpo-dir", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()

    cfg1 = json.loads((args.sft_dir / "adapter_config.json").read_text(encoding="utf-8"))
    cfg2 = json.loads((args.grpo_dir / "adapter_config.json").read_text(encoding="utf-8"))
    r1, a1 = int(cfg1["r"]), float(cfg1["lora_alpha"])
    r2, a2 = int(cfg2["r"]), float(cfg2["lora_alpha"])
    assert abs((a1 / r1) - (a2 / r2)) < 1e-9, f"Expected equal lora scaling alpha/r, got ({r1},{a1}) vs ({r2},{a2})"
    scale_orig = a1 / r1
    r_out = r1 + r2
    alpha_out = a1 + a2
    scale_out = alpha_out / r_out
    assert abs(scale_orig - scale_out) < 1e-9

    t1 = p2g.load_safetensors_as_f32(args.sft_dir / "adapter_model.safetensors")
    t2 = p2g.load_safetensors_as_f32(args.grpo_dir / "adapter_model.safetensors")

    # Normalize prefixes in case either PEFT adapter uses base_model.model. or base_model.model.model.
    def strip_prefix(d: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
        out = {}
        for k, v in d.items():
            idx = k.find("layers.")
            assert idx != -1, f"Unexpected key {k}"
            out["base_model.model.model.language_model." + k[idx:]] = v
        return out

    n1 = strip_prefix(t1)
    n2 = strip_prefix(t2)
    assert set(n1.keys()) == set(n2.keys()), "Key set mismatch between SFT and GRPO adapters"

    combined: dict[str, np.ndarray] = {}
    checked_layer0 = False
    for k in sorted(n1):
        if k.endswith(".lora_A.weight"):
            b_k = k.replace(".lora_A.weight", ".lora_B.weight")
            A1, A2 = n1[k], n2[k]
            B1, B2 = n1[b_k], n2[b_k]
            A = np.concatenate([A1, A2], axis=0)
            B = np.concatenate([B1, B2], axis=1)
            combined[k] = A
            combined[b_k] = B
            if not checked_layer0:
                ref_delta = scale_orig * (B1 @ A1 + B2 @ A2)
                comb_delta = scale_out * (B @ A)
                max_diff = float(np.max(np.abs(ref_delta - comb_delta)))
                print(f"Layer-0 exact composition check: max_abs_diff={max_diff:.3e}")
                assert max_diff < 1e-5, f"Composition drift {max_diff}"
                checked_layer0 = True

    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_safetensors_f32(
        args.out_dir / "adapter_model.safetensors",
        combined,
        metadata={"format": "pt"},
    )
    out_cfg = dict(cfg1)
    out_cfg["base_model_name_or_path"] = "thinkingmachines/Inkling-2-Mini"
    out_cfg["r"] = r_out
    out_cfg["lora_alpha"] = int(alpha_out)
    (args.out_dir / "adapter_config.json").write_text(json.dumps(out_cfg, indent=2), encoding="utf-8")
    print(f"Saved combined rank-{r_out} (alpha={int(alpha_out)}) adapter ({len(combined)} tensors) to {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
