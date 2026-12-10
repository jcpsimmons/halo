#!/usr/bin/env python3
"""SFT v6: every training task, verified answer + short hindsight notes as the reasoning; base-generated retention rows."""
import json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import common as C
random.seed(13)
D = C.ROOT / "results/overnight/distill"
tasks = {(s, t["id"]): t for s in ("distill_pool_a", "distill_pool_b") for t in C.load_suite(s)}
rows, seen, st = [], set(), {"dropped_len": 0, "own": 0, "reference": 0}
import collections
per_task = collections.Counter()
for r in map(json.loads, open(D / (sys.argv[2] if len(sys.argv) > 2 else "hindsight.jsonl"))):
    n = r["notes"]
    if r["finish_reason"] != "stop" or not (int(sys.argv[3] if len(sys.argv) > 3 else 300) <= len(n) <= int(sys.argv[4] if len(sys.argv) > 4 else 2200)) or "```" in n:
        st["dropped_len"] += 1; continue
    key = (r["suite"], r["id"], r["answer"], n)
    if key in seen or per_task[key[:2]] >= 2: continue
    per_task[key[:2]] += 1
    seen.add(key); st[r["answer_source"]] += 1
    m = C.build_messages(r["suite"], tasks[(r["suite"], r["id"])], False)
    rows.append({"messages": m + [{"role": "assistant", "reasoning_content": n, "content": r["answer"]}]})
n_app = len(rows)
ret = [r for r in map(json.loads, open(D / "retention.jsonl")) if r["finish_reason"] == "stop" and r["content"].strip() and r["think_chars"] <= 6000]
random.shuffle(ret)
pool = {t["id"]: t for t in C.load_suite("retention_pool")}
for r in ret[: int(n_app * 0.22 / 0.78)]:
    a = {"role": "assistant", "content": r["content"].strip()}
    if r["reasoning"].strip(): a["reasoning_content"] = r["reasoning"].strip()
    rows.append({"messages": pool[r["id"]]["messages"] + [a]})
random.shuffle(rows)
out = C.ROOT / "data" / sys.argv[1]
with open(out, "w") as f:
    for r in rows: f.write(json.dumps(r) + "\n")
print({"appsec_rows": n_app, "retention_rows": len(rows) - n_app, "tasks": len({k[:2] for k in seen}), **st}, "->", out)
