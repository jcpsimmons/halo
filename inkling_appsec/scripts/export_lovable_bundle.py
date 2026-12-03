#!/usr/bin/env python3
"""Export structured JSON data + build brief for Josh's Lovable interactive competition visualization."""

from __future__ import annotations

import ast
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path("/home/simsies/work/halo-inkling-guard")
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"


def _parse_modal_log(path: Path) -> list[dict[str, Any]]:
    rows = []
    if not path.is_file():
        return rows
    text = path.read_text(encoding="utf-8", errors="replace")
    step = 0
    for match in re.finditer(r"(\{'loss':[^\}\n]+\})", text):
        try:
            d = ast.literal_eval(match.group(1))
        except Exception:
            continue
        if "epoch" not in d:
            continue
        step += 1
        rec: dict[str, Any] = {
            "step": int(d.get("step", step)),
            "epoch": round(float(d.get("epoch", 0)), 4),
            "loss": round(float(d["loss"]), 5),
        }
        for k_in, k_out in (
            ("grad_norm", "grad_norm"),
            ("num_unmasked_output_tokens_seen", "unmasked_tokens"),
            ("positive/kl_mean", "pos_kl_mean"),
            ("negative/kl_mean", "neg_kl_mean"),
            ("positive/logps_mean", "pos_logps_mean"),
            ("negative/logps_mean", "neg_logps_mean"),
        ):
            if k_in in d:
                rec[k_out] = round(float(d[k_in]), 5)
        rows.append(rec)
    return rows


def _summarize_appsec_rows(rows: list[dict[str, Any]], elapsed_map: dict[str, float] | None = None) -> dict[str, Any]:
    n = len(rows)
    core = [r for r in rows if not r["is_unseen_compound"]]
    comp = [r for r in rows if r["is_unseen_compound"]]
    sp = sum(1 for r in rows if r["strict_pass"])
    core_sp = sum(1 for r in core if r["strict_pass"])
    comp_sp = sum(1 for r in comp if r["strict_pass"])
    mp = sum(r["partial_score"] for r in rows) / max(1, n)
    tr = sum(1 for r in rows if r["truncated"])
    mr = sum(r["reasoning_len"] for r in rows) / max(1, n)
    if elapsed_map:
        me = sum(elapsed_map.get(r["id"], 0.0) for r in rows) / max(1, n)
    else:
        me = sum(r.get("elapsed_s", 0.0) for r in rows) / max(1, n)
    wc_scored = [r for r in rows if r.get("wc_scored")]
    if wc_scored:
        wc_clean = sum(1 for r in wc_scored if r.get("wc_sec_clean"))
        wc_pct = round(100.0 * wc_clean / len(wc_scored), 1)
    else:
        wc_clean, wc_pct = 0, None
    return {
        "strict_pass": sp,
        "strict_total": n,
        "strict_pct": round(100.0 * sp / max(1, n), 1),
        "core_pass": core_sp,
        "core_total": len(core),
        "compound_pass": comp_sp,
        "compound_total": len(comp),
        "mean_partial": round(mp, 4),
        "truncated": tr,
        "truncated_pct": round(100.0 * tr / max(1, n), 1),
        "mean_think_chars": round(mr, 1),
        "mean_elapsed_s": round(me, 2),
        "wc_sec_clean": wc_clean,
        "wc_scored": len(wc_scored),
        "wc_sec_clean_pct": wc_pct,
    }


def _summarize_clin_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    sp = sum(1 for r in rows if r["strict_pass"])
    mp = sum(r["partial_score"] for r in rows) / max(1, n)
    tr = sum(1 for r in rows if r["truncated"])
    mr = sum(r["reasoning_len"] for r in rows) / max(1, n)
    return {
        "strict_pass": sp,
        "total": n,
        "strict_pct": round(100.0 * sp / max(1, n), 1),
        "mean_partial": round(mp, 4),
        "truncated": tr,
        "mean_think_chars": round(mr, 1),
    }


