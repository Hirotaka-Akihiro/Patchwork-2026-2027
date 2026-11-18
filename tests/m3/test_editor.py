"""Tests for M3's structure-backed ``str_replace_editor`` interface (``editor.py``)."""

from __future__ import annotations

from pathlib import Path

import pytest

from patchwork.cli import app
from patchwork.m3_editing import execute_editor_command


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
