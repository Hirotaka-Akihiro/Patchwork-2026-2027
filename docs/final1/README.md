# Final-1 Submission Set (FYP-1 Exit Gate — Core Build Accepted)

Versioned Final-1 submission set per *FAST FYP Handbook 2026* (Table 1a Row 5, Form 4, Form 5, Forms 10–13, and Table C.5.1 Exit Gate 3; 50 marks = 50% of FYP-1).
Historical Week-8 Mid-1 baseline deliverables remain preserved unchanged under [`docs/mid1/`](../mid1/README.md) (`C.5.1`: *version documents rather than overwrite them*).

## Document Index

| Artifact | Purpose | Handbook Mapping |
|---|---|---|
| [`srs.md`](srs.md) | Software Requirements Specification (v2.0, measured FR/NFR status) | Table 1a, Form 5 Item 2 |
| [`sds.md`](sds.md) | Software Design Specification (v2.0, M1–M3 architecture, ADRs, dual-tool bridge) | Table 1a, Form 5 Item 3 |
| [`traceability.md`](traceability.md) | Requirement -> Design -> Code -> Test traceability (`386` tests + factorial baseline) | Table C.5.1, Form 5 Item 2 |
| [`test-deployment-handover.md`](test-deployment-handover.md) | Clean-machine deployment, rollback triggers, defect severity definitions, release & handover criteria | Table C.5.1 Gate 3, Form 4 Item 7, Form 5 Item 4 |
| [`form12-change-log.md`](form12-change-log.md) | Controlled design evolution log (`Mid-1 -> Final-1` rationale & evidence) | Form 12, C.5.3, Form 4 Item 6 |
| [`panel-actions.md`](panel-actions.md) | Form 10 Panel Action Register carried through Final-1 | Form 10, Form 4 Item 2 |
| [`ownership.md`](ownership.md) | Module -> requirement -> member ownership & `C.14.1` defense checklist | Form 11, Form 4 Item 9, Stage 2 |
| [`dependency-register.md`](dependency-register.md) | Exact `uv.lock` dependencies, licenses, and GPL corpus boundary | NFR-6, C.14 |
| [`form13-disclosure.md`](form13-disclosure.md) | External Tool / API / GenAI Disclosure Sheet (v2.0.0) | Form 13, Form 4 Item 8, Form 5 Item 7 |
| [`ai-usage-log.md`](ai-usage-log.md) | Running AI-assisted engineering & verification log | C.8.4, Form 5 Item 7 |
| [`case-study.md`](case-study.md) | Detailed SWE-bench Pro V2 trace & failure analysis (`openlibrary-111347e`, `qutebrowser-6b320dc`, `qutebrowser-35168ad`) | Form 4 Items 4–5, Form 5 Items 5–6 |
| [`report/`](report/README.md) | FYP-1 Final Report v2.0 (`main.tex` + compiled PDF) | Table 1a, Form 5 |
| [`demo/`](demo/demo_walkthrough.json) | Reproducible offline live-demo output & interactive Requests graph visualizer (`benchmarks/final1_demo.py`) | Form 4 Items 3–5, Stage 2 |

> **Master Roadmap & Issues**: Live task tracking stays on GitHub Issue [#3](https://github.com/Hirotaka-Akihiro/Patchwork-2026-2027/issues/3).

## Reproducing Final-1 Verification & Live Demo (Off-Machine Quickstart)

```bash
uv sync --frozen --all-extras
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pyright benchmarks
uv run pytest -q
uv run python benchmarks/final1_demo.py --out docs/final1/demo/demo_walkthrough.json
```

**Administrative signoff status**: Technical documentation, code, tests, demo artifacts, and empirical results are verified at `main` (`feat/final1-docs-and-demo` target). Physical signatures on `form13-disclosure.md` / `ai-usage-log.md` and supervisor Week-8 Form 10 notes remain human-completed at evaluation time.
