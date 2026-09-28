"""Tests for M2 context assembly under bounded token budgets (FR-3)."""

from __future__ import annotations

from pathlib import Path

from patchwork.m1_graph import Edge, EdgeKind, Graph, Node, NodeKind, Span, build_graph
from patchwork.m2_retrieval import (
    DEFAULT_MAX_TOKENS,
    assemble_context,
    load_e1,
    map_seeds,
    prepare_retrieval_graph,
    rank,
)

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "benchmarks" / "corpora" / "requests"
E1 = ROOT / "benchmarks" / "e1"


def _span(path: str, sl: int, el: int) -> Span:
    return Span(path, sl * 10, el * 10, sl, 0, el, 0)


def test_context_assembly_within_token_budget() -> None:
    g = Graph()
    g.add_node(
        Node(
            "mod.py#func_a",
            NodeKind.FUNCTION,
            _span("mod.py", 1, 5),
            source="def func_a():\n    return 42\n",
        )
    )
    g.add_node(
        Node(
            "mod.py#func_b",
            NodeKind.FUNCTION,
            _span("mod.py", 6, 10),
            source="def func_b():\n    print('hello world')\n",
        )
    )
    g.add_edge(Edge("mod.py#func_a", "mod.py#func_b", EdgeKind.CONTAINS))

    ranked = rank(g, {"mod.py#func_a": 1.0})
    ctx = assemble_context(g, ranked, max_tokens=100)

    assert ctx.total_tokens_est <= 100
    assert len(ctx.nodes) == 2
    assert ctx.dropped_count == 0
    assert "def func_a():" in ctx.rendered_text
    assert "def func_b():" in ctx.rendered_text


def test_context_assembly_truncation_on_overflow() -> None:
    g = Graph()
    for i in range(10):
        nid = f"mod.py#func_{i}"
        source = f"def func_{i}():\n" + "    x = 1 + 1\n" * 15
        g.add_node(
            Node(nid, NodeKind.FUNCTION, _span("mod.py", i * 10, (i + 1) * 10), source=source)
        )
        if i > 0:
            g.add_edge(Edge("mod.py#func_0", nid, EdgeKind.CONTAINS))

    ranked = rank(g, {f"mod.py#func_{i}": 1.0 / (i + 1) for i in range(10)})

    ctx = assemble_context(g, ranked, max_tokens=150)
    assert ctx.total_tokens_est <= 150
    assert len(ctx.nodes) >= 1
    assert ctx.dropped_count > 0


def test_e1_issues_context_budget() -> None:
    """Verify that context assembly across all 10 E1 issues honors the ≤3.5K budget."""
    raw_graph = build_graph(CORPUS)
    graph = prepare_retrieval_graph(raw_graph)
    issues = load_e1(E1)

    for issue in issues:
        seeds = map_seeds(graph, issue.text)
        ranked = rank(graph, seeds, top_k=15)
        ctx = assemble_context(graph, ranked, max_tokens=DEFAULT_MAX_TOKENS)

        assert ctx.total_tokens_est <= DEFAULT_MAX_TOKENS, (
            f"Issue {issue.issue_id} exceeded token budget: "
            f"{ctx.total_tokens_est} > {DEFAULT_MAX_TOKENS}"
        )
        assert len(ctx.nodes) <= 15
        assert len(ctx.rendered_text) > 0
