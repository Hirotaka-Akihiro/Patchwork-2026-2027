"""Discriminator tests for M3 hardening: docstring-safe body-start inserts, atomic
disk persistence, typed errors for unreadable sources, and host-locale-
independent sandbox I/O.

Oracles are independent of the M3 transformer: CPython's ``ast`` module
(``ast.get_docstring``) decides what a docstring is, raw file bytes decide
whether disk state changed, and exception types come from the documented
``mutate`` contract.
"""

from __future__ import annotations

import ast
import os
import subprocess
from pathlib import Path
from typing import Any

import libcst as cst
import pytest
from libcst.metadata import MetadataWrapper, PositionProvider

from patchwork.m1_graph import Span, col_to_byte
from patchwork.m3_editing import (
    EditInstruction,
    InsertPosition,
    TransformError,
    mutate,
)
from patchwork.m3_editing.sandbox import run as sandbox_run


def _def_span(text: str, path: str, name: str) -> Span:
    """Independent F6 span of the unique def/class ``name`` via LibCST."""
    wrapper = MetadataWrapper(cst.parse_module(text), unsafe_skip_copy=True)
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
        start_byte=col_to_byte(text, rng.start.line, rng.start.column, path),
        end_byte=col_to_byte(text, rng.end.line, rng.end.column, path),
        start_line=rng.start.line,
        start_col=rng.start.column,
        end_line=rng.end.line,
        end_col=rng.end.column,
    )


