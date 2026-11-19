# Patchwork — Panel Action Register (Form 10, Final-1 Version)

| Field | Value |
|---|---|
| **Form** | Form 10 — Panel Action Register (*FYP Handbook 2026*, Auxiliary Forms 10–13, p. 45) |
| **Version** | 2.0 (Carried from Mid-1 [`docs/mid1/panel-actions.md`](../mid1/panel-actions.md) v1.0 through Final-1) |
| **Defense Baseline** | Proposal Defense: 2026-09-26 (23.5/30); Final-1 Gate: FYP-1 Week 15 |

## Carried Action Register

| Action ID | Source & Comment Summary | Action Taken through Final-1 | Status | Evidence Link / Artifact |
|---|---|---|---|---|
| **P1** | **Proposal Defense (2026-09-26):** Manage paid benchmark/LLM tool costs; eliminate commercial subscription dependencies. | All M1/M2/M3 software runs completely locally with OSS dependencies (`tree-sitter`, `libcst`, `pytest`, `pyvis`, `patchwork-sandbox:final1` Docker); `dual-tool-v2` live agent rollouts execute strictly on the local RTX 3090 workstation serving open-weights `qwen3.8-27b` (`$0` API cost). | **Closed** | [`docs/final1/form13-disclosure.md`](form13-disclosure.md); [`docs/final1/dependency-register.md`](dependency-register.md); [`docs/final1/test-deployment-handover.md`](test-deployment-handover.md) |
| **P2** | **Proposal Defense (2026-09-26):** Strengthen evaluation metrics beyond heuristic hit checks with formal localization and repair protocols. | Established IR evaluation (`File@1=0.70`, `func-MRR=0.525` on E1 + 1,000-resample CIs; held-out `n=79` SWE-bench Pro `File@10=0.7848`) and completed the Iteration-2 12-instance × 4-arm (`48`-rollout) SWE-bench Pro V2 Docker-graded evaluation (`11/12` resolved per arm, vLLM `/tokenize`, Prometheus `/metrics` delta, `final1_dual_tool_factorial.json`). Full `N=40` `2^3` Binomial GLMM / 3-way ANOVA scheduled at FYP-2 (`M5`, `[SDS-DECISION-F4]`). | **Final-1 Baseline Measured; M5 Scale Carried to FYP-2** | [`benchmarks/results/m2-e1.json`](../../benchmarks/results/m2-e1.json); [`docs/eval/swebench-pro-results.md`](../eval/swebench-pro-results.md); [`benchmarks/results/final1_dual_tool_factorial.json`](../../benchmarks/results/final1_dual_tool_factorial.json) |
| **P3** | **Proposal Defense (2026-09-26):** Establish explicit comparative evaluation against existing systems, techniques, and baselines. | Built matched confounder-free dual-tool parity harness (`bash` + `str_replace_editor`, SWE-agent ACI control `A1_react` vs M1/M2 retrieval `A5_context`, M3 structure-backed editor `A3_edit`, and joint `A7_patchwork`) and measured `48` sequential rollouts. Extension to `V=1` (`M4` TraceCoder-inspired traceback repair) completes the `2^3` matrix in FYP-2. | **2×2 `(R, E)` Measured; `V` Factor Carried to FYP-2** | [`benchmarks/eval/`](../../benchmarks/eval/); [`docs/final1/case-study.md`](case-study.md); [`docs/final1/form12-change-log.md`](form12-change-log.md) |

## Mid-1 Supervisory Feedback Slot (Form 2 / Form 3)

| Action ID | Source | Action Note | Status | Evidence |
|---|---|---|---|---|
| **M1-SUP** | Mid-1 Supervisory Evaluation (Week 8) | `[Record specific supervisor written action notes from Mid-1 Form 2/3 sheet at panel submission if issued]` | Pending owner entry | Week-8 Mid-1 report baseline preserved in [`docs/mid1/`](../mid1/README.md) |
