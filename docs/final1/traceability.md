# Requirements Traceability Matrix (PW-RTM v2.2)

- **Document ID**: `PW-RTM-FINAL1`
- **Version**: `2.2` (`30 November 2026`)
- **Automated Suite Baseline**: `505` passed (`tests/m1`: 36, `tests/m2`: 98, `tests/m3`: 94, `tests/evalcorpus`: 113, `tests/reporting`: 22, root modules: 142)

| Req ID | Module / Implementation Coordinates | Verification Suite / Evidence Artifact | Final-1 Status |
|---|---|---|---|
| **FR-1.1** | `src/patchwork/m1_graph/ingest.py`, `builder.py` | `tests/m1/` (`test_graph.py`, `test_symlink.py`): malformed syntax, bad UTF-8, `OSError`, symlink skips | Delivered & Verified |
| **FR-1.2** | `src/patchwork/m1_graph/builder.py`, `c3.py`, `graph.py` | `tests/m1/` (36 tests): C3 MRO diamond lookup, F6 byte/line spans, containment/import edges | Delivered & Verified |
| **FR-1.3** | `src/patchwork/m1_graph/builder.py`, `schema.py` | `tests/m1/`: `CallResolution` (`resolved`, `ambiguous`, `unresolved`) across Requests & Qutebrowser | Delivered & Verified |
| **FR-1.4** | `src/patchwork/m1_graph/graph.py` (`Graph.node_at`) | `tests/m1/`: enclosing symbol spatial resolution ordered by span size | Delivered & Verified |
| **FR-1.5** | `src/patchwork/m1_graph/graph.py` (`sha256`, JSON round-trip) | `tests/m1/test_golden.py`, `benchmarks/results/m1-acceptance.json` | Delivered & Verified |
| **FR-2.1–2.4** | `src/patchwork/m2_retrieval/` (`seeds.py`, `rank.py`, `prune.py`) | `tests/m2/` (98 tests): boilerplate stripping, RRF (`k=60`), PPR (`alpha=0.85`), NetworkX parity | Delivered & Verified |
| **FR-2.5 / NFR-5** | `src/patchwork/m2_retrieval/eval.py`, `metrics.py` | `tests/m2/test_e1_acceptance.py`, `benchmarks/results/m2-e1.json` (`0.70` / `0.525`), 79-inst SWE-bench Pro (`0.785` File@10) | Delivered & Verified |
| **FR-3.1–3.3** | `src/patchwork/m2_retrieval/context.py`, `benchmarks/eval/vllm.py` | `tests/m2/`, `tests/test_rebench_eval.py`: strict `/tokenize` budget clamping, BOM/CRLF/Unicode spans | Delivered & Verified |
| **FR-4.1–4.3** | `src/patchwork/m3_editing/{editor,visible}.py`, `src/patchwork/sandbox/`, `benchmarks/mswea_bridge.py` | `tests/m3/` (`94` tests incl. `test_visible.py`), `tests/test_m3_bridge.py` (`10` tests): CodeStruct Alg 1+2, visible `read_unit`/`edit_unit`, compile/scope gates, 14/14 mutants, Docker sandbox | Delivered & Verified |
| **FR-5.1–5.3** | `Graph.node_at` live; `m4_repair/` planned | Design contract specified in `sds.md`; traceback parser & `<=3` retries scheduled FYP-2 (Mid-2) | Hook Live / M4 Scheduled |
| **FR-6.1–6.3** | `benchmarks/final1_eval.py`, `benchmarks/eval/` (`runner.py`, `rebench.py`, `stats.py`), `benchmarks/final1_demo.py` | `tests/evalcorpus/` (113), `tests/test_rebench_eval.py` (66), `tests/test_eval_stats.py` (25), `final1_dual_tool_factorial.json` (`48` rollouts), `final1_rebench_6arm_3seed_comparison.json` (`180` rollouts) | Baseline Complete; $N=40$ $2^3$ FYP-2 |
| **FR-7 / FR-8** | `src/patchwork/cli.py`, `src/patchwork/visualize.py`, `pyproject.toml`, `uv.lock` | `tests/reporting/` (22), `tests/test_cli_errors.py` (21), `tests/test_visualize.py` (7), `tests/test_final1_demo.py` (2), `tests/test_smoke.py` (2) | Delivered & Verified |
| **NFR-1–6** | Cross-cutting runtime & container harness | `m1-acceptance.json` (`0.081s`/`0.907s`), `--network none` sandbox, Ruff + Pyright `0` diagnostics | Verified |
