# Patchwork Requirements Traceability Matrix (Final-1 Baseline)

| Field | Value |
|---|---|
| **Document ID** | PW-RTM |
| **Version** | 2.0 (Final-1 Core-Build Baseline; Mid-1 snapshot preserved in [`docs/mid1/traceability.md`](../mid1/traceability.md)) |
| **Date** | 2026-11-19 |
| **Suite Baseline** | `386 passed` (`tests/m1`: 36, `tests/m2`: 98, `tests/m3`: 71, `tests/evalcorpus`: 115, `tests/reporting`: 22, root CLI/bridge/eval/vis/demo: 44) |

Paths are relative to the repository root.

| Requirement | Implementation files | Design contract (SDS) | Verification tests & artifacts | Final-1 status |
|---|---|---|---|---|
| **FR-1.1** Source discovery & failure skips | `src/patchwork/m1_graph/ingest.py`, `builder.py` | §1–§2 Failure Containment | `tests/m1/test_graph.py` (`test_ingest_skips_inaccessible_stat_and_read_oserror`), `tests/m1/test_builder.py` | **Pass** (decode, syntax, stat/read `OSError` / symlink skips) |
| **FR-1.2--1.4** Typed CPG records, edges, C3 MRO call resolution | `src/patchwork/m1_graph/graph.py`, `builder.py`, `language.py` | §2 CPG Contract | `tests/m1/test_graph.py`, `test_builder.py`, `test_merge_collision.py`, `test_mutation_adequacy.py` | **Pass** (`_c3_mro`, `_resolve_base_class`, `_methods_of` + mutation kills) |
| **FR-1.5** JSON round-trip & deterministic hashes | `src/patchwork/m1_graph/graph.py` | §2 CPG Contract | `tests/m1/test_golden.py`, `test_graph.py`; `benchmarks/results/m1-acceptance.json` | **Pass** (deterministic `SHA-256` across repeat builds) |
| **FR-2.1** Eligible non-test candidate filtering | `src/patchwork/m2_retrieval/eval.py` | §3 Retrieval Design | `tests/m2/test_prepare_graph.py` | **Pass** (`\` and `/` normalized test exclusions) |
| **FR-2.2** Issue cleaning & weighted seed mapping | `src/patchwork/m2_retrieval/seeds.py` | §3 Retrieval Design | `tests/m2/test_seeds.py` (29 tests) | **Pass** (fenced code/URL sanitization, unmatched reporting) |
| **FR-2.3--2.4** Seeded-PPR + 4-channel RRF ($k=60$) & error contracts | `src/patchwork/m2_retrieval/rank.py` | §3 Retrieval Design | `tests/m2/test_rank.py` (17), `test_networkx_parity.py` (4), `test_eval_errors.py` (5) | **Pass** (exact NetworkX parity + precondition exceptions) |
| **FR-2.5 / NFR-5** E1 benchmark & held-out generalization | `src/patchwork/m2_retrieval/eval.py`, `metrics.py`; `src/patchwork/evalcorpus/` | §3 Retrieval Design | `tests/m2/test_e1_acceptance.py`, `tests/m2/test_metrics.py`, `tests/evalcorpus/` (115 tests); `benchmarks/results/m2-e1.json`; `docs/eval/swebench-pro-results.md` | **Pass** (E1 File@1 `0.70`, MRR `0.525`; held-out `n=79` File@10 `0.7848`) |
| **FR-3.1--3.2** Token-bounded context packing (`/tokenize` + regex) | `src/patchwork/m2_retrieval/context.py` | §3 Context Packer | `tests/m2/test_context.py` (14), `tests/test_final1_eval.py` (8) | **Pass** for budget bounds (`FR-3.2` partial `8/10` fix inclusion in E1; `12/12` ranked-file hit in `dual-tool-v2`) |
| **FR-3.3** Tree-sitter <-> LibCST F6 span compatibility | `src/patchwork/m1_graph/{graph,builder}.py`, `src/patchwork/m3_editing/transform.py` | §2 `[SDS-DECISION-F6]` | `tests/m2/test_f6_contract.py` (16), `tests/m3/test_transform.py` (18) | **Pass** (ASCII, Unicode, CRLF, BOM exact span round-trips) |
| **FR-4.1--4.3** Invisible `str_replace_editor`, 6 LibCST ops, compile gate, atomic I/O & sandbox | `src/patchwork/m3_editing/{editor,transform,compile_gate,_io}.py`, `sandbox/` | §4 M3 Design | `tests/m3/` (`test_editor`: 7, `test_compile_gate`: 17, `test_transform`: 18, `test_hardening`: 17, `test_mutation_adequacy`: 1, `test_sandbox`: 9, `test_cli_mutate`: 2 = 71 tests); `benchmarks/final1_demo.py` | **Pass** (`14/14` M3 mutation adequacy; Docker `--network none` sandbox verified) |
| **FR-5.1--5.3** Traceback parser & bounded M4 repair loop | `Graph.node_at` exists; `m4_repair/` planned FYP-2 | §1 Planned FYP-2 | Graph coordinate lookup tests only | **Planned FYP-2** (motivated by Case Study C `qutebrowser-35168ad`) |
| **FR-6.1--6.3** Matched factorial harness & rollout telemetry | `benchmarks/{bridge,eval,mswea_bridge,m3_bridge,final1_eval,final1_demo}.py` | §5 Sequential Harness | `tests/test_m3_bridge.py` (6), `tests/test_final1_eval.py` (8), `tests/test_final1_demo.py`; `benchmarks/results/final1_dual_tool_factorial.json` | **Final-1 Complete (2×2 `(R, E)`):** 48 rollouts across 12 instances (`11/12` = `0.9167` per arm, `0` editor errors). Full `N=40` `2^3` + SQLite DB scheduled FYP-2 |
| **FR-7** Unified CLI & standalone HTML visualizer | `src/patchwork/cli.py`, `visualize.py`, `visualizer_template.html` | §1 Interface | `tests/test_smoke.py` (2), `tests/test_cli_errors.py` (21), `tests/test_visualize.py` (7), `tests/m3/test_cli_mutate.py` (2) | **Pass** (exit-code `2` containment, `--help`, HTML export) |
| **FR-8 / NFR-6** Packaging, lockfile & CI compliance | `pyproject.toml`, `uv.lock`, `.github/workflows/ci.yml`, `src/patchwork/m3_editing/sandbox/Dockerfile` | §1 & `test-deployment-handover.md` | `uv lock --check`, `ruff`, `pyright`, `pyright benchmarks`, GitHub Actions CI (`test`), `tests/reporting/test_validate_refs.py` (22) | **Pass** (`386/386` tests green; clean wheel verified in Docker) |
