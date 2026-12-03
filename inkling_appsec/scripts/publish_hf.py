#!/usr/bin/env python3
"""Publish private HF model (rank-32 LoRA + GGUF) & zero-overlap AppSec dataset under drjoshcsimmons."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from huggingface_hub import HfApi


ROOT = Path("/home/simsies/work/halo-inkling-guard")
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
CKPT_DIR = ROOT / "checkpoints" / "combined_sft_grpo_v2_ep2"


def build_model_card(repeats: dict, tools: dict) -> str:
    agg = repeats["aggregate_3_repeats"]
    return f"""---
base_model: thinkingmachines/Inkling-2-Mini
library_name: peft
license: apache-2.0
tags:
  - halo
  - grpo
  - sft
  - appsec
  - code-security
  - inkling-2-mini
  - white-circle
---

# Inkling-2-Mini AppSec Guard (Halo SFT + White Circle Offline GRPO)

Rank-32 LoRA adapter (`lora_alpha: 64`) for [`thinkingmachines/Inkling-2-Mini`](https://huggingface.co/thinkingmachines/Inkling-2-Mini), trained with **White Circle's Halo** framework (`wh.sft` -> `scripts/training/grpo/offline.py`) to cure infinite thinking-loop paralysis (`36/36` truncation) and patch compound Python application security vulnerabilities reliably and concisely.

## Key Results (Held-Out 36 AppSec Modules + Zero-Shot Clinical & Tool Retention)

| Configuration | AppSec-36 Strict | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |
|---|---:|---:|---:|---:|---:|
| Base `Inkling-2-Mini` (native default) | 0/36 (0.0%) | 0.000 | 36/36 (100%) | 10,462 | 0/36 |
| Base `Inkling-2-Mini` (`--reasoning-budget 512`) | 12/36 (33.3%) | 0.561 | 3/36 | 1,831 | — |
| Stage-1 Halo SFT (`sft_v2`, native) | 8/36 (22.2%) | 0.363 | 10/36 | 4,051 | 24/36 (66.7%) |
| Stage-2 Halo Offline GRPO (`grpo_v1`, native) | 13/36 (36.1%) | 0.459 | 7/36 | 2,942 | 25/36 (69.4%) |
| **Champion `grpo_v2_ep2` (native, no prompt/budget hack)** | **13/36 (36.1%)** | **0.602** | **0/36 (0.0%)** | **466** | **36/36 (100.0%)** |

- **3-Repeat Reliability (`seed=42,43,44`):** Strict pass **{agg['strict_pass_pct']['mean']:.1f}% ± {agg['strict_pass_pct']['std']:.1f}%**, Mean partial **{agg['mean_partial']['mean']:.3f} ± {agg['mean_partial']['std']:.3f}**, Truncated **{agg['truncated_count']['mean']:.1f}/36**.
- **Zero-Shot Clinical Safety & Triage (@ 2048 tok):** `7/12 (58.3%)` strict pass, `0.918` mean partial, `0/12` truncated (up from `3/12`, `0.472`, `10/12` truncated on base).
- **Stateful Tool-Use Retention (`track3_tools`):** `{tools['strict_pass']}/{tools['total']} ({tools['pass_pct']}%)` vs base `12/12`.

## Files Included

- `adapter_model.safetensors`, `adapter_config.json`: Standard HF PEFT rank-32 LoRA (`r=32`, `lora_alpha=64`) directly on `thinkingmachines/Inkling-2-Mini`.
- `grpo_v2_ep2.gguf`: Converted GGUF LoRA adapter for `llama.cpp` (`llama-server --lora grpo_v2_ep2.gguf`).

## Usage

```python
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoTokenizer

base_id = "thinkingmachines/Inkling-2-Mini"
model = AutoModelForImageTextToText.from_pretrained(base_id, dtype="auto", device_map="auto")
model = PeftModel.from_pretrained(model, "drjoshcsimmons/inkling-2-mini-appsec-halo")
```

With `llama.cpp`:
```bash
llama-server -m Inkling-2-Mini-Q8_0.gguf --lora grpo_v2_ep2.gguf --jinja -ngl 999 -fa on
```
"""


def build_dataset_card() -> str:
    return """---
license: apache-2.0
task_categories:
  - text-generation
tags:
  - appsec
  - python-security
  - halo
  - grpo
  - white-circle
---

# Inkling-2 AppSec Halo Dataset

276 deterministically verified Python application security tasks (**0 code-hash or domain overlap between train and held-out eval**), plus 12 high-acuity clinical safety & triage transfer cases and pre-scored Offline GRPO rollouts.

## Files & Splits

| File | Rows | Split / Purpose |
|---|---:|---|
| `appsec_train_180.json` | 180 | 18 security families × 10 enterprise domains (with `vulnerable_code`, `reference_code`, `concise_reasoning`, `functional_tests`, `exploit_tests`) |
| `appsec_sft_train.jsonl` | 210 | 180 AppSec SFT rows (native `reasoning_content` + `content`) + 30 general capability preservation rows |
| `appsec_rl_hard_60.json` | 60 | Compound 3-flaw RL prompts on train-only domains |
| `appsec_offline_grpo_v2.jsonl` | 113 | Pre-scored Halo Offline GRPO groups (`prompt`, `completions`, `rewards`) scored jointly with White Circle Policy API (20 policies), sandbox tests, and concise `<think>` bonus |
| `appsec_eval_36.json` | 36 | Disjoint held-out benchmark: 12 single/double-flaw core tasks + 24 unseen 3-flaw compound tasks |
| `clinical_eval_12.json` | 12 | Zero-shot cross-domain Clinical Safety & Triage evaluation suite |
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-repo", default="drjoshcsimmons/inkling-2-mini-appsec-halo")
    parser.add_argument("--dataset-repo", default="drjoshcsimmons/inkling2-appsec-halo")
    parser.add_argument("--public", action="store_true", help="Create public repos instead of private")
    args = parser.parse_args()

    repeats = json.loads((RESULTS_DIR / "grpo_v2_ep2_repeats.json").read_text(encoding="utf-8"))
    tools = json.loads((RESULTS_DIR / "grpo_v2_ep2_tools12.json").read_text(encoding="utf-8"))

    api = HfApi()
    private = not args.public

    # 1. Model repo
    api.create_repo(repo_id=args.model_repo, repo_type="model", private=private, exist_ok=True)
    model_readme = CKPT_DIR / "README.md"
    model_readme.write_text(build_model_card(repeats, tools), encoding="utf-8")
    for fname in ("README.md", "adapter_config.json", "adapter_model.safetensors", "grpo_v2_ep2.gguf"):
        fpath = CKPT_DIR / fname
        assert fpath.is_file(), f"Missing {fpath}"
        print(f"Uploading {fpath.name} -> {args.model_repo}...", flush=True)
        api.upload_file(
            path_or_fileobj=str(fpath),
            path_in_repo=fname,
            repo_id=args.model_repo,
            repo_type="model",
        )

    # 2. Dataset repo
    api.create_repo(repo_id=args.dataset_repo, repo_type="dataset", private=private, exist_ok=True)
    ds_readme = DATA_DIR / "README.md"
    ds_readme.write_text(build_dataset_card(), encoding="utf-8")
    for fname in (
        "README.md",
        "appsec_train_180.json",
        "appsec_sft_train.jsonl",
        "appsec_rl_hard_60.json",
        "appsec_offline_grpo_v2.jsonl",
        "appsec_eval_36.json",
        "clinical_eval_12.json",
    ):
        fpath = DATA_DIR / fname
        assert fpath.is_file(), f"Missing {fpath}"
        print(f"Uploading {fpath.name} -> {args.dataset_repo}...", flush=True)
        api.upload_file(
            path_or_fileobj=str(fpath),
            path_in_repo=fname,
            repo_id=args.dataset_repo,
            repo_type="dataset",
        )

    print("Verify model files:", api.list_repo_files(args.model_repo, repo_type="model"))
    print("Verify dataset files:", api.list_repo_files(args.dataset_repo, repo_type="dataset"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
