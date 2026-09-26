"""M1 builder: scope-aware call resolution, import resolution, determinism."""

from __future__ import annotations

from pathlib import Path

from patchwork.m1_graph import (
    CallResolution,
    EdgeKind,
    build_graph,
    build_report,
)


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))


def _calls_edges(g) -> list:
    return [e for e in g.edges() if e.kind is EdgeKind.CALLS]


def _find(g, src: str, dst: str):
    for e in g.edges():
        if e.kind is EdgeKind.CALLS and e.src == src and e.dst == dst:
            return e
    return None


def test_nested_functions_resolve(tmp_path) -> None:
    _write(
        tmp_path,
        "mod.py",
        "def outer():\n"
        "    def inner():\n"
        "        return 1\n"
        "    inner()\n",
    )
    g = build_graph(tmp_path)
    e = _find(g, "mod.py#outer", "mod.py#outer.inner")
    assert e is not None
    assert e.resolution is CallResolution.RESOLVED


def test_intra_class_call_resolves(tmp_path) -> None:
    _write(
        tmp_path,
        "mod.py",
        "class A:\n"
        "    def m(self):\n"
        "        return self.n()\n"
        "    def n(self):\n"
        "        return 2\n",
    )
    g = build_graph(tmp_path)
    e = _find(g, "mod.py#A.m", "mod.py#A.n")
    assert e is not None
    assert e.resolution is CallResolution.RESOLVED


def test_aliased_import_call_resolves(tmp_path) -> None:
    _write(tmp_path, "lib.py", "def helper():\n    return 1\n")
    _write(tmp_path, "app.py", "import lib as L\nL.helper()\n")
    g = build_graph(tmp_path)
    e = _find(g, "app.py", "lib.py#helper")
    assert e is not None
    assert e.resolution is CallResolution.RESOLVED


def test_relative_import_call_resolves(tmp_path) -> None:
    _write(tmp_path, "pkg/__init__.py", "")
    _write(tmp_path, "pkg/helper.py", "def run():\n    return 1\n")
    _write(tmp_path, "pkg/app.py", "from . import helper\nhelper.run()\n")
    g = build_graph(tmp_path)
    e = _find(g, "pkg/app.py", "pkg/helper.py#run")
    assert e is not None
    assert e.resolution is CallResolution.RESOLVED


def test_same_name_two_modules_ambiguous(tmp_path) -> None:
    _write(tmp_path, "a.py", "def f():\n    return 1\n")
    _write(tmp_path, "b.py", "def f():\n    return 2\n")
    _write(tmp_path, "c.py", "f()\n")
    g = build_graph(tmp_path)
    e = _find(g, "c.py", "a.py#f")
    assert e is not None
    assert e.resolution is CallResolution.AMBIGUOUS
    assert set(e.candidates) == {"a.py#f", "b.py#f"}


def test_syntax_error_file_skipped(tmp_path) -> None:
    _write(tmp_path, "ok.py", "def g():\n    return 1\n")
    _write(tmp_path, "bad.py", "def broken(:\n    pass\n")
    g = build_graph(tmp_path)
    report = build_report(tmp_path)
    assert any(p == "bad.py" for p, _ in report.files_skipped)
    # The good file still builds.
    assert g.node("ok.py#g") is not None


def test_stdlib_call_unresolved(tmp_path) -> None:
    _write(tmp_path, "mod.py", "def f():\n    print('hi')\n")
    g = build_graph(tmp_path)
    e = _find(g, "mod.py#f", "<external>#print")
    assert e is not None
    assert e.resolution is CallResolution.UNRESOLVED


def test_every_calls_edge_has_status(tmp_path) -> None:
    _write(tmp_path, "a.py", "def f():\n    return 1\n")
    _write(tmp_path, "b.py", "def f():\n    return 2\n")
    _write(tmp_path, "c.py", "f()\nprint('x')\n")
    g = build_graph(tmp_path)
    calls = _calls_edges(g)
    assert calls
    for e in calls:
        assert e.resolution is not None
        if e.resolution is CallResolution.AMBIGUOUS:
            assert e.candidates


def test_two_builds_same_hash(tmp_path) -> None:
    _write(tmp_path, "a.py", "def f():\n    return 1\n")
    _write(tmp_path, "b.py", "def f():\n    return 2\n")
    _write(tmp_path, "c.py", "f()\nprint('x')\n")
    assert build_graph(tmp_path).sha256() == build_graph(tmp_path).sha256()
