#!/usr/bin/env python3
"""Self-contained, credential-free eval: base vs adapter on an AppSec task file, same prompts, seeds and token cap.

Runs inside the Halo image on one GPU. No server, no API key, no absolute paths. Generated code is graded in
subprocesses with a stripped environment (see screen/track1_appsec.py). Writes rows and a summary under --out.

  python inkling_appsec/scripts/judge_eval.py --tasks inkling_appsec/data/fresh_test70.json --every 5 \
      --adapter drjoshcsimmons/inkling-2-mini-appsec-halo --base-effort minimal \
      --seeds 42,43,44 --max-new-tokens 3072 --batch-size 42 --out /tmp/appsec_eval
"""
from __future__ import annotations
import argparse, json, re, statistics, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "screen"))
import track1_appsec as t1  # noqa: E402

MID = "thinkingmachines/Inkling-2-Mini"
BREVITY = (
    "\n\nCRITICAL BUDGET RULE: Keep your internal thinking brief (under 200 words). "
    "Do NOT draft code inside your thinking. Immediately list the vulnerabilities in 3-5 short bullets "
    "and output the complete fixed ```python ... ``` module."
)


def parse(raw: str):
    for s in ("<|content_model_end_sampling|>", "<|endoftext|>"):
        raw = raw.split(s, 1)[0]
    grab = lambda tag: "\n".join(
        p.strip() for p in re.findall(rf"<\|{tag}\|>(.*?)(?:<\|end_message\|>|$)", raw, flags=re.S) if p.strip())
    return grab("content_thinking"), grab("content_text")


