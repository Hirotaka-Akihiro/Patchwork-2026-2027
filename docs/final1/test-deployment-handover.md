# Patchwork Final-1 Test, Deployment, Rollback & Handover Plan

| Field | Value |
|---|---|
| **Document ID** | PW-TDHP |
| **Version** | 2.0 (FYP-1 Exit Gate 3 Deliverable per *FYP Handbook 2026* Table C.5.1, p. 57) |
| **Date** | 2026-11-19 |
| **Supersedes** | [`docs/mid1/deployment.md`](../mid1/deployment.md) |

## 1. Test & Verification Strategy

Patchwork validates behavior across three independent strata rather than trusting happy-path demos:
1. **Unit, Contract & Boundary Suites (`386` tests)**: Cover decoding/syntax/stat/read `OSError` containment (`tests/m1`), NetworkX PageRank parity and F6 Unicode/BOM/CRLF coordinate round-trips (`tests/m2`), and pre-write `compile_gate`, LibCST transforms, sibling-scope guards, RPC bridge parity, CLI exit-code containment, and visualizer export (`tests/m3`, `tests/`).
2. **Mutation Adequacy Verification (`test_mutation_adequacy.py` across M1, M2, M3)**: Deliberately inject boundary, off-by-one, dangling-mass, scope-shift, and syntax-gate faults to verify test suites reject non-equivalent mutants rather than acting as tautological green assertions (`AGENTS.md §6`).
3. **End-to-End Factorial Evaluation & Live Demo (`benchmarks/final1_eval.py`, `benchmarks/final1_demo.py`)**: Isolated Docker grading against 12 held-out SWE-bench Pro V2 instances (`48` sequential rollouts recorded in `benchmarks/results/final1_dual_tool_factorial.json`) plus deterministic zero-GPU walkthrough for panel defense.

### Defect Severity Classification (Exit Gate 3)

| Severity | Definition | Release / Acceptance Rule |
|---|---|---|
| **S1 — Critical** | Uncaught crash on malformed/unreadable repo input, corrupt disk write on rejected edit, silent container network leak, or benchmark solution leakage | **0 open S1 allowed.** Immediate stop-ship and blocker fix before any gate signoff. |
| **S2 — High** | Broken CLI contract (non-2 failure exit), factorial arm prompt/schema confound (`E=0` vs `E=1` mismatch), wrong metric calculation, or Pyright/Ruff/CI gate failure | **0 open S2 allowed.** Must be fixed or receive explicit documented disposition before Final-1 acceptance. |
| **S3 — Medium** | Bounded edge-case miss (e.g., partial fix inclusion on 2/10 E1 issues; unresolved multi-constraint bug `qutebrowser-35168ad` awaiting M4) with preserved containment and zero corruption | Documented in limitations / carried cleanly to FYP-2 roadmap (`M4` / `M5`). |
| **S4 — Low** | Cosmetic doc wording, non-functional formatting lint inside excluded scratch outputs | Resolved opportunistically during PR review. |

