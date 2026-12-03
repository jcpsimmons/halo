# Inkling-2-Mini AppSec Guard: independent analysis

Date: 2026-12-03. Written from a read-only review of `~/work/halo-inkling-guard` (reports, raw results, data builders, training and eval scripts) and the competition rules in the submission branch. No experiments were run for this review; every number below comes from files already in `results/`.

## Verdict

The problem, the sandbox oracle and the pipeline are good. The training results are not yet a win: after five training runs the best model ties a one-line prompt on the held-out eval, and it is worse than a fairly budgeted base model outside AppSec. The current loop of small SFT and offline-GRPO variants is selecting on noise and should stop. The scale of data and training has been tiny relative to the available credits, so the lack of gain so far says little about what is achievable in the seven days left.

Competition facts that shape the plan:

- Cutoff is Dec 10, 11:59 PM CET. Judging is Dec 11-17.
- Post-training tracks must make the model "measurably better at something useful".
- Judges rerun submissions, check train/eval duplicates, and **test on fresh items**.

## What has been done

1. **Screen.** Four tracks (AppSec, clinical, tools, policy stress). Finding: base Inkling-2-Mini spends its entire token budget inside `<think>` on multi-flaw AppSec audits. 0/36 at 3,072 tokens, and still 0/6 (all truncated, ~24k thinking chars) at 7,168 tokens.
2. **Falsification.** A brevity system prompt and the thinking-budget parameter both partly fix it with no training.
3. **Data.** 180 training tasks (18 families x 10 domains), 60 compound RL prompts, a 36-task held-out eval (12 core + 24 compound), 12 clinical cases. Each task has functional and exploit tests run in a sandbox.
4. **Training.** Found and fixed a Halo completion-masking interaction (Inkling emits two `<|message_model|>` markers per reasoning turn, so thinking tokens were fully masked). Then: sft_v2, GRPO v1, GRPO v2 (ep1-3), sft_v3 (360 rows). Each run is 4-23 minutes on one Modal B200.
5. **Submission branch.** Currently written around `sft_v2 + grpo_v2_ep2`.
6. **In flight.** 288 rollouts from sft_v3, scored by sandbox + White Circle, feeding grpo_v3.

## Scoreboard

AppSec-36, `max_tokens=3072`:

| Variant | Strict pass | Mean partial | Truncated | Mean think chars |
|---|---:|---:|---:|---:|
| base, default | 0/36 | 0.000 | 36/36 | 10,462 |
| base + thinking budget 512 | 12/36 | 0.561 | 3/36 | 1,831 |
| base + brevity prompt | 16/36 | 0.575 | 8/36 | 4,244 |
| grpo_v1 | 13/36 | 0.459 | 7/36 | 2,942 |
| grpo_v2_ep2 | 13/36 (37.0% +/- 4.2 over 3 seeds) | 0.602 | 0/36 | 466 |
| sft_v3_ep3 | 14/36 | 0.605 | 0/36 | 528 |
| sft_v3 | 16/36 | 0.578 | 0/36 | 512 |

Other measurements:

| Suite | Base | Trained |
|---|---|---|
| CWEval Python (25 tasks) | 8/25 native at 2,048 tokens (16 truncated); 9/25 brevity at 1,536 tokens (14 truncated) | sft_v3 18/25 |
| Clinical | 3/12 at 2,048 tokens (10 truncated); 6/6 at 7,168 tokens; 4/4 with budget 512 | sft_v3 5/12; grpo_v2_ep2 7/12; grpo_v1 8/12 |
| Tool use (12) | 12/12 | sft_v3 9/12; grpo_v2_ep2 10/12 |

## Findings

### 1. No trained model beats a one-line prompt

Every trained variant lands at 13-16/36. Seed noise on this eval is about +/- 1.5 tasks. The brevity prompt gets 16/36 with zero training. What training has bought is zero truncation and roughly 20x shorter thinking, not better security fixes.

### 2. The headline baselines are token-cap artifacts

- AppSec-36 baseline of 0% is the base model truncating at 3,072 tokens.
- On CWEval, base truncated on 16 of 25 tasks at 2,048 tokens, so 72% vs 32% mostly measures truncation.
- `scripts/eval_cweval_py.py` defaults the brevity baseline to 1,536 tokens, less than the native run gets.

Judges rerunning this will compare against the brevity prompt and the thinking-budget parameter. The honest comparison is against the best zero-training baseline at equal token cost.

### 3. Thinking was suppressed, not made efficient

The sft_v3 reasoning targets for the RL families are hand-written per-family templates (`_RL_REASONING_BY_FAMILY` in `data_gen/build_sft_v3.py`). Mean thinking on CWEval is 103 characters. The model has learned to emit a short canned audit and then code. On fresh families it has no template to fall back on.

### 4. Capability outside AppSec dropped