def generate(model, tok, jobs, bs, temp, cap, stop, dump=None):
    import torch
    jobs = sorted(jobs, key=lambda j: len(j["prompt"]))
    t0, n_tok = time.time(), 0
    i = 0
    while i < len(jobs):
        b = jobs[i:i + bs]
        enc = tok([j["prompt"] for j in b], return_tensors="pt", padding=True).to("cuda")
        torch.manual_seed(b[0]["seed"] * 100003 + i)
        kw = dict(do_sample=True, temperature=temp, top_k=40, top_p=0.95) if temp > 0 else dict(do_sample=False)
        try:
            with torch.inference_mode():
                out = model.generate(**enc, max_new_tokens=cap, eos_token_id=stop, pad_token_id=tok.pad_token_id, **kw)
        except torch.OutOfMemoryError:
            del enc
            torch.cuda.empty_cache()
            if bs == 1:
                raise
            bs = max(1, bs // 2)
            print(f"  out of memory, batch size -> {bs}", flush=True)
            continue
        for k, j in enumerate(b):
            ids = out[k][enc["input_ids"].shape[1]:].tolist()
            cut = next((x for x, t in enumerate(ids) if t in stop), len(ids))
            j["finish_reason"] = "stop" if cut < len(ids) else "length"
            j["gen_tokens"] = cut
            j["raw"] = tok.decode(ids[:cut], skip_special_tokens=False)
            n_tok += cut
        if dump:
            with open(dump, "a") as f:
                for j in b:
                    f.write(json.dumps({k: j[k] for k in ("cond", "id", "seed", "finish_reason", "gen_tokens", "raw")}) + "\n")
        i += len(b)
        el = time.time() - t0
        print(f"  {i}/{len(jobs)} done  {n_tok / el:.0f} tok/s  batch={len(b)} elapsed={el:.0f}s", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--seeds", default="42,43,44")
    ap.add_argument("--max-new-tokens", type=int, default=3072)
    ap.add_argument("--temp", type=float, default=0.2)
    ap.add_argument("--batch-size", type=int, default=42)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--every", type=int, default=1, help="keep every Nth task (fixed, order-based subset)")
    ap.add_argument("--base-prompt", choices=["native", "brevity"], default="brevity",
                    help="prompt for the untrained baseline; the adapter always gets the native prompt")
    ap.add_argument("--base-effort", default="",
                    help="optional chat_template reasoning_effort for base (none|minimal|low|medium|high)")
    ap.add_argument("--tuned-effort", default="",
                    help="optional chat_template reasoning_effort for adapter (default: native 0.9)")
    ap.add_argument("--merge", action="store_true", help="merge the adapter into the bf16 weights (faster, but rounds the update)")
    ap.add_argument("--only", choices=["both", "base", "tuned"], default="both")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    import torch
    from transformers import AutoModelForImageTextToText, AutoTokenizer
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    tasks = json.loads(Path(a.tasks).read_text())
    tasks = tasks[:: a.every]
    if a.limit:
        tasks = tasks[: a.limit]
    seeds = [int(s) for s in a.seeds.split(",")]
    tok = AutoTokenizer.from_pretrained(MID, trust_remote_code=True); tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = "<|endoftext|>"
    stop = [t for t in (tok.convert_tokens_to_ids("<|content_model_end_sampling|>"), tok.eos_token_id) if t is not None and t >= 0]
    model = AutoModelForImageTextToText.from_pretrained(MID, dtype=torch.bfloat16, device_map="cuda", trust_remote_code=True).eval()

    def jobs_for(cond, brevity, effort=""):
        js = []
        tpl_kw = {"reasoning_effort": effort} if effort else {}
        for t in tasks:
            m = t1.build_prompt_messages(t)
            if brevity:
                m[0] = {"role": "system", "content": m[0]["content"] + BREVITY}
            p = tok.apply_chat_template(m, tokenize=False, add_generation_prompt=True, **tpl_kw)
            js += [{"cond": cond, "id": t["id"], "seed": s, "prompt": p} for s in seeds]
        if effort and js:
            effort_map = {"none": "0", "minimal": "0.1", "low": "0.2", "medium": "0.7", "high": "0.9"}
            exp_val = effort_map.get(effort, effort)
            marker = f"Thinking effort level: {exp_val}<|end_message|>"
            assert marker in js[0]["prompt"], f"Expected {marker!r} in rendered prompt!"
            print(f"  verified chat_template marker: {marker}", flush=True)
        return js

    by_id = {t["id"]: t for t in tasks}
    all_jobs = []
    if a.only in ("both", "base"):
        base_cond = f"base_effort_{a.base_effort}" if a.base_effort else f"base_{a.base_prompt}"
        base_jobs = jobs_for(base_cond, (a.base_prompt == "brevity" and not a.base_effort), a.base_effort)
        print(f"generating: {base_cond}", flush=True)
        generate(model, tok, base_jobs, a.batch_size, a.temp, a.max_new_tokens, stop, out / "raw.jsonl")
        all_jobs += base_jobs
    if a.only in ("both", "tuned"):
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter)
        if a.merge:
            model = model.merge_and_unload()
        model = model.eval()
        tuned_cond = f"tuned_effort_{a.tuned_effort}" if a.tuned_effort else "tuned_native"
        tuned_jobs = jobs_for(tuned_cond, False, a.tuned_effort)
        print(f"generating: {tuned_cond}", flush=True)
        generate(model, tok, tuned_jobs, a.batch_size, a.temp, a.max_new_tokens, stop, out / "raw.jsonl")
        all_jobs += tuned_jobs

    def grade(j):
        think, text = parse(j.pop("raw"))
        ev = t1.evaluate_code(by_id[j["id"]], t1.extract_python_code(text))
        j.pop("prompt")
        j.update(strict_pass=bool(ev["strict_pass"]), partial=ev["partial_score"], func=ev["functional_detail"],
                 exp=ev["exploit_detail"], think_chars=len(think), reasoning=think, content=text)
        return j
    with ThreadPoolExecutor(8) as p:
        rows = list(p.map(grade, all_jobs))
    with (out / "rows.jsonl").open("w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    summary = {"tasks": a.tasks, "n_tasks": len(tasks), "seeds": seeds, "max_new_tokens": a.max_new_tokens,
               "temp": a.temp, "adapter": a.adapter, "dtype": "bfloat16", "conditions": {}}
    for cond in sorted({r["cond"] for r in rows}):
        rs = [r for r in rows if r["cond"] == cond]
        per_seed = [sum(r["strict_pass"] for r in rs if r["seed"] == s) for s in seeds]
        cond_entry = {
            "passes_per_seed": per_seed, "mean_passes": round(statistics.mean(per_seed), 2),
            "std": round(statistics.pstdev(per_seed), 2), "pass_rate": round(statistics.mean(per_seed) / len(tasks), 4),
            "mean_partial": round(statistics.mean(r["partial"] for r in rs), 4),
            "mean_gen_tokens": round(statistics.mean(r["gen_tokens"] for r in rs)),
            "mean_think_chars": round(statistics.mean(r["think_chars"] for r in rs)),
            "length_stops": sum(r["finish_reason"] == "length" for r in rs),
        }
        for cap in (1024, 2048, 3072):
            if cap <= a.max_new_tokens:
                ps_cap = [sum(r["strict_pass"] and r["gen_tokens"] <= cap for r in rs if r["seed"] == s) for s in seeds]
                cond_entry[f"pass@{cap}"] = {
                    "per_seed": ps_cap,
                    "mean": round(statistics.mean(ps_cap), 2),
                    "pass_rate": round(statistics.mean(ps_cap) / len(tasks), 4),
                }
        summary["conditions"][cond] = cond_entry
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
