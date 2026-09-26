# AI Usage Log

| | |
|---|---|
| **Project** | Patchwork — FYP 2026–27 |
| **Version** | 0.1.0 (running log; appended in the same commit as the work it describes) |
| **Status** | ACTIVE — countersigned by supervisor before Mid-1 |

> Per Handbook C.8.4: maintained as we work, not reconstructed before a defense. Each entry records activity, where applied, and how the output was checked. Entries below cover the post-defense restructure + M1 kickoff (2026-09-26); earlier proposal-era assistance is summarized in the closing entry.

| Date | Activity | Tool | Where applied | How output was checked |
|---|---|---|---|---|
| 2026-09-26 | Ideation/planning: workspace audit, milestone plan, Mid-1 obligations mapping, F1–F7 claims reconciliation | Claude Code (GLM orchestrator) + local Qwen coworker (exploration/web-verification slices) | `implementation_plan.md` (session), GitHub roadmap issue, docs/ | Cross-verified vs handbook PDF, guide PDF, defense deck, web-verified SWE-bench Pro facts (arXiv 2509.16941, HF card, scaleapi repo); drift register F1–F7 filed |
| 2026-09-26 | Repo restructure (257 renames, defense artifacts frozen) | Qwen coworker | git history `cb9f103` | Orchestrator gate: 257×R100 pure renames, clean status, byte-identical dedupe verified |
| 2026-09-26 | Package scaffold (uv/ruff/pytest/CI) | Qwen coworker | `131f95a` | uv sync + ruff + pytest green (2 tests); frozen defense/ tree verified untouched after ruff misfire was reverted |
| 2026-09-26 | M1 graph model + ingest + tests | Qwen coworker | `0f27630` | 9 tests green offline; ruff clean; determinism + span-containment tests read and accepted |
| 2026-09-26 | M1 scope-aware builder + tests | Qwen coworker | `33aa7c1` | 18 tests green offline; every calls edge carries resolution status; ambiguity kept-not-dropped (candidates[]); determinism hash test; orchestrator diff-gated |
| 2026-09-26 | M1 CLI wiring, corpora vendoring, golden test, acceptance benchmark | Qwen coworker | (slice 4, commit pending) | Golden test: nodes ≥787 / edges ≥864 on vendored requests; two-build hash stability; acceptance reports written to benchmarks/results/m1-acceptance.json and reviewed by orchestrator before milestone close |
| 2026-08 → 2026-09 (pre-defense, summarized) | Proposal drafting, POC implementation, defense deck build | Claude Code + local Qwen + ChatGPT-class tools (see frozen POC docs) | `defense/` tree | Panel defense passed 2026-09; POC results measured, not asserted (results.json) |

**To be appended per milestone** (coding assistance, debugging, test generation, documentation — with verification column always filled).
