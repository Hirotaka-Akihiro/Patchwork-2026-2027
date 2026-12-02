"""Visible CodeStruct-style AST reading and editing primitives (``read_unit`` & ``edit_unit``).

Implements the two standalone structured action primitives from CodeStruct
(Kim et al., ACL 2026) over Python CST/AST entities backed by Patchwork M3's
safety gates (LibCST lossless indentation handling, pre-write CPython
``compile_gate``, and sibling-scope-shift verification).

``read_unit`` / ``edit_unit`` are **legacy reproducibility interfaces**,
retained for the historical ``dual-tool-v3`` / 6-arm studies; the active
``lit-4arm-v1`` interfaces are ``codestruct.py`` (``read_code`` / ``edit_code``)
and ``graph_tools.py`` (``search_entity`` / ``traverse_graph``).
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

from ._io import (
    UTF8_BOM_BYTES,
    atomic_write_bytes,
    detect_newline,
    normalize_newlines,
    split_bom,
)
from .compile_gate import compile_gate
from .editor import (
    _MAX_DIR_DEPTH,
    _MAX_VIEW_LINES,
    _check_structural_safety,
    _format_compile_error,
    _format_numbered_lines,
    _is_python_path,
    _leading_indent,
    _truncate_text,
)

__all__ = [
    "EditUnitOp",
    "VisibleToolResult",
    "execute_edit_unit",
    "execute_read_unit",
]

EditUnitOp = Literal[
    "replace",
    "replace_body",
    "insert_before",
    "insert_after",
    "append_member",
    "remove",
    "add_import",
    "create",
]

_EDIT_CONTEXT_LINES = 4
_MAX_FUZZY_RESULTS = 5
_MAX_OUTLINE_UNITS = 350


@dataclass(frozen=True)
class CodeUnit:
    """Addressable AST/CST program unit within a Python module."""

    qualname: str
    name: str
    kind: Literal["class", "function", "method", "attribute"]
    signature: str
    start_line: int  # 1-based inclusive (includes decorators if any)
    header_line: int  # 1-based line of def/class/assign statement
    end_line: int  # 1-based inclusive
    indent: str
    body_indent: str


@dataclass(frozen=True)
class VisibleToolResult:
    """Structured telemetry & tool output for ``read_unit`` / ``edit_unit``."""

    ok: bool
    tool: Literal["read_unit", "edit_unit"]
    operation: str
    path: str
    output: str
    changed: bool = False
    applied: bool = False
    gate_rejected: bool = False
    structural_rejected: bool = False
    view_summary_used: bool = False
    view_mode: str | None = None  # dir | full | outline | unit | lines
    match_strategy: str | None = None
    selector: str | None = None
    matched_selectors: tuple[str, ...] = ()
    error_kind: str | None = None
    source: str | None = None
    diff: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "tool": self.tool,
            "operation": self.operation,
            "path": self.path,
            "output": self.output,
            "changed": self.changed,
            "applied": self.applied,
            "gate_rejected": self.gate_rejected,
            "structural_rejected": self.structural_rejected,
            "view_summary_used": self.view_summary_used,
            "view_mode": self.view_mode,
            "match_strategy": self.match_strategy,
            "selector": self.selector,
            "matched_selectors": list(self.matched_selectors),
            "error_kind": self.error_kind,
            "diff": self.diff,
        }


def _resolve_repo_path(repo_root: Path, raw_path: str) -> tuple[Path, str]:
    root_real = repo_root.resolve()
    cleaned = raw_path.strip()
    if not cleaned:
        raise ValueError("path must be non-empty")
    cand = Path(cleaned)
    resolved = cand.resolve() if cand.is_absolute() else (root_real / cand).resolve()
    rel = resolved.relative_to(root_real).as_posix()
    return resolved, rel or "."


def _header_line_for_def(lines: list[str], start_line: int, end_line: int) -> int:
    ln = start_line
    while ln <= end_line and ln <= len(lines):
        if lines[ln - 1].lstrip().startswith("@"):
            ln += 1
            continue
        return ln
    return start_line


def _body_indent_for_def(
    lines: list[str], header_line: int, end_line: int, outer_indent: str
) -> str:
    # Advance past multi-line def/class signature to the first indented body line.
    default_indent = f"{outer_indent}    "
    for idx in range(header_line, min(end_line, len(lines))):
        line = lines[idx]
        if not line.strip():
            continue
        ind = _leading_indent(line)
        if len(ind) > len(outer_indent):
            return ind
    return default_indent


def _compact_signature(lines: list[str], header_line: int, end_line: int) -> str:
    parts: list[str] = []
    for idx in range(header_line - 1, min(end_line, len(lines))):
        stripped = lines[idx].strip()
        if not stripped:
            continue
        parts.append(stripped)
        if (
            len(" ".join(parts)) > 110
            or stripped.endswith(":")
            or ":" in stripped
            and idx > header_line - 1
        ):
            break
        if len(parts) >= 4:
            break
    sig = " ".join(parts)
    if len(sig) > 110:
        sig = sig[:107] + "..."
    return sig


class _CodeUnitCollector(cst.CSTVisitor):
    """Extract classes, functions, methods, and module/class-level assignments."""

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(self, lines: list[str]) -> None:
        super().__init__()
        self._lines = lines
        self._scope: list[tuple[str, str]] = []  # (kind: "class"|"fn", name)
        self.units: list[CodeUnit] = []

    def _qual(self, leaf: str) -> str:
        if not self._scope:
            return leaf
        return ".".join([*(n for _, n in self._scope), leaf])

    def _add_unit(
        self,
        *,
        leaf: str,
        kind: Literal["class", "function", "method", "attribute"],
        node: cst.CSTNode,
        is_def: bool,
    ) -> None:
        pos = self.get_metadata(PositionProvider, node, None)
        if pos is None:
            return
        start_line = pos.start.line
        if isinstance(node, (cst.FunctionDef, cst.ClassDef)) and node.decorators:
            dec_pos = self.get_metadata(PositionProvider, node.decorators[0], None)
            if dec_pos is not None:
                start_line = min(start_line, dec_pos.start.line)
        end_line = pos.end.line
        outer_indent = (
            _leading_indent(self._lines[start_line - 1]) if start_line <= len(self._lines) else ""
        )
        header_line = (
            _header_line_for_def(self._lines, start_line, end_line) if is_def else start_line
        )
        body_indent = (
            _body_indent_for_def(self._lines, header_line, end_line, outer_indent)
            if is_def
            else outer_indent
        )
        sig = _compact_signature(self._lines, header_line, end_line)
        self.units.append(
            CodeUnit(
                qualname=self._qual(leaf),
                name=leaf,
                kind=kind,
                signature=sig,
                start_line=start_line,
                header_line=header_line,
                end_line=end_line,
                indent=outer_indent,
                body_indent=body_indent,
            )
        )

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        name = node.name.value
        self._add_unit(leaf=name, kind="class", node=node, is_def=True)
        self._scope.append(("class", name))

    def leave_ClassDef(self, original_node: cst.ClassDef) -> None:
        self._scope.pop()

    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        name = node.name.value
        in_class = bool(self._scope and self._scope[-1][0] == "class")
        kind: Literal["function", "method"] = "method" if in_class else "function"
        self._add_unit(leaf=name, kind=kind, node=node, is_def=True)
        self._scope.append(("fn", name))

    def leave_FunctionDef(self, original_node: cst.FunctionDef) -> None:
        self._scope.pop()

    def visit_SimpleStatementLine(self, node: cst.SimpleStatementLine) -> None:
        # Expose top-level and direct class-level variable assignments as addressable units
        # so module constants, mappings, __all__, or class attributes can be read/edited cleanly.
        if self._scope and self._scope[-1][0] != "class":
            return
        if len(node.body) != 1:
            return
        stmt = node.body[0]
        leaf: str | None = None
        if isinstance(stmt, cst.AnnAssign) and isinstance(stmt.target, cst.Name):
            leaf = stmt.target.value
        elif isinstance(stmt, cst.Assign) and len(stmt.targets) == 1:
            target = stmt.targets[0].target
            if isinstance(target, cst.Name):
                leaf = target.value
        if leaf:
            self._add_unit(leaf=leaf, kind="attribute", node=node, is_def=False)


def _extract_code_units(body: str) -> list[CodeUnit]:
    """Parse Python module text with LibCST and return ordered AST ``CodeUnit`` entries."""
    wrapper = MetadataWrapper(cst.parse_module(body), unsafe_skip_copy=True)
    collector = _CodeUnitCollector(body.splitlines())
    wrapper.visit(collector)
    return collector.units


def _normalize_selector(raw: str) -> str:
    cleaned = raw.strip().replace("::", ".")
    if cleaned.endswith("()"):
        cleaned = cleaned[:-2].strip()
    return cleaned.lstrip(".")


def _is_subsequence(needle: str, haystack: str) -> bool:
    it = iter(haystack)
    return all(ch in it for ch in needle)


def _acronym(ident: str) -> str:
    parts = [p for p in ident.replace(".", "_").split("_") if p]
    return "".join(p[0].lower() for p in parts)


def _match_units(units: Sequence[CodeUnit], raw_selector: str) -> tuple[list[CodeUnit], str]:
    """Match a selector against ``units`` using CodeStruct deterministic priority rules."""
    sel = _normalize_selector(raw_selector)
    if not sel:
        return [], "empty"

    # 1. Exact qualified match
    exact_q = [u for u in units if u.qualname == sel]
    if exact_q:
        return exact_q, "exact_qualified"

    # 2. Exact leaf name or dotted suffix match
    exact_leaf = [u for u in units if u.name == sel or u.qualname.endswith(f".{sel}")]
    if exact_leaf:
        return exact_leaf, "exact_name"

    # 3. Case-insensitive exact qualified / leaf match
    sel_lo = sel.lower()
    ci_exact = [
        u
        for u in units
        if u.qualname.lower() == sel_lo
        or u.name.lower() == sel_lo
        or u.qualname.lower().endswith(f".{sel_lo}")
    ]
    if ci_exact:
        return ci_exact, "case_insensitive"

    # 4. Deterministic fuzzy matching: acronym (e.g. guf -> get_user_file), substring, subsequence
    scored: list[tuple[int, int, CodeUnit]] = []
    sel_compact = sel_lo.replace("_", "").replace(".", "")
    for idx, u in enumerate(units):
        q_lo = u.qualname.lower()
        n_lo = u.name.lower()
        acro_n = _acronym(u.name)
        acro_q = _acronym(u.qualname)
        if sel_lo == acro_n or sel_lo == acro_q:
            scored.append((0, idx, u))
        elif n_lo.startswith(sel_lo) or q_lo.endswith(f".{sel_lo}"):
            scored.append((1, idx, u))
        elif sel_lo in n_lo or sel_lo in q_lo:
            scored.append((2, idx, u))
        elif len(sel_compact) >= 3 and _is_subsequence(sel_compact, n_lo.replace("_", "")):
            scored.append((3, idx, u))
    if not scored:
        return [], "none"
    best_tier = min(s[0] for s in scored)
    winners = [u for tier, _idx, u in scored if tier == best_tier]
    return winners, "fuzzy"


def _build_outline_output(rel_path: str, body: str, units: Sequence[CodeUnit]) -> str:
    lines = body.splitlines()
    total = len(lines)
    out: list[str] = [
        f"Contents of {rel_path} (structural outline of {total} lines; "
        f"use read_unit(path, selector=...) or line_range=[start, end]):"
    ]
    def_lines = {u.start_line for u in units}
    entries: list[tuple[int, str]] = []
    for i, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if i not in def_lines and (stripped.startswith("import ") or stripped.startswith("from ")):
            entries.append((i, f"{i:6d}\t{line}"))
    for u in units[:_MAX_OUTLINE_UNITS]:
        entries.append(
            (
                u.start_line,
                f"{u.start_line:6d}\t[{u.qualname} | {u.kind} | "
                f"lines {u.start_line}-{u.end_line}] {u.signature}",
            )
        )
    entries.sort(key=lambda item: item[0])
    out.extend(text for _ln, text in entries)
    if len(units) > _MAX_OUTLINE_UNITS:
        omitted = len(units) - _MAX_OUTLINE_UNITS
        out.append(f"... [{omitted} more units omitted; pass selector or line_range]")
    return _truncate_text("\n".join(out))


def execute_read_unit(
    root: Path,
    path: str,
    *,
    selector: str | None = None,
    line_range: Sequence[int] | None = None,
) -> VisibleToolResult:
    """Execute ``read_unit`` per CodeStruct Algorithm 1."""
    try:
        resolved, rel_path = _resolve_repo_path(root, path)
    except ValueError as exc:
        return VisibleToolResult(
            ok=False,
            tool="read_unit",
            operation="read",
            path=path,
            output=f"error: {exc}",
            error_kind="invalid_path",
        )

    if not resolved.exists():
        return VisibleToolResult(
            ok=False,
            tool="read_unit",
            operation="read",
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
                entries.append(prefix)
            if depth < _MAX_DIR_DEPTH:
                for fname in sorted(filenames):
                    if not fname.startswith("."):
                        entries.append(f"{prefix}{fname}")
        listing = "\n".join(entries) if entries else "(empty directory)"
        return VisibleToolResult(
            ok=True,
            tool="read_unit",
            operation="read",
            path=rel_path,
            view_mode="dir",
            output=_truncate_text(f"Directory listing for {rel_path} (up to 2 levels):\n{listing}"),
        )

    try:
        raw = resolved.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return VisibleToolResult(
            ok=False,
            tool="read_unit",
            operation="read",
            path=rel_path,
            output=f"error: failed to read {rel_path}: {exc}",
            error_kind="io_error",
        )

    _, body = split_bom(raw)
    lines = body.splitlines()
    total = len(lines)
    if total == 0:
        return VisibleToolResult(
            ok=True,
            tool="read_unit",
            operation="read",
            path=rel_path,
            view_mode="full",
            output=f"File {rel_path} is empty (0 lines).",
        )

    is_py = _is_python_path(rel_path)

    if line_range is not None:
        if len(line_range) != 2:
            return VisibleToolResult(
                ok=False,
                tool="read_unit",
                operation="read",
                path=rel_path,
                output="error: line_range must be a 2-element [start_line, end_line] list",
                error_kind="invalid_args",
            )
        start_line, end_line = int(line_range[0]), int(line_range[1])
        if end_line == -1:
            end_line = total
        if start_line < 1 or start_line > total or end_line < start_line:
            return VisibleToolResult(
                ok=False,
                tool="read_unit",
                operation="read",
                path=rel_path,
                output=(
                    f"error: invalid line_range [{start_line}, {end_line}] "
                    f"for {rel_path} ({total} lines)"
                ),
                error_kind="invalid_args",
            )
        end_line = min(end_line, total)
        sliced = lines[start_line - 1 : end_line]
        truncated = len(sliced) > _MAX_VIEW_LINES
        if truncated:
            sliced = sliced[:_MAX_VIEW_LINES]
        end_shown = start_line + len(sliced) - 1
        header = f"Contents of {rel_path} (lines {start_line}-{end_shown} of {total}):"
        rendered = f"{header}\n{_format_numbered_lines(sliced, start_line)}"
        if truncated:
            rendered += (
                "\n... [truncated; narrow line_range or pass selector to read remaining lines]"
            )
        return VisibleToolResult(
            ok=True,
            tool="read_unit",
            operation="read",
            path=rel_path,
            view_mode="lines",
            output=_truncate_text(rendered),
        )

    if selector and selector.strip():
        if not is_py:
            return VisibleToolResult(
                ok=False,
                tool="read_unit",
                operation="read",
                path=rel_path,
                selector=selector,
                output=(
                    f"error: selector is only supported on Python files ({rel_path}); "
                    "omit selector or pass line_range"
                ),
                error_kind="invalid_args",
            )
        if _normalize_selector(selector) in ("__imports__", "__module_header__"):
            imp_lines = [
                f"{i:6d}\t{ln}"
                for i, ln in enumerate(lines, start=1)
                if ln.lstrip().startswith(("import ", "from "))
            ]
            rendered = (
                f"Imports in {rel_path}:\n" + "\n".join(imp_lines)
                if imp_lines
                else f"No top-level import lines in {rel_path}."
            )
            return VisibleToolResult(
                ok=True,
                tool="read_unit",
                operation="read",
                path=rel_path,
                view_mode="unit",
                selector=selector,
                match_strategy="imports",
                output=_truncate_text(rendered),
            )
        try:
            units = _extract_code_units(body)
        except (cst.ParserSyntaxError, RecursionError) as exc:
            return VisibleToolResult(
                ok=False,
                tool="read_unit",
                operation="read",
                path=rel_path,
                selector=selector,
                output=f"error: could not parse {rel_path} into AST: {exc}; use line_range instead",
                error_kind="parse_error",
            )

        matches, strategy = _match_units(units, selector)
        if not matches:
            sample = ", ".join(u.qualname for u in units[:25])
            return VisibleToolResult(
                ok=False,
                tool="read_unit",
                operation="read",
                path=rel_path,
                selector=selector,
                match_strategy="none",
                error_kind="selector_not_found",
                output=(
                    f"error: selector {selector!r} matched 0 AST units in {rel_path}.\n"
                    f"Available selectors (first {min(25, len(units))} of {len(units)}): {sample}"
                ),
            )

        shown = matches[:_MAX_FUZZY_RESULTS]
        blocks: list[str] = []
        for u in shown:
            unit_lines = lines[u.start_line - 1 : u.end_line]
            if len(unit_lines) > _MAX_VIEW_LINES:
                head = _format_numbered_lines(unit_lines[:150], u.start_line)
                children = [
                    c
                    for c in units
                    if c.qualname.startswith(f"{u.qualname}.")
                    and c.start_line > u.start_line
                    and c.end_line <= u.end_line
                ]
                child_note = (
                    "\nMembers in this unit (pass qualified selector to read individually):\n"
                    + "\n".join(
                        f"  - {c.qualname} (lines {c.start_line}-{c.end_line}): {c.signature}"
                        for c in children[:80]
                    )
                    if children
                    else ""
                )
                blocks.append(
                    f"Unit {u.qualname} ({u.kind}, lines {u.start_line}-{u.end_line} of {total}, "
                    f"showing first 150 lines):\n{head}{child_note}"
                )
            else:
                blocks.append(
                    f"Unit {u.qualname} ({u.kind}, lines {u.start_line}-{u.end_line} of {total}):\n"
                    f"{_format_numbered_lines(unit_lines, u.start_line)}"
                )
        if len(matches) > _MAX_FUZZY_RESULTS:
            extra = ", ".join(u.qualname for u in matches[_MAX_FUZZY_RESULTS:15])
            blocks.append(
                f"... [{len(matches) - _MAX_FUZZY_RESULTS} additional matches omitted: {extra}]"
            )
        return VisibleToolResult(
            ok=True,
            tool="read_unit",
            operation="read",
            path=rel_path,
            view_mode="unit",
            selector=selector,
            match_strategy=strategy,
            matched_selectors=tuple(u.qualname for u in shown),
            output=_truncate_text("\n\n".join(blocks)),
        )

    # Whole file without selector/line_range: full text if <= threshold, else structural outline
    if is_py and total > _MAX_VIEW_LINES:
        try:
            units = _extract_code_units(body)
        except (cst.ParserSyntaxError, RecursionError):
            units = []
        if units:
            return VisibleToolResult(
                ok=True,
                tool="read_unit",
                operation="read",
                path=rel_path,
                view_mode="outline",
                view_summary_used=True,
                output=_build_outline_output(rel_path, body, units),
            )

    sliced = lines[:_MAX_VIEW_LINES]
    truncated = total > _MAX_VIEW_LINES
    end_shown = len(sliced)
    header = f"Contents of {rel_path} (lines 1-{end_shown} of {total}):"
    rendered = f"{header}\n{_format_numbered_lines(sliced, 1)}"
    if truncated:
        rendered += "\n... [truncated; pass line_range=[start, end] to read remaining lines]"
    return VisibleToolResult(
        ok=True,
        tool="read_unit",
        operation="read",
        path=rel_path,
        view_mode="full",
        output=_truncate_text(rendered),
    )


def _indent_snippet(source: str, indent: str) -> list[str]:
    clean = source.replace("\r\n", "\n").replace("\r", "\n")
    dedented = textwrap.dedent(clean)
    raw_lines = dedented.splitlines()
    # Trim leading/trailing pure-blank lines produced by triple-quoted strings
    while raw_lines and not raw_lines[0].strip():
        raw_lines.pop(0)
    while raw_lines and not raw_lines[-1].strip():
        raw_lines.pop()
    return [f"{indent}{ln}" if ln.strip() else "" for ln in raw_lines]


def _render_diff(orig_body: str, cand_body: str, rel_path: str) -> str:
    orig_lines = orig_body.splitlines(keepends=True)
    cand_lines = cand_body.splitlines(keepends=True)
    return "".join(
        difflib.unified_diff(
            orig_lines,
            cand_lines,
            fromfile=f"a/{rel_path}",
            tofile=f"b/{rel_path}",
            n=_EDIT_CONTEXT_LINES,
        )
    )


def _run_add_import(
    lines: list[str], body: str, new_source: str, rel_path: str
) -> tuple[list[str], int]:
    """Insert import statement(s) after module docstring / existing imports."""
    snippet_lines = _indent_snippet(new_source, "")
    if not snippet_lines:
        return list(lines), 1
    try:
        mod = cst.parse_module(body)
        wrapper = MetadataWrapper(mod, unsafe_skip_copy=True)
        # Use PositionProvider to find last top-level import or leading docstring
        positions = wrapper.resolve(PositionProvider)
        insert_after_line = 0
        for idx, stmt in enumerate(mod.body):
            pos = positions[stmt]
            if idx == 0 and isinstance(stmt, cst.SimpleStatementLine) and len(stmt.body) == 1:
                if isinstance(stmt.body[0], cst.Expr) and isinstance(
                    stmt.body[0].value, cst.SimpleString
                ):
                    insert_after_line = pos.end.line
                    continue
            if isinstance(stmt, cst.SimpleStatementLine) and all(
                isinstance(s, (cst.Import, cst.ImportFrom)) for s in stmt.body
            ):
                insert_after_line = pos.end.line
                continue
            # Also skip `from __future__` etc. handled above; stop at first non-import stmt
            if insert_after_line > 0:
                break
            # Put before first non-import statement
            insert_after_line = pos.start.line - 1
            break
    except (cst.ParserSyntaxError, RecursionError):
        insert_after_line = 0

    existing_stripped = {ln.strip() for ln in lines[: max(insert_after_line + 5, 40)]}
    to_insert = [ln for ln in snippet_lines if ln.strip() and ln.strip() not in existing_stripped]
    if not to_insert:
        return list(lines), max(1, insert_after_line)
    idx = max(0, min(len(lines), insert_after_line))
    new_lines = list(lines[:idx]) + to_insert + list(lines[idx:])
    return new_lines, idx + 1


def _find_header_end(lines: list[str], target: CodeUnit) -> tuple[int, str | None]:
    """Return ``(colon_line_idx_0based, clean_header_line_if_inline_suite)``."""
    s0 = target.header_line - 1
    e0 = target.end_line
    idx = s0
    while idx < e0 - 1:
        code_part = lines[idx].split("#", 1)[0].rstrip()
        if code_part.endswith(":"):
            return idx, None
        idx += 1
    line = lines[s0]
    code_only = line.split("#", 1)[0].rstrip()
    if code_only.endswith(":"):
        return s0, None
    depth = 0
    in_str: str | None = None
    escaped = False
    for pos, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if in_str:
            if ch == "\\":
                escaped = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ("'", '"'):
            in_str = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif ch == ":" and depth == 0:
            return s0, line[: pos + 1]
    return idx, None


def execute_edit_unit(
    root: Path,
    path: str,
    *,
    operation: str,
    selector: str | None = None,
    new_source: str | None = None,
    file_text: str | None = None,
    write: bool = True,
) -> VisibleToolResult:
    """Execute ``edit_unit`` per CodeStruct Algorithm 2 + M3 safety gates."""
    valid_ops = {
        "replace",
        "replace_body",
        "insert_before",
        "insert_after",
        "append_member",
        "remove",
        "add_import",
        "create",
    }
    if operation not in valid_ops:
        return VisibleToolResult(
            ok=False,
            tool="edit_unit",
            operation=operation,
            path=path,
            output=(
                f"error: unsupported operation {operation!r}; expected one of {sorted(valid_ops)}"
            ),
            error_kind="invalid_args",
        )

    try:
        resolved, rel_path = _resolve_repo_path(root, path)
    except ValueError as exc:
        return VisibleToolResult(
            ok=False,
            tool="edit_unit",
            operation=operation,
            path=path,
            output=f"error: {exc}",
            error_kind="invalid_path",
        )

    if operation == "create":
        if resolved.exists():
            return VisibleToolResult(
                ok=False,
                tool="edit_unit",
                operation="create",
                path=rel_path,
                output=f"error: cannot create {rel_path}: file already exists",
                error_kind="already_exists",
            )
        text_to_write = file_text if file_text is not None else new_source
        if text_to_write is None:
            return VisibleToolResult(
                ok=False,
                tool="edit_unit",
                operation="create",
                path=rel_path,
                output="error: create requires 'file_text'",
                error_kind="invalid_args",
            )
        if _is_python_path(rel_path):
            verdict = compile_gate(normalize_newlines(text_to_write, "\n"), rel_path)
            if verdict.rejected:
                return VisibleToolResult(
                    ok=False,
                    tool="edit_unit",
                    operation="create",
                    path=rel_path,
                    gate_rejected=True,
                    error_kind="syntax_error",
                    output=_format_compile_error(verdict, text_to_write, rel_path),
                )
        raw_bytes = text_to_write.encode("utf-8")
        if write:
            atomic_write_bytes(resolved, raw_bytes)
        n_lines = len(text_to_write.splitlines())
        return VisibleToolResult(
            ok=True,
            tool="edit_unit",
            operation="create",
            path=rel_path,
            changed=True,
            applied=write,
            source=text_to_write,
            output=f"Created {rel_path} ({n_lines} lines).",
        )

    if not resolved.exists():
        return VisibleToolResult(
            ok=False,
            tool="edit_unit",
            operation=operation,
            path=rel_path,
            output=f"error: file does not exist: {rel_path}",
            error_kind="not_found",
        )
    if resolved.is_dir():
        return VisibleToolResult(
            ok=False,
            tool="edit_unit",
            operation=operation,
            path=rel_path,
            output=f"error: {rel_path} is a directory; edit_unit requires a file",
            error_kind="is_directory",
        )
    if not _is_python_path(rel_path):
        return VisibleToolResult(
            ok=False,
            tool="edit_unit",
            operation=operation,
            path=rel_path,
            output=f"error: edit_unit AST operations target Python files; got {rel_path}",
            error_kind="invalid_args",
        )

    try:
        raw = resolved.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return VisibleToolResult(
            ok=False,
            tool="edit_unit",
            operation=operation,
            path=rel_path,
            output=f"error: failed to read {rel_path}: {exc}",
            error_kind="io_error",
        )

    has_bom, body_raw = split_bom(raw)
    newline = detect_newline(body_raw)
    orig_body = normalize_newlines(body_raw, "\n")
    had_trailing_nl = orig_body.endswith("\n")
    lines = orig_body.splitlines()

    edit_start_line = 1
    old_line_count = 0
    new_line_count = 0
    matched_sel: tuple[str, ...] = ()
    strategy: str | None = None

    if operation == "add_import":
        if new_source is None or not new_source.strip():
            return VisibleToolResult(
                ok=False,
                tool="edit_unit",
                operation="add_import",
                path=rel_path,
                output="error: add_import requires non-empty 'new_source'",
                error_kind="invalid_args",
            )
        cand_lines, edit_start_line = _run_add_import(lines, orig_body, new_source, rel_path)
        new_line_count = max(0, len(cand_lines) - len(lines))
        strategy = "add_import"
    else:
        if not selector or not selector.strip():
            return VisibleToolResult(
                ok=False,
                tool="edit_unit",
                operation=operation,
                path=rel_path,
                output=f"error: operation={operation!r} requires a non-empty 'selector'",
                error_kind="invalid_args",
            )
        if operation != "remove" and new_source is None:
            return VisibleToolResult(
                ok=False,
                tool="edit_unit",
                operation=operation,
                path=rel_path,
                selector=selector,
                output=f"error: operation={operation!r} requires 'new_source'",
                error_kind="invalid_args",
            )
        try:
            units = _extract_code_units(orig_body)
        except (cst.ParserSyntaxError, RecursionError) as exc:
            return VisibleToolResult(
                ok=False,
                tool="edit_unit",
                operation=operation,
                path=rel_path,
                selector=selector,
                output=f"error: {rel_path} failed to parse cleanly ({exc}); fix syntax first",
                error_kind="parse_error",
            )

        matches, strategy = _match_units(units, selector)
        if not matches:
            sample = ", ".join(u.qualname for u in units[:25])
            return VisibleToolResult(
                ok=False,
                tool="edit_unit",
                operation=operation,
                path=rel_path,
                selector=selector,
                match_strategy="none",
                error_kind="selector_not_found",
                output=(
                    f"error: selector {selector!r} matched 0 AST units in {rel_path}.\n"
                    f"Available selectors (first {min(25, len(units))} of {len(units)}): {sample}"
                ),
            )
        if len(matches) > 1:
            candidates = ", ".join(
                f"{u.qualname} (lines {u.start_line}-{u.end_line})" for u in matches[:10]
            )
            return VisibleToolResult(
                ok=False,
                tool="edit_unit",
                operation=operation,
                path=rel_path,
                selector=selector,
                match_strategy=strategy,
                error_kind="ambiguous_selector",
                output=(
                    f"error: selector {selector!r} is ambiguous ({len(matches)} matches): "
                    f"{candidates}. Specify the qualified selector."
                ),
            )

        target = matches[0]
        matched_sel = (target.qualname,)
        s0 = target.start_line - 1
        e0 = target.end_line  # slice exclusive

        if operation == "replace":
            rep = _indent_snippet(new_source or "", target.indent)
            cand_lines = lines[:s0] + rep + lines[e0:]
            edit_start_line = target.start_line
            old_line_count = e0 - s0
            new_line_count = len(rep)
        elif operation == "replace_body":
            if target.kind == "attribute":
                return VisibleToolResult(
                    ok=False,
                    tool="edit_unit",
                    operation=operation,
                    path=rel_path,
                    selector=selector,
                    error_kind="invalid_args",
                    output=(
                        f"error: replace_body is not supported on attribute "
                        f"{target.qualname}; use replace"
                    ),
                )
            colon_idx, inline_hdr = _find_header_end(lines, target)
            header_slice = list(lines[s0 : colon_idx + 1])
            if inline_hdr is not None:
                header_slice[-1] = inline_hdr
            rep = _indent_snippet(new_source or "", target.body_indent)
            cand_lines = lines[:s0] + header_slice + rep + lines[e0:]
            edit_start_line = colon_idx + 2
            old_line_count = max(0, e0 - (colon_idx + 1))
            new_line_count = len(rep)
        elif operation == "insert_before":
            ins = _indent_snippet(new_source or "", target.indent)
            cand_lines = lines[:s0] + ins + lines[s0:]
            edit_start_line = target.start_line
            old_line_count = 0
            new_line_count = len(ins)
        elif operation == "insert_after":
            ins = _indent_snippet(new_source or "", target.indent)
            cand_lines = lines[:e0] + ins + lines[e0:]
            edit_start_line = target.end_line + 1
            old_line_count = 0
            new_line_count = len(ins)
        elif operation == "append_member":
            if target.kind not in ("class", "function", "method"):
                return VisibleToolResult(
                    ok=False,
                    tool="edit_unit",
                    operation=operation,
                    path=rel_path,
                    selector=selector,
                    error_kind="invalid_args",
                    output=(
                        f"error: append_member requires a class or function target, "
                        f"got {target.kind}"
                    ),
                )
            colon_idx, inline_hdr = _find_header_end(lines, target)
            ins = _indent_snippet(new_source or "", target.body_indent)
            if inline_hdr is not None and colon_idx == e0 - 1:
                body_tail = lines[colon_idx][len(inline_hdr) :].strip()
                prior_stmt = (
                    [f"{target.body_indent}{body_tail}"]
                    if body_tail and body_tail != "pass"
                    else []
                )
                cand_lines = lines[:colon_idx] + [inline_hdr] + prior_stmt + ins + lines[e0:]
                new_line_count = len(prior_stmt) + len(ins)
            else:
                cand_lines = lines[:e0] + ins + lines[e0:]
                new_line_count = len(ins)
            edit_start_line = target.end_line + 1
            old_line_count = 0
        else:  # remove
            cand_lines = lines[:s0] + lines[e0:]
            edit_start_line = target.start_line
            old_line_count = e0 - s0
            new_line_count = 0

    cand_body = "\n".join(cand_lines) + ("\n" if had_trailing_nl and cand_lines else "")

    verdict = compile_gate(cand_body, rel_path)
    if verdict.rejected:
        return VisibleToolResult(
            ok=False,
            tool="edit_unit",
            operation=operation,
            path=rel_path,
            selector=selector,
            match_strategy=strategy,
            matched_selectors=matched_sel,
            gate_rejected=True,
            error_kind="syntax_error",
            output=_format_compile_error(verdict, cand_body, rel_path),
        )

    struct_err, post_nodes = _check_structural_safety(
        orig_body, cand_body, rel_path, edit_start_line, old_line_count, new_line_count
    )
    if struct_err is not None:
        return VisibleToolResult(
            ok=False,
            tool="edit_unit",
            operation=operation,
            path=rel_path,
            selector=selector,
            match_strategy=strategy,
            matched_selectors=matched_sel,
            structural_rejected=True,
            error_kind="structural_error",
            output=struct_err,
        )

    changed = cand_body != orig_body
    diff_text = _render_diff(orig_body, cand_body, rel_path) if changed else ""
    final_body = normalize_newlines(cand_body, newline)
    final_bytes = (UTF8_BOM_BYTES if has_bom else b"") + final_body.encode("utf-8")

    if write and changed:
        atomic_write_bytes(resolved, final_bytes)

    target_desc = matched_sel[0] if matched_sel else rel_path
    msg = (
        f"Applied {operation} on {target_desc} in {rel_path}.\n{diff_text}"
        if changed
        else f"No changes needed in {rel_path} for {operation}."
    )
    if post_nodes:
        msg = f"{msg.rstrip()}\nActive definitions in file: {len(post_nodes)}."
    return VisibleToolResult(
        ok=True,
        tool="edit_unit",
        operation=operation,
        path=rel_path,
        changed=changed,
        applied=write and changed,
        selector=selector,
        match_strategy=strategy,
        matched_selectors=matched_sel,
        source=final_body,
        diff=diff_text,
        output=_truncate_text(msg),
    )
