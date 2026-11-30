"""Faithful CodeStruct (Kim et al., ACL 2026; arXiv:2604.05407v3) Algorithms 1 & 2.

Two standalone tools over a repository root:

* ``read_code`` (tool name ``readCode``, Algorithm 1): path-containment guard,
  1-based numbered lines (full file below the 10,000-char threshold of
  §3.2, or the ``start_line``/``end_line`` escape hatch), sorted directory
  listings, a compact structural summary of top-level & class-scoped
  signatures with scoped names and line ranges for larger Python files, and
  deterministic name-based selector ``σ`` matching (exact qualified →
  exact leaf → case-insensitive → acronym/prefix/substring) returning the
  complete source of the matched AST subtree(s), decorators included.

* ``edit_code`` (tool name ``editCode``, Algorithm 2): exactly the three
  operations ``insert`` / ``replace`` / ``removal``. ``GetOrParseAST`` →
  ``FindNode`` requires an unambiguous single match; ``GetIndentation`` /
  ``ApplyIndentation`` normalize incoming code to the target node's base
  indentation; the candidate is gated by ``compile_gate``
  (``HasSyntaxError``) before any disk write, and only a valid candidate is
  written atomically via ``atomic_write_bytes`` with a compact unified diff.

No learned components and no invented heuristics beyond the deterministic
priority ladder the paper specifies.
"""

from __future__ import annotations

import ast
import difflib
import os
import re
import textwrap
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ._io import (
    UTF8_BOM_BYTES,
    atomic_write_bytes,
    detect_newline,
    normalize_newlines,
    split_bom,
)
from .compile_gate import compile_gate

__all__ = [
    "CODESTRUCT_THRESHOLD_CHARS",
    "CodeStructResult",
    "edit_code",
    "read_code",
]

#: CodeStruct §3.2: files below this many characters are returned in full.
CODESTRUCT_THRESHOLD_CHARS = 10_000

_EDIT_CONTEXT_LINES = 3


@dataclass(frozen=True)
class CodeStructResult:
    """Tool output for ``readCode`` / ``editCode`` (structured telemetry)."""

    ok: bool
    tool: str  # "readCode" | "editCode"
    operation: str
    path: str
    output: str
    changed: bool = False
    applied: bool = False
    gate_rejected: bool = False
    error_kind: str | None = None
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
            "error_kind": self.error_kind,
            "diff": self.diff,
        }


# ---------------------------------------------------------------------------
# Path containment guard (shared by both tools)
# ---------------------------------------------------------------------------


def _resolve_repo_path(root: Path, raw_path: str) -> tuple[Path, str] | None:
    """Resolve ``raw_path`` inside ``root``; ``None`` for escapes/invalid input."""
    root_real = root.resolve()
    cleaned = raw_path.strip()
    if not cleaned:
        return None
    candidate = Path(cleaned)
    resolved = candidate.resolve() if candidate.is_absolute() else (root_real / candidate).resolve()
    try:
        rel = resolved.relative_to(root_real).as_posix()
    except ValueError:
        return None
    return resolved, rel or "."


def _read_file_body(resolved: Path) -> tuple[bool, str, str] | None:
    """Return ``(has_bom, body, newline)`` for ``resolved`` or ``None`` on I/O failure."""
    try:
        raw = resolved.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    has_bom, body = split_bom(raw)
    return has_bom, body, detect_newline(body)


def _format_numbered_lines(lines: Sequence[str], start_line: int) -> str:
    return "\n".join(f"{start_line + idx:6d}\t{line}" for idx, line in enumerate(lines))


# ---------------------------------------------------------------------------
# Algorithm 1 helpers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _StructUnit:
    """A top-level or class-scoped definition/attribute with its line span."""

    qualname: str
    name: str
    kind: str  # "class" | "function" | "method" | "attribute"
    start_line: int  # 1-based inclusive; first decorator line for defs
    end_line: int  # 1-based inclusive
    base_indent: str


def _is_python_path(rel_path: str) -> bool:
    return Path(rel_path).suffix.lower() in {".py", ".pyi"}


