# Form 13: External Tool, API, Dataset, and GenAI Disclosure

- **Project**: `F26-008` — Patchwork (`BS Data Science`, FAST NUCES Islamabad)
- **Stage**: FYP-1 Final Baseline, Version 2.4 (`5 December 2026`)

## 1. Open-Source Libraries & Verification Tooling

All production runtime components rely exclusively on permissive OSI-approved OSS packages pinned in `pyproject.toml` / `uv.lock` (exact installed versions in [`dependency-register.md`](dependency-register.md)):
- **Static Parsing & Transformation**: `tree-sitter` (MIT), `tree-sitter-python` (MIT), `libcst` (MIT; trivia-preserving CST surgery + `SiblingScopeGuard`, M3), `unidiff` (MIT; diff/patch grading).
- **Graph Verification, Statistics & Data**: `networkx` (BSD-3-Clause; PageRank oracle parity), `scipy` (BSD-3-Clause; exact McNemar / Cochran's Q / Wilcoxon / ANOVA), `numpy` (BSD-3-Clause; transitive), `pyarrow` (Apache-2.0; `SWE-rebench` parquet splits), `pyvis` (BSD-3-Clause; interactive HTML CPG visualizer).
- **Agent Harness & Quality Gates**: `mini-swe-agent` (MIT; paired baseline agent loop & Docker environment wrapper), `pytest` (MIT; **`759` automated tests**: 41 `M1`, 150 `M2`, 133 `M3`, 113 `EvalCorpus`, 22 `Reporting`, 281 root-level integration/eval/stats/rebench/CLI/vis modules, 19 `web/` front end), `ruff` (MIT; lint + format gate), `pyright` (MIT; strict static type checking). Final-1 verification state: **`759` pytest collected — `758` passed, `1` skipped (requires a live model server) — `0` pyright errors, `0` ruff errors**.
- **No Proprietary Cloud APIs**: External paid LLM APIs remain disabled by design (**Panel Action P1**).

## 2. Open-Source Components Used as Core-Assist

| Component | Used in Which Part | Category | Student Contribution Beyond Tool | Validation & Risk Control |
|---|---|---|---|---|
| `tree-sitter`, `libcst` | M1 parser; M3 syntax-preserving transforms | Core-assist | Built the C3-MRO call resolver, the dual byte/character span contract, and independent compile/scope gates | Differential tests against LibCST positions; mutation testing ($\ge 90\%$ kill rate); deterministic JSON SHA-256 |
| `mini-swe-agent`, `Docker` | Agent loop and isolated grading containers | Core-assist | Implemented the host RPC tool bridge, the network-disabled sandbox, and the strict gold-patch admission gate | Contract tests verifying zero context injection; `--network none`, 4 GB RAM, 2-CPU limits |
| `scipy`, `networkx`, `pytest`, `ruff`, `pyright` | Statistical tests, reference checks, CI quality gates | Support | Selected the task-cluster bootstrap, Cochran's Q, and exact McNemar + BH tests; authored the `759` tests | PageRank cross-checked against NetworkX ($< 10^{-4}$); deterministic statistics regeneration verified |

## 3. Benchmark Datasets & Isolated Containers

- **Requests / Qutebrowser / OpenLibrary Static Corpora**: Offline graph-extraction and E1 regression inputs (copyleft corpora remain isolated, non-distributed evaluation inputs).
- **SWE-bench Pro V2 (`12` instances, `48` rollouts, `dual-tool-v2`)**: Archived ceiling baseline verifying ACI parity (`11/12` per arm); not the discriminative Final-1 study.
- **`nebius/SWE-rebench` `2026_03` — canonical Final-1 experiment `lit-4arm-v1`**: 28 gold-verified instances × 4 arms (`A1_react` / `A2_context` / `A3_edit` / `A4_full`) × 3 seeds (42, 43, 44) = **336 rollouts**, executed in offline WSL2 Docker images (`--network none`) against official `swerebench/sweb.eval.*` containers; pooled results reported in [`lit4arm-k3-report.md`](lit4arm-k3-report.md). The earlier 6-arm, 180-rollout `dual-tool-v3` run (visible `read_unit`/`edit_unit` arms) is an archived interim design step superseded by `lit-4arm-v1`.

## 4. Generative AI Usage Declaration

Categories and rows follow the report's Form 13 sheet (`docs/final1/report/chapters/appendix_form13.tex`, Table `tab:form13`): **Support** (no engineering ownership) and **Core-assist** (the tool is a load-bearing project component). All generative AI tools operated strictly in **Support** roles; every research question, design choice, experimental control, statistical interpretation, and report edit was authored, verified, and owned by the student team.

| Usage Category | Tool / Model | Scope & Human Verification |
|---|---|---|
| **Core-assist (subject model)** | Open-weights `Qwen/Qwen3.8-27B` (4-bit W4A16) served locally via `vLLM` on a single RTX 3090 (150 K context window; 50-step / 1800 s rollout cap; `temperature=1.0`) | The measured subject inside the agent harness across all four `lit-4arm-v1` arms, not a developer. The team designed the 2×2 factorial, the uniform prompt, the Latin-square schedule, and the grading protocol; deterministic config logging, isolated Docker grading, and multi-seed replication (seeds 42–44) bound its role. Zero weights modified, zero external inference APIs. |
| **Support** | Google Gemini — Gemini 4 Neon, Gemini 4 Hydrogen, Gemini 3.8 Flash | Architecture review, test planning, prose and LaTeX editing in the repository. The team authored all design specs, research hypotheses, experimental controls, and final analytical conclusions. Verification: line-by-line human review; full CI gate (`pyright`, `ruff`, `759` pytest tests); manual citation checks. |
| **Support** | Claude — Claude Opus 5.5 (Anthropic) | Draft report structuring and web front-end scaffolding (`web/`). The team specified the demo workflow, audited all code and statistics, and corrected claims against the raw trajectories. Verification: independent statistics recomputation (`scripts/final1_report_numbers.py`), 19 dedicated web-server tests (`tests/test_web_server.py`), and Docker deployment verification. |
| **Support** | Castor (local coworker agent) | Repository search, test execution, arXiv/DOI lookup, and log forensics. The team decomposed investigation slices, audited every output, and made all engineering and editorial decisions. Verification: read-only isolation for audits; exact SHA-256 and raw-JSON cross-checks; CI verification. |
| **Support** | AI drafting and verification helpers (literature checking) | No citation was accepted unverified; every reference was checked against its publisher or arXiv record under the Four-Stage Protocol in `AGENTS.md §4`. |

**Role of AI tools**: Support only. No AI tool replaced core work of the project: the research questions, design decisions, experimental controls, statistical interpretation, and interpretation of results were made by the team.

**Human ownership statement**: All design decisions, architectural direction, statistical interpretation, and Final-1 deliverables are the responsibility of the three-student team (`M. Abdullah Ali`, `M. Abdullah Aamir`, `M. Ibrahim Kiani`) under the supervision of Ms. Saira Qamar. Every AI-produced change was reviewed, corrected and approved by the team member who owns that part of the project, and all claims in this disclosure, the change log and the report were checked against the primary artifacts (tests, run logs, statistics).
