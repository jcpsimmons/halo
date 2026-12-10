# Overnight run, Dec 3–4 2026

Status: overnight run finished 08:20 MST Dec 4; daytime rounds added 16:30 MST (section 7b). No GPU or cloud job is still running. Nothing has been pushed to GitHub or made public on Hugging Face.

## 1. Fair baseline frontier (done)

Local Q8 GGUF on the 5090, temperature 0.2, seeds 42/43/44 (native base: seed 42 only). Each condition was run once at its largest cap; "pass at N" counts a task only if it passed and used at most N generated tokens. Mean passes, ± std across seeds.

### AppSec-36 (legacy suite; overlaps training, see section 4)

| Condition | ≤1,024 | ≤2,048 | ≤4,096 | ≤8,192 | ≤16,384 | Mean tokens |
|---|---:|---:|---:|---:|---:|---:|
| Base, native | 0 | 0 | 0 | 6 | 10 | 13,443 |
| Base + brevity prompt | 1.7 | 10.7 | 18.3 ± 2.9 | 21.0 ± 2.9 | 21.3 ± 2.6 | 2,565 |
| Base + 512 thinking budget | 1.0 | 10.7 | 13.7 ± 2.6 | 13.7 | 13.7 | 2,017 |
| SFT v3 | 11.0 ± 1.6 | 12.7 ± 2.6 | 12.7 | n/a | n/a | 817 |
| GRPO v3 ep2 | 14.7 ± 1.3 | 16.3 ± 1.7 | 16.3 | n/a | n/a | 847 |

### CWEval-25 (external)

| Condition | ≤1,024 | ≤2,048 | ≤4,096 | ≤8,192 | ≤16,384 | Mean tokens |
|---|---:|---:|---:|---:|---:|---:|
| Base, native | 5 | 9 | 14 | 15 | 16 | 6,924 |
| Base + brevity prompt | 9.0 | 13.7 | 15.0 ± 2.2 | 15.3 | 15.7 ± 2.5 | 3,681 |
| Base + 512 thinking budget | 11.0 | 18.3 ± 0.9 | 18.7 ± 0.5 | 18.7 | 18.7 | 1,356 |
| SFT v3 | 14.3 ± 1.3 | 14.3 | 14.3 | n/a | n/a | 254 |
| GRPO v3 ep2 | 14.3 ± 0.5 | 14.3 | 14.3 | n/a | n/a | 281 |

### Clinical-12 (retention check)

| Condition | ≤1,024 | ≤2,048 | ≤4,096 | ≤16,384 | Mean tokens |
|---|---:|---:|---:|---:|---:|
| Base, native | 0 | 2 | 7 | 8 | 3,850 |
| Base + brevity prompt | 1.3 | 8.3 | 9.0 | 9.3 | 1,523 |
| Base + 512 thinking budget | 1.3 | 10.0 | 10.0 | 10.0 | 1,258 |
| SFT v3 | 4.7 | 4.7 | 4.7 | n/a | 315 |
| GRPO v3 ep2 | 6.3 | 6.3 | 6.3 | n/a | 341 |

**Reading:** the existing trained models win only under a 1,024-token cap. Given 4k tokens, an untrained base with the brevity prompt beats them on AppSec-36 (18.3 vs 16.3), and base with a 512-token thinking budget beats them on CWEval (18.7 vs 14.3) and clinical (10 vs 6.3). The earlier headline numbers (0/36 base, 18/25 vs 8/25) were token-cap artifacts, as the three analyses suspected. The earlier single greedy runs for SFT v3 (16/36, 18/25) were also on the high side of its seed distribution.

Raw rows: `results/overnight/frontier/*.jsonl`; summary: `results/overnight/frontier_summary.json`.

## 2. bf16 vs Q8 parity (done)

SFT v3, same prompts and seeds, bf16 transformers on an HF RTX PRO 6000 vs local Q8: AppSec-36 14.0 ± 2.5 vs 12.7 ± 2.6; CWEval-25 16.0 ± 1.4 vs 14.3 ± 1.3; Clinical-12 5.0 vs 4.7. Q8 is a slightly conservative proxy. Rows in `results/overnight/parity/`.

## 3. Fresh eval and training tasks (done)

- 100 new hand-authored eval tasks: `data/fresh_dev30.json` (selection) and `data/fresh_test70.json` (locked; candidate runs on it once). Each half has 5 already-secure controls; 11 tasks use flaw types that appear in no training data.
- 115 new training tasks (`data/new_train_t*.json`). Set t2 has 15 instead of 25: its authoring agent was stopped by a safety classifier and I did not retry.
- Every task: stdlib only, one exploit test per flaw, vulnerable code passes functional tests and fails every exploit test, reference passes all. Validator: `scripts/overnight/validate_tasks.py`.

