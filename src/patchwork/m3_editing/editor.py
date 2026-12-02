"""Structure-backed file editor implementing the ``str_replace_editor`` contract.

Supports both ``literal`` control mode (plain exact string operations) and
``structured`` mode (invisible CodeStruct + SWE-agent ACI backend for Python):

1. Exact match first; on miss in ``structured`` mode on Python files, falls back
   to bounded indentation-normalized matching (uniqueness required) while
   preserving relative indentation, BOM, and line endings.
2. Pre-write CPython :func:`~patchwork.m3_editing.compile_gate.compile_gate`
   check before touching disk, returning line/column compiler feedback with
   surrounding context lines on rejection.
3. Invisible LibCST + M1/F6 structural verification before write, catching
   unintended sibling-definition scope shifts across untouched definitions and
   recording F6 ``post_nodes`` telemetry.
4. In ``structured`` mode only, large (``> 400`` line) Python views render a
   numbered structural outline (Alg 1, R1/R2), ranged views snap outward to
   whole syntactic units (Alg 1, R3), and unit-boundary conservation (Alg 2)
   rejects edits that silently re-nest an edited ``def``/``class`` or swallow
   an untouched sibling into another block. ``literal`` mode is unaffected.

``str_replace_editor`` is a **legacy reproducibility interface**, retained for
the historical ``dual-tool-v3`` / 6-arm studies; the active ``lit-4arm-v1``
interfaces are ``codestruct.py`` (``read_code`` / ``edit_code``) and
``graph_tools.py`` (``search_entity`` / ``traverse_graph``).
"""

from __future__ import annotations

import difflib
import os
import textwrap
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import libcst as cst
from libcst.metadata import MetadataWrapper, PositionProvider

from ..m1_graph import NodeKind, Span, extract_definition_spans
from ._io import (
    UTF8_BOM,
    UTF8_BOM_BYTES,
    atomic_write_bytes,
    detect_newline,
    normalize_newlines,
    split_bom,
)
from .compile_gate import GateVerdict, compile_gate

__all__ = ["EditorMode", "EditorResult", "execute_editor_command"]

EditorMode = Literal["literal", "structured"]

_PYTHON_SUFFIXES = frozenset({".py", ".pyi"})
_EDIT_CONTEXT_LINES = 4
_ERROR_CONTEXT_LINES = 3
_MAX_VIEW_LINES = 400
_MAX_OUTPUT_CHARS = 16000
_MAX_DIR_DEPTH = 2
_MAX_OUTLINE_LINES = 300
_MAX_OUTLINE_CHARS = 8000


@dataclass(frozen=True)
class EditorResult:
    """Structured result of an editor command."""

    ok: bool
    command: str
    path: str
    output: str
    changed: bool = False
    applied: bool = False
    gate_rejected: bool = False
    structural_rejected: bool = False
    error_kind: str | None = None
    match_strategy: str | None = None
    touched_nodes: tuple[str, ...] = ()
    post_nodes: tuple[str, ...] = ()
    source: str | None = None
    diff: str = ""
    view_summary_used: bool = False
    view_unit_expanded: bool = False
    boundary_rejected: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "command": self.command,
            "path": self.path,
            "output": self.output,
            "changed": self.changed,
            "applied": self.applied,
            "gate_rejected": self.gate_rejected,
            "structural_rejected": self.structural_rejected,
            "error_kind": self.error_kind,
            "match_strategy": self.match_strategy,
            "touched_nodes": list(self.touched_nodes),
            "post_nodes": list(self.post_nodes),
            "diff": self.diff,
            "view_summary_used": self.view_summary_used,
            "view_unit_expanded": self.view_unit_expanded,
            "boundary_rejected": self.boundary_rejected,
        }


def _resolve_contained_path(root: Path, raw_path: str) -> tuple[Path, str]:
    """Resolve ``raw_path`` inside ``root``, rejecting traversal outside ``root``."""
    root_real = root.resolve()
    cleaned = raw_path.strip()
    if not cleaned:
        raise ValueError("path must be non-empty")
    candidate = Path(cleaned)
    resolved = candidate.resolve() if candidate.is_absolute() else (root_real / candidate).resolve()
    try:
        rel = resolved.relative_to(root_real).as_posix()
    except ValueError as exc:
        raise ValueError(f"path {raw_path!r} escapes workspace root {root_real}") from exc
    return resolved, rel or "."


def _is_python_path(rel_path: str) -> bool:
    return Path(rel_path).suffix.lower() in _PYTHON_SUFFIXES


def _format_numbered_lines(lines: Sequence[str], start_line: int = 1) -> str:
    return "\n".join(f"{start_line + idx:6d}\t{line}" for idx, line in enumerate(lines))


