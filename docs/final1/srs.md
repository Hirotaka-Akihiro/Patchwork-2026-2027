# Software Requirements Specification (PW-SRS v2.1)

- **Document ID**: `PW-SRS-FINAL1`
- **Version**: `2.1` (`29 November 2026`)
- **Authors**: M. Abdullah Ali (`23i-2523`), M. Abdullah Aamir (`23i-2538`), M. Ibrahim Kiani (`23i-2536`)
- **Lifecycle Scope**: Iterations 1–2 delivered (`M1`, `M2`, `M3`, $2\times 2$ `M5` baseline); `M4` and 320-rollout $2^3$ `M5` scheduled for FYP-2.

## 1. System Overview & Actors

Patchwork provides a deterministic static code-graph, structural retrieval, and syntax-guarded editing toolchain paired with a confounder-free factorial evaluation harness over isolated Docker containers.

| Actor | Role | Interaction Boundary |
|---|---|---|
| **Empirical SE Researcher** | Operates CLI (`m1 build`, `m2 rank/eval`, `m3 mutate/edit`, `visualize`) and `benchmarks/final1_eval.py` | Local WSL2 runtime & Docker containers |
| **LLM Coding Agent** | Resolves repository defects over `bash` + `str_replace_editor` with optional `<repository_context>` injection (`R=1`) | OpenAI-compatible local vLLM endpoint (`/v1`, `/tokenize`) |
| **Container Sandbox & Grader** | Executes edits and test suites inside `--network none` Docker sandboxes (`patchwork-sandbox:final1` or prebuilt benchmark containers) | Isolated WSL2 Docker daemon |

## 2. Functional Requirements

### M1: Code Property Graph Extraction (`src/patchwork/m1_graph/`)
- **FR-1.1 Fault-Resilient Ingestion**: Traverse Python source trees via Tree-sitter (`tree-sitter 0.26.0`, `tree-sitter-python 0.25.0`); skip malformed syntax, invalid UTF-8 decoding, unreadable paths (`OSError`), and broken/escaping symlinks as structured `SkippedFile` records without aborting builds.
- **FR-1.2 Symbol & Hierarchy Extraction**: Extract `module`, `class`, `field`, and `function` entities with 0-based byte offsets, 1-based line ranges, containment edges, import resolution, and **C3 superclass linearization** for multiple-inheritance lookup.
- **FR-1.3 Ternary Call Uncertainty**: Label intra-repo call edges explicitly as `resolved`, `ambiguous`, or `unresolved`, preserving dynamic dispatch uncertainty rather than silently pruning or guessing targets.
- **FR-1.4 Spatial Line Mapping**: Support `Graph.node_at(path, line)` interval queries returning enclosing declarations ordered by ascending span size.
- **FR-1.5 Deterministic Serialization**: Export canonical sorted JSON graphs with invariant SHA-256 hashes verified across repeated builds and JSON round-trips.

### M2: Structural Retrieval & Context Packing (`src/patchwork/m2_retrieval/`)
- **FR-2.1 Candidate Subgraph Filtering**: Exclude synthetic external placeholders and test directories from the retrieval diffusion graph so rank mass propagates strictly over internal implementation nodes.
- **FR-2.2 Query Sanitization & Lexical Scoring**: Strip diagnostic boilerplate, URLs, and code fences; map identifiers to BM25F-inspired field-weighted TF-IDF seeds (weights `3/2/1/1`, length normalization `b=0.75`, title boost `1.5`).
- **FR-2.3 Multi-Channel RRF Fusion**: Fuse four channels—lexical seeds, Personalized PageRank ($\alpha=0.85$, convergence tolerance $|G|\cdot 10^{-6}$, dangling mass recycled through personalization), file co-location, and explicit code mentions—using Reciprocal Rank Fusion ($k=60$).
- **FR-2.4 Analytical Parity & Error Containment**: Match NetworkX `pagerank` within tolerance (`1e-4`) and reject empty graphs, unknown seeds, or invalid limits with typed errors.
- **FR-2.5 Quantitative Acceptance Gates**: Satisfy `File@1 >= 2/3` and `Func MRR >= 0.50` on the Requests E1 diagnostic suite ($n=10$) and support 1,000-resample bootstrap confidence estimation.
- **FR-3.1 Budget-Clamped Context Packing**: Assemble ranked symbol blocks into `<repository_context>` bundles under strict ceilings (default `3,500` tokens, `15` nodes).
- **FR-3.2 Exact Tokenizer Contract**: Use live vLLM `/tokenize` callbacks when executing `dual-tool-v2` and `dual-tool-v3` evaluations; in `dual-tool-v3`, fail fast if `/tokenize` is unreachable unless `--allow-tokenizer-fallback` is supplied.
- **FR-3.3 Coordinate Parity**: Preserve identical span boundaries across UTF-8 BOMs, CRLF endings, and multi-byte Unicode characters.

