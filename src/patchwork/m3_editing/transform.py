"""M3: node-level LibCST editing with a mandatory pre-write compile gate.

``mutate`` applies exactly one :class:`EditInstruction` to the source file
identified by an M1 :class:`~patchwork.m1_graph.graph.Span` (1-based line /
0-based code-point column — the F6 coordinate contract, SDS-DECISION-F6:
M1 and LibCST share node identities and translated source locations, not a
single parse tree) and returns a structured :class:`EditResult`.

Pipeline (one targeted edit per call; chain further edits via
:attr:`EditResult.post_span`):

1. Read the source: an in-memory ``str`` as-is, or a :class:`pathlib.Path`
   decoded as UTF-8 with its existing line endings (LF / CRLF / CR) and
   optional UTF-8 BOM preserved verbatim (a missing file raises
   :class:`OSError`).
2. Parse with LibCST and wrap the tree in a
   :class:`libcst.metadata.MetadataWrapper` (``unsafe_skip_copy=True``)
   providing :class:`libcst.metadata.PositionProvider`, so every node
   carries F6 positions.
3. Locate the **exact** node whose ``PositionProvider`` range equals the
   target span (all four coordinates). Name matching is never a fallback:
   an off-by-one span, a wrong-node-kind span, or a missing span raises
   :class:`TargetNotFoundError` (never a guess).
4. Execute a targeted :class:`libcst.CSTTransformer` keyed by node
   identity (``original_node is matched``) so every untouched node, comment,
   and blank line stays byte-identical; no-op edits produce
   ``candidate == text`` exactly.
5. Run :func:`~patchwork.m3_editing.compile_gate.compile_gate` (CPython
   stdlib only) on the candidate **before any disk write** (FR-4.2). A
   rejected candidate never touches the file (FR-4.3: the original is
   preserved) and the result carries the original text with
   ``applied=False``, ``changed=False``, ``post_span=None``.
6. On acceptance, write the candidate bytes back atomically when
   ``write=True`` (temp file + ``os.replace``, so a crash never leaves a
   partial file; an in-memory source is never written), then refresh the edited node's F6
   span into :attr:`EditResult.post_span` (``None`` when the node was
   removed) so a caller can chain a second ``mutate(...)`` with it
   directly. Definition targets are refreshed by re-parsing the candidate
   with the M1 span extractor (tree-sitter, effective-end semantics — the
   same ``Span`` M1's graph would record); statement targets are refreshed
   with LibCST's ``PositionProvider`` (the identical F6 coordinate space;
   M1 spans only cover definitions).
"""

from __future__ import annotations

import ast
import difflib
import os
import tempfile
import textwrap
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

import libcst as cst
from libcst import FlattenSentinel, MetadataWrapper, RemovalSentinel
from libcst.metadata import CodeRange, PositionProvider

from ..m1_graph import Span, col_to_byte
from ..m1_graph.builder import _Builder, _span
from .compile_gate import GateVerdict, compile_gate

__all__ = [
    "EditInstruction",
    "EditResult",
    "GateVerdict",
    "InsertPosition",
    "TargetNotFoundError",
    "TransformError",
    "mutate",
]

_OPS = {
    "replace_node",
    "replace_body",
    "update_signature",
    "insert_statement",
    "remove_statement",
    "rebind_attribute",
}

_DEF_TYPES = (cst.FunctionDef, cst.ClassDef)
_STATEMENT_WITH_LEADING = (cst.SimpleStatementLine, cst.BaseCompoundStatement)
_STATEMENT_TYPES = (
    cst.FunctionDef,
    cst.ClassDef,
    cst.If,
    cst.While,
    cst.For,
    cst.With,
    cst.Try,
    cst.TryStar,
    cst.Match,
    cst.SimpleStatementLine,
)

type DefNode = cst.FunctionDef | cst.ClassDef
type SplicedResult = cst.BaseStatement | FlattenSentinel[cst.BaseStatement] | RemovalSentinel


class TransformError(ValueError):
    """Base error for M3 editing failures (malformed instructions, bad specs)."""


class TargetNotFoundError(TransformError):
    """No node matches the exact F6 target span (missing, off-by-one, ambiguous)."""

    def __init__(self, message: str, target: Span | None = None) -> None:
        super().__init__(message)
        self.target = target


class InsertPosition(StrEnum):
    """Where ``insert_statement`` places new code relative to the target node."""

    BEFORE = "before"
    AFTER = "after"
    BODY_START = "body_start"
    BODY_END = "body_end"


