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
"""

from .context import DEFAULT_MAX_TOKENS, AssembledContext, ContextNode, assemble_context
from .eval import E1Result, e1_result_to_dict, load_e1, prepare_retrieval_graph, run_e1
from .rank import DAMPING, EPSILON, MAX_ITER, TOL, RankedNode, RetrievalError, rank
from .seeds import (
    DOCSTRING,
    EXACT_NAME,
    QUALNAME_PART,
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
    "DOCSTRING",
    "EPSILON",
    "E1Result",
    "EXACT_NAME",
    "MAX_ITER",
    "QUALNAME_PART",
    "RankedNode",
    "RetrievalError",
    "Seed",
    "SeedResult",
    "TOL",
    "assemble_context",
    "e1_result_to_dict",
    "load_e1",
    "map_seeds",
    "prepare_retrieval_graph",
    "rank",
    "run_e1",
    "sanitize_issue_text",
    "tokenize",
]
