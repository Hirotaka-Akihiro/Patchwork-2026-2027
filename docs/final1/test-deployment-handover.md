# Test, Deployment, and Handover Specification (Exit Gate 3)

- **Document ID**: `PW-TDH-FINAL1`
- **Version**: `2.4` (`5 December 2026`)
- **Compliance**: FAST *FYP Handbook 2026* Exit Gate 3 (Verification, Deployment, Rollback, and FYP-2 Handover)

## 1. Automated Verification Strategy & Observed Suite Coverage

Every code change must satisfy four automated quality gates executed inside the pinned Linux environment (`.venv-linux`):

| Gate | Command | Required Outcome | Verified State |
|---|---|---|---|
| **Static Type Check** | `.venv-linux/bin/pyright` and `.venv-linux/bin/pyright benchmarks` | `0` errors, `0` warnings | Clean |
| **Lint & Format** | `.venv-linux/bin/ruff check .` and `.venv-linux/bin/ruff format --check .` | `0` diagnostics | Clean |
| **Full Automated Test Suite** | `.venv-linux/bin/python -m pytest -q` | `0` failures | **`759` collected; `758` passed, `1` skipped** (the skip requires a live model server) |
| **Deterministic Graph & Demo** | `.venv-linux/bin/python benchmarks/final1_demo.py --docker` | Exit `0`, SHA-256 parity & sandbox probe pass | Verified |
| **Canonical k=3 Statistics Re-derivation** | `.venv-linux/bin/python scripts/analyze_k3.py` | Byte-identical `final1_lit4arm_k3_stats.json` / `final1_lit4arm_k3_runs.csv` | Verified (deterministic) |

### Per-Module Automated Test Distribution (`759` Tests Total)

| Test Suite | Count | Covered Invariants |
|---|---|---|
| `tests/m1/` | `41` | Tree-sitter extraction, C3 diamond MRO, `OSError`/bad-UTF-8/symlink skips, mutation adequacy, SHA-256 golden hashes |
| `tests/m2/` | `150` | Query cleaning, BM25F field scoring, TSPR/NetworkX parity (`<= 1e-4`), RRF `k=60`, 4-level SHEI `search_entity`/`traverse_graph` (`test_graph_tools.py`), E1 gates, BOM/CRLF spans |
| `tests/m3/` | `133` | CodeStruct `readCode`/`editCode` (`test_codestruct.py`), CPython compile gate, `SiblingScopeGuard`, unit-boundary conservation, Docker sandbox, archived `str_replace_editor`/`read_unit`/`edit_unit` parity (`test_editor.py`, `test_visible.py`), mutation adequacy (14/14 mutant kills) |
| `tests/evalcorpus/` | `113` | Reproducible synthetic and real-world localization/edit fixture verification |
| `tests/reporting/` | `22` | Factorial artifact schema integrity, reference validation, summary tables, JSON serialization |
| Web front end | `19` | `tests/test_web_server.py`: graph build, ranking, rejected and applied edits, file reset, path escape, Docker-unavailable outcome, recorded-run lookup |
| Root integration suites | `281` | `test_rebench_eval.py`, `test_eval_stats.py`, `test_m3_bridge.py`, `test_final1_eval.py` (4-arm factorial, Latin-square ordering, neutral-prompt byte identity), `test_cli_errors.py`, `test_visualize.py`, `test_final1_demo.py`, `test_smoke.py` |

## 2. Deployment & Runtime Environment

### Local Development & Evaluation Host
- **OS & Environment**: Windows 11 host executing Python workloads inside **WSL2 (`Ubuntu`)** using `UV_PROJECT_ENVIRONMENT=.venv-linux uv sync --frozen --all-extras` (`Python >= 3.12`). Running Linux `.venv` binaries directly from Windows cmd/PowerShell is unsupported due to Linux symlink layout.
- **Container Engine**: **WSL2 Docker Engine** (`docker` daemon running inside Ubuntu WSL2) for the canonical evaluation, plus **Docker Desktop** on the Windows host for the web front-end deployment. Both build and execute `patchwork-sandbox:final1` (`--network none`, read-only source mount `/src_ro:ro` copied to a writable work dir); the evaluation additionally uses the official `swerebench/sweb.eval.*` instance images.
- **Local LLM Serving (`vLLM`)**: Single NVIDIA RTX 3090 (24 GB VRAM) launched via `~/qwen-serving/launchers/start_swarm.sh` serving `qwen3.8-27b` (W4A16, `MAX_LEN=150000`, `MAX_SEQS=4`, `GPU_UTIL=0.84`) at `http://127.0.0.1:18020/v1`.
  - **Shared-GPU Constraint**: Local Castor coworker workflows share the RTX 3090 GPU with FYP inference. During live benchmark sweeps, operators must keep other GPU consumers idle to avoid OOM or latency interference.
