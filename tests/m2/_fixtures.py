"""Shared tiny synthetic-graph fixtures for M2 retrieval tests (offline)."""

from __future__ import annotations

from patchwork.m1_graph import Edge, EdgeKind, Graph, Node, NodeKind, Span


def _span(path: str, sl: int, el: int) -> Span:
    return Span(path, sl * 10, el * 10, sl, 0, el, 0)


def build_seed_graph() -> Graph:
    """A small graph exercising exact / qualname / docstring / unresolved hits.

    * ``src/app.py#User.greet`` — short name ``greet``; qualname parts
      ``user`` + ``greet``; docstring mentions ``greeting``.
    * ``src/lib.py#parseJSON`` — camelCase name -> tokens ``parse`` + ``json``;
      docstring mentions ``payload``.
    * ``src/lib.py#handle_401`` — snake_case name -> tokens ``handle`` + ``401``.
    * ``src/app.py`` — module node.
    """
    g = Graph()
    g.add_node(Node("src/app.py", NodeKind.MODULE, _span("src/app.py", 1, 10)))
    g.add_node(Node("src/lib.py", NodeKind.MODULE, _span("src/lib.py", 1, 10)))
    g.add_node(
        Node(
            "src/app.py#User.greet",
            NodeKind.FUNCTION,
            _span("src/app.py", 3, 8),
            docstring="Send a greeting to the user.",
        )
    )
    g.add_node(
        Node(
            "src/lib.py#parseJSON",
            NodeKind.FUNCTION,
            _span("src/lib.py", 2, 6),
            docstring="Parse a JSON payload into a dict.",
        )
    )
    g.add_node(
        Node(
            "src/lib.py#handle_401",
            NodeKind.FUNCTION,
            _span("src/lib.py", 7, 9),
            docstring="Handle an unauthorized response.",
            source="def handle_401(response):\n    return response.status_code\n",
        )
    )
    g.add_edge(Edge("src/app.py", "src/app.py#User.greet", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/lib.py", "src/lib.py#parseJSON", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/lib.py", "src/lib.py#handle_401", EdgeKind.CONTAINS))
    return g


def build_rank_graph() -> Graph:
    """A graph where plain PageRank and seeded PPR disagree.

    ``hub`` has three in-edges (high plain PageRank). ``leaf`` has a single
    out-edge to ``helper`` (low plain PageRank). Seeding ``leaf`` should make
    it rank first, demonstrating that seed mass dominates the ranking.
    """
    g = Graph()
    for nid in ("a", "b", "c", "hub", "leaf", "helper"):
        g.add_node(Node(nid, NodeKind.FUNCTION, _span(nid, 1, 2)))
    g.add_edge(Edge("a", "hub", EdgeKind.CONTAINS))
    g.add_edge(Edge("b", "hub", EdgeKind.CONTAINS))
    g.add_edge(Edge("c", "hub", EdgeKind.CONTAINS))
    g.add_edge(Edge("leaf", "helper", EdgeKind.CONTAINS))
    return g
