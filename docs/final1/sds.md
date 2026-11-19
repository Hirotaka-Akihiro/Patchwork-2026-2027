# Patchwork Software Design Specification (Final-1 Baseline)

| Field | Value |
|---|---|
| **Document ID** | PW-SDS |
| **Version** | 2.0 (Final-1 Core-Build Baseline; supersedes Mid-1 archival snapshot in [`docs/mid1/sds.md`](../mid1/sds.md)) |
| **Date** | 2026-11-19 |
| **Authors** | M. Abdullah Ali (`23i-2523`), M. Abdullah Aamir (`23i-2538`), M. Ibrahim Kiani (`23i-2536`) |
| **Status** | Final-1 Review Baseline |

Scope: implemented M1 (ingestion, Tree-sitter CPG, C3 superclass linearization, F6 span contracts), M2 (prose/fence/URL cleaning, seeded-PPR + 4-channel RRF, injectable `token_counter` / vLLM `/tokenize` context packer), M3 (invisible structure-backed `str_replace_editor` backend, 6 LibCST transforms, CPython compile gate, sibling-scope-shift guard, BOM/CRLF atomic I/O, Docker sandbox `patchwork-sandbox:final1`), unified CLI + HTML visualizer, and sequential 2×2 `(R, E)` evaluation harness (`dual-tool-v2`, `benchmarks/`). M4 and full N=40 M5 remain FYP-2 scope.

## 1. Architectural Component Map

| Component | Module paths | Responsibility |
|---|---|---|
| Ingestion & CPG builder (M1) | `src/patchwork/m1_graph/{ingest,builder,language,graph}.py` | Skip decoding/syntax/`OSError` failures cleanly; parse Python via Tree-sitter; extract module/class/function/field nodes; compute `_c3_mro`; classify calls (`resolved`/`ambiguous`/`unresolved`); validate, serialize JSON, and hash (`SHA-256`) |
| Retrieval & context packer (M2) | `src/patchwork/m2_retrieval/{seeds,rank,context,eval,metrics}.py` | Strip fenced code/URLs/paths from issues; score field-weighted seeds; run power-iteration PPR + 4-channel RRF ($k=60$); pack context under exact injected `/tokenize` or fallback token limits |
| Guarded editor & transforms (M3) | `src/patchwork/m3_editing/{editor,transform,compile_gate,_io}.py` | Expose `execute_editor_command` (`literal` vs `structured` modes with unique indent rescue, pre-write CPython `ast.parse` + `compile`, LibCST sibling-scope-shift verification, F6 `touched_nodes`/`post_nodes`); execute 6 exact-coordinate LibCST transforms (`mutate`) with atomic BOM/CRLF I/O |
| Isolated test sandbox (M3) | `src/patchwork/m3_editing/sandbox/{Dockerfile,image,outcome,run}.py` | Build `patchwork-sandbox:final1` (`python:3.12-slim` + `git`, `patch`, `patchwork` wheel, `pytest`); mount `/src_ro:ro`, copy into `/tmp/workspace` (`TMPDIR=/tmp`), run `--network none` bounded tests, classify `SandboxOutcome` |
| Dual-tool 2×2 harness | `benchmarks/{bridge,eval,mswea_bridge,m3_bridge,final1_eval,final1_demo}.py` | Sequential parity orchestrator (`dual-tool-v2`) running `bash` + `str_replace_editor` across `A1_react`, `A5_context`, `A3_edit`, `A7_patchwork`; host RPC edit worker (`EditWorker` <-> `/pw/editor_client.py`); offline reproducible Final-1 demo (`final1_demo.py`) |
| CLI & inspection | `src/patchwork/{cli,visualize,visualizer_template.html}` | Subcommands `m1 build`, `m2 rank`, `m2 eval`, `m3 mutate`, `m3 edit`, `visualize`; standalone interactive vis-network HTML export; strict exit-code `2` containment |

## 2. Module Data & Interface Contracts

- **CPG Graph & F6 Coordinate Contract (`M1 <-> M3`)**:
  - Nodes carry `id` (`path` for modules, `path#qualified_symbol` otherwise), `kind` (`module|class|function|field`), `Span` (`path`, `start_byte`, `end_byte`, 1-based `start_line`/`end_line`, 0-based `start_col`/`end_col`), and optional `source`/`docstring`.
  - Edges carry `(src, dst, kind)` across `contains`, `defines`, `imports`, and `calls`, with `CALLS` tagged as `resolved`, `ambiguous` (preserving non-empty `candidates`), or `unresolved`.
  - `[SDS-DECISION-F6]` M1 (`tree-sitter` UTF-8 bytes) and M3 (`libcst.metadata.PositionProvider` Unicode code-point columns) never share one mutable parse tree; they interoperate strictly through lossless offset translation (`col_to_byte`, `byte_to_col`) validated across ASCII, multi-byte Unicode, CRLF, and UTF-8 BOM fixtures, refreshing post-edit spans via `refresh_definition_span`.