@dataclass(frozen=True)
class EditInstruction:
    """Structured node-level edit instruction for :func:`mutate`.

    ``op`` selects one of six edit kinds; fields unused by ``op`` must stay
    ``None``. :meth:`validate` (run against the matched node before any
    mutation) raises :class:`TransformError` on a malformed instruction.

    * ``"replace_node"`` — replace the whole targeted node (a
      ``FunctionDef`` / ``ClassDef`` or any other statement) with
      ``source``, inheriting the target's block indentation. The target's
      leading blank/comment lines survive on the replacement.
    * ``"replace_body"`` — replace the body block of a targeted
      ``FunctionDef`` / ``ClassDef`` with ``source``: the signature,
      decorators, and surrounding indentation are preserved, and the
      snippet is written relative to the body's indent level (any leading
      blank lines and common indent are normalized).
    * ``"update_signature"`` — update a targeted ``FunctionDef``:
      ``position`` is ``"parameters"`` (``new_name`` is the replacement
      parameter-list text, bare ``a: int, b = 2`` or parenthesized),
      ``"returns"`` (``source`` is the new return annotation; ``"-"`` or
      ``""`` removes it), or ``"name"`` (``source`` is the new function
      name).
    * ``"insert_statement"`` — insert ``source`` at ``position``
      (:class:`InsertPosition`): ``before`` / ``after`` the targeted
      statement, or at ``body_start`` / ``body_end`` of the target's body
      (def/class only). ``body_start`` inserts after the docstring when the
      body has one, so the docstring stays the first statement.
    * ``"remove_statement"`` — remove a statement: the targeted node
      itself (statement-level targets), or the statement at ``index`` or
      matching ``source`` inside the target's body (def/class targets).
    * ``"rebind_attribute"`` — rename ``old_name`` to ``new_name``
      strictly inside the targeted node: bare identifiers and attribute
      segments whose position falls inside the target span (the
      definition's own name token, decorators, strings, comments, and
      everything outside the target are untouched).
    """

    op: str
    source: str | None = None
    position: InsertPosition | str | None = None
    old_name: str | None = None
    new_name: str | None = None
    index: int | None = None
    body_indent: str | None = None

    def _has_source(self) -> bool:
        return self.source is not None and self.source.strip() != ""

    def _signature_kind(self) -> str:
        raw = (
            self.position.value
            if isinstance(self.position, InsertPosition)
            else (self.position or "")
        )
        which = raw.strip()
        if which not in {"", "parameters", "returns", "name"}:
            raise TransformError(
                "update_signature `position` must be 'parameters', 'returns', or 'name'"
            )
        if which == "" and instruction_has_params(self):
            return "parameters"
        if which == "" and self.source is not None:
            return "returns"
        return which

    def validate(self, matched: cst.CSTNode) -> None:
        """Raise :class:`TransformError` when the instruction is malformed."""
        op = self.op
        if op not in _OPS:
            raise TransformError(f"unknown op: {op!r}")
        if op == "replace_node":
            if not self._has_source():
                raise TransformError("replace_node requires `source`")
            return
        if op == "replace_body":
            if not isinstance(matched, _DEF_TYPES):
                raise TransformError("replace_body requires a FunctionDef/ClassDef target")
            if not self._has_source():
                raise TransformError("replace_body requires `source`")
            return
        if op == "update_signature":
            if not isinstance(matched, cst.FunctionDef):
                raise TransformError("update_signature requires a FunctionDef target")
            which = self._signature_kind()
            if which == "":
                raise TransformError(
                    "update_signature requires `position` ('parameters' | 'returns' | 'name')"
                )
            if which == "parameters" and self.new_name is None:
                raise TransformError("update_signature parameters requires `new_name`")
            elif which == "returns" and self.source is None:
                raise TransformError("update_signature returns requires `source`")
            elif which == "name" and not self._has_source():
                raise TransformError("update_signature name requires `source`")
            return
        if op == "insert_statement":
            if not self._has_source():
                raise TransformError("insert_statement requires `source`")
            pos = _as_insert_position(self.position)
            if pos in (InsertPosition.BODY_START, InsertPosition.BODY_END) and not isinstance(
                matched, _DEF_TYPES
            ):
                raise TransformError(f"{pos.value} requires a FunctionDef/ClassDef target")
            return
        if op == "remove_statement":
            if self.index is not None:
                if isinstance(self.index, bool) or not isinstance(self.index, int):
                    raise TransformError("remove_statement `index` must be an int")
            if self.index is None and self.source is None:
                if not isinstance(matched, _STATEMENT_TYPES):
                    raise TransformError("remove_statement requires a statement-level target")
                return
            if not isinstance(matched, _DEF_TYPES):
                raise TransformError(
                    "remove_statement with `index`/`source` requires a FunctionDef/ClassDef target"
                )
            if self.index is None and not self._has_source():
                raise TransformError("remove_statement `source` must be non-empty")
            if self.index is not None and not 0 <= self.index < len(matched.body.body):
                raise TransformError(
                    f"statement index {self.index} out of range "
                    f"(body has {len(matched.body.body)} statements)"
                )
            return
        # rebind_attribute
        if (
            not self.old_name
            or not self.old_name.strip()
            or not self.new_name
            or not self.new_name.strip()
        ):
            raise TransformError("rebind_attribute requires non-empty `old_name` and `new_name`")

    def to_dict(self) -> dict[str, Any]:
        return {
            "op": self.op,
            "source": self.source,
            "position": (
                self.position.value if isinstance(self.position, InsertPosition) else self.position
            ),
            "old_name": self.old_name,
            "new_name": self.new_name,
            "index": self.index,
            "body_indent": self.body_indent,
        }


