# M2 Retrieval Quality Audit and Remediation

## Purpose

This document records the September 2026 audit of Patchwork's M2 retrieval
pipeline: the original implementation, why its retrieval quality was poor, the
changes applied, and the resulting evidence. E1 remained fixed throughout the
work: ten `psf/requests` issues labeled from upstream fix commits.

## Original Implementation

M2 consumed the M1 function/class graph in three stages:

1. `prepare_retrieval_graph` removed modules, fields, external placeholders,
   and test-tree nodes.
2. `map_seeds` tokenized the complete issue text and scored overlap against a
   node's short name, qualified name, and docstring using weights 3/2/1.
3. `rank` used those scores as the teleport distribution for a deterministic,
   pure-Python Personalized PageRank over directed M1 edges. The top 15 nodes
   became the retrieval result.

The implementation was deterministic and its PageRank update matched the
standard right-stochastic formulation, including personalized redistribution
for dangling nodes. Its unit tests passed, but correctness of individual
operations did not produce useful end-to-end localization.

## Reproduced Problem

The baseline was rebuilt from the frozen Requests corpus and evaluated without
changing labels or gates:

| Metric | Baseline | Required gate |
|---|---:|---:|
| File@1 | 0.30 | 0.667 |
| File@10 | 0.60 | — |
| Function@10 | 0.20 | — |
| Function MRR | 0.0625 | 0.50 |

Generic central symbols such as `Session.request`, `api.request`, and
`HTTPAdapter.build_connection_pool_key_attributes` repeatedly displaced the
true fix. The main causes were:

- Long issue bodies generated hundreds of weak seeds, with no stop-word or
  term-rarity treatment.
- Explicit code mentions such as `get_netrc_auth` and `auth.py` were treated as
  unrelated split tokens.
- Compound symbol evidence was not combined; matching both `proxy` and
  `header` did not strongly favor `proxy_headers`.
- Exact morphology was required, so `redirect` did not match `redirects`.
- M1 serialized docstrings but not function bodies, excluding much of the
  strongest lexical evidence.
- Directed-only traversal could not move from a mentioned callee back to a
  likely caller or between a class and its surrounding neighborhood.
- Pure PageRank diluted strong lexical matches and favored graph-central APIs.
- Evidence shared by several symbols in one file was not aggregated.
- Unknown seed IDs and PageRank non-convergence were not rejected explicitly.
- Requirements and design records had become stale relative to the code.

## Implemented Fixes

### Self-contained source evidence

`Node` now has an optional `source` field. M1 stores the exact source span for
function nodes and round-trips it through graph JSON. This makes M2 graphs
self-contained and prepares the same retrieved text for later context assembly.
On Requests, serialized graph size increased by approximately 27%.

### Higher-quality seed mapping

Seed mapping now:

- ignores closed-class stop words;
- applies graph-corpus document-frequency weighting;
- gives additional weight to title terms;
- recognizes explicit dotted filenames and snake/dotted identifiers;
- rewards multiple title terms matching one compound identifier;
- performs conservative suffix normalization for identifier-like terms; and
- indexes function source at a lower weight than names and docstrings.

Unmatched meaningful terms remain visible through `SeedResult.unresolved`.

### Evidence-fused structural ranking

Graph relationships are traversed bidirectionally for localization: callers and
callees, and containers and contained symbols, can reinforce each other. The
final deterministic score combines normalized lexical evidence, Personalized
PageRank, strongest direct-neighbor evidence, and the three strongest lexical
signals in the node's file. Class containers receive a mild penalty so they
remain retrievable without routinely displacing editable functions.

Ranking now rejects seeds absent from the graph and raises `RetrievalError` if
PageRank does not converge within the fixed iteration budget.

## Validation and Results

The revised system was evaluated on the unchanged E1 set:

| Metric | Baseline | Revised |
|---|---:|---:|
| File@1 | 0.30 | **0.70** |
| File@10 | 0.60 | **1.00** |
| Function@10 | 0.20 | **0.90** |
| Function MRR | 0.0625 | **0.520833** |

Both fixed acceptance gates now pass. The versioned result is
`benchmarks/results/m2-e1.json`. An offline acceptance regression rebuilds M1
and asserts both gates, while focused tests cover source serialization, source
term matching, explicit identifiers, stop words, and unknown seeds.

Final validation:

- 50 pytest tests passed;
- Ruff lint and format checks passed; and
- Pyright completed with zero errors or warnings.

## Limitations and Next Work

E1 is a development acceptance set from one repository. These improvements
must be evaluated on held-out issues and repositories before claiming
generalization. The scoring constants are deterministic but remain heuristic
and should be frozen before final M5 trials. M2 still needs token-budgeted
context assembly (approximately 15 nodes within 3.5K tokens) and the
tree-sitter-to-LibCST span contract required by M3.
