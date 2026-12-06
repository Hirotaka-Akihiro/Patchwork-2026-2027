# FYP-1 Serving & Hardware Environment Freeze

> **Present-state technical reference manifest** captured by direct observation on the evaluation host, 6 December 2026. Every value below was read from the running machine (commands noted inline); nothing is inferred. No secrets (API keys, tokens, passwords) are recorded — the serving repo's key material (`api_key.txt`) is disabled/absent and its values are intentionally not read or reproduced.

Scope: the FYP-1 vLLM serving environment referenced by [`test-deployment-handover.md`](test-deployment-handover.md) §2 (`~/qwen-serving/`, `start_swarm.sh`, port `18020`) and the client/experiment pins in this repo (`uv.lock`, `benchmarks/eval/`).

---

## 1. Hardware & Driver (Windows Host)

| Component | Observed Value | Source |
|---|---|---|
| OS | Microsoft Windows 11 Pro, build `10.0.26200`, 64-bit | `Get-CimInstance Win32_OperatingSystem` |
| CPU | AMD Ryzen 7 7700 8-Core Processor (8 cores / 16 logical) | `Get-CimInstance Win32_Processor` |
| RAM | 32,614,388 KB visible (~31.1 GiB) | `Win32_OperatingSystem.TotalVisibleMemorySize` |
| GPU | NVIDIA GeForce RTX 3090, 24,576 MiB VRAM, WDDM driver model | `nvidia-smi` (Windows) |
| NVIDIA driver | `616.92` (KMD `616.92`), CUDA UMD `13.4` | `nvidia-smi` (Windows) |
| Docker CLI (Windows) | Docker `29.5.3`, build `d1c06ef`, context `desktop-linux` | `docker --version` |
| Docker daemon | **NOT RUNNING** at capture time — `docker info` fails: `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine` (Docker Desktop stopped) | `docker info` |

GPU memory at capture: `23,657 / 24,576 MiB` in use — the GPU was **occupied by an unrelated workload** (see §3.3: a non-vLLM server on port 18020 plus desktop apps).

---

## 2. WSL2 & CUDA / vLLM Serving Stack

### 2.1 WSL distros (`wsl -l -v`)

| Distro | State | WSL Version |
|---|---|---|
| `Ubuntu` (default) | **Running** | 2 |
| `docker-desktop` | Stopped | 2 |

### 2.2 Guest OS & kernel (inside `Ubuntu`)

| Component | Observed Value | Source |
|---|---|---|
| Kernel | `Linux PC 6.18.33.2-microsoft-standard-WSL2 #1 SMP PREEMPT_DYNAMIC Thu Jun 18 21:54:43 UTC 2026 x86_64` | `uname -a` |
| OS | Ubuntu 24.04.4 LTS ("Noble Numbat") | `/etc/os-release` |
| `nvidia-smi` (WSL) | Driver `615.71.08` (WSL userspace), KMD `616.92`, CUDA UMD `13.4`, RTX 3090, persistence mode On | `nvidia-smi` (WSL) |
| System `nvcc` | **NOT on PATH** in WSL (`nvcc: command not found`; no `/usr/local/cuda*`) | `which nvcc` |
| Toolkit nvcc (venv wheel) | `Cuda compilation tools, release 13.0, V13.0.88` (`build cuda_13.0.r13.0/compiler`) at `~/qwen-serving/venv/lib/python3.12/site-packages/nvidia/cu13/bin/nvcc` | `nvcc --version` on the venv wheel binary |
| CUDA toolkit wheel | `cuda-toolkit 13.0.3.0` (pip), `cuda-python 13.5.0`, `nvidia-cuda-runtime 13.0.96`, `nvidia-cudnn-cu13 9.24.0.43`, `nvidia-nccl-cu13 2.30.7` | `pip list` (serving venv) |

### 2.3 Serving installation & launcher

- **Repo**: `~/qwen-serving/` (Qwen serving repo; `venv/` virtualenv at `~/qwen-serving/venv`, Python `3.12.3`).
- **Launcher** (referenced by the handover doc): `~/qwen-serving/launchers/start_swarm.sh` — a symlink to `/mnt/d/usecastor/castor/scripts/wsl/start_swarm.sh`, which sources `lib.sh`, kills stale vLLM, spawns the `castor proxy`, and `exec`s `single-user/start_qwen.sh`.
- **Model resolution** (`single-user/select_model.sh`): defaults to `~/qwen-serving/models/Qwen3.8-27B-W4A16-AutoRound-fast` when present (it is).