def _docstring_of(source: str, name: str) -> str | None:
    """CPython's own view of ``name``'s docstring in ``source``."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            if node.name == name:
                return ast.get_docstring(node, clean=False)
    raise AssertionError(f"{name} not found")


# ---------------------------------------------------------------------------
# insert_statement(body_start) must not demote the docstring
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("src", "name"),
    [
        pytest.param('def f():\n    """Doc."""\n    return 1\n', "f", id="function"),
        pytest.param('class C:\n    """Doc."""\n    x = 1\n', "C", id="class"),
        pytest.param('def f():\n    """Doc."""\n', "f", id="docstring_only_body"),
        pytest.param("def f():\n    '''Doc.'''\n    return 1\n", "f", id="single_quote_triple"),
        pytest.param('def f():\n    ("Doc." "")\n    return 1\n', "f", id="implicit_concat"),
    ],
)
def test_body_start_insert_keeps_docstring(src: str, name: str) -> None:
    before = _docstring_of(src, name)
    assert before is not None
    res = mutate(
        src,
        _def_span(src, "doc.py", name),
        EditInstruction(op="insert_statement", position=InsertPosition.BODY_START, source="z = 0"),
    )
    assert res.applied is True
    assert _docstring_of(res.source, name) == before
    # The inserted statement is the first statement after the docstring.
    lines = res.source.splitlines()
    doc_line = next(i for i, ln in enumerate(lines) if "Doc." in ln)
    assert lines[doc_line + 1].strip() == "z = 0"


@pytest.mark.parametrize(
    "first_stmt",
    [
        pytest.param('f"Doc {1}"', id="fstring_is_not_a_docstring"),
        pytest.param('b"Doc."', id="bytes_is_not_a_docstring"),
        pytest.param("x = 'Doc.'", id="assignment"),
    ],
)
def test_body_start_insert_before_non_docstring_first_statement(first_stmt: str) -> None:
    src = f"def f():\n    {first_stmt}\n    return 1\n"
    assert _docstring_of(src, "f") is None  # CPython agrees: no docstring here
    res = mutate(
        src,
        _def_span(src, "nodoc.py", "f"),
        EditInstruction(op="insert_statement", position=InsertPosition.BODY_START, source="z = 0"),
    )
    assert res.source == f"def f():\n    z = 0\n    {first_stmt}\n    return 1\n"


# ---------------------------------------------------------------------------
# Atomic disk persistence: a failed write never leaves a partial file
# ---------------------------------------------------------------------------


def test_write_failure_leaves_original_bytes_and_no_temp_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "mod.py"
    original = b"def f():\n    return 1\n"
    target.write_bytes(original)
    span = _def_span(original.decode(), "mod.py", "f")

    def _boom(*_args: Any, **_kwargs: Any) -> None:
        raise OSError("simulated crash during commit")

    monkeypatch.setattr(os, "replace", _boom)
    with pytest.raises(OSError, match="simulated crash"):
        mutate(target, span, EditInstruction(op="replace_body", source="return 2"), write=True)

    assert target.read_bytes() == original
    assert sorted(p.name for p in tmp_path.iterdir()) == ["mod.py"]


def test_successful_write_commits_exact_bytes_without_leftovers(tmp_path: Path) -> None:
    target = tmp_path / "mod.py"
    target.write_bytes(b"def f():\r\n    return 1\r\n")
    span = _def_span(target.read_bytes().decode(), "mod.py", "f")
    res = mutate(target, span, EditInstruction(op="replace_body", source="return 2"), write=True)
    assert res.applied is True
    assert target.read_bytes() == b"def f():\r\n    return 2\r\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["mod.py"]


def test_write_through_symlink_updates_target_and_keeps_link(tmp_path: Path) -> None:
    real = tmp_path / "real.py"
    real.write_bytes(b"def f():\n    return 1\n")
    link = tmp_path / "link.py"
    try:
        link.symlink_to(real)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlinks unavailable on this host: {exc}")
    span = _def_span(real.read_bytes().decode(), "link.py", "f")
    mutate(link, span, EditInstruction(op="replace_body", source="return 2"), write=True)
    assert link.is_symlink()
    assert real.read_bytes() == b"def f():\n    return 2\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["link.py", "real.py"]


# ---------------------------------------------------------------------------
# Typed errors for unreadable sources (never a raw third-party exception)
# ---------------------------------------------------------------------------


def test_unparseable_source_raises_transform_error() -> None:
    broken = "def f(:\n    return 1\n"
    span = Span(
        path="broken.py",
        start_byte=0,
        end_byte=len(broken.encode()),
        start_line=1,
        start_col=0,
        end_line=2,
        end_col=12,
    )
    with pytest.raises(TransformError, match="not parseable"):
        mutate(broken, span, EditInstruction(op="replace_body", source="return 2"))


def test_non_utf8_file_raises_oserror(tmp_path: Path) -> None:
    target = tmp_path / "latin1.py"
    target.write_bytes(b"def f():\n    return '\xe9'\n")  # Latin-1 byte, invalid UTF-8
    span = Span(
        path="latin1.py",
        start_byte=0,
        end_byte=10,
        start_line=1,
        start_col=0,
        end_line=2,
        end_col=15,
    )
    with pytest.raises(OSError, match="UTF-8"):
        mutate(target, span, EditInstruction(op="replace_body", source="return 2"))
    assert target.read_bytes() == b"def f():\n    return '\xe9'\n"


# ---------------------------------------------------------------------------
# Sandbox I/O is UTF-8 regardless of the host locale (Windows cp1252, etc.)
# ---------------------------------------------------------------------------


def test_run_sandbox_decodes_docker_io_as_utf8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, Any] = {}

    def _fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        seen.update(kwargs)
        return subprocess.CompletedProcess(cmd, 0, stdout="1 passed in 0.01s\n", stderr="")

    monkeypatch.setattr(sandbox_run.subprocess, "run", _fake_run)
    outcome = sandbox_run.run_sandbox(
        tmp_path,
        patch_text="+café\n",
        docker_available_fn=lambda: (True, "fake"),
    )
    assert outcome.status == "passed"
    assert seen.get("encoding") == "utf-8"
    assert seen.get("errors") == "replace"


def test_mutate_does_not_write_if_post_refresh_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from patchwork.m3_editing import transform

    target = tmp_path / "mod.py"
    original = b"def f():\n    return 1\n"
    target.write_bytes(original)
    span = _def_span(original.decode(), "mod.py", "f")

    def _boom(*_args: Any, **_kwargs: Any) -> None:
        raise cst.ParserSyntaxError(
            "simulated refresh failure", lines=[""], raw_line=1, raw_column=0
        )

    monkeypatch.setattr(transform, "_refresh_span", _boom)
    with pytest.raises(TransformError, match="not parseable by LibCST"):
        mutate(target, span, EditInstruction(op="replace_body", source="return 2"), write=True)

    assert target.read_bytes() == original


def test_replace_node_with_header_comment_and_decorator_refreshes_span() -> None:
    src = "@dec\ndef f():\n    return 1\n"
    span = _def_span(src, "mod.py", "f")
    res = mutate(
        src,
        span,
        EditInstruction(
            op="replace_node", source="# leading comment\n@dec\ndef f():\n    return 2\n"
        ),
    )
    assert res.post_span is not None
    assert res.post_span.start_line == 3


def test_update_signature_rejects_ambiguous_fields_without_position() -> None:
    src = "def f(x: int) -> int:\n    return x\n"
    span = _def_span(src, "mod.py", "f")
    with pytest.raises(TransformError, match="explicit `position`"):
        mutate(
            src,
            span,
            EditInstruction(op="update_signature", new_name="x: str", source="str"),
        )
