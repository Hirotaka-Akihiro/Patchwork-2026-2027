# Patchwork Software Design Specification

Revised 19 November 2026. Scope: implemented M1/M2 (with C3 MRO and injectable token counters), M3 (invisible structure-backed `str_replace_editor` backend, LibCST transforms, compile gate, Dockerized test sandbox), and sequential `bash` + `str_replace_editor` 2x2 factorial evaluation harness (`dual-tool-v2`, `benchmarks/`), with M4/full N=40 M5 planned.
Requirements are in `srs.md`; task state belongs to live GitHub Issues.

## Implemented Components

| Component | Code | Responsibility |
|---|---|---|
| Ingestion / builder | src/patchwork/m1_graph/{ingest,builder,language}.py | Read supported files, parse with Tree-sitter, extract entities, C3 MRO base resolution, and resolve relationships |
| Graph records | src/patchwork/m1_graph/graph.py | Validate IDs/endpoints/calls, locate spans, serialize and hash |
| Seed mapper | src/patchwork/m2_retrieval/seeds.py | Clean issue prose/fences/URLs and compute field-weighted matches; report unmatched terms |
| Ranker | src/patchwork/m2_retrieval/rank.py | Symmetric retained-edge PPR plus four-channel RRF |
| Context packer | src/patchwork/m2_retrieval/context.py | Pack ranked source under configurable token/node limits with injectable `token_counter` (vLLM `/tokenize` or regex fallback) |
| Evaluation clients | m2_retrieval/eval.py and evalcorpus/ | E1 diagnostic versus separate pre-fix held-out localization |
| Structure-backed editor & transforms | src/patchwork/m3_editing/{editor,transform,compile_gate,_io}.py | `execute_editor_command` (`literal` vs `structured` modes with indent rescue, CPython compile gate, LibCST sibling-scope guard), 6 LibCST edit ops, atomic BOM/CRLF I/O |
| Dockerized test sandbox | src/patchwork/m3_editing/sandbox/{Dockerfile,image.py,outcome.py,run.py} | Build `patchwork-sandbox:final1` and run `--network none`, read-only mounted test suites with patch application |
| Evaluation harness & bridge | benchmarks/{bridge,eval,mswea_bridge,m3_bridge,final1_eval}.py | Matched sequential 2x2 factorial runner with identical `bash` + `str_replace_editor` contracts across `literal` (`E=0`) and `structured` (`E=1`) arms |
| CLI / inspection | src/patchwork/cli.py, visualize.py, visualizer_template.html | Commands (`m1 build`, `m2 rank`, `m2 eval`, `m3 mutate`, `m3 edit`, `visualize`) and standalone HTML export |

The component figure groups seed mapping, ranking and packing as a retrieval workflow; they are Python functions, not a separate deployed service or interface classes.
Clients coordinate `prepare_retrieval_graph(graph)`, `map_seeds(graph, issue_text)`, `rank(graph, seeds, top_k=15)`, and optional `assemble_context(graph, ranked, max_tokens=3500, max_nodes=15)`.
The ranking CLI does not automatically pack context. Visualization computes Python query scenarios at export time; the HTML displays these precomputed results.
In the implemented use-case view, evaluation includes retrieval. The Python client separately requests retrieval or assembly from an available ranking. Graph availability is a precondition, not an include that rebuilds every query. Actor associations and the required evaluation/retrieval include are shown; optional context composition is explained in prose rather than a crossing extension arrow.

## Graph Data Design

- Node: ID, kind, Span, optional source/docstring. Kinds: module/class/function/field. Module IDs are paths; other identities normally use path#qualified-symbol.
- Span: path, start/end bytes, one-based lines, zero-based columns. Module line ranges remain 1--1; synthetic external nodes use placeholder paths/coordinates. ASCII, Unicode, CRLF, and BOM definition/statement span translation round-trips pass between M1 and LibCST (`tests/m2/test_f6_contract.py`, `tests/m3/test_transform.py`).
- Edge: source/target IDs, kind, optional resolution and candidate tuple. Kinds: contains/calls/imports/defines.
- CALLS requires resolved/ambiguous/unresolved; external placeholders are not a fourth enum value. Ambiguous calls require candidates.
- CONTAINS represents nested classes/functions; DEFINES links class fields. Structural duplicates are removed; repeated import/call sites may remain.
- Graph.node_at returns a list of every enclosing node, smallest span first.
- Nodes/edges can be reused by a prepared graph. No exclusive composition lifecycle is implied.
- Graph JSON is implemented persistence; a rollout SQLite database is planned M5 work.

