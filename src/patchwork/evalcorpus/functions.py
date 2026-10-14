"""Structural gold-function label extraction (E3).

Implements the pre-registered *Labels* gold-function-set contract
(``docs/eval/preregistration-swebench-pro.md``): functions and methods modified
or added by the gold patch, extracted **structurally** (tree-sitter parse of
the base source) — name grep is not a permitted method.

The two public functions are a pure library for now:

* :func:`hunk_pre_ranges` — per-hunk *pre-image* line intervals from a unidiff
  ``PatchedFile`` (the lines that existed before the patch).
* :func:`extract_gold_functions` — the sorted tuple of M1 function node ids
  whose spans intersect any pre-image interval.

Labels are emitted in **M1's node-id format** (``path#qualname``) so the M2
function-level metrics can match retrieval output against them directly. Wiring
into the label pipeline (``labels.py``) happens in E4 once base sources exist;
this module does not touch the graph build or any disk I/O.

Pre-image convention (documented per the pre-registration): a function is gold
iff its span intersects any pre-image interval. A modified hunk covers its
``source_len`` pre-image lines; a pure insertion (``source_len == 0``) has no
pre-image lines of its own, so it attaches to the *single line before* the
insertion point (the line the inserted text follows), making the enclosing
function of that line gold. An insertion at the very top of the file
(``source_start == 0``) has no preceding line and the hunk is skipped.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..m1_graph import parse_functions

if TYPE_CHECKING:
    from unidiff.patch import PatchedFile

__all__ = [
    "extract_gold_functions",
    "hunk_pre_ranges",
]


def hunk_pre_ranges(patched_file: PatchedFile) -> tuple[tuple[int, int], ...]:
    """Per-hunk pre-image (source-side) line intervals of a parsed patch file.

    For each hunk the pre-image interval is
    ``(source_start, source_start + source_len - 1)`` — 1-based, inclusive —
    matching the line convention of M1 spans.

    Pure insertions (``source_len == 0``) have no pre-image lines of their own,
    so they attach to the single line *before* the insertion point:
    ``(source_start, source_start)`` when ``source_start >= 1``. A pure
    insertion at the very top of the file (``source_start == 0``) has no
    preceding line and the hunk is **skipped** (documented convention).

    Returns a tuple of ``(start, end)`` intervals in hunk order. An empty
    ``PatchedFile`` (no hunks) yields an empty tuple.
    """
    ranges: list[tuple[int, int]] = []
    for hunk in patched_file:
        start = hunk.source_start
        length = hunk.source_length
        if length == 0:
            # Pure insertion: attach to the line immediately before the
            # insertion point. No preceding line exists at file top.
            if start >= 1:
                ranges.append((start, start))
            continue
        ranges.append((start, start + length - 1))
    return tuple(ranges)


def extract_gold_functions(
    base_source: str,
    pre_ranges: tuple[tuple[int, int], ...],
    module_path: str,
) -> tuple[str, ...]:
    """Function node ids (M1 format) whose spans intersect any pre-image range.

    ``base_source`` is parsed with M1's front-end (:func:`parse_functions`) so
    the returned ids are byte-identical to the function nodes of a graph built
    from the same source. ``module_path`` is the repo-relative path that forms
    the node-id prefix (``path#qualname``).

    A function is gold iff its 1-based span ``[start_line, end_line]``
    intersects any ``[start, end]`` pre-image interval (``a_start <= b_end and
    b_start <= a_end``). Intervals are clipped to the source's line count:
    ``end`` never exceeds the number of lines, so ranges that run past EOF do
    not raise or match spurious lines.

    Returns a **sorted** tuple of node ids (deterministic). An empty
    ``pre_ranges`` returns an empty tuple. A source that fails to parse raises
    :class:`ParseError` — the caller converts that into an exclusion entry;
    this function never silently returns empty on a parse failure.
    """
    if not pre_ranges:
        return ()

    # ``parse_functions`` raises ``ParseError`` on an unparseable source; let
    # it propagate (the caller ledgers it as an exclusion).
    func_spans = parse_functions(module_path, base_source)

    # Clip each pre-image interval's upper bound to the source's last line so
    # a range running past EOF matches nothing spurious and cannot crash.
    n_lines = len(base_source.splitlines())
    clipped = [(s, min(e, n_lines)) for s, e in pre_ranges]

    hits: set[str] = set()
    for node_id, start, end in func_spans:
        for r_start, r_end in clipped:
            # standard inclusive interval intersection
            if start <= r_end and r_start <= end:
                hits.add(node_id)
                break
    return tuple(sorted(hits))
