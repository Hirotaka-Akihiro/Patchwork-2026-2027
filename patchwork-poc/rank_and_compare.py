"""
rank_and_compare.py
Loads graph.json, seeds Personalized PageRank with issue keywords,
ranks nodes, and reports precision@k against the real ground-truth file.
"""
import json
import networkx as nx

KEYWORDS = ["json", "decode", "error", "pickle", "reduce", "deserializ"]
GROUND_TRUTH_FILES = ["src/requests/exceptions.py"]
TOP_K = 10

with open("graph.json") as f:
    data = json.load(f)
g = nx.node_link_graph(data, edges="edges", directed=True)

seed = {}
for n, attrs in g.nodes(data=True):
    text = (n + " " + attrs.get("file", "")).lower()
    hits = sum(1 for kw in KEYWORDS if kw in text)
    if hits > 0:
        seed[n] = hits

personalization = {n: 0.0 for n in g.nodes()}
personalization.update(seed)

ranked = nx.pagerank(g, personalization=personalization, alpha=0.85)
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