def _leading_indent(line: str) -> str:
    return line[: len(line) - len(line.lstrip(" \t"))]


def _decorated_start(node: ast.stmt) -> int:
    start = node.lineno
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        for dec in node.decorator_list:
            start = min(start, dec.lineno)
    return start


def _end_lineof(node: ast.stmt) -> int:
    """Last source line of ``node`` (``end_lineno`` is ``int | None`` in the
    3.12 stubs but always populated for the definition/statement nodes we use)."""
    end = node.end_lineno
    return end if end is not None else node.lineno


def _name_targets(stmt: ast.stmt) -> list[str]:
    """Simple ``Name`` targets of a single-target assignment/annotation."""
    if (
        isinstance(stmt, ast.Assign)
        and len(stmt.targets) == 1
        and isinstance(stmt.targets[0], ast.Name)
    ):
        return [stmt.targets[0].id]
    if isinstance(stmt, ast.AnnAssign) and stmt.simple and isinstance(stmt.target, ast.Name):
        return [stmt.target.id]
    return []


def _struct_units(body: str) -> list[_StructUnit]:
    """Top-level & class-scoped classes, functions, methods, and assignments."""
    tree = ast.parse(body)
    lines = body.splitlines()

    def indent_at(lineno: int) -> str:
        return _leading_indent(lines[lineno - 1]) if 0 < lineno <= len(lines) else ""

    units: list[_StructUnit] = []

    def add(name: str, kind: str, qualname: str, start: int, end: int) -> None:
        units.append(
            _StructUnit(
                qualname=qualname,
                name=name,
                kind=kind,
                start_line=start,
                end_line=end,
                base_indent=indent_at(start),
            )
        )

    def walk(stmts: list[ast.stmt], scope: list[str]) -> None:
        for node in stmts:
            if isinstance(node, ast.ClassDef):
                qual = ".".join([*scope, node.name])
                add(node.name, "class", qual, _decorated_start(node), _end_lineof(node))
                walk(node.body, [*scope, node.name])
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qual = ".".join([*scope, node.name])
                kind = "method" if scope else "function"
                add(node.name, kind, qual, _decorated_start(node), _end_lineof(node))
            else:
                for name in _name_targets(node):
                    add(name, "attribute", ".".join([*scope, name]), node.lineno, _end_lineof(node))

    walk(tree.body, [])
    return units


def _acronym(ident: str) -> str:
    parts = [p for p in ident.replace(".", "_").split("_") if p]
    return "".join(p[0].lower() for p in parts)


def _normalize_selector(raw: str) -> str:
    cleaned = raw.strip().replace("::", ".")
    if cleaned.endswith("()"):
        cleaned = cleaned[:-2].strip()
    return cleaned.lstrip(".")


def _match_units(units: Sequence[_StructUnit], raw_selector: str) -> tuple[list[_StructUnit], str]:
    """CodeStruct deterministic priority ladder (no learned components)."""
    sel = _normalize_selector(raw_selector)
    if not sel:
        return [], "empty"
    sel_lo = sel.lower()
    sel_compact = sel_lo.replace("_", "").replace(".", "")

    tiers: list[tuple[int, _StructUnit]] = []
    for u in units:
        q_lo = u.qualname.lower()
        n_lo = u.name.lower()
        if u.qualname == sel:
            tiers.append((0, u))  # exact qualified (Class.method)
        elif u.name == sel:
            tiers.append((1, u))  # exact leaf
        elif u.qualname.lower() == sel_lo:
            tiers.append((2, u))  # case-insensitive qualified
        elif u.name.lower() == sel_lo:
            tiers.append((3, u))  # case-insensitive leaf
        elif sel_lo == _acronym(u.name) or sel_lo == _acronym(u.qualname):
            tiers.append((4, u))  # deterministic acronym (guf -> get_user_file)
        elif n_lo.startswith(sel_lo) or q_lo.endswith(f".{sel_lo}"):
            tiers.append((5, u))  # prefix
        elif sel_compact and (sel_compact in n_lo or sel_compact in q_lo):
            tiers.append((6, u))  # substring
    if not tiers:
        return [], "none"
    best = min(t for t, _ in tiers)
    winners = [u for t, u in tiers if t == best]
    return winners, f"tier_{best}"


