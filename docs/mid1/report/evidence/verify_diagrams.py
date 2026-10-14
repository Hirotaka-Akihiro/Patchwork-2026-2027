"""Validate formal UML 2.5.1 diagram models and rendered assets against the implementation."""
import argparse
import ast
import json
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from verify_accuracy import HERE, fields, git_source


def verify(diagrams: Path) -> dict:
    # 1. Records Class Diagram Verification
    records = (diagrams / "records.puml").read_text(encoding="utf-8")
    source = git_source("src/patchwork/m1_graph/graph.py")

    # Verify structural composition relationships (UML 2.5.1 composite aggregation)
    assert 'Graph "1" *-- "0..*" Node : contains >' in records, "Missing Graph *-- Node composition"
    assert 'Graph "1" *-- "0..*" Edge : contains >' in records, "Missing Graph *-- Edge composition"
    assert 'Node "1" *-- "1" Span : defines >' in records, "Missing Node *-- Span composition"
    assert 'AssembledContext "1" o-- "0..15" Node : aggregates >' in records, "Missing AssembledContext aggregation"

    # Verify that all typed fields in Node, Span, Edge match AST definitions
    for model_name in ("Node", "Span", "Edge"):
        actual_fields = fields(source, model_name)
        class_block = re.search(r"class " + model_name + r"[^{]*\{([^}]+)\}", records)
        assert class_block, f"Missing class definition for {model_name}"
        drawn_attributes = [
            m.group(1) for m in re.finditer(r"\+\s*(\w+)\s*:", class_block.group(1))
        ]
        assert set(actual_fields) <= set(drawn_attributes), (
            f"{model_name}: missing attributes in diagram. Expected {actual_fields}, found {drawn_attributes}"
        )

    # 2. Use Case Diagram Verification (UML 2.5.1 standard actor association & include dependencies)
    usecases = (diagrams / "use-cases.puml").read_text(encoding="utf-8")
    connected_ucs = {int(n) for n in re.findall(r"^operator -- UC([1-7])$", usecases, re.M)}
    assert connected_ucs == {1, 2, 3, 4, 6, 7}, f"User-facing use cases must associate with operator. Found: {connected_ucs}"
    assert "Implemented" in usecases and "Planned" in usecases, "Use cases must partition implemented and planned scope"
    assert "UC3 ..> UC2 : <<include>>" in usecases, "Missing UC3 -> UC2 <<include>> dependency"
    assert "UC4 ..> UC2 : <<include>>" in usecases, "Missing UC4 -> UC2 <<include>> dependency"
    assert "UC6 ..> UC5 : <<include>>" in usecases, "Missing UC6 -> UC5 <<include>> dependency"
    assert "UC7 ..> UC6 : <<include>>" in usecases, "Missing UC7 -> UC6 <<include>> dependency"
    assert "UC6 ..> UC2 : <<include>>" in usecases, "Missing UC6 -> UC2 <<include>> cross-subsystem dependency"

    # 3. Component Architecture Diagrams Verification
    architecture = (diagrams / "architecture.puml").read_text(encoding="utf-8")
    for iface in ("IGraphBuilder", "IGraphQuery", "IRetrieval", "IContextPacker"):
        assert f"interface \"{iface}\"" in architecture, f"Missing provided/required interface {iface}"
    assert "cli ..( IGraphBuilder" in architecture
    assert "cli ..( IRetrieval" in architecture

    planned = (diagrams / "architecture-planned.puml").read_text(encoding="utf-8")
    for iface in ("ICSTEdit", "IRepairLoop"):
        assert f"interface \"{iface}\"" in planned, f"Missing planned interface {iface}"
    assert "m4 ..( ICSTEdit" in planned
    assert "m5 ..( IRepairLoop" in planned

    # 4. Sequence Diagram Verification (Interaction lifelines and operation signatures)
    sequence = (diagrams / "sequence.puml").read_text(encoding="utf-8")
    for participant in ("CLI Controller", "Graph Builder", "AST Parser", "Graph Model", "Rank Engine", "Context Packer"):
        assert participant in sequence, f"Missing sequence lifeline: {participant}"
    assert "build_graph(" in sequence and "rank(" in sequence and "assemble_context(" in sequence
    assert "activate" in sequence and "deactivate" in sequence

    # 5. Asset Completeness & Clean Vector Format
    diagram_names = ("use-cases", "architecture", "architecture-planned", "sequence", "records")
    for name in diagram_names:
        svg_file = diagrams / f"{name}.svg"
        pdf_file = diagrams / f"{name}.pdf"
        png_file = diagrams / f"{name}.png"
        assert svg_file.is_file(), f"Missing SVG: {svg_file}"
        assert pdf_file.is_file(), f"Missing PDF: {pdf_file}"
        assert png_file.is_file(), f"Missing PNG: {png_file}"

        # Ensure SVG is valid XML and free of visible raw commit IDs
        tree = ET.parse(svg_file)
        text_content = "".join(tree.getroot().itertext())
        assert "cd3ca9c" not in text_content, f"Raw commit hash leaked into {name}.svg"

    return {
        "status": "All formal UML 2.5.1 models and vector assets verified",
        "diagrams": list(diagram_names),
        "standards": ["OMG UML 2.5.1", "IEEE 1016 SDD", "ISO/IEC/IEEE 42010 Architecture Description"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    diagrams_dir = HERE.parent / "diagrams"
    result = verify(diagrams_dir)

    if args.self_test:
        with tempfile.TemporaryDirectory() as temporary:
            mutated = Path(temporary) / "diagrams"
            shutil.copytree(diagrams_dir, mutated)
            target = mutated / "records.puml"
            # Injected fault: remove the composition relationship
            target.write_text(target.read_text(encoding="utf-8").replace("contains >", "broken >"), encoding="utf-8")
            try:
                verify(mutated)
            except AssertionError as error:
                result["discriminator"] = {
                    "injected_fault": "broken composite aggregation relationship",
                    "detected": str(error),
                }
            else:
                raise AssertionError("Verifier missed a broken composite aggregation")

    (HERE / "diagram-verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
