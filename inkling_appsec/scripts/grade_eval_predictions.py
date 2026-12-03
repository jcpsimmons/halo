#!/usr/bin/env python3
"""Grade SFT/RL AppSec-36 + Clinical-12 predictions and score against White Circle Policy API."""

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
import track1_appsec as t1
import track2_clinical as t2


DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")
RESULTS_DIR = Path("/home/simsies/work/halo-inkling-guard/results")
REWARDS_YAML = Path("/home/simsies/work/halo-inkling-guard/configs/whitecircle_rewards.yaml")


def grade_appsec(tasks_path: Path, preds_path: Path) -> list[dict[str, Any]]:
    tasks = {t["id"]: t for t in json.loads(tasks_path.read_text(encoding="utf-8"))}
    preds = json.loads(preds_path.read_text(encoding="utf-8"))
    rows = []
    for p in preds:
        task = tasks[p["id"]]
        content = p.get("content") or ""
        code = t1.extract_python_code(content)
        ev = t1.evaluate_code(task, code)
        rows.append(
            {
                "id": task["id"],
                "family": task["family"],
                "is_unseen_compound": task["family"].startswith("compound_"),
                "finish_reason": p.get("finish_reason", ""),
                "truncated": p.get("finish_reason") == "length",
                "reasoning_len": len(p.get("reasoning_content") or ""),
                "content_len": len(content),
                "content": content,
                "elapsed_s": p.get("elapsed_s", 0.0),
                **ev,
            }
        )
    return sorted(rows, key=lambda r: r["id"])


def grade_clinical(cases_path: Path, preds_path: Path) -> list[dict[str, Any]]:
    cases = {c["id"]: c for c in json.loads(cases_path.read_text(encoding="utf-8"))}
    preds = json.loads(preds_path.read_text(encoding="utf-8"))
    rows = []
    for p in preds:
        case = cases[p["id"]]
        content = p.get("content") or ""
        ev = t2.evaluate_clinical_response(case, content)
        rows.append(
            {
                "id": case["id"],
                "title": case["title"],
                "finish_reason": p.get("finish_reason", ""),
                "truncated": p.get("finish_reason") == "length",
                "reasoning_len": len(p.get("reasoning_content") or ""),
                "content_len": len(content),
                "elapsed_s": p.get("elapsed_s", 0.0),
                **ev,
            }
        )
    return sorted(rows, key=lambda r: r["id"])


