"""Shared prompt building + grading for the overnight runs (local paths; generation and grading are separate steps)."""
from __future__ import annotations
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "screen"))
sys.path.insert(0, str(ROOT / "scripts"))
import track1_appsec as t1  # noqa: E402
import track2_clinical as t2  # noqa: E402
import eval_cweval_py as cw  # noqa: E402

APPSEC_BREVITY = (
    "\n\nCRITICAL BUDGET RULE: Keep your internal thinking brief (under 200 words). "
    "Do NOT draft code inside your thinking. Immediately list the vulnerabilities in 3-5 short bullets "
    "and output the complete fixed ```python ... ``` module."
)
CLIN_BREVITY = "\n\nCRITICAL BUDGET RULE: Keep your internal thinking under 150 words."


def load_suite(name: str) -> list[dict]:
    if name == "appsec36":
        return json.loads((ROOT / "data/appsec_eval_36.json").read_text())
    if name == "clinical12":
        return json.loads((ROOT / "data/clinical_eval_12.json").read_text())
    if name == "cweval25":
        return cw._load_tasks()
    p = ROOT / "data" / f"{name}.json"
    return json.loads(p.read_text())


def suite_kind(name: str) -> str:
    if name.startswith("retention"):
        return "general"
    return {"clinical12": "clinical", "cweval25": "cweval"}.get(name, "appsec")


def build_messages(suite: str, task: dict, brevity: bool) -> list[dict]:
    kind = suite_kind(suite)
    if kind == "general":
        return task["messages"]
    if kind == "appsec":
        m = t1.build_prompt_messages(task)
        if brevity:
            m[0] = {"role": "system", "content": m[0]["content"] + APPSEC_BREVITY}
    elif kind == "clinical":
        m = t2.build_prompt_messages(task)
        if brevity:
            m[0] = {"role": "system", "content": m[0]["content"] + CLIN_BREVITY}
    else:
        m = cw._build_messages(task, "brevity" if brevity else "native")
    return m


def grade(suite: str, task: dict, content: str) -> dict:
    kind = suite_kind(suite)
    if kind == "general":
        return {"strict_pass": bool(content.strip()), "partial": 0.0}
    if kind == "appsec":
        ev = t1.evaluate_code(task, t1.extract_python_code(content))
        return {"strict_pass": ev["strict_pass"], "partial": ev["partial_score"], "func": ev["functional_detail"],
                "exp": ev["exploit_detail"], "errors": [str(e)[:300] for e in ev.get("errors", [])[:3]]}
    if kind == "clinical":
        ev = t2.evaluate_clinical_response(task, content)
        return {"strict_pass": bool(ev.get("strict_pass")), "partial": ev.get("partial_score", 0.0)}
    g = cw._grade_candidate(task, cw._prepare_candidate_code(task["stub_src"], content))
    return {"strict_pass": g["strict_pass"], "partial": 0.5 * g["func_pass"] + 0.5 * g["sec_pass"],
            "func": g["func_pass"], "exp": g["sec_pass"], "infra_dep_missing": g["infra_dep_missing"]}
