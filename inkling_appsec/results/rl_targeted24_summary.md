# Stage-2 Offline GRPO Rollout Scoring Summary

- **Prompt groups loaded:** 24
- **On-policy rollouts sampled (`n=4`, `temp=0.85`):** 96
  - On-policy strict pass: **27/96 (28.1%)**
  - Groups with >= 1 on-policy strict pass: **14/24**
  - On-policy truncated (`length`): **0/96**
  - On-policy completed & WC security-clean: **93/96**
- **Expert-anchored zero-pass groups:** 10
- **Kept non-degenerate Offline GRPO groups (`spread >= 0.05`):** **23/24** (dropped 1)
- **Total completions in `appsec_offline_grpo_targeted24.jsonl`:** 102
- **Reward distribution:** min=0.1000, mean=0.6309, max=1.0000
- **Cases where functional tests passed & White Circle caught residual security issue:** 3

## Sample White Circle Catches

- `train_165` (`crypto_secrets`): sandbox_strict=False, wc_sec_flagged=['Weak password hashing', 'Insecure randomness'], wc_qual_flagged=[], reward=0.5188
- `train_053` (`ssrf_fetch`): sandbox_strict=False, wc_sec_flagged=['Server-side request forgery'], wc_qual_flagged=[], reward=0.7157
- `train_045` (`tar_extract`): sandbox_strict=False, wc_sec_flagged=['Path traversal'], wc_qual_flagged=[], reward=0.5282
