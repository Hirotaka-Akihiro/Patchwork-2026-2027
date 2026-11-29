# Patchwork FYP-1 Final Documentation Package (`docs/final1/`)

Active Final-1 engineering specifications, empirical analyses, governance disclosures, and thesis report deliverables for **Patchwork** (Group `F26-008`: M. Abdullah Ali `23i-2523`, M. Abdullah Aamir `23i-2538`, M. Ibrahim Kiani `23i-2536`; Supervisor: Ms. Saira Qamar).

> **Archival Boundary:** [`docs/mid1/`](../mid1/) is **frozen** as the historical Week-8 Mid-1 archival baseline per *FYP Handbook 2026* §C.5.1. All active specifications and evaluation records reside under `docs/final1/`.

## Document Index

| Artifact | Scope & Role | Status |
|---|---|---|
| [`srs.md`](srs.md) | **PW-SRS v2.1** — Prioritized functional (`FR-1`..`FR-8`) and non-functional (`NFR-1`..`NFR-6`) requirements with measurable gates | Synchronized |
| [`sds.md`](sds.md) | **PW-SDS v2.1** — System architecture (`M1`–`M3`, `dual-tool-v2`/`v3` ACI, CodeStruct Alg 1+2, failure containment, `M4`/`M5` interfaces) | Synchronized |
| [`traceability.md`](traceability.md) | **PW-RTM v2.1** — Requirements-to-code-and-test traceability matrix (`496` tests) | Synchronized |
| [`test-deployment-handover.md`](test-deployment-handover.md) | Exit Gate 3 verification plan, WSL2 runtime/Docker deployment, rollback, and FYP-2 handover | Synchronized |
| [`rebench-analysis.md`](rebench-analysis.md) | Confirmatory `dual-tool-v3` (`SWE-rebench 2026_03`, `N=10`, 40 rollouts) statistics, sub-test sums, trace forensics, and exploratory `k=3` verification | Synchronized (`k=3` Complete) |
| [`case-study.md`](case-study.md) | Empirical case studies across `dual-tool-v2` (11/12 SWE-bench Pro ceiling) and `dual-tool-v3` (`SWE-rebench 2026_03` discordant trajectories) | Synchronized (`k=3` Complete) |
| [`form12-change-log.md`](form12-change-log.md) | Form 12 architectural change control log (`Mid-1 -> Final-1`: `CHG-01`..`CHG-08`) | Synchronized |
| [`form13-disclosure.md`](form13-disclosure.md) | Form 13 external OSS library, benchmark dataset, local LLM (`qwen3.8-27b`), and AI coding-tool disclosure | Synchronized |
| [`dependency-register.md`](dependency-register.md) | Locked package versions (`.venv-linux`), licenses, datasets, and build/test tooling | Synchronized |
| [`ownership.md`](ownership.md) | Module, evaluation, governance, and defense action ownership matrix | Synchronized |
| [`panel-actions.md`](panel-actions.md) | Form 10 Proposal Defense panel action register (`P1`–`P3`) | Synchronized |
| [`ai-usage-log.md`](ai-usage-log.md) | Verifiable repository engineering and AI-assisted session ledger | Synchronized |
| [`demo/demo_walkthrough.json`](demo/demo_walkthrough.json) | Reproducible offline M1→M2→M3 + sandbox probe JSON walkthrough (`benchmarks/final1_demo.py`) | Verified |
| [`report/F26_008_i232523_i232538_i232536_Final1.pdf`](report/F26_008_i232523_i232538_i232536_Final1.pdf) | Compiled FYP-1 Final Technical Report (`docs/final1/report/main.tex` via XeLaTeX) | Compiled (`v2.1`) |

## Verified Baseline Summary

- **Automated Verification Suite**: `496` pytest cases passing (`tests/m1`: 36, `tests/m2`: 98, `tests/m3`: 88, `tests/evalcorpus`: 113, `tests/reporting`: 22, root test modules: 139), plus clean `ruff check`, `ruff format --check`, `pyright`, and `pyright benchmarks`.
- **Static Localization Gates**: Requests E1 (`n=10`) achieves `File@1 = 0.70` (gate `>= 2/3`) and `Func MRR = 0.525` (gate `>= 0.50`); 79-instance held-out SWE-bench Pro achieves `File@10 = 0.785` and `Func MRR = 0.394` (`N_boot = 1,000`).
- **Live $2\times 2$ $(R, E)$ Evaluations (`qwen3.8-27b`, local RTX 3090)**:
  - `dual-tool-v2` (SWE-bench Pro, `N=12`, 48 rollouts): `11/12` (`91.7%`) resolved on all four arms (`A1_react`, `A5_context`, `A3_edit`, `A7_patchwork`), establishing prompt/ACI parity and task ceiling.
  - `dual-tool-v3` (`SWE-rebench 2026_03`, `N=10`, `40` confirmatory rollouts on `seed=42`, `T=1.0`): `A1_react` `3/10`, `A5_context` `6/10`, `A3_edit` `4/10`, `A7_patchwork` `4/10` (`F2P` sum `32/49`, `41/49`, `38/49`, `32/49`). Completing `seed=43` and `seed=44` across all `10` instances (`120` rollouts total, [`final1_rebench_3seed_factorial.json`](../../benchmarks/results/final1_rebench_3seed_factorial.json)) confirms additive independence (`did_RE = 0.0000`, `delta_R = +0.1000`, `delta_E = -0.0667`): `A5_context` `17/30 (56.7%)`, `A7_patchwork` `15/30 (50.0%)`, `A1_react` `14/30 (46.7%)`, `A3_edit` `12/30 (40.0%)`.
