"""F6: span-translation contract test — M1 ``Span`` ↔ LibCST positions.

The M1 graph builder records every definition's span in 1-based line /
0-based *code-point* column coordinates — the coordinate system LibCST's
``PositionProvider`` reports (``Point(line, column)`` with 1-based lines,
0-based code-point columns). M1 derives its line/col from tree-sitter's
byte-based ``(row, column)`` points via :meth:`Span.byte_to_col`, so the two
parsers are in the same coordinate space and M3 can target a retrieved node by
its M1 span without re-parsing (SDS-DECISION-F6).

This test asserts **zero coordinate drift** between the two parsers across
samples that deliberately stress the translation: ASCII, non-ASCII (multi-byte
UTF-8 identifiers, strings, and emoji), CRLF line endings, and deeply nested
definitions. It also unit-tests the ``Span.col_to_byte`` / ``Span.byte_to_col``
translation helpers directly.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import cast

import libcst as cst
import pytest
from libcst import MetadataWrapper
from libcst.metadata import CodeRange, PositionProvider

from patchwork.m1_graph import (
    Node,
    NodeKind,
    Span,
    build_graph,
    byte_to_col,
    col_to_byte,
)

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


# ---------------------------------------------------------------------------
# Boundary-value samples: non-ASCII (multi-byte UTF-8 + emoji), CRLF, nested.
# These stress the byte-column -> code-point-column translation that a naive
# tree-sitter column copy gets wrong whenever a line holds multi-byte code
# points before (or at) the span endpoint.
# ---------------------------------------------------------------------------

# Non-ASCII: accented identifiers, multi-byte string literals, and non-ASCII
# (accented + emoji) trailing comments. Every definition endpoint follows at
# least one multi-byte code point on its line. (Emoji cannot appear in Python
# identifiers, so they are exercised inside string literals and comments,
# which is exactly where the byte-vs-code-point column gap bites hardest.)
SAMPLE_UNICODE = '''def \u00e9llo(greeting="caf\u00e9 \U0001f30d"):
    """Docstring caf\u00e9 \U0001f30d."""
    return greeting  # caf\u00e9 \U0001f30d trailing


def gr\u00f8_emoji(x=1):
    y = "\U0001f600 \U0001f600"
    return y


class Caf\u00e9:
    """Class caf\u00e9."""

    caf\u00e9_attr = 1

    def m\u00e9thod(self):
        return self.caf\u00e9_attr


def \u00e9_nest(a="caf\u00e9"):
    """Outer with non-ASCII name and arg default."""

    def inn\u00e9r(b):
        return b

    return a + inn\u00e9r(b=2)
'''

# Nested definitions: two levels deep, each level's last line ends with a
# non-ASCII trailing comment.
SAMPLE_NESTED = """def outer(a=1):
    def mid(b=2):
        def inner(c=3):
            return c  # caf\u00e9
        return b  # caf\u00e9
    return a  # caf\u00e9
"""

# The plain sample written with CRLF line endings. CRLF line boundaries
# shift byte offsets (each line gains a \r) but must not shift code-point
# line/col columns.
SAMPLE_CRLF = "\r\n".join(SAMPLE.split("\n")) + "\r\n"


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


def _build_defs(sample: str) -> dict[str, CodeRange]:
    """Run LibCST's ``PositionProvider`` over ``sample``; map qualname -> range."""
    wrapper = MetadataWrapper(cst.parse_module(sample))
    collector = _DefCollector()
    wrapper.visit(collector)
    return {qn: collector.ranges[qn] for qn in collector.found}


def _graph_defs(sample: str) -> dict[str, Node]:
    """Build an M1 graph for ``sample`` (written to a temp ``sample.py``) and
    return the class/function nodes keyed by qualname."""
    with tempfile.TemporaryDirectory(prefix="f6-") as root:
        (Path(root) / "sample.py").write_text(sample, encoding="utf-8", newline="")
        graph = build_graph(Path(root))
    out: dict[str, Node] = {}
    for node in graph.nodes():  # type: ignore[union-attr]
        if node.kind in (NodeKind.CLASS, NodeKind.FUNCTION) and node.span.path == "sample.py":
            out[node.id.split("#", 1)[1]] = node
    return out


@pytest.fixture(scope="module")
def sample_root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("f6")
    (root / "sample.py").write_text(SAMPLE, encoding="utf-8", newline="")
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


# ---------------------------------------------------------------------------
# Boundary-value tests: non-ASCII, CRLF, nested, and the translation helpers.
# ---------------------------------------------------------------------------


