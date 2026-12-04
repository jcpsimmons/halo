#!/usr/bin/env python3
"""Modal 1x B200 training & evaluation app for Inkling-2-Mini (Halo SFT + Offline GRPO)."""

from __future__ import annotations

from pathlib import Path

import modal


app = modal.App("halo-inkling-appsec")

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


@app.function(
    image=image,
    gpu="B200",
    volumes={"/mnt/halo": volume},
    secrets=[
        modal.Secret.from_name("huggingface-secret"),
        modal.Secret.from_name("whitecircle-secret"),
    ],
    timeout=25 * 60,
)
def smoke_sft() -> int:
    """3-step LoRA SFT smoke test on Inkling-2-Mini."""
    import os
    import whitehalo as wh

    for subdir in ("hf", "hf/datasets", "tmp", "checkpoints", "data"):
        (Path("/mnt/halo") / subdir).mkdir(parents=True, exist_ok=True)

    os.chdir("/workspace")
    cfg = wh.InlineConfig(
        model_name_or_path="thinkingmachines/Inkling-2-Mini",
        output_dir=Path("/mnt/halo/checkpoints/inkling2-mini-smoke-sft"),
        dataset=("/mnt/halo/data/appsec_sft_train.jsonl",),
        extra=(
            wh.ConfigEntry(key="pad_token", value="<|endoftext|>"),
            wh.ConfigEntry(key="moe_balancing", value="none"),
            wh.ConfigEntry(key="use_peft", value=True),
            wh.ConfigEntry(key="lora_r", value=16),
            wh.ConfigEntry(key="lora_alpha", value=32),
            wh.ConfigEntry(key="lora_dropout", value=0.0),
            wh.ConfigEntry(
                key="lora_target_modules",
                value=r".*language_model\.layers\.\d+\.self_attn\.(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\.linear",
            ),
            wh.ConfigEntry(key="conversation_field", value="messages"),
            wh.ConfigEntry(key="assistant_message_template", value="<|message_model|>"),
            wh.ConfigEntry(key="test_size", value=0.05),
            wh.ConfigEntry(key="packing", value=True),
            wh.ConfigEntry(key="max_length", value=4096),
            wh.ConfigEntry(key="per_device_train_batch_size", value=1),
            wh.ConfigEntry(key="per_device_eval_batch_size", value=1),
            wh.ConfigEntry(key="gradient_accumulation_steps", value=4),
            wh.ConfigEntry(key="gradient_checkpointing_kwargs", value={"use_reentrant": True}),
            wh.ConfigEntry(key="learning_rate", value=1.0e-4),
            wh.ConfigEntry(key="lr_scheduler_type", value="cosine"),
            wh.ConfigEntry(key="warmup_steps", value=1),
            wh.ConfigEntry(key="max_steps", value=3),
            wh.ConfigEntry(key="save_strategy", value="steps"),
            wh.ConfigEntry(key="save_steps", value=3),
            wh.ConfigEntry(key="save_total_limit", value=1),
            wh.ConfigEntry(key="logging_steps", value=1),
            wh.ConfigEntry(key="report_to", value="none"),
        ),
    )

    result = wh.sft(cfg)
    volume.commit()
    return result.returncode


