# Form 13: External Tool, API, Dataset, and GenAI Disclosure

- **Project**: `F26-008` — Patchwork (`BS Data Science`, FAST NUCES Islamabad)
- **Stage**: FYP-1 Final Baseline (`30 November 2026`)

## 1. Open-Source Libraries & Verification Tooling

All production runtime components rely exclusively on permissive OSI-approved OSS packages pinned in `uv.lock`:
- **Static Parsing & Transformation**: `tree-sitter 0.26.0` (MIT), `tree-sitter-python 0.25.0` (MIT), `libcst 1.9.0` (MIT), `unidiff 1.0.1` (MIT).
- **Graph Verification, Statistics & Data**: `networkx 3.7` (BSD-3-Clause), `scipy 1.18.1` (BSD-3-Clause), `numpy 2.5.3` (BSD-3-Clause), `pyarrow 26.0.0` (Apache-2.0), `pyvis 0.3.2` (BSD-3-Clause).
- **Agent Harness & Quality Gates**: `mini-swe-agent 2.4.6` (MIT), `pytest 9.1.1` (MIT; **`505` automated tests**: 36 `M1`, 98 `M2`, 94 `M3`, 113 `EvalCorpus`, 22 `Reporting`, 142 integration/eval/CLI/vis tests), `ruff 0.16.9` (MIT), `pyright 1.1.414` (MIT).
- **No Proprietary Cloud APIs**: External paid LLM APIs remain disabled by design (**Panel Action P1**).

## 2. Benchmark Datasets & Isolated Containers

- **Requests / Qutebrowser / OpenLibrary Static Corpora**: Offline graph-extraction and E1 regression inputs (copyleft corpora remain isolated non-distributed evaluation inputs).
- **SWE-bench Pro V2 (`12` instances, `48` rollouts, `dual-tool-v2`)**: Decontamination-audited baseline verifying ACI parity (`11/12` ceiling across arms).
- **SWE-rebench `2026_03` (`10` instances, `180` rollouts across `6` arms × `3` seeds, `dual-tool-v3`)**: Held-out March 2026 Python defect suite executed in offline WSL2 Docker images (`--network none`).

## 3. Generative AI Usage Declaration

| Usage Category | Tool / Model | Scope & Human Verification |
|---|---|---|
| **Subject Under Test (SUT)** | Open-weights `qwen3.8-27b` served locally via `vLLM` (`RTX 3090`) | Evaluated as the coding-agent backbone across `A1_react`, `A5_context`, `A3_edit`, `A7_patchwork`, `A3v_visible_edit`, and `A7v_visible_patchwork`; zero weights modified. |
| **Engineering & Refactoring Assistance** | Claude Code / Antigravity coding agents & local Castor runtime | Assisted with boilerplate scaffolding, AST/CSI test authoring, statistical harness utilities, and specification cleanup. Every change passed manual review plus `ruff`, `pyright`, `505` `pytest` checks, and primary trace audits. |
| **Literature & Academic Writing Hygiene** | AI drafting/verification helpers | No citations accepted unverified; every bibliographic claim verified against primary PDFs/DOIs under the Four-Stage Protocol in `AGENTS.md §4` (details in [`ai-usage-log.md`](ai-usage-log.md)). |
