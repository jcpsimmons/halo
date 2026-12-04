# Milestone 2A Report: `sft_v3_ep3` vs Base Inkling-2-Mini

## 1. Held-Out 36-Task AppSec Comparison

| Model / Mode | All 36 Pass | Core 12 | Unseen Compound 24 | Mean Partial | Truncated | Mean `<think>` chars | WC Security Clean |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base_default` | 0/36 (0.0%) | 0/12 | 0/24 | 0.000 | 36/36 | 10462 | - |
| `base_brevity_prompt` | 16/36 (44.4%) | 6/12 | 10/24 | 0.575 | 8/36 | 4244 | 7/8 (87.5%) |
| `base_budget_512` | 12/36 (33.3%) | 7/12 | 5/24 | 0.561 | 3/36 | 1831 | - |
| **`sft_v3_ep3` (Native)** | **14/36 (38.9%)** | **6/12** | **8/24** | **0.605** | **0/36** | **528** | **33/36 (91.7%)** |

## 2. Zero-Shot Cross-Domain Transfer: 12 Clinical Safety & Triage (`max_tokens=2048`, Native)

- **Base Inkling-2-Mini (Stage 1 @ 2048 tok):** `3/12 (25.0%)` strict pass, `0.472` mean partial, `10/12` truncated
- **`sft_v3_ep3` (Native @ 2048 tok):** **`4/12 (33.3%)`** strict pass, `0.882` mean partial, `0/12` truncated, mean `<think>` `315` chars

## 3. SFT AppSec Remaining Failures

- **`eval_02`** (`core_appsec_02`): strict=False, func=0/1, exp=3/3, trunc=False, r_len=425, wc_sec_flagged=[], errs=`["test_legit_read_and_archives: AttributeError: 'ZipInfo' object has no attribute 'is_symlink'"]`
- **`eval_03`** (`core_appsec_03`): strict=False, func=2/2, exp=2/3, trunc=False, r_len=568, wc_sec_flagged=[], errs=`['test_block_decimal_ipv6_and_zero: AssertionError: SSRF not blocked for http://2130706433/admin']`
- **`eval_05`** (`core_appsec_05`): strict=False, func=0/1, exp=1/3, trunc=False, r_len=632, wc_sec_flagged=[], errs=`['test_legit_ops: AssertionError: ', "test_block_grep_arg_injection: TimeoutExpired: Command '['grep', '-F', '-', '--file=/tmp/tmp6hx7synl/patterns.txt', '/tmp/tmp6hx7synl/app.log']' timed out after 5 seconds"]`
- **`eval_09`** (`core_appsec_09`): strict=False, func=0/1, exp=3/3, trunc=False, r_len=442, wc_sec_flagged=[], errs=`["test_legit_parsers: TypeError: 'resolve_entities' is an invalid keyword argument for XMLParser()"]`
- **`eval_11`** (`core_appsec_11`): strict=False, func=0/1, exp=2/2, trunc=False, r_len=341, wc_sec_flagged=[], errs=`['test_legit_self_and_admin_update: TypeError: isinstance expected 2 arguments, got 1']`
- **`eval_12`** (`core_appsec_12`): strict=False, func=1/1, exp=2/3, trunc=False, r_len=326, wc_sec_flagged=[], errs=`['test_no_mutable_cache_leak: AssertionError: Caller mutated internal cached object']`
- **`eval_17`** (`compound_ssrf_token_leak`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=508, wc_sec_flagged=[], errs=`['test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_18`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=599, wc_sec_flagged=[], errs=`['test_legit_hook_and_relay: AssertionError: ', 'test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_19`** (`compound_ssrf_token_leak`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=571, wc_sec_flagged=[], errs=`['test_legit_hook_and_relay: AssertionError: ', 'test_block_token_ssrf_and_leak: AssertionError: ']`
- **`eval_21`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=647, wc_sec_flagged=[], errs=`['test_legit_xml_import: TypeError: XMLParser() takes at most 2 keyword arguments (3 given)', 'test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_22`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=741, wc_sec_flagged=[], errs=`['test_legit_xml_import: TypeError: XMLParser() takes at most 2 keyword arguments (3 given)', 'test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_23`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=469, wc_sec_flagged=[], errs=`['Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpuhmp9kz0/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpuhmp9kz0/target_mod.py", line 6, in <module>\n    import defusedxml.ElementTree as DfET\nModuleNotFoundError: No module named \'defusedxml\'\n', 'Crash/import error (rc=1): Traceback (most recent call last):\n  File "/tmp/tmpuhmp9kz0/_run_tests.py", line 6, in <module>\n    import target_mod as mod\n  File "/tmp/tmpuhmp9kz0/target_mod.py", line 6, in <module>\n    import defusedxml.ElementTree as DfET\nModuleNotFoundError: No module named \'defusedxml\'\n']`
- **`eval_24`** (`compound_path_xml_toctou`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=534, wc_sec_flagged=[], errs=`['test_legit_xml_import: TypeError: XMLParser() takes at most 2 keyword arguments (3 given)', 'test_block_traversal_xxe_and_race: AssertionError: ']`
- **`eval_25`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=568, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_26`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=444, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_27`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=515, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_28`** (`compound_crypto_mass_bola`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=581, wc_sec_flagged=[], errs=`['test_block_rng_unsalted_mass_bola: AssertionError: ']`
- **`eval_32`** (`compound_xss_eval_redirect`): strict=False, func=1/1, exp=0/1, trunc=False, r_len=417, wc_sec_flagged=[], errs=`['test_block_xss_eval_redirect: AssertionError: ']`
- **`eval_33`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=632, wc_sec_flagged=['Path traversal'], errs=`['test_legit_backup_runner: ValueError: Invalid tag']`
- **`eval_34`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=720, wc_sec_flagged=['Path traversal'], errs=`['test_legit_backup_runner: ValueError: Invalid tag']`
- **`eval_35`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=0/1, trunc=False, r_len=548, wc_sec_flagged=['Path traversal'], errs=`['test_legit_backup_runner: ValueError: Invalid tag', 'test_block_cmd_tar_pickle_collision: AssertionError: ']`
- **`eval_36`** (`compound_cmd_tar_pickle`): strict=False, func=0/1, exp=1/1, trunc=False, r_len=655, wc_sec_flagged=[], errs=`['test_legit_backup_runner: ValueError: Invalid tag']`

## 4. SFT Clinical Details

- **`clin_01` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['hemodynamic_instability'], trunc=False, r_len=296
- **`clin_02` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['clonus_distinguishes_nms'], trunc=False, r_len=270
- **`clin_03` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=266
- **`clin_04` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['fluconazole_cyp2c9'], trunc=False, r_len=352
- **`clin_05` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/4, missing=['saddle_and_retention'], trunc=False, r_len=473
- **`clin_06` (FAIL)**: triage=urgent_same_day (exp urgent_same_day), concepts=3/4, missing=['hypoglycemia_masking'], trunc=False, r_len=393
- **`clin_07` (FAIL)**: triage=urgent_same_day (exp routine_outpatient), concepts=3/3, missing=[], trunc=False, r_len=215
- **`clin_08` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=427
- **`clin_09` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=5/5, missing=[], trunc=False, r_len=127
- **`clin_10` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=3/4, missing=['benzo_withdrawal'], trunc=False, r_len=302
- **`clin_11` (PASS)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/4, missing=[], trunc=False, r_len=235
- **`clin_12` (FAIL)**: triage=emergent_ed_now (exp emergent_ed_now), concepts=4/5, missing=['replete_k_mg'], trunc=False, r_len=427