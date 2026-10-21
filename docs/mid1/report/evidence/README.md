# Current Report Verification

The teacher-note revision is dated 21 October 2026. No runtime algorithm, test,
dependency-lock, or source-package implementation file was changed by this revision.

## Current Artifacts

The 22 October follow-up removes editorial residue, uses ruled/numbered
algorithm descriptions, and refines the implemented use-case view. The
21 October quality timings and diagnostic measurements remain dated evidence;
the 79-instance held-out execution is still represented by its stored results.

- `validation-teacher-review.json`: fresh Requests build/repeat hashes, E1 metrics,
  resolution counts and context inspection. Counts/E1/context match prior values;
  the builder's resolved-call metadata and graph hash are updated, not asserted
  identical to the old implementation.
- `worked-example.json` and `worked-*.tex`: executed input/graph/seeds/ranking/context.
  Listing line endings are normalized without changing code content.
- `quality-teacher-review.json`: current locked/offline lint, formatting, type and
  pytest records; 257 passed in 58.41 s. A separate preliminary run passed in 69.97 s.
- `diagram-verification.json`: source/API/data mapping, rendered-asset hashes,
  open dashed include head, injected-error tests and a failing parent-model check.
- `teacher-review-verification.json`: teacher-note coverage, displayed context
  values and held-out aggregates/intervals recomputed from stored rows.
- `document-audit.json`: current compiled PDF structure, abstract length, page
  geometry, captions/references and template headings.
- `explanation-verification.json` / `worked-channels.tex`: actual four-channel
  positions and fused totals, plus current call-target categories.
- `editorial-verification.json`: prose/PDF residue scan, injected-residue
  discriminators and complete numbered algorithm locations.
- `graph-only-example.json`: executed two-file illustration with one lexical
  seed and a connected helper receiving only a graph-channel contribution.
  This is not a benchmark ablation or evidence of improved localization.

## Commands

From the repository root:

```text
uv run --frozen --offline python docs/mid1/report/evidence/capture_teacher_review.py
python docs/mid1/report/evidence/run_teacher_quality.py
python docs/mid1/report/evidence/verify_diagrams.py --self-test
python docs/mid1/report/evidence/audit_report.py
python docs/mid1/report/evidence/verify_teacher_review.py
uv run --frozen --offline python docs/mid1/report/evidence/capture_explanations.py
uv run --frozen --offline python docs/mid1/report/evidence/capture_graph_example.py
python docs/mid1/report/evidence/verify_editorial_revision.py --self-test
```

Capture/quality use the installed locked project environment; PDF checks require
pypdf (provided in the bundled workspace runtime during this revision).
Render diagrams using `../diagrams/README.md`, then compile `main.tex` with
XeLaTeX using job name `Patchwork_Mid1_Report`, repeating until references settle.
The document audit requires the actual compile log; it no longer assumes margins
or reference validity if that log is absent. Compile warnings include installed
font substitutions and the known nonfatal longtable glue warning described by
the [LaTeX maintainers](https://github.com/latex3/latex2e/issues/1907); no global
TeX installation update or warning-suppression patch was made.

Other dated validation/accuracy/language records and their scripts are retained
as historical evidence. They are not the acceptance commands for this revision;
in particular, `verify_accuracy.py` and `audit_language_revision.py` encode older
prose/version assumptions.

## Limits

The full 79-instance held-out execution was not repeated. Aggregates/intervals
were recomputed from its stored rows. No inference-model fit, model-tokenizer
budget, repair-success rate or factorial result is established. Automated checks
do not certify every sentence or every UML convention. Independent Codex review
found source-span placeholders and invalid-budget preconditions, now qualified;
tool review is not supervisor/student acceptance. Authentic contributions,
minutes, signatures and Form 13 approval remain human responsibilities.
