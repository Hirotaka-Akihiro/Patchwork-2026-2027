"""CST and snippet transformation helper routines for M3 AST surgery."""

from __future__ import annotations

import ast
import difflib
import re
import textwrap
from typing import Any

import libcst as cst
from libcst.metadata import CodeRange, MetadataWrapper, PositionProvider

from patchwork.m1_graph import NodeKind, Span, col_to_byte
from patchwork.m3_editing import InsertPosition, compile_gate


def is_docstring_stmt(stmt: cst.BaseStatement) -> bool:
    if not isinstance(stmt, cst.SimpleStatementLine) or len(stmt.body) != 1:
        return False
    expr = stmt.body[0]
    if not isinstance(expr, cst.Expr):
        return False
    try:
        code = cst.Module([]).code_for_node(expr.value).strip()
        parsed = ast.parse(code, mode="eval")
    except SyntaxError:
        return False
    return isinstance(parsed.body, ast.Constant) and isinstance(parsed.body.value, str)


def is_future_import_stmt(stmt: cst.BaseStatement) -> bool:
    return isinstance(stmt, cst.SimpleStatementLine) and any(
        isinstance(small, cst.ImportFrom)
        and len(small.relative) == 0
        and isinstance(small.module, cst.Name)
        and small.module.value == "__future__"
        for small in stmt.body
    )


def is_import_stmt(stmt: cst.BaseStatement) -> bool:
    return isinstance(stmt, cst.SimpleStatementLine) and any(
        isinstance(small, (cst.Import, cst.ImportFrom)) for small in stmt.body
    )


def span_from_code_range(rel_path: str, rng: CodeRange) -> Span:
    return Span(
        path=rel_path,
        start_byte=0,
        end_byte=0,
        start_line=rng.start.line,
        start_col=rng.start.column,
        end_line=rng.end.line,
        end_col=rng.end.column,
    )


def normalize_snippet_text(source: str, newline: str) -> str:
    lines = source.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    while lines and lines[0].strip() == "":
        lines.pop(0)
    while lines and lines[-1].strip() == "":
        lines.pop()
    if not lines:
        return ""
    dedented = textwrap.dedent("\n".join(lines))
    if newline != "\n":
        dedented = dedented.replace("\n", newline)
    return dedented + newline


def error_payload(
    *,
    rel_path: str,
    target: str,
    resolved_target: str | None,
    op: str,
    op_requested: str,
    error: str,
    error_kind: str = "transform_error",
    normalized_from: str | None = None,
) -> dict[str, Any]:
    return {
        "ok": False,
        "exit_code": 2,
        "rel_path": rel_path,
        "target": target,
        "resolved_target": resolved_target,
        "op": op,
        "op_requested": op_requested,
        "normalized_from": normalized_from,
        "applied": False,
        "changed": False,
        "gate_rejected": False,
        "gate_reason": None,
        "error": error,
        "error_kind": error_kind,
        "post_span": None,
        "modified_source": None,
        "diff": "",
    }


def strip_leading_decorations(dedented: str) -> str:
    """Strip leading blank lines, comments, and ``@decorator`` blocks from a snippet."""
    lines = dedented.splitlines()
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if stripped == "" or stripped.startswith("#"):
            idx += 1
            continue
        if stripped.startswith("@"):
            depth = 0
            while idx < len(lines):
                cur = lines[idx]
                for ch in cur:
                    if ch == "#":
                        break
                    if ch in "([{":
                        depth += 1
                    elif ch in ")]}" and depth > 0:
                        depth -= 1
                idx += 1
                if depth == 0:
                    break
            continue
        break
    return "\n".join(lines[idx:])


def should_upgrade_replace_body(
    kind: NodeKind,
    bare_name: str,
    source: str | None,
) -> bool:
    """Return True if ``replace_body`` source repeats the target def/class signature."""
    if source is None or kind not in (NodeKind.FUNCTION, NodeKind.CLASS):
        return False
    dedented = textwrap.dedent(source).strip()
    if not dedented:
        return False
    try:
        parsed = ast.parse(dedented)
    except SyntaxError:
        parsed = None
    if parsed is not None and len(parsed.body) == 1:
        stmt = parsed.body[0]
        if kind == NodeKind.FUNCTION and isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return stmt.name == bare_name
        if kind == NodeKind.CLASS and isinstance(stmt, ast.ClassDef):
            return stmt.name == bare_name
        return False

    remainder = strip_leading_decorations(dedented).lstrip()
    escaped = re.escape(bare_name)
    if kind == NodeKind.FUNCTION:
        return bool(re.match(rf"^(?:async\s+)?def\s+{escaped}\s*(?:\(|\[)", remainder))
    return bool(re.match(rf"^class\s+{escaped}(?:\s*[\(:]|\[|\s*$)", remainder))


