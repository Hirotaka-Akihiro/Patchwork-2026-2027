# Form 13 — External Tool / API / GenAI Disclosure Sheet (Final-1 Baseline)

| Field | Value |
|---|---|
| **Project** | Patchwork — repo-level code retrieval & repair agent (FYP 2026–27) |
| **Version** | 2.0.0 (Final-1 Evaluation Disclosure per *FYP Handbook 2026* Form 13, p. 46; supersedes Mid-1 draft [`docs/mid1/form13-disclosure.md`](../mid1/form13-disclosure.md)) |
| **Date** | 2026-11-19 |
| **Status** | DRAFT FOR FINAL-1 SUBMISSION — pending member review signatures at presentation |
| **Authors** | M. Abdullah Ali (`23i-2523`), M. Abdullah Aamir (`23i-2538`), M. Ibrahim Kiani (`23i-2536`) |

> Declaration: this disclosure is a contribution-boundary document updated ahead of Final-1 evaluation (`FYP Handbook 2026` p. 46). Categories per Handbook §C.14: **Support** (license compliance only), **Core-assist** (permitted with justification, validation, fallback, and identifiable student contribution), **Core-replacement** (prohibited — none used).

## Disclosure Table

| Tool / API / model | Used in which part? | Category | Student contribution beyond tool | Validation / risk control |
|---|---|---|---|---|
| `tree-sitter` & `tree-sitter-python` (MIT) | M1: parsing Python source trees into CPG entities | Support | Graph schema (`module`/`class`/`function`/`field`), C3 MRO (`_c3_mro`), scope-aware call resolution (`resolved`/`ambiguous`/`unresolved`), `OSError`/symlink skip, F6 span contracts | 36 M1 unit/golden/mutation tests; repeat-build SHA-256 checks; OpenLibrary/Qutebrowser scale tests |
| `libcst` (MIT / PSF, `1.9.0`) | M3: node-level surgical ops (`transform.py`), sibling-scope-shift guard (`editor.py`), F6 span checks | Support | Exact F6 coordinate targeting, 6 node-level transforms, invisible `str_replace_editor` guard wiring (`literal` vs `structured`), indentation rescue, BOM/CRLF preservation | Independent CPython `ast.parse` + `compile` gate; 71 M3 unit/hardening/sandbox/mutation tests (`test_mutation_adequacy.py`) |
| Docker Engine + `python:3.12-slim` (`patchwork-sandbox:final1`) | M3: isolated `--network none` verification container (`src/patchwork/m3_editing/sandbox/`) | Support | Read-only `/src_ro:ro` mount + `/tmp/workspace` copy, resource bounds (`--memory 4g`, `--cpus 2.0`), timeout cleanup, `SandboxOutcome` classifier | Offline + live Docker integration suite (`tests/m3/test_sandbox.py`); offline `unavailable` fallback |
| SWE-bench Pro V2 + `mini-swe-agent` (`2.4.6`, `[dev]` only) | Iteration-2 sequential 2×2 evaluation (`benchmarks/`) | Support | Parity `bash` + `str_replace_editor` scaffold (`dual-tool-v2`), zero-branding neutral prompts, host RPC `/pw` transport, vLLM `/tokenize` + `/metrics` delta logging, offline panel demo | `tests/test_m3_bridge.py`, `test_final1_eval.py`, `test_final1_demo.py`; `final1_dual_tool_factorial.json` audited |
| `uv` / `ruff` / `pytest` / `pyright` / `pyvis` | Packaging, CI checks, HTML graph export (`visualize.py`) | Support | Toolchain configuration, CI workflow, exit-code-2 CLI containment | `uv lock --check`, `ruff`, `pyright` (+ `benchmarks`), `386 pytest` passing in CI |
| `Qwen3.8-27B` (local vLLM serving on RTX 3090) | Subject agent policy evaluated across `A1`/`A5`/`A3`/`A7` | Core-assist *(Experiment Subject)* | Retrieval->agent prompt boundary, `/tokenize` R1 budget clamping (`<=2,500` tokens), parity factorial isolation, failure/case-study analysis | Controlled comparison against naive `A1_react` baseline; offline fallback & zero cloud API dependency |
| Claude Code / OpenAI Codex / Antigravity (Gemini) / Castor | Architecture audit, code/doc/test drafting, citation verification | Core-assist | Team owns problem formulation, M1–M3 architecture decisions (`CHG-01`..`CHG-06`), F6 span math, factorial experimental design, and code/defense accountability (`C.14.1`) | Every committed change verified independently via mutation tests, `ruff`, `pyright`, `pytest`, and trajectory/trace audits (see [`ai-usage-log.md`](ai-usage-log.md)) |

## Fallback & Compliance Notes
- **Offline readiness**: M1, M2, M3 CLI/editor/transforms, visualizer HTML export, and `benchmarks/final1_demo.py` operate 100% offline with zero GPU, Docker daemon, or external API connectivity.
- **License boundary**: Runtime wheel (`tree-sitter`, `tree-sitter-python`, `pyvis`, `libcst`) contains strictly MIT / BSD-3-Clause packages (`GPL-3.0` / `AGPL-3.0` contact stays restricted to non-distributed benchmark corpora).

| Member | Roll No | Signature | Date |
|---|---|---|---|
| M. Abdullah Ali | `23i-2523` | `______________________` | `____________` |
| M. Abdullah Aamir | `23i-2538` | `______________________` | `____________` |
| M. Ibrahim Kiani | `23i-2536` | `______________________` | `____________` |
| Supervisor (Ms. Saira Qamar) | — | `______________________` | `____________` |
