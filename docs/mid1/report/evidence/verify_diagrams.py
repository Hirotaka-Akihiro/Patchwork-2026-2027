"""Validate reader-facing UML concepts against the pinned implementation."""
import argparse
import ast
import json
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from verify_accuracy import HERE, fields, git_source

def verify(diagrams):
    records = (diagrams / "records.puml").read_text()
    mapping = json.loads((diagrams / "concept-map.json").read_text())
    source = git_source("src/patchwork/m1_graph/graph.py")
    graph = next(c for c in ast.parse(source).body if isinstance(c, ast.ClassDef) and c.name == "Graph")
    init = next(f for f in graph.body if isinstance(f, ast.FunctionDef) and f.name == "__init__")
    graph_attrs = [n.target.attr for n in init.body if isinstance(n, ast.AnnAssign)]
    for name, model in mapping.items():
        actual = graph_attrs if name == "Graph" else fields(source, name)
        block = re.search(r'class "' + re.escape(model["title"]) + r'" as ' + name + r' \{([^}]+)\}', records).group(1)
        drawn = [line.strip() for line in block.strip().splitlines()]
        assert drawn == list(model["attributes"]), f"{name}: unexpected conceptual attributes {drawn}"
        for label, attributes in model["attributes"].items():
            assert set(attributes) <= set(actual), f"{label}: nonexistent source attributes"
    assert 'Node "0..*" --> "1" Span' in records
    assert not re.search(r'^Edge .*-->.*Node', records, re.M)
    usecases = (diagrams / "use-cases.puml").read_text()
    assert {int(n) for n in re.findall(r'^operator --> UC([1-7])$', usecases, re.M)} == set(range(1, 8))
    assert 'rectangle "Implemented"' in usecases and 'rectangle "Planned"' in usecases
    architecture = (diagrams / "architecture.puml").read_text()
    dependencies = re.findall(r'^\s+(\w+) \.\.> (\w+)', architecture, re.M)
    assert set(dependencies) == {("cli", "analysis"), ("cli", "evaluation"), ("context", "analysis"), ("evaluation", "analysis")}
    cli = ast.parse(git_source("src/patchwork/cli.py"))
    rank_fn = next(n for n in cli.body if isinstance(n, ast.FunctionDef) and n.name == "_cmd_m2_rank")
    calls = {n.func.id for n in ast.walk(rank_fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert {"prepare_retrieval_graph", "map_seeds", "rank"} <= calls and "assemble_context" not in calls
    planned = (diagrams / "architecture-planned.puml").read_text()
    assert 'package "Planned"' in planned and "m5 ..> m3" in planned and "m5 ..> m4" in planned
    sequence = (diagrams / "sequence.puml").read_text()
    assert 'participant Patchwork as system' in sequence and 'system -> system' not in sequence
    assert sequence.count('operator -> system') == 2 and sequence.count('system --> operator') == 2
    assert 'note ' not in sequence and '--out' not in sequence
    for name in ("use-cases", "architecture", "architecture-planned", "sequence", "records"):
        svg = diagrams / (name + ".svg")
        ET.parse(svg)
        assert (diagrams / (name + ".pdf")).is_file()
        text = "".join(ET.parse(svg).getroot().itertext())
        assert "cd3ca9c" not in text and "node_at" not in text and "assemble_context" not in text
    return {"baseline": "cd3ca9c", "concept_mapping": mapping, "implemented_dependencies": dependencies,
            "scope": "Reader-facing overview; byte offsets, collection internals and detailed CLI diagnostics remain in report text",
            "status": "source and render checks passed"}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    diagrams = HERE.parent / "diagrams"
    result = verify(diagrams)
    if args.self_test:
        with tempfile.TemporaryDirectory() as temporary:
            mutated = Path(temporary) / "diagrams"
            shutil.copytree(diagrams, mutated)
            target = mutated / "records.puml"
            target.write_text(target.read_text().replace("  Documentation", "  Student name"))
            try:
                verify(mutated)
            except AssertionError as error:
                result["discriminator"] = {"injected_fault": "invented Code element attribute", "detected": str(error)}
            else:
                raise AssertionError("Verifier missed an invented attribute")
    (HERE / "diagram-verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
