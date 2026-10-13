# Form 13 — External Tool / API / GenAI Disclosure Sheet

| | |
|---|---|
| **Project** | Patchwork — repo-level code retrieval & repair agent (FYP 2026–27) |
| **Version** | 0.2.0 (draft for Mid-1; updated before every evaluation) |
| **Date** | 2026-09-26 |
| **Status** | DRAFT — pending member review + supervisor countersign |
| **Authors** | FYP group (member names/signatures to be filled at submission) |

> Declaration: this disclosure is a contribution-boundary document. Hiding core tool/API/GenAI use may lead to mark deduction, re-defense, re-scoping, or academic-integrity action. Categories per Handbook C.14: **Support** (license compliance only), **Core-assist** (permitted with justification, validation, fallback, and identifiable student contribution), **Core-replacement** (not acceptable — none used in this project).

## Disclosure table

| Tool / API / model | Used in which part? | Category | Student contribution beyond tool | Validation / risk control |
|---|---|---|---|---|
| tree-sitter / tree-sitter-python (MIT) | M1: parsing Python sources to CSTs | Support | Graph schema design; scope-aware resolution algorithm; span semantics | Unit tests incl. ambiguity + failure fixtures; determinism hash test |
| LibCST (MIT) | M3: node-level source edits *(planned)* | Support | Edit-action space design; compile-gate policy | Compile gate + sandbox tests (Mid-2) |
| SWE-bench Pro harness (MIT) + dataset (public split) | M5: evaluation instances + harness | Support | Stratified N=40 sampling; factorial design; metric definitions | Pre-registered analysis plan; failure taxonomy |
| uv / ruff / pytest / pyright | Build, lint, test tooling | Support | Toolchain configuration; CI pipeline | CI green gate on every push |
| Qwen3.8-27B (local vLLM, reasoning_effort=medium) | M2–M5: agent-policy inference engine (the system's *subject*, not a dev tool) | Core-assist | Pipeline architecture; retrieval→agent interface; prompt/context policy; benchmark interpretation | Measured against grep baseline + ablation arms; offline deterministic caches; failures surfaced not masked |
| Claude Code + local Qwen coworker (AI coding assistance) | Planning, implementation, docs, test generation throughout repo history | Core-assist | Requirements, architecture decisions, acceptance criteria, verification gates, benchmark interpretation, final defense ownership | Every AI-authored change passes human-reviewed acceptance gates (tests, ruff, measured numbers); audit manifest reconciled per commit; members must be able to explain/modify all owned code at defense |
| Groq API (POC era only, frozen) | `defense/poc/`: live-mode agent triage | Support (frozen artifact) | None going forward — POC is defense evidence only | POC results.json retained as measured evidence |

## Fallback & risk notes
- LLM-live modes are optional: cached and heuristic modes keep the system fully offline (demo constraint).
- Nothing in the runtime dependency set is GPL/NC-licensed; GPL contact is corpus-only (qutebrowser, SWE-bench Pro public split), which does not distribute into our package.
- AI usage log: see `docs/mid1/ai-usage-log.md` (maintained in the same commits as the work it describes).

**Member signatures / dates:** ______________________ (fill at submission; supervisor countersign session before Mid-1)

## Report Revision Addendum (2026-10-13)

OpenAI Codex provided **core-assist** for report prose and formatting.
XeLaTeX/MiKTeX, the FAST template, Python/pypdf and Poppler provided **support**
for typesetting and validation. Checks covered handbook margins, required
headings, citations, measurement consistency, page limits and rendered layout.
Students must review and defend the edited report; signatures remain pending.
Detailed record: `report/evidence/report-disclosure.md`.

Accuracy addendum: Codex provided core-assist source/evidence review. The
technical baseline and main results are explicitly separated; student review
is pending.

Standards-based diagram addendum: Codex provided core-assist research and
mapping of official UML examples to verified project artifacts. PlantUML MIT
1.2025.0, Graphviz 12.2.1, Java 8 and Playwright 1.62.1/Chromium provided
support-only local diagram rendering and visual validation. Editable sources
and example provenance are retained; no AI image generator or rendering
service was used. Student review and signatures remain pending.