### Final-1 Release Criteria (Exit Gate 3)
- `uv lock --check`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright`, and `uv run pyright benchmarks` exit `0` with zero warnings.
- `uv run pytest -q` achieves `100%` pass rate (`386` tests, no skipped or weakened assertions).
- Offline demo (`uv run python benchmarks/final1_demo.py`) executes end-to-end without GPU or external network dependencies.
- All external dependencies follow MIT/BSD-3 runtime hygiene; GPL benchmark corpora remain non-distributed evaluation inputs only.

## 2. Clean-Machine Deployment Topology & Off-Machine Setup

No component assumes the original developer laptop; the entire stack installs deterministically from locked metadata or Docker:

### 2.1 Local / Evaluator Python Environment (Offline M1–M3 + Visualizer + Demo)
1. Install Python `3.12` (`.python-version`) and `uv`.
2. Reproduce the exact locked environment off-machine:
   ```bash
   git clone <repo-url> Patchwork-2026-2027 && cd Patchwork-2026-2027
   uv sync --frozen --all-extras
   ```
3. Run static analysis, retrieval, guarded editing, and live panel demo offline:
   ```bash
   uv run patchwork --help
   uv run patchwork m1 build benchmarks/corpora/requests --out /tmp/req.graph.json
   uv run patchwork m2 eval --graph /tmp/req.graph.json --e1 benchmarks/e1
   uv run python benchmarks/final1_demo.py --out docs/final1/demo/demo_walkthrough.json
   ```

### 2.2 Isolated Container Profile (`patchwork-sandbox:final1`)
- Definition: `src/patchwork/m3_editing/sandbox/Dockerfile` (`python:3.12-slim` + `git`, `patch`, clean `pip install --no-cache-dir . pytest`, `TMPDIR=/tmp`, `patchwork --help` image check).
- Runtime invariants enforced in `src/patchwork/m3_editing/sandbox/run.py`:
  - Read-only source mount (`-v <workspace>:/src_ro:ro`) copied inside the container to `/tmp/workspace` (preventing host filesystem mutation and avoiding Windows/WSL2 9p `O_TMPFILE` errors).
  - Network air-gapped (`--network none`), bounded compute (`--memory 4g`, `--cpus 2.0`, 45-minute timeout cap `[SDS-DECISION-F2]`), automatic `docker rm -f` cleanup on timeout.
- **Host Windows/WSL2 `TMPDIR` note**: When running `pytest` directly under WSL2 on Windows `/mnt/d` (`9p`/`drvfs`), `TMPDIR` may need a writable non-9p or explicit `.scratch/tmp` directory to avoid `pytest` temp-dir `O_TMPFILE` failures.

### 2.3 Optional Live LLM Factorial Profile (`benchmarks/final1_eval.py`)
- Requires local GPU serving OpenAI-compatible vLLM (`qwen3.8-27b`, `/v1/chat/completions`, `/tokenize`, `/metrics`) plus Docker Desktop running cached SWE-bench Pro V2 instance images.
- Sequential execution (`dual-tool-v2`, `step_limit=45`, `wall_time_limit=1800`s, `max_tokens=16384`) eliminates cross-rollout KV-cache contention and measures exact `/metrics` prefix-cache hit rates.

## 3. Rollback & Degraded Fallback Modes

| Failure condition | Automated system behavior / rollback |
|---|---|
| Invalid candidate Python edit (`SyntaxError`, indentation shift across sibling definitions) | `compile_gate` or `SiblingScopeGuard` rejects before write (`applied=False, changed=False`); original file bytes (including BOM/CRLF) remain bit-identical on disk. |
| vLLM `/tokenize` endpoint unreachable | Context packer falls back deterministically to `estimate_tokens` (`fallback` counter incremented transparently, never fabricated as `/tokenize`). |
| Docker daemon absent or image missing | `run_sandbox` returns `SandboxOutcome(status="unavailable", failure_summary=...)` instead of raising an unhandled crash or fabricating pass/fail results. |
| Turn generation hits `max_tokens` ceiling (`finish_reason=length`) | `mswea_bridge.py` injects bounded conciseness nudge cleanly without corrupting workspace diff; edits remain atomic in container working tree. |
| Inaccessible host/WSL symlink during ingestion | `m1_graph/ingest.py` logs `SkippedFile(..., "unreadable")` and continues ingesting valid files without halting build. |

## 4. Handover to FYP-2 (`M4` & `M5`)
- **M4 (`src/patchwork/m4_repair/`)**: Inherits `Graph.node_at`, `refresh_definition_span`, `execute_editor_command`, and `run_sandbox` as frozen building blocks to implement traceback frame parsing and `<= 3`-iteration bounded repair.
- **M5 (`src/patchwork/m5_harness/`)**: Scales the verified `dual-tool-v2` sequential runner (`benchmarks/`) from 4 `(R, E)` arms × 12 cached instances to 8 `(R, E, V)` arms × `N=40` stratified instances in SQLite prior to GLMM/ANOVA analysis.
