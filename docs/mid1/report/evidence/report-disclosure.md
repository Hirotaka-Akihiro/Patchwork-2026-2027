# Report Preparation Disclosure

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
