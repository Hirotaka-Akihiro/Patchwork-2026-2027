# Patchwork — Requirements Traceability Matrix

| | |
|---|---|
| **Version** | 0.2 |
| **Date** | 2026-10-11 |
| **Authors** | FYP group (23i-2523, 23i-2538, 23i-2536) |
| **Status** | DRAFT-for-Mid-1 |

> Matrix: FR/NFR → design element (module/file) → tests → **acceptance evidence**
> → status. Requirements text lives in `docs/mid1/srs.md` (v0.1, 2026-09-26, FR-1..8 /
> NFR-1..6); the design column is sourced from `docs/mid1/sds.md`.
>
> The **acceptance evidence** column records the *verifiable* proof for each
> requirement — a concrete test id (`file::test_name`) and/or a committed artifact
> path — verified against the working tree at writing time. `Test(s)`/`Test /
> evidence` describe what a suite covers in prose; **acceptance evidence** is the
> concrete, checkable pointer. M1/M2 rows are closed from the implemented,
> tagged code; M3–M5 rows are pending until their phases open (roadmap issue #3).
> Anchors point only at `src/`, `tests/`, `benchmarks/`, `docs/` — the quarantined
> tree is not referenced.

## Functional requirements

| Req | Design element (module / file) | Test(s) | Acceptance evidence | Status |
|---|---|---|---|---|
| **FR-1** M1 graph build | `src/patchwork/m1_graph/language.py` (grammar registry); `src/patchwork/m1_graph/ingest.py` (tree walk, encoding-tolerant read); `src/patchwork/m1_graph/builder.py` (CST→graph, scope-aware call resolution); `src/patchwork/m1_graph/graph.py` (typed model, stable `path#symbol` IDs, spans, deterministic sha256) | `tests/m1/test_graph.py` (node-ID uniqueness, deterministic serialization, span-containment lookup, calls-edge resolution invariants, language registry, bad-encoding tolerance); `tests/m1/test_builder.py` (nested/intra-class/aliased/relative import resolution, ambiguity with candidates, stdlib-unresolved, every-calls-edge-has-status, two-builds-same-hash); `tests/m1/test_golden.py` (corpus-a ≥1200 nodes / ≥3500 edges, every calls edge has status, two builds same hash) | `tests/m1/test_golden.py::test_corpus_a_golden_counts` (≥1200 nodes / ≥3500 edges); `::test_corpus_a_every_calls_edge_has_status`; `::test_corpus_a_two_builds_same_hash`; `tests/m1/test_graph.py::test_serialization_deterministic`; `tests/m1/test_builder.py::test_two_builds_same_hash`; committed artifact `benchmarks/results/m1-acceptance.json` (corpus-a 1282 nodes / 3900 edges, exit 0; corpus-b 9658 / 41720) | **Complete** — tag `m1-complete` (2026-09-26); `tests/m1/` 28 tests green; corpus-a 1282 nodes / 3900 edges, corpus-b 9658 nodes / 41720 edges (`benchmarks/results/m1-acceptance.json`) |
| **FR-2** M2 4-channel RRF retrieval | `m2_retrieval/seeds.py` (field-weighted TF-IDF / BM25F), `rank.py` (4-channel RRF with k=60 + in-repo PPR), `eval.py`/`metrics.py` (E1 harness + bootstrap CIs) | `tests/m2/test_rank.py` (seed mass vs plain PageRank, RRF/damping constants = spec, end-to-end map→rank, determinism); `tests/m2/test_seeds.py` (field weighting, explicit-mention boost, unresolved-term reporting); `tests/m2/test_networkx_parity.py` (dev-only PPR parity check); `tests/m2/test_e1_acceptance.py`; 10 upstream-verified E1 issues | `tests/m2/test_rank.py::test_rrf_k_constant_is_spec_value` (+ `::test_seed_mass_dominates_plain_pagerank`); `tests/m2/test_seeds.py::test_unresolved_token_reported`; `tests/m2/test_e1_acceptance.py::test_e1_quality_gates`; frozen constants in `docs/eval/preregistration-swebench-pro.md` (BM25F weights 3.0/2.0/1.0/1.0, title ×1.5, RRF k=60, PPR damping 0.85) — match `src/patchwork/m2_retrieval/{seeds,rank}.py`; held-out generalization (RQ-G1) `docs/eval/swebench-pro-results.md` (79 qutebrowser instances; H1 file@10, H2 func-MRR both MET vs analytical baseline) + `docs/eval/swebench-pro-labels.jsonl` (79 labels) | **Complete** — scale-free RRF implemented and verified on E1; pre-registered frozen M2 ranker generalizes to the 79-instance SWE-bench Pro held-out corpus (no below-baseline metric) |
| **FR-3** M2 context assembly | `src/patchwork/m2_retrieval/` (top ~15 nodes → ≤3.5K-token context; F6 span-translation contract to LibCST) | `tests/m2/test_f6_contract.py` (7 tests: zero coordinate drift, byte-segment equivalence, decorated/multiline/nested spans, docstring capture); `tests/m2/test_context.py` (token budget, truncation, node cap); `tests/m2/test_e1_acceptance.py` (E1 quality gates: file@1 ≥ 0.67, func-MRR ≥ 0.50, bootstrap CIs) | `tests/m2/test_f6_contract.py::test_zero_coordinate_drift_across_all_definitions`; `tests/m2/test_context.py::test_context_assembly_within_token_budget`; budget constants 3500 tokens / 15 nodes in `src/patchwork/m2_retrieval/context.py`; E1 gates in `tests/m2/test_e1_acceptance.py::test_e1_quality_gates` + `benchmarks/results/m2-e1.json` (file@1 0.70, func-MRR 0.532) | **Complete** — F6 contract verified (tree-sitter ↔ LibCST zero drift); E1 gates pass (file@1 0.70, func-MRR 0.532) |
| **FR-4** M3 edit + compile gate | `src/patchwork/m3_editing/` (not yet created; LibCST node-level edits + mandatory compile gate) | TODO — mutation suite: 100% malformed edits rejected pre-write, valid edit applied | Pending — M3 (no `src/patchwork/m3_editing/` yet; compile-gate mutation suite not created) | **TODO** (M3 phase; Docker integration tests by Mid-2 per deck commitment) |
| **FR-5** M4 bounded repair | `src/patchwork/m4_repair/` (not yet created; traceback→node mapping via `Graph.node_at`, ≤3 repair loops, telemetry to results DB) | TODO — frame-mapping test (innermost span first) + loop-bound + telemetry-row tests | Pending — M4 (no `src/patchwork/m4_repair/`; no traceback→node mapping, ≤3-loop bound, or telemetry). The committed SWE-bench Pro run (`docs/eval/swebench-pro-results.md`) is an **M2 retrieval** generalization (file@k / func-MRR), not M4 repair — it does **not** evidence this row | **TODO** (M4 phase) |
| **FR-6** M5 factorial harness | `src/patchwork/m5_harness/` (not yet created; 2³ toggles, Docker isolation, SQLite results DB, GLMM/ANOVA pre-registration) | TODO — 8-arm pilot run; one results-DB row per rollout with config flags, resolved(1/0), patch-validity, tool-turns, tokens | Pending — M5 (the 8-arm × N=40 factorial / 320 rollouts with GLMM/ANOVA pre-registration has **not run**; no `src/patchwork/m5_harness/`). The committed SWE-bench Pro pre-registration + 79-instance held-out M2 run (`docs/eval/swebench-pro-results.md`) is a **single-configuration** generalization measurement, **not** the factorial ablation | **TODO** (M5 phase; N finalized after FYP-1 timing pilot) |
| **FR-7** CLI | `src/patchwork/cli.py` (`m1 build`, `m2 rank`, `m2 eval`, `--help`, `--version`) | `tests/test_smoke.py` (version + help); `tests/test_cli_errors.py` (5 tests: invalid input → exit 2, printed error, no traceback) | `tests/test_cli_errors.py::test_m1_build_not_a_directory_returns_2` (+ `::test_m2_rank_missing_graph_raises_systemexit_2`, `::test_m2_eval_missing_graph_raises_systemexit_2`); `tests/test_smoke.py::test_cli_help` | **Complete** for M1/M2 |
| **FR-8** Packaging | `pyproject.toml` (package `patchwork` 0.1.0, MIT, console script, tree-sitter deps); `.github/workflows/ci.yml` | `tests/test_smoke.py::test_version`; CI on every push | `pyproject.toml` (`[project]` name/version 0.1.0, MIT, `[project.scripts]` console entry, `tree-sitter`/`tree-sitter-python` pins); `.github/workflows/ci.yml` (ruff check, ruff format --check, pyright, pytest on push+PR); `tests/test_smoke.py::test_version` | **Complete** for current scope |

## Non-functional requirements

| Req | Design element (module / file) | Test / evidence | Acceptance evidence | Status |
|---|---|---|---|---|
| **NFR-1** Performance (build <1 s/corpus) | `src/patchwork/m1_graph/builder.py` (timings in `BuildReport.timings`); `src/patchwork/cli.py` (wall-time printout) | Measured 2026-09-26: corpus-a 0.081 s, corpus-b 0.907 s | `benchmarks/results/m1-acceptance.json` — `build_wall_s` 0.081 (corpus-a) / 0.907 (corpus-b), both <1 s | **Met** (both corpora <1 s) |
| **NFR-2** Capacity (corpus-b 9658 nodes) | `src/patchwork/m1_graph/graph.py` (deterministic serialization of full graph) | `tests/m1/test_golden.py` (corpus-a golden); corpus-b acceptance run: 9658 nodes / 41720 edges / 419 files, 0 skipped | `tests/m1/test_graph.py::test_serialization_deterministic` (full-graph canonical serialization); `benchmarks/results/m1-acceptance.json` — corpus-b 9658 nodes / 41720 edges / 419 files / 0 skipped | **Met** |
| **NFR-3** Reliability (zero crashes, all skips reported) | `src/patchwork/m1_graph/ingest.py` (undecodable → `SkippedFile`, never raises); `src/patchwork/m1_graph/builder.py` (syntax-error → `files_skipped`, never raises) | `tests/m1/test_graph.py::test_ingest_tolerates_bad_encoding`; `tests/m1/test_builder.py::test_syntax_error_file_skipped`; both acceptance runs: 0 skipped, exit 0 | `tests/m1/test_graph.py::test_ingest_tolerates_bad_encoding`; `tests/m1/test_builder.py::test_syntax_error_file_skipped`; `benchmarks/results/m1-acceptance.json` (both corpora `files_skipped = []`, exit 0) | **Met** (documented edge case for Mid-1) |
| **NFR-4** Security (no secrets committed, offline default) | `.gitignore` (`.env`, `scratch/`, `.scratch/`); offline-first design (nothing in `src/patchwork/` reads the environment; LLM-live modes optional with cached/heuristic fallback) | Manual audit: no `.env` in git tree; `uv run pytest` runs fully offline (no network in CI) | `.gitignore` (`.env` ignored); SDS §8.1 grep-verification — **zero** `os.environ` / `getenv` / dotenv reads in `src/patchwork/` (verified, exit 0 = no match); offline fallback note in `docs/mid1/form13-disclosure.md` (LLM-live optional, cached/heuristic modes keep the system offline) | **Met** (re-verified at each milestone) |
| **NFR-5** Precision (E1 evaluation with bootstrap CIs) | `src/patchwork/m2_retrieval/` | `benchmarks/results/m2-e1.json`: 10 issues, scale-free RRF (k=60) + BM25F field-length normalization, file@1 0.70, func-MRR 0.532; both acceptance gates pass (`tests/m2/test_e1_acceptance.py`) | `tests/m2/test_e1_acceptance.py::test_e1_quality_gates`; `benchmarks/results/m2-e1.json` (gates `file_at_1 ≥ 0.667` and `func_mrr ≥ 0.5` both `true`; bootstrap n=1000); 95% bootstrap CIs also reported at scale in `docs/eval/swebench-pro-results.md` | **Met** (gates file@1 ≥ 0.67 and func-MRR ≥ 0.50 pass; bootstrap CIs n=1000) |
| **NFR-6** Maintainability (ruff + pyright clean, CI green, disclosure current) | `pyproject.toml` (ruff config); `.github/workflows/ci.yml`; `docs/mid1/form13-disclosure.md` + `docs/mid1/ai-usage-log.md` (updated in same commit as the work) | CI green on every push; Form 13 v0.2.0 filed 2026-09-26 | `.github/workflows/ci.yml` (ruff check, ruff format --check, pyright, pytest on push+PR); `pyproject.toml` `[tool.ruff]` / `[tool.pyright]`; `docs/mid1/form13-disclosure.md`; `docs/mid1/ai-usage-log.md` (all git-tracked) | **Met** (maintained as-we-work) |

## Coverage notes

- Every FR has ≥1 uniquely testable acceptance criterion (SRS §3) and ≥1
  mapped test or measurement; M1/M2 rows are closed, M3–M5 rows open. The
  acceptance-evidence column is filled only with anchors verified to exist in
  the working tree at writing time (test ids resolved by name; artifact paths
  confirmed by `git ls-files` / `ls`).
- M1/M2 metrics are framed as **M5 intermediate diagnostics** (SLR §6:
  isolated evaluation cannot detect interactions) — never standalone claims.
- Corpus-a contamination threat (requests 2.34.2) is declared in
  `benchmarks/README.md` and carried into the M5 pre-registration.
- **M2 generalization vs M5 factorial — distinct evidence.** The committed
  SWE-bench Pro work on this branch is (a) the pre-registered **M2 held-out
  generalization** run (79 qutebrowser instances, single frozen ranker, R1b/R2:
  `docs/eval/swebench-pro-results.md`, `swebench-pro-labels.jsonl`,
  `preregistration-swebench-pro.md`) and (b) its pre-registration. This is M2
  evidence (FR-2 / NFR-5). The **M5** requirement (FR-6) is the 2³ × N=40
  factorial ablation with GLMM/ANOVA — which has **not run** and is pending.
  Likewise the held-out run contains no LLM/repair/repair-loop code, so it does
  not evidence **FR-5** (M4 repair). FR-5 and FR-6 acceptance cells therefore
  state their true pending status rather than borrowing the M2 run as a proxy.
