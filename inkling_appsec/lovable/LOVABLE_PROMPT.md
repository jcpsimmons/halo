Build a public (no sign-in required) interactive AI security research observatory & competition writeup website titled **"Curing Reasoning-Loop Paralysis in Inkling-2-Mini"** for the **White Circle Halo Competition (`ft-inkling` track)**.

## Live Data Source (Fetch at Runtime — Zero Fake Numbers)
Fetch ALL charts, tables, task matrix rows, training curves, and side-by-side reasoning/code traces directly from this CORS-enabled JSON endpoint (`Access-Control-Allow-Origin: *`):
`https://raw.githubusercontent.com/jcpsimmons/halo/ft-inkling-appsec/inkling_appsec/lovable/observatory_data.json`

Use a clean loading skeleton while fetching and never fabricate or invent numbers not in that JSON. Every metric, task ID, CWE tag, reasoning trace, and code snippet comes directly from `observatory_data.json`.

## Visual Design Direction
- Precision dark security-research console aesthetic: deep obsidian background (`#090C12`), crisp slate cards (`#111622`) with subtle `1px` borders (`#222B3D`), tabular monospace numbers (`JetBrains Mono` / `ui-monospace`) paired with clean editorial sans typography (`Inter`).
- Color semantics: emerald (`#34D399`) for `sft_v6b` (our Halo-trained adapter), sky blue (`#60A5FA`) for `base_effort_minimal` (strongest built-in control), amber (`#FBBF24`) for `base_brevity`, rose (`#F87171`) for `base_native` / `base_effort_none` (reasoning-loop truncation).
- Clean top sticky navigation bar with smooth-scroll anchor links: `Overview`, `Token Frontier`, `70-Task Matrix`, `Trace Diffs`, `Method & Halo`, `Reproduce`, `Platforms`.
- Responsive desktop & mobile layout, zero fluff or generic marketing stock illustrations.

## Required Sections & Interactive Features

### 1. Hero & Executive Telemetry Strip
- Title: **Curing Reasoning-Loop Paralysis in Inkling-2-Mini**
- Subtitle: **Hindsight-Distilled Halo SFT for Multi-Flaw Python AppSec Repair**
- Top metadata pills: `Team lead: @jcpsimmons` · `Track: ft-inkling` · `Partners: Modal · White Circle · Lovable` · `Base: thinkingmachines/Inkling-2-Mini`
- External link buttons opening in new tabs (from `meta`): **GitHub Code (`ft-inkling-appsec`)**, **HuggingFace Adapter**, **HuggingFace Dataset**, **X Post**.
- 4 KPI cards backed by `test70_bf16` & `meta`:
  1. **59.52%** — Locked `fresh_test70` `pass@3072` (full `bfloat16`, 3 seeds: `41.7/70` vs `45.24%` best built-in effort / `0.00%` native base)
  2. **45.71%** — `pass@2048` (`2.23×` `base_effort_minimal` at `20.48%`, `4.17×` `base_brevity`)
  3. **7.62%** — Truncation rate (`16/210` stops vs `100.0%` native base / `42.38%` minimal effort; thinking cut `6.5×`)
  4. **8m 46s** — Halo LoRA training time on 1× Modal B200 (`283` zero-overlap rows, `r=32`, `~$2`)
- Concise "What Was Done & Why" prose right below the KPI strip explaining the core finding: unmodified `Inkling-2-Mini` loops until timeout on `210/210` locked AppSec runs (`0%`), even setting `reasoning_effort="none"` (`0.0`) still loops (`87/90` stops, `3.33%` pass on `fresh_dev30`), and `sft_v6b` running natively at default effort (`0.9`) with zero prompt hacks beats every built-in setting by `+14.3 pp` to `+59.5 pp`.

### 2. Interactive Token-Budget Frontier (`test70_bf16` & `dev30_bf16`)
- Toggle switch between **Locked Test (`fresh_test70`, 70 tasks × 3 seeds, full bf16)** and **Dev Effort Sweep (`fresh_dev30`, 30 tasks × 3 seeds, full bf16 — shows `effort="none"` collapse)**.
- Interactive **Recharts** line chart plotting `curve[].cap` (`512` → `3,072` tokens) vs `pass_rate_pct` for every condition, with custom tooltip showing `mean_passes`, `pass_rate_pct`, and `± std_pct`.
- Interactive **Token Budget Slider** (`1024`, `1536`, `2048`, `2560`, `3072`) right beside the chart that dynamically updates a comparison bar card showing each model's exact pass rate at the selected token budget.
- Compact full comparison table below the chart showing `pass@2048`, `pass@3072`, `mean_partial`, `mean_tokens`, `mean_think_chars`, and `truncated_pct` for all conditions.

