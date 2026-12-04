# Stage-2 Offline GRPO Rollout Scoring Summary

- **Prompt groups loaded:** 72
- **On-policy rollouts sampled (`n=4`, `temp=0.85`):** 288
  - On-policy strict pass: **129/288 (44.8%)**
  - Groups with >= 1 on-policy strict pass: **49/72**
  - On-policy truncated (`length`): **2/288**
  - On-policy completed & WC security-clean: **284/288**
- **Expert-anchored zero-pass groups:** 23
- **Kept non-degenerate Offline GRPO groups (`spread >= 0.05`):** **60/72** (dropped 12)
- **Total completions in `appsec_offline_grpo_v3.jsonl`:** 263
- **Reward distribution:** min=0.0000, mean=0.5605, max=1.0000
- **Cases where functional tests passed & White Circle caught residual security issue:** 1

## Sample White Circle Catches

- `sft_cmp_021` (`sft_cmp_cmd_tar_pickle`): sandbox_strict=True, wc_sec_flagged=['Path traversal'], wc_qual_flagged=[], reward=0.9032
