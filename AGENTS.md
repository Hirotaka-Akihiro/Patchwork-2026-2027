# AGENTS.md — Patchwork Research & Engineering Charter

> **Audience**: AI Coding Agents (Lead Architect, Local Coworkers, Autonomous Tools) and Human Contributors.  
> **Role**: This document serves as the master `CONTRIBUTING.md` and behavioral contract for the **Patchwork FYP (2026–2027)** repository. Every agent operating in this repository must strictly adhere to the philosophies, standards, and hierarchy established herein.

---

## 1. Core Philosophy: Publication-Grade R&D

Patchwork is **not** a routine CRUD application or an ad-hoc course project. It is an **academic R&D project (Stream A: Research-Derived Complex Computing Problem)** under the **FAST School of Computing, NUCES Islamabad**, designed to culminate in a peer-reviewed publication in a top-tier software engineering venue (e.g., ICSE, FSE, ASE, ISSTA, TSE, TOSEM).

### Non-Negotiable Engineering Invariants:
1. **Zero Tolerance for Tech Debt & Duct Tape**:
   - Ad-hoc solutions, hacky band-aids, heuristic duct tape, and undocumented magic numbers (e.g., arbitrary $+50$ boosts, quadratic $10\cdot n^2$ scalings, or hand-tuned penalty multipliers) are **strictly forbidden**.
   - No decision may be made on "this probably makes sense" intuition. Every algorithmic design choice must be mathematically principled, scale-free, and grounded in peer-reviewed literature.
2. **Mandatory Citations for Algorithmic Choices**:
   - Every scoring function, ranking metric, graph traversal, and parsing strategy must cite its foundational literature (e.g., Reciprocal Rank Fusion: *Cormack et al., SIGIR 2009*; PageRank: *Page et al., 1999*; Topic-Sensitive PageRank: *Haveliwala, 2002*).
3. **Rejection of the "Zero-Dependencies" Dogma**:
   - The project embraces robust, peer-reviewed, well-maintained Open Source Software (OSS) libraries (e.g., `networkx`, `tree-sitter`, `libcst`, `pytest`, `docker`).
   - Hand-rolling numerical loops, linear algebra, graph algorithms, or concrete syntax tree parsers under the guise of "zero external dependencies" is recognized as an anti-pattern that creates fragile tech debt.
   - Third-party libraries are declared transparently via **Form 13 (External Tool / API / GenAI Disclosure)** and tracked in the dependency register (`docs/mid1/deployment.md` / `docs/mid1/sds.md`), as mandated by the FAST FYP Handbook.

---

## 2. Source-of-Truth Hierarchy

When requirements, documentation, or design choices appear to conflict, agents must resolve disputes using the following strict priority order:

```
┌────────────────────────────────────────────────────────────────────────┐
│ 1. Institutional Governance & Academic Handbook                        │
│    • docs/references/BS-FYP-Handbook-2026_DRAFT.pdf                    │
│    • docs/references/FAST_FYP_Student_Idea_Selection_Guide_School_... │
├────────────────────────────────────────────────────────────────────────┤
│ 2. Primary Ground-Truth Literature (Externally Verified)              │
│    • Resolvable Q1 / High-IF peer-reviewed publications                │
│    • Note: docs/systematic_literature_review_2026.md is a working      │
│      reference ledger, not primary ground truth; citations within it   │
│      require independent verification prior to architectural use       │
├────────────────────────────────────────────────────────────────────────┤
│ 3. Master Project Roadmap & Task Management                           │
│    • GitHub Issues (Issue #3 Master Roadmap, Issue #1 M1, Issue #2 M2) │
│    • Live GitHub Issues are the sole source of truth for task state   │
├────────────────────────────────────────────────────────────────────────┤
│ 4. Defense Presentation Commitments                                   │
│    • Committed architectural scope from proposal defense slides        │
├────────────────────────────────────────────────────────────────────────┤
│ 5. Proposal LaTeX Specification (docs/proposal/ or defense/proposal/) │
│    • Bounded leeway for factual corrections and empirical updates      │
└────────────────────────────────────────────────────────────────────────┘
```

> [!CAUTION]
> ### ⚠️ STRICT EXCLUSION: DEFENSE POC IS QUARANTINED
> The `defense/poc/` directory contains an ad-hoc, throwaway prototype constructed solely for initial proposal defense demonstrations.  
> **AGENTS MUST NEVER READ, PARSE, OR DERIVE CODE/INSPIRATION FROM `defense/poc/`.**  
> All active, production-grade research implementations reside exclusively in `src/patchwork/` and `tests/`.

