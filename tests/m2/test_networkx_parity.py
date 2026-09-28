"""Dev-only parity check: in-repo PPR vs networkx.pagerank.

networkx 3.x `pagerank` hard-dispatches to scipy, so it is a dev-only
dependency used purely to validate the in-repo power iteration. Skipped
gracefully when networkx or scipy is absent (e.g. a minimal runtime install).
"""

from __future__ import annotations

import pytest

from patchwork.m2_retrieval.rank import (
    RetrievalError,
    _build_adjacency,
    _pagerank,
    _personalization,
)

from ._fixtures import build_rank_graph


def test_pagerank_matches_networkx() -> None:
    nx = pytest.importorskip("networkx")
    pytest.importorskip("scipy")

    g = build_rank_graph()
    node_ids, adj = _build_adjacency(g)
    seeds = {node_ids[0]: 1.0, node_ids[-1]: 0.5}
    personalization = _personalization(node_ids, seeds)

    # In-repo power iteration
    mine = _pagerank(node_ids, adj, personalization, alpha=0.85, tol=1e-6, max_iter=100)

    # Reference networkx on identical graph and parameters
    ref_graph = nx.DiGraph()
    ref_graph.add_nodes_from(node_ids)
    for nid in node_ids:
        for nbr in adj[nid]:
            ref_graph.add_edge(nid, nbr)

    ref = nx.pagerank(
        ref_graph,
        alpha=0.85,
        tol=1e-6,
        max_iter=100,
        personalization=personalization,
    )

    max_diff = max(abs(mine[n] - ref[n]) for n in node_ids)
    assert max_diff < 1e-4, f"PPR diverged from networkx by {max_diff}"


def test_pagerank_determinism() -> None:
    g = build_rank_graph()
    node_ids, adj = _build_adjacency(g)
    seeds = {node_ids[0]: 1.0, node_ids[-1]: 0.5}
    personalization = _personalization(node_ids, seeds)

    run1 = _pagerank(node_ids, adj, personalization)
    run2 = _pagerank(node_ids, adj, personalization)
    assert run1 == run2


def test_pagerank_non_convergence_raises() -> None:
    g = build_rank_graph()
    node_ids, adj = _build_adjacency(g)
    seeds = {node_ids[0]: 1.0}
    personalization = _personalization(node_ids, seeds)

    with pytest.raises(RetrievalError, match="PageRank failed to converge"):
        _pagerank(node_ids, adj, personalization, max_iter=1, tol=1e-15)