def instruction_has_params(instr: EditInstruction) -> bool:
    """``update_signature`` uses the parameters form when ``old_name``/
    ``new_name`` are supplied without an explicit ``position``."""
    return instr.old_name is not None or instr.new_name is not None


@dataclass(frozen=True)
class EditResult:
    """Structured result of a :func:`mutate` call.

    * ``source`` — the post-edit source when accepted; the **original**
      source when the gate rejected (FR-4.3: preserve original on
      rejection).
    * ``original_source`` — the source text before the edit.
    * ``changed`` — ``source != original_source`` (``False`` for no-op and
      rejected edits).
    * ``applied`` — the candidate passed the compile gate and is the text
      now on disk (``write=True``) or returned (in-memory).
    * ``target_span`` — the F6 span that was targeted.
    * ``post_span`` — the refreshed F6 span of the edited node in the
      candidate (``None`` when the node was removed). Definition targets
      are refreshed by the M1 span extractor; statement targets by
      LibCST's ``PositionProvider`` (the same F6 coordinate space). Chain
      a second ``mutate(...)`` with it directly.
    * ``gate_verdict`` — the pre-write :class:`GateVerdict`.
    * ``diff`` — ``difflib.unified_diff`` original vs candidate (empty for
      no-op and rejected edits).
    """

    source: str
    original_source: str
    changed: bool
    applied: bool
    target_span: Span
    post_span: Span | None
    gate_verdict: GateVerdict
    diff: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "original_source": self.original_source,
            "changed": self.changed,
            "applied": self.applied,
            "target_span": self.target_span.to_dict(),
            "post_span": self.post_span.to_dict() if self.post_span is not None else None,
            "gate_verdict": self.gate_verdict.to_dict(),
            "diff": self.diff,
        }


# ---------------------------------------------------------------------------
# Snippet normalization / parsing
# ---------------------------------------------------------------------------


def _normalize_snippet(source: str, newline: str) -> str:
    """Normalize an edit snippet: drop leading/trailing blank lines, dedent
    the common prefix, and convert line endings to ``newline``.

    Returns the snippet with a single trailing ``newline`` (or ``""`` when
    the snippet holds no statements).
    """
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


def _parse_snippet_module(source: str, default_newline: str) -> cst.Module:
    """Parse a normalized snippet as a LibCST module.

    Parsing at column 0 after ``textwrap.dedent`` keeps ``IndentedBlock``
    indentation implicit (``indent=None``), so spliced statements adopt the
    target module's ``default_indent`` at any nesting depth without altering
    multi-line string literals.
    """
    snippet = _normalize_snippet(source, default_newline)
    if snippet == "":
        raise TransformError("snippet contains no statements")
    try:
        mod = cst.parse_module(snippet)
    except cst.ParserSyntaxError as exc:
        raise TransformError(f"snippet is not valid Python: {exc.message}") from exc
    if not mod.body:
        raise TransformError("snippet contains no statements")
    return mod


def _extract_statements(mod: cst.Module, *, keep_leading: bool) -> list[cst.BaseStatement]:
    """Extract statement nodes from a parsed snippet module."""
    stmts: list[cst.BaseStatement] = list(mod.body)
    if not stmts:
        return stmts
    first = stmts[0]
    if isinstance(first, _STATEMENT_WITH_LEADING):
        if keep_leading:
            if mod.header:
                stmts[0] = first.with_changes(leading_lines=[*mod.header, *first.leading_lines])
        elif first.leading_lines:
            stmts[0] = first.with_changes(leading_lines=[])
    return stmts


def _suite_to_block(suite: cst.SimpleStatementSuite) -> cst.IndentedBlock:
    """Convert a one-line body (``def f(): x = 1``) into an
    :class:`~libcst.IndentedBlock` preserving any trailing comment on the
    header line so statements can be inserted/replaced in it."""
    comment = suite.trailing_whitespace.comment
    header_ws = (
        suite.trailing_whitespace.whitespace
        if comment is not None
        else cst.SimpleWhitespace(value="")
    )
    return cst.IndentedBlock(
        header=cst.TrailingWhitespace(
            whitespace=header_ws,
            comment=comment,
            newline=cst.Newline(value=None),
        ),
        indent=None,
        body=[
            cst.SimpleStatementLine(
                body=[small],
                trailing_whitespace=cst.TrailingWhitespace(
                    whitespace=cst.SimpleWhitespace(value=""),
                    comment=None,
                    newline=cst.Newline(value=None),
                ),
            )
            for small in suite.body
        ],
    )


def _is_docstring(stmt: cst.BaseStatement, module: cst.Module) -> bool:
    """Whether ``stmt`` would be a docstring as the first statement of a body.

    The decision is delegated to CPython's own rule (a lone expression
    statement whose value is a ``str`` constant): the expression's code is
    parsed with :mod:`ast`, so f-strings and bytes literals are correctly
    rejected and implicit concatenation of plain strings is accepted.
    """
    if not isinstance(stmt, cst.SimpleStatementLine) or len(stmt.body) != 1:
        return False
    expr = stmt.body[0]
    if not isinstance(expr, cst.Expr):
        return False
    try:
        parsed = ast.parse(module.code_for_node(expr.value).strip(), mode="eval")
    except SyntaxError:
        return False
    return isinstance(parsed.body, ast.Constant) and isinstance(parsed.body.value, str)