---

## 3. Documentation Integrity: The "As-Is" Principle

1. **Executable Specifications, Not Stories**:
   - Documentation in `docs/` must be an **"as-is" executable specification** representing the exact current state of the codebase, configuration, and verifiable build artifacts.
   - Retrospective narratives, historical diaries, and documentation of discarded attempts are strictly prohibited.
2. **Separation of Design Records and Task Tracking**:
   - Architectural Decision Records (ADRs) reside in `docs/mid1/sds.md`, accompanied by concrete mathematical justifications and alternatives considered.
   - Task management, iteration planning, and backlog tracking reside **exclusively in GitHub Issues**.
3. **Mandatory Mid-1 Institutional Deliverables**:
   The institutional deliverables under `docs/mid1/` must remain version-controlled, clean, and synchronized atomically in the same commit as functional changes:
   - `srs.md`: Software Requirements Specification (prioritized FRs/NFRs with measurable thresholds).
   - `sds.md`: Software Design Specification (components, interfaces, sequence diagrams, failure handling).
   - `traceability.md`: Requirements-to-code traceability matrix.
   - `deployment.md`: Deployment topology and dependency register.
   - `ai-usage-log.md`: Disclosure sheet complying with FAST Form 13 requirements.

---

## 4. Software Engineering & Quality Standards

1. **Environment & Tooling**:
   - Python 3.12 managed via `uv`.
   - Never invoke bare `python -m pytest`; always run inside the managed environment: `uv run pytest`.
2. **Quality Gates (Zero Errors Allowed)**:
   - **Static Typing**: `uv run pyright` must pass with **0 errors, 0 warnings**.
   - **Linting & Style**: `uv run ruff check` must pass cleanly without lint suppressions (`# noqa` requires explicit justification).
   - **Formatting**: `uv run ruff format --check` must confirm formatting compliance across all files.
   - **Test Suite**: `uv run pytest` must pass 100% of unit and integration tests.
3. **Algorithmic Soundness**:
   - When fusing multi-modal retrieval signals (lexical, graph PPR, AST structural containment, explicit mentions), use parameter-light, scale-free techniques grounded in information retrieval literature rather than ad-hoc weighted score sums.
   - When developing graph algorithms, verify their mathematical properties (e.g., convergence criteria, conservation of mass, bidirectional flow) against standard reference implementations (e.g., `networkx` in dev dependencies).
4. **Statistical Rigor in Benchmarking**:
   - Any claimed benchmark pass (e.g., E1 gate) must report point estimates alongside 95% bootstrap confidence intervals.
   - Acknowledge sample size constraints ($N=10$) honestly in benchmark reports and evaluate generalization on held-out corpora (e.g., Corpus B: `qutebrowser`).

---

## 5. Anti-Hallucination Citation & Literature Verification Protocol

Because Patchwork is bound for a Q1 peer-reviewed software engineering venue, **hallucinated papers, synthetic DOIs, misattributed findings, and unverified citations are treated as severe research misconduct**.

### Mandatory Four-Stage Verification Protocol:
Before any academic citation is committed to documentation or used to justify an algorithmic design, agents and contributors must execute the following protocol:

1. **Stage 1: Programmatic Resolution**:
   - The Digital Object Identifier (DOI) (resolving via `https://doi.org/<doi>`) or arXiv ID must be checked via network request or browser.
   - The URL must resolve to an authentic publisher landing page (e.g., ACM Digital Library, IEEE Xplore, SpringerLink, Elsevier ScienceDirect, USENIX, ACL Anthology, arXiv).
   - HTTP 404, redirect failures, or landing pages not owned by academic indexing services immediately disqualify the citation.

2. **Stage 2: Metadata Triangulation**:
   - Extract the publisher's registered metadata:
     - Exact title.
     - Complete author list and institutional affiliations.
     - Publication venue (conference/journal) and Core ranking / Impact Factor.
     - Year, volume, issue, and page numbers.
   - The metadata must match the reference citation exactly. Any discrepancy indicates synthetic or corrupted citation data.

3. **Stage 3: Primary Text Corroboration**:
   - The specific mathematical formula, algorithmic property, theorem, or empirical parameter attributed to the paper must be located directly within the paper's text, equations, or tables.
   - Paraphrased claims or third-party secondary citations cannot be substituted for primary text corroboration.

4. **Stage 4: Working Ledger Governance**:
   - Reference entries in working documents (including `docs/systematic_literature_review_2026.md`) are reference working indices, not ground truth.
   - Any reference that has not completed Stages 1–3 must remain marked as provisional or unverified until explicit verification is completed.


