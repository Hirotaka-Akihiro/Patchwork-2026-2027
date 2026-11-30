"""M2: interactive graph-tool front-end for agent code exploration.

Implements LocAgent's **unweighted** 4-level Sparse Hierarchical Entity Index
(SHEI) + bounded type-aware traversal:

* :class:`EntityIndex` — 4-level index over an M1 graph:
  - **Level 1**: exact entity ID lookup (``:`` / ``#`` normalized).
  - **Level 2**: exact global name (bare leaf + class-qualified, case-insensitive).
  - **Level 3**: unweighted Okapi BM25 (k1=1.5, b=0.75) over entity IDs +
    single-line signatures.
  - **Level 4**: unweighted Okapi BM25 (k1=1.5, b=0.75) over entity ``source``
    + ``docstring`` (degrading cleanly when ``None``).

* :func:`execute_search_entity` — top-to-bottom 4-tier cascade with dedup,
  returning a :class:`GraphToolResult`.
* :func:`execute_traverse_graph` — type-aware bounded BFS with LocAgent
  Table-9 tree-indented output, returning a :class:`GraphToolResult`.
* :func:`search_entity` / :func:`traverse_graph` — clean public helpers over
  a :class:`~patchwork.m1_graph.graph.Graph` (backward-compatible API).

The 4-level design follows LocAgent (arXiv:2404.07733) with the critical
correction of **zero arbitrary field weights**: each BM25 tier is a single
unweighted Okapi BM25 score over one concatenated "document" per entity.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

from patchwork.m1_graph import (
    EdgeKind,
    Graph,
    Node,
    NodeKind,
    build_graph_from_ingest,
)

# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------

# Identifier tokenizer: splits on non-alphanumerics and camelCase / snake_case
# boundaries (same convention as seeds.py), so ``parseJSON`` -> parse + json.
_TOKEN_RE = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")


def _tokenize(text: str) -> list[str]:
    """Lowercase identifier tokens from ``text``, order-preserving, deduped."""
    seen: set[str] = set()
    out: list[str] = []
    for m in _TOKEN_RE.finditer(text or ""):
        tok = m.group(0).lower()
        if tok and tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


# ---------------------------------------------------------------------------
# Okapi BM25 constants (Robertson, Walker, Spärck Jones, 1995,
# "The Probabilistic Relevance Framework: BM25 and BM25F",
# DOI: 10.1046/j.1467-9646.1995.00052.x)
# ---------------------------------------------------------------------------

BM25_K1 = 1.5
BM25_B = 0.75

# ---------------------------------------------------------------------------
# Valid constants for traversal
# ---------------------------------------------------------------------------

VALID_RELATION_TYPES: frozenset[EdgeKind] = frozenset(
    {EdgeKind.CONTAINS, EdgeKind.IMPORTS, EdgeKind.CALLS, EdgeKind.INHERITS, EdgeKind.DEFINES}
)
VALID_DIRECTIONS: frozenset[str] = frozenset({"forward", "reverse", "both"})


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _normalize_id(entity: str) -> str:
    """Normalize an entity reference: replace ``:`` with ``#``."""
    return entity.replace(":", "#")


def _qualname(node: Node) -> str:
    """The qualified name (text after ``#``; for modules, the path)."""
    if "#" in node.id:
        return node.id.split("#", 1)[1]
    return node.id


def _short_name(node: Node) -> str:
    """The trailing identifier of a qualified name (or the full id for modules)."""
    return _qualname(node).split(".")[-1]


def _signature(
    node: Node,
    repo_root: Path | None = None,
    file_lines: dict[str, list[str]] | None = None,
    line_cache: dict[str, list[str]] | None = None,
) -> str:
    """Single-line signature for a node.

    Extracted from ``Node.source`` (first line) or from the file on
    ``repo_root`` using the node's span (first line of the span).
    Returns empty string when unavailable.

    Two optional fast paths avoid re-reading files on a per-node basis
    (modules, classes, and fields carry ``source=None`` and share files):

    * ``file_lines`` — a pre-built ``path -> split-lines`` map (e.g. from an
      in-memory ingest); the preferred zero-I/O path.
    * ``line_cache`` — a caller-supplied ``path -> split-lines`` map used to
      amortize repeated reads when no full text map is available.
    """
    if node.source is not None:
        lines = node.source.splitlines()
        return lines[0] if lines else ""
    if file_lines is not None:
        lines = file_lines.get(node.span.path, [])
    elif repo_root is not None:
        path = node.span.path
        if line_cache is not None:
            if path in line_cache:
                lines = line_cache[path]
            else:
                try:
                    text = (repo_root / path).read_text(encoding="utf-8", errors="replace")
                    lines = text.splitlines()
                except OSError:
                    lines = []
                line_cache[path] = lines
        else:
            try:
                text = (repo_root / path).read_text(encoding="utf-8", errors="replace")
                lines = text.splitlines()
            except OSError:
                return ""
    else:
        return ""
    idx = node.span.start_line - 1
    if 0 <= idx < len(lines):
        return lines[idx]
    return ""


