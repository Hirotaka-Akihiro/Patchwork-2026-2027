"""Repository context block synthesis for R=1 factorial arms."""

from __future__ import annotations

import ast
import logging
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from patchwork.m1_graph import EdgeKind, Graph, Node, NodeKind
from patchwork.m2_retrieval import (
    RankedNode,
    RetrievalError,
    assemble_context,
    map_seeds,
    prepare_retrieval_graph,
    rank,
)
from patchwork.m2_retrieval.context import estimate_tokens, max_fitting_prefix

DEFAULT_R1_MAX_TOKENS = 2500
DEFAULT_R1_MAX_NODES = 15

_LOGGER = logging.getLogger("patchwork.eval.r1_context")
_MAX_HEADER_FILES = 8
_MAX_IMPORTS_PER_FILE = 25
_MAX_HEADER_CLASSES = 8
_MAX_MEMBERS_PER_CLASS = 40


def _extract_file_imports(file_path: Path) -> list[str]:
    """Extract canonical top-level import statements from ``file_path``."""
    if not file_path.is_file():
        return []
    try:
        source_text = file_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source_text, filename=str(file_path))
    except (OSError, SyntaxError, ValueError):
        return []
    return [
        ast.unparse(stmt) for stmt in tree.body if isinstance(stmt, (ast.Import, ast.ImportFrom))
    ]


def _collect_ranked_files_and_classes(
    filtered: Graph,
    graph: Graph,
    ranked: Sequence[RankedNode],
    max_nodes: int,
) -> tuple[list[str], list[str]]:
    """Collect unique file paths and enclosing class IDs in descending retrieval rank order."""
    filtered_nodes = {node.id: node for node in filtered.nodes()}
    graph_nodes = {node.id: node for node in graph.nodes()}

    ranked_files: list[str] = []
    seen_files: set[str] = set()
    enclosing_classes: list[str] = []
    seen_classes: set[str] = set()

    for r_node in ranked[:max_nodes]:
        g_node = filtered_nodes.get(r_node.node_id) or graph_nodes.get(r_node.node_id)
        if g_node is None:
            continue
        rel_path = g_node.span.path
        if rel_path not in seen_files:
            seen_files.add(rel_path)
            ranked_files.append(rel_path)

        if "#" not in g_node.id:
            continue
        path_part, qualname = g_node.id.split("#", 1)
        if g_node.kind == NodeKind.CLASS:
            if g_node.id not in seen_classes:
                seen_classes.add(g_node.id)
                enclosing_classes.append(g_node.id)
        elif g_node.kind == NodeKind.FUNCTION and "." in qualname:
            parts = qualname.split(".")
            for i in range(len(parts) - 1, 0, -1):
                cand_id = f"{path_part}#{'.'.join(parts[:i])}"
                cand_node = filtered_nodes.get(cand_id) or graph_nodes.get(cand_id)
                if cand_node is not None and cand_node.kind == NodeKind.CLASS:
                    if cand_id not in seen_classes:
                        seen_classes.add(cand_id)
                        enclosing_classes.append(cand_id)
                    break

    return ranked_files, enclosing_classes


def _collect_class_members(filtered: Graph, graph: Graph, class_id: str) -> list[Node]:
    """Return direct member nodes of ``class_id`` sorted by source start line."""
    members: list[Node] = []
    seen_ids: set[str] = set()

    for edge in filtered.edges():
        if edge.kind == EdgeKind.CONTAINS and edge.src == class_id and edge.dst not in seen_ids:
            seen_ids.add(edge.dst)
            members.append(filtered.node(edge.dst))

    if not members:
        for edge in graph.edges():
            if edge.kind == EdgeKind.CONTAINS and edge.src == class_id and edge.dst not in seen_ids:
                dst_node = graph.node(edge.dst)
                if dst_node.kind in (NodeKind.FUNCTION, NodeKind.CLASS):
                    seen_ids.add(edge.dst)
                    members.append(dst_node)

    if not members:
        prefix = f"{class_id}."
        for node in filtered.nodes():
            if node.id.startswith(prefix) and "." not in node.id[len(prefix) :]:
                members.append(node)

    members.sort(key=lambda n: (n.span.start_line, n.span.end_line, n.id))
    return members


