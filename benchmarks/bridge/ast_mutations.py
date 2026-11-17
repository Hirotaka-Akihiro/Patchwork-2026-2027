"""AST and CST mutation engines: explicit LibCST surgery and Castor compile-gated edits."""

from __future__ import annotations

import ast
import difflib
from typing import Any

import libcst as cst
from libcst.metadata import MetadataWrapper, PositionProvider

from benchmarks.bridge.cst_helpers import (
    apply_empty_module_insert,
    error_payload,
    is_docstring_stmt,
    is_future_import_stmt,
    is_import_stmt,
    normalize_snippet_text,
    select_module_insert_target,
    should_upgrade_replace_body,
    span_from_code_range,
    strip_leading_decorations,
)
from benchmarks.bridge.nodes import _stage_and_build_graph, normalize_rel_path
from patchwork.m1_graph import Node, NodeKind
from patchwork.m3_editing import (
    EditInstruction,
    TargetNotFoundError,
    TransformError,
    compile_gate,
    mutate,
)

# Backwards compatibility aliases
_is_docstring_stmt = is_docstring_stmt
_is_future_import_stmt = is_future_import_stmt
_is_import_stmt = is_import_stmt
_span_from_code_range = span_from_code_range
_normalize_snippet_text = normalize_snippet_text
_error_payload = error_payload
_strip_leading_decorations = strip_leading_decorations
_should_upgrade_replace_body = should_upgrade_replace_body
_apply_empty_module_insert = apply_empty_module_insert
_select_module_insert_target = select_module_insert_target


def apply_m3_mutation(
    rel_path: str,
    source_text: str,
    *,
    target: str,
    op: str,
    source: str | None = None,
    position: str | None = None,
    old_name: str | None = None,
    new_name: str | None = None,
    index: int | None = None,
) -> dict[str, Any]:
    """Apply a single compile-gated M3 mutation to ``source_text`` without touching disk."""
    try:
        norm_rel = normalize_rel_path(rel_path)
    except ValueError as exc:
        return error_payload(
            rel_path=rel_path,
            target=target,
            resolved_target=None,
            op=op,
            op_requested=op,
            error=str(exc),
        )

    if index is not None and (isinstance(index, bool) or not isinstance(index, int)):
        return error_payload(
            rel_path=norm_rel,
            target=target,
            resolved_target=None,
            op=op,
            op_requested=op,
            error=f"index must be an int or None, got {index!r}",
        )

    body_text = source_text.removeprefix("\ufeff")
    effective_op = op
    normalized_from: str | None = None
    resolved_id: str

    if "#" not in target:
        if op != "insert_statement":
            return error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=(
                    f"module-level target {target!r} only supports op='insert_statement'; "
                    "specify '<file>#<Symbol>' for symbol-level edits"
                ),
            )
        try:
            target_norm = normalize_rel_path(target)
        except ValueError as exc:
            return error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=str(exc),
                error_kind="target_not_found",
            )
        if target_norm != norm_rel:
            return error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=f"target file {target!r} does not match {norm_rel!r}",
                error_kind="target_not_found",
            )
        if position not in ("body_start", "body_end", "before", "after"):
            return error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=norm_rel,
                op=op,
                op_requested=op,
                error=(
                    "module-level insert_statement requires position in "
                    f"('body_start', 'body_end', 'before', 'after'), got {position!r}"
                ),
            )
        if source is None or source.strip() == "":
            return error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=norm_rel,
                op=op,
                op_requested=op,
                error="insert_statement requires `source`",
            )

        try:
            wrapper = MetadataWrapper(cst.parse_module(body_text), unsafe_skip_copy=True)
        except cst.ParserSyntaxError as exc:
            return error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=norm_rel,
                op=op,
                op_requested=op,
                error=f"source file {norm_rel} is not valid Python: {exc.message}",
            )

        if not wrapper.module.body:
            return apply_empty_module_insert(
                norm_rel=norm_rel,
                source_text=source_text,
                target=target,
                op=op,
                source=source,
            )

        pos_map = wrapper.resolve(PositionProvider)
        target_span, mapped_pos = select_module_insert_target(
            wrapper.module, pos_map, norm_rel, position
        )
        instruction = EditInstruction(
            op="insert_statement",
            source=source,
            position=mapped_pos,
        )
        resolved_id = norm_rel
    else:
        raw_tfile, sym = target.split("#", 1)
        if raw_tfile.strip():
            try:
                norm_tfile = normalize_rel_path(raw_tfile)
            except ValueError as exc:
                return error_payload(
                    rel_path=norm_rel,
                    target=target,
                    resolved_target=None,
                    op=op,
                    op_requested=op,
                    error=str(exc),
                    error_kind="target_not_found",
                )
        else:
            norm_tfile = norm_rel

        try:
            ast.parse(body_text, filename=norm_rel)
        except (SyntaxError, ValueError) as exc:
            return error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=f"syntax error parsing {norm_rel}: {exc}",
            )

        graph_nodes = _stage_and_build_graph(norm_rel, body_text)
        by_id = {n.id: n for n in graph_nodes if n.span.path == norm_rel}
        target_node: Node | None = by_id.get(target)
        if target_node is None and norm_tfile == norm_rel:
            target_node = by_id.get(f"{norm_rel}#{sym}")

        if target_node is None:
            avail = [
                n.id
                for n in sorted(
                    (n for n in by_id.values() if n.kind in (NodeKind.CLASS, NodeKind.FUNCTION)),
                    key=lambda n: (n.span.start_line, n.span.end_line, n.id),
                )
            ]
            return error_payload(
                rel_path=norm_rel,
                target=target,
                resolved_target=None,
                op=op,
                op_requested=op,
                error=(
                    f"target node not found: {target}. "
                    f"Available in {norm_rel}: {', '.join(avail[:20])}"
                ),
                error_kind="target_not_found",
            )

        resolved_id = target_node.id
        target_span = target_node.span
        bare_name = resolved_id.split("#", 1)[1].rsplit(".", 1)[-1]
        if op == "replace_body" and should_upgrade_replace_body(
            target_node.kind, bare_name, source
        ):
            effective_op = "replace_node"
            normalized_from = "replace_body"

        instruction = EditInstruction(
            op=effective_op,
            source=source,
            position=position,
            old_name=old_name,
            new_name=new_name,
            index=index,
        )

    try:
        res = mutate(source_text, target_span, instruction, write=False)
    except TargetNotFoundError as exc:
        return error_payload(
            rel_path=norm_rel,
            target=target,
            resolved_target=resolved_id,
            op=effective_op,
            op_requested=op,
            error=str(exc),
            error_kind="target_not_found",
            normalized_from=normalized_from,
        )
    except (TransformError, OSError, UnicodeDecodeError) as exc:
        return error_payload(
            rel_path=norm_rel,
            target=target,
            resolved_target=resolved_id,
            op=effective_op,
            op_requested=op,
            error=str(exc),
            error_kind="transform_error",
            normalized_from=normalized_from,
        )

    return {
        "ok": res.applied,
        "exit_code": 0 if res.applied else 2,
        "rel_path": norm_rel,
        "target": target,
        "resolved_target": resolved_id,
        "op": effective_op,
        "op_requested": op,
        "normalized_from": normalized_from,
        "applied": res.applied,
        "changed": res.changed,
        "gate_rejected": res.gate_verdict.rejected,
        "gate_reason": res.gate_verdict.reason,
        "error": res.gate_verdict.reason if res.gate_verdict.rejected else None,
        "post_span": res.post_span.to_dict() if res.post_span is not None else None,
        "modified_source": res.source if (res.applied and res.changed) else None,
        "diff": res.diff,
    }


