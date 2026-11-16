"""Tests for M3 node-level LibCST transformations and F6 span chaining."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import libcst as cst
import pytest
from libcst.metadata import MetadataWrapper, PositionProvider

from patchwork.m1_graph import Span, build_graph, col_to_byte
from patchwork.m3_editing import (
    EditInstruction,
    InsertPosition,
    TargetNotFoundError,
    TransformError,
    mutate,
)


def _cst_def_span(text: str, path: str, name: str) -> Span:
    """Compute an independent F6 Span for the unique def/class ``name`` via LibCST."""
    clean = text.lstrip("\ufeff")
    wrapper = MetadataWrapper(cst.parse_module(clean), unsafe_skip_copy=True)
    pos_map = wrapper.resolve(PositionProvider)
    hits: list[cst.FunctionDef | cst.ClassDef] = []

    class _Find(cst.CSTVisitor):
        def visit_FunctionDef(self, node: cst.FunctionDef) -> None:
            if node.name.value == name:
                hits.append(node)

        def visit_ClassDef(self, node: cst.ClassDef) -> None:
            if node.name.value == name:
                hits.append(node)

    wrapper.visit(_Find())
    assert len(hits) == 1
    rng = pos_map[hits[0]]
    return Span(
        path=path,
        start_byte=col_to_byte(clean, rng.start.line, rng.start.column, path),
        end_byte=col_to_byte(clean, rng.end.line, rng.end.column, path),
        start_line=rng.start.line,
        start_col=rng.start.column,
        end_line=rng.end.line,
        end_col=rng.end.column,
    )


def _cst_stmt_span(text: str, path: str, substring: str) -> Span:
    """Compute an F6 Span for the unique SimpleStatementLine containing ``substring``."""
    clean = text.lstrip("\ufeff")
    wrapper = MetadataWrapper(cst.parse_module(clean), unsafe_skip_copy=True)
    pos_map = wrapper.resolve(PositionProvider)
    hits: list[cst.SimpleStatementLine] = []

    class _Find(cst.CSTVisitor):
        def visit_SimpleStatementLine(self, node: cst.SimpleStatementLine) -> None:
            if substring in wrapper.module.code_for_node(node):
                hits.append(node)

    wrapper.visit(_Find())
    assert len(hits) == 1
    rng = pos_map[hits[0]]
    return Span(
        path=path,
        start_byte=col_to_byte(clean, rng.start.line, rng.start.column, path),
        end_byte=col_to_byte(clean, rng.end.line, rng.end.column, path),
        start_line=rng.start.line,
        start_col=rng.start.column,
        end_line=rng.end.line,
        end_col=rng.end.column,
    )


# ---------------------------------------------------------------------------
# Atomic pre-write compile gate protection
# ---------------------------------------------------------------------------


def test_on_disk_atomic_gate_rejects_and_leaves_bytes_untouched(tmp_path: Path) -> None:
    file_path = tmp_path / "app.py"
    original = "def compute(x: int) -> int:\n    return x + 1\n"
    file_path.write_bytes(original.encode("utf-8"))
    original_bytes = file_path.read_bytes()

    span = build_graph(tmp_path).node("app.py#compute").span
    bad_instruction = EditInstruction(
        op="update_signature",
        position="name",
        source="return",
    )
    result = mutate(file_path, span, bad_instruction, write=True)

    assert result.applied is False
    assert result.changed is False
    assert result.gate_verdict.rejected is True
    assert result.gate_verdict.line == 1
    assert result.post_span is None
    assert result.source == original
    assert result.original_source == original
    assert result.diff == ""
    assert file_path.read_bytes() == original_bytes


# ---------------------------------------------------------------------------
# F6 zero-drift post-edit span & chained Unicode + CRLF + BOM handling
# ---------------------------------------------------------------------------


def test_f6_zero_drift_chained_edits_unicode_and_crlf(tmp_path: Path) -> None:
    file_path = tmp_path / "unicode_mod.py"
    initial = (
        "# café header 🚀 世界\r\n"
        "def greet(name: str = 'café') -> str:\r\n"
        "    prefix = '🚀 世界'  # inline trailing comment\r\n"
        "    return f'{prefix}: {name}'\r\n"
        "\r\n"
        "def keep_untouched(v: int) -> int:\r\n"
        "    return v * 2\r\n"
    )
    file_path.write_bytes(initial.encode("utf-8"))

    g1 = build_graph(tmp_path)
    span1 = g1.node("unicode_mod.py#greet").span
    assert span1 == _cst_def_span(initial, "unicode_mod.py", "greet")

    res1 = mutate(
        file_path,
        span1,
        EditInstruction(
            op="replace_body",
            source='badge = "café 🚀"\nreturn f"{badge} {name}"',
        ),
        write=True,
    )
    assert res1.applied is True
    assert res1.changed is True
    assert res1.post_span is not None

    written1 = file_path.read_bytes().decode("utf-8")
    assert "\r\n" in written1
    assert "\n" not in written1.replace("\r\n", "")

    m1_span_after_1 = build_graph(tmp_path).node("unicode_mod.py#greet").span
    cst_span_after_1 = _cst_def_span(written1, "unicode_mod.py", "greet")
    assert res1.post_span == m1_span_after_1
    assert res1.post_span == cst_span_after_1

    # Immediately chain a second edit using res1.post_span without re-building M1.
    res2 = mutate(
        file_path,
        res1.post_span,
        EditInstruction(
            op="insert_statement",
            position=InsertPosition.BEFORE,
            source="# added before 🚀\nTAG = '世界'",
        ),
        write=True,
    )
    assert res2.applied is True
    assert res2.changed is True
    assert res2.post_span is not None

    written2 = file_path.read_bytes().decode("utf-8")
    assert "\r\n" in written2
    assert "\n" not in written2.replace("\r\n", "")

    m1_span_after_2 = build_graph(tmp_path).node("unicode_mod.py#greet").span
    cst_span_after_2 = _cst_def_span(written2, "unicode_mod.py", "greet")
    assert res2.post_span == m1_span_after_2
    assert res2.post_span == cst_span_after_2


def test_bom_preservation_on_edit_and_noop(tmp_path: Path) -> None:
    file_path = tmp_path / "bom_mod.py"
    body = "def greet(name: str) -> str:\n    return name\n"
    file_path.write_bytes(b"\xef\xbb\xbf" + body.encode("utf-8"))

    target = _cst_def_span(body, "bom_mod.py", "greet")

    # No-op on a BOM-prefixed file must keep BOM, pass gate, and report changed=False.
    noop = mutate(
        file_path,
        target,
        EditInstruction(op="replace_body", source="return name"),
        write=True,
    )
    assert noop.applied is True
    assert noop.changed is False
    assert noop.diff == ""
    assert file_path.read_bytes() == b"\xef\xbb\xbf" + body.encode("utf-8")
    assert noop.post_span == _cst_def_span(body, "bom_mod.py", "greet")

    # Mutating edit preserves a single leading BOM (never dropped, never doubled).
    edited = mutate(
        file_path,
        target,
        EditInstruction(op="replace_body", source="return f'hi {name}'"),
        write=True,
    )
    assert edited.applied is True
    assert edited.changed is True
    raw = file_path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert not raw.startswith(b"\xef\xbb\xbf\xef\xbb\xbf")

    expected_body = "def greet(name: str) -> str:\n    return f'hi {name}'\n"
    assert raw == b"\xef\xbb\xbf" + expected_body.encode("utf-8")
    assert edited.post_span is not None
    cst_post = _cst_def_span(expected_body, "bom_mod.py", "greet")
    assert edited.post_span.start_line == cst_post.start_line
    assert edited.post_span.start_col == cst_post.start_col
    assert edited.post_span.end_line == cst_post.end_line
    assert edited.post_span.end_col == cst_post.end_col


# ---------------------------------------------------------------------------
# All 6 node-level edit operations
# ---------------------------------------------------------------------------


def test_replace_node_preserves_leading_comment_and_updates_decorated_span() -> None:
    src = (
        "@cached\n"
        "def calc(x: int) -> int:\n"
        "    return x\n"
        "\n"
        "class Box:\n"
        "    # keep method comment\n"
        "    def value(self) -> int:\n"
        "        return 1\n"
    )
    span_method = _cst_def_span(src, "m.py", "value")
    res_method = mutate(
        src,
        span_method,
        EditInstruction(
            op="replace_node",
            source="def value(self) -> int:\n    if True:\n        return 42\n",
        ),
    )
    assert res_method.applied is True
    assert res_method.changed is True
    assert "    # keep method comment\n    def value(self) -> int:\n" in res_method.source
    assert "        if True:\n            return 42\n" in res_method.source

    # Replacing a decorated def with an undecorated def shifts start_line to line 1.
    span_calc = _cst_def_span(src, "m.py", "calc")
    assert span_calc.start_line == 2
    res_calc = mutate(
        src,
        span_calc,
        EditInstruction(
            op="replace_node",
            source="def calc_v2(x: int) -> int:\n    return x + 10\n",
        ),
    )
    assert res_calc.applied is True
    assert res_calc.post_span is not None
    assert res_calc.post_span == _cst_def_span(res_calc.source, "m.py", "calc_v2")
    assert res_calc.post_span.start_line == 1

    # Replacing a statement inside a function with multiple statements preserves leading comment.
    stmt_src = "def fn():\n    # stmt comment\n    x = 1\n    return x\n"
    x_span = _cst_stmt_span(stmt_src, "multi.py", "x = 1")
    res_multi = mutate(
        stmt_src,
        x_span,
        EditInstruction(op="replace_node", source="a = 10\nb = 20"),
    )
    assert res_multi.applied is True
    assert res_multi.post_span is None
    assert (
        res_multi.source == "def fn():\n    # stmt comment\n    a = 10\n    b = 20\n    return x\n"
    )


@pytest.mark.parametrize(
    ("indent", "newline"),
    [
        pytest.param("  ", "\n", id="2space_lf"),
        pytest.param("    ", "\r\n", id="4space_crlf"),
        pytest.param("\t", "\n", id="tab_lf"),
    ],
)
def test_replace_body_nested_compounds_and_indent_styles(indent: str, newline: str) -> None:
    src = (
        f"class Outer:{newline}"
        f"{indent}def method(self, flag: bool) -> int:{newline}"
        f"{indent * 2}def inner(x: int) -> int:{newline}"
        f"{indent * 3}return x{newline}"
        f"{indent * 2}return inner(1){newline}"
    )
    span = _cst_def_span(src, "styles.py", "inner")
    res = mutate(
        src,
        span,
        EditInstruction(
            op="replace_body",
            source=('if flag:\n    msg = """line1\nline2"""\n    return len(msg)\nreturn 0\n'),
        ),
    )
    assert res.applied is True
    assert res.changed is True
    expected = (
        f"class Outer:{newline}"
        f"{indent}def method(self, flag: bool) -> int:{newline}"
        f"{indent * 2}def inner(x: int) -> int:{newline}"
        f"{indent * 3}if flag:{newline}"
        f'{indent * 4}msg = """line1{newline}'
        f'line2"""{newline}'
        f"{indent * 4}return len(msg){newline}"
        f"{indent * 3}return 0{newline}"
        f"{indent * 2}return inner(1){newline}"
    )
    assert res.source == expected