def _truncate_text(text: str, limit: int = _MAX_OUTPUT_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "\n... [output truncated]"


def _cst_outline_spans(body: str) -> tuple[tuple[int, int], ...]:
    """Return sorted ``(start_line, end_line)`` for every ``def``/``class``.

    The reported ``start_line`` is the ``def``/``class`` line itself (LibCST
    positions exclude decorators; ``_outline_header_lines`` recovers them).
    Returns an empty tuple when the body does not parse as a module.
    """
    try:
        module = cst.parse_module(body)
    except (cst.ParserSyntaxError, RecursionError, ValueError):
        return ()
    wrapper = MetadataWrapper(module, unsafe_skip_copy=True)
    positions = wrapper.resolve(PositionProvider)

    out: list[tuple[int, int]] = []

    def visit(node: cst.CSTNode) -> None:
        if isinstance(node, (cst.FunctionDef, cst.ClassDef)):
            pos = positions.get(node)
            if pos is not None:
                out.append((pos.start.line, pos.end.line))
        for child in node.children:
            visit(child)

    visit(module)
    return tuple(sorted(out))


def _is_string_or_comment(line: str) -> bool:
    stripped = line.lstrip()
    if stripped.startswith("#"):
        return True
    first = stripped[0] if stripped else ""
    return first in ("'", '"')


def _signature_end_line(lines: list[str], start_line: int) -> int:
    """Return the line of the closing ``:`` of a ``def``/``class`` signature.

    Follows bracketed continuations, ignoring parentheses inside string
    literals and ``#`` comments, so multi-line signatures are captured.
    Falls back to ``start_line`` if no closing line is found.
    """
    depth = 0
    for ln in range(start_line, min(len(lines), start_line + 200) + 1):
        text = lines[ln - 1]
        if _is_string_or_comment(text):
            continue
        for ch in text:
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
        if depth <= 0 and text.rstrip().endswith(":"):
            return ln
    return start_line


def _outline_header_lines(body_lines: list[str], start_line: int) -> tuple[int, list[str]]:
    """Return ``(first_line, header_lines)`` for a definition whose ``def``/``class``
    line is ``start_line``.

    ``first_line`` is the first decorator line above the definition (or the
    definition line itself when it has no decorators); ``header_lines`` runs from
    ``first_line`` through the last signature line (the line holding the closing
    ``:``).
    """
    first = start_line
    while first > 1 and body_lines[first - 2].lstrip().startswith("@"):
        first -= 1
    end_line = _signature_end_line(body_lines, start_line)
    return first, body_lines[first - 1 : end_line]


def _build_structural_outline(rel_path: str, body: str, total: int) -> str | None:
    """Render a numbered structural outline of a large Python file.

    Lists module-level ``import``/``from ... import`` lines, compact
    ``def``/``class``/``async def`` headers (decorators + signature lines), and
    ``(... lines a-b)`` elision markers for each definition body, with exact
    ``[start-line end-line]`` ranges. Returns ``(outline, True)`` or ``None``
    when the body yields no definitions so the caller falls back to the
    standard 400-line view.
    """
    lines = body.splitlines()
    spans = _cst_outline_spans(body)
    if not spans:
        return None

    out: list[str] = []
    out.append(
        f"Contents of {rel_path} (structural outline of {total} lines; "
        f"use view_range [start, end] to read full bodies):"
    )
    last_emitted = 0

    def _emit(ln: int, text: str) -> None:
        nonlocal last_emitted
        if ln > last_emitted + 1:
            out.append("")
        out.append(f"{ln:6d}\t{text}")
        last_emitted = ln

    entries: list[tuple[int, str]] = []
    def_starts = {s for s, _e in spans}
    for i in range(total):
        ln = i + 1
        text = lines[i]
        stripped = text.lstrip()
        if ln not in def_starts and (
            stripped.startswith("import ") or stripped.startswith("from ")
        ):
            entries.append((ln, text))
    for start, end in spans:
        first, header_lines = _outline_header_lines(lines, start)
        header = " ".join(h.strip() for h in header_lines)
        if len(header) > 80:
            header = header[:77] + "..."
        entries.append((first, f"[{start}-{end}] {header}"))
    entries.sort(key=lambda item: item[0])
    for ln, text in entries:
        _emit(ln, text)

    outline = "\n".join(out)
    if len(outline) > _MAX_OUTLINE_CHARS or len(out) > _MAX_OUTLINE_LINES:
        return None
    return outline


def _snap_view_range_to_unit(body: str, start_line: int, end_line: int) -> tuple[int, int] | None:
    """Expand a requested view range to whole syntactic-unit boundaries.

    Considers the definitions whose spans strictly contain the requested range
    (at least one boundary cuts inside them). When the innermost unit fits
    inside ``_MAX_VIEW_LINES`` lines the range snaps to its full span,
    preferring the innermost function over an enclosing class (a class larger
    than the limit snaps to the smallest inner function that fits instead).
    Returns ``None`` when the range already lies inside a complete unit, no
    unit strictly contains it, or no candidate fits the limit — in which case
    the caller keeps the requested range unchanged.
    """
    spans = extract_definition_spans("view", body)
    if not spans:
        return None

    def _strictly_contains(sp: Span) -> bool:
        cuts_start = sp.start_line < start_line
        cuts_end = end_line < sp.end_line
        within = sp.start_line <= start_line and end_line <= sp.end_line
        return (cuts_start or cuts_end) and within

    def _fits(sp: Span) -> bool:
        return sp.end_line - sp.start_line + 1 <= _MAX_VIEW_LINES

    candidates = [t for t in spans if _strictly_contains(t[2])]
    if not candidates:
        return None

    inner = min(candidates, key=lambda t: (t[2].end_line - t[2].start_line, t[2].start_line))
    if _fits(inner[2]):
        sp = inner[2]
    else:
        # The innermost (enclosing) unit is too large; snap to the innermost
        # function whose span fits, if one exists within it.
        inner_fns = [
            t
            for t in spans
            if t[1] == NodeKind.FUNCTION
            and inner[2].start_line <= t[2].start_line
            and t[2].end_line <= inner[2].end_line
            and _strictly_contains(t[2])
            and _fits(t[2])
        ]
        if not inner_fns:
            return None
        sp = min(inner_fns, key=lambda t: (t[2].end_line - t[2].start_line, t[2].start_line))[2]

    new_start = min(start_line, sp.start_line)
    new_end = max(end_line, sp.end_line)
    if new_start > start_line or new_end < end_line:
        return None
    if (new_start, new_end) == (start_line, end_line):
        return None
    return (new_start, new_end)


def _run_view(
    resolved: Path, rel_path: str, view_range: Sequence[int] | None, *, mode: EditorMode
) -> EditorResult:
    if not resolved.exists():
        return EditorResult(
            ok=False,
            command="view",
            path=rel_path,
            output=f"error: path does not exist: {rel_path}",
            error_kind="not_found",
        )
    if resolved.is_dir():
        entries: list[str] = []
        base_parts = len(resolved.parts)
        for cur_root, dirnames, filenames in os.walk(resolved):
            cur = Path(cur_root)
            depth = len(cur.parts) - base_parts
            dirnames[:] = sorted(
                d for d in dirnames if not d.startswith(".") and d != "__pycache__"
            )
            if depth > _MAX_DIR_DEPTH:
                dirnames[:] = []
                continue
            rel_dir = cur.relative_to(resolved).as_posix()
            prefix = f"{rel_dir}/" if rel_dir != "." else ""
            if depth > 0:
                entries.append(f"{prefix}")
            if depth < _MAX_DIR_DEPTH:
                for fname in sorted(filenames):
                    if not fname.startswith("."):
                        entries.append(f"{prefix}{fname}")
        listing = "\n".join(entries) if entries else "(empty directory)"
        return EditorResult(
            ok=True,
            command="view",
            path=rel_path,
            output=_truncate_text(f"Directory listing for {rel_path} (up to 2 levels):\n{listing}"),
        )

    try:
        raw = resolved.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return EditorResult(
            ok=False,
            command="view",
            path=rel_path,
            output=f"error: failed to read {rel_path}: {exc}",
            error_kind="io_error",
        )

    _, body = split_bom(raw)
    lines = body.splitlines()
    total = len(lines)
    if total == 0:
        return EditorResult(
            ok=True,
            command="view",
            path=rel_path,
            output=f"File {rel_path} is empty (0 lines).",
        )

    start_line = 1
    end_line = total
    if view_range is not None:
        if len(view_range) != 2:
            return EditorResult(
                ok=False,
                command="view",
                path=rel_path,
                output="error: view_range must be a 2-element [start_line, end_line] list",
                error_kind="invalid_args",
            )
        start_line, end_line = int(view_range[0]), int(view_range[1])
        if end_line == -1:
            end_line = total
        if start_line < 1 or start_line > total or end_line < start_line:
            return EditorResult(
                ok=False,
                command="view",
                path=rel_path,
                output=(
                    f"error: invalid view_range [{start_line}, {end_line}] for "
                    f"{rel_path} ({total} lines)"
                ),
                error_kind="invalid_args",
            )
        end_line = min(end_line, total)
    view_unit_expanded = False

    if (
        mode == "structured"
        and _is_python_path(rel_path)
        and view_range is None
        and total > _MAX_VIEW_LINES
    ):
        outline = _build_structural_outline(rel_path, body, total)
        if outline is not None:
            return EditorResult(
                ok=True,
                command="view",
                path=rel_path,
                output=_truncate_text(outline),
                view_summary_used=True,
            )

    if (
        mode == "structured"
        and _is_python_path(rel_path)
        and view_range is not None
        and view_range[1] != -1
    ):
        snapped = _snap_view_range_to_unit(body, start_line, end_line)
        if snapped is not None:
            start_line, end_line = snapped
            view_unit_expanded = True

    sliced = lines[start_line - 1 : end_line]
    truncated = False
    if len(sliced) > _MAX_VIEW_LINES:
        sliced = sliced[:_MAX_VIEW_LINES]
        truncated = True

    end_shown = start_line + len(sliced) - 1
    header = f"Contents of {rel_path} (lines {start_line}-{end_shown} of {total}):"
    rendered = f"{header}\n{_format_numbered_lines(sliced, start_line)}"
    if truncated:
        rendered += "\n... [truncated; specify view_range to read remaining lines]"
    return EditorResult(
        ok=True,
        command="view",
        path=rel_path,
        output=_truncate_text(rendered),
        view_unit_expanded=view_unit_expanded,
    )


def _line_of_offset(text: str, offset: int) -> int:
    return text[:offset].count("\n") + 1


def _occurrence_lines(text: str, needle: str) -> list[int]:
    lines: list[int] = []
    start = 0
    while True:
        idx = text.find(needle, start)
        if idx < 0:
            break
        lines.append(_line_of_offset(text, idx))
        start = idx + max(1, len(needle))
    return lines


def _leading_indent(line: str) -> str:
    stripped = line.lstrip(" \t")
    return line[: len(line) - len(stripped)]


def _common_indent(lines: Sequence[str]) -> str | None:
    indents = [_leading_indent(line) for line in lines if line.strip() != ""]
    if not indents:
        return ""
    shortest = min(indents, key=len)
    if all(ind.startswith(shortest) for ind in indents):
        return shortest
    return None


def _reindent_block(text: str, target_indent: str, newline: str) -> str:
    dedented = textwrap.dedent(text.replace("\r\n", "\n").replace("\r", "\n"))
    reindented = "\n".join(
        f"{target_indent}{line}" if line.strip() != "" else "" for line in dedented.split("\n")
    )
    return reindented if newline == "\n" else reindented.replace("\n", newline)


def _find_indent_normalized_match(
    body: str,
    old_str: str,
    new_str: str,
    newline: str,
) -> tuple[str | None, list[int], int]:
    """Attempt unique indentation-normalized matching for Python blocks.

    Strips uniform base indentation and trailing whitespace per line while
    preserving internal relative indentation. Returns ``(candidate, match_lines,
    start_line)`` where ``candidate`` is non-None iff exactly one window matches.
    """
    old_lines_raw = old_str.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not old_lines_raw:
        return None, [], 0
    old_base = _common_indent(old_lines_raw)
    if old_base is None:
        return None, [], 0
    old_norm = [
        (line[len(old_base) :].rstrip(" \t") if line.strip() != "" else "")
        for line in old_lines_raw
    ]

    body_lines = body.splitlines(keepends=True)
    n_old = len(old_norm)
    if n_old == 0 or len(body_lines) < n_old:
        return None, [], 0

    matches: list[tuple[int, str]] = []
    for start_idx in range(len(body_lines) - n_old + 1):
        window_plain = [line.rstrip("\r\n") for line in body_lines[start_idx : start_idx + n_old]]
        win_base = _common_indent(window_plain)
        if win_base is None:
            continue
        win_norm = [
            (line[len(win_base) :].rstrip(" \t") if line.strip() != "" else "")
            for line in window_plain
        ]
        if win_norm == old_norm:
            matches.append((start_idx, win_base))

    if len(matches) != 1:
        return None, [idx + 1 for idx, _ in matches], 0

    start_idx, win_base = matches[0]
    replaced_block = _reindent_block(new_str, win_base, newline)
    orig_slice = "".join(body_lines[start_idx : start_idx + n_old])
    # Preserve whether the matched slice ended with a line break.
    slice_trailing_nl = ""
    for ch_nl in ("\r\n", "\r", "\n"):
        if orig_slice.endswith(ch_nl):
            slice_trailing_nl = ch_nl
            break
    if slice_trailing_nl and not replaced_block.endswith(("\n", "\r")):
        replaced_block += slice_trailing_nl
    elif not slice_trailing_nl and replaced_block.endswith(("\n", "\r")):
        replaced_block = replaced_block.rstrip("\r\n")

    candidate = (
        "".join(body_lines[:start_idx]) + replaced_block + "".join(body_lines[start_idx + n_old :])
    )
    return candidate, [start_idx + 1], start_idx + 1


def _touched_nodes(
    spans: Sequence[tuple[str, Any, Span]], start_line: int, end_line: int
) -> tuple[str, ...]:
    hits = [
        node_id
        for node_id, _kind, sp in spans
        if not (sp.end_line < start_line or sp.start_line > end_line)
    ]
    return tuple(hits)


def _format_compile_error(verdict: GateVerdict, candidate_body: str, rel_path: str) -> str:
    header = f"error: edit rejected by syntax check: {verdict.reason or rel_path}"
    if verdict.line is None:
        return header
    lines = candidate_body.splitlines()
    if not lines:
        return header
    lo = max(1, verdict.line - _ERROR_CONTEXT_LINES)
    hi = min(len(lines), verdict.line + _ERROR_CONTEXT_LINES)
    snippet_lines: list[str] = []
    for ln in range(lo, hi + 1):
        snippet_lines.append(f"{ln:6d}\t{lines[ln - 1]}")
        if ln == verdict.line and verdict.col is not None:
            snippet_lines.append(f"      \t{' ' * verdict.col}^")
    return f"{header}\n" + "\n".join(snippet_lines)


class _DefScopeCollector(cst.CSTVisitor):
    """Collect ``(start_line, scope_path, qualname)`` for every ``def``/``class``."""

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self) -> None:
        super().__init__()
        self._scope: list[str] = []
        self.defs: dict[int, tuple[str, str]] = {}

    def _record(self, node: cst.FunctionDef | cst.ClassDef) -> None:
        rng = self.get_metadata(PositionProvider, node, None)
        if rng is not None:
            scope = ".".join(self._scope)
            self.defs[rng.start.line] = (
                scope,
                f"{scope}.{node.name.value}" if scope else node.name.value,
            )

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        self._record(node)
        self._scope.append(f"class:{node.name.value}")

    def leave_ClassDef(self, original_node: cst.ClassDef) -> None:
        self._scope.pop()

    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        self._record(node)
        self._scope.append(f"def:{node.name.value}")

    def leave_FunctionDef(self, original_node: cst.FunctionDef) -> None:
        self._scope.pop()

    def visit_If(self, node: cst.If) -> None:
        self._scope.append("if")

    def leave_If(self, original_node: cst.If) -> None:
        self._scope.pop()

    def visit_Try(self, node: cst.Try) -> None:
        self._scope.append("try")

    def leave_Try(self, original_node: cst.Try) -> None:
        self._scope.pop()

    def visit_With(self, node: cst.With) -> None:
        self._scope.append("with")

    def leave_With(self, original_node: cst.With) -> None:
        self._scope.pop()


