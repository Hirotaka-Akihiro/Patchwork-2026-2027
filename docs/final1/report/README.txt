Patchwork FYP-1 Final Report (Version 2.0) — XeLaTeX Build Package
====================================================================

Baseline & Scope
----------------
- Project: Patchwork (Group ID F26_008) — Stream A Academic R&D, FAST-NUCES Islamabad
- Members: M. Abdullah Ali (23i-2523), M. Abdullah Aamir (23i-2538), M. Ibrahim Kiani (23i-2536)
- Supervisor: Ms. Saira Qamar
- Baseline: main@1a90959 (Final-1 M1+M2+M3 build + feat/final1-docs-and-demo)
- Archival Freeze: docs/mid1/ remains frozen at Week-8 commit 8fa3386 per FAST FYP Handbook Section C.5.1; all active v2.0 artifacts reside under docs/final1/.

Build Instructions (Windows / MiKTeX XeLaTeX)
---------------------------------------------
Run from `docs/final1/report/` twice so cross-references, TOC/LOF/LOT, and page counts stabilize:

    xelatex -interaction=nonstopmode -halt-on-error -jobname=F26_008_i232523_i232538_i232536_Final1 main.tex
    xelatex -interaction=nonstopmode -halt-on-error -jobname=F26_008_i232523_i232538_i232536_Final1 main.tex

Compiled Output
---------------
- `F26_008_i232523_i232538_i232536_Final1.pdf`

Structure
---------
- `main.tex`, `fast-nuces-bs.cls`, `tikz-uml.sty`
- `frontmatter/`: `01_titlepage.tex` .. `07_list_of_abbreviations.tex` (updated for Final-1 v2.0)
- `chapters/`: `chapter1_introduction.tex` .. `chapter10_deployment_handover.tex`, `conclusion.tex` (includes `chapter7_iteration2.tex`)
- `appendices/`: `appendix_requirements.tex` .. `appendix_compliance_matrix.tex`
- `references/bibliography.tex`, `diagrams/`, `ThesisFigs/`
