# Standards-Based Patchwork Diagrams

These are new Patchwork models using real published UML notation and official
PlantUML example structures. They are not copied research-result figures or
claimed to be previously published diagrams of Patchwork. Only generic syntax
and notation patterns are adapted; project labels and relationships come from
the verified cd3ca9c source, requirements and API behavior.

## Internet Sources and Mapping

| Report figure | Official example / notation source | Patchwork mapping |
|---|---|---|
| Use cases | [PlantUML actors, use cases and packages](https://plantuml.com/use-case-diagram) | Research operator outside one Patchwork boundary; UC-1 through UC-4 implemented; UC-5 through UC-7 planned; arrowed actor interactions routed clear of headings |
| Components | [PlantUML UML2 components and dependencies](https://plantuml.com/component-diagram) | Reader-facing capabilities; analysis/retrieval groups M1/M2; the planned M3-M5 package has one shared dependency on existing capabilities. Internal links are omitted; arrows are consumer-to-supplier dependencies |
| System sequence | [PlantUML participants and returns](https://plantuml.com/sequence-diagram) | Operator and Patchwork lifelines; two high-level requests and two responses. Exact commands, optional exports and diagnostics remain in report text |
| Conceptual classes | [PlantUML attributes, associations and cardinalities](https://plantuml.com/class-diagram) | Repository graph, code element, relationship and source location use readable attribute names. concept-map.json maps them to actual fields; byte offsets and collection internals are omitted from the figure |

Notation authority: [OMG UML 2.5.1](https://www.omg.org/spec/UML/2.5.1),
formal/2017-12-05, December 2017. Official PDF metadata was inspected locally;
the report cites this specification. A package's planned label expresses project
status. Dashed arrows retain their UML dependency/return meaning and do not
signify incomplete work. The models do not assert exclusive ownership of
shared Node, Edge or Span objects. Detailed edge ordering/nonuniqueness and
graph-relative endpoint constraints remain in the report text, not diagram labels.

No AI image generator or remote diagram-rendering service is used. PlantUML
renders the editable source locally; Graphviz handles automatic layout;
Playwright prints SVG to vector PDF. PNGs are inspection previews only.

## Rebuild

Tools used: PlantUML MIT build 1.2025.0; portable Graphviz 12.2.1;
Java 8; Playwright 1.62.1 with Chromium. Diagram tools are support-only,
not dependencies of the Patchwork runtime.

Downloads:
- [Official PlantUML release](https://github.com/plantuml/plantuml/releases/tag/v1.2025.0).
- [Official Graphviz downloads](https://graphviz.org/download/).

The Graphviz Windows archive SHA-256 was checked against its publisher file:
`82c34e6a73b8158bee357d1c51aac08925edc8f4a9f517f591fb8df989405ad4`.
Downloaded PlantUML jar SHA-256:
`98fc456e6770cca09710f392e4ae343e8c8b3cda5d54d77fae7df15523bb435e`
(recorded identity, not an independent publisher-signature check).

Set `PLANTUML_JAR` to the jar path, `GRAPHVIZ_DOT` to dot.exe,
and `DIAGRAM_NODE_MODULES` to a node_modules directory containing Playwright.
`DIAGRAM_CHROMIUM` can select an installed Chromium executable. Run
`node render.cjs`. Outputs are SVG, PDF and PNG; the report embeds the PDFs.
Retain the tools' license notices. No downloaded binaries are shipped in the
report source package. The standards/example URLs are documentation sources,
not runtime services.
