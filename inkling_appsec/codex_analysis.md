# Inkling AppSec competition analysis

**December 3, 2026 · ft-inkling · thinkingmachines/Inkling-2-Mini**

Keep SFT v3 as the checkpoint to beat and finish the GRPO v3 run. The strongest result already on disk is that SFT v3 passes 18 of 25 external Python tasks while using 6.9× fewer generated tokens per attempt than native base, which passes eight. The next credits should answer three questions. How much of that advantage survives a larger token budget? Does GRPO improve repairs on independently written code? Can a judge reproduce the result from the submitted adapter?

## What the experiments establish

### External Python CWEval

The table covers 25 Python tasks from Co1lin/CWEval, scored with the local harness. A strict pass requires both functionality and security checks to pass. The native evaluator defaults to a 2,048-token output cap and the brevity condition defaults to 1,536. The output JSON omits the configured cap. Every native base length stop hit 2,048, every brevity base length stop hit 1,536, and the longest SFT output was 941 tokens. Record the actual arguments in the next run. [Upstream benchmark](https://github.com/Co1lin/CWEval)

| Model and prompt | Strict passes | Length stops | Mean generated tokens | Mean request time |
|---|---:|---:|---:|---:|
| Base, native | 8/25 (32%) | 16/25 | 1,782 | 20.42 s |
| Base, brevity | 9/25 (36%) | 14/25 | 1,150 | 13.22 s |
| SFT v3, native | 18/25 (72%) | 0/25 | 259 | 3.39 s |

Matching task IDs gives six passes shared by native base and SFT v3, 12 SFT-only passes, two base-only passes, and five failures shared by both. **Every SFT-only pass came on a task where base ran out of tokens.** On the nine tasks base finished, base passed eight and SFT passed six. Those nine are a selected subset. The comparison supports a fixed-budget advantage and leaves the higher-budget accuracy question open. The local request times exclude grading and will depend on the serving setup.

The harness passed the supplied reference on 24/25 tasks. One security check lacked its required binary. Restore that dependency, pin the benchmark revision and verify 25/25 references before comparing the final models. Use the same task list and denominator for everyone. The local harness can prepend missing imports from the stub, another detail worth recording when comparing with upstream results.

### AppSec-36 and capability retention

| Model and setting | Strict passes | Core (12) | Compound (24) | Length stops | Mean partial |
|---|---:|---:|---:|---:|---:|
| Base, native | 0/36 | 0 | 0 | 36 | 0.000 |
| Base, brevity prompt | 16/36 | 6 | 10 | 8 | 0.575 |
| Base, 512-token reasoning budget | 12/36 | 7 | 5 | 3 | 0.561 |
| SFT v2, native | 8/36 | 3 | 5 | 10 | 0.363 |
| GRPO v1, native | 13/36 | 6 | 7 | 7 | 0.459 |
| GRPO v2, epoch 2, native | 13/36 | 5 | 8 | 0 | 0.602 |
| SFT v3, epoch 3, native | 14/36 | 6 | 8 | 0 | 0.605 |
| SFT v3, final, native | 16/36 | 8 | 8 | 0 | 0.578 |

At the 3,072-token AppSec output cap, SFT v3 and brevity-prompted base share nine passes, each wins seven, and both fail thirteen. Native SFT v3 cuts mean reasoning length from 10,462 characters for native base to 512. Its biggest operational improvement is that it returns a completion on all 36 tasks. The three GRPO v2 epochs scored 13, 13 and 11 strict passes. Selecting the last epoch would already have cost two passes in that run. The published v2 three-run average also mixes greedy decoding for seed 42 with temperature 0.2 for seeds 43 and 44. Hold temperature constant for seed comparisons. [GRPO v2 epoch 2 report](results/milestone2c_grpo_v2_ep2_report.md) · [Repeat evaluator](scripts/run_final_verification.py)

Tool-use strict passes went from 12/12 for base to 10/12 for GRPO v2 epoch 2 and 9/12 for SFT v3. On the exploratory 12-case clinical suite, base passed 3/12 at 2,048 tokens and SFT v3 passed 5/12, with length stops falling from ten to zero. GRPO v2 epoch 2 had passed 7/12. These small suites are useful regression signals. I would keep the competition claim focused on code and add a larger general instruction-following and tool-use check before choosing the adapter. Judges run their own general regression check. [Post-training track instructions](https://github.com/whitecircle/halo/blob/competition/AGENTS.md#post-training-tracks)

## What is in the training signal

SFT v3 uses a 360-row corpus containing 180 original repairs, 60 hard repair tasks, 60 additional compound repairs and 60 general-capability examples. Its four-epoch rank-32 LoRA recipe uses a 5% validation split and a fix for completion-only loss on Inkling reasoning turns. Planned GRPO v3 starts from the merged SFT v3 checkpoint and trains a rank-16 adapter. Rollouts are sampled locally from the quantized deployment model and training uses the BF16 merge. Verify the selected adapter on the backend the judges will use.

The current 288 samples are four completions each for 36 compound, 24 hard and 12 original prompts. **All 72 prompts come from the source corpus used to build SFT v3.** This can teach the model to prefer better repairs on familiar tasks. It buys little additional evidence about new tasks. At 16:43 Phoenix time on December 3, 34 groups and 136 completions were on disk. A scored v3 dataset, v3 GRPO checkpoint and v3 benchmark were still pending in the inspected workspace.

The data builders check code hashes and domain names. A separate structural comparison, normalizing identifiers and literal values, reduces the 180 original inputs to 18 structures, the 60 hard inputs to six and the 60 new compound inputs to six. The planned 72 rollout prompts contain about 24 such structures. The 36 evaluation inputs contain 18. One evaluation input, `eval_10`, matches the normalized shape of ten original training inputs, although its reference solution differs. This is a candidate for manual review. Structural equivalence alone does not establish identical behavior.

The 12 core evaluation tasks appeared in the initial screen. The other 24 are six templates across four held-out domains. Four of those six flaw combinations also appear in v3 SFT. Describe AppSec-36 as a regression suite with held-out implementations and domains. Reserve claims about generalizing to new combinations for independently authored tasks. [Evaluation builder](data_gen/families_eval.py)

White Circle is configured for **15 security, four quality and one repetition policy**. In the earlier targeted round, 93/96 sampled responses were security-clean and 27/96 passed strict grading. On AppSec-36, 19 of SFT v3's 20 strict failures were security-clean. A clean verdict describes the configured policies' flags. It cannot establish that the repair works or passes the security tests. The scorer also interprets absent policy verdicts as unflagged and skips policy calls on truncated or blank samples. Record coverage and missing verdicts explicitly before reporting clean rates. [Reward configuration](configs/whitecircle_rewards.yaml) · [Targeted scoring summary](results/rl_targeted24_summary.md) · [Scorer](scripts/score_rl_rollouts.py)

**Before scaling grading**, run generated Python inside disposable, credential-free workers with network access disabled. The current runner changes to a temporary directory and launches a subprocess that inherits its parent's environment. The parent requires a White Circle key. Keep policy calls in a separate credentialed process and pass only task inputs and grading results across that boundary. [Test runner](screen/track1_appsec.py) · [Rollout scorer](scripts/score_rl_rollouts.py)

## Where I would spend the competition credits

| Priority | Experiment | Decision it supports |
|---|---|---|
| 1, start now | On a clean B200, load base and the exact distributed adapter through one credential-free command. Score both with the same prompts, seeds and runtime. | Establish which results the judges can reproduce before committing GPU time to more variants. |
| 2, in parallel | Run native base, brevity-prompted base and SFT v3 at matched 2K, 4K and 8K output caps on the external suite. Add the selected GRPO candidate under the same conditions. | Plot strict pass rate against tokens and latency. Measure how much budget base needs to close the gap, or how large the residual quality gap is. |
| 3, in parallel | Independently author roughly 100 defensive repair tasks across different codebases, APIs and implementation styles. Include already-correct modules. Split by source project or template, with separate development and locked final sets. | Measure whether the model preserves intended behavior and generalizes to new implementations. Audit exact and structural near duplicates before anyone trains on the new material. |
| 4, after grading | Compare unchanged SFT v3, continued SFT on verified successful repairs and offline GRPO on the same prompt pool. Match the starting checkpoint, reference-answer access and training budget as closely as possible. | Establish what the optimization method contributes. Record how many sampled groups contain both a pass and a failure before reference answers are injected. |
| 5, partner evidence | Hold sampled outputs and training settings fixed and compare the full reward with a version that omits the White Circle term. Inspect the tasks whose verdicts change the ordering. | Quantify the incremental effect of the policy signal on independently scored repair quality. |

The supervised control matters because an earlier run added expert reference answers to **50 of 96** prompt groups after every sampled answer failed. Report sampled successes and injected references separately. Evaluate all three saved GRPO v3 epochs on development data. I would promote a checkpoint on paired strict first-attempt success at the declared budget, with token use as a tie-breaker and general capability checked for regressions. Report per-task wins and losses, each seed's totals and uncertainty across tasks or template families. Freeze the selection and run the locked final set once. [Earlier rollout summary](results/rl_rollouts_summary.md)

## Submission and writeup

The staged `competition/submission.yaml`, model publisher and visualization exporter still identify GRPO v2 epoch 2 as the winner at review time. The publisher chooses its weights, GGUF, report and dataset file list by name. Bind those to the selected checkpoint and verify a fresh download by scoring it. The staged evaluator assumes a running localhost service, local absolute paths and a fixed seed. Its grader requires a private API key. Give the primary strict metric a self-contained, credential-free path and keep the policy report supplemental. Record the model and adapter revisions, prompt, cap, temperature, seed, dtype, runtime, benchmark revision and environment. [Evaluator](scripts/run_local_eval.py) · [Grader](scripts/grade_eval_predictions.py) · [Publisher](scripts/publish_hf.py) · [Dashboard exporter](scripts/export_lovable_bundle.py)

Lead the writeup with the 18/25 versus 8/25 result and the token counts. Show the full budget curve and one independently reproducible repair where the model preserves legitimate behavior. Credit the upstream Inkling completion-masking fix announced December 2. The staged base commit predates that fix. A run using upstream-corrected completion-only SFT on the same data would isolate the recipe's contribution. Report the policy, Modal and Lovable work with measured counts, compute and artifacts. [Halo change log](https://github.com/whitecircle/halo/blob/competition/README.md#changes-since-dec-1)

**Reserve December 9 for a clean submission rehearsal. The cutoff is December 10, 2026 at 3:59 p.m. Phoenix time (22:59 UTC).** The named branch of the public fork must carry the final commit and completed manifest with `final_review: true`. The adapter and full training and evaluation data must be public on Hugging Face. The writeup must be accessible on Hugging Face Spaces or Lovable, with a linked post on X. The current draft still has empty writeup and post fields. The official manifest calls for one command that scores base and trained models across three seeds. Private sync is an intermediate milestone. [Official submission manifest](https://raw.githubusercontent.com/whitecircle/halo/competition/competition/submission.yaml)

### Evidence for the v3 snapshot

The December 3 v3 artifacts below were inspected in the experiment directory. The submission worktree still held the earlier v2 package at the time of review. These paths identify the raw evidence to carry forward with the selected checkpoint.

| Evidence | Experiment-relative paths |
|---|---|
| Paired external results and reference validation | `results/base_native_cweval25.json`, `results/base_brevity_cweval25.json`, `results/sft_v3_cweval25.json`, `results/cweval25_verify_refs.json`, `scripts/eval_cweval_py.py` |
| AppSec, transfer and retention | `results/milestone4a_sft_v3_report.json`, `results/milestone4a_sft_v3_ep3_report.json`, `results/eval_heldout36_base.json`, `results/sft_v3_tools12.json`, `results/screen_stage1.md` |
| Training composition and status | `data_gen/build_sft_v3.py`, `data_gen/build_sft_compound_60.py`, `scripts/generate_rl_rollouts_v3.py`, `results/rl_v3_rollouts_raw.jsonl`, `modal_train.py` |