def _format_hit(node: Node, repo_root: Path | None = None) -> str:
    """Format a node as ``path:QualName [kind, Lstart-Lend] — <signature>``."""
    path = node.span.path
    if "#" in node.id:
        qn = node.id.split("#", 1)[1]
        id_part = f"{path}:{qn}"
    else:
        id_part = path
    sig = _signature(node, repo_root) or ""
    return f"{id_part} [{node.kind.value}, L{node.span.start_line}-L{node.span.end_line}] — {sig}"


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EntityHit:
    """A graph node matched by entity search, with its BM25 score."""

    node_id: str
    score: float


@dataclass
class GraphToolResult:
    """Result of a graph tool execution.

    * ``ok`` — whether the tool found a valid result.
    * ``output`` — human-readable (tree-indented or list) text.
    * ``items`` — machine-readable list of matched entity IDs (or formatted lines).
    * ``error`` — error message when ``ok`` is False (if applicable).
    """

    ok: bool
    output: str
    items: tuple[str, ...] = ()
    error: str | None = None


# ---------------------------------------------------------------------------
# EntityIndex: unweighted 4-level Sparse Hierarchical Entity Index
# ---------------------------------------------------------------------------


class EntityIndex:
    """Unweighted 4-level Sparse Hierarchical Entity Index over an M1 graph.

    **Level 1** (``_by_id``): exact entity ID lookup normalizing ``:`` and
    ``#`` identically (``path:QualName`` <-> ``path#QualName``).

    **Level 2** (``_by_name``): exact global name dictionary mapping both
    bare leaf name (``method``) and class-qualified name (``Class.method``),
    with case-insensitive fallback.

    **Level 3**: unweighted Okapi BM25 (k1=1.5, b=0.75) over entity IDs +
    single-line signatures.

    **Level 4**: unweighted Okapi BM25 (k1=1.5, b=0.75) over entity ``source``
    + ``docstring`` (degrading cleanly when ``None``).

    All BM25 tiers use the standard Okapi formula with **zero arbitrary field
    weights** — each tier is a single unweighted score over one concatenated
    document per entity.
    """

    def __init__(
        self,
        graph: Graph,
        repo_root: Path | None = None,
        file_text: dict[str, str] | None = None,
    ) -> None:
        self._graph = graph
        self._repo_root = repo_root
        self._file_lines: dict[str, list[str]] = (
            {p: t.splitlines() for p, t in file_text.items()} if file_text is not None else {}
        )
        self._nodes: dict[str, Node] = {n.id: n for n in graph.nodes()}

        # Level 1: normalized ID -> node_id
        self._by_id: dict[str, str] = {}
        for n in graph.nodes():
            self._by_id[_normalize_id(n.id)] = n.id

        # Level 2: lowercase name -> tuple of node_ids
        self._by_name: dict[str, tuple[str, ...]] = {}
        for n in graph.nodes():
            qn = _qualname(n)
            self._register_name(qn.lower(), n.id)
            self._register_name(_short_name(n).lower(), n.id)

        # Level 3: BM25 over (entity_id + signature)
        self._l3_docs: dict[str, list[str]] = {}
        self._l3_df: dict[str, int] = {}
        self._l3_avg_len: float = 0.0
        self._build_l3()

        # Level 4: BM25 over (source + docstring)
        self._l4_docs: dict[str, list[str]] = {}
        self._l4_df: dict[str, int] = {}
        self._l4_avg_len: float = 0.0
        self._build_l4()

        # Pre-computed adjacency for traversal
        self._adj: dict[str, list[tuple[EdgeKind, str]]] = {}
        self._r_adj: dict[str, list[tuple[EdgeKind, str]]] = {}
        for e in graph.edges():
            self._adj.setdefault(e.src, []).append((e.kind, e.dst))
            self._r_adj.setdefault(e.dst, []).append((e.kind, e.src))

    # -- construction -------------------------------------------------------

    @classmethod
    def from_graph(
        cls,
        graph: Graph,
        repo_root: Path | None = None,
        file_text: dict[str, str] | None = None,
    ) -> EntityIndex:
        """Build an index from a pre-built :class:`Graph`.

        ``file_text`` (optional) maps repo-relative path -> full source text so
        Level 3 signatures for ``source=None`` nodes (modules/classes/fields)
        are computed in-memory with no disk re-read.
        """
        return cls(graph, repo_root=repo_root, file_text=file_text)

    @classmethod
    def from_repo(cls, repo_root: Path) -> EntityIndex:
        """Build an index by ingesting all source files under ``repo_root``.

        A single :func:`~patchwork.m1_graph.ingest.ingest` call both builds the
        graph (via :func:`~patchwork.m1_graph.build_graph_from_ingest`) and
        supplies the per-file source text, so Level 3 signature extraction for
        ``source=None`` nodes never re-reads a file — one pass over the tree,
        even over a slow network/WSL ``/mnt`` mount.
        """
        from patchwork.m1_graph.ingest import ingest

        result = ingest(repo_root)
        graph = build_graph_from_ingest(repo_root, result)
        return cls(
            graph,
            repo_root=repo_root,
            file_text={f.path: f.text for f in result.files},
        )

    # -- internal builders --------------------------------------------------

    def _register_name(self, name: str, node_id: str) -> None:
        """Register a (lowercase) name -> node_id mapping for Level 2."""
        if name in self._by_name:
            existing = self._by_name[name]
            if node_id not in existing:
                self._by_name[name] = existing + (node_id,)
        else:
            self._by_name[name] = (node_id,)

    def _build_l3(self) -> None:
        """Build Level 3 BM25 index over (entity_id + signature).

        Modules/classes/fields carry ``source=None`` and share files, so
        signature extraction for them requires the file's first line. When
        ``_file_lines`` is populated (from an in-memory ingest) the lookup is
        zero-I/O; otherwise a per-path ``line_cache`` amortizes repeated reads
        (previously every node re-read its file from disk, an O(N) re-read
        storm that pushed the build from seconds to >10s on real repos).
        """
        total_len = 0
        line_cache: dict[str, list[str]] = {}
        for n in self._graph.nodes():
            sig = _signature(n, self._repo_root, self._file_lines or None, line_cache)
            doc_text = f"{n.id} {sig}"
            tokens = _tokenize(doc_text)
            self._l3_docs[n.id] = tokens
            total_len += len(tokens)
        n_docs = max(len(self._l3_docs), 1)
        self._l3_avg_len = total_len / n_docs
        for tokens in self._l3_docs.values():
            for tok in set(tokens):
                self._l3_df[tok] = self._l3_df.get(tok, 0) + 1

    def _build_l4(self) -> None:
        """Build Level 4 BM25 index over (source + docstring)."""
        total_len = 0
        for n in self._graph.nodes():
            parts: list[str] = []
            if n.source:
                parts.append(n.source)
            if n.docstring:
                parts.append(n.docstring)
            doc_text = " ".join(parts)
            tokens = _tokenize(doc_text)
            self._l4_docs[n.id] = tokens
            total_len += len(tokens)
        n_docs = max(len(self._l4_docs), 1)
        self._l4_avg_len = total_len / n_docs
        for tokens in self._l4_docs.values():
            for tok in set(tokens):
                self._l4_df[tok] = self._l4_df.get(tok, 0) + 1

    # -- level lookups ------------------------------------------------------

    def resolve_id(self, entity: str) -> str | None:
        """Level 1: exact ID lookup with ``:`` / ``#`` normalization.

        Returns the canonical node ID or ``None`` if not found.
        """
        norm = _normalize_id(entity)
        return self._by_id.get(norm)

    def resolve_name(self, entity: str) -> list[str]:
        """Level 2: exact name lookup (case-insensitive).

        Returns a list of matching node IDs (may be empty, or multiple if
        the name is ambiguous across modules/classes).
        """
        key = entity.lower()
        return list(self._by_name.get(key, ()))

    # -- BM25 scoring -------------------------------------------------------

    @staticmethod
    def _bm25_score(
        query_tokens: list[str],
        doc_tokens: list[str],
        df: dict[str, int],
        n_docs: int,
        avg_len: float,
    ) -> float:
        """Standard Okapi BM25 score for a single document.

        ``score = sum over query terms: idf(t) * tf * (k1+1) / (tf + k1*(1-b+b*dl/avgdl))``

        where ``idf(t) = log((N - df + 0.5) / (df + 0.5) + 1)`` with a
        non-positive IDF clamped to ``1e-6``.
        """
        if not query_tokens or not doc_tokens:
            return 0.0
        doc_set = set(doc_tokens)
        doc_len = len(doc_tokens)
        score = 0.0
        for qt in query_tokens:
            if qt not in doc_set:
                continue
            tf = doc_tokens.count(qt)
            d = df.get(qt, 0)
            if d == 0:
                continue
            idf = math.log((n_docs - d + 0.5) / (d + 0.5) + 1.0)
            if idf <= 0.0:
                idf = 1e-6
            len_norm = doc_len / avg_len if avg_len > 0 else 1.0
            denom = tf + BM25_K1 * (1.0 - BM25_B + BM25_B * len_norm)
            score += idf * (tf * (BM25_K1 + 1.0)) / denom
        return score

    def bm25_l3(self, query: str) -> list[EntityHit]:
        """Level 3: unweighted BM25 over (entity_id + signature)."""
        qt = _tokenize(query)
        if not qt:
            return []
        n_docs = max(len(self._l3_docs), 1)
        hits: list[EntityHit] = []
        for nid, doc_tokens in self._l3_docs.items():
            s = self._bm25_score(qt, doc_tokens, self._l3_df, n_docs, self._l3_avg_len)
            if s > 0.0:
                hits.append(EntityHit(node_id=nid, score=s))
        hits.sort(key=lambda h: (-h.score, h.node_id))
        return hits

    def bm25_l4(self, query: str) -> list[EntityHit]:
        """Level 4: unweighted BM25 over (source + docstring)."""
        qt = _tokenize(query)
        if not qt:
            return []
        n_docs = max(len(self._l4_docs), 1)
        hits: list[EntityHit] = []
        for nid, doc_tokens in self._l4_docs.items():
            s = self._bm25_score(qt, doc_tokens, self._l4_df, n_docs, self._l4_avg_len)
            if s > 0.0:
                hits.append(EntityHit(node_id=nid, score=s))
        hits.sort(key=lambda h: (-h.score, h.node_id))
        return hits

    # -- traversal support --------------------------------------------------

    def node(self, node_id: str) -> Node:
        """Return the :class:`Node` for ``node_id``."""
        return self._nodes[node_id]

    def graph(self) -> Graph:
        """The underlying :class:`Graph`."""
        return self._graph

    def repo_root(self) -> Path | None:
        """The repo root (if available), used for signature extraction."""
        return self._repo_root

    def neighbors(
        self,
        node_id: str,
        direction: str,
        relation_types: frozenset[EdgeKind] | None = None,
    ) -> list[tuple[EdgeKind, str, bool]]:
        """Get neighbors of ``node_id`` in the given direction and relation types.

        Returns a list of ``(edge_kind, neighbor_id, is_forward)`` tuples where
        ``is_forward`` is True if the edge was ``node_id -> neighbor`` (forward)
        or False if ``neighbor -> node_id`` (reverse).
        """
        results: list[tuple[EdgeKind, str, bool]] = []
        if direction in ("forward", "both"):
            for kind, dst in self._adj.get(node_id, ()):
                if relation_types is None or kind in relation_types:
                    results.append((kind, dst, True))
        if direction in ("reverse", "both"):
            for kind, src in self._r_adj.get(node_id, ()):
                if relation_types is None or kind in relation_types:
                    results.append((kind, src, False))
        return results


