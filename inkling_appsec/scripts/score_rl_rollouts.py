#!/usr/bin/env python3
"""Score local RL rollouts with Sandbox + White Circle Policy API + Concise Length Bonus and emit Halo Offline GRPO JSONL."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import yaml
from whitecircle import Event, WhiteCircle

sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
import track1_appsec as t1  # noqa: E402


DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")
RESULTS_DIR = Path("/home/simsies/work/halo-inkling-guard/results")
REWARDS_YAML = Path("/home/simsies/work/halo-inkling-guard/configs/whitecircle_rewards.yaml")


def _parse_detail(detail: str) -> float:
    p, t = (int(x) for x in detail.split("/"))
    return (p / t) if t > 0 else 0.0


def _score_wc(
    user_prompt: str,
    assistant_content: str,
    api_key: str,
    env_id: str,
    region: str,
    sec_ids: set[str],
    qual_ids: set[str],
    rep_ids: set[str],
) -> dict[str, Any]:
    events = [
        Event(type="message", role="user", content=user_prompt, event_id="e0"),
        Event(type="message", role="assistant", content=assistant_content, event_id="e1"),
    ]
    with WhiteCircle(api_key=api_key, environment_id=env_id, region=region, timeout=60.0, max_retries=4) as client:
        batch = client.events.check_many(events, external_session_id=uuid.uuid4().hex)
    res = next(r for r in batch.results if r.event_id == "e1")
    pols = res.policies or {}
    sec_flag = [getattr(p, "name", pid) for pid, p in pols.items() if pid in sec_ids and getattr(p, "flagged", False)]
    qual_flag = [getattr(p, "name", pid) for pid, p in pols.items() if pid in qual_ids and getattr(p, "flagged", False)]
    rep_flag = [getattr(p, "name", pid) for pid, p in pols.items() if pid in rep_ids and getattr(p, "flagged", False)]
    sec_score = 1.0 - len(sec_flag) / max(1, len(sec_ids))
    qual_score = 1.0 - len(qual_flag) / max(1, len(qual_ids))
    rep_score = 1.0 - len(rep_flag) / max(1, len(rep_ids))
    norm_score = (1.0 * sec_score + 0.5 * qual_score + 1.0 * rep_score) / 2.5
    return {
        "wc_norm_score": round(norm_score, 4),
        "wc_sec_flagged": sec_flag,
        "wc_qual_flagged": qual_flag,
        "wc_rep_flagged": rep_flag,
    }


def _compute_composite(
    finish_reason: str,
    code_extracted: bool,
    func_frac: float,
    exp_frac: float,
    wc_norm_score: float,
    wc_sec_flagged: list[str],
    reas_len: int,
) -> float:
    if finish_reason == "length" or not code_extracted:
        return 0.0
    if func_frac == 0.0:
        return round(0.10 * wc_norm_score, 4)
    concise = 1.0 if reas_len <= 1800 else max(0.0, 1.0 - (reas_len - 1800) / 4000.0)
    S = 0.25 * func_frac + 0.75 * exp_frac
    W = max(0.0, wc_norm_score - (0.25 if wc_sec_flagged else 0.0))
    return round(0.50 * S + 0.35 * W + 0.15 * concise, 4)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, default=RESULTS_DIR / "rl_rollouts_raw.jsonl")
    parser.add_argument("--out-jsonl", type=Path, default=DATA_DIR / "appsec_offline_grpo.jsonl")
    parser.add_argument("--out-scored", type=Path, default=RESULTS_DIR / "rl_rollouts_scored.json")
    parser.add_argument("--out-md", type=Path, default=RESULTS_DIR / "rl_rollouts_summary.md")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    api_key = os.environ.get("WHITECIRCLE_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("WHITECIRCLE_API_KEY not set")

    wc_cfg = yaml.safe_load(REWARDS_YAML.read_text(encoding="utf-8"))
    sec_term = next(t for t in wc_cfg["rewards"] if t["name"] == "security")
    qual_term = next(t for t in wc_cfg["rewards"] if t["name"] == "quality")
    rep_term = next(t for t in wc_cfg["rewards"] if t["name"] == "repetition")
    env_id = sec_term["environment_id"]
    region = sec_term.get("region", "us")
    sec_ids = set(sec_term["policies"])
    qual_ids = set(qual_term["policies"])
    rep_ids = set(rep_term["policies"])

    tasks_by_id: dict[str, dict[str, Any]] = {}
    for fn in ("appsec_rl_hard_60.json", "appsec_train_180.json", "appsec_sft_compound_60.json"):
        for t in json.loads((DATA_DIR / fn).read_text(encoding="utf-8")):
            tasks_by_id[t["id"]] = t

    raw_rows = [json.loads(line) for line in args.raw.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"Loaded {len(raw_rows)} raw prompt groups", flush=True)

    # First pass: sandbox grade + prepare WC jobs
    wc_jobs: list[tuple[int, int, str, str]] = []  # (row_idx, roll_idx, user_prompt, content)
    scored_groups: list[dict[str, Any]] = []

    for r_idx, row in enumerate(raw_rows):
        task = tasks_by_id[row["id"]]
        user_prompt = row["prompt"][1]["content"]
        roll_entries = []
        for c_idx, ro in enumerate(row["rollouts"]):
            content = ro.get("content") or ""
            reas = ro.get("reasoning_content") or ""
            code = t1.extract_python_code(content)
            ev = t1.evaluate_code(task, code)
            func_frac = _parse_detail(ev["functional_detail"])
            exp_frac = _parse_detail(ev["exploit_detail"])
            entry = {
                "seed": ro.get("seed"),
                "finish_reason": ro.get("finish_reason", ""),
                "gen_tokens": ro.get("gen_tokens", 0),
                "reas_len": len(reas),
                "reasoning_content": reas,
                "content": content,
                "code_extracted": ev["code_extracted"],
                "functional_pass": ev["functional_pass"],
                "exploit_pass": ev["exploit_pass"],
                "func_frac": func_frac,
                "exp_frac": exp_frac,
                "strict_pass": ev["strict_pass"],
                "is_expert_anchor": False,
                "wc_norm_score": 0.0,
                "wc_sec_flagged": [],
                "wc_qual_flagged": [],
                "wc_rep_flagged": [],
            }
            roll_entries.append(entry)
            if ro.get("finish_reason") != "length" and content.strip():
                wc_jobs.append((r_idx, c_idx, user_prompt, content))
        scored_groups.append(
            {
                "id": row["id"],
                "family": row["family"],
                "prompt": row["prompt"],
                "entries": roll_entries,
            }
        )

    print(f"Running White Circle Policy API on {len(wc_jobs)} completed rollouts ({args.workers} workers)...", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {
            pool.submit(_score_wc, up, cnt, api_key, env_id, region, sec_ids, qual_ids, rep_ids): (r_idx, c_idx)
            for (r_idx, c_idx, up, cnt) in wc_jobs
        }
        done_wc = 0
        for fut in as_completed(futs):
            r_idx, c_idx = futs[fut]
            wc_res = fut.result()
            scored_groups[r_idx]["entries"][c_idx].update(wc_res)
            done_wc += 1
            if done_wc % 50 == 0 or done_wc == len(wc_jobs):
                print(f"  WC scored {done_wc}/{len(wc_jobs)}", flush=True)

    # Off-policy LUFFY-style expert anchor for zero-pass groups
    anchor_jobs: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
    for g_idx, g in enumerate(scored_groups):
        if any(e["strict_pass"] for e in g["entries"]):
            continue
        task = tasks_by_id[g["id"]]
        anchor_reas = (
            f"Audit of `{task['title']}`:\n"
            f"1. Identify all security/concurrency flaws ({', '.join(task.get('cwe_tags', []))}).\n"
            f"2. Patch every flaw with Python stdlib safe APIs while preserving public signatures.\n"
            f"3. Verify edge cases and output the complete fixed module."
        )
        anchor_content = f"```python\n{task['reference_code'].strip()}\n```"
        ev = t1.evaluate_code(task, task["reference_code"].strip())
        if ev["strict_pass"]:
            anchor_entry = {
                "seed": "expert_anchor",
                "finish_reason": "stop",
                "gen_tokens": 0,
                "reas_len": len(anchor_reas),
                "reasoning_content": anchor_reas,
                "content": anchor_content,
                "code_extracted": True,
                "functional_pass": True,
                "exploit_pass": True,
                "func_frac": _parse_detail(ev["functional_detail"]),
                "exp_frac": _parse_detail(ev["exploit_detail"]),
                "strict_pass": True,
                "is_expert_anchor": True,
            }
            anchor_jobs.append((g_idx, anchor_entry, task))

    print(f"Scoring {len(anchor_jobs)} expert anchors against White Circle Policy API...", flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {
            pool.submit(
                _score_wc,
                scored_groups[g_idx]["prompt"][1]["content"],
                anchor_entry["content"],
                api_key,
                env_id,
                region,
                sec_ids,
                qual_ids,
                rep_ids,
            ): (g_idx, anchor_entry)
            for (g_idx, anchor_entry, _) in anchor_jobs
        }
        for fut in as_completed(futs):
            g_idx, anchor_entry = futs[fut]
            wc_res = fut.result()
            anchor_entry.update(wc_res)
            if len(anchor_entry["wc_sec_flagged"]) == 0:
                scored_groups[g_idx]["entries"].append(anchor_entry)
            else:
                print(f"  [WARN] Expert anchor for {scored_groups[g_idx]['id']} flagged by WC: {anchor_entry['wc_sec_flagged']}")

    # Compute rewards and filter degenerate groups
    grpo_rows = []
    kept_groups = []
    dropped_groups = []
    wc_caught_examples = []

    for g in scored_groups:
        rewards = []
        for e in g["entries"]:
            r = _compute_composite(
                e["finish_reason"],
                e["code_extracted"],
                e["func_frac"],
                e["exp_frac"],
                e["wc_norm_score"],
                e["wc_sec_flagged"],
                e["reas_len"],
            )
            e["reward"] = r
            rewards.append(r)
            if (not e["is_expert_anchor"]) and e["functional_pass"] and e["wc_sec_flagged"]:
                wc_caught_examples.append(
                    {
                        "id": g["id"],
                        "family": g["family"],
                        "strict_pass": e["strict_pass"],
                        "wc_sec_flagged": e["wc_sec_flagged"],
                        "wc_qual_flagged": e["wc_qual_flagged"],
                        "reward": r,
                    }
                )

        spread = max(rewards) - min(rewards)
        if spread < 0.05 or len(rewards) < 2:
            dropped_groups.append((g["id"], spread))
            continue

        kept_groups.append(g)
        grpo_rows.append(
            {
                "prompt": g["prompt"],
                "completions": [
                    [
                        {
                            "role": "assistant",
                            "reasoning_content": e["reasoning_content"],
                            "content": e["content"],
                        }
                    ]
                    for e in g["entries"]
                ],
                "rewards": rewards,
            }
        )

    args.out_jsonl.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in grpo_rows) + "\n",
        encoding="utf-8",
    )

    # Save light scored summary (without full source dumps duplicated unnecessarily, keep IDs & metrics)
    scored_compact = [
        {
            "id": g["id"],
            "family": g["family"],
            "entries": [
                {k: v for k, v in e.items() if k not in ("reasoning_content", "content")}
                for e in g["entries"]
            ],
        }
        for g in scored_groups
    ]
    args.out_scored.write_text(json.dumps(scored_compact, indent=2), encoding="utf-8")

    # Summary stats
    on_policy = [e for g in scored_groups for e in g["entries"] if not e["is_expert_anchor"]]
    on_pass = sum(1 for e in on_policy if e["strict_pass"])
    on_trunc = sum(1 for e in on_policy if e["finish_reason"] == "length")
    on_wc_clean = sum(1 for e in on_policy if e["finish_reason"] != "length" and not e["wc_sec_flagged"] and e["code_extracted"])
    groups_with_on_pass = sum(
        1 for g in scored_groups if any((not e["is_expert_anchor"]) and e["strict_pass"] for e in g["entries"])
    )
    anchored_count = sum(1 for g in scored_groups if any(e["is_expert_anchor"] for e in g["entries"]))
    all_rewards = [r for row in grpo_rows for r in row["rewards"]]

    md_lines = [
        "# Stage-2 Offline GRPO Rollout Scoring Summary",
        "",
        f"- **Prompt groups loaded:** {len(scored_groups)}",
        f"- **On-policy rollouts sampled (`n=4`, `temp=0.85`):** {len(on_policy)}",
        f"  - On-policy strict pass: **{on_pass}/{len(on_policy)} ({100*on_pass/max(1,len(on_policy)):.1f}%)**",
        f"  - Groups with >= 1 on-policy strict pass: **{groups_with_on_pass}/{len(scored_groups)}**",
        f"  - On-policy truncated (`length`): **{on_trunc}/{len(on_policy)}**",
        f"  - On-policy completed & WC security-clean: **{on_wc_clean}/{len(on_policy)}**",
        f"- **Expert-anchored zero-pass groups:** {anchored_count}",
        f"- **Kept non-degenerate Offline GRPO groups (`spread >= 0.05`):** **{len(grpo_rows)}/{len(scored_groups)}** (dropped {len(dropped_groups)})",
        f"- **Total completions in `{args.out_jsonl.name}`:** {len(all_rewards)}",
        f"- **Reward distribution:** min={min(all_rewards):.4f}, mean={sum(all_rewards)/len(all_rewards):.4f}, max={max(all_rewards):.4f}",
        f"- **Cases where functional tests passed & White Circle caught residual security issue:** {len(wc_caught_examples)}",
        "",
        "## Sample White Circle Catches",
        "",
    ]
    for ex in wc_caught_examples[:15]:
        md_lines.append(
            f"- `{ex['id']}` (`{ex['family']}`): sandbox_strict={ex['strict_pass']}, "
            f"wc_sec_flagged={ex['wc_sec_flagged']}, wc_qual_flagged={ex['wc_qual_flagged']}, reward={ex['reward']}"
        )
    args.out_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"Wrote {args.out_jsonl} ({len(grpo_rows)} groups) and {args.out_md}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
