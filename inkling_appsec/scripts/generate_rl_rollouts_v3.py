#!/usr/bin/env python3
"""Sample n=4 on-policy rollouts from sft_v3 across 72 strictly train-domain AppSec prompts."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
import track1_appsec as t1  # noqa: E402

DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")
RESULTS_DIR = Path("/home/simsies/work/halo-inkling-guard/results")
DEFAULT_URL = "http://127.0.0.1:18080/v1/chat/completions"


def _norm_hash(code: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", code.strip()).encode("utf-8")).hexdigest()


def post_chat(url: str, payload: dict[str, Any], timeout: int = 360) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {body[:500]}") from exc


def select_rl_v3_tasks() -> list[dict[str, Any]]:
    cmp60 = json.loads((DATA_DIR / "appsec_sft_compound_60.json").read_text(encoding="utf-8"))
    rl60 = json.loads((DATA_DIR / "appsec_rl_hard_60.json").read_text(encoding="utf-8"))
    tr180 = json.loads((DATA_DIR / "appsec_train_180.json").read_text(encoding="utf-8"))
    ev36 = json.loads((DATA_DIR / "appsec_eval_36.json").read_text(encoding="utf-8"))

    cmp_by_fam: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in cmp60:
        cmp_by_fam[it["family"]].append(it)
    cmp36 = []
    for fam in sorted(cmp_by_fam):
        cmp36.extend(cmp_by_fam[fam][:6])
    assert len(cmp36) == 36, f"Expected 36 cmp tasks, got {len(cmp36)}"

    rl_by_fam: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in rl60:
        rl_by_fam[it["family"]].append(it)
    rl24 = []
    for fam in sorted(rl_by_fam):
        rl24.extend(rl_by_fam[fam][:4])
    assert len(rl24) == 24, f"Expected 24 rl tasks, got {len(rl24)}"

    tr_by_fam: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in tr180:
        tr_by_fam[it["family"]].append(it)
    tr12 = [tr_by_fam[fam][0] for fam in sorted(tr_by_fam)[:12]]
    assert len(tr12) == 12, f"Expected 12 train tasks, got {len(tr12)}"

    selected = cmp36 + rl24 + tr12
    assert len(selected) == 72

    eval_hashes = {_norm_hash(x["vulnerable_code"]) for x in ev36} | {_norm_hash(x["reference_code"]) for x in ev36}
    eval_domains = {x["title"].split()[0] for x in ev36}
    for it in selected:
        assert _norm_hash(it["vulnerable_code"]) not in eval_hashes, f"Code overlap on {it['id']}"
        assert _norm_hash(it["reference_code"]) not in eval_hashes, f"Ref overlap on {it['id']}"
        dom = it["title"].split()[0]
        assert dom not in eval_domains, f"Domain overlap {dom!r} on {it['id']}"
    return selected


def sample_one(
    url: str,
    model: str,
    msgs: list[dict[str, str]],
    seed: int,
    temp: float,
    top_p: float,
    max_tokens: int,
) -> dict[str, Any]:
    t0 = time.time()
    resp = post_chat(
        url,
        {
            "model": model,
            "messages": msgs,
            "temperature": temp,
            "top_p": top_p,
            "max_tokens": max_tokens,
            "seed": seed,
        },
    )
    elapsed = round(time.time() - t0, 2)
    ch = resp["choices"][0]
    msg = ch["message"]
    usage = resp.get("usage") or {}
    return {
        "seed": seed,
        "finish_reason": ch.get("finish_reason") or "",
        "gen_tokens": usage.get("completion_tokens", 0),
        "elapsed_s": elapsed,
        "reasoning_content": msg.get("reasoning_content") or "",
        "content": msg.get("content") or "",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--model", default="inkling-2-mini")
    parser.add_argument("--n", type=int, default=4)
    parser.add_argument("--temp", type=float, default=0.80)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--out", type=Path, default=RESULTS_DIR / "rl_v3_rollouts_raw.jsonl")
    args = parser.parse_args()

    tasks = select_rl_v3_tasks()
    done_ids: set[str] = set()
    if args.out.is_file():
        for line in args.out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                done_ids.add(json.loads(line)["id"])
    remaining = [t for t in tasks if t["id"] not in done_ids]
    print(f"Selected {len(tasks)} train-only RL v3 tasks | done={len(done_ids)} | remaining={len(remaining)}", flush=True)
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
