"""Structural context block synthesis for R=1 factorial arms (M1 Graph + M2 Retrieval)."""

from __future__ import annotations

import ast
import logging
import time
from collections.abc import Sequence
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
from patchwork.m2_retrieval.context import estimate_tokens

_LOGGER = logging.getLogger("patchwork.final1_eval.r1_context")
_MAX_HEADER_FILES = 8
_MAX_IMPORTS_PER_FILE = 25
_MAX_HEADER_CLASSES = 8
_MAX_MEMBERS_PER_CLASS = 40


def _max_fitting_prefix(text: str, budget: int) -> int:
    """Return the largest prefix length ``k`` with ``estimate_tokens(text[:k]) <= budget``."""
    if budget <= 0 or not text:
        return 0
    lo, hi = 0, len(text)
    best = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if estimate_tokens(text[:mid]) <= budget:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def _extract_file_imports(file_path: Path) -> list[str]:
    """Extract canonical top-level import statements from ``file_path`` via ``ast.parse``."""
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


def _select_lines_within_budget(lines: Sequence[str], token_budget: int) -> list[str]:
    selected: list[str] = []
    for line in lines:
        candidate = "\n".join([*selected, line])
        if estimate_tokens(candidate) <= token_budget:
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
            kept: list[Node] = []
            for m in members:
                if m.id in priority_ids:
                    kept.append(m)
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
    scaffold_tokens = estimate_tokens(
        heading + (imp_heading if import_lines else "") + (cls_heading if class_lines else "")
    )
    body_budget = max(0, header_token_cap - scaffold_tokens)
    if body_budget <= 0:
        return ""

    cls_raw_tokens = estimate_tokens("\n".join(class_lines)) if class_lines else 0
    imp_budget = (
        max(0, body_budget - min(body_budget // 2, cls_raw_tokens)) if class_lines else body_budget
    )
    selected_imports = _select_lines_within_budget(import_lines, imp_budget)
    used_imp_tokens = estimate_tokens("\n".join(selected_imports)) if selected_imports else 0
    cls_budget = max(0, body_budget - used_imp_tokens)
    selected_classes = _select_lines_within_budget(class_lines, cls_budget)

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
    max_tokens: int = 3500,
    max_nodes: int = 15,
) -> tuple[str, dict[str, Any]]:
    """Build a bounded (``<= max_tokens``) M1+M2 structural context block for ``R=1`` arms."""
    t_m2_0 = time.monotonic()
    filtered = prepare_retrieval_graph(graph)
    seeds = map_seeds(filtered, pr_description)
    try:
        ranked = rank(filtered, seeds, top_k=max_nodes)
    except RetrievalError as exc:
        _LOGGER.warning("M2 rank returned no candidates: %s", exc)
        ranked = []

    ranked_files, enclosing_classes = _collect_ranked_files_and_classes(
        filtered, graph, ranked, max_nodes
    )
    ranked_ids = {r.node_id for r in ranked[:max_nodes]}

    open_tag = (
        f'<m1_m2_structural_context token_budget="{max_tokens}" max_nodes="{max_nodes}">\n'
        "The code context below was pre-ranked statically from `/app` by Patchwork M1 "
        "(Tree-sitter code property graph) and M2 (BM25F + Personalized PageRank + "
        "Reciprocal Rank Fusion), paired with top-level file imports and enclosing class "
        "member line spans, to help reduce exploratory `grep`/`find` steps.\n"
        "Note: These ranked candidates are advisory retrieval hints only; inspect or edit "
        "any file or symbol in `/app` as needed to solve the issue.\n\n"
    )
    close_tag = "\n</m1_m2_structural_context>"

    wrapper_base_tokens = estimate_tokens(open_tag + close_tag)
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
    )

    wrapper_plus_header = _compose_r1_block(open_tag, header_section, "", close_tag)
    overhead_tokens = estimate_tokens(wrapper_plus_header)
    code_budget = max(1, max_tokens - overhead_tokens) if max_tokens > 0 else 0
    ctx = (
        assemble_context(filtered, ranked, max_tokens=code_budget, max_nodes=max_nodes)
        if code_budget > 0
        else assemble_context(filtered, [], max_tokens=0, max_nodes=max_nodes)
    )
    full_block = _compose_r1_block(open_tag, header_section, ctx.rendered_text, close_tag)

    while estimate_tokens(full_block) > max_tokens and code_budget > 1:
        overshoot = estimate_tokens(full_block) - max_tokens
        code_budget = max(1, code_budget - max(1, overshoot))
        ctx = assemble_context(filtered, ranked, max_tokens=code_budget, max_nodes=max_nodes)
        full_block = _compose_r1_block(open_tag, header_section, ctx.rendered_text, close_tag)

    included_nodes = [n.node_id for n in ctx.nodes]
    included_code_tokens = ctx.total_tokens_est

    if estimate_tokens(full_block) > max_tokens:
        included_nodes = []
        included_code_tokens = 0
        full_block = _compose_r1_block(open_tag, header_section, "", close_tag)
        if estimate_tokens(full_block) > max_tokens:
            header_section = ""
            full_block = _compose_r1_block(open_tag, "", "", close_tag)
        if estimate_tokens(full_block) > max_tokens:
            full_block = full_block[: _max_fitting_prefix(full_block, max_tokens)]

    total_r1_tokens_est = estimate_tokens(full_block)
    assert total_r1_tokens_est <= max_tokens
    m2_wall_s = round(time.monotonic() - t_m2_0, 6)

    meta: dict[str, Any] = {
        "ranked_node_ids": [r.node_id for r in ranked],
        "ranked_files": ranked_files,
        "enclosing_classes": enclosing_classes,
        "context_node_ids": included_nodes,
        "context_tokens_est": included_code_tokens,
        "header_tokens_est": estimate_tokens(header_section),
        "total_r1_tokens_est": total_r1_tokens_est,
        "m2_wall_s": m2_wall_s,
    }
    return full_block, meta


def compose_instruction_for_arm(
    base_instruction_md: str,
    *,
    r1_context_block: str | None,
) -> str:
    """Append the ``R=1`` structural context block verbatim when provided."""
    if not r1_context_block:
        return base_instruction_md
    return f"{base_instruction_md}\n\n{r1_context_block}\n"