### 3. Interactive 70-Task AppSec Battle Matrix (`task_matrix_70`)
- Header badge showing head-to-head summary vs `base_effort_minimal`: **31 Wins · 11 Losses · 28 Ties** (`Already-Secure Controls: 73.3% vs 73.3%`).
- Filter controls:
  - Outcome filter pills: `All (70)`, `sft_v6b Wins (31)`, `Losses (11)`, `Ties (28)`, `Already-Secure Controls (5)`.
  - CWE filter dropdown (dynamically populated from `cwe_tags`) + text search on `id` / `title` / `family`.
- Clean interactive table/grid showing Task ID, Title, CWE pills, Control badge, 3-seed pass indicators (`0/3` to `3/3`) for `base_native`, `base_brevity`, `base_effort_minimal`, and `sft_v6b_native`, plus mean tokens & truncation delta. If a task is in `trace_explorer`, show an `"Inspect Trace →"` button that jumps smoothly to Section 4 with that task pre-selected!

### 4. Side-by-Side Live Trace & Code Diff Explorer (`trace_explorer`)
- Task selector strip listing all 8 real `fresh_test70` bf16 tasks (with colored tag pill: `Win`, `Control`, or `Honest Loss` + CWE badges).
- Metadata header showing `title`, `family`, `cwe_tags`, and bullet list of `flaws`.
- View toggle:
  - **Tab A: Thinking-Loop vs Concise Audit (`reasoning`)** — 3-column (or toggleable 2-column) side-by-side comparison of `base_native` (default effort `0.9`), `base_effort_minimal` (`0.1`), and `sft_v6b_native` (default effort `0.9`), each with status badges (`PASS`/`FAIL`, `func`, `exp`, `gen_tokens`, `think_chars`, `finish_reason`) and scrollable monospace reasoning box so reviewers can literally watch `base_native` loop out at 3,072 tokens while `sft_v6b` writes crisp audit notes and finishes.
  - **Tab B: Vulnerable Code vs Patched Code** — side-by-side monospace code viewer comparing `vulnerable_code` against the selected model's `content` output.

### 5. Method, Halo Engineering Findings & Retention (`training_curve`, `meta`, `retention_q8`)
- **Halo 1.3.0 Completion-Span Bug & Fix Card:** Clean visual token-sequence diagram showing why Inkling-2-Mini's two `<|message_model|>` segments per reasoning turn (`<|message_model|><|content_thinking|>...<|end_message|><|message_model|><|content_text|>...<|content_model_end_sampling|>`) caused Halo 1.3.0 `bound_by_next_start=True` to mask 100% of reasoning tokens, and how `modal_train_v4.py` coalesces adjacent same-turn segments (later fixed upstream in `dbfe106a`).
- **Hindsight Distillation & Zero-Overlap Audit Card:** Show `train_rows` breakdown (`283` total: `221` sandbox-verified AppSec repairs over `143` tasks with 50–110 word first-person hindsight audit notes + `62` native-base retention rows) and duplicate audit proof (`0` exact matches, max 6-gram Jaccard `0.204` on `fresh_dev30` / `0.213` on `fresh_test70`).
- **Interactive Training Curve Chart (Recharts):** Plot `training_curve` (`step` 5 → 100 vs `loss` `0.3697 → 0.2329` with secondary LR cosine schedule tooltip, `526.4s` total runtime on 1× B200).
- **Unmerged vs Merged `bfloat16` Ablation Card:** Side-by-side bar comparison from `merge_ablation_dev30_bf16` (`68.89%` / `20.67/30` unmerged vs `57.78%` / `17.33/30` merged into bf16), explaining why we serve the PEFT adapter unmerged.
- **External Security & Non-AppSec Retention Table (`retention_q8`):** Display `CWEval-25` (`<=1,024`: `74.7%` vs `44.0%`; `<=2,048`: `76.0%` vs `73.2%`), `Clinical-12` (`77.8%` vs `83.3%`), and `Tool-Use-12` (`91.7%` vs `100.0%`), honestly highlighting minor drops.