def _structural_summary(rel_path: str, body: str, units: Sequence[_StructUnit]) -> str:
    header = f"Contents of {rel_path} ({len(body.splitlines())} lines, structural summary):"
    out = [header]
    for u in units:
        out.append(f"{u.qualname:32s}({u.kind:8s}) L{u.start_line}-L{u.end_line}")
    return "\n".join(out)


def _selector_output(rel_path: str, body: str, unit: _StructUnit) -> str:
    lines = body.splitlines()
    segment = lines[unit.start_line - 1 : unit.end_line]
    return (
        f"Found {unit.qualname} in {rel_path} (lines {unit.start_line}-{unit.end_line}):\n"
        + _format_numbered_lines(segment, unit.start_line)
    )


# ---------------------------------------------------------------------------
# Algorithm 1: readCode
# ---------------------------------------------------------------------------


def read_code(
    repo_root: Path,
    path: str,
    selector: str | None = None,
    start_line: int | None = None,
    end_line: int | None = None,
    threshold_chars: int = CODESTRUCT_THRESHOLD_CHARS,
) -> CodeStructResult:
    """CodeStruct Algorithm 1 (``readCode``). See module docstring for the contract."""

    def fail(message: str, kind: str) -> CodeStructResult:
        return CodeStructResult(
            ok=False, tool="readCode", operation="read", path=path, output=message, error_kind=kind
        )

    resolved_pair = _resolve_repo_path(repo_root, path)
    if resolved_pair is None:
        return fail(
            f"error: path {path!r} is empty, absolute, or escapes the repo root", "invalid_path"
        )
    resolved, rel_path = resolved_pair

    if not resolved.exists():
        return fail(f"error: path does not exist: {rel_path}", "not_found")

    if resolved.is_dir():
        entries: list[str] = []
        try:
            for name in sorted(os.listdir(resolved)):
                if name.startswith("."):
                    continue
                entries.append(f"{name}/" if (resolved / name).is_dir() else name)
        except OSError as exc:
            return fail(f"error: failed to list {rel_path}: {exc}", "io_error")
        listing = "\n".join(entries) if entries else "(empty directory)"
        return CodeStructResult(
            ok=True,
            tool="readCode",
            operation="read",
            path=rel_path,
            output=f"Directory listing for {rel_path}:\n{listing}",
        )

    file_io = _read_file_body(resolved)
    if file_io is None:
        return fail(f"error: failed to read {rel_path}", "io_error")
    _has_bom, body, _newline = file_io
    lines = body.splitlines()
    total = len(lines)

    # Escape hatch: explicit 1-based inclusive line range.
    if start_line is not None or end_line is not None:
        s = start_line if start_line is not None else 1
        e = end_line if end_line is not None else total
        s = max(1, s)
        e = max(s, min(total, e))
        segment = lines[s - 1 : e]
        return CodeStructResult(
            ok=True,
            tool="readCode",
            operation="read",
            path=rel_path,
            output=f"Contents of {rel_path} (lines {s}-{e} of {total}):\n"
            + _format_numbered_lines(segment, s),
        )

    # Non-Python: numbered content, truncated cleanly if huge.
    if not _is_python_path(rel_path):
        shown = lines[:300]
        rendered = (
            f"Contents of {rel_path} (lines 1-{len(shown)} of {total}):\n"
            + _format_numbered_lines(shown, 1)
        )
        if total > len(shown):
            rendered += "\n... [truncated]"
        return CodeStructResult(
            ok=True, tool="readCode", operation="read", path=rel_path, output=rendered
        )

    # Small Python file: full numbered content (threshold is strict: < threshold).
    if len(body) < threshold_chars:
        if total == 0:
            return CodeStructResult(
                ok=True,
                tool="readCode",
                operation="read",
                path=rel_path,
                output=f"Contents of {rel_path} (empty file)",
            )
        return CodeStructResult(
            ok=True,
            tool="readCode",
            operation="read",
            path=rel_path,
            output=f"Contents of {rel_path} (lines 1-{total} of {total}):\n"
            + _format_numbered_lines(lines, 1),
        )

    # Large Python file: structural summary (whole file) or selector subtree.
    try:
        units = _struct_units(body)
    except (SyntaxError, ValueError, RecursionError):
        shown = lines[:300]
        rendered = (
            f"Contents of {rel_path} (lines 1-{len(shown)} of {total}):\n"
            + _format_numbered_lines(shown, 1)
        )
        if total > len(shown):
            rendered += "\n... [truncated]"
        return CodeStructResult(
            ok=True, tool="readCode", operation="read", path=rel_path, output=rendered
        )

    if selector is None:
        return CodeStructResult(
            ok=True,
            tool="readCode",
            operation="read",
            path=rel_path,
            output=_structural_summary(rel_path, body, units),
        )

    matched, _strategy = _match_units(units, selector)
    if not matched:
        available = "\n".join(f"  {u.qualname}" for u in units) or "  (none)"
        return CodeStructResult(
            ok=False,
            tool="readCode",
            operation="read",
            path=rel_path,
            output=f"Selector not found: {selector!r}. Available:\n{available}",
            error_kind="selector_not_found",
        )
    return CodeStructResult(
        ok=True,
        tool="readCode",
        operation="read",
        path=rel_path,
        output="\n\n".join(_selector_output(rel_path, body, u) for u in matched),
    )


