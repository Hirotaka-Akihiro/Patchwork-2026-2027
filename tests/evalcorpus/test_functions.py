"""Tests for structural gold-function label extraction (E3).

``hunk_pre_ranges`` derives per-hunk pre-image line intervals from a unidiff
``PatchedFile``; ``extract_gold_functions`` intersects those intervals with
M1-parsed function spans and returns the gold function node ids in M1's
``path#qualname`` format.

All test sources are synthetic (no corpus, no network, no base-repo fetch).
"""

from __future__ import annotations

import pytest
from unidiff.patch import PatchSet

from patchwork.evalcorpus.functions import extract_gold_functions, hunk_pre_ranges
from patchwork.m1_graph.builder import ParseError

MOD = "pkg/mod.py"


def _patched_file(patch_text: str):
    """Return the single PatchedFile of a one-file unified diff."""
    files = list(PatchSet(patch_text))
    assert len(files) == 1
    return files[0]


# --- hunk_pre_ranges --------------------------------------------------------


def test_pre_ranges_modified_hunk() -> None:
    """A modified hunk ``@@ -5,3 +8,3 @@`` -> interval (5, 7) (1-based inclusive)."""
    pf = _patched_file(f"--- a/{MOD}\n+++ b/{MOD}\n@@ -5,3 +8,3 @@\n a\n- b\n+ B\n c\n")
    assert hunk_pre_ranges(pf) == ((5, 7),)


def test_pre_ranges_insertion_attaches_to_preceding_line() -> None:
    """A pure insertion (``source_len == 0``) at ``source_start`` attaches to the
    single line *before* the insertion point: ``source_start - 1`` (1-based)."""
    pf = _patched_file(f"--- a/{MOD}\n+++ b/{MOD}\n@@ -2,0 +3,1 @@\n+ inserted\n")
    # source_start = 2, source_len = 0 -> pre-image line is 2 itself (the line
    # immediately before the insertion point, which is line 2 in the 1-based
    # pre-image numbering that unidiff uses for ``@@ -START,LEN @@``).
    assert hunk_pre_ranges(pf) == ((2, 2),)


def test_pre_ranges_top_insertion_skipped() -> None:
    """An insertion at file top (``@@ -0,0 +1,N @@``) has no preceding line and
    is skipped."""
    pf = _patched_file(f"--- a/{MOD}\n+++ b/{MOD}\n@@ -0,0 +1,1 @@\n+ top\n")
    assert hunk_pre_ranges(pf) == ()


def test_pre_ranges_multiple_hunks() -> None:
    """Multiple hunks yield one interval per hunk, in hunk order."""
    pf = _patched_file(
        f"--- a/{MOD}\n+++ b/{MOD}\n@@ -1,1 +1,1 @@\n-a\n+b\n@@ -10,1 +10,1 @@\n-c\n+d\n"
    )
    # first hunk: start 1 len 1 -> (1,1); second hunk: start 10 len 1 -> (10,10)
    assert hunk_pre_ranges(pf) == ((1, 1), (10, 10))


def test_pre_ranges_mixed_insertion_and_modified() -> None:
    """Insertions attach to the preceding line; modified hunks span their range."""
    pf = _patched_file(
        f"--- a/{MOD}\n+++ b/{MOD}\n@@ -2,0 +3,1 @@\n+ ins\n@@ -5,2 +7,2 @@\n a\n- b\n+ B\n c\n"
    )
    # first: source_start=2,len=0 -> (2,2); second: start=5,len=2 -> (5,6)
    assert hunk_pre_ranges(pf) == ((2, 2), (5, 6))


# --- extract_gold_functions -------------------------------------------------


def test_hunk_inside_one_of_two_functions_labels_only_that_one() -> None:
    src = "def first():\n    return 1\n\n\ndef second():\n    return 2\n"
    # hunk starts at line 5 (`def second():`) and its second pre-image line is
    # 6 (`    return 2`), both inside `second`; `first` (lines 1-2) is untouched
    pf = _patched_file(
        f"--- a/{MOD}\n+++ b/{MOD}\n@@ -5,2 +5,2 @@\n def second():\n-    return 2\n+    return 3\n"
    )
    assert extract_gold_functions(src, hunk_pre_ranges(pf), MOD) == (f"{MOD}#second",)


def test_nested_class_method_uses_m1_qualname() -> None:
    src = "class Outer:\n    def greet(self):\n        return 'hi'\n\ndef top():\n    return 1\n"
    # modify the method body (line 3)
    pf = _patched_file(
        f"--- a/{MOD}\n"
        f"+++ b/{MOD}\n"
        f"@@ -2,2 +2,2 @@\n"
        f"     def greet(self):\n"
        f"-        return 'hi'\n"
        f"+        return 'hey'\n"
    )
    assert extract_gold_functions(src, hunk_pre_ranges(pf), MOD) == (f"{MOD}#Outer.greet",)


def test_insertion_inside_function_body_attaches_to_containing_function() -> None:
    src = "def body():\n    a = 1\n    return a\n"
    # insert a line after line 2 (source_start=2, len=0) -> pre-image line 2,
    # which is inside `body` (span lines 1-3).
    pf = _patched_file(f"--- a/{MOD}\n+++ b/{MOD}\n@@ -2,0 +3,1 @@\n+    b = 2\n")
    assert extract_gold_functions(src, hunk_pre_ranges(pf), MOD) == (f"{MOD}#body",)