def _body_block(node: DefNode) -> cst.IndentedBlock:
    body = node.body
    if isinstance(body, cst.SimpleStatementSuite):
        return _suite_to_block(body)
    assert isinstance(body, cst.IndentedBlock)
    return body


# ---------------------------------------------------------------------------
# Targeting (exact F6 span match — never a name-based guess)
# ---------------------------------------------------------------------------


def _wrapper(text: str) -> MetadataWrapper:
    return MetadataWrapper(cst.parse_module(text), unsafe_skip_copy=True)


def _span_matches(rng: CodeRange, span: Span) -> bool:
    return (
        rng.start.line == span.start_line
        and rng.start.column == span.start_col
        and rng.end.line == span.end_line
        and rng.end.column == span.end_col
    )


class _StatementFinder(cst.CSTVisitor):
    """Collect statement nodes matching an F6 span or ``(line, col)`` start."""

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(
        self,
        *,
        target: Span | None = None,
        expected_start: tuple[int, int] | None = None,
    ) -> None:
        super().__init__()
        self._target = target
        self._expected_start = expected_start
        self.hits: list[cst.BaseStatement] = []

    def _check(self, node: cst.BaseStatement) -> None:
        rng = self.get_metadata(PositionProvider, node, None)
        if rng is None:
            return
        if self._target is not None and _span_matches(rng, self._target):
            self.hits.append(node)
        elif (
            self._expected_start is not None
            and (rng.start.line, rng.start.column) == self._expected_start
        ):
            self.hits.append(node)

    def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
        self._check(node)

    def visit_ClassDef(self, node: cst.ClassDef) -> None:
        self._check(node)

    def visit_If(self, node: cst.If) -> None:
        self._check(node)

    def visit_While(self, node: cst.While) -> None:
        self._check(node)

    def visit_For(self, node: cst.For) -> None:
        self._check(node)

    def visit_With(self, node: cst.With) -> None:
        self._check(node)

    def visit_Try(self, node: cst.Try) -> None:
        self._check(node)

    def visit_TryStar(self, node: cst.TryStar) -> None:
        self._check(node)

    def visit_Match(self, node: cst.Match) -> None:
        self._check(node)

    def visit_SimpleStatementLine(self, node: cst.SimpleStatementLine) -> None:
        self._check(node)


def _locate_target(
    text: str, target: Span
) -> tuple[cst.BaseStatement, cst.Module, Mapping[cst.CSTNode, CodeRange]]:
    """Find the unique node whose F6 range equals ``target`` exactly.

    Raises :class:`TargetNotFoundError` when no statement-kind node matches
    (missing span, off-by-one endpoint) or when several do (ambiguous
    span). By design a name lookup is never attempted, so an ambiguous or
    off-by-one span can never resolve to the wrong node.
    """
    wrapper = _wrapper(text)
    pos_map = wrapper.resolve(PositionProvider)
    finder = _StatementFinder(target=target)
    wrapper.visit(finder)
    if not finder.hits:
        raise TargetNotFoundError(
            f"no node matches target span (lines {target.start_line}-{target.end_line}, "
            f"cols {target.start_col}-{target.end_col}) in {target.path!r}",
            target,
        )
    if len(finder.hits) > 1:
        raise TargetNotFoundError(
            f"target span matches {len(finder.hits)} nodes in {target.path!r}; narrow the span",
            target,
        )
    return finder.hits[0], wrapper.module, pos_map


# ---------------------------------------------------------------------------
# Edit execution: rebuild the target node structurally, then splice via an
# identity-keyed transformer so every other node, comment, and blank line
# stays byte-identical.
# ---------------------------------------------------------------------------


def _as_insert_position(value: InsertPosition | str | None) -> InsertPosition:
    if value is None:
        raise TransformError("insert_statement requires `position`")
    if isinstance(value, InsertPosition):
        return value
    try:
        return InsertPosition(value)
    except ValueError as exc:
        raise TransformError(f"invalid insert position: {value!r}") from exc


def _parse_expression(src: str) -> cst.BaseExpression:
    try:
        return cst.parse_expression(src)
    except cst.ParserSyntaxError as exc:
        raise TransformError(f"malformed expression {src!r}: {exc.message}") from None


def _parse_params(spec: str) -> cst.Parameters:
    """Parse a parameter-list spec via a synthetic stub function."""
    trimmed = spec.strip()
    if trimmed.startswith("(") and trimmed.endswith(")"):
        trimmed = trimmed[1:-1].strip()
    stub_source = f"def _stub({trimmed}):\n    pass\n"
    try:
        stub_mod = cst.parse_module(stub_source)
    except cst.ParserSyntaxError as exc:
        raise TransformError(f"malformed parameter spec {spec!r}: {exc.message}") from None
    if len(stub_mod.body) != 1 or not isinstance(stub_mod.body[0], cst.FunctionDef):
        raise TransformError(f"malformed parameter spec {spec!r}")
    return stub_mod.body[0].params


