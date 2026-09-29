"""F6: span-translation contract test — M1 ``Span`` ↔ LibCST positions.

The M1 graph builder records every definition's span in 1-based line /
0-based column coordinates (tree-sitter convention). LibCST's
``PositionProvider`` uses the identical convention (``Point(line, column)``
with 1-based lines, 0-based columns). This test asserts **zero coordinate
drift** between the two parsers across a sample module covering classes,
functions, decorated functions, multiline signatures, and docstrings, so
that M3 can target a retrieved node by its M1 span without re-parsing
(SDS-DECISION-F6).
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import libcst as cst
import pytest
from libcst import MetadataWrapper
from libcst.metadata import CodeRange, PositionProvider

from patchwork.m1_graph import Node, NodeKind, build_graph

SAMPLE = '''"""Sample module exercising the F6 span-translation contract."""


def plain_function(a: int, b: int) -> int:
    """Add two integers."""
    return a + b


def _decorator(func):
    return func


@_decorator
def decorated_function(
    x: int,
    y: str,
    z: list[str] | None = None,
) -> tuple[int, str]:
    """Decorated function with a multiline signature."""
    return x, y


class Base:
    """Base class docstring."""

    class_attr = 1

    def method(self, value: int) -> int:
        """A simple method."""
        return value * 2


class Child(Base):
    """Child class with a multiline def and a nested function."""

    def multiline_method(
        self,
        first: int,
        second: int,
        *,
        third: int = 0,
    ) -> int:
        """Multiline signature method with a nested helper."""

        def nested_helper(n: int) -> int:
            return n + 1

        return first + second + third + nested_helper(1)
'''

LINES = SAMPLE.splitlines()

EXPECTED_QUALNAMES = {
    "plain_function",
    "_decorator",
    "decorated_function",
    "Base",
    "Base.method",
    "Child",
    "Child.multiline_method",
    "Child.multiline_method.nested_helper",
}


class _DefCollector(cst.CSTVisitor):
    """Collect ClassDef/FunctionDef nodes with M1-style dotted qualnames."""

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self) -> None:
        self.found: dict[str, cst.ClassDef | cst.FunctionDef] = {}
        self.ranges: dict[str, CodeRange] = {}
        self._stack: list[str] = []

    def _qualname(self, name: str) -> str:
        return f"{self._stack[-1]}.{name}" if self._stack else name

    def visit_FunctionDef(self, node: cst.FunctionDef) -> bool:
        qn = self._qualname(node.name.value)
        self.found[qn] = node
        self.ranges[qn] = cast(CodeRange, self.get_metadata(PositionProvider, node))
        self._stack.append(qn)
        return True

    def leave_FunctionDef(self, original_node: cst.FunctionDef) -> None:
        self._stack.pop()

    def visit_ClassDef(self, node: cst.ClassDef) -> bool:
        qn = self._qualname(node.name.value)
        self.found[qn] = node
        self.ranges[qn] = cast(CodeRange, self.get_metadata(PositionProvider, node))
        self._stack.append(qn)
        return True

    def leave_ClassDef(self, original_node: cst.ClassDef) -> None:
        self._stack.pop()


@pytest.fixture(scope="module")
def sample_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("f6")
    (root / "sample.py").write_text(SAMPLE, encoding="utf-8")
    return root


@pytest.fixture(scope="module")
def graph(sample_root: Path) -> object:
    return build_graph(sample_root)


@pytest.fixture(scope="module")
def libcst_defs() -> dict[str, tuple[cst.ClassDef | cst.FunctionDef, CodeRange]]:
    tree = cst.parse_module(SAMPLE)
    wrapper = MetadataWrapper(tree)
    collector = _DefCollector()
    wrapper.visit(collector)
    return {qn: (node, collector.ranges[qn]) for qn, node in collector.found.items()}


def _m1_defs(graph: object) -> dict[str, Node]:
    """All class/function nodes of the sample module, keyed by qualname."""
    out: dict[str, Node] = {}
    for node in graph.nodes():  # type: ignore[union-attr]
        if node.kind in (NodeKind.CLASS, NodeKind.FUNCTION) and node.span.path == "sample.py":
            out[node.id.split("#", 1)[1]] = node
    return out


def test_both_parsers_find_the_same_definitions(graph: object, libcst_defs: object) -> None:
    assert set(_m1_defs(graph)) == EXPECTED_QUALNAMES
    assert set(libcst_defs) == EXPECTED_QUALNAMES  # type: ignore[arg-type]


def test_zero_coordinate_drift_across_all_definitions(
    graph: object, libcst_defs: dict[str, tuple[cst.ClassDef | cst.FunctionDef, CodeRange]]
) -> None:
    """M1 Span (1-based line, 0-based col) == LibCST CodeRange for every def."""
    for qn, node in _m1_defs(graph).items():
        _, rng = libcst_defs[qn]
        s = node.span
        assert (s.start_line, s.start_col) == (rng.start.line, rng.start.column), qn
        assert (s.end_line, s.end_col) == (rng.end.line, rng.end.column), qn


def test_span_text_matches_libcst_segment(
    graph: object, libcst_defs: dict[str, tuple[cst.ClassDef | cst.FunctionDef, CodeRange]]
) -> None:
    """Line:col coordinates agree on the exact source segment.

    We compare the text extracted via M1 line:col against the text extracted
    via LibCST line:col.  Both are derived from the in-memory ``SAMPLE``
    string (LF-only), so the comparison is platform-independent even though
    the on-disk file may have CRLF (which would shift byte offsets).
    """
    for qn, node in _m1_defs(graph).items():
        _, rng = libcst_defs[qn]
        s = node.span
        # Extract the source segment using M1 line:col (1-based line, 0-based col).
        m1_lines = LINES[s.start_line - 1 : s.end_line]
        m1_seg = "\n".join(m1_lines)
        m1_seg = m1_seg[s.start_col :]
        m1_seg = m1_seg[: len(m1_seg) - (len(m1_lines[-1]) - s.end_col)]
        # Extract the same segment using LibCST line:col.
        lc_lines = LINES[rng.start.line - 1 : rng.end.line]
        lc_seg = "\n".join(lc_lines)
        lc_seg = lc_seg[rng.start.column :]
        lc_seg = lc_seg[: len(lc_seg) - (len(lc_lines[-1]) - rng.end.column)]
        assert m1_seg == lc_seg, qn


def test_decorated_function_span_excludes_decorators(
    graph: object, libcst_defs: dict[str, tuple[cst.ClassDef | cst.FunctionDef, CodeRange]]
) -> None:
    """Both parsers start the FunctionDef at the ``def`` line, not the decorator."""
    node = _m1_defs(graph)["decorated_function"]
    s = node.span
    assert LINES[s.start_line - 1].lstrip().startswith("def decorated_function")
    assert LINES[s.start_line - 2].lstrip() == "@_decorator"
    _, rng = libcst_defs["decorated_function"]
    assert rng.start.line == s.start_line  # type: ignore[union-attr]
    assert rng.start.column == s.start_col  # type: ignore[union-attr]


def test_multiline_signature_span(graph: object) -> None:
    """A multiline def spans from the ``def`` line to the last body line."""
    node = _m1_defs(graph)["Child.multiline_method"]
    s = node.span
    assert LINES[s.start_line - 1].lstrip() == "def multiline_method("
    assert LINES[s.end_line - 1].lstrip() == "return first + second + third + nested_helper(1)"
    assert s.end_col == len(LINES[s.end_line - 1])
    assert s.end_line - s.start_line >= 8  # signature + body really span multiple lines


def test_nested_method_span_is_inside_parent(graph: object) -> None:
    """Nested def: qualname matches M1 convention and span nests in the parent."""
    node = _m1_defs(graph)["Child.multiline_method.nested_helper"]
    s = node.span
    assert LINES[s.start_line - 1].lstrip() == "def nested_helper(n: int) -> int:"
    assert LINES[s.end_line - 1].lstrip() == "return n + 1"
    parent = _m1_defs(graph)["Child.multiline_method"].span
    assert parent.start_line < s.start_line
    assert s.end_line <= parent.end_line


def test_docstrings_captured(graph: object) -> None:
    defs = _m1_defs(graph)
    assert defs["plain_function"].docstring == "Add two integers."
    assert defs["decorated_function"].docstring == "Decorated function with a multiline signature."
    assert defs["Base"].docstring == "Base class docstring."
    assert (
        defs["Child.multiline_method"].docstring
        == "Multiline signature method with a nested helper."
    )
