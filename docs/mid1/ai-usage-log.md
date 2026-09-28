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
| 2026-09-26 | M1 CLI wiring, corpora vendoring, golden test, acceptance benchmark | Qwen coworker | `527d3b8` | Golden test: nodes ≥787 / edges ≥864 on vendored requests; two-build hash stability; acceptance reports written to benchmarks/results/m1-acceptance.json and reviewed by orchestrator before milestone close |
| 2026-09-26 | M2a retrieval core: keyword seed mapping + pure-Python seeded PPR (scipy-free; networkx 3.7 `pagerank` requires scipy) | Qwen coworker | `2f74aca` | Orchestrator diff gate: spec weights 3.0/2.0/1.0 verified; seeds-only PPR mass (a personalization-floor spec violation in the inherited draft found + fixed); 19 m2 tests green offline |
| 2026-09-28 | M2 retrieval-quality audit and repair: source indexing, rare/title/explicit-name weighting, bidirectional graph propagation, lexical/file/neighbor evidence fusion, acceptance regression | OpenAI Codex | pending | Baseline reproduced (file@1 0.30, func-MRR 0.0625); revised 10-issue E1 passes at 0.70 / 0.520833; pytest, Ruff, format, and Pyright green |
| 2026-09-26 | M2b: E1 eval harness (metrics + bootstrap CIs + loader), `m2 rank`/`m2 eval` CLI, retrieval-graph preparation (external-hub + test-tree exclusion), E1 baseline measurement | Qwen coworker (sessions m2b_v1 → cancelled on orchestration decision, m2b_c1, m2b_c2) | closing M2b commit | Orchestrator gates: depollution grep caught a POC-mirroring seeds rewrite during a gate-pressure debug spiral → reverted to spec'd implementation; spec-conformance slice re-measured cleanly (full-issue-text seeding, loop-tuned seed knob removed); E1 measured once post-conformance: file@1 = 3/3 PASS, func-MRR = 0.167 vs 0.5 gate — **miss recorded, not tuned**; 44 tests + ruff + pyright green; results versioned in benchmarks/results/m2-e1.json with gates:false |
| 2026-09-27 | E1 label-set expansion 3→10 issues (upstream-verified fix commits via gh api; labels frozen as ground truth) + expanded-baseline measurement | Qwen coworker (session patchwork_e1_expand_v2; 3 prior attempts died to infra: 1 context-exhausted, 2 worker crashes) | this commit | Fix SHAs verified against upstream diffs; expected_funcs cross-checked to M1 graph node ids (10/10 exact); corpus symbol-presence grepped; orchestrator re-ran eval deterministically (identical numbers); gates honestly false at n=10 (file@1 0.30, func-MRR 0.0625) — seed-collapse finding recorded for the pre-registered design change |
| 2026-08 → 2026-09 (pre-defense, summarized) | Proposal drafting, POC implementation, defense deck build | Claude Code + local Qwen + ChatGPT-class tools (see frozen POC docs) | `defense/` tree | Panel defense passed 2026-09; POC results measured, not asserted (results.json) |

| 2026-09-29 | M2 RRF refactor: eliminated 12 duct-tape constants; implemented scale-free 4-channel Reciprocal Rank Fusion (k=60, Cormack et al. 2009); added dev-only networkx parity suite; synchronized SRS/SDS/Traceability | Gemini 3.8 Flash (Lead Architect) + local Qwen3.8-27B coworker | `src/patchwork/m2_retrieval/`, `tests/m2/`, `docs/mid1/` | 53 unit tests green offline; networkx parity verified within 1e-4 tolerance; pyright 0 errors; ruff 0 warnings; E1 benchmark honestly re-measured (file@1 0.50, func-MRR 0.391) |

**To be appended per milestone** (coding assistance, debugging, test generation, documentation — with verification column always filled).