### M3: Structure-Backed & Visible CodeStruct Guarded Editing (`src/patchwork/m3_editing/`, `src/patchwork/sandbox/`)
- **FR-4.1 Dual-Tool ACI Parity (`E=0` vs `E=1`) & Visible Replacement (`E=2`)**: Expose identical `bash` and `str_replace_editor` (`view`, `create`, `str_replace`, `insert`) tool schemas and prompts across `E=0` (`literal`) and `E=1` (`structured`) arms (`V=0` baseline), and support an optional `visible` (`E=2`) CodeStruct replacement profile replacing `str_replace_editor` with standalone `read_unit` and `edit_unit` AST tool calls under identical zero-hint workflow contracts.
- **FR-4.2 CodeStruct Runtime Invariants (`E=1`, `E=2`)**: Provide symbolic entity expansion and file summaries on `str_replace_editor view` / `read_unit` (Algorithm 1), AST-boundary validation and LibCST entity surgery on `str_replace`/`insert`/`edit_unit` (Algorithm 2), LibCST sibling-scope-shift detection (`SiblingScopeGuard`), and a pre-write CPython `compile()` gate rejecting malformed edits before touching disk.
- **FR-4.3 Exact F6 LibCST Operations & Container Sandbox**: Support six lossless CST transforms (`replace_body`, `insert_statement`, `remove_statement`, `update_signature`, `rebind_attribute`, `add_import`) inside isolated `--network none` containers (`patchwork-sandbox:final1`).

### M4: Execution Traceback Repair (FYP-2 Target; Hook Live in Final-1)
- **FR-5.1 Traceback Frame Parsing**: Scheduled FYP-2 Mid-2 (`m4_repair/`).
- **FR-5.2 Graph Coordinate Mapping**: Hook implemented (`Graph.node_at(path, line)`); end-to-end M4 wiring scheduled FYP-2.
- **FR-5.3 Bounded Retry Loop**: Enforce `<= 3` failure-guided repair iterations in FYP-2 (`V=1`).

### M5 & Cross-Cutting Infrastructure (`benchmarks/`, `src/patchwork/cli.py`, `src/patchwork/visualize.py`)
- **FR-6.1 Controlled Multi-Arm Baseline**: Execute paired arms (`A1_react`, `A5_context`, `A3_edit`, `A7_patchwork`, plus visible `A3v_visible_edit`, `A7v_visible_patchwork`) across SWE-bench Pro (`dual-tool-v2`, `N=12`) and `SWE-rebench 2026_03` (`dual-tool-v3`, `N=10`, `3` seeds, `180` rollouts) with identical seeds, sampling parameters (`T=1.0`, `top_p=0.95`, `top_k=20`), and turn/container caps (`step_limit=45`, `max_tokens=16384`).
- **FR-6.2 Non-Parametric & Parametric Statistical Suite**: Compute paired McNemar, Cochran's Q, Wilcoxon signed-rank, paired $t$-tests, $2\times 2$ RM-ANOVA, Benjamini–Hochberg FDR, Wilson CIs, and Cliff's delta (`benchmarks/eval/stats.py`). Full $N=40$, 320-rollout $2^3$ GLMM scheduled FYP-2.
- **FR-6.3 Offline Demo & Role-Aware Evaluation**: Support reproducible offline demonstration (`benchmarks/final1_demo.py`) and prebuilt benchmark grading (`mini-swe-agent 2.4.6`).
- **FR-7 CLI Containment**: Return exit code `2` with single-line `error: ...` messages on malformed inputs or missing targets across `m1 build`, `m2 rank/eval`, `m3 mutate/edit`, and `visualize`.
- **FR-8 Interactive Graph Visualization & Quality Gates**: Generate self-contained HTML vis-network reports and enforce clean `pytest` (`505` tests), `ruff`, and `pyright` checks.

## 3. Non-Functional Requirements

| ID | Category | Measurable Threshold / Invariant | Verification Evidence |
|---|---|---|---|
| **NFR-1** | Ingestion Speed | Requests (`37` files) $< 0.2\,\text{s}$; Qutebrowser (`419` files, `9,658` nodes) $< 1.5\,\text{s}$ | Verified: `0.081s` (Requests), `0.907s` (Qutebrowser) in `m1-acceptance.json` |
| **NFR-2** | Reproducibility | Exact bit-identical JSON hashes and locked `uv.lock` environments | Verified (`test_golden.py`, `final1_demo.py`) |
| **NFR-3** | Isolation | Offline core execution without cloud APIs; sandbox `--network none` and `/src_ro:ro` | Verified (`tests/m3/`, zero external LLM APIs) |
| **NFR-4** | Prompt / Token Accounting | Exact `/tokenize` ceiling enforcement in `dual-tool-v3`; prefix-preserving KV reuse (`base_prompt` stability) | Verified (`tests/test_rebench_eval.py`, `benchmarks/eval/vllm.py`) |
| **NFR-5** | Retrieval Quality | Requests E1 `File@1 >= 2/3`, `Func MRR >= 0.50` | Verified: `0.70` / `0.525` (`m2-e1.json`) |
| **NFR-6** | Static Code Hygiene | `0` Ruff lint/format errors; `0` Pyright errors across `src/`, `tests/`, and `benchmarks/` | Verified in CI gate |