def _select_lines_within_budget(
    lines: Sequence[str],
    token_budget: int,
    token_counter: Callable[[str], int],
) -> list[str]:
    selected: list[str] = []
    for line in lines:
        if token_counter("\n".join([*selected, line])) <= token_budget:
            selected.append(line)
        else:
            break
    return selected


def _build_r1_header_section(
    workspace_dir: Path,
    filtered: Graph,
    graph: Graph,
    ranked_files: Sequence[str],
    enclosing_class_ids: Sequence[str],
    ranked_ids: set[str],
    *,
    header_token_cap: int,
    token_counter: Callable[[str], int],
) -> str:
    """Build a compact File Imports & Enclosing Class Member Index within ``header_token_cap``."""
    if header_token_cap <= 0:
        return ""

    import_lines: list[str] = []
    for rel_path in ranked_files[:_MAX_HEADER_FILES]:
        imps = _extract_file_imports(workspace_dir / rel_path)
        if not imps:
            continue
        shown = imps[:_MAX_IMPORTS_PER_FILE]
        rendered = "; ".join(shown)
        if len(imps) > _MAX_IMPORTS_PER_FILE:
            rendered += f"; ... (+{len(imps) - _MAX_IMPORTS_PER_FILE} more)"
        import_lines.append(f"- {rel_path}: {rendered}")

    filtered_nodes = {node.id: node for node in filtered.nodes()}
    graph_nodes = {node.id: node for node in graph.nodes()}
    class_lines: list[str] = []
    for class_id in enclosing_class_ids[:_MAX_HEADER_CLASSES]:
        members = _collect_class_members(filtered, graph, class_id)
        if not members:
            continue
        class_node = filtered_nodes.get(class_id) or graph_nodes.get(class_id)
        class_qual = class_id.split("#", 1)[-1]
        if len(members) > _MAX_MEMBERS_PER_CLASS:
            priority_ids = {
                m.id for m in members if m.id in ranked_ids or m.id.rsplit(".", 1)[-1] == "__init__"
            }
            kept = [m for m in members if m.id in priority_ids]
            for m in members:
                if len(kept) >= _MAX_MEMBERS_PER_CLASS:
                    break
                if m.id not in priority_ids:
                    kept.append(m)
            kept.sort(key=lambda n: (n.span.start_line, n.span.end_line, n.id))
            extra_count = len(members) - len(kept)
        else:
            kept = members
            extra_count = 0

        member_spans: list[str] = []
        prefix = f"{class_qual}."
        for m in kept:
            m_qual = m.id.split("#", 1)[-1]
            short_m = m_qual[len(prefix) :] if m_qual.startswith(prefix) else m_qual.split(".")[-1]
            member_spans.append(f"{short_m}[{m.span.start_line}-{m.span.end_line}]")
        if extra_count > 0:
            member_spans.append(f"... (+{extra_count} more)")

        span_suffix = (
            f" [{class_node.span.start_line}-{class_node.span.end_line}]"
            if class_node is not None
            else ""
        )
        class_lines.append(f"- {class_id}{span_suffix}: {', '.join(member_spans)}")

    if not import_lines and not class_lines:
        return ""

    heading = "### File Imports & Class Member Index\n"
    imp_heading = "Imports:\n"
    cls_heading = "Class Members:\n"
    scaffold_tokens = token_counter(
        heading + (imp_heading if import_lines else "") + (cls_heading if class_lines else "")
    )
    body_budget = max(0, header_token_cap - scaffold_tokens)
    if body_budget <= 0:
        return ""

    cls_raw_tokens = token_counter("\n".join(class_lines)) if class_lines else 0
    imp_budget = (
        max(0, body_budget - min(body_budget // 2, cls_raw_tokens)) if class_lines else body_budget
    )
    selected_imports = _select_lines_within_budget(import_lines, imp_budget, token_counter)
    used_imp_tokens = token_counter("\n".join(selected_imports)) if selected_imports else 0
    cls_budget = max(0, body_budget - used_imp_tokens)
    selected_classes = _select_lines_within_budget(class_lines, cls_budget, token_counter)

    parts: list[str] = [heading]
    if selected_imports:
        parts.append(imp_heading + "\n".join(selected_imports) + "\n")
    if selected_classes:
        if selected_imports:
            parts.append("\n")
        parts.append(cls_heading + "\n".join(selected_classes) + "\n")
    if not selected_imports and not selected_classes:
        return ""
    return "".join(parts).rstrip()


def _compose_r1_block(open_tag: str, header_section: str, code_text: str, close_tag: str) -> str:
    parts: list[str] = [open_tag]
    if header_section:
        parts.append(header_section.rstrip() + "\n\n")
    if code_text:
        parts.append(code_text.rstrip())
    parts.append(close_tag)
    return "".join(parts)


def build_r1_structural_context_block(
    workspace_dir: Path,
    graph: Graph,
    pr_description: str,
    *,
    max_tokens: int = DEFAULT_R1_MAX_TOKENS,
    max_nodes: int = DEFAULT_R1_MAX_NODES,
    token_counter: Callable[[str], int] | None = None,
) -> tuple[str, dict[str, Any]]:
    """Build a bounded (``<= max_tokens``) neutral ``<repository_context>`` block for R=1 arms."""
    counter = token_counter or estimate_tokens
    t_m2_0 = time.monotonic()
    filtered = prepare_retrieval_graph(graph)
    seeds = map_seeds(filtered, pr_description)
    try:
        ranked = rank(filtered, seeds, top_k=max_nodes)
    except RetrievalError as exc:
        _LOGGER.warning("Retrieval rank returned no candidates: %s", exc)
        ranked = []

    ranked_files, enclosing_classes = _collect_ranked_files_and_classes(
        filtered, graph, ranked, max_nodes
    )
    ranked_ids = {r.node_id for r in ranked[:max_nodes]}

    open_tag = (
        f'<repository_context token_budget="{max_tokens}" max_nodes="{max_nodes}">\n'
        "Advisory pre-ranked code candidates, top-level file imports, and enclosing class "
        "member line spans to help narrow initial navigation. Inspect or edit any file in "
        "the repository as needed.\n\n"
    )
    close_tag = "\n</repository_context>"

    wrapper_base_tokens = counter(open_tag + close_tag)
    header_token_cap = min(
        1000,
        max_tokens // 3 if max_tokens >= 300 else max_tokens // 2,
        max(0, (max_tokens - wrapper_base_tokens) // 2),
    )
    header_section = _build_r1_header_section(
        workspace_dir,
        filtered,
        graph,
        ranked_files,
        enclosing_classes,
        ranked_ids,
        header_token_cap=header_token_cap,
        token_counter=counter,
    )

    wrapper_plus_header = _compose_r1_block(open_tag, header_section, "", close_tag)
    overhead_tokens = counter(wrapper_plus_header)
    code_budget = max(1, max_tokens - overhead_tokens) if max_tokens > 0 else 0
    ctx = (
        assemble_context(
            filtered, ranked, max_tokens=code_budget, max_nodes=max_nodes, token_counter=counter
        )
        if code_budget > 0
        else assemble_context(
            filtered, [], max_tokens=0, max_nodes=max_nodes, token_counter=counter
        )
    )
    full_block = _compose_r1_block(open_tag, header_section, ctx.rendered_text, close_tag)

    while counter(full_block) > max_tokens and code_budget > 1:
        overshoot = counter(full_block) - max_tokens
        code_budget = max(1, code_budget - max(1, overshoot))
        ctx = assemble_context(
            filtered, ranked, max_tokens=code_budget, max_nodes=max_nodes, token_counter=counter
        )
        full_block = _compose_r1_block(open_tag, header_section, ctx.rendered_text, close_tag)

    included_nodes = [n.node_id for n in ctx.nodes]
    included_code_tokens = ctx.total_tokens_est

    if counter(full_block) > max_tokens:
        included_nodes = []
        included_code_tokens = 0
        full_block = _compose_r1_block(open_tag, header_section, "", close_tag)
        if counter(full_block) > max_tokens:
            header_section = ""
            full_block = _compose_r1_block(open_tag, "", "", close_tag)
        if counter(full_block) > max_tokens:
            full_block = full_block[: max_fitting_prefix(full_block, max_tokens, counter)]

    total_r1_tokens = counter(full_block)
    m2_wall_s = round(time.monotonic() - t_m2_0, 6)

    meta: dict[str, Any] = {
        "ranked_node_ids": [r.node_id for r in ranked],
        "ranked_files": ranked_files,
        "enclosing_classes": enclosing_classes,
        "context_node_ids": included_nodes,
        "context_tokens": included_code_tokens,
        "header_tokens": counter(header_section) if header_section else 0,
        "total_r1_tokens": total_r1_tokens,
        "m2_wall_s": m2_wall_s,
    }
    return full_block, meta
