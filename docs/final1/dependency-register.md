# Patchwork — Final-1 Dependency Register

| Field | Value |
|---|---|
| **Document ID** | PW-DEP-02 |
| **Version** | 2.0 (Final-1 Baseline; synchronized with `pyproject.toml` and `uv.lock` on `1a90959`) |
| **Date** | 2026-11-19 |
| **Authors** | M. Abdullah Ali (`23i-2523`), M. Abdullah Aamir (`23i-2538`), M. Ibrahim Kiani (`23i-2536`) |
| **Status** | ACTIVE (FYP-1 Exit Gate 3) |

> **Rule (NFR-6)**: Runtime dependencies must remain free of copyleft (`GPL`/`AGPL`) or non-commercial licenses. Any GPL contact stays isolated inside non-distributed evaluation corpora.

## 1. Runtime Dependencies (Packaged inside `patchwork` wheel)

| Package | Locked Version (`uv.lock`) | License | Form 13 Category | Role in Patchwork |
|---|---|---|---|---|
| `tree-sitter` | `0.26.0` | MIT | Support | M1 incremental Python AST/CST parsing |
| `tree-sitter-python` | `0.25.0` | MIT | Support | M1 Python grammar bindings |
| `pyvis` | `0.3.2` | BSD-3-Clause | Support | Offline interactive vis-network graph HTML export (`patchwork visualize`) |
| `libcst` | `1.9.0` | MIT (select files dual PSF/Apache-2.0) | Support | M3 node-level source surgery (`transform.py`), sibling-scope guard (`editor.py`), and F6 span checks |

## 2. Development & Evaluation Dependencies (`[dev]` extra / dependency-group only)

| Package | Locked Version (`uv.lock`) | License | Form 13 Category | Role |
|---|---|---|---|---|
| `pytest` | `9.1.1` | MIT | Support | Unit, integration, contract, and mutation test suite (`386` tests + sandbox runs) |
| `ruff` | `0.16.9` | MIT | Support | Static lint and formatting verification in CI |
| `pyright` | `1.1.414` | MIT | Support | Strict static type checker across `src/`, `tests/`, `benchmarks/` |
| `networkx` | `3.7` | BSD-3-Clause | Support | Reference `pagerank` parity oracle (`tests/m2/test_networkx_parity.py`) |
| `scipy` | `1.18.1` | BSD-3-Clause | Support | Linear-algebra backend for `networkx.pagerank` parity verification |
| `pyarrow` | `26.0.0` | Apache-2.0 | Support | Parquet corpus inspection (`evalcorpus/` and `benchmarks/eval/`) |
| `unidiff` | `1.0.1` | MIT | Support | Unified-diff patch parsing for evaluation fixtures |
| `mini-swe-agent` | `2.4.6` | MIT | Support | Container execution & OpenAI-compatible `bash` + `str_replace_editor` dual-tool runner (`benchmarks/mswea_bridge.py`) |

## 3. Infrastructure, Container Images & Benchmark Corpora (Not Shipped in Wheel)

| Artifact | Source / Version | License | Form 13 Category | Isolation & Distribution Boundary |
|---|---|---|---|---|
| `patchwork-sandbox:final1` | `src/patchwork/m3_editing/sandbox/Dockerfile` (`python:3.12-slim` + `git`, `patch`, `pytest`, `patchwork` wheel) | PSF / Apache-2.0 / GPLv2 (OS userland inside local Docker image only) | Support | Containerized `--network none`, read-only `/src_ro:ro` execution profile |
| SWE-bench Pro harness + V2 images | `ScaleAI/SWE-bench_Pro` (`v1.0`/`v2.0` Docker images) | MIT harness; upstream repo licenses (`GPL-3.0` `qutebrowser`, `AGPL-3.0` `openlibrary`) | Support | Evaluation-only Docker containers; zero GPL/AGPL code copied into `src/` or Python wheel |
| Corpus-A (`benchmarks/corpora/requests`) | `psf/requests` `2.34.2` (vendored 37 `.py` files) | Apache-2.0 | Support | Component diagnostic & acceptance sanity corpus; contamination declared in `benchmarks/README.md` |
| `Qwen3.8-27B` (local vLLM) | Open-weights local serving on RTX 3090 | Evaluated under local weights license | Core-assist (System Subject) | Subject LLM agent under evaluation; offline M1/M2/M3 and `final1_demo.py` operate without vLLM |
