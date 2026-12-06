# Software Requirements Specification (PW-SRS v2.4)

- **Document ID**: `PW-SRS-FINAL1`
- **Version**: `2.4` (`5 December 2026`)
- **Authors**: M. Abdullah Ali (`23i-2523`), M. Abdullah Aamir (`23i-2538`), M. Ibrahim Kiani (`23i-2536`)
- **Lifecycle Scope**: Iterations 1–2 delivered (`M1`, `M2`, `M3`, canonical `lit-4arm-v1` 2×2 factorial); `M4` (traceback-guided repair, `V=1`) and scaled FYP-2 `M5` evaluation scheduled for FYP-2.

## 1. System Overview & Actors

Patchwork is a Python entity Code Property Graph (CPG) construction, structure-aware retrieval, syntax-and-scope-guarded editing, and confounder-free factorial evaluation toolchain, paired with isolated `--network none` Docker sandboxes for defect-resolution experiments and a containerized local web front end (`web/`) that runs the same modules live.

| Actor | Role | Interaction Boundary |
|---|---|---|
| **Empirical SE Researcher** | Operates the CLI (`m1 build`, `m2 rank/eval`, `m3 mutate/edit`, `visualize`), the `benchmarks/` factorial harness, and the web front end (`web/`) | Local WSL2 runtime, `uv`-managed `.venv-linux`, Docker daemon; front end bound to `127.0.0.1:8765` |
| **LLM Coding Agent** | Resolves repository defects with the registered tool surface of its arm: `bash`-only ReAct, interactive `search_entity`/`traverse_graph` graph navigation, CodeStruct `readCode`/`editCode`, or the full stack | OpenAI-compatible local vLLM endpoint (`/v1`, `/tokenize`); pinned `Qwen/Qwen3.8-27B` W4A16 |
| **Container Sandbox & Grader** | Applies candidate patches and executes F2P/P2P test suites inside `--network none` images (official `swerebench/sweb.eval.*` or `patchwork-sandbox:final1`) | Isolated WSL2 Docker daemon |

## 2. Functional Requirements

### M1: Python Entity Code Property Graph (`src/patchwork/m1_graph/`)
- **FR-1.1 Fault-Resilient Ingestion**: Traverse Python source trees via Tree-sitter (`tree-sitter 0.26.0`, `tree-sitter-python 0.25.0`); skip malformed syntax, invalid UTF-8 decoding, unreadable paths (`OSError`, e.g. WSL/LXSS symlinks), and broken/escaping symlinks as structured `SkippedFile` records without aborting builds.
- **FR-1.2 Symbol & Hierarchy Extraction**: Extract `module`, `class`, `function`, and `field` nodes with F6 coordinates (0-based byte offsets, 1-based line ranges), `define`/`contains` containment edges, `import` edges, and call edges classified as `resolved` / `ambiguous` / `unresolved`; **C3 superclass linearization** (`_c3_mro`) drives correct multiple-inheritance method lookup.
- **FR-1.3 Ternary Call Uncertainty**: Preserve dynamic-dispatch uncertainty on call edges rather than silently pruning or guessing targets.
- **FR-1.4 Spatial Line Mapping**: `Graph.node_at(path, line)` interval queries returning enclosing declarations ordered by ascending span size (the graph-coordinate hook for FYP-2 `M4`).
- **FR-1.5 Deterministic Serialization**: Canonical sorted JSON graphs with invariant SHA-256 hashes verified across repeated builds and JSON round-trips.

### M2: Dual-Interface Structural Retrieval (`src/patchwork/m2_retrieval/`)
- **FR-3 (retired under `CHG-10`)**: the Mid-1 prompt-injected context-assembly requirement is retired so that every experimental configuration receives identical prompts. The bounded context packer (`context.py`) is retained as a **CLI-only tool** (NFR-4), never as an arm-side injection path.

M2 provides two coexisting, independently verified interfaces:

