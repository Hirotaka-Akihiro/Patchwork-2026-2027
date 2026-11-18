# Patchwork Software Requirements Specification

Version: 0.6; revised 19 November 2026. Status: technical draft; human acceptance pending.

## Scope

Implemented: Python code graphs (M1 with C3 MRO resolution), four-channel retrieval and token-budgeted context assembly with injectable `token_counter` / vLLM `/tokenize` support (M2), structure-backed `str_replace_editor` + guarded LibCST editing with CPython pre-write compile gate, LibCST sibling-scope-shift guard, and Dockerized test sandbox (`patchwork-sandbox:final1`) (M3), CLI (`m1 build`, `m2 rank`, `m2 eval`, `m3 mutate`, `m3 edit`, `visualize`), standalone HTML inspection, and sequential dual-tool (`bash` + `str_replace_editor`) 2x2 factorial evaluation harness (`benchmarks/`).
Planned: traceback-guided repair loop (M4), full N=40 factorial evaluation study (M5), and MCP server (Final-2).
No automated M4 repair loop is claimed. Live GitHub Issues govern task state; this file specifies behavior.

## Functional Requirements

Parent IDs retain traceability groups, not single module-sized requirements.
Must = mandatory; Should = committed target. Report Chapter 4 contains matching use-case tables.

| ID | Required behavior | Priority | Current evidence/status |
|---|---|---|---|
| FR-1.1 | Discover Python source; report and skip decoding/syntax/inaccessible-file failures | Must | Ingest/builder fixtures pass, including stat/read `OSError` and inaccessible symlink skips (`tests/m1/test_graph.py`) |
| FR-1.2 | Extract module/class/function/field records with unique IDs and locations | Must | Module/external locations are placeholders; Unicode translation unverified |
| FR-1.3 | Record contains/defines/imports/calls; validate endpoints; deduplicate structural edges | Must | Graph and merge tests pass |
| FR-1.4 | Record resolved/ambiguous/unresolved calls; preserve ambiguous candidates | Must | Implemented (`_c3_mro`, `_resolve_base_class`, `_methods_of`); builder, C3 MRO, and graph tests pass |
| FR-1.5 | Export reloadable JSON and repeatable graph hashes | Must | Round-trip/golden tests and current repeat builds pass |
| FR-2.1 | Restrict retrieval to non-test source functions/classes | Must | Preparation tests pass (`\_` and `/` normalized) |
| FR-2.2 | Map query terms to weighted seeds and report unmatched terms | Must | Seed tests pass (fenced-code System Info and URL stripping verified) |
| FR-2.3 | Fuse lexical, graph, file, mention ranks using RRF k=60; tie-break by ID | Must | Rank and numerical parity tests pass |
| FR-2.4 | Reject empty seeds and nonpositive result limits | Must | API errors tested; CLI containment incomplete |
| FR-2.5 | Report ten-issue E1 metrics/intervals and point gates File@1 >=2/3, function MRR >=0.50 | Must | Current 0.70 / 0.525; gates pass |
| FR-3.1 | Respect nonnegative integer token/node context limits, including framing | Should | `assemble_context` and `max_fitting_prefix` support regex estimation and injected vLLM `/tokenize` token counters; defaults 3500/15 (2500/15 in R=1 eval) |
| FR-3.2 | Include a labeled fix function in every E1 context | Should | Partial: 8/10 |
| FR-3.3 | Verify source-span compatibility with LibCST | Should | ASCII, Unicode, CRLF, and BOM span round-trip tests pass (`tests/m2/test_f6_contract.py`, `tests/m3/test_transform.py`, `tests/m3/test_editor.py`) |
| FR-4.1 | Select and transform code nodes in memory and execute structure-backed file edits | Must | Implemented (`m3_editing/transform.py` 6 LibCST ops + `m3_editing/editor.py` `str_replace_editor` backend: `view`, `create`, `str_replace`, `insert` with indentation rescue and sibling-scope guard) |
| FR-4.2 | Reject invalid edits with parse/compile checks before writes | Must | Implemented (`m3_editing/compile_gate.py`): independent CPython `ast.parse` + `compile` gate rejects invalid Python before any disk write |
| FR-4.3 | Write accepted edits; preserve original on rejection | Must | Implemented (`mutate(..., write=True)`, `execute_editor_command(..., write=True)`, `m3_editing/sandbox/`): atomic gate preserves original bytes, BOM/CRLF, and runs isolated Docker verification (`patchwork-sandbox:final1`) |
| FR-5.1 | Parse traceback frames and locate innermost symbols | Should | Planned M4; only graph lookup exists |
| FR-5.2 | Stop on success or after at most three repair attempts | Should | Planned M4 |
| FR-5.3 | Record attempt outcomes/failure tags/tokens/turns | Should | Planned M4 |
| FR-6.1 | Independently toggle retrieval/editing/repair in factorial configurations | Must | Partial: sequential 2x2 `(R, E)` dual-tool harness implemented in `benchmarks/eval/`; full M5 V-factor planned |
| FR-6.2 | Run benchmark issues in isolated containers under matched budgets | Must | Sequential SWE-bench Pro V2 Docker harness + host RPC bridge (`dual-tool-v2`, `step_limit=45`, `max_tokens=16384`) verified on 12 instances × 4 arms = 48 rollouts (`11/12` per arm); full N=40 study planned |
| FR-6.3 | Persist configuration/outcomes/resource use for planned rollouts | Must | JSON/checkpoint persistence + exact vLLM `/tokenize` & `/metrics` deltas recorded (`benchmarks/results/final1_dual_tool_factorial.json`); SQLite DB planned M5 |
| FR-7 | Unified CLI, help/version, exports, clear input errors | Must | Implemented (`m1 build`, `m2 rank`, `m2 eval`, `m3 mutate`, `m3 edit`, `visualize`); error containment and round-trip tests pass (`tests/test_cli_errors.py`, `tests/m3/test_cli_mutate.py`) |
| FR-8 | Installable package, locked dependencies, automated checks | Should | Locked checks (`ruff`, `pyright`, `pytest`) and clean wheel installation (`pip install . pytest`, `patchwork --help`) verified inside `patchwork-sandbox:final1` |

