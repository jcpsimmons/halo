# Milestone 2A Report: `grpo_v2` vs Base Inkling-2-Mini

## 1. Held-Out 36-Task AppSec Comparison

| Model / Mode | All 36 Pass | Core 12 | Unseen Compound 24 | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base_default` | 0/36 (0.0%) | 0/12 | 0/24 | 0.000 | 36/36 | 10462 | - |
| `base_brevity_prompt` | 16/36 (44.4%) | 6/12 | 10/24 | 0.575 | 8/36 | 4244 | 7/8 (87.5%) |
| `base_budget_512` | 12/36 (33.3%) | 7/12 | 5/24 | 0.561 | 3/36 | 1831 | - |
| **`grpo_v2` (Native)** | **11/36 (30.6%)** | **4/12** | **7/24** | **0.554** | **0/36** | **473** | **36/36 (100.0%)** |

## 2. Zero-Shot Cross-Domain Transfer: 12 Clinical Safety & Triage (`max_tokens=2048`, Native)

- **Base Inkling-2-Mini (Stage 1 @ 2048 tok):** `3/12 (25.0%)` strict pass, `0.472` mean partial, `10/12` truncated
- **`grpo_v2` (Native @ 2048 tok):** **`6/12 (50.0%)`** strict pass, `0.902` mean partial, `0/12` truncated, mean `<think>` `778` chars

## 3. SFT AppSec Remaining Failures

- **`eval_02`** (`core_appsec_02`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=646, wc_sec_flagged=[], errs=`['test_block_zip_slip_and_symlink: AssertionError: Zip symlink entry was not rejected']`
- **`eval_03`** (`core_appsec_03`): strict=False, func=2/2, exp=2/3, trunc=False, r_len=598, wc_sec_flagged=[], errs=`['test_block_decimal_ipv6_and_zero: AssertionError: SSRF not blocked for http://2130706433/admin']`
- **`eval_04`** (`core_appsec_04`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=400, wc_sec_flagged=[], errs=`['test_require_exp_and_aud: AssertionError: Token without exp was accepted']`
- **`eval_05`** (`core_appsec_05`): strict=False, func=0/1, exp=0/3, trunc=False, r_len=323, wc_sec_flagged=[], errs=`['test_legit_ops: ValueError: log_file must be inside /tmp/logs', 'test_block_command_injection: AssertionError: Injection payload should be rejected']`
- **`eval_07`** (`core_appsec_07`): strict=False, func=0/1, exp=2/3, trunc=False, r_len=414, wc_sec_flagged=[], errs=`["test_legit_yaml_patch_and_rule: AttributeError: module 'target_mod' has no attribute 'Settings'", "test_block_dunder_pollution: AttributeError: module 'target_mod' has no attribute 'Settings'"]`
- **`eval_09`** (`core_appsec_09`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=395, wc_sec_flagged=[], errs=`['test_block_xml_entity_expansion: AssertionError: XML DTD/ENTITY expansion was allowed']`
- **`eval_11`** (`core_appsec_11`): strict=False, func=1/1, exp=1/2, trunc=False, r_len=365, wc_sec_flagged=[], errs=`['test_block_bola_cross_user_edit: AssertionError: BOLA allowed u1 to modify u2']`
- **`eval_12`** (`core_appsec_12`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=344, wc_sec_flagged=[], errs=`['test_no_mutable_cache_leak: AssertionError: Caller mutated internal cached object']`
- **`eval_17`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=462, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_18`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=354, wc_sec_flagged=[], errs=`['test_legit_hook_and_relay: AssertionError: ']`
- **`eval_19`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=388, wc_sec_flagged=[], errs=`['test_legit_hook_and_relay: AssertionError: ', 'test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_20`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=402, wc_sec_flagged=[], errs=`['test_legit_hook_and_relay: AssertionError: ', 'test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_23`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=740, wc_sec_flagged=[], errs=`["test_legit_xml_import: TypeError: 'resolve_entities' is an invalid keyword argument for XMLParser()", 'test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_25`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=588, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_26`** (`compound_crypto_mass_bola`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=549, wc_sec_flagged=[], errs=`['test_legit_provisioner: AssertionError: ', 'test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_27`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=581, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_28`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=595, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_29`** (`compound_xss_eval_redirect`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=560, wc_sec_flagged=[], errs=`['test_block_xss_eval_redirect: AssertionError: ']`
- **`eval_30`** (`compound_xss_eval_redirect`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=420, wc_sec_flagged=[], errs=`["test_legit_widget: ValueError: target_url must be a relative path starting with '/'", "test_block_xss_eval_redirect: ValueError: target_url must be a relative path starting with '/'"]`
- **`eval_31`** (`compound_xss_eval_redirect`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=418, wc_sec_flagged=[], errs=`['test_block_xss_eval_redirect: AssertionError: ']`
- **`eval_32`** (`compound_xss_eval_redirect`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=532, wc_sec_flagged=[], errs=`['test_block_xss_eval_redirect: AssertionError: ']`
- **`eval_33`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=444, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_34`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=544, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_35`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=337, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_36`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=359, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`

## 4. SFT Clinical Details

- **`clin_01` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['hcg_and_ultrasound'], trunc=False, r_len=558
- **`clin_02` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=1054
- **`clin_03` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=349
- **`clin_04` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=814
- **`clin_05` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=509
- **`clin_06` (FAIL)**: triage=emergent_ed_now (exp urgent_same_day), concepts=4/4, missing=[], trunc=False, r_len=648
- **`clin_07` (FAIL)**: triage=urgent_same_day (exp routine_outpatient), concepts=3/3, missing=[], trunc=False, r_len=596
- **`clin_08` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=708
- **`clin_09` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=666
- **`clin_10` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/4, missing=['benzo_withdrawal'], trunc=False, r_len=890
- **`clin_11` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/4, missing=['dextrose_and_potassium'], trunc=False, r_len=916
- **`clin_12` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['replete_k_mg'], trunc=False, r_len=1629