**(a) Deterministic offline localization (E1 baseline):**
- **FR-2.1 Candidate Subgraph Filtering**: Exclude synthetic external placeholders and test directories via `prepare_retrieval_graph` so rank mass propagates strictly over internal implementation nodes.
- **FR-2.2 Query Sanitization & Lexical Scoring**: Strip diagnostic boilerplate, fenced-code System Info, and URLs; map identifiers to BM25F-inspired field-weighted TF-IDF seeds (field weights `3/2/1/1`, length normalization `b=0.75`, title boost `1.5`).
- **FR-2.3 Multi-Channel RRF Fusion**: Fuse four channels—lexical seeds, Topic-Sensitive PageRank (power iteration, $\alpha=0.85$, convergence tolerance $|G|\cdot10^{-6}$, dangling mass recycled through the personalization vector), file co-location, and explicit code mentions—using Reciprocal Rank Fusion ($k=60$).
- **FR-2.4 Analytical Parity & Error Containment**: Match NetworkX `pagerank` within tolerance (`1e-4`); reject empty graphs, unknown seeds, or invalid limits with typed errors.
- **FR-2.5 Quantitative Acceptance Gates**: `File@1 >= 2/3` and `Func MRR >= 0.50` on the Requests E1 diagnostic suite ($n=10$); 1,000-resample bootstrap confidence estimation; exact injected vLLM `/tokenize` counting (regex fallback only for offline runs).

**(b) Interactive LocAgent-inspired agent tool surface (used in `lit-4arm-v1`):**
- **FR-2.6 Interactive `search_entity`**: 4-level Sparse Hierarchical Entity Index (exact entity ID → exact global name → BM25 over IDs/single-line signatures → BM25 over source+docstring), unweighted Okapi BM25 ($k_1=1.5$, $b=0.75$), top-to-bottom cascade with dedup (`graph_tools.py`).
- **FR-2.7 Interactive `traverse_graph`**: Bounded, type-aware graph traversal over the in-sandbox entity index with tree-indented output for agent exploration.

### M3: CodeStruct-Grounded Guarded Editing in the Isolated Sandbox (`src/patchwork/m3_editing/`)
- **FR-4.1 Structure-Backed `readCode` / `editCode`**: Syntax-and-scope-guarded code reading and selector-targeted editing (`codestruct.py`, `read_code` / `edit_code`), including indent rescue, a pre-write CPython `compile()` gate, LibCST sibling-scope-shift verification (`SiblingScopeGuard`), AST-boundary validation, and unit-boundary conservation for `> 400`-line Python files; telemetry records `edit_syntax_rejections`, `selector_not_found`, `ambiguous_selector`, and `fuzzy_matches`.
- **FR-4.2 Isolated Docker Sandbox**: Execute edits and bounded test suites inside `--network none` containers (`patchwork-sandbox:final1` or official benchmark images) with read-only source mount and atomic BOM/CRLF-preserving writes.
- **FR-4.3 Archived Legacy Interfaces**: `str_replace_editor` (`execute_editor_command`) and visible `read_unit`/`edit_unit` (`visible.py`) remain in-tree strictly as **archived legacy / reproducibility interfaces** (archived `dual-tool-v2`/`dual-tool-v3` runs); they are not part of the canonical `lit-4arm-v1` tool surface, and the FYP-2 `M5` product interfaces are `search_entity` / `traverse_graph` / `readCode` / `editCode`.

### M4: Graph-Linked Execution-Trace Compression & Runtime Constraints (FYP-2)
- **FR-5.1 Traceback Frame Parsing**: Parse execution tracebacks into structured frame records grounded in the execution-repair literature (TraceRepair, ASE 2026; PracRepair; DynaFix).
- **FR-5.2 Graph Coordinate Mapping**: Map each failing frame to CPG nodes via the already-live `Graph.node_at(path, line)` hook; compress the trace to the graph-linked frames relevant to the defect.
- **FR-5.3 Bounded Failure-Guided Repair Loop**: Enforce $\le 3$ traceback-guided repair iterations per instance (`V=1` factor), with token-budget accounting against the vLLM `/tokenize` contract.

### M5: Fix Strategy, Scaled Evaluation, and Developer Product (FYP-2)
- **FR-6.1 Selector-Grammar / Error-Hint Fix**: Documented selector grammar in the `editCode` tool schema and actionable rejection hints addressing the measured **127 `selector_not_found` rejections of 385 calls** (0 of 60 multi-line snippet calls applied) observed in `lit-4arm-v1`.
- **FR-6.2 Scaled Multi-Factor Evaluation**: `2^3` factorial (`C` × `E` × `V`) at larger instance count with power analysis; **separate reporting of `Submitted`-resolved vs `LimitsExceeded`-resolved runs** (a run that resolved on the patch it held at the 50-step/1800 s cap is distinct evidence from a clean submission), with Wilson CIs, exact McNemar, Cochran's Q, Wilcoxon, 2×2/2³ RM-ANOVA, BH-FDR, and Cliff's delta.
- **FR-6.3 Installable Developer Product**: Installable CLI + MCP server exposing `search_entity` / `traverse_graph` / `readCode` / `editCode` to external agent harnesses, with the strict CLI exit-code `2` single-line `error: ...` containment contract preserved.

### Canonical Final-1 Evaluation Requirements
- **FR-7.1 `lit-4arm-v1` 2×2 Factorial**: Arms `A1_react` (`bash`), `A2_context` (`+ search_entity`/`traverse_graph`), `A3_edit` (`+ readCode`/`editCode`), `A4_full` (all) over 28 gold-verified `nebius/SWE-rebench` `2026_03` instances; **byte-identical neutral 4-line `UNIFIED_SYSTEM_TEMPLATE` prompts across all arms** (the only arm difference is the registered tool surface) and **Latin-square arm ordering**.
- **FR-7.2 k=3 Replication**: 3 seeds (42, 43, 44) → **28 × 4 × 3 = 336 rollouts** (`qwen3.8-27b` W4A16, `T=1.0`, 50-step / 1800 s caps), sequential execution, per-arm resume cache keyed by the full contract configuration.
- **FR-7.3 Static Quality Gates**: Clean `pytest` (**759 collected**; `758` passed, `1` skipped in CI), `ruff check`, `ruff format --check`, and `pyright` on both `src/` and `benchmarks/` for every change.

## 3. Non-Functional Requirements

| ID | Category | Measurable Threshold / Invariant | Verification Evidence |
|---|---|---|---|
| **NFR-1** | Ingestion Speed | Full build time (ingest + parse + graph): Requests (`37` files) $< 0.2\,\text{s}$ — **met** (`0.18`–`0.19\,\text{s}$); Qutebrowser (`419` files, `11,958` nodes) $< 1.5\,\text{s}$ — **not met** (`2.9`–`3.5\,\text{s}`) | `benchmarks/results/final1-m1-{requests,qutebrowser}.json` (Intel Core i5-1235U, 16 GB RAM) |
| **NFR-2** | Reproducibility | Bit-identical JSON graph hashes; locked `uv.lock` environments; deterministic statistics re-derivation | `tests/m1/test_golden.py`, `scripts/analyze_k3.py` (byte-identical `k3_stats.json`) |
| **NFR-3** | Isolation | Offline core execution, zero proprietary APIs; sandbox `--network none` with read-only source mount | `tests/m3/`, Form 13 disclosure |
| **NFR-4** | Token Accounting | Exact vLLM `/tokenize` budget enforcement; fail fast when `/tokenize` unreachable unless `--allow-tokenizer-fallback`; prefix-preserving KV reuse (stable `base_prompt`) | `tests/test_rebench_eval.py`, `benchmarks/eval/vllm.py` |
| **NFR-5** | Retrieval Quality | Requests E1 `File@1 >= 2/3`, `Func MRR >= 0.50`; 79-instance held-out SWE-bench Pro `File@10` | `0.70` / `0.512` (`final1-m2-e1.json`, both gates met); `0.785` held-out |
| **NFR-6** | Static Code Hygiene | `0` Ruff lint/format diagnostics; `0` Pyright errors across `src/`, `tests/`, `benchmarks/` | CI quality gates |