- **Tokenizer Contract**: Context packing (`M2`) and container runner budget tracking require a reachable vLLM `/tokenize` endpoint (`http://127.0.0.1:18020/tokenize`). If `/tokenize` fails or returns non-200, the live harness **aborts rather than silently degrading** unless `--allow-tokenizer-fallback` is explicitly passed for offline testing.
- **Canonical Evaluation Launch**:
  ```
  .venv-linux/bin/python -m benchmarks.eval.runner --benchmark swe-rebench --split 2026_03 \
    --arms A1_react,A2_context,A3_edit,A4_full --step-limit 50 --seed 42 \
    --max-instances 28 --verify-gold \
    --output benchmarks/results/final1_lit4arm_n28_results.json \
    --trajs-dir benchmarks/results/trajs_lit4arm_n28
  ```
  Sequential execution (no concurrent KV-cache contention); per-arm `--resume` cache is keyed by the full contract configuration (contract `lit-4arm-v1`, model, `T=1.0`, `top_p`/`top_k`, seed, step limit), so any configuration change invalidates the cache and an interrupted seed continues where it stopped.

### Live Web Front End Deployment Record (`5 December 2026`)

- **Host**: Windows 11 laptop, Intel Core i5-1235U, 16 GB RAM, Docker Desktop (Docker Engine 29.2.0).
- **Deployment commands**:
  ```
  docker build -t patchwork-sandbox:final1 -f src/patchwork/m3_editing/sandbox/Dockerfile .
  docker compose -f web/docker-compose.yml up --build
  ```
  The first builds the image in which the M3 sandbox runs tests (`patchwork-sandbox:final1`, 476 MB); the second builds and starts the front-end container `web-demo` (676 MB) bound strictly to `127.0.0.1:8765`. `docker compose -f web/docker-compose.yml down` stops it.
- **No-Docker fallback**: `uv run python -m web.server` serves the same front end at `http://127.0.0.1:8765`; the live build/rank/edit steps work and the sandbox step reports that Docker is not running. No language model is required for any front-end path.
- **Verified live steps**: M1 built the demo shop graph (32 nodes, 40 links); M2 ranked `Cart.total` first and `apply_discount` third; the sandbox reported 3 of 4 tests failing; a malformed edit was rejected with the file unchanged; the valid fix was applied; the sandbox confirmed 4 of 4 tests passing.

## 3. Defect Severity Classification & Release Criteria

| Severity | Definition | Release Gate Policy |
|---|---|---|
| **Sev-1 (Blocker)** | Disk corruption without revert, sandbox network leak, cross-arm prompt/budget confound (byte-identity break in `UNIFIED_SYSTEM_TEMPLATE`), or non-deterministic hash/statistics mismatch | Blocks merge & benchmark launch immediately (`0` permitted) |
| **Sev-2 (Critical)** | Failing M1/M2 acceptance gate, silent `/tokenize` failure in live runs, unhandled crash bypassing the CLI exit-code-2 contract, grader I/O decode failure | Must resolve before milestone freeze (`0` permitted) |
| **Sev-3 (Major)** | Missing telemetry field, non-blocking grader edge-case handling, documentation drift between specs and artifacts | Tracked in GitHub Issues; resolved before report sign-off |
| **Sev-4 (Minor)** | Cosmetic formatting, redundant test fixtures, non-functional log verbosity | Cleared via `ruff format` and PR cleanup |

## 4. Rollback & FYP-2 Handover Protocol

- **Rollback Procedure**: Benchmark runs are isolated on feature branches (`feat/*`) and never mutate `main` or frozen `docs/mid1/`. If a bridge or serving change causes `errors > 0` or container instability, revert the active feature commit (`git revert`) and resume evaluation from persisted per-instance trajectory files (`*.traj.json`) via the per-arm cache.
- **FYP-2 Handover Checklist**:
  1. **M4 Graph-Linked Execution-Trace Compression (`V=1`)** — implement `m4_repair/`: traceback frame parsing (grounded in TraceRepair ASE 2026, PracRepair, DynaFix) → `Graph.node_at` frame-to-CPG mapping → $\le 3$ bounded failure-guided repair retries with token-budget accounting. The `lit-4arm-v1` harness is `V`-ready (`V=0` locked and stripped from cache validation), so the FYP-2 2³ factorial adds `V=1` without invalidating the FYP-1 2×2 archive.
  2. **M3 Selector-Grammar / Error-Hint Fix** — document the selector grammar in the `editCode` schema, support the multi-line snippet path (127 `selector_not_found` rejections of 385 calls; all 60 multi-line snippet calls failed in k=3), return actionable rejection hints, and add a dose-gated editing arm (bash read-only) to measure the editing mechanism at forced dose.
  3. **M2 Graph-Tool Adoption** — `traverse_graph` was adopted only 1/336 under neutral prompting; FYP-2 addresses adoption (schema-level guidance, interactive discovery loops) while keeping the neutral-prompt null honestly reported.
  4. **Scaled Multi-Factor Evaluation** — larger instance set with power analysis and the `N=320` 2³ factorial (`C × E × V`) with GLMM; separate `Submitted`-resolved vs `LimitsExceeded`-resolved reporting (41.4% of the 336-rollout run hit the 50-step cap, and capped runs can still resolve — e.g. `pennylane-9298` seed 44, A1).
  5. **Installable Developer Product** — package `search_entity` / `traverse_graph` / `readCode` / `editCode` as an installable CLI + MCP server for external agent harnesses, preserving the exit-code-2 containment contract.