### 2.4 Exact ML/serving stack versions (`~/qwen-serving/venv/bin/pip list`)

| Package | Version |
|---|---|
| Python (venv) | `3.12.3` |
| `vllm` | `0.33.0` |
| `torch` | `2.14.0` (`torch.version.cuda` = `13.0`, wheel `2.14.0+cu130`) |
| `transformers` | `5.20.2` |
| `tokenizers` | `0.23.3` |
| `triton` | `3.8.0` |
| `flashinfer-python` | `0.7.2.post1` (+ `flashinfer-cubin 0.7.2.post1`) |
| `pth-flash-attn` | `0.1.0` (paged int8 KV-cache flash-attention op for sm_80/86/89, vLLM plugin slot) |
| `compressed-tensors` | `0.17.0` |
| `numpy` | `2.3.5` |
| `openai` (client, serving venv) | `3.55.1` |
| `sentencepiece` | `0.2.3` |

**Explicitly absent from this venv** (verified by full `pip list` grep): `flash-attn` (stock Dao-AILab package), `auto-round`, `bitsandbytes`, `xformers`. Quantization is served via `compressed-tensors` (W4A16 pre-quantized checkpoint), not runtime AutoRound/QLoRA tooling.

---

## 3. Exact Launch Flags & Quantization Config

### 3.1 `start_swarm.sh` exported knobs (as written on disk)

```bash
export SPEC=mtp
export DRAFT_TOKENS=3
export CTX=long
export PTH_FA=1
export MAX_SEQS=${MAX_SEQS:-4}
export MAX_LEN=${MAX_LEN:-150000}
export GPU_UTIL=${GPU_UTIL:-0.84}   # ~3.8 GiB WDDM/WSL2 headroom on the 24 GiB card
export PREFIX_CACHE=1
export VISION=1
export EMBED_UVA=${EMBED_UVA:-1}
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:False
export VLLM_WSL2_ENABLE_PIN_MEMORY=1
export REQ_METRICS=1
export EXTRA_ARGS='--default-chat-template-kwargs {"reasoning_effort":"xhigh"}'
```

`single-user/start_qwen.sh` additionally exports `VLLM_USE_FLASHINFER_SAMPLER=0` and, under `PTH_FA=1`, sets `ATTN_ARGS="--attention-backend CUSTOM --kv-cache-dtype int8_per_token_head"` plus the drafter-side `,"attention_backend":"CUSTOM"` in the speculative config.

### 3.2 Effective `vllm serve` invocation (assembled from the scripts, secrets stripped)

```bash
venv/bin/vllm serve ~/qwen-serving/models/Qwen3.8-27B-W4A16-AutoRound-fast \
  --served-model-name qwen3.8-27b \
  --host <bind-host> --port 18020 \
  --gpu-memory-utilization 0.84 \
  --max-model-len 150000 \
  --max-num-seqs 4 \
  --api-server-count 1 \
  --limit-mm-per-prompt '{"image":{"count":1}}' \
  --mm-processor-kwargs '{"size":{"shortest_edge":65536,"longest_edge":2097152}}' \
  --attention-backend CUSTOM \
  --kv-cache-dtype int8_per_token_head \
  --mamba-ssm-cache-dtype float16 \
  --async-scheduling \
  --max-num-batched-tokens 2048 \
  --speculative-config '{"method":"mtp","num_speculative_tokens":3,"draft_sample_method":"probabilistic","attention_backend":"CUSTOM"}' \
  --compilation-config '{"max_cudagraph_capture_size":32,"custom_ops":["+rms_norm","+silu_and_mul"]}' \
  --reasoning-parser qwen3 \
  --enable-prompt-tokens-details \
  --enable-auto-tool-choice --tool-call-parser qwen3_coder --tool-strict-level parameter \
  --enable-prefix-caching --mamba-cache-mode align \
  --default-chat-template-kwargs '{"reasoning_effort":"xhigh"}'
```