- **Failure Containment Policy (`M1 ingest` & `CLI`)**:
  - Decoding (`UnicodeDecodeError`), parse failures (`SyntaxError`/missing syntax), and filesystem stat/read `OSError` (including inaccessible Windows/WSL LXSS symlinks or reparse points) emit `SkippedFile` records (`unreadable` / `decode-error` / `syntax-error`) without aborting repository builds.
  - CLI boundary errors emit concise single-line `error: ...` diagnostics on stderr and exit cleanly with code `2`.

## 3. Retrieval & Packing Design (`M2`)

- `prepare_retrieval_graph(graph)` filters out test trees (`\` and `/` normalized), module nodes, field nodes, and synthetic `<external>` nodes, building deduplicated symmetric adjacency lists over remaining structural edges.
- `map_seeds(graph, issue_text)` strips noisy fenced logs/System-Info blocks and URLs via `sanitize_issue_text`, weights matches across symbol identifier/path/signature/docstring fields (BM25F-inspired length scaling), and returns positive seeds + unmatched terms.
- `rank(graph, seeds, top_k=15)` runs Personalized PageRank in-repo (power iteration, $\alpha = 0.85$, L1 tolerance $< n \cdot 10^{-6}$, max $100$ iterations, returning dangling mass to personalization) and fuses four ranking channels (`lexical`, `graph`, `file_aggregate`, `explicit_mention`) using Reciprocal Rank Fusion ($\sum 1 / (60 + r_i)$) with node-ID tie-breaking. Zero external `networkx`/`scipy` dependency ships in the production wheel (verified instead via `tests/m2/test_networkx_parity.py`).
- `assemble_context` formats ranked definitions under configurable `(max_tokens, max_nodes)` ceilings using either regex estimation or an injected exact model tokenizer callback (`vLLM /tokenize`, clamped strictly under 2,500 tokens in `R=1` eval runs with 0 fallbacks).

## 4. Structure-Backed Editing & Sandbox Design (`M3`)

- **Invisible Parity Interface (`editor.py`)**: Both control (`literal`) and treatment (`structured`) expose the identical Anthropic/OpenHands `str_replace_editor` schema (`view`, `create`, `str_replace`, `insert`) and identical tool prompts with zero `patchwork` naming.
  - `literal` mode performs exact string replacement and atomic writes (matching SWE-agent/mini-swe-agent ACI semantics).
  - `structured` mode wraps Python edits invisibly with four deterministic guards:
    1. Exact match first; on miss, bounded unique indentation-normalized match rescue preserving ambient indentation.
    2. Independent pre-write CPython `ast.parse` + `compile(..., "exec")` gate returning compiler line/col + source context on failure without writing to disk.
    3. LibCST `MetadataWrapper` + `SiblingScopeGuard` verification confirming no untouched sibling function/class definition accidentally changes lexical enclosing parent scope (preventing silent dedent/indent nesting corruption).
    4. Exact F6 `touched_nodes` and `post_nodes` attribution with UTF-8 BOM and CRLF/LF preservation + atomic temporary-file swap write (`_io.py`).
- **Node-Level Surgery (`transform.py`)**: Targets LibCST nodes exclusively by F6 coordinates `(start_line, start_col, end_line, end_col)` via `PositionProvider` across 6 deterministic operations (`replace_node`, `replace_body`, `update_signature`, `insert_statement`, `remove_statement`, `rebind_attribute`) passed through the same compile gate and atomic I/O writer.
- **Containerized Sandbox (`sandbox/`)**: Runs pytest validation inside `patchwork-sandbox:final1` mounting the workspace read-only at `/src_ro:ro`, copying to container-local `/tmp/workspace` (avoiding host mutation and WSL2 9p `O_TMPFILE` errors), enforcing `--network none`, `--memory 4g`, `--cpus 2.0`, 45-min cap (`[SDS-DECISION-F2]`), and returning `SandboxOutcome` (`passed|failed|timeout|oom|crash|unavailable`).

## 5. Sequential Dual-Tool Factorial Harness (`benchmarks/`)

- `BRIDGE_CONTRACT_VERSION = "dual-tool-v2"` (`step_limit=45`, `wall_time_limit=1800`s, `max_tokens=16384`): runs all four `(R, E)` configurations (`A1_react`, `A5_context`, `A3_edit`, `A7_patchwork`) sequentially against local `qwen3.8-27b` (`vLLM`), capturing exact per-turn LiteLLM usage, `finish_reason=length` recovery telemetry, host RPC `/pw` editor counters (`view`, `create`, `str_replace`, `insert`, `indent_rescues`, `compile_gate_rejections`, `structural_rejections`, `errors`), vLLM `/tokenize` cache telemetry, and Prometheus `/metrics` deltas before grading via `grade_patch_v2` against official SWE-bench Pro V2 Docker images.
- Planned FYP-2 decisions preserved untouched: `[SDS-DECISION-F4]` GLMM random-intercept structure (repository-only vs issue+repository) will be frozen at M5 pre-registration alongside `M4` traceback repair (`V=1`) and `N=40` stratified sampling.
