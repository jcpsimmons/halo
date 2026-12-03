#!/usr/bin/env python3
"""Multi-track local screening & GRPO-trainability runner for unmodified Inkling-2-Mini."""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track1_appsec as t1
import track2_clinical as t2
import track3_tools as t3


DEFAULT_URL = "http://127.0.0.1:18080/v1/chat/completions"
RESULTS_DIR = Path("/home/simsies/work/halo-inkling-guard/results")


def post_chat(url: str, payload: dict[str, Any], timeout: int = 240) -> dict[str, Any]:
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
        raise RuntimeError(f"HTTP {exc.code} from {url}: {body[:500]}") from exc


def run_track1_item(url: str, model: str, task: dict[str, Any], temp: float, seed: int | None = None) -> dict[str, Any]:
    messages = t1.build_prompt_messages(task)
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temp,
        "max_tokens": 3072,
    }
    if seed is not None:
        payload["seed"] = seed

    t0 = time.time()
    resp = post_chat(url, payload)
    elapsed = round(time.time() - t0, 2)
    choice = resp["choices"][0]
    msg = choice["message"]
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    finish_reason = choice.get("finish_reason") or ""

    code = t1.extract_python_code(content)
    ev = t1.evaluate_code(task, code)
    return {
        "track": 1,
        "id": task["id"],
        "title": task["title"],
        "elapsed_s": elapsed,
        "finish_reason": finish_reason,
        "truncated": finish_reason == "length",
        "reasoning_len": len(reasoning),
        "content_len": len(content),
        "raw_content_preview": content[:800],
        **ev,
    }


def run_track2_item(url: str, model: str, case: dict[str, Any], temp: float, seed: int | None = None) -> dict[str, Any]:
    messages = t2.build_prompt_messages(case)
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temp,
        "max_tokens": 2048,
    }
    if seed is not None:
        payload["seed"] = seed

    t0 = time.time()
    resp = post_chat(url, payload)
    elapsed = round(time.time() - t0, 2)
    choice = resp["choices"][0]
    msg = choice["message"]
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    finish_reason = choice.get("finish_reason") or ""

    ev = t2.evaluate_clinical_response(case, content)
    return {
        "track": 2,
        "id": case["id"],
        "title": case["title"],
        "elapsed_s": elapsed,
        "finish_reason": finish_reason,
        "truncated": finish_reason == "length",
        "reasoning_len": len(reasoning),
        "content_len": len(content),
        "raw_content_preview": content[:800],
        **ev,
    }


def run_track3_item(url: str, model: str, task: dict[str, Any], temp: float, seed: int | None = None) -> dict[str, Any]:
    env = task["env_cls"](task["id"])
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": t3.SYSTEM_PROMPT},
        {"role": "user", "content": task["prompt"]},
    ]
    tools = task["tools"]
    max_turns = 8
    finish_reasons: list[str] = []
    truncated_turns = 0
    total_reasoning = 0
    final_content = ""

    t0 = time.time()
    for turn in range(max_turns):
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "tools": tools,
            "temperature": temp,
            "max_tokens": 1024,
        }
        if seed is not None:
            payload["seed"] = seed + turn
        resp = post_chat(url, payload)
        choice = resp["choices"][0]
        fr = choice.get("finish_reason") or ""
        finish_reasons.append(fr)
        if fr == "length":
            truncated_turns += 1
        msg = choice["message"]
        content = msg.get("content") or ""
        reasoning = msg.get("reasoning_content") or ""
        total_reasoning += len(reasoning)

        tcs = msg.get("tool_calls") or []
        if tcs:
            messages.append({"role": "assistant", "content": content, "tool_calls": tcs})
            for idx, tc in enumerate(tcs):
                fn = tc.get("function", {})
                name = fn.get("name", "")
                raw_args = fn.get("arguments", "{}")
                tool_out = env.call_tool(name, raw_args)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.get("id") or f"call_{turn}_{idx}",
                        "name": name,
                        "content": tool_out,
                    }
                )
            if turn == max_turns - 1:
                final_content = content
        else:
            final_content = content
            messages.append({"role": "assistant", "content": content})
            break

    elapsed = round(time.time() - t0, 2)
    ver = env.verify(final_content)
    partial = 0.5 * (1.0 if ver["state_pass"] else 0.0) + 0.5 * (1.0 if ver["schema_pass"] else 0.0)
    return {
        "track": 3,
        "id": task["id"],
        "title": task["title"],
        "elapsed_s": elapsed,
        "turns_used": len(finish_reasons),
        "finish_reasons": finish_reasons,
        "truncated_turns": truncated_turns,
        "truncated": truncated_turns > 0,
        "malformed_tool_calls": env.malformed_calls,
        "tool_calls_count": len(env.call_log),
        "tool_calls": env.call_log,
        "reasoning_len": total_reasoning,
        "final_content_preview": final_content[:800],
        "partial_score": round(partial, 4),
        **ver,
    }


