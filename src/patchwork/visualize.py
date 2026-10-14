"""Self-contained interactive visualizer for Patchwork M1 Code Property Graph and M2 Retrieval.

Generates a standalone, dependency-free HTML/Canvas application that visualizes:
1. M1 Code Property Graph: modules, classes, functions, and typed edges (contains,
   defines, calls, imports) with call resolution status (resolved, ambiguous, external).
2. M2 Retrieval Pipeline: BM25F seed candidates, Topic-Sensitive PageRank diffusion mass,
   Reciprocal Rank Fusion (RRF k=60) ladder, and bounded context assembly (<= 3.5k tokens).
3. Live Interactive Querying: Switch between bundled benchmark issues or run custom queries,
   with force-directed physics, subgraph neighborhood isolation, and AST node code inspector.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from patchwork.m1_graph import BuildReport, Graph
from patchwork.m2_retrieval import (
    DEFAULT_MAX_TOKENS,
    assemble_context,
    map_seeds,
    prepare_retrieval_graph,
    rank,
)

TEMPLATE_PATH = Path(__file__).parent / "visualizer_template.html"


def _serialize_graph_for_visualization(graph: Graph) -> dict[str, Any]:
    """Serialize graph into a lightweight, visualization-optimized JSON structure."""
    nodes = []
    for n in graph.nodes():
        nodes.append(
            {
                "id": n.id,
                "kind": n.kind.value,
                "path": n.span.path,
                "start_line": n.span.start_line,
                "end_line": n.span.end_line,
                "start_byte": n.span.start_byte,
                "end_byte": n.span.end_byte,
                "docstring": n.docstring or "",
                "source": n.source or "",
            }
        )

    edges = []
    for e in graph.edges():
        edges.append(
            {
                "src": e.src,
                "dst": e.dst,
                "kind": e.kind.value,
                "resolution": e.resolution.value if e.resolution else None,
                "candidates": e.candidates if e.candidates else [],
            }
        )

    return {"nodes": nodes, "edges": edges}


def _run_m2_retrieval_payload(
    graph: Graph,
    issue_text: str,
    top_k: int = 15,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> dict[str, Any]:
    """Execute M2 retrieval pipeline and produce inspection telemetry."""
    filtered = prepare_retrieval_graph(graph)
    seed_result = map_seeds(filtered, issue_text)
    ranked_nodes = rank(filtered, seed_result, top_k=top_k)
    context = assemble_context(graph, ranked_nodes, max_tokens=max_tokens)

    seeds_payload = [
        {
            "node_id": s.node_id,
            "score": round(s.score, 6),
        }
        for s in seed_result.seeds
    ]

    ranked_payload = [
        {
            "rank": r.rank,
            "node_id": r.node_id,
            "score": round(r.score, 6),
        }
        for r in ranked_nodes
    ]

    context_payload = {
        "total_tokens_est": context.total_tokens_est,
        "max_tokens": max_tokens,
        "dropped_count": context.dropped_count,
        "selected_nodes": [
            {
                "index": idx,
                "node_id": cn.node_id,
                "kind": cn.kind,
                "path": cn.file_path,
                "start_line": cn.start_line,
                "end_line": cn.end_line,
                "tokens_est": cn.estimated_tokens,
                "truncated": "[TRUNCATED]" in cn.source,
            }
            for idx, cn in enumerate(context.nodes, start=1)
        ],
        "rendered_markdown": context.rendered_text,
    }

    return {
        "issue_text": issue_text,
        "seeds": seeds_payload,
        "unresolved_seeds": seed_result.unresolved,
        "ranked": ranked_payload,
        "context": context_payload,
    }


def generate_visualization_html(
    graph: Graph,
    report: BuildReport | None = None,
    issues: dict[str, str] | None = None,
    active_issue: str | None = None,
    top_k: int = 15,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    repo_name: str = "Codebase",
) -> str:
    """Generate self-contained HTML/Canvas visualizer with zero external dependencies."""
    graph_data = _serialize_graph_for_visualization(graph)

    # Compute M2 payload for active issue or first preloaded issue
    retrieval_scenarios: dict[str, Any] = {}
    if issues:
        for name, text in issues.items():
            try:
                retrieval_scenarios[name] = _run_m2_retrieval_payload(
                    graph, text, top_k=top_k, max_tokens=max_tokens
                )
            except Exception as ex:
                retrieval_scenarios[name] = {"error": str(ex), "issue_text": text}

    report_data: dict[str, Any] = {}
    if report:
        report_data = {
            "files_ok": report.files_ok,
            "files_total": report.files_total,
            "files_skipped": report.files_skipped,
            "node_counts": report.node_counts,
            "edge_counts": report.edge_counts,
            "resolution": report.resolution,
            "timings": report.timings,
            "merged_redefinitions": report.merged_redefinitions,
        }
    else:
        # Synthesize basic counts from graph
        node_counts: dict[str, int] = {}
        for n in graph.nodes():
            node_counts[n.kind.value] = node_counts.get(n.kind.value, 0) + 1
        edge_counts: dict[str, int] = {}
        for e in graph.edges():
            edge_counts[e.kind.value] = edge_counts.get(e.kind.value, 0) + 1
        report_data = {
            "files_ok": len({n.span.path for n in graph.nodes()}),
            "files_total": len({n.span.path for n in graph.nodes()}),
            "files_skipped": [],
            "node_counts": node_counts,
            "edge_counts": edge_counts,
            "resolution": {},
            "timings": {},
            "merged_redefinitions": 0,
        }

    initial_issue = active_issue or (next(iter(issues.keys())) if issues else None)

    # Pack everything into sanitized JSON payloads
    data_bundle = {
        "repo_name": repo_name,
        "graph": graph_data,
        "report": report_data,
        "retrieval_scenarios": retrieval_scenarios,
        "active_scenario": initial_issue,
        "top_k": top_k,
        "max_tokens": max_tokens,
    }
    bundle_json = json.dumps(data_bundle).replace("</script>", "<\\/script>")
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    vis_js = ""
    try:
        import pyvis

        pyvis_dir = Path(pyvis.__file__).parent
        candidates = sorted(pyvis_dir.rglob("vis-network.min.js"))
        if candidates:
            vis_js = candidates[-1].read_text(encoding="utf-8")
    except Exception:
        pass

    if not vis_js:
        bundled = TEMPLATE_PATH.parent / "vis-network.min.js"
        if bundled.is_file():
            vis_js = bundled.read_text(encoding="utf-8")

    html_content = template.replace("__DATA_BUNDLE_PLACEHOLDER__", bundle_json)
    return html_content.replace("/*__VIS_NETWORK_JS__*/", vis_js)


def export_visualization(
    target: Path,
    out_file: Path,
    issue_file: Path | None = None,
    top_k: int = 15,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> Path:
    """Read graph / repo, compute retrieval, and write standalone HTML."""
    from patchwork.m1_graph import build_graph, build_report

    if target.is_dir():
        repo_name = target.name
        graph = build_graph(target)
        report = build_report(target)
    elif target.is_file():
        repo_name = target.stem
        data = json.loads(target.read_text(encoding="utf-8"))
        graph = Graph.from_dict(data)
        report = None
    else:
        raise FileNotFoundError(f"Target path does not exist: {target}")

    issues: dict[str, str] = {}
    active_issue: str | None = None
    if issue_file and issue_file.is_file():
        issue_name = issue_file.stem
        issues[issue_name] = issue_file.read_text(encoding="utf-8")
        active_issue = issue_name

    # Check if standard E1 issues exist nearby to auto-bundle them for rich demonstration
    e1_dir = Path("benchmarks/e1")
    if e1_dir.is_dir():
        for f in sorted(e1_dir.glob("issue-*.txt")):
            if f.stem not in issues:
                issues[f.stem] = f.read_text(encoding="utf-8")
        if not active_issue and issues:
            active_issue = next(iter(issues.keys()))

    html_content = generate_visualization_html(
        graph=graph,
        report=report,
        issues=issues,
        active_issue=active_issue,
        top_k=top_k,
        max_tokens=max_tokens,
        repo_name=repo_name,
    )

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(html_content, encoding="utf-8")
    return out_file
