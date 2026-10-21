"""Regenerate the worked example and recheck E1 with the active implementation."""

import json
import platform
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from patchwork.m1_graph import build_graph, build_report
from patchwork.m2_retrieval import (
    assemble_context,
    e1_result_to_dict,
    load_e1,
    map_seeds,
    prepare_retrieval_graph,
    rank,
    run_e1,
)

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SOURCE = """def calculate_total(price, quantity):
    return price * quantity


def checkout(price):
    return calculate_total(price, 2)
"""
ISSUE = "checkout returns the wrong amount. Inspect `calculate_total` in pricing.py."


def capture():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        (root / "pricing.py").write_text(SOURCE, encoding="utf-8")
        graph = build_graph(root)
        filtered = prepare_retrieval_graph(graph)
        seeds = map_seeds(filtered, ISSUE)
        ranked = rank(filtered, seeds)
        context = assemble_context(graph, ranked)
        example = {
            "purpose": "Illustrative input, not a benchmark or repaired defect",
            "source": SOURCE,
            "issue": ISSUE,
            "graph": graph.to_dict(),
            "seeds": asdict(seeds),
            "ranked": [asdict(row) for row in ranked],
            "context": asdict(context),
        }
        assert len(graph.nodes()) == 3 and len(graph.edges()) == 3
        assert {r.node_id for r in ranked} == {"pricing.py#calculate_total", "pricing.py#checkout"}
        assert context.total_tokens_est <= 3500 and len(context.nodes) == 2
        assert context.rendered_text.count("```python") == 2
    corpus = REPO / "benchmarks/corpora/requests"
    start = time.perf_counter()
    graph = build_graph(corpus)
    elapsed = time.perf_counter() - start
    report = build_report(corpus)
    repeated = build_graph(corpus)
    assert repeated.sha256() == graph.sha256()
    filtered = prepare_retrieval_graph(graph)
    contexts = []
    for issue in load_e1(REPO / "benchmarks/e1"):
        ranked = rank(filtered, map_seeds(filtered, issue.text))
        ctx = assemble_context(graph, ranked)
        contexts.append(
            {
                "issue": issue.issue_id,
                "estimated_tokens": ctx.total_tokens_est,
                "nodes": len(ctx.nodes),
                "fix_node_included": any(n.node_id in issue.expected_funcs for n in ctx.nodes),
            }
        )
    validation = {
        "checked_on": "2026-10-21",
        "python": platform.python_version(),
        "nodes": len(graph.nodes()),
        "edges": len(graph.edges()),
        "sha256": graph.sha256(),
        "repeat_hash_equal": True,
        "single_build_seconds": elapsed,
        "build_report": report.to_dict(),
        "e1": e1_result_to_dict(run_e1(graph, REPO / "benchmarks/e1")),
        "context": contexts,
        "held_out_rerun": False,
    }
    for name, value in (
        ("worked-example.json", example),
        ("validation-teacher-review.json", validation),
    ):
        (HERE / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    # These snippets are generated from executed results, never typed-in measurements.
    (HERE / "worked-source.tex").write_text(
        "\\begin{lstlisting}[language=Python]\n" + SOURCE + "\\end{lstlisting}\n",
        encoding="utf-8",
    )
    table = (
        "\\begin{tabularx}{\\linewidth}{@{}lXr@{}}\n"
        "\\toprule Rank & Code element & Fusion score\\\\\\midrule\n"
    )
    for row in example["ranked"]:
        label = row["node_id"].split("#")[1].replace("_", r"\_")
        table += f"{row['rank']} & \\texttt{{{label}}} & {row['score']:.6f}\\\\\n"
    table += "\\bottomrule\n\\end{tabularx}\n"
    table += (
        f"Estimated context size: {example['context']['total_tokens_est']} tokens; "
        "two code blocks; no truncation.\n"
    )
    (HERE / "worked-ranking.tex").write_text(table, encoding="utf-8")
    (HERE / "worked-context.tex").write_text(
        "\\begin{lstlisting}\n" + example["context"]["rendered_text"] + "\\end{lstlisting}\n",
        encoding="utf-8",
        newline="",
    )
    print(
        json.dumps(
            {
                "nodes": validation["nodes"],
                "edges": validation["edges"],
                "e1": validation["e1"]["aggregate"],
                "example": example["ranked"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    capture()