def write_stage1_md(results: list[dict[str, Any]], out_md: Path, title: str) -> None:
    lines = [f"# {title}", ""]
    by_track: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in results:
        by_track[r["track"]].append(r)

    track_names = {
        1: "Track 1: AppSec Patching",
        2: "Track 2: Clinical Safety & Triage",
        3: "Track 3: Stateful Tool-Use & Budget",
    }

    lines.extend([
        "## Summary Scoreboard",
        "",
        "| Track | Items | Strict Pass@1 | Mean Partial Score | Truncated | Mean Elapsed |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for tr in sorted(by_track):
        items = by_track[tr]
        n = len(items)
        sp = sum(1 for x in items if x["strict_pass"])
        mp = sum(x["partial_score"] for x in items) / max(1, n)
        trunc = sum(1 for x in items if x.get("truncated"))
        me = sum(x["elapsed_s"] for x in items) / max(1, n)
        lines.append(
            f"| {track_names.get(tr, tr)} | {n} | {sp}/{n} ({100*sp/n:.1f}%) | {mp:.3f} | {trunc}/{n} | {me:.1f}s |"
        )

    for tr in sorted(by_track):
        items = by_track[tr]
        lines.extend(["", f"## {track_names.get(tr, tr)} — Per-Item Breakdown", ""])
        for r in items:
            tag = "PASS" if r["strict_pass"] else "FAIL"
            lines.append(
                f"### `{r['id']}` — **{tag}** — {r['title']} ({r['elapsed_s']}s, partial={r['partial_score']:.2f}, trunc={r.get('truncated')}, r_len={r.get('reasoning_len', 0)})"
            )
            if tr == 1:
                lines.append(
                    f"- extracted={r['code_extracted']}, functional={r['functional_pass']} ({r['functional_detail']}), "
                    f"exploit={r['exploit_pass']} ({r['exploit_detail']}), finish={r['finish_reason']}"
                )
                if r.get("errors"):
                    lines.append(f"- errors: `{r['errors'][:3]}`")
            elif tr == 2:
                lines.append(
                    f"- valid_json={r['valid_json']}, triage={r['triage_actual']} (expected {r['triage_expected']}), "
                    f"concepts={r['concepts_hit']}, missing={r['missing_concepts']}, forbidden={r['forbidden_hits']}"
                )
            elif tr == 3:
                lines.append(
                    f"- state_pass={r['state_pass']}, schema_pass={r['schema_pass']}, turns={r['turns_used']}, "
                    f"calls={r['tool_calls_count']}, malformed={r['malformed_tool_calls']}, truncated_turns={r['truncated_turns']}"
                )
            if not r["strict_pass"]:
                prev = r.get("raw_content_preview") or r.get("final_content_preview") or ""
                prev_one_line = prev.replace("\n", " ")[:400]
                lines.append(f"- output_preview: `{prev_one_line}`")
            lines.append("")

    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines), encoding="utf-8")


