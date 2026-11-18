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
    assert build_report(tmp_path).merged_redefinitions == 0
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
    # ``thing`` is defined in TWO sibling modules so the repo-global index
    # carries two candidates. That makes the calls edge *depend* on the
    # import-binding resolution step (step 4) to pick ``a.top``: without the
    # binding the builder falls back to the repo-global index (step 5) and
    # the shared symbol degrades to ``ambiguous``.
    _write(tmp_path, "a/top.py", "def thing():\n    return 1\n")
    _write(tmp_path, "a/other.py", "def thing():\n    return 2\n")
    _write(tmp_path, "a/b/c/mod.py", "from ...top import thing\nthing()\n")


def test_relative_import_three_dots_resolves_call(tmp_path) -> None:
    # ``_relative_base`` + ``_parse_from_import`` (builder.py) with dots=3
    # from module ``a.b.c.mod``. Python semantics: three leading dots from
    # ``a.b.c.mod`` resolve against the grandparent package, so
    # ``from ...top import thing`` binds the module ``a.top`` (base ``a``).
    #  - M1-B1: ``_relative_base`` must return ``parts[:len(parts)-dots]``
    #    (== ``['a']`` for dots=3), not the off-by-one ``['a','b']``.
    #  - M1-B2: ``_parse_from_import`` must read the module path from the
    #    nested ``relative_import`` node (``import_prefix`` + inner
    #    ``dotted_name``) so the import binding targets ``a.top``.
    # The import edge must therefore target the real ``a/top.py`` module
    # node, and the calls edge must be RESOLVED through the import-binding
    # step (step 4) to ``a/top.py#thing`` -- not ``ambiguous`` (shared
    # symbol via the repo-global fallback) and not an external fallback.
    _write_pkg_a(tmp_path)
    g = build_graph(tmp_path)  # must not raise (GraphError on unknown edge node)
    import_edges = [e for e in g.edges() if e.kind is EdgeKind.IMPORTS and e.src == "a/b/c/mod.py"]
    assert len(import_edges) == 1
    assert import_edges[0].dst == "a/top.py"  # relative from-import binds module a.top
    e = _find(g, "a/b/c/mod.py", "a/top.py#thing")
    assert e is not None
    assert e.resolution is CallResolution.RESOLVED  # bound, not ambiguous / external
    # The binding is unambiguous even though ``thing`` is shared repo-globally:
    # no calls edge points at the other ``thing`` definition.
    assert not any(
        e.kind is EdgeKind.CALLS and e.src == "a/b/c/mod.py" and e.dst == "a/other.py#thing"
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
    #    ``max(len(parts)-dots, 0)`` (builder.py);
    #  - ``_parse_from_import`` reads the module path from the nested
    #    ``relative_import`` node, so the external import dst is the real
    #    module path ``mod.nope`` (base ``[]`` + ``mod.nope``), not the
    #    symbol name. The call edge still maps the unknown symbol to the
    #    synthetic ``<external>#thing`` function node and stays unresolved.
    _write(tmp_path, "mod.py", "from ..mod.nope import thing\nthing()\n")
    g = build_graph(tmp_path)
    import_edges = [e for e in g.edges() if e.kind is EdgeKind.IMPORTS and e.src == "mod.py"]
    assert len(import_edges) == 1
    assert import_edges[0].dst == "<external>#mod.nope"
    e = _find(g, "mod.py", "<external>#thing")
    assert e is not None
    assert e.resolution is CallResolution.UNRESOLVED
    report = build_report(tmp_path)
    assert report.resolution.get("unresolved", 0) >= 1
    # The import parsed to a real (but absent) module path (module not None),
    # so it is not surfaced in ``unresolved_imports`` either.
    assert report.unresolved_imports == []


def test_instance_field_constructor_assignment_resolution(tmp_path) -> None:
    # PyCG field-type assignment relation: self.<attr> = TargetClass(...) in __init__
    # enables chained call self.<attr>.<method>() to resolve to TargetClass.<method>.
    _write(
        tmp_path,
        "service.py",
        "class Helper:\n"
        "    def do_work(self):\n"
        "        return 42\n"
        "\n"
        "class Client:\n"
        "    def __init__(self):\n"
        "        self.helper = Helper()\n"
        "    def run(self):\n"
        "        return self.helper.do_work()\n",
    )
    g = build_graph(tmp_path)
    e = _find(g, "service.py#Client.run", "service.py#Helper.do_work")
    assert e is not None
    assert e.resolution is CallResolution.RESOLVED


def test_c3_diamond_inheritance_prefers_right_branch_before_shared_base(tmp_path) -> None:
    # C3 MRO (Barrett et al., OOPSLA 1996) for D(B, C) where B(A), C(A) is [D, B, C, A],
    # whereas DFS pre-order visits [D, B, A, C] and wrongly resolves self.m() to A.m.
    _write(
        tmp_path,
        "diamond.py",
        "class A:\n"
        "    def m(self):\n"
        "        return 1\n"
        "\n"
        "class B(A):\n"
        "    pass\n"
        "\n"
        "class C(A):\n"
        "    def m(self):\n"
        "        return 2\n"
        "\n"
        "class D(B, C):\n"
        "    def run(self):\n"
        "        return self.m()\n",
    )
    g = build_graph(tmp_path)
    e_c = _find(g, "diamond.py#D.run", "diamond.py#C.m")
    assert e_c is not None
    assert e_c.resolution is CallResolution.RESOLVED
    assert _find(g, "diamond.py#D.run", "diamond.py#A.m") is None


def test_cross_module_inherited_method_and_dotted_aliased_bases(tmp_path) -> None:
    _write(
        tmp_path,
        "base.py",
        "class Base:\n    def ping(self):\n        return 1\n\nclass Mid(Base):\n    pass\n",
    )
    _write(
        tmp_path,
        "child_mod.py",
        "import base\n"
        "from base import Mid as AliasedMid\n"
        "\n"
        "class DirectChild(base.Base):\n"
        "    def run(self):\n"
        "        return self.ping()\n"
        "\n"
        "class DeepChild(AliasedMid):\n"
        "    def run(self):\n"
        "        return self.ping()\n",
    )
    g = build_graph(tmp_path)
    e1 = _find(g, "child_mod.py#DirectChild.run", "base.py#Base.ping")
    e2 = _find(g, "child_mod.py#DeepChild.run", "base.py#Base.ping")
    assert e1 is not None and e1.resolution is CallResolution.RESOLVED
    assert e2 is not None and e2.resolution is CallResolution.RESOLVED


def test_c3_inconsistent_or_cyclic_bases_never_crash(tmp_path) -> None:
    _write(
        tmp_path,
        "odd.py",
        "class X:\n    pass\nclass Y:\n    pass\n"
        "class A(X, Y):\n    pass\n"
        "class B(Y, X):\n    pass\n"
        "class Bad(A, B):\n    def f(self):\n        return self.missing()\n"
        "class SelfCycle(SelfCycle):\n    def g(self):\n        return self.missing()\n",
    )
    g = build_graph(tmp_path)
    assert g.has_node("odd.py#Bad.f")
    assert g.has_node("odd.py#SelfCycle.g")


def test_public_extract_and_refresh_definition_spans() -> None:
    from patchwork.m1_graph import extract_definition_spans, refresh_definition_span

    src = "\ufeffdef top():\n    return 0\n\nclass C:\n    def m(self):\n        return 1\n"
    spans = extract_definition_spans("mod.py", src)
    assert [nid for nid, _kind, _sp in spans] == ["mod.py#top", "mod.py#C", "mod.py#C.m"]
    refreshed_top = refresh_definition_span(src, "mod.py", 1, 0)
    assert refreshed_top is not None
    assert refreshed_top.start_line == 1 and refreshed_top.start_col == 0
    refreshed = refresh_definition_span(src, "mod.py", 5, 4)
    assert refreshed is not None
    assert refreshed.start_line == 5 and refreshed.start_col == 4
    assert extract_definition_spans("bad.py", "def broken(:\n") == ()
    assert refresh_definition_span("def broken(:\n", "bad.py", 1, 0) is None
