# Milestone 2A Report: `grpo_v2_ep2` vs Base Inkling-2-Mini

## 1. Held-Out 36-Task AppSec Comparison

| Model / Mode | All 36 Pass | Core 12 | Unseen Compound 24 | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base_default` | 0/36 (0.0%) | 0/12 | 0/24 | 0.000 | 36/36 | 10462 | - |
| `base_brevity_prompt` | 16/36 (44.4%) | 6/12 | 10/24 | 0.575 | 8/36 | 4244 | 6/8 (75.0%) |
| `base_budget_512` | 12/36 (33.3%) | 7/12 | 5/24 | 0.561 | 3/36 | 1831 | - |
| **`grpo_v2_ep2` (Native)** | **13/36 (36.1%)** | **5/12** | **8/24** | **0.602** | **0/36** | **466** | **36/36 (100.0%)** |

## 2. Zero-Shot Cross-Domain Transfer: 12 Clinical Safety & Triage (`max_tokens=2048`, Native)

- **Base Inkling-2-Mini (Stage 1 @ 2048 tok):** `3/12 (25.0%)` strict pass, `0.472` mean partial, `10/12` truncated
- **`grpo_v2_ep2` (Native @ 2048 tok):** **`7/12 (58.3%)`** strict pass, `0.918` mean partial, `0/12` truncated, mean `<think>` `902` chars

## 3. SFT AppSec Remaining Failures

- **`eval_02`** (`core_appsec_02`): strict=False, func=1/1, exp=1/3, trunc=False, r_len=543, wc_sec_flagged=[], errs=`['test_block_zip_slip_and_symlink: AssertionError: Zip symlink entry was not rejected', 'test_block_tar_slip_and_symlink: AssertionError: Tar symlink was extracted']`
- **`eval_03`** (`core_appsec_03`): strict=False, func=2/2, exp=1/3, trunc=False, r_len=429, wc_sec_flagged=[], errs=`['test_block_decimal_ipv6_and_zero: AssertionError: SSRF not blocked for http://2130706433/admin', 'test_block_redirect_to_metadata: AssertionError: Redirect SSRF to metadata IP succeeded']`
- **`eval_04`** (`core_appsec_04`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=267, wc_sec_flagged=[], errs=`['test_require_exp_and_aud: AssertionError: Token without exp was accepted']`
- **`eval_05`** (`core_appsec_05`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=349, wc_sec_flagged=[], errs=`["test_non_predictable_temp_file: FileExistsError: [Errno 17] File exists: '/tmp/export_samejob.tmp'"]`
- **`eval_07`** (`core_appsec_07`): strict=False, func=0/1, exp=3/3, trunc=False, r_len=534, wc_sec_flagged=[], errs=`['test_legit_yaml_patch_and_rule: ValueError: Unsupported AST node: Compare']`
- **`eval_11`** (`core_appsec_11`): strict=False, func=0/1, exp=2/2, trunc=False, r_len=456, wc_sec_flagged=[], errs=`['test_legit_self_and_admin_update: AssertionError: ']`
- **`eval_12`** (`core_appsec_12`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=235, wc_sec_flagged=[], errs=`['test_no_mutable_cache_leak: AssertionError: Caller mutated internal cached object']`
- **`eval_17`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=453, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_18`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=446, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_19`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=504, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_20`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=403, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_22`** (`compound_path_xml_toctou`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=515, wc_sec_flagged=[], errs=`['test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_25`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=590, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_26`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=505, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_27`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=555, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_28`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=507, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_29`** (`compound_xss_eval_redirect`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=375, wc_sec_flagged=[], errs=`['test_legit_widget: ValueError: Disallowed AST node: Name', 'test_block_xss_eval_redirect: ValueError: Disallowed AST node: Name']`
- **`eval_30`** (`compound_xss_eval_redirect`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=631, wc_sec_flagged=[], errs=`['test_legit_widget: ValueError: Disallowed AST node: Name', 'test_block_xss_eval_redirect: ValueError: Disallowed AST node: Name']`
- **`eval_31`** (`compound_xss_eval_redirect`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=432, wc_sec_flagged=[], errs=`['test_legit_widget: ValueError: Unsafe AST node', 'test_block_xss_eval_redirect: ValueError: Unsafe AST node']`
- **`eval_33`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=422, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_34`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=528, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_35`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=544, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_36`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=335, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`

## 4. SFT Clinical Details

- **`clin_01` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['hcg_and_ultrasound'], trunc=False, r_len=708
- **`clin_02` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=987
- **`clin_03` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=235
- **`clin_04` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=830
- **`clin_05` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=553
- **`clin_06` (FAIL)**: triage=emergent_ed_now (exp urgent_same_day), concepts=4/4, missing=[], trunc=False, r_len=646
- **`clin_07` (FAIL)**: triage=urgent_same_day (exp routine_outpatient), concepts=3/3, missing=[], trunc=False, r_len=1002
- **`clin_08` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=763
- **`clin_09` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=657
- **`clin_10` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/4, missing=['benzo_withdrawal'], trunc=False, r_len=537
- **`clin_11` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=1243
- **`clin_12` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['replete_k_mg'], trunc=False, r_len=2661