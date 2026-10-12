"""Print fresh graph, retrieval, and explicit context coverage measurements.

Run from repository root: uv run --frozen --offline python docs/mid1/report/evidence/reproduce.py
"""

import json
import platform
import sys
import time
from pathlib import Path

from patchwork.m1_graph import build_graph, build_report
from patchwork.m2_retrieval import (
    assemble_context,
    e1_result_to_dict,
    map_seeds,
    prepare_retrieval_graph,
    rank,
    run_e1,
)

root = Path("benchmarks/corpora/requests")
started = time.perf_counter()
graph = build_graph(root)
elapsed = time.perf_counter() - started
result = {
    "python": platform.python_version(),
    "nodes": len(graph.nodes()),
    "edges": len(graph.edges()),
    "single_build_seconds": elapsed,
    "sha256": graph.sha256(),
    "repeat_hash_equal": graph.sha256() == build_graph(root).sha256(),
    "build_report": build_report(root).to_dict(),
    "e1": e1_result_to_dict(run_e1(graph, Path("benchmarks/e1"))),
    "context": [],
}
prepared = prepare_retrieval_graph(graph)
labels = json.loads(Path("benchmarks/e1/labels.json").read_text(encoding="utf-8"))
for item in labels["issues"]:
    issue = Path("benchmarks/e1", f"issue-{item['issue_id']}.txt").read_text(encoding="utf-8")
    ranked = rank(prepared, map_seeds(prepared, issue), top_k=15)
    context = assemble_context(prepared, ranked)
    result["context"].append({
        "issue": item["issue_id"],
        "estimated_tokens": context.total_tokens_est,
        "nodes": len(context.nodes),
        "fix_node_included": bool(set(item["expected_funcs"]) & {n.node_id for n in context.nodes}),
    })
if len(sys.argv) > 1:
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if k != "e1"}, indent=2))
print(json.dumps(result["e1"]["aggregate"], indent=2))
