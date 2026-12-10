#!/usr/bin/env python3
"""Generate + grade one condition on one or more suites against a local llama-server. Resumable (append-only JSONL)."""
from __future__ import annotations
import argparse, json, time, urllib.request, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import common as C

ap = argparse.ArgumentParser()
ap.add_argument("--cond", required=True)           # label, e.g. base_native
ap.add_argument("--suites", required=True)         # comma list
ap.add_argument("--seeds", default="42")
ap.add_argument("--temp", type=float, default=0.2)
ap.add_argument("--max-tokens", type=int, required=True)
ap.add_argument("--brevity", action="store_true")
ap.add_argument("--lora-id", type=int, default=-1)  # index of adapter loaded with --lora-init-without-apply
ap.add_argument("--n-loras", type=int, default=0)
ap.add_argument("--workers", type=int, default=8)
ap.add_argument("--url", default="http://127.0.0.1:18080/v1/chat/completions")
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--note", default="")
ap.add_argument("--effort", default="")  # chat template reasoning_effort: none|minimal|low|medium|high
a = ap.parse_args()

done = set()
if a.out.exists():
    for line in a.out.read_text().splitlines():
        r = json.loads(line); done.add((r["suite"], r["id"], r["seed"]))
lock = threading.Lock()
jobs = []
for suite in a.suites.split(","):
    for task in C.load_suite(suite):
        for seed in [int(s) for s in a.seeds.split(",")]:
            if (suite, task["id"], seed) not in done:
                jobs.append((suite, task, seed))
print(f"[{a.cond}] {len(jobs)} jobs to run ({len(done)} already done)", flush=True)

def one(job):
    suite, task, seed = job
    payload = {"messages": C.build_messages(suite, task, a.brevity), "temperature": a.temp, "max_tokens": a.max_tokens, "seed": seed}
    if a.effort:
        payload["chat_template_kwargs"] = {"reasoning_effort": a.effort}
    if a.n_loras:
        payload["lora"] = [{"id": i, "scale": 1.0 if i == a.lora_id else 0.0} for i in range(a.n_loras)]
    t0 = time.time(); err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(a.url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
            resp = json.loads(urllib.request.urlopen(req, timeout=3600).read()); break
        except Exception as e:  # noqa: BLE001
            err = repr(e)[:300]; resp = None; time.sleep(5)
    if resp is None:
        print(f"[{a.cond}] ERROR {suite}/{task['id']} seed={seed}: {err}", flush=True); return
    ch = resp["choices"][0]; msg = ch["message"]
    content = msg.get("content") or ""; reasoning = msg.get("reasoning_content") or ""
    row = {"cond": a.cond, "suite": suite, "id": task["id"], "family": task.get("family", ""), "seed": seed, "temp": a.temp,
           "max_tokens": a.max_tokens, "brevity": a.brevity, "note": a.note, "finish_reason": ch.get("finish_reason"),
           "gen_tokens": (resp.get("usage") or {}).get("completion_tokens", 0), "elapsed_s": round(time.time() - t0, 1),
           "think_chars": len(reasoning), **C.grade(suite, task, content), "reasoning": reasoning, "content": content}
    with lock:
        with a.out.open("a") as f: f.write(json.dumps(row) + "\n")
        print(f"[{a.cond}] {suite}/{task['id']} s{seed} pass={row['strict_pass']} fr={row['finish_reason']} tok={row['gen_tokens']} ({row['elapsed_s']}s)", flush=True)

with ThreadPoolExecutor(a.workers) as p:
    list(p.map(one, jobs))
print(f"[{a.cond}] DONE", flush=True)
