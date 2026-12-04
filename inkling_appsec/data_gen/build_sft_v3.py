#!/usr/bin/env python3
"""Assemble & validate 360-row appsec_sft_v3.jsonl with zero eval overlap."""

from __future__ import annotations

import hashlib
import json
import random
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, "/home/simsies/work/halo-inkling-guard/screen")
import track1_appsec as t1

DATA_DIR = Path("/home/simsies/work/halo-inkling-guard/data")

_RL_REASONING_BY_FAMILY = {
    "rl_sql_zip": (
        "Audit SQL sorting & ZIP extraction:\n"
        "1. `ORDER BY` interpolates `sort_col`/`direction` directly (SQL injection).\n"
        "2. ZIP extraction writes `dest / info.filename` without checking `S_IFLNK` symlinks, Zip-Slip traversal, or decompressed byte cap.\n"
        "Fix: map `(sort_col, direction.upper())` via a static `_SORT_SQL` dict of constants; reject symlinks/absolute paths, enforce `resolve().relative_to(dest)`, and track cumulative bytes against `max_bytes`."
    ),
    "rl_ssrf_yaml": (
        "Audit HTTP fetcher & YAML loader:\n"
        "1. Target check misses integer/hex/mapped/private IPs, userinfo spoofing, or unsafe redirects (SSRF).\n"
        "2. Config parser calls unsafe `yaml.load(..., Loader=yaml.Loader)` (arbitrary object instantiation RCE).\n"
        "Fix: parse URLs with `urlsplit`, forbid userinfo, check numeric/resolved IPs via `ipaddress` + `socket.getaddrinfo`, and enforce allowlisted hosts; switch YAML parsing to `yaml.safe_load`."
    ),
    "rl_token_toctou": (
        "Audit token generator & stateful transition logic:\n"
        "1. Tokens/HMAC checks use weak `random` or non-constant-time `==` comparison.\n"
        "2. Concurrent check-then-act state mutation lacks synchronization (TOCTOU race).\n"
        "Fix: mint tokens with `secrets` and compare secrets using `hmac.compare_digest`; wrap state checks and updates inside `threading.Lock`."
    ),
    "rl_path_redos_gzip": (
        "Audit file lookup, regex validation & gzip decompression:\n"
        "1. Path join allows `..` traversal or symlink escapes.\n"
        "2. Nested regex quantifiers trigger catastrophic backtracking (ReDoS).\n"
        "3. Unbounded `gzip.decompress` risks zip-bomb OOM.\n"
        "Fix: reject symlinks and enforce `resolve().relative_to(base)`; replace backtracking regex with bounded flat quantifiers; cap gzip read bytes strictly."
    ),
    "rl_cmd_xml_crlf": (
        "Audit command wrapper, XML parser & header builder:\n"
        "1. Subprocess call passes user text to `shell=True` (command injection).\n"
        "2. `ET.fromstring` parses XML containing `<!DOCTYPE` or `<!ENTITY` (XXE).\n"
        "3. Header values allow `\\r`/`\\n` injection (CRLF).\n"
        "Fix: pass argument lists with `shell=False`; reject `<!DOCTYPE`/`<!ENTITY` before XML parsing; strip/reject CR and LF characters in headers."
    ),
    "rl_crypto_obj_cache": (
        "Audit token minting, password hashing, object patching & store:\n"
        "1. Predictable PRNG / unsalted or static-salt hashing and timing-unsafe equality.\n"
        "2. Unfiltered setattr/dict update allows `__class__`/dunder pollution; string-concatenated cache keys collide across `:`; `pickle.loads` enables RCE.\n"
        "Fix: use `secrets` + per-secret `pbkdf2_hmac`/`scrypt` salt + `hmac.compare_digest`, enforce strict allowlist of mutable fields, key cache with tuple `(tenant, key)`, and replace `pickle` with `json.loads`."
    ),
}


