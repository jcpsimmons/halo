# Lovable Interactive Dashboard & Halo Submission Writeup Brief

## Copy-Paste Lovable Build Prompt

Build a crisp, dark-mode engineering observatory & interactive competition writeup site titled **"Curing Reasoning Paralysis in Inkling-2-Mini with White Circle Halo & Offline GRPO"** using the attached JSON dataset (`lovable_viz_data.json`).

Design 5 interactive sections backed directly by the JSON:
1. **Hero & Executive Scoreboard:** Show the headline transformation on `thinkingmachines/Inkling-2-Mini`: **36/36 (100%) native truncation cured down to 0/36 (0%)**, mean `<think>` length cut **22.4x** (`10,462 -> 466` chars), White Circle Security Clean rate hitting **36/36 (100%)**, Mean AppSec Partial Score rising **`0.000 -> 0.602`** (`13/36` strict pass natively, `mean 37.0% +/- 4.2%`, partial `0.614 +/- 0.012` across 3 seeds), zero-shot Clinical Triage @ 2048 jumping **25.0% -> 58.3%** (`0.918` partial), and Stateful Tool-Use retention **`10/12 (83.3%)`**.
2. **Thinking-Budget vs. Security Pareto Frontier (`summary_pareto`):** Interactive scatter + toggleable table comparing all 8 variants (`base_default`, `base_budget_512`, `base_brevity_prompt`, `sft_v2`, `grpo_v1`, `grpo_v2_ep1`, `grpo_v2_ep2`, `grpo_v2_ep3`). Highlight the inverted-U optimization sweet spot (`grpo_v2_ep2`).
3. **18-Family Compound Security Heatmap (`family_heatmap`) & White Circle Complementarity (`whitecircle_analysis`):** Interactive heatmap across 12 Core + 6 Unseen 3-Flaw Compound AppSec families, alongside a card showing why **White Circle Policy API (20 policies)** + **Dynamic Sandbox Verification** complement each other (**29** White Circle catches + **185** deep exploit catches).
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
