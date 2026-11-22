"""Tests for M3's structure-backed ``str_replace_editor`` interface (``editor.py``)."""

from __future__ import annotations

from pathlib import Path

import pytest

from patchwork.cli import app
from patchwork.m3_editing import execute_editor_command

# ---------------------------------------------------------------------------
# Shared fixtures for the invisible CodeStruct view / boundary behavior.
# ---------------------------------------------------------------------------


# 401 lines with a small definition set so the structural outline stays well
# under its own 300-line cap and the ``> 400`` threshold is the only factor.
def _big_file(total: int, defs: int = 2) -> str:
    lines = ["import os", "from pathlib import Path", ""]
    i = 0
    while len(lines) < total:
        if i < defs:
            lines.append(f"def fn{i:03d}():")
            lines.append(f"    return {i}")
            i += 1
        else:
            lines.append(f"# pad {len(lines)}")
    return "\n".join(lines[:total]) + "\n"


def _node_only_file(total: int) -> str:
    return "".join(f"x{i:04d} = {i}\n" for i in range(total))


def _syntax_error_file(total: int) -> str:
    # Valid definitions up front, a broken ``def`` on the very last line.
    lines = ["def good():", "    return 1", ""]
    while len(lines) < total - 1:
        lines.append("# pad")
    lines.append("def broken(:")
    return "\n".join(lines[:total]) + "\n"


def _big_class_src() -> str:
    # class Big spans the whole 423-line file; its method ``inner`` spans
    # lines 400-421 (21 lines) and ``sibling`` is module-level after it.
    parts = ["class Big:"]
    parts += [f"    pad{i:03d} = {i}" for i in range(398)]
    parts += ["    def inner(self):"]
    parts += [f"        s{i:03d} = {i}" for i in range(20)]
    parts += ["", "def sibling():", "    return 42"]
    return "\n".join(parts) + "\n"


# ---------------------------------------------------------------------------
# Existing tests (unchanged).
# ---------------------------------------------------------------------------


def test_editor_view_file_ranges_directory_and_traversal(tmp_path: Path) -> None:
    sub = tmp_path / "pkg"
    sub.mkdir()
    target = sub / "mod.py"
    target.write_text("a = 1\nb = 2\nc = 3\n", encoding="utf-8")

    full = execute_editor_command(tmp_path, "view", "pkg/mod.py")
    assert full.ok is True
    assert "     1\ta = 1" in full.output
    assert "     3\tc = 3" in full.output

    ranged = execute_editor_command(tmp_path, "view", "pkg/mod.py", view_range=[2, -1])
    assert ranged.ok is True
    assert "     1\t" not in ranged.output
    assert "     2\tb = 2" in ranged.output
    assert "     3\tc = 3" in ranged.output

    listing = execute_editor_command(tmp_path, "view", ".")
    assert listing.ok is True
    assert "pkg/mod.py" in listing.output

    escape = execute_editor_command(tmp_path, "view", "../outside.py")
    assert escape.ok is False
    assert escape.error_kind == "invalid_args"


def test_editor_create_structured_rejects_invalid_python_without_writing(tmp_path: Path) -> None:
    bad = execute_editor_command(
        tmp_path,
        "create",
        "broken.py",
        mode="structured",
        file_text="def f(:\n    return 1\n",
    )
    assert bad.ok is False
    assert bad.gate_rejected is True
    assert bad.error_kind == "syntax_error"
    assert not (tmp_path / "broken.py").exists()

    good = execute_editor_command(
        tmp_path,
        "create",
        "good.py",
        mode="structured",
        file_text="def f():\n    return 1\n",
    )
    assert good.ok is True
    assert good.post_nodes == ("good.py#f",)
    assert (tmp_path / "good.py").read_text(encoding="utf-8") == "def f():\n    return 1\n"

    dup = execute_editor_command(
        tmp_path, "create", "good.py", mode="structured", file_text="x = 2\n"
    )
    assert dup.ok is False
    assert dup.error_kind == "already_exists"


