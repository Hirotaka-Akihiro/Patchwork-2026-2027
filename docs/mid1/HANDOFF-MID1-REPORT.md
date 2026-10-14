# Mid-1 Report Tail — Group Handoff (M4-H1)

Working document for the team filling the remaining Mid-1 report files. Not a
committee artifact. Imperative; follow the binding rules (Section 3) exactly.

**Base state:** branch `docs/mid1-finalize` @ `2328b3a` (verified 2026-10-11).
All ten main chapters are populated. **There is no chapter 7** — the
template's numbering jumps 06 → 08; do NOT create a `chapter7_*` file.
Verified chapter commits: ch1 `48046fb`, ch2 `9c363a4`, ch3 `e4d194d`
(+ ground-truth reset `93447b3`), ch4 `6e7f587`, ch5 `125e4c3` + `8b0688e`,
ch6 `f8f69db`, ch8 `403f960` + `ad7b5b5`, ch9 `44f9402`, ch10 `2328b3a`.
Supporting repairs: bib `3c108e1`, SLR id fixes `0bac2ba`, SLR date `f420305`,
SLR F6 cherry-pick `7e3b14b`, SDS adjacency `429d0de` + provenance `d6d6ffd`.
Report currently compiles clean-room: 147 pages, 0 fatals, 0 undefined refs,
41 bibitems; gates green (pyright 0/0, ruff, 249 tests).

## 1. State of the report (file level)

**Done** (all in `docs/mid1/report/`): `main.tex` (skeleton),
`references/references.bib` (43 entries, 39 machine-verified), front matter
(`chapters/01_students_submission.tex`, `02_anti_plagiarism.tex`,
`03_authors_declaration.tex`), all ten main chapters
(`chapter1_introduction.tex` … `chapter10_fyp2_plan.tex`, no chapter7).

**Remaining** (all in `docs/mid1/report/chapters/`):

| File | TODO marker | What fills it |
|---|---|---|
| `appendix_action_register.tex` | `TODO(content-slice)` | Form-10 register ← `docs/mid1/panel-actions.md` |
| `appendix_meetings.tex` | `TODO(content-slice)` | Defense record + work ledger (Section 2) |
| `appendix_repository.tex` | `TODO(content-slice)` | Ownership map ← `docs/mid1/ownership.md` + ch9 |
| `appendix_requirements.tex` | `TODO(content-slice)` | Full SRS tables ← `docs/mid1/srs.md` |
| `appendix_test_cases.tex` | `TODO(content-slice)` | ch8 tables + tests/ tree |
| `appendix_diagrams.tex` | `TODO(content-slice)` | Pending-slot prose (diagrams halted) |
| `04_abstract.tex` | `TODO(content-slice)` | ≤1-page abstract distilled from ch1+ch8 |
| `06_executive_summary.tex` | `TODO(content-slice)` | 1–2 page decision-oriented summary |
| `conclusion.tex` | `TODO(content-slice)` | Chapter-level synthesis only |
| `07_abbreviations.tex` | none (currently a 3-row stub: FYP/FR/NFR) | Full acronym list from actual usage |

Note: `TODO(owner)` placeholders live in `main.tex` (student names/rolls),
`01_students_submission.tex` (signature lines) and
`chapter9_development_evidence.tex` (ownership slots) — those cells stay
placeholders until the owner fills them (Rule 3d).

## 2. Per-file instructions

- **`appendix_action_register.tex`** — source: `docs/mid1/panel-actions.md`
  (Form 10, v1.0, 2026-10-11).
  - Reproduce **P1, P2, P3 exactly** — the committee's three comments and
    their recorded actions/status/evidence. Full Form-10 detail: header table
    (Form, Version, Date, Defense held 2026-09-26, score 23.5/30) and the
    register table.
  - The internal engineering items F1–F7 (SDS) are **never** panel actions —
    exclude them (Rule 3a).
- **`appendix_meetings.tex`** — **real records only; no invented meetings.**
  - Two real events exist: the proposal defense (2026-09-26; committee
    evaluation 23.5/30) and the dated work ledger in
    `docs/mid1/ai-usage-log.md` (2026-08 → 2026-09 through 2026-10-10).
  - Render the work ledger as the "progress evidence" — copy dates,
    milestones, and verification gates from the committed log verbatim.
    No other meetings happened; do not fabricate review sessions or dates.
