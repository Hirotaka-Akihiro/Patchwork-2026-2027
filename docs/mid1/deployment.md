# Patchwork — Deployment Plan

## Report and Inspection Tooling

The report revision adds no runtime service. Existing CLI/HTML inspection is
implemented; model inference and Docker repair execution remain planned.
After dependencies are installed, M1/M2 need no inference API connection.

Report-only dependencies: PlantUML MIT 1.2025.0, Graphviz 12.2.1, Java, Node.js,
Playwright/Chromium, XeLaTeX/MiKTeX (including algorithm/algorithmic v0.1 for
ruled, numbered pseudocode) and the report fonts. Bundled Python pypdf,
pypdfium2 and Pillow support text checks, page rendering and inspection contact
sheets. These tools do not change the research algorithm. No AI image generator
or external rendering service is used. Rebuild instructions are in
`report/diagrams/README.md` and `report/evidence/README.md`.

| | |
|---|---|
| **Version** | 0.3 |
| **Date** | 2026-11-18 |
| **Authors** | FYP group (23i-2523, 23i-2538, 23i-2536) |
| **Status** | ACTIVE — synchronized with M3 `editor.py` & sequential evaluation harness |

> Source-of-truth basis: `docs/mid1/srs.md` (FR-7/FR-8, NFR-4),
> `docs/mid1/sds.md` (same date), `pyproject.toml`,
> `scratch/issues/roadmap.md` (Final-1 / Final-2 gates).
> This is an as-is deployment plan: what is marked **Implemented** exists in
> the repo today; what is marked **Planned** does not yet.

## 1. Deployment targets

| Target | Gate | Form | Status |
|---|---|---|---|
| **pip-installable CLI** | now → Final-2 | `patchwork` console script (hatchling wheel) | **Implemented** (verified both via `uv sync` and `pip install --no-cache-dir . pytest` inside `patchwork-sandbox:final1`) |
| **M3 sandbox image** | now → Final-1 / M5 | `patchwork-sandbox:final1` (`src/patchwork/m3_editing/sandbox/Dockerfile`) | **Implemented** (builds `python:3.12-slim` + `git`/`patch` + `patchwork` wheel + `pytest`, `TMPDIR=/tmp`) |
| **First deployment** | **Final-1** | Docker container running M1–M3 end-to-end on a **held-out SWE-bench-Pro instance** | **Planned** (this is the Final-1 "first deployment attempted" gate) |
| **MCP server** | Final-2 | MCP tool server exposing `m1 build` / `m2 rank` to LLM coding agents | **Planned** (thin adapter over the same API; SDS §4.3) |

**Primary runtime tier (design center):** Patchwork runs **workstation-first**.
Every evaluation gate and deployment — the Final-1 Docker run, M5's
320-rollout factorial, SWE-bench-Pro grading, live LLM stages — executes on
the RTX 3090 host (local vLLM, Qwen3.8-27B) with Docker. The Mid-1 live demo
is a *derived* concern, not a design driver: M1/M2 are LLM-free and
deterministic, so they demonstrably run on any machine. No component is
shaped around demo hardware.

## 2. The pip-installable CLI (implemented)

- **Package**: `patchwork` 0.1.0, MIT, `requires-python >=3.12`,
  build backend hatchling (`pyproject.toml`).
- **Entry point**: console script `patchwork = patchwork.cli:app`.
- **Runtime deps** (pinned in `uv.lock`): `tree-sitter 0.26.0`,
  `tree-sitter-python 0.25.0`, `pyvis 0.3.2` (used by `patchwork visualize`
  to inline the standard OSS `vis-network` interactive graph library for
  offline, self-contained CPG & retrieval visualization), and `libcst 1.9.0`
  (moved from `[dev]` to runtime `[project.dependencies]` in `pyproject.toml`
  for M3 node-level editing in `src/patchwork/m3_editing/transform.py`).
  M2's deterministic PPR stays in-repo.
- **Dev-only deps** (`[project.optional-dependencies] dev`,
  Form 13 disclosure): `networkx >= 3.0` and
  `scipy >= 1.12` (dev-only PPR parity check in
  `tests/m2/test_networkx_parity.py`), `pyarrow >= 16.0` (parquet reader
  for `src/patchwork/evalcorpus/` and `benchmarks/eval/`),
  `unidiff >= 1.0` (unified-diff patch parser for evalcorpus),
  `mini-swe-agent >= 2.4.0` (eval-only dual-tool agent loop in `benchmarks/mswea_bridge.py`),
  `ruff`, `pyright`, `pytest`. None of these ship in the production wheel —
  evalcorpus and evaluation harness deps are eval-only extras, not runtime
  dependencies of the shipped M1–M3 pipeline.