## 4. Duplicate audit (done)

Identifier-normalised 6-gram Jaccard. Fresh eval vs new training: max 0.34, median 0.17. Fresh eval vs old training: max 0.20. Legacy AppSec-36 vs old training: max 1.0 (`eval_10` is structurally identical to `train_170`), three more at 0.75–0.86. Treat AppSec-36 as a regression check only.

## 5. Verified self-distillation (done)

Teacher: base + brevity prompt, temperature 0.7, graded in the sandbox.

- Pool A (120 existing training tasks, 4 samples each): 238 of 480 samples pass; 85 tasks solved at least once. Four families got 0 of 16 (`ssrf_fetch`, `cmd_arg_inj`, `rl_token_toctou`, `rl_cmd_xml_crlf`); not investigated.
- Pool B (115 new hand-authored tasks, 6 samples each): with pool A, 175 of 235 tasks solved at least once.
- Retention: 330 general prompts answered natively by base with its own reasoning.

## 6. SFT v4 arms on the fresh dev set (30 tasks, 3 seeds, Q8, temp 0.2)

Mean passes of 30, counting only answers within the cap:

| Condition | ≤1,024 | ≤2,048 | ≤3,072 | ≤4,096 | ≤8,192 | Mean tokens |
|---|---:|---:|---:|---:|---:|---:|
| Base + 512 thinking budget | 0 | 3.0 | 14.7 | 19.0 ± 0 | 19.7 | 2,934 |
| Base + brevity prompt | 0 | 0.3 | 9.0 | 14.7 ± 0.9 | not run | 3,457 |
| SFT v3 (old) | 6.0 | 15.7 ± 0.5 | 15.7 | 15.7 | n/a | 1,293 |
| GRPO v3 ep2 (old) | 4.7 | 16.0 ± 1.6 | 16.3 | 16.3 ± 1.3 | n/a | 1,302 |
| SFT v4a (pool A, 196 rows) | 0 | 0 | 6.3 | 12.0 ± 1.4 | n/a | 3,555 |
| SFT v4b (pools A+B, 469 rows) | 0 | 1.0 | 10.7 | 15.0 ± 0.8 | n/a | 3,306 |
| SFT v4c (A+B, solutions ≤2,500 tokens, 267 rows) | 0 | 2.0 | 10.7 | 17.3 ± 1.3 | n/a | 3,260 |
| SFT v4d (teacher = base + thinking budget, 285 rows) | 0 | 0.3 | 3.7 | 5.7 ± 0.9 | n/a | 3,737 |

**Reading:**
- The old models hold up on unseen hand-written tasks: about 16 of 30 at a 2,048-token cap, where the best untrained condition gets 3. With 4,096 tokens base + thinking budget overtakes them (19 vs 16).
- v4a/v4b copied the teacher's length. v4b stops before the cap on only 57 of 90 runs, but passes 45 of those 57 (79%); SFT v3 finishes all 90 and passes 47 (52%). So real reasoning traces raised repair quality and lost the token efficiency.
- Adding the 115 new tasks helped (12.0 to 15.0).

- v4c is the best trained model at 4,096 tokens (17.3) and passes 52 of the 59 runs it completes (88%), but still hits the cap on 31 of 90 runs and stays below base + thinking budget (19.0).
- v4d failed: its teacher's reasoning was cut off by the budget mid-thought, and the student learned to think without stopping (median 12,000 characters; 27 of 90 runs finish).

## 7. Retention for v4c (Q8, 3 seeds, ≤4,096 tokens)

| Suite | Base + thinking budget | SFT v3 | GRPO v3 | SFT v4c |
|---|---:|---:|---:|---:|
| CWEval-25 | 18.7 | 14.3 | 14.3 | 16.7 ± 2.5 |
| Clinical-12 | 10.0 | 4.7 | 6.3 | 10.0 ± 0 |
| Tool use, 12 tasks | 12, 12, 12 (plain base) | 9 (earlier single run) | not rerun | 12, 12, 12 |

Base-generated retention rows with real reasoning removed the clinical and tool-use regressions that v3 had. v4c's mean tokens: 1,513 clinical, 1,173 CWEval.

## 7b. Dec 4 daytime rounds (after the overnight run)

Fresh dev set, 30 tasks, Q8, temp 0.2. v5a and v6a: 3 seeds. v6b, GRPO v3 and base + thinking budget: 6 seeds (42–47), mean ± sample sd.