def test_replace_body_converts_one_liner_preserving_comment() -> None:
    src = "def f(): return 1  # inline\n"
    span = _cst_def_span(src, "one.py", "f")
    res = mutate(
        src,
        span,
        EditInstruction(op="replace_body", source="x = 2\nreturn x"),
    )
    assert res.applied is True
    assert res.source == "def f():  # inline\n    x = 2\n    return x\n"


def test_update_signature_parameters_returns_and_name() -> None:
    src = "@trace\nasync def fetch(url: str) -> bytes:\n    return url.encode()\n"
    s0 = _cst_def_span(src, "sig.py", "fetch")

    # Replace parameters (also test bare vs parenthesized and clearing).
    r1 = mutate(
        src,
        s0,
        EditInstruction(
            op="update_signature",
            position="parameters",
            new_name="(url: str, timeout: float = 5.0)",
        ),
    )
    assert r1.applied is True
    assert "@trace\nasync def fetch(url: str, timeout: float = 5.0) -> bytes:\n" in r1.source
    assert r1.post_span is not None

    # Update return annotation.
    r2 = mutate(
        r1.source,
        r1.post_span,
        EditInstruction(op="update_signature", position="returns", source="str | None"),
    )
    assert r2.applied is True
    assert "async def fetch(url: str, timeout: float = 5.0) -> str | None:\n" in r2.source
    assert r2.post_span is not None

    # Remove return annotation with "-" (and check "" also removes).
    r3 = mutate(
        r2.source,
        r2.post_span,
        EditInstruction(op="update_signature", position="returns", source="-"),
    )
    assert r3.applied is True
    assert "async def fetch(url: str, timeout: float = 5.0):\n" in r3.source
    assert r3.post_span is not None

    # Add return annotation back when previously None.
    r4 = mutate(
        r3.source,
        r3.post_span,
        EditInstruction(op="update_signature", position="returns", source="str"),
    )
    assert r4.applied is True
    assert "async def fetch(url: str, timeout: float = 5.0) -> str:\n" in r4.source
    assert r4.post_span is not None

    # Remove return annotation with empty string "".
    r5 = mutate(
        r4.source,
        r4.post_span,
        EditInstruction(op="update_signature", position="returns", source=""),
    )
    assert r5.applied is True
    assert "async def fetch(url: str, timeout: float = 5.0):\n" in r5.source
    assert r5.post_span is not None

    # Clear parameters and rename function.
    r6 = mutate(
        r5.source,
        r5.post_span,
        EditInstruction(op="update_signature", position="parameters", new_name=""),
    )
    assert r6.applied is True
    assert "async def fetch():\n" in r6.source
    assert r6.post_span is not None

    r7 = mutate(
        r6.source,
        r6.post_span,
        EditInstruction(op="update_signature", position="name", source="fetch_all"),
    )
    assert r7.applied is True
    assert "@trace\nasync def fetch_all():\n    return url.encode()\n" == r7.source