def _stmt_code(stmt: cst.BaseStatement, module: cst.Module) -> str:
    """The statement's own code normalized to end with one newline."""
    text = module.code_for_node(stmt)
    return text if text.endswith("\n") else text + "\n"


def _stmt_matches_source(stmt: cst.BaseStatement, want: str, module: cst.Module) -> bool:
    """Match a body statement with or without its own leading comment/blank lines."""
    if _stmt_code(stmt, module).strip() == want:
        return True
    if isinstance(stmt, _STATEMENT_WITH_LEADING) and stmt.leading_lines:
        stripped = stmt.with_changes(leading_lines=[])
        return _stmt_code(stripped, module).strip() == want
    return False


class _TargetedSplicer(cst.CSTTransformer):
    """Replace the unique matched node identity with ``replacement``."""

    def __init__(self, matched: cst.CSTNode, replacement: SplicedResult) -> None:
        super().__init__()
        self._matched = matched
        self._replacement = replacement

    def _maybe_replace(
        self, original_node: cst.BaseStatement, updated_node: cst.BaseStatement
    ) -> SplicedResult:
        return self._replacement if original_node is self._matched else updated_node

    def leave_FunctionDef(
        self, original_node: cst.FunctionDef, updated_node: cst.FunctionDef
    ) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)

    def leave_ClassDef(
        self, original_node: cst.ClassDef, updated_node: cst.ClassDef
    ) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)

    def leave_If(self, original_node: cst.If, updated_node: cst.If) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)

    def leave_While(self, original_node: cst.While, updated_node: cst.While) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)

    def leave_For(self, original_node: cst.For, updated_node: cst.For) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)

    def leave_With(self, original_node: cst.With, updated_node: cst.With) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)

    def leave_Try(self, original_node: cst.Try, updated_node: cst.Try) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)

    def leave_TryStar(self, original_node: cst.TryStar, updated_node: cst.TryStar) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)

    def leave_Match(self, original_node: cst.Match, updated_node: cst.Match) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)

    def leave_SimpleStatementLine(
        self,
        original_node: cst.SimpleStatementLine,
        updated_node: cst.SimpleStatementLine,
    ) -> SplicedResult:
        return self._maybe_replace(original_node, updated_node)


def _splice(module: cst.Module, matched: cst.CSTNode, replacement: SplicedResult) -> cst.Module:
    """Return the module with ``matched`` replaced by ``replacement``,
    leaving every other node byte-identical."""
    return module.visit(_TargetedSplicer(matched, replacement))


def _def_shift_lines(instruction: EditInstruction, module: cst.Module) -> int:
    """Lines the target's start position moved down (only an
    ``insert_statement`` before the target shifts it)."""
    if instruction.op != "insert_statement":
        return 0
    if _as_insert_position(instruction.position) != InsertPosition.BEFORE:
        return 0
    default_newline = module.default_newline or "\n"
    snip_mod = _parse_snippet_module(instruction.source or "", default_newline)
    stmts = _extract_statements(snip_mod, keep_leading=True)
    return sum(len(snip_mod.code_for_node(stmt).splitlines()) for stmt in stmts)


def _update_signature(
    matched: cst.FunctionDef,
    instruction: EditInstruction,
    module: cst.Module,
) -> cst.FunctionDef | None:
    which = instruction._signature_kind()
    if which == "parameters":
        new_params = _parse_params(instruction.new_name or "")
        rebuilt = matched.with_changes(params=new_params)
    elif which == "returns":
        src = (instruction.source or "").strip()
        if src in {"-", ""}:
            rebuilt = matched.with_changes(returns=None)
        else:
            ann_expr = _parse_expression(src)
            if matched.returns is not None:
                new_returns = matched.returns.with_changes(annotation=ann_expr)
            else:
                new_returns = cst.Annotation(annotation=ann_expr)
            rebuilt = matched.with_changes(returns=new_returns)
    else:
        new_name = (instruction.source or "").strip()
        if new_name == matched.name.value:
            return None
        try:
            name_node = cst.Name(new_name)
        except cst.CSTValidationError as exc:
            raise TransformError(f"invalid function name {new_name!r}: {exc}") from None
        rebuilt = matched.with_changes(name=name_node)
    if module.code_for_node(rebuilt) == module.code_for_node(matched):
        return None
    return rebuilt


