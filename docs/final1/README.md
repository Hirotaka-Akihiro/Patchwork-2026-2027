# Patchwork FYP-1 Final Documentation Package (`docs/final1/`)

Active Final-1 engineering specifications, empirical analyses, governance disclosures, and thesis report deliverables for **Patchwork** (Group `F26-008`: M. Abdullah Ali `23i-2523`, M. Abdullah Aamir `23i-2538`, M. Ibrahim Kiani `23i-2536`; Supervisor: Ms. Saira Qamar). **Version 2.3 (2026-12-02)** — one unified present-state narrative across all active specs, synchronized with the canonical `lit-4arm-v1` 336-rollout evaluation and the verified 740-test suite.

> **Archival Boundary:** [`docs/mid1/`](../mid1/) is **frozen** as the historical Week-8 Mid-1 archival baseline per *FYP Handbook 2026* §C.5.1. All active specifications and evaluation records reside under `docs/final1/`.

## Document Index

| Artifact | Scope & Role | Status |
|---|---|---|
| [`srs.md`](srs.md) | **PW-SRS v2.3** — Present-state requirements: M1 Python CPG (C3 MRO, call/import/define/contains edges); M2 dual interface (deterministic 4-channel RRF + Topic-Sensitive PageRank *and* interactive `search_entity`/`traverse_graph`); M3 CodeStruct `readCode`/`editCode` in the Docker sandbox (archived `str_replace_editor`/`read_unit`/`edit_unit` marked legacy); M4 trace-compression (FYP-2); M5 selector-grammar fix, scaled eval, CLI + MCP product; canonical `lit-4arm-v1` 28 × 4 × 3 = 336-rollout requirements | Synchronized v2.3 |
| [`sds.md`](sds.md) | **PW-SDS v2.3** — Architecture, module contracts, safety invariants, and ADRs matching the active `lit-4arm-v1` harness: neutral-prompting confound control (byte-identical 4-line prompt + Latin-square ordering), archived-interface retention, and the honest ACI selector-schema failure diagnosis (124 `Selector not found`, 0% multi-line snippet application) | Synchronized v2.3 |
| [`traceability.md`](traceability.md) | **PW-RTM v2.3** — Requirements traceability mapped to `src/patchwork/` + `benchmarks/` and the verified **740-test** suite (`m1=41`, `m2=150`, `m3=133`, `evalcorpus=113`, `reporting=22`, root/bridge/eval=281`) + 336-rollout evidence index | Synchronized v2.3 |
| [`test-deployment-handover.md`](test-deployment-handover.md) | Exit Gate 3 test strategy (**740 tests**), `uv` + Docker (`--network none`) deployment, rollback, defect-severity classes, and FYP-2 handover plan synced to `lit-4arm-v1` | Synchronized v2.3 |
| [`lit4arm-k3-report.md`](lit4arm-k3-report.md) | **Canonical Final-1 evaluation record** — `lit-4arm-v1` 2×2 factorial, 28 gold-verified `SWE-rebench 2026_03` instances × 4 arms × 3 seeds = **336 rollouts** (`qwen3.8-27b` W4A16, neutral 4-line prompt, Latin-square ordering): per-seed & pooled resolve, seed variance/ICC, majority-of-seeds McNemar, `Submitted` vs `LimitsExceeded` split, cost, tool-adoption dose, 3 trajectory case studies | Canonical (k=3) |
| [`case-study.md`](case-study.md) | FYP-2 handover case study built on verified `lit-4arm-v1` trajectory forensics: `hermes-webui-2056` (multi-line selector mismatch), `anyio-1134` (clean `A2` context win), `pennylane-9298` (step-cap / `LimitsExceeded` win), `smolvm-172` (large multi-file `A4` resolution at the cap) | Synchronized v2.3 |
| [`lit4arm-n28-report.md`](lit4arm-n28-report.md) | **Archived single-seed study record** — seed-42-only `lit4arm-n28` 112-rollout run (28 instances × 4 arms; pooled resolve `A1 13/28`, `A2 14/28`, `A3 12/28`, `A4 17/28`) whose headline "A4 leads 17/28 (60.71 %)" ranking does not replicate under k=3 (pooled `A4` drops to 46/84 = 54.8 %). Retained for the full per-arm/per-instance tables, cost/turn ANOVA, and failure taxonomy only | Archived (single-seed) |
| [`rebench-analysis.md`](rebench-analysis.md) | **Archived interim study record** — pre-`CHG-10` sweeps: `dual-tool-v2/v3` confirmatory 40-rollout run, 120-rollout `k=3`, and 180-rollout 6-arm visible `read_unit`/`edit_unit` study; superseded by the canonical `lit-4arm-v1` k=3 record but retained for reproducibility of archived claims | Archived (interim) |
| [`form12-change-log.md`](form12-change-log.md) | Form 12 architectural change control log (`Mid-1 -> Final-1`: `CHG-01`..`CHG-10`, including the `lit-4arm-v1` contract freeze) | Synchronized |
| [`form13-disclosure.md`](form13-disclosure.md) | Form 13 external OSS library, benchmark dataset, local LLM (`qwen3.8-27b`), and AI coding-tool disclosure | Synchronized |
| [`dependency-register.md`](dependency-register.md) | Locked package versions (`.venv-linux`), licenses, datasets, and build/test tooling | Synchronized |
| [`ownership.md`](ownership.md) | Module, evaluation, governance, and defense action ownership matrix | Synchronized |
| [`panel-actions.md`](panel-actions.md) | Form 10 Proposal Defense panel action register (`P1`–`P3`) | Synchronized |
| [`ai-usage-log.md`](ai-usage-log.md) | Verifiable repository engineering and AI-assisted session ledger | Synchronized |
| [`demo/demo_walkthrough.json`](demo/demo_walkthrough.json) | Reproducible offline M1→M2→M3 + sandbox probe JSON walkthrough (`benchmarks/final1_demo.py`) | Verified |
| [`report/F26_008_i232523_i232538_i232536_Final1.pdf`](report/F26_008_i232523_i232538_i232536_Final1.pdf) | Compiled FYP-1 Final Technical Report (`docs/final1/report/main.tex` via XeLaTeX) | Compiled (`v2.2`) |

## Verified Baseline Summary

- **Automated Verification Suite**: **740 pytest cases passing** (`tests/m1`: 41, `tests/m2`: 150, `tests/m3`: 133, `tests/evalcorpus`: 113, `tests/reporting`: 22, root-level integration/eval/stats/bridge/CLI/visualizer modules: 281), plus clean `ruff check`, `ruff format --check`, `pyright`, and `pyright benchmarks`.
- **Canonical Evaluation (`lit-4arm-v1`, k=3, 336 rollouts)**: pooled resolve
  `A1_react` 40/84 (47.6 %), `A2_context` 46/84 (54.8 %), `A3_edit` 37/84 (44.0 %), `A4_full` 46/84
  (54.8 %); no pairwise contrast survives BH-FDR (closest: `A2` vs `A3`, 4–0, raw `p=0.125`). Seed
  variance dominates the arm effect (per-arm seed range 3.6–28.6 pp; ICC 0.39–0.62), and the seed-42
  `A4`-best ranking does not replicate. 41.4% of runs hit the 50-step / 1800 s cap (`LimitsExceeded`),
  several of which held valid patches — hence the `Submitted` vs `LimitsExceeded` split in reporting.
  Tool adoption under neutral prompting: `search_entity` ≈0.5/run; `traverse_graph` 1/336 (null,
  honestly reported); `editCode` 385 calls with 124 `Selector not found` (0% application on multi-line
  snippets) — the FYP-2 `M5` selector-grammar fix. See [`lit4arm-k3-report.md`](lit4arm-k3-report.md)
  and `benchmarks/results/final1_lit4arm_k3_stats.json` (re-derived byte-identically by `scripts/analyze_k3.py`).
- **Static Localization Gates**: Requests E1 (`n=10`) achieves `File@1 = 0.70` (gate `>= 2/3`) and `Func MRR = 0.525` (gate `>= 0.50`); 79-instance held-out SWE-bench Pro achieves `File@10 = 0.785` and `Func MRR = 0.394` (`N_boot = 1,000`).
- **Live Evaluations (`qwen3.8-27b`, local RTX 3090)**:
  - **Canonical `lit-4arm-v1` k=3** (this Final-1 evidence base): 336 rollouts as above — the 2×2
    (`Context` × `Editing`) factorial with byte-identical neutral 4-line prompts and Latin-square
    ordering; **`Context` and `Editing` main effects and interaction are all null** (raw `p` 0.526 /
    0.197 / 0.776).
  - **Archived pre-`CHG-10` sweeps** (reproducibility records only, superseded by the canonical k=3
    record): the 6-arm visible `read_unit`/`edit_unit` study (`final1_rebench_6arm_3seed_comparison.json`,
    180 rollouts; exposed bespoke tool names confounded the treatment) and the single-seed `lit4arm-n28`
    run (112 rollouts; its seed-42 `A4`-best ranking does not replicate) — see the archived labels
    above; their raw artifacts remain in `benchmarks/results/` for audit.
