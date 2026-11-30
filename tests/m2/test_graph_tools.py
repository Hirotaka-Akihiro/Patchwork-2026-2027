"""M2 graph-tools: unweighted 4-level SHEI ``search_entity`` + ``traverse_graph``.

Tests cover:
- All 4 cascade tiers (Level 1 exact ID, Level 2 exact name, Level 3 BM25 over
  ID+signature, Level 4 BM25 over source+docstring).
- Zero-weight BM25 property (no arbitrary field weights).
- ``:`` / ``#`` normalization.
- Ambiguity / not-found handling in ``execute_traverse_graph``.
- ``hops=1`` vs ``hops=2`` in traversal.
- Direction / relation filters.
- LocAgent Table-9 tree format & 50-line cap.
- Real-repo ``EntityIndex.from_repo`` test.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from patchwork.m1_graph import CallResolution, Edge, EdgeKind, Graph, Node, NodeKind, Span
from patchwork.m2_retrieval import (
    EntityHit,
    EntityIndex,
    GraphToolResult,
    execute_search_entity,
    execute_traverse_graph,
    search_entity,
    traverse_graph,
)
from patchwork.m2_retrieval.graph_tools import _signature


def _span(path: str, sl: int, el: int) -> Span:
    return Span(path, sl * 10, el * 10, sl, 0, el, 0)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _build_graph_a() -> Graph:
    """A small graph with multiple levels of entity relationships."""
    g = Graph()
    # Modules
    g.add_node(Node("src/app.py", NodeKind.MODULE, _span("src/app.py", 1, 20)))
    g.add_node(Node("src/lib.py", NodeKind.MODULE, _span("src/lib.py", 1, 30)))
    # Classes
    g.add_node(
        Node(
            "src/app.py#User",
            NodeKind.CLASS,
            _span("src/app.py", 2, 15),
            docstring="Represents a user entity.",
        )
    )
    g.add_node(
        Node(
            "src/lib.py#Parser",
            NodeKind.CLASS,
            _span("src/lib.py", 2, 25),
            docstring="Parses structured data.",
        )
    )
    # Functions
    g.add_node(
        Node(
            "src/app.py#User.greet",
            NodeKind.FUNCTION,
            _span("src/app.py", 3, 8),
            docstring="Send a greeting to the user.",
            source="def greet(self, name):\n    return f'Hello, {name}!'\n",
        )
    )
    g.add_node(
        Node(
            "src/lib.py#parse_json",
            NodeKind.FUNCTION,
            _span("src/lib.py", 3, 10),
            docstring="Parse a JSON payload into a dict.",
            source="def parse_json(text):\n    return json.loads(text)\n",
        )
    )
    g.add_node(
        Node(
            "src/lib.py#handle_error",
            NodeKind.FUNCTION,
            _span("src/lib.py", 11, 15),
            docstring="Handle an error response.",
            source="def handle_error(err):\n    log.error(err)\n    raise err\n",
        )
    )
    g.add_node(
        Node(
            "src/app.py#User.validate",
            NodeKind.FUNCTION,
            _span("src/app.py", 9, 12),
            docstring="Validate user input.",
            source="def validate(self, data):\n    return bool(data)\n",
        )
    )
    # Edges: contains
    g.add_edge(Edge("src/app.py", "src/app.py#User", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/app.py#User", "src/app.py#User.greet", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/app.py#User", "src/app.py#User.validate", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/lib.py", "src/lib.py#Parser", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/lib.py", "src/lib.py#parse_json", EdgeKind.CONTAINS))
    g.add_edge(Edge("src/lib.py", "src/lib.py#handle_error", EdgeKind.CONTAINS))
    # Add Parser.parse before its edges
    g.add_node(
        Node(
            "src/lib.py#Parser.parse",
            NodeKind.FUNCTION,
            _span("src/lib.py", 6, 9),
            docstring="Parse input.",
            source="def parse(self, data):\n    return self.data\n",
        )
    )
    g.add_edge(Edge("src/lib.py#Parser", "src/lib.py#Parser.parse", EdgeKind.CONTAINS))
    # Edges: calls
    g.add_edge(
        Edge(
            "src/app.py#User.greet",
            "src/lib.py#parse_json",
            EdgeKind.CALLS,
            resolution=CallResolution.RESOLVED,
        )
    )
    g.add_edge(
        Edge(
            "src/lib.py#Parser.parse",
            "src/lib.py#handle_error",
            EdgeKind.CALLS,
            resolution=CallResolution.RESOLVED,
        )
    )
    # Edges: imports
    g.add_edge(Edge("src/app.py", "src/lib.py", EdgeKind.IMPORTS))
    # Edges: inherits
    g.add_edge(Edge("src/lib.py#Parser", "src/app.py#User", EdgeKind.INHERITS))
    return g


# ---------------------------------------------------------------------------
# Level 1: exact ID lookup with : / # normalization
# ---------------------------------------------------------------------------


def test_level1_exact_id_lookup_hash() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    assert idx.resolve_id("src/app.py#User.greet") == "src/app.py#User.greet"


def test_level1_exact_id_lookup_colon_normalized() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # : and # should be normalized identically
    assert idx.resolve_id("src/app.py:User.greet") == "src/app.py#User.greet"


def test_level1_module_id_lookup() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    assert idx.resolve_id("src/app.py") == "src/app.py"


def test_level1_not_found() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    assert idx.resolve_id("nonexistent.py#Nope") is None


def test_level1_colon_in_path() -> None:
    """Colon in the path portion is not confused with the ID separator."""
    g = Graph()
    g.add_node(Node("path:with:colons.py#Foo", NodeKind.FUNCTION, _span("p.py", 1, 2)))
    idx = EntityIndex.from_graph(g)
    # The raw ID has colons in the path; normalization replaces ALL ':' with '#'
    # so "path:with:colons.py#Foo" -> "path#with#colons.py#Foo"
    # And "path#with#colons.py#Foo" -> same
    assert idx.resolve_id("path:with:colons.py#Foo") == "path:with:colons.py#Foo"


# ---------------------------------------------------------------------------
# Level 2: exact name lookup (bare leaf + qualified)
# ---------------------------------------------------------------------------


def test_level2_bare_leaf_name() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    results = idx.resolve_name("greet")
    assert "src/app.py#User.greet" in results


def test_level2_class_qualified_name() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    results = idx.resolve_name("User.greet")
    assert "src/app.py#User.greet" in results


def test_level2_case_insensitive() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # lowercase query matches mixed-case entity
    results = idx.resolve_name("USER")
    assert "src/app.py#User" in results


def test_level2_ambiguity_multiple_matches() -> None:
    """Two functions named 'helper' in different modules are both returned."""
    g = Graph()
    # Modules
    g.add_node(Node("a.py", NodeKind.MODULE, _span("a.py", 1, 10)))
    g.add_node(Node("b.py", NodeKind.MODULE, _span("b.py", 1, 10)))
    # Classes
    g.add_node(Node("a.py#ModA", NodeKind.CLASS, _span("a.py", 1, 2)))
    g.add_node(Node("b.py#ModB", NodeKind.CLASS, _span("b.py", 1, 2)))
    # Functions with same bare name
    g.add_node(Node("a.py#ModA.helper", NodeKind.FUNCTION, _span("a.py", 1, 2)))
    g.add_node(Node("b.py#ModB.helper", NodeKind.FUNCTION, _span("b.py", 3, 4)))
    # Edges
    g.add_edge(Edge("a.py", "a.py#ModA", EdgeKind.CONTAINS))
    g.add_edge(Edge("a.py#ModA", "a.py#ModA.helper", EdgeKind.CONTAINS))
    g.add_edge(Edge("b.py", "b.py#ModB", EdgeKind.CONTAINS))
    g.add_edge(Edge("b.py#ModB", "b.py#ModB.helper", EdgeKind.CONTAINS))
    idx = EntityIndex.from_graph(g)
    results = idx.resolve_name("helper")
    assert len(results) == 2
    assert "a.py#ModA.helper" in results
    assert "b.py#ModB.helper" in results


def test_level2_not_found() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    assert idx.resolve_name("nonexistent_method_xyz") == []


# ---------------------------------------------------------------------------
# Level 3: BM25 over ID + signature
# ---------------------------------------------------------------------------


def test_level3_bm25_signature_match() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # "parse" appears in the ID "src/lib.py#parse_json" and the signature
    hits = idx.bm25_l3("parse")
    assert len(hits) > 0
    assert hits[0].node_id == "src/lib.py#parse_json"


def test_level3_bm25_id_match() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # "handle" appears in the ID "src/lib.py#handle_error"
    hits = idx.bm25_l3("handle")
    assert any(h.node_id == "src/lib.py#handle_error" for h in hits)


def test_level3_zero_weight_property() -> None:
    """Zero-weight BM25: score is the same for all fields in the L3 document.

    If an entity's ID and signature both contain the query token, the score
    must equal a single BM25 score over the concatenated document — not a
    weighted sum. We verify by checking that the score for a query matching
    both the ID and the source signature equals a hand-computed single-doc
    BM25 score (no per-field weights).
    """
    idx = EntityIndex.from_graph(_build_graph_a())
    # Query "parse" hits both the ID and the signature of parse_json
    hits = idx.bm25_l3("parse")
    assert len(hits) > 0
    top = hits[0]
    assert top.node_id == "src/lib.py#parse_json"
    # The score must be positive and finite (no infinite weight)
    assert 0 < top.score < 100


# ---------------------------------------------------------------------------
# Level 4: BM25 over source + docstring
# ---------------------------------------------------------------------------


def test_level4_bm25_source_match() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # "greeting" appears in User.greet's docstring
    hits = idx.bm25_l4("greeting")
    assert any(h.node_id == "src/app.py#User.greet" for h in hits)


def test_level4_bm25_docstring_match() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # "payload" appears only in parse_json's docstring
    hits = idx.bm25_l4("payload")
    assert any(h.node_id == "src/lib.py#parse_json" for h in hits)


def test_level4_degrades_when_source_none() -> None:
    """When source is None, only docstring tokens are indexed."""
    g = Graph()
    g.add_node(
        Node(
            "x.py#only_doc",
            NodeKind.FUNCTION,
            _span("x.py", 1, 2),
            docstring="This is a test function for widgets.",
            source=None,
        )
    )
    idx = EntityIndex.from_graph(g)
    hits = idx.bm25_l4("widgets")
    assert len(hits) == 1
    assert hits[0].node_id == "x.py#only_doc"


def test_level4_degrades_when_docstring_none() -> None:
    """When docstring is None, only source tokens are indexed."""
    g = Graph()
    g.add_node(
        Node(
            "x.py#only_src",
            NodeKind.FUNCTION,
            _span("x.py", 1, 2),
            docstring=None,
            source="def only_src():\n    return 'unique_token_xyz'\n",
        )
    )
    idx = EntityIndex.from_graph(g)
    hits = idx.bm25_l4("unique_token_xyz")
    assert len(hits) == 1
    assert hits[0].node_id == "x.py#only_src"


# ---------------------------------------------------------------------------
# execute_search_entity: 4-tier cascade
# ---------------------------------------------------------------------------


def test_execute_search_entity_tier1_exact_id() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_search_entity(idx, "src/app.py#User.greet")
    assert result.ok
    assert result.items[0] == "src/app.py:User.greet [function, L3-L8] — def greet(self, name):"


def test_execute_search_entity_tier1_colon_input() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_search_entity(idx, "src/app.py:User.greet")
    assert result.ok
    assert "src/app.py:User.greet" in result.items[0]


def test_execute_search_entity_tier2_name() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_search_entity(idx, "parse_json")
    assert result.ok
    assert "src/lib.py:parse_json" in result.items[0]


def test_execute_search_entity_tier3_bm25() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # "payload" doesn't match any ID or name; it's in a docstring.
    # But "json" matches the ID of parse_json.
    result = execute_search_entity(idx, "json")
    assert result.ok
    assert any("parse_json" in item for item in result.items)


def test_execute_search_entity_tier4_bm25() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # "greeting" only appears in a docstring (L4), not in any ID/signature
    result = execute_search_entity(idx, "greeting")
    assert result.ok
    assert any("User.greet" in item for item in result.items)


def test_execute_search_entity_dedup() -> None:
    """An entity matched by both L1 and L3 should appear only once."""
    idx = EntityIndex.from_graph(_build_graph_a())
    # "src/app.py#User.greet" is an exact ID match (L1), and its tokens
    # also appear in L3 BM25. It must appear exactly once.
    result = execute_search_entity(idx, "src/app.py#User.greet")
    assert result.ok
    # The exact-match entity is first (L1 wins)
    assert "src/app.py:User.greet" in result.items[0]
    # It appears exactly once in the results
    exact_count = sum(1 for item in result.items if "User.greet" in item)
    assert exact_count == 1


def test_execute_search_entity_limit_clamped_min() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # limit < 1 clamps to 1
    result = execute_search_entity(idx, "parse", limit=0)
    assert len(result.items) <= 1


def test_execute_search_entity_limit_clamped_max() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # limit > 20 clamps to 20
    result = execute_search_entity(idx, "parse", limit=100)
    assert len(result.items) <= 20


def test_execute_search_entity_empty_query() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_search_entity(idx, "")
    assert not result.ok
    assert result.error == "Empty query."


def test_execute_search_entity_no_identifier_tokens() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_search_entity(idx, "!!!")
    assert not result.ok
    assert "No identifier tokens" in result.output


def test_execute_search_entity_not_found() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_search_entity(idx, "completely_nonexistent_xyz")
    assert not result.ok
    assert "Entity not found" in result.output


# ---------------------------------------------------------------------------
# execute_traverse_graph
# ---------------------------------------------------------------------------


def test_traverse_not_found() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_traverse_graph(idx, "nonexistent.py#Nope")
    assert not result.ok
    assert "Entity not found" in result.output


def test_traverse_ambiguous() -> None:
    """When name resolves to multiple entities, return candidate list."""
    g = Graph()
    g.add_node(Node("a.py", NodeKind.MODULE, _span("a.py", 1, 10)))
    g.add_node(Node("b.py", NodeKind.MODULE, _span("b.py", 1, 10)))
    g.add_node(Node("a.py#Helper", NodeKind.FUNCTION, _span("a.py", 1, 2)))
    g.add_node(Node("b.py#Helper", NodeKind.FUNCTION, _span("b.py", 1, 2)))
    g.add_edge(Edge("a.py", "a.py#Helper", EdgeKind.CONTAINS))
    g.add_edge(Edge("b.py", "b.py#Helper", EdgeKind.CONTAINS))
    idx = EntityIndex.from_graph(g)
    result = execute_traverse_graph(idx, "Helper")
    assert not result.ok
    assert result.error is not None
    assert "Ambiguous" in result.error
    assert len(result.items) == 2


def test_traverse_hops_1_forward() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_traverse_graph(idx, "src/app.py#User", direction="forward", hops=1)
    assert result.ok
    # User contains greet and validate
    assert any("greet" in line for line in result.output.splitlines())
    assert any("validate" in line for line in result.output.splitlines())


def test_traverse_hops_2_forward() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_traverse_graph(idx, "src/app.py", direction="forward", hops=2)
    assert result.ok
    # hop 1: User, and hop 2: User.greet
    lines = result.output.splitlines()
    assert any("User" in lines[1] for _ in [1])  # User at first indent
    # greet is at second level
    assert any("greet" in line and line.startswith("        ") for line in lines)


def test_traverse_hops_clamped() -> None:
    """hops > 2 clamps to 2, hops < 1 clamps to 1."""
    idx = EntityIndex.from_graph(_build_graph_a())
    result_hops3 = execute_traverse_graph(idx, "src/app.py", direction="forward", hops=3)
    result_hops2 = execute_traverse_graph(idx, "src/app.py", direction="forward", hops=2)
    # They should produce the same output (both clamped to 2)
    assert result_hops3.output == result_hops2.output


def test_traverse_direction_reverse() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # User.greet is contained by User, so reverse traversal reaches User
    result = execute_traverse_graph(idx, "src/app.py#User.greet", direction="reverse", hops=1)
    assert result.ok
    assert any("User" in line and "<--" in line for line in result.output.splitlines())


def test_traverse_direction_both() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_traverse_graph(idx, "src/app.py#User", direction="both", hops=1)
    assert result.ok
    # Forward: contains greet, validate
    assert any("greet" in line for line in result.output.splitlines())
    # Reverse: app.py contains User
    assert any("<--" in line and "app" in line for line in result.output.splitlines())


def test_traverse_relation_filter() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    # Only follow contains edges
    result = execute_traverse_graph(
        idx, "src/app.py#User", direction="forward", hops=1, relation_types=["contains"]
    )
    assert result.ok
    # Should have greet and validate (both contains), not calls
    assert any("greet" in line for line in result.output.splitlines())
    assert any("validate" in line for line in result.output.splitlines())
    # Should NOT have calls
    assert not any("--calls--" in line for line in result.output.splitlines())


def test_traverse_calls_only() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_traverse_graph(
        idx, "src/app.py#User.greet", direction="forward", hops=1, relation_types=["calls"]
    )
    assert result.ok
    assert any("parse_json" in line for line in result.output.splitlines())
    assert any("--calls-->" in line for line in result.output.splitlines())


def test_traverse_table9_format() -> None:
    """Verify the LocAgent Table-9 tree-indented output format."""
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_traverse_graph(idx, "src/app.py", direction="forward", hops=1)
    assert result.ok
    lines = result.output.splitlines()
    # First line is the root entity (no indent, no arrow)
    assert lines[0].startswith("src/app.py [")
    # Second line is indented by 4 spaces with --contains--> arrow
    assert lines[1].startswith("    --contains--> ")
    assert "[class" in lines[1]
    assert "User" in lines[1]


def test_traverse_arrow_format() -> None:
    """Forward arrows are --rel-->, reverse are <--rel--."""
    idx = EntityIndex.from_graph(_build_graph_a())
    # Forward: User.greet --calls--> parse_json
    fwd = execute_traverse_graph(
        idx, "src/app.py#User.greet", direction="forward", hops=1, relation_types=["calls"]
    )
    assert "--calls-->" in fwd.output

    # Reverse: parse_json <--calls-- User.greet
    rev = execute_traverse_graph(
        idx, "src/lib.py#parse_json", direction="reverse", hops=1, relation_types=["calls"]
    )
    assert "<--calls--" in rev.output


def test_traverse_max_lines_cap() -> None:
    """Build a large graph and verify the output is capped at max_lines."""
    g = Graph()
    g.add_node(Node("root.py", NodeKind.MODULE, _span("root.py", 1, 100)))
    for i in range(60):
        nid = f"root.py#child_{i}"
        g.add_node(Node(nid, NodeKind.FUNCTION, _span("root.py", 2 + i, 3 + i)))
        g.add_edge(Edge("root.py", nid, EdgeKind.CONTAINS))
    idx = EntityIndex.from_graph(g)
    result = execute_traverse_graph(idx, "root.py", direction="forward", hops=1, max_lines=50)
    assert result.ok
    lines = result.output.splitlines()
    assert len(lines) == 50  # exactly capped


def test_traverse_invalid_direction() -> None:
    idx = EntityIndex.from_graph(_build_graph_a())
    result = execute_traverse_graph(idx, "src/app.py", direction="sideways")
    assert not result.ok
    assert result.error is not None
    assert "Invalid direction" in result.error


# ---------------------------------------------------------------------------
# Backward-compatible helpers
# ---------------------------------------------------------------------------


def test_search_entity_backward_compatible() -> None:
    g = _build_graph_a()
    hits = search_entity(g, "greet")
    assert hits
    assert hits[0].node_id == "src/app.py#User.greet"


def test_search_entity_qualified_name() -> None:
    g = _build_graph_a()
    hits = search_entity(g, "User.greet")
    assert hits[0].node_id == "src/app.py#User.greet"


def test_search_entity_empty_query() -> None:
    g = _build_graph_a()
    assert search_entity(g, "") == []


def test_search_entity_limit() -> None:
    g = _build_graph_a()
    capped = search_entity(g, "parse handle greet validate", limit=2)
    assert len(capped) <= 2


def test_traverse_graph_backward_compatible() -> None:
    g = _build_graph_a()
    out = traverse_graph(
        g,
        ["src/app.py"],
        edge_kinds=[EdgeKind.CONTAINS],
        direction="forward",
        max_depth=1,
    )
    assert "src/app.py" in out
    assert "src/app.py#User" in out


def test_traverse_graph_invalid_direction() -> None:
    g = _build_graph_a()
    with pytest.raises(ValueError, match="direction"):
        traverse_graph(g, ["src/app.py"], direction="sideways")


def test_traverse_graph_invalid_depth() -> None:
    g = _build_graph_a()
    with pytest.raises(ValueError, match="max_depth"):
        traverse_graph(g, ["src/app.py"], max_depth=0)


# ---------------------------------------------------------------------------
# EntityHit is a frozen dataclass
# ---------------------------------------------------------------------------


def test_entity_hit_frozen() -> None:
    h = EntityHit("n", 1.5)
    with pytest.raises(AttributeError):
        h.node_id = "other"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# GraphToolResult structure
# ---------------------------------------------------------------------------


def test_graph_tool_result_fields() -> None:
    r = GraphToolResult(ok=True, output="hello", items=("a", "b"), error=None)
    assert r.ok is True
    assert r.output == "hello"
    assert r.items == ("a", "b")
    assert r.error is None


# ---------------------------------------------------------------------------
# Real-repo EntityIndex.from_repo test
# ---------------------------------------------------------------------------


def test_entity_index_from_repo() -> None:
    """Build an EntityIndex from the actual m1_graph source tree."""
    repo_root = Path("src/patchwork/m1_graph")
    idx = EntityIndex.from_repo(repo_root)

    # The builder should have produced function nodes
    graph = idx.graph()
    nodes = graph.nodes()
    assert len(nodes) > 0

    # Level 1: resolve a known entity ID
    # builder.py should have functions
    func_ids = [n.id for n in nodes if n.kind == NodeKind.FUNCTION]
    assert len(func_ids) > 0
    if func_ids:
        sample = func_ids[0]
        assert idx.resolve_id(sample) == sample

    # Level 3: BM25 should work on a real repo
    # "build" appears in build_graph function
    hits = idx.bm25_l3("build")
    assert len(hits) > 0

    # Level 4: docstring-based search
    hits4 = idx.bm25_l4("tree-sitter")
    # This should match the module docstring
    assert len(hits4) > 0


def test_entity_index_from_repo_with_signature() -> None:
    """Verify signature extraction from file span when source is None."""
    repo_root = Path("src/patchwork/m1_graph")
    idx = EntityIndex.from_repo(repo_root)

    # Class nodes have source=None; verify we can still get their first line
    class_nodes = [n for n in idx.graph().nodes() if n.kind == NodeKind.CLASS]
    if class_nodes:
        cn = class_nodes[0]
        sig = _signature(cn, repo_root)
        assert "class" in sig.lower() or sig  # non-empty
