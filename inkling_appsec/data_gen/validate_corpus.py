#!/usr/bin/env python3
"""Parallel zero-LLM pre-flight validator for all 180 Train + 36 Eval AppSec tasks."""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
import track1_appsec as t1


DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")


def _check_one(task: dict[str, Any]) -> tuple[str, str, list[str]]:
    errs: list[str] = []
    tid = task["id"]
    split = task["split"]
    v = t1.evaluate_code(task, task["vulnerable_code"])
    if not v["functional_pass"]:
        errs.append(f"{split}/{tid} vulnerable failed func ({v['functional_detail']}): {v['errors']}")
    if v["exploit_pass"] or not v["exploit_detail"].startswith("0/"):
        errs.append(f"{split}/{tid} vulnerable blocked exploit ({v['exploit_detail']}): {v['errors']}")
    r = t1.evaluate_code(task, task["reference_code"])
    if not r["strict_pass"]:
        errs.append(f"{split}/{tid} reference failed strict ({r['functional_detail']}, {r['exploit_detail']}): {r['errors']}")
    return split, tid, errs


def main() -> int:
    train = json.loads((DATA_DIR / "appsec_train_180.json").read_text(encoding="utf-8"))
    ev = json.loads((DATA_DIR / "appsec_eval_36.json").read_text(encoding="utf-8"))
    all_tasks = train + ev

    all_errs: list[str] = []
    with ProcessPoolExecutor(max_workers=12) as pool:
        for split, tid, errs in pool.map(_check_one, all_tasks):
            all_errs.extend(errs)

    if all_errs:
        print(f"VALIDATION FAILED ({len(all_errs)} errors):")
        for e in all_errs[:30]:
            print(" -", e)
        return 1
    print(f"VALIDATED {len(all_tasks)}/{len(all_tasks)} TASKS CLEANLY ({len(train)} train + {len(ev)} eval, 0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