def _cst_def_scopes(text: str) -> dict[int, tuple[str, str]]:
    wrapper = MetadataWrapper(cst.parse_module(text), unsafe_skip_copy=True)
    collector = _DefScopeCollector()
    wrapper.visit(collector)
    return collector.defs


class _BoundaryScopeCollector(cst.CSTVisitor):
    """Collect ``(start_line, end_line, scope_path, qualname)`` for every ``def``/``class``.

    Mirrors :class:`_DefScopeCollector`'s scope conventions but additionally
    records each definition's end line so unit-boundary conservation (Alg 2)
    can reason about whole syntactic units.
    """

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self) -> None:
        super().__init__()
        self._scope: list[str] = []
        self.entries: list[tuple[int, int, str, str]] = []

    def _record(self, node: cst.FunctionDef | cst.ClassDef) -> None:
        pos = self.get_metadata(PositionProvider, node, None)
        if pos is None:
            return
        scope = ".".join(self._scope)
        qual = f"{scope}.{node.name.value}" if scope else node.name.value
        self.entries.append((pos.start.line, pos.end.line, scope, qual))

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        self._record(node)
        self._scope.append(f"class:{node.name.value}")

    def leave_ClassDef(self, original_node: cst.ClassDef) -> None:
        self._scope.pop()

    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        self._record(node)
        self._scope.append(f"def:{node.name.value}")

    def leave_FunctionDef(self, original_node: cst.FunctionDef) -> None:
        self._scope.pop()

    def visit_If(self, node: cst.If) -> None:
        self._scope.append("if")

    def leave_If(self, original_node: cst.If) -> None:
        self._scope.pop()

    def visit_Try(self, node: cst.Try) -> None:
        self._scope.append("try")

    def leave_Try(self, original_node: cst.Try) -> None:
        self._scope.pop()

    def visit_With(self, node: cst.With) -> None:
        self._scope.append("with")

    def leave_With(self, original_node: cst.With) -> None:
        self._scope.pop()


