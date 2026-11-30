"""Module 1: code graph construction (typed property graph, language registry, ingest).

Coordinate translation (F6): :func:`col_to_byte` / :func:`byte_to_col` map
between LibCST code-point line/col and UTF-8 byte offsets so M1 spans and
LibCST ``PositionProvider`` ranges address the same source positions.
"""

from .builder import (
    BuildReport,
    ParseError,
    build_graph,
    build_graph_from_ingest,
    build_report,
    extract_definition_spans,
    parse_functions,
    refresh_definition_span,
)
from .graph import (
    CallResolution,
    Edge,
    EdgeKind,
    Graph,
    GraphError,
    Node,
    NodeKind,
    Span,
    byte_to_col,
    col_to_byte,
)
from .ingest import IngestedFile, IngestResult, SkippedFile, ingest
from .language import LanguageError, LanguageSpec, get_parser, language_for_extension, spec_for

__all__ = [
    "BuildReport",
    "CallResolution",
    "Edge",
    "EdgeKind",
    "Graph",
    "GraphError",
    "IngestedFile",
    "IngestResult",
    "LanguageError",
    "LanguageSpec",
    "Node",
    "NodeKind",
    "ParseError",
    "SkippedFile",
    "Span",
    "build_graph",
    "build_graph_from_ingest",
    "build_report",
    "byte_to_col",
    "col_to_byte",
    "extract_definition_spans",
    "get_parser",
    "parse_functions",
    "refresh_definition_span",
    "ingest",
    "language_for_extension",
    "spec_for",
]