def _rebuild_node(
    matched: cst.BaseStatement,
    instruction: EditInstruction,
    module: cst.Module,
    target: Span,
) -> tuple[SplicedResult | None, cst.Module | None]:
    """Rebuild ``matched`` per ``instruction``.

    Returns ``(replacement, snippet_module)`` where ``replacement`` is
    ``None`` for a no-op (renders identically to ``matched``), and
    ``snippet_module`` is the parsed module for ``replace_node`` when
    present.
    """
    op = instruction.op
    default_newline = module.default_newline or "\n"

    if op == "replace_node":
        snip_mod = _parse_snippet_module(instruction.source or "", default_newline)
        stmts = _extract_statements(snip_mod, keep_leading=True)
        if isinstance(matched, _STATEMENT_WITH_LEADING) and matched.leading_lines and stmts:
            first = stmts[0]
            if isinstance(first, _STATEMENT_WITH_LEADING):
                stmts[0] = first.with_changes(
                    leading_lines=[*matched.leading_lines, *first.leading_lines]
                )
        if len(stmts) == 1:
            if module.code_for_node(stmts[0]) == module.code_for_node(matched):
                return None, None
            return stmts[0], snip_mod
        return FlattenSentinel(stmts), snip_mod

    if op == "replace_body":
        assert isinstance(matched, _DEF_TYPES)
        block = _body_block(matched)
        snip_mod = _parse_snippet_module(instruction.source or "", default_newline)
        new_stmts = _extract_statements(snip_mod, keep_leading=True)
        new_block = block.with_changes(
            body=new_stmts,
            footer=snip_mod.footer if snip_mod.footer else block.footer,
        )
        rebuilt = matched.with_changes(body=new_block)
        if module.code_for_node(rebuilt) == module.code_for_node(matched):
            return None, None
        return rebuilt, None

    if op == "update_signature":
        assert isinstance(matched, cst.FunctionDef)
        return _update_signature(matched, instruction, module), None

    if op == "insert_statement":
        pos = _as_insert_position(instruction.position)
        snip_mod = _parse_snippet_module(instruction.source or "", default_newline)
        stmts = _extract_statements(snip_mod, keep_leading=True)
        if pos in (InsertPosition.BODY_START, InsertPosition.BODY_END):
            assert isinstance(matched, _DEF_TYPES)
            block = _body_block(matched)
            if pos == InsertPosition.BODY_END:
                new_body = [*block.body, *stmts]
            elif block.body and _is_docstring(block.body[0], module):
                new_body = [block.body[0], *stmts, *block.body[1:]]
            else:
                new_body = [*stmts, *block.body]
            return matched.with_changes(body=block.with_changes(body=new_body)), None
        if pos == InsertPosition.BEFORE:
            if (
                isinstance(matched, _STATEMENT_WITH_LEADING)
                and matched.leading_lines
                and isinstance(stmts[0], _STATEMENT_WITH_LEADING)
            ):
                # Migrate the target's leading blank/comment lines onto the
                # first inserted statement so the blank-line layout holds.
                stmts[0] = stmts[0].with_changes(
                    leading_lines=[*matched.leading_lines, *stmts[0].leading_lines]
                )
                matched = matched.with_changes(leading_lines=[])
            return FlattenSentinel([*stmts, matched]), None
        return FlattenSentinel([matched, *stmts]), None

    if op == "remove_statement":
        if instruction.index is not None or instruction.source is not None:
            assert isinstance(matched, _DEF_TYPES)
            block = _body_block(matched)
            if instruction.index is not None:
                idx = instruction.index
                if not 0 <= idx < len(block.body):
                    raise TransformError(
                        f"statement index {idx} out of range "
                        f"(body has {len(block.body)} statements)"
                    )
            else:
                want = _normalize_snippet(instruction.source or "", default_newline).strip()
                idx = next(
                    (i for i, s in enumerate(block.body) if _stmt_matches_source(s, want, module)),
                    None,
                )
                if idx is None:
                    raise TargetNotFoundError(
                        f"no statement matching {want!r} in target body", target
                    )
            if len(block.body) == 1:
                raise TransformError(
                    "cannot remove the sole statement of a body (would leave an empty block)"
                )
            new_block = block.with_changes(body=[s for i, s in enumerate(block.body) if i != idx])
            rebuilt = matched.with_changes(body=new_block)
            if module.code_for_node(rebuilt) == module.code_for_node(matched):
                return None, None
            return rebuilt, None
        return RemovalSentinel.REMOVE, None

    raise TransformError(f"unsupported op: {op!r}")


class _RebindTransformer(cst.CSTTransformer):
    """Rename ``old_name`` -> ``new_name`` strictly within ``target``."""

    METADATA_DEPENDENCIES = (PositionProvider,)

    def __init__(
        self,
        target: Span,
        old_name: str,
        new_name: str,
        skip_name_node: cst.Name | None,
    ) -> None:
        super().__init__()
        self._target = target
        self._old_name = old_name
        self._new_name = new_name
        self._skip_name_node = skip_name_node

    def _inside(self, node: cst.CSTNode) -> bool:
        if self._skip_name_node is not None and node is self._skip_name_node:
            return False
        rng = self.get_metadata(PositionProvider, node, None)
        if rng is None:
            return False
        start_in = rng.start.line > self._target.start_line or (
            rng.start.line == self._target.start_line and rng.start.column >= self._target.start_col
        )
        end_in = rng.end.line < self._target.end_line or (
            rng.end.line == self._target.end_line and rng.end.column <= self._target.end_col
        )
        return start_in and end_in

    def leave_Name(self, original_node: cst.Name, updated_node: cst.Name) -> cst.Name:
        if self._inside(original_node) and original_node.value == self._old_name:
            return updated_node.with_changes(value=self._new_name)
        return updated_node

    def leave_Attribute(
        self, original_node: cst.Attribute, updated_node: cst.Attribute
    ) -> cst.Attribute:
        if self._inside(original_node) and original_node.attr.value == self._old_name:
            return updated_node.with_changes(
                attr=updated_node.attr.with_changes(value=self._new_name)
            )
        return updated_node


