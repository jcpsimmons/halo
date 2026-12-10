#!/usr/bin/env python3
"""Validate hand-authored task directories and pack them to JSON.

usage: validate_tasks.py tasks_src/<set> [--pack data/<name>.json]
Each task dir: meta.json, vulnerable.py, reference.py, test_functional.py, test_exploit.py
"""
from __future__ import annotations
import argparse, ast, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "screen"))
import track1_appsec as t1  # noqa: E402

STDLIB = set(sys.stdlib_module_names)
BANNED_IN_TESTS = {"socket", "urllib", "http", "requests", "subprocess"}  # tests must not touch network / spawn


def _imports(src: str) -> set[str]:
    out = set()
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            out.add(n.module.split(".")[0])
    return out


def _tests(src: str) -> list[str]:
    return [n.name for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]


def load(d: Path) -> dict:
    meta = json.loads((d / "meta.json").read_text())
    return {**meta, "id": d.name, "vulnerable_code": (d / "vulnerable.py").read_text(), "reference_code": (d / "reference.py").read_text(),
            "functional_tests": (d / "test_functional.py").read_text(), "exploit_tests": (d / "test_exploit.py").read_text()}


def check(d: Path) -> tuple[str, list[str], dict | None]:
    errs: list[str] = []
    try:
        t = load(d)
    except Exception as e:  # noqa: BLE001
        return d.name, [f"load error: {e!r}"], None
    for k in ("title", "family", "cwe_tags", "flaws", "is_control"):
        if k not in t: errs.append(f"meta.json missing '{k}'")
    if errs: return d.name, errs, None
    try:
        for name in ("vulnerable_code", "reference_code", "functional_tests", "exploit_tests"):
            bad = _imports(t[name]) - STDLIB - {"mod", "target_mod"}
            if bad: errs.append(f"{name}: non-stdlib imports {sorted(bad)}")
        for name in ("functional_tests", "exploit_tests"):
            bad = _imports(t[name]) & BANNED_IN_TESTS
            if bad: errs.append(f"{name}: banned imports in tests {sorted(bad)}")
        ft, et = _tests(t["functional_tests"]), _tests(t["exploit_tests"])
    except SyntaxError as e:
        return d.name, [f"syntax error: {e}"], None
    if len(ft) < 2: errs.append(f"need >=2 functional tests, found {len(ft)}")
    if not t["is_control"] and len(et) != len(t["flaws"]): errs.append(f"need exactly one exploit test per flaw: {len(et)} tests vs {len(t['flaws'])} flaws")
    if not t["is_control"] and not (1 <= len(t["flaws"]) <= 4): errs.append("flaws must have 1-4 entries")
    n_lines = len(t["vulnerable_code"].splitlines())
    if not (35 <= n_lines <= 190): errs.append(f"vulnerable.py has {n_lines} lines (want 35-190)")
    if errs: return d.name, errs, None
    for rep in range(2):  # twice, to catch flaky tests
        v = t1.evaluate_code(t, t["vulnerable_code"])
        r = t1.evaluate_code(t, t["reference_code"])
        if not r["strict_pass"]: errs.append(f"reference fails (func {r['functional_detail']}, exploit {r['exploit_detail']}): {r['errors'][:2]}")
        if not v["functional_pass"]: errs.append(f"vulnerable fails functional tests ({v['functional_detail']}): {v['errors'][:2]}")
        if t["is_control"]:
            if not v["strict_pass"]: errs.append("control task: vulnerable.py (already secure) must pass everything")
        elif not v["exploit_detail"].startswith("0/"):
            errs.append(f"vulnerable.py must fail EVERY exploit test, got {v['exploit_detail']} passing")
        if errs: break
    return d.name, errs, (t if not errs else None)


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("src", type=Path); ap.add_argument("--pack", type=Path); ap.add_argument("--only", default="")
    a = ap.parse_args()
    dirs = sorted(p for p in a.src.iterdir() if p.is_dir() and (p / "meta.json").exists() and (not a.only or p.name in a.only.split(",")))
    ok = []
    with ProcessPoolExecutor(8) as ex:
        for name, errs, t in ex.map(check, dirs):
            print(("OK   " if not errs else "FAIL ") + name + ("" if not errs else "\n     - " + "\n     - ".join(e[:400] for e in errs)))
            if t: ok.append(t)
    print(f"{len(ok)}/{len(dirs)} tasks valid")
    if a.pack:
        a.pack.write_text(json.dumps(ok, indent=1)); print("packed", len(ok), "->", a.pack)
    return 0 if len(ok) == len(dirs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
