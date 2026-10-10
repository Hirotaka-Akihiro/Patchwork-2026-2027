"""M2 ranking: keyword-seeded Personalized PageRank (offline, tiny graph)."""

from __future__ import annotations

import pytest

from patchwork.m2_retrieval import (
    DAMPING,
    RetrievalError,
    Seed,
    SeedResult,
    map_seeds,
    rank,
)

from ._fixtures import build_rank_graph, build_seed_graph


def test_seed_mass_dominates_plain_pagerank() -> None:
    g = build_rank_graph()
    # "hub" has the highest plain PageRank (3 in-edges); "leaf" is near the
    # bottom. Seeding "leaf" must make it rank first.
    res = rank(g, {"leaf": 1.0}, top_k=6)
    assert res[0].node_id == "leaf"
    # The plain-PR leader "hub" should be pushed well down the list.
    order = [rn.node_id for rn in res]
    assert order.index("hub") > order.index("leaf")


def test_top_k_ordered_and_ranked() -> None:
    g = build_rank_graph()
    res = rank(g, {"leaf": 1.0}, top_k=4)
    assert len(res) == 4
    # scores strictly non-increasing
    scores = [rn.score for rn in res]
    assert all(scores[i] >= scores[i + 1] for i in range(len(scores) - 1))
    # 1-based ranks in order
    assert [rn.rank for rn in res] == [1, 2, 3, 4]


def test_deterministic_same_input_same_output() -> None:
    g = build_rank_graph()
    a = rank(g, {"leaf": 1.0}, top_k=6)
    b = rank(g, {"leaf": 1.0}, top_k=6)
    assert a == b
    # also deterministic across a freshly built (identical) graph
    c = rank(build_rank_graph(), {"leaf": 1.0}, top_k=6)
    assert a == c


def test_accepts_seedresult_and_seed_list() -> None:
    g = build_rank_graph()
    from_seedresult = rank(g, SeedResult(seeds=[Seed("leaf", 1.0)], unresolved=[]), top_k=6)
    from_list = rank(g, [Seed("leaf", 1.0)], top_k=6)
    from_dict = rank(g, {"leaf": 1.0}, top_k=6)
    assert from_seedresult == from_list == from_dict


def test_weighted_seeds_change_ranking() -> None:
    g = build_rank_graph()
    # Seed "hub" strongly: it should now rank first (it is a seed).
    res = rank(g, {"hub": 1.0}, top_k=6)
    assert res[0].node_id == "hub"


def test_empty_seeds_raise_loudly() -> None:
    g = build_rank_graph()
    with pytest.raises(RetrievalError, match="no seed nodes"):
        rank(g, {}, top_k=5)
    with pytest.raises(RetrievalError, match="no seed nodes"):
        rank(g, SeedResult(seeds=[], unresolved=["x"]), top_k=5)
    with pytest.raises(RetrievalError, match="no seed nodes"):
        rank(g, [Seed("leaf", 0.0)], top_k=5)  # zero-weight seed is dropped


def test_nonpositive_top_k_raises() -> None:
    g = build_rank_graph()
    with pytest.raises(RetrievalError, match="top_k"):
        rank(g, {"leaf": 1.0}, top_k=0)
    with pytest.raises(RetrievalError, match="top_k"):
        rank(g, {"leaf": 1.0}, top_k=-1)


def test_empty_graph_raises() -> None:
    from patchwork.m1_graph import Graph

    with pytest.raises(RetrievalError, match="no nodes"):
        rank(Graph(), {"leaf": 1.0}, top_k=5)


def test_unknown_seed_node_raises() -> None:
    with pytest.raises(RetrievalError, match="not in graph"):
        rank(build_rank_graph(), {"missing": 1.0}, top_k=5)


def test_damping_constant_is_spec_value() -> None:
    assert DAMPING == 0.85


def test_rrf_k_constant_is_spec_value() -> None:
    # k=60 is the constant published with Reciprocal Rank Fusion (Cormack,
    # Clarke, Buettcher, SIGIR 2009, DOI 10.1145/1571941.1572114); frozen spec
    # value, not tuned.
    from patchwork.m2_retrieval.rank import RRF_K

    assert RRF_K == 60


def test_dead_epsilon_constant_is_absent() -> None:
    """The unused EPSILON constant must not exist at import level."""
    import patchwork.m2_retrieval as m2
    import patchwork.m2_retrieval.rank as rank_mod

    assert "EPSILON" not in dir(m2)
    assert not hasattr(rank_mod, "EPSILON")


