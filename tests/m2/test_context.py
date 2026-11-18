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


def test_assemble_context_respects_custom_token_counter() -> None:
    """Custom ``token_counter`` (e.g., live vLLM /tokenize) governs budget enforcement."""
    g = Graph()
    g.add_node(
        Node(
            "mod.py#a", NodeKind.FUNCTION, _span("mod.py", 1, 2), source="def a():\n    return 1\n"
        )
    )
    g.add_node(
        Node(
            "mod.py#b", NodeKind.FUNCTION, _span("mod.py", 3, 4), source="def b():\n    return 2\n"
        )
    )
    ranked = rank(g, {"mod.py#a": 2.0, "mod.py#b": 1.0})
    # Count characters instead of regex words to prove custom counter drives packing.
    ctx = assemble_context(g, ranked, max_tokens=120, token_counter=len)
    assert ctx.total_tokens_est == len(ctx.rendered_text)
    assert ctx.total_tokens_est <= 120
    assert len(ctx.nodes) == 1
    assert ctx.nodes[0].node_id == "mod.py#a"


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


def test_first_node_floor_shifts_multinode_render() -> None:
    """Boundary: multinode graph where the first node's true fitting prefix is
    shorter than a 10-char floor.

    Discriminates mutation gap B1: re-introducing a character floor in the
    truncation branch (``best = max(10, ...)``) pads the first node's emitted
    prefix, and the final render clamp cuts the block at a different point —
    so the *final* rendered text differs from the floor-free output. Single-node
    fixtures cannot catch this: with one node, the tail clamp re-trims the
    accumulated text to the same budget and absorbs the intermediate bloat.
    The contract pinned here: the first node's rendered contribution is its
    *true* fitting prefix, never an artificially padded minimum.
    """
    # The top-ranked node is oversized for a small budget (full block well
    # above max_tokens=44), so the first-node truncation branch is taken; a
    # second node makes the graph multinode, so the truncated first block is
    # what the final render clamp must cut.
    src_a = "def alpha():\n" + "    " + " ".join(f"w{i:03d}" for i in range(200)) + "\n"
    src_b = "def beta():\n    return 1\n"
    g = Graph()
    g.add_node(Node("mod.py#alpha", NodeKind.FUNCTION, _span("mod.py", 1, 3), source=src_a))
    g.add_node(Node("mod.py#beta", NodeKind.FUNCTION, _span("mod.py", 4, 5), source=src_b))

    ranked = rank(g, {"mod.py#alpha": 1.0, "mod.py#beta": 0.5})
    ctx = assemble_context(g, ranked, max_tokens=44)

    # The second node has no remaining budget: the salvaged first block
    # fills the budget exactly, so ``beta`` is dropped and the final render
    # carries only the truncated first block. At this budget the block ends
    # exactly at the tail-clamp cut point — any floor padding inside it
    # pushes the clamp into the block body and shifts the rendered cut.
    assert len(ctx.nodes) == 1
    assert ctx.nodes[0].node_id == "mod.py#alpha"
    assert ctx.dropped_count == 1
    assert ctx.total_tokens_est <= 44

    # At max_tokens=44 the largest source prefix the estimator admits for the
    # first node is "def " (4 chars) — the cut falls before the "alpha"
    # identifier. A padded 10-char floor would emit "def alpha(" instead.
    assert ctx.nodes[0].source.startswith("def ")
    assert "alpha" not in ctx.nodes[0].source

    # Exact rendered text: the truncated body is the true 4-char prefix plus
    # the truncation marker, and the block is complete (closing fence
    # uncut) because the cut sits inside the budget.
    assert ctx.rendered_text == (
        "# Retrieved Code Context\n\n"
        "## [1] mod.py#alpha (function at mod.py:1-3)\n"
        "```python\ndef \n# ... [truncated to fit token budget]\n```\n\n"
    )


# --- estimate_tokens boundary-value tests (AGENTS.md §6.3) -------------------
# The token estimator is a deterministic whitespace/symbol regex proxy
# (``re.findall(r"\w+|[^\w\s]", text)``) — deliberately *not* a BPE/tokenizer,
# so the assembler stays fully offline with no heavy runtime dependency. These
# BVA tests pin the estimator's behavior at the numeric and character-width
# boundaries: the 0 / empty / whitespace floors, and multi-byte (accented +
# emoji) code points, so a change to the proxy or to the budget clamp is
# caught. The estimator is a budget *estimate*; the invariant that must hold
# is ``total_tokens_est <= max_tokens`` in every case, which the assembler
# enforces by construction.


def test_estimate_tokens_zero_and_empty_boundaries() -> None:
    """Boundary: empty string → 0; whitespace-only → 1 (the ``max(1, ...)`` floor)."""
    assert estimate_tokens("") == 0
    assert estimate_tokens("   ") == 1
    assert estimate_tokens("\t\n") == 1


def test_estimate_tokens_word_run_is_single_token() -> None:
    """A contiguous word-char run (ASCII or accented) is one token each."""
    # ``café``: c,a,f,é are all word chars → one \w+ run.
    assert estimate_tokens("café") == 1
    # Repeated accented letters with no separator stay one run.
    assert estimate_tokens("ééé") == 1
    # ASCII word.
    assert estimate_tokens("hello") == 1


def test_estimate_tokens_whitespace_splitted_words() -> None:
    """Whitespace-delimited words count one token each."""
    assert estimate_tokens("a b c") == 3
    assert estimate_tokens("café ☕ café") == 3  # café | ☕ | café


def test_estimate_tokens_multibyte_symbols_count_individually() -> None:
    """Non-word, non-space symbols (e.g. 4-byte emoji) count one token each.

    ``\\w`` in Python 3 is Unicode-aware but matches only letters/digits/
    underscore; a symbol-other code point such as ☕ (U+2615) or 😀 (U+1F600)
    falls into ``[^\\w\\s]`` and is counted individually — so multi-byte code
    points do *not* collapse or inflate the estimate versus a per-code-point
    reading. This pins the estimator's handling of the highest-width UTF-8
    characters without ever depending on a real tokenizer.
    """
    assert estimate_tokens("😀") == 1
    assert estimate_tokens("😀😀😀😀😀") == 5
    # Emoji mixed with words: each emoji is its own symbol token.
    assert estimate_tokens("a😀b") == 3  # a | 😀 | b
    # Punctuation and dashes are individual symbol tokens.
    assert estimate_tokens("---") == 3
    assert estimate_tokens("a-b") == 3  # a | - | b
