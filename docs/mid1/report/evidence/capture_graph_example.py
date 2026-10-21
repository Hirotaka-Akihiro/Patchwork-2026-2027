"""Execute a cross-file illustration; this is not a benchmark ablation."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from patchwork.m1_graph import build_graph
from patchwork.m2_retrieval import map_seeds, prepare_retrieval_graph, rank

HERE = Path(__file__).resolve().parent


def capture():
    sources = {
        "store.py": (
            "from arithmetic import amount\n\ndef checkout(price):\n    return amount(price)\n"
        ),
        "arithmetic.py": "def amount(value):\n    return value * 2\n",
    }
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for name, source in sources.items():
            (root / name).write_text(source, encoding="utf-8")
        graph = prepare_retrieval_graph(build_graph(root))
    seeds = map_seeds(graph, "checkout")
    captured = {}

    def record(frame, event, arg):
        if frame.f_code is rank.__code__ and event == "return":
            for name in ("r_lex", "r_struct", "r_file", "r_mention", "ppr_scores"):
                captured[name] = dict(frame.f_locals[name])

    previous = sys.getprofile()
    try:
        sys.setprofile(record)
        ranked = rank(graph, seeds)
    finally:
        sys.setprofile(previous)
    helper = "arithmetic.py#amount"
    caller = "store.py#checkout"
    assert {seed.node_id for seed in seeds.seeds} == {caller}
    assert helper not in captured["r_lex"]
    assert helper not in captured["r_file"]
    assert helper not in captured["r_mention"]
    assert captured["ppr_scores"][helper] > 0
    assert any(
        e.src == caller and e.dst == helper and e.kind.value == "calls" for e in graph.edges()
    )
    data = {
        "sources": sources,
        "issue": "checkout",
        "graph": graph.to_dict(),
        "seed_ids": [seed.node_id for seed in seeds.seeds],
        "channels": captured,
        "ranked": [vars(item) for item in ranked],
        "scope": "Illustration of structural propagation, not comparative evaluation.",
    }
    (HERE / "graph-only-example.json").write_text(json.dumps(data, indent=2) + "\n")
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    capture()
