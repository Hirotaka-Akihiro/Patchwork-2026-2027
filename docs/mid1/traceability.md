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
> M2–M5 rows are TODO until their phases open (roadmap issue #3).

## Functional requirements

| Req | Design element (module / file) | Test(s) | Status |
|---|---|---|---|
| **FR-1** M1 graph build | `src/patchwork/m1_graph/language.py` (grammar registry); `src/patchwork/m1_graph/ingest.py` (tree walk, encoding-tolerant read); `src/patchwork/m1_graph/builder.py` (CST→graph, scope-aware call resolution); `src/patchwork/m1_graph/graph.py` (typed model, stable `path#symbol` IDs, spans, deterministic sha256) | `tests/m1/test_graph.py` (node-ID uniqueness, deterministic serialization, span-containment lookup, calls-edge resolution invariants, language registry, bad-encoding tolerance); `tests/m1/test_builder.py` (nested/intra-class/aliased/relative import resolution, ambiguity with candidates, stdlib-unresolved, every-calls-edge-has-status, two-builds-same-hash); `tests/m1/test_golden.py` (corpus-a ≥787 nodes / ≥864 edges, every calls edge has status, two builds same hash) | **Complete** — tag `m1-complete` (2026-09-26); 21 tests green; corpus-a 1282 nodes / 3900 edges, corpus-b 9658 nodes / 41720 edges (`scratch/m1_acceptance.json`) |
| **FR-2** M2 PPR rank | `src/patchwork/m2_retrieval/` (scaffold only; PPR + seed mapping lands here per issue #2) | TODO — parity test vs POC measured ranks 1/8/4 on the 3 reference psf/requests issues (`defense/poc/patchwork-poc/results.json`) | **TODO** (M2 phase, issue #2) |
| **FR-3** M2 context assembly | `src/patchwork/m2_retrieval/` (top ~15 nodes → ≤3.5K-token context; F6 span-translation contract to LibCST) | TODO — token-budget test + span↔LibCST contract test | **TODO** (M2 phase, issue #2) |
| **FR-4** M3 edit + compile gate | `src/patchwork/m3_editing/` (not yet created; LibCST node-level edits + mandatory compile gate; POC evidence frozen at `defense/poc/patchwork-poc/compile_gate.py`) | TODO — mutation suite: 100% malformed edits rejected pre-write, valid edit applied (POC baseline: 10/10 rejected, original accepted) | **TODO** (M3 phase; Docker integration tests by Mid-2 per deck commitment) |
| **FR-5** M4 bounded repair | `src/patchwork/m4_repair/` (not yet created; traceback→node mapping via `Graph.node_at`, ≤3 repair loops, telemetry to results DB) | TODO — frame-mapping test (innermost span first) + loop-bound + telemetry-row tests | **TODO** (M4 phase) |
| **FR-6** M5 factorial harness | `src/patchwork/m5_harness/` (not yet created; 2³ toggles, Docker isolation, SQLite results DB, GLMM/ANOVA pre-registration) | TODO — 8-arm pilot run; one results-DB row per rollout with config flags, resolved(1/0), patch-validity, tool-turns, tokens | **TODO** (M5 phase; N finalized after FYP-1 timing pilot) |
| **FR-7** CLI | `src/patchwork/cli.py` (`m1 build --out/--report`, `m2 rank`/`m2 search` stubs, `--help`, `--version`) | `tests/test_smoke.py::test_cli_help` (subprocess `--help` exit 0); manual: `uv run patchwork m1 build benchmarks/corpora/requests --out graph.json --report report.json` (acceptance run, `scratch/m1_acceptance.json`) | **Complete** for `m1 build` (tag `m1-complete`); `m2` subcommands are explicit "not implemented" stubs until M2 lands |
| **FR-8** Packaging | `pyproject.toml` (package `patchwork` 0.1.0, MIT, console script `patchwork = patchwork.cli:app`, deps tree-sitter / tree-sitter-python / networkx); `.github/workflows/ci.yml` (uv sync → ruff → pytest, offline) | `tests/test_smoke.py::test_version`; GitHub Actions CI on every push | **Complete** for current scope (CI green); MCP server + installable distribution at Final-2 |

## Non-functional requirements

| Req | Design element (module / file) | Test / evidence | Status |
|---|---|---|---|
| **NFR-1** Performance (build <1 s/corpus) | `src/patchwork/m1_graph/builder.py` (timings in `BuildReport.timings`); `src/patchwork/cli.py` (wall-time printout) | Measured 2026-09-26: corpus-a 0.081 s, corpus-b 0.907 s (`scratch/m1_acceptance.json`) | **Met** (both corpora <1 s) |
| **NFR-2** Capacity (corpus-b 9658 nodes) | `src/patchwork/m1_graph/graph.py` (deterministic serialization of full graph) | `tests/m1/test_golden.py` (corpus-a golden); corpus-b acceptance run: 9658 nodes / 41720 edges / 419 files, 0 skipped (`scratch/m1_acceptance.json`) | **Met** |
| **NFR-3** Reliability (zero crashes, all skips reported) | `src/patchwork/m1_graph/ingest.py` (undecodable → `SkippedFile`, never raises); `src/patchwork/m1_graph/builder.py` (syntax-error → `files_skipped`, never raises) | `tests/m1/test_graph.py::test_ingest_tolerates_bad_encoding`; `tests/m1/test_builder.py::test_syntax_error_file_skipped`; both acceptance runs: 0 skipped, exit 0 | **Met** (documented edge case for Mid-1) |
| **NFR-4** Security (no secrets committed, offline default) | `.gitignore` (`.env`, `scratch/`, `.scratch/`); `defense/poc/patchwork-poc/.env.example` (template only; real `.env` gitignored); offline-first design (Form 13 fallback note) | Manual audit: no `.env` in git tree; `uv run pytest` runs fully offline (no network in CI) | **Met** (re-verified at each milestone) |
| **NFR-5** Precision (M2 ≥ POC ranks 1/8/4) | `src/patchwork/m2_retrieval/` (scaffold) | TODO — parity test on the 3 reference issues; MRR + top-k with bootstrap CIs on both corpora | **TODO** (M2 phase) |
| **NFR-6** Maintainability (ruff + pyright clean, CI green, disclosure current) | `pyproject.toml` (ruff config); `.github/workflows/ci.yml`; `docs/mid1/form13-disclosure.md` + `docs/mid1/ai-usage-log.md` (updated in same commit as the work) | CI green on every push; Form 13 v0.2.0 filed 2026-09-26 | **Met** (maintained as-we-work) |

## Coverage notes

- Every FR has ≥1 uniquely testable acceptance criterion (SRS §3) and ≥1
  mapped test or measurement; M1 rows are closed, M2–M5 rows open.
- M1/M2 metrics are framed as **M5 intermediate diagnostics** (SLR §6:
  isolated evaluation cannot detect interactions) — never standalone claims.
- Corpus-a contamination threat (requests 2.34.2) is declared in
  `benchmarks/README.md` and carried into the M5 pre-registration.
