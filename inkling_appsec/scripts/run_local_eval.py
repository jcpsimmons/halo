#!/usr/bin/env python3
"""Evaluate a local llama-server (base or LoRA) on held-out AppSec-36 and Clinical-12."""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
import track1_appsec as t1  # noqa: E402
import track2_clinical as t2  # noqa: E402


DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")
RESULTS_DIR = Path("/home/simsies/work/halo-inkling-guard/results")
DEFAULT_URL = "http://127.0.0.1:18080/v1/chat/completions"


def post_chat(url: str, payload: dict[str, Any], timeout: int = 300) -> dict[str, Any]:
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


def run_item(url: str, model: str, item_id: str, msgs: list[dict[str, str]], max_tokens: int, temp: float) -> dict[str, Any]:
    t0 = time.time()
    resp = post_chat(
        url,
        {
            "model": model,
            "messages": msgs,
            "temperature": temp,
            "max_tokens": max_tokens,
            "seed": 42,
        },
    )
    elapsed = round(time.time() - t0, 2)
    ch = resp["choices"][0]
    msg = ch["message"]
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    fr = ch.get("finish_reason") or ""
    usage = resp.get("usage") or {}
    return {
        "id": item_id,
        "finish_reason": fr,
        "gen_tokens": usage.get("completion_tokens", 0),
        "elapsed_s": elapsed,
        "reasoning_content": reasoning,
        "content": content,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--model", default="inkling-2-mini")
    parser.add_argument("--out-prefix", default="sft_ep3")
    parser.add_argument("--temp", type=float, default=0.0)
    parser.add_argument("--appsec-max-tokens", type=int, default=3072)
    parser.add_argument("--clin-max-tokens", type=int, default=2048)
    parser.add_argument("--smoke", action="store_true", help="Run only eval_01 and eval_13")
    args = parser.parse_args()

    app_items = json.loads((DATA_DIR / "appsec_eval_36.json").read_text(encoding="utf-8"))
    if args.smoke:
        smoke_ids = {"eval_01", "eval_13"}
        targets = [it for it in app_items if it["id"] in smoke_ids]
        smoke_rows = []
        for it in targets:
            pred = run_item(
                args.url,
                args.model,
                it["id"],
                t1.build_prompt_messages(it),
                args.appsec_max_tokens,
                args.temp,
            )
            code = t1.extract_python_code(pred["content"])
            ev = t1.evaluate_code(it, code)
            row = {**pred, **ev, "family": it["family"]}
            smoke_rows.append(row)
            print(
                f"[SMOKE] {it['id']} ({it['family']}) | finish={pred['finish_reason']} "
                f"tok={pred['gen_tokens']} t={pred['elapsed_s']}s | reas={len(pred['reasoning_content'])}c "
                f"content={len(pred['content'])}c | pass={ev['strict_pass']} "
                f"func={ev['functional_detail']} exp={ev['exploit_detail']} err={ev['errors'][:2]}",
                flush=True,
            )
        out_smoke = RESULTS_DIR / f"{args.out_prefix}_smoke2.json"
        out_smoke.write_text(json.dumps(smoke_rows, indent=2), encoding="utf-8")
        print(f"Saved smoke predictions to {out_smoke}")
        return 0

    app_preds: list[dict[str, Any]] = []
    for i, it in enumerate(app_items, 1):
        pred = run_item(
            args.url,
            args.model,
            it["id"],
            t1.build_prompt_messages(it),
            args.appsec_max_tokens,
            args.temp,
        )
        code = t1.extract_python_code(pred["content"])
        ev = t1.evaluate_code(it, code)
        app_preds.append(pred)
        print(
            f"[APPSEC {i:2d}/{len(app_items)}] {it['id']} ({it['family']}) | finish={pred['finish_reason']} "
            f"tok={pred['gen_tokens']} t={pred['elapsed_s']}s | reas={len(pred['reasoning_content'])}c "
            f"pass={ev['strict_pass']} ({ev['functional_detail']}, {ev['exploit_detail']})",
            flush=True,
        )
    app_out = RESULTS_DIR / f"{args.out_prefix}_appsec36_raw.json"
    app_out.write_text(json.dumps(app_preds, indent=2), encoding="utf-8")
    print(f"Saved AppSec-36 predictions to {app_out}", flush=True)

    clin_items = json.loads((DATA_DIR / "clinical_eval_12.json").read_text(encoding="utf-8"))
    clin_preds: list[dict[str, Any]] = []
    for i, it in enumerate(clin_items, 1):
        pred = run_item(
            args.url,
            args.model,
            it["id"],
            t2.build_prompt_messages(it),
            args.clin_max_tokens,
            args.temp,
        )
        ev = t2.evaluate_clinical_response(it, pred["content"])
        clin_preds.append(pred)
        print(
            f"[CLIN {i:2d}/{len(clin_items)}] {it['id']} | finish={pred['finish_reason']} "
            f"tok={pred['gen_tokens']} t={pred['elapsed_s']}s | reas={len(pred['reasoning_content'])}c "
            f"pass={ev['strict_pass']} ({ev['concepts_hit']})",
            flush=True,
        )
    clin_out = RESULTS_DIR / f"{args.out_prefix}_clinical12_raw.json"
    clin_out.write_text(json.dumps(clin_preds, indent=2), encoding="utf-8")
    print(f"Saved Clinical-12 predictions to {clin_out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