- **`appendix_repository.tex`** — sources: `docs/mid1/ownership.md` +
  chapter 9 (`chapter9_development_evidence.tex`) verified facts.
  - Include the module→requirement→owner map (M1–M5, docs, eval rows) with
    owner cells as `TODO(owner)` placeholders (Rule 3d).
  - Verified repository facts to carry: tags `m1-complete` (2026-09-26) and
    `m2-complete` (2026-09-30); PR #6 merged; PRs #7/#8/#9 open (stacked:
    #9 on #8 on #7; #7 = M1 hardening, #8 = M2/eval, #9 = lit hygiene);
    90 commits on `main` at report date.
- **`appendix_requirements.tex`** — source: `docs/mid1/srs.md` (v0.1,
  2026-09-26).
  - Full FR-1..8 and NFR-1..6 tables. **IDs are stable** — they must match
    chapter 4 exactly (ch4 is the SRS summary; the appendix carries the full
    acceptance-criterion text). Do not renumber or rename.
- **`appendix_test_cases.tex`** — sources: chapter 8
  (`chapter8_testing.tex`) tables + the `tests/` tree.
  - Current suite: **249 tests** — `tests/m1` 28, `tests/m2` 79,
    `tests/reporting` 22, `tests/evalcorpus` 113, root 7. Verify counts with
    `uv run pytest --collect-only` at write time; every cited number comes
    from a committed artifact (Rule 3f).
- **`appendix_diagrams.tex`** — **no figures.** Diagram production is
  halted (Rule 3i). Write brief prose naming the pending slots and pointing
  at the interim models: ch4 use-case content-model table; ch5 component,
  entity-relationship, and dataflow content-model tables; all four carry
  `% TODO(figure-pending)` marks (2026-10-11). The appendix body may be a
  short "diagrams pending — see chapter tables" note; keep the scaffold
  heading.
- **`04_abstract.tex`** — ≤1 page. Distill from an abstract-level reading of
  ch1 (problem/vision) and ch8 (measured results). **No new claims** — every
  number must appear in a committed artifact.
- **`06_executive_summary.tex`** — 1–2 pages, decision-oriented: what exists
  (M1/M2 built and measured), what it measured (E1 + SWE-bench Pro held-out
  numbers, as in ch8), what remains (M3–M5, diagram block, owner items in
  Section 6). No new claims.
- **`conclusion.tex`** — chapter-level synthesis only. Summarize what each
  chapter established; **no new claims, no new numbers**.
- **`07_abbreviations.tex`** — expand the 3-row stub (FYP/FR/NFR) to cover
  acronyms actually used in the report. Grep the `.tex` files, e.g.
  `grep -ohE '\b(CPG|PPR|RRF|MRR|MAP|NFR|SRS|SDS|CI|LLM|API|MCP|DOI|TF-IDF|GLMM|ANOVA|E1|POC)\b' chapters/ | sort | uniq -c`.
  Include what is actually in use; every row = acronym + expansion.

## 3. Binding content rules (owner-directed — violating any = rework)

- **(a)** The Form-10 register is **P1–P3 only** — the committee's
  three-comment evaluation. The internal engineering notes F1–F7 are never
  panel actions.
- **(b)** **Zero fabricated history.** No meetings that didn't happen, no
  quoted correspondence, no invented dates. The only real meeting is the
  2026-09-26 defense; progress evidence comes from the dated
  `docs/mid1/ai-usage-log.md` ledger.
- **(c)** **Zero "Castor" mentions anywhere** in the report. Castor is
  development tooling, not part of the FYP. (Current state: no `.tex` file
  in `docs/mid1/report/` contains the string — keep it that way.)
- **(d)** `TODO(owner)` cells (student names/rolls in `main.tex` and
  `01_students_submission.tex`, ownership slots in ch9 and
  `appendix_repository.tex`) **stay placeholders** until the owner fills
  them.
- **(e)** The template file/section skeleton is **1:1 binding** (rubric
  Criterion 1 compliance gate). Keep every heading the scaffold has; fill
  bodies, never delete or rename sections.
- **(f)** **Citations:** only keys existing in
  `references/references.bib` (43 entries; 39 machine-verified, 4 skips —
  no new keys without running the validator, Section 4). **Every number**
  must come from a committed artifact — read it before citing it.
- **(g)** The substrate is a **typed code property graph**. Never call the
  project's own design a "knowledge graph" (the term is reserved for the
  prose-document systems discussed in ch2).
