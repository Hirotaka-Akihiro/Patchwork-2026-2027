"""Capture source-derived ranking explanations without changing runtime algorithms."""

import json
import sys
from collections import Counter
from pathlib import Path

from patchwork.m1_graph import Graph, build_graph
from patchwork.m2_retrieval import map_seeds, prepare_retrieval_graph, rank

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]


def capture():
    example = json.loads((HERE / "worked-example.json").read_text())
    graph = Graph.from_dict(example["graph"])
    eligible = prepare_retrieval_graph(graph)
    seeds = map_seeds(eligible, example["issue"])
    channels = {}

    # The public result exposes only fused scores. Inspect the actual return
    # frame rather than duplicate the four channel algorithms in this script.
    def record(frame, event, arg):
        if frame.f_code is rank.__code__ and event == "return":
            for name in ("r_lex", "r_struct", "r_file", "r_mention"):
                channels[name] = dict(frame.f_locals[name])

    previous = sys.getprofile()
    try:
        sys.setprofile(record)
        ranked = rank(eligible, seeds)
    finally:
        sys.setprofile(previous)
    rows = []
    for actual, stored in zip(ranked, example["ranked"], strict=True):
        positions = {name: values.get(actual.node_id) for name, values in channels.items()}
        total = sum(1 / (60 + value) for value in positions.values() if value is not None)
        assert actual.node_id == stored["node_id"]
        assert abs(total - actual.score) < 1e-14
        assert abs(total - stored["score"]) < 1e-14
        rows.append({"node_id": actual.node_id, "positions": positions, "score": total})

    requests = build_graph(REPO / "benchmarks/corpora/requests")
    requests_eligible = prepare_retrieval_graph(requests)
    nodes = {node.id: node for node in requests.nodes()}
    call_targets = Counter()
    for edge in requests.edges():
        if edge.kind.value != "calls":
            continue
        target = nodes[edge.dst]
        group = "external_placeholder" if target.span.path == "<external>" else "source_node"
        call_targets[(edge.resolution.value, group)] += 1
    surviving = Counter(
        edge.resolution.value for edge in requests_eligible.edges() if edge.kind.value == "calls"
    )
    data = {
        "explicit_mentions": seeds.explicit_mentions,
        "worked_channels": rows,
        "calls_by_resolution_and_target": [
            {"resolution": resolution, "target": target, "count": count}
            for (resolution, target), count in sorted(call_targets.items())
        ],
        "retained_calls": dict(surviving),
    }
    (HERE / "explanation-verification.json").write_text(json.dumps(data, indent=2) + "\n")
    table = (
        "\\begin{tabularx}{\\linewidth}{@{}Xrrrrr@{}}\n"
        "\\toprule Code element & Lex. & Graph & File & Mention & RRF\\\\\\midrule\n"
    )
    for row in rows:
        name = row["node_id"].split("#")[1].replace("_", r"\_")
        cells = " & ".join(
            str(value) if value is not None else "---" for value in row["positions"].values()
        )
        table += f"\\texttt{{{name}}} & {cells} & {row['score']:.6f}\\\\\n"
    table += "\\bottomrule\n\\end{tabularx}\n"
    (HERE / "worked-channels.tex").write_text(table)
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    capture()
