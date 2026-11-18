"""M3: pre-write compile gate (FR-4.2).

The gate is deliberately independent of LibCST. It re-validates the exact
candidate source text that :mod:`patchwork.m3_editing.transform` is about to
write, using only the CPython standard library:

1. :func:`ast.parse` — a syntactic parse of the whole candidate.
2. :func:`compile` — semantic checks the pure parser does not perform
   (``return``/``yield``/``await`` outside a function, ellipsis misuses, and
   other ``SyntaxError``s reported by the compiler proper).

Because neither step shares code with LibCST, a bug in the LibCST
transformer cannot let invalid Python through: a candidate that is invalid
per CPython is rejected here, the original text is returned unchanged, and
the file is never touched (SDS-DECISION-F6: the editing layer is a
translation consumer of the shared span contract, not a second source of
syntactic truth).

The ``filename`` argument is passed to both CPython steps purely for
diagnostic labeling; it is not resolved and no I/O is performed.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any

__all__ = ["GateVerdict", "compile_gate"]


@dataclass(frozen=True)
class GateVerdict:
    """Outcome of a pre-write compile gate.

    ``rejected`` is ``False`` for a valid candidate. When ``True``,
    ``reason`` carries the first diagnostic line, and ``line``/``col``
    pinpoint the error when CPython located it (1-based line / 0-based
    code-point column; see :func:`compile_gate` for the ``offset`` ->
    ``col`` normalization). Errors CPython cannot locate (e.g. null-byte
    source) leave both ``None``.
    """

    rejected: bool
    reason: str | None = None
    line: int | None = None
    col: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "rejected": self.rejected,
            "reason": self.reason,
            "line": self.line,
            "col": self.col,
        }


def _first_diagnostic_line(message: str) -> str:
    """First non-empty line of a CPython exception message (a stable reason)."""
    for line in message.splitlines():
        if line.strip():
            return line.strip()
    return message.strip()


def compile_gate(text: str, filename: str = "<candidate>") -> GateVerdict:
    """Compile-gate a candidate source text before it may be written to disk.

    Runs :func:`ast.parse` and :func:`compile` (``"exec"`` mode) on
    ``text``. Both steps execute in the CPython standard library — no
    LibCST, no third-party parser — so an editing bug in the transform
    layer cannot smuggle invalid Python past this gate.

    Coordinate convention (F6): on rejection, ``line`` is the 1-based line
    number and ``col`` is the **0-based code-point column** reported by the
    CPython exception. CPython's ``SyntaxError.offset`` is a *1-based*
    column, so it is normalized with ``col = offset - 1`` when
    ``offset >= 1``; an ``offset`` of ``0`` (a position before the first
    character of its line) and a missing ``offset`` both yield
    ``col=None``. Errors CPython cannot locate (e.g. null-byte source)
    report ``line=None, col=None``. This is the same coordinate system M1's
    :class:`~patchwork.m1_graph.graph.Span` and LibCST's ``PositionProvider``
    use (1-based line / 0-based code-point column).

    Args:
        text: The full candidate module source to validate.
        filename: Diagnostic name for the rejection message (default
            ``"<candidate>"``); no file is read or written.

    Returns:
        :class:`GateVerdict` with ``rejected=True`` plus the first
        diagnostic line (and 1-based ``line`` / 0-based ``col`` when
        available) for any of :class:`SyntaxError`,
        :class:`IndentationError`, or :class:`ValueError` (the last catches
        CPython's ``source code string cannot contain null bytes``), or
        ``GateVerdict(rejected=False)`` when the candidate is valid Python.
    """

    class GateError(Exception):
        """Internal carrier so one try-block covers both CPython steps."""

        def __init__(self, reason: str, line: int | None, col: int | None) -> None:
            super().__init__(reason)
            self.reason = reason
            self.line = line
            self.col = col

    def _extract(exc: BaseException) -> GateError:
        lineno = getattr(exc, "lineno", None)
        offset = getattr(exc, "offset", None)
        line: int | None = lineno if isinstance(lineno, int) else None
        col: int | None = offset - 1 if isinstance(offset, int) and offset >= 1 else None
        return GateError(_first_diagnostic_line(str(exc)), line, col)

    try:
        ast.parse(text, filename=filename)
        compile(text, filename, "exec")
    except (SyntaxError, IndentationError, ValueError, RecursionError) as exc:
        err = _extract(exc)
        location = "" if err.line is None else f" (line {err.line})"
        reason = f"{filename}: {err.reason}{location}"
        return GateVerdict(rejected=True, reason=reason, line=err.line, col=err.col)
    return GateVerdict(rejected=False)