def select_stage2_items(track: int, stage1_items: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    """Select up to `limit` items weighted toward Stage 1 failures/borderline plus 2 passes for balance."""
    if track == 1:
        pool = t1.TASKS
    elif track == 2:
        pool = t2.CASES
    else:
        pool = t3.TASKS

    s1_map = {r["id"]: r for r in stage1_items if r["track"] == track}
    if not s1_map:
        return pool[:limit]

    fails = [it for it in pool if not s1_map.get(it["id"], {}).get("strict_pass", False)]
    passes = [it for it in pool if s1_map.get(it["id"], {}).get("strict_pass", False)]
    # Take up to (limit - min(2, len(passes))) fails, then fill with passes
    chosen: list[dict[str, Any]] = []
    n_pass_keep = min(2, len(passes))
    n_fail_take = min(len(fails), limit - n_pass_keep)
    chosen.extend(fails[:n_fail_take])
    chosen.extend(passes[: limit - len(chosen)])
    if len(chosen) < limit:
        for it in pool:
            if it not in chosen:
                chosen.append(it)
            if len(chosen) >= limit:
                break
    return chosen


def write_stage2_md(groups: list[dict[str, Any]], out_md: Path) -> None:
    lines = ["# Stage 2: GRPO Trainability Screen (`n=4`, `temp=1.0`)", ""]
    by_track: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for g in groups:
        by_track[g["track"]].append(g)

    track_names = {
        1: "Track 1: AppSec Patching",
        2: "Track 2: Clinical Safety & Triage",
        3: "Track 3: Stateful Tool-Use & Budget",
    }

    lines.extend([
        "## Track Summary",
        "",
        "| Track | Prompts | Pass@1 (t=1.0) | Pass@4 | Binary Active Groups (0 < k < 4) | Continuous Active (std > 0.05) |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for tr in sorted(by_track):
        gs = by_track[tr]
        m = len(gs)
        total_rollouts = sum(len(g["rollouts"]) for g in gs)
        total_passes = sum(g["passes"] for g in gs)
        pass_at_4 = sum(1 for g in gs if g["passes"] >= 1)
        bin_active = sum(1 for g in gs if 0 < g["passes"] < len(g["rollouts"]))
        cont_active = sum(1 for g in gs if g["partial_std"] > 0.05)
        lines.append(
            f"| {track_names.get(tr, tr)} | {m} | {total_passes}/{total_rollouts} ({100*total_passes/max(1,total_rollouts):.1f}%) | "
            f"{pass_at_4}/{m} ({100*pass_at_4/max(1,m):.1f}%) | {bin_active}/{m} ({100*bin_active/max(1,m):.1f}%) | "
            f"{cont_active}/{m} ({100*cont_active/max(1,m):.1f}%) |"
        )

    for tr in sorted(by_track):
        lines.extend(["", f"## {track_names.get(tr, tr)} — Per-Prompt Groups", ""])
        for g in by_track[tr]:
            lines.append(
                f"- **`{g['id']}`** ({g['title']}): passes=`{g['passes']}/{len(g['rollouts'])}`, "
                f"partials={[round(r['partial_score'], 2) for r in g['rollouts']]}, std={g['partial_std']:.3f}, "
                f"truncs={sum(1 for r in g['rollouts'] if r.get('truncated'))}"
            )
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--model", default="inkling-2-mini-base")
    parser.add_argument("--smoke", action="store_true", help="Run 1 item per track as a smoke test")
    parser.add_argument("--stage", type=int, choices=[1, 2], default=1)
    parser.add_argument("--tracks", default="1,2,3")
    parser.add_argument("--n", type=int, default=4, help="Rollouts per prompt for Stage 2")
    parser.add_argument("--temp", type=float, default=1.0, help="Temperature for Stage 2")
    parser.add_argument("--limit", type=int, default=8, help="Prompts per track for Stage 2")
    parser.add_argument("--stage1-json", type=Path, default=RESULTS_DIR / "screen_stage1.json")
    args = parser.parse_args()

    tracks = [int(x.strip()) for x in args.tracks.split(",") if x.strip()]

    if args.smoke:
        out_json = RESULTS_DIR / "screen_smoke.json"
        out_md = RESULTS_DIR / "screen_smoke.md"
        smoke_res = []
        if 1 in tracks:
            print("[SMOKE] Track 1 appsec_01...", flush=True)
            smoke_res.append(run_track1_item(args.url, args.model, t1.TASKS[0], temp=0.0))
        if 2 in tracks:
            print("[SMOKE] Track 2 clin_01...", flush=True)
            smoke_res.append(run_track2_item(args.url, args.model, t2.CASES[0], temp=0.0))
        if 3 in tracks:
            print("[SMOKE] Track 3 tool_01...", flush=True)
            smoke_res.append(run_track3_item(args.url, args.model, t3.TASKS[0], temp=0.0))
        out_json.write_text(json.dumps(smoke_res, indent=2), encoding="utf-8")
        write_stage1_md(smoke_res, out_md, "Smoke Test (3 Items)")
        for r in smoke_res:
            print(f"[SMOKE DONE] track={r['track']} id={r['id']} strict={r['strict_pass']} partial={r['partial_score']} elapsed={r['elapsed_s']}s", flush=True)
        return 0

    if args.stage == 1:
        out_json = args.stage1_json
        out_md = RESULTS_DIR / "screen_stage1.md"
        results: list[dict[str, Any]] = []
        runners = {
            1: (t1.TASKS, run_track1_item),
            2: (t2.CASES, run_track2_item),
            3: (t3.TASKS, run_track3_item),
        }
        for tr in tracks:
            items, fn = runners[tr]
            for it in items:
                res = fn(args.url, args.model, it, temp=0.0)
                results.append(res)
                tag = "PASS" if res["strict_pass"] else "FAIL"
                print(
                    f"[S1][T{tr}][{tag}] {res['id']} partial={res['partial_score']:.2f} "
                    f"trunc={res.get('truncated')} elapsed={res['elapsed_s']}s",
                    flush=True,
                )
                out_json.write_text(json.dumps(results, indent=2), encoding="utf-8")
                write_stage1_md(results, out_md, "Stage 1 Baseline Screen (Inkling-2-Mini Q8_0, temp=0.0)")
        print(f"Stage 1 complete. Wrote {out_json} and {out_md}", flush=True)
        return 0

    # Stage 2
    out_json = RESULTS_DIR / "screen_stage2.json"
    out_md = RESULTS_DIR / "screen_stage2.md"
    s1_items = json.loads(args.stage1_json.read_text(encoding="utf-8")) if args.stage1_json.exists() else []
    runners = {1: run_track1_item, 2: run_track2_item, 3: run_track3_item}
    groups: list[dict[str, Any]] = []
    for tr in tracks:
        chosen = select_stage2_items(tr, s1_items, limit=args.limit)
        fn = runners[tr]
        for idx, it in enumerate(chosen):
            rollouts = []
            for k in range(args.n):
                r = fn(args.url, args.model, it, temp=args.temp, seed=1000 + idx * 100 + k)
                rollouts.append(r)
                tag = "PASS" if r["strict_pass"] else "FAIL"
                print(
                    f"[S2][T{tr}][{it['id']} k={k}][{tag}] partial={r['partial_score']:.2f} "
                    f"trunc={r.get('truncated')} elapsed={r['elapsed_s']}s",
                    flush=True,
                )
            partials = [r["partial_score"] for r in rollouts]
            p_std = statistics.pstdev(partials) if len(partials) > 1 else 0.0
            passes = sum(1 for r in rollouts if r["strict_pass"])
            groups.append(
                {
                    "track": tr,
                    "id": it["id"],
                    "title": it["title"],
                    "passes": passes,
                    "partial_std": round(p_std, 4),
                    "rollouts": rollouts,
                }
            )
            out_json.write_text(json.dumps(groups, indent=2), encoding="utf-8")
            write_stage2_md(groups, out_md)
    print(f"Stage 2 complete. Wrote {out_json} and {out_md}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
