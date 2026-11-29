"""Tests for CodeStruct-style visible AST primitives (``read_unit`` & ``edit_unit``)."""

from __future__ import annotations

from pathlib import Path

from patchwork.m3_editing.visible import execute_edit_unit, execute_read_unit


def _write(p: Path, text: str, *, newline: str = "\n", bom: bool = False) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    body = text.replace("\n", newline)
    raw = (b"\xef\xbb\xbf" if bom else b"") + body.encode("utf-8")
    p.write_bytes(raw)


def test_read_unit_dir_small_file_and_large_outline(tmp_path: Path) -> None:
    _write(tmp_path / "pkg" / "small.py", "def hello():\n    return 42\n")
    big_defs = "\n\n".join(f"def fn_{i}(x):\n    return x + {i}" for i in range(160))
    _write(tmp_path / "pkg" / "large.py", f"import os\n\n{big_defs}\n")

    res_dir = execute_read_unit(tmp_path, "pkg")
    assert res_dir.ok and res_dir.view_mode == "dir"
    assert "small.py" in res_dir.output and "large.py" in res_dir.output

    res_small = execute_read_unit(tmp_path, "pkg/small.py")
    assert res_small.ok and res_small.view_mode == "full"
    assert "def hello():" in res_small.output

    res_outline = execute_read_unit(tmp_path, "pkg/large.py")
    assert res_outline.ok and res_outline.view_mode == "outline" and res_outline.view_summary_used
    assert "[fn_0 | function |" in res_outline.output
    assert "[fn_159 | function |" in res_outline.output
    assert "return x + 100" not in res_outline.output


def test_read_unit_selectors_fuzzy_and_line_range(tmp_path: Path) -> None:
    _write(
        tmp_path / "mod.py",
        (
            "import sys\n\n"
            "DEFAULT_MODE = 'strict'\n\n"
            "class AuthService:\n"
            "    @staticmethod\n"
            "    def get_user_file(uid: int) -> str:\n"
            "        return f'{uid}.txt'\n"
        ),
    )

    res_qual = execute_read_unit(tmp_path, "mod.py", selector="AuthService::get_user_file")
    assert res_qual.ok and res_qual.match_strategy == "exact_qualified"
    assert "@staticmethod" in res_qual.output and "return f'{uid}.txt'" in res_qual.output

    res_fuzzy = execute_read_unit(tmp_path, "mod.py", selector="guf")
    assert res_fuzzy.ok and res_fuzzy.match_strategy == "fuzzy"
    assert "AuthService.get_user_file" in res_fuzzy.matched_selectors

    res_attr = execute_read_unit(tmp_path, "mod.py", selector="DEFAULT_MODE")
    assert res_attr.ok and "DEFAULT_MODE = 'strict'" in res_attr.output

    res_imp = execute_read_unit(tmp_path, "mod.py", selector="__imports__")
    assert res_imp.ok and "import sys" in res_imp.output

    res_rng = execute_read_unit(tmp_path, "mod.py", line_range=[3, 4])
    assert res_rng.ok and res_rng.view_mode == "lines" and "DEFAULT_MODE" in res_rng.output

    res_miss = execute_read_unit(tmp_path, "mod.py", selector="nonexistent_symbol")
    assert not res_miss.ok and res_miss.error_kind == "selector_not_found"
    assert "AuthService.get_user_file" in res_miss.output


def test_edit_unit_replace_replace_body_append_member_and_remove(tmp_path: Path) -> None:
    f = tmp_path / "calc.py"
    _write(
        f,
        (
            "class Calc:\n"
            "    def add(\n"
            "        self,\n"
            "        a: int,\n"
            "        b: int,\n"
            "    ) -> int:\n"
            "        return a - b\n\n"
            "    def unused(self) -> int:\n"
            "        return 0\n"
        ),
    )

    # 1. replace_body keeps multiline signature verbatim and auto-indents snippet
    r1 = execute_edit_unit(
        tmp_path,
        "calc.py",
        operation="replace_body",
        selector="Calc.add",
        new_source="return a + b",
    )
    assert r1.ok and r1.applied
    assert "b: int,\n    ) -> int:\n        return a + b" in f.read_text(encoding="utf-8")

    # 2. append_member adds new method inside Calc
    r2 = execute_edit_unit(
        tmp_path,
        "calc.py",
        operation="append_member",
        selector="Calc",
        new_source="def sub(self, a: int, b: int) -> int:\n    return a - b\n",
    )
    assert r2.ok and r2.applied
    assert "    def sub(self, a: int, b: int) -> int:\n        return a - b" in f.read_text(
        encoding="utf-8"
    )

    # 3. replace full method preserving enclosing indentation
    r3 = execute_edit_unit(
        tmp_path,
        "calc.py",
        operation="replace",
        selector="Calc.sub",
        new_source="def sub(self, a: int, b: int) -> int:\n    res = a - b\n    return res\n",
    )
    assert r3.ok and r3.applied
    assert "        res = a - b" in f.read_text(encoding="utf-8")

    # 4. remove obsolete method cleanly
    r4 = execute_edit_unit(tmp_path, "calc.py", operation="remove", selector="Calc.unused")
    assert r4.ok and r4.applied
    assert "unused" not in f.read_text(encoding="utf-8")


