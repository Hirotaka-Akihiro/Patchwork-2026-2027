"""Node discovery and path normalization for M1 structural representation."""

from __future__ import annotations

import ast
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

from patchwork.m1_graph import Node, NodeKind, build_graph

_CONTAINER_PREFIXES: tuple[str, ...] = ("/app/", "/testbed/", "/tmp/workspace/")


def normalize_rel_path(raw_path: str) -> str:
    """Normalize a file or container path to a clean repo-relative POSIX path."""
    s = raw_path.replace("\\", "/").strip()
    for prefix in _CONTAINER_PREFIXES:
        if s.startswith(prefix):
            s = s[len(prefix) :]
            break
    while s.startswith("./"):
        s = s[2:]
    s = s.lstrip("/")
    while s.startswith("./"):
        s = s[2:]
    if not s or s.endswith("/"):
        raise ValueError(f"invalid repo-relative path: {raw_path!r}")
    parts = [part for part in PurePosixPath(s).parts if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise ValueError(f"invalid repo-relative path: {raw_path!r}")
    return "/".join(parts)


def _stage_and_build_graph(norm_rel: str, clean_text: str) -> list[Node]:
    with tempfile.TemporaryDirectory(prefix="pw-m3bridge-") as td:
        stage = Path(td)
        dest = stage / norm_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(clean_text.encode("utf-8"))
        graph = build_graph(stage)
        return graph.nodes()


def list_file_nodes(rel_path: str, source_text: str) -> dict[str, Any]:
    """Return top-level imports and M1 class/function nodes for ``source_text``."""
    try:
        norm_rel = normalize_rel_path(rel_path)
    except ValueError as exc:
        return {
            "ok": False,
            "exit_code": 2,
            "rel_path": rel_path,
            "imports": [],
            "nodes": [],
            "error": str(exc),
        }

    clean_text = source_text.removeprefix("\ufeff")
    try:
        tree = ast.parse(clean_text, filename=norm_rel)
    except (SyntaxError, ValueError) as exc:
        return {
            "ok": False,
            "exit_code": 2,
            "rel_path": norm_rel,
            "imports": [],
            "nodes": [],
            "error": f"syntax error parsing {norm_rel}: {exc}",
        }

    lines = clean_text.splitlines()
    imports: list[dict[str, Any]] = []
    for stmt in tree.body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            end_line = stmt.end_lineno if stmt.end_lineno is not None else stmt.lineno
            snippet = "\n".join(lines[stmt.lineno - 1 : end_line])
            imports.append(
                {
                    "line": stmt.lineno,
                    "end_line": end_line,
                    "snippet": snippet,
                }
            )

    graph_nodes = _stage_and_build_graph(norm_rel, clean_text)
    symbol_nodes = [
        n
        for n in graph_nodes
        if n.span.path == norm_rel and n.kind in (NodeKind.CLASS, NodeKind.FUNCTION)
    ]
    symbol_nodes.sort(key=lambda n: (n.span.start_line, n.span.end_line, n.id))

    return {
        "ok": True,
        "exit_code": 0,
        "rel_path": norm_rel,
        "imports": imports,
        "nodes": [
            {
                "node_id": n.id,
                "kind": n.kind.value,
                "start_line": n.span.start_line,
                "end_line": n.span.end_line,
            }
            for n in symbol_nodes
        ],
    }
