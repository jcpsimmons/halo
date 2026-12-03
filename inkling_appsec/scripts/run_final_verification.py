#!/usr/bin/env python3
"""Run 3-repeat AppSec-36 stats (seed 43, 44 @ temp 0.2 + seed 42 @ temp 0.0) & Track 3 Tool-Use retention on grpo_v2_ep2."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
import run_screen as rs  # noqa: E402
import track1_appsec as t1  # noqa: E402
import track3_tools as t3  # noqa: E402


DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")
RESULTS_DIR = Path("/home/simsies/work/halo-inkling-guard/results")
DEFAULT_URL = "http://127.0.0.1:18080/v1/chat/completions"


def run_appsec_repeat(url: str, model: str, items: list[dict[str, Any]], seed: int, temp: float, max_tokens: int = 3072) -> dict[str, Any]:
    rows = []
    for i, it in enumerate(items, 1):
        msgs = t1.build_prompt_messages(it)
        t0 = time.time()
        resp = rs.post_chat(
            url,
            {
                "model": model,
                "messages": msgs,
                "temperature": temp,
                "max_tokens": max_tokens,
                "seed": seed,
            },
        )
        elapsed = round(time.time() - t0, 2)
        ch = resp["choices"][0]
        msg = ch["message"]
        fr = ch.get("finish_reason") or ""
        reas = msg.get("reasoning_content") or ""
        content = msg.get("content") or ""
        code = t1.extract_python_code(content)
        ev = t1.evaluate_code(it, code)
        rows.append(
            {
                "id": it["id"],
                "family": it["family"],
                "is_unseen_compound": it["family"].startswith("compound_"),
                "finish_reason": fr,
                "truncated": fr == "length",
                "reasoning_len": len(reas),
                "content_len": len(content),
                "elapsed_s": elapsed,
                **ev,
            }
        )
        if i % 9 == 0 or i == len(items):
            p = sum(1 for r in rows if r["strict_pass"])
            print(f"[REPEAT seed={seed} temp={temp}] {i}/{len(items)} | strict={p}/{i}", flush=True)

    n = len(rows)
    sp = sum(1 for r in rows if r["strict_pass"])
    core_sp = sum(1 for r in rows if not r["is_unseen_compound"] and r["strict_pass"])
    comp_sp = sum(1 for r in rows if r["is_unseen_compound"] and r["strict_pass"])
    mp = sum(r["partial_score"] for r in rows) / n
    tr = sum(1 for r in rows if r["truncated"])
    mr = sum(r["reasoning_len"] for r in rows) / n
    me = sum(r["elapsed_s"] for r in rows) / n
    return {
        "seed": seed,
        "temperature": temp,
        "strict_pass_count": sp,
        "strict_pass_pct": round(100.0 * sp / n, 2),
        "core_12": core_sp,
        "compound_24": comp_sp,
        "mean_partial": round(mp, 4),
        "truncated_count": tr,
        "mean_reasoning_chars": round(mr, 1),
        "mean_elapsed_s": round(me, 2),
        "rows": rows,
    }


def load_seed42_summary() -> dict[str, Any]:
    raw = json.loads((RESULTS_DIR / "grpo_v2_ep2_appsec36_raw.json").read_text(encoding="utf-8"))
    rep = json.loads((RESULTS_DIR / "milestone2c_grpo_v2_ep2_report.json").read_text(encoding="utf-8"))["sft_appsec"]
    me = sum(r.get("elapsed_s", 0.0) for r in raw) / len(raw)
    sp = sum(1 for r in rep if r["strict_pass"])
    core_sp = sum(1 for r in rep if not r["is_unseen_compound"] and r["strict_pass"])
    comp_sp = sum(1 for r in rep if r["is_unseen_compound"] and r["strict_pass"])
    mp = sum(r["partial_score"] for r in rep) / len(rep)
    tr = sum(1 for r in rep if r["truncated"])
    mr = sum(r["reasoning_len"] for r in rep) / len(rep)
    return {
        "seed": 42,
        "temperature": 0.0,
        "strict_pass_count": sp,
        "strict_pass_pct": round(100.0 * sp / len(rep), 2),
        "core_12": core_sp,
        "compound_24": comp_sp,
        "mean_partial": round(mp, 4),
        "truncated_count": tr,
        "mean_reasoning_chars": round(mr, 1),
        "mean_elapsed_s": round(me, 2),
        "rows": rep,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--model", default="inkling-2-mini")
    args = parser.parse_args()

    app_items = json.loads((DATA_DIR / "appsec_eval_36.json").read_text(encoding="utf-8"))
    s42 = load_seed42_summary()
    s43 = run_appsec_repeat(args.url, args.model, app_items, seed=43, temp=0.2)
    s44 = run_appsec_repeat(args.url, args.model, app_items, seed=44, temp=0.2)

    runs = [s42, s43, s44]
    def _ms(vals: list[float]) -> dict[str, float]:
        return {
            "mean": round(statistics.mean(vals), 4),
            "std": round(statistics.stdev(vals), 4) if len(vals) > 1 else 0.0,
        }

    repeats_out = {
        "model": "grpo_v2_ep2",
        "runs": [{k: v for k, v in r.items() if k != "rows"} for r in runs],
        "aggregate_3_repeats": {
            "strict_pass_pct": _ms([r["strict_pass_pct"] for r in runs]),
            "strict_pass_count": _ms([float(r["strict_pass_count"]) for r in runs]),
            "mean_partial": _ms([r["mean_partial"] for r in runs]),
            "truncated_count": _ms([float(r["truncated_count"]) for r in runs]),
            "mean_reasoning_chars": _ms([r["mean_reasoning_chars"] for r in runs]),
            "mean_elapsed_s": _ms([r["mean_elapsed_s"] for r in runs]),
        },
        "detailed_runs": runs,
    }
    out_rep = RESULTS_DIR / "grpo_v2_ep2_repeats.json"
    out_rep.write_text(json.dumps(repeats_out, indent=2), encoding="utf-8")
    print("3-repeat aggregate:", json.dumps(repeats_out["aggregate_3_repeats"]), flush=True)

    tool_rows = []
    for i, task in enumerate(t3.TASKS, 1):
        res = rs.run_track3_item(args.url, args.model, task, temp=0.0, seed=42)
        tool_rows.append(res)
        print(
            f"[TOOL {i:2d}/{len(t3.TASKS)}] {task['id']} | pass={res['strict_pass']} "
            f"turns={res['turns_used']} t={res['elapsed_s']}s",
            flush=True,
        )
    tool_pass = sum(1 for r in tool_rows if r["strict_pass"])
    tools_out = {
        "model": "grpo_v2_ep2",
        "strict_pass": tool_pass,
        "total": len(tool_rows),
        "pass_pct": round(100.0 * tool_pass / len(tool_rows), 2),
        "mean_elapsed_s": round(sum(r["elapsed_s"] for r in tool_rows) / len(tool_rows), 2),
        "rows": tool_rows,
    }
    out_tools = RESULTS_DIR / "grpo_v2_ep2_tools12.json"
    out_tools.write_text(json.dumps(tools_out, indent=2), encoding="utf-8")
    print(f"Tool-Use retention: {tool_pass}/{len(tool_rows)} ({tools_out['pass_pct']}%)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