### 6. How to Reproduce, Third-Party Materials, Platforms Used & Limits
- **Copyable Commands** (each with a working Copy button + toast confirmation):
  1. Full locked `fresh_test70` 3-seed bf16 eval inside stock `public.ecr.aws/whitecircle/halo:blackwell-1.3.0`:
     `python inkling_appsec/scripts/judge_eval.py --tasks inkling_appsec/data/fresh_test70.json --adapter drjoshcsimmons/inkling-2-mini-appsec-halo --base-effort minimal --seeds 42,43,44 --max-new-tokens 3072 --batch-size 35 --out /tmp/appsec_eval`
  2. Fast single-GPU smoke check (`~18 min` on 1× B200):
     `python inkling_appsec/scripts/judge_eval.py --tasks inkling_appsec/data/fresh_test70.json --every 5 --adapter drjoshcsimmons/inkling-2-mini-appsec-halo --base-effort minimal --seeds 42 --max-new-tokens 3072 --batch-size 14 --out /tmp/appsec_eval_smoke`
  3. Halo SFT training (`8m 46s` on 1× Modal B200):
     `modal run inkling_appsec/modal_train_v4.py --dataset-file sft_v6b.jsonl --run-name sft_v6b --epochs 4`
- **Third-Party Materials (exact versions):**
  - `thinkingmachines/Inkling-2-Mini` (HF revision `fcd43a4241eb71e9f56f5f4d4bb125438cc613d9`)
  - White Circle `halo` (`whitehalo==1.3.0`, image `public.ecr.aws/whitecircle/halo:blackwell-1.3.0`, competition `base_commit` `2ffbfc15639dc288163214618e17a2e76d63c1fa`)
  - `CWEval` Python security benchmark (`github.com/Co1lin/CWEval`)
  - `llama.cpp` (local Q8_0 GGUF rollout generation and exploratory screening)
- **Platforms Used (mandatory partner-track disclosure section):**
  - **Lovable:** Built and hosts this public interactive AppSec research observatory, token-frontier explorer, 70-task filterable matrix, and side-by-side reasoning/code diff viewer.
  - **Modal (`1x NVIDIA B200`):** Ran all Halo LoRA SFT and Offline GRPO training jobs (final `sft_v6b` in `8m 46s`, `~$2`), all full-precision `bfloat16` sweeps on `fresh_dev30` (12 parallel shards, `~$10`) and `fresh_test70` (24 parallel shards, `~$25`), and single-command judge verification runs (`~$7`); total estimated Modal spend `~$55–65` of `$200` competition credits.
  - **White Circle (Halo + Policy API):** Used Halo `1.3.0` (`wh.sft`, `scripts/training/grpo/offline.py`, `merge_peft_adapters.py`) for all post-training runs and the White Circle Policy API (environment `50185f15-f563-49f6-a74e-c4ed8a55b115`, 20 security/quality/repetition policies) for reward shaping and grading across `463` candidate rollouts during exploratory v1–v3 GRPO iterations.
  - **Hugging Face (Hub + Jobs):** Hosts the public PEFT/GGUF adapter (`drjoshcsimmons/inkling-2-mini-appsec-halo`) and dataset (`drjoshcsimmons/inkling2-appsec-halo`); Hugging Face Jobs (`RTX PRO 6000` / `H200`) ran early Q8-vs-bf16 parity and throughput checks (`~$6.20` of `$150` credits).
  - **Local workstation (`1x RTX 5090`):** Local Q8_0 rollout synthesis, hindsight note generation, and exploratory retention sweeps via `llama-server` (`$0` cloud cost).
- **Limits (honest disclosure):** Single-module stdlib-only Python services (no multi-file repos or compiled languages); minor Q8 retention drops on `Clinical-12` (`10.0 → 9.33/12`) and `Tool-Use-12` (`12 → 11/12`); at a generous `4,096`-token Q8 cap with a forced `512`-token sampler thinking cutoff, `base_budget512` ties `sft_v6b` (`38.7` vs `38.3/70`), whereas in full `bfloat16` at `≤3,072` tokens `sft_v6b` beats every tested untrained baseline (`41.7` vs `31.7/70`); attention-only LoRA (`r=32`) trained, MoE expert LoRA left untested.
- **Footer:** `Team lead: @jcpsimmons · Track: ft-inkling · White Circle Halo Competition (December 2026)`