def test_edit_unit_gates_reject_syntax_ambiguity_and_scope_shift_preserving_bytes(
    tmp_path: Path,
) -> None:
    f = tmp_path / "guards.py"
    orig = (
        "class A:\n"
        "    def run(self):\n"
        "        return 1\n\n"
        "class B:\n"
        "    def run(self):\n"
        "        return 2\n\n"
        "def after_func():\n"
        "    return 3\n"
    )
    _write(f, orig, newline="\r\n", bom=True)
    before_bytes = f.read_bytes()

    # Ambiguous unscoped selector rejected
    r_amb = execute_edit_unit(
        tmp_path, "guards.py", operation="replace_body", selector="run", new_source="return 9"
    )
    assert not r_amb.ok and r_amb.error_kind == "ambiguous_selector"
    assert f.read_bytes() == before_bytes

    # Syntax error rejected by CPython compile_gate without touching disk
    r_syn = execute_edit_unit(
        tmp_path,
        "guards.py",
        operation="replace_body",
        selector="A.run",
        new_source="if True print(1)",
    )
    assert not r_syn.ok and r_syn.gate_rejected and not r_syn.applied
    assert f.read_bytes() == before_bytes

    # Replacing class method with dangling block header before untouched sibling m2
    _write(
        f,
        "class A:\n    def run(self):\n        return 1\n\n"
        "class B:\n    def run(self):\n        return 2\n"
        "    def sibling(self):\n        return 3\n",
        newline="\r\n",
        bom=True,
    )
    before_bytes = f.read_bytes()
    r_dangling = execute_edit_unit(
        tmp_path,
        "guards.py",
        operation="replace",
        selector="B.run",
        new_source="def run(self):\n    return 9\nif True:\n",
    )
    assert not r_dangling.ok and not r_dangling.applied
    assert f.read_bytes() == before_bytes

    # Clean edit preserves CRLF + UTF-8 BOM verbatim
    r_ok = execute_edit_unit(
        tmp_path, "guards.py", operation="replace_body", selector="B.run", new_source="return 42"
    )
    assert r_ok.ok and r_ok.applied
    after_bytes = f.read_bytes()
    assert after_bytes.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" in after_bytes
    assert b"return 42" in after_bytes


def test_edit_unit_add_import_and_create(tmp_path: Path) -> None:
    f = tmp_path / "mod.py"
    _write(f, '"""Docstring."""\n\nimport os\n\ndef f():\n    return os.name\n')
    r_imp = execute_edit_unit(
        tmp_path, "mod.py", operation="add_import", new_source="from pathlib import Path"
    )
    assert r_imp.ok and r_imp.changed
    assert "from pathlib import Path" in f.read_text(encoding="utf-8")

    # Duplicate import is a clean no-op
    r_dup = execute_edit_unit(
        tmp_path, "mod.py", operation="add_import", new_source="from pathlib import Path"
    )
    assert r_dup.ok and not r_dup.changed

    # Create valid & reject broken python file
    r_bad_create = execute_edit_unit(
        tmp_path, "bad.py", operation="create", file_text="def broken(:"
    )
    assert not r_bad_create.ok and r_bad_create.gate_rejected
    assert not (tmp_path / "bad.py").exists()

    r_ok_create = execute_edit_unit(
        tmp_path, "good.py", operation="create", file_text="def ok() -> int:\n    return 1\n"
    )
    assert r_ok_create.ok and r_ok_create.applied
    assert (tmp_path / "good.py").is_file()


def test_edit_unit_inline_suite_expansion(tmp_path: Path) -> None:
    f = tmp_path / "stubs.py"
    _write(f, "class Empty: pass\n\ndef inline(x: int) -> int: return x + 1\n")
    r_app = execute_edit_unit(
        tmp_path, "stubs.py", operation="append_member", selector="Empty", new_source="val = 7"
    )
    assert r_app.ok and "class Empty:\n    val = 7" in f.read_text(encoding="utf-8")

    r_rep = execute_edit_unit(
        tmp_path,
        "stubs.py",
        operation="replace_body",
        selector="inline",
        new_source="return x * 2",
    )
    assert r_rep.ok and "def inline(x: int) -> int:\n    return x * 2" in f.read_text(
        encoding="utf-8"
    )
