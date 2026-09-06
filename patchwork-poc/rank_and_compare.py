"""
rank_and_compare.py
Loads graph.json, seeds Personalized PageRank with issue keywords,
ranks nodes, and reports precision@k against the real ground-truth file.

The core steps are exposed as functions (load_graph / seed_nodes /
run_ppr) so benchmark.py can reuse them; running this script directly
reproduces the original single-issue demo for psf/requests #6628.
"""
import json
import time
import networkx as nx

KEYWORDS = ["json", "decode", "error", "pickle", "reduce", "deserializ"]
GROUND_TRUTH_FILES = ["src/requests/exceptions.py"]
TOP_K = 10


def load_graph(path="graph.json"):
    with open(path) as f:
        data = json.load(f)
    return nx.node_link_graph(data, edges="edges", directed=True)


def seed_nodes(g, keywords):
    """Return {node: keyword_hit_count} for every node whose qualified
    name or file path contains at least one keyword (case-insensitive)."""
    seed = {}
    for n, attrs in g.nodes(data=True):
        text = (n + " " + attrs.get("file", "")).lower()
        hits = sum(1 for kw in keywords if kw in text)
        if hits > 0:
            seed[n] = hits
    return seed


def run_ppr(g, keywords, alpha=0.85):
    """Run keyword-seeded Personalized PageRank.
    Returns (ranked_scores, seed, converge_ms)."""
    seed = seed_nodes(g, keywords)
    personalization = {n: 0.0 for n in g.nodes()}
    personalization.update(seed)
    t0 = time.perf_counter()
    ranked = nx.pagerank(g, personalization=personalization, alpha=alpha)
    converge_ms = (time.perf_counter() - t0) * 1000.0
    return ranked, seed, converge_ms


def main():
    g = load_graph()
    ranked, seed, _ = run_ppr(g, KEYWORDS)
    top_nodes = sorted(ranked.items(), key=lambda x: -x[1])[:TOP_K]

    print(f"Seeded {len(seed)} nodes from keywords {KEYWORDS}\n")
    hits = 0
    for i, (node, score) in enumerate(top_nodes, 1):
        file = g.nodes[node].get("file", "")
        is_hit = any(gt in file.replace("\\", "/") for gt in GROUND_TRUTH_FILES)
        if is_hit:
            hits += 1
        marker = "  <-- GROUND TRUTH FILE" if is_hit else ""
        print(f"{i:2d}. {node:60s} score={score:.5f} {file}{marker}")

    precision = hits / TOP_K
    print(f"\nPrecision@{TOP_K} (graph/PPR method): {hits}/{TOP_K} = {precision:.2f}")


if __name__ == "__main__":
    main()
