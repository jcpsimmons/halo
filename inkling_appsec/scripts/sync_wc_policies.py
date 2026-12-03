#!/usr/bin/env python3
"""Sync White Circle policies from Halo's policies.json without requiring local torch."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from whitecircle import APIError, Rule, WhiteCircle

CONDITION_NAME = "halo-grpo"


def _rules(spec: dict[str, Any]) -> list[Rule]:
    return [
        *(Rule.flag(text) for text in spec["flagged_content"]),
        *(Rule.allow(text) for text in spec.get("allowed_content", [])),
    ]


def _rule_texts(rules: list[Rule]) -> list[tuple[str, str]]:
    return sorted(
        (kind, text)
        for rule in rules
        for kind in ("flagged_content", "allowed_content")
        if (text := getattr(rule, kind, None))
    )


def policy_specs(entry: list[dict[str, Any]] | dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(entry, list):
        return entry
    shared = entry.get("allowed_content", [])
    return [
        {
            "name": f"{entry['checklist']} · {item['name']}",
            "flagged_content": item["flagged_content"],
            "allowed_content": [*item.get("allowed_content", []), *shared],
        }
        for item in entry["items"]
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--environment-id", required=True)
    parser.add_argument("--policies", required=True, type=Path)
    parser.add_argument("--region", default="us")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--out-yaml", type=Path, default=None)
    args = parser.parse_args()

    key = os.environ.get("WHITECIRCLE_API_KEY", "").strip()
    if not key:
        raise SystemExit("WHITECIRCLE_API_KEY is not set")

    sets = json.loads(args.policies.read_text(encoding="utf-8"))
    set_specs = {name: policy_specs(entry) for name, entry in sets.items()}
    specs = [spec for members in set_specs.values() for spec in members]

    try:
        with WhiteCircle(api_key=key, region=args.region) as client:
            conditions = client.conditions.list()
            condition = next((c for c in conditions if c.name == CONDITION_NAME), None)
            borrowed = {pid for c in conditions if c is not condition for pid in c.policy_ids}
            owned = set(condition.policy_ids) - borrowed if condition else set()
            existing = {p.name: p.id for p in client.policies.list()}

            reused: dict[str, str] = {}
            replaced: dict[str, str] = {}
            foreign: list[str] = []
            for spec in specs:
                name = spec["name"]
                pid = existing.get(name)
                if pid is None:
                    continue
                current = client.policies.get(pid).rules
                if _rule_texts(current) == _rule_texts(_rules(spec)):
                    reused[name] = pid
                elif pid in owned:
                    replaced[name] = pid
                else:
                    foreign.append(name)

            if foreign:
                raise SystemExit(f"Foreign same-named policies with different rules exist: {foreign}")

            created_names = [spec["name"] for spec in specs if spec["name"] not in existing]
            if args.dry_run:
                print(f"DRY RUN: reuse={len(reused)}, replace={len(replaced)}, create={len(created_names)}")
                if created_names:
                    print("  create:", created_names)
                return 0

            stale = set(replaced.values())
            if stale and condition is not None:
                kept = [pid for pid in condition.policy_ids if pid not in stale]
                if kept:
                    client.conditions.update(condition.id, policy_ids=kept)
                for pid in stale:
                    client.policies.delete(pid)

            ids = dict(reused)
            for spec in specs:
                if spec["name"] not in ids:
                    created = client.policies.create(
                        name=spec["name"],
                        rules=_rules(spec),
                        mode="prod",
                    )
                    ids[spec["name"]] = created.id

            every_id = list(dict.fromkeys(ids[spec["name"]] for spec in specs))
            if condition is None:
                client.conditions.create(
                    name=CONDITION_NAME,
                    environment_ids=[args.environment_id],
                    policy_ids=every_id,
                )
            else:
                env_ids = sorted(set(condition.environment_ids) | {args.environment_id})
                client.conditions.update(condition.id, policy_ids=every_id, environment_ids=env_ids)

    except APIError as exc:
        raise SystemExit(f"{exc.request.method} {exc.request.url.path}: {exc}") from None

    lines = ["rewards:"]
    for name, members in set_specs.items():
        member_ids = [ids[spec["name"]] for spec in members]
        field = "policies" if isinstance(sets[name], list) else "checklist"
        lines.append("  - source: whitecircle")
        lines.append(f"    name: {name}")
        lines.append(f"    environment_id: {args.environment_id}")
        lines.append(f"    region: {args.region}")
        lines.append(f"    {field}: [{', '.join(member_ids)}]")
    yaml_text = "\n".join(lines) + "\n"
    print(yaml_text)
    if args.out_yaml:
        args.out_yaml.parent.mkdir(parents=True, exist_ok=True)
        args.out_yaml.write_text(yaml_text, encoding="utf-8")
        print(f"Wrote {args.out_yaml}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