def _execute_rebind(
    module: cst.Module,
    matched: cst.BaseStatement,
    target: Span,
    instruction: EditInstruction,
) -> str:
    """Rename ``old_name`` -> ``new_name`` for identifiers/attributes whose
    position falls strictly inside ``target`` (the definition's own name
    token, decorators, strings, comments, and everything outside ``target``
    stay untouched)."""
    old = instruction.old_name
    new = instruction.new_name
    assert old is not None and new is not None
    if old == new:
        return module.code
    skip_name = matched.name if isinstance(matched, _DEF_TYPES) else None
    try:
        cst.Name(new)
    except cst.CSTValidationError as exc:
        raise TransformError(f"invalid identifier {new!r}: {exc}") from None
    wrapper = MetadataWrapper(module, unsafe_skip_copy=True)
    return wrapper.visit(_RebindTransformer(target, old, new, skip_name)).code


# ---------------------------------------------------------------------------
# Post-edit F6 span refresh
# ---------------------------------------------------------------------------


def _refresh_def_span(
    text: str,
    path: str,
    exp_line: int,
    exp_col: int,
) -> Span | None:
    """M1 extractor refresh: re-parse ``text`` (BOM-stripped) with the M1
    tree-sitter builder and return the definition span starting at
    ``(exp_line, exp_col)``."""
    clean_text = text.lstrip("\ufeff")
    builder = _Builder(Path("/"))
    tree = builder.parser.parse(clean_text.encode("utf-8"))
    if tree.root_node.has_error:
        return None

    defs: list[Any] = []

    def _collect(node: Any) -> None:
        if node.type in ("function_definition", "class_definition"):
            defs.append(node)
        for child in node.children:
            _collect(child)

    _collect(tree.root_node)

    for def_node in defs:
        if int(def_node.start_point[0]) + 1 != exp_line:
            continue
        span = _span(path, def_node, clean_text)
        if span.start_line == exp_line and span.start_col == exp_col:
            return span
    return None


def _refresh_statement_span(
    text: str,
    path: str,
    exp_line: int,
    exp_col: int,
) -> Span | None:
    """LibCST PositionProvider refresh for non-definition statement targets
    starting at ``(exp_line, exp_col)``."""
    wrapper = _wrapper(text)
    pos_map = wrapper.resolve(PositionProvider)
    finder = _StatementFinder(expected_start=(exp_line, exp_col))
    wrapper.visit(finder)
    if len(finder.hits) != 1:
        return None
    rng = pos_map.get(finder.hits[0])
    if rng is None:
        return None
    return Span(
        path=path,
        start_byte=col_to_byte(text, rng.start.line, rng.start.column, path),
        end_byte=col_to_byte(text, rng.end.line, rng.end.column, path),
        start_line=rng.start.line,
        start_col=rng.start.column,
        end_line=rng.end.line,
        end_col=rng.end.column,
    )


def _node_top_line(
    matched: cst.BaseStatement,
    target: Span,
    pos_map: Mapping[cst.CSTNode, CodeRange],
) -> int:
    """First line of ``matched`` including its decorators (when any)."""
    if isinstance(matched, _DEF_TYPES) and matched.decorators:
        deco_rng = pos_map.get(matched.decorators[0])
        if deco_rng is not None:
            return deco_rng.start.line
    return target.start_line


def _replacement_decorator_offset(node: cst.CSTNode, snip_mod: cst.Module | None) -> int:
    if not isinstance(node, _DEF_TYPES) or not node.decorators or snip_mod is None:
        return 0
    snip_pos = MetadataWrapper(snip_mod, unsafe_skip_copy=True).resolve(PositionProvider)
    def_rng = snip_pos.get(node)
    deco_rng = snip_pos.get(node.decorators[0])
    if def_rng is None or deco_rng is None:
        return 0
    return def_rng.start.line - deco_rng.start.line


def _refresh_span(
    candidate_body: str,
    target: Span,
    matched: cst.BaseStatement,
    instruction: EditInstruction,
    module: cst.Module,
    pos_map: Mapping[cst.CSTNode, CodeRange],
    rebuilt: SplicedResult | None,
    snip_mod: cst.Module | None,
) -> Span | None:
    """Recompute the F6 span of the edited node in ``candidate_body``;
    ``None`` when the node was removed or replaced by multiple statements."""
    if (
        instruction.op == "remove_statement"
        and instruction.index is None
        and instruction.source is None
    ):
        return None
    if instruction.op == "replace_node" and rebuilt is not None:
        if isinstance(rebuilt, FlattenSentinel):
            return None
        top_line = _node_top_line(matched, target, pos_map)
        if isinstance(rebuilt, _DEF_TYPES):
            exp_line = top_line + _replacement_decorator_offset(rebuilt, snip_mod)
            return _refresh_def_span(candidate_body, target.path, exp_line, target.start_col)
        return _refresh_statement_span(candidate_body, target.path, top_line, target.start_col)
    shift = _def_shift_lines(instruction, module)
    exp_line = target.start_line + shift
    if isinstance(matched, _DEF_TYPES):
        return _refresh_def_span(candidate_body, target.path, exp_line, target.start_col)
    return _refresh_statement_span(candidate_body, target.path, exp_line, target.start_col)