- **Install & run**:

  ```bash
  git clone https://github.com/Hirotaka-Akihiro/Patchwork-2026-2027 && cd Patchwork-2026-2027
  uv sync                      # or: pip install .
  uv run patchwork --version
  uv run patchwork m1 build <source-tree> --out graph.json --report report.json
  ```

- **Offline default (NFR-4)**: `m1 build`, `m2 rank`, `m3 mutate`, and `m3 edit` run with
  no network access; the full test suite is offline-green aside from the
  initial `patchwork-sandbox:final1` image build (`src/patchwork/m3_editing/sandbox/Dockerfile`),
  after which `run_sandbox` executes containers with `--network none`.
- **Wheel build status**: non-editable `pip install --no-cache-dir . pytest`
  plus `patchwork --help` are verified inside the `patchwork-sandbox:final1`
  Docker build (`src/patchwork/m3_editing/sandbox/Dockerfile`).

## 3. First deployment — Final-1 (Docker, held-out SWE-bench-Pro instance)

**Goal (roadmap Final-1 gate):** attempt the first real deployment — a
Docker container running the integrated M1–M3 pipeline against one
**held-out** SWE-bench-Pro instance (i.e. an instance *not* used for
M1/M2 development or parity checks), and report what happened, including
failure.

### 3.1 Container design (implemented as M3 sandbox `patchwork-sandbox:final1`)

- **Base image**: `python:3.12-slim` with `git` and `patch` installed via
  `apt-get` (`src/patchwork/m3_editing/sandbox/Dockerfile`), `ENV TMPDIR=/tmp`,
  and `WORKDIR /workspace`.
- **Install**: `pip install --no-cache-dir . pytest` of the `patchwork` wheel
  plus `patchwork --help` verification in the Dockerfile.
- **Isolation profile** (`src/patchwork/m3_editing/sandbox/run.py`):
  read-only bind mount (`-v <workspace>:/src_ro:ro`) copied into container-local
  `/tmp/workspace` (preventing host writes and 9p `O_TMPFILE` errors), optional
  `git apply` / `patch -p1` patch application, `--network none`, `--memory 4g`,
  `--cpus 2.0`, and 45-minute default timeout (`2700.0` s) with `docker rm -f`
  container cleanup on timeout.
- **Sequential Final-1 flow (`benchmarks/final1_eval.py`)**: for `R=1` arms,
  builds M1+M2 neutral `<repository_context>` using vLLM `/tokenize` token counts
  (with offline `estimate_tokens` fallback); launches `DualToolEnvironment`
  (`bash` + `str_replace_editor` over host `/pw` RPC worker `EditWorker`) under
  `dual-tool-v2` (`step_limit=45`, `wall_time_limit=1800` s, `max_tokens=16384`) in
  `mode="literal"` (`E=0`) or `mode="structured"` (`E=1`) and grades patches
  via `grade_patch_v2` against official SWE-bench Pro V2 Docker images. Before
  and after sequential rollouts, captures vLLM Prometheus `/metrics` deltas;
  12-instance × 4-arm (48-rollout) results are recorded in
  `benchmarks/results/final1_dual_tool_factorial.json`.

### 3.2 Environment & configuration

| Item | Value / source |
|---|---|
| Python | 3.12 (`.python-version`) |
| Config | env vars only, `.env` gitignored (NFR-4); `.env.example` committed. No secrets in the image. |
| LLM | local Qwen3.8-27B (vLLM) for live modes; **cached/heuristic fallback keeps the deployment runnable offline** (Form 13 fallback note). The Final-1 deployment can run in heuristic mode if the GPU is unavailable — the M1/M2 stages are LLM-free and always work. |
| Timeout | 45-minute per-rollout cap (SDS-DECISION-F2). |

### 3.3 Failure & recovery

- **M1/M2 are deterministic and LLM-free**: if the LLM stage fails, the
  deployment still produces a graph + ranked context (partial success is
  a valid, logged outcome).