def test_insert_statement_all_four_positions() -> None:
    src = "def work(x: int) -> int:\n    # existing body\n    y = x + 1\n    return y\n"
    fn_span = _cst_def_span(src, "ins.py", "work")

    r_start = mutate(
        src,
        fn_span,
        EditInstruction(
            op="insert_statement",
            position=InsertPosition.BODY_START,
            source="z = 0",
        ),
    )
    assert r_start.source.splitlines()[1] == "    z = 0"
    assert r_start.post_span is not None

    r_end = mutate(
        r_start.source,
        r_start.post_span,
        EditInstruction(
            op="insert_statement",
            position=InsertPosition.BODY_END,
            source="unused = 1",
        ),
    )
    assert r_end.source.splitlines()[-1] == "    unused = 1"
    assert r_end.post_span is not None

    r_before = mutate(
        r_end.source,
        r_end.post_span,
        EditInstruction(
            op="insert_statement",
            position=InsertPosition.BEFORE,
            source="# inserted header\nBASE = 10",
        ),
    )
    assert r_before.source.startswith("# inserted header\nBASE = 10\ndef work")
    assert r_before.post_span is not None
    assert r_before.post_span == _cst_def_span(r_before.source, "ins.py", "work")

    r_after = mutate(
        r_before.source,
        r_before.post_span,
        EditInstruction(
            op="insert_statement",
            position=InsertPosition.AFTER,
            source="DONE = True",
        ),
    )
    assert r_after.source.endswith("DONE = True\n")

    # Statement-level insert_statement(BEFORE) with identical-length statement must shift post_span.
    stmt_src = "def f():\n    x = 1\n    return x\n"
    stmt_span = _cst_stmt_span(stmt_src, "ins_stmt.py", "x = 1")
    r_stmt = mutate(
        stmt_src,
        stmt_span,
        EditInstruction(
            op="insert_statement",
            position=InsertPosition.BEFORE,
            source="y = 2",
        ),
    )
    assert r_stmt.source == "def f():\n    y = 2\n    x = 1\n    return x\n"
    assert r_stmt.post_span is not None
    assert r_stmt.post_span.start_line == 3
    assert r_stmt.post_span.start_col == 4