RankedNode stores ID, fused score, and one-based position. ContextNode is a selected-source record, not the graph Node.
AssembledContext stores ContextNode records, rendered text, total estimate and dropped count. Fifteen is a configurable node default, not a fixed data-model multiplicity.

## Retrieval Decisions

Preparation excludes test-tree, module, field and synthetic external nodes; all edges whose endpoints remain contribute to deduplicated bidirectional adjacency.
Lexical scoring uses field-weighted TF-IDF with BM25F-inspired prose-length normalization; it is not a complete standard BM25 scorer.
PPR uses normalized positive seeds, damping 0.85, convergence total absolute change < n*1e-6, maximum 100 iterations; dangling mass returns through personalization.
RRF combines lexical, graph, aggregate-file and explicit-mention positions using sum 1/(60+rank). Missing entries contribute zero; final ties use node ID.
File evidence is the sum of seed weights per path, inherited by its eligible nodes, not directory-distance proximity.
The report's bibliography/verification register records the existing algorithm references; these implementation details do not establish comparative superiority.

## Packing and Failure Behavior

The estimator counts regex word-like units and individual non-whitespace symbols, not a model tokenizer.
Fitting blocks retain source/framing. An oversized first block may be text-prefix-truncated and marked; later oversized blocks are skipped. A fallback is itself clamped.
The estimate stays within nonnegative integer limits; invalid negative budgets are not uniformly rejected. Truncated Python is not guaranteed syntactically valid.
Decoding, syntax, and stat/read `OSError` failures (including inaccessible host symlinks/reparse points) are reported as skipped files (`SkippedFile`) without halting ingestion. Tested missing paths exit 2. Empty seeds, malformed JSON, and other errors are not universally contained by the CLI.

## Evaluation Contracts

E1: ten Requests issues, one supplied post-fix graph, top-15 ranking; File@10 counts nodes, not distinct files. File@1/MRR have 1000-resample intervals; point gates are >=2/3 and >=0.50.
Held-out: pre-fix source per issue; distinct-file/full-function ranks; 79 qutebrowser instances in stored results. This is descriptive localization, not repair or factorial evidence.
Current context fix inclusion is 8/10, so FR-3 is partial. Current graph counts/E1 reproduce stored values; call-resolution metadata has changed with builder fixes, so current graph hashes must not be asserted equal to historical hashes.

## Editing and Sandbox Decisions (M3)

`patchwork.m3_editing.editor.execute_editor_command` implements the standard Anthropic/OpenHands `str_replace_editor` surface (`view`, `create`, `str_replace`, `insert`) across two parity-isolated modes: `literal` (`E=0` exact string operations) and `structured` (`E=1`, invisible CodeStruct/SWE-agent backend for Python files pairing indentation-normalized unique matching with pre-write CPython compilation, LibCST sibling-definition scope-shift verification, F6 `touched_nodes`/`post_nodes` attribution, BOM/CRLF preservation, and atomic writes).
`patchwork.m3_editing.transform.mutate` targets nodes strictly by exact F6 `(start_line, start_col, end_line, end_col)` against `libcst.metadata.PositionProvider` (never falling back to name lookup) and executes six node-level edit operations (`replace_node`, `replace_body`, `update_signature`, `insert_statement`, `remove_statement`, `rebind_attribute`) via identity-keyed CST transforms.
Every candidate passes `compile_gate` (independent CPython `ast.parse` + `compile(..., "exec")`) before any disk write; rejected candidates leave disk bytes untouched and return `applied=False`, `changed=False`. Accepted transforms refresh `EditResult.post_span` via the M1 tree-sitter span extractor (`refresh_definition_span`) or LibCST `PositionProvider`.
`run_sandbox` executes candidate patches in `patchwork-sandbox:final1` (`python:3.12-slim` with `git`, `patch`, and the `patchwork` wheel + `pytest`) mounting the host workspace read-only at `/src_ro:ro`, copying into container-local `/tmp/workspace` (with `TMPDIR=/tmp` to avoid 9p `O_TMPFILE` errors), disabling networking (`--network none`), bounding memory/CPU/timeout, and returning structured `SandboxOutcome` classifications (`passed`, `failed`, `timeout`, `oom`, `crash`, `unavailable`).