def _cst_boundary_entries(text: str) -> list[tuple[int, int, str, str]]:
    wrapper = MetadataWrapper(cst.parse_module(text), unsafe_skip_copy=True)
    collector = _BoundaryScopeCollector()
    wrapper.visit(collector)
    return collector.entries


def _check_structural_safety(
    orig_body: str,
    cand_body: str,
    rel_path: str,
    edit_start_line: int,
    old_line_count: int,
    new_line_count: int,
) -> tuple[str | None, tuple[str, ...]]:
    """Verify LibCST parseability and detect unintended sibling scope shifts.

    Checks whether any untouched definition strictly below the edit region
    silently changed its enclosing AST scope (e.g., top-level or class method
    absorbed into an enclosing block or stripped of its enclosing class due to
    indentation drift, which CPython's compiler accepts silently). Returns
    ``(error_message, post_node_ids)``.
    """
    try:
        cand_scopes = _cst_def_scopes(cand_body)
    except (cst.ParserSyntaxError, RecursionError) as exc:
        msg = exc.message if isinstance(exc, cst.ParserSyntaxError) else str(exc)
        return f"error: edit rejected by CST validation ({rel_path}): {msg}", ()

    try:
        orig_scopes = _cst_def_scopes(orig_body)
    except (cst.ParserSyntaxError, RecursionError):
        orig_scopes = {}

    edit_end_line = edit_start_line + max(0, old_line_count - 1)
    line_delta = new_line_count - old_line_count
    orig_lines = orig_body.splitlines()
    cand_lines = cand_body.splitlines()

    for orig_line, (orig_scope, orig_qual) in orig_scopes.items():
        if orig_line <= edit_end_line:
            continue
        expected_cand_line = orig_line + line_delta
        if not (1 <= expected_cand_line <= len(cand_lines)):
            continue
        orig_hdr = orig_lines[orig_line - 1].strip() if orig_line <= len(orig_lines) else ""
        cand_hdr = cand_lines[expected_cand_line - 1].strip()
        if orig_hdr != cand_hdr:
            continue
        cand_hit = cand_scopes.get(expected_cand_line)
        if cand_hit is None or cand_hit[0] != orig_scope:
            new_qual = cand_hit[1] if cand_hit is not None else "<missing>"
            msg = (
                f"error: edit rejected by structural guard ({rel_path}): "
                f"untouched definition `{orig_qual}` shifted enclosing scope to `{new_qual}` "
                f"at line {expected_cand_line}; check indentation around lines "
                f"{edit_start_line}-{edit_start_line + max(1, new_line_count) - 1}."
            )
            return msg, ()

    cand_spans = extract_definition_spans(rel_path, cand_body)
    post_nodes = _touched_nodes(
        cand_spans,
        edit_start_line,
        edit_start_line + max(1, new_line_count) - 1,
    )
    return None, post_nodes


