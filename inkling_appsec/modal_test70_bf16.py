#!/usr/bin/env python3
"""Parallel Modal B200 full-precision bf16 evaluation on the locked fresh_test70 split (70 tasks x 3 seeds)."""
from __future__ import annotations

import json
import statistics
import subprocess
from pathlib import Path
import modal

app = modal.App("halo-inkling-test70-bf16")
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
def run_shard(spec: dict) -> dict:
    # Slice the task file cleanly inside /tmp so each B200 runs one 35-task batch!
    tasks = json.loads(Path("/repo/data/fresh_test70.json").read_text())
    shard = tasks[spec["start"] : spec["end"]]
    shard_path = Path(f"/tmp/shard_{spec['start']}_{spec['end']}.json")
    shard_path.write_text(json.dumps(shard))
    out_dir = Path("/mnt/halo/eval") / spec["out_name"]
    cmd = f"cd /repo && python scripts/overnight/judge_eval.py --tasks {shard_path} {spec['args']} --out {out_dir}"
    print(cmd, flush=True)
    rc = subprocess.run(["bash", "-c", cmd]).returncode
    volume.commit()
    rows_path = out_dir / "rows.jsonl"
    rows = [json.loads(line) for line in rows_path.read_text().splitlines()] if rows_path.exists() else []
    return {"spec": spec, "rc": rc, "rows": rows}


@app.local_entrypoint()
def main(max_new_tokens: int = 3072, out_local: str = "results/overnight/bf16_test70_summary.json"):
    adapter = "/mnt/halo/checkpoints/sft_v6b/checkpoint-104"
    conds = [
        ("sft_v6b_native", f"--adapter {adapter} --only tuned --max-new-tokens {max_new_tokens} --batch-size 35"),
        ("base_effort_minimal", f"--adapter {adapter} --only base --base-effort minimal --max-new-tokens {max_new_tokens} --batch-size 35"),
        ("base_brevity", f"--adapter {adapter} --only base --base-prompt brevity --max-new-tokens {max_new_tokens} --batch-size 35"),
        ("base_native", f"--adapter {adapter} --only base --base-prompt native --max-new-tokens {max_new_tokens} --batch-size 35"),
    ]
    specs = []
    for name, base_args in conds:
        seeds = (42, 43, 44)
        for seed in seeds:
            for start, end in ((0, 35), (35, 70)):
                specs.append({
                    "name": name,
                    "seed": seed,
                    "start": start,
                    "end": end,
                    "args": f"{base_args} --seeds {seed}",
                    "out_name": f"bf16_test70_{name}_s{seed}_{start}_{end}",
                })
    print(f"Launching {len(specs)} shards on Modal B200...", flush=True)
    results = list(run_shard.map(specs))
    by_cond = {}
    for res in results:
        if res["rc"] != 0:
            print("SHARD FAILED:", res["spec"]["out_name"], "rc=", res["rc"], flush=True)
        by_cond.setdefault(res["spec"]["name"], []).extend(res["rows"])

    out_path = Path(out_local)
    out_rows_dir = out_path.parent / "bf16_test70_rows"
    out_rows_dir.mkdir(parents=True, exist_ok=True)
    tasks_all = json.loads(Path("data/fresh_test70.json").read_text())
    sub24_ids = {t["id"] for t in tasks_all[::3]}
    sub14_ids = {t["id"] for t in tasks_all[::5]}

    summary_out = {}
    for name, rows in sorted(by_cond.items()):
        with (out_rows_dir / f"{name}.jsonl").open("w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        seeds = sorted({r["seed"] for r in rows})
        entry = {
            "n_rows": len(rows),
            "seeds": seeds,
            "mean_gen_tokens": round(statistics.mean(r["gen_tokens"] for r in rows)),
            "mean_think_chars": round(statistics.mean(r["think_chars"] for r in rows)),
            "length_stops": sum(1 for r in rows if r["finish_reason"] == "length"),
        }
        for label, subset in (("all70", None), ("every3_24", sub24_ids), ("every5_14", sub14_ids)):
            sub_rows = rows if subset is None else [r for r in rows if r["id"] in subset]
            n_t = 70 if subset is None else len(subset)
            entry[label] = {}
            for cap in (1024, 2048, 3072):
                per_s = [sum(1 for r in sub_rows if r["seed"] == s and r["strict_pass"] and r["gen_tokens"] <= cap) for s in seeds]
                mean_p = statistics.mean(per_s)
                std_p = statistics.pstdev(per_s) if len(per_s) > 1 else 0.0
                entry[label][f"pass@{cap}"] = {
                    "per_seed": per_s,
                    "mean": round(mean_p, 2),
                    "std": round(std_p, 2),
                    "pct": round(100.0 * mean_p / n_t, 2),
                }
        summary_out[name] = entry
    out_path.write_text(json.dumps(summary_out, indent=2))
    print(json.dumps(summary_out, indent=2))
