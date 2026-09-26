# Patchwork — Software Requirements Specification (SRS)

| | |
|---|---|
| **Version** | 0.1 |
| **Date** | 2026-09-26 |
| **Authors** | FYP group (23i-2523, 23i-2538, 23i-2536) |
| **Status** | DRAFT-for-Mid-1 |

> Source-of-truth basis: `defense/proposal/Fyp-Rough-Proposal.tex` (unsubmitted;
> bounded leeway for factual fixes), `README.md`, roadmap issue #3
> (`scratch/issues/roadmap.md`), module issues #1/#2, and the frozen POC
> evidence (`defense/poc/patchwork-poc/results.json`). Where this document and
> the proposal `.tex` conflict, the roadmap's source-of-truth hierarchy applies.

## 1. Vision

Patchwork is a repo-level retrieval and repair system for LLM coding agents:
given a real-world issue in a large repository, it builds a typed property
graph of the code (M1), ranks that graph with keyword-seeded Personalized
PageRank to assemble a small, token-budgeted context (M2), applies node-level
structural edits guarded by a mandatory compile gate (M3), maps failing
traceback frames back to graph nodes for bounded self-repair (M4), and
measures all of it with a 2³ factorial ablation on SWE-bench Pro (M5) —
because the literature has validated structural retrieval, structural editing,
and traceback-driven repair each in isolation, but no study reports whether
they compose additively, are partially redundant, or interact negatively under
a fixed tool-call and token budget (proposal §1, §5).

## 2. Scope

**In scope (committed, proposal §"System Architecture & Modules"):**
- M1–M5 as above; Python-only; compute-bounded SWE-bench Pro subset
  (public split, 731 instances / 11 repositories per the proposal; see
  roadmap F1 for the re-framing of total benchmark size).
- Local inference backbone: Qwen3.8-27B, 245K usable context, 45-minute
  rollout timeout (unified per roadmap F2).
- Installable CLI (and, at Final-2, MCP) artifact.