def test_remove_statement_self_indexed_and_source_matched() -> None:
    src = (
        "def keep() -> int:\n"
        "    # comment above first\n"
        "    a = 1\n"
        "    b = 2\n"
        "    return a + b\n"
        "\n"
        "def drop_me() -> None:\n"
        "    pass\n"
    )
    # Self-removal of a definition node yields post_span=None.
    drop_span = _cst_def_span(src, "rm.py", "drop_me")
    r_self_def = mutate(src, drop_span, EditInstruction(op="remove_statement"))
    assert r_self_def.applied is True
    assert r_self_def.changed is True
    assert r_self_def.post_span is None
    assert "drop_me" not in r_self_def.source

    # Self-removal of a statement inside a body yields post_span=None.
    b_span = _cst_stmt_span(r_self_def.source, "rm.py", "b = 2")
    r_self_stmt = mutate(r_self_def.source, b_span, EditInstruction(op="remove_statement"))
    assert r_self_stmt.applied is True
    assert r_self_stmt.post_span is None
    assert "b = 2" not in r_self_stmt.source

    # Indexed removal inside a FunctionDef body.
    keep_span = _cst_def_span(src, "rm.py", "keep")
    r_idx = mutate(src, keep_span, EditInstruction(op="remove_statement", index=1))
    assert r_idx.applied is True
    assert "b = 2" not in r_idx.source
    assert "a = 1" in r_idx.source
    assert r_idx.post_span == _cst_def_span(r_idx.source, "rm.py", "keep")

    # Source-matched removal inside a FunctionDef body (even with leading comment).
    r_src = mutate(src, keep_span, EditInstruction(op="remove_statement", source="a = 1"))
    assert r_src.applied is True
    assert "a = 1" not in r_src.source
    assert "b = 2" in r_src.source


