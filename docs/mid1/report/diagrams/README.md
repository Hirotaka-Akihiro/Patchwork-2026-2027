# Patchwork Report Diagrams

PlantUML/Graphviz produce editable project-specific diagrams; headless Chromium exports SVG/PDF/PNG. No AI image generator or external rendering service is used.

| Source | Purpose |
|---|---|
| use-cases.puml / use-cases.dot | Implemented named goals; actors outside a vertical system boundary; evaluation includes retrieval |
| planned-use-cases.puml | Planned goals without unconditional editing/repair includes |
| architecture.puml | Sparse caller-to-used-component dependencies; no invented interface classes |
| architecture-planned.puml | Planned agent execution and conditional interventions |
| domain.puml / domain.dot | Conceptual domain relationships; fixed planar node placement, not a persistence schema |
| records.puml | Actual graph records, endpoint roles, spans and call uncertainty |
| data-flow.puml | Persisted graph JSON versus derived ranking/context records |
| workflow.puml | Activity flow, empty-seed failure and optional context |
| sequence*.puml | Separate build, query/context and E1 interactions |
| worked-graph.puml | Executed pricing example, checked against worked-example.json |

Graph records may be shared between full/prepared graphs, so no exclusive composition diamonds are claimed.
Context records are not graph Node objects; 15 is configurable, not a fixed multiplicity.
Source/target IDs resolve within a containing graph. Call-resolution values are resolved, ambiguous and unresolved.
In the implemented use-case view, solid open arrows show actor-to-goal navigability. Include/extend/dependency arrows are dashed with open heads; other flow arrows indicate direction.
The exporter sends each current source to PlantUML through stdin, converts filled dependency heads to open polylines through structured SVG DOM APIs, then hashes source/style and output assets together. Existing SVGs are never reused as rendering inputs.
For use cases and the domain model, Graphviz neato uses the corresponding DOT
file's fixed positions. PlantUML files retain the semantic relationships.
The SVG exporter adds the explicit use-case boundary and standard actor symbol,
embeds actor.svg, and keeps edge-label backgrounds clear of connector strokes.
DOT sources and the actor symbol are included in the render manifest and source ZIP.
The report does not claim that automated checks certify every aspect of UML conformance or visual readability.

Notation reference: [OMG UML 2.5.1](https://www.omg.org/spec/UML/2.5.1).
GitCortex reference pages 10--29 demonstrate descriptor tables; pages 39 and 44--49 illustrate domain/behavior/data views.
Its database/application-specific design is not copied into Patchwork, which currently persists graph JSON.

## Rebuild

Set PLANTUML_JAR, GRAPHVIZ_DOT, DIAGRAM_NODE_MODULES (directory containing playwright), and optionally DIAGRAM_CHROMIUM (installed browser executable).
Run `node docs/mid1/report/diagrams/render.cjs`.
The Java runtime must be available. Sources and style are local; dependencies must already be installed.
Run `python docs/mid1/report/evidence/verify_diagrams.py --self-test` with a standard Python interpreter.
render-manifest.json detects stale source/style/output combinations. The current canonical exporter is render.cjs, not the older alternative render.py.

Use `uv run --frozen --offline python docs/mid1/report/evidence/capture_teacher_review.py` to reproduce the example and current E1 validation.
The diagram check compares the example's node IDs, locations and relationships with executed results; labels are shortened only for readability.