def test_end_to_end_map_then_rank() -> None:
    g = build_seed_graph()
    res = map_seeds(g, "greet")
    assert res.seeds, "expected at least one seed from 'greet'"
    ranked = rank(g, res, top_k=3)
    assert ranked, "expected a non-empty ranking"
    # the top seed should appear in the ranking
    assert ranked[0].node_id == res.seeds[0].node_id


def test_top_k_larger_than_graph_returns_all_rankable_nodes() -> None:
    g = build_rank_graph()  # 6 nodes
    res = rank(g, {"leaf": 1.0}, top_k=100)
    # no crash / no padding: every rankable node is returned exactly once
    assert len(res) == 6
    # each node exactly once, no duplicates, no padding
    assert sorted(rn.node_id for rn in res) == sorted(set(rn.node_id for rn in res))
    # ordering still by descending fused score, 1-based ranks
    scores = [rn.score for rn in res]
    assert all(scores[i] >= scores[i + 1] for i in range(len(scores) - 1))
    assert [rn.rank for rn in res] == [1, 2, 3, 4, 5, 6]
    assert all(rn.score > 0.0 for rn in res)


def test_single_node_graph_ppr_converges_trivially() -> None:
    from patchwork.m1_graph import Graph, Node, NodeKind, Span

    # One node, no edges: the node is dangling and PPR collapses to the
    # personalization mass on the first iteration (no zero-size / division failure).
    g = Graph()
    g.add_node(Node("solo", NodeKind.FUNCTION, Span("src/solo.py", 0, 10, 1, 0, 1, 0)))
    res = rank(g, {"solo": 1.0}, top_k=5)
    assert len(res) == 1
    assert res[0].node_id == "solo"
    assert res[0].rank == 1
    assert res[0].score > 0.0


def test_two_node_graph_is_deterministic_and_sane() -> None:
    from patchwork.m1_graph import Edge, EdgeKind, Graph, Node, NodeKind, Span

    def _build() -> Graph:
        # Smallest non-trivial graph: two nodes, one symmetrized edge.
        g = Graph()
        g.add_node(Node("a", NodeKind.FUNCTION, Span("src/a.py", 0, 10, 1, 0, 1, 0)))
        g.add_node(Node("b", NodeKind.FUNCTION, Span("src/b.py", 0, 10, 1, 0, 1, 0)))
        g.add_edge(Edge("a", "b", EdgeKind.CONTAINS))
        return g

    a = rank(_build(), {"a": 2.0, "b": 1.0}, top_k=2)
    b = rank(_build(), {"a": 2.0, "b": 1.0}, top_k=2)
    c = rank(_build(), {"a": 2.0, "b": 1.0}, top_k=2)
    # determinism across calls and independently built identical graphs
    assert a == b == c
    # the more strongly seeded node ranks first, with a strictly higher score
    assert [rn.node_id for rn in a] == ["a", "b"]
    assert a[0].score > a[1].score
    assert [rn.rank for rn in a] == [1, 2]


def test_mention_resolves_to_single_most_specific_node() -> None:
    from patchwork.m1_graph import Graph, Node, NodeKind, Span
    from patchwork.m2_retrieval.rank import _resolve_mentions_specific

    def _span(path: str) -> Span:
        return Span(path, 0, 10, 1, 0, 1, 0)

    g = Graph()
    # A class and two of its methods share the "User" qualname prefix.
    g.add_node(Node("src/app.py#User", NodeKind.CLASS, _span("src/app.py")))
    g.add_node(Node("src/app.py#User.greet", NodeKind.FUNCTION, _span("src/app.py")))
    g.add_node(Node("src/app.py#User.bye", NodeKind.FUNCTION, _span("src/app.py")))
    node_ids = [n.id for n in g.nodes()]
    nodes_by_id = {n.id: n for n in g.nodes()}

    # "user.greet" must resolve to exactly the User.greet node, not spray
    # across User / User.greet / User.bye.
    counts = _resolve_mentions_specific(node_ids, nodes_by_id, ["user.greet"])
    assert counts == {"src/app.py#User.greet": 1}

    # "user" (a leaf name) resolves to the class node whose leaf is "user".
    counts = _resolve_mentions_specific(node_ids, nodes_by_id, ["user"])
    assert counts == {"src/app.py#User": 1}
