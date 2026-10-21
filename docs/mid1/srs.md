# Patchwork Software Requirements Specification

Version: 0.3; revised 21 October 2026. Status: technical draft; human acceptance pending.

## Scope

Implemented: Python code graphs, four-channel retrieval, estimated-token-bounded context, E1 and held-out localization utilities, CLI, and standalone HTML inspection.
Planned: guarded edits (M3), traceback-guided repair (M4), factorial rollouts (M5), and MCP.
No implemented LLM or repair service is claimed. Live GitHub Issues govern task state; this file specifies behavior.

## Functional Requirements

Parent IDs retain traceability groups, not single module-sized requirements.
Must = mandatory; Should = committed target. Report Chapter 4 contains matching use-case tables.

| ID | Required behavior | Priority | Current evidence/status |
|---|---|---|---|
| FR-1.1 | Discover Python source; report and skip decoding/syntax failures | Must | Ingest/builder fixtures pass |
| FR-1.2 | Extract module/class/function/field records with unique IDs and locations | Must | Module/external locations are placeholders; Unicode translation unverified |
| FR-1.3 | Record contains/defines/imports/calls; validate endpoints; deduplicate structural edges | Must | Graph and merge tests pass |
| FR-1.4 | Record resolved/ambiguous/unresolved calls; preserve ambiguous candidates | Must | Builder and graph tests pass |
| FR-1.5 | Export reloadable JSON and repeatable graph hashes | Must | Round-trip/golden tests and current repeat builds pass |
| FR-2.1 | Restrict retrieval to non-test source functions/classes | Must | Preparation tests pass |
| FR-2.2 | Map query terms to weighted seeds and report unmatched terms | Must | Seed tests pass |
| FR-2.3 | Fuse lexical, graph, file, mention ranks using RRF k=60; tie-break by ID | Must | Rank and numerical parity tests pass |
| FR-2.4 | Reject empty seeds and nonpositive result limits | Must | API errors tested; CLI containment incomplete |
| FR-2.5 | Report ten-issue E1 metrics/intervals and point gates File@1 >=2/3, function MRR >=0.50 | Must | Current 0.70 / 0.525; gates pass |
| FR-3.1 | Respect nonnegative integer context estimated-token/node limits, including framing | Should | Context tests pass on this input domain; defaults 3500/15; invalid negatives not uniformly rejected |
| FR-3.2 | Include a labeled fix function in every E1 context | Should | Partial: 8/10 |
| FR-3.3 | Verify source-span compatibility with LibCST | Should | ASCII fixtures pass; Unicode translation unverified |
| FR-4.1 | Select and transform code nodes in memory | Must | Planned M3 |
| FR-4.2 | Reject invalid edits with parse/compile checks before writes | Must | Planned M3 |
| FR-4.3 | Write accepted edits; preserve original on rejection | Must | Planned M3 |
| FR-5.1 | Parse traceback frames and locate innermost symbols | Should | Planned M4; only graph lookup exists |
| FR-5.2 | Stop on success or after at most three repair attempts | Should | Planned M4 |
| FR-5.3 | Record attempt outcomes/failure tags/tokens/turns | Should | Planned M4 |
| FR-6.1 | Independently toggle retrieval/editing/repair in eight configurations | Must | Planned M5 |
| FR-6.2 | Run planned 40-issue sample in isolated containers under matched budgets | Must | Planned M5 |
| FR-6.3 | Persist configuration/outcomes/resource use for planned 320 rollouts | Must | Planned M5; no rollout database implemented |
| FR-7 | Unified CLI, help/version, exports, clear input errors | Must | Core commands and selected path errors pass; malformed-input handling partial |
| FR-8 | Installable package, locked dependencies, automated checks | Should | Editable installation/checks verified; clean wheel installation unverified |

## Non-Functional Requirements

| ID | Requirement | Current assessment |
|---|---|---|
| NFR-1 | Single graph build <1 s per reference corpus | Mixed timings; current Requests 1.128 s, earlier 1.55 s and sub-second records; not consistently established |
| NFR-2 | Support at least 9658 nodes / 41720 edges / 419 files | Recorded qutebrowser acceptance scale; no claim beyond measured scale |
| NFR-3 | Report/skip malformed source without losing valid files | Decoding/syntax fixtures pass; arbitrary permission/I/O errors not universally contained |
| NFR-4 | Local static analysis/retrieval without inference API; protect source exports | Implemented local pipeline; future container isolation unverified |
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
