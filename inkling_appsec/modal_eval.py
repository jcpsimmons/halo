#!/usr/bin/env python3
"""Run scripts/overnight/judge_eval.py on one Modal B200 in the stock Halo image (nothing installed, no token passed to the eval)."""
import subprocess
import modal

app = modal.App("halo-inkling-appsec-eval")
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:blackwell-1.3.0").entrypoint([])
    .env({"HF_HOME": "/mnt/halo/hf", "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"})
    .add_local_file("scripts/overnight/judge_eval.py", "/repo/scripts/overnight/judge_eval.py")
    .add_local_file("screen/track1_appsec.py", "/repo/screen/track1_appsec.py")
    .add_local_dir("data", "/repo/data", ignore=lambda p: not (p.name.startswith("fresh_") and p.suffix == ".json"))
)
volume = modal.Volume.from_name("halo-runs")


@app.function(image=image, gpu="B200", volumes={"/mnt/halo": volume}, timeout=100 * 60)
def run(args: str, out_name: str) -> str:
    cmd = f"cd /repo && python scripts/overnight/judge_eval.py {args} --out /mnt/halo/eval/{out_name}"
    print(cmd, flush=True)
    rc = subprocess.run(["bash", "-c", cmd]).returncode
    volume.commit()
    return f"EVAL_EXIT {rc}"


@app.local_entrypoint()
def main(args: str, out_name: str):
    print(run.remote(args, out_name))
