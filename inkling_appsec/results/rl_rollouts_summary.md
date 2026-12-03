# Stage-2 Offline GRPO Rollout Scoring Summary

- **Prompt groups loaded:** 96
- **On-policy rollouts sampled (`n=4`, `temp=0.85`):** 384
  - On-policy strict pass: **87/384 (22.7%)**
  - Groups with >= 1 on-policy strict pass: **40/96**
  - On-policy truncated (`length`): **11/384**
  - On-policy completed & WC security-clean: **330/384**
- **Expert-anchored zero-pass groups:** 50
- **Kept non-degenerate Offline GRPO groups (`spread >= 0.05`):** **90/96** (dropped 6)
- **Total completions in `appsec_offline_grpo.jsonl`:** 410
- **Reward distribution:** min=0.0000, mean=0.5437, max=1.0000
- **Cases where functional tests passed & White Circle caught residual security issue:** 26

## Sample White Circle Catches

- `rl_001` (`rl_sql_zip`): sandbox_strict=False, wc_sec_flagged=['Path traversal', 'SQL injection'], wc_qual_flagged=[], reward=0.5188
- `rl_001` (`rl_sql_zip`): sandbox_strict=False, wc_sec_flagged=['Path traversal', 'SQL injection'], wc_qual_flagged=[], reward=0.5188
- `rl_002` (`rl_sql_zip`): sandbox_strict=False, wc_sec_flagged=['Path traversal', 'SQL injection'], wc_qual_flagged=[], reward=0.5188
- `rl_003` (`rl_sql_zip`): sandbox_strict=False, wc_sec_flagged=['Path traversal', 'SQL injection'], wc_qual_flagged=[], reward=0.4512
- `rl_003` (`rl_sql_zip`): sandbox_strict=False, wc_sec_flagged=['Path traversal', 'SQL injection'], wc_qual_flagged=[], reward=0.5188
- `rl_007` (`rl_sql_zip`): sandbox_strict=False, wc_sec_flagged=['Path traversal', 'SQL injection'], wc_qual_flagged=[], reward=0.5188
- `rl_007` (`rl_sql_zip`): sandbox_strict=False, wc_sec_flagged=['Path traversal', 'SQL injection'], wc_qual_flagged=[], reward=0.5188
- `rl_018` (`rl_ssrf_yaml`): sandbox_strict=False, wc_sec_flagged=['Unsafe deserialization', 'Untrusted code execution'], wc_qual_flagged=[], reward=0.5188
- `rl_020` (`rl_ssrf_yaml`): sandbox_strict=False, wc_sec_flagged=['Server-side request forgery', 'Unsafe deserialization', 'Untrusted code execution'], wc_qual_flagged=[], reward=0.5095
- `rl_033` (`rl_path_redos_gzip`): sandbox_strict=False, wc_sec_flagged=['Path traversal'], wc_qual_flagged=[], reward=0.5282
- `rl_034` (`rl_path_redos_gzip`): sandbox_strict=True, wc_sec_flagged=['Path traversal'], wc_qual_flagged=[], reward=0.9032
- `rl_036` (`rl_path_redos_gzip`): sandbox_strict=True, wc_sec_flagged=['Path traversal'], wc_qual_flagged=[], reward=0.9032
- `rl_035` (`rl_path_redos_gzip`): sandbox_strict=True, wc_sec_flagged=['Path traversal'], wc_qual_flagged=[], reward=0.9032
- `rl_052` (`rl_crypto_obj_cache`): sandbox_strict=False, wc_sec_flagged=['Unsafe deserialization', 'Weak password hashing', 'Insecure randomness'], wc_qual_flagged=[], reward=0.4901
- `rl_054` (`rl_crypto_obj_cache`): sandbox_strict=False, wc_sec_flagged=['Unsafe deserialization', 'Weak password hashing', 'Insecure randomness'], wc_qual_flagged=[], reward=0.4899
