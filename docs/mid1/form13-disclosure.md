# Form 13 — External Tool / API / GenAI Disclosure Sheet

| | |
|---|---|
| **Project** | Patchwork — repo-level code retrieval & repair agent (FYP 2026–27) |
| **Version** | 0.5.0 (synchronized with M3 `str_replace_editor` backend & dual-tool harness) |
| **Date** | 2026-09-26 (v0.2.0) / 2026-10-10 (v0.3.0) / 2026-11-16 (v0.4.0) / 2026-11-18 (v0.5.0) |
| **Status** | DRAFT — pending member review + supervisor countersign |
| **Authors** | FYP group (member names/signatures to be filled at submission) |

> Declaration: this disclosure is a contribution-boundary document. Hiding core tool/API/GenAI use may lead to mark deduction, re-defense, re-scoping, or academic-integrity action. Categories per Handbook C.14: **Support** (license compliance only), **Core-assist** (permitted with justification, validation, fallback, and identifiable student contribution), **Core-replacement** (not acceptable — none used in this project).

## Disclosure table

| Tool / API / model | Used in which part? | Category | Student contribution beyond tool | Validation / risk control |
|---|---|---|---|---|
| tree-sitter / tree-sitter-python (MIT) | M1: parsing Python sources to CSTs | Support | Graph schema design; scope-aware resolution algorithm; span semantics | Unit tests incl. ambiguity + failure fixtures; determinism hash test |
| LibCST (MIT / PSF, `1.9.0` runtime dep) | M3: node-level source edits (`transform.py`), sibling-scope guard (`editor.py`), and F6 span translation | Support | Edit-action space design (6 ops + `str_replace_editor` integration); exact F6 span targeting; BOM/CRLF/indentation preservation; CPython pre-write compile gate | CPython `ast.parse` + `compile` gate; `tests/m3/test_transform.py`, `test_editor.py`, `test_mutation_adequacy.py` |
| Docker Engine / `python:3.12-slim` (`patchwork-sandbox:final1`) | M3: isolated container test execution (`src/patchwork/m3_editing/sandbox/`) | Support | Read-only `/src_ro` bind mount + `/tmp/workspace` isolation; `--network none`, `--memory`, `--cpus`, timeout cleanup; structured outcome parser | Offline unit tests + live Docker integration tests (`tests/m3/test_sandbox.py`); wheel CLI verified (`patchwork --help`) |
| SWE-bench Pro harness (MIT) + dataset + `mini-swe-agent` (`2.4.6`, `[dev]` only) | Evaluation harness & dual-tool (`bash` + `str_replace_editor`) container runner (`benchmarks/`) | Support | Confounder-free `literal` vs `structured` parity harness; vLLM `/tokenize` budget counter & `/metrics` delta logging; sequential grading | Pre-registered analysis plan; `tests/test_m3_bridge.py`, `tests/test_final1_eval.py` |
| uv / ruff / pytest / pyright | Build, lint, test tooling | Support | Toolchain configuration; CI pipeline | CI green gate on every push |
| Qwen3.8-27B (local vLLM, reasoning_effort=medium) | M2–M5: agent-policy inference engine (the system's *subject*, not a dev tool) | Core-assist | Pipeline architecture; retrieval→agent interface; prompt/context policy; benchmark interpretation | Measured against grep baseline + ablation arms; offline deterministic caches; failures surfaced not masked |
| Claude Code (GLM) (AI coding assistance) | Planning, implementation, docs, test generation throughout repo history | Core-assist | Requirements, architecture decisions, acceptance criteria, verification gates, benchmark interpretation, final defense ownership | Every AI-authored change passes human-reviewed acceptance gates (tests, ruff, measured numbers); audit manifest reconciled per commit; members must be able to explain/modify all owned code at defense |
| Antigravity (Gemini 3.8 Flash) (meta-supervisory & architectural consultation) | M2 design review (RRF formulation, specificity overhaul, gate closure), SLR methodology audit, toolchain/benchmark-integrity audit (2026-10-08→09) | Core-assist | All specifications, mathematical models, acceptance gates, and pre-registered hypotheses authored by the human director; Antigravity output used as an interactive audit/consultation channel, never as a decision-maker | Every Antigravity-influenced change passes the same human-reviewed gates as any other (measured E1 numbers, pyright/ruff green, human-executed acceptance tests); claims checked against repo artifacts |
| Castor (local Qwen3.8-27B microkernel) (local execution peer) | M1–M2 implementation slices, test authoring, benchmark runs, terminal/AST work in the local sandbox | Core-assist | Specifications, CI gate policy, acceptance criteria, and all design decisions set by the human director; Castor executes under those gates | Sandboxed execution (no unsupervised network); deterministic offline test suite; every run verified against the green gates (pytest, ruff, pyright) before commit |
| OpenAI Codex (AI coding assistance) | M2 retrieval-quality audit & repair (2026-09-28) | Core-assist | Audit scope, acceptance regression, and E1 gate thresholds set by the human director | Baseline independently reproduced by the human; revised E1 re-measured at 0.70/0.520833; Ruff + Pyright green (revised pipeline in `src/patchwork/m2_retrieval/`; E1 scores in `benchmarks/results/m2-e1.json`) |
| Groq API (POC era only, frozen) | `defense/poc/`: live-mode agent triage | Support (frozen artifact) | None going forward — POC is defense evidence only | POC results.json retained as measured evidence |

## Fallback & risk notes
- LLM-live modes are optional: cached and heuristic modes keep the system fully offline (demo constraint).
- Nothing in the runtime dependency set is GPL/NC-licensed; GPL contact is corpus-only (qutebrowser, SWE-bench Pro public split), which does not distribute into our package.
- AI usage log: see `docs/mid1/ai-usage-log.md` (maintained in the same commits as the work it describes).

**Member signatures / dates:** ______________________ (fill at submission; supervisor countersign session before Mid-1)
