# Patchwork — Software Design Specification (SDS)

| | |
|---|---|
| **Version** | 0.1 |
| **Date** | 2026-09-26 |
| **Authors** | FYP group (23i-2523, 23i-2538, 23i-2536) |
| **Status** | DRAFT-for-Mid-1 |

> Source-of-truth basis: `docs/mid1/srs.md` (v0.1, same date) for the FR/NFR set;
> the implemented M1 code (`src/patchwork/m1_graph/`, tag `m1-complete`);
> `docs/archive/pipeline_overview.md` (historical narrative); `docs/mid1/form13-disclosure.md` (categories);
> `docs/systematic_literature_review_2026.md` (alternatives rationale);
> `scratch/issues/roadmap.md` (internal engineering/specification notes F1–F7, tracked since 2026-09-26; committee defense feedback is recorded separately in `docs/mid1/panel-actions.md`, Form-10 register P1–P3).
> Where this document and the SRS conflict, the SRS wins (roadmap hierarchy).

## 1. Scope & design intent

This SDS baselines the **design** of the system the SRS specifies: the
component decomposition, the data (graph) design, the external interfaces,
the failure-handling policy, the deployment topology, and the
alternatives-and-rationale record. It is a *design* document, not a
requirements document — every requirement it references is cited by FR/NFR
ID from `docs/mid1/srs.md`.

The single load-bearing design decision (SLR §6, §7 takeaway 7) is that
**one shared node-ID / span substrate** is used across M1 (read) and M3
(write), so that a node retrieved by M2 can be edited by M3 and re-located
by M4 without any re-parsing or ID re-mapping. Everything below is
organized around that substrate.

## 2. Components

### 2.1 M1 — code graph construction (`src/patchwork/m1_graph/`) — implemented

| Module | One-liner |
|---|---|
| `language.py` | Grammar registry: maps a file extension to a registered language and returns a tree-sitter `Parser` for it (v1: `python` via `tree-sitter-python`; the registry interface admits more languages for SWE-bench Pro later). |
| `ingest.py` | Source-tree ingestion: walks the tree, filters by registered extension, reads with an encoding-tolerant ladder (utf-8 → utf-8-sig → utf-16); undecodable files are reported in `IngestResult.skipped`, never raised. |
| `builder.py` | Scope-aware CST→graph builder: emits module/class/function/field nodes and contains/defines/imports/calls edges; resolves every call through a lexical scope chain (nested fn → enclosing fn → class via MRO-lite → module → import binding → repo-global) and classifies each `calls` edge as resolved / ambiguous / unresolved. No call edge is ever dropped. |
| `graph.py` | Typed property-graph model: `Node`/`Edge`/`Span` dataclasses, `Graph` container with invariant checks, `node_at(path, line)` lookup, and deterministic serialization (sorted-key canonical JSON + sha256 content hash). |

Public API (from `m1_graph/__init__.py`): `build_graph(root) -> Graph`,
`build_report(root) -> BuildReport`, plus the model types
(`Node`, `Edge`, `Span`, `Graph`, `NodeKind`, `EdgeKind`,
`CallResolution`, `GraphError`) and the ingest/language helpers.

### 2.2 M2 — retrieval & context assembly (`src/patchwork/m2_retrieval/`) — implemented

Implemented:
- **seed mapping** — issue terms, explicit identifiers, source bodies, and file
  evidence → weighted node seeds; unresolved meaningful terms are reported.
- **PPR ranking** — deterministic bidirectional Personalized PageRank blended
  with lexical, one-hop, and file-level evidence.
- **E1 evaluation** — ten upstream-verified issues, retrieval metrics, and
  deterministic bootstrap confidence intervals.

- **F6 span-translation contract test** — node IDs/spans ↔ LibCST
  positions, no drift. Implemented in `tests/m2/test_f6_contract.py`
  (7 tests: zero coordinate drift, byte-segment equivalence, decorated
  function span exclusion, multiline signature span, nested method
  containment, docstring capture).

- **context assembly** (`context.py`) — packs the top-ranked nodes
  (`TARGET_MAX_NODES` = 15) into a budget-bounded context
  (`DEFAULT_MAX_TOKENS` = 3500 tokens), stated as a sub-allocation of the
  245K run budget (FR-3).

**BM25F field-length normalization** (in `seeds.py`): Each node's prose
zones (docstring, source body) are length-normalized using the BM25F
per-field penalty (Robertson, Zaragoza & Taylor, CIKM 2004):

$\text{tf}_{f}(t, d) \cdot \frac{1}{1 + b_f \left(\frac{|d_f|}{\text{avglen}_f} - 1\right)}$

