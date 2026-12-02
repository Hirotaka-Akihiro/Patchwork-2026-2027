"""Comprehensive discriminating tests for CodeStruct Algorithms 1 & 2 (``codestruct``).

Covers: path-containment guard, escape-hatch line ranges, directory listings,
the exact 10,000-char threshold boundary, non-Python files, every selector
priority tier, ambiguous/missing selectors, all three ``editCode`` operations
with nested/decorated classes & methods, indentation normalization, syntax
rejection proving the file is untouched on disk, dry-run mode, BOM/CRLF
preservation, and real files from ``src/patchwork/``.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from patchwork.m3_editing import (
    CODESTRUCT_THRESHOLD_CHARS,
    CodeStructResult,
    edit_code,
    read_code,
)

REPO_ROOT = Path(__file__).resolve().parents[2] / "src" / "patchwork"

SAMPLE = '''"""Sample module."""

import os
from dataclasses import dataclass


@decorator_a
class Outer:
    value = 10

    @decorator_b
    def get_user_file(self):
        return "u"

    def helper(self):
        if self.value:
            return True
        return False


def top_level():
    # top-level function
    print("hello")
    return 42
'''


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "sample.py").write_text(SAMPLE, encoding="utf-8")
    (root / "pkg" / "data.txt").write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
    return root


def test_result_is_dataclass_with_to_dict(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py")
    assert isinstance(r, CodeStructResult)
    d = r.to_dict()
    assert d["tool"] == "readCode" and d["ok"] is True
    assert d["diff"] == ""


# ---------------------------------------------------------------------------
# Algorithm 1: readCode
# ---------------------------------------------------------------------------


def test_read_small_python_file_returns_full_numbered_content(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py")
    assert r.ok
    assert "Contents of pkg/sample.py (lines 1-24 of 24):" in r.output
    assert "     1\t" in r.output
    assert "    24\t    return 42" in r.output


def test_read_empty_file(repo: Path) -> None:
    (repo / "empty.py").write_text("", encoding="utf-8")
    r = read_code(repo, "pkg/../empty.py")  # '..' that stays inside the root
    assert r.ok
    assert "empty file" in r.output


def test_read_escape_hatch_line_range(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py", start_line=8, end_line=10)
    assert r.ok
    assert "lines 8-10 of 24" in r.output
    assert "     8\t" in r.output
    assert "    10\t" in r.output
    assert "    11\t" not in r.output  # inclusive end boundary


def test_read_line_range_clamps_out_of_bounds(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py", start_line=21, end_line=999)
    assert r.ok
    assert "lines 21-24 of 24" in r.output
    # start_line only: reads to end
    r2 = read_code(repo, "pkg/sample.py", start_line=1)
    assert r2.ok and "lines 1-24 of 24" in r2.output


def test_read_directory_listing_sorted_with_trailing_slash(repo: Path) -> None:
    (repo / "pkg" / "inner").mkdir()
    (repo / "pkg" / "inner" / "z.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "pkg" / ".hidden_dir").mkdir()
    (repo / "pkg" / ".hidden_file").write_text("x\n", encoding="utf-8")
    r = read_code(repo, "pkg")
    assert r.ok
    assert "Directory listing for pkg:" in r.output
    lines = r.output.splitlines()
    assert lines[1] == "data.txt"
    assert lines[2] == "inner/"
    assert lines[3] == "sample.py"
    assert not any(".hidden" in ln for ln in lines)


def test_read_empty_directory(repo: Path) -> None:
    (repo / "blank").mkdir()
    r = read_code(repo, "blank")
    assert r.ok and "(empty directory)" in r.output


def test_read_path_escape_rejected(repo: Path) -> None:
    (repo / "secret.py").write_text("top = 1\n", encoding="utf-8")
    r = read_code(repo, "../outside/evil.py")
    assert not r.ok
    assert r.error_kind == "invalid_path"
    assert "escapes the repo root" in r.output


def test_read_absolute_path_escape_rejected(tmp_path: Path) -> None:
    r = read_code(tmp_path, "/etc/passwd")
    assert not r.ok and r.error_kind == "invalid_path"
    # Absolute path inside the repo is allowed.
    inside = tmp_path / "data.txt"
    inside.write_text("alpha\n", encoding="utf-8")
    r2 = read_code(tmp_path, inside.as_posix())
    assert r2.ok and "alpha" in r2.output


def test_read_nonexistent_path(repo: Path) -> None:
    r = read_code(repo, "nope/missing.py")
    assert not r.ok and r.error_kind == "not_found"


def test_read_non_python_file_numbered_truncated(repo: Path) -> None:
    (repo / "big.txt").write_text("".join(f"line{i}\n" for i in range(400)), encoding="utf-8")
    r = read_code(repo, "big.txt")
    assert r.ok
    assert "lines 1-300 of 400" in r.output
    assert r.output.endswith("... [truncated]")


def test_read_large_python_file_structural_summary(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    line = "v = 123\n"  # fixed 8 chars
    # Just under the 10,000-char threshold -> full content.
    small = line * 1_249  # 9_992 chars
    (root / "small.py").write_text(small, encoding="utf-8", newline="\n")
    assert len(small) == CODESTRUCT_THRESHOLD_CHARS - 8
    r_small = read_code(root, "small.py")
    assert "lines 1-1249 of 1249" in r_small.output

    # Exactly at the 10,000-char threshold -> structural summary.
    big = line * 1_250  # exactly 10_000 chars
    (root / "big.py").write_text(big, encoding="utf-8")
    assert len(big) == CODESTRUCT_THRESHOLD_CHARS
    r_big = read_code(root, "big.py")
    assert "structural summary" in r_big.output
    assert "  v(function" not in r_big.output  # summary, not full content

    # Custom threshold is honored.
    r_custom = read_code(root, "small.py", threshold_chars=100)
    assert "structural summary" in r_custom.output


def test_read_large_python_summary_contains_scoped_names_and_spans(repo: Path) -> None:
    # Force the summary branch with a small custom threshold.
    r = read_code(repo, "pkg/sample.py", threshold_chars=50)
    assert r.ok
    assert "structural summary" in r.output
    assert "Outer(value" in r.output or "Outer" in r.output
    assert "Outer.get_user_file" in r.output
    assert "Outer.helper" in r.output
    assert "top_level" in r.output
    assert "Outer.value" in r.output  # class attribute
    # Decorator-inclusive line range for get_user_file (decorator on line 11, def on 12).
    assert re.search(r"Outer\.get_user_file[^\n]*L11-L13", r.output)


def test_read_selector_exact_qualified(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py", selector="Outer.get_user_file", threshold_chars=50)
    assert r.ok
    assert "Found Outer.get_user_file in pkg/sample.py (lines 11-13):" in r.output
    assert "    11\t    @decorator_b" in r.output  # decorators included
    assert "    12\t    def get_user_file(self):" in r.output


def test_read_selector_exact_leaf(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py", selector="top_level", threshold_chars=50)
    assert r.ok
    assert "Found top_level in pkg/sample.py (lines 21-24):" in r.output


def test_read_selector_case_insensitive(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py", selector="top_LEVEL", threshold_chars=50)
    assert r.ok
    assert "Found top_level" in r.output


def test_read_selector_acronym(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py", selector="guf", threshold_chars=50)
    assert r.ok
    assert "Found Outer.get_user_file" in r.output


def test_read_selector_prefix(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py", selector="hel", threshold_chars=50)
    assert r.ok
    assert "Found Outer.helper" in r.output


def test_read_selector_not_found_lists_available(repo: Path) -> None:
    r = read_code(repo, "pkg/sample.py", selector="does_not_exist", threshold_chars=50)
    assert not r.ok
    assert r.error_kind == "selector_not_found"
    assert "Selector not found: 'does_not_exist'" in r.output
    assert "  Outer.get_user_file" in r.output
    assert "  top_level" in r.output


def test_read_selector_nested_class_scoping(repo: Path) -> None:
    (repo / "pkg" / "nested.py").write_text(
        "\n".join(
            [
                "class A:",
                "    class B:",
                "        def inner(self):",
                "            return 1",
                "",
                "    def outer_method(self):",
                "        return 2",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    # Exact qualified picks the deeply-scoped name (nested class scoping).
    r = read_code(repo, "pkg/nested.py", selector="A.B.inner", threshold_chars=50)
    assert r.ok
    assert "Found A.B.inner in pkg/nested.py (lines 3-4):" in r.output
    assert "     3\t        def inner(self):" in r.output
    # The nested class itself is addressable as A.B (ends at its last member).
    r2 = read_code(repo, "pkg/nested.py", selector="A.B", threshold_chars=50)
    assert r2.ok and "Found A.B in pkg/nested.py (lines 2-4):" in r2.output


# ---------------------------------------------------------------------------
# Algorithm 2: editCode
# ---------------------------------------------------------------------------


def test_edit_invalid_operation_rejected(repo: Path) -> None:
    for op in ("delete", "append", "create", "patch", ""):
        r = edit_code(repo, "pkg/sample.py", op, selector="top_level")
        assert not r.ok
        assert r.error_kind == "invalid_operation"
    assert "top_level" in (repo / "pkg" / "sample.py").read_text(encoding="utf-8")


def test_edit_missing_selector_rejected(repo: Path) -> None:
    r = edit_code(repo, "pkg/sample.py", "replace", selector="")
    assert not r.ok and r.error_kind == "invalid_args"


def test_edit_path_escape_rejected(repo: Path) -> None:
    r = edit_code(repo, "../escape.py", "replace", selector="x", code="x = 1")
    assert not r.ok and r.error_kind == "invalid_path"


def test_edit_non_python_file_is_parse_error(repo: Path) -> None:
    (repo / "pkg" / "notes.md").write_text("# title\nbody line\n", encoding="utf-8")
    r = edit_code(repo, "pkg/notes.md", "replace", selector="title", code="title")
    assert not r.ok and r.error_kind == "parse_error"


def test_edit_non_python_selector_falls_through_to_not_found(repo: Path) -> None:
    # A .txt file that happens to parse as Python: no units -> selector not found.
    r = edit_code(repo, "pkg/data.txt", "removal", selector="alpha")
    assert not r.ok and r.error_kind == "selector_not_found"
    assert "  (none)" in r.output
    assert (repo / "pkg" / "data.txt").read_text(encoding="utf-8") == "alpha\nbeta\ngamma\n"


def test_edit_selector_not_found(repo: Path) -> None:
    r = edit_code(repo, "pkg/sample.py", "removal", selector="nope")
    assert not r.ok
    assert r.error_kind == "selector_not_found"
    assert "Selector not found: 'nope'" in r.output
    assert "  Outer.get_user_file" in r.output


def test_edit_ambiguous_selector_lists_candidates(repo: Path) -> None:
    (repo / "pkg" / "ambig.py").write_text(
        "def alpha():\n    return 1\n\ndef alpha():\n    return 2\n",
        encoding="utf-8",
    )
    original = (repo / "pkg" / "ambig.py").read_bytes()
    r = edit_code(repo, "pkg/ambig.py", "removal", selector="alpha")
    assert not r.ok
    assert r.error_kind == "ambiguous_selector"
    assert "Ambiguous selector: 'alpha' matches:" in r.output
    assert "  alpha" in r.output
    assert (repo / "pkg" / "ambig.py").read_bytes() == original  # untouched


def test_edit_replace_method_preserves_decorators_when_replacement_has_none(repo: Path) -> None:
    r = edit_code(
        repo,
        "pkg/sample.py",
        "replace",
        selector="Outer.get_user_file",
        code="def get_user_file(self):\n    return 'replaced'",
    )
    assert r.ok and r.applied and r.changed
    text = (repo / "pkg" / "sample.py").read_text(encoding="utf-8")
    assert "@decorator_b" in text  # preserved
    assert "return 'replaced'" in text
    assert 'return "u"' not in text
    assert r.diff.startswith("--- a/pkg/sample.py")
    # File remains valid Python.

    ast.parse(text)


def test_edit_replace_with_decorators_replaces_decorator_lines(repo: Path) -> None:
    r = edit_code(
        repo,
        "pkg/sample.py",
        "replace",
        selector="get_user_file",
        code="@new_decorator\ndef get_user_file(self):\n    return 'x'",
    )
    assert r.ok and r.applied
    text = (repo / "pkg" / "sample.py").read_text(encoding="utf-8")
    assert "@decorator_b" not in text  # replaced
    assert "@new_decorator" in text
    assert text.count("def get_user_file") == 1


def test_edit_replace_indentation_pre_indented_input_is_normalized(repo: Path) -> None:
    (repo / "pkg" / "indent.py").write_text(
        "class Box:\n    def inner(self):\n        return 1\n",
        encoding="utf-8",
    )
    # Incoming code pre-indented 8 spaces (deeper than the 4-space target).
    r = edit_code(
        repo,
        "pkg/indent.py",
        "replace",
        selector="Box.inner",
        code="        def inner(self):\n            return 99",
    )
    assert r.ok and r.applied
    text = (repo / "pkg" / "indent.py").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert lines[1] == "    def inner(self):"
    assert lines[2] == "        return 99"


def test_edit_insert_at_same_indentation_with_blank_line_separation(repo: Path) -> None:
    before = (repo / "pkg" / "sample.py").read_text(encoding="utf-8")
    r = edit_code(
        repo,
        "pkg/sample.py",
        "insert",
        selector="top_level",
        code="def extra():\n    return 7",
    )
    assert r.ok and r.applied
    text = (repo / "pkg" / "sample.py").read_text(encoding="utf-8")
    lines = text.splitlines()
    # InsertAfter places the new code immediately after the target's last line
    # (the return inside top_level), at the target's own indentation, with a
    # single blank-line separator.
    i = next(i for i, ln in enumerate(lines) if ln == "    return 42")
    assert lines[i + 1] == ""  # blank-line separation
    assert lines[i + 2] == "def extra():"
    assert lines[i + 3] == "    return 7"
    assert before != text  # file actually changed
    # Structure stays valid Python.
    ast.parse(text)


def test_edit_insert_inside_class_gets_class_indentation(repo: Path) -> None:
    (repo / "pkg" / "cls.py").write_text(
        "class C:\n    def a(self):\n        return 1\n    def b(self):\n        return 2\n",
        encoding="utf-8",
    )
    r = edit_code(repo, "pkg/cls.py", "insert", selector="C.a", code="def z(self):\n    return 5")
    assert r.ok and r.applied
    lines = (repo / "pkg" / "cls.py").read_text(encoding="utf-8").splitlines()
    assert lines[1] == "    def a(self):"
    assert lines[3] == ""  # blank-line separation
    assert lines[4] == "    def z(self):"
    assert lines[5] == "        return 5"


def test_edit_remove_span_including_decorators(repo: Path) -> None:
    (repo / "pkg" / "rm.py").write_text(
        "@deco\ndef gone():\n    return 1\n\ndef keeper():\n    return 2\n",
        encoding="utf-8",
    )
    r = edit_code(repo, "pkg/rm.py", "removal", selector="gone")
    assert r.ok and r.applied
    text = (repo / "pkg" / "rm.py").read_text(encoding="utf-8")
    assert "gone" not in text and "@deco" not in text
    assert "def keeper():" in text

    ast.parse(text)


def test_edit_remove_rejected_when_it_breaks_syntax_file_untouched(repo: Path) -> None:
    (repo / "pkg" / "sole.py").write_text(
        "class K:\n    x: int\n\ndef g():\n    pass\n", encoding="utf-8"
    )
    original = (repo / "pkg" / "sole.py").read_bytes()
    # Removing the sole member of a class leaves a bodyless `class K:`.
    r = edit_code(repo, "pkg/sole.py", "removal", selector="K.x")
    assert not r.ok
    assert r.error_kind == "invalid_syntax"
    assert r.gate_rejected
    assert r.output.startswith("Invalid syntax:")
    # The file on disk must be byte-identical (never written).
    assert (repo / "pkg" / "sole.py").read_bytes() == original


def test_edit_invalid_syntax_rejected_file_untouched(repo: Path) -> None:
    (repo / "pkg" / "broken.py").write_text("def ok():\n    return 1\n", encoding="utf-8")
    original = (repo / "pkg" / "broken.py").read_bytes()
    r = edit_code(
        repo,
        "pkg/broken.py",
        "replace",
        selector="ok",
        code="def ok(:\n    return 1",  # syntax error
    )
    assert not r.ok
    assert r.error_kind == "invalid_syntax"
    assert r.gate_rejected
    assert r.output.startswith("Invalid syntax:")
    assert (repo / "pkg" / "broken.py").read_bytes() == original


def test_edit_dry_run_does_not_write(repo: Path) -> None:
    original = (repo / "pkg" / "sample.py").read_bytes()
    r = edit_code(
        repo,
        "pkg/sample.py",
        "replace",
        selector="top_level",
        code="def top_level():\n    return -1",
        write=False,
    )
    assert r.ok and r.applied is False and r.changed is False
    assert "dry run" in r.output
    assert r.diff  # diff is still returned
    assert (repo / "pkg" / "sample.py").read_bytes() == original


def test_edit_preserves_crlf_and_bom(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    src = "def f():\r\n    return 1\r\n\r\ndef g():\r\n    return 2\r\n"
    (root / "m.py").write_bytes(b"\xef\xbb\xbf" + src.encode("utf-8"))
    r = edit_code(root, "m.py", "replace", selector="g", code="def g():\n    return 99")
    assert r.ok and r.applied
    out = (root / "m.py").read_bytes()
    assert out.startswith(b"\xef\xbb\xbf")  # BOM preserved
    assert b"\r\n" in out  # CRLF preserved
    assert b"return 99" in out

    ast.parse(out[3:].decode("utf-8"))


def test_edit_code_property_graph_relevant_path_repo_file(tmp_path: Path) -> None:
    """Real-file smoke: read+edit a genuine module from src/patchwork."""
    real = REPO_ROOT / "m3_editing" / "compile_gate.py"
    assert real.exists()
    src = real.read_text(encoding="utf-8")

    root = tmp_path / "repo"
    root.mkdir()
    (root / "compile_gate.py").write_text(src, encoding="utf-8")

    # Algorithm 1 on a real file (small -> full numbered content).
    r = read_code(root, "compile_gate.py")
    assert r.ok and "def compile_gate" in r.output

    # Selector on the real file using a small custom threshold.
    r2 = read_code(root, "compile_gate.py", selector="compile_gate", threshold_chars=50)
    assert r2.ok
    assert "Found compile_gate in compile_gate.py" in r2.output
    # Case-insensitive tier: GateVerdict is a module-level class in the real file.
    r2b = read_code(root, "compile_gate.py", selector="GATEVERDICT", threshold_chars=50)
    assert r2b.ok and "Found GateVerdict in compile_gate.py" in r2b.output

    # Algorithm 2: replace a real top-level class, confirm the diff mentions it.
    r3 = edit_code(
        root,
        "compile_gate.py",
        "replace",
        selector="GateVerdict",
        code="@dataclass(frozen=True)\nclass GateVerdict:\n    rejected: bool\n",
    )
    assert r3.ok and r3.applied
    assert "GateVerdict" in r3.diff

    ast.parse((root / "compile_gate.py").read_text(encoding="utf-8"))
