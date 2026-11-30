"""M1: ``inherits`` edge emission (class -> resolved in-repo base classes).

The builder emits one ``inherits`` edge per resolved in-repo base class, reusing
the exact C3 MRO walk of the call resolver. External / unresolved bases (e.g.
``object``, stdlib classes) are omitted — they never become graph nodes. The
edge is set-valued (de-duplicated like ``contains`` / ``defines``) and its
presence is deterministic across builds.
"""

from __future__ import annotations

from pathlib import Path

from patchwork.m1_graph import Edge, EdgeKind, Graph, Node, NodeKind, Span, build_graph


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))


def _inherits_edges(g: Graph) -> list:
    return [e for e in g.edges() if e.kind is EdgeKind.INHERITS]


def test_inherits_edges_for_direct_and_diamond_inheritance(tmp_path) -> None:
    _write(
        tmp_path,
        "diamond.py",
        "class A:\n"
        "    pass\n"
        "\n"
        "class B(A):\n"
        "    pass\n"
        "\n"
        "class C(A):\n"
        "    pass\n"
        "\n"
        "class D(B, C):\n"
        "    pass\n",
    )
    g = build_graph(tmp_path)
    edges = {(e.src, e.dst) for e in _inherits_edges(g)}
    # Every resolved in-repo base of every class is an edge.
    assert ("diamond.py#B", "diamond.py#A") in edges
    assert ("diamond.py#C", "diamond.py#A") in edges
    # Diamond: D inherits from *all* MRO parents B, C, and the shared base A.
    assert {"diamond.py#D"} == {e.src for e in _inherits_edges(g) if e.src == "diamond.py#D"}
    assert {"diamond.py#B", "diamond.py#C", "diamond.py#A"} == {
        e.dst for e in _inherits_edges(g) if e.src == "diamond.py#D"
    }
    # No inheritance edge for a class without in-repo bases (A has none).
    assert all(e.src != "diamond.py#A" for e in _inherits_edges(g))


def test_inherits_edge_cross_module_via_imported_base(tmp_path) -> None:
    _write(tmp_path, "base.py", "class Base:\n    pass\n")
    _write(tmp_path, "child.py", "import base\n\nclass Child(base.Base):\n    pass\n")
    g = build_graph(tmp_path)
    edges = {(e.src, e.dst) for e in _inherits_edges(g)}
    assert ("child.py#Child", "base.py#Base") in edges


def test_inherits_edge_omits_external_base(tmp_path) -> None:
    # ``object`` (and any stdlib base) is not an in-repo node, so no edge.
    _write(tmp_path, "mod.py", "class Foo(object):\n    pass\n\nclass Bar:\n    pass\n")
    g = build_graph(tmp_path)
    edges = _inherits_edges(g)
    assert edges == []
    assert not g.has_node("<external>#object")


def test_inherits_edges_are_deduplicated_and_deterministic(tmp_path) -> None:
    _write(tmp_path, "mod.py", "class A:\n    pass\n\nclass B(A):\n    pass\n")
    g1 = build_graph(tmp_path)
    g2 = build_graph(tmp_path)
    assert g1.sha256() == g2.sha256()
    inherits = _inherits_edges(g1)
    # Exactly one B->A edge even though the MRO walk visits A via B.
    assert [(e.src, e.dst) for e in inherits] == [("mod.py#B", "mod.py#A")]


def test_inherits_edge_model_level_dedup_and_roundtrip() -> None:
    g = Graph()
    s = lambda p: Span(p, 0, 10, 1, 0, 1, 0)  # noqa: E731
    g.add_node(Node("m.py#A", NodeKind.CLASS, s("m.py#A")))
    g.add_node(Node("m.py#B", NodeKind.CLASS, s("m.py#B")))
    # Set-valued: re-emitting the same inherits edge is a no-op.
    assert g.add_edge(Edge("m.py#B", "m.py#A", EdgeKind.INHERITS)) is True
    assert g.add_edge(Edge("m.py#B", "m.py#A", EdgeKind.INHERITS)) is False
    # inherits edges carry no call resolution (like contains/defines).
    restored = Graph.from_dict(g.to_dict())
    assert [(e.src, e.dst) for e in restored.edges() if e.kind is EdgeKind.INHERITS] == [
        ("m.py#B", "m.py#A")
    ]
