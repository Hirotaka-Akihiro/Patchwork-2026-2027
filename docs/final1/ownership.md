# Team Ownership Matrix (Final-1 Baseline, Version 2.4 — 5 December 2026)

- **Group ID**: `F26-008` (Session 2023–2027, BS Data Science, FAST NUCES Islamabad)
- **Supervisor**: Ms. Saira Qamar
- **Active Architecture**: `M1` CPG extraction → `M2` retrieval (four-channel RRF + PPR, interactive `search_entity`/`traverse_graph`) → `M3` CodeStruct editing (`readCode`/`editCode`, compile/scope gates) → `M5` evaluation harness & statistics; `M4` traceback-guided repair is the FYP-2 successor (`V=1`).
- **Canonical Final-1 Experiment**: `lit-4arm-v1` — 28 gold-verified `nebius/SWE-rebench` `2026_03` instances × 4 arms (`A1_react`/`A2_context`/`A3_edit`/`A4_full`) × 3 seeds (42, 43, 44) = 336 rollouts on `qwen3.8-27b` W4A16 (50-step / 1800 s cap, byte-identical neutral prompts, Latin-square arm ordering). The 6-arm / 180-rollout `dual-tool-v3` run is an archived interim design step superseded by this study.

| Member | Roll No. | Primary Technical Ownership | Verification & Governance Ownership |
|---|---|---|---|
| **M. Abdullah Ali** | `23i-2523` | `M1` Tree-sitter CPG extractor, C3 MRO linearization (`src/patchwork/m1_graph/`), CLI exit-code contract, **Panel Action P1** | `tests/m1/`, Form 13 & dependency register, change log (Form 12), XeLaTeX technical report integration |
| **M. Abdullah Aamir** | `23i-2538` | `M3` CodeStruct editing (`readCode`/`editCode` in `src/patchwork/m3_editing/`, compile/scope gates, sandbox), `mswea_bridge.py` sequential rollout runner, **Panel Action P3** | `tests/m3/`, `tests/test_m3_bridge.py`, `tests/test_final1_eval.py` (4-arm factorial, Latin-square ordering), Exit Gate 3 test/deployment handover |
| **M. Ibrahim Kiani** | `23i-2536` | `M2` four-channel RRF + PPR retrieval and interactive graph tools (`src/patchwork/m2_retrieval/`, `graph_tools.py`), `M5` factorial harness & statistical module (`benchmarks/eval/`, `benchmarks/mswea_bridge.py`), interactive HTML visualizer, **Panel Action P2** | `tests/m2/`, `tests/test_rebench_eval.py`, `tests/test_eval_stats.py`, `scripts/analyze_k3.py` k=3 statistics re-deriver, trace forensics & case studies |

## Final-1 Deliverable Map (docs/final1/)

| Deliverable | Owner |
|---|---|
| `lit4arm-k3-report.md` + `benchmarks/results/final1_lit4arm_k3_stats.json` (canonical 336-rollout study) | M. Ibrahim Kiani (statistics), all team (paired trace audits) |
| `form12-change-log.md` (CHG-01..CHG-10), `panel-actions.md`, `ownership.md` | M. Abdullah Ali (Form 12), all team (actions) |
| `form13-disclosure.md`, `dependency-register.md`, `ai-usage-log.md` | M. Abdullah Ali |
| `srs.md` / `sds.md` / `traceability.md` / `test-deployment-handover.md` | M. Abdullah Aamir (SDS/handover), M. Abdullah Ali (SRS), M. Ibrahim Kiani (traceability) |
| Technical report (`report/main.tex`) & offline demo (`demo/`) | All team (chapter-level ownership per report) |
| Live web front end (`web/`) and Docker deployment | M. Abdullah Aamir (M3 edit + sandbox paths, container-to-host bridge, deployment) | M. Ibrahim Kiani (recorded-run pages), M. Abdullah Ali (deployment record in Form 12) |

Verified baseline at Final-1 closure: **759 pytest collected (`758` passed, `1` skipped), 0 pyright errors, 0 ruff errors**.

## FYP-2 Ownership Continuity

| Scheduled Deliverable | Primary Lead | Supporting Contributors |
|---|---|---|
| **M4 Traceback-Guided Repair (`V=1`)** — graph-linked trace diagnosis on the `lit-4arm-v1` 4-arm base | M. Abdullah Ali (`node_at` graph mapping) & M. Abdullah Aamir (sandbox loop) | M. Ibrahim Kiani (traceback token budget accounting) |
| **M3 selector-grammar / error-hint fix** (127 `selector_not_found` rejections of 385 `editCode` calls; all 60 multi-line-snippet selectors failed in k=3) + dose-gated editing arm | M. Abdullah Aamir | M. Ibrahim Kiani (adoption telemetry), M. Abdullah Ali (schema review) |
| **M2 graph-tool adoption** (`traverse_graph` 1/336 under neutral prompting) & scaled evaluation (larger n, power analysis, `N=320` 2³ factorial with GLMM) | M. Ibrahim Kiani | Whole team (paired trace audits & manuscript preparation) |
| **CLI / MCP packaging** of `search_entity` / `traverse_graph` / `readCode` / `editCode` | M. Abdullah Aamir | M. Abdullah Ali (CLI exit-code contract), M. Ibrahim Kiani (integration tests) |