def test_rebind_attribute_scope_isolation() -> None:
    src = (
        "old = 100\n"
        "\n"
        "class Service:\n"
        "    old = 1\n"
        "\n"
        "    @trace(old)\n"
        "    def old(self, old: int) -> str:\n"
        "        # old inside comment\n"
        '        literal = "old self.old"\n'
        '        fmt = f"old={old}:{self.old}"\n'
        "        return literal + fmt\n"
        "\n"
        "    def sibling(self, old: int) -> int:\n"
        "        return self.old + old\n"
    )
    target_span = _cst_def_span(src, "rebind.py", "old")
    res = mutate(
        src,
        target_span,
        EditInstruction(op="rebind_attribute", old_name="old", new_name="fresh"),
    )
    assert res.applied is True
    assert res.changed is True
    expected = (
        "old = 100\n"
        "\n"
        "class Service:\n"
        "    old = 1\n"
        "\n"
        "    @trace(old)\n"
        "    def old(self, fresh: int) -> str:\n"
        "        # old inside comment\n"
        '        literal = "old self.old"\n'
        '        fmt = f"old={fresh}:{self.fresh}"\n'
        "        return literal + fmt\n"
        "\n"
        "    def sibling(self, old: int) -> int:\n"
        "        return self.old + old\n"
    )
    assert res.source == expected
    assert res.post_span == _cst_def_span(res.source, "rebind.py", "old")

    # Statement-level rebind renames both LHS and RHS identifiers at start_col.
    stmt_src = "def calc():\n    val = 1\n    val = val + 2\n    return val\n"
    stmt_span = _cst_stmt_span(stmt_src, "reb_stmt.py", "val = val + 2")
    res_stmt = mutate(
        stmt_src,
        stmt_span,
        EditInstruction(op="rebind_attribute", old_name="val", new_name="total"),
    )
    assert res_stmt.applied is True
    assert res_stmt.source == "def calc():\n    val = 1\n    total = total + 2\n    return val\n"
    assert res_stmt.post_span == _cst_stmt_span(res_stmt.source, "reb_stmt.py", "total = total + 2")


