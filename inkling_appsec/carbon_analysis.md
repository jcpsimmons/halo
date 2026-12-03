# Inkling-2-Mini AppSec Guard — Deep Decomposition & Winning Compute Strategy (`carbon_analysis.md`)

**Date:** 2026-12-03 · **Track:** `ft-inkling` (`thinkingmachines/Inkling-2-Mini`) · **Partner Tracks:** `white-circle`, `modal`, `lovable` · **Cutoff:** Dec 10, 2026, 11:59 PM CET (22:59 UTC)

---

## 0. Immediate Action (Do This First)

1. **Let in-flight `grpo_v3` finish its local eval, then STOP its auto-sync** before it overwrites Hugging Face or pushes a final claim.
2. **Do not run a `grpo_v4` on the current 72-prompt GGUF loop.** You have spent `<1 GPU-hour` on Modal B200s so far while bottlenecking rollouts on one local RTX 5090 in `Q8_0.gguf`.
3. **Pivot your compute credits immediately to the 4-stage Modal B200 plan in Section 4:** native `bf16` evaluation & rollout fleets (`16x–32x B200`), rejection-sampled self-distillation (`5,000+` verified tasks with real `<think>` traces), **Attention + Routed Expert LoRA** (`gate_up_proj`, `down_proj`), and **6–8 rounds of Iterative Native-bf16 Batch-Online GRPO** (`G=16`, per-flaw sandbox rewards).

---

## 1. Decomposition of What Has Been Done So Far

### 1.1 Timeline & Artifacts Built
1. **Phenomenon Discovery (Strong):** Unmodified `Inkling-2-Mini` (`inkling2_loop`, 24 layers with layers 6–17 looped 3× = 48 effective layer calls, 128 routed experts) enters runaway `<think>` loops on multi-vulnerability Python audits: `0/36` at `max_tokens=3072` (`10,462` mean `<think>` chars, 100% truncated) and still `0/6` at `7,168` tokens (~24k `<think>` chars). Setting thinking budget to `0` (`budget_0`) also collapses (`0/6`, emitting 53k garbage chars), proving the model *requires* bounded reasoning rather than zero reasoning.
2. **Zero-Training Baselines (Falsification):** Adding a 1-line brevity system prompt (`base_brevity_prompt`) jumps AppSec-36 to **`16/36 (44.4%)`** with zero training; capping thinking at 512 tokens (`base_budget_512`) hits **`12/36 (33.3%)`** on AppSec-36 and **`4/4 (100%)`** on the Clinical subset.
3. **Synthetic Corpus & Subprocess Oracle:**
   - `appsec_train_180.json` (18 single/dual-flaw templates × 10 domains)
   - `appsec_sft_compound_60.json` (6 compound templates × 10 domains)
   - `appsec_rl_hard_60.json` (6 compound RL templates × 10 domains)
   - `appsec_eval_36.json` (12 Track-1 core tasks + 6 compound templates × 4 held-out domains)
   - External benchmark: 25 official Python tasks from `Co1lin/CWEval` (`external_bench/cweval_py/`).