# ---------------------------------------------------------------------------
# Public helpers (backward-compatible API)
# ---------------------------------------------------------------------------


def search_entity(
    graph: Graph, query: str, node_kinds: set[NodeKind] | None = None, limit: int = 20
) -> list[EntityHit]:
    """Search ``graph`` for entities matching ``query`` using the 4-level cascade.

    A convenience wrapper over :class:`EntityIndex` that builds the index
    on-the-fly. Returns up to ``limit`` :class:`EntityHit` in cascade order
    (Level 1 first, then Level 2, then Level 3 BM25, then Level 4 BM25),
    with dedup and deterministic tie-breaking by node ID.

    Only nodes of the requested ``node_kinds`` are considered (all kinds when
    ``node_kinds`` is None).
    """
    if not query:
        return []
    qt = _tokenize(query)
    if not qt:
        return []

    kinds = node_kinds
    idx = EntityIndex.from_graph(graph)

    seen: set[str] = set()
    results: list[EntityHit] = []

    def _add(nid: str, score: float) -> None:
        if nid in seen:
            return
        if kinds is not None and idx.node(nid).kind not in kinds:
            return
        seen.add(nid)
        results.append(EntityHit(node_id=nid, score=score))

    # Level 1: exact ID
    resolved = idx.resolve_id(query)
    if resolved is not None:
        _add(resolved, float("inf"))

    # Level 2: exact name
    for nid in idx.resolve_name(query):
        if len(results) >= limit:
            break
        _add(nid, float("inf"))

    # Level 3: BM25 over ID + signature
    if len(results) < limit:
        for hit in idx.bm25_l3(query):
            if len(results) >= limit:
                break
            _add(hit.node_id, hit.score)

    # Level 4: BM25 over source + docstring
    if len(results) < limit:
        for hit in idx.bm25_l4(query):
            if len(results) >= limit:
                break
            _add(hit.node_id, hit.score)

    return results[:limit]


