"""M1 builder: merge-on-collision for conditional redefinitions.

Red-to-green coverage for the M1 builder defect surfaced by the E4b-3
SWE-bench Pro run: ``build_graph`` raised ``GraphError: duplicate node id``
on real qutebrowser sources because a single module can legitimately define
the same ``(path, qualname)`` more than once. The tests are built from
*trimmed real patterns* observed in the cached qutebrowser workspaces:

* ``tests/end2end/fixtures/webserver_sub.py`` — ``WSGIServer.ready`` is
  defined twice: a ``@property`` getter and a ``@ready.setter`` (a genuine
  runtime redefinition; the last ``def`` is the runtime-visible binding).
* ``qutebrowser/keyinput/keyutils.py`` — ``KeySequence.__getitem__`` is
  defined by two ``@typing.overload`` stubs plus the implementation (the
  qualified ``@typing.overload`` spelling was missed by the bare-identifier
  ``_is_overload`` check, so the stubs leaked and collided).
* Unconditional module-level redefinition (a ``def`` / ``class`` restated at
  the same nesting level) — the general form of the same name-rebinding.

Policy under test (documented in :mod:`patchwork.m1_graph.builder`): a second
definition of the same ``(path, qualname)`` does NOT create a new node; the
existing node's span / source are updated to the later (runtime-visible)
definition and the edges contributed by both definitions are kept. This is a
merge in the *builder* — ``Graph.add_node``'s unique-id invariant stays
intact and its contract test (``test_graph.test_node_ids_unique``) is
untouched.
"""

from __future__ import annotations

from pathlib import Path

from patchwork.m1_graph import (
    EdgeKind,
    NodeKind,
    build_graph,
    build_report,
)


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))


# -- (a) property getter + @<name>.setter (real: webserver_sub.py) ---------
def test_property_getter_setter_merge_single_node(tmp_path) -> None:
    # Trimmed from webserver_sub.py: WSGIServer.ready is a @property getter
    # plus a @ready.setter. The getter calls ``a``; the setter calls ``b``.
    # Post-fix: exactly ONE function node for WSGIServer.ready; its span and
    # source come from the *later* (setter) definition; both call edges
    # survive (a union over both definitions); the contains edge is singular.
    src = (
        "def a():\n    return 1\n"
        "def b():\n    return 2\n"
        "class WSGIServer:\n"
        "    @property\n"
        "    def ready(self):\n"
        "        return a()\n"
        "    @ready.setter\n"
        "    def ready(self, value):\n"
        "        b()\n"
        "        self._ready = value\n"
    )
    _write(tmp_path, "fixtures/webserver_sub.py", src)
    g = build_graph(tmp_path)  # pre-fix this raised GraphError("duplicate node id")
    node_id = "fixtures/webserver_sub.py#WSGIServer.ready"

    funcs = [n for n in g.nodes() if n.kind is NodeKind.FUNCTION]
    ids = [n.id for n in funcs]
    assert ids.count(node_id) == 1  # exactly one node per (path, qualname)
    assert sorted(ids) == sorted(
        {
            "fixtures/webserver_sub.py#WSGIServer.ready",
            "fixtures/webserver_sub.py#a",
            "fixtures/webserver_sub.py#b",
        }
    )

    n = g.node(node_id)
    # Span/source from the LATER (setter) definition, not the getter.
    # ``def ready(self, value):`` is line 10 (getter is line 7); decorators
    # are excluded from the span so the merge points at the setter's ``def``.
    assert n.span.start_line == 10
    assert n.source is not None
    assert "def ready(self, value):" in n.source
    assert "b()" in n.source

    # Union of call edges contributed by BOTH definitions is kept.
    call_dsts = {e.dst for e in g.edges() if e.kind is EdgeKind.CALLS and e.src == node_id}
    assert call_dsts == {
        "fixtures/webserver_sub.py#a",
        "fixtures/webserver_sub.py#b",
    }
    # The contains edge into the merged node is singular (set-valued).
    contains = [e for e in g.edges() if e.kind is EdgeKind.CONTAINS and e.dst == node_id]
    assert [(e.src, e.dst) for e in contains] == [("fixtures/webserver_sub.py#WSGIServer", node_id)]

    report = build_report(tmp_path)
    assert report.merged_redefinitions == 1