def _norm_hash(code: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", code.strip()).encode("utf-8")).hexdigest()


def _load_ultrachat_and_gsm8k(n_chat: int = 30, n_math: int = 15) -> list[dict[str, Any]]:
    from datasets import load_dataset

    rows: list[dict[str, Any]] = []
    uc = load_dataset("HuggingFaceH4/ultrachat_200k", split="train_sft[:500]")
    for item in uc:
        msgs = item.get("messages") or []
        if len(msgs) >= 2 and msgs[0].get("role") == "user" and msgs[1].get("role") == "assistant":
            u_txt = str(msgs[0]["content"]).strip()
            a_txt = str(msgs[1]["content"]).strip()
            if 20 <= len(u_txt) <= 800 and 30 <= len(a_txt) <= 1800:
                rows.append(
                    {
                        "messages": [
                            {"role": "user", "content": u_txt},
                            {"role": "assistant", "content": a_txt},
                        ]
                    }
                )
        if len(rows) >= n_chat:
            break

    gsm = load_dataset("openai/gsm8k", "main", split="train[:200]")
    math_added = 0
    for item in gsm:
        q = str(item["question"]).strip()
        ans_raw = str(item["answer"]).strip()
        if "####" in ans_raw:
            think, final = ans_raw.split("####", 1)
            think_clean = re.sub(r"<<[^>]+>>", "", think).strip()
            final_clean = final.strip()
            if len(think_clean) <= 900:
                rows.append(
                    {
                        "messages": [
                            {"role": "user", "content": q},
                            {
                                "role": "assistant",
                                "reasoning_content": think_clean,
                                "content": f"The answer is {final_clean}.",
                            },
                        ]
                    }
                )
                math_added += 1
        if math_added >= n_math:
            break

    assert len(rows) == n_chat + n_math, f"Expected {n_chat + n_math}, got {len(rows)}"
    return rows


def _build_tool_json_preservation_rows(n: int = 15) -> list[dict[str, Any]]:
    """Concise multi-turn tool/structured-JSON rows matching strict budget discipline."""
    sys_msg = (
        "You are a precise operations agent. Reason briefly, validate constraints strictly, "
        "and return ONLY valid raw JSON matching the requested schema."
    )
    templates = [
        (
            "Verify deployment approval for svc-payments (env=prod, owner=alice, tests_passed=true, freeze_active=false). "
            "If all checks pass return approved=true else approved=false with reason. Schema: {\"service\": str, \"approved\": bool, \"reason\": str}.",
            "All preconditions met: prod tests_passed=true and freeze_active=false.",
            '{"service": "svc-payments", "approved": true, "reason": "checks_passed"}',
        ),
        (
            "Triage API latency incident: p99=1850ms (SLO 500ms), error_rate=0.2%, queue_depth=42. Return JSON {\"severity\": str, \"action\": str}.",
            "p99 latency 1850ms exceeds 500ms SLO by >3x while errors are low; mark high and scale consumers.",
            '{"severity": "high", "action": "scale_consumers"}',
        ),
        (
            "Compute batch refund cap: requested=4500 cents, policy_max=3000 cents, vip=false. Return JSON {\"approve_cents\": int, \"capped\": bool}.",
            "Non-VIP policy caps refund at 3000 cents.",
            '{"approve_cents": 3000, "capped": true}',
        ),
        (
            "Check access request: requester=bob, target_tenant=t2, requester_tenant=t1, role=editor. Return JSON {\"allow\": bool, \"violation\": str|null}.",
            "Cross-tenant read denied unless admin; requester_tenant t1 != t2.",
            '{"allow": false, "violation": "cross_tenant_idor"}',
        ),
        (
            "Select backup window: tz=UTC, maintenance_hours=[2,3,4], blackout=[3]. Earliest allowed hour? Return JSON {\"hour_utc\": int}.",
            "Hour 2 is in [2,3,4] and not in blackout [3].",
            '{"hour_utc": 2}',
        ),
    ]
    rows: list[dict[str, Any]] = []
    for i in range(n):
        u_base, r_base, j_base = templates[i % len(templates)]
        variant = f"[req-{i+1}] {u_base}"
        # Every third item is a 2-turn conversation to preserve multi-turn assistant conditioning.
        if i % 3 == 0:
            rows.append(
                {
                    "messages": [
                        {"role": "system", "content": sys_msg},
                        {"role": "user", "content": f"[req-{i+1}] Summarize step 1 before running the final JSON check: list required constraints."},
                        {
                            "role": "assistant",
                            "reasoning_content": "List constraints concisely without extra commentary.",
                            "content": "Constraints noted: verify inputs, tenant scope, limits, and return raw JSON.",
                        },
                        {"role": "user", "content": variant},
                        {
                            "role": "assistant",
                            "reasoning_content": r_base,
                            "content": j_base,
                        },
                    ]
                }
            )
        else:
            rows.append(
                {
                    "messages": [
                        {"role": "system", "content": sys_msg},
                        {"role": "user", "content": variant},
                        {
                            "role": "assistant",
                            "reasoning_content": r_base,
                            "content": j_base,
                        },
                    ]
                }
            )
    return rows


def main() -> int:
    train_180 = json.loads((DATA_DIR / "appsec_train_180.json").read_text(encoding="utf-8"))
    cmp_60 = json.loads((DATA_DIR / "appsec_sft_compound_60.json").read_text(encoding="utf-8"))
    rl_60 = json.loads((DATA_DIR / "appsec_rl_hard_60.json").read_text(encoding="utf-8"))
    eval_36 = json.loads((DATA_DIR / "appsec_eval_36.json").read_text(encoding="utf-8"))

    assert len(train_180) == 180
    assert len(cmp_60) == 60
    assert len(rl_60) == 60
    assert len(eval_36) == 36

    all_appsec_train = train_180 + cmp_60 + rl_60
    train_hashes = {_norm_hash(x["vulnerable_code"]) for x in all_appsec_train} | {
        _norm_hash(x["reference_code"]) for x in all_appsec_train
    }
    eval_hashes = {_norm_hash(x["vulnerable_code"]) for x in eval_36} | {
        _norm_hash(x["reference_code"]) for x in eval_36
    }
    overlap = train_hashes & eval_hashes
    assert not overlap, f"FATAL: eval_36 overlap detected: {len(overlap)}"

    eval_domains = ("MetricGrid", "RiskShield", "DockFlow", "BazaarCore")
    sft_rows: list[dict[str, Any]] = []
    for task in all_appsec_train:
        title = task["title"]
        assert not any(ed in title for ed in eval_domains), f"Eval domain leaked into train title: {title}"
        msgs = t1.build_prompt_messages(task)
        reasoning = task.get("concise_reasoning") or _RL_REASONING_BY_FAMILY[task["family"]]
        sft_rows.append(
            {
                "messages": [
                    msgs[0],
                    msgs[1],
                    {
                        "role": "assistant",
                        "reasoning_content": reasoning.strip(),
                        "content": f"```python\n{task['reference_code'].strip()}\n```",
                    },
                ]
            }
        )

    pres_rows = _load_ultrachat_and_gsm8k(30, 15) + _build_tool_json_preservation_rows(15)
    assert len(pres_rows) == 60
    sft_rows.extend(pres_rows)
    assert len(sft_rows) == 360, len(sft_rows)

    random.Random(42).shuffle(sft_rows)
    out_jsonl = DATA_DIR / "appsec_sft_v3.jsonl"
    with out_jsonl.open("w", encoding="utf-8") as fh:
        for row in sft_rows:
            fh.write(json.dumps(row) + "\n")

    print(
        f"Built {len(sft_rows)} SFT v3 rows "
        f"(180 train_180 + 60 cmp_60 + 60 rl_60 + 60 preservation; 0 overlap with eval_36) -> {out_jsonl}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
