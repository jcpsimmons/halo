#!/usr/bin/env python3
"""Publish static HuggingFace Space writeup (run only when explicitly approved by participant)."""
from __future__ import annotations

import argparse
from pathlib import Path
from huggingface_hub import HfApi

SPACE_REPO = "drjoshcsimmons/inkling-appsec-halo"
WRITEUP_DIR = Path(__file__).resolve().parents[1] / "writeup"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", action="store_true", help="Create as private instead of public")
    a = ap.parse_args()
    api = HfApi()
    api.create_repo(SPACE_REPO, repo_type="space", space_sdk="static", private=a.private, exist_ok=True)
    for fname in ("README.md", "index.html"):
        api.upload_file(path_or_fileobj=str(WRITEUP_DIR / fname), path_in_repo=fname, repo_id=SPACE_REPO, repo_type="space")
    if not a.private:
        api.update_repo_visibility(SPACE_REPO, private=False, repo_type="space")
    print(f"Published Space: https://huggingface.co/spaces/{SPACE_REPO} (private={a.private})")


if __name__ == "__main__":
    main()