def test_editor_str_replace_indentation_rescue_discriminates_modes(tmp_path: Path) -> None:
    src = (
        "class Calc:\n"
        "    def add(self, a: int, b: int) -> int:\n"
        "        total = a + b\n"
        "        return total\n"
    )
    f_lit = tmp_path / "lit.py"
    f_str = tmp_path / "str.py"
    f_lit.write_text(src, encoding="utf-8")
    f_str.write_text(src, encoding="utf-8")

    # Dedented old_str/new_str (off by 8 leading spaces vs file).
    old_block = "total = a + b\nreturn total"
    new_block = "total = a + b + 0\nreturn total"

    res_lit = execute_editor_command(
        tmp_path, "str_replace", "lit.py", mode="literal", old_str=old_block, new_str=new_block
    )
    assert res_lit.ok is False
    assert res_lit.error_kind == "target_not_found"
    assert f_lit.read_text(encoding="utf-8") == src

    res_str = execute_editor_command(
        tmp_path, "str_replace", "str.py", mode="structured", old_str=old_block, new_str=new_block
    )
    assert res_str.ok is True
    assert res_str.match_strategy == "indent_normalized"
    assert res_str.touched_nodes == ("str.py#Calc", "str.py#Calc.add")
    assert res_str.post_nodes == ("str.py#Calc", "str.py#Calc.add")
    assert "        total = a + b + 0\n        return total\n" in f_str.read_text(encoding="utf-8")


def test_editor_compile_gate_rejects_and_returns_context_snippet(tmp_path: Path) -> None:
    src = "def f(x: int) -> int:\n    return x + 1\n"
    target = tmp_path / "mod.py"
    target.write_bytes(b"\xef\xbb\xbf" + src.replace("\n", "\r\n").encode("utf-8"))
    orig_bytes = target.read_bytes()

    # Literal mode writes broken Python; structured mode rejects and preserves BOM + CRLF.
    rej = execute_editor_command(
        tmp_path,
        "str_replace",
        "mod.py",
        mode="structured",
        old_str="    return x + 1",
        new_str="    return x +",
    )
    assert rej.ok is False
    assert rej.gate_rejected is True
    assert rej.error_kind == "syntax_error"
    assert "^" in rej.output
    assert target.read_bytes() == orig_bytes

    ok = execute_editor_command(
        tmp_path,
        "str_replace",
        "mod.py",
        mode="structured",
        old_str="    return x + 1",
        new_str="    return x + 2",
    )
    assert ok.ok is True
    assert target.read_bytes() == b"\xef\xbb\xbfdef f(x: int) -> int:\r\n    return x + 2\r\n"


def test_editor_structural_guard_catches_sibling_scope_absorption(tmp_path: Path) -> None:
    # Syntactically valid edit that turns a class method header into col-0,
    # unindenting/re-scoping an untouched sibling method underneath if misplaced,
    # or dedenting a class body header so the following method leaves the class.
    src = (
        "class Box:\n"
        "    def first(self):\n"
        "        return 1\n"
        "\n"
        "    def second(self):\n"
        "        return 2\n"
    )
    target = tmp_path / "box.py"
    target.write_text(src, encoding="utf-8")

    # Replacing `class Box:` + `first` indent so `first` stays col-0 makes `second`
    # remain at col-4 -> IndentationError (caught by compile_gate). Instead, consider
    # wrapping/indenting inside a module where an unindented sibling gets absorbed:
    # e.g., replacing an indented helper inside `outer`? Even cleaner: moving
    # `def second` is NOT touched, while `def first` is replaced at col 0 AND
    # `def third` below is at col 0 vs inside `class Box` -> check parent shift:
    # `class Box` starts at line 1; if `class Box:` is removed/replaced with `if True:`,
    # `def second(self)` stays at col 4 -> shifts from `Box.second` to module-level!
    rej = execute_editor_command(
        tmp_path,
        "str_replace",
        "box.py",
        mode="structured",
        old_str="class Box:\n    def first(self):\n        return 1",
        new_str="if True:\n    def first(self):\n        return 1",
    )
    assert rej.ok is False
    assert rej.structural_rejected is True
    assert rej.error_kind == "structural_error"
    assert "second" in rej.output
    assert target.read_text(encoding="utf-8") == src


