"""Tests for the interactive graph visualizer (patchwork.visualize)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from patchwork.cli import app
from patchwork.m1_graph import (
    CallResolution,
    Edge,
    EdgeKind,
    Graph,
    Node,
    NodeKind,
    Span,
)
from patchwork.visualize import export_visualization, generate_visualization_html


def _build_test_graph() -> Graph:
    """Build a deterministic toy graph for testing."""
    g = Graph()
    mod = Node(
        id="pkg/mod.py",
        kind=NodeKind.MODULE,
        span=Span("pkg/mod.py", 0, 100, 1, 0, 10, 0),
        docstring="Module docstring",
        source="import sys\n\ndef helper():\n    return 42\n",
    )
    cls_node = Node(
        id="pkg/mod.py#Worker",
        kind=NodeKind.CLASS,
        span=Span("pkg/mod.py", 20, 90, 3, 0, 9, 0),
        docstring="Worker class",
        source="class Worker:\n    def run(self):\n        return helper()\n",
    )
    fn_node = Node(
        id="pkg/mod.py#Worker.run",
        kind=NodeKind.FUNCTION,
        span=Span("pkg/mod.py", 40, 85, 4, 4, 8, 0),
        docstring="Run method",
        source="def run(self):\n    return helper()\n",
    )
    helper_node = Node(
        id="pkg/mod.py#helper",
        kind=NodeKind.FUNCTION,
        span=Span("pkg/mod.py", 10, 30, 2, 0, 3, 0),
        docstring="Helper function",
        source="def helper():\n    return 42\n",
    )
    for n in (mod, cls_node, fn_node, helper_node):
        g.add_node(n)

    g.add_edge(Edge(mod.id, cls_node.id, EdgeKind.DEFINES))
    g.add_edge(Edge(cls_node.id, fn_node.id, EdgeKind.CONTAINS))
    g.add_edge(Edge(mod.id, helper_node.id, EdgeKind.DEFINES))
    g.add_edge(Edge(fn_node.id, helper_node.id, EdgeKind.CALLS, resolution=CallResolution.RESOLVED))
    return g


def test_generate_visualization_html_basic() -> None:
    g = _build_test_graph()
    html_out = generate_visualization_html(g, repo_name="TestRepo")
    assert "<!DOCTYPE html>" in html_out
    assert "TestRepo" in html_out
    assert "network-container" in html_out
    assert "graph-canvas" in html_out
    assert "node-inspector-details" in html_out
    assert "ladder-body" in html_out
    assert "pkg/mod.py#Worker.run" in html_out


def test_generate_visualization_html_with_retrieval() -> None:
    g = _build_test_graph()
    issues = {"issue-1": "Fix helper return value in worker run"}
    html_out = generate_visualization_html(
        g,
        issues=issues,
        active_issue="issue-1",
        top_k=5,
        max_tokens=3500,
        repo_name="TestRepo",
    )
    assert "issue-1" in html_out
    assert "Fix helper return value" in html_out
    assert "top_k" in html_out
    assert "retrieval_scenarios" in html_out


def test_export_visualization_from_directory(tmp_path: Path) -> None:
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "foo.py").write_text("def bar():\n    return 1\n", encoding="utf-8")

    out_file = tmp_path / "graph.html"
    exported = export_visualization(src_dir, out_file)
    assert exported.is_file()
    assert exported.stat().st_size > 1000
    content = exported.read_text(encoding="utf-8")
    assert "foo.py#bar" in content


def test_export_visualization_from_graph_json(tmp_path: Path) -> None:
    g = _build_test_graph()
    json_path = tmp_path / "graph.json"
    json_path.write_text(json.dumps(g.to_dict()), encoding="utf-8")

    issue_file = tmp_path / "issue.txt"
    issue_file.write_text("Worker run fails", encoding="utf-8")

    out_file = tmp_path / "export.html"
    exported = export_visualization(json_path, out_file, issue_file=issue_file)
    assert exported.is_file()
    content = exported.read_text(encoding="utf-8")
    assert "pkg/mod.py#Worker" in content
    assert "Worker run fails" in content


def test_cli_visualize_success(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    src_dir = tmp_path / "repo"
    src_dir.mkdir()
    (src_dir / "app.py").write_text("class Core:\n    pass\n", encoding="utf-8")
    out_html = tmp_path / "out.html"

    rc = app(["visualize", str(src_dir), "--out", str(out_html), "--no-open"])
    assert rc == 0
    assert out_html.is_file()
    out = capsys.readouterr().out
    assert "visualizer: wrote" in out
    assert "visualizer: open -> file:///" in out


def test_cli_visualize_missing_target_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    missing = tmp_path / "nonexistent"
    rc = app(["visualize", str(missing)])
    assert rc == 2
    out = capsys.readouterr().out
    assert "error: target not found" in out


def test_cli_visualize_missing_issue_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    src_dir = tmp_path / "repo"
    src_dir.mkdir()
    missing_issue = tmp_path / "missing_issue.txt"

    rc = app(["visualize", str(src_dir), "--issue", str(missing_issue)])
    assert rc == 2
    out = capsys.readouterr().out
    assert "error: issue file not found" in out
