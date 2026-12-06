# Proposal Panel Action Register (Form 10 Alignment)

- **Project**: `F26-008` — Patchwork (BS Data Science, FAST NUCES Islamabad)
- **Document Version**: 2.4 (5 December 2026) — reconciled against the canonical Final-1 experiment `lit-4arm-v1` and the 759-test verified suite.

## 1. Handbook Form 10 Register (Table A.1)

Columns and rows follow the report's Form 10 action register (`docs/final1/report/chapters/appendix_action_register.tex`, Table A.1) exactly: `ID`, `Raised at`, `Required Action`, `Owner`, `Due by`, `Status`, `Evidence Note`, `Panel status`.

| ID | Raised at | Required Action | Owner | Due by | Status | Evidence Note | Panel status |
|---|---|---|---|---|---|---|---|
| P1 | Proposal (26 Sep) | Avoid unbudgeted paid model/benchmark costs | M. Abdullah Ali | Mid-1 | Done | Local vLLM + RTX 3090; OSS stack (no commercial APIs; see `form13-disclosure.md`, `dependency-register.md`) | Accepted |
| P2 | Proposal (26 Sep) | Use defined accuracy metrics and explicit protocol | M. Ibrahim Kiani | Final-1 | Done | `File@k` / MRR with bootstrap CIs on the Requests E1 suite; the pre-registered 336-run `lit-4arm-v1` protocol (`lit4arm-k3-report.md`) | Pending panel |
| P3 | Proposal (26 Sep) | Structured comparison against baselines | M. Abdullah Aamir | Final-1 | Done | 2×2 factorial against the `bash`-only ReAct control (`lit4arm-k3-report.md`); the 2³ design carries into FYP-2 | Pending panel |
| M1-A | Mid-1 (19 Oct) | Use plain, committee-readable language | All | Final-1 | Done | Jargon removed; terms glossed in the report's Abbreviations | Pending panel |
| M1-B | Mid-1 (19 Oct) | Revise design diagrams for clarity and notation | All | Final-1 | Done | Full UML 2.5.1 / DFD redraw (`report/tikz/`, `report/chapters/appendix_diagrams.tex`) | Pending panel |
| M1-C | Mid-1 (19 Oct) | Add concrete worked examples per module | All | Final-1 | Done | Worked M1–M3 examples (`report/chapters/chapter6_iteration1.tex`, `chapter7_iteration2.tex`) | Pending panel |

## 2. Engineering Response & Concrete Evidence

Carries forward all formal Proposal Defense panel actions (26 September 2026) and Mid-1 Review actions (19 October 2026) through the Final-1 closure milestone. The canonical Final-1 experiment is the **literature-faithful 4-arm 2×2 factorial `lit-4arm-v1`** (`A1_react` / `A2_context` / `A3_edit` / `A4_full`) executed as a 336-rollout k=3 study on 28 gold-verified `nebius/SWE-rebench` `2026_03` instances × 4 arms × 3 seeds (42, 43, 44). The earlier 6-arm, 180-rollout `dual-tool-v3` design (visible `read_unit`/`edit_unit` arms `A3v`/`A7v`) is an **archived interim design step**, retained in the change log (`CHG-09`) only as historical evolution trail; it is superseded by `lit-4arm-v1` and is not the canonical Final-1 result.

