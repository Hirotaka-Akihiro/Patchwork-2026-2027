"""M1: typed property-graph model for code structure.

Node kinds: module, class, function, field.
Node ids are repo-relative, dotted: ``path#symbol`` (e.g. ``src/app.py#User.greet``).
Edge kinds: contains, calls, imports, defines, inherits. ``calls`` edges carry a
resolution status (resolved | ambiguous | unresolved) plus candidate ids for
ambiguous calls. ``inherits`` edges link a class to each resolved in-repo base
class (external / unresolved bases are omitted, matching the C3 MRO walk).

Spans carry two coordinate systems:

* ``start_byte`` / ``end_byte`` — offsets into the UTF-8 encoded file
  (tree-sitter's native byte offsets).
* ``start_line``/``start_col`` / ``end_line``/``end_col`` — 1-based line /
  0-based *code-point* column (LibCST ``Point`` convention). Lines are
  split on universal newlines (LF, CRLF, or CR).

These are the coordinates LibCST's ``PositionProvider`` reports, so a
LibCST consumer can address a node by its span directly (F6).
:meth:`Span.col_to_byte` / :meth:`Span.byte_to_col` translate between the
two column systems for a given file text; they are pure (no file I/O) and
round-trip exactly, including on non-ASCII text.

A ``(path, line)`` traceback frame maps onto nodes via
:meth:`Graph.node_at` (M4 reservation).

Serialization is deterministic: canonical JSON (sorted keys, fixed
separators) and a sha256 content hash over it.
"""

from __future__ import annotations

import functools
import hashlib
import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class NodeKind(StrEnum):
    MODULE = "module"
    CLASS = "class"
    FUNCTION = "function"
    FIELD = "field"


class EdgeKind(StrEnum):
    CONTAINS = "contains"
    CALLS = "calls"
    IMPORTS = "imports"
    DEFINES = "defines"
    INHERITS = "inherits"


class CallResolution(StrEnum):
    RESOLVED = "resolved"
    AMBIGUOUS = "ambiguous"
    UNRESOLVED = "unresolved"


class GraphError(ValueError):
    """Raised on graph invariant violations."""


# ---------------------------------------------------------------------------
# Coordinate translation (F6): code-point line/col <-> UTF-8 byte offsets.
#
# Both parsers operate on the same source text but address positions
# differently: tree-sitter's ``Point(row, column)`` column counts UTF-8
# *bytes* on the line, while LibCST's ``Point(line, column)`` column counts
# *code points*. These functions bridge the two. Lines are split on
# universal newlines (``str.splitlines``), matching both parsers; on ASCII
# text the two column systems coincide.
# ---------------------------------------------------------------------------


def _line_byte_offsets(text: str) -> list[int]:
    """UTF-8 byte offset of the start of each 1-based line of ``text``.

    Returns a list indexed ``0..n-1`` where ``n`` is the number of lines
    (``len(text.splitlines())``). ``offsets[i]`` is the UTF-8 byte offset of
    the first character of line ``i + 1``. Newline width is taken from the
    *actual* encoded bytes, so LF, CRLF, and CR line endings all offset
    subsequent lines correctly.
    """
    offsets: list[int] = []
    pos = 0
    for line in text.splitlines(keepends=True):
        offsets.append(pos)
        pos += len(line.encode("utf-8"))
    return offsets


@functools.lru_cache(maxsize=16)
def _text_layout(text: str) -> tuple[bytes, tuple[str, ...], tuple[int, ...]]:
    """Encoded bytes, lines and line start offsets of ``text``, computed once per text.

    The graph builder converts the position of every node in a file, so without this
    cache each conversion re-encoded and re-split the whole file.
    """
    return text.encode("utf-8"), tuple(text.splitlines()), tuple(_line_byte_offsets(text))


def _validate_position(line: int, col: int, text: str, path: str) -> None:
    lines = _text_layout(text)[1]
    if not 1 <= line <= len(lines):
        raise ValueError(f"line {line} out of range for {path}")
    if not 0 <= col <= len(lines[line - 1]):
        raise ValueError(f"column {col} out of range for line {line} of {path}")


def col_to_byte(text: str, line: int, col: int, path: str = "<memory>") -> int:
    """Map a ``(line, col)`` code-point position to a UTF-8 byte offset.

    ``line`` is 1-based; ``col`` is a 0-based code-point offset within that
    line (LibCST ``Point`` convention). Raises :class:`ValueError` when the
    position is out of range.
    """
    _validate_position(line, col, text, path)
    _, lines, offsets = _text_layout(text)
    line_start = offsets[line - 1]
    return line_start + len(lines[line - 1][:col].encode("utf-8"))


