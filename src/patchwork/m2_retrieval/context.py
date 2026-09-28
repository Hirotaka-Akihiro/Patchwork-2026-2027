"""M2 context assembly: bounded prompt context from top-ranked nodes.

Selects the top-ranked graph nodes produced by M2 retrieval and packs their
source code spans into a bounded context budget (≤3.5K tokens, stated as a
sub-allocation of the 245K total inference window).

Theoretical & Architectural Rationale
-------------------------------------
* Context Sub-Allocation:
  In large-context reasoning agents (e.g. 245K window), unbounded raw context
  causes 'needle-in-a-haystack' retrieval dilution and excessive inference cost.
  Limiting retrieved code context to ≤3.5K tokens leaves ample headroom for
  deliberation, traceback re-injection (M4), and multi-turn repair history.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from patchwork.m1_graph import Graph
from patchwork.m2_retrieval.rank import RankedNode

# Sub-allocation of the 245K window committed in SDS §2.2 / SRS FR-3.
DEFAULT_MAX_TOKENS = 3500
TARGET_MAX_NODES = 15

# Token estimation heuristic for code: ~3.5 chars per token for typical Python AST spans.
_CHAR_PER_TOKEN = 3.5


def estimate_tokens(text: str) -> int:
    """Estimate token count for a text snippet using standard whitespace/symbol splitting."""
    if not text:
        return 0
    tokens = re.findall(r"\w+|[^\w\s]", text)
    return max(1, len(tokens))


@dataclass(frozen=True)
class ContextNode:
    """A retrieved node selected for inclusion in the prompt context."""

    node_id: str
    kind: str
    file_path: str
    start_line: int
    end_line: int
    source: str
    estimated_tokens: int


@dataclass(frozen=True)
class AssembledContext:
    """The bounded assembled context bundle ready for LLM consumption."""

    nodes: list[ContextNode]
    total_tokens_est: int
    rendered_text: str
    dropped_count: int


def _format_node_block(
    idx: int, node_id: str, kind: str, path: str, start: int, end: int, source: str
) -> str:
    """Format a single node's markdown block."""
    return (
        f"## [{idx}] {node_id} ({kind} at {path}:{start}-{end})\n"
        f"```python\n{source.strip()}\n```\n\n"
    )


def assemble_context(
    graph: Graph,
    ranked: list[RankedNode],
    max_tokens: int = DEFAULT_MAX_TOKENS,
    max_nodes: int = TARGET_MAX_NODES,
) -> AssembledContext:
    """Pack top-ranked graph nodes into a formatted context bundle under ``max_tokens``.

    Parameters
    ----------
    graph:
        The M1 property graph containing node metadata and source spans.
    ranked:
        Nodes sorted descending by retrieval rank.
    max_tokens:
        Hard ceiling on estimated token budget (default 3,500).
    max_nodes:
        Maximum number of nodes to include (default 15).

    Returns
    -------
    AssembledContext
        Selected nodes, token telemetry, and rendered markdown text.
    """
    nodes_by_id = {node.id: node for node in graph.nodes()}
    selected_nodes: list[ContextNode] = []
    header = "# Retrieved Code Context\n\n"
    rendered_accumulator = header
    dropped = 0

    for r_node in ranked:
        if len(selected_nodes) >= max_nodes:
            dropped += 1
            continue

        g_node = nodes_by_id.get(r_node.node_id)
        if not g_node:
            continue

        source = g_node.source
        if not source:
            source = f"# {g_node.id}\n{g_node.docstring or 'pass'}\n"

        idx = len(selected_nodes) + 1
        block = _format_node_block(
            idx,
            g_node.id,
            g_node.kind.value,
            g_node.span.path,
            g_node.span.start_line,
            g_node.span.end_line,
            source,
        )

        candidate_rendered = rendered_accumulator + block
        candidate_tokens = estimate_tokens(candidate_rendered)

        if candidate_tokens <= max_tokens:
            rendered_accumulator = candidate_rendered
            selected_nodes.append(
                ContextNode(
                    node_id=g_node.id,
                    kind=g_node.kind.value,
                    file_path=g_node.span.path,
                    start_line=g_node.span.start_line,
                    end_line=g_node.span.end_line,
                    source=source,
                    estimated_tokens=estimate_tokens(block),
                )
            )
        else:
            # If nothing has been added yet and the first node alone exceeds budget, truncate it
            if not selected_nodes:
                remaining_tokens = max(10, max_tokens - estimate_tokens(header) - 30)
                char_limit = int(remaining_tokens * _CHAR_PER_TOKEN)
                truncated_source = source[:char_limit] + "\n# ... [truncated to fit token budget]"
                block = _format_node_block(
                    idx,
                    g_node.id,
                    g_node.kind.value,
                    g_node.span.path,
                    g_node.span.start_line,
                    g_node.span.end_line,
                    truncated_source,
                )
                rendered_accumulator = header + block
                selected_nodes.append(
                    ContextNode(
                        node_id=g_node.id,
                        kind=g_node.kind.value,
                        file_path=g_node.span.path,
                        start_line=g_node.span.start_line,
                        end_line=g_node.span.end_line,
                        source=truncated_source,
                        estimated_tokens=estimate_tokens(block),
                    )
                )
            dropped += 1

    if not selected_nodes:
        rendered_accumulator = "No relevant code context retrieved.\n"

    final_tokens = estimate_tokens(rendered_accumulator)
    return AssembledContext(
        nodes=selected_nodes,
        total_tokens_est=final_tokens,
        rendered_text=rendered_accumulator,
        dropped_count=dropped,
    )
