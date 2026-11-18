"""M2 graph preparation: function+class subgraph with test-tree exclusion."""

from __future__ import annotations

from patchwork.m1_graph import CallResolution, Edge, EdgeKind, Graph, Node, NodeKind, Span
from patchwork.m2_retrieval import prepare_retrieval_graph


def _span(path: str, sl: int, el: int) -> Span:
    return Span(path, sl * 10, el * 10, sl, 0, el, 0)


def build_prepare_graph() -> Graph:
    """A graph with a source subtree and a ``tests/`` subtree.

    * ``src/app.py#User.greet`` — source function (kept).
    * ``src/app.py#User`` — source class (kept).
    * ``src/app.py`` — source module (dropped: not function/class).
    * ``tests/test_app.py#TestApp.test_greet`` — test function (dropped:
      test-tree).
    * ``tests/test_app.py#TestApp`` — test class (dropped: test-tree).
    * ``tests/testserver/server.py#Server`` — test-tree class (dropped).
    * ``src/requests/testutils.py#helper`` — source file whose *name*
      contains "test" but is not in a test directory (kept).
    * ``<external>foo`` — synthetic external hub (dropped).
    """
    g = Graph()
    g.add_node(Node("src/app.py", NodeKind.MODULE, _span("src/app.py", 1, 10)))
    g.add_node(Node("src/app.py#User", NodeKind.CLASS, _span("src/app.py", 2, 9)))
    g.add_node(
        Node(
            "src/app.py#User.greet",
            NodeKind.FUNCTION,
            _span("src/app.py", 3, 8),
            docstring="Send a greeting.",
        )
    )
    g.add_node(
        Node(
            "src/requests/testutils.py#helper",
            NodeKind.FUNCTION,
            _span("src/requests/testutils.py", 1, 4),
        )
    )
    g.add_node(Node("tests/test_app.py#TestApp", NodeKind.CLASS, _span("tests/test_app.py", 1, 5)))
    g.add_node(
        Node(
            "tests/test_app.py#TestApp.test_greet",
            NodeKind.FUNCTION,
            _span("tests/test_app.py", 2, 4),
        )
    )
    g.add_node(
        Node(
            "tests/testserver/server.py#Server",
            NodeKind.CLASS,
            _span("tests/testserver/server.py", 1, 6),
        )
    )
    g.add_node(Node("<external>foo", NodeKind.FUNCTION, _span("<external>", 1, 2)))
    g.add_edge(Edge("src/app.py", "src/app.py#User", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/app.py#User", "src/app.py#User.greet", EdgeKind.CONTAINS))
    g.add_edge(
        Edge(
            "src/app.py#User.greet",
            "src/requests/testutils.py#helper",
            EdgeKind.CALLS,
            resolution=CallResolution.RESOLVED,
        )
    )
    g.add_edge(
        Edge("tests/test_app.py#TestApp", "tests/test_app.py#TestApp.test_greet", EdgeKind.CONTAINS)
    )
    g.add_edge(
        Edge(
            "tests/test_app.py#TestApp.test_greet",
            "src/app.py#User.greet",
            EdgeKind.CALLS,
            resolution=CallResolution.RESOLVED,
        )
    )
    return g


def test_keeps_source_function_and_class() -> None:
    g = prepare_retrieval_graph(build_prepare_graph())
    ids = {n.id for n in g.nodes()}
    assert "src/app.py#User.greet" in ids
    assert "src/app.py#User" in ids
    # A source file whose name merely contains "test" is NOT a test-tree node.
    assert "src/requests/testutils.py#helper" in ids


def test_drops_test_tree_nodes() -> None:
    g = prepare_retrieval_graph(build_prepare_graph())
    ids = {n.id for n in g.nodes()}
    assert "tests/test_app.py#TestApp" not in ids
    assert "tests/test_app.py#TestApp.test_greet" not in ids
    assert "tests/testserver/server.py#Server" not in ids


def test_is_test_path_handles_windows_separators() -> None:
    from patchwork.m2_retrieval.eval import _is_test_path

    assert _is_test_path(r"tests\test_app.py")
    assert not _is_test_path(r"src\requests\testutils.py")


def test_drops_module_and_external() -> None:
    g = prepare_retrieval_graph(build_prepare_graph())
    ids = {n.id for n in g.nodes()}
    assert "src/app.py" not in ids
    assert "<external>foo" not in ids


def test_edges_restricted_to_kept_nodes() -> None:
    g = prepare_retrieval_graph(build_prepare_graph())
    # The call edge from the dropped test function must be gone; the
    # source->source call edge must survive.
    pairs = {(e.src, e.dst) for e in g.edges()}
    assert ("src/app.py#User.greet", "src/requests/testutils.py#helper") in pairs
    assert ("tests/test_app.py#TestApp.test_greet", "src/app.py#User.greet") not in pairs
