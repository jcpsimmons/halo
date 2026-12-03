# Submission

## Track

- Track: ft-inkling
- Model: thinkingmachines/Inkling-2-Mini
- Best-use tracks: white-circle, modal, lovable
- Team lead: @jcpsimmons
- Branch of the public fork that holds the final code: ft-inkling-appsec

## What changed and why

Unmodified `thinkingmachines/Inkling-2-Mini` scores `0/36 (0.0%)` natively on multi-vulnerability Python AppSec patching because `36/36` completions exhaust the 3,072-token window stuck inside `<think>` loops (mean `10,462` thinking chars). We identified a Halo SFT completion-masking interaction (`bound_by_next_start=True` on `<|message_model|>` masked 100% of `<|content_thinking|>` tokens because Inkling-2-Mini emits two `<|message_model|>` markers per reasoning turn), fixed Stage-1 SFT (`train_on_completions_only: false`), and applied Stage-2 Halo Offline GRPO (`loss_type: grpo`, `kl_beta: 0.02`) scored jointly by **White Circle Policy API** (20 security, quality, and repetition policies), deterministic exploit/functional sandboxes, and concise-thinking shaping. Composing `sft_v2 + grpo_v2_ep2` into an exact rank-32 LoRA cures truncation completely (`36/36 -> 0/36`), cuts `<think>` 22.4x (`10,462 -> 466` chars), achieves `36/36 (100.0%)` White Circle Security Clean, raises AppSec Mean Partial Score from `0.000` to `0.602` (`0.6145 +/- 0.012` over 3 seeds; strict `37.04% +/- 4.25%` vs `0.0%` baseline), and transfers zero-shot to Clinical Safety & Triage @ 2048 (`25.0% -> 58.3%`, partial `0.472 -> 0.918`).

## Result

- AppSec-36 Strict Pass Rate (%, 3 repeats, seeds 42/43/44, native default prompt, `max_tokens=3072`): baseline `0.0%` -> **`37.04%`** (`13/36`, `12/36`, `15/36`; `mean_partial`: `0.0` -> **`0.6145`**)
- AppSec-36 Truncation Rate (%): baseline `100.0%` (`36/36`) -> **`0.93%`** (`0.33/36` mean; `0/36` at seed 42)
- AppSec-36 Mean `<think>` Length (chars): baseline `10,462` -> **`517.3`** (`466` at seed 42)
- White Circle Security Clean Rate (%): baseline `0.0%` -> **`100.0%`** (`36/36`)
- Zero-Shot Clinical-12 @ 2048 Strict / Partial: baseline `25.0% / 0.472` -> **`58.3% / 0.918`** (`0/12` truncated)
- Stateful Tool-Use Retention (`track3_tools`): baseline `100.0%` (`12/12`) -> **`83.33%`** (`10/12`)

## How to reproduce

```bash
python inkling_appsec/scripts/run_local_eval.py --out-prefix grpo_v2_ep2 && python inkling_appsec/scripts/grade_eval_predictions.py --appsec-preds results/grpo_v2_ep2_appsec36_raw.json --clin-preds results/grpo_v2_ep2_clinical12_raw.json --label grpo_v2_ep2
```

Training ran on **1x NVIDIA B200 (Modal)** (`public.ecr.aws/whitecircle/halo:blackwell-1.3.0`): 4 min for Stage-1 SFT (`sft_v2`) + 2 min merge + 23 min for Stage-2B Offline GRPO (`grpo_v2`). Local GGUF LoRA inference & rollout generation ran on 1x RTX 5090.

## What it builds on

- Base model: `thinkingmachines/Inkling-2-Mini`
- Training framework & policy API: White Circle `halo` (`whitehalo==1.3.0`) + White Circle Policy API

## Limits

Strict pass on seed 42 (`36.1%`, `37.04%` 3-seed mean) trails the prompt-engineered `base_brevity_prompt` baseline (`44.4%`), though `grpo_v2_ep2` beats all baselines on Mean Partial Score (`0.6145` vs `0.575`), elimination of truncation (`0/36` vs `8/36`), and 100% White Circle Security Clean rate. Tool-Use retention dropped 2/12 tasks (`12/12 -> 10/12`). Evaluation uses synthetic deterministic Python security suites (0 train overlap).

## Acknowledgment

- Rules read and accepted by: @jcpsimmons, 2026-12-03