4. **Halo Training Progression (`1x Modal B200` per run, 4–23 min each):**
   - **Masking Discovery:** Found that `Inkling-2-Mini` emits two `<|message_model|>` markers per turn (`<|message_model|><|content_thinking|>...<|end_message|>` then `<|message_model|><|content_text|>...<|content_model_end_sampling|>`). Under `bound_by_next_start=True` in `halo/data/completion_spans.py`, the thinking span has no EOS token before the next `<|message_model|>`, turning it into a `-1` no-op span and masking 100% of `<think>` tokens during completion-only SFT.
   - **`sft_v2`:** 210 rows, rank-16 attention LoRA, `train_on_completions_only=False` → `8/36` strict (`10/36` truncated).
   - **`grpo_v1` & `grpo_v2_ep1..3`:** Offline GRPO (`scripts/training/grpo/offline.py`) on 90–113 groups (`n=4` local GGUF rollouts + off-policy expert anchors), scored `0.50 * sandbox + 0.35 * WhiteCircle + 0.15 * concise`. `grpo_v2_ep2` eliminated truncation (`0/36`) and reached `13/36` (`37.0% ± 4.2%` over 3 seeds, mixed temp `0.0/0.2/0.2`).
   - **`sft_v3`:** 360 rows (`train_180 + cmp_60 + rl_60 + 60 preservation`), rank-32 attention LoRA with runtime monkey-patch on `completion_spans.py` → **`16/36 (44.4%)`** on AppSec-36 and **`18/25 (72.0%)`** on external `CWEval` Python (at 259 mean tokens).
   - **In-flight `grpo_v3`:** Sampling `72 × 4 = 288` local `Q8_0.gguf` rollouts from `sft_v3` (all 72 prompts drawn from `sft_v3`'s own training corpus!), grading via sandbox + 20 White Circle policies, then running 3 epochs of rank-16 Offline GRPO on 1× Modal B200.

### 1.2 Consolidated Scoreboard (What the Numbers Actually Say)

| Variant | AppSec-36 Strict (`3072` tok) | AppSec-36 Partial | AppSec Truncated | CWEval-25 Strict | Clinical-12 (`2048` tok) | Tool-Use-12 | Mean `<think>` (AppSec) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base` (native default) | 0/36 (0.0%) | 0.000 | 36/36 | 8/25 (32%)* | 3/12 (25%)* | **12/12 (100%)** | 10,462 chars |
| `base + budget_512` | 12/36 (33.3%) | 0.561 | 3/36 | *unmeasured* | **4/4 (100%)**† | *unmeasured* | 1,831 chars |
| `base + brevity_prompt` | **16/36 (44.4%)** | 0.575 | 8/36 | 9/25 (36%)* | 3/4 (75%)† | *unmeasured* | 4,244 chars |
| `grpo_v2_ep2` (current YAML) | 13/36 (36.1%) | **0.602** | **0/36** | *unmeasured* | 7/12 (58.3%) | 10/12 (83.3%) | 466 chars |
| `sft_v3` (latest checkpoint) | **16/36 (44.4%)** | 0.578 | **0/36** | **18/25 (72%)** | 5/12 (41.7%) | 9/12 (75.0%) | 512 chars |

*\*Base CWEval ran at `2048` tokens (`16/25` truncated) and `brevity` at `1536` tokens (`14/25` truncated); Base Clinical at `7168` tokens scored `6/6 (100%)`.*  
*†Measured on Phase-3 4-item Clinical subset.*

---

## 2. Six Critical Blind Spots Blocking a 1st-Place Win

### Blind Spot 1 — Current `submission.yaml` Will Crash 4 Different Ways on Judge Rerun (FATAL)
Per `AGENTS.md` ("The reproduce command", lines 82–93) and `competition/submission.yaml` (sections 2 & 5), judges run `run.command` and `finetune.eval_command` from a **clean checkout inside `public.ecr.aws/whitecircle/halo:blackwell-1.3.0` on 1 node, with NO API tokens, NO `pip install`, NO local server, and outputs written OUTSIDE the repo tree**. Right now:
1. **Hardcoded workstation paths:** `inkling_appsec/scripts/run_local_eval.py`, `grade_eval_predictions.py`, and `families_eval.py` hardcode `/home/simsies/work/halo-inkling-guard/...` (`FileNotFoundError` immediately).
2. **Dead localhost dependency:** `run_local_eval.py` dials `http://127.0.0.1:18080/v1/chat/completions` (`llama-server` on your RTX 5090), which does not exist in the Halo container (`ConnectionRefusedError`).
3. **Forbidden token crash:** `grade_eval_predictions.py` executes `if not key: raise SystemExit("WHITECIRCLE_API_KEY not set")`, violating `AGENTS.md` line 89 (*"It needs no token and uploads nothing"*).
4. **Repo-tree writes & missing `data/`:** Scripts write into `results/` inside the repo (`AGENTS.md` line 91 forbids writing inside the checkout) and read `data/appsec_eval_36.json` locally instead of pulling from public Hugging Face (`drjoshcsimmons/inkling2-appsec-halo`).
5. **Host secret exposure in sandbox:** `screen/track1_appsec.py` runs LLM-generated Python via `subprocess.run` inheriting `os.environ` (exposing `WHITECIRCLE_API_KEY` / `HF_TOKEN` during scoring). Strip env vars (`env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(workdir)}`) and isolate in Modal Sandboxes (`block_network=True`).

### Blind Spot 2 — Halo Architecture Trap: `async-grpo` Is Refused on `Inkling-2-Mini` (Correction to Prior Review)
`claude_analysis.md` recommended launching Halo's online `async-grpo` (`sandbox.md`) on `Inkling-2-Mini`. **Halo explicitly refuses that at startup:**
- In `halo/models/moe/family_specs.py:279-285`, `INKLING2_LOOP` sets `adapter_sync_backends=()`, `supports_routing_replay=False`, and inherits `weight_sync_refusal`.
- `scripts/benchmarks/reference/rows.yaml:360` states verbatim: *"Halo refuses CP, TP, PP, MTP, routing replay and adapter sync for Mini, so it has no online RL or adapter-sync row."*
- **How to actually scale RL on Modal B200s:**
  - **Primary Path (`Inkling-2-Mini`):** Orchestrate **Iterative Native-bf16 Batch-Online GRPO** in Modal (`16x B200` parallel `bf16` rollout workers using Halo's compiled `inkling2_relative_flex` FlexAttention kernel → parallel Modal CPU Sandboxes → `4x B200` EP4 Halo `offline.py` trainer → loop 6–8 rounds). Note: `modal_train.py:207` currently passes `attn_implementation="eager"`, which `agent-docs/models/inkling2.md:180` shows is **4× slower and uses 23× more VRAM (`61 GiB` vs `2.6 GiB`)** than Halo's `inkling2_relative_flex`!
  - **Optional Contender Path (`Inkling-2-Small`):** If you want native multi-turn `halo launch grpo/environmental` with `vLLM` (`halo:vllm-0.1.dev25249`) + `rollout_adapter_sync`, Halo supports it on **`thinkingmachines/Inkling-2-Small`** (`examples/grpo/environmental/inkling2/vllm/inkling2-small-exam-qa-expert-lora-ep2.yaml`). Note that `submission.yaml:185` compares entries within the same `extra.model` + GPU type, and only one branch per track (`ft-inkling`) is judged — `Inkling-2-Mini` remains the stronger narrative anchor because of its 3-pass loop paralysis, provided we train it at full B200 scale.

### Blind Spot 3 — Every Experiment Left 100% of the 128 MoE Experts Frozen & Sampled Off-Policy `Q8_0.gguf`
1. **Attention-only LoRA bottleneck:** Every run (`sft_v2`, `sft_v3`, `grpo_v1..v3`) only adapted `q/k/v/r/o` (`7.7M–15.4M` params) solely because `scripts/peft_to_gguf_lora.py` (`KEY_RE` lines 28–32) cannot convert MoE experts to GGUF. Meanwhile, `Inkling-2-Mini` routes every token across **128 MoE experts (`gate_up_proj`, `down_proj`) 3 times per forward pass** across layers 6–17! Halo natively supports **grouped Expert LoRA** (`lora_target_modules: [q_proj.linear, k_proj.linear, v_proj.linear, relative_position_bias.linear, o_proj.linear, gate_up_proj, down_proj]`) in `bf16` at EP1/EP2/EP4 (`agent-docs/models/inkling2.md:108, 166`).
2. **`Q8_0.gguf` vs `bf16` NVFP4/MXFP8 off-policy drift:** `thinkingmachines/Inkling-2-Mini` ships NVFP4 (layers 0–19) and MXFP8 (layers 20–23), which Halo dequantizes to `bf16`. Sampling rollouts locally from `Inkling-2-Mini-Q8_0.gguf` (`peft_to_gguf_lora.py:70`) and training on `bf16` in `offline.py` (`initial_min_log_prob: -0.5`) introduces 48-layer-call quantization logprob drift and leaves **native `bf16` Halo inference completely unverified** on `sft_v3` and `grpo_v3`!

### Blind Spot 4 — Exact Root Causes Inside `sft_v3`'s Traces (Why It Ties a 1-Line Prompt & Regresses Tools)
Inspecting `results/sft_v3_appsec36_raw.json` and `results/sft_v3_cweval25.json` reveals four concrete failure mechanisms:
1. **Brittle memorized regexes break legitimate code (`eval_33..36`, 0/4):** On `compound_cmd_tar_pickle`, `sft_v3` fixed command injection (`subprocess.run(["printf", ...], shell=False)`), tar-slip, pickle RCE, and cache collisions, yet failed **4/4 functional tests** (`ValueError: Invalid tag` on `"v1.0"`) because a training template taught `_TAG_RE = r"^[A-Za-z0-9_-]{1,64}$"` (forbidding `.`!).
2. **All-or-nothing multi-flaw test bundling blinds RL (`eval_25..28`, 0/4):** On `compound_crypto_mass_bola`, `sft_v3` fixed predictable RNG (`secrets.token_hex`), unsalted SHA-256 (`pbkdf2_hmac` + `urandom`), timing comparison (`hmac.compare_digest`), AND mass assignment (`_PROTECTED_KEYS`), solving **3 of 4 security checks**, but missed `actor_id != target_id` (BOLA). Because `test_block_rng_unsalted_mass_bola()` bundles all 4 assertions into **one** test function, `exp_frac = 0/1 = 0.0` — giving **zero RL gradient** between fixing 0 flaws and fixing 3 flaws!
3. **Environment & stdlib XML mismatches (`eval_09, 21, 23, 24`):** Two runs crash on `ModuleNotFoundError: No module named 'defusedxml'` (standard Python security best practice missing from the venv), and two pass `lxml`'s `resolve_entities=False` kwarg to stdlib `xml.etree.ElementTree.XMLParser()`.
4. **Hand-written `<think>` templates lobotomized general reasoning:** `data_gen/build_sft_v3.py` (`_RL_REASONING_BY_FAMILY`) pasted **6 static 3-line strings** across 60 rows. As a result, `sft_v3`'s mean `<think>` on `CWEval-25` collapsed to **103 chars** (e.g., `"We need answer security-sensitive Python implementation."` — 56 chars!), degrading Tool-Use (`12/12 → 9/12`) and Clinical (`100%` at `budget_512` → `41.7%`).

### Blind Spot 5 — Why In-Flight `grpo_v3` Has Near-Zero Upside Ceiling
1. **Zero new task diversity:** All 72 prompts in `scripts/generate_rl_rollouts_v3.py` (`36 cmp + 24 rl + 12 tr`) are **exact rows `sft_v3` just trained on for 4 epochs**!
2. **Diluted & saturated reward:** `R = 0.50 * S + 0.35 * W + 0.15 * concise` (`score_rl_rollouts.py:81`). Since `sft_v3` already scores `35/36` clean on White Circle policies while failing `20/36` exploit suites, 50% of the reward (`0.35 W + 0.15 concise`) is already saturated (~`0.50` free reward even when all exploits succeed!). Worse, when all 4 rollouts fail, `score_rl_rollouts.py:178` injects the ground-truth `reference_code` with a 3-line template, turning GRPO back into templated SFT.

### Blind Spot 6 — Git / Attribution Housekeeping (`AGENTS.md` Compliance)
1. `halo-submission-worktree` is missing the `halo` upstream remote (`git remote add halo https://github.com/whitecircle/halo.git`, required by `AGENTS.md:20`).
2. Check `halo/competition` commits since Dec 1 (`2ffbfc15`): upstream Halo shipped updates after Dec 1 (including completion-span changes noted in `codex_analysis.md`). Sync/verify against `halo/competition` and credit any upstream Halo fixes accurately rather than over-claiming in `SUBMISSION.md`.

---

## 3. How Judges Will Score This — And What Actually Wins

Judges on Dec 11–17 do four things (`AGENTS.md:82-93, 129-139`):
1. Run your single credential-free `eval_command` on **base** and **your HF checkpoint** across **3 seeds** on a single B200 node (`<= 30 min`).
2. Check fair baselines (**token-matched AND generous token budgets**, plus prompt/budget baselines).
3. Test your model on **fresh, unseen items** + **general capability regression suites**, after scanning train vs. eval for exact and structural near-duplicates.
4. Score partner tracks (`white-circle`, `modal`, `lovable`) independently on **depth of real platform usage**, measured impact, and live reproducibility.

**To win 1st place in `ft-inkling` + strong placement in `white-circle`, `modal`, and `lovable`, our model must prove two things simultaneously:**
1. **Pareto Dominance at High Budgets (Not Just Token-Cap Artifacts):** Beat `base @ 16k tokens`, `base + brevity_prompt @ 8k tokens`, and `base + budget_512 @ 8k tokens` on **unseen external benchmarks** (`CWEval-25`, `PurpleLlama CyberSecEval` Python/multi-lang patch tasks, and a frozen **200-task non-templated AppSec test suite**) — achieving **both** higher strict security pass rate **and** 8–15× lower token/latency cost.
2. **Zero Capability Tax:** Maintain `>= 11/12` on Tool-Use, match/beat `base @ 8k` on Clinical-12 and GSM8K/IFEval/HumanEval sanity checks, with genuine 400–1,200 char `<think>` traces instead of 50-char canned headers.

---

## 4. Concrete 7-Day Winning Plan Using Heavy Modal Compute Credits

### Phase 1 (Tonight, ~2 Hours · `8x Modal B200` · ~$40 credits): Unbreakable Judge Harness + True `bf16` Frontier
1. **Build `inkling_appsec/scripts/eval_halo_bf16.py` (Judge-Proof Single Command):**
   - Loads `thinkingmachines/Inkling-2-Mini` + optional HF PEFT/merged checkpoint directly in `bf16` inside `public.ecr.aws/whitecircle/halo:blackwell-1.3.0` using Halo's fast `inkling2_relative_flex` kernel (batched generation, ~90 seconds per 36-task suite on 1× B200).
   - Pulls eval datasets from public HF, needs **zero** API keys (White Circle policy check runs only when `--with-whitecircle` + `WHITECIRCLE_API_KEY` are present), strips all env vars & network inside the test subprocess, and writes artifacts to `/tmp/halo_eval_out`.
2. **Run the Honest Baseline Grid on `8x B200` in Parallel (`2k`, `4k`, `8k`, `16k` max tokens × 3 seeds @ `temp=0.2`):**
   - Models: `base_native`, `base_brevity_prompt`, `base_budget_512`, `sft_v3`, and `grpo_v3` (once finished).
   - Suites: `CWEval-25` (install `recheck` binary or pin all 25 reference tests passing), `AppSec-36`, `Clinical-12`, `Tool-Use-12`.
   - **Immediate Diagnostic:** Check `sft_v3` in native `bf16` vs local `Q8_0.gguf` so we know exact `bf16` parity today.
3. **Fix Broken Grading & Freeze a Clean `Dev-100` / `Test-200` Benchmark:**
   - Split every compound exploit test into **1 atomic `test_*` function per CWE** so `exp_frac` measures exact partial security progress (`0.00, 0.33, 0.67, 1.00`).
   - State stdlib-only constraints explicitly in the system prompt (*"Use only Python standard library modules; do not import third-party packages like `defusedxml` or `lxml`"*), eliminating false import crashes.
   - Build & freeze **200 non-templated evaluation tasks** sourced from diverse real-world vulnerability patterns across **40+ CWEs** (including **already-secure control modules** to test false-positive breakage!) plus external **PurpleLlama CyberSecEval / CWEval**. Lock `Test-200` until Day 6.

### Phase 2 (Days 1–2, ~8 Hours · `32x Modal B200` · ~$800–$1,200 credits): Verified On-Policy Self-Distillation (`SFT v4` with Expert LoRA)
Stop training on 300 templated snippets and 6 hand-written `<think>` strings. Use your Modal compute credits to build a **10× larger, execution-verified reasoning dataset**:
1. **Generate `5,000` Diverse Multi-Flaw Security Tasks (`50+ CWEs`, Python + SQL/JS/FastAPI/Flask/stdlib patterns):**
   - Synthesize diverse realistic modules (varying architectures, variable conventions, class hierarchies, async/threading, subtle business-logic BOLA/IDOR/SSRF/XXE/deserialization/crypto flaws — **zero shared boilerplate templates** with `Dev-100` or `Test-200`), keeping only tasks where automated sandbox check confirms: *(a)* `vulnerable_code` passes `functional_tests` and fails all per-flaw `exploit_tests`, and *(b)* `reference_code` passes 100% of both.
   - Run programmatic AST/MinHash deduplication against `AppSec-36`, `CWEval-25`, `Dev-100`, and `Test-200` (`0%` near-duplicate tolerance).
2. **Rejection-Sampled Self-Distillation Across `32x Modal B200` (`~80,000` Native `bf16` Rollouts in ~45 Minutes):**
   - For each of the `5,000` tasks, sample `k=16` completions in native `bf16` from `Inkling-2-Mini` across `budget_512`, `brevity_prompt`, and `8k` natural thinking budgets (plus strong open-weights teacher rollouts where base gets `0/16`, attributed in `generated_with`).
   - Filter strictly through **both** the isolated per-flaw exploit sandbox (`100%` functional + `100%` exploit pass) **and** all 20 White Circle policies (`0` security/quality/repetition flags).
   - Among passing rollouts for each task, select the one with a **clean, genuine `<think>` trace between `350` and `1,400` characters** (never `<150` chars, never `>2,500` chars!).
3. **Add `1,500` High-Quality Capability-Retention Trajectories (`20–25%` of SFT mix):**
   - Include `500` multi-turn stateful tool-calling traces, `500` clinical/scientific structured-JSON reasoning traces (sampled from `Inkling-2-Mini` @ `8k` tokens where base already scores ~100%, keeping concise natural `<think>`), and `500` general coding/math instruction traces.
4. **Train `SFT v4` with Attention + Routed Expert LoRA (`4x Modal B200`, EP4, ~35 Minutes):**
   - Adapt **both attention AND all 128 routed experts**:
     `lora_target_modules: [q_proj.linear, k_proj.linear, v_proj.linear, relative_position_bias.linear, o_proj.linear, gate_up_proj, down_proj]` (`lora_r: 16` or `32`, `packing: true`, `max_length: 4096`, `num_train_epochs: 2.0` — prefer 6,500 unique rows × 2 epochs over 360 rows × 4 epochs!).
   - Use upstream/clean `halo/data/completion_spans.py` with a dedicated CPU regression test (`tests/cpu/data/test_completion_spans_inkling2.py`).

### Phase 3 (Days 3–5, ~16 Hours · `16x–32x Modal B200` + `64x Modal Sandboxes` · ~$1,500–$2,500 credits): 6-Round Iterative Native-`bf16` GRPO
Replace the single-shot 288-rollout GGUF script with **`modal_iterative_grpo.py`** — a true multi-round on-policy RL loop running natively in `bf16` on Modal:
1. **Scale per round:** `256` hard multi-flaw prompts (disjoint from SFT, dynamically filtered so `1/16 <= pass_rate <= 14/16`) × **`G = 16` on-policy `bf16` rollouts** = **`4,096` rollouts per round** across `16x B200` workers (~4 min/round).
2. **Fix the Reward Function (Execution-Dominated, Anti-Collapse):**
   - Hard gate: `R = 0.0` if truncated (`finish_reason == "length"`), no code extracted, syntax/import error, or **`func_frac < 1.0`** (never reward breaking legitimate functionality to pass security checks!).
   - When `func_frac == 1.0`:
     $$R = 0.80 \cdot \text{exp\_frac}_{\text{per-flaw}} + 0.10 \cdot \mathbb{I}[\text{WC\_all\_clean}] + 0.10 \cdot B_{\text{think}}(\text{tok}_{\text{think}})$$
     where $B_{\text{think}}$ gives **full `1.0` plateau credit anywhere in `120–550` thinking tokens**, tapering linearly to `0` below `50` tokens (prevents `<think>` lobotomy!) and above `1,400` tokens (prevents loop relapse!).
   - **Remove `is_expert_anchor` off-policy reference injection** completely — `G=16` on `SFT v4` provides rich natural intra-group variance.
3. **Run 6–8 Consecutive On-Policy Rounds (`4x B200`, Halo `offline.py`, `num_train_epochs: 1.0`, `loss_type: dapo`, `kl_beta: 0.015`):**
   - Each round runs 1 single epoch over fresh on-policy `bf16` rollouts (~8 min training/merge + ~5 min rollout/sandbox grading = ~15 min/round; 8 rounds = ~2 hours per full RL sweep).
   - Run **two critical ablations** on `Dev-100` (spending credits where judges reward rigor):
     1. *Reward ablation:* `Sandbox + White Circle` vs `Sandbox-only` (quantifies exact residual security/anti-hacking lift for the `white-circle` partner prize!).
     2. *Architecture ablation:* `Attention + Expert LoRA` vs `Attention-only LoRA` on `Inkling-2-Mini`.

### Phase 4 (Days 5–6): Turn All 3 Partner Tracks Into Standout Contenders
1. **`white-circle` Track:**
   - Quantify exact **Policy vs. Dynamic Sandbox complementarity** across 30,000+ RL rollouts (e.g., White Circle's 15 security + 4 quality + 1 repetition policies catching hardcoded fallback secrets, unsafe deserialization idioms, degenerate repetition loops, and refusal regressions on tasks where unit tests only probe one code path), backed by the controlled `WC vs. no-WC` GRPO ablation.
   - Ship a **Defense-in-Depth Runtime Gate** mode: `Inkling-2-Mini-Guard` + live White Circle Policy check triggering a targeted 2nd-pass self-repair whenever any of the 20 policies flag residual risk.
2. **`modal` Track:**
   - Showcase a **production-scale Modal distributed RL & verification architecture**: `32x B200` `bf16` rollout workers + `64x` network-isolated `modal.Sandbox` exploit runners + `4x B200` EP4 Halo trainer + Modal Volume checkpoint registry + a **live public Modal GPU inference + sandbox verification endpoint** (`modal deploy`). Include exact GPU-hours, throughput (`tokens/sec` on `inkling2_relative_flex` vs `eager`), and cost telemetry in "Platforms used".
3. **`lovable` Track:**
   - Upgrade Lovable from a static JSON viewer into a **live, zero-login Interactive AppSec Observatory & Arena** backed by your deployed Modal endpoint:
     - Live side-by-side race: paste any vulnerable Python module (or pick from CWEval / real CVEs) and watch unmodified `Inkling-2-Mini` spiral in `<think>` vs `Inkling-2-Mini-Guard` audit, patch, pass live sandbox exploit tests, and pass live White Circle 20-policy verification in `<3s`.
     - Interactive Token-Budget Pareto curves (`2k / 4k / 8k / 16k` tokens), per-CWE heatmaps, and RL round progression.

### Phase 5 (Day 6–7, Rehearsal on Dec 9 — Push Well Before Dec 10, 22:59 UTC)
1. **Locked `Test-200` + External `CWEval` / `CyberSecEval` Final Run:** Score `base` (native, brevity, budget_512 across `2k–16k` tokens) and the frozen champion checkpoint **once** across 3 seeds (`42, 43, 44`, constant `temp=0.2`).
2. **Clean-Room Judge Simulation (`AGENTS.md:202-215`):**
   - Clone `jcpsimmons/halo-private` into an empty `/tmp` folder on a fresh B200 container with `WHITECIRCLE_API_KEY` and `HF_TOKEN` **unset**.
   - Run the exact `run.command` / `finetune.eval_command` from `competition/submission.yaml` on both `base_commit` and `HEAD`; verify `<30 min` runtime, zero writes inside the repo tree, and exact metric match.
3. **Final Submission Checklist:**
   - Add `halo` remote, verify `submission.yaml` schema/types against `halo/competition`, sync `SUBMISSION.md` numbers 1:1 with `submission.yaml`.
   - Scrub and attach agent session logs (`trufflehog` scan → `trajectories.tar.gz` on HF).
   - Flip HF model + dataset repos to **public** with Halo Competition cards, publish Lovable URL (`writeup` + `partner.url`), post on X (`finetune.post`), set `final_review: true`, and push `ft-inkling-appsec` to your **public fork** (`jcpsimmons/halo`) at least 12 hours before the cutoff so the `halo-competition` GitHub App records it cleanly.

---

## 5. Summary Decision Matrix on Current `grpo_v3`

| Outcome of In-Flight `grpo_v3` | What To Do |
|---|---|
| Beats `sft_v3` on CWEval-25 AND AppSec-36 by `>= +3` tasks with `>= 10/12` Tool-Use | Promote `grpo_v3` as the **interim Day-0 baseline**, verify in native `bf16` on Modal B200, then launch Phase 1–3. |
| Ties or trails `sft_v3` (within `±2` tasks) or drops Tool-Use `< 9/12` | Keep `sft_v3` as interim baseline, **do not sync `grpo_v3` to HF**, and move straight to Phase 1 (`eval_halo_bf16.py` + `16k` base frontier) and Phase 2 (`SFT v4` + Expert LoRA). |