def main() -> int:
    base_rows = json.loads((RESULTS_DIR / "eval_heldout36_base.json").read_text(encoding="utf-8"))
    base_by_mode = defaultdict(list)
    for r in base_rows:
        base_by_mode[r["mode"]].append(r)

    s1_rows = json.loads((RESULTS_DIR / "screen_stage1.json").read_text(encoding="utf-8"))
    base_clin = sorted([r for r in s1_rows if str(r.get("id", "")).startswith("clin_")], key=lambda x: x["id"])

    reports = {
        "sft_v2": json.loads((RESULTS_DIR / "milestone2a_sft_report.json").read_text(encoding="utf-8")),
        "grpo_v1": json.loads((RESULTS_DIR / "milestone2b_grpo_report.json").read_text(encoding="utf-8")),
        "grpo_v2_ep1": json.loads((RESULTS_DIR / "milestone2c_grpo_v2_ep1_report.json").read_text(encoding="utf-8")),
        "grpo_v2_ep2": json.loads((RESULTS_DIR / "milestone2c_grpo_v2_ep2_report.json").read_text(encoding="utf-8")),
        "grpo_v2_ep3": json.loads((RESULTS_DIR / "milestone2c_grpo_v2_report.json").read_text(encoding="utf-8")),
    }
    raw_app_maps = {}
    for k in reports:
        raw_prefix = "grpo_v2" if k == "grpo_v2_ep3" else k
        raw = json.loads((RESULTS_DIR / f"{raw_prefix}_appsec36_raw.json").read_text(encoding="utf-8"))
        raw_app_maps[k] = {r["id"]: r.get("elapsed_s", 0.0) for r in raw}

    repeats = json.loads((RESULTS_DIR / "grpo_v2_ep2_repeats.json").read_text(encoding="utf-8"))
    tools = json.loads((RESULTS_DIR / "grpo_v2_ep2_tools12.json").read_text(encoding="utf-8"))

    # 1. Summary Pareto Frontier
    summary_pareto = [
        {
            "id": "base_default",
            "label": "Base Inkling-2-Mini (Native)",
            "stage": "baseline",
            "appsec": _summarize_appsec_rows(base_by_mode["base_default"]),
            "clinical": _summarize_clin_rows(base_clin),
            "tools_retention": {"strict_pass": 12, "total": 12, "pass_pct": 100.0},
        },
        {
            "id": "base_budget_512",
            "label": "Base + --reasoning-budget 512",
            "stage": "inference_baseline",
            "appsec": _summarize_appsec_rows(base_by_mode["base_budget_512"]),
            "clinical": None,
        },
        {
            "id": "base_brevity_prompt",
            "label": "Base + Brevity Prompt Hack",
            "stage": "inference_baseline",
            "appsec": _summarize_appsec_rows(base_by_mode["base_brevity_prompt"]),
            "clinical": None,
        },
    ]
    labels = {
        "sft_v2": ("Stage-1 Halo SFT (Ep 4, Native)", "sft"),
        "grpo_v1": ("Stage-2 Halo Offline GRPO v1 (Ep 2, Native)", "grpo_v1"),
        "grpo_v2_ep1": ("Stage-2B Halo Offline GRPO v2 (Ep 1, Native)", "grpo_v2"),
        "grpo_v2_ep2": ("Champion: Halo SFT + WC GRPO v2 (Ep 2, Native)", "champion"),
        "grpo_v2_ep3": ("Stage-2B Halo Offline GRPO v2 (Ep 3, Native)", "grpo_v2"),
    }
    for k, rep in reports.items():
        lbl, stg = labels[k]
        entry: dict[str, Any] = {
            "id": k,
            "label": lbl,
            "stage": stg,
            "appsec": _summarize_appsec_rows(rep["sft_appsec"], raw_app_maps[k]),
            "clinical": _summarize_clin_rows(rep["sft_clinical"]),
        }
        if k == "grpo_v2_ep2":
            entry["repeats_3_seeds"] = repeats["aggregate_3_repeats"]
            entry["tools_retention"] = {
                "strict_pass": tools["strict_pass"],
                "total": tools["total"],
                "pass_pct": tools["pass_pct"],
            }
        summary_pareto.append(entry)

    # 2. Family Heatmap (18 families: 12 core + 6 compound)
    families = sorted({r["family"] for r in reports["grpo_v2_ep2"]["sft_appsec"]})
    series_map = {
        "base_default": base_by_mode["base_default"],
        "sft_v2": reports["sft_v2"]["sft_appsec"],
        "grpo_v1": reports["grpo_v1"]["sft_appsec"],
        "grpo_v2_ep1": reports["grpo_v2_ep1"]["sft_appsec"],
        "grpo_v2_ep2": reports["grpo_v2_ep2"]["sft_appsec"],
        "grpo_v2_ep3": reports["grpo_v2_ep3"]["sft_appsec"],
    }
    family_heatmap = []
    for fam in families:
        f_rec: dict[str, Any] = {"family": fam, "is_compound": fam.startswith("compound_"), "models": {}}
        for mk, rows in series_map.items():
            sub = [r for r in rows if r["family"] == fam]
            f_rec["models"][mk] = {
                "pass": sum(1 for r in sub if r["strict_pass"]),
                "total": len(sub),
                "mean_partial": round(sum(r["partial_score"] for r in sub) / max(1, len(sub)), 3),
                "truncated": sum(1 for r in sub if r["truncated"]),
                "mean_think_chars": round(sum(r["reasoning_len"] for r in sub) / max(1, len(sub)), 1),
            }
        family_heatmap.append(f_rec)

    # 3. Training Curves
    training_curves = {
        "sft_buggy_masked_thinking": _parse_modal_log(RESULTS_DIR / "modal_sft_full.log"),
        "sft_v2_unmasked": _parse_modal_log(RESULTS_DIR / "modal_sft_v2.log"),
        "grpo_v1_dapo": _parse_modal_log(RESULTS_DIR / "modal_grpo_v1.log"),
        "grpo_v2_length_equalized": _parse_modal_log(RESULTS_DIR / "modal_grpo_v2.log"),
    }

    # 4. White Circle Complementarity Analysis
    rl1_scored = json.loads((RESULTS_DIR / "rl_rollouts_scored.json").read_text(encoding="utf-8"))
    rl2_scored = json.loads((RESULTS_DIR / "rl_targeted24_scored.json").read_text(encoding="utf-8"))
    all_rl_groups = rl1_scored + rl2_scored
    wc_caught = []
    sb_caught_wc_clean = []
    for g in all_rl_groups:
        for e in g["entries"]:
            if e.get("is_expert_anchor"):
                continue
            if e.get("functional_pass") and e.get("wc_sec_flagged"):
                wc_caught.append(
                    {
                        "id": g["id"],
                        "family": g["family"],
                        "sandbox_strict": e["strict_pass"],
                        "wc_sec_flagged": e["wc_sec_flagged"],
                        "wc_qual_flagged": e.get("wc_qual_flagged", []),
                        "reward": e["reward"],
                    }
                )
            elif e.get("functional_pass") and not e.get("strict_pass") and not e.get("wc_sec_flagged"):
                sb_caught_wc_clean.append(
                    {
                        "id": g["id"],
                        "family": g["family"],
                        "func_frac": e["func_frac"],
                        "exp_frac": e["exp_frac"],
                        "reward": e["reward"],
                    }
                )
    whitecircle_analysis = {
        "total_on_policy_rollouts": sum(
            1 for g in all_rl_groups for e in g["entries"] if not e.get("is_expert_anchor")
        ),
        "wc_catches_on_func_passing": len(wc_caught),
        "wc_catch_examples": wc_caught[:12],
        "sandbox_catches_when_wc_clean": len(sb_caught_wc_clean),
        "sandbox_catch_examples": sb_caught_wc_clean[:8],
    }

    # 5. Side-by-Side Held-Out Traces (6 curated comparisons)
    eval_tasks = {t["id"]: t for t in json.loads((DATA_DIR / "appsec_eval_36.json").read_text(encoding="utf-8"))}
    sft_raw = {r["id"]: r for r in json.loads((RESULTS_DIR / "sft_v2_appsec36_raw.json").read_text(encoding="utf-8"))}
    champ_raw = {r["id"]: r for r in json.loads((RESULTS_DIR / "grpo_v2_ep2_appsec36_raw.json").read_text(encoding="utf-8"))}
    sft_rep_map = {r["id"]: r for r in reports["sft_v2"]["sft_appsec"]}
    champ_rep_map = {r["id"]: r for r in reports["grpo_v2_ep2"]["sft_appsec"]}

    trace_comparisons = []
    for eid in ("eval_01", "eval_06", "eval_13", "eval_14", "eval_21", "eval_24"):
        t = eval_tasks[eid]
        sr, cr = sft_raw[eid], champ_raw[eid]
        sm, cm = sft_rep_map[eid], champ_rep_map[eid]
        trace_comparisons.append(
            {
                "id": eid,
                "family": t["family"],
                "title": t["title"],
                "vulnerable_code": t["vulnerable_code"],
                "sft_v2": {
                    "finish_reason": sr["finish_reason"],
                    "think_chars": len(sr.get("reasoning_content") or ""),
                    "reasoning": sr.get("reasoning_content") or "",
                    "code": sr.get("content") or "",
                    "strict_pass": sm["strict_pass"],
                    "partial_score": sm["partial_score"],
                    "wc_sec_flagged": sm.get("wc_sec_flagged", []),
                },
                "grpo_v2_ep2": {
                    "finish_reason": cr["finish_reason"],
                    "think_chars": len(cr.get("reasoning_content") or ""),
                    "reasoning": cr.get("reasoning_content") or "",
                    "code": cr.get("content") or "",
                    "strict_pass": cm["strict_pass"],
                    "partial_score": cm["partial_score"],
                    "wc_sec_flagged": cm.get("wc_sec_flagged", []),
                },
            }
        )

    # 6. Clinical Transfer (12 cases Base vs Champion @ 2048 tokens)
    base_clin_map = {r["id"]: r for r in base_clin}
    champ_clin_map = {r["id"]: r for r in reports["grpo_v2_ep2"]["sft_clinical"]}
    clinical_transfer = []
    for cid in sorted(base_clin_map):
        b, c = base_clin_map[cid], champ_clin_map[cid]
        clinical_transfer.append(
            {
                "id": cid,
                "title": b["title"],
                "base_2048": {
                    "strict_pass": b["strict_pass"],
                    "partial_score": b["partial_score"],
                    "truncated": b["truncated"],
                    "think_chars": b["reasoning_len"],
                    "concepts_hit": b["concepts_hit"],
                },
                "grpo_v2_ep2": {
                    "strict_pass": c["strict_pass"],
                    "partial_score": c["partial_score"],
                    "truncated": c["truncated"],
                    "think_chars": c["reasoning_len"],
                    "concepts_hit": c["concepts_hit"],
                },
            }
        )

    bundle = {
        "summary_pareto": summary_pareto,
        "family_heatmap": family_heatmap,
        "training_curves": training_curves,
        "whitecircle_analysis": whitecircle_analysis,
        "trace_comparisons": trace_comparisons,
        "clinical_transfer": clinical_transfer,
    }
    out_json = RESULTS_DIR / "lovable_viz_data.json"
    out_json.write_text(json.dumps(bundle, indent=2), encoding="utf-8")

    agg = repeats["aggregate_3_repeats"]
    brief = f"""# Lovable Interactive Dashboard & Halo Submission Writeup Brief

## Copy-Paste Lovable Build Prompt

Build a crisp, dark-mode engineering observatory & interactive competition writeup site titled **"Curing Reasoning Paralysis in Inkling-2-Mini with White Circle Halo & Offline GRPO"** using the attached JSON dataset (`lovable_viz_data.json`).

Design 5 interactive sections backed directly by the JSON:
1. **Hero & Executive Scoreboard:** Show the headline transformation on `thinkingmachines/Inkling-2-Mini`: **36/36 (100%) native truncation cured down to 0/36 (0%)**, mean `<think>` length cut **22.4x** (`10,462 -> 466` chars), White Circle Security Clean rate hitting **36/36 (100%)**, Mean AppSec Partial Score rising **`0.000 -> 0.602`** (`13/36` strict pass natively, `mean {agg['strict_pass_pct']['mean']:.1f}% +/- {agg['strict_pass_pct']['std']:.1f}%`, partial `0.614 +/- 0.012` across 3 seeds), zero-shot Clinical Triage @ 2048 jumping **25.0% -> 58.3%** (`0.918` partial), and Stateful Tool-Use retention **`{tools['strict_pass']}/{tools['total']} ({tools['pass_pct']:.1f}%)`**.
2. **Thinking-Budget vs. Security Pareto Frontier (`summary_pareto`):** Interactive scatter + toggleable table comparing all 8 variants (`base_default`, `base_budget_512`, `base_brevity_prompt`, `sft_v2`, `grpo_v1`, `grpo_v2_ep1`, `grpo_v2_ep2`, `grpo_v2_ep3`). Highlight the inverted-U optimization sweet spot (`grpo_v2_ep2`).
3. **18-Family Compound Security Heatmap (`family_heatmap`) & White Circle Complementarity (`whitecircle_analysis`):** Interactive heatmap across 12 Core + 6 Unseen 3-Flaw Compound AppSec families, alongside a card showing why **White Circle Policy API (20 policies)** + **Dynamic Sandbox Verification** complement each other (**{whitecircle_analysis['wc_catches_on_func_passing']}** White Circle catches + **{whitecircle_analysis['sandbox_catches_when_wc_clean']}** deep exploit catches).
4. **Training Dynamics & The Halo Completion-Masking Discovery (`training_curves`):** Dual curve chart comparing `sft_buggy_masked_thinking` (loss stuck at `0.17 -> 0.125` because Inkling-2-Mini emits two `<|message_model|>` tokens per reasoning turn) vs `sft_v2_unmasked` (`2.16 -> 0.40`), plus `grpo_v1` vs `grpo_v2_length_equalized` KL/PG curves.
5. **Interactive Before/After Code & Trace Explorer (`trace_comparisons` + `clinical_transfer`):** Side-by-side viewer for `eval_01`, `eval_06`, `eval_13`, `eval_14`, `eval_21`, `eval_24` comparing `vulnerable_code`, `sft_v2` trace, and `grpo_v2_ep2` trace with `<think>` character badges and pass/WC indicators, plus the 12-case Clinical Triage transfer breakdown.

Include an interactive **Method & Reproducibility** footer and a required **Platforms used** section + `Team lead: @jcpsimmons`. Make sure the entire page is public with no login required.

---

## Mandatory Writeup Sections to Include on the Page

- **Team lead:** `@jcpsimmons`
- **Model & Halo Track:** `ft-inkling` (`thinkingmachines/Inkling-2-Mini`), partnered with `white-circle`, `modal`, and `lovable`.
- **Platforms used:**
  - **Thinking Machines (`thinkingmachines/Inkling-2-Mini`)**: Base 25B-A MoE looped-attention reasoning model (`inkling2_loop`).
  - **White Circle (`halo` + Policy API)**: Used Halo (`wh.sft` + `scripts/training/grpo/offline.py` + `merge_peft_adapters.py`) for SFT & Offline GRPO training, and the White Circle Policy API (Environment `50185f15-f563-49f6-a74e-c4ed8a55b115`, 20 security/quality/repetition policies) for both reward shaping across 463 candidate rollouts and final held-out grading. Also uncovered & documented a reasoning-turn completion-masking interaction (`bound_by_next_start=True` on `<|message_model|>`).
  - **Modal (1x NVIDIA B200)**: Ran all LoRA SFT runs (`3.5 min`), bf16 PEFT weight merge (`2 min`), and Offline GRPO v1 (`17.6 min`) & v2 (`23 min`) on Modal B200 containers (`public.ecr.aws/whitecircle/halo:blackwell-1.3.0`), while offloading ~700 rollout generations and 8 full local benchmark sweeps to bigbox RTX 5090 via custom GGUF LoRA conversion (`$0` inference cost).
  - **Lovable**: Interactive visualization observatory & live competition writeup hosted publicly at `[ADD YOUR LOVABLE URL]`.
- **Datasets & Checkpoints (HuggingFace):**
  - Adapter: `drjoshcsimmons/inkling-2-mini-appsec-halo`
  - Dataset: `drjoshcsimmons/inkling2-appsec-halo`
"""
    out_brief = RESULTS_DIR / "LOVABLE_BRIEF.md"
    out_brief.write_text(brief, encoding="utf-8")
    print(f"Exported {out_json} ({out_json.stat().st_size / 1024:.1f} KiB) and {out_brief}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
