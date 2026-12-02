# Patchwork FYP-1 Final Documentation Package (`docs/final1/`)

Active Final-1 engineering specifications, empirical analyses, governance disclosures, and thesis report deliverables for **Patchwork** (Group `F26-008`: M. Abdullah Ali `23i-2523`, M. Abdullah Aamir `23i-2538`, M. Ibrahim Kiani `23i-2536`; Supervisor: Ms. Saira Qamar).

> **Archival Boundary:** [`docs/mid1/`](../mid1/) is **frozen** as the historical Week-8 Mid-1 archival baseline per *FYP Handbook 2026* §C.5.1. All active specifications and evaluation records reside under `docs/final1/`.

## Document Index

| Artifact | Scope & Role | Status |
|---|---|---|
| [`srs.md`](srs.md) | **PW-SRS v2.1** — Prioritized functional (`FR-1`..`FR-8`) and non-functional (`NFR-1`..`NFR-6`) requirements with measurable gates | Synchronized |
| [`sds.md`](sds.md) | **PW-SDS v2.1** — System architecture (`M1`–`M3`, `dual-tool-v2`/`v3` ACI, CodeStruct Alg 1+2 + visible `read_unit`/`edit_unit`, failure containment, `M4`/`M5` interfaces) | Synchronized |
| [`traceability.md`](traceability.md) | **PW-RTM v2.1** — Requirements-to-code-and-test traceability matrix (`505` tests) | Synchronized |
| [`test-deployment-handover.md`](test-deployment-handover.md) | Exit Gate 3 verification plan, WSL2 runtime/Docker deployment, rollback, and FYP-2 handover | Synchronized |
| [`rebench-analysis.md`](rebench-analysis.md) | Confirmatory `dual-tool-v3` (`SWE-rebench 2026_03`, `N=10`, 40 rollouts) statistics, `k=3` (`120`-rollout) verification, and `6`-arm (`180`-rollout) visible CodeStruct (`read_unit`/`edit_unit`) study | Synchronized (`6`-Arm `180` Rollouts) |
| [`lit4arm-k3-report.md`](lit4arm-k3-report.md) | Pooled `k=3` replication of the 4-arm literature study (`lit4arm-n28`, seeds `42/43/44`, `336` rollouts): per-seed and pooled resolve, seed variance/ICC, majority-of-seeds McNemar, cost and tool-adoption dose | Synchronized (`k=3` Pooled) |
| [`case-study.md`](case-study.md) | Empirical case studies across `dual-tool-v2` (11/12 SWE-bench Pro ceiling) and `dual-tool-v3` (`SWE-rebench 2026_03` discordant & visible-M3 trajectories) | Synchronized (`6`-Arm Complete) |
| [`form12-change-log.md`](form12-change-log.md) | Form 12 architectural change control log (`Mid-1 -> Final-1`: `CHG-01`..`CHG-09`) | Synchronized |
| [`form13-disclosure.md`](form13-disclosure.md) | Form 13 external OSS library, benchmark dataset, local LLM (`qwen3.8-27b`), and AI coding-tool disclosure | Synchronized |
| [`dependency-register.md`](dependency-register.md) | Locked package versions (`.venv-linux`), licenses, datasets, and build/test tooling | Synchronized |
| [`ownership.md`](ownership.md) | Module, evaluation, governance, and defense action ownership matrix | Synchronized |
| [`panel-actions.md`](panel-actions.md) | Form 10 Proposal Defense panel action register (`P1`–`P3`) | Synchronized |
| [`ai-usage-log.md`](ai-usage-log.md) | Verifiable repository engineering and AI-assisted session ledger | Synchronized |
| [`demo/demo_walkthrough.json`](demo/demo_walkthrough.json) | Reproducible offline M1→M2→M3 + sandbox probe JSON walkthrough (`benchmarks/final1_demo.py`) | Verified |
| [`report/F26_008_i232523_i232538_i232536_Final1.pdf`](report/F26_008_i232523_i232538_i232536_Final1.pdf) | Compiled FYP-1 Final Technical Report (`docs/final1/report/main.tex` via XeLaTeX) | Compiled (`v2.2`) |