def _check_unit_boundary_conservation(
    orig_body: str,
    cand_body: str,
    rel_path: str,
    edit_start_line: int,
    old_line_count: int,
    new_line_count: int,
) -> str | None:
    """Unit-boundary conservation (Alg 2) for edits inside ``def``/``class`` bodies.

    In addition to the sibling scope guard (which watches defs strictly *below*
    the edit region), this check conserves the boundaries of the edited unit
    itself. Because ``str_replace``/``insert`` shift the region rigidly, a
    definition can only change its enclosing scope if its own ``def``/``class``
    header line (or a block around it) falls inside the edit region. It matches
    each candidate definition whose header is in the candidate edit region
    (plus, defensively, one that maps back into the original region) against the
    original definition at the same logical position and rejects when the
    definition's enclosing scope path changed — i.e. the edit un-nested/re-nested
    the definition or swallowed a sibling into the edited block. A def whose
    header was edited but whose enclosing scope is preserved is allowed (a
    normal edit such as changing a signature or body). Returns a neutral error
    message or ``None`` when boundaries are conserved.
    """
    try:
        cand_entries = _cst_boundary_entries(cand_body)
    except (cst.ParserSyntaxError, RecursionError) as exc:
        msg = exc.message if isinstance(exc, cst.ParserSyntaxError) else str(exc)
        return (
            f"error: edit rejected by structural scope check ({rel_path}): "
            f"candidate does not parse ({msg})"
        )

    orig_entries: list[tuple[int, int, str, str]] = []
    try:
        orig_entries = _cst_boundary_entries(orig_body)
    except (cst.ParserSyntaxError, RecursionError):
        # The original file did not parse; the sibling-scope guard owns this
        # file's verification, so no original boundaries are conserved here.
        return None

    edit_end_orig = edit_start_line + max(0, old_line_count - 1)
    edit_end_cand = edit_start_line + max(0, new_line_count - 1)
    delta = new_line_count - old_line_count
    orig_lines = orig_body.splitlines()
    cand_lines = cand_body.splitlines()
    orig_by_line: dict[int, tuple[int, int, str, str]] = {entry[0]: entry for entry in orig_entries}

    for cs, _ce, c_scope, qual in cand_entries:
        # Only consider definitions the edit region could have re-scoped:
        # header in the candidate edit region, or (defensively) one that maps
        # back into the original edit region.
        os_ = cs - delta
        if not (edit_start_line <= cs <= edit_end_cand):
            if not (edit_start_line <= os_ <= edit_end_orig):
                continue
        if not (1 <= os_ <= len(orig_lines)):
            continue
        o_entry = orig_by_line.get(os_)
        if o_entry is None:
            continue  # no def originally started on this logical line
        o_scope = o_entry[2]
        # Match by the stripped header line so a rename still maps to the same
        # logical definition; a changed header text means the definition was
        # intentionally re-written, not re-scoped.
        if orig_lines[os_ - 1].strip() != cand_lines[cs - 1].strip():
            continue
        if o_scope == c_scope:
            continue
        o_lbl = o_scope or "<module>"
        c_lbl = c_scope or "<module>"
        if c_scope and not o_scope:
            msg = (
                f"error: edit rejected by structural scope check ({rel_path}): "
                f"definition `{qual}` was swallowed into `{c_lbl}` (it was "
                f"module-level); sibling definitions must stay outside the "
                f"edited block."
            )
        else:
            msg = (
                f"error: edit rejected by structural scope check ({rel_path}): "
                f"definition `{qual}` changed enclosing scope `{o_lbl}` -> `{c_lbl}`; "
                f"the edited unit's boundary was not conserved."
            )
        return msg
    return None


