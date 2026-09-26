"""M2: keyword-seeded Personalized PageRank ranking over the M1 graph.

``rank(graph, seeds, top_k)`` runs Personalized PageRank (PPR) over the M1
property graph, concentrating the teleport mass on the seed nodes (weighted
by their seed scores) and zero mass on every other node. It returns the
top-k nodes by score, deterministically.

Implementation note
-------------------
The ranking is a pure-Python power iteration that mirrors
``networkx.pagerank``'s power-iteration semantics exactly (right-stochastic
transition, dangling nodes redistribute per the personalization vector, L1
convergence ``< N * tol``). It is implemented directly rather than calling
``networkx.pagerank`` because networkx 3.x's public ``pagerank`` dispatches
to a scipy backend that requires numpy/scipy, which are not part of the
Patchwork dependency set (see ``docs/mid1/dependency-register.md``). The
semantics match the POC's pure-Python PPR (``defense/poc/patchwork-poc/
app.py``), so the later "M2 >= POC" parity criterion is comparable.
"""

from __future__ import annotations

from dataclasses import dataclass

from patchwork.m1_graph import Graph

from .seeds import Seed, SeedResult

# PPR hyperparameters (deterministic; fixed for reproducibility).
DAMPING = 0.85
TOL = 1.0e-6
MAX_ITER = 100
# Deprecated: the teleport mass is now placed on the seed nodes only (spec:
# "personalization mass on seeds only"). Kept for API compatibility; the
# ranking no longer spreads any mass over non-seed nodes.
EPSILON = 0.0


class RetrievalError(ValueError):
    """Raised on retrieval preconditions that must fail loudly."""


@dataclass(frozen=True)
class RankedNode:
    """A ranked graph node: its id, PPR score, and 1-based rank."""

    node_id: str
    score: float
    rank: int


def _seed_weights(seeds: SeedResult | list[Seed] | dict[str, float]) -> dict[str, float]:
    """Normalize any seed representation to ``{node_id: weight}``."""
    if isinstance(seeds, SeedResult):
        items = [(s.node_id, s.score) for s in seeds.seeds]
    elif isinstance(seeds, dict):
        items = list(seeds.items())
    else:
        items = [(s.node_id, s.score) for s in seeds]
    return {node_id: float(w) for node_id, w in items if w > 0.0}


def _personalization(node_ids: list[str], seed_weights: dict[str, float]) -> dict[str, float]:
    """Teleport vector: all mass on the seed nodes (weighted), zero elsewhere.

    Per the M2 spec the personalization mass is placed on the seeds only;
    non-seed nodes receive zero teleport mass. The vector is normalized to
    sum to 1.0 (seed weights are relative).
    """
    seed_total = sum(seed_weights.values())
    return {nid: seed_weights.get(nid, 0.0) / seed_total for nid in node_ids}


def _pagerank(
    node_ids: list[str],
    adj: dict[str, list[str]],
    personalization: dict[str, float],
    alpha: float = DAMPING,
    tol: float = TOL,
    max_iter: int = MAX_ITER,
) -> dict[str, float]:
    """Pure-Python PPR power iteration (mirrors networkx.pagerank)."""
    n = len(node_ids)
    if n == 0:
        return {}
    # Right-stochastic transition: each node spreads its mass evenly over
    # its out-neighbors.
    edges = [(nid, nbr, 1.0 / len(adj[nid])) for nid in node_ids for nbr in adj[nid]]
    dangling = [nid for nid in node_ids if not adj[nid]]
    p = personalization

    x = {nid: 1.0 / n for nid in node_ids}
    for _ in range(max_iter):
        xlast = x
        x = {nid: 0.0 for nid in node_ids}
        danglesum = alpha * sum(xlast[nid] for nid in dangling)
        for nid, nbr, wt in edges:
            x[nbr] += alpha * xlast[nid] * wt
        for nid in node_ids:
            x[nid] += danglesum * p[nid] + (1.0 - alpha) * p[nid]
        err = sum(abs(x[nid] - xlast[nid]) for nid in node_ids)
        if err < n * tol:
            break
    return x


def _build_adjacency(graph: Graph) -> tuple[list[str], dict[str, list[str]]]:
    """Sorted node ids and a deterministic out-adjacency from M1 edges."""
    node_ids = sorted(n.id for n in graph.nodes())
    adj: dict[str, list[str]] = {nid: [] for nid in node_ids}
    for e in graph.edges():
        if e.src in adj and e.dst in adj:
            adj[e.src].append(e.dst)
    for nid in node_ids:
        adj[nid] = sorted(set(adj[nid]))
    return node_ids, adj


def rank(
    graph: Graph,
    seeds: SeedResult | list[Seed] | dict[str, float],
    top_k: int = 15,
) -> list[RankedNode]:
    """Rank graph nodes by keyword-seeded Personalized PageRank.

    Parameters
    ----------
    graph:
        The M1 property graph to rank over.
    seeds:
        Seed nodes as a :class:`~patchwork.m2_retrieval.seeds.SeedResult`,
        a list of :class:`~patchwork.m2_retrieval.seeds.Seed`, or a
        ``{node_id: weight}`` mapping. Seed weights set the relative
        teleport mass; all teleport mass is placed on the seeds only.
    top_k:
        Number of nodes to return (default 15).

    Returns
    -------
    list[RankedNode]
        The top-k nodes by descending PPR score (ties broken by node id),
        each with a 1-based rank.

    Raises
    ------
    RetrievalError
        If ``seeds`` is empty (fail-fast: no silent empty ranking) or if
        ``top_k`` is not positive.
    """
    if top_k <= 0:
        raise RetrievalError(f"top_k must be positive, got {top_k}")
    seed_weights = _seed_weights(seeds)
    if not seed_weights:
        raise RetrievalError("no seed nodes to rank (empty seed set)")

    node_ids, adj = _build_adjacency(graph)
    if not node_ids:
        raise RetrievalError("graph has no nodes to rank")

    personalization = _personalization(node_ids, seed_weights)
    scores = _pagerank(node_ids, adj, personalization)

    ordered = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return [
        RankedNode(node_id, score, rank=i + 1) for i, (node_id, score) in enumerate(ordered[:top_k])
    ]
