# Spend ledger (overnight Dec 3-4)
| When | Where | Job | Hardware | Minutes | Cost |
|---|---|---|---|---:|---:|
| 20:05 | HF | smoke-h200 | h200 $5.00/h | ~4 | ~$0.35 |
| 20:05 | HF | smoke-rtx-pro-6000 | rtx-pro-6000 $2.75/h | ~4 | ~$0.20 |
| 20:12 | HF | tput-rtx (batch-size throughput) | rtx-pro-6000 | ~6 | ~$0.30 |
| 20:34 | HF | parity-sft-v3-bf16 | rtx-pro-6000 | 52 | $2.38 |
- judge-v4a-dev (OOM at batch 48, ~3 min): ~$0.15
- Modal sft_v4a training (~8 min B200): ~$1.20
- judge-v4a-dev2 (hit its 60-min limit during the tuned phase at ~73 tok/s; no rows saved): ~$2.75
- Modal sft_v4b training: ~$2.00 (est., not checked against the dashboard)
- Modal sft_v4c, sft_v4d training: est. $2-3 each, not checked against the dashboard
- Modal sft_v5a, sft_v6a, sft_v6b training (Dec 4 daytime): est. $2-3 each, not checked against the dashboard
- Modal eval v6b dev bf16 merged (B200, ~28 min): ~$4
- Modal eval v6b dev bf16 unmerged (B200, ~30 min): ~$4.50
- Modal sft_v6c training: est. $3, not checked against the dashboard
- Dec 5: locked test70 run on the local 5090 (no cloud cost).
- Dec 5: judge eval timing, 24 test tasks base+v6b on B200, 12.5 min, ~$2
- Dec 10: Modal B200 bf16 reasoning_effort sweep on fresh_dev30 (4 baselines x 3 seeds, 12 parallel shards, ~19 min wall clock): ~$10
- Dec 10: Modal B200 bf16 locked fresh_test70 full eval (4 conditions x 3 seeds x 70 tasks, 24 parallel shards, ~33 min wall clock): ~$25
- Dec 10: Modal B200 single-command judge_eval.py verification (`--every 5 --seeds 42 --only both`): ~$1

