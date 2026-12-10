#!/usr/bin/env python3
"""Modal 1x B200 training & evaluation app for Inkling-2-Mini (Halo SFT + Offline GRPO)."""

from __future__ import annotations

from pathlib import Path

import modal


app = modal.App("halo-inkling-appsec-v4")

image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:blackwell-1.3.0")
    .entrypoint([])
    .run_commands(
        "pip install --upgrade 'typing_extensions>=4.14' 'aiohttp>=3.12' 'whitehalo==1.3.0'"
    )
    .env(
        {
            "PYTHONPATH": "/workspace",
            "CUDA_DEVICE_MAX_CONNECTIONS": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
            "HF_HOME": "/mnt/halo/hf",
            "HF_DATASETS_CACHE": "/mnt/halo/hf/datasets",
            "TMPDIR": "/mnt/halo/tmp",
            "HALO_DATA_ROOT": "/mnt/halo",
            "HALO_IN_CONTAINER": "1",
        }
    )
)

volume = modal.Volume.from_name("halo-runs", create_if_missing=True, version=2)



@app.function(image=image, gpu="B200", volumes={"/mnt/halo": volume}, secrets=[modal.Secret.from_name("huggingface-secret")], timeout=90 * 60)
def train_sft_v4(dataset_file: str, run_name: str, lora_r: int = 32, epochs: float = 3.0, lr: float = 1.0e-4) -> str:
    """Attention LoRA SFT on verified self-distillation rows (same completion-span fix as v3)."""
    import os
    import tempfile

    volume.reload()
    for subdir in ("hf", "hf/datasets", "tmp", "checkpoints", "data", "eval"):
        (Path("/mnt/halo") / subdir).mkdir(parents=True, exist_ok=True)
    for k in ("TMPDIR", "TMP", "TEMP"):
        os.environ[k] = "/mnt/halo/tmp"
    tempfile.tempdir = "/mnt/halo/tmp"

    import whitehalo as wh

    cs_path = Path("/workspace/halo/data/completion_spans.py")
    cs_src = cs_path.read_text(encoding="utf-8")
    old_block = """        marker_ends = filter_eos_after_responses(marker_starts, eos_positions, uppers)
        # Shift after pairing so the bounds stay anchored on marker positions.
        offset = 0 if include_marker else len(response_token_ids)
        response_starts, eos_ends = [], []
        for marker, end, upper in zip(marker_starts, marker_ends, uppers, strict=True):"""
    new_block = """        marker_ends = filter_eos_after_responses(marker_starts, eos_positions, uppers)
        # Coalesce adjacent same-turn model blocks (e.g. <|message_model|>thinking then <|message_model|>text).
        paired = [[m, e, u] for m, e, u in zip(marker_starts, marker_ends, uppers, strict=True)]
        for k in range(len(paired) - 2, -1, -1):
            if (
                paired[k][1] == -1
                and paired[k][2] == paired[k + 1][0]
                and paired[k + 1][1] != -1
                and not any(t in (200000, 200002) for t in sequence[paired[k][0] : paired[k + 1][0]])
            ):
                paired[k][1] = paired[k + 1][1]
                paired[k][2] = paired[k + 1][2]
                del paired[k + 1]
        # Shift after pairing so the bounds stay anchored on marker positions.
        offset = 0 if include_marker else len(response_token_ids)
        response_starts, eos_ends = [], []
        for marker, end, upper in paired:"""
    if new_block not in cs_src:
        count = cs_src.count(old_block)
        if count != 1:
            raise RuntimeError(f"Expected 1 OLD_BLOCK in {cs_path}, found {count}")
        cs_path.write_text(cs_src.replace(old_block, new_block, 1), encoding="utf-8")
        print("Patched /workspace/halo/data/completion_spans.py cleanly.", flush=True)

    os.chdir("/workspace")
    import sys

    if "/workspace" not in sys.path:
        sys.path.insert(0, "/workspace")
    from halo.data.completion_spans import SpanBounds, resolve_completion_spans

    test_seq = [200000, 10, 200010, 200001, 200008, 11, 200010, 200001, 200004, 12, 200010, 200006]
    s, e = resolve_completion_spans(test_seq, [200001], frozenset({200006}), span_bounds=SpanBounds(turn_opener=200001))
    assert s == [3] and e == [11], f"Completion span patch sanity failed: {(s, e)}"
    print(f"Verified resolve_completion_spans sanity check: {(s, e)}", flush=True)

    out_dir = Path("/mnt/halo/checkpoints") / run_name
    cfg = wh.InlineConfig(
        model_name_or_path="thinkingmachines/Inkling-2-Mini",
        output_dir=out_dir,
        dataset=(f"/mnt/halo/data/{dataset_file}",),
        extra=(
            wh.ConfigEntry(key="pad_token", value="<|endoftext|>"),
            wh.ConfigEntry(key="moe_balancing", value="none"),
            wh.ConfigEntry(key="use_peft", value=True),
            wh.ConfigEntry(key="lora_r", value=lora_r),
            wh.ConfigEntry(key="lora_alpha", value=2 * lora_r),
            wh.ConfigEntry(key="lora_dropout", value=0.0),
            wh.ConfigEntry(key="lora_target_modules", value=r".*language_model\.layers\.\d+\.self_attn\.(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\.linear"),
            wh.ConfigEntry(key="conversation_field", value="messages"),
            wh.ConfigEntry(key="train_on_completions_only", value=True),
            wh.ConfigEntry(key="assistant_message_template", value="<|message_model|>"),
            wh.ConfigEntry(key="test_size", value=0.04),
            wh.ConfigEntry(key="packing", value=True),
            wh.ConfigEntry(key="max_length", value=4096),
            wh.ConfigEntry(key="per_device_train_batch_size", value=1),
            wh.ConfigEntry(key="per_device_eval_batch_size", value=1),
            wh.ConfigEntry(key="gradient_accumulation_steps", value=4),
            wh.ConfigEntry(key="gradient_checkpointing_kwargs", value={"use_reentrant": True}),
            wh.ConfigEntry(key="learning_rate", value=lr),
            wh.ConfigEntry(key="lr_scheduler_type", value="cosine"),
            wh.ConfigEntry(key="warmup_steps", value=10),
            wh.ConfigEntry(key="num_train_epochs", value=epochs),
            wh.ConfigEntry(key="save_strategy", value="epoch"),
            wh.ConfigEntry(key="save_total_limit", value=3),
            wh.ConfigEntry(key="logging_steps", value=5),
            wh.ConfigEntry(key="report_to", value="none"),
        ),
    )
    result = wh.sft(cfg)
    if result.returncode != 0:
        raise RuntimeError(f"SFT v4 failed with rc={result.returncode}")
    ckpts = sorted(out_dir.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
    print("CHECKPOINTS:", [c.name for c in ckpts], flush=True)
    volume.commit()
    return str(ckpts[-1]) if ckpts else str(out_dir)


@app.local_entrypoint()
def main(dataset_file: str, run_name: str, lora_r: int = 32, epochs: float = 3.0, lr: float = 1.0e-4) -> None:
    print("FINAL_CHECKPOINT:", train_sft_v4.remote(dataset_file, run_name, lora_r, epochs, lr))