def test_top_level_insertion_between_functions_labels_nothing() -> None:
    src = "def first():\n    return 1\n\ndef second():\n    return 2\n"
    # line 3 is a blank line between the two functions; an insertion after it
    # (source_start=3, len=0) attaches to line 3, which is inside no function.
    pf = _patched_file(f"--- a/{MOD}\n+++ b/{MOD}\n@@ -3,0 +4,1 @@\n+ x = 0\n")
    assert extract_gold_functions(src, hunk_pre_ranges(pf), MOD) == ()


def test_insertion_at_file_top_is_skipped_and_labels_nothing() -> None:
    src = "def first():\n    return 1\n"
    # insertion at the very top: no preceding line -> hunk skipped -> no labels
    pf = _patched_file(f"--- a/{MOD}\n+++ b/{MOD}\n@@ -0,0 +1,1 @@\n+ import sys\n")
    assert hunk_pre_ranges(pf) == ()
    assert extract_gold_functions(src, hunk_pre_ranges(pf), MOD) == ()


def test_decorator_span_convention_matches_m1() -> None:
    """M1 excludes decorators from the function span: the span starts at the
    ``def`` line, not the ``@`` line.

    Convention (verified against ``m1_graph.builder``): for
    ``@dec`` / ``def f():`` on lines 1-2, M1's function node span is lines 2-3
    (``def`` line through body end). A hunk touching the ``@dec`` line (line 1)
    therefore does *not* intersect the function span and labels nothing; a hunk
    touching the body (line 3) does.
    """
    src = "@dec\ndef decorated():\n    return 1\n"
    # modify the decorator line (line 1) -> outside the function span (2-3)
    pf_dec = _patched_file(f"--- a/{MOD}\n+++ b/{MOD}\n@@ -1,1 +1,1 @@\n-@dec\n+@other\n")
    assert extract_gold_functions(src, hunk_pre_ranges(pf_dec), MOD) == ()

    # modify the body (line 3) -> inside the span (2-3) -> labeled
    pf_body = _patched_file(
        f"--- a/{MOD}\n+++ b/{MOD}\n@@ -3,1 +3,1 @@\n-    return 1\n+    return 2\n"
    )
    assert extract_gold_functions(src, hunk_pre_ranges(pf_body), MOD) == (f"{MOD}#decorated",)


def test_range_beyond_eof_is_clipped_not_crashed() -> None:
    src = "def f():\n    return 1\n"
    # a hunk claiming to modify lines 10-20, well past the 2-line file.
    pf = _patched_file(
        f"--- a/{MOD}\n"
        f"+++ b/{MOD}\n"
        f"@@ -10,11 +10,11 @@\n"
        f" a\n b\n c\n d\n e\n f\n g\n h\n i\n j\n k\n"
    )
    # No function spans line >= 3, so nothing is labeled; and it must not raise.
    assert extract_gold_functions(src, hunk_pre_ranges(pf), MOD) == ()


def test_unparseable_source_raises() -> None:
    src = "def broken(:\n    pass\n"
    pf = _patched_file(
        f"--- a/{MOD}\n+++ b/{MOD}\n@@ -1,1 +1,1 @@\n-def broken(:\n+def broken():\n"
    )
    with pytest.raises(ParseError):
        extract_gold_functions(src, hunk_pre_ranges(pf), MOD)


def test_empty_ranges_returns_empty_tuple() -> None:
    src = "def f():\n    return 1\n"
    assert extract_gold_functions(src, (), MOD) == ()


def test_multiple_hunks_same_file_union() -> None:
    src = "def first():\n    return 1\n\ndef second():\n    return 2\n"
    # two hunks, each inside a different function -> both labeled, sorted
    # (`first` body is line 2, `second` body is line 5)
    pf = _patched_file(
        f"--- a/{MOD}\n"
        f"+++ b/{MOD}\n"
        f"@@ -2,1 +2,1 @@\n-    return 1\n+    return 11\n"
        f"@@ -5,1 +5,1 @@\n-    return 2\n+    return 22\n"
    )
    result = extract_gold_functions(src, hunk_pre_ranges(pf), MOD)
    assert result == (f"{MOD}#first", f"{MOD}#second")


def test_output_is_sorted_and_deterministic() -> None:
    src = "def zeta():\n    return 1\n\ndef alpha():\n    return 2\n"
    # one hunk touching both functions' bodies via a wide range
    pf = _patched_file(
        f"--- a/{MOD}\n"
        f"+++ b/{MOD}\n"
        f"@@ -1,5 +1,5 @@\n"
        f" def zeta():\n  return 1\n \n def alpha():\n"
        f"- return 2\n+ return 22\n"
    )
    result = extract_gold_functions(src, hunk_pre_ranges(pf), MOD)
    # sorted by node id: alpha < zeta
    assert result == (f"{MOD}#alpha", f"{MOD}#zeta")
    assert result == tuple(sorted(result))
    # determinism: repeated calls give identical results
    assert extract_gold_functions(src, hunk_pre_ranges(pf), MOD) == result