| Action ID | Required Action (Proposal Panel) | Engineering Response & Concrete Evidence | Owner | Status |
|---|---|---|---|---|
| **P1** | Evaluate paid benchmark/API costs with supervisor and eliminate commercial API dependencies. | Eliminated all proprietary LLM and cloud APIs. Static M1–M3 pipelines run offline on permissive OSS libraries; all live factorial runs execute locally on a single RTX 3090 serving open-weights `Qwen/Qwen3.8-27B` (W4A16) via vLLM. Disclosed in `form13-disclosure.md` and `dependency-register.md`. | M. Abdullah Ali (`23i-2523`) | **Closed** (verified through Final-1) |
| **P2** | Strengthen formal accuracy metrics and empirical methodology beyond heuristic checks. | Established automated E1 diagnostic thresholds (`File@1 = 0.70`, `Func MRR = 0.512`, `final1-m2-e1.json`), 79-instance held-out SWE-bench Pro localization (`File@10 = 0.785`), the archived 48-rollout `dual-tool-v2` parity sweep, and — as the canonical Final-1 study — the **336-rollout `lit-4arm-v1` k=3 factorial** (28 gold-verified `SWE-rebench 2026_03` instances × 4 arms × 3 seeds) with exact sub-test F2P/P2P telemetry, per-seed variance/ICC analysis, exact McNemar + 2×2 RM-ANOVA-style factor effects, and BH-FDR correction (all contrasts non-significant; context +8.9 pp, editing −1.8 pp, interaction +1.8 pp directionally, variance-dominated). | M. Ibrahim Kiani (`23i-2536`) | **Closed at Final-1** (pooled k=3 inference reported in `lit4arm-k3-report.md`); **scaled-up evaluation (larger n, power analysis, `N=320` 2³ GLMM incl. `V=1`) carries into FYP-2** |
| **P3** | Establish explicit comparative evaluation against existing systems and baselines. | Engineered a literature-faithful, confounder-free comparison: byte-identical neutral 4-line `UNIFIED_SYSTEM_TEMPLATE` prompts and Latin-square arm ordering across all 4 arms, so the only arm difference is the registered tool surface (`bash`-only ReAct control vs `search_entity`/`traverse_graph` graph navigation vs CodeStruct `readCode`/`editCode` vs full stack). Key instrumentation findings from the 336-rollout run: `traverse_graph` was adopted only 1× across 252 context-enabled runs under neutral prompting, and `editCode` produced 127 `selector_not_found` rejections across 385 calls (all 60 multi-line snippet calls failed) — both carried into FYP-2 as M2 adoption and M3 selector-grammar fixes. | M. Abdullah Aamir (`23i-2538`) | **Closed at Final-1** (4-arm `lit-4arm-v1` measured); **M3 selector-grammar / error-hint fix and M4 graph-linked trace diagnosis carry into FYP-2** |

## Final-1 Closure Summary

**Closed at Final-1:** P1 (no commercial APIs; offline OSS + local vLLM), P2 (formal k=3 factorial methodology with FDR-corrected inference on a decontaminated, gold-verified dataset), P3 (confounder-free 4-arm comparative design against the SWE-agent ReAct baseline). Verified baseline: **759 pytest collected (`758` passed, `1` skipped), 0 pyright errors, 0 ruff errors**.

**Carrying into FYP-2:**
- **M4 — Graph-linked trace diagnosis / traceback-guided repair (`V=1`)**: the `lit-4arm-v1` harness is `V`-ready (`V=0` locked on all arms; `dual-tool-v3` contract strips the `V` factor from cache validation), so a FYP-2 2³ adds `V=1` without invalidating the archived FYP-1 effects.
- **M3 — Selector-grammar / error-hint fix**: 127 `selector_not_found` rejections of 385 `editCode` calls (all 60 multi-line snippet selectors failed) motivate a documented selector grammar in the tool schema and actionable rejection hints, plus a dose-gated editing arm.
- **M2 — Graph-tool adoption**: `traverse_graph` adopted only 1/336 under neutral prompts; FYP-2 addresses adoption (schema-level guidance, interactive discovery loops) while keeping the neutral-prompt null honestly reported.
- **Scaled evaluation**: larger instance set with power analysis and the full `N=320` 2³ factorial with GLMM, on top of the 336-rollout `lit-4arm-v1` base.
- **CLI/MCP packaging**: exposing `search_entity` / `traverse_graph` / `readCode` / `editCode` as an MCP server / packaged CLI for external agent integration.