## Non-Functional Requirements

| ID | Requirement | Current assessment |
|---|---|---|
| NFR-1 | Single graph build <1 s per reference corpus | Mixed timings; current Requests 1.128 s, earlier 1.55 s and sub-second records; not consistently established |
| NFR-2 | Support at least 9658 nodes / 41720 edges / 419 files | Recorded qutebrowser acceptance scale; no claim beyond measured scale |
| NFR-3 | Report/skip malformed source without losing valid files | Decoding/syntax/stat-and-read `OSError` fixtures pass (`tests/m1/test_graph.py`); not all host/OS I/O fault modes exhausted |
| NFR-4 | Local static analysis/retrieval without inference API; protect source exports | Implemented local pipeline and M3 `--network none` read-only mount sandbox (`tests/m3/test_sandbox.py`); M5 rollout harness planned |
| NFR-5 | E1 estimates with 95% File@1/MRR intervals, 1000 resamples | Reproduced; held-out descriptive metrics remain separate |
| NFR-6 | Clean lint/format/type/tests and current disclosures | Current quality artifact; signatures and ownership confirmation pending |

## Evaluation Boundaries

E1 uses ten Requests issues on a shared post-fix graph; File@10 considers ten nodes and MRR is truncated at 15.
Held-out localization uses pre-fix issue-specific graphs, distinct-file ranking and full eligible-function ranks: 79 qutebrowser instances; no repair outcomes.
Default context size uses regex token estimates, not model-tokenizer measurements. Prefix truncation does not preserve Python syntax.
The eight-arm, 40-issue factorial study is planned, not the recorded held-out run.

## Deployment Assumptions

Python >=3.12 and locked dependencies are required. Analysis runs offline after installation.
RTX 3090/24 GB and a 45-minute rollout timeout remain proposed constraints. The proposal's 245K-token single inference window is a provisional planning assumption, not an established requirement or measured capacity. The pilot will determine the model, usable window, and component budgets from measured memory use and execution limits, then fix them across study configurations. The window includes instructions, retrieved code, conversation, and generated tokens. Current retrieval uses 3,500 estimated tokens; this is distinct from cumulative rollout token usage and does not establish inference feasibility.
