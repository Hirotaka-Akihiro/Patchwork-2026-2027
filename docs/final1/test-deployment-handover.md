# Test, Deployment, and Handover Specification (Exit Gate 3)

- **Document ID**: `PW-TDH-FINAL1`
- **Version**: `2.1` (`29 November 2026`)
- **Compliance**: FAST *FYP Handbook 2026* Exit Gate 3 (Verification, Deployment, Rollback, and FYP-2 Handover)

## 1. Automated Verification Strategy & Observed Suite Coverage

Every code change must satisfy four automated quality gates executed inside the pinned Linux environment (`.venv-linux`):

| Gate | Command | Required Outcome | Verified State |
|---|---|---|---|
| **Static Type Check** | `.venv-linux/bin/pyright` and `.venv-linux/bin/pyright benchmarks` | `0` errors, `0` warnings | Clean |
| **Lint & Format** | `.venv-linux/bin/ruff check .` and `.venv-linux/bin/ruff format --check .` | `0` diagnostics | Clean |
| **Full Automated Test Suite** | `.venv-linux/bin/python -m pytest -q` | `100%` pass (`0` failures/skips) | **`496` passed** |
| **Deterministic Graph & Demo** | `.venv-linux/bin/python benchmarks/final1_demo.py --docker` | Exit `0`, SHA-256 parity & sandbox probe pass | Verified |

### Per-Module Automated Test Distribution (`496` Tests Total)

| Test Suite | Count | Covered Invariants |
|---|---|---|
| `tests/m1/` | `36` | Tree-sitter extraction, C3 diamond MRO, `OSError`/bad-UTF-8/symlink skips, SHA-256 golden hashes |
| `tests/m2/` | `98` | Query cleaning, BM25F field scoring, PPR/NetworkX parity (`<= 1e-4`), RRF `k=60`, E1 gates, BOM/CRLF spans |
| `tests/m3/` | `88` | Invisible `str_replace_editor`, CodeStruct Alg 1+2 (`view` expansion + AST boundary guard), CPython compile gate, `SiblingScopeGuard`, 14/14 mutants, Docker sandbox |
| `tests/evalcorpus/` | `113` | Reproducible synthetic and real-world localization/edit fixture verification |
| `tests/reporting/` | `22` | Factorial artifact schema integrity, summary tables, JSON serialization |
| Root integration suites | `139` | `test_rebench_eval.py` (`66`), `test_eval_stats.py` (`25`), `test_cli_errors.py` (`21`), `test_final1_eval.py` (`9`), `test_m3_bridge.py` (`7`), `test_visualize.py` (`7`), `test_final1_demo.py` (`2`), `test_smoke.py` (`2`) |

## 2. Deployment & Runtime Environment

### Local Development & Evaluation Host
- **OS & Environment**: Windows 11 host executing Python workloads inside **WSL2 (`Ubuntu`)** using `UV_PROJECT_ENVIRONMENT=.venv-linux uv sync --frozen --all-extras` (`Python >= 3.12`). Running Linux `.venv` binaries directly from Windows cmd/PowerShell is unsupported due to Linux symlink layout.
- **Container Engine**: **WSL2 Docker Engine** (`docker` daemon running inside Ubuntu WSL2; not Windows Docker Desktop). Builds and executes `patchwork-sandbox:final1` (`--network none`, read-only source mount `/src_ro:ro` copied to `/work`) plus prebuilt SWE-bench Pro and `SWE-rebench 2026_03` instance images.
- **Local LLM Serving (`vLLM`)**: Single NVIDIA RTX 3090 (24 GB VRAM) launched via `~/qwen-serving/launchers/start_swarm.sh` serving `qwen3.8-27b` (`MAX_LEN=150000`, `MAX_SEQS=4`, `SPEC=mtp`, `GPU_UTIL=0.84`) at `http://127.0.0.1:18020/v1`.
  - **Shared-GPU Constraint**: Local Castor coworker workflows share the RTX 3090 GPU with FYP inference. During live benchmark sweeps (`benchmarks/final1_eval.py`), operators must keep Castor idle (`0` active GPU requests) to avoid OOM or latency interference.
- **Tokenizer Enforcement (`dual-tool-v3`)**: Context packing (`M2`) and container runner budget tracking require a reachable vLLM `/tokenize` endpoint (`http://127.0.0.1:18020/tokenize`). If `/tokenize` fails or returns non-200, `dual-tool-v3` **aborts rather than silently degrading** unless `--allow-tokenizer-fallback` is explicitly passed for offline testing.

## 3. Defect Severity Classification & Release Criteria

| Severity | Definition | Release Gate Policy |
|---|---|---|
| **Sev-1 (Blocker)** | Disk corruption without revert, sandbox network leak, cross-arm prompt/budget confound, or non-deterministic hash mismatch | Blocks merge & benchmark launch immediately (`0` permitted) |
| **Sev-2 (Critical)** | Failing M1/M2 acceptance gate, silent `/tokenize` failure in `dual-tool-v3`, unhandled crash bypassing CLI exit-code-2 contract | Must resolve before milestone freeze (`0` permitted) |
| **Sev-3 (Major)** | Missing telemetry field, non-blocking grader edge-case handling, documentation drift | Tracked in GitHub Issues; resolved before report sign-off |
| **Sev-4 (Minor)** | Cosmetic formatting, redundant test fixtures, non-functional log verbosity | Cleared via `ruff format` and PR cleanup |

## 4. Rollback & FYP-2 Handover Protocol

- **Rollback Procedure**: Benchmark runs are isolated on feature branches (`feat/*`) and never mutate `main` or frozen `docs/mid1/`. If a bridge or serving change causes `errors > 0` or container instability, revert the active feature commit (`git revert`) and restore `--resume` evaluation from persisted per-instance trajectory files (`*.traj.json`).
- **FYP-2 Handover Checklist (`V=1` + `2^3` Scaling)**:
  1. Preserve `V=0` parity baseline (`dual-tool-v3`) cleanly as the control surface.
  2. Mitigate the `86.4%` (`1,043` `bash` reads vs `164` `view` calls) tool-bypass confound by tightening symmetric prompt preference toward `str_replace_editor view` across all arms (`R` and `E` remain identical).
  3. Implement `M4` (`m4_repair/`) traceback parsing + `Graph.node_at` frame mapping + `<= 3` bounded retries (`V=1`).
  4. Require minimum `k >= 3` seeds on all comparative factorial runs under `SWE-rebench 2026_03` (`N=40`, 320 rollouts with $k \ge 1$ per cell or multi-seed budget allocation).