# ---------------------------------------------------------------------------
# Algorithm 2: editCode
# ---------------------------------------------------------------------------


def _has_decorators(code: str) -> bool:
    """True if the first non-blank, non-comment line of ``code`` is a decorator."""
    for line in code.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            continue
        return stripped.startswith("@")
    return False


def _apply_indentation(code: str, indent: str) -> list[str]:
    """Normalize ``code`` (dedented or pre-indented) to base indentation ``indent``."""
    clean = code.replace("\r\n", "\n").replace("\r", "\n")
    dedented = textwrap.dedent(clean)
    raw_lines = dedented.splitlines()
    while raw_lines and not raw_lines[0].strip():
        raw_lines.pop(0)
    while raw_lines and not raw_lines[-1].strip():
        raw_lines.pop()
    return [f"{indent}{ln}" if ln.strip() else "" for ln in raw_lines]


def _decorated_def_header(unit: _StructUnit, lines: Sequence[str]) -> int:
    """First non-decorator line of the unit's span (the ``def``/``class``/assign line)."""
    if unit.kind not in {"class", "function", "method"}:
        return unit.start_line
    header = unit.start_line
    while (
        header <= unit.end_line and header <= len(lines) and re.match(r"^\s*@", lines[header - 1])
    ):
        header += 1
    return header


def _span_to_replace(unit: _StructUnit, code: str, lines: Sequence[str]) -> tuple[int, int]:
    """1-based inclusive ``(start, end)`` for ``replace``.

    When the incoming code carries decorators, the target's decorator lines
    are replaced along with the def/class; otherwise decorators are preserved
    (replacement starts at the ``def``/``class``/assignment line).
    """
    if not _has_decorators(code):
        return _decorated_def_header(unit, lines), unit.end_line
    return unit.start_line, unit.end_line


def _make_candidate(lines: list[str], s: int, e: int, new_lines: list[str]) -> list[str]:
    return lines[: s - 1] + new_lines + lines[e:]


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