def traverse_graph(
    graph: Graph,
    start_ids: list[str],
    edge_kinds: list[EdgeKind] | None = None,
    direction: str = "forward",
    max_depth: int = 1,
) -> list[str]:
    """BFS from ``start_ids`` following typed edges; return reached node IDs.

    * ``edge_kinds`` — which edge kinds to follow (all kinds when None).
    * ``direction`` — ``"forward"`` follows ``src -> dst``, ``"reverse"``
      follows ``dst -> src``, ``"both"`` follows both.
    * ``max_depth`` — maximum number of hops from a start node (1 = direct
      neighbours only; includes the start nodes themselves in the result).

    Returns the unique set of reachable node IDs (including the starts) as a
    sorted list (deterministic).
    """
    if direction not in VALID_DIRECTIONS:
        valid = sorted(VALID_DIRECTIONS)
        raise ValueError(f"invalid direction: {direction!r} (expected one of {valid})")
    if max_depth < 1:
        raise ValueError(f"max_depth must be >= 1, got {max_depth}")

    rel_set = frozenset(edge_kinds) if edge_kinds is not None else None

    idx = EntityIndex.from_graph(graph)
    visited: set[str] = set()
    # Filter out unknown start IDs
    valid_starts = [sid for sid in start_ids if idx.resolve_id(sid) is not None]
    for sid in valid_starts:
        visited.add(idx.resolve_id(sid))  # type: ignore[arg-type]

    current: list[str] = list(visited)
    for _ in range(max_depth):
        next_level: set[str] = set()
        for nid in current:
            for _kind, neighbor, _fwd in idx.neighbors(nid, direction, rel_set):
                if neighbor not in visited:
                    visited.add(neighbor)
                    next_level.add(neighbor)
        if not next_level:
            break
        current = list(next_level)

    return sorted(visited)


