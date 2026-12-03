#!/usr/bin/env python3
"""Sample n=4 diverse rollouts across 24 targeted weak-family train prompts from grpo_v1.gguf."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/scripts")
import track1_appsec as t1  # noqa: E402
from generate_rl_rollouts import DEFAULT_URL, sample_one  # noqa: E402


DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")
RESULTS_DIR = Path("/home/simsies/work/halo-inkling-guard/results")
WEAK_FAMILIES = (
    "cmd_arg_inj",
    "crypto_secrets",
    "obj_pollution",
    "ssrf_fetch",
    "tar_extract",
    "token_verify",
    "xml_entity",
    "xss_redirect",
)


def select_targeted24() -> list[dict[str, Any]]:
    tr180 = json.loads((DATA_DIR / "appsec_train_180.json").read_text(encoding="utf-8"))
    ev36 = json.loads((DATA_DIR / "appsec_eval_36.json").read_text(encoding="utf-8"))
    prior_raw = RESULTS_DIR / "rl_rollouts_raw.jsonl"
    prior_ids = {json.loads(line)["id"] for line in prior_raw.read_text(encoding="utf-8").splitlines() if line.strip()}

    by_fam: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in tr180:
        by_fam[it["family"]].append(it)

    selected: list[dict[str, Any]] = []
    for fam in WEAK_FAMILIES:
        picked = by_fam[fam][2:5]
        assert len(picked) == 3, f"Expected 3 items in {fam}[2:5], got {len(picked)}"
        selected.extend(picked)
    assert len(selected) == 24

    def code_hash(s: str) -> str:
        return hashlib.sha256(s.strip().encode("utf-8")).hexdigest()

    eval_hashes = {code_hash(x["vulnerable_code"]) for x in ev36} | {code_hash(x["reference_code"]) for x in ev36}
    eval_domains = {x["title"].split()[0] for x in ev36}
    for it in selected:
        assert it["id"] not in prior_ids, f"ID overlap with rl_rollouts_raw.jsonl: {it['id']}"
        assert code_hash(it["vulnerable_code"]) not in eval_hashes, f"Code overlap on {it['id']}"
        assert code_hash(it["reference_code"]) not in eval_hashes, f"Ref code overlap on {it['id']}"
        dom = it["title"].split()[0]
        assert dom not in eval_domains, f"Domain overlap {dom!r} on {it['id']}"
    return selected


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--model", default="inkling-2-mini")
    parser.add_argument("--n", type=int, default=4)
    parser.add_argument("--temp", type=float, default=0.85)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--max-tokens", type=int, default=3072)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--out", type=Path, default=RESULTS_DIR / "rl_rollouts_targeted24.jsonl")
    args = parser.parse_args()

    tasks = select_targeted24()
    done_ids: set[str] = set()
    if args.out.is_file():
        for line in args.out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                done_ids.add(json.loads(line)["id"])
    remaining = [t for t in tasks if t["id"] not in done_ids]
    print(f"Selected {len(tasks)} targeted train tasks | done={len(done_ids)} | remaining={len(remaining)}", flush=True)
    if not remaining:
        return 0

    seeds = [201 + i for i in range(args.n)]
    lock = threading.Lock()
    completed = 0

    def process_task(task: dict[str, Any]) -> dict[str, Any]:
        msgs = t1.build_prompt_messages(task)
        rollouts = [
            sample_one(args.url, args.model, msgs, sd, args.temp, args.top_p, args.max_tokens)
            for sd in seeds
        ]
        return {
            "id": task["id"],
            "family": task["family"],
            "prompt": msgs,
            "rollouts": rollouts,
        }

    with args.out.open("a", encoding="utf-8") as fout, ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(process_task, t): t for t in remaining}
        for fut in as_completed(futs):
            row = fut.result()
            with lock:
                fout.write(json.dumps(row, ensure_ascii=False) + "\n")
                fout.flush()
                completed += 1
                stops = sum(1 for r in row["rollouts"] if r["finish_reason"] == "stop")
                avg_tok = sum(r["gen_tokens"] for r in row["rollouts"]) / max(1, len(row["rollouts"]))
                print(
                    f"[{completed:2d}/{len(remaining)}] {row['id']} ({row['family']}) | "
                    f"stops={stops}/{len(row['rollouts'])} avg_tok={avg_tok:.0f}",
                    flush=True,
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