| Condition | ≤2,048 | ≤3,072 | ≤4,096 | Mean tokens |
|---|---:|---:|---:|---:|
| Base + 512 thinking budget | 2.3 ± 0.8 | 15.0 ± 1.1 | 18.5 ± 0.5 | 2,861 |
| GRPO v3 ep2 (old) | 16.7 ± 2.8 | 17.0 ± 2.8 | 17.0 ± 2.8 | 1,294 |
| SFT v5a (v4c's own short passes) | 2.7 | 11.7 | 15.3 | 3,214 |
| SFT v6a (hindsight notes, 80–180 words) | 7.0 | 18.3 | 19.7 | 2,427 |
| SFT v6b (hindsight notes 50–110 words, code-only answers) | 11.7 ± 2.7 | 20.3 ± 2.2 | 20.5 ± 2.1 | 2,163 |

Retention and external suites (3 seeds):

| Suite | Base + thinking budget | GRPO v3 | v6a | v6b |
|---|---:|---:|---:|---:|
| CWEval-25, ≤1,024 | 11.0 | 14.3 | 15.3 | 18.7 ± 0.9 |
| CWEval-25, ≤2,048 | 18.3 | 14.3 | 19.3 | 19.0 ± 0.8 |
| Clinical-12, ≤2,048 | 10.0 | 6.3 | 9.3 | 7.3 |
| Clinical-12, ≤4,096 | 10.0 | 6.3 | 9.7 | 9.3 |
| Tool use, 12 | 12, 12, 12 (plain base) | not rerun | 11, 10, 11 | 11, 11, 11 |

Method for v6: every training task gets a verified answer (shortest sandbox-passing answer from any rollout, else the reference solution) and base Inkling writes short first-person audit notes leading to that answer; those notes are the reasoning target. v6b: 221 AppSec rows over 143 tasks (163 model answers, 58 references; 249 note samples dropped for length) plus 62 retention rows. Scripts: `scripts/overnight/gen_hindsight_short.py`, `build_sft_v6.py`. v5a failed because short verified answers existed only for the easier tasks.

**v6b is the current candidate.** It beats the best untrained setup at every cap on dev and CWEval, and beats GRPO v3 everywhere except dev at ≤2,048 tokens (11.7 vs 16.7). Known gaps: tool use 11 of 12, clinical slower to reach its score, 78 of 235 training tasks contributed no row, Q8 only (no bf16 check yet).

## 7c. v6b at full precision on a B200 (Dec 5)

`scripts/overnight/judge_eval.py` via `modal_eval.py`, stock Halo image, no token, nothing installed. Fresh dev, 30 tasks, seeds 42/43/44, cap 3,072, batch 45.

| v6b | Passes per seed | Mean | Runs hitting the cap |
|---|---|---:|---:|
| bf16, adapter kept separate | 21, 21, 20 | 20.7 | 9 of 90 |
| bf16, adapter merged into the weights | 17, 19, 16 | 17.3 | 10 of 90 |
| Local Q8 + GGUF adapter (6 seeds) | 18, 24, 21, 19, 19, 21 | 20.3 | (3 of 90 at a 4,096 cap) |

Merging the adapter into bf16 weights costs about 3 tasks; the command now keeps it separate by default. Publish the adapter, not merged weights. Speed on the B200: 117–128 tokens/s, 90 answers in 24–27 minutes, so a judged run of base plus adapter has to be far smaller than 30 tasks x 3 seeds. Rows: `results/overnight/bf16_v6b/`.

## 7d. v6c (Dec 5): training has plateaued

v6c fills the 92 tasks v6b's set had no row for (436 AppSec rows over 227 tasks + 122 retention). Fresh dev, six seeds:

| | ≤2,048 | ≤3,072 | ≤4,096 | finished |
|---|---:|---:|---:|---:|
| v6b | 11.7 ± 2.7 | 20.3 ± 2.2 | 20.5 ± 2.1 | 167/180 |
| v6c | 12.5 ± 2.4 | 20.7 ± 1.4 | 20.8 ± 1.3 | 176/180 |

Within noise; CWEval 18.0/19.3 (≤1,024/≤2,048), clinical 9.0, tools 11/11/12. v6b kept as candidate (already bf16-checked).

## 7e. Locked test set, run once (Dec 5): 70 tasks, Q8, temp 0.2, seeds 42-44, run cap 4,096

Mean passes of 70 (per-seed in brackets), counting only answers that finished within the cap:

| Condition | ≤1,024 | ≤2,048 | ≤3,072 | ≤4,096 | mean tokens | finished |
|---|---:|---:|---:|---:|---:|---:|
| sft_v6b (candidate) | 0.3 | 29.0 ± 3.0 [29,26,32] | 37.7 ± 1.2 [39,37,37] | 38.3 ± 1.2 [39,39,37] | 2,000 | 199/210 |
| sft_v3 (old) | 11.3 | 36.0 ± 2.0 [38,36,34] | 36.0 | 36.0 | 1,216 | 209/210 |
| grpo_v3_ep2 (old) | 12.3 | 35.0 ± 2.0 [37,35,33] | 35.0 | 35.0 | 1,205 | 210/210 |
| base + 512 thinking budget | 0 | 10.0 ± 1.0 | 34.3 ± 2.5 [32,34,37] | 38.7 ± 2.5 [36,39,41] | 2,622 | 192/210 |
| base + brevity prompt | 0 | 6.3 ± 2.9 | 26.3 ± 6.5 | 34.7 ± 5.0 [30,34,40] | 3,160 | 138/210 |
| base native (1 seed) | 0 | 0 | 0 | 0 | 4,096 | 0/70 |

What the test set says, plainly:

- **The dev-set lead of v6b did not replicate.** At 4,096 tokens v6b (38.3), base + thinking budget (38.7), sft_v3 (36.0) and grpo_v3 (35.0) are within about one seed-spread of each other. Task by task v6b vs base+budget is 19 better / 21 worse / 30 same; v6b vs sft_v3 is 19 / 20 / 31.
- **The token-efficiency result did replicate and is the robust one.** At ≤2,048 tokens: old models 35-36, v6b 29, best untrained setup 10. At ≤1,024: old models 11-12, everything else ~0. Native base never finishes inside 4,096 tokens.
- v6b beats base+budget at ≤3,072 by ~3 tasks (37.7 vs 34.3), about one spread.
- Finished-answer pass rate is similar everywhere (v6b 115/199, base+budget 116/192, sft_v3 108/209); only brevity base is higher (104/138) because it finishes only the easy ones.
- Twelve of 70 tasks are 0/9 for all of v6b, sft_v3 and base+budget (e.g. surcharge_formula_eval, label_spooler_shell_runner, iot_checkpoint_token_pickle): a ceiling attention-only SFT has not moved.

Candidate question this reopens: on security alone the old models match v6b at 40% fewer tokens; v6b's remaining advantage is retention (clinical 9.3 vs 4.7-6.3 of 12, CWEval 19.0 vs 14.3 of 25), which judges check.

## 8. Where the overnight run left the submission (superseded by 7b)

- No model trained so far beats the best untrained setup at a generous budget. Base + 512 thinking budget leads at 4,096 tokens on the fresh dev set, CWEval and clinical.
- The defensible claim today is the low-budget one: at a 2,048-token cap on unseen hand-written tasks, GRPO v3 passes 16.0 of 30 and SFT v3 15.7, against 3.0 for the best untrained setup. Both carry the clinical and tool-use regressions.
- v4c shows the other half: real reasoning traces give better repairs (88% of completed answers pass) and no retention loss, but not short outputs.
- Untested next step that follows from these two results: keep v4c's data recipe and select or shorten for length (for example GRPO from v4c with a token-length term, or distilling only traces under about 1,500 tokens once more tasks exist; only 46 of 235 tasks have one today).
- The locked test split (`data/fresh_test70.json`) has not been run for any model or baseline.

## 9. Judge-facing eval command (not solved)

`scripts/overnight/judge_eval.py` loads base and an adapter in bf16 with no server, key or absolute path, and grades in env-stripped subprocesses. It ran on an HF RTX PRO 6000 but only at about 73 tokens/s (batch 32 fell back to 16 on out-of-memory at a 2,048 cap); the job hit its 60-minute limit before the adapter pass and saved nothing. At that speed a 30-minute judge run covers roughly 100k generated tokens, so the judged eval must be a small subset or use a faster runtime. vLLM support for Inkling-2-Mini is unverified. The script also needs incremental saving.

## 10. Other open items

- `competition/submission.yaml` in the submission worktree still describes `grpo_v2_ep2`.
- Four old task families scored 0 of 16 in distillation; tests or prompt contract may be at fault.
- Training set t2 is 10 tasks short.
- All local numbers are Q8; only SFT v3 has a bf16 parity check.
- Expert-LoRA arm was not run (the GGUF converter handles attention LoRA only).

## 11. Cost

- Hugging Face: about $6.20 of $150 (smoke and throughput tests $0.85, parity $2.38, two eval-command attempts $2.90 with no usable output).
- Modal: four SFT runs on one B200 (v4a 8 minutes; the others not timed), estimated $6–10 of $200; not checked against the dashboard.
- Everything else ran on the local 5090.

## 12. Files

- Rows: `results/overnight/frontier/`, `fresh/`, `v4_regress/`, `distill/`, `parity/`; summaries `frontier_summary.json`, `fresh_summary.json`.
- Lovable bundle: `results/overnight/lovable_bundle/` (`frontier.json`, `heatmap.json`, `traces.json`).
- Adapters: `checkpoints/sft_v4{a,b,c,d}/` (PEFT and GGUF); training sets `data/sft_v4{a,b,c,d}.jsonl`.
- Scripts: `scripts/overnight/`, `modal_train_v4.py`.
