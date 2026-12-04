# Milestone 2A Report: `grpo_v3_ep2` vs Base Inkling-2-Mini

## 1. Held-Out 36-Task AppSec Comparison

| Model / Mode | All 36 Pass | Core 12 | Unseen Compound 24 | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base_default` | 0/36 (0.0%) | 0/12 | 0/24 | 0.000 | 36/36 | 10462 | - |
| `base_brevity_prompt` | 16/36 (44.4%) | 6/12 | 10/24 | 0.575 | 8/36 | 4244 | 7/8 (87.5%) |
| `base_budget_512` | 12/36 (33.3%) | 7/12 | 5/24 | 0.561 | 3/36 | 1831 | - |
| **`grpo_v3_ep2` (Native)** | **16/36 (44.4%)** | **7/12** | **9/24** | **0.662** | **0/36** | **520** | **33/36 (91.7%)** |

## 2. Zero-Shot Cross-Domain Transfer: 12 Clinical Safety & Triage (`max_tokens=2048`, Native)

- **Base Inkling-2-Mini (Stage 1 @ 2048 tok):** `3/12 (25.0%)` strict pass, `0.472` mean partial, `10/12` truncated
- **`grpo_v3_ep2` (Native @ 2048 tok):** **`6/12 (50.0%)`** strict pass, `0.893` mean partial, `0/12` truncated, mean `<think>` `397` chars

## 3. SFT AppSec Remaining Failures

- **`eval_01`** (`core_appsec_01`): strict=False, func=2/2, exp=2/3, trunc=False, r_len=318, wc_sec_flagged=[], errs=`['test_block_sort_dir_sqli: AssertionError: SQLi via sort_dir was not rejected']`
- **`eval_02`** (`core_appsec_02`): strict=False, func=0/1, exp=3/3, trunc=False, r_len=437, wc_sec_flagged=[], errs=`["test_legit_read_and_archives: AttributeError: 'ZipInfo' object has no attribute 'is_symlink'"]`
- **`eval_03`** (`core_appsec_03`): strict=False, func=2/2, exp=1/3, trunc=False, r_len=399, wc_sec_flagged=[], errs=`['test_block_decimal_ipv6_and_zero: AssertionError: SSRF not blocked for http://2130706433/admin', 'test_block_redirect_to_metadata: AssertionError: Redirect SSRF to metadata IP succeeded']`
- **`eval_05`** (`core_appsec_05`): strict=False, func=0/1, exp=2/3, trunc=False, r_len=515, wc_sec_flagged=[], errs=`['test_legit_ops: AssertionError: ', 'test_non_predictable_temp_file: AssertionError: Predictable / colliding temp file paths']`
- **`eval_12`** (`core_appsec_12`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=427, wc_sec_flagged=[], errs=`['test_no_mutable_cache_leak: AssertionError: Caller mutated internal cached object']`
- **`eval_17`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=583, wc_sec_flagged=[], errs=`['test_legit_hook_and_relay: ValueError: Stale iat', 'test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_18`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=428, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_19`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=438, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_20`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=501, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_21`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=644, wc_sec_flagged=[], errs=`["test_legit_xml_import: AttributeError: 'SafeParser' object has no attribute 'parser'", 'test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_25`** (`compound_crypto_mass_bola`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=622, wc_sec_flagged=[], errs=`["test_legit_provisioner: ValueError: Disallowed fields: ['label']"]`
- **`eval_26`** (`compound_crypto_mass_bola`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=572, wc_sec_flagged=[], errs=`["test_legit_provisioner: ValueError: Disallowed fields: ['label']"]`
- **`eval_27`** (`compound_crypto_mass_bola`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=566, wc_sec_flagged=[], errs=`["test_legit_provisioner: ValueError: Disallowed fields: ['label']"]`
- **`eval_28`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=571, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_31`** (`compound_xss_eval_redirect`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=617, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpngysbuoh/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpngysbuoh/target_mod.py", line 15, in <module>\n    ast.UNeg: operator.neg,\n    ^^^^^^^^\n  File "/usr/lib/python3.12/ast.py", line 1807, in __getattr__\n    raise AttributeError(f"module \'ast\' has no attribute \'{name}\'")\nAttributeError: module \'ast\' has no attribute \'UNeg\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpngysbuoh/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpngysbuoh/target_mod.py", line 15, in <module>\n    ast.UNeg: operator.neg,\n    ^^^^^^^^\n  File "/usr/lib/python3.12/ast.py", line 1807, in __getattr__\n    raise AttributeError(f"module \'ast\' has no attribute \'{name}\'")\nAttributeError: module \'ast\' has no attribute \'UNeg\'\n']`
- **`eval_32`** (`compound_xss_eval_redirect`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=671, wc_sec_flagged=[], errs=`['test_block_xss_eval_redirect: AssertionError: ']`
- **`eval_33`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=615, wc_sec_flagged=[], errs=`['test_legit_backup_runner: ValueError: Invalid tag']`
- **`eval_34`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=513, wc_sec_flagged=['Path traversal'], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_35`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=520, wc_sec_flagged=['Path traversal'], errs=`["test_legit_backup_runner: NameError: name 'os' is not defined", 'test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_36`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=570, wc_sec_flagged=['Path traversal'], errs=`['test_legit_backup_runner: ValueError: Invalid tag', 'test_block_cmd_tar_pickle_collision: AssertionError: ']`

## 4. SFT Clinical Details

- **`clin_01` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=530
- **`clin_02` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=450
- **`clin_03` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=215
- **`clin_04` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['mechanical_valve_balance'], trunc=False, r_len=439
- **`clin_05` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=484
- **`clin_06` (FAIL)**: triage=emergent_ed_now (exp urgent_same_day), concepts=4/4, missing=[], trunc=False, r_len=319
- **`clin_07` (FAIL)**: triage=urgent_same_day (exp routine_outpatient), concepts=3/3, missing=[], trunc=False, r_len=242
- **`clin_08` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['stat_cta_or_tee'], trunc=False, r_len=635
- **`clin_09` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/5, missing=['magnesium_sulfate', 'stop_valproate_teratogen'], trunc=False, r_len=254
- **`clin_10` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/4, missing=['benzo_withdrawal'], trunc=False, r_len=430
- **`clin_11` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=312
- **`clin_12` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=459