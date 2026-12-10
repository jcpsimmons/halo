#!/usr/bin/env python3
"""Tool-use retention (12 stateful tasks x seeds) against the local server; adapter chosen via POST /lora-adapters."""
import argparse, json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "screen"))
import run_screen as rs, track3_tools as t3  # noqa: E402
ap = argparse.ArgumentParser()
ap.add_argument("--cond", required=True); ap.add_argument("--lora-id", type=int, default=-1); ap.add_argument("--n-loras", type=int, default=0)
ap.add_argument("--seeds", default="42,43,44"); ap.add_argument("--temp", type=float, default=0.2)
ap.add_argument("--base", default="http://127.0.0.1:18080"); ap.add_argument("--out", required=True)
a = ap.parse_args()
if a.n_loras:
    body = json.dumps([{"id": i, "scale": 1.0 if i == a.lora_id else 0.0} for i in range(a.n_loras)]).encode()
    urllib.request.urlopen(urllib.request.Request(a.base + "/lora-adapters", data=body, headers={"Content-Type": "application/json"}), timeout=60).read()
jobs = [(t, int(s)) for s in a.seeds.split(",") for t in t3.TASKS]
def one(j):
    t, s = j
    r = rs.run_track3_item(a.base + "/v1/chat/completions", "m", t, temp=a.temp, seed=s)
    return {"id": t["id"], "seed": s, "strict_pass": bool(r["strict_pass"]), "turns": r.get("turns_used"), "elapsed_s": r.get("elapsed_s")}
with ThreadPoolExecutor(6) as p: rows = list(p.map(one, jobs))
per_seed = {s: sum(r["strict_pass"] for r in rows if r["seed"] == s) for s in sorted({r["seed"] for r in rows})}
json.dump({"cond": a.cond, "temp": a.temp, "per_seed_pass_of_12": per_seed, "rows": rows}, open(a.out, "w"), indent=1)
print(a.cond, "tools12 per seed:", per_seed)
