#!/usr/bin/env python3
"""Parallel Modal B200 sweep for Inkling-2-Mini reasoning_effort & bf16 baselines."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
import modal

app = modal.App("halo-inkling-effort-sweep")
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:blackwell-1.3.0")
    .entrypoint([])
    .env({"HF_HOME": "/mnt/halo/hf", "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"})
    .add_local_file("scripts/overnight/judge_eval.py", "/repo/scripts/overnight/judge_eval.py")
    .add_local_file("screen/track1_appsec.py", "/repo/screen/track1_appsec.py")
    .add_local_dir("data", "/repo/data", ignore=lambda p: not (p.name.startswith("fresh_") and p.suffix == ".json"))
)
volume = modal.Volume.from_name("halo-runs")


@app.function(image=image, gpu="B200", volumes={"/mnt/halo": volume}, timeout=45 * 60)
def run_one(spec: dict) -> dict:
    out_dir = Path("/mnt/halo/eval") / spec["out_name"]
    cmd = f"cd /repo && python scripts/overnight/judge_eval.py {spec['args']} --out {out_dir}"
    print(cmd, flush=True)
    rc = subprocess.run(["bash", "-c", cmd]).returncode
    volume.commit()
    summary_path = out_dir / "summary.json"
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    rows_path = out_dir / "rows.jsonl"
    rows = [json.loads(line) for line in rows_path.read_text().splitlines()] if rows_path.exists() else []
    return {"spec": spec, "rc": rc, "summary": summary, "rows": rows}


@app.local_entrypoint()
def main(suite: str = "fresh_dev30", max_new_tokens: int = 3072, out_local: str = "results/overnight/bf16_effort_dev30.json"):
    specs = []
    tasks_file = f"data/{suite}.json"
    adapter = "/mnt/halo/checkpoints/sft_v6b/checkpoint-104"
    # Parallelize by (condition, seed) so all containers finish in ~4-11 minutes wall clock!
    conds = [
        ("base_effort_none", f"--tasks {tasks_file} --adapter {adapter} --only base --base-effort none --max-new-tokens {max_new_tokens} --batch-size 30"),
        ("base_effort_minimal", f"--tasks {tasks_file} --adapter {adapter} --only base --base-effort minimal --max-new-tokens {max_new_tokens} --batch-size 30"),
        ("base_effort_low", f"--tasks {tasks_file} --adapter {adapter} --only base --base-effort low --max-new-tokens {max_new_tokens} --batch-size 30"),
        ("base_brevity", f"--tasks {tasks_file} --adapter {adapter} --only base --base-prompt brevity --max-new-tokens {max_new_tokens} --batch-size 30"),
    ]
    for name, base_args in conds:
        for seed in (42, 43, 44):
            specs.append({
                "name": name,
                "seed": seed,
                "args": f"{base_args} --seeds {seed}",
                "out_name": f"bf16_{suite}_{name}_s{seed}",
            })
    results = list(run_one.map(specs))
    out_path = Path(out_local)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Save compact rows + summary per condition
    by_cond = {}
    for res in results:
        name = res["spec"]["name"]
        by_cond.setdefault(name, []).extend(res["rows"])
    out_rows_dir = out_path.parent / f"bf16_effort_{suite}_rows"
    out_rows_dir.mkdir(parents=True, exist_ok=True)
    summary_out = {}
    for name, rows in sorted(by_cond.items()):
        with (out_rows_dir / f"{name}.jsonl").open("w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        seeds = sorted({r["seed"] for r in rows})
        caps = {}
        for cap in (1024, 2048, 3072):
            if cap <= max_new_tokens:
                per_s = [sum(1 for r in rows if r["seed"] == s and r["strict_pass"] and r["gen_tokens"] <= cap) for s in seeds]
                caps[f"pass@{cap}"] = {"per_seed": per_s, "mean": round(sum(per_s) / len(per_s), 2)}
        summary_out[name] = {
            "n_rows": len(rows),
            "seeds": seeds,
            "mean_gen_tokens": round(sum(r["gen_tokens"] for r in rows) / max(1, len(rows))),
            "length_stops": sum(1 for r in rows if r["finish_reason"] == "length"),
            **caps,
        }
    out_path.write_text(json.dumps(summary_out, indent=2))
    print(json.dumps(summary_out, indent=2))
