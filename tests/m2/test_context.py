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
from patchwork.m2_retrieval.context import estimate_tokens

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


# --- Boundary-value tests (AGENTS.md §6.3) ------------------------------------
# These target the specific branches in `assemble_context` that the three
# regression tests above leave unexercised, and pin the *observable* input/output
# behavior at the boundaries. They are written to discriminate:
#   * the first-node-alone-exceeds-budget truncation branch (context.py:144-169)
#   * the empty-string estimate_tokens boundary
#   * the sub-header budget (max_tokens < cost of a single node) behavior
#   * the max_nodes cap boundary


def _oversized_node_source(n_words: int) -> str:
    """Build a source span whose token estimate comfortably exceeds a small budget."""
    return "def top():\n" + "    # " + " ".join("abcdefghij" for _ in range(n_words))


def test_first_node_alone_exceeds_budget_is_truncated() -> None:
    """Boundary: a single top-ranked node whose content alone exceeds ``max_tokens``.

    Exercises the truncation branch (context.py:144-169): because nothing has been
    added yet, the assembler truncates the node's source to a derived char limit
    and still emits it, rather than dropping it. The budget invariant
    (``total_tokens_est <= max_tokens``) is preserved because the truncation
    target is computed from the remaining budget, not from the raw source length.
    """
    # Untruncated candidate (header + full block) is ~338 tokens, well above 100,
    # so the first-node-alone-exceeds branch is guaranteed to be taken.
    full_source = _oversized_node_source(300)
    g = Graph()
    g.add_node(Node("mod.py#top", NodeKind.FUNCTION, _span("mod.py", 1, 5), source=full_source))

    ranked = rank(g, {"mod.py#top": 1.0})
    ctx = assemble_context(g, ranked, max_tokens=100)

    # The node is included (not dropped) but its source is shortened.
    assert len(ctx.nodes) == 1
    top = ctx.nodes[0]
    assert top.node_id == "mod.py#top"
    assert top.source != full_source
    assert len(top.source) < len(full_source)
    # Budget is held and the truncation is signalled in the rendered output.
    assert ctx.total_tokens_est <= 100
    assert "[truncated to fit token budget]" in ctx.rendered_text


def test_estimate_tokens_empty_string() -> None:
    """Boundary: the empty string estimates to exactly 0 tokens."""
    assert estimate_tokens("") == 0


def test_sub_header_budget_drops_node_when_framing_exceeds_budget() -> None:
    """Boundary: ``max_tokens`` smaller than the framing cost of a single node.

    The budget invariant (``total_tokens_est <= max_tokens``) must hold in *all*
    cases. When the budget is below the fixed cost of framing one node (header +
    ``## [..]`` / ```python``` framing + truncation marker), no prefix of the node
    can fit, so the node is **dropped** (recorded in ``dropped_count``) rather than
    emitted over budget. This is the corrected behavior: the previous
    implementation pinned an *over-budget* emission here (``total_tokens_est >
    max_tokens``) because of a hard char-limit floor.
    """
    g = Graph()
    g.add_node(
        Node("mod.py#f", NodeKind.FUNCTION, _span("mod.py", 1, 2), source="def f():\n    pass\n")
    )
    ranked = rank(g, {"mod.py#f": 1.0})

    for budget in (20, 1):
        ctx = assemble_context(g, ranked, max_tokens=budget)
        # The node cannot fit at all → it is dropped, never emitted over budget.
        assert ctx.dropped_count >= 1, f"budget {budget}: expected the node to be dropped"
        # Budget invariant holds in every case.
        assert ctx.total_tokens_est <= budget, (
            f"budget {budget}: emitted {ctx.total_tokens_est} tokens, exceeds {budget}"
        )
        # No exception was raised (the loop must degrade gracefully).
        assert ctx.rendered_text


def test_first_node_dense_content_truncation_respects_framing_cost() -> None:
    """Boundary: a dense first node whose content alone exceeds a small budget.

    Truncation must account for the *measured* framing cost (header + ``## [..]`` /
    ```python``` framing + truncation marker), not ignore it. A naive density-based
    char-limit (``(max_tokens - framing) * chars_per_token``) over-estimates how
    much dense source fits — the chars/token figure is a density *estimate*, not an
    upper bound on the token counter — so the emitted total must be clamped to
    ``<= max_tokens``.
    """
    # Repeated short lines are dense: many tokens per character relative to a
    # typical chars/token heuristic, so a density-derived char-limit over-shoots
    # the actual token estimate if left unclamped to the estimator.
    dense_source = "x = 1\n" * 40
    g = Graph()
    g.add_node(Node("mod.py#dense", NodeKind.FUNCTION, _span("mod.py", 1, 40), source=dense_source))
    ranked = rank(g, {"mod.py#dense": 1.0})

    ctx = assemble_context(g, ranked, max_tokens=100)
    # The truncation branch is taken (full candidate exceeds budget) but the
    # emitted total must still honor the budget once framing is accounted for.
    assert ctx.total_tokens_est <= 100, (
        f"dense truncation exceeded budget: {ctx.total_tokens_est} > 100"
    )
    # The node is included (truncated), not dropped, because a prefix fits.
    assert len(ctx.nodes) == 1
    assert ctx.nodes[0].node_id == "mod.py#dense"
    assert ctx.nodes[0].source != dense_source


def test_max_nodes_one_only_top_ranked_included() -> None:
    """Boundary: ``max_nodes=1`` admits only the single top-ranked node."""
    g = Graph()
    for i, name in enumerate(("a", "b", "c")):
        g.add_node(
            Node(
                f"mod.py#{name}",
                NodeKind.FUNCTION,
                _span("mod.py", 2 * i + 1, 2 * i + 2),
                source=f"def {name}():\n    return {i + 1}\n",
            )
        )

    # Weights chosen so rank() orders a > b > c deterministically.
    ranked = rank(g, {"mod.py#a": 3.0, "mod.py#b": 2.0, "mod.py#c": 1.0})
    ctx = assemble_context(g, ranked, max_tokens=DEFAULT_MAX_TOKENS, max_nodes=1)

    # Only the top-ranked node is included; the remaining two are dropped.
    assert len(ctx.nodes) == 1
    assert ctx.nodes[0].node_id == "mod.py#a"
    assert ctx.dropped_count == 2
    assert "def a():" in ctx.rendered_text
    assert "def b():" not in ctx.rendered_text
    assert "def c():" not in ctx.rendered_text
    assert ctx.total_tokens_est <= DEFAULT_MAX_TOKENS
