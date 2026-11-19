# Patchwork — Final-1 Member Ownership Map & Defense Readiness (Form 11 Aligned)

| Field | Value |
|---|---|
| **Document ID** | PW-OWN-02 |
| **Version** | 2.0 (Final-1 Gate Alignment per *FYP Handbook 2026* §C.5, §C.14.1, and Form 11) |
| **Date** | 2026-11-19 |
| **Supervisor** | Ms. Saira Qamar |

Per [`docs/mid1/report/chapters/chapter3_iteration_plan.tex`](../mid1/report/chapters/chapter3_iteration_plan.tex) §3.6, [`chapter9_development_evidence.tex`](../mid1/report/chapters/chapter9_development_evidence.tex), and [`main.tex`](../mid1/report/main.tex), module leadership is assigned across the three team members alongside shared integration, testing, and repository discipline.

## 1. Team Member Directory

| Role | Member & Roll No | Primary Subsystem Ownership |
|---|---|---|
| **Lead 1 — System Architecture & Retrieval** | **M. Abdullah Ali** (`23i-2523`) | M1 Code Property Graph (`language.py`, `ingest.py`, `builder.py`, `graph.py`), C3 MRO (`_c3_mro`), M2 seeded-PPR & 4-channel RRF (`seeds.py`, `rank.py`, `context.py`), `cli.py`, HTML `visualize.py` |
| **Lead 2 — Methodology & Program Synthesis** | **M. Abdullah Aamir** (`23i-2538`) | M3 structure-backed `str_replace_editor` (`editor.py`), LibCST node transforms (`transform.py`), F6 span-translation contract (`col_to_byte`/`byte_to_col`, `refresh_definition_span`), CPython `compile_gate.py`, `_io.py`, Docker isolation profile (`m3_editing/sandbox/`) |
| **Lead 3 — Empirical Evaluation & Testing** | **M. Ibrahim Kiani** (`23i-2536`) | Test harnesses & mutation adequacy (`tests/`), SWE-bench Pro parity harness (`benchmarks/{bridge,eval,mswea_bridge,m3_bridge,final1_eval,final1_demo}.py`), vLLM `/tokenize` + `/metrics` telemetry, `docs/final1/case-study.md`, FYP-2 M4/M5 GLMM/ANOVA design |

## 2. Subsystem -> Requirement -> Owner Traceability

| Module / Deliverable | Requirements Covered | Code / Artifact Coordinates | Final-1 State | Primary Owner |
|---|---|---|---|---|
| **M1** Code Property Graph & Ingest | `FR-1.1`–`FR-1.5`, `NFR-1`–`NFR-3` | `src/patchwork/m1_graph/` | Complete + hardened (`C3 MRO`, `OSError` symlink skip, 36 tests) | M. Abdullah Ali (`23i-2523`) |
| **M2** Retrieval & Token-Bounded Packing | `FR-2.1`–`FR-2.5`, `FR-3.1`–`FR-3.3`, `NFR-5` | `src/patchwork/m2_retrieval/` | Complete (`vLLM /tokenize` + regex fallback, 98 tests, E1 `0.70/0.525`) | M. Abdullah Ali (`23i-2523`) |
| **M3** Guarded Editor & Sandbox | `FR-4.1`–`FR-4.3`, `NFR-4` | `src/patchwork/m3_editing/` | Complete (`literal` vs `structured` `str_replace_editor`, 6 F6 ops, compile gate, sibling guard, Docker sandbox, 71 tests) | M. Abdullah Aamir (`23i-2538`) |
| **Cross-Cutting** CLI, Visualizer & CI | `FR-7`, `FR-8`, `NFR-6` | `src/patchwork/cli.py`, `visualize.py`, `.github/workflows/ci.yml` | Complete (`ruff`, `pyright`, `386` tests, wheel verified) | Shared (Coordinated by M. Abdullah Ali & M. Abdullah Aamir) |
| **Iteration-2 Evaluation & Demo** | `FR-6.1`–`FR-6.3`, `NFR-5` | `benchmarks/final1_{eval,demo}.py`, `benchmarks/results/final1_dual_tool_factorial.json`, `docs/final1/case-study.md` | Complete for 2×2 `(R, E)` (`48` rollouts, `11/12` per arm) | M. Ibrahim Kiani (`23i-2536`) |
| **M4 & Full M5** *(FYP-2 Planned)* | `FR-5.1`–`FR-5.3`, full `FR-6` | `src/patchwork/m4_repair/`, `src/patchwork/m5_harness/` *(planned FYP-2)* | Planned FYP-2 | M. Ibrahim Kiani (`23i-2536`) + Shared Integration |

## 3. Standard of Understanding Verification Checklist (Handbook §C.14.1 / Form 11)

Every member prepares for live defense across four panel probes on their owned CCP-relevant subsystem (plus shared architectural interfaces):
1. **Explain without reading code**: Walk through data flow, contracts, and edge handling verbally (`CPG construction / PPR+RRF` · `F6 span translation / SiblingScopeGuard / compile gate` · `dual-tool-v2 parity / vLLM telemetry / factorial contrast`).
2. **Justify against alternatives**: Why in-repo PPR (`networkx` test-only) vs SciPy dependency (`CH`), why invisible `str_replace_editor` vs custom `codestruct_*` tools (`CHG-04`), why Binomial GLMM vs OLS ANOVA.
3. **Predict breakage**: Explain exact failure modes (unreadable symlinks, BOM/CRLF byte drift, `max_tokens=16384` length hits, empty seeds, Docker daemon unavailable).
4. **Modify under questioning**: Live walkthrough / parameter edit capability during Q&A.