# -- (a) unconditional module-level function redefinition --------------------
def test_module_level_func_shadow_merge(tmp_path) -> None:
    # ``f`` is restated at module level; the later definition rebinds the
    # single node.
    src = "def f():\n    return 'first'\ndef f():\n    return 'second'\n"
    _write(tmp_path, "mod.py", src)
    g = build_graph(tmp_path)
    n = g.node("mod.py#f")
    assert [x.id for x in g.nodes() if x.kind is NodeKind.FUNCTION] == ["mod.py#f"]
    assert n.span.start_line == 3  # the later definition
    assert n.source is not None
    assert "second" in n.source
    assert build_report(tmp_path).merged_redefinitions == 1


# -- (a) unconditional module-level class redefinition ----------------------
def test_module_level_class_shadow_merge(tmp_path) -> None:
    # ``C`` is restated at module level. The later class wins the span, and
    # its method becomes the single definition under ``C``.
    src = "class C:\n    pass\nclass C:\n    def m(self):\n        return 1\n"
    _write(tmp_path, "c.py", src)
    g = build_graph(tmp_path)
    classes = [n for n in g.nodes() if n.kind is NodeKind.CLASS]
    assert [n.id for n in classes] == ["c.py#C"]
    n = g.node("c.py#C")
    assert n.span.start_line == 3  # the later class
    assert g.has_node("c.py#C.m")  # the later class's method is present
    assert build_report(tmp_path).merged_redefinitions == 1


# -- (b-reconciled) qualified @typing.overload stubs are skipped ------------
def test_typing_overload_stubs_skipped(tmp_path) -> None:
    # Trimmed from keyutils.py: two @typing.overload stubs + the
    # implementation. The qualified spelling must be recognised by
    # ``_is_overload`` (the bare-identifier match alone misses it) and the
    # stubs are SKIPPED — not merged — so the surviving node is the
    # implementation and ``merged_redefinitions`` stays 0.
    src = (
        "import typing\n"
        "class KeySequence:\n"
        "    @typing.overload\n"
        "    def __getitem__(self, item: int) -> int: ...\n"
        "    @typing.overload\n"
        "    def __getitem__(self, item: slice) -> 'KeySequence': ...\n"
        "    def __getitem__(self, item):\n"
        "        return 1\n"
    )
    _write(tmp_path, "keyutils.py", src)
    g = build_graph(tmp_path)  # pre-fix raised GraphError("duplicate node id")
    funcs = [n for n in g.nodes() if n.kind is NodeKind.FUNCTION]
    assert [n.id for n in funcs] == ["keyutils.py#KeySequence.__getitem__"]
    n = g.node("keyutils.py#KeySequence.__getitem__")
    # The surviving node is the implementation, not a ``...`` stub.
    assert n.source is not None
    assert "return 1" in n.source
    # Skipped, not merged: no merge was recorded for this file.
    assert build_report(tmp_path).merged_redefinitions == 0


# -- determinism: two builds of a colliding source are byte-identical --------
def test_merge_deterministic_two_builds(tmp_path) -> None:
    src = (
        "def a():\n    return 1\n"
        "class W:\n"
        "    @property\n"
        "    def ready(self):\n"
        "        return a()\n"
        "    @ready.setter\n"
        "    def ready(self, value):\n"
        "            self._ready = value\n"
    )
    _write(tmp_path, "w.py", src)
    assert build_graph(tmp_path).sha256() == build_graph(tmp_path).sha256()