- **(h)** **Never reference anything under `defense/poc/`.** It is frozen,
  quarantined evidence; the report does not cite it.
- **(i)** **No figure wiring.** The `% TODO(figure-pending)` slots (ch4
  use-case; ch5 component/ERD/dataflow) and the empty `appendix_diagrams`
  slot stay exactly as they are until the diagram block is re-opened
  (Section 5).

## 4. How to build and gate

From repo root (Python gates):

```bash
uv run pyright            # expect 0 errors / 0 warnings
uv run ruff check
uv run ruff format --check
TMPDIR=/tmp uv run pytest   # expect 249 passing
```

From `docs/mid1/report/` (clean-room LaTeX):

```bash
rm -f main.aux main.toc main.lof main.lot main.bbl main.blg main.out
pdflatex -interaction=nonstopmode main.tex
bibtex main
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex
grep '^!' main.log            # expect: nothing
grep 'undefined' main.log     # expect: nothing
```

Current baseline: **147 pages**, 0 fatals, 0 undefined refs, 41 bibitems.
After the tail is filled, page count will change — that is fine; the gates
are the fatals/undefineds.

Bib validator (after any `.bib` change):

```bash
uv run python -m patchwork.reporting.validate_refs docs/mid1/report/references/references.bib
# expect: 39 verified, 4 skipped (no identifier), 0 failed
```

Commit discipline: **one concern per commit** (each remaining file is its
own commit or a small logical group), conventional-commit titles, normal
`git push`. **Never force-push.**

## 5. Figure slots and the diagram decision

Pending slots (all halted by owner decision 2026-10-11; find them with
`grep -rn '% TODO(figure-pending)' docs/mid1/report/chapters/`):

| Slot | Location | Interim model in place |
|---|---|---|
| Use-case diagram | `chapter4_requirements.tex` (line 115) | Requirements content-model tables |
| Component diagram | `chapter5_design.tex` (line 19) | Component tables |
| ERD | `chapter5_design.tex` (line 354) | Entity-attribute tables |
| Dataflow diagram | `chapter5_design.tex` (line 486) | Stage tables |
| `appendix_diagrams.tex` body | — | Pending-slot prose (Section 2) |

When the block is re-opened: use a **real layout engine** (PlantUML /
Graphviz class; TikZ only as glue). The hand-placed-TikZ attempt was
rejected for quality.

**Marks exposure if diagrams stay empty: ~40 marks** (Form 3
Criteria 5+6 + Form 2 Criterion 5). The team must decide consciously, not
by inertia — decide before the Mid-1 deadline, not after.

## 6. Owner-blocked morning items (only the owner can do these)

- **Names + roll numbers** for the title block (`main.tex` `\studentone/
  two/three`) and all ownership slots (ch9 + `appendix_repository.tex`);
  confirm or correct the provisional slot→area allocation in
  `docs/mid1/ownership.md`.
- **Signatures:** title-page block (`01_students_submission.tex`),
  Form 13 countersign session, AI-log countersign in
  `docs/mid1/ai-usage-log.md`.
- **Committee-evaluation record dates** (Form-10 header) — exact receipt
  date, if the owner wants it more precise than the recorded 2026-10-11.
- **Castor rows in `docs/mid1/form13-disclosure.md` / `ai-usage-log.md`:**
  keep as dev-tooling disclosure or remove — owner's call. (Either way they
  never enter the report, Rule 3c.)
- **Groq key rotation** (POC-era frozen artifact).
- **403-guard row confirmation** (network-isolation guard in the eval
  harness) — owner to confirm the row stays as recorded.

## 7. Known queued items (tracked, not blocking)

- **Untracked ghost** `docs/eval/swe-bench-pro-results.md` (wrong-dash
  twin of the tracked `swebench-pro-results.md`) — delete in the
  governance pass; the report must never cite it (fix `ad7b5b5` already
  made ch8 cite the tracked path).
- **Lit-hygiene branch** `docs/lit-hygiene`: SLR twin fix (KVarN/AutoRound
  arXiv id corrections, `0bac2ba` on main) is pending merge on that branch
  — reconcile before Final-2.
- **Issue #3** body has a stale "#1 closed" line — refresh when the stack
  (#7/#8/#9) merges.
- **Phase-5 vision pass** not yet run on the current build — do a full
  per-page read-through of `main.pdf` after the tail is filled.