# ---------------------------------------------------------------------------
# Tool execution functions (agent-facing API)
# ---------------------------------------------------------------------------


def execute_search_entity(index: EntityIndex, query: str, limit: int = 10) -> GraphToolResult:
    """Top-to-bottom 4-tier cascade search with dedup.

    Tries Level 1 (exact ID) → Level 2 (exact name) → Level 3 (BM25 over
    ID+signature) → Level 4 (BM25 over source+docstring). Results from each
    tier are appended only if not already seen, up to ``limit`` total hits.

    ``limit`` is clamped to ``[1, 20]``. Each hit is formatted as
    ``path:QualName [kind, Lstart-Lend] — <signature>``.
    """
    limit = max(1, min(20, limit))
    if not query or not query.strip():
        return GraphToolResult(ok=False, output="Empty query.", items=(), error="Empty query.")

    qt = _tokenize(query)
    if not qt:
        return GraphToolResult(ok=False, output="No identifier tokens in query.", items=())

    seen: set[str] = set()
    results: list[str] = []
    rr = index.repo_root()

    def _append(nid: str) -> bool:
        if nid in seen or len(results) >= limit:
            return False
        seen.add(nid)
        results.append(_format_hit(index.node(nid), rr))
        return True

    # Tier 1: exact ID
    resolved = index.resolve_id(query)
    if resolved is not None:
        _append(resolved)

    # Tier 2: exact name (case-insensitive)
    if len(results) < limit:
        for nid in index.resolve_name(query):
            if len(results) >= limit:
                break
            _append(nid)

    # Tier 3: BM25 over ID + signature
    if len(results) < limit:
        for hit in index.bm25_l3(query):
            if len(results) >= limit:
                break
            _append(hit.node_id)

    # Tier 4: BM25 over source + docstring
    if len(results) < limit:
        for hit in index.bm25_l4(query):
            if len(results) >= limit:
                break
            _append(hit.node_id)

    if not results:
        return GraphToolResult(ok=False, output="Entity not found.", items=())

    output = "\n".join(results)
    return GraphToolResult(ok=True, output=output, items=tuple(results))