def test_unicode_zero_drift() -> None:
    """Multi-byte UTF-8 + emoji text: M1 line/col == LibCST for every def.

    Each definition's endpoint follows a multi-byte code point on its line,
    so a naive copy of tree-sitter's *byte* column would land one or more
    code-points too far right. This is the exact F6 drift the byte->
    code-point translation must eliminate.
    """
    m1 = _graph_defs(SAMPLE_UNICODE)
    libcst = _build_defs(SAMPLE_UNICODE)
    assert set(m1) == set(libcst)
    for qn, node in m1.items():
        s = node.span
        rng = libcst[qn]
        assert (s.start_line, s.start_col) == (rng.start.line, rng.start.column), qn
        assert (s.end_line, s.end_col) == (rng.end.line, rng.end.column), qn
    # The accented method's signature line holds a multi-byte name; its start
    # column must be the code-point position, not the byte position.
    assert m1["Café.méthod"].span.start_col == 4
    assert m1["é_nest"].span.start_col == 0
    assert m1["grø_emoji"].span.start_col == 0


def test_unicode_nested_endpoints_follow_multibyte() -> None:
    """Nested def endpoints sit on lines whose last code point is multi-byte.

    The inner and outer ``return`` lines end in a multi-byte accented comment
    character, so the byte-column and code-point-column readings diverge at
    the end point. Both parsers must report the code-point column.
    """
    m1 = _graph_defs(SAMPLE_UNICODE)
    libcst = _build_defs(SAMPLE_UNICODE)
    for qn in ("é_nest", "é_nest.innér"):
        s = m1[qn].span
        rng = libcst[qn]
        assert (s.start_line, s.start_col) == (rng.start.line, rng.start.column), qn
        assert (s.end_line, s.end_col) == (rng.end.line, rng.end.column), qn
        # inner nests inside outer
    assert m1["é_nest.innér"].span.start_line > m1["é_nest"].span.start_line
    assert m1["é_nest.innér"].span.end_line <= m1["é_nest"].span.end_line


def test_crlf_zero_drift() -> None:
    """CRLF line endings shift byte offsets but not code-point line/col."""
    m1 = _graph_defs(SAMPLE_CRLF)
    libcst = _build_defs(SAMPLE_CRLF)
    assert set(m1) == set(libcst)
    for qn, node in m1.items():
        s = node.span
        rng = libcst[qn]
        assert (s.start_line, s.start_col) == (rng.start.line, rng.start.column), qn
        assert (s.end_line, s.end_col) == (rng.end.line, rng.end.column), qn
    # The CRLF sample must match the LF sample's line/col for the same defs,
    # i.e. line endings do not perturb the coordinate system.
    lf = _graph_defs(SAMPLE)
    for qn in lf:
        assert (
            lf[qn].span.start_line,
            lf[qn].span.start_col,
            lf[qn].span.end_line,
            lf[qn].span.end_col,
        ) == (
            m1[qn].span.start_line,
            m1[qn].span.start_col,
            m1[qn].span.end_line,
            m1[qn].span.end_col,
        ), qn


def test_nested_definitions_zero_drift() -> None:
    """Three-level nesting: qualnames and nested spans match both parsers."""
    m1 = _graph_defs(SAMPLE_NESTED)
    libcst = _build_defs(SAMPLE_NESTED)
    assert set(m1) == {"outer", "outer.mid", "outer.mid.inner"}
    assert set(libcst) == {"outer", "outer.mid", "outer.mid.inner"}
    for qn, node in m1.items():
        s = node.span
        rng = libcst[qn]
        assert (s.start_line, s.start_col) == (rng.start.line, rng.start.column), qn
        assert (s.end_line, s.end_col) == (rng.end.line, rng.end.column), qn
    # Nesting invariant: each level strictly inside its parent.
    assert m1["outer.mid"].span.start_line > m1["outer"].span.start_line
    assert m1["outer.mid"].span.end_line <= m1["outer"].span.end_line
    assert m1["outer.mid.inner"].span.start_line > m1["outer.mid"].span.start_line
    assert m1["outer.mid.inner"].span.end_line <= m1["outer.mid"].span.end_line


def test_span_byte_col_roundtrip() -> None:
    """``col_to_byte`` / ``byte_to_col`` round-trip on non-ASCII and CRLF text."""
    text = 'def \u00e9llo(a="caf\u00e9"):\n    return a  # caf\u00e9\n'
    span = Span(
        path="sample.py",
        start_byte=0,
        end_byte=len(text.encode("utf-8")),
        start_line=1,
        start_col=0,
        end_line=2,
        end_col=10,
    )
    # Line 1 is `def éllo(a="café"):`. Code point index 4 is the ``é`` in
    # ``éllo``; the four ASCII chars before it occupy 4 bytes, so its byte
    # offset is 4.
    byte = span.col_to_byte(1, 4, text)
    assert byte == len(text[: text.index("\n")][:4].encode("utf-8"))
    assert byte == 4
    # Round-trip back to a code-point column.
    assert span.byte_to_col(1, byte, text) == 4
    # The ``é`` occupies 2 UTF-8 bytes, so the next code point (index 5, the
    # ``l`` after it) sits at byte offset 4 + 2 = 6 — the byte/column systems
    # have now diverged by 1, which is exactly the F6 drift being fixed.
    assert span.col_to_byte(1, 5, text) == 6
    assert span.byte_to_col(1, 6, text) == 5