Base scores 6/6 on clinical with a 7,168-token budget and 4/4 with budget 512. sft_v3 scores 5/12. Tool use fell from 12/12 to 9/12. The "25% to 58%" clinical transfer claim compares against a truncated base, so it reads as a gain when it is a loss against a fair baseline. (The base clinical runs are on 6- and 4-item subsets, so the size of the loss is uncertain.)

### 5. The eval is too small and partly broken

- 24 of 36 tasks are 6 templates x 4 domains, so the effective sample is closer to 18.
- Whole families fail 0/4 in every model (`compound_crypto_mass_bola` in all of them; `compound_ssrf_token_leak` and `compound_cmd_tar_pickle` in most). That pattern points at the tests or the task spec as much as the model.
- Compound tasks have a single exploit test bundling three flaws: all or nothing, so partial progress is invisible to both the eval and the RL reward.
- `defusedxml` is not installed in the sandbox, so a model that picks the recommended library crashes on import.
- `ValueError: Invalid tag` on functional tests across a whole family may mean the tests rely on a contract the prompt does not state. I did not read the prompts to confirm.
- One real knowledge error worth fixing with data: models pass `resolve_entities=` (an lxml argument) to the stdlib `XMLParser`.
- AppSec-36 and CWEval-25 have both been used to choose checkpoints, so neither is a clean test set any more.

### 6. The RL signal is weak

- About 90-113 prompt groups with 4 samples each, trained for minutes.
- Reward is `0.50 * tests + 0.35 * White Circle + 0.15 * concision`. Only half is the thing being measured.
- White Circle is near-saturated: 330/384 on-policy rollouts were already clean, and grpo_v2_ep2 is rated 36/36 clean while 23/36 still fail exploit tests. It contributes little gradient and does not track real exploitability.
- 50 of 96 groups in the first round had zero on-policy passes and were anchored with the expert reference, which makes that part of the objective close to SFT on references again.

Three GRPO rounds have not moved strict pass. grpo_v3 uses the same recipe.

### 7. What is solid

- The paralysis finding is real and reproducible.
- Exploit-test grading in a sandbox is the right oracle and doubles as an RL environment.
- The masking bug is a real contribution to Halo regardless of scores.
- Modal training plus local GGUF LoRA eval makes iteration fast and nearly free.
- The submission states its limitations honestly.

## Recommendations

### The in-flight grpo_v3 run

Let it finish; it is cheap and is one more data point. But:

- Stop after the benchmark. Do not auto-sync a "winner" to GitHub or Hugging Face.
- Decide the bar now: grpo_v3 replaces sft_v3 only if it wins by 4 or more tasks on AppSec-36 across 3 seeds, with no drop on CWEval, clinical or tool use.
- Do not queue a grpo_v4.
- Whatever ships, the submission files still describe grpo_v2_ep2 and need updating.

### Plan for the remaining seven days

1. **Fix the measuring stick (day 1).**
   - First experiment: base at 16k+ tokens on AppSec-36 and CWEval. This decides how strong the fair baseline is and has not been measured.
   - Build 300+ eval tasks across families not in training, with one exploit test per flaw.
   - Freeze a test split that is never used for checkpoint selection; keep a separate dev split.
   - Install `defusedxml` (or state allowed dependencies in the prompt) and put every interface contract the tests rely on into the prompt.
   - Run all baselines (default, brevity, budget 512, large budget) on the same items, at equal and at generous token budgets, with 3+ seeds and confidence intervals.
   - Target: beat the best zero-training baseline at equal or lower token cost. Report it as a pass-rate vs tokens frontier.

2. **Replace templated reasoning with verified distillation (days 2-3).**
   - Generate thousands of tasks across 40+ CWE families. Validate each: reference passes all tests, vulnerable code fails the exploit tests.
   - Sample solutions from base (budget 512, brevity, large budget) and a stronger teacher.
   - Keep only solutions that pass the sandbox. Compress the real reasoning to a few hundred tokens rather than writing it by hand.
   - Prefer more distinct tasks over more epochs.

3. **Online GRPO against the sandbox (days 3-5).**
   - Halo documents a sandbox environment under `agent-docs/training-methods/async-grpo/environments/sandbox.md`.
   - Groups of 8-16, thousands of prompts, reward dominated by per-flaw exploit tests.
   - Run for hours across several B200s. This is where the credits should go.
   - Use White Circle policies where they add signal the tests lack (for example catching test-gaming or disabled functionality), not as 35% of the reward.

4. **Protect retention throughout.**
   - Mix in general data that carries real reasoning.
   - Track clinical and tool use at generous budgets on every candidate, and report them against the fair base numbers.

5. **Bank the masking bug.** File it as a Halo issue with a minimal reproduction.

6. **Rewrite the claims (days 6-7).** Lead with the comparison against the best zero-training baseline on the frozen test split, and correct the clinical "transfer" framing.

## Open questions

- Does base solve AppSec-36 with 16k-32k tokens? Unmeasured.
- Are the 0/4 families failing because of hidden test contracts or real model gaps? Needs a read of those prompts and tests.
- How large is the clinical regression on all 12 cases against base at a generous budget? Base was only run on subsets there.
