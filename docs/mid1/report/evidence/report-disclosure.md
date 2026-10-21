# Report Preparation Disclosure

## Teacher-Note Revision (21 October 2026)

Codex provided core-assist for source-grounded prose, tabular use cases, granular
requirements, conceptual/data/workflow/sequence diagrams, an executed example,
current E1 validation, and held-out aggregate recomputation. An independent Codex
agent supplied peer review, not student/supervisor approval. PlantUML/Graphviz and
local headless Chromium generated vector assets; no image-generation model was
used. XeLaTeX, pypdf, pypdfium2 and Pillow supported PDF/layout checks.
The original algorithm/runtime files are unchanged. Full held-out execution,
inference/tokenizer feasibility and repair success were not rerun or established.
Current verification entry point: README.md in this directory. Earlier dated
records below retain their historical scope, not current acceptance authority.

Date: 12 October 2026. Status: human review and signatures pending.

13 October 2026 revision: Codex corrected mirrored page margins, condensed
report prose, preserved the required headings and quantitative evidence, and
rebuilt/inspected the PDF. This is core-assist; student review remains pending.

OpenAI Codex was used as **core-assist** for institutional-guideline extraction,
repository inspection, evidence reconciliation, literature verification, report
drafting, test execution, LaTeX preparation, and layout checks. It did not supply
student/supervisor signatures or claim individual ownership.

Validation: the 249-test suite and Ruff/Pyright checks passed on an isolated
export of cd3ca9c. Fresh E1/context measurements are saved in
validation-cd3ca9c.json. The 79-instance held-out experiment is inspected stored
evidence, not a fresh run. The older eff509d measurements remain explicitly
historical. No implementation was modified to improve report results.

Tools used for report production (not Patchwork runtime dependencies):
- OpenAI Codex: core-assist; proprietary hosted service; student review pending.
- Python and pypdf: document extraction and PDF checks; support use.
- Pillow: rendered-page contact sheets; support use.
- MiKTeX/XeLaTeX, LaTeX packages, and the supplied FAST template: typesetting;
  support use; retain each distribution's license notices.
- Poppler pdftoppm/pdftotext: local PDF rendering/layout inspection; support use.
- uv, pytest, Ruff, Pyright and the source branch's locked evaluation extras:
  verification; versions are recorded by the source lock and quality evidence.

Fallback: the report source, raw measurements, and cited source artifacts permit
manual verification and editing. Students must check the prose and bibliography,
confirm contribution attribution, and sign Form 13 and the AI-use log with the
required supervisor countersignature. No signature is generated.

Research costs and development costs are distinct: a local, open-source research
pipeline need not require a commercial API, but report assistance and hardware
are not asserted to be cost-free.

## Accuracy Verification (2026-10-13)

At the original verification, main was 879d017 and retained the eff509d
implementation. Report measurements describe cd3ca9c, irrespective of later merges.
Fresh verification reproduced the report-baseline E1/context values and hashes;
249 tests passed, Ruff lint/format checks passed (54 files already formatted),
and Pyright returned 0 errors/0 warnings. Historical main separately passed
72 tests. Exact rerun timings are preserved in the quality-check records.
Stored held-out aggregates and intervals were recalculated from 79 rows; the
full held-out execution was not rerun. Original 12 October measurements remain
unchanged and retain their original dates/timings.

Independent agents reviewed quantitative/revision claims.
This is tool-assisted peer review, not student/supervisor approval. The revised
report is prepared on a separate PR branch; main is not modified or merged.

## Standards-Based Diagrams (2026-10-13)

At the user's request, official Internet UML and PlantUML examples were
researched and mapped to Patchwork. Four report figures use standard use-case,
component, system-sequence and class notation; the component figure separates
implemented and planned dependencies. Models are new project-specific drawings,
not copied published Patchwork results. Provenance: `diagrams/README.md`.

PlantUML MIT 1.2025.0, Graphviz 12.2.1, Java 8, and Playwright 1.62.1/Chromium
provided support-only local rendering and vector PDF export. No AI image
generator or external rendering server was used. Static checks compare stored
fields with cd3ca9c, qualify ID endpoints by containing graph, and check CLI
and dependency semantics. Independent review and rendered-page inspection
support validation; student review/signatures remain pending.

Readability revision: diagrams now use human-readable capability and concept
labels, sparse dependency summaries and four sequence messages. Raw field/API
names, revision identity, optional exports and diagnostic details remain in
the report or the machine-readable concept mapping. Arrow routing and page-size
previews are checked; no runtime behavior or measured outcomes are changed.

## Language Revision (2026-10-13--14)

Codex tightened phrasing, removed repeated summaries, distinguished planned
work from completed capabilities, and dated the historical main comparison.
Required headings, technical values, citations, and diagram assets are retained.
This is core-assist; student review and signatures remain pending.

## Readable Implementation Labels (2026-10-14)

At the user's request, visible commit identifiers were replaced with descriptive
implementation and milestone labels. Exact version mappings remain in
implementation-records.json. validation-mid1.json preserves the original
validation data under a readable filename. No measurements or diagram assets
were changed.

Follow-up: removed snapshot and implementation-version labels from the report.
The prose now states the Mid-1 capabilities directly and refers to the report's
own test results and acceptance evidence. Exact source provenance remains only
in supporting records. Both source and extracted PDF text are checked for
remaining snapshot wording and commit identifiers.

## Editorial and Algorithm Presentation (2026-10-22)

Codex verified the supplied independent audits against report sources and active
M1/M2 code, removed revision/reviewer-response residue from the submitted prose,
and retained required declarations and factual limitations. Three ruled,
line-numbered algorithm descriptions summarize the existing seed/rank/packing
logic. PlantUML renders the connected implemented use-case view; accompanying
design text explains planned rejection/terminal paths. The four channel positions and call-target
categories were inspected from actual execution; no runtime algorithm or stored
benchmark outcome was changed. Local automated checks and a separate Codex peer
review support this revision; they are not human sign-off.

## Layout and Content Follow-Up (2026-10-22)

Codex used the supplied GitCortex use-case page as a structural reference, with
Patchwork-specific roles and goals. Graphviz neato fixed-position DOT sources
now control use-case and conceptual-domain layouts; standard SVG actors and an
explicit system boundary accompany the use cases. The API workflow is a fourth
ruled algorithm. Actual Python, CLI commands, and generated Markdown retain
their exact contents in ruled, numbered listings with input descriptions.
Chapters 8 and 9 were expanded against repository evidence and planned contracts;
confirmed individual authorship was not invented. FAST bibliography entries and
their citations were removed at the user's request, while institutional layout
and required sections remain in force. A separate Codex worker drafted and
reviewed the two expanded chapters. No runtime behavior or benchmark value changed.
