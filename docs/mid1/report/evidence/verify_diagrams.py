"""Check project diagram semantics, source mapping, and rendered-asset freshness."""

import argparse
import ast
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
DIAGRAMS = HERE.parent / "diagrams"
PARENT_REVISION = "21319eb"


def check_models(diagrams):
    usecases = (diagrams / "use-cases.puml").read_text(encoding="utf-8")
    assert not re.search(r"\bUC[- ]?\d", usecases), "Opaque UC-number label"
    assert re.search(r"evaluate \.\w*\.> retrieve : <<include>>", usecases)
    assert "<<extend>>" not in usecases, "Standalone context must not require a composed extension"
    assert "retrieve <-- client" in usecases and "context <-- client" in usecases
    assert "retrieve ..> build" not in usecases, (
        "Graph build is a precondition, not repeated retrieval"
    )
    fixed = (diagrams / "use-cases.dot").read_text(encoding="utf-8")
    for relationship in (
        "operator -> build",
        "operator -> evaluate",
        "operator -> retrieve",
        "client -> retrieve",
        "client -> context",
        "evaluate -> retrieve",
    ):
        assert relationship in fixed, relationship
    assert 'id="link_evaluate_retrieve", style=dashed, label="<<include>>"' in fixed
    assert "context -> retrieve" not in fixed
    domain = (diagrams / "domain.dot").read_text(encoding="utf-8")
    domain_model = (diagrams / "domain.puml").read_text(encoding="utf-8")
    for left, right in re.findall(r"^(\w+) -+>? (\w+) :", domain_model, re.M):
        assert f"{left} -> {right}" in domain, (left, right)
    planned = (diagrams / "planned-use-cases.puml").read_text(encoding="utf-8")
    assert "<<include>>" not in planned, "Planned toggles must not be unconditional includes"
    records = (diagrams / "records.puml").read_text(encoding="utf-8")
    assert "EXTERNAL" not in records, "External is not a call-resolution enum"
    assert "0..15" not in records, "Configurable default is not a structural multiplicity"
    assert "*--" not in records, "Shared graph records do not imply exclusive ownership"
    for role in ("source", "target"):
        assert f'Edge "0..*" --> "1" Node : {role}' in records
    design = (HERE.parent / "chapters/chapter5_design.tex").read_text(encoding="utf-8")
    design = design.replace(r"\_", "_")
    assert "map_seeds(eligible, issue_text)" in design
    assert "rank(eligible, seeds, top_k=15)" in design
    assert "max_tokens=3500, max_nodes=15" in design
    assert "budget=" not in design, "Context API keyword is max_tokens"
    sequence = (diagrams / "sequence.puml").read_text(encoding="utf-8")
    assert "build_graph(root)" in sequence and "build_report(root)" in sequence
    assert "serialize(" not in sequence and "GraphSummary" not in sequence
    retrieval = (diagrams / "sequence-retrieval.puml").read_text(encoding="utf-8")
    assert "client -> mapper" in retrieval and "client -> ranker" in retrieval
    assert "not m2 rank" in retrieval
    for name in (
        "use-cases",
        "architecture",
        "architecture-planned",
        "records",
        "domain",
        "data-flow",
        "workflow",
        "sequence",
        "sequence-retrieval",
        "sequence-evaluation",
        "planned-use-cases",
        "worked-graph",
    ):
        assert (diagrams / f"{name}.puml").is_file(), name
    graph_source = ast.parse((REPO / "src/patchwork/m1_graph/graph.py").read_text(encoding="utf-8"))
    enum = next(
        n for n in graph_source.body if isinstance(n, ast.ClassDef) and n.name == "CallResolution"
    )
    assert {n.targets[0].id for n in enum.body if isinstance(n, ast.Assign)} == {
        "RESOLVED",
        "AMBIGUOUS",
        "UNRESOLVED",
    }
    mapping = json.loads((diagrams / "concept-map.json").read_text(encoding="utf-8"))
    for name in ("Node", "Span", "Edge"):
        cls = next(n for n in graph_source.body if isinstance(n, ast.ClassDef) and n.name == name)
        fields = {n.target.id for n in cls.body if isinstance(n, ast.AnnAssign)}
        mapped = {f for values in mapping[name]["attributes"].values() for f in values}
        assert mapped == fields, f"Incomplete or invented {name} concept mapping"


