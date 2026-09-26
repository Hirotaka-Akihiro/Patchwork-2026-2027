"""Module 1: code graph construction (typed property graph, language registry, ingest)."""

from .graph import (
    CallResolution,
    Edge,
    EdgeKind,
    Graph,
    GraphError,
    Node,
    NodeKind,
    Span,
)
from .ingest import IngestedFile, IngestResult, SkippedFile, ingest
from .language import LanguageError, LanguageSpec, get_parser, language_for_extension, spec_for

__all__ = [
    "CallResolution",
    "Edge",
    "EdgeKind",
    "Graph",
    "GraphError",
    "IngestResult",
    "IngestedFile",
    "LanguageError",
    "LanguageSpec",
    "Node",
    "NodeKind",
    "SkippedFile",
    "Span",
    "get_parser",
    "ingest",
    "language_for_extension",
    "spec_for",
]