def apply_empty_module_insert(
    *,
    norm_rel: str,
    source_text: str,
    target: str,
    op: str,
    source: str,
) -> dict[str, Any]:
    has_bom = source_text.startswith("\ufeff")
    body_text = source_text[1:] if has_bom else source_text
    default_newline = "\r\n" if "\r\n" in body_text else "\n"
    normalized = normalize_snippet_text(source, default_newline)
    if normalized == "":
        return error_payload(
            rel_path=norm_rel,
            target=target,
            resolved_target=norm_rel,
            op=op,
            op_requested=op,
            error="insert_statement requires non-empty `source`",
        )

    if body_text.strip() == "":
        candidate_body = normalized
    else:
        sep = "" if body_text.endswith(("\n", "\r")) else default_newline
        candidate_body = body_text + sep + normalized

    verdict = compile_gate(candidate_body, filename=norm_rel)
    if verdict.rejected:
        return {
            "ok": False,
            "exit_code": 2,
            "rel_path": norm_rel,
            "target": target,
            "resolved_target": norm_rel,
            "op": op,
            "op_requested": op,
            "normalized_from": None,
            "applied": False,
            "changed": False,
            "gate_rejected": True,
            "gate_reason": verdict.reason,
            "error": verdict.reason,
            "post_span": None,
            "modified_source": None,
            "diff": "",
        }

    post_span_dict: dict[str, Any] | None = None
    try:
        wrapper = MetadataWrapper(cst.parse_module(candidate_body), unsafe_skip_copy=True)
        pos_map = wrapper.resolve(PositionProvider)
        if len(wrapper.module.body) == 1:
            rng = pos_map.get(wrapper.module.body[0])
            if rng is not None:
                post_span = Span(
                    path=norm_rel,
                    start_byte=col_to_byte(candidate_body, rng.start.line, rng.start.column),
                    end_byte=col_to_byte(candidate_body, rng.end.line, rng.end.column),
                    start_line=rng.start.line,
                    start_col=rng.start.column,
                    end_line=rng.end.line,
                    end_col=rng.end.column,
                )
                post_span_dict = post_span.to_dict()
    except (cst.ParserSyntaxError, ValueError):
        post_span_dict = None

    candidate_text = f"\ufeff{candidate_body}" if has_bom else candidate_body
    changed = candidate_body != body_text
    diff = (
        "".join(
            difflib.unified_diff(
                body_text.splitlines(keepends=True),
                candidate_body.splitlines(keepends=True),
                fromfile=f"a/{norm_rel}",
                tofile=f"b/{norm_rel}",
            )
        )
        if changed
        else ""
    )
    return {
        "ok": True,
        "exit_code": 0,
        "rel_path": norm_rel,
        "target": target,
        "resolved_target": norm_rel,
        "op": op,
        "op_requested": op,
        "normalized_from": None,
        "applied": True,
        "changed": changed,
        "gate_rejected": False,
        "gate_reason": None,
        "error": None,
        "post_span": post_span_dict,
        "modified_source": candidate_text if changed else None,
        "diff": diff,
    }


def select_module_insert_target(
    tree: cst.Module,
    pos_map: Any,
    rel_path: str,
    position: str,
) -> tuple[Span, InsertPosition]:
    """Select the anchor ``Span`` and ``InsertPosition`` for a non-empty module."""
    if position in ("body_end", "after"):
        last_stmt = tree.body[-1]
        rng = pos_map[last_stmt]
        return span_from_code_range(rel_path, rng), InsertPosition.AFTER

    idx = 0
    if is_docstring_stmt(tree.body[0]):
        idx = 1
    while idx < len(tree.body) and is_future_import_stmt(tree.body[idx]):
        idx += 1

    last_import: cst.BaseStatement | None = None
    for stmt in tree.body[idx:]:
        if isinstance(stmt, (cst.FunctionDef, cst.ClassDef)):
            break
        if is_import_stmt(stmt):
            last_import = stmt

    if last_import is not None:
        return span_from_code_range(rel_path, pos_map[last_import]), InsertPosition.AFTER

    if idx > 0 and is_future_import_stmt(tree.body[idx - 1]):
        return span_from_code_range(rel_path, pos_map[tree.body[idx - 1]]), InsertPosition.AFTER

    if idx < len(tree.body):
        return span_from_code_range(rel_path, pos_map[tree.body[idx]]), InsertPosition.BEFORE

    return span_from_code_range(rel_path, pos_map[tree.body[0]]), InsertPosition.AFTER
