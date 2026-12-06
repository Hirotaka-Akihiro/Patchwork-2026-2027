# Dependency & Infrastructure Register (Final-1 Baseline, Version 2.4 — 5 December 2026)

- **Environment**: Python `>= 3.12` managed via `uv` (`pyproject.toml` + `uv.lock`, synced in `.venv-linux` under WSL2 Ubuntu).

## 1. Python Runtime & Development Dependencies (Exact Installed Versions)

| Package | Installed Version | Spec in `pyproject.toml` | License | Role in Patchwork | Disclosure Status |
|---|---|---|---|---|---|
| `tree-sitter` | `0.26.0` | `>=0.23` | MIT | High-throughput CST parsing engine (`M1`) | Disclosed (Form 13) |
| `tree-sitter-python` | `0.25.0` | `>=0.23` | MIT | Python grammar bindings for `M1` | Disclosed (Form 13) |
| `libcst` | `1.9.0` | `>=1.1.0` | MIT | Trivia-preserving CST surgery, AST-boundary validation & `SiblingScopeGuard` (`M3`) | Disclosed (Form 13) |
| `pyvis` | `0.3.2` | `>=0.3.2` | BSD-3-Clause | Interactive HTML CPG visualizer (`visualize.py`) | Disclosed (Form 13) |
| `networkx` | `3.7` | `>=3.0` (dev) | BSD-3-Clause | Analytical PageRank oracle parity verification (`tests/m2/`) | Disclosed (Form 13) |
| `scipy` | `1.18.1` | `>=1.12` (dev) | BSD-3-Clause | Exact McNemar, Cochran's Q, Wilcoxon, paired $t$, and ANOVA distributions (`benchmarks/eval/stats.py`) | Disclosed (Form 13) |
| `numpy` | `2.5.3` | transitive (`scipy`/`pyarrow`) | BSD-3-Clause | Array arithmetic & bootstrap statistical resampling | Disclosed (Form 13) |
| `pyarrow` | `26.0.0` | `>=16.0` (dev) | Apache-2.0 | Reading `SWE-rebench 2026_03` Parquet benchmark splits | Disclosed (Form 13) |
| `unidiff` | `1.0.1` | `>=1.0` (dev) | MIT | Unified diff parsing & patch manipulation for evaluation grading | Disclosed (Form 13) |
| `mini-swe-agent` | `2.4.6` | `>=2.4.0` (dev) | MIT | Paired baseline agent loop & Docker environment wrapper (`benchmarks/mswea_bridge.py`) | Disclosed (Form 13) |
| `pytest` | `9.1.1` | `>=8.0` (dev) | MIT | Automated verification runner (**`759` tests collected; `758` passed, `1` skipped at Final-1**) | Disclosed (Form 13) |
| `ruff` | `0.16.9` | `>=0.5` (dev) | MIT | Lint (`E,F,I,UP,B`) & code formatting gate | Disclosed (Form 13) |
| `pyright` | `1.1.414` | `>=1.1` (dev) | MIT | Strict static type checker across `src/`, `tests/`, and `benchmarks/` | Disclosed (Form 13) |

## 2. External Containers, Datasets & Local Serving Tools

| Component | Version / Pin | License | Role | Notes |
|---|---|---|---|---|
| **vLLM (`qwen3.8-27b`)** | Local RTX 3090 (`start_swarm.sh`, `MAX_LEN=150000`) | Apache-2.0 | Local agent inference & exact `/tokenize` callbacks | No external commercial inference APIs used |
| **WSL2 Docker Engine** | `patchwork-sandbox:final1` + benchmark images | Apache-2.0 | `--network none` sandbox execution & SWE-bench grading | Isolated inside Ubuntu WSL2 daemon |
| **SWE-bench Pro V2** | Local cached evaluation subset (`N=12`) | MIT | Held-out parity benchmark (`dual-tool-v2`) | No external runtime access required |
| **SWE-rebench (`2026_03`)** | Frozen `N=28` gold-verified subset of `nebius/SWE-rebench` (`pyarrow` parquet + Docker images) | Apache-2.0 | Canonical Final-1 `lit-4arm-v1` 4-arm 2×2 factorial benchmark (336 rollouts, k=3) | See `docs/final1/lit4arm-k3-report.md` |
| **MiKTeX (`xelatex`)** | Windows x64 `xelatex.exe` | LPPL | Compiles `docs/final1/report/main.tex` to PDF | Required for FAST formatting compliance |

> **Isolation Note:** Non-permissive copyleft test corpora (`Qutebrowser` GPLv3, `OpenLibrary` AGPLv3) are benchmark evaluation inputs only and are never linked, bundled, or redistributed in `src/patchwork/`.

> **Final-1 Cleanup Note**: Dead module `r1_context.py` (legacy upfront-context injection path, superseded by interactive `search_entity`/`traverse_graph` navigation under `lit-4arm-v1`) was removed; no runtime or test references remain. Verified suite state: **`759` pytest collected — `758` passed, `1` skipped — `0` pyright errors, `0` ruff errors**.