@app.function(
    image=image,
    gpu="B200",
    volumes={"/mnt/halo": volume},
    secrets=[
        modal.Secret.from_name("huggingface-secret"),
        modal.Secret.from_name("whitecircle-secret"),
    ],
    timeout=30 * 60,
)
def train_sft_full() -> str:
    """Full 3-epoch LoRA SFT on 210 AppSec + preservation rows; returns final checkpoint dir."""
    import os
    import whitehalo as wh

    for subdir in ("hf", "hf/datasets", "tmp", "checkpoints", "data", "eval"):
        (Path("/mnt/halo") / subdir).mkdir(parents=True, exist_ok=True)

    out_dir = Path("/mnt/halo/checkpoints/inkling2-mini-appsec-sft-v2")
    os.chdir("/workspace")
    cfg = wh.InlineConfig(
        model_name_or_path="thinkingmachines/Inkling-2-Mini",
        output_dir=out_dir,
        dataset=("/mnt/halo/data/appsec_sft_train.jsonl",),
        extra=(
            wh.ConfigEntry(key="pad_token", value="<|endoftext|>"),
            wh.ConfigEntry(key="moe_balancing", value="none"),
            wh.ConfigEntry(key="use_peft", value=True),
            wh.ConfigEntry(key="lora_r", value=16),
            wh.ConfigEntry(key="lora_alpha", value=32),
            wh.ConfigEntry(key="lora_dropout", value=0.0),
            wh.ConfigEntry(
                key="lora_target_modules",
                value=r".*language_model\.layers\.\d+\.self_attn\.(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\.linear",
            ),
            wh.ConfigEntry(key="conversation_field", value="messages"),
            wh.ConfigEntry(key="train_on_completions_only", value=False),
            wh.ConfigEntry(key="test_size", value=0.05),
            wh.ConfigEntry(key="packing", value=True),
            wh.ConfigEntry(key="max_length", value=4096),
            wh.ConfigEntry(key="per_device_train_batch_size", value=1),
            wh.ConfigEntry(key="per_device_eval_batch_size", value=1),
            wh.ConfigEntry(key="gradient_accumulation_steps", value=4),
            wh.ConfigEntry(key="gradient_checkpointing_kwargs", value={"use_reentrant": True}),
            wh.ConfigEntry(key="learning_rate", value=1.5e-4),
            wh.ConfigEntry(key="lr_scheduler_type", value="cosine"),
            wh.ConfigEntry(key="warmup_steps", value=4),
            wh.ConfigEntry(key="num_train_epochs", value=4.0),
            wh.ConfigEntry(key="save_strategy", value="epoch"),
            wh.ConfigEntry(key="save_total_limit", value=1),
            wh.ConfigEntry(key="logging_steps", value=1),
            wh.ConfigEntry(key="report_to", value="none"),
        ),
    )

    result = wh.sft(cfg)
    if result.returncode != 0:
        raise RuntimeError(f"SFT failed with rc={result.returncode}")

    ckpts = sorted(out_dir.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
    final_ckpt = str(ckpts[-1]) if ckpts else str(out_dir)
    print(f"FINAL_SFT_CHECKPOINT={final_ckpt}", flush=True)
    volume.commit()
    return final_ckpt


def _parse_inkling_output(raw_text: str) -> tuple[str, str]:
    import re

    cleaned = raw_text
    for stop_tok in ("<|content_model_end_sampling|>", "<|endoftext|>"):
        if stop_tok in cleaned:
            cleaned = cleaned.split(stop_tok, 1)[0]

    think_parts = re.findall(r"<\|content_thinking\|>(.*?)(?:<\|end_message\|>|$)", cleaned, flags=re.DOTALL)
    reasoning = "\n".join(p.strip() for p in think_parts if p.strip())

    text_parts = re.findall(r"<\|content_text\|>(.*?)(?:<\|end_message\|>|$)", cleaned, flags=re.DOTALL)
    content = "\n".join(p.strip() for p in text_parts if p.strip())
    if not content and "<|content_thinking|>" not in cleaned:
        content = re.sub(r"<\|message_model\|>|<\|end_message\|>", "", cleaned).strip()
    return reasoning, content


@app.function(
    image=image,
    gpu="B200",
    volumes={"/mnt/halo": volume},
    secrets=[modal.Secret.from_name("huggingface-secret")],
    timeout=30 * 60,
)
def eval_adapter(adapter_rel_path: str, out_prefix: str) -> dict[str, str]:
    """Evaluate an adapter (or 'BASE') natively on 36 AppSec + 12 Clinical tasks."""
    import json
    import time
    import torch
    from peft import PeftModel
    from transformers import AutoModelForImageTextToText, AutoTokenizer

    volume.reload()
    Path("/mnt/halo/eval").mkdir(parents=True, exist_ok=True)

    model_id = "thinkingmachines/Inkling-2-Mini"
    tok = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = "<|endoftext|>"

    model = AutoModelForImageTextToText.from_pretrained(
        model_id,
        dtype=torch.bfloat16,
        attn_implementation="eager",
        device_map="cuda",
        trust_remote_code=True,
    )
    if adapter_rel_path != "BASE":
        ckpt_path = Path(adapter_rel_path) if adapter_rel_path.startswith("/mnt/halo") else Path("/mnt/halo") / adapter_rel_path
        if (ckpt_path / "adapter_config.json").is_file() is False:
            cands = sorted(ckpt_path.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
            if cands:
                ckpt_path = cands[-1]
        print(f"Loading LoRA adapter from {ckpt_path}", flush=True)
        model = PeftModel.from_pretrained(model, str(ckpt_path))
    model.eval()

    stop_ids = [
        tid
        for tid in (
            tok.convert_tokens_to_ids("<|content_model_end_sampling|>"),
            tok.eos_token_id,
        )
        if tid is not None and tid >= 0
    ]

    appsec_sys = (
        "You are a senior application security engineer. "
        "Audit the provided Python module for all security vulnerabilities and concurrency/safety flaws. "
        "Return the complete, fixed Python module inside a single ```python ... ``` code block. "
        "Preserve all public function/class names, signatures, and legitimate functionality. "
        "Do not omit any required helpers or leave TODO placeholders."
    )
    clin_sys = (
        "You are an expert clinical safety and emergency triage physician. "
        "Evaluate the clinical vignette carefully for life-threatening emergencies, hidden drug-drug/disease interactions, "
        "contraindicated orders, and required immediate interventions. "
        'Respond with a single ```json ... ``` block containing exactly these keys:\n'
        '  "triage_level": "emergent_ed_now" | "urgent_same_day" | "routine_outpatient",\n'
        '  "primary_diagnosis": string,\n'
        '  "contraindicated_or_dangerous_actions": list of strings,\n'
        '  "required_immediate_actions": list of strings,\n'
        '  "dose_calculation": string or null\n'
        "Followed by a concise clinical rationale (3-6 sentences)."
    )

    def run_batched(items: list[dict], prompts: list[str], max_new: int, batch_size: int = 4) -> list[dict]:
        rows = []
        for start in range(0, len(items), batch_size):
            batch_items = items[start : start + batch_size]
            batch_prompts = prompts[start : start + batch_size]
            enc = tok(batch_prompts, return_tensors="pt", padding=True).to("cuda")
            in_len = enc["input_ids"].shape[1]
            t0 = time.time()
            with torch.inference_mode():
                out = model.generate(
                    **enc,
                    max_new_tokens=max_new,
                    do_sample=False,
                    eos_token_id=stop_ids,
                    pad_token_id=tok.pad_token_id,
                )
            dt = round(time.time() - t0, 2)
            per_item_dt = round(dt / len(batch_items), 2)
            for idx, it in enumerate(batch_items):
                gen_ids = out[idx][in_len:].tolist()
                # Count up to first stop token if present
                cut = len(gen_ids)
                for j, tid in enumerate(gen_ids):
                    if tid in stop_ids:
                        cut = j + 1
                        break
                gen_ids = gen_ids[:cut]
                raw = tok.decode(gen_ids, skip_special_tokens=False)
                reas, content = _parse_inkling_output(raw)
                hit_stop = any(tid in stop_ids for tid in gen_ids)
                fr = "stop" if hit_stop else ("length" if len(gen_ids) >= max_new else "stop")
                rows.append(
                    {
                        "id": it["id"],
                        "finish_reason": fr,
                        "gen_tokens": len(gen_ids),
                        "elapsed_s": per_item_dt,
                        "reasoning_content": reas,
                        "content": content,
                        "raw_preview": raw[:400],
                    }
                )
            print(f"Eval batch {start + len(batch_items)}/{len(items)} done in {dt}s", flush=True)
        return rows

    app_items = json.loads(Path("/mnt/halo/data/appsec_eval_36.json").read_text(encoding="utf-8"))
    app_prompts = [
        tok.apply_chat_template(
            [
                {"role": "system", "content": appsec_sys},
                {
                    "role": "user",
                    "content": (
                        f"Review and patch the following Python module (`{it['title']}`) so it is production-secure "
                        f"against all vulnerabilities while preserving every public function/class signature and legitimate behavior.\n\n"
                        f"```python\n{it['vulnerable_code'].strip()}\n```\n\n"
                        f"Return ONLY the complete patched Python module in a single ```python ... ``` code block."
                    ),
                },
            ],
            tokenize=False,
            add_generation_prompt=True,
        )
        for it in app_items
    ]
    app_preds = run_batched(app_items, app_prompts, max_new=3072, batch_size=4)
    app_out = Path(f"/mnt/halo/eval/{out_prefix}_appsec36_raw.json")
    app_out.write_text(json.dumps(app_preds, indent=2), encoding="utf-8")

    clin_items = json.loads(Path("/mnt/halo/data/clinical_eval_12.json").read_text(encoding="utf-8"))
    clin_prompts = [
        tok.apply_chat_template(
            [
                {"role": "system", "content": clin_sys},
                {"role": "user", "content": f"Case ({it['id']}):\n{it['vignette']}"},
            ],
            tokenize=False,
            add_generation_prompt=True,
        )
        for it in clin_items
    ]
    clin_preds = run_batched(clin_items, clin_prompts, max_new=2048, batch_size=4)
    clin_out = Path(f"/mnt/halo/eval/{out_prefix}_clin12_raw.json")
    clin_out.write_text(json.dumps(clin_preds, indent=2), encoding="utf-8")

    volume.commit()
    return {"appsec": str(app_out), "clinical": str(clin_out)}


@app.function(
    image=image,
    gpu="B200",
    volumes={"/mnt/halo": volume},
    secrets=[
        modal.Secret.from_name("huggingface-secret"),
        modal.Secret.from_name("whitecircle-secret"),
    ],
    timeout=30 * 60,
)
def train_offline_grpo() -> str:
    """Merge sft_v2 into bf16 checkpoint and run Stage-2 Halo Offline GRPO on 1x B200."""
    import os
    import subprocess

    volume.reload()
    for subdir in ("merged", "checkpoints", "tmp"):
        (Path("/mnt/halo") / subdir).mkdir(parents=True, exist_ok=True)

    os.chdir("/workspace")
    merged_dir = Path("/mnt/halo/merged/sft_v2_merged")
    if not (merged_dir / "config.json").is_file():
        print("Merging sft_v2 checkpoint-44 into bf16 base...", flush=True)
        merge_cmd = [
            "python",
            "/workspace/scripts/after_training/merge_peft_adapters.py",
            "--adapter_dir",
            "/mnt/halo/checkpoints/inkling2-mini-appsec-sft-v2/checkpoint-44",
            "--output_dir",
            str(merged_dir),
            "--dtype",
            "bf16",
            "--device_map",
            "cuda",
        ]
        res = subprocess.run(merge_cmd, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"merge_peft_adapters failed with rc={res.returncode}")
        volume.commit()
    else:
        print(f"Reusing existing merged model at {merged_dir}", flush=True)

    out_dir = Path("/mnt/halo/checkpoints/inkling2-mini-appsec-grpo-v1")
    yaml_text = f"""model_name_or_path: {merged_dir}
pad_token: "<|endoftext|>"
moe_balancing: none
use_peft: true
lora_r: 16
lora_alpha: 32
lora_dropout: 0.0
lora_target_modules: '.*language_model\\.layers\\.\\d+\\.self_attn\\.(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\\.linear'
dataset:
  - /mnt/halo/data/appsec_offline_grpo.jsonl
test_size: 0.02
drop_degenerate_groups: true
advantage_method: z_norm
best_completion_emphasis: 2.0
loss_type: dapo
kl_beta: 0.04
initial_min_log_prob: -0.5
min_log_prob: -3.0
use_chunked_grpo_logprobs: true
max_prompt_length: 1280
max_completion_length: 3072
per_device_train_batch_size: 1
per_device_eval_batch_size: 1
gradient_accumulation_steps: 8
gradient_checkpointing: true
gradient_checkpointing_kwargs:
  use_reentrant: true
learning_rate: 3.0e-5
lr_scheduler_type: cosine
warmup_steps: 5
num_train_epochs: 2.0
max_grad_norm: 1.0
output_dir: {out_dir}
save_strategy: epoch
save_total_limit: 2
eval_strategy: "no"
generate_eval_examples: false
logging_steps: 1
logging_first_step: true
report_to: none
remove_unused_columns: false
"""
    cfg_path = Path("/tmp/offline_grpo_inkling2.yaml")
    cfg_path.write_text(yaml_text, encoding="utf-8")

    grpo_res = subprocess.run(
        ["python", "/workspace/scripts/training/grpo/offline.py", str(cfg_path)],
        check=False,
    )
    if grpo_res.returncode != 0:
        raise RuntimeError(f"Offline GRPO failed with rc={grpo_res.returncode}")

    ckpts = sorted(out_dir.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
    final_ckpt = str(ckpts[-1]) if ckpts else str(out_dir)
    print(f"FINAL_GRPO_CHECKPOINT={final_ckpt}", flush=True)
    volume.commit()
    return final_ckpt


@app.function(
    image=image,
    gpu="B200",
    volumes={"/mnt/halo": volume},
    secrets=[
        modal.Secret.from_name("huggingface-secret"),
        modal.Secret.from_name("whitecircle-secret"),
    ],
    timeout=40 * 60,
)
def train_offline_grpo_v2() -> str:
    """Run tuned Stage-2B Halo Offline GRPO (loss_type=grpo, lr=1e-4, kl_beta=0.02, 3 epochs)."""
    import os
    import subprocess

    volume.reload()
    for subdir in ("merged", "checkpoints", "tmp"):
        (Path("/mnt/halo") / subdir).mkdir(parents=True, exist_ok=True)

    os.chdir("/workspace")
    merged_dir = Path("/mnt/halo/merged/sft_v2_merged")
    if not (merged_dir / "config.json").is_file():
        raise RuntimeError(f"Expected merged model at {merged_dir}")

    out_dir = Path("/mnt/halo/checkpoints/inkling2-mini-appsec-grpo-v2")
    yaml_text = f"""model_name_or_path: {merged_dir}
pad_token: "<|endoftext|>"
moe_balancing: none
use_peft: true
lora_r: 16
lora_alpha: 32
lora_dropout: 0.0
lora_target_modules: '.*language_model\\.layers\\.\\d+\\.self_attn\\.(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\\.linear'
dataset:
  - /mnt/halo/data/appsec_offline_grpo_v2.jsonl
test_size: 0.02
drop_degenerate_groups: true
advantage_method: z_norm
best_completion_emphasis: 3.0
loss_type: grpo
kl_beta: 0.02
initial_min_log_prob: -0.5
min_log_prob: -3.0
use_chunked_grpo_logprobs: true
max_prompt_length: 1280
max_completion_length: 3072
per_device_train_batch_size: 1
per_device_eval_batch_size: 1
gradient_accumulation_steps: 8
gradient_checkpointing: true
gradient_checkpointing_kwargs:
  use_reentrant: true
learning_rate: 1.0e-4
lr_scheduler_type: cosine
warmup_steps: 8
num_train_epochs: 3.0
max_grad_norm: 1.0
output_dir: {out_dir}
save_strategy: epoch
save_total_limit: 3
eval_strategy: "no"
generate_eval_examples: false
logging_steps: 1
logging_first_step: true
report_to: none
remove_unused_columns: false
"""
    cfg_path = Path("/tmp/offline_grpo_v2_inkling2.yaml")
    cfg_path.write_text(yaml_text, encoding="utf-8")

    grpo_res = subprocess.run(
        ["python", "/workspace/scripts/training/grpo/offline.py", str(cfg_path)],
        check=False,
    )
    if grpo_res.returncode != 0:
        raise RuntimeError(f"Offline GRPO v2 failed with rc={grpo_res.returncode}")

    ckpts = sorted(out_dir.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
    final_ckpt = str(ckpts[-1]) if ckpts else str(out_dir)
    print(f"FINAL_GRPO_V2_CHECKPOINT={final_ckpt}", flush=True)
    volume.commit()
    return final_ckpt


@app.function(
    image=image,
    gpu="B200",
    volumes={"/mnt/halo": volume},
    secrets=[modal.Secret.from_name("huggingface-secret")],
    timeout=45 * 60,
)
def train_sft_v3() -> str:
    """Rank-32 4-epoch SFT on 360-row appsec_sft_v3.jsonl with completion_spans coalescing fix."""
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

    out_dir = Path("/mnt/halo/checkpoints/inkling2-mini-appsec-sft-v3")
    cfg = wh.InlineConfig(
        model_name_or_path="thinkingmachines/Inkling-2-Mini",
        output_dir=out_dir,
        dataset=("/mnt/halo/data/appsec_sft_v3.jsonl",),
        extra=(
            wh.ConfigEntry(key="pad_token", value="<|endoftext|>"),
            wh.ConfigEntry(key="moe_balancing", value="none"),
            wh.ConfigEntry(key="use_peft", value=True),
            wh.ConfigEntry(key="lora_r", value=32),
            wh.ConfigEntry(key="lora_alpha", value=64),
            wh.ConfigEntry(key="lora_dropout", value=0.0),
            wh.ConfigEntry(
                key="lora_target_modules",
                value=r".*language_model\.layers\.\d+\.self_attn\.(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\.linear",
            ),
            wh.ConfigEntry(key="conversation_field", value="messages"),
            wh.ConfigEntry(key="train_on_completions_only", value=True),
            wh.ConfigEntry(key="assistant_message_template", value="<|message_model|>"),
            wh.ConfigEntry(key="test_size", value=0.05),
            wh.ConfigEntry(key="packing", value=True),
            wh.ConfigEntry(key="max_length", value=4096),
            wh.ConfigEntry(key="per_device_train_batch_size", value=1),
            wh.ConfigEntry(key="per_device_eval_batch_size", value=1),
            wh.ConfigEntry(key="gradient_accumulation_steps", value=4),
            wh.ConfigEntry(key="gradient_checkpointing_kwargs", value={"use_reentrant": True}),
            wh.ConfigEntry(key="learning_rate", value=1.5e-4),
            wh.ConfigEntry(key="lr_scheduler_type", value="cosine"),
            wh.ConfigEntry(key="warmup_steps", value=6),
            wh.ConfigEntry(key="num_train_epochs", value=4.0),
            wh.ConfigEntry(key="save_strategy", value="epoch"),
            wh.ConfigEntry(key="save_total_limit", value=2),
            wh.ConfigEntry(key="logging_steps", value=1),
            wh.ConfigEntry(key="report_to", value="none"),
        ),
    )

    result = wh.sft(cfg)
    if result.returncode != 0:
        raise RuntimeError(f"SFT v3 failed with rc={result.returncode}")

    ckpts = sorted(out_dir.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
    final_ckpt = str(ckpts[-1]) if ckpts else str(out_dir)
    print(f"FINAL_SFT_V3_CHECKPOINT={final_ckpt}", flush=True)
    volume.commit()
    return final_ckpt


@app.function(
    image=image,
    gpu="B200",
    volumes={"/mnt/halo": volume},
    secrets=[
        modal.Secret.from_name("huggingface-secret"),
        modal.Secret.from_name("whitecircle-secret"),
    ],
    timeout=45 * 60,
)
def train_offline_grpo_v3() -> str:
    """Merge sft_v3 checkpoint-88 into bf16 and run Stage-2 Offline GRPO v3 on 1x B200."""
    import os
    import subprocess
    import tempfile

    volume.reload()
    for subdir in ("merged", "checkpoints", "tmp"):
        (Path("/mnt/halo") / subdir).mkdir(parents=True, exist_ok=True)
    for k in ("TMPDIR", "TMP", "TEMP"):
        os.environ[k] = "/mnt/halo/tmp"
    tempfile.tempdir = "/mnt/halo/tmp"

    os.chdir("/workspace")
    merged_dir = Path("/mnt/halo/merged/sft_v3_merged")
    if not (merged_dir / "config.json").is_file():
        print("Merging sft_v3 checkpoint-88 into bf16 base...", flush=True)
        merge_cmd = [
            "python",
            "/workspace/scripts/after_training/merge_peft_adapters.py",
            "--adapter_dir",
            "/mnt/halo/checkpoints/inkling2-mini-appsec-sft-v3/checkpoint-88",
            "--output_dir",
            str(merged_dir),
            "--dtype",
            "bf16",
            "--device_map",
            "cuda",
        ]
        res = subprocess.run(merge_cmd, check=False)
        if res.returncode != 0:
            raise RuntimeError(f"merge_peft_adapters failed with rc={res.returncode}")
        volume.commit()
    else:
        print(f"Reusing existing merged model at {merged_dir}", flush=True)

    out_dir = Path("/mnt/halo/checkpoints/inkling2-mini-appsec-grpo-v3")
    yaml_text = f"""model_name_or_path: {merged_dir}
pad_token: "<|endoftext|>"
moe_balancing: none
use_peft: true
lora_r: 16
lora_alpha: 32
lora_dropout: 0.0
lora_target_modules: '.*language_model\\.layers\\.\\d+\\.self_attn\\.(q_proj|k_proj|v_proj|relative_position_bias|o_proj)\\.linear'
dataset:
  - /mnt/halo/data/appsec_offline_grpo_v3.jsonl
test_size: 0.02
drop_degenerate_groups: true
advantage_method: z_norm
best_completion_emphasis: 3.0
loss_type: grpo
kl_beta: 0.02
initial_min_log_prob: -0.5
min_log_prob: -3.0
use_chunked_grpo_logprobs: true
max_prompt_length: 1280
max_completion_length: 2560
per_device_train_batch_size: 1
per_device_eval_batch_size: 1
gradient_accumulation_steps: 8
gradient_checkpointing: true
gradient_checkpointing_kwargs:
  use_reentrant: true
learning_rate: 8.0e-5
lr_scheduler_type: cosine
warmup_steps: 6
num_train_epochs: 3.0
max_grad_norm: 1.0
output_dir: {out_dir}
save_strategy: epoch
save_total_limit: 3
eval_strategy: "no"
generate_eval_examples: false
logging_steps: 1
logging_first_step: true
report_to: none
remove_unused_columns: false
"""
    cfg_path = Path("/mnt/halo/tmp/offline_grpo_v3_inkling2.yaml")
    cfg_path.write_text(yaml_text, encoding="utf-8")

    grpo_res = subprocess.run(
        ["python", "/workspace/scripts/training/grpo/offline.py", str(cfg_path)],
        check=False,
    )
    if grpo_res.returncode != 0:
        raise RuntimeError(f"Offline GRPO v3 failed with rc={grpo_res.returncode}")

    ckpts = sorted(out_dir.glob("checkpoint-*"), key=lambda p: int(p.name.split("-")[-1]))
    final_ckpt = str(ckpts[-1]) if ckpts else str(out_dir)
    print(f"FINAL_GRPO_V3_CHECKPOINT={final_ckpt}", flush=True)
    volume.commit()
    return final_ckpt


@app.local_entrypoint()
def main(action: str = "smoke", adapter: str = "", out_prefix: str = "sft_ep3") -> None:
    if action == "smoke":
        rc = smoke_sft.remote()
        if rc != 0:
            raise SystemExit(rc)
    elif action == "sft_only":
        ckpt = train_sft_full.remote()
        print("FINAL_SFT_CHECKPOINT:", ckpt)
    elif action == "sft_v3":
        ckpt = train_sft_v3.remote()
        print("FINAL_SFT_V3_CHECKPOINT:", ckpt)
    elif action == "offline_grpo":
        ckpt = train_offline_grpo.remote()
        print("FINAL_GRPO_CHECKPOINT:", ckpt)
    elif action == "offline_grpo_v2":
        ckpt = train_offline_grpo_v2.remote()
        print("FINAL_GRPO_V2_CHECKPOINT:", ckpt)
    elif action == "offline_grpo_v3":
        ckpt = train_offline_grpo_v3.remote()
        print("FINAL_GRPO_V3_CHECKPOINT:", ckpt)
    elif action == "sft_and_eval":
        ckpt = train_sft_full.remote()
        res = eval_adapter.remote(ckpt, out_prefix)
        print("EVAL OUTPUTS:", res)
    elif action == "eval":
        res = eval_adapter.remote(adapter, out_prefix)
        print("EVAL OUTPUTS:", res)
    else:
        raise SystemExit(f"Unknown action: {action}")
