#!/usr/bin/env python3
"""Hindsight reasoning: for every training task pick a verified answer (shortest passing model answer, else the
reference solution), then have base Inkling write the short working notes that lead to it. Output rows feed build_sft_v6."""
import collections, json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import common as C
URL = "http://127.0.0.1:18080/v1/chat/completions"
D = C.ROOT / "results/overnight/distill"
OUT = D / "hindsight_short.jsonl"
N_VARIANTS = 2
SYS = ("You write the private working notes of a senior application-security engineer. You are shown an audit task and the "
       "final answer that was given. Write the notes the engineer thought through BEFORE writing that answer: for each "
       "vulnerability, name it, say where it is in the code and why it is exploitable, and state the fix chosen. If the answer "
       "leaves the module unchanged, the notes check the likely weak points and conclude it is already safe. "
       "First person, present tense, as if the code is not written yet. 50 to 110 words, at most two sentences per vulnerability. Plain text only: no code blocks, "
       "no headings, no mention of being shown the answer.")
passes = collections.defaultdict(list)
for f in ("pool_a", "pool_b", "budget_ab", "r1_v4c"):
    for line in open(D / f"{f}.jsonl"):
        r = json.loads(line)
        if r["strict_pass"] and r["finish_reason"] == "stop":
            passes[(r["suite"], r["id"])].append("```python\n" + C.t1.extract_python_code(r["content"]).strip() + "\n```")
jobs = []
done = {(r["suite"], r["id"], r["variant"]) for r in map(json.loads, open(OUT))} if OUT.exists() else set()
for suite in ("distill_pool_a", "distill_pool_b"):
    for t in C.load_suite(suite):
        own = sorted(set(passes.get((suite, t["id"]), [])), key=len)
        ref = "```python\n" + t["reference_code"].strip() + "\n```"
        answers = (own[:N_VARIANTS] + [ref])[:N_VARIANTS] if own else [ref]
        if not own and not C.grade(suite, t, ref)["strict_pass"]:
            print("reference fails, skipped:", suite, t["id"], flush=True); continue
        for v in range(N_VARIANTS):
            if (suite, t["id"], v) not in done:
                jobs.append((suite, t, v, answers[v % len(answers)], "own" if (v % len(answers)) < len(own) else "reference"))
print(len(jobs), "jobs", flush=True)
def one(j):
    suite, t, v, ans, src = j
    user = C.build_messages(suite, t, False)[-1]["content"]
    payload = {"messages": [{"role": "system", "content": SYS},
                            {"role": "user", "content": f"AUDIT TASK:\n{user}\n\nFINAL ANSWER GIVEN:\n{ans}\n\nWrite the working notes now."}],
               "temperature": 0.6, "max_tokens": 700, "seed": 600 + v}
    try:
        req = urllib.request.Request(URL, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        ch = json.loads(urllib.request.urlopen(req, timeout=1800).read())["choices"][0]
    except Exception as e:  # noqa: BLE001
        print("ERR", t["id"], repr(e)[:200], flush=True); return
    notes = (ch["message"].get("content") or "").strip()
    row = {"suite": suite, "id": t["id"], "variant": v, "answer_source": src, "finish_reason": ch.get("finish_reason"), "notes": notes, "answer": ans}
    with open(OUT, "a") as f: f.write(json.dumps(row) + "\n")
with ThreadPoolExecutor(8) as p: list(p.map(one, jobs))
print("HINDSIGHT_DONE", flush=True)
