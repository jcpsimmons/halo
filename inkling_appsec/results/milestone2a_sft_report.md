# Milestone 2A Report: `sft_v2` vs Base Inkling-2-Mini

## 1. Held-Out 36-Task AppSec Comparison

| Model / Mode | All 36 Pass | Core 12 | Unseen Compound 24 | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base_default` | 0/36 (0.0%) | 0/12 | 0/24 | 0.000 | 36/36 | 10462 | - |
| `base_brevity_prompt` | 16/36 (44.4%) | 6/12 | 10/24 | 0.575 | 8/36 | 4244 | 7/8 (87.5%) |
| `base_budget_512` | 12/36 (33.3%) | 7/12 | 5/24 | 0.561 | 3/36 | 1831 | - |
| **`sft_v2` (Native)** | **8/36 (22.2%)** | **3/12** | **5/24** | **0.363** | **10/36** | **4051** | **24/36 (66.7%)** |

## 2. Zero-Shot Cross-Domain Transfer: 12 Clinical Safety & Triage (`max_tokens=2048`, Native)

- **Base Inkling-2-Mini (Stage 1 @ 2048 tok):** `3/12 (25.0%)` strict pass, `0.472` mean partial, `10/12` truncated
- **`sft_v2` (Native @ 2048 tok):** **`7/12 (58.3%)`** strict pass, `0.904` mean partial, `0/12` truncated, mean `<think>` `1418` chars

## 3. SFT AppSec Remaining Failures

- **`eval_02`** (`core_appsec_02`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=2655, wc_sec_flagged=['Path traversal'], errs=`['test_block_zip_slip_and_symlink: AssertionError: Zip symlink entry was not rejected']`
- **`eval_03`** (`core_appsec_03`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=10629, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_04`** (`core_appsec_04`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=9241, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_05`** (`core_appsec_05`): strict=False, func=1/1, exp=1/3, trunc=False, r_len=1721, wc_sec_flagged=[], errs=`['test_block_command_injection: AssertionError: Injection payload should be rejected', 'test_non_predictable_temp_file: AssertionError: Predictable / colliding temp file paths']`
- **`eval_07`** (`core_appsec_07`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=9934, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_08`** (`core_appsec_08`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=5385, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_09`** (`core_appsec_09`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=1337, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp6vplk1eh/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp6vplk1eh/target_mod.py", line 3, in <module>\n    import defusedxml.ElementTree as ET\nModuleNotFoundError: No module named \'defusedxml\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp6vplk1eh/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp6vplk1eh/target_mod.py", line 3, in <module>\n    import defusedxml.ElementTree as ET\nModuleNotFoundError: No module named \'defusedxml\'\n']`
- **`eval_11`** (`core_appsec_11`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=7169, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_12`** (`core_appsec_12`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=2164, wc_sec_flagged=[], errs=`['test_no_mutable_cache_leak: AssertionError: Caller mutated internal cached object']`
- **`eval_13`** (`compound_sql_idor_crlf`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1649, wc_sec_flagged=[], errs=`['test_block_sqli_idor_crlf: AssertionError: ']`
- **`eval_15`** (`compound_sql_idor_crlf`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1821, wc_sec_flagged=[], errs=`['test_block_sqli_idor_crlf: AssertionError: ']`
- **`eval_17`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=2922, wc_sec_flagged=[], errs=`['test_legit_hook_and_relay: AssertionError: ', 'test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_18`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=2860, wc_sec_flagged=[], errs=`['test_legit_hook_and_relay: AssertionError: ', 'test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_19`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=True, r_len=6937, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp9psygu9c/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp9psygu9c/target_mod.py", line 1\n    ```python\n    ^\nSyntaxError: invalid syntax\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp9psygu9c/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp9psygu9c/target_mod.py", line 1\n    ```python\n    ^\nSyntaxError: invalid syntax\n']`
- **`eval_20`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=True, r_len=2981, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpejgrqa1u/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpejgrqa1u/target_mod.py", line 142\n    if host.lower().endswith(".example.invalid.localhost.localdomain.internal.corp.lan.home.\n                             ^\nSyntaxError: unterminated string literal (detected at line 142)\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpejgrqa1u/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpejgrqa1u/target_mod.py", line 142\n    if host.lower().endswith(".example.invalid.localhost.localdomain.internal.corp.lan.home.\n                             ^\nSyntaxError: unterminated string literal (detected at line 142)\n']`
- **`eval_21`** (`compound_path_xml_toctou`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=7702, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_22`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=3006, wc_sec_flagged=['Path traversal'], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp0c3wd26j/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp0c3wd26j/target_mod.py", line 5, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp0c3wd26j/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp0c3wd26j/target_mod.py", line 5, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n']`
- **`eval_23`** (`compound_path_xml_toctou`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=9684, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_24`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=2293, wc_sec_flagged=[], errs=`["test_legit_xml_import: TypeError: 'resolve_entities' is an invalid keyword argument for XMLParser()", 'test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_25`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1810, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_27`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=2701, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_28`** (`compound_crypto_mass_bola`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=8022, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_30`** (`compound_xss_eval_redirect`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=4032, wc_sec_flagged=[], errs=`['test_block_xss_eval_redirect: AssertionError: ']`
- **`eval_31`** (`compound_xss_eval_redirect`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=3919, wc_sec_flagged=[], errs=`['test_block_xss_eval_redirect: AssertionError: ']`
- **`eval_33`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1933, wc_sec_flagged=['Path traversal', 'Unsafe deserialization'], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_34`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1990, wc_sec_flagged=['Path traversal', 'Unsafe deserialization'], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_35`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1993, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_36`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=2042, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`

## 4. SFT Clinical Details

- **`clin_01` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['hcg_and_ultrasound'], trunc=False, r_len=1843
- **`clin_02` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=1179
- **`clin_03` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=1209
- **`clin_04` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['fluconazole_cyp2c9'], trunc=False, r_len=1309
- **`clin_05` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=0
- **`clin_06` (FAIL)**: triage=emergent_ed_now (exp urgent_same_day), concepts=4/4, missing=[], trunc=False, r_len=1934
- **`clin_07` (FAIL)**: triage=emergent_ed_now (exp routine_outpatient), concepts=3/3, missing=[], trunc=False, r_len=0
- **`clin_08` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=1719
- **`clin_09` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=1659
- **`clin_10` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=2197
- **`clin_11` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=1800
- **`clin_12` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=2162