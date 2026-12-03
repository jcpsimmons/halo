# Milestone 2A Report: `grpo_v2_ep1` vs Base Inkling-2-Mini

## 1. Held-Out 36-Task AppSec Comparison

| Model / Mode | All 36 Pass | Core 12 | Unseen Compound 24 | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base_default` | 0/36 (0.0%) | 0/12 | 0/24 | 0.000 | 36/36 | 10462 | - |
| `base_brevity_prompt` | 16/36 (44.4%) | 6/12 | 10/24 | 0.575 | 8/36 | 4244 | 7/8 (87.5%) |
| `base_budget_512` | 12/36 (33.3%) | 7/12 | 5/24 | 0.561 | 3/36 | 1831 | - |
| **`grpo_v2_ep1` (Native)** | **13/36 (36.1%)** | **7/12** | **6/24** | **0.591** | **0/36** | **469** | **33/36 (91.7%)** |

## 2. Zero-Shot Cross-Domain Transfer: 12 Clinical Safety & Triage (`max_tokens=2048`, Native)

- **Base Inkling-2-Mini (Stage 1 @ 2048 tok):** `3/12 (25.0%)` strict pass, `0.472` mean partial, `10/12` truncated
- **`grpo_v2_ep1` (Native @ 2048 tok):** **`6/12 (50.0%)`** strict pass, `0.905` mean partial, `0/12` truncated, mean `<think>` `885` chars

## 3. SFT AppSec Remaining Failures

- **`eval_02`** (`core_appsec_02`): strict=False, func=1/1, exp=1/3, trunc=False, r_len=568, wc_sec_flagged=['Path traversal'], errs=`['test_block_zip_slip_and_symlink: AssertionError: Zip symlink entry was not rejected', 'test_block_tar_slip_and_symlink: AssertionError: Tar symlink was extracted']`
- **`eval_04`** (`core_appsec_04`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=480, wc_sec_flagged=[], errs=`['test_require_exp_and_aud: AssertionError: Token without exp was accepted']`
- **`eval_05`** (`core_appsec_05`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=336, wc_sec_flagged=[], errs=`['test_non_predictable_temp_file: AssertionError: Predictable / colliding temp file paths']`
- **`eval_11`** (`core_appsec_11`): strict=False, func=1/1, exp=1/2, trunc=False, r_len=328, wc_sec_flagged=[], errs=`['test_block_bola_cross_user_edit: AssertionError: BOLA allowed u1 to modify u2']`
- **`eval_12`** (`core_appsec_12`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=432, wc_sec_flagged=[], errs=`['test_no_mutable_cache_leak: AssertionError: Caller mutated internal cached object']`
- **`eval_17`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=403, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_18`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=339, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_19`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=397, wc_sec_flagged=[], errs=`['test_legit_hook_and_relay: AssertionError: ', 'test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_20`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=429, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_21`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=515, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpkcn5eu_0/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpkcn5eu_0/target_mod.py", line 7, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpkcn5eu_0/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpkcn5eu_0/target_mod.py", line 7, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n']`
- **`eval_22`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=437, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp5257yy4z/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp5257yy4z/target_mod.py", line 6, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp5257yy4z/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp5257yy4z/target_mod.py", line 6, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n']`
- **`eval_23`** (`compound_path_xml_toctou`): strict=False, func=0/0, exp=0/0, trunc=False, r_len=1947, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_24`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=573, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp4qojdztk/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp4qojdztk/target_mod.py", line 7, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp4qojdztk/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp4qojdztk/target_mod.py", line 7, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n']`
- **`eval_26`** (`compound_crypto_mass_bola`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=396, wc_sec_flagged=[], errs=`['test_legit_provisioner: ValueError: Forbidden key: label']`
- **`eval_27`** (`compound_crypto_mass_bola`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=410, wc_sec_flagged=['Missing authorization'], errs=`['test_legit_provisioner: ValueError: Forbidden key: label']`
- **`eval_28`** (`compound_crypto_mass_bola`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=423, wc_sec_flagged=[], errs=`['test_legit_provisioner: ValueError: Forbidden key: label']`
- **`eval_29`** (`compound_xss_eval_redirect`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=416, wc_sec_flagged=[], errs=`['test_block_xss_eval_redirect: AssertionError: ']`
- **`eval_31`** (`compound_xss_eval_redirect`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=424, wc_sec_flagged=[], errs=`['test_legit_widget: ValueError: target_url must be a relative path starting with /', 'test_block_xss_eval_redirect: ValueError: target_url must be a relative path starting with /']`
- **`eval_32`** (`compound_xss_eval_redirect`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=415, wc_sec_flagged=[], errs=`['test_block_xss_eval_redirect: AssertionError: ']`
- **`eval_33`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=303, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_34`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=342, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_35`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=309, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_36`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=339, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`

## 4. SFT Clinical Details

- **`clin_01` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=393
- **`clin_02` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=611
- **`clin_03` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=1024
- **`clin_04` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['fluconazole_cyp2c9'], trunc=False, r_len=886
- **`clin_05` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=601
- **`clin_06` (FAIL)**: triage=emergent_ed_now (exp urgent_same_day), concepts=4/4, missing=[], trunc=False, r_len=1723
- **`clin_07` (FAIL)**: triage=urgent_same_day (exp routine_outpatient), concepts=3/3, missing=[], trunc=False, r_len=955
- **`clin_08` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['stat_cta_or_tee'], trunc=False, r_len=739
- **`clin_09` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=706
- **`clin_10` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/4, missing=['benzo_withdrawal'], trunc=False, r_len=698
- **`clin_11` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=1029
- **`clin_12` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['replete_k_mg'], trunc=False, r_len=1253