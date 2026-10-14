"""M1: typed property-graph model for code structure.

Node kinds: module, class, function, field.
Node ids are repo-relative, dotted: ``path#symbol`` (e.g. ``src/app.py#User.greet``).
Edge kinds: contains, calls, imports, defines. ``calls`` edges carry a
resolution status (resolved | ambiguous | unresolved) plus candidate ids for
ambiguous calls.

Spans carry both byte offsets and 1-based line / 0-based column coordinates
(matching tree-sitter and LibCST ``Point``), so a traceback frame
``(path, line)`` can be mapped onto nodes (M4 reservation) and positions map
directly to LibCST coordinates (F6).

Serialization is deterministic: canonical JSON (sorted keys, fixed
separators) and a sha256 content hash over it.
"""

from __future__ import annotations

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


class CallResolution(StrEnum):
    RESOLVED = "resolved"
    AMBIGUOUS = "ambiguous"
    UNRESOLVED = "unresolved"


class GraphError(ValueError):
    """Raised on graph invariant violations."""


@dataclass(frozen=True)
class Span:
    """Byte + line:col span over a repo-relative file path.

    Lines are 1-based, columns 0-based (tree-sitter / LibCST coordinates).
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
        # Structural (``contains`` / ``defines``) edges form a set-valued
        # relation: a parent contains a child exactly once, even if that child
        # was emitted twice (merge-on-collision in the builder). We de-dup them
        # here so the builder can unconditionally emit them. ``calls`` /
        # ``imports`` edges are kept as a multiset (one per call-site / import
        # statement) so downstream count statistics stay stable.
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
        (``contains`` / ``defines``) edge — a no-op re-emit from a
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
        if edge.kind in (EdgeKind.CONTAINS, EdgeKind.DEFINES):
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
