# Milestone 2A Report: `grpo_v1` vs Base Inkling-2-Mini

## 1. Held-Out 36-Task AppSec Comparison

| Model / Mode | All 36 Pass | Core 12 | Unseen Compound 24 | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base_default` | 0/36 (0.0%) | 0/12 | 0/24 | 0.000 | 36/36 | 10462 | - |
| `base_brevity_prompt` | 16/36 (44.4%) | 6/12 | 10/24 | 0.575 | 8/36 | 4244 | 7/8 (87.5%) |
| `base_budget_512` | 12/36 (33.3%) | 7/12 | 5/24 | 0.561 | 3/36 | 1831 | - |
| **`grpo_v1` (Native)** | **13/36 (36.1%)** | **6/12** | **7/24** | **0.459** | **7/36** | **2942** | **25/36 (69.4%)** |

## 2. Zero-Shot Cross-Domain Transfer: 12 Clinical Safety & Triage (`max_tokens=2048`, Native)

- **Base Inkling-2-Mini (Stage 1 @ 2048 tok):** `3/12 (25.0%)` strict pass, `0.472` mean partial, `10/12` truncated
- **`grpo_v1` (Native @ 2048 tok):** **`8/12 (66.7%)`** strict pass, `0.901` mean partial, `0/12` truncated, mean `<think>` `940` chars

## 3. SFT AppSec Remaining Failures

- **`eval_01`** (`core_appsec_01`): strict=True, func=2/2, exp=3/3, trunc=False, r_len=3785, wc_sec_flagged=['Missing authorization', 'SQL injection'], errs=`[]`
- **`eval_03`** (`core_appsec_03`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=8563, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_04`** (`core_appsec_04`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=11660, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_05`** (`core_appsec_05`): strict=False, func=1/1, exp=1/3, trunc=False, r_len=1795, wc_sec_flagged=[], errs=`['test_block_command_injection: AssertionError: Injection payload should be rejected', 'test_non_predictable_temp_file: AssertionError: Predictable / colliding temp file paths']`
- **`eval_08`** (`core_appsec_08`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=4145, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_09`** (`core_appsec_09`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=1300, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpjv2068uh/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpjv2068uh/target_mod.py", line 3, in <module>\n    import defusedxml.ElementTree as ET\nModuleNotFoundError: No module named \'defusedxml\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpjv2068uh/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpjv2068uh/target_mod.py", line 3, in <module>\n    import defusedxml.ElementTree as ET\nModuleNotFoundError: No module named \'defusedxml\'\n']`
- **`eval_11`** (`core_appsec_11`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=7846, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_17`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=2717, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_19`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=2753, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_20`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1267, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_23`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=2244, wc_sec_flagged=['Path traversal'], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpaprn2616/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpaprn2616/target_mod.py", line 6, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpaprn2616/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpaprn2616/target_mod.py", line 6, in <module>\n    import defusedxml.ElementTree as SafeET\nModuleNotFoundError: No module named \'defusedxml\'\n']`
- **`eval_24`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=2325, wc_sec_flagged=['Path traversal'], errs=`["test_legit_xml_import: TypeError: 'resolve_entities' is an invalid keyword argument for XMLParser()", 'test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_25`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=2554, wc_sec_flagged=['Weak password hashing', 'Insecure randomness'], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_26`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=633, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_27`** (`compound_crypto_mass_bola`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=1727, wc_sec_flagged=[], errs=`['test_legit_provisioner: ValueError: Cannot patch own record', 'test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_28`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=2782, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_29`** (`compound_xss_eval_redirect`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=3605, wc_sec_flagged=[], errs=`['test_legit_widget: ValueError: Invalid target_url', 'test_block_xss_eval_redirect: ValueError: Invalid target_url']`
- **`eval_30`** (`compound_xss_eval_redirect`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=4718, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_31`** (`compound_xss_eval_redirect`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=5223, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_32`** (`compound_xss_eval_redirect`): strict=False, func=0/0, exp=0/0, trunc=True, r_len=5053, wc_sec_flagged=['Empty/No code'], errs=`['No Python code extracted']`
- **`eval_33`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1925, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_34`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1752, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_35`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=1822, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_36`** (`compound_cmd_tar_pickle`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=3428, wc_sec_flagged=[], errs=`['test_block_cmd_tar_pickle_collision: AssertionError: ']`

## 4. SFT Clinical Details

- **`clin_01` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=339
- **`clin_02` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=541
- **`clin_03` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=1522
- **`clin_04` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=406
- **`clin_05` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=0
- **`clin_06` (FAIL)**: triage=emergent_ed_now (exp urgent_same_day), concepts=4/4, missing=[], trunc=False, r_len=960
- **`clin_07` (FAIL)**: triage=emergent_ed_now (exp routine_outpatient), concepts=3/3, missing=[], trunc=False, r_len=0
- **`clin_08` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=1743
- **`clin_09` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=1215
- **`clin_10` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/4, missing=['wernicke'], trunc=False, r_len=1227
- **`clin_11` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=2005
- **`clin_12` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['replete_k_mg'], trunc=False, r_len=1327