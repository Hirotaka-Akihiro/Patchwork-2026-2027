# Patchwork — Committee Feedback Action Register (Form 10)

| | |
|---|---|
| **Form** | Form 10 — Panel Action Register (FYP Handbook 2026, "Auxiliary Forms 10–13") |
| **Version** | 1.0 |
| **Date** | 2026-10-11 |
| **Defense held** | 2026-09-26 |
| **Committee evaluation** | Received; score 23.5/30 |

This register records the feedback of the proposal-defense evaluation committee
on Patchwork. The defense was held on 2026-09-26 and the committee's written
evaluation (score 23.5/30) contained exactly three comments, paraphrased
below. The register tracks each comment, the action taken, its status, and the
evidence that closes it.

## Register

| ID | Committee comment (paraphrase) | Action taken | Status | Evidence |
|---|---|---|---|---|
| **P1** | Evaluation and management of paid benchmark tools / tooling costs. | Clarified licensing and cost of every benchmark tool: zero paid commercial APIs or tools appear anywhere in the pipeline; benchmarks and tooling are open source (SWE-bench / SWE-bench Pro public split). The evaluation harness runs locally, and for repair-level rollouts a locally served LLM will be used to benchmark. | **Closed** | `docs/mid1/form13-disclosure.md` (full tool disclosure, zero paid entries); `docs/mid1/dependency-register.md` (all-OSS register); report chapter 8 (tool / risk disclosure). |
| **P2** | How the system's accuracy will be evaluated — the research contribution is the evaluation harness/tooling, not a trained model, so the evaluation methodology and accuracy metrics must be explicit. | Adopted a model-agnostic harness framing. Retrieval-level evaluation was pre-registered and executed: the confirmatory held-out run on 79 SWE-bench Pro `qutebrowser` instances gives file@1 0.4177 [0.3165, 0.5190] and file@10 0.7848 [0.6962, 0.8734], both above their analytical random-selection baselines. The repair-level statistical protocol (Binomial GLMM for binary resolution; three-way ANOVA for resource consumption) is scheduled as the M5 pre-registration (internal decision, `[SDS-DECISION-F4]`). | **Retrieval protocol executed; repair-level protocol scheduled for M5** | `docs/eval/preregistration-swebench-pro.md`; `docs/eval/swebench-pro-results.md`; `srs.md` NFR-5; report chapter 8 (test plan). |
| **P3** | Comparison against existing applications, techniques, and models. | Fixed the comparative design: a naive agent baseline (SWE-agent) plus three structural techniques from the recent literature (RepoGraph, CodeStruct, TraceCoder), combined in a $2^3$ factorial ablation that isolates individual and interaction effects; the retrieval-level comparative landscape is established in the literature chapter. | **Carried to M5** (arms and levels to be fixed in the M5 pre-registration before execution) | Report chapter 2 (comparative sections); chapter 5 (design decisions); chapter 10 (M5 experimental plan). |

This register records the committee's feedback only.
