# Patchwork — Dependency Register

| | |
|---|---|
| **Version** | 0.3 |
| **Date** | 2026-11-18 |
| **Authors** | FYP group (23i-2523, 23i-2538, 23i-2536) |
| **Status** | ACTIVE — synchronized with M3 `str_replace_editor` backend & sequential dual-tool eval harness |

> Source-of-truth basis: `uv.lock` (versions, as of 2026-11-18),
> `pyproject.toml` (declared deps), `docs/mid1/form13-disclosure.md` (v0.5.0,
> categories per Handbook C.14), `benchmarks/README.md` (corpora).
> **Rule (NFR-6):** this register, Form 13, and the AI-usage log are
> updated in the *same commit* as the work they describe.
>
> **Category key** (mirrors Form 13 / Handbook C.14):
> **Support** = license-compliance-only use; **Core-assist** = permitted
> with justification, validation, fallback, and identifiable student
> contribution; **Core-replacement** = not acceptable (none used).

## 1. Runtime dependencies (shipped in the `patchwork` wheel)

| Package | Version (uv.lock) | License | Category | Used in |
|---|---|---|---|---|
| tree-sitter | 0.26.0 | MIT | Support | M1: incremental, error-tolerant parsing of Python sources (read side) |
| tree-sitter-python | 0.25.0 | MIT | Support | M1: Python grammar for the tree-sitter parser |
| pyvis | 0.3.2 | BSD-3-Clause | Support | CLI visualization (`patchwork visualize`): offline vis-network HTML export |
| libcst | 1.9.0 | MIT (a few files dual PSF/Apache-2.0) | Support | M3: node-level source edits (`m3_editing/transform.py`) and F6 span contract verification |

> Note (2026-09-29, M2 RRF refactor; updated 2026-11-16 for M3): **networkx and scipy remain dev-only dependencies** —
> M2's 4-channel Reciprocal Rank Fusion uses an in-repo power iteration for structural
> Personalized PageRank (`m2_retrieval/rank.py`) to keep the production wheel free of heavy scientific deps.
> `libcst>=1.1.0` (`1.9.0` locked) moved from `[dev]` to `[project.dependencies]` in `pyproject.toml` with M3.
> `networkx` and `scipy` remain in `[dev]` solely to run automated numerical parity tests (`tests/m2/test_networkx_parity.py`).

## 2. Dev dependencies (`[dev]` extra / dependency-group; never shipped)

| Package | Version (uv.lock) | License | Category | Used in |
|---|---|---|---|---|
| pytest | 9.1.1 | MIT | Support | test suite (offline, `uv run pytest`, and inside `patchwork-sandbox:final1` test runs) |
| ruff | 0.16.9 | MIT | Support | lint + format gate in CI |
| pyright | 1.1.414 | MIT | Support | type-check gate (NFR-6) |
| networkx | 3.7 | BSD-3-Clause | Support | dev-only reference validation for in-repo PPR (`test_networkx_parity.py`) |
| scipy | 1.18.1 | BSD-3-Clause | Support | dev-only numerical backend required by `networkx.pagerank` |
| pyarrow | 26.0.0 | Apache-2.0 | Support | dev-only parquet corpus reader for `src/patchwork/evalcorpus/` and `benchmarks/eval/` |
| unidiff | 1.0.1 | MIT | Support | dev-only unified-diff parser for `src/patchwork/evalcorpus/` |
| mini-swe-agent | 2.4.6 | MIT | Support | dev-only SWE-bench agent runtime wrapping Docker container shell + dual-tool adapter (`benchmarks/mswea_bridge.py`) |

### Transitive (pulled by the above; not directly declared)

| Package | Version (uv.lock) | License | Pulled by |
|---|---|---|---|
| colorama | 0.4.6 | PSF | pytest (win32 marker) |
| iniconfig | 2.3.0 | MIT | pytest |
| packaging | 26.3 | Apache-2.0 | pytest |
| pluggy | 1.6.0 | MIT | pytest |
| pygments | 2.21.0 | BSD-3 | pytest |
| nodeenv | 1.11.0 | BSD-3 | pyright |
| typing-extensions | 4.16.0 | PSF | pyright |

## 3. External (not a package dependency)

| Item | Version / source | License | Category | Used in |
|---|---|---|---|---|
| Docker Engine + `python:3.12-slim` | `patchwork-sandbox:final1` (`src/patchwork/m3_editing/sandbox/Dockerfile`, OS packages `git`, `patch`) | Apache-2.0 / PSF / GPLv2 (container OS userland tools only, never bundled in Python wheel) | Support | M3/M5: isolated `--network none`, read-only source mount test execution |
| SWE-bench Pro harness | `scaleapi/SWE-bench_Pro-os` (MIT) | MIT | Support | M5: evaluation harness + Docker grading |
| SWE-bench Pro dataset (public split) | HuggingFace `ScaleAI/SWE-bench_Pro` v2.0.0 (fetched 2026-09-26) | *not a standard OSI license for the full set* — public split sourced from GPL repos; held-out/commercial splits not publicly redistributable (see HF card) | Support | M5: stratified N=40 instance sample |
| Qwen3.8-27B (local vLLM) | local weights, 245K usable context | *(model license — record at M2/M5 when weights are pinned)* | Core-assist | M2–M5: agent-policy inference (the system's *subject*, not a dev tool) |

## 4. Benchmark corpora (separate from package dependencies)

Corpora are **not** package dependencies and are never part of the
`patchwork` wheel. They are evaluation inputs only.

| Corpus | Version / pin | License | Distribution |
|---|---|---|---|
| corpus-a: `psf/requests` | 2.34.2 (vendored snapshot, `benchmarks/corpora/requests/`) | Apache-2.0 | **Vendored** in-repo with its original license file (permissive; safe to redistribute). Contamination threat declared (widely-seen codebase) — results framed as component diagnostics only. |
| corpus-b: `qutebrowser/qutebrowser` | pinned sha `03fa9383833c6262b08a5f7c4930143e39327173` (first qutebrowser base commit of the SWE-bench Pro public split) | **GPL-3.0** | **Corpus-only, never distributed**: fetched to a *temporary* clone via `benchmarks/fetch_corpora.sh` (depth-1, provenance file recorded, removed on exit). No GPL code is committed to or shipped with the MIT-licensed package. |

## 5. License-compliance summary

- **Runtime set**: MIT / BSD-3 only — no GPL, no NC, no copyleft in the
  distributed package (Form 13 fallback note).
- **GPL contact is corpus-only** (qutebrowser) and **never distributed**;
  the SWE-bench Pro public split is likewise GPL-sourced and used as
  evaluation input only.
- **No Core-replacement tools** are used (Form 13: none).