In the `benchmarks/` factorial evaluation harness (`BRIDGE_CONTRACT_VERSION = "dual-tool-v2"`, `step_limit=45`, `wall_time_limit=1800` s, `max_tokens=16384`), both `E=0` and `E=1` arms expose identical tool schemas (`bash` + `str_replace_editor`), identical prompts with zero `patchwork` branding, and identical host RPC transport (`benchmarks/bridge/worker.py` <-> `/pw/editor_client.py`), varying only the `literal` vs `structured` backend flag. Sequential vLLM `/tokenize` exact token counting and Prometheus `/metrics` before/after snapshots replace heuristic character estimates and concurrent schedulers. Across 12 cached SWE-bench Pro V2 instances × 4 arms (48 sequential rollouts on `qwen3.8-27b`, `benchmarks/results/final1_dual_tool_factorial.json`), all four arms resolved 11/12 (0.9167) with zero `str_replace_editor` errors or structural/compile-gate rejections (`A7_patchwork` lowest reasoning/completion tokens and fastest mean wall time at 240.159 s vs `A3_edit` 352.393 s).

## Planned Agent Architecture

M5 configures independent retrieval/editing/repair toggles and records matched-budget rollouts. An LLM agent proposes patches; enabled M3 guards validate before writing; isolated tests return outcomes. Enabled M4 uses mapped failure context for at most three repair attempts.
No unconditional include chain forces these interventions in every factorial arm.
Guard rejection returns diagnostics without changing source. Tests return terminal results on success, when repair is disabled, or when its retry budget is exhausted; otherwise failure feedback returns to the agent.
Proposed scale is 40 issues * 8 configurations = 320 rollouts. Timeout remains 45 minutes per rollout; RTX 3090/24 GB requires feasibility checks. The proposal's 245K-token single inference window is a provisional assumption, not measured capacity or an established requirement. The pilot will determine the model, usable window, and component budgets from memory/execution measurements and fix them across configurations. The window includes instructions, retrieved code, conversation, and generated tokens; the current 3,500 estimated retrieval tokens do not establish inference feasibility and are not cumulative rollout usage.
SDS-DECISION-F4 remains deferred: the GLMM random-intercept structure is to be fixed in the M5 preregistration, not assumed issue-only.
The shared node-ID/span design is a translation contract between Tree-sitter and LibCST, not one shared parse tree or a guarantee that edited spans never need refreshing.

## Retained Architectural Decisions

- SDS-DECISION-F2: use one 45-minute per-rollout timeout across planned M5 arms,
  so unequal execution caps do not confound comparison. This is a planned limit,
  not an implemented sandbox result.
- SDS-DECISION-F4: freeze the GLMM intercept structure during M5 preregistration;
  the bounded candidates remain repository-only versus issue-plus-repository.
  Do not select an outcome-favorable structure after full-study results exist.
- SDS-DECISION-F6: share node identities and translated source locations between
  Tree-sitter analysis and LibCST editing, not a single common parse tree.
  Edits reparse and refresh `EditResult.post_span` via the M1 span extractor
  (definitions) or LibCST `PositionProvider` (statements); Unicode, CRLF, and
  BOM coordinate correctness are verified in `tests/m3/test_transform.py`.

## Diagram Sources and Traceability

Report Chapter 5 contains implemented/planned components, a conceptual domain model, stored-record associations, data flow and an activity workflow.
Appendix E separates build, retrieval/context, and E1 sequences.
Chapter 6's pricing example is executed by `report/evidence/capture_teacher_review.py`; graph/rank/context outputs are stored together.
`report/evidence/capture_explanations.py` inspects the actual rank-return frame to capture all four channel positions, verifies their sum against public scores, and records source versus placeholder call targets. Chapter 6 presents seed mapping, ranking, and packing as ruled, numbered algorithms; actual Python/CLI/output listings remain separate.
Editable PlantUML sources and rendering instructions are in `report/diagrams/`; validation and tool disclosures accompany them.
The use-case and domain figures use corresponding Graphviz DOT files for fixed
node positions. The use-case boundary and actor glyph are explicit SVG elements;
all semantic links remain checked against the PlantUML models. Three actual
source/command/output examples use ruled, numbered listings, while the API
pipeline and three M2 algorithms use ruled algorithm environments.

The cross-file illustration in `report/evidence/graph-only-example.json` is
executed by `capture_graph_example.py`: only `store.py#checkout` is a lexical
seed; its resolved call propagates positive PageRank mass to
`arithmetic.py#amount`, which has no lexical, file, or mention contribution.
It illustrates graph propagation, not comparative localization improvement.
A lexical-only/full-fusion/no-graph ablation remains planned, using matched
inputs, graphs, eligibility, and cutoffs with paired per-issue reporting.