where $b_f$ is the per-field saturation parameter and $\text{avglen}_f$
is the corpus-average token count for field $f$. This prevents a giant
node (e.g. a 141-token docstring) from dominating the lexical channel
solely by volume, while preserving the signal of genuinely relevant
terms. The implementation uses two fields (docstring, source) with
corpus-average lengths computed at seed-map time.

**Citation:** Robertson, S., Zaragoza, H., & Taylor, M. (2004). "Simple
BM25 extension to multiple weighted fields". In *Proceedings of the 13th ACM
International Conference on Information and Knowledge Management (CIKM '04)*,
pp. 42–49. DOI: `10.1145/1031171.1031181`.

### 2.3 M3–M5 — planned (not yet created)

- **M3** `m3_editing/` — node-level LibCST edits (insert/replace/delete an
  actual AST node) with a mandatory compile/parse gate before any write
  (FR-4).
- **M4** `m4_repair/` — pytest-traceback → graph-node mapping via
  `Graph.node_at`, bounded ≤3 repair loops, telemetry to the results DB
  (FR-5).
- **M5** `m5_harness/` — 2³ factorial harness, Docker isolation, SQLite
  results DB, pre-registered GLMM/ANOVA (FR-6).

## 3. Data design

### 3.1 Graph schema

**Node kinds** (`NodeKind`): `module`, `class`, `function`, `field`.
Node IDs are repo-relative, dotted, stable: `path#symbol`
(e.g. `src/requests/exceptions.py#JSONDecodeError.__reduce__`). A module
node's ID is its path.

**Edge kinds** (`EdgeKind`): `contains` (structural nesting), `defines`
(class → field), `imports` (module → module), `calls` (caller → callee).

**Call resolution** (`CallResolution`) — every `calls` edge carries a
non-null status (invariant enforced in `Graph.add_edge`):

| Status | Meaning | `candidates` |
|---|---|---|
| `resolved` | exactly one repo target | empty |
| `ambiguous` | several repo candidates | non-empty tuple of candidate node IDs (invariant: ≥1) |
| `unresolved` | external / builtin | empty; edge points to a synthetic `<external>#<name>` node |

No call edge is silently dropped (FR-1).

### 3.2 Spans — the shared M1/M3/M4 substrate

`Span` carries **both** byte offsets and 1-based line / 0-based column
coordinates over a repo-relative path. This dual representation is the
F6 resolution:

- **F6 (LibCST mapping, M3):** the line:col coordinates match LibCST
  `Point` exactly, so a node's span maps directly to a LibCST position
  with no re-parse. M3 edits target the node by this span; the F6
  contract test (M2) asserts span ↔ LibCST position with zero drift.
- **M4 (traceback reservation):** `Graph.node_at(path, line)` returns every
  node whose span contains the line, most-specific (smallest span) first,
  so a traceback frame `(path, line)` maps to the innermost symbol. This
  is the reserved hook M4 uses to re-locate a failing frame on the *same*
  graph M1 built.

### 3.3 Deterministic serialization

`Graph.to_json()` emits canonical JSON (sorted keys, fixed separators,
`ensure_ascii`); `Graph.sha256()` hashes it. Two builds of the same tree
produce identical hashes (FR-1, NFR-2). This is what makes the graph a
stable, diffable, cacheable artifact across the 8 M5 arms.

## 4. Interfaces

### 4.1 CLI (as implemented, FR-7)

Single entry point `patchwork` (console script → `patchwork.cli:app`).

```
patchwork --version
patchwork m1 build <root> [--out graph.json] [--report report.json]
patchwork m1 rank            # stub: "not implemented"
patchwork m2 rank <issue-file> --graph graph.json [--top-k 15]
patchwork m2 eval --graph graph.json --e1 benchmarks/e1 [--out results.json]
```

- `m1 build` ingests `<root>`, builds the graph, and prints file/node/edge
  counts, the resolution histogram, and wall time; `--out` / `--report`
  write the graph and build report as JSON. Exit 0 on success; exit 2 if
  `<root>` is not a directory.
- `m2 rank` and `m2 eval` share the same graph filtering and ranking semantics.
  `m1 rank` remains an explicit unimplemented stub.

### 4.2 Programmatic API

`build_graph(root) -> Graph`, `build_report(root) -> BuildReport`,
`Graph.node_at(path, line) -> list[Node]`, `Graph.to_dict()/to_json()/sha256()`.
M2–M5 consume these; no module re-parses source independently.

### 4.3 MCP server (Final-2)

At Final-2 the same operations are exposed as an MCP server so an LLM
coding agent can call `m1 build` / `m2 rank` as tools (SRS scope,
roadmap Final-2). Design: a thin adapter over the same `app()`/API
functions — no logic duplication.

## 5. Failure handling

**Policy: two-pass, skip-and-report, never raise.**

1. **Ingest pass** (`ingest.py`): a file that cannot be decoded by the
   encoding ladder is recorded as `SkippedFile(path, "undecodable")` and
   excluded; the build continues.
2. **Parse pass** (`builder.py`): a file whose tree-sitter parse has
   `root_node.has_error` is recorded in `BuildReport.files_skipped`
   (`(path, "syntax-error")`) and excluded; the build continues.

The build report (`BuildReport`) is the single source of truth for what
was skipped and why (`files_skipped`, `unresolved_imports`, `resolution`
histogram, `timings`). This satisfies NFR-3 (zero crashes on bad input;
all skips reported) and is the documented failure/edge case for Mid-1.
Acceptance evidence: both corpora built with 0 skipped, 0 crashes
(`scratch/m1_acceptance.json`).

## 6. Deployment topology

See `docs/mid1/deployment.md`. Summary: pip-installable CLI now; Docker-based
first deployment at Final-1 (M1–M3 on a held-out SWE-bench-Pro instance);
MCP server at Final-2.

## 7. Alternatives & rationale

### 7.1 tree-sitter vs LibCST for M1 (the F6 decision)

**Chosen: tree-sitter for M1 (read), LibCST for M3 (write), joined by the
shared node-ID/span substrate.**

- **tree-sitter** is *read-optimized*: it parses incrementally, is
  error-tolerant (a bad file yields a partial tree with `has_error`
  rather than a crash — exactly the NFR-3 skip-and-report policy), and is
  fast (corpus-b, 419 files, in 0.907 s, NFR-1). It is the right tool for
  the *read* side (M1 build, M2 rank, M4 frame lookup).
- **LibCST** is *write-optimized*: it is a concrete syntax tree that
  round-trips source exactly (formatting/whitespace preserved) and supports
  node-level insert/replace/delete — the right tool for the *write* side
  (M3 edits + compile gate).
- The SLR's "one shared parse-tree M1+M3" takeaway is **corrected** here:
  we do *not* use one parser for both. We use **one shared node-ID/span
  substrate** (the `path#symbol` ID + dual byte/line:col span) with a
  **translation layer** (F6) between tree-sitter coordinates and LibCST
  `Point`. This keeps each parser in its strength while guaranteeing a
  node retrieved by M2 is the same node M3 edits and M4 re-locates.
- **Rejected alternative:** a single LibCST parse for both read and write.
  Rejected because LibCST is not error-tolerant the way tree-sitter is
  (a syntax error aborts the parse, breaking the skip-and-report policy
  and NFR-3) and is slower for whole-repo reads.

### 7.2 Multi-Channel Reciprocal Rank Fusion (RRF), Verified In-Repo PPR & Query Normalization

**Chosen: Scale-Free 4-Evidence Reciprocal Rank Fusion (k=60).** Rather than
linearly summing heterogeneous score scales with fragile magic multipliers, the
retrieval subsystem employs Reciprocal Rank Fusion (RRF) across four evidence
channels:

$$\text{RRF}(d) = \sum_{c \in \{\text{lex}, \text{struct}, \text{file}, \text{mention}\}} \frac{\mathbb{I}(d \in c)}{k + r_c(d)} \quad (k = 60)$$

1. **$R_{\text{lex}}$ (Lexical TF-IDF)**: Term-specificity weighting per Spärck Jones (1972, DOI `10.1108/eb026526`), with the smoothed IDF form $\ln(1+N/(\text{df}+1))$ used as the Lucene default, over symbol names, qualified names, docstrings, and function body tokens.
2. **$R_{\text{struct}}$ (Personalized PageRank)**: Structural mass propagation based on Haveliwala (2003) and Brin & Page (1998) over a symmetrized adjacency built from *every* M1 edge — both directions of each calls / contains / defines / imports relationship (`rank.py:165–180` `\_build_adjacency`) — using the lexical seed scores as the teleport vector ($\alpha=0.85, \text{tol}=10^{-6}, \text{max\_iter}=100$).
3. **$R_{\text{file}}$ (File Context)**: Aggregated file-level evidence inherited by member AST nodes.
4. **$R_{\text{mention}}$ (Explicit Mentions)**: Binary channel ranking nodes directly matching explicit code identifiers or module paths in the issue description.

**Channel Dimensionality & Correlation Analysis:** While four evidence sources
are ingested, empirical analysis confirms they are not strictly orthogonal:
$R_{\text{struct}}$ structurally diffuses $R_{\text{lex}}$, $R_{\text{file}}$
projects $R_{\text{lex}}$ across modules, and $R_{\text{mention}}$ overlaps
$R_{\text{lex}}$. RRF is mathematically suited to this partially correlated
subspace because rank-based reciprocal penalties $\frac{1}{k + r}$ decay
smoothly, preventing correlated evidence from producing degenerate runaway
scores.

**Query Boilerplate Normalization (`sanitize_issue_text`):** Issue descriptions
frequently contain diagnostic noise (e.g., `python -m requests.help` dumps, JSON
environment blocks, traceback headers). Unsanitized, these tokens create false
lexical attractors (e.g., pulling Content-Length issues toward `help.py`). A
purely structural, weight-free text normalization removes system-info sections,
traceback headers, and diagnostic command lines prior to tokenization, eliminating
attractor noise without parameter tuning.

**Verified Literature Citations:**
* Cormack, G. V., Clarke, C. L. A., & Büttcher, S. (2009). "Reciprocal rank fusion outperforms condorcet and individual rank learning methods". In *SIGIR '09*, pp. 758–759. DOI: `10.1145/1571941.1572114`.
* Haveliwala, T. H. (2003). "Topic-sensitive PageRank: A context-sensitive ranking algorithm for Web search". *IEEE TKDE*, 15(4), 784–796. DOI: `10.1109/TKDE.2003.1208999`.
* Brin, S., & Page, L. (1998). "The anatomy of a large-scale hypertextual Web search engine". *Comput. Networks ISDN Syst.*, 30(1–7), 107–117. DOI: `10.1016/S0169-7552(98)00110-X`.
* Spärck Jones, K. (1972). "A statistical interpretation of term specificity and its application in retrieval". *Journal of Documentation*, 28(1), 11–21. DOI: `10.1108/eb026526`.

**NetworkX Dev Parity Gate:** The in-repo power-iteration loop is verified by an
automated parity check (`tests/m2/test_networkx_parity.py`) asserting equivalence
with `networkx.pagerank` within $\epsilon = 10^{-4}$ tolerance. `networkx` and
`scipy` are declared exclusively in `[project.optional-dependencies] dev` to keep
the production runtime wheel dependency-free and lightweight.

## 8. Security

AS-IS security properties of the implemented system (NFR-4), each anchored
to the code that provides it. This section records what the implementation
actually does; it makes no aspirational or hardening claims.

### 8.1 Secrets handling

No secrets are committed or read. `.env` is git-ignored (`.gitignore`),
and nothing in `src/patchwork/` reads `os.environ`/`getenv` or a dotenv
(verified by grep) — so the pipeline has no secret material to leak and its
offline default (NFR-4) holds: the test suite and `m1 build` / `m2 rank`
run with no network access.

### 8.2 Corpus data integrity

The SWE-bench Pro snapshot is pinned by a machine-readable pin block and
loaded **hash-then-parse**: `load_corpus` (`src/patchwork/evalcorpus/corpus.py`)
verifies the raw file's sha256 against the pin before parsing and raises
`PinError` on any mismatch or malformed block (fail-loud, never a silent
load). Repository sources are fetched as per-commit GitHub codeload tarballs
(`fetch_tarball`, `src/patchwork/evalcorpus/basesources.py`), and extraction
**refuses before writing anything**: member paths are validated pre-extraction
for absolute paths, `..` traversal components, and symlink/hardlink members
(`"refusing unsafe tar member path"`, `"refusing link tar member"` in
`_validate_member`), and the archive must unpack to exactly one top-level
directory (`_assert_single_top_dir`) or nothing is extracted. Extracted
workspaces are cached under the git-ignored `data/` tree.

### 8.3 Untrusted-input surface

Issue `problem_statement` text is untrusted and is used **only as retrieval
query text**: the evaluator passes it verbatim to `map_seeds`
(`src/patchwork/evalcorpus/evaluate.py`), where it is sanitized, tokenized,
and matched — never executed, and the M2 pipeline carries no LLM/prompt
code. Gold patch text is parsed via `unidiff` (`parse_patch_files`,
`src/patchwork/evalcorpus/labels.py`); a parse failure is a *loud,
ledgered* exclusion entry (`exclusion_reason="patch_parse_error"`), never a
silent drop. Gold functions are extracted by a structural tree-sitter parse
(`parse_functions`, `src/patchwork/m1_graph/builder.py`), which raises a
loud `ParseError` on unparseable source rather than emitting a partial
result.

### 8.4 Supply chain

Runtime dependencies are minimal and lower-bound-pinned: `tree-sitter` and
`tree-sitter-python` only (`pyproject.toml` `[project]`). All evaluation and
development dependencies — including the two corpus-parsing libraries
`pyarrow` and `unidiff` — live exclusively in the `dev` extra and are never
in the shipped wheel. CI (`.github/workflows/ci.yml`)
runs `ruff check`, `ruff format --check`, `pyright`, and `pytest` on every
push and pull request.

### 8.5 Licence containment

GPL/AGPL repository code (qutebrowser GPLv3, ansible GPLv3, openlibrary
AGPLv3) is used **evaluation-only**: fetched as per-commit tarballs into
git-ignored storage, never vendored or committed (pre-registration
licence section, `docs/eval/preregistration-swebench-pro.md`). Derived
artifacts carry facts and paths only, not source text: the labels ledger
records file paths, commit IDs, and counts (`LabelRecord`,
`src/patchwork/evalcorpus/labels.py`), and published outputs are derived
statistics.

### 8.6 Failure containment

The CLI pins a clean-failure contract — missing/malformed inputs return
exit code 2 with a printed `error: …` message and never an uncaught
traceback, pinned by `tests/test_cli_errors.py`. Evaluation run guards
(`docs/eval/preregistration-swebench-pro.md`) are **bug-detectors**: when a
guard trips (e.g. the original 30%-exclusion guard, 39.2% excluded) the run
stops and reports — it surfaced the mixed-gold-set corpus fact that Addendum
A then refined — and no guard-tripping run is silently committed.

## 9. Decisions

### [SDS-DECISION-F2] 45-minute timeout, unified

Roadmap F2 flagged three conflicting timeout values across artifacts
(60 s / 300 s / 45-min). **Decision: unify to a single 45-minute
per-rollout timeout** for all M5 arms (matching the SRS §2 scope and the
roadmap M5 config). Rationale: a *fixed, bounded* per-run budget is what
makes the 8 arms comparable (SLR §5.4); a short 60 s/300 s cap would
produce false-negative timeouts on the harder SWE-bench-Pro instances and
confound the ANOVA. The 45-min value is the committed one; the 300 s
figure in the older statistical-model doc is superseded. Timeout events
are logged separately in the results DB.

### [SDS-DECISION-F4] GLMM intercept structure deferred to M5 pre-registration

Roadmap F4: the GLMM random-intercept structure (repo-only vs
issue+repo) is **not fixed in this SDS**. **Decision: defer the choice to
the M5 pre-registration**, where it will be set *before* the first trial
runs (no post-hoc model selection). This SDS records the deferral and the
two candidate structures (repo-only random intercepts vs issue+repo
random intercepts) so the pre-registration has a bounded choice. Rationale:
the correct structure depends on the pilot's variance components, which
are only known after the M5 timing pilot — deciding it now would be
ungrounded.

### [SDS-DECISION-F6] shared node-ID/span substrate + translation layer

Recorded in §7.1. The SLR's "one shared parse-tree M1+M3" is corrected to
"one shared node-ID/span substrate with a tree-sitter↔LibCST translation
layer (F6)." This is the design that makes M2-retrieved nodes editable by
M3 and re-locatable by M4 without re-parsing.

**Contract test (implemented):** `tests/m2/test_f6_contract.py` asserts
zero coordinate drift between the M1 tree-sitter-derived `Span`
(1-based line / 0-based column) and LibCST `PositionProvider`
`CodeRange` across a sample module covering plain functions, decorated
functions (span starts at `def`, excludes decorators), multiline
signatures, nested functions, and classes. Both parsers must find the
same set of definitions, and the source segment extracted via M1
line:col must equal the segment extracted via LibCST line:col. This
closes the F6 contract before M3 begins editing.

**[M4-S5b, 2026-10-11] PPR adjacency scope correction.** §7.2 previously
described the personalized-PageRank expansion as running over the
"bidirectional call/containment graph" (prior text). Corrected to the code
truth: `rank.py:165–180` (`\_build_adjacency`) iterates `for e in
graph.edges()` and adds both directions of **every** M1 edge (calls /
contains / defines / imports) into the symmetrized adjacency. Evidence:
`src/patchwork/m2_retrieval/rank.py:165–180`; the Mid-1 report chapter 5
(commit `8b0688e`) already anchors to the same fact. The
`rank.py:165` docstring carries the same under-description and is queued
for a code-branch fix (this docs branch does not touch `src/`).

## 10. Traceability

FR/NFR → design-element mapping lives in `docs/mid1/traceability.md` (v0.1,
same date). This SDS is the "design element" column's source for M1
(closed) and the design intent for M2–M5 (open).
