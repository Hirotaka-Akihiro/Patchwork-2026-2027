# Standards-Based Patchwork Software Engineering Diagrams

These models adhere to the formal **OMG Unified Modeling Language (UML) Version 2.5.1** specification (formal/2017-12-05), **IEEE 1016-2009 (Standard for Information Technology — Systems Design — Software Design Descriptions)**, and established software engineering literature (Fowler, *UML Distilled*; Larman, *Applying UML and Patterns*; Bass et al., *Software Architecture in Practice*).

Every connector, arrow, compartment, multiplicity, and stereotype follows standard UML semantics.

## Diagram Mapping & Formal Modeling Rationale

| Report Figure | UML Diagram Type | Primary Literature Authority | Patchwork Mapping & Modeling Decisions |
|---|---|---|---|
| **Use Cases** (`use-cases.puml`) | UML 2.5.1 Use Case Diagram (§18.1) | Fowler Ch. 7; Cockburn (2000) | Single subject boundary classifier for the Patchwork system. Communication associations with the `Research Operator` are undirected solid lines (per UML 2.5.1 §18.1). Formal `<<include>>` dashed dependencies show execution decomposition (`UC-3` includes `UC-2`, `UC-2` includes `UC-1`, `UC-6` includes `UC-5`, `UC-7` includes `UC-6` and `UC-4`). |
| **Component Architecture** (`architecture.puml`) | UML 2.5.1 Component Diagram (§11.6) | Bass et al. (2021); Clements et al. (2010) | Clean subsystem packaging (`M1: Graph Construction`, `M2: Retrieval & Context`, `Execution & Evaluation`). Formal Provided and Required Interfaces using standard ball-and-socket notation (`IGraphBuilder`, `IGraphQuery`, `IRetrieval`, `IContextPacker`). Explicit consumer-to-supplier dependencies. |
| **Planned Architecture** (`architecture-planned.puml`) | UML 2.5.1 Component Diagram (§11.6) | IEEE 1016-2009 Design Specification | Shows how planned research interventions (M3 LibCST Editor, M4 Traceback Repair, M5 Factorial Harness) integrate with the M1/M2 baseline via published interfaces (`ICSTEdit`, `IRepairLoop`, `ISandbox`). |
| **System Sequence** (`sequence.puml`) | UML 2.5.1 Interaction / Sequence Diagram (§17) | Larman Ch. 15; OMG UML 2.5.1 §17.2 | Detailed interaction lifelines (`CLI`, `Builder`, `Parser`, `Graph`, `Ranker`, `ContextPacker`). Execution specifications (activation bars), typed method call signatures (`build_graph(root_path)`, `rank(issue, top_k)`), loops across source files, and formal dashed return arrows. |
| **Domain Record Model** (`records.puml`) | UML 2.5.1 Class Diagram (§9.2, §11.5) | Fowler Ch. 3 & 5; Gamma et al. (1994) | Rigorous typed class compartments with visibility indicators (`+`/`-`). Formal Composite Aggregation (filled black diamond `*--`) indicates strict lifecycle ownership (`Graph *-- Node`, `Graph *-- Edge`, `Node *-- Span`). Formal Shared Aggregation (hollow diamond `o--`) for context window packaging. Formal enumerations for `NodeKind`, `EdgeKind`, and `CallResolution`. |

## Rebuild Instructions

The diagram toolchain is fully automated via Python and PyMuPDF, using portable PlantUML and OpenJDK:

```bash
# In repository root:
python docs/mid1/report/diagrams/render.py
```

Outputs are automatically emitted as:
- `.svg`: W3C scalable vector graphics.
- `.pdf`: Crisp, publication-grade vector PDF (embedded directly into LaTeX `Patchwork_Mid1_Report.pdf`).
- `.png`: High-resolution 150 DPI inspection preview.

Verification:
```bash
python docs/mid1/report/evidence/verify_diagrams.py --self-test
```