# ---------------------------------------------------------------------------
# Disk persistence
# ---------------------------------------------------------------------------


def _atomic_write_bytes(path: Path, payload: bytes) -> None:
    """Write ``payload`` to ``path`` atomically.

    The bytes go to a temporary file in the same directory (same
    filesystem), are flushed and fsynced, inherit ``path``'s permission
    bits, and then replace ``path`` with :func:`os.replace` (atomic on POSIX
    and Windows). A failure at any step removes the temporary file and
    leaves the original bytes untouched, so a crash can never leave a
    half-written source file behind. A symlinked ``path`` is resolved first,
    so the link's target is replaced and the link itself is preserved.
    """
    real = path.resolve()
    fd, tmp_name = tempfile.mkstemp(dir=real.parent, prefix=f".{real.name}.", suffix=".m3tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, real.stat().st_mode)
        os.replace(tmp, real)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def mutate(
    source_or_file: str | Path,
    target: Span,
    instruction: EditInstruction,
    *,
    write: bool = False,
) -> EditResult:
    """Apply ``instruction`` to the node at ``target`` and return the result.

    ``source_or_file`` is either an in-memory source string (never written
    to disk) or a :class:`pathlib.Path` to a UTF-8 Python file (read as-is,
    and written back with its exact bytes, BOM if present, and line endings
    when ``write=True`` and the gate accepts; a missing file raises
    :class:`OSError`).

    ``target`` must be an M1 F6 :class:`~patchwork.m1_graph.graph.Span`
    (1-based line / 0-based code-point column) matching exactly one node's
    :class:`libcst.metadata.PositionProvider` range; an off-by-one or
    missing span raises :class:`TargetNotFoundError` (never a name-based
    guess).

    The candidate produced by the targeted LibCST transform is run through
    :func:`compile_gate` **before any disk write**. A rejected candidate
    never touches the file; the result then carries the original text with
    ``applied=False``, ``changed=False``, ``post_span=None``. On
    acceptance, :attr:`EditResult.post_span` carries the refreshed F6 span
    of the edited node (``None`` when removed) for chaining a second
    ``mutate(...)``. No-op edits return ``changed=False`` and an empty
    ``diff``.

    Raises:
        TransformError: malformed instruction (unknown op, bad spec, empty
            snippet, out-of-range index, or a snippet that LibCST cannot
            parse), or a source that LibCST cannot parse.
        TargetNotFoundError: no (or an ambiguous) node matches the target
            span, or a body-statement match is not found.
        OSError: the target ``Path`` does not exist or is not valid UTF-8.
    """
    if isinstance(source_or_file, Path):
        if not source_or_file.is_file():
            raise OSError(f"source file does not exist: {source_or_file}")
        try:
            raw_text = source_or_file.read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            raise OSError(f"source file is not valid UTF-8: {source_or_file}: {exc}") from exc
    else:
        raw_text = source_or_file

    has_bom = raw_text.startswith("\ufeff")
    body_text = raw_text[1:] if has_bom else raw_text

    try:
        matched, module, pos_map = _locate_target(body_text, target)
    except cst.ParserSyntaxError as exc:
        raise TransformError(
            f"source {target.path!r} is not parseable by LibCST: {exc.message}"
        ) from exc
    instruction.validate(matched)

    rebuilt: SplicedResult | None = None
    snip_mod: cst.Module | None = None
    if instruction.op == "rebind_attribute":
        candidate_body = _execute_rebind(module, matched, target, instruction)
    else:
        rebuilt, snip_mod = _rebuild_node(matched, instruction, module, target)
        candidate_body = body_text if rebuilt is None else _splice(module, matched, rebuilt).code

    verdict = compile_gate(candidate_body, filename=target.path)
    if verdict.rejected:
        # FR-4.3: never touch disk; preserve the original source.
        return EditResult(
            source=raw_text,
            original_source=raw_text,
            changed=False,
            applied=False,
            target_span=target,
            post_span=None,
            gate_verdict=verdict,
            diff="",
        )

    if write and isinstance(source_or_file, Path):
        payload = candidate_body.encode("utf-8")
        if has_bom:
            payload = b"\xef\xbb\xbf" + payload
        _atomic_write_bytes(source_or_file, payload)

    post_span = _refresh_span(
        candidate_body, target, matched, instruction, module, pos_map, rebuilt, snip_mod
    )
    candidate_text = f"\ufeff{candidate_body}" if has_bom else candidate_body
    changed = candidate_body != body_text
    diff = (
        "".join(
            difflib.unified_diff(
                body_text.splitlines(keepends=True),
                candidate_body.splitlines(keepends=True),
                fromfile=f"a/{target.path}",
                tofile=f"b/{target.path}",
            )
        )
        if changed
        else ""
    )

    return EditResult(
        source=candidate_text,
        original_source=raw_text,
        changed=changed,
        applied=True,
        target_span=target,
        post_span=post_span,
        gate_verdict=verdict,
        diff=diff,
    )
