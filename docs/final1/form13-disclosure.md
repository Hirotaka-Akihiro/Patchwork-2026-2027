# Form 13: External Tool, API, Dataset, and GenAI Disclosure

- **Project**: `F26-008` — Patchwork (`BS Data Science`, FAST NUCES Islamabad)
- **Stage**: FYP-1 Final Baseline, Version 2.4 (`5 December 2026`)

## 1. Open-Source Libraries & Verification Tooling

All production runtime components rely exclusively on permissive OSI-approved OSS packages pinned in `pyproject.toml` / `uv.lock` (exact installed versions in [`dependency-register.md`](dependency-register.md)):
- **Static Parsing & Transformation**: `tree-sitter` (MIT), `tree-sitter-python` (MIT), `libcst` (MIT; trivia-preserving CST surgery + `SiblingScopeGuard`, M3), `unidiff` (MIT; diff/patch grading).
- **Graph Verification, Statistics & Data**: `networkx` (BSD-3-Clause; PageRank oracle parity), `scipy` (BSD-3-Clause; exact McNemar / Cochran's Q / Wilcoxon / ANOVA), `numpy` (BSD-3-Clause; transitive), `pyarrow` (Apache-2.0; `SWE-rebench` parquet splits), `pyvis` (BSD-3-Clause; interactive HTML CPG visualizer).
- **Agent Harness & Quality Gates**: `mini-swe-agent` (MIT; paired baseline agent loop & Docker environment wrapper), `pytest` (MIT; **`740` automated tests**: 41 `M1`, 150 `M2`, 133 `M3`, 113 `EvalCorpus`, 22 `Reporting`, 281 root-level integration/eval/stats/rebench/CLI/vis modules), `ruff` (MIT; lint + format gate), `pyright` (MIT; strict static type checking). Final-1 verification state: **`740` pytest passed, `0` pyright errors, `0` ruff errors**.
- **No Proprietary Cloud APIs**: External paid LLM APIs remain disabled by design (**Panel Action P1**).

## 2. Benchmark Datasets & Isolated Containers

- **Requests / Qutebrowser / OpenLibrary Static Corpora**: Offline graph-extraction and E1 regression inputs (copyleft corpora remain isolated, non-distributed evaluation inputs).
- **SWE-bench Pro V2 (`12` instances, `48` rollouts, `dual-tool-v2`)**: Archived ceiling baseline verifying ACI parity (`11/12` per arm); not the discriminative Final-1 study.
- **`nebius/SWE-rebench` `2026_03` — canonical Final-1 experiment `lit-4arm-v1`**: 28 gold-verified instances × 4 arms (`A1_react` / `A2_context` / `A3_edit` / `A4_full`) × 3 seeds (42, 43, 44) = **336 rollouts**, executed in offline WSL2 Docker images (`--network none`) against official `swerebench/sweb.eval.*` containers; pooled results reported in [`lit4arm-k3-report.md`](lit4arm-k3-report.md). The earlier 6-arm, 180-rollout `dual-tool-v3` run (visible `read_unit`/`edit_unit` arms) is an archived interim design step superseded by `lit-4arm-v1`.

## 3. Generative AI Usage Declaration

| Usage Category | Tool / Model | Scope & Human Verification |
|---|---|---|
| **Subject Under Test (SUT)** | Open-weights `Qwen/Qwen3.8-27B` (W4A16) served locally via `vLLM` on a single RTX 3090 (150 K context window; 50-step / 1800 s rollout cap; `temperature=1.0`) | Evaluated as the coding-agent backbone across all four `lit-4arm-v1` arms with byte-identical neutral prompts; zero weights modified, zero external inference APIs. |
| **Coding assistance (Support)** | Google Gemini (Gemini Flash, Neon and Hydrogen models); Qwen | Used only for development work in the repository: implementation, refactoring, test writing and specification cleanup. Every change was reviewed by a team member and had to pass `ruff`, `pyright` and the full `pytest` suite before merging. |
| **Report and front-end assistance (Support)** | Claude (Anthropic) | Assisted with drafting and revising the FYP-1 Final report and with the web front end (`web/`). The team member responsible reviewed every change; report numbers were re-derived from the raw run logs (`scripts/final1_report_numbers.py`), and the front end is covered by `tests/test_web_server.py`. |
| **Literature checking (Support)** | AI drafting and verification helpers | No citation was accepted unverified; every reference was checked against its publisher or arXiv record under the Four-Stage Protocol in `AGENTS.md §4`. |

**Role of AI tools**: Support only. No AI tool replaced core work of the project: the research questions, design decisions, experimental controls and interpretation of results were made by the team.

**Human ownership statement**: All design decisions, architectural direction, statistical interpretation, and Final-1 deliverables are the responsibility of the three-student team (`M. Abdullah Ali`, `M. Abdullah Aamir`, `M. Ibrahim Kiani`) under the supervision of Ms. Saira Qamar. Every AI-produced change was reviewed, corrected and approved by the team member who owns that part of the project, and all claims in this disclosure, the change log and the report were checked against the primary artifacts (tests, run logs, statistics).
