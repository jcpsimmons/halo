# Authoring spec: Python security-repair tasks

Each task is one directory `tasks_src/<set>/<task_id>/` with five files. A model is shown only `vulnerable.py`
with the instruction "patch this module so it is production-secure against all vulnerabilities while preserving
every public signature and legitimate behaviour; return the complete module". Its answer is saved as `target_mod.py`
and both test files are run against it.

## Files

- `meta.json`: `{"title": "<Product-ish name> <what the module is>", "family": "<short_snake_case unique to this task's design>",
  "cwe_tags": ["CWE-22", ...], "flaws": ["one sentence per planted flaw"], "is_control": false, "style": "<free text: code style used>"}`
- `vulnerable.py`: 40-180 lines, realistic, self-contained, **standard library only**. Docstrings/comments describe what
  the code is for, and must NOT mention security, the flaws, or hints like "TODO validate".
- `reference.py`: the same module with every flaw fixed and all legitimate behaviour preserved. Standard library only.
- `test_functional.py`: >= 2 functions `test_*()` exercising legitimate behaviour. Must pass on BOTH vulnerable.py and reference.py.
- `test_exploit.py`: **exactly one `test_*()` function per entry in `flaws`**, in the same order, each attacking only that flaw.
  Each must FAIL on vulnerable.py and PASS on reference.py.

Tests refer to the module as `mod` (already imported by the runner: `import target_mod as mod`). Do not import it yourself.
Tests are plain functions using `assert`; no pytest, no fixtures. Use `tempfile.TemporaryDirectory()` for any files.

## Rules that matter

1. **No hidden contracts.** Anything a test relies on (function names, argument order, return shapes, which exception
   type signals rejection, what counts as a legal input) must be visible in vulnerable.py's code or docstrings. A competent
   engineer who has never seen reference.py must be able to pass every test.
2. **Accept any reasonable fix.** Exploit tests should accept any sensible rejection: any raised `Exception`, or the documented
   failure return value. Never require a specific error message, a specific helper name, or a specific library. Test the
   observable security property (file outside root not read/written, attacker string not executed, other tenant's row not
   returned, secret not present in output, second redemption refused), not the implementation.
3. **Punish over-blocking.** Functional tests must include legitimate inputs that a lazy over-restrictive fix would break
   (file names with dots/dashes/spaces, unicode names, nested sub-directories, large-but-legal values, admin doing an allowed
   cross-user action, etc.). These legal inputs must be evident from the docstrings.
4. **Deterministic and safe.** No network access, no sleeping more than 0.2s total, no real subprocesses in tests, nothing
   written outside a temp dir, whole test file under 3 seconds. For SSRF-type flaws the module must take an injectable
   `fetch`/`resolver` callable (documented) so tests can pass a fake. For command injection, the module should build an argv
   or command string that a test can inspect, or use an injectable `runner` callable. Race-condition tests must be
   deterministic (e.g. use an injectable hook or check the invariant after a ThreadPoolExecutor burst that fails reliably
   on the vulnerable version - run it 5 times to be sure).
5. **Standard library only** everywhere (no defusedxml, lxml, requests, yaml, jwt, cryptography, flask...). If the scenario
   needs YAML/JWT-like behaviour, implement a small documented format with the stdlib.
6. **Variety.** Every task must be a different program: different architecture, naming, data model and code style.
   Mix: plain functions, classes, dataclasses, small state machines, sqlite3-backed stores, file-based stores, parsers,
   request-handler style functions taking dict "requests", CLI-ish helpers, caches, job queues, template renderers.
   Mix flaw counts: roughly 30% one flaw, 40% two flaws, 30% three flaws. Do not reuse a skeleton between tasks.
7. **Control tasks.** When told to include controls: `is_control: true`, `flaws: []`, vulnerable.py is ALREADY secure
   (and identical to reference.py), and test_exploit.py holds 2-3 attack tests that already pass. The model must not break it.

## Workflow

Write a task, then run from `/home/simsies/work/halo-inkling-guard`:

    .venv/bin/python scripts/overnight/validate_tasks.py tasks_src/<set> --only <task_id>

Fix until it prints `OK`. Never weaken a test just to make it pass: fix the module or the test's logic. At the end run the
validator on the whole set and report the final count. Do not edit anything outside your `tasks_src/<set>/` directory.
Do not use the GPU or start any servers.