def edit_code(
    repo_root: Path,
    path: str,
    operation: str,
    selector: str | None = None,
    code: str = "",
    write: bool = True,
) -> CodeStructResult:
    """CodeStruct Algorithm 2 (``editCode``): insert / replace / removal only.

    Pipeline: ``GetOrParseAST`` → ``FindNode`` (unambiguous) →
    ``GetIndentation`` / ``ApplyIndentation`` → mutate → ``HasSyntaxError``
    via :func:`compile_gate` → atomic write only on a clean gate.
    """

    def fail(message: str, kind: str, **kw: Any) -> CodeStructResult:
        return CodeStructResult(
            ok=False,
            tool="editCode",
            operation=operation,
            path=path,
            output=message,
            error_kind=kind,
            **kw,
        )

    if operation not in {"insert", "replace", "removal"}:
        return fail(
            f"Invalid operation: {operation!r} (must be 'insert', 'replace', or 'removal')",
            "invalid_operation",
        )
    if not selector:
        return fail("error: selector is required", "invalid_args")

    resolved_pair = _resolve_repo_path(repo_root, path)
    if resolved_pair is None:
        return fail(
            f"error: path {path!r} is empty, absolute, or escapes the repo root", "invalid_path"
        )
    resolved, rel_path = resolved_pair
    if not resolved.is_file():
        return fail(f"error: path does not exist or is not a file: {rel_path}", "not_found")

    file_io = _read_file_body(resolved)
    if file_io is None:
        return fail(f"error: failed to read {rel_path}", "io_error")
    has_bom, body, newline = file_io

    try:
        units = _struct_units(body)
    except (SyntaxError, ValueError, RecursionError) as exc:
        return fail(f"error: {rel_path} does not parse: {exc}", "parse_error")

    matched, _strategy = _match_units(units, selector)
    if not matched:
        available = "\n".join(f"  {u.qualname}" for u in units) or "  (none)"
        return fail(
            f"Selector not found: {selector!r}. Available:\n{available}", "selector_not_found"
        )
    if len(matched) > 1:
        candidates = "\n".join(f"  {u.qualname}" for u in matched)
        return fail(
            f"Ambiguous selector: {selector!r} matches:\n{candidates}", "ambiguous_selector"
        )

    target = matched[0]
    body_lines = body.splitlines()

    if operation == "insert":
        if not code:
            return fail("error: 'code' is required for insert", "invalid_args")
        # GetIndentation: the target node's base indentation level.
        # InsertAfter: place the new code immediately after the target's last
        # line, at the target's own indentation, separated by one blank line.
        indented = _apply_indentation(code, target.base_indent)
        pos = target.end_line  # 0-based index right after the target
        next_line = body_lines[pos] if pos < len(body_lines) else None
        if next_line is not None and not next_line.strip():
            new_lines = indented  # already separated by an existing blank
        else:
            new_lines = [""] + indented  # add the blank-line separator
        cand_lines = body_lines[:pos] + new_lines + body_lines[pos:]
    elif operation == "replace":
        if not code:
            return fail("error: 'code' is required for replace", "invalid_args")
        s, e = _span_to_replace(target, code, body_lines)
        indented = _apply_indentation(code, target.base_indent)
        cand_lines = _make_candidate(body_lines, s, e, indented)
    else:  # removal: drop the node span, decorators included
        s, e = target.start_line, target.end_line
        cand_lines = _make_candidate(body_lines, s, e, [])

    candidate = "\n".join(cand_lines)
    if body.endswith("\n"):
        candidate += "\n"

    # HasSyntaxError(T'): CPython gate before any disk write.
    verdict = compile_gate(candidate, filename=rel_path)
    if verdict.rejected:
        return fail(
            f"Invalid syntax: {verdict.reason}",
            "invalid_syntax",
            gate_rejected=True,
        )

    if not write:
        return CodeStructResult(
            ok=True,
            tool="editCode",
            operation=operation,
            path=rel_path,
            output=f"Would {operation} {target.qualname} (dry run; no file written)",
            applied=False,
            diff=_render_diff(body, candidate, rel_path),
        )

    # Gate clean → atomic write, preserving BOM and line endings.
    payload = normalize_newlines(candidate, newline).encode("utf-8")
    if has_bom:
        payload = UTF8_BOM_BYTES + payload
    atomic_write_bytes(resolved, payload)

    diff = _render_diff(body, candidate, rel_path)
    return CodeStructResult(
        ok=True,
        tool="editCode",
        operation=operation,
        path=rel_path,
        output=f"Applied {operation} to {target.qualname} in {rel_path} "
        f"(lines {target.start_line}-{target.end_line})",
        changed=True,
        applied=True,
        diff=diff,
    )
