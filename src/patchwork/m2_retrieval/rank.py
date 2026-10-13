"""M2 ranking: 4-channel Reciprocal Rank Fusion (RRF) over property graphs.

Theoretical Foundation
----------------------
* Reciprocal Rank Fusion (RRF):
  Cormack, G. V., Clarke, C. L. A., & Büttcher, S. (2009). "Reciprocal rank fusion
  outperforms condorcet and individual rank learning methods". In Proceedings of
  the 32nd International ACM SIGIR Conference on Research and Development in
  Information Retrieval (SIGIR '09), pp. 758–759. DOI: 10.1145/1571941.1572114.
  Establishes standard scale-free fusion constant k = 60.

* Topic-Sensitive / Seeded Personalized PageRank (PPR):
  Haveliwala, T. H. (2003). "Topic-sensitive PageRank: A context-sensitive ranking
  algorithm for Web search". IEEE Transactions on Knowledge and Data Engineering,
  15(4), 784–796. DOI: 10.1109/TKDE.2003.1208999.
  Page, L., Brin, S., Motwani, R., & Winograd, T. (1999). "The PageRank Citation
  Ranking: Bringing Order to the Web". Stanford InfoLab Technical Report.

Ranking Architecture
--------------------
Combines four evidence channels through scale-free Reciprocal Rank Fusion (k=60):
1. R_lex: Lexical TF-IDF ranking of matched candidate seeds.
2. R_struct: Structural Personalized PageRank mass over symmetrized call/containment graph.
3. R_file: Contextual file-level aggregation rank inherited by all member nodes.
4. R_mention: Binary explicit code identifier/path mention ranking.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath

from patchwork.m1_graph import Graph, Node
from patchwork.m2_retrieval.seeds import Seed, SeedResult

# 0.85: standard PageRank damping factor (Brin & Page 1998, "The Anatomy of a Large-Scale
# Hypertextual Web Search Engine", 10.1016/S0169-7552(98)00110-X); Haveliwala (2003) variants.
DAMPING = 0.85
TOL = 1e-6
MAX_ITER = 100
RRF_K = 60  # Standard parameter from Cormack et al. (SIGIR 2009)


class RetrievalError(Exception):
    """Raised when ranking inputs are invalid or PageRank fails to converge."""


@dataclass(frozen=True)
class RankedNode:
    """A graph node ranked by fused multi-channel RRF score."""

    node_id: str
    score: float
    rank: int


def _seed_weights(seeds: SeedResult | list[Seed] | dict[str, float]) -> dict[str, float]:
    """Normalize any seed representation to ``{node_id: weight}``."""
    if isinstance(seeds, SeedResult):
        items = [(s.node_id, s.score) for s in seeds.seeds]
    elif isinstance(seeds, dict):
        items = list(seeds.items())
    else:
        items = [(s.node_id, s.score) for s in seeds]
    return {node_id: float(w) for node_id, w in items if w > 0.0}


def _explicit_mentions(seeds: SeedResult | list[Seed] | dict[str, float]) -> list[str]:
    """Extract explicit code mentions if provided by SeedResult."""
    if isinstance(seeds, SeedResult):
        return seeds.explicit_mentions
    return []


def _resolve_mentions_specific(
    node_ids: list[str],
    nodes_by_id: Mapping[str, Node],
    mentions: list[str],
) -> dict[str, int]:
    """Assign each explicit mention to the single most-specific matching node.

    An over-broad qualified-name mention can otherwise match *every* node whose
    qualname contains it, collapsing many same-prefix nodes into a single false
    attractor. Here each mention is resolved to exactly one node by specificity:

      1. exact full qualname match (``m == short_name``)
      2. longest qualname prefix (``short_name`` starts with ``m + "."``)
      3. leaf-name match (``m == leaf_name``)
      4. file-stem match (``m``'s last segment == module stem)

    Ties on specificity are broken by node id for determinism. Returns
    ``{node_id: number_of_mentions_assigned}``.
    """
    info: list[tuple[str, str, str, str]] = []
    for nid in node_ids:
        short_name = nid.split("#")[-1].lower()
        leaf_name = short_name.split(".")[-1]
        stem = PurePosixPath(nodes_by_id[nid].span.path).stem.lower()
        info.append((nid, short_name, leaf_name, stem))

    counts: dict[str, int] = {}
    for m in mentions:
        m_stem = m.removesuffix(".py").split(".")[-1]
        best_id: str | None = None
        best_spec = -1
        for nid, short_name, leaf_name, stem in info:
            # Pre-registered ordinal specificity tiers, fixed before the E1
            # gate runs (issue #2 pre-registration, 2026-09-26); frozen —
            # retuning requires re-registration.
            spec = -1
            if m == short_name:
                spec = 1000 + len(short_name)
            elif short_name.startswith(m + "."):
                spec = 500 + len(short_name)
            elif m == leaf_name:
                spec = 300 + len(leaf_name)
            elif m_stem == stem:
                spec = 100 + len(stem)
            if spec > best_spec:
                best_spec = spec
                best_id = nid
        if best_id is not None:
            counts[best_id] = counts.get(best_id, 0) + 1
    return counts


def _personalization(node_ids: list[str], seed_weights: dict[str, float]) -> dict[str, float]:
    """Teleport vector: mass placed on seed nodes proportional to lexical score."""
    seed_total = sum(seed_weights.values())
    return {nid: seed_weights.get(nid, 0.0) / seed_total for nid in node_ids}


def _pagerank(
    node_ids: list[str],
    adj: dict[str, list[str]],
    personalization: dict[str, float],
    alpha: float = DAMPING,
    tol: float = TOL,
    max_iter: int = MAX_ITER,
) -> dict[str, float]:
    """Personalized PageRank power iteration over directed graph."""
    n = len(node_ids)
    if n == 0:
        return {}
    edges = [(nid, nbr, 1.0 / len(adj[nid])) for nid in node_ids for nbr in adj[nid]]
    dangling = [nid for nid in node_ids if not adj[nid]]
    p = personalization

    x = {nid: 1.0 / n for nid in node_ids}
    for _ in range(max_iter):
        xlast = x
        x = {nid: 0.0 for nid in node_ids}
        danglesum = alpha * sum(xlast[nid] for nid in dangling)
        for nid, nbr, wt in edges:
            x[nbr] += alpha * xlast[nid] * wt
        for nid in node_ids:
            x[nid] += danglesum * p[nid] + (1.0 - alpha) * p[nid]
        err = sum(abs(x[nid] - xlast[nid]) for nid in node_ids)
        if err < n * tol:
            return x
    raise RetrievalError(f"PageRank failed to converge in {max_iter} iterations")


def _build_adjacency(graph: Graph) -> tuple[list[str], dict[str, list[str]]]:
    """Deterministic bidirectional adjacency from M1 relationships.

    Code navigation for fault localization operates bidirectionally: callers
    reference callees, classes enclose methods, and bug reports may name either
    the enclosing class, invoked helper, or originating caller.
    """
    node_ids = sorted(n.id for n in graph.nodes())
    adj: dict[str, list[str]] = {nid: [] for nid in node_ids}
    for e in graph.edges():
        if e.src in adj and e.dst in adj:
            adj[e.src].append(e.dst)
            adj[e.dst].append(e.src)
    for nid in node_ids:
        adj[nid] = sorted(set(adj[nid]))
    return node_ids, adj


def rank(
    graph: Graph,
    seeds: SeedResult | list[Seed] | dict[str, float],
    top_k: int = 15,
) -> list[RankedNode]:
    """Rank graph nodes using 4-channel Reciprocal Rank Fusion (k=60).

    Channels
    --------
    1. Lexical (R_lex): Field-weighted TF-IDF matching score.
    2. Structural (R_struct): Personalized PageRank mass over symmetrized graph.
    3. File Context (R_file): Aggregated file evidence inherited by member nodes.
    4. Explicit Mentions (R_mention): Direct identifier/path match ordering.

    Parameters
    ----------
    graph:
        The M1 property graph to rank over.
    seeds:
        Seed nodes as a SeedResult, a list of Seed, or a {node_id: weight} mapping.
    top_k:
        Number of nodes to return (default 15).

    Returns
    -------
    list[RankedNode]
        The top-k nodes by descending fused RRF score, each with 1-based rank.
    """
    if top_k <= 0:
        raise RetrievalError(f"top_k must be positive, got {top_k}")
    seed_weights = _seed_weights(seeds)
    if not seed_weights:
        raise RetrievalError("no seed nodes to rank (empty seed set)")

    node_ids, adj = _build_adjacency(graph)
    if not node_ids:
        raise RetrievalError("graph has no nodes to rank")
    unknown = sorted(set(seed_weights) - set(node_ids))
    if unknown:
        raise RetrievalError(f"seed nodes are not in graph: {unknown}")

    nodes_by_id = {node.id: node for node in graph.nodes()}

    # Channel 1: Lexical Ranking (R_lex)
    lex_order = sorted(seed_weights.keys(), key=lambda nid: (-seed_weights[nid], nid))
    r_lex = {nid: idx + 1 for idx, nid in enumerate(lex_order)}

    # Channel 2: Structural PPR Ranking (R_struct)
    personalization = _personalization(node_ids, seed_weights)
    ppr_scores = _pagerank(node_ids, adj, personalization)
    struct_order = sorted(node_ids, key=lambda nid: (-ppr_scores[nid], nid))
    r_struct = {nid: idx + 1 for idx, nid in enumerate(struct_order)}

    # Channel 3: File Context Ranking (R_file)
    file_scores: dict[str, float] = {}
    for nid, weight in seed_weights.items():
        path = nodes_by_id[nid].span.path
        file_scores[path] = file_scores.get(path, 0.0) + weight
    file_order = sorted(file_scores.keys(), key=lambda p: (-file_scores[p], p))
    r_file_map = {path: idx + 1 for idx, path in enumerate(file_order)}
    r_file = {
        nid: r_file_map[nodes_by_id[nid].span.path]
        for nid in node_ids
        if nodes_by_id[nid].span.path in r_file_map
    }

    # Channel 4: Explicit Mentions (R_mention) — each mention resolves to the
    # single most-specific node (no prefix spraying).
    mentions = _explicit_mentions(seeds)
    r_mention: dict[str, int] = {}
    if mentions:
        mention_counts = _resolve_mentions_specific(node_ids, nodes_by_id, mentions)
        mention_order = sorted(mention_counts.keys(), key=lambda nid: (-mention_counts[nid], nid))
        r_mention = {nid: idx + 1 for idx, nid in enumerate(mention_order)}

    # Scale-Free Reciprocal Rank Fusion: score(d) = sum_c 1 / (k + rank_c(d))
    fused_scores: dict[str, float] = {}
    for nid in node_ids:
        score = 0.0
        if nid in r_lex:
            score += 1.0 / (RRF_K + r_lex[nid])
        if nid in r_struct:
            score += 1.0 / (RRF_K + r_struct[nid])
        if nid in r_file:
            score += 1.0 / (RRF_K + r_file[nid])
        if nid in r_mention:
            score += 1.0 / (RRF_K + r_mention[nid])
        fused_scores[nid] = score

    # Tie-breaking by node ID ensures deterministic ranking
    ordered = sorted(fused_scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return [
        RankedNode(node_id, score, rank=i + 1) for i, (node_id, score) in enumerate(ordered[:top_k])
    ]
