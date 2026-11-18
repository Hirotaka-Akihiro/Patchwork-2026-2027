"""M1 model invariants: unique ids, deterministic serialization, span containment."""

from __future__ import annotations

import pytest

from patchwork.m1_graph import (
    CallResolution,
    Edge,
    EdgeKind,
    Graph,
    GraphError,
    Node,
    NodeKind,
    Span,
    col_to_byte,
    get_parser,
    ingest,
    language_for_extension,
)


def _span(path: str, sl: int, sc: int, el: int, ec: int) -> Span:
    return Span(
        path=path,
        start_byte=sl * 10,
        end_byte=el * 10 + ec,
        start_line=sl,
        start_col=sc,
        end_line=el,
        end_col=ec,
    )


def _build_graph() -> Graph:
    g = Graph()
    g.add_node(Node("src/app.py", NodeKind.MODULE, _span("src/app.py", 1, 0, 10, 0)))
    g.add_node(Node("src/app.py#User", NodeKind.CLASS, _span("src/app.py", 3, 0, 8, 0)))
    g.add_node(Node("src/app.py#User.greet", NodeKind.FUNCTION, _span("src/app.py", 4, 4, 6, 0)))
    g.add_node(Node("src/app.py#User.name", NodeKind.FIELD, _span("src/app.py", 4, 4, 4, 20)))
    g.add_edge(Edge("src/app.py", "src/app.py#User", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/app.py#User", "src/app.py#User.greet", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/app.py#User", "src/app.py#User.name", EdgeKind.DEFINES))
    g.add_edge(
        Edge(
            "src/app.py#User.greet",
            "src/app.py#User.name",
            EdgeKind.CALLS,
            resolution=CallResolution.AMBIGUOUS,
            candidates=("src/app.py#User.name", "src/lib.py#name"),
        )
    )
    return g


def test_node_ids_unique() -> None:
    g = _build_graph()
    ids = [n.id for n in g.nodes()]
    assert len(ids) == len(set(ids))
    with pytest.raises(GraphError, match="duplicate node id"):
        g.add_node(Node("src/app.py", NodeKind.MODULE, _span("src/app.py", 1, 0, 2, 0)))


def test_serialization_deterministic() -> None:
    assert _build_graph().sha256() == _build_graph().sha256()
    assert _build_graph().to_json() == _build_graph().to_json()


def test_source_round_trips_through_serialization() -> None:
    g = Graph()
    node = Node(
        "src/app.py#run",
        NodeKind.FUNCTION,
        _span("src/app.py", 1, 0, 2, 0),
        source="def run():\n    return 1\n",
    )
    g.add_node(node)
    restored = Graph.from_dict(g.to_dict())
    assert restored.node(node.id).source == node.source


def test_span_containment_lookup() -> None:
    g = _build_graph()
    # Line 5 is inside the function (4-6), the class (3-8), and the module (1-10).
    hits = g.node_at("src/app.py", 5)
    assert [n.id for n in hits] == [
        "src/app.py#User.greet",  # smallest span first
        "src/app.py#User",
        "src/app.py",
    ]
    # Line 2 is only inside the module.
    assert [n.id for n in g.node_at("src/app.py", 2)] == ["src/app.py"]
    # Unknown path maps to nothing.
    assert g.node_at("src/other.py", 5) == []


def test_calls_edge_requires_resolution() -> None:
    g = _build_graph()
    with pytest.raises(GraphError, match="resolution"):
        g.add_edge(Edge("src/app.py", "src/app.py#User", EdgeKind.CALLS))
    with pytest.raises(GraphError, match="candidate"):
        g.add_edge(
            Edge(
                "src/app.py",
                "src/app.py#User",
                EdgeKind.CALLS,
                resolution=CallResolution.AMBIGUOUS,
            )
        )


def test_edge_requires_known_nodes() -> None:
    g = _build_graph()
    with pytest.raises(GraphError, match="unknown node"):
        g.add_edge(Edge("src/app.py", "src/missing.py", EdgeKind.IMPORTS))


def test_language_registry() -> None:
    assert language_for_extension(".py") == "python"
    assert language_for_extension(".PY") == "python"
    assert language_for_extension(".rs") is None
    parser = get_parser("python")
    tree = parser.parse(b"def f():\n    return 1\n")
    assert tree.root_node.type == "module"


def test_ingest_tolerates_bad_encoding(tmp_path) -> None:
    (tmp_path / "ok.py").write_bytes(b"x = 1\n")
    (tmp_path / "bad.py").write_bytes(b"\xff\xfe\x00\x01\x02")
    (tmp_path / "notes.txt").write_text("not code\n", encoding="utf-8")
    result = ingest(tmp_path)
    assert [f.path for f in result.files] == ["ok.py"]
    assert [s.path for s in result.skipped] == ["bad.py"]
    assert result.read_text("ok.py") == "x = 1\n"


def test_ingest_skips_inaccessible_stat_and_read_oserror(tmp_path, monkeypatch) -> None:
    from pathlib import Path

    (tmp_path / "good.py").write_text("x = 1\n", encoding="utf-8")
    bad_stat = tmp_path / "lxss_link.py"
    bad_stat.write_text("y = 2\n", encoding="utf-8")
    bad_read = tmp_path / "unreadable.py"
    bad_read.write_text("z = 3\n", encoding="utf-8")

    orig_is_file = Path.is_file
    orig_read_bytes = Path.read_bytes

    def _fake_is_file(self: Path) -> bool:
        if self.name == "lxss_link.py":
            raise OSError("WinError 1920 inaccessible reparse point")
        return orig_is_file(self)

    def _fake_read_bytes(self: Path) -> bytes:
        if self.name == "unreadable.py":
            raise PermissionError("access denied")
        return orig_read_bytes(self)

    monkeypatch.setattr(Path, "is_file", _fake_is_file)
    monkeypatch.setattr(Path, "read_bytes", _fake_read_bytes)

    result = ingest(tmp_path)
    assert [f.path for f in result.files] == ["good.py"]
    assert [(s.path, s.reason) for s in result.skipped] == [("unreadable.py", "unreadable")]


def test_f6_col_to_byte_multibyte_and_bounds() -> None:
    text = "# café!\nx = 1\n"
    assert col_to_byte(text, 1, 6, "m.py") == len("# café".encode())
    with pytest.raises(ValueError, match="out of range"):
        col_to_byte(text, 1, 8, "m.py")
