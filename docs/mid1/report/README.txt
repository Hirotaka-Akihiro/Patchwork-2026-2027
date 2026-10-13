PATCHWORK: FYP-1 MID REPORT
Prepared 12 October 2026
Layout and editorial revision: 13 October 2026
Fixed left/right margins on every page; concise section text.
Accuracy and standards-based diagram revision: 13 October 2026.

OPEN
  Patchwork_Mid1_Report.pdf   Ready-to-read report
  main.tex                   Editable LaTeX entry point
  evidence/compliance-matrix.md   Guideline and outstanding-signoff checklist

BASELINE
  Technical source: origin/docs/mid1-finalize at cd3ca9c.
  Fresh checks: 249 tests; Ruff lint/format and Pyright pass.
  Held-out experiment: stored run at 8942ddb, not freshly rerun.
  Older eff509d measurements are retained only as labeled provenance.
  Code was not merged into the working checkout or modified for the report.
  Main's implementation: eff509d; 72 tests, 1,406 Requests nodes, MRR 0.531667.
  The newer branch: cd3ca9c; 249 tests, 1,273 Requests nodes, MRR 0.525.
  The report appendix explicitly compares these distinct revisions.

BUILD
  Requires XeLaTeX (MiKTeX or TeX Live), Times New Roman, Arial and Consolas.
  In this directory, run twice:
    xelatex -interaction=nonstopmode -halt-on-error -jobname=Patchwork_Mid1_Report main.tex

  BibTeX is not required. references/bibliography.tex contains the
  alphabetically ordered, cited entries. Template placeholder bibliography
  content was removed.

REPRODUCE
  Check out cd3ca9c in a separate verified workspace, install its locked
  environment with uv sync --frozen --all-extras, and run:
    uv run --frozen --offline pytest -q
    uv run --frozen --offline ruff check .
    uv run --frozen --offline ruff format --check .
    uv run --frozen --offline pyright
    uv run --frozen --offline python <absolute-path-to-report>/evidence/reproduce.py

  The script uses the checkout's benchmarks and installed Patchwork package.
  Do not run it on eff509d and describe that result as cd3ca9c.

ACCURACY
  Semantic/numeric verification record: evidence/accuracy-audit.json.

DIAGRAMS
  Official UML/PlantUML example mappings and rebuild guide: diagrams/README.md.
  Editable PlantUML, SVG and vector PDF assets: diagrams/.
  Four report figures; architecture has separate implemented/planned views.
  Semantic check: evidence/verify_diagrams.py --self-test.
  No AI image generation or remote rendering service is used.

SUBMISSION
  Technical content and required chapter/appendix structure are completed.
  Students must review the text and citations, confirm individual ownership,
  supply authentic weekly meeting records and missing Form 10 fields, and
  obtain genuine student/supervisor signatures. No approval is fabricated.
  See evidence/report-disclosure.md for the report's AI/tool disclosure.

TEMPLATE
  Adapted from docs/references/F26_FYP1_Mid_Report_LaTeX_Complete.zip.
  Handbook formatting takes precedence over conflicting template defaults.
  No fixed total-page requirement was found; the example's 56 pages is not
  a prescribed report length. Executive summary is limited to 1-2 pages.
