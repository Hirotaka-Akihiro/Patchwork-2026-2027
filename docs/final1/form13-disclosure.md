# Form 13: External Tool, API, Dataset, and GenAI Disclosure

- **Project**: `F26-008` — Patchwork (`BS Data Science`, FAST NUCES Islamabad)
- **Stage**: FYP-1 Final Baseline, Version 2.3 (`2 December 2026`)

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
| **Engineering & Refactoring Assistance** | Cloud-based Lead Architect coding agent + local Castor peer-engineer runtime | Assisted with architectural refactoring (`lit-4arm-v1` 4-arm redesign, `graph_tools` / `codestruct` implementation), test authoring, statistical harness utilities, and specification cleanup. Every change passed manual peer review plus `ruff`, `pyright`, and the full `740`-test `pytest` suite, with primary trace audits against serialized trajectories. |
| **Literature & Academic Writing Hygiene** | AI drafting/verification helpers | No citations accepted unverified; every bibliographic claim verified against primary PDFs/DOIs (LocAgent ACL 2025, RepoGraph ICLR 2025, CodeStruct ACL 2026, SWE-rebench arXiv:2505.20411) under the Four-Stage Protocol in `AGENTS.md §4` (details in [`ai-usage-log.md`](ai-usage-log.md)). |

**Human ownership statement**: All design decisions, architectural direction, statistical interpretation, and Final-1 deliverables are the responsibility of the three-student team (`M. Abdullah Ali`, `M. Abdullah Aamir`, `M. Ibrahim Kiani`) under the supervision of Ms. Saira Qamar. AI systems (cloud Lead Architect agent and the local Castor peer engineer) acted as implementation accelerants only: every AI-produced change was reviewed, corrected, and approved by the team before commit, and all claims in this disclosure, the change log, and the technical report were verified by the team against the primary artifacts (tests, trajectories, statistics JSON).