# ---------------------------------------------------------------------------
# Guarantees & Boundary Value Analysis (BVA)
# ---------------------------------------------------------------------------


def test_off_target_regions_and_siblings_stay_byte_identical() -> None:
    prefix = (
        "# header preserved verbatim  \n"
        "def before(a: int) -> int:\n"
        "    return a + 1  # untouched\n"
        "\n"
    )
    middle = (
        "class Parent:\n"
        "    def sibling_a(self) -> int:\n"
        "        return 1\n"
        "\n"
        "    def outer_fn(self, val: int) -> int:\n"
        "        def inner_fn(x: int) -> int:\n"
        "            return x\n"
        "        return inner_fn(val)\n"
        "\n"
        "    def sibling_b(self) -> int:\n"
        "        return 2\n"
    )
    suffix = "\n# footer preserved\nTAIL = 99\n"
    src = prefix + middle + suffix

    inner_span = _cst_def_span(src, "iso.py", "inner_fn")
    res = mutate(
        src,
        inner_span,
        EditInstruction(op="replace_body", source="return x * 10"),
    )
    assert res.applied is True
    assert res.source.startswith(prefix)
    assert res.source.endswith(suffix)
    assert "    def sibling_a(self) -> int:\n        return 1\n" in res.source
    assert "    def outer_fn(self, val: int) -> int:\n" in res.source
    assert "    def sibling_b(self) -> int:\n        return 2\n" in res.source


def test_idempotence_and_no_op_byte_identity() -> None:
    src = "def f(a: int) -> int:\n    return a + 1\n"
    span = _cst_def_span(src, "idem.py", "f")

    for instr in (
        EditInstruction(op="replace_body", source="return a + 1"),
        EditInstruction(op="update_signature", position="name", source="f"),
        EditInstruction(op="update_signature", position="returns", source="int"),
        EditInstruction(op="update_signature", position="parameters", new_name="a: int"),
        EditInstruction(op="rebind_attribute", old_name="missing", new_name="other"),
    ):
        res = mutate(src, span, instr)
        assert res.applied is True
        assert res.changed is False
        assert res.diff == ""
        assert res.source == src


def test_target_not_found_on_off_by_one_and_missing_span() -> None:
    src = "def only_func(x: int) -> int:\n    return x\n"
    exact = _cst_def_span(src, "bva.py", "only_func")

    off_by_one_cases = [
        Span(
            "bva.py",
            exact.start_byte,
            exact.end_byte,
            exact.start_line + 1,
            exact.start_col,
            exact.end_line,
            exact.end_col,
        ),
        Span(
            "bva.py",
            exact.start_byte,
            exact.end_byte,
            exact.start_line,
            exact.start_col + 1,
            exact.end_line,
            exact.end_col,
        ),
        Span(
            "bva.py",
            exact.start_byte,
            exact.end_byte,
            exact.start_line,
            exact.start_col,
            exact.end_line + 1,
            exact.end_col,
        ),
        Span(
            "bva.py",
            exact.start_byte,
            exact.end_byte,
            exact.start_line,
            exact.start_col,
            exact.end_line,
            exact.end_col - 1,
        ),
        Span("bva.py", 0, 0, 99, 0, 99, 5),
    ]
    instr = EditInstruction(op="replace_body", source="return x + 1")
    for bad_span in off_by_one_cases:
        with pytest.raises(TargetNotFoundError):
            mutate(src, bad_span, instr)

    # Multiple same-named definitions never fall back to name matching on a wrong span.
    dup_src = (
        "if True:\n"
        "    def dup() -> int:\n"
        "        return 1\n"
        "else:\n"
        "    def dup() -> int:\n"
        "        return 2\n"
    )
    wrong_span = Span("dup.py", 0, 0, 2, 0, 3, 16)
    with pytest.raises(TargetNotFoundError):
        mutate(dup_src, wrong_span, instr)


