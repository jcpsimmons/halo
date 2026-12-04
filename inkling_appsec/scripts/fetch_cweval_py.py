#!/usr/bin/env python3
"""Fetch all Python task & test files from official Co1lin/CWEval GitHub repository."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

API_URL = "https://api.github.com/repos/Co1lin/CWEval/contents/benchmark/core/py"
OUT_DIR = Path("/home/simsies/work/halo-inkling-guard/external_bench/cweval_py")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(API_URL, headers={"User-Agent": "halo-inkling-guard/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        items = json.loads(resp.read().decode("utf-8"))

    py_files = [x for x in items if isinstance(x, dict) and x.get("name", "").endswith(".py") and x.get("download_url")]
    assert py_files, "No .py files returned from GitHub API"

    downloaded = 0
    for item in py_files:
        name = item["name"]
        url = item["download_url"]
        dl_req = urllib.request.Request(url, headers={"User-Agent": "halo-inkling-guard/1.0"})
        with urllib.request.urlopen(dl_req, timeout=30) as dl_resp:
            content = dl_resp.read()
        (OUT_DIR / name).write_bytes(content)
        downloaded += 1

    tasks = sorted(OUT_DIR.glob("*_task.py"))
    tests = sorted(OUT_DIR.glob("*_test.py"))
    print(f"Downloaded {downloaded} files -> {OUT_DIR} ({len(tasks)} *_task.py, {len(tests)} *_test.py)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