def _snippet_around(text: str, start_line: int, n_lines: int) -> str:
    lines = text.splitlines()
    if not lines:
        return ""
    lo = max(1, start_line - _EDIT_CONTEXT_LINES)
    hi = min(len(lines), start_line + max(1, n_lines) + _EDIT_CONTEXT_LINES - 1)
    return _format_numbered_lines(lines[lo - 1 : hi], lo)


def _unified_diff(rel_path: str, old_body: str, new_body: str) -> str:
    if old_body == new_body:
        return ""
    return "".join(
        difflib.unified_diff(
            old_body.splitlines(keepends=True),
            new_body.splitlines(keepends=True),
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
        )
    )


def _commit_python_candidate(
    *,
    resolved: Path,
    rel_path: str,
    command: str,
    orig_body: str,
    cand_body: str,
    has_bom: bool,
    mode: EditorMode,
    edit_start_line: int,
    old_line_count: int,
    new_line_count: int,
    match_strategy: str | None,
    write: bool,
) -> EditorResult:
    is_py = _is_python_path(rel_path)
    touched: tuple[str, ...] = ()
    post: tuple[str, ...] = ()

    if mode == "structured" and is_py:
        orig_spans = extract_definition_spans(rel_path, orig_body)
        touched = _touched_nodes(
            orig_spans,
            edit_start_line,
            edit_start_line + max(1, old_line_count) - 1,
        )
        verdict = compile_gate(cand_body, filename=rel_path)
        if verdict.rejected:
            return EditorResult(
                ok=False,
                command=command,
                path=rel_path,
                output=_format_compile_error(verdict, cand_body, rel_path),
                changed=False,
                applied=False,
                gate_rejected=True,
                error_kind="syntax_error",
                match_strategy=match_strategy,
                touched_nodes=touched,
            )
        struct_err, post = _check_structural_safety(
            orig_body, cand_body, rel_path, edit_start_line, old_line_count, new_line_count
        )
        if struct_err is None:
            struct_err = _check_unit_boundary_conservation(
                orig_body,
                cand_body,
                rel_path,
                edit_start_line,
                old_line_count,
                new_line_count,
            )
        if struct_err is not None:
            boundary = "structural scope check" in struct_err
            return EditorResult(
                ok=False,
                command=command,
                path=rel_path,
                output=struct_err,
                changed=False,
                applied=False,
                structural_rejected=True,
                boundary_rejected=boundary,
                error_kind="structural_error",
                match_strategy=match_strategy,
                touched_nodes=touched,
            )

    changed = cand_body != orig_body
    if write and changed:
        payload = cand_body.encode("utf-8")
        if has_bom:
            payload = UTF8_BOM_BYTES + payload
        atomic_write_bytes(resolved, payload)

    full_source = f"{UTF8_BOM}{cand_body}" if has_bom else cand_body
    snippet = _snippet_around(cand_body, edit_start_line, new_line_count)
    out_msg = f"Edited {rel_path}." + (f"\n{snippet}" if snippet else "")
    return EditorResult(
        ok=True,
        command=command,
        path=rel_path,
        output=_truncate_text(out_msg),
        changed=changed,
        applied=True,
        match_strategy=match_strategy,
        touched_nodes=touched,
        post_nodes=post,
        source=full_source,
        diff=_unified_diff(rel_path, orig_body, cand_body),
    )


