"""Module 2: retrieval (issue-text → seed mapping + seeded-PPR ranking).

Public API:

* :func:`map_seeds` — map issue text to scored seed nodes over an M1 graph.
* :func:`rank` — keyword-seeded Personalized PageRank ranking over an M1
  graph, returning the top-k nodes.
* :class:`Seed`, :class:`SeedResult`, :class:`RankedNode` — result types.
* :class:`RetrievalError` — fail-fast precondition errors.
"""

from .rank import DAMPING, EPSILON, MAX_ITER, TOL, RankedNode, RetrievalError, rank
from .seeds import DOCSTRING, EXACT_NAME, QUALNAME_PART, Seed, SeedResult, map_seeds, tokenize

__all__ = [
    "DAMPING",
    "DOCSTRING",
    "EPSILON",
    "EXACT_NAME",
    "MAX_ITER",
    "QUALNAME_PART",
    "RankedNode",
    "RetrievalError",
    "Seed",
    "SeedResult",
    "TOL",
    "map_seeds",
    "rank",
    "tokenize",
]