Notes: single GPU (no `--tensor-parallel-size`; TP=1). `--host`/API key resolve via `resolve_api_key.sh` (`VLLM_API_KEY`/`api_key.txt` precedence) — **key values not recorded**. `CTX=long` + `PTH_FA=1` override the CTX=long default (`--kv-cache-dtype fp8` on FlashInfer) with the measured int8-per-token-head pth-flash-attn arm; `MAX_SEQS=4`/`MAX_LEN=150000`/`GPU_UTIL=0.84` are caller overrides of the script defaults (8 / 150000 / 0.93).

### 3.3 FYP-1 checkpoint metadata vs. what was on port 18020 at capture

**FYP-1 checkpoint** `~/qwen-serving/models/Qwen3.8-27B-W4A16-AutoRound-fast` (local directory, 7 safetensors shards + `model_extra_tensors.safetensors` + `mtp_draft_vocab_ids.pt`):

| Field | Value (`config.json` / `quantization_config`) |
|---|---|
| Architectures | `Qwen3_5ForConditionalGeneration` (`model_type: qwen3_5`, multimodal: `language_model_only: false`) |
| dtype | `bfloat16` |
| `quant_method` | `compressed-tensors` (`quantization_status: compressed`) |
| Quantization | W4A16: `pack-quantized`, 4-bit symmetric int weights, `strategy: group`, `group_size: 128`, `observer: memoryless_minmax`, static (non-dynamic), `actorder: null`; select projection layers (`linear_attn.in_proj_a/b` and others) carried as 8-bit int; `kv_cache_scheme: null` |
| `generation_config.json` | `do_sample: true`, `temperature: 1.0`, `top_p: 0.95`, `top_k: 20` (the exact sampling the harness pins — see §4) |
| HF cache snapshot revision | **None** — the checkpoint is a local on-disk directory; `~/.cache/huggingface/hub` contains only unrelated `models--smp-hub--*` entries (no Qwen snapshot, hence no revision SHA to record) |

**Port 18020 at capture time (6 Dec 2026, 21:2x local)**: `GET http://127.0.0.1:18020/v1/models` returned:

```json
{"data":[{"id":"qwen4-35b-a3b","owned_by":"strata","status":{"value":"loaded"},
          "max_model_len":262144,"context_length":262144,...}]}
```

This is **NOT the FYP-1 vLLM server**: no `vllm`/`qwen` process exists inside WSL (`ps aux` empty), and the listener is a **Windows-side binary** `D:\LLM\research\strata-exp-dec5\build-exp\strata.exe` (PID 22928, also visible in the Windows `nvidia-smi` process table) serving a different model (`qwen4-35b-a3b`, 262,144 ctx) via the Strata runtime. The FYP-1 `start_swarm.sh` vLLM server was **stopped at capture time**; the environment above is what is installed and what the launcher scripts on disk pin.

---

## 4. Experiment Client & Sampling Pins (this repo)

### 4.1 `uv.lock` pins

| Package | Locked Version |
|---|---|
| `mini-swe-agent` | `2.4.6` |
| `litellm` | `1.110.0` |
| `openai` | `3.55.1` |
| `httpx` | `0.28.1` |
| Python | `requires-python = ">=3.12"` (`pyproject.toml`; serving venv observed at 3.12.3) |

All four packages resolve from `https://pypi.org/simple`.

### 4.2 `benchmarks/eval/vllm.py` constants

- `DEFAULT_VLLM_BASE_URL = "http://127.0.0.1:18020/v1"` (env `VLLM_BASE_URL`), `DEFAULT_MODEL_NAME = "qwen3.8-27b"` (env `VLLM_MODEL_NAME`).
- Tokenizer contract: exact counts via `POST /tokenize` (`Authorization: Bearer EMPTY`); `call_vllm_chat` defaults `temperature=0.0`, `max_tokens=32768`, `reasoning_effort="medium"`; the **agent rollout path** (`build_agent_cmd`) pins `temperature=1.0`, `top_p=0.95`, `top_k=20` (plus `--seed`, `--step-limit`, `--reasoning-effort` forwarded to the bridge).

### 4.3 `benchmarks/eval/factorial.py` constants

- `LIT_4ARM_CONTRACT_VERSION = "lit-4arm-v1"`; arms `A1_react` (C0,E0/`react`), `A2_context` (C1,E0/`context`), `A3_edit` (C0,E1/`codestruct`), `A4_full` (C1,E1/`full`); Latin-square arm ordering.
- `make_arm_cache_config` (cache-invalidation fingerprint) defaults: `temperature=1.0`, `top_p=0.95`, `top_k=20`, `seed=42` — fingerprint fields are `{contract, model, step_limit, reasoning_effort, temperature, top_p, top_k, seed}`; any change invalidates `--resume` caches.