def verify(diagrams):
    check_models(diagrams)
    manifest = json.loads((diagrams / "render-manifest.json").read_text(encoding="utf-8"))
    assert {row["diagram"] for row in manifest} == {
        p.stem for p in diagrams.glob("*.puml") if p.stem != "style"
    }
    for row in manifest:
        for name, digest in row["hashes"].items():
            assert hashlib.sha256((diagrams / name).read_bytes()).hexdigest() == digest, (
                f"Stale asset: {name}"
            )
        tree = ET.parse(diagrams / (row["diagram"] + ".svg"))
        text = " ".join(tree.getroot().itertext())
        assert not re.search(r"\bUC[- ]?\d|cd3ca9c", text), row["diagram"]
    svg = ET.parse(diagrams / "use-cases.svg")
    ns = {"s": "http://www.w3.org/2000/svg"}
    assert svg.find(".//s:rect[@id='system_boundary']", ns) is not None
    for actor in ("operator", "client"):
        group = svg.find(f".//s:g[@id='actor_{actor}']", ns)
        assert group is not None and group.find(".//s:circle", ns) is not None
    for origin in ("evaluate",):
        dependency = svg.find(f".//s:g[@id='link_{origin}_retrieve']", ns)
        assert dependency is not None
        assert dependency.find("s:polygon", ns) is None, "Dependency arrowhead must be open"
        assert dependency.find("s:polyline", ns) is not None
        path = dependency.find("s:path", ns)
        assert (
            "stroke-dasharray" in path.attrib.get("style", "") or "stroke-dasharray" in path.attrib
        )
    return {
        "status": "Project semantics and fresh vector assets checked",
        "diagrams": [row["diagram"] for row in manifest],
    }


def self_test():
    faults = [
        ("use-cases.puml", "Build code graph", "UC-1: Build code graph"),
        ("use-cases.puml", "<<include>>", "<<extend>>"),
        ("records.puml", "resolved / ambiguous / unresolved", "RESOLVED / AMBIGUOUS / EXTERNAL"),
        ("records.puml", "unique node collection", "unique node collection 0..15"),
        ("planned-use-cases.puml", "operator -- experiment", "experiment ..> repair : <<include>>"),
    ]
    detected = []
    with tempfile.TemporaryDirectory() as temporary:
        target = Path(temporary) / "diagrams"
        for name, before, after in faults:
            shutil.copytree(DIAGRAMS, target, dirs_exist_ok=True)
            path = target / name
            original = path.read_text(encoding="utf-8")
            assert before in original
            path.write_text(original.replace(before, after), encoding="utf-8")
            try:
                check_models(target)
            except AssertionError as error:
                detected.append({"fault": after, "detected": str(error)})
            else:
                raise AssertionError(f"Missed fault: {after}")
        # The new notation discriminator must fail on the unchanged parent model.
        shutil.copytree(DIAGRAMS, target, dirs_exist_ok=True)
        parent = subprocess.check_output(
            ["git", "show", f"{PARENT_REVISION}:docs/mid1/report/diagrams/use-cases.puml"], cwd=REPO
        ).decode("utf-8")
        (target / "use-cases.puml").write_text(parent, encoding="utf-8")
        try:
            check_models(target)
        except AssertionError as error:
            detected.append({"parent_model": PARENT_REVISION, "detected": str(error)})
        else:
            raise AssertionError("Old model passed the teacher-note discriminator")
    return detected


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    result = verify(DIAGRAMS)
    if args.self_test:
        result["discriminators"] = self_test()
    (HERE / "diagram-verification.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
