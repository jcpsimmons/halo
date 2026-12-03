#!/usr/bin/env python3
"""Convert a Hugging Face PEFT LoRA adapter (Inkling-2-Mini BF16/F16/F32) to a GGUF LoRA file."""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, "/home/simsies/llama.cpp/gguf-py")
import gguf  # noqa: E402


PROJ_MAP = {
    "q_proj": "attn_q",
    "k_proj": "attn_k",
    "v_proj": "attn_v",
    "relative_position_bias": "attn_rel",
    "o_proj": "attn_output",
}

KEY_RE = re.compile(
    r"^.*\.layers\.(\d+)\.self_attn\."
    r"(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\.linear\."
    r"lora_(A|B)\.weight$"
)


def load_safetensors_as_f32(path: Path) -> dict[str, np.ndarray]:
    """Load tensors from a safetensors file directly into float32 NumPy arrays (supports BF16/F16/F32)."""
    with path.open("rb") as f:
        header_len = struct.unpack("<Q", f.read(8))[0]
        header = json.loads(f.read(header_len).decode("utf-8"))
        data_start = 8 + header_len
        out: dict[str, np.ndarray] = {}
        for name, meta in header.items():
            if name == "__metadata__":
                continue
            dtype = meta["dtype"]
            shape = tuple(meta["shape"])
            begin, end = meta["data_offsets"]
            f.seek(data_start + begin)
            raw = f.read(end - begin)
            if dtype == "BF16":
                u16 = np.frombuffer(raw, dtype="<u2").reshape(shape)
                arr = (u16.astype(np.uint32) << 16).view(np.float32)
            elif dtype == "F16":
                arr = np.frombuffer(raw, dtype="<f2").reshape(shape).astype(np.float32)
            elif dtype == "F32":
                arr = np.frombuffer(raw, dtype="<f4").reshape(shape).copy()
            else:
                raise ValueError(f"Unsupported safetensors dtype {dtype!r} for {name}")
            out[name] = np.ascontiguousarray(arr, dtype=np.float32)
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter-dir", required=True, type=Path)
    parser.add_argument("--out-gguf", required=True, type=Path)
    parser.add_argument(
        "--base-gguf",
        type=Path,
        default=Path("/home/simsies/models/inkling-2-mini/Inkling-2-Mini-Q8_0.gguf"),
    )
    args = parser.parse_args()

    cfg = json.loads((args.adapter_dir / "adapter_config.json").read_text(encoding="utf-8"))
    lora_alpha = float(cfg["lora_alpha"])
    lora_r = int(cfg["r"])

    reader = gguf.GGUFReader(str(args.base_gguf), "r")
    arch = reader.fields["general.architecture"].contents()
    base_shapes: dict[str, tuple[int, int]] = {}
    for t in reader.tensors:
        if len(t.shape) == 2:
            base_shapes[t.name] = (int(t.shape[0]), int(t.shape[1]))

    tensors = load_safetensors_as_f32(args.adapter_dir / "adapter_model.safetensors")
    if not tensors:
        raise RuntimeError(f"No tensors found in {args.adapter_dir}")

    pairs: dict[str, dict[str, np.ndarray]] = {}
    unmatched: list[str] = []
    for k, arr in sorted(tensors.items()):
        m = KEY_RE.match(k)
        if not m:
            unmatched.append(k)
            continue
        layer_idx, proj, ab = m.groups()
        base_name = f"blk.{layer_idx}.{PROJ_MAP[proj]}.weight"
        pairs.setdefault(base_name, {})[ab.lower()] = arr

    if unmatched:
        raise RuntimeError(f"Unmatched PEFT keys ({len(unmatched)}): {unmatched[:5]}")

    expected_count = 240
    if len(tensors) != expected_count:
        raise RuntimeError(f"Expected {expected_count} tensors, got {len(tensors)}")

    writer = gguf.GGUFWriter(str(args.out_gguf), arch=arch)
    writer.add_type(gguf.GGUFType.ADAPTER)
    writer.add_string(gguf.Keys.Adapter.TYPE, "lora")
    writer.add_float32(gguf.Keys.Adapter.LORA_ALPHA, lora_alpha)

    for base_name, ab in sorted(pairs.items()):
        assert "a" in ab and "b" in ab, f"Incomplete A/B pair for {base_name}"
        assert base_name in base_shapes, f"Base tensor {base_name} not found in {args.base_gguf}"
        ne0, ne1 = base_shapes[base_name]
        lora_a = ab["a"]
        lora_b = ab["b"]
        assert lora_a.shape == (lora_r, ne0), f"{base_name}.lora_a shape {lora_a.shape} != {(lora_r, ne0)}"
        assert lora_b.shape == (ne1, lora_r), f"{base_name}.lora_b shape {lora_b.shape} != {(ne1, lora_r)}"
        assert np.isfinite(lora_a).all() and np.isfinite(lora_b).all(), f"Non-finite values in {base_name}"

        writer.add_tensor(
            f"{base_name}.lora_a",
            lora_a,
            raw_dtype=gguf.GGMLQuantizationType.F32,
        )
        writer.add_tensor(
            f"{base_name}.lora_b",
            lora_b,
            raw_dtype=gguf.GGMLQuantizationType.F32,
        )

    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()

    size_mb = args.out_gguf.stat().st_size / (1024 * 1024)
    print(
        f"Converted {len(tensors)} tensors ({len(pairs)} pairs) | arch={arch} r={lora_r} alpha={lora_alpha} "
        f"-> {args.out_gguf} ({size_mb:.2f} MiB)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