def test_missing_file_raises_oserror(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.py"
    span = Span("does_not_exist.py", 0, 10, 1, 0, 2, 0)
    with pytest.raises(OSError):
        mutate(missing, span, EditInstruction(op="replace_body", source="pass"))


def test_invalid_instructions_and_bounds_raise_transform_error() -> None:
    src = "def f(a: int) -> int:\n    x = a\n    return x\n"
    fn_span = _cst_def_span(src, "err.py", "f")
    stmt_span = _cst_stmt_span(src, "err.py", "x = a")

    bool_index: Any = True
    bad_for_fn = [
        EditInstruction(op="bogus_op"),
        EditInstruction(op="replace_node", source=""),
        EditInstruction(op="replace_node", source="# comment only\n"),
        EditInstruction(op="replace_node", source="def broken(:"),
        EditInstruction(op="replace_body", source="   \n  "),
        EditInstruction(op="update_signature", position="bad_pos", source="x"),
        EditInstruction(op="update_signature", position="parameters", new_name="a: ("),
        EditInstruction(op="update_signature", position="returns", source="def invalid"),
        EditInstruction(op="update_signature", position="name", source="123bad"),
        EditInstruction(op="insert_statement", position="invalid_pos", source="pass"),
        EditInstruction(op="remove_statement", index=-1),
        EditInstruction(op="remove_statement", index=2),
        EditInstruction(op="remove_statement", index=bool_index),
        EditInstruction(op="rebind_attribute", old_name="", new_name="y"),
    ]
    for instr in bad_for_fn:
        with pytest.raises(TransformError):
            mutate(src, fn_span, instr)

    # Sole-statement body cannot be removed by index or source.
    sole_src = "def solo() -> None:\n    pass\n"
    sole_span = _cst_def_span(sole_src, "solo.py", "solo")
    with pytest.raises(TransformError):
        mutate(sole_src, sole_span, EditInstruction(op="remove_statement", index=0))

    # Def-only operations fail on a statement target.
    for instr in (
        EditInstruction(op="replace_body", source="pass"),
        EditInstruction(op="update_signature", position="name", source="g"),
        EditInstruction(op="insert_statement", position=InsertPosition.BODY_START, source="pass"),
        EditInstruction(op="remove_statement", index=0),
    ):
        with pytest.raises(TransformError):
            mutate(src, stmt_span, instr)

    # Missing source match inside body raises TargetNotFoundError.
    with pytest.raises(TargetNotFoundError):
        mutate(src, fn_span, EditInstruction(op="remove_statement", source="never_there = 1"))


def test_edit_instruction_and_result_to_dict() -> None:
    src = "def f() -> int:\n    return 1\n"
    span = _cst_def_span(src, "ser.py", "f")
    instr = EditInstruction(
        op="insert_statement",
        position=InsertPosition.BODY_START,
        source="x = 1",
    )
    instr_dict = instr.to_dict()
    assert instr_dict["op"] == "insert_statement"
    assert instr_dict["position"] == "body_start"

    res = mutate(src, span, instr)
    res_dict = res.to_dict()
    assert res_dict["applied"] is True
    assert res_dict["changed"] is True
    assert res_dict["target_span"] == span.to_dict()
    assert res_dict["post_span"] is not None
    assert res_dict["gate_verdict"]["rejected"] is False
    assert "--- a/ser.py" in res_dict["diff"]
