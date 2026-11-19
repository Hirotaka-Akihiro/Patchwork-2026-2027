# Patchwork Requirements Traceability

Revised 21 October 2026. Requirements: `srs.md`; design: `sds.md`.
Paths are relative to the repository root unless noted.

| Requirements | Implementation | Verification | Status |
|---|---|---|---|
| FR-1.1 | src/patchwork/m1_graph/ingest.py, builder.py | tests/m1/test_graph.py, test_builder.py | Decoding/syntax skip fixtures pass |
| FR-1.2--1.4 | src/patchwork/m1_graph/graph.py, builder.py | tests/m1/test_graph.py, test_builder.py, test_merge_collision.py | Tested graph/extraction/resolution contracts pass; Unicode remains unverified |
| FR-1.5 | src/patchwork/m1_graph/graph.py | tests/m1/test_golden.py, test_graph.py; docs/mid1/report/evidence/validation-teacher-review.json | JSON/hash checks pass |
| FR-2.1 | src/patchwork/m2_retrieval/eval.py | tests/m2/test_prepare_graph.py | Candidate exclusions pass |
| FR-2.2 | src/patchwork/m2_retrieval/seeds.py | tests/m2/test_seeds.py | Matching/unresolved terms pass |
| FR-2.3--2.4 | src/patchwork/m2_retrieval/rank.py | tests/m2/test_rank.py, test_networkx_parity.py | Rank/error contracts pass |
| FR-2.5 / NFR-5 | src/patchwork/m2_retrieval/eval.py, metrics.py | tests/m2/test_e1_acceptance.py; docs/mid1/report/evidence/validation-teacher-review.json | E1 0.70 File@1 / 0.525 MRR; point gates pass |
| FR-3.1 | src/patchwork/m2_retrieval/context.py | tests/m2/test_context.py | Estimated size/node bounds pass |
| FR-3.2 | Context inspection across E1 | docs/mid1/report/evidence/validation-teacher-review.json | Partial: 8/10 fix inclusion |
| FR-3.3 | Source spans / LibCST contract | tests/m2/test_f6_contract.py | ASCII fixtures pass; Unicode unverified |
| FR-4.1--4.3 | No M3 implementation | No edit/compile/write discriminator suite yet | Planned |
| FR-5.1--5.3 | Graph.node_at lookup exists; no M4 loop | Graph lookup tests only | Planned; no parser/retry/telemetry proof |
| FR-6.1--6.3 | evalcorpus localization utilities, not factorial harness | docs/eval/swebench-pro-results.json is single-ranker localization only | Planned rollout study/database |
| FR-7 | src/patchwork/cli.py, visualize.py | tests/test_smoke.py, test_cli_errors.py, test_visualize.py | Core commands pass; general malformed-input handling partial |
| FR-8 / NFR-6 | pyproject.toml, uv.lock, CI configuration | docs/mid1/report/evidence/quality-teacher-review.json | Local locked checks; no fresh remote-CI or clean-wheel claim |
| NFR-1 | Builder timing | Current single-build 1.128 s; earlier records vary | Consistent <1 s target not established |
| NFR-2 | Graph/builder capacity | benchmarks/results/m1-acceptance.json | Recorded 9658 nodes / 41720 edges / 419 files |
| NFR-3 | Ingest/builder failures | Bad encoding/syntax fixtures | Verified for these cases, not all I/O failures |
| NFR-4 | Local analysis and export | Source review; no model/API calls in M1/M2 | Future sandbox security unverified |

Report example and diagram checks live under `docs/mid1/report/evidence/`.
Human signatures, supervisory minutes, and individual contribution confirmation are not inferred from automated checks.