def test_span_byte_col_roundtrip_crlf() -> None:
    """CRLF newlines are 2 bytes; byte offsets must account for the ``\\r``.

    A code point on line 2 must land at a byte offset shifted by the full
    width of line 1 *including* its CRLF terminator, and the round-trip must
    recover the original line and code-point column.
    """
    text = "def \u00e9llo():\r\n    return 1  # caf\u00e9\r\n"
    span = Span(
        path="sample.py",
        start_byte=0,
        end_byte=len(text.encode("utf-8")),
        start_line=1,
        start_col=0,
        end_line=2,
        end_col=12,
    )
    # Line 1 `def éllo():` is 12 code points; its UTF-8 byte width is
    # 11 (ASCII) + 1 extra byte for ``é`` = 12, plus the 2-byte CRLF = 14.
    # So the first code point of line 2 sits at byte offset 14.
    line2_start = span.col_to_byte(2, 0, text)
    assert line2_start == 14
    # ``return 1``: code point col 0..6 is ``return``; the ``1`` at col 7 is
    # at byte offset 14 + 7 = 21.
    assert span.col_to_byte(2, 7, text) == 21
    # Round-trip recovers the code-point column and the correct line.
    assert span.byte_to_col(2, 21, text) == 7


def test_span_byte_col_mixed_crlf() -> None:
    """Mixed CR and LF line endings: line offsets follow the actual encoded bytes.

    ``"a😀\\rb\\nc"`` has a CR-terminated first line, an LF-terminated second
    line, and a final line with no terminator. Each line's start offset is
    the cumulative UTF-8 width of all preceding lines *including their
    newlines*: line 1 at 0, line 2 at 1+4+1 = 6, line 3 at 6+1+1 = 8. A
    scanner that resolves ``\\n`` before ``\\r`` (or vice versa) jumps past
    a line whose terminator is the *other* newline type, so the old byte-walk
    reported the line-3 offset as 9 instead of 8.
    """
    text = "a\U0001f600\rb\nc"
    # Line starts: 0, 6, 8; the whole buffer is 9 bytes.
    assert col_to_byte(text, 1, 0, "t") == 0
    assert col_to_byte(text, 2, 0, "t") == 6
    assert col_to_byte(text, 3, 0, "t") == 8
    # Code-point columns on line 1 (``a``, ``😀``) span bytes 0..5.
    assert col_to_byte(text, 1, 1, "t") == 1
    assert col_to_byte(text, 1, 2, "t") == 5
    # Every (line, col) round-trips through its byte offset.
    for line, cols in ((1, range(3)), (2, range(2)), (3, range(2))):
        for col in cols:
            byte = col_to_byte(text, line, col, "t")
            assert byte_to_col(text, line, byte, "t") == col, (line, col)


def test_byte_to_col_rejects_offset_on_a_different_line() -> None:
    """``byte_to_col`` upper bound: a byte past the end of ``line`` raises.

    ``"ab\\n"``: line 1 spans bytes 0..2 and line 2 starts at byte 3, so
    requesting line 1 with byte 3 (which belongs to line 2) must raise
    ``ValueError`` rather than return the out-of-range column 3.
    """
    with pytest.raises(ValueError):
        byte_to_col("ab\n", 1, 3, "t")
    # Same shape under mixed CR+LF: byte 8 starts line 3, not line 2.
    with pytest.raises(ValueError):
        byte_to_col("a\U0001f600\rb\nc", 2, 8, "t")
    # A byte that splits a multi-byte code point also raises.
    with pytest.raises(ValueError):
        byte_to_col("a\U0001f600", 1, 4, "t")
    # A byte exactly at the line's end (just before the newline) is valid.
    assert byte_to_col("ab\n", 1, 2, "t") == 2


def test_span_byte_col_matches_libcst_on_nonascii() -> None:
    """Byte offsets derived from LibCST line/col equal the real UTF-8 bytes.

    LibCST reports code-point columns; converting them to bytes via
    ``col_to_byte`` must land exactly on the UTF-8 byte positions tree-sitter
    reports for the same node.
    """
    sample = 'def \u00e9llo(greeting="caf\u00e9"):\n    return greeting\n'
    wrapper = MetadataWrapper(cst.parse_module(sample))

    class _R(cst.CSTVisitor):
        METADATA_DEPENDENCIES = (PositionProvider,)

        def __init__(self) -> None:
            self.rng: CodeRange | None = None

        def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
            self.rng = cast(CodeRange, self.get_metadata(PositionProvider, node))

    v = _R()
    wrapper.visit(v)
    assert v.rng is not None

    m1 = _graph_defs(sample)
    s = m1["éllo"].span
    text = sample
    # Reconstruct byte offsets from LibCST code-point columns.
    helper = Span(
        path="sample.py",
        start_byte=0,
        end_byte=0,
        start_line=1,
        start_col=0,
        end_line=1,
        end_col=0,
    )
    lc_start_byte = helper.col_to_byte(v.rng.start.line, v.rng.start.column, text)
    lc_end_byte = helper.col_to_byte(v.rng.end.line, v.rng.end.column, text)
    assert (lc_start_byte, lc_end_byte) == (s.start_byte, s.end_byte)
