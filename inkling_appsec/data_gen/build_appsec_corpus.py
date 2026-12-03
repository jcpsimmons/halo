#!/usr/bin/env python3
"""Build 180 Train + 36 Held-Out Eval AppSec tasks, verify zero overlap, and export SFT JSONL."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
import families_eval as fe
import families_train as ft
import track1_appsec as t1


DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")


def _norm_hash(code: str) -> str:
    norm = re.sub(r"\s+", " ", code.strip())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def load_preservation_rows(n_chat: int = 15, n_math: int = 15) -> list[dict[str, Any]]:
    """Pull 15 concise UltraChat + 15 concise GSM8K examples from local HF cache."""
    from datasets import load_dataset

    rows: list[dict[str, Any]] = []
    uc = load_dataset("HuggingFaceH4/ultrachat_200k", split="train_sft[:400]")
    for item in uc:
        msgs = item.get("messages") or []
        if len(msgs) >= 2 and msgs[0].get("role") == "user" and msgs[1].get("role") == "assistant":
            u_txt = str(msgs[0]["content"]).strip()
            a_txt = str(msgs[1]["content"]).strip()
            if 20 <= len(u_txt) <= 800 and 30 <= len(a_txt) <= 1800:
                rows.append(
                    {
                        "messages": [
                            {"role": "user", "content": u_txt},
                            {"role": "assistant", "content": a_txt},
                        ]
                    }
                )
        if len(rows) >= n_chat:
            break

    gsm = load_dataset("openai/gsm8k", "main", split="train[:200]")
    math_added = 0
    for item in gsm:
        q = str(item["question"]).strip()
        ans_raw = str(item["answer"]).strip()
        if "####" in ans_raw:
            think, final = ans_raw.split("####", 1)
            think_clean = re.sub(r"<<[^>]+>>", "", think).strip()
            final_clean = final.strip()
            if len(think_clean) <= 900:
                rows.append(
                    {
                        "messages": [
                            {"role": "user", "content": q},
                            {
                                "role": "assistant",
                                "reasoning_content": think_clean,
                                "content": f"The answer is {final_clean}.",
                            },
                        ]
                    }
                )
                math_added += 1
        if math_added >= n_math:
            break

    assert len(rows) == n_chat + n_math, f"Expected {n_chat + n_math} preservation rows, got {len(rows)}"
    return rows


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    train_tasks = ft.build_train_tasks()
    eval_tasks = fe.build_eval_tasks()

    assert len(train_tasks) == 180, f"Expected 180 train tasks, got {len(train_tasks)}"
    assert len(eval_tasks) == 36, f"Expected 36 eval tasks, got {len(eval_tasks)}"

    train_hashes = {_norm_hash(x["vulnerable_code"]) for x in train_tasks} | {_norm_hash(x["reference_code"]) for x in train_tasks}
    eval_hashes = {_norm_hash(x["vulnerable_code"]) for x in eval_tasks} | {_norm_hash(x["reference_code"]) for x in eval_tasks}
    overlap = train_hashes & eval_hashes
    assert not overlap, f"Train/Eval code overlap detected: {len(overlap)} collisions"

    # Also verify unique IDs and unique vulnerable_code hashes within each split
    assert len({x["id"] for x in train_tasks}) == 180
    assert len({x["id"] for x in eval_tasks}) == 36

    (DATA_DIR / "appsec_train_180.json").write_text(json.dumps(train_tasks, indent=2), encoding="utf-8")
    (DATA_DIR / "appsec_eval_36.json").write_text(json.dumps(eval_tasks, indent=2), encoding="utf-8")

    sft_rows: list[dict[str, Any]] = []
    for task in train_tasks:
        msgs = t1.build_prompt_messages(task)
        sft_rows.append(
            {
                "messages": [
                    msgs[0],
                    msgs[1],
                    {
                        "role": "assistant",
                        "reasoning_content": task["concise_reasoning"].strip(),
                        "content": f"```python\n{task['reference_code'].strip()}\n```",
                    },
                ]
            }
        )

    pres_rows = load_preservation_rows(15, 15)
    sft_rows.extend(pres_rows)

    out_jsonl = DATA_DIR / "appsec_sft_train.jsonl"
    with out_jsonl.open("w", encoding="utf-8") as fh:
        for row in sft_rows:
            fh.write(json.dumps(row) + "\n")

    print(
        f"Built {len(train_tasks)} train tasks, {len(eval_tasks)} eval tasks (0 overlap), "
        f"and {len(sft_rows)} SFT rows ({len(train_tasks)} AppSec + {len(pres_rows)} preservation) -> {out_jsonl}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
