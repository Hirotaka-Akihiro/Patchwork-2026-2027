# Patchwork — Requirements Traceability Matrix

| | |
|---|---|
| **Version** | 0.1 |
| **Date** | 2026-09-26 |
| **Authors** | FYP group (23i-2523, 23i-2538, 23i-2536) |
| **Status** | DRAFT-for-Mid-1 |

> Matrix: FR/NFR → design element (module/file) → test → status.
> Requirements text lives in `docs/mid1/srs.md` (v0.1, same date). M1 rows are
> filled from the implemented, tagged code (`m1-complete`, 2026-09-26);
> M3–M5 rows are TODO until their phases open (roadmap issue #3).

## Verified Evidence Scope (2026-10-13)

This section supersedes the old completion labels below; those rows retain
their historical source values, not current acceptance certification. Main
at 879d017 retains the eff509d implementation. The Mid-1 report explicitly
uses the separate cd3ca9c technical branch. Neither code nor results from that
branch have been merged into main. Live GitHub issues remain the task-state
authority; this table records verification evidence only.

| Requirement | Verified acceptance evidence |
|---|---|
| FR-1 | Graph construction implemented in both revisions; Requests 1,406 nodes/3,921 edges on main versus 1,273/3,921 at cd3ca9c. Repeated hashes match within each revision, not across revisions. Main SRS floor 787/864; report-baseline floor 1,200/3,500. |
| FR-2 / NFR-5 | E1 file@1 0.70 in both; MRR 0.531667 on main versus 0.525 at cd3ca9c. Both pass canonical evaluator thresholds 2/3 and 0.50. The acceptance test uses rounded 0.67. |
| FR-3 | Partial in both: explicit fix-node inclusion 8/10, with misses 3659/6586. Main's truncation may exceed the estimator budget; cd3ca9c clamps the rendered estimate. Actual tokenizer and broad Unicode parity unverified. |
| FR-4 / FR-5 / FR-6 | Editing, repair and factorial harness planned; graph lookup and held-out localization do not implement these modules. |
| FR-7 | Commands implemented; malformed-input error normalization partial. Root help/version checks do not certify every failure path. |
| FR-8 | Package manifest, console entry point and CI workflow implemented. Editable installs verified; clean-wheel installation and live CI status unverified. |
| NFR-1 | Mixed baseline timings: 0.168649, 1.550548 and verification rerun 0.520826 s. The <1 s threshold is not met in every observed run; historical timing alone does not establish current compliance. |
| NFR-2 | Historical qutebrowser scale 9,658 nodes/41,720 edges; current Requests repeatability verified. No fresh large-corpus capacity rerun claimed. |
| NFR-3 | Specified encoding/syntax skip-and-report cases pass. Universal zero-crash behavior is unestablished. |
| NFR-4 | Offline graph/ranking behavior supported. No repository-wide secret-audit certification. |
| NFR-6 | Local gates pass at cd3ca9c: 249 tests, Ruff lint/format clean, Pyright 0 errors/0 warnings. Main has 72 passing tests. Live CI success unverified. Institutional signatures are a separate pending submission requirement. |

Evidence: `report/evidence/accuracy-audit.json`, revision-specific validation
JSONs, and the report's requirements/test/repository appendices. The stored
79-instance held-out study is descriptive localization evidence, not a repair
result or an accept/reject gate. Its preserved copy is under
`report/evidence/source-records/`; its original path exists only on cd3ca9c.

## Functional requirements

| Req | Design element (module / file) | Test(s) | Status |
|---|---|---|---|
| **FR-1** M1 graph build | `src/patchwork/m1_graph/language.py` (grammar registry); `src/patchwork/m1_graph/ingest.py` (tree walk, encoding-tolerant read); `src/patchwork/m1_graph/builder.py` (CST→graph, scope-aware call resolution); `src/patchwork/m1_graph/graph.py` (typed model, stable `path#symbol` IDs, spans, deterministic sha256) | `tests/m1/test_graph.py` (node-ID uniqueness, deterministic serialization, span-containment lookup, calls-edge resolution invariants, language registry, bad-encoding tolerance); `tests/m1/test_builder.py` (nested/intra-class/aliased/relative import resolution, ambiguity with candidates, stdlib-unresolved, every-calls-edge-has-status, two-builds-same-hash); `tests/m1/test_golden.py` (corpus-a ≥787 nodes / ≥864 edges, every calls edge has status, two builds same hash) | **Complete** — tag `m1-complete` (2026-09-26); 21 tests green; corpus-a 1282 nodes / 3900 edges, corpus-b 9658 nodes / 41720 edges (`scratch/m1_acceptance.json`) |
| **FR-2** M2 4-channel RRF retrieval | `m2_retrieval/seeds.py` (field-weighted TF-IDF), `rank.py` (4-channel RRF with k=60 + in-repo PPR), `eval.py`/`metrics.py` (E1 harness + bootstrap CIs) | `tests/m2/` unit tests, `test_networkx_parity.py` (dev-only PPR parity check), `test_e1_acceptance.py`; 10 upstream-verified issues | **Complete** — scale-free RRF architecture implemented and verified |
| **FR-3** M2 context assembly | `src/patchwork/m2_retrieval/` (top ~15 nodes → ≤3.5K-token context; F6 span-translation contract to LibCST) | `tests/m2/test_f6_contract.py` (7 tests: zero coordinate drift, byte-segment equivalence, decorated/multiline/nested spans, docstring capture); `tests/m2/test_e1_acceptance.py` (E1 quality gates: file@1 ≥ 0.67, func-MRR ≥ 0.50, bootstrap CIs) | **Complete** — F6 contract verified (tree-sitter ↔ LibCST zero drift); E1 gates pass (file@1 0.70, func-MRR 0.532) |
| **FR-4** M3 edit + compile gate | `src/patchwork/m3_editing/` (not yet created; LibCST node-level edits + mandatory compile gate) | TODO — mutation suite: 100% malformed edits rejected pre-write, valid edit applied | **TODO** (M3 phase; Docker integration tests by Mid-2 per deck commitment) |
| **FR-5** M4 bounded repair | `src/patchwork/m4_repair/` (not yet created; traceback→node mapping via `Graph.node_at`, ≤3 repair loops, telemetry to results DB) | TODO — frame-mapping test (innermost span first) + loop-bound + telemetry-row tests | **TODO** (M4 phase) |
| **FR-6** M5 factorial harness | `src/patchwork/m5_harness/` (not yet created; 2³ toggles, Docker isolation, SQLite results DB, GLMM/ANOVA pre-registration) | TODO — 8-arm pilot run; one results-DB row per rollout with config flags, resolved(1/0), patch-validity, tool-turns, tokens | **TODO** (M5 phase; N finalized after FYP-1 timing pilot) |
| **FR-7** CLI | `src/patchwork/cli.py` (`m1 build`, `m2 rank`, `m2 eval`, `--help`, `--version`) | `tests/test_smoke.py`; reproduced M1 build and M2 E1 evaluation | **Complete** for M1/M2 |
| **FR-8** Packaging | `pyproject.toml` (package `patchwork` 0.1.0, MIT, console script, tree-sitter deps); `.github/workflows/ci.yml` | `tests/test_smoke.py::test_version`; CI on every push | **Complete** for current scope |

## Non-functional requirements

| Req | Design element (module / file) | Test / evidence | Status |
|---|---|---|---|
| **NFR-1** Performance (build <1 s/corpus) | `src/patchwork/m1_graph/builder.py` (timings in `BuildReport.timings`); `src/patchwork/cli.py` (wall-time printout) | Measured 2026-09-26: corpus-a 0.081 s, corpus-b 0.907 s (`scratch/m1_acceptance.json`) | **Met** (both corpora <1 s) |
| **NFR-2** Capacity (corpus-b 9658 nodes) | `src/patchwork/m1_graph/graph.py` (deterministic serialization of full graph) | `tests/m1/test_golden.py` (corpus-a golden); corpus-b acceptance run: 9658 nodes / 41720 edges / 419 files, 0 skipped (`scratch/m1_acceptance.json`) | **Met** |
| **NFR-3** Reliability (zero crashes, all skips reported) | `src/patchwork/m1_graph/ingest.py` (undecodable → `SkippedFile`, never raises); `src/patchwork/m1_graph/builder.py` (syntax-error → `files_skipped`, never raises) | `tests/m1/test_graph.py::test_ingest_tolerates_bad_encoding`; `tests/m1/test_builder.py::test_syntax_error_file_skipped`; both acceptance runs: 0 skipped, exit 0 | **Met** (documented edge case for Mid-1) |
| **NFR-4** Security (no secrets committed, offline default) | `.gitignore` (`.env`, `scratch/`, `.scratch/`); `.env.example` (template only; real `.env` gitignored); offline-first design (Form 13 fallback note) | Manual audit: no `.env` in git tree; `uv run pytest` runs fully offline (no network in CI) | **Met** (re-verified at each milestone) |
| **NFR-5** Precision (E1 evaluation with bootstrap CIs) | `src/patchwork/m2_retrieval/` | `benchmarks/results/m2-e1.json`: 10 issues, scale-free RRF (k=60) + BM25F field-length normalization, file@1 0.70, func-MRR 0.532; both acceptance gates pass (`tests/m2/test_e1_acceptance.py`) | **Met** (gates file@1 ≥ 0.67 and func-MRR ≥ 0.50 pass; bootstrap CIs n=1000) |
| **NFR-6** Maintainability (ruff + pyright clean, CI green, disclosure current) | `pyproject.toml` (ruff config); `.github/workflows/ci.yml`; `docs/mid1/form13-disclosure.md` + `docs/mid1/ai-usage-log.md` (updated in same commit as the work) | CI green on every push; Form 13 v0.2.0 filed 2026-09-26 | **Met** (maintained as-we-work) |

## Coverage notes

- Every FR has ≥1 uniquely testable acceptance criterion (SRS §3) and ≥1
  mapped test or measurement; M1 rows are closed, M2–M5 rows open.
- M1/M2 metrics are framed as **M5 intermediate diagnostics** (SLR §6:
  isolated evaluation cannot detect interactions) — never standalone claims.
- Corpus-a contamination threat (requests 2.34.2) is declared in
  `benchmarks/README.md` and carried into the M5 pre-registration.