**Out of scope (declared optional/stretch in the proposal):**
- Multi-language support (M1's language registry admits it, but v1 is Python).
- SWE-bench (non-Pro) cross-validation.
- Graph dashboard.
- Cloud/cluster compute — the full factorial runs on a single local RTX 3090.

## 3. Functional Requirements

Each FR is uniquely testable. Priority: **Must** = required for the stated
gate; **Should** = committed but degradable without breaking the gate.

| ID | Requirement | Priority | Testable acceptance criterion |
|---|---|---|---|
| **FR-1** | **M1 — Code graph.** The system ingests a Python source tree and builds a typed property graph: nodes = module/class/function/field with stable `path#symbol` IDs and byte+line:col spans; edges = contains/calls/imports/defines; every `calls` edge carries a scope-aware resolution status (resolved / ambiguous-with-candidates / unresolved-external). No call edge is silently dropped. | Must | `uv run patchwork m1 build <tree>` exits 0; on corpus-a (requests 2.34.2) the graph has ≥787 nodes / ≥864 edges (POC parity); every `calls` edge has a non-null resolution; two builds of the same tree produce identical sha256 content hashes. |
| **FR-2** | **M2 — PPR ranking.** Given an issue text, the system maps it to seed nodes and runs keyword-seeded Personalized PageRank (networkx `pagerank(personalization=…)`) over the M1 graph, reporting a ranked node list. Unresolved seeds are reported, not dropped. | Must | On the 3 reference psf/requests issues, the true-fix node ranks at or above the POC-measured ranks (1 / 8 / 4) in each case; `uv run patchwork m2 rank <issue> --graph graph.json` runs offline as a single command. |
| **FR-3** | **M2 — Context assembly.** The top ~15 ranked nodes are assembled into a context of ≤3.5K tokens, stated as a sub-allocation of the 245K run budget; node IDs/spans translate to LibCST positions (F6 span-translation contract). | Should | Assembled context for the 3 reference issues is ≤3.5K tokens and contains the true-fix node; a contract test maps node spans ↔ LibCST positions without drift. |
| **FR-4** | **M3 — Structural editing + compile gate.** The agent applies node-level LibCST edits (insert/replace/delete an actual AST node); every edit passes a mandatory compile/parse gate before any write to disk; malformed edits are rejected, never written. | Must | A mutation suite of syntactically broken edits (unbalanced paren, deleted colon, bad indent, …) is 100% rejected by the gate before write (POC evidence: 10/10 malformed rejected, original accepted); a valid edit is applied and the file still parses. |
| **FR-5** | **M4 — Traceback-driven bounded repair.** On a failing test, the system parses the pytest traceback, maps failing frames `(path, line)` back to M1 graph nodes (innermost span first), re-injects localized context, and retries with a bounded budget of ≤3 repair loops; repair telemetry (outcome + failure tags) is recorded to the results DB. | Should | Given a synthetic failing frame, the mapped node is the innermost symbol containing that line; a repair loop terminates after ≤3 attempts and each attempt's telemetry row (failure tag, tokens, turns) is present in the results DB. |
| **FR-6** | **M5 — Factorial ablation harness.** The harness independently toggles retrieval (M1–M2), editing (M3), and repair (M4), runs all 2³ = 8 configurations in isolated Docker containers against a stratified N=40 SWE-bench Pro public-split subset (320 rollouts), and logs every rollout to a SQLite results DB with failure tags. | Must | All 8 arms execute end-to-end on a pilot instance set; the results DB contains one row per rollout with config flags, resolved(1/0), patch-validity, tool-turns, and token counts; analysis is pre-registered (Binomial GLMM for resolved; 3-way ANOVA for patch-validity / tool-turn / token consumption). |
| **FR-7** | **CLI.** A single `patchwork` entry point exposes `m1 build` (with `--out` / `--report` JSON), `m2 rank`, and `m2 search` subcommands; `--help` and `--version` work; unknown/not-yet-implemented subcommands fail with a clear message, not a traceback. | Must | `uv run patchwork --help` lists all subcommands; `uv run patchwork m1 build benchmarks/corpora/requests --out g.json --report r.json` writes both files and prints file/node/edge counts, resolution histogram, and wall time; exit code 0. |
| **FR-8** | **Packaging.** The system ships as an installable Python package (`patchwork`, MIT) with a console-script entry point, pinned dependencies (tree-sitter, tree-sitter-python, networkx; LibCST when M3 lands), and a CI pipeline (uv sync → ruff → pytest) that runs fully offline. | Should | `uv sync && uv run patchwork --version` works from a clean clone; `uv run pytest` is 100% offline green; GitHub Actions CI is green on push. |

## 4. Non-Functional Requirements

≥1 measurable NFR per quality attribute.

| ID | Attribute | Requirement (measurable) |
|---|---|---|
| **NFR-1** | Performance | M1 graph build completes in **< 1 s per corpus** on the dev machine. Measured 2026-09-26: corpus-a (requests 2.34.2, 37 files) **0.081 s**; corpus-b (qutebrowser, 419 files) **0.907 s** (`scratch/m1_acceptance.json`). |
| **NFR-2** | Capacity | The graph model and builder handle at least the corpus-b scale: **9,658 nodes / 41,720 edges / 419 files** (qutebrowser at pinned sha `03fa9383…`), with deterministic serialization of the full graph JSON. |
| **NFR-3** | Reliability | **Zero crashes on bad input**: undecodable files and syntax-error files are reported in the build report (`files_skipped`) and never raise; all skips are reported (corpus-a and corpus-b acceptance runs: 0 skipped, 0 crashes; `tests/m1/test_builder.py::test_syntax_error_file_skipped`, `tests/m1/test_graph.py::test_ingest_tolerates_bad_encoding`). |
| **NFR-4** | Security | **No secrets committed** (`.env` gitignored; POC `.env` stays gitignored; only `.env.example` is committed) and **offline default**: the full test suite and `m1 build` / `m2 rank` run with no network access; LLM-live modes are optional with cached/heuristic fallbacks (Form 13 fallback note). |
| **NFR-5** | Precision | M2 retrieval meets the **POC floor**: on the 3 reference psf/requests issues the true-fix node ranks **≤ 1 / ≤ 8 / ≤ 4** respectively (i.e., M2 ≥ POC on each; POC measured ranks 1/8/4, `defense/poc/patchwork-poc/results.json`). M1/M2 metrics are reported as M5 intermediate diagnostics with bootstrap CIs, never as standalone pipeline claims. |
| **NFR-6** | Maintainability | ruff + pyright clean on every commit; CI green; dependency register + Form 13 disclosure + AI-usage log updated in the same commit as the work they describe. |

## 5. Constraints & Assumptions

- Python ≥3.12; uv-managed environment; MIT package license.
- Corpus-b (qutebrowser, GPL-3.0) is **not** vendored — fetched to a temp
  clone via `benchmarks/fetch_corpora.sh` (no GPL code redistributed with the
  MIT package).
- Corpus-a contamination threat (requests 2.34.2 is a widely-seen codebase)
  is declared and carried into the M5 pre-registration: corpus-a results are
  pipeline-parity diagnostics, not generalization claims.
- Compute: single local RTX 3090 (24 GB); full factorial ≈ 20–36 GPU-hours
  (proposal §"Compute Plan & Feasibility").