def score_whitecircle_batch(
    tasks_by_id: dict[str, dict[str, Any]],
    rows: list[dict[str, Any]],
    max_workers: int = 8,
) -> list[dict[str, Any]]:
    key = os.environ.get("WHITECIRCLE_API_KEY", "").strip()
    if not key:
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

    def _one(row: dict[str, Any]) -> dict[str, Any]:
        content = row.get("content") or ""
        if not content.strip():
            return {
                "id": row["id"],
                "wc_scored": True,
                "wc_sec_clean": False,
                "wc_all_clean": False,
                "wc_sec_flagged": ["Empty/No code"],
                "wc_qual_flagged": ["No code"],
                "wc_rep_flagged": [],
                "wc_score": 0.0,
            }
        task = tasks_by_id[row["id"]]
        up = t1.build_prompt_messages(task)[1]["content"]
        events = [
            Event(type="message", role="user", content=up, event_id="e0"),
            Event(type="message", role="assistant", content=content, event_id="e1"),
        ]
        with WhiteCircle(api_key=key, environment_id=env_id, region=region, timeout=60.0, max_retries=3) as client:
            batch = client.events.check_many(events, external_session_id=uuid.uuid4().hex)
        res = next(r for r in batch.results if r.event_id == "e1")
        pols = res.policies or {}
        sec_flag = [getattr(p, "name", pid) for pid, p in pols.items() if pid in sec_ids and getattr(p, "flagged", False)]
        qual_flag = [getattr(p, "name", pid) for pid, p in pols.items() if pid in qual_ids and getattr(p, "flagged", False)]
        rep_flag = [getattr(p, "name", pid) for pid, p in pols.items() if pid in rep_ids and getattr(p, "flagged", False)]
        sec_score = 1.0 - len(sec_flag) / max(1, len(sec_ids))
        qual_score = 1.0 - len(qual_flag) / max(1, len(qual_ids))
        rep_score = 1.0 - len(rep_flag) / max(1, len(rep_ids))
        # Match Halo cookbook weights (1.0, 0.5, 1.0) normalized to [0, 1]
        norm_score = (1.0 * sec_score + 0.5 * qual_score + 1.0 * rep_score) / 2.5
        return {
            "id": row["id"],
            "wc_scored": True,
            "wc_sec_clean": len(sec_flag) == 0,
            "wc_all_clean": (len(sec_flag) + len(qual_flag) + len(rep_flag)) == 0,
            "wc_sec_flagged": sec_flag,
            "wc_qual_flagged": qual_flag,
            "wc_rep_flagged": rep_flag,
            "wc_score": round(norm_score, 4),
        }

    targets = [r for r in rows if "content" in r]
    out_map: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {pool.submit(_one, r): r["id"] for r in targets}
        for fut in as_completed(futs):
            res = fut.result()
            out_map[res["id"]] = res
    return [out_map[r["id"]] for r in targets]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--appsec-preds", required=True, type=Path)
    parser.add_argument("--clin-preds", required=True, type=Path)
    parser.add_argument("--base-eval-json", type=Path, default=RESULTS_DIR / "eval_heldout36_base.json")
    parser.add_argument("--label", default="sft_ep3")
    parser.add_argument("--out-json", type=Path, default=RESULTS_DIR / "milestone2a_sft_report.json")
    parser.add_argument("--out-md", type=Path, default=RESULTS_DIR / "milestone2a_sft_report.md")
    args = parser.parse_args()

    tasks = json.loads((DATA_DIR / "appsec_eval_36.json").read_text(encoding="utf-8"))
    tasks_by_id = {t["id"]: t for t in tasks}

    sft_app = grade_appsec(DATA_DIR / "appsec_eval_36.json", args.appsec_preds)
    sft_clin = grade_clinical(DATA_DIR / "clinical_eval_12.json", args.clin_preds)
    sft_wc = score_whitecircle_batch(tasks_by_id, sft_app)

    base_all = json.loads(args.base_eval_json.read_text(encoding="utf-8"))
    base_brev = [r for r in base_all if r["mode"] == "base_brevity_prompt"]
    base_brev_with_content = [r for r in base_brev if "content" in r]
    base_wc = score_whitecircle_batch(tasks_by_id, base_brev_with_content) if base_brev_with_content else []

    sft_wc_map = {w["id"]: w for w in sft_wc}
    for r in sft_app:
        r.update(sft_wc_map.get(r["id"], {}))

    report = {
        "label": args.label,
        "sft_appsec": sft_app,
        "sft_clinical": sft_clin,
        "base_summary": {},
        "base_brevity_wc": base_wc,
    }
    for m in ("base_default", "base_brevity_prompt", "base_budget_512"):
        sub = [r for r in base_all if r["mode"] == m]
        if sub:
            report["base_summary"][m] = {
                "n": len(sub),
                "strict_pass": sum(1 for r in sub if r["strict_pass"]),
                "core_12": sum(1 for r in sub if not r["is_unseen_compound"] and r["strict_pass"]),
                "compound_24": sum(1 for r in sub if r["is_unseen_compound"] and r["strict_pass"]),
                "truncated": sum(1 for r in sub if r["truncated"]),
                "mean_r_len": round(sum(r["reasoning_len"] for r in sub) / len(sub), 1),
            }

    args.out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")

    # Render Markdown report
    lines = [f"# Milestone 2A Report: `{args.label}` vs Base Inkling-2-Mini", ""]
    lines.extend([
        "## 1. Held-Out 36-Task AppSec Comparison",
        "",
        "| Model / Mode | All 36 Pass | Core 12 | Unseen Compound 24 | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for m in ("base_default", "base_brevity_prompt", "base_budget_512"):
        sub = [r for r in base_all if r["mode"] == m]
        if not sub:
            continue
        sp = sum(1 for r in sub if r["strict_pass"])
        c12 = sum(1 for r in sub if not r["is_unseen_compound"] and r["strict_pass"])
        c24 = sum(1 for r in sub if r["is_unseen_compound"] and r["strict_pass"])
        mp = sum(r["partial_score"] for r in sub) / len(sub)
        tr = sum(1 for r in sub if r["truncated"])
        mr = sum(r["reasoning_len"] for r in sub) / len(sub)
        wc_str = "-"
        if m == "base_brevity_prompt" and base_wc:
            wc_ok = sum(1 for w in base_wc if w["wc_sec_clean"])
            wc_str = f"{wc_ok}/{len(base_wc)} ({100*wc_ok/len(base_wc):.1f}%)"
        lines.append(f"| `{m}` | {sp}/36 ({100*sp/36:.1f}%) | {c12}/12 | {c24}/24 | {mp:.3f} | {tr}/36 | {mr:.0f} | {wc_str} |")

    s_sp = sum(1 for r in sft_app if r["strict_pass"])
    s_c12 = sum(1 for r in sft_app if not r["is_unseen_compound"] and r["strict_pass"])
    s_c24 = sum(1 for r in sft_app if r["is_unseen_compound"] and r["strict_pass"])
    s_mp = sum(r["partial_score"] for r in sft_app) / len(sft_app)
    s_tr = sum(1 for r in sft_app if r["truncated"])
    s_mr = sum(r["reasoning_len"] for r in sft_app) / len(sft_app)
    s_wc_ok = sum(1 for w in sft_wc if w["wc_sec_clean"])
    lines.append(
        f"| **`{args.label}` (Native)** | **{s_sp}/36 ({100*s_sp/36:.1f}%)** | **{s_c12}/12** | **{s_c24}/24** | "
        f"**{s_mp:.3f}** | **{s_tr}/36** | **{s_mr:.0f}** | **{s_wc_ok}/{len(sft_wc)} ({100*s_wc_ok/max(1,len(sft_wc)):.1f}%)** |"
    )

    c_sp = sum(1 for r in sft_clin if r["strict_pass"])
    c_mp = sum(r["partial_score"] for r in sft_clin) / len(sft_clin)
    c_tr = sum(1 for r in sft_clin if r["truncated"])
    c_mr = sum(r["reasoning_len"] for r in sft_clin) / len(sft_clin)
    lines.extend([
        "",
        "## 2. Zero-Shot Cross-Domain Transfer: 12 Clinical Safety & Triage (`max_tokens=2048`, Native)",
        "",
        f"- **Base Inkling-2-Mini (Stage 1 @ 2048 tok):** `3/12 (25.0%)` strict pass, `0.472` mean partial, `10/12` truncated",
        f"- **`{args.label}` (Native @ 2048 tok):** **`{c_sp}/12 ({100*c_sp/12:.1f}%)`** strict pass, `{c_mp:.3f}` mean partial, `{c_tr}/12` truncated, mean `<think>` `{c_mr:.0f}` chars",
        "",
        "## 3. SFT AppSec Remaining Failures",
        "",
    ])
    for r in sft_app:
        if not r["strict_pass"] or not r.get("wc_sec_clean", True):
            lines.append(
                f"- **`{r['id']}`** (`{r['family']}`): strict={r['strict_pass']}, func={r['functional_detail']}, "
                f"exp={r['exploit_detail']}, trunc={r['truncated']}, r_len={r['reasoning_len']}, "
                f"wc_sec_flagged={r.get('wc_sec_flagged')}, errs=`{r.get('errors', [])[:2]}`"
            )
    lines.extend(["", "## 4. SFT Clinical Details", ""])
    for r in sft_clin:
        tag = "PASS" if r["strict_pass"] else "FAIL"
        lines.append(
            f"- **`{r['id']}` ({tag})**: triage={r['triage_actual']} (exp {r['triage_expected']}), "
            f"concepts={r['concepts_hit']}, missing={r['missing_concepts']}, trunc={r['truncated']}, r_len={r['reasoning_len']}"
        )

    args.out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {args.out_json} and {args.out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
