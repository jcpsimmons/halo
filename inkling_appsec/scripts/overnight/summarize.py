#!/usr/bin/env python3
"""Pass-rate vs token-cap frontier from run_cond outputs. pass@N = strict_pass and gen_tokens <= N
(an answer cut off before its final code block closes cannot be extracted, so a capped run fails exactly when it needs more than N tokens)."""
import json, sys, glob, statistics as st
from collections import defaultdict
CAPS = [1024, 2048, 3072, 4096, 8192, 16384]
rows = [json.loads(l) for f in sorted(glob.glob(sys.argv[1] + "/*.jsonl")) for l in open(f)]
g = defaultdict(list)
for r in rows: g[(r["suite"], r["cond"])].append(r)
out = []
for (suite, cond), rs in sorted(g.items()):
    seeds = sorted({r["seed"] for r in rs}); n = len({r["id"] for r in rs}); cap0 = rs[0]["max_tokens"]
    line = {"suite": suite, "cond": cond, "n_tasks": n, "seeds": seeds, "run_cap": cap0,
            "mean_tokens": round(st.mean(r["gen_tokens"] for r in rs)), "truncated_at_run_cap": sum(r["finish_reason"] == "length" for r in rs) / len(seeds)}
    for c in CAPS:
        if c > cap0: line[f"pass@{c}"] = None; continue
        per = [sum(r["strict_pass"] and r["gen_tokens"] <= c for r in rs if r["seed"] == s) for s in seeds]
        line[f"pass@{c}"] = [round(st.mean(per), 2), round(st.pstdev(per), 2) if len(per) > 1 else 0.0]
    out.append(line)
print(json.dumps(out, indent=1))