def byte_to_col(text: str, line: int, byte: int, path: str = "<memory>") -> int:
    """Map a UTF-8 byte offset to the 0-based code-point column on ``line``.

    Inverse of :func:`col_to_byte`. ``byte`` is an absolute UTF-8 offset into
    the encoded text (as produced by tree-sitter). Raises
    :class:`ValueError` when ``byte`` is outside the encoded text, when
    ``line`` is out of range, or when ``byte`` falls before ``line``'s start
    or beyond its end (i.e. it belongs to a different line).
    """
    encoded, lines, offsets = _text_layout(text)
    if not 0 <= byte <= len(encoded):
        raise ValueError(f"byte offset {byte} out of range for {path}")
    if not 1 <= line <= len(lines):
        raise ValueError(f"line {line} out of range for {path}")
    line_start = offsets[line - 1]
    line_end = line_start + len(lines[line - 1].encode("utf-8"))
    if byte < line_start:
        raise ValueError(f"byte offset {byte} is before line {line} of {path}")
    if byte > line_end:
        raise ValueError(f"byte offset {byte} is after line {line} of {path}")
    try:
        return len(encoded[line_start:byte].decode("utf-8"))
    except UnicodeDecodeError:
        raise ValueError(
            f"byte offset {byte} splits a UTF-8 code point on line {line} of {path}"
        ) from None


@dataclass(frozen=True)
class Span:
    """Span over a repo-relative file path.

    Line/col fields are 1-based line / 0-based *code-point* column — the
    coordinate system LibCST's ``PositionProvider`` reports (F6). Line
    boundaries are universal newlines: LF, CRLF, and CR all delimit lines.

    Byte fields are UTF-8 byte offsets. On ASCII files the two systems
    coincide; on non-ASCII text, columns diverge by the cumulative extra
    UTF-8 bytes of the preceding code points on the line. Translate with
    :meth:`col_to_byte` / :meth:`byte_to_col` against the file text.

    The end point is the position *after* the definition's last real code
    (LibCST end-point semantics: the first position beyond the final
    statement, excluding any trailing ``#`` comment).
    """

    path: str
    start_byte: int
    end_byte: int
    start_line: int
    start_col: int
    end_line: int
    end_col: int

    def contains_line(self, line: int) -> bool:
        return self.start_line <= line <= self.end_line

    def size(self) -> int:
        return self.end_byte - self.start_byte

    def col_to_byte(self, line: int, col: int, text: str) -> int:
        """Map a ``(line, col)`` code-point position to a UTF-8 byte offset.

        ``line`` is 1-based, ``col`` is a 0-based code-point offset within
        that line (the convention of this span and of LibCST ``Point``).
        Raises :class:`ValueError` when ``line`` is out of range or
        ``col`` exceeds the line's code-point length.
        """
        return col_to_byte(text, line, col, self.path)

    def byte_to_col(self, line: int, byte: int, text: str) -> int:
        """Map a UTF-8 byte offset to a ``(line, col)`` code-point position.

        Inverse of :meth:`col_to_byte`: ``byte`` is an absolute UTF-8 offset
        into the file (as produced by tree-sitter). The returned ``col`` is
        a 0-based code-point offset within the line containing ``byte``.
        Raises :class:`ValueError` when ``byte`` is outside the encoded text.
        """
        return byte_to_col(text, line, byte, self.path)

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "start_byte": self.start_byte,
            "end_byte": self.end_byte,
            "start_line": self.start_line,
            "start_col": self.start_col,
            "end_line": self.end_line,
            "end_col": self.end_col,
        }


@dataclass(frozen=True)
class Node:
    id: str
    kind: NodeKind
    span: Span
    docstring: str | None = None
    source: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind.value,
            "span": self.span.to_dict(),
            "docstring": self.docstring,
            "source": self.source,
        }


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    kind: EdgeKind
    resolution: CallResolution | None = None
    candidates: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"src": self.src, "dst": self.dst, "kind": self.kind.value}
        if self.resolution is not None:
            d["resolution"] = self.resolution.value
        if self.candidates:
            d["candidates"] = list(self.candidates)
        return d