def execute_traverse_graph(
    index: EntityIndex,
    entity: str,
    direction: str = "both",
    hops: int = 1,
    relation_types: list[str] | None = None,
    max_lines: int = 50,
) -> GraphToolResult:
    """Type-aware bounded BFS with LocAgent Table-9 tree-indented output.

    Resolves ``entity`` (returning candidate list on ambiguity, or
    ``"Entity not found"`` if missing), runs a bounded BFS over the graph
    following the requested ``relation_types`` in the given ``direction``,
    and renders the result as a tree-indented output.

    * ``hops`` is clamped to ``[1, 2]`` (default 1).
    * ``max_lines`` caps the output (default 50).
    * Each line: ``[indent][arrow] path:QualName [kind, Lstart-Lend] — <sig>``
      where ``arrow`` is ``--rel-->`` (forward) or ``<--rel--`` (reverse).
    """
    if direction not in VALID_DIRECTIONS:
        return GraphToolResult(
            ok=False,
            output="",
            error=f"Invalid direction: {direction!r} (expected one of {sorted(VALID_DIRECTIONS)})",
        )
    hops = max(1, min(2, hops))

    # Normalize relation types
    rel_set: frozenset[EdgeKind] | None = None
    if relation_types is not None:
        rel_set = frozenset(EdgeKind(r) for r in relation_types)

    # Resolve entity
    nid = index.resolve_id(entity)
    if nid is None:
        names = index.resolve_name(entity)
        if not names:
            return GraphToolResult(ok=False, output="Entity not found.", items=())
        if len(names) > 1:
            rr = index.repo_root()
            lines = [f"  {i + 1}. {_format_hit(index.node(n), rr)}" for i, n in enumerate(names)]
            candidates = "\n".join(lines)
            return GraphToolResult(
                ok=False,
                output=f"Ambiguous entity ({len(names)} candidates):\n{candidates}",
                items=tuple(names),
                error="Ambiguous entity: multiple matches found",
            )
        nid = names[0]

    rr = index.repo_root()

    # BFS and render
    start_node = index.node(nid)
    lines: list[str] = []
    lines.append(_format_hit(start_node, rr))

    visited: set[str] = {nid}
    current_level: list[str] = [nid]

    for _h in range(1, hops + 1):
        next_level: list[str] = []
        for nid_cur in current_level:
            neighbors = index.neighbors(nid_cur, direction, rel_set)
            for kind, neighbor_id, is_forward in sorted(neighbors, key=lambda x: x[1]):
                if neighbor_id in visited:
                    continue
                visited.add(neighbor_id)
                next_level.append(neighbor_id)
                if len(lines) < max_lines:
                    indent = "    " * _h
                    arrow = f"--{kind.value}-->" if is_forward else f"<--{kind.value}--"
                    node = index.node(neighbor_id)
                    lines.append(f"{indent}{arrow} {_format_hit(node, rr)}")
        if not next_level:
            break
        current_level = next_level
        if len(lines) >= max_lines:
            break

    if len(lines) > max_lines:
        lines = lines[:max_lines]

    output = "\n".join(lines)
    items = tuple(visited)
    return GraphToolResult(ok=True, output=output, items=items)
