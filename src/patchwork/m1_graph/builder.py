"""M1: scope-aware code property graph builder with C3 MRO call resolution.

``build_graph(root)`` ingests Python source files via tree-sitter-python and
emits a deterministic :class:`~patchwork.m1_graph.graph.Graph` of module, class,
function, and field nodes linked by ``contains``, ``defines``, ``imports``,
``calls``, and ``inherits`` edges (a class -> each resolved in-repo base class).

Call resolution walks the lexical scope chain (nested function -> enclosing
function -> enclosing class via C3 MRO [Barrett et al., OOPSLA 1996,
DOI: 10.1145/236337.236343] -> module scope -> import bindings -> repo-global
-> ``<external>``) and records every call edge with ``resolved``,
``ambiguous``, or ``unresolved`` status. Repeated same-qualname definitions
(conditional shims or ``@property``/setter pairs) merge onto one node id;
``@overload`` stubs and unparseable files are skipped fail-soft.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

import tree_sitter

from .graph import (
    CallResolution,
    Edge,
    EdgeKind,
    Graph,
    Node,
    NodeKind,
    Span,
    byte_to_col,
)
from .ingest import IngestResult, ingest
from .language import get_parser

EXTERNAL = "<external>"

# Compound statements that own a body block plus the branch clauses that own
# one (used by the F6 "effective end" walk to reach the last real statement).
_COMPOUND_TYPES = {
    "function_definition",
    "class_definition",
    "if_statement",
    "try_statement",
    "for_statement",
    "while_statement",
    "with_statement",
    "match_statement",
}
_CLAUSE_TYPES = {"elif_clause", "else_clause", "except_clause", "finally_clause", "case_clause"}


def _spine_statement(node: tree_sitter.Node) -> tree_sitter.Node:
    """Descend to the last *non-comment* statement of ``node``'s body.

    Follows the right-hand spine of compound statements (the last ``block``
    or branch clause) and returns the last child that is a real statement
    (a comment is never a statement). This is the statement whose end point
    a LibCST ``FunctionDef``/``ClassDef`` range terminates at.
    """
    if node.type == "block":
        stmts = [c for c in node.children if c.type != "comment"]
        if not stmts:
            return node
        return _spine_statement(stmts[-1])
    if node.type in _COMPOUND_TYPES or node.type in _CLAUSE_TYPES:
        kids = [c for c in node.children if c.type == "block" or c.type in _CLAUSE_TYPES]
        if kids:
            last = kids[-1]
            if last.type == "block":
                return _spine_statement(last)
            block = [c for c in last.children if c.type == "block"]
            if block:
                return _spine_statement(block[-1])
    return node


def _effective_end(node: tree_sitter.Node) -> tuple[int, int]:
    """``(row, byte)`` end point that matches a LibCST def/class range.

    tree-sitter folds trailing ``#`` comments into a definition's raw extent,
    but LibCST's ``FunctionDef``/``ClassDef`` range ends at the last real
    statement (a trailing comment on the final line — inline or standalone —
    is *not* part of the definition). For a def/class with a body, return the
    end point of that last non-comment statement; otherwise (one-line bodies
    with no trailing comment, or statements without a block) fall back to the
    node's own end point. ``row`` is 0-based.
    """
    if node.type in ("function_definition", "class_definition"):
        body = node.child_by_field_name("body")
        if body is not None and body.type == "block":
            stmt = _spine_statement(body)
            return (int(stmt.end_point[0]), int(stmt.end_byte))
    return (int(node.end_point[0]), int(node.end_byte))


def _text(node: tree_sitter.Node | None) -> str:
    if node is None or node.text is None:
        return ""
    return node.text.decode("utf-8", "replace")


def _span(path: str, node: tree_sitter.Node, text: str) -> Span:
    """Span of ``node`` in M1 coordinates (F6).

    Line/col fields are 1-based line / 0-based *code-point* column — the
    coordinate system LibCST's ``PositionProvider`` reports — converted
    from tree-sitter's byte-based ``(row, column)`` points via
    :meth:`Span.byte_to_col` against the source ``text``. Byte fields are
    tree-sitter's UTF-8 offsets.

    The end point is the *effective* end: for a def/class with a body, the
    end of the last non-comment statement, not the raw node extent (which
    tree-sitter folds trailing ``#`` comments into). This matches LibCST's
    ``FunctionDef``/``ClassDef`` range, whose end excludes trailing comments.
    """
    end_row, end_byte = _effective_end(node)
    return Span(
        path=path,
        start_byte=int(node.start_byte),
        end_byte=end_byte,
        start_line=int(node.start_point[0]) + 1,
        start_col=byte_to_col(text, int(node.start_point[0]) + 1, int(node.start_byte), path),
        end_line=end_row + 1,
        end_col=byte_to_col(text, end_row + 1, end_byte, path),
    )


def _docstring(body: tree_sitter.Node | None) -> str | None:
    if body is None:
        return None
    for child in body.children:
        if child.type == "expression_statement":
            inner = child.children[0] if child.children else None
            if inner is not None and inner.type == "string":
                return _text(inner).strip("\"'")
        else:
            break
    return None


@dataclass(frozen=True)
class _Import:
    local_name: str
    module: str | None  # resolved module name, or None if unresolvable
    symbol: str | None  # for ``from mod import sym``
    is_module: bool  # True if the binding names a module (import a.b / from . import x)


@dataclass
class _ModuleInfo:
    path: str
    module_name: str
    text: str = ""  # full source text of the module (for F6 column translation)
    funcs: dict[str, str] = field(default_factory=dict)  # name -> node_id (module-level)
    classes: dict[str, str] = field(default_factory=dict)  # name -> node_id
    class_methods: dict[str, dict[str, str]] = field(default_factory=dict)  # class_id -> {name: id}
    class_fields: dict[str, dict[str, str]] = field(default_factory=dict)
    class_bases: dict[str, list[str]] = field(default_factory=dict)  # class_id -> [base names]
    # PyCG-grounded field-type relation: class_id -> {attr -> target type symbol}.
    # Recorded when a class assigns a field to a constructor call
    # (``self.<attr> = <Target>(...)`` in a method, or ``<attr> = <Target>(...)``
    # at class body level). The value is the *bare target symbol* (the trailing
    # dotted segment, e.g. ``CaseInsensitiveDict``), resolved to a class at
    # call-resolution time. This is what lets ``self.<attr>.<method>()`` be
    # resolved against the target class's methods instead of mapping to
    # ``<external>`` (Salis et al., ICSE 2021).
    class_field_types: dict[str, dict[str, str]] = field(default_factory=dict)
    imports: list[_Import] = field(default_factory=list)
    func_parent: dict[str, str | None] = field(default_factory=dict)
    func_nested: dict[str, dict[str, str]] = field(default_factory=dict)  # func_id -> {name: id}


@dataclass
class _Ctx:
    func_id: str | None
    func_qualname: str | None
    class_id: str | None
    class_qualname: str | None
    is_class_body: bool


@dataclass(frozen=True)
class _CallSite:
    src: str
    info: _ModuleInfo
    ctx: _Ctx
    kind: str  # "bare" | "attr"
    name: str
    base: str = ""


@dataclass
class BuildReport:
    files_total: int = 0
    files_ok: int = 0
    files_skipped: list[tuple[str, str]] = field(default_factory=list)
    node_counts: dict[str, int] = field(default_factory=dict)
    edge_counts: dict[str, int] = field(default_factory=dict)
    resolution: dict[str, int] = field(default_factory=dict)
    unresolved_imports: list[str] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)
    #: Number of times a later definition re-bound an already-emitted
    #: ``(path, qualname)`` node via merge-on-collision (the count of merges,
    #: i.e. one less than the number of definitions for each collided name).
    #: Zero for sources with no conditional redefinition. Exposed so the build
    #: report is observable: a non-zero value means the merge policy fired.
    merged_redefinitions: int = 0

    def to_dict(self) -> dict[str, object]:
        return {
            "files_total": self.files_total,
            "files_ok": self.files_ok,
            "files_skipped": self.files_skipped,
            "node_counts": self.node_counts,
            "edge_counts": self.edge_counts,
            "resolution": self.resolution,
            "unresolved_imports": self.unresolved_imports,
            "timings": self.timings,
            "merged_redefinitions": self.merged_redefinitions,
        }


class _Builder:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.graph = Graph()
        self.report = BuildReport()
        self.parser = get_parser("python")
        self.module_index: dict[str, str] = {}  # module name -> path
        self.path_to_module: dict[str, str] = {}
        self.modules: dict[str, _ModuleInfo] = {}
        self.global_index: dict[str, list[str]] = {}  # top-level name -> [node ids]
        self._external: set[str] = set()
        self._pending_imports: list[tuple[str, str, str | None]] = []  # (src, module, symbol)
        self._call_sites: list[_CallSite] = []
        self._class_index: dict[str, str] = {}  # class name -> class node id (repo-global)

    # -- node helpers -------------------------------------------------------
    def _add_node(self, node: Node) -> None:
        """Add ``node``, merging into an existing same-id node instead of raising.

        Implements the module's merge-on-collision policy: a node id
        (``path#qualname``) can legitimately appear twice in a module when the
        source redefines the same name (a ``@property`` + its
        ``@<name>.setter``, an ``if sys.platform`` / ``try``/``except`` import
        shim, or an unconditional shadow). The first definition creates the
        node; a later one re-binds it (:meth:`Graph.update_node`) — the span /
        docstring / source become those of the later (runtime-visible)
        definition, and no second node is created. :meth:`Graph.add_node`'s
        unique-id invariant is never triggered because we never call it with a
        duplicated id. Structural edges already de-duped in the graph; the
        per-definition call/import edges are kept (see ``Graph.add_edge``).
        """
        if self.graph.has_node(node.id):
            self.graph.update_node(node)
            self.report.merged_redefinitions += 1
            return
        self.graph.add_node(node)
        key = node.kind.value
        self.report.node_counts[key] = self.report.node_counts.get(key, 0) + 1

    def _add_edge(self, edge: Edge) -> None:
        if self.graph.add_edge(edge):
            key = edge.kind.value
            self.report.edge_counts[key] = self.report.edge_counts.get(key, 0) + 1

    def _ensure_external(self, name: str, kind: NodeKind) -> str:
        node_id = f"{EXTERNAL}#{name}"
        if node_id not in self._external:
            self._external.add(node_id)
            self._add_node(Node(node_id, kind, Span(EXTERNAL, 0, 0, 1, 0, 1, 0), docstring=None))
        return node_id

    def _module_node_id(self, module_name: str) -> str | None:
        path = self.module_index.get(module_name)
        return path  # module node id == path

    # -- import parsing -----------------------------------------------------
    def _parse_imports(self, info: _ModuleInfo, root_node: tree_sitter.Node) -> None:
        for child in root_node.children:
            if child.type == "import_statement":
                self._parse_plain_import(info, child)
            elif child.type == "import_from_statement":
                self._parse_from_import(info, child)

    def _parse_plain_import(self, info: _ModuleInfo, node: tree_sitter.Node) -> None:
        for c in node.children:
            if c.type == "dotted_name":
                mod = _text(c).replace(".", ".")
                top = mod.split(".")[0]
                info.imports.append(_Import(top, mod, None, True))
            elif c.type == "aliased_import":
                parts = [x for x in c.children if x.type in ("dotted_name", "identifier")]
                if len(parts) == 2:
                    mod = _text(parts[0])
                    alias = _text(parts[1])
                    info.imports.append(_Import(alias, mod, None, True))

    def _parse_from_import(self, info: _ModuleInfo, node: tree_sitter.Node) -> None:
        dots = 0
        mod_parts: list[str] = []
        names: list[tuple[str, str | None]] = []  # (local, original)
        seen_import_kw = False
        for c in node.children:
            if c.type == "relative_import":
                # Relative from-import: the level is the nested ``import_prefix``
                # (leading dots) and the module path (if any) is a nested
                # ``dotted_name`` inside this node (e.g. ``from ..mod.nope
                # import x`` -> ``mod.nope``). Descend to collect both; the
                # module path is NOT a direct child of ``import_from_statement``.
                for rc in c.children:
                    if rc.type == "import_prefix":
                        dots = _text(rc).count(".")
                    elif rc.type == "dotted_name":
                        mod_parts = _text(rc).split(".")
            elif c.type == "import":
                seen_import_kw = True
            elif c.type == "dotted_name" and not seen_import_kw:
                mod_parts = _text(c).split(".")
            elif seen_import_kw and c.type == "dotted_name":
                names.append((_text(c), None))
            elif seen_import_kw and c.type == "aliased_import":
                parts = [x for x in c.children if x.type in ("dotted_name", "identifier")]
                if len(parts) == 2:
                    names.append((_text(parts[1]), _text(parts[0])))
        if dots == 0 and not mod_parts:
            return
        base = self._relative_base(info.module_name, dots)
        for local, original in names:
            if mod_parts:
                target = ".".join(base + mod_parts)
                info.imports.append(_Import(local, target, original or local, False))
            else:
                target = ".".join(base + [local])
                info.imports.append(_Import(local, target, None, True))

    def _relative_base(self, module_name: str, dots: int) -> list[str]:
        parts = module_name.split(".") if module_name else []
        if dots == 0:
            # Absolute import: keep the dotted parts as-is.
            return parts[: max(len(parts) - 1, 0)]
        # Relative import: Python drops `dots` levels of the *importer's*
        # package path, so N dotted parts with d leading dots -> parts[:N-d]
        # (d == 1 gives parts[:N-1]).
        return parts[: max(len(parts) - dots, 0)]

    # -- structural walk ----------------------------------------------------
    def _build_module(self, path: str, text: str) -> bool:
        module_name = self.path_to_module.get(path, path)
        info = _ModuleInfo(path=path, module_name=module_name, text=text)
        self.modules[path] = info
        self._add_node(Node(path, NodeKind.MODULE, Span(path, 0, len(text.encode()), 1, 0, 1, 0)))

        tree = self.parser.parse(text.encode("utf-8"))
        if tree.root_node.has_error:
            self.report.files_skipped.append((path, "syntax-error"))
            return False

        self._walk_module(info, tree)
        return True

    def _walk_module(self, info: _ModuleInfo, tree: tree_sitter.Tree) -> None:
        """Run the structural walk on an already-parsed tree.

        Shared by :meth:`_build_module` (disk-backed build) and the in-memory
        :func:`parse_functions` front-end so both use identical qualname / span
        / decorator semantics.
        """
        self._parse_imports(info, tree.root_node)
        self._visit(tree.root_node, _Ctx(None, None, None, None, False), info)
        self._finalize_module(info)

    def _visit(self, node: tree_sitter.Node, ctx: _Ctx, info: _ModuleInfo) -> None:
        for child in node.children:
            t = child.type
            if t == "decorated_definition":
                # ``@decorator def/class``: the inner definition node carries
                # the ``def``/``class`` line (decorators are excluded from the
                # span, matching LibCST's FunctionDef/ClassDef positions).
                # Skip ``@overload`` stubs: they are type-checking declarations
                # (body is ``...``) that duplicate the runtime implementation's
                # qualname and would violate the unique-node-id invariant.
                if self._is_overload(child):
                    continue
                inner = next(
                    (
                        c
                        for c in child.children
                        if c.type in ("function_definition", "class_definition")
                    ),
                    None,
                )
                if inner is not None:
                    if inner.type == "class_definition":
                        self._handle_class(inner, ctx, info)
                    else:
                        self._handle_function(inner, ctx, info)
            elif t == "class_definition":
                self._handle_class(child, ctx, info)
            elif t == "function_definition":
                self._handle_function(child, ctx, info)
            elif t == "expression_statement" and ctx.is_class_body:
                self._handle_class_field(child, ctx, info)
                self._visit_calls(child, ctx, info)
            elif t == "expression_statement" and ctx.class_id is not None:
                # A ``self.<field> = <Target>(...)`` assignment inside a class
                # method (the PyCG local-assignment relation). Record the field's
                # target type symbol so later ``self.<field>.<method>()`` calls
                # can be resolved against the target class.
                self._handle_method_field(child, ctx, info)
                self._visit_calls(child, ctx, info)
            else:
                self._visit_calls(child, ctx, info)

    def _handle_class(self, node: tree_sitter.Node, ctx: _Ctx, info: _ModuleInfo) -> None:
        name = _text(node.child_by_field_name("name"))
        if ctx.func_id is not None:
            qualname = f"{ctx.func_qualname}.{name}"
        elif ctx.class_qualname:
            qualname = f"{ctx.class_qualname}.{name}"
        else:
            qualname = name
        class_id = f"{info.path}#{qualname}"
        doc = _docstring(node.child_by_field_name("body"))
        self._add_node(Node(class_id, NodeKind.CLASS, _span(info.path, node, info.text), doc))
        parent = ctx.class_id or info.path
        self._add_edge(Edge(parent, class_id, EdgeKind.CONTAINS))
        info.classes[name] = class_id
        if ctx.class_id is None:
            self._register_global(name, class_id)
            self._class_index.setdefault(name, class_id)
        bases = self._class_bases(node)
        info.class_bases[class_id] = bases
        body = node.child_by_field_name("body")
        if body is not None:
            self._visit(body, _Ctx(ctx.func_id, ctx.func_qualname, class_id, qualname, True), info)

    @staticmethod
    def _is_overload(node: tree_sitter.Node) -> bool:
        """Return True if a ``decorated_definition`` carries an ``@overload`` decorator.

        ``@overload`` functions are type-checking stubs (body ``...``) that
        share a qualname with the runtime implementation.  Including both
        would violate the unique-node-id invariant, so the stub is skipped.

        Recognises both the bare ``@overload`` (a top-level ``identifier``)
        and the qualified ``@typing.overload`` (an ``attribute`` whose
        trailing ``identifier`` is ``overload``). The qualified form is
        required: real codebases (e.g. qutebrowser ``keyutils.py``) spell the
        import as ``import typing`` and decorate with ``@typing.overload``,
        and the bare-identifier match alone misses them, letting the stub
        collide with the implementation's qualname.
        """
        for c in node.children:
            if c.type != "decorator":
                continue
            for d in c.children:
                if d.type == "identifier" and d.text == b"overload":
                    return True
                if d.type == "attribute":
                    tail = d.child_by_field_name("attribute")
                    if tail is not None and tail.text == b"overload":
                        return True
        return False

    def _class_bases(self, node: tree_sitter.Node) -> list[str]:
        bases: list[str] = []
        for c in node.children:
            if c.type == "argument_list":
                for arg in c.children:
                    if arg.type == "identifier":
                        bases.append(_text(arg))
                    elif arg.type == "attribute":
                        bases.append(_text(arg))
        return bases

    def _handle_function(self, node: tree_sitter.Node, ctx: _Ctx, info: _ModuleInfo) -> None:
        name = _text(node.child_by_field_name("name"))
        if ctx.func_id is not None:
            qualname = f"{ctx.func_qualname}.{name}"
        elif ctx.class_qualname:
            qualname = f"{ctx.class_qualname}.{name}"
        else:
            qualname = name
        func_id = f"{info.path}#{qualname}"
        doc = _docstring(node.child_by_field_name("body"))
        # M2 needs the function body for lexical localization and M3 needs
        # the retrieved source as context. Keeping the exact span text on
        # function nodes makes the serialized graph self-contained.
        self._add_node(
            Node(
                func_id,
                NodeKind.FUNCTION,
                _span(info.path, node, info.text),
                doc,
                source=_text(node),
            )
        )
        parent = ctx.class_id or ctx.func_id or info.path
        self._add_edge(Edge(parent, func_id, EdgeKind.CONTAINS))
        if ctx.class_id is not None:
            info.class_methods.setdefault(ctx.class_id, {})[name] = func_id
        elif ctx.func_id is None:
            info.funcs[name] = func_id
            self._register_global(name, func_id)
        if ctx.func_id is not None:
            info.func_nested.setdefault(ctx.func_id, {})[name] = func_id
        info.func_parent[func_id] = ctx.func_id
        body = node.child_by_field_name("body")
        if body is not None:
            new_ctx = _Ctx(func_id, qualname, ctx.class_id, ctx.class_qualname, False)
            self._visit(body, new_ctx, info)

    def _handle_class_field(self, node: tree_sitter.Node, ctx: _Ctx, info: _ModuleInfo) -> None:
        if ctx.class_id is None:
            return
        for c in node.children:
            if c.type == "assignment":
                lhs = c.child_by_field_name("left")
                if lhs is not None and lhs.type == "identifier":
                    fname = _text(lhs)
                    field_id = f"{info.path}#{ctx.class_qualname}.{fname}"
                    self._add_node(Node(field_id, NodeKind.FIELD, _span(info.path, c, info.text)))
                    self._add_edge(Edge(ctx.class_id, field_id, EdgeKind.DEFINES))
                    info.class_fields.setdefault(ctx.class_id, {})[fname] = field_id
                    # PyCG field-type: ``<attr> = <Target>(...)`` at class-body
                    # level means instances carry a field of type ``Target``.
                    target = self._constructor_target(c)
                    if target is not None:
                        info.class_field_types.setdefault(ctx.class_id, {})[fname] = target
                break

    def _handle_method_field(self, node: tree_sitter.Node, ctx: _Ctx, info: _ModuleInfo) -> None:
        """Record a ``self.<attr> = <Target>(...)`` field-type inside a class method.

        ``ctx.class_id`` is the enclosing class (set even inside method bodies);
        ``ctx.is_class_body`` is False here, distinguishing this from a
        class-body field. The value stored is the bare target type symbol so it
        can be resolved to a class (potentially in another module) at call time.
        """
        if ctx.class_id is None or ctx.func_id is None:
            return
        for c in node.children:
            if c.type != "assignment":
                continue
            lhs = c.child_by_field_name("left")
            if lhs is None or lhs.type != "attribute":
                continue
            obj = lhs.child_by_field_name("object")
            attr_node = lhs.child_by_field_name("attribute")
            if obj is None or _text(obj) not in ("self", "cls") or attr_node is None:
                continue
            target = self._constructor_target(c)
            if target is not None:
                info.class_field_types.setdefault(ctx.class_id, {})[_text(attr_node)] = target
            break

    @staticmethod
    def _constructor_target(assignment: tree_sitter.Node) -> str | None:
        """Return the bare target type symbol of a ``<lhs> = <Target>(...)`` call RHS.

        The RHS must be a *call* (a constructor); the callee's trailing segment
        is the type symbol (``CaseInsensitiveDict`` or, for a dotted call like
        ``threading.local``, ``local``). Non-call RHS values yield ``None`` —
        only constructor calls establish a usable field type.
        """
        rhs = assignment.child_by_field_name("right")
        if rhs is None or rhs.type != "call":
            return None
        fn = rhs.children[0] if rhs.children else None
        if fn is None:
            return None
        if fn.type == "identifier":
            return _text(fn)
        if fn.type == "attribute":
            return _text(fn.child_by_field_name("attribute"))
        return None

    def _register_global(self, name: str, node_id: str) -> None:
        self.global_index.setdefault(name, [])
        if node_id not in self.global_index[name]:
            self.global_index[name].append(node_id)

    def _finalize_module(self, info: _ModuleInfo) -> None:
        for imp in info.imports:
            if imp.module is None:
                self.report.unresolved_imports.append(imp.local_name)
                continue
            self._pending_imports.append((info.path, imp.module, imp.symbol))

    def _flush_imports(self) -> None:
        for src, module, _symbol in self._pending_imports:
            target = self._module_node_id(module)
            if target is None:
                target = self._ensure_external(module, NodeKind.MODULE)
            self._add_edge(Edge(src, target, EdgeKind.IMPORTS))

    # -- call collection + resolution --------------------------------------
    def _visit_calls(self, node: tree_sitter.Node, ctx: _Ctx, info: _ModuleInfo) -> None:
        for child in node.children:
            if child.type == "call":
                self._collect_call(child, ctx, info)
            self._visit_calls(child, ctx, info)

    def _collect_call(self, node: tree_sitter.Node, ctx: _Ctx, info: _ModuleInfo) -> None:
        fn = node.children[0] if node.children else None
        if fn is None:
            return
        src = ctx.func_id or ctx.class_id or info.path
        if fn.type == "identifier":
            self._call_sites.append(_CallSite(src, info, ctx, "bare", _text(fn)))
        elif fn.type == "attribute":
            obj = fn.child_by_field_name("object")
            attr_node = fn.child_by_field_name("attribute")
            base = _text(obj) if obj is not None else ""
            attr = _text(attr_node) if attr_node is not None else ""
            self._call_sites.append(_CallSite(src, info, ctx, "attr", attr, base))

    def _resolve_all(self) -> None:
        for site in self._call_sites:
            if site.kind == "bare":
                self._emit(site.src, self._resolve_bare(site.name, site.ctx, site.info))
            else:
                self._emit(site.src, self._resolve_attr(site.base, site.name, site.ctx, site.info))

    def _resolve_inherits(self) -> None:
        """Emit one ``inherits`` edge per resolved in-repo base class.

        Reuses the exact C3 MRO walk of the call resolver
        (:meth:`_c3_mro`), so the emitted base set is byte-identical to the
        hierarchy the call resolver follows (external / unresolved bases and
        self-loops are omitted by the graph's structural dedup and the MRO
        itself). Emitted after call resolution so it sees the complete
        module index and is deterministic across builds.
        """
        for info in self.modules.values():
            for class_id in sorted(info.classes.values()):
                for base_id in self._c3_mro(class_id)[1:]:
                    if base_id != class_id:
                        self._add_edge(Edge(class_id, base_id, EdgeKind.INHERITS))

    def _emit(self, src: str, result: tuple[CallResolution, str, tuple[str, ...]]) -> None:
        resolution, dst, candidates = result
        self._add_edge(Edge(src, dst, EdgeKind.CALLS, resolution=resolution, candidates=candidates))
        key = resolution.value
        self.report.resolution[key] = self.report.resolution.get(key, 0) + 1

    # -- C3 superclass linearization & cross-module resolution ---------------
    def _module_of(self, class_id: str) -> _ModuleInfo | None:
        """Return the owning ``_ModuleInfo`` for ``class_id``."""
        path = class_id.split("#", 1)[0]
        return self.modules.get(path)

    def _methods_of(self, class_id: str) -> dict[str, str]:
        info = self._module_of(class_id)
        return info.class_methods.get(class_id, {}) if info is not None else {}

    def _find_class_in_module(self, module: str | None, symbol: str) -> str | None:
        if module is None:
            return None
        path = self.module_index.get(module)
        if path is None:
            return None
        other = self.modules.get(path)
        if other is None:
            return None
        return other.classes.get(symbol) or other.classes.get(symbol.rsplit(".", 1)[-1])

    def _class_id_global(self, name: str) -> str | None:
        """Resolve a bare type symbol across the repo (top-level index first)."""
        if name in self._class_index:
            return self._class_index[name]
        for info in self.modules.values():
            if name in info.classes:
                return info.classes[name]
        return None

    def _resolve_type(self, name: str, info: _ModuleInfo) -> str | None:
        """Resolve a field's target type symbol to a class node id (in-module first)."""
        return self._resolve_base_class(name, info)

    def _resolve_base_class(self, base_expr: str, owner: _ModuleInfo) -> str | None:
        """Resolve a class base expression relative to ``owner`` module."""
        if "." not in base_expr:
            if base_expr in owner.classes:
                return owner.classes[base_expr]
            for imp in owner.imports:
                if not imp.is_module and imp.local_name == base_expr and imp.symbol is not None:
                    target = self._find_class_in_module(imp.module, imp.symbol)
                    if target is not None:
                        return target
            return self._class_id_global(base_expr)

        mod_part, sym = base_expr.rsplit(".", 1)
        for imp in owner.imports:
            if not imp.is_module or imp.module is None:
                continue
            if imp.local_name == mod_part or imp.module == mod_part:
                target = self._find_class_in_module(imp.module, sym)
                if target is not None:
                    return target
            elif mod_part.startswith(f"{imp.local_name}.") and mod_part in self.module_index:
                target = self._find_class_in_module(mod_part, sym)
                if target is not None:
                    return target
        # Support nested local class references like Outer.Inner.
        nested_id = f"{owner.path}#{base_expr}"
        if self.graph.has_node(nested_id):
            return nested_id
        return None

    @staticmethod
    def _c3_merge(sequences: list[list[str]]) -> list[str] | None:
        """Merge parent MRO lists using Barrett et al. (OOPSLA 1996) C3 ordering."""
        seqs = [list(seq) for seq in sequences if seq]
        out: list[str] = []
        while seqs:
            candidate: str | None = None
            for seq in seqs:
                head = seq[0]
                if not any(head in other[1:] for other in seqs):
                    candidate = head
                    break
            if candidate is None:
                return None
            out.append(candidate)
            next_seqs: list[list[str]] = []
            for seq in seqs:
                trimmed = [item for item in seq if item != candidate]
                if trimmed:
                    next_seqs.append(trimmed)
            seqs = next_seqs
        return out

    def _c3_mro(self, class_id: str, visiting: frozenset[str] = frozenset()) -> list[str]:
        """Compute repo-local C3 superclass linearization for ``class_id``.

        External/unresolved bases are omitted and active inheritance cycles or
        inconsistent static hierarchies fall back gracefully to left-to-right
        order so graph construction never fails.
        """
        if class_id in visiting:
            return []
        owner = self._module_of(class_id)
        if owner is None:
            return [class_id]

        next_visiting = visiting | {class_id}
        parent_ids: list[str] = []
        for base_expr in owner.class_bases.get(class_id, []):
            bid = self._resolve_base_class(base_expr, owner)
            if bid is not None and bid not in parent_ids:
                parent_ids.append(bid)

        if not parent_ids:
            return [class_id]

        parent_mros = [self._c3_mro(bid, next_visiting) for bid in parent_ids]
        merged = self._c3_merge([*parent_mros, parent_ids])
        if merged is not None:
            return [class_id, *merged]

        # Graceful left-to-right fallback for static C3-inconsistent hierarchies.
        seen = {class_id}
        fallback = [class_id]
        for seq in [*parent_mros, parent_ids]:
            for cid in seq:
                if cid not in seen:
                    seen.add(cid)
                    fallback.append(cid)
        return fallback

    def _resolve_bare(
        self, name: str, ctx: _Ctx, info: _ModuleInfo
    ) -> tuple[CallResolution, str, tuple[str, ...]]:
        # 1. local / enclosing nested functions
        fid = ctx.func_id
        while fid is not None:
            nested = info.func_nested.get(fid, {})
            if name in nested:
                return self._resolved(nested[name])
            fid = info.func_parent.get(fid)
        # 2. enclosing class via C3 MRO
        if ctx.class_id is not None:
            for cid in self._c3_mro(ctx.class_id):
                methods = self._methods_of(cid)
                if name in methods:
                    return self._resolved(methods[name])
        # 3. module-level function
        if name in info.funcs:
            return self._resolved(info.funcs[name])
        # 4. import binding (from mod import name)
        for imp in info.imports:
            if imp.local_name == name and not imp.is_module and imp.symbol is not None:
                target = self._find_symbol(imp.module, imp.symbol)
                if target is not None:
                    return self._resolved(target)
        # 5. repo-global
        cands = sorted(self.global_index.get(name, []))
        if len(cands) == 1:
            return self._resolved(cands[0])
        if len(cands) > 1:
            return self._ambiguous(cands)
        # 6. external / builtin
        return self._unresolved(name)

    def _resolve_attr(
        self, base: str, attr: str, ctx: _Ctx, info: _ModuleInfo
    ) -> tuple[CallResolution, str, tuple[str, ...]]:
        if base in ("self", "cls"):
            if ctx.class_id is not None:
                for cid in self._c3_mro(ctx.class_id):
                    methods = self._methods_of(cid)
                    if attr in methods:
                        return self._resolved(methods[attr])
            return self._unresolved(attr)
        # PyCG field-type resolution (Salis et al., ICSE 2021).
        if ctx.class_id is not None:
            field = self._field_of_base(base)
            if field is not None:
                result = self._resolve_field_method(ctx.class_id, field, attr, info)
                if result is not None:
                    return result
        for imp in info.imports:
            if imp.local_name == base and imp.is_module and imp.module is not None:
                target = self._find_symbol(imp.module, attr)
                if target is not None:
                    return self._resolved(target)
        return self._unresolved(attr)

    @staticmethod
    def _field_of_base(base: str) -> str | None:
        """Return ``<field>`` if ``base`` is a simple ``self.<field>``/``cls.<field>``."""
        for prefix in ("self.", "cls."):
            if base.startswith(prefix):
                field = base[len(prefix) :]
                if field and "." not in field:
                    return field
        return None

    def _resolve_field_method(
        self, class_id: str, field: str, attr: str, info: _ModuleInfo
    ) -> tuple[CallResolution, str, tuple[str, ...]] | None:
        """Resolve ``self.<field>.<method>()`` via recorded field type and C3 MRO."""
        types = info.class_field_types.get(class_id, {})
        target_symbol = types.get(field)
        if target_symbol is None:
            return None
        target_class = self._resolve_type(target_symbol, info)
        if target_class is None:
            return None
        for cid in self._c3_mro(target_class):
            methods = self._methods_of(cid)
            if attr in methods:
                return self._resolved(methods[attr])
        return None

    def _find_symbol(self, module: str | None, symbol: str) -> str | None:
        if module is None:
            return None
        path = self.module_index.get(module)
        if path is None:
            return None
        other = self.modules.get(path)
        if other is None:
            return None
        if symbol in other.funcs:
            return other.funcs[symbol]
        if symbol in other.classes:
            return other.classes[symbol]
        return None

    def _resolved(self, node_id: str) -> tuple[CallResolution, str, tuple[str, ...]]:
        return (CallResolution.RESOLVED, node_id, ())

    def _ambiguous(self, cands: list[str]) -> tuple[CallResolution, str, tuple[str, ...]]:
        return (CallResolution.AMBIGUOUS, cands[0], tuple(cands))

    def _unresolved(self, name: str) -> tuple[CallResolution, str, tuple[str, ...]]:
        return (CallResolution.UNRESOLVED, self._ensure_external(name, NodeKind.FUNCTION), ())

    # -- top level ----------------------------------------------------------
    def _prepare(self, files: list) -> None:
        for f in files:
            mod = self._path_to_module_name(f.path)
            self.path_to_module[f.path] = mod
            self.module_index.setdefault(mod, f.path)

    @staticmethod
    def _path_to_module_name(path: str) -> str:
        if path.endswith("/__init__.py"):
            return path[: -len("/__init__.py")].replace("/", ".")
        if path.endswith(".py"):
            return path[: -len(".py")].replace("/", ".")
        return path.replace("/", ".")

    def build(self, ingest_result: IngestResult | None = None) -> tuple[Graph, BuildReport]:
        t0 = time.perf_counter()
        result = ingest_result if ingest_result is not None else ingest(self.root)
        self.report.files_total = len(result.files)
        self.report.files_skipped.extend((s.path, s.reason) for s in result.skipped)
        self._prepare(result.files)
        for f in result.files:
            if self._build_module(f.path, f.text):
                self.report.files_ok += 1
        self._flush_imports()
        self._resolve_all()
        self._resolve_inherits()
        self.report.timings["total_s"] = round(time.perf_counter() - t0, 6)
        return self.graph, self.report


def build_graph(root: Path) -> Graph:
    """Build the typed property graph for every source file under ``root``."""
    graph, _ = _Builder(root).build()
    return graph


def build_graph_from_ingest(root: Path, ingest_result: IngestResult) -> Graph:
    """Build the graph from an already-ingested :class:`IngestResult`.

    Reuses the in-memory file texts (no second disk read) — useful when the
    caller has already ingested ``root`` and needs both the graph and the raw
    file texts (e.g. the M2 :class:`EntityIndex`).
    """
    graph, _ = _Builder(root).build(ingest_result)
    return graph


def build_report(root: Path) -> BuildReport:
    """Build the graph and return a summary report (counts, resolution, timings)."""
    _, report = _Builder(root).build()
    return report


class ParseError(Exception):
    """Raised when a source string fails to parse.

    Distinct from the disk-backed build's fail-soft behaviour (which records a
    ``syntax-error`` skip instead of raising): the in-memory front-end is a
    caller contract where parse failure is loud so callers can ledger it as an
    exclusion.
    """


def parse_functions(
    module_path: str,
    source: str,
) -> tuple[tuple[str, int, int], ...]:
    """Parse an in-memory Python source string into function node spans.

    Reuses :class:`_Builder`'s exact structural walk (the same qualname,
    decorator-span, and ``@overload``-skip semantics as the disk-backed build)
    so the returned ids are byte-identical to the ids of the function nodes in
    a graph built from the same source.

    ``module_path`` is the repo-relative path used as the node-id prefix (the
    part before ``#``). ``source`` is the full in-memory file text.

    Returns a tuple of ``(node_id, start_line, end_line)`` for every function
    node, sorted by node id. Lines are 1-based, inclusive, matching
    :class:`~patchwork.m1_graph.graph.Span`; decorators are excluded from the
    span (the span starts at the ``def``/``class`` line, not the ``@`` line).

    Raises :class:`ParseError` if the source fails to parse (i.e. the tree
    root has an error) — the caller is expected to convert that into an
    exclusion entry.
    """
    # Reuse ``_build_module`` so the function nodes (ids, spans, qualnames)
    # are byte-identical to what ``build_graph`` would produce for a tree
    # containing this one file. ``_Builder`` is rooted at a throwaway path;
    # only its single-module parse + walk runs, no files are touched on disk.
    builder = _Builder(Path("/"))
    module_name = _Builder._path_to_module_name(module_path)
    builder.path_to_module[module_path] = module_name
    builder.module_index.setdefault(module_name, module_path)

    # Pre-check the parse so we can raise a loud :class:`ParseError` instead
    # of the disk-backed build's fail-soft "skip" behaviour.
    tree = builder.parser.parse(source.encode("utf-8"))
    if tree.root_node.has_error:
        raise ParseError(f"source at {module_path!r} failed to parse (syntax error)")

    # ``_build_module`` re-parses (cheap) and emits the module + function
    # nodes into ``builder.graph`` using the shared ``_walk_module`` path.
    builder._build_module(module_path, source)

    out: list[tuple[str, int, int]] = []
    for node in builder.graph.nodes():
        if node.kind == NodeKind.FUNCTION and node.span.path == module_path:
            out.append((node.id, node.span.start_line, node.span.end_line))
    out.sort()
    return tuple(out)


def extract_definition_spans(
    module_path: str,
    source: str,
) -> tuple[tuple[str, NodeKind, Span], ...]:
    """Return ``(node_id, kind, span)`` for functions and classes in ``source``.

    Strips a leading UTF-8 BOM if present, skips ``@overload`` stubs, and
    returns an empty tuple if tree-sitter reports a parse error.
    """
    clean_text = source.lstrip("\ufeff")
    builder = _Builder(Path("/"))
    module_name = _Builder._path_to_module_name(module_path)
    builder.path_to_module[module_path] = module_name
    builder.module_index.setdefault(module_name, module_path)
    if not builder._build_module(module_path, clean_text):
        return ()
    out = [
        (node.id, node.kind, node.span)
        for node in builder.graph.nodes()
        if node.kind in (NodeKind.FUNCTION, NodeKind.CLASS) and node.span.path == module_path
    ]
    out.sort(key=lambda item: (item[2].start_line, item[2].start_col, item[0]))
    return tuple(out)


def refresh_definition_span(
    text: str,
    path: str,
    exp_line: int,
    exp_col: int,
) -> Span | None:
    """Re-parse BOM-stripped ``text`` and return definition span at ``(exp_line, exp_col)``."""
    clean_text = text.lstrip("\ufeff")
    builder = _Builder(Path("/"))
    tree = builder.parser.parse(clean_text.encode("utf-8"))
    if tree.root_node.has_error:
        return None

    defs: list[tree_sitter.Node] = []

    def _collect(node: tree_sitter.Node) -> None:
        if node.type in ("function_definition", "class_definition"):
            defs.append(node)
        for child in node.children:
            _collect(child)

    _collect(tree.root_node)

    for def_node in defs:
        if int(def_node.start_point[0]) + 1 != exp_line:
            continue
        span = _span(path, def_node, clean_text)
        if span.start_line == exp_line and span.start_col == exp_col:
            return span
    return None
