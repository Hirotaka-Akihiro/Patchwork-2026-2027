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

* Budget Invariant (total, not corpus-dependent):
  ``assemble_context`` guarantees ``total_tokens_est <= max_tokens`` in **all**
  cases. The first-node truncation branch derives its cut point from the
  *measured* framing cost (header + markdown fence + truncation marker) and
  clamps it to the exact prefix the token estimator admits (a monotone binary
  search), so the bound holds by construction at any source density — a node
  that cannot fit even with an empty body is dropped rather than emitted over
  budget. No fixed character floor is used, which would otherwise force
  over-budget emission when ``max_tokens`` is below the framing cost.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from patchwork.m1_graph import Graph
from patchwork.m2_retrieval.rank import RankedNode

# Sub-allocation of the 245K window committed in SDS §2.2 / SRS FR-3.
DEFAULT_MAX_TOKENS = 3500
TARGET_MAX_NODES = 15

# Truncation marker appended when a node's source is cut to fit the budget.
_TRUNC_MARKER = "\n# ... [truncated to fit token budget]"
# Rendered when no node fits the budget at all.
_NO_CONTEXT = "No relevant code context retrieved.\n"


def estimate_tokens(text: str) -> int:
    """Estimate token count for a text snippet using standard whitespace/symbol splitting."""
    if not text:
        return 0
    tokens = re.findall(r"\w+|[^\w\s]", text)
    return max(1, len(tokens))


def _max_fitting_length(max_length: int, cost, budget: int) -> int:
    """Return the largest ``k`` in ``[0, max_length]`` such that ``cost(k) <= budget``.

    ``cost`` must be a monotone non-decreasing function of ``k`` (a longer prefix
    never yields a smaller cost). Under that invariant the fitting lengths form the
    contiguous range ``[0, k]`` and the boundary is located by binary search. This
    is the shared primitive behind both the first-node truncation and the final
    text clamp, so the budget invariant is enforced with the *same* estimator used
    to report ``total_tokens_est`` — holding by construction at any source density.
    """
    if max_length < 0:
        max_length = 0
    lo, hi = 0, max_length
    best = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if cost(mid) <= budget:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return best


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


def _truncate_first_node(
    source: str,
    idx: int,
    node_id: str,
    kind: str,
    path: str,
    start: int,
    end: int,
    rendered_prefix: str,
    max_tokens: int,
) -> str | None:
    """Return a budget-fitting truncated source for a first node, or ``None`` to drop it.

    The cut point is derived from the *measured* framing cost (header +
    ``## [..]`` / ```python``` fence + truncation marker) and clamped to the exact
    source-prefix length that the token estimator admits. The returned source's
    total estimate is therefore ``<= max_tokens`` *by construction* at any source
    density. Returns ``None`` when even an empty body (marker only) exceeds the
    budget, in which case the node is dropped rather than emitted over budget.
    """

    def _total(k: int) -> int:
        block = _format_node_block(idx, node_id, kind, path, start, end, source[:k] + _TRUNC_MARKER)
        return estimate_tokens(rendered_prefix + block)

    if _total(0) > max_tokens:
        return None

    # The cost is monotone in k, so the fitting cut point is located by the
    # shared monotone search: the largest source prefix that still fits budget.
    best = _max_fitting_length(len(source), _total, max_tokens)
    return source[:best] + _TRUNC_MARKER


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
        Hard ceiling on estimated token budget (default 3,500). The returned
        ``total_tokens_est`` is guaranteed ``<= max_tokens`` in all cases.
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
            continue

        # The node overflows the budget. Only the *first* node (nothing selected yet)
        # is salvageable by truncation; any later node has no budget left to fill.
        if not selected_nodes:
            truncated = _truncate_first_node(
                source,
                idx,
                g_node.id,
                g_node.kind.value,
                g_node.span.path,
                g_node.span.start_line,
                g_node.span.end_line,
                rendered_accumulator,
                max_tokens,
            )
            if truncated is not None:
                rendered_accumulator += _format_node_block(
                    idx,
                    g_node.id,
                    g_node.kind.value,
                    g_node.span.path,
                    g_node.span.start_line,
                    g_node.span.end_line,
                    truncated,
                )
                selected_nodes.append(
                    ContextNode(
                        node_id=g_node.id,
                        kind=g_node.kind.value,
                        file_path=g_node.span.path,
                        start_line=g_node.span.start_line,
                        end_line=g_node.span.end_line,
                        source=truncated,
                        estimated_tokens=estimate_tokens(
                            _format_node_block(
                                idx,
                                g_node.id,
                                g_node.kind.value,
                                g_node.span.path,
                                g_node.span.start_line,
                                g_node.span.end_line,
                                truncated,
                            )
                        ),
                    )
                )
                # A salvaged node is included, not dropped; continue so any
                # remaining over-budget nodes are still counted as dropped.
                continue

        dropped += 1

    if not selected_nodes:
        rendered_accumulator = _NO_CONTEXT

    # Enforce the budget invariant on the *final* rendered text (including the
    # no-context fallback, which can itself exceed a very small budget).
    final_text = rendered_accumulator[
        : _max_fitting_length(
            len(rendered_accumulator),
            lambda k: estimate_tokens(rendered_accumulator[:k]),
            max_tokens,
        )
    ]
    final_tokens = estimate_tokens(final_text)
    return AssembledContext(
        nodes=selected_nodes,
        total_tokens_est=final_tokens,
        rendered_text=final_text,
        dropped_count=dropped,
    )
