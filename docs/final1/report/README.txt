Patchwork FYP-1 Final Report (Version 2.1) — XeLaTeX Build Package
====================================================================

Baseline & Scope
----------------
- Project: Patchwork (Group ID F26_008) — Stream A Academic R&D, FAST-NUCES Islamabad
- Members: M. Abdullah Ali (23i-2523), M. Abdullah Aamir (23i-2538), M. Ibrahim Kiani (23i-2536)
- Supervisor: Ms. Saira Qamar
- Baseline: feat/final1-codestruct-rebench (Final-1 M1+M2+M3, CodeStruct Alg 1-2, dual-tool-v2 + dual-tool-v3)
- Archival Freeze: docs/mid1/ remains frozen at Week-8 commit 8fa3386 per FAST FYP Handbook Section C.5.1; all active v2.1 artifacts reside under docs/final1/.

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
- `chapters/`: front matter (`01_*`..`07_*`), chapters (`chapter1_*`..`chapter10_*`, `conclusion.tex`), and appendices (`appendix_*.tex`)
- `evidence/`, `diagrams/`, `ThesisFigs/`, `references/bibliography.tex`
