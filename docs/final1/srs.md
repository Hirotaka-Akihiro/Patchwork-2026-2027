# Patchwork Software Requirements Specification (Final-1 Baseline)

| Field | Value |
|---|---|
| **Document ID** | PW-SRS |
| **Version** | 2.0 (Final-1 Core-Build Baseline; supersedes Mid-1 v0.1 archival snapshot in [`docs/mid1/srs.md`](../mid1/srs.md)) |
| **Date** | 2026-11-19 |
| **Authors** | M. Abdullah Ali (`23i-2523`), M. Abdullah Aamir (`23i-2538`), M. Ibrahim Kiani (`23i-2536`) |
| **Status** | Final-1 Review Baseline |

## Scope

Implemented in FYP-1 (Iteration 1 + Iteration 2): Python code property graphs (`M1` with C3 MRO resolution and unreadable-file `OSError` containment), four-channel RRF retrieval and token-bounded context assembly with injectable `token_counter` / vLLM `/tokenize` support (`M2`), invisible structure-backed `str_replace_editor` backend + guarded LibCST node transforms (`M3`) with CPython pre-write compile gate, LibCST sibling-scope-shift guard, and Dockerized `--network none` test sandbox (`patchwork-sandbox:final1`), unified CLI (`m1 build`, `m2 rank`, `m2 eval`, `m3 mutate`, `m3 edit`, `visualize`), interactive HTML visualizer, and sequential dual-tool (`bash` + `str_replace_editor`) 2×2 factorial evaluation harness (`benchmarks/`).

Scheduled for FYP-2: execution-guided traceback repair loop (`M4`), full `N=40` 8-arm `2^3` factorial study with GLMM/ANOVA analysis (`M5`), and thin MCP server adapter (`Final-2`). Live GitHub Issues govern open engineering tasks.

## Functional Requirements

Parent IDs preserve stable Mid-1 -> Final-1 traceability (`FR-1`..`FR-8`). Priority: `Must` = mandatory committed core; `Should` = committed target.