def execute_editor_command(
    root: Path,
    command: str,
    path: str,
    *,
    mode: EditorMode = "structured",
    view_range: Sequence[int] | None = None,
    file_text: str | None = None,
    old_str: str | None = None,
    new_str: str | None = None,
    insert_line: int | None = None,
    write: bool = True,
) -> EditorResult:
    """Execute a ``str_replace_editor`` command inside ``root``."""
    try:
        resolved, rel_path = _resolve_contained_path(root, path)
    except ValueError as exc:
        return EditorResult(
            ok=False,
            command=command,
            path=path,
            output=f"error: {exc}",
            error_kind="invalid_args",
        )

    if command == "view":
        return _run_view(resolved, rel_path, view_range, mode=mode)

    if command == "create":
        if file_text is None:
            return EditorResult(
                ok=False,
                command="create",
                path=rel_path,
                output="error: create requires `file_text`",
                error_kind="invalid_args",
            )
        if resolved.exists():
            return EditorResult(
                ok=False,
                command="create",
                path=rel_path,
                output=f"error: file already exists: {rel_path}",
                error_kind="already_exists",
            )
        has_bom, cand_body = split_bom(file_text)
        if mode == "structured" and _is_python_path(rel_path):
            verdict = compile_gate(cand_body, filename=rel_path)
            if verdict.rejected:
                return EditorResult(
                    ok=False,
                    command="create",
                    path=rel_path,
                    output=_format_compile_error(verdict, cand_body, rel_path),
                    gate_rejected=True,
                    error_kind="syntax_error",
                )
            try:
                cst.parse_module(cand_body)
            except (cst.ParserSyntaxError, RecursionError) as exc:
                msg = exc.message if isinstance(exc, cst.ParserSyntaxError) else str(exc)
                return EditorResult(
                    ok=False,
                    command="create",
                    path=rel_path,
                    output=f"error: edit rejected by CST validation ({rel_path}): {msg}",
                    structural_rejected=True,
                    error_kind="structural_error",
                )
        if write:
            payload = cand_body.encode("utf-8")
            if has_bom:
                payload = UTF8_BOM_BYTES + payload
            atomic_write_bytes(resolved, payload)
        post_nodes = (
            tuple(nid for nid, _k, _sp in extract_definition_spans(rel_path, cand_body))
            if (mode == "structured" and _is_python_path(rel_path))
            else ()
        )
        return EditorResult(
            ok=True,
            command="create",
            path=rel_path,
            output=f"Created {rel_path}.",
            changed=True,
            applied=True,
            post_nodes=post_nodes,
            source=file_text,
            diff=_unified_diff(rel_path, "", cand_body),
        )

    if command not in ("str_replace", "insert"):
        return EditorResult(
            ok=False,
            command=command,
            path=rel_path,
            output=(
                f"error: unknown command {command!r}; expected view, create, str_replace, or insert"
            ),
            error_kind="invalid_args",
        )

    if not resolved.is_file():
        return EditorResult(
            ok=False,
            command=command,
            path=rel_path,
            output=f"error: file not found: {rel_path}",
            error_kind="not_found",
        )
    try:
        raw_text = resolved.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return EditorResult(
            ok=False,
            command=command,
            path=rel_path,
            output=f"error: failed to read {rel_path}: {exc}",
            error_kind="io_error",
        )

    has_bom, orig_body = split_bom(raw_text)
    newline = detect_newline(orig_body)

    if command == "str_replace":
        if not old_str:
            return EditorResult(
                ok=False,
                command="str_replace",
                path=rel_path,
                output="error: str_replace requires non-empty `old_str`",
                error_kind="invalid_args",
            )
        if new_str is None:
            return EditorResult(
                ok=False,
                command="str_replace",
                path=rel_path,
                output="error: str_replace requires `new_str`",
                error_kind="invalid_args",
            )
        norm_old = normalize_newlines(old_str, newline)
        norm_new = normalize_newlines(new_str, newline)
        count = orig_body.count(norm_old)
        if count == 1:
            idx = orig_body.index(norm_old)
            start_line = _line_of_offset(orig_body, idx)
            cand_body = orig_body.replace(norm_old, norm_new, 1)
            return _commit_python_candidate(
                resolved=resolved,
                rel_path=rel_path,
                command="str_replace",
                orig_body=orig_body,
                cand_body=cand_body,
                has_bom=has_bom,
                mode=mode,
                edit_start_line=start_line,
                old_line_count=len(norm_old.splitlines()) or 1,
                new_line_count=len(norm_new.splitlines()) or 1,
                match_strategy="exact",
                write=write,
            )
        if count > 1:
            occ = ", ".join(str(ln) for ln in _occurrence_lines(orig_body, norm_old))
            return EditorResult(
                ok=False,
                command="str_replace",
                path=rel_path,
                output=(
                    f"error: old_str matched {count} locations in {rel_path} "
                    f"(lines {occ}); include more surrounding context to make it unique"
                ),
                error_kind="ambiguous_target",
            )
        if mode == "structured" and _is_python_path(rel_path):
            cand_body, occ_lines, start_line = _find_indent_normalized_match(
                orig_body, norm_old, norm_new, newline
            )
            if cand_body is not None:
                return _commit_python_candidate(
                    resolved=resolved,
                    rel_path=rel_path,
                    command="str_replace",
                    orig_body=orig_body,
                    cand_body=cand_body,
                    has_bom=has_bom,
                    mode=mode,
                    edit_start_line=start_line,
                    old_line_count=len(norm_old.splitlines()) or 1,
                    new_line_count=len(norm_new.splitlines()) or 1,
                    match_strategy="indent_normalized",
                    write=write,
                )
            if len(occ_lines) > 1:
                occ = ", ".join(str(ln) for ln in occ_lines)
                return EditorResult(
                    ok=False,
                    command="str_replace",
                    path=rel_path,
                    output=(
                        f"error: old_str matched {len(occ_lines)} locations in {rel_path} "
                        f"(lines {occ}); include more surrounding context to make it unique"
                    ),
                    error_kind="ambiguous_target",
                )
        return EditorResult(
            ok=False,
            command="str_replace",
            path=rel_path,
            output=f"error: old_str not found in {rel_path}",
            error_kind="target_not_found",
        )

    # command == "insert"
    if insert_line is None or new_str is None:
        return EditorResult(
            ok=False,
            command="insert",
            path=rel_path,
            output="error: insert requires `insert_line` and `new_str`",
            error_kind="invalid_args",
        )
    lines = orig_body.splitlines(keepends=True)
    if insert_line < 0 or insert_line > len(lines):
        return EditorResult(
            ok=False,
            command="insert",
            path=rel_path,
            output=(
                f"error: insert_line {insert_line} out of range [0, {len(lines)}] for {rel_path}"
            ),
            error_kind="invalid_args",
        )
    ins_text = normalize_newlines(new_str, newline)
    if ins_text and not ins_text.endswith(("\n", "\r")):
        ins_text += newline
    if (
        insert_line > 0
        and lines[insert_line - 1]
        and not lines[insert_line - 1].endswith(("\n", "\r"))
    ):
        lines[insert_line - 1] += newline
    cand_body = "".join(lines[:insert_line]) + ins_text + "".join(lines[insert_line:])
    return _commit_python_candidate(
        resolved=resolved,
        rel_path=rel_path,
        command="insert",
        orig_body=orig_body,
        cand_body=cand_body,
        has_bom=has_bom,
        mode=mode,
        edit_start_line=insert_line + 1,
        old_line_count=0,
        new_line_count=len(ins_text.splitlines()) or 1,
        match_strategy=None,
        write=write,
    )