- **Container crash / timeout**: the run is logged as a failure row with
  the failure tag (timeout / OOM / crash) — never silently dropped
  (same skip-and-report policy as M1, SDS §5).
- **Recovery**: a failed deployment is re-runnable from the same inputs
  (deterministic graph hash, SDS §3.3); no state is lost because the
  graph JSON is a standalone artifact.
- **Honesty rule** (from `bench_docker.py`): if Docker is absent or the
  daemon is down, the result is `status="unavailable"` with a reason —
  numbers are never fabricated.

### 3.4 Handover

- **To M5 (Mid-2)**: the Final-1 container *is* the M5 sandbox template;
  the M5 harness scales it to 8 arms × N=40 with the same image,
  isolation profile, and 45-min cap.
- **To Final-2**: the MCP server is added as a second entry point in the
  same image; the CLI remains the reference implementation.

## 4. Honest TODOs

1. **M4 repair loop & M5 harness remain planned** — M3 editing, compile gate,
   and `patchwork-sandbox:final1` container runner are implemented; the M4
   3-attempt repair loop and M5 320-rollout factorial driver are next.
2. **Full N=40 M5 factorial sweep pending** — the 12-instance × 4-arm
   (48-rollout) sequential dual-tool baseline is recorded in
   `benchmarks/results/final1_dual_tool_factorial.json`; scaling to the full
   40-instance × 8-arm study with M4 repair remains planned.
3. **MCP server not started** — Final-2; design is a thin adapter (SDS
   §4.3), no new logic.
4. **Held-out instance selection** — must be chosen from SWE-bench Pro
   instances *not* used in M1/M2 parity work; selection criteria to be
   recorded in the Final-1 run log.
5. **GPU availability** — live-LLM deployment needs the RTX 3090 host;
   the offline/heuristic fallback path is the recovery if it is absent.

## 5. Local test-run constraint — WSL2 9p `TMPDIR`

The FYP development workstation runs **WSL2** with this repository checked out
on the Windows `D:\` drive, exposed to Linux as the **9p / drvfs** mount
`/mnt/d`. The session environment sets `TMPDIR` to a subdirectory of that mount
(`.scratch/tmp`); the repository itself does not set it.

**Why this breaks pytest's default capture.** Python's
`tempfile.TemporaryFile()` (delete-on-close) uses the kernel **`O_TMPFILE`**
path to create an unlinked anonymous file. The 9p/drvfs transport does not
implement it — `open(dir, O_TMPFILE|O_RDWR)` returns `EOPNOTSUPP` (and
`fstat` on the resulting fd fails) — so CPython falls back to a
create-then-`unlink`-but-keep-fd file whose fd then raises
`FileNotFoundError` (`ENOTENT`) on `truncate()`. Verified 2026-11-08:
`TemporaryFile().truncate()` → `FileNotFoundError` on `/mnt/d/...` (9p) but
succeeds on native `/tmp`.

pytest's **default global (whole-session) capture is FD-based**
(`_pytest.capture.FDCapture` → `MultiCapture(FDCapture(0/1/2))`), and its
`snap()` calls `tmpfile.truncate()` (line 594). Under a 9p `TMPDIR` that raises
at session shutdown with `FileNotFoundError` **before collection completes**
(reported as `collected 0 items` / an internal error), which looks like
flakiness but is deterministic on the mounted FS.

**This is an environment limitation, not a defect in the suite.** With
`TMPDIR` pointed at a native local filesystem (`/tmp`, ext4 on `/dev/sdd`),
the full suite is green — **257 passed** across four consecutive runs
(2026-11-08) — and all four quality gates pass (`pytest`, `ruff check`,
`ruff format --check`, `pyright`). `uv run pytest --capture=no` also avoids it
(pure `sys`-capture, no temp file) and is an acceptable emergency workaround,
but the durable remedy on the WSL2 host is to run the suite with a **local
`TMPDIR`**:

```bash
# WSL2 host: run the quality gates against a native (non-9p) temp dir
TMPDIR=/tmp uv run pytest
```

**CI is unaffected**: the GitHub Actions runner (`ubuntu-latest`, `ci.yml`)
uses a native `/tmp`, so the committed gate runs are already green on the
mounted-agnostic path. No test code is altered for this constraint — the fix
is entirely at the environment layer.