class Graph:
    """Typed property graph with deterministic serialization."""

    def __init__(self) -> None:
        self._nodes: dict[str, Node] = {}
        self._edges: list[Edge] = []
        # Structural (``contains`` / ``defines`` / ``inherits``) edges form a
        # set-valued relation: a parent contains a child, and a subclass
        # inherits a base, exactly once, even if that relation was emitted
        # twice (merge-on-collision in the builder). We de-dup them here so the
        # builder can unconditionally emit them. ``calls`` / ``imports`` edges
        # are kept as a multiset (one per call-site / import statement) so
        # downstream count statistics stay stable.
        self._seen_structural: set[Edge] = set()

    def add_node(self, node: Node) -> None:
        if node.id in self._nodes:
            raise GraphError(f"duplicate node id: {node.id}")
        self._nodes[node.id] = node

    def update_node(self, node: Node) -> None:
        """Replace an existing node in place (a merge, not a new insertion).

        Used by the builder's merge-on-collision: when a later definition in
        the same module redefines an already-emitted ``(path, qualname)``, the
        node's span / docstring / source are updated to that later
        (runtime-visible) definition *without* creating a second node. This is
        a distinct operation from :meth:`add_node` and does **not** weaken its
        unique-id invariant — :meth:`add_node` still raises on a duplicate,
        and :meth:`update_node` raises :class:`GraphError` when the id does
        not already exist (it cannot create a node, only re-bind one).
        """
        if node.id not in self._nodes:
            raise GraphError(f"unknown node id: {node.id}")
        self._nodes[node.id] = node

    def add_edge(self, edge: Edge) -> bool:
        """Validate and record ``edge``. Returns whether it was kept.

        Returns ``False`` when the edge was dropped as a duplicate structural
        (``contains`` / ``defines`` / ``inherits``) edge — a no-op re-emit from a
        merge-on-collision redefinition. Returns ``True`` otherwise (the edge
        was appended to :meth:`edges`). Raises :class:`GraphError` on an
        unknown-endpoint or malformed-calls edge, as before.
        """
        if edge.src not in self._nodes or edge.dst not in self._nodes:
            raise GraphError(f"edge references unknown node: {edge.src} -> {edge.dst}")
        if edge.kind is EdgeKind.CALLS:
            if edge.resolution is None:
                raise GraphError("calls edge requires a resolution")
            if edge.resolution is CallResolution.AMBIGUOUS and not edge.candidates:
                raise GraphError("ambiguous calls edge requires at least one candidate")
        if edge.kind in (EdgeKind.CONTAINS, EdgeKind.DEFINES, EdgeKind.INHERITS):
            if edge in self._seen_structural:
                # Set-valued relation: a re-emitted structural edge (from a
                # merge-on-collision redefinition) is a no-op.
                return False
            self._seen_structural.add(edge)
        self._edges.append(edge)
        return True

    def node(self, node_id: str) -> Node:
        return self._nodes[node_id]

    def has_node(self, node_id: str) -> bool:
        return node_id in self._nodes

    def nodes(self) -> list[Node]:
        return sorted(self._nodes.values(), key=lambda n: n.id)

    def edges(self) -> list[Edge]:
        return list(self._edges)

    def node_at(self, path: str, line: int) -> list[Node]:
        """Map a ``(path, line)`` position (e.g. a traceback frame) to nodes.

        Returns every node whose span contains the line, most specific
        (smallest span) first, so callers can pick the innermost symbol.
        """
        hits = [
            n for n in self._nodes.values() if n.span.path == path and n.span.contains_line(line)
        ]
        hits.sort(key=lambda n: (n.span.size(), n.id))
        return hits

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": [n.to_dict() for n in self.nodes()],
            "edges": [e.to_dict() for e in self.edges()],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Graph:
        """Reconstruct a :class:`Graph` from its :meth:`to_dict` representation.

        Inverse of :meth:`to_dict`. Node and edge order in the source dict is
        preserved; the graph's own invariants (unique node IDs, edges
        referencing known nodes, calls-edge resolution) are re-checked on
        insertion, so a malformed dict fails loudly.
        """
        g = cls()
        for nd in data.get("nodes", []):
            span = nd["span"]
            g.add_node(
                Node(
                    id=nd["id"],
                    kind=NodeKind(nd["kind"]),
                    span=Span(
                        path=span["path"],
                        start_byte=span["start_byte"],
                        end_byte=span["end_byte"],
                        start_line=span["start_line"],
                        start_col=span["start_col"],
                        end_line=span["end_line"],
                        end_col=span["end_col"],
                    ),
                    docstring=nd.get("docstring"),
                    source=nd.get("source"),
                )
            )
        for ed in data.get("edges", []):
            resolution = ed.get("resolution")
            g.add_edge(
                Edge(
                    src=ed["src"],
                    dst=ed["dst"],
                    kind=EdgeKind(ed["kind"]),
                    resolution=CallResolution(resolution) if resolution is not None else None,
                    candidates=tuple(ed.get("candidates", ())),
                )
            )
        return g

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=True)

    def sha256(self) -> str:
        return hashlib.sha256(self.to_json().encode("utf-8")).hexdigest()
