Patchwork FYP-1 Final Report (Version 2.0) — XeLaTeX Build Package
====================================================================

Baseline & Scope
----------------
- Project: Patchwork (Group ID F26_008) — Stream A Academic R&D, FAST-NUCES Islamabad
- Members: M. Abdullah Ali (23i-2523), M. Abdullah Aamir (23i-2538), M. Ibrahim Kiani (23i-2536)
- Supervisor: Ms. Saira Qamar
- Baseline: docs/final1/ canonical evaluation lit-4arm-v1 (k=3, 336 rollouts); CodeStruct Alg 1-2 (Final-1 M1+M2+M3)
- Archival Freeze: docs/mid1/ remains frozen at the Week-8 Mid-1 baseline per FAST FYP Handbook Section C.5.1; all active v2.0 artifacts reside under docs/final1/.

Build Instructions (Windows / MiKTeX XeLaTeX)
---------------------------------------------
Run from `docs/final1/report/` twice so cross-references, TOC/LOF/LOT, and page counts stabilize:

    xelatex -interaction=nonstopmode -halt-on-error main.tex
    xelatex -interaction=nonstopmode -halt-on-error main.tex
    xelatex -interaction=nonstopmode -halt-on-error main.tex

Compiled Output
---------------
- `FYP1-FinalReport-F26-008-Patchwork.pdf`

Structure
---------
- `main.tex`, `fast-nuces-bs.cls`
- `chapters/`: front matter (`01_*`..`07_*`), chapters (`chapter1_*`..`chapter10_*`, `conclusion.tex`), and appendices (`appendix_*.tex`)
- `figures/` (6 UI screenshots), `tikz/` (20 diagrams + `tikz-uml.sty`), `ThesisFigs/`, `references/bibliography.tex`