def test_editor_insert_and_ambiguous_errors(tmp_path: Path) -> None:
    target = tmp_path / "dup.py"
    target.write_text("x = 1\nx = 1\n", encoding="utf-8")

    amb = execute_editor_command(
        tmp_path,
        "str_replace",
        "dup.py",
        mode="structured",
        old_str="x = 1",
        new_str="x = 2",
    )
    assert amb.ok is False
    assert amb.error_kind == "ambiguous_target"
    assert "lines 1, 2" in amb.output

    ins_bad = execute_editor_command(
        tmp_path,
        "insert",
        "dup.py",
        mode="structured",
        insert_line=0,
        new_str="return 0",
    )
    assert ins_bad.ok is False
    assert ins_bad.gate_rejected is True

    ins_ok = execute_editor_command(
        tmp_path,
        "insert",
        "dup.py",
        mode="structured",
        insert_line=0,
        new_str="y = 0",
    )
    assert ins_ok.ok is True
    assert target.read_text(encoding="utf-8") == "y = 0\nx = 1\nx = 1\n"


def test_cli_m3_edit_command(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    f = tmp_path / "app.py"
    f.write_text("def f():\n    return 1\n", encoding="utf-8")
    rc = app(
        [
            "m3",
            "edit",
            "app.py",
            "--root",
            str(tmp_path),
            "--command",
            "str_replace",
            "--old-str",
            "    return 1",
            "--new-str",
            "    return 42",
        ]
    )
    assert rc == 0
    assert "Edited app.py." in capsys.readouterr().out
    assert f.read_text(encoding="utf-8") == "def f():\n    return 42\n"


# ---------------------------------------------------------------------------
# Plan A: structural outline for > 400-line Python views (Alg 1, R1/R2).
# ---------------------------------------------------------------------------


def test_view_structural_outline_threshold_400_vs_401(tmp_path: Path) -> None:
    # BVA at the 400-line threshold: <= 400 lines is a plain numbered view,
    # > 400 lines renders the structural outline (imports + signatures + ranges).
    f400 = tmp_path / "n400.py"
    f400.write_text(_big_file(400), encoding="utf-8")
    r400 = execute_editor_command(tmp_path, "view", "n400.py", mode="structured")
    assert r400.ok is True
    assert r400.view_summary_used is False
    assert r400.view_unit_expanded is False
    assert r400.output.startswith("Contents of n400.py (lines 1-400 of 400):")

    f401 = tmp_path / "n401.py"
    f401.write_text(_big_file(401), encoding="utf-8")
    r401 = execute_editor_command(tmp_path, "view", "n401.py", mode="structured")
    assert r401.ok is True
    assert r401.view_summary_used is True
    assert "structural outline of 401 lines" in r401.output
    # Outline lists imports and [start-end] ranges for each def.
    assert "     1\timport os" in r401.output
    assert "     2\tfrom pathlib import Path" in r401.output
    assert "[4-5] def fn000():" in r401.output
    assert "[6-7] def fn001():" in r401.output
    # The raw 401-line body is NOT dumped (only the compact outline).
    assert "pad 400" not in r401.output


def test_view_structural_outline_falls_back_on_syntax_error_or_no_defs(tmp_path: Path) -> None:
    # Syntax error: the outline builder yields no parseable definitions, so the
    # caller falls back to the standard 400-line clipped view (view_summary_used
    # stays False) and the result is still ok.
    fs = tmp_path / "s.py"
    fs.write_text(_syntax_error_file(405), encoding="utf-8")
    rs = execute_editor_command(tmp_path, "view", "s.py", mode="structured")
    assert rs.ok is True
    assert rs.view_summary_used is False
    assert rs.output.startswith("Contents of s.py (lines 1-400 of 405):")

    # Zero definitions (pure assignments): no defs to outline, so fall back.
    fz = tmp_path / "z.py"
    fz.write_text(_node_only_file(401), encoding="utf-8")
    rz = execute_editor_command(tmp_path, "view", "z.py", mode="structured")
    assert rz.ok is True
    assert rz.view_summary_used is False
    assert rz.output.startswith("Contents of z.py (lines 1-400 of 401):")


def test_view_structural_outline_respects_size_caps(tmp_path: Path) -> None:
    # A def-dense 410-line file whose outline exceeds the 300-line cap falls
    # back to the plain clipped view (no summary) rather than an oversized outline.
    dense = tmp_path / "dense.py"
    dense.write_text(_big_file(410, defs=150), encoding="utf-8")
    rd = execute_editor_command(tmp_path, "view", "dense.py", mode="structured")
    assert rd.ok is True
    assert rd.view_summary_used is False
    assert rd.output.startswith("Contents of dense.py (lines 1-400 of 410):")


def test_view_outline_only_in_structured_mode(tmp_path: Path) -> None:
    # literal mode never summarizes, even for a > 400-line Python file.
    f = tmp_path / "litbig.py"
    f.write_text(_big_file(401), encoding="utf-8")
    rl = execute_editor_command(tmp_path, "view", "litbig.py", mode="literal")
    assert rl.ok is True
    assert rl.view_summary_used is False
    assert rl.output.startswith("Contents of litbig.py (lines 1-400 of 401):")


# ---------------------------------------------------------------------------
# Plan B: ranged views snap outward to whole syntactic units (Alg 1, R3).
# ---------------------------------------------------------------------------


def test_view_snap_partial_range_to_full_def(tmp_path: Path) -> None:
    src = (
        "def alpha():\n"
        "    a = 1\n"
        "    b = 2\n"
        "    c = 3\n"
        "    d = 4\n"
        "    return a\n"
        "\n"
        "def beta():\n"
        "    return 9\n"
    )
    f = tmp_path / "snappy.py"
    f.write_text(src, encoding="utf-8")

    # [3, 4] cuts into `alpha` (lines 1-6) -> snaps outward to the full def.
    r = execute_editor_command(tmp_path, "view", "snappy.py", view_range=[3, 4], mode="structured")
    assert r.ok is True
    assert r.view_unit_expanded is True
    assert r.output.startswith("Contents of snappy.py (lines 1-6 of 9):")
    assert "     1\tdef alpha():" in r.output
    assert "     6\t    return a" in r.output

    # A range already spanning a complete unit is left unchanged (no expansion).
    r2 = execute_editor_command(tmp_path, "view", "snappy.py", view_range=[1, 6], mode="structured")
    assert r2.view_unit_expanded is False


def test_view_snap_big_class_to_inner_def(tmp_path: Path) -> None:
    f = tmp_path / "big.py"
    f.write_text(_big_class_src(), encoding="utf-8")

    # The 423-line `class Big` is > 400 lines, so it cannot be the snap target;
    # a range cutting into `inner` (lines 400-421) snaps to that inner def, not
    # the whole class.
    r = execute_editor_command(tmp_path, "view", "big.py", view_range=[401, 403], mode="structured")
    assert r.ok is True
    assert r.view_unit_expanded is True
    assert r.output.startswith("Contents of big.py (lines 400-420 of 423):")
    assert "    def inner(self):" in r.output


def test_view_snap_no_change_when_range_spans_multiple_units(tmp_path: Path) -> None:
    # A range that cuts across two sibling defs cannot be satisfied by a single
    # unit, so it is returned unchanged.
    src = "def a():\n    x = 1\ndef b():\n    y = 2\n"
    f = tmp_path / "cross.py"
    f.write_text(src, encoding="utf-8")
    r = execute_editor_command(tmp_path, "view", "cross.py", view_range=[2, 3], mode="structured")
    assert r.ok is True
    assert r.view_unit_expanded is False
    assert r.output.startswith("Contents of cross.py (lines 2-3 of 4):")


def test_view_snap_no_change_when_unit_is_too_large(tmp_path: Path) -> None:
    # A single def of > 400 lines cannot be a snap target, so the range is
    # returned unchanged.
    body = "def huge():\n" + "".join(f"    s{i:04d} = {i}\n" for i in range(405))
    big = tmp_path / "huge.py"
    big.write_text(body, encoding="utf-8")
    r = execute_editor_command(tmp_path, "view", "huge.py", view_range=[5, 10], mode="structured")
    assert r.ok is True
    assert r.view_unit_expanded is False
    assert r.output.startswith("Contents of huge.py (lines 5-10 of 406):")


def test_view_snap_never_applied_for_open_ended_range(tmp_path: Path) -> None:
    # view_range ending at -1 (open-ended) must never trigger unit expansion.
    src = "def a():\n    x = 1\n    y = 2\n"
    f = tmp_path / "openend.py"
    f.write_text(src, encoding="utf-8")
    r = execute_editor_command(
        tmp_path, "view", "openend.py", view_range=[2, -1], mode="structured"
    )
    assert r.ok is True
    assert r.view_unit_expanded is False


def test_view_snap_only_in_structured_mode(tmp_path: Path) -> None:
    # literal mode never expands a range, even when it cuts into a def.
    src = "def a():\n    x = 1\n    y = 2\n"
    f = tmp_path / "litopen.py"
    f.write_text(src, encoding="utf-8")
    r = execute_editor_command(tmp_path, "view", "litopen.py", view_range=[2, -1], mode="literal")
    assert r.ok is True
    assert r.view_unit_expanded is False
    assert r.view_summary_used is False


# ---------------------------------------------------------------------------
# Plan C: unit-boundary conservation (Alg 2) rejects re-nesting edits.
# ---------------------------------------------------------------------------


def test_boundary_rejects_dedenting_def_out_of_enclosing_scope(tmp_path: Path) -> None:
    src = (
        "class Box:\n"
        "    def first(self):\n"
        "        return 1\n"
        "    def second(self):\n"
        "        return 2\n"
    )
    f = tmp_path / "box.py"
    f.write_text(src, encoding="utf-8")

    # Dedenting `second` to column 0 moves it out of `class Box` (scope change
    # `class:Box` -> `<module>`) -- rejected even though CPython accepts it.
    rej = execute_editor_command(
        tmp_path,
        "str_replace",
        "box.py",
        mode="structured",
        old_str="    def second(self):\n        return 2",
        new_str="def second(self):\n    return 2",
    )
    assert rej.ok is False
    assert rej.structural_rejected is True
    assert rej.boundary_rejected is True
    assert rej.error_kind == "structural_error"
    assert "second" in rej.output
    assert "enclosing scope" in rej.output
    assert f.read_text(encoding="utf-8") == src


def test_boundary_rejects_un_nesting_def_from_if_block(tmp_path: Path) -> None:
    src = "if True:\n    pass\n    def in_if():\n        return 1\n"
    f = tmp_path / "ifb.py"
    f.write_text(src, encoding="utf-8")

    rej = execute_editor_command(
        tmp_path,
        "str_replace",
        "ifb.py",
        mode="structured",
        old_str="    def in_if():\n        return 1",
        new_str="def in_if():\n    return 1",
    )
    assert rej.ok is False
    assert rej.boundary_rejected is True
    assert rej.structural_rejected is True
    assert "in_if" in rej.output
    assert "enclosing scope" in rej.output
    assert f.read_text(encoding="utf-8") == src


def test_boundary_rejects_swallowing_sibling_def_into_block(tmp_path: Path) -> None:
    src = "def outer():\n    pass\ndef module_level():\n    return 1\n"
    f = tmp_path / "sw.py"
    f.write_text(src, encoding="utf-8")

    # Indenting the module-level `module_level` inside `def outer` swallows the
    # untouched sibling into the edited block -- rejected.
    rej = execute_editor_command(
        tmp_path,
        "str_replace",
        "sw.py",
        mode="structured",
        old_str="def module_level():\n    return 1",
        new_str="    def module_level():\n        return 1",
    )
    assert rej.ok is False
    assert rej.boundary_rejected is True
    assert rej.structural_rejected is True
    assert "swallowed" in rej.output
    assert "module_level" in rej.output
    assert f.read_text(encoding="utf-8") == src


def test_boundary_allows_header_edit_when_scope_unchanged(tmp_path: Path) -> None:
    src = "def greet():\n    return 'hi'\n"
    f = tmp_path / "rn.py"
    f.write_text(src, encoding="utf-8")

    # Editing the header line (rename) keeps the enclosing scope identical, so
    # the edit is allowed and the file is written.
    ok = execute_editor_command(
        tmp_path,
        "str_replace",
        "rn.py",
        mode="structured",
        old_str="def greet():\n    return 'hi'",
        new_str="def hello():\n    return 'hi'",
    )
    assert ok.ok is True
    assert ok.applied is True
    assert ok.boundary_rejected is False
    assert ok.structural_rejected is False
    assert f.read_text(encoding="utf-8") == "def hello():\n    return 'hi'\n"


def test_boundary_allows_inplace_method_edit_inside_class(tmp_path: Path) -> None:
    src = (
        "class Box:\n"
        "    def first(self):\n"
        "        return 1\n"
        "    def second(self):\n"
        "        return 2\n"
    )
    f = tmp_path / "box2.py"
    f.write_text(src, encoding="utf-8")

    # A method body/header edit that keeps the method inside the class is fine.
    ok = execute_editor_command(
        tmp_path,
        "str_replace",
        "box2.py",
        mode="structured",
        old_str="    def second(self):\n        return 2",
        new_str="    def second(self):\n        return 20",
    )
    assert ok.ok is True
    assert ok.applied is True
    assert ok.boundary_rejected is False
    assert f.read_text(encoding="utf-8") == (
        "class Box:\n"
        "    def first(self):\n"
        "        return 1\n"
        "    def second(self):\n"
        "        return 20\n"
    )


def test_boundary_literal_mode_unaffected(tmp_path: Path) -> None:
    # literal mode has no boundary conservation: the same dedent applies and is
    # written, with all three discriminators False.
    src = (
        "class Box:\n"
        "    def first(self):\n"
        "        return 1\n"
        "    def second(self):\n"
        "        return 2\n"
    )
    f = tmp_path / "litbox.py"
    f.write_text(src, encoding="utf-8")

    ok = execute_editor_command(
        tmp_path,
        "str_replace",
        "litbox.py",
        mode="literal",
        old_str="    def second(self):\n        return 2",
        new_str="def second(self):\n    return 2",
    )
    assert ok.ok is True
    assert ok.applied is True
    assert ok.boundary_rejected is False
    assert ok.structural_rejected is False
    assert f.read_text(encoding="utf-8") == (
        "class Box:\n    def first(self):\n        return 1\ndef second(self):\n    return 2\n"
    )


# ---------------------------------------------------------------------------
# Literal-mode byte-identical invariance: none of the new discriminators fire.
# ---------------------------------------------------------------------------


def test_literal_mode_byte_identical_invariance(tmp_path: Path) -> None:
    src = "def a():\n    x = 1\n    y = 2\n"
    f = tmp_path / "lit.py"
    f.write_text(src, encoding="utf-8")

    view = execute_editor_command(tmp_path, "view", "lit.py", mode="literal", view_range=[2, -1])
    assert view.ok is True
    assert view.view_summary_used is False
    assert view.view_unit_expanded is False
    assert view.boundary_rejected is False

    edit = execute_editor_command(
        tmp_path, "str_replace", "lit.py", mode="literal", old_str="    y = 2", new_str="    y = 20"
    )
    assert edit.ok is True
    assert edit.view_summary_used is False
    assert edit.view_unit_expanded is False
    assert edit.boundary_rejected is False
    assert f.read_text(encoding="utf-8") == "def a():\n    x = 1\n    y = 20\n"
