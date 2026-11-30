"""Module 2: retrieval (issue-text → seed mapping + seeded-PPR ranking).

Public API:

* :func:`map_seeds` — map issue text to scored seed nodes over an M1 graph.
* :func:`rank` — keyword-seeded Personalized PageRank ranking over an M1
  graph, returning the top-k nodes.
* :class:`Seed`, :class:`SeedResult`, :class:`RankedNode` — result types.
* :class:`RetrievalError` — fail-fast precondition errors.
* :func:`prepare_retrieval_graph` — function+class subgraph preparation
  shared by ``m2 rank`` and the E1 evaluation.
* :func:`run_e1`, :class:`E1Result`, :func:`e1_result_to_dict` — the E1
  labeled-evaluation harness and its serialization.
* :class:`EntityIndex` — unweighted 4-level Sparse Hierarchical Entity Index.
* :func:`search_entity` / :class:`EntityHit` — 4-level BM25 lexical entity
  search over an M1 graph (backward-compatible convenience wrapper).
* :func:`traverse_graph` — typed-edge breadth-first traversal over an M1
  graph (forward / reverse / both, bounded by ``max_depth``).
* :func:`execute_search_entity` — agent-facing 4-tier cascade search tool.
* :func:`execute_traverse_graph` — agent-facing bounded traversal tool with
  LocAgent Table-9 tree-indented output.
* :class:`GraphToolResult` — result type for agent-facing graph tools.
"""

from .context import (
    DEFAULT_MAX_TOKENS,
    AssembledContext,
    ContextNode,
    assemble_context,
    estimate_tokens,
    max_fitting_prefix,
)
from .eval import E1Result, e1_result_to_dict, load_e1, prepare_retrieval_graph, run_e1
from .graph_tools import (
    EntityHit,
    EntityIndex,
    GraphToolResult,
    execute_search_entity,
    execute_traverse_graph,
    search_entity,
    traverse_graph,
)
from .rank import DAMPING, MAX_ITER, TOL, RankedNode, RetrievalError, rank
from .seeds import (
    Seed,
    SeedResult,
    map_seeds,
    sanitize_issue_text,
    tokenize,
)

__all__ = [
    "AssembledContext",
    "ContextNode",
    "DAMPING",
    "DEFAULT_MAX_TOKENS",
    "E1Result",
    "EntityHit",
    "EntityIndex",
    "GraphToolResult",
    "MAX_ITER",
    "RankedNode",
    "RetrievalError",
    "Seed",
    "SeedResult",
    "TOL",
    "assemble_context",
    "e1_result_to_dict",
    "estimate_tokens",
    "execute_search_entity",
    "execute_traverse_graph",
    "load_e1",
    "map_seeds",
    "max_fitting_prefix",
    "prepare_retrieval_graph",
    "rank",
    "run_e1",
    "sanitize_issue_text",
    "search_entity",
    "tokenize",
    "traverse_graph",
]