| ID | Required behavior | Priority | Final-1 verified evidence/status |
|---|---|---|---|
| FR-1.1 | Discover Python source; report and skip decoding, syntax, and inaccessible stat/read failures | Must | Implemented (`m1_graph/ingest.py`); decoding, syntax, and stat/read `OSError` / inaccessible symlink skip fixtures pass (`tests/m1/test_graph.py::test_ingest_skips_inaccessible_stat_and_read_oserror`) |
| FR-1.2 | Extract module/class/function/field records with unique IDs and locations | Must | Implemented (`m1_graph/builder.py`, `graph.py`); 1,273 current Requests nodes (`1,282` historical `m1-acceptance.json`) / 9,658 Qutebrowser nodes; external/module spans retain documented placeholders |
| FR-1.3 | Record `contains`/`defines`/`imports`/`calls`; validate endpoints; deduplicate structural edges | Must | Implemented (`m1_graph/graph.py`); graph validation and collision/merge tests pass (`tests/m1/`) |
| FR-1.4 | Record `resolved`/`ambiguous`/`unresolved` calls; preserve ambiguous candidates using C3 superclass linearization | Must | Implemented (`_c3_mro`, `_resolve_base_class`, `_methods_of`); builder, C3 diamond MRO, and cross-module lookup tests pass |
| FR-1.5 | Export reloadable JSON and deterministic SHA-256 graph hashes | Must | Implemented (`m1_graph/graph.py`); JSON round-trip and golden repeat-build determinism tests pass |
| FR-2.1 | Restrict retrieval candidates to non-test source functions/classes | Must | Implemented (`m2_retrieval/eval.py`); `\` and `/` path normalization and candidate exclusion tests pass |
| FR-2.2 | Map issue terms to weighted seeds after prose cleanup; report unmatched terms | Must | Implemented (`m2_retrieval/seeds.py`); BM25F-style field weighting + fenced-code System Info and URL stripping pass |
| FR-2.3 | Fuse lexical, graph (PPR), file, and explicit-mention ranks via RRF ($k=60$); deterministic ID tie-break | Must | Implemented (`m2_retrieval/rank.py`); NetworkX `pagerank` numerical parity and rank tests pass |
| FR-2.4 | Reject empty seeds and nonpositive result limits cleanly | Must | API precondition errors tested (`tests/m2/`); CLI containment covers positive `--top-k`, missing inputs, and malformed JSON (`tests/test_cli_errors.py`) |
| FR-2.5 | Report ten-issue E1 metrics/intervals and satisfy File@1 >= 2/3, func-MRR >= 0.50 | Must | `m2-e1.json`: File@1 = 0.70, func-MRR = 0.525, File@10 = 0.90, func@10 = 0.80; held-out `qutebrowser` (n=79): File@10 = 0.7848, func-MRR = 0.3936 |
| FR-3.1 | Pack ranked context under nonnegative integer token/node budgets including framing | Must | Implemented (`m2_retrieval/context.py`) with regex estimator and injected vLLM `/tokenize` exact token counter (R1 <=2,500 tokens measured 2,363–2,497 on 12 instances) |
| FR-3.2 | Include at least one labeled fix function in E1 assembled contexts | Should | Partial (8/10 in E1 `benchmarks/e1/` under 3,500 regex-token cap) |
| FR-3.3 | Maintain zero-drift byte/line/col span compatibility between Tree-sitter (M1) and LibCST (M3) | Must | Implemented (`col_to_byte`, `byte_to_col`, `refresh_definition_span`); ASCII, Unicode, CRLF, and BOM span round-trip tests pass (`tests/m2/test_f6_contract.py`, `tests/m3/test_transform.py`) |
| FR-4.1 | Execute structure-backed file edits (`str_replace_editor`) and node-level CST transforms (`transform.py`) | Must | Implemented: invisible `literal` vs `structured` `execute_editor_command` (`view`, `create`, `str_replace`, `insert` with unique indent rescue & sibling-scope guard) + 6 F6 LibCST ops |
| FR-4.2 | Reject syntactically invalid edits prior to touching disk | Must | Implemented (`compile_gate.py`: CPython `ast.parse` + `compile(..., "exec")`) rejecting broken syntax with line/col diagnostics before disk I/O |
| FR-4.3 | Persist accepted edits atomically preserving BOM/CRLF; verify patches in isolated Docker sandbox | Must | Implemented (`_io.py`, `m3_editing/sandbox/`); 14/14 M3 mutation adequacy tests and live `patchwork-sandbox:final1` tests pass |
| FR-5.1 | Parse runtime traceback frames and map innermost symbols to CPG nodes | Should | Planned FYP-2 (M4): read-only `Graph.node_at` span lookup exists; traceback parser not yet built |
| FR-5.2 | Execute bounded iterative repair (<= 3 retry iterations per issue, early exit on pass) | Should | Planned FYP-2 (M4) |
| FR-5.3 | Record per-attempt traceback outcomes, failure tags, tokens, and turns | Should | Planned FYP-2 (M4) |
| FR-6.1 | Independently toggle R, E, V interventions across matched factorial arms | Must | Partial (Final-1 complete): sequential 2×2 `(R, E)` parity harness implemented in `benchmarks/eval/`; full 2×2×2 `V` factor scheduled FYP-2 (M5) |
| FR-6.2 | Run benchmark issues in isolated containers under matched turn/token/time budgets | Must | Sequential SWE-bench Pro V2 Docker harness + host RPC `/pw` bridge verified (`dual-tool-v2`: `step_limit=45`, `wall_time_limit=1800`s, `max_tokens=16384`) on 12 instances × 4 arms = 48 rollouts (11/12 resolved per arm); N=40 study planned FYP-2 |
| FR-6.3 | Persist rollout configurations, patches, grader results, and resource telemetry | Must | JSON + trajectory checkpoint persistence + vLLM `/tokenize` & Prometheus `/metrics` delta logging implemented (`benchmarks/results/final1_dual_tool_factorial.json`); SQLite ledger planned FYP-2 |
| FR-7 | Provide unified CLI (`m1 build`, `m2 rank`, `m2 eval`, `m3 mutate`, `m3 edit`, `visualize`) with strict exit codes | Must | Implemented (`src/patchwork/cli.py`); exit-code 2 error containment, help, and visualizer export tests pass |
| FR-8 | Package with locked dependencies, strict linting/typing, and automated CI checks | Must | `pyproject.toml`, `uv.lock` (114 pkgs), `ruff check`, `ruff format --check`, `pyright` (+ `benchmarks`), `pytest` (`386 passed`), clean wheel build verified inside `patchwork-sandbox:final1` |

## Non-Functional Requirements

| ID | Requirement | Target / boundary | Final-1 measured verification |
|---|---|---|---|
| NFR-1 | Fast local static graph ingestion | Sub-second target on Requests reference snapshot | `m1-acceptance.json`: Requests `0.081s` build (`0.32s` CLI), Qutebrowser `0.907s` build (`2.129s` CLI); `1a90959` R=1 eval M1 wall `2.52s–5.30s` across larger repos incl. OpenLibrary |
| NFR-2 | Scale to multi-hundred-file Python repositories | Support at least 9,658 nodes / 41,720 edges / 419 files | Verified on `qutebrowser` (9,658 nodes, 41,720 edges) and OpenLibrary SWE-bench Pro V2 snapshots (7,307–7,462 nodes) |
| NFR-3 | Skip malformed/unreadable inputs cleanly without halting build | Decoding, syntax, and inaccessible stat/read `OSError` isolation | Tested in `tests/m1/test_graph.py` & `test_builder.py` (including unreadable WSL symlinks); arbitrary host hardware faults not exhaustively simulated |
| NFR-4 | Offline-capable local static pipeline + network-airgapped execution sandbox | No paid external APIs; `--network none` read-only container mount | M1/M2/M3 CLI & unit suites run completely offline; Docker sandbox enforces `--network none`, `--memory 4g`, `--cpus 2.0`, `/src_ro:ro` |
| NFR-5 | Statistical rigor with resampling intervals & mutation adequacy | E1 95% CIs (`n=1000` bootstrap); mutation-killing unit suites | `benchmarks/results/m2-e1.json` CIs verified; M1/M2/M3 mutation adequacy suites (`test_mutation_adequacy.py`) pass cleanly |
| NFR-6 | Zero-defect static checks & synchronized Form 13/handbook docs | 0 ruff errors, 0 pyright errors, 100% pytest pass, current disclosures | Verified on `feat/final1-docs-and-demo`: `ruff`, `pyright`, `pyright benchmarks`, `uv lock --check`, `386 pytest` |
