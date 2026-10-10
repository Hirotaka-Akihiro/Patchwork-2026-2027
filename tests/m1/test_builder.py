"""M1 builder: scope-aware call resolution, import resolution, determinism."""

from __future__ import annotations

from pathlib import Path

from patchwork.m1_graph import (
    CallResolution,
    EdgeKind,
    NodeKind,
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
        "def outer():\n    def inner():\n        return 1\n    inner()\n",
    )
    g = build_graph(tmp_path)
    e = _find(g, "mod.py#outer", "mod.py#outer.inner")
    assert e is not None
    assert e.resolution is CallResolution.RESOLVED


def test_intra_class_call_resolves(tmp_path) -> None:
    _write(
        tmp_path,
        "mod.py",
        "class A:\n    def m(self):\n        return self.n()\n    def n(self):\n        return 2\n",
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


def test_overload_stubs_skipped_single_function_node(tmp_path) -> None:
    # ``_is_overload`` (builder.py): ``@overload`` stubs share the runtime
    # implementation's qualname; including a stub would violate the
    # unique-node-id invariant (GraphError) in ``add_node``.
    src = (
        "from typing import overload\n"
        "\n"
        "@overload\n"
        "def f(x: int) -> int: ...\n"
        "\n"
        "@overload\n"
        "def f(x: str) -> str: ...\n"
        "\n"
        "def f(x):\n"
        "    return x\n"
    )
    _write(tmp_path, "mod.py", src)
    g = build_graph(tmp_path)  # would raise GraphError("duplicate node id") if a stub were kept
    funcs = [n for n in g.nodes() if n.kind is NodeKind.FUNCTION]
    assert [n.id for n in funcs] == ["mod.py#f"]
    # The surviving node is the implementation, not a stub: its stored
    # source must be the real body, not the ``...`` stub body.
    assert funcs[0].source is not None
    assert "return x" in funcs[0].source
    assert g.node("mod.py").kind is NodeKind.MODULE


def _write_pkg_a(tmp_path: Path) -> None:
    _write(tmp_path, "a/__init__.py", "")
    _write(tmp_path, "a/b/__init__.py", "")
    _write(tmp_path, "a/b/c/__init__.py", "")
    _write(tmp_path, "a/top.py", "def thing():\n    return 1\n")
    _write(tmp_path, "a/b/c/mod.py", "from ...top import thing\nthing()\n")


def test_relative_import_three_dots_resolves_call(tmp_path) -> None:
    # ``_relative_base`` (builder.py:225-229) with dots=3 from module
    # ``a.b.c.mod``. Two documented defects, both verified by the graph
    # the builder actually emits:
    #  - M1-B1 (off-by-one in ``_relative_base``): Python semantics give
    #    base ``a`` (target ``a.top``); ``parts[:len(parts)-(dots-1)]``
    #    yields ``['a','b']`` instead.
    #  - M1-B2 (``_parse_from_import``:201-208): the module path lives in
    #    a ``relative_import`` child (``import_prefix`` + inner
    #    ``dotted_name``), but the parser only scans *direct* children of
    #    ``import_from_statement`` for a ``dotted_name``, so ``mod_parts``
    #    stays empty and the *symbol* name is treated as the module.
    #    Combined: import edge dst is the synthetic ``<external>#a.b.thing``
    #    (base + mis-parsed "module"), not ``<external>#a.top``.
    # Despite the broken import binding (resolution step 4 never matches),
    # the ``calls`` edge still resolves via the repo-global index fallback
    # (step 5), which masks M1-B2 for unique symbols.
    _write_pkg_a(tmp_path)
    g = build_graph(tmp_path)  # must not raise (GraphError on unknown edge node)
    import_edges = [e for e in g.edges() if e.kind is EdgeKind.IMPORTS and e.src == "a/b/c/mod.py"]
    assert len(import_edges) == 1
    assert import_edges[0].dst == "<external>#a.b.thing"  # M1-B1 + M1-B2 combined target
    e = _find(g, "a/b/c/mod.py", "a/top.py#thing")
    assert e is not None
    assert e.resolution is CallResolution.RESOLVED
    # The import binding never reached the real module node.
    assert not any(
        e.kind is EdgeKind.IMPORTS and e.src == "a/b/c/mod.py" and e.dst == "a/top.py"
        for e in g.edges()
    )
    report = build_report(tmp_path)
    assert report.unresolved_imports == []
    assert g.node("a/top.py#thing").kind is NodeKind.FUNCTION


def test_relative_import_exceeding_package_depth_graceful(tmp_path) -> None:
    # Two dots from a top-level module (no parent package). Contract: no
    # crash; import edge recorded as external; call edge unresolved.
    # Actual edges pin the documented behavior:
    #  - ``_relative_base`` clamps the over-depth base to ``[]`` via
    #    ``max(len(parts)-(dots-1), 0)`` (builder.py:225-229);
    #  - M1-B2: the real module path (``mod.nope``) is lost in
    #    ``_parse_from_import``, so the external import dst is built from
    #    the *symbol* name, not the base + module.
    _write(tmp_path, "mod.py", "from ..mod.nope import thing\nthing()\n")
    g = build_graph(tmp_path)
    import_edges = [e for e in g.edges() if e.kind is EdgeKind.IMPORTS and e.src == "mod.py"]
    assert len(import_edges) == 1
    assert import_edges[0].dst == "<external>#thing"
    e = _find(g, "mod.py", "<external>#thing")
    assert e is not None
    assert e.resolution is CallResolution.UNRESOLVED
    report = build_report(tmp_path)
    assert report.resolution.get("unresolved", 0) >= 1
    # The import was mis-parsed (module not None), so it is not surfaced
    # in ``unresolved_imports`` either (M1-B2).
    assert report.unresolved_imports == []
