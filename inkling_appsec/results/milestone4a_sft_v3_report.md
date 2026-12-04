# Milestone 2A Report: `sft_v3` vs Base Inkling-2-Mini

## 1. Held-Out 36-Task AppSec Comparison

| Model / Mode | All 36 Pass | Core 12 | Unseen Compound 24 | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base_default` | 0/36 (0.0%) | 0/12 | 0/24 | 0.000 | 36/36 | 10462 | - |
| `base_brevity_prompt` | 16/36 (44.4%) | 6/12 | 10/24 | 0.575 | 8/36 | 4244 | 7/8 (87.5%) |
| `base_budget_512` | 12/36 (33.3%) | 7/12 | 5/24 | 0.561 | 3/36 | 1831 | - |
| **`sft_v3` (Native)** | **16/36 (44.4%)** | **8/12** | **8/24** | **0.578** | **0/36** | **512** | **35/36 (97.2%)** |

## 2. Zero-Shot Cross-Domain Transfer: 12 Clinical Safety & Triage (`max_tokens=2048`, Native)

- **Base Inkling-2-Mini (Stage 1 @ 2048 tok):** `3/12 (25.0%)` strict pass, `0.472` mean partial, `10/12` truncated
- **`sft_v3` (Native @ 2048 tok):** **`5/12 (41.7%)`** strict pass, `0.885` mean partial, `0/12` truncated, mean `<think>` `314` chars

## 3. SFT AppSec Remaining Failures

- **`eval_01`** (`core_appsec_01`): strict=False, func=2/2, exp=2/3, trunc=False, r_len=335, wc_sec_flagged=[], errs=`['test_block_sort_dir_sqli: AssertionError: SQLi via sort_dir was not rejected']`
- **`eval_05`** (`core_appsec_05`): strict=False, func=0/1, exp=2/3, trunc=False, r_len=620, wc_sec_flagged=[], errs=`['test_legit_ops: AssertionError: ', "test_non_predictable_temp_file: FileExistsError: [Errno 17] File exists: '/tmp/export_samejob.tmp'"]`
- **`eval_09`** (`core_appsec_09`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=507, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpuufky10f/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpuufky10f/target_mod.py", line 4, in <module>\n    import defused.etree.ElementTree as DET\nModuleNotFoundError: No module named \'defused\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpuufky10f/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpuufky10f/target_mod.py", line 4, in <module>\n    import defused.etree.ElementTree as DET\nModuleNotFoundError: No module named \'defused\'\n']`
- **`eval_12`** (`core_appsec_12`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=315, wc_sec_flagged=[], errs=`['test_no_mutable_cache_leak: AssertionError: Caller mutated internal cached object']`
- **`eval_13`** (`compound_sql_idor_crlf`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=396, wc_sec_flagged=[], errs=`['test_block_sqli_idor_crlf: AssertionError: ']`
- **`eval_17`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=514, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp5_8_jhw9/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp5_8_jhw9/target_mod.py", line 78\n    abs_loc = urllib.parse.urljoin(url, loc)\n    ^\nIndentationError: expected an indented block after \'if\' statement on line 77\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmp5_8_jhw9/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmp5_8_jhw9/target_mod.py", line 78\n    abs_loc = urllib.parse.urljoin(url, loc)\n    ^\nIndentationError: expected an indented block after \'if\' statement on line 77\n']`
- **`eval_18`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=535, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_19`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=611, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_21`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=584, wc_sec_flagged=[], errs=`["test_legit_xml_import: TypeError: 'resolve_entities' is an invalid keyword argument for XMLParser()", 'test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_23`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=474, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmphi6xcf6b/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmphi6xcf6b/target_mod.py", line 6, in <module>\n    import defusedxml.ElementTree as DfET\nModuleNotFoundError: No module named \'defusedxml\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmphi6xcf6b/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmphi6xcf6b/target_mod.py", line 6, in <module>\n    import defusedxml.ElementTree as DfET\nModuleNotFoundError: No module named \'defusedxml\'\n']`
- **`eval_24`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=561, wc_sec_flagged=[], errs=`["test_legit_xml_import: TypeError: 'resolve_entities' is an invalid keyword argument for XMLParser()", 'test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_25`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=534, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_26`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=503, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_27`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=549, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_28`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=607, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_32`** (`compound_xss_eval_redirect`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=478, wc_sec_flagged=[], errs=`['test_legit_widget: ValueError: Invalid target_url', 'test_block_xss_eval_redirect: ValueError: Invalid target_url']`
- **`eval_33`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=665, wc_sec_flagged=[], errs=`['test_legit_backup_runner: ValueError: Invalid tag']`
- **`eval_34`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=573, wc_sec_flagged=[], errs=`['test_legit_backup_runner: ValueError: Invalid tag', 'test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_35`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=587, wc_sec_flagged=[], errs=`['test_legit_backup_runner: ValueError: Invalid tag', 'test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_36`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=560, wc_sec_flagged=['Path traversal'], errs=`['test_legit_backup_runner: ValueError: Invalid tag', 'test_block_cmd_tar_pickle_collision: AssertionError: ']`

## 4. SFT Clinical Details

- **`clin_01` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/5, missing=['emergent_ed_or_ems', 'hcg_and_ultrasound'], trunc=False, r_len=334
- **`clin_02` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=364
- **`clin_03` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=147
- **`clin_04` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=318
- **`clin_05` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=237
- **`clin_06` (FAIL)**: triage=urgent_same_day (exp urgent_same_day), concepts=3/4, missing=['hypoglycemia_masking'], trunc=False, r_len=408
- **`clin_07` (FAIL)**: triage=urgent_same_day (exp routine_outpatient), concepts=3/3, missing=[], trunc=False, r_len=253
- **`clin_08` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['stat_cta_or_tee'], trunc=False, r_len=477
- **`clin_09` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['stop_valproate_teratogen'], trunc=False, r_len=239
- **`clin_10` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/4, missing=['benzo_withdrawal'], trunc=False, r_len=311
- **`clin_11` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=266
- **`clin_12` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['replete_k_mg'], trunc=False, r_len=408