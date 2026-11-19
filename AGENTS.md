# AGENTS.md — Patchwork Research & Engineering Charter

> **Audience**: AI Coding Agents (Lead Architect, Local Coworkers, Autonomous Tools) and Human Contributors.  
> **Role**: Master `CONTRIBUTING.md` and behavioral contract for the **Patchwork FYP (2026–2027)** repository. Every agent must strictly adhere to the standards, engineering invariants, and governance established herein.

---

## 1. Core Philosophy: Publication-Grade R&D

Patchwork is an **academic R&D project (Stream A: Research-Derived Complex Computing Problem)** under the **FAST School of Computing, NUCES Islamabad**, designed to culminate in a peer-reviewed publication in a top-tier software engineering venue (e.g., ICSE, FSE, ASE, ISSTA, TSE, TOSEM).

### Non-Negotiable Invariants:
1. **Zero Tolerance for Heuristic Duct Tape**:
   - Ad-hoc band-aids, subjective intuition, and undocumented magic numbers (e.g., arbitrary $+50$ boosts, quadratic $10\cdot n^2$ scalings, or hand-tuned penalty multipliers) are **strictly forbidden**.
   - Algorithmic choices must be mathematically principled, scale-free, and grounded in peer-reviewed literature.
2. **Rejection of the "Zero-Dependencies" Dogma**:
   - Embrace robust, well-maintained Open Source Software (OSS) libraries (e.g., `networkx`, `tree-sitter`, `libcst`, `pytest`, `docker`).
   - Hand-rolling numerical routines, graph traversals, or concrete syntax tree parsers under a false premise of "zero dependencies" is an anti-pattern.
   - All third-party libraries must be disclosed transparently via **Form 13 (External Tool / API / GenAI Disclosure)** and registered in `docs/mid1/deployment.md`.

---

## 2. Source-of-Truth Hierarchy

When requirements, documentation, or architectural decisions appear to conflict, agents must resolve disputes using the following strict priority order:

```
┌────────────────────────────────────────────────────────────────────────┐
│ 1. Institutional Governance & Academic Handbook                        │
│    • docs/references/FYP-Handbook-2026.pdf                             │
│    • docs/references/FAST_FYP_Student_Idea_Selection_Guide_School_... │
├────────────────────────────────────────────────────────────────────────┤
│ 2. Primary Ground-Truth Literature (Externally Verified)              │
│    • Resolvable Q1 / High-IF peer-reviewed publications                │
│    • docs/systematic_literature_review_2026.md is a working reference │
│      ledger; citations within require independent verification         │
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
> All active research implementations reside exclusively in `src/patchwork/` and `tests/`.

---

## 3. The Citation Threshold: Claims vs. Conventions

To maintain academic rigor without cargo-cult bureaucracy, agents apply a sharp decision boundary:

- **Citation Mandatory (Research Claims)**:
  - Required when a decision is load-bearing for a novel research claim in the publication/thesis, introduces an algorithmic formulation, or attributes a specific parameter/metric to an external source (e.g., Reciprocal Rank Fusion $k=60$: *Cormack et al., SIGIR 2009*; PageRank: *Page et al., 1999*; Topic-Sensitive PPR: *Haveliwala, 2002, 2003*; BM25 scoring: *Robertson & Jones, 1976*).
  - Must pass the **Four-Stage Verification Protocol** below.
- **Convention Driven (Standard SWE Practice)**:
  - Standard, uncontroversial software engineering practices (e.g., Git feature branching, mutation testing, boundary value analysis, query whitespace/boilerplate stripping, pytest fixtures) do not require academic citations. Follow established OSS industry standards.

---

## 4. Anti-Hallucination Citation Verification Protocol

Hallucinated papers, synthetic DOIs, misattributed findings, and unverified citations constitute severe academic misconduct. Before citing any academic literature, execute:

1. **Stage 1: Programmatic DOI/arXiv Resolution**:
   - The DOI (`https://doi.org/<doi>`) or arXiv ID must resolve to an authentic publisher landing page (ACM, IEEE, Springer, Elsevier, USENIX, ACL, arXiv). HTTP 404 or redirect failures immediately disqualify the citation.
2. **Stage 2: Metadata Triangulation**:
   - Confirm that registered publisher metadata (title, complete author list, publication venue, year, volume, page range) matches the reference citation exactly.
3. **Stage 3: Primary Text Corroboration**:
   - The specific mathematical formula, theorem, or empirical parameter attributed to the paper must exist directly within the primary text, tables, or equations of the verified document.
4. **Stage 4: Working Ledger Governance**:
   - Citations in working documents (e.g., `docs/systematic_literature_review_2026.md`) remain provisional until Stages 1–3 are verified. Unverified references must not justify production algorithms.

---

## 5. Version Control & Professional SWE Hygiene

Agents must practice disciplined, industry-standard Git hygiene:

### 1. Branch Isolation
- **Never commit directly to protected branches (`main`)**.
- All development occurs on dedicated topic branches named by intent:
  - `feat/<scope>`: New capabilities or pipeline stages.
  - `fix/<scope>`: Bug fixes and defect resolutions.
  - `refactor/<scope>`: Structural or algorithmic restructuring without behavior drift.
  - `test/<scope>`: Test suite additions and benchmark harnesses.
  - `docs/<scope>`: Institutional deliverables and architecture specs.

### 2. Mandatory Pull Request (PR) Gates
Every PR or milestone merge must satisfy four verifiable gates:
1. **Hypothesis / Mechanism Statement**: A concise statement explaining the causal mechanism of the change.
2. **Red-to-Green Discriminator Evidence**: Proof that new tests fail on the parent commit and pass on the PR branch (preventing tautological tests).
3. **Automated Quality Gate Pass**:
   - `uv run pyright`: 0 errors, 0 warnings.
   - `uv run ruff check`: 0 lint errors (no unprincipled `# noqa` suppressions).
   - `uv run ruff format --check`: clean formatting.
   - `uv run pytest`: 100% pass rate.
4. **Peer Review Alignment**: Review and consensus between Lead Architect and Autonomous Coworker.

### 3. Remote Synchronization Tracking
- Constantly monitor upstream tracking branches (`git fetch origin`).
- Prevent divergent histories: rebase feature branches against latest integration heads; do not clutter history with merge commits.
- **Never force-push shared tracking branches**.
- Check `git status` before and immediately following all file modifications.

### 4. Issue Hierarchy & Tracking Abstraction
- **Master Roadmap Issue (#3)**:
  - Executive milestone tracker across project phases (M1–M5) and evaluation gates (Mid-1 to Final-2).
  - Enforce uniform milestone granularity: exactly one high-level checkbox and acceptance anchor per milestone, delegating task-level tracking to component issues (`see #1`, `see #2`).
  - Micro-task checklists must never pollute the master roadmap.
- **Component Module Issues (e.g., #1 for M1, #2 for M2)**:
  - Dedicated technical execution ledgers for single subsystems.
  - Maintain granular task checklists, specific AST/module coordinates, empirical before/after telemetry tables, failure analyses, and unit test links.
  - A module issue remains OPEN until all milestone acceptance gates and inter-module contract tests are satisfied.

---

## 6. Testing Rigor: Breaking the System vs. "Green-for-Green"

Tests must actively attempt to invalidate and break implementations, not merely provide a comforting green checkmark:

1. **Adequacy via Mutation Testing** (*Jorgensen, 1989; Ammann & Offutt, 2008; Jia & Harman, IEEE TSE 2011*):
   - A test suite is adequate only if it kills a high fraction of non-equivalent mutants. A suite that passes 100% of unit tests but fails to detect fault injections is inadequate.
2. **Tests as Discriminators** (*Beck, 2002; Bosch, Di Penta & Robbes, ICSE 2014*):
   - Regression and unit tests must be discriminators: they must fail on faulty code and pass on correct code.
   - Tests that pass regardless of underlying defect status are **tautological test smells** and are strictly prohibited.
3. **Boundary Value Analysis (BVA)** (*Myers, 1979*):
   - Every conditional branch, guard clause, or threshold comparison must be tested at its exact boundary values (e.g., empty string, `None`, zero, off-by-one indices, boundary HTTP status codes).
4. **Test Oracle Provenance** (*Weyuker, ACM TOPLAS 1982*):
   - Expected test outputs must trace back to primary ground truth (e.g., upstream bug-fix commits, verified specifications, external ground-truth datasets), never to the output generated by the current (potentially defective) implementation.
5. **Combating Test & CI Rot**:
   - **Behavioral Assertions**: Test observable input/output invariants rather than private internal implementation details that break during refactoring.
   - **Audit Against Tautologies**: Ban assertions that restate tautologies (`assert True`, trivial self-comparisons).
   - **Periodic Mutant Audits**: Periodically inject artificial mutations to verify that CI fails reliably when defects are introduced.

---

## 7. Documentation Integrity: The "As-Is" Principle

1. **Executable Specifications, Not Stories**:
   - Documentation in `docs/` must represent an **"as-is" executable specification** of the active codebase and verifiable artifacts.
   - Historical diaries, retrospectives of discarded prototypes, and conversational narratives are forbidden.
2. **Separation of Concerns**:
   - Architectural Decision Records (ADRs) with mathematical justifications reside in `docs/final1/sds.md` (and `docs/final1/form12-change-log.md` for controlled design evolutions).
   - Iteration tracking and task state reside **exclusively in GitHub Issues**.
3. **Atomic Institutional Synchronization**:
   [`docs/mid1/`](docs/mid1/) is **frozen** as the historical Week-8 Mid-1 archival baseline (do not overwrite Mid-1 deliverables after Mid-1 submission, per *FYP Handbook 2026* §C.5.1). Active Final-1 deliverables under `docs/final1/` must be versioned and synchronized with the functional commits they describe:
   - `srs.md`: Software Requirements Specification (v2.0, prioritized FRs/NFRs with measurable thresholds).
   - `sds.md`: Software Design Specification (v2.0, components, interfaces, failure handling).
   - `traceability.md`: Populated requirements-to-code traceability matrix.
   - `test-deployment-handover.md`: Exit Gate 3 test, deployment, rollback, defect-severity, and handover plan (with `dependency-register.md`).
   - `form12-change-log.md`: Controlled design-evolution log (`Mid-1 -> Final-1`).
   - `ai-usage-log.md` & `form13-disclosure.md`: Disclosure sheets complying with FAST Form 13 requirements.