def apply_m3_invisible_edit(
    rel_path: str,
    source_text: str,
    *,
    old_str: str,
    new_str: str = "",
    replace_all: bool = False,
) -> dict[str, Any]:
    """Apply natural string replacement guarded by Castor-style in-memory AST compile gate."""
    try:
        norm_rel = normalize_rel_path(rel_path)
    except ValueError as exc:
        return {
            "ok": False,
            "exit_code": 2,
            "rel_path": rel_path,
            "applied": False,
            "changed": False,
            "gate_rejected": False,
            "error": str(exc),
            "error_kind": "invalid_path",
            "modified_source": None,
            "diff": "",
        }

    has_bom = source_text.startswith("\ufeff")
    body_text = source_text[1:] if has_bom else source_text

    if old_str == "":
        return {
            "ok": False,
            "exit_code": 1,
            "rel_path": norm_rel,
            "applied": False,
            "changed": False,
            "gate_rejected": False,
            "error": "--old string cannot be empty",
            "error_kind": "invalid_target",
            "modified_source": None,
            "diff": "",
        }

    eff_old = old_str
    eff_new = new_str
    if eff_old not in body_text and "\r\n" in body_text and "\r\n" not in eff_old:
        crlf_old = eff_old.replace("\n", "\r\n")
        if crlf_old in body_text:
            eff_old = crlf_old
            eff_new = eff_new.replace("\r\n", "\n").replace("\n", "\r\n")

    if eff_old not in body_text:
        return {
            "ok": False,
            "exit_code": 1,
            "rel_path": norm_rel,
            "applied": False,
            "changed": False,
            "gate_rejected": False,
            "error": f"target string not found in {norm_rel}",
            "error_kind": "target_not_found",
            "modified_source": None,
            "diff": "",
        }

    count = body_text.count(eff_old)
    if not replace_all and count > 1:
        return {
            "ok": False,
            "exit_code": 1,
            "rel_path": norm_rel,
            "applied": False,
            "changed": False,
            "gate_rejected": False,
            "error": (
                f"target string occurs {count} times in {norm_rel}; "
                "provide more surrounding context lines or pass --all"
            ),
            "error_kind": "ambiguous_target",
            "modified_source": None,
            "diff": "",
        }

    candidate_body = (
        body_text.replace(eff_old, eff_new)
        if replace_all
        else body_text.replace(eff_old, eff_new, 1)
    )
    changed = candidate_body != body_text

    # Castor In-Memory AST Compile Gate
    verdict = compile_gate(candidate_body, filename=norm_rel)
    if verdict.rejected:
        return {
            "ok": False,
            "exit_code": 1,
            "rel_path": norm_rel,
            "applied": False,
            "changed": False,
            "gate_rejected": True,
            "error": (
                f"SyntaxValidationError: In-memory edit rejected by compile gate: {verdict.reason}"
            ),
            "error_kind": "syntax_error",
            "modified_source": None,
            "diff": "",
        }

    diff = (
        "".join(
            difflib.unified_diff(
                body_text.splitlines(keepends=True),
                candidate_body.splitlines(keepends=True),
                fromfile=f"a/{norm_rel}",
                tofile=f"b/{norm_rel}",
            )
        )
        if changed
        else ""
    )

    candidate_text = f"\ufeff{candidate_body}" if has_bom else candidate_body
    return {
        "ok": True,
        "exit_code": 0,
        "rel_path": norm_rel,
        "applied": True,
        "changed": changed,
        "gate_rejected": False,
        "error": None,
        "error_kind": None,
        "modified_source": candidate_text if changed else None,
        "diff": diff,
    }