## Verified Baseline Summary

- **k=3 literature-4-arm replication (`lit4arm-n28`, seeds 42/43/44, 336 rollouts)**: pooled resolve
  `A1_react` 40/84 (47.6 %), `A2_context` 46/84 (54.8 %), `A3_edit` 37/84 (44.0 %), `A4_full` 46/84
  (54.8 %); no pairwise contrast survives BH-FDR (closest: `A2` vs `A3`, 4–0, raw `p=0.125`). Seed
  variance dominates the arm effect (per-arm seed range 3.6–28.6 pp; ICC 0.39–0.62), and the seed-42
  `A4`-best ranking does not replicate. See [`lit4arm-k3-report.md`](lit4arm-k3-report.md) and
  `benchmarks/results/final1_lit4arm_k3_stats.json`.

- **Automated Verification Suite**: `505` pytest cases passing (`tests/m1`: 36, `tests/m2`: 98, `tests/m3`: 94, `tests/evalcorpus`: 113, `tests/reporting`: 22, root test modules: 142), plus clean `ruff check`, `ruff format --check`, `pyright`, and `pyright benchmarks`.
- **Static Localization Gates**: Requests E1 (`n=10`) achieves `File@1 = 0.70` (gate `>= 2/3`) and `Func MRR = 0.525` (gate `>= 0.50`); 79-instance held-out SWE-bench Pro achieves `File@10 = 0.785` and `Func MRR = 0.394` (`N_boot = 1,000`).
- **Live Evaluations (`qwen3.8-27b`, local RTX 3090)**:
  - `dual-tool-v2` (SWE-bench Pro, `N=12`, 48 rollouts): `11/12` (`91.7%`) resolved on all four arms (`A1_react`, `A5_context`, `A3_edit`, `A7_patchwork`), establishing prompt/ACI parity and task ceiling.
  - `dual-tool-v3` (`SWE-rebench 2026_03`, `N=10`, `40` confirmatory rollouts on `seed=42`, `T=1.0`): `A1_react` `3/10`, `A5_context` `6/10`, `A3_edit` `4/10`, `A7_patchwork` `4/10` (`F2P` sum `32/49`, `41/49`, `38/49`, `32/49`). Across `seeds 42, 43, 44` (`120` rollouts, [`final1_rebench_3seed_factorial.json`](../../benchmarks/results/final1_rebench_3seed_factorial.json)), classic arms confirm additive independence (`did_RE = 0.0000`, `delta_R = +0.1000`, `delta_E = -0.0667`): `A5_context` `17/30 (56.7%)`, `A7_patchwork` `15/30 (50.0%)`, `A1_react` `14/30 (46.7%)`, `A3_edit` `12/30 (40.0%)`.
  - **Visible CodeStruct (`E=2`: `read_unit`/`edit_unit` replacing `str_replace_editor`) Extension (`60` additional rollouts across `seeds 42, 43, 44`; [`final1_rebench_6arm_3seed_comparison.json`](../../benchmarks/results/final1_rebench_6arm_3seed_comparison.json))**: Exposing real AST tool schemas under identical zero-hint contracts cut `bash` read bypass from `89.9%` to `72.1%` (`A3v`: `310` `read_unit` / `802` `bash` reads, `156` `edit_unit` calls) and `72.9%` (`A7v`: `264` `read_unit` / `710` `bash` reads, `191` `edit_unit` calls), caught `14` syntax errors pre-write (`7` + `7`), and drove `A7v_visible_patchwork` to `0` empty patches, `861/861` (`100%`) P2P, and the highest F2P micro pass count (`110/147 = 74.8%`), while binary resolve stayed within cluster-variance bounds (`A3v` `13/30 = 43.3%`, `A7v` `14/30 = 46.7%`, `0` P2P regressions across all `180` rollouts).