### 4.4 `benchmarks/results/final1_lit4arm_n28_results.json` header

- `generated_utc: 2026-12-01T03:48:52Z`, `bridge_contract: lit-4arm-v1`, `model: qwen3.8-27b`, `vllm_base_url: http://127.0.0.1:18020/v1`, `benchmark: swe-rebench`, `total_wall_s: 45358.44`, 28 instances × 4 arms.
- Sampling recorded via the contract fingerprint above (`T=1.0`, `top_p=0.95`, `top_k=20`, `seed` per run; canonical launch per handover §2: `--step-limit 50 --seed 42 --max-instances 28 --verify-gold`).

---

## 5. Deprecation / FYP-2 Migration Boundary

**Must remain frozen to stay comparable to FYP-1** (any drift here changes the measured system):

1. **Model & quantization**: `Qwen3.8-27B-W4A16-AutoRound-fast` served as `qwen3.8-27b` (compressed-tensors W4A16, g128, MTP head kept).
2. **Serving engine pin**: `vllm 0.33.0` + `torch 2.14.0+cu130` + `transformers 5.20.2` + `triton 3.8.0` + `pth-flash-attn 0.1.0` in the `~/qwen-serving/venv` Python 3.12.3 environment (the launcher refuses unvalidated knob combinations, so the boot is deterministic).
3. **Launch flags**: `--max-model-len 150000`, `--max-num-seqs 4`, `--gpu-memory-utilization 0.84`, `--kv-cache-dtype int8_per_token_head` (CUSTOM backend), `--enable-prefix-caching --mamba-cache-mode align`, MTP spec config `{num_speculative_tokens:3, draft_sample_method:probabilistic}`, `--tool-call-parser qwen3_coder --tool-strict-level parameter`, `--reasoning-parser qwen3`, port `18020`, `--default-chat-template-kwargs {"reasoning_effort":"xhigh"}`.
4. **Client & sampling pins**: `mini-swe-agent 2.4.6`, `litellm 1.110.0`, `openai 3.55.1`, `httpx 0.28.1`; contract `lit-4arm-v1` with `T=1.0 / top_p=0.95 / top_k=20 / seed∈{42,43,44}`, `step_limit=50`; the `/tokenize` exact-tokenizer contract (abort on failure unless `--allow-tokenizer-fallback`).

**Clean serving-stack break (requires a Form 12 change record before FYP-2 use)**:

- Migrating to the **Strata runtime / `qwen4-35b-a3b`** (currently occupying port 18020 on this host) is a full serving-stack break: different engine (not vLLM), different model family and checkpoint, different context window (262,144 vs 150,000), different KV/spec-decoding behavior, and a different tool-call/reasoning parser surface. It invalidates tokenizer counts (`/tokenize`), prefix-cache telemetry (`vllm:*` Prometheus metrics), and the `lit-4arm-v1` cache fingerprint (model field) simultaneously.
- Likewise any bump of `vllm`/`torch`/`transformers`, any change to the W4A16 quantization scheme, `MAX_LEN`, `MAX_SEQS`, `GPU_UTIL`, KV dtype/backend, speculative-decoding config, or sampling parameters constitutes a new baseline: the per-arm `--resume` caches are keyed to the full contract configuration and will not carry over.
- Per the governance rule (`form12-change-log.md`), such a change must be recorded in the Form 12 log with reason/evidence/impact/verification — never silently inside historical baseline documents. FYP-2's additive `V=1` factor is designed to compose with the frozen `lit-4arm-v1` 2×2 archive **only while the serving stack above stays frozen**.

---

*Capture method: all values read directly on 6 Dec 2026 from `nvidia-smi` (Windows & WSL), PowerShell CIM queries, `docker --version`/`docker info`, `wsl -l -v`, in-WSL `uname -a`/`/etc/os-release`/`pip list`/`ps`/`curl`, on-disk inspection of `~/qwen-serving/` launcher scripts and checkpoint metadata, and `uv.lock` / `benchmarks/` in this repo. No secrets recorded.*