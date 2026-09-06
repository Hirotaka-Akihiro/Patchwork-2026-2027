# FYP Proposal Defense: Speaker Script & Timing Guide (7–10 Minutes)
### *Patchwork: Controlled Factorial Study of Structural Retrieval, Editing & Repair in LLM Coding Agents*
**Date:** September 1, 2026  
**Audience:** Multidisciplinary Faculty Committee (Data Science, AI, Computer Science, Software Engineering)  
**Total Target Time:** **8 Minutes 30 Seconds** (Buffer: 1m 30s within the 7–10 minute hard window)  
**Team Members:**  
1. **Speaker 1:** M. Abdullah Ali (23i-2523) — *System & Problem Lead* (Slides 1–3, ~2m 30s)  
2. **Speaker 2:** M. Abdullah Aamir (23i-2538) — *Methodology & Architecture Lead* (Slides 4–6, ~3m 00s)  
3. **Speaker 3:** M. Ibrahim Kiani (23i-2536) — *Empirical & Evaluation Lead* (Slides 7–10, ~3m 00s)  

Followed by: **7–10 Minute Multidisciplinary Q&A Defense**

---

## Master Timing Overview

| Slide # | Slide Title | Speaker | Allocated Time | Cumulative Time | Visual / Animation Cue |
|---|---|---|---|---|---|
| **01** | Title & One-Line Problem | M. Abdullah Ali | 0:45 | 0:45 | Title card, team badges, one-line problem callout |
| **02** | Problem & Users | M. Abdullah Ali | 1:00 | 1:45 | Grep explosion vs context saturation graphic |
| **03** | Existing Solutions & Real Gap | M. Abdullah Ali | 0:45 | 2:30 | Prior art landscape matrix & isolated silo callouts |
| *Handoff* | *Transition to Speaker 2* | *Ali $\to$ Aamir* | 0:05 | 2:35 | *Verbal pass: "Now Abdullah Aamir will walk through the R&D and architecture."* |
| **04** | R&D & Systematic Literature Review | M. Abdullah Aamir | 0:55 | 3:30 | 4 pillars literature timeline (TSE, TOSEM, ICSE, ICLR) |
| **05** | Complex Computing Challenge | M. Abdullah Aamir | 1:00 | 4:30 | Factorial cube ($2^3=8$) & non-linear interaction proof |
| **06** | Proposed Solution & Contribution | M. Abdullah Aamir | 1:00 | 5:30 | M1–M5 modular architecture animated flow & toggle conduits |
| *Handoff* | *Transition to Speaker 3* | *Aamir $\to$ Ibrahim* | 0:05 | 5:35 | *Verbal pass: "Ibrahim will present our POC feasibility and empirical plan."* |
| **07** | POC-Lite / Feasibility Evidence | M. Ibrahim Kiani | 1:00 | 6:35 | Working tree-sitter AST parse, PageRank subgraph, LibCST gate |
| **08** | Evaluation Plan & Risks | M. Ibrahim Kiani | 0:55 | 7:30 | GLMM + 3-way ANOVA, $N=320$ SWE-bench Pro rollouts, risk matrix |
| **09** | Work Division & Iteration Plan | M. Ibrahim Kiani | 0:35 | 8:05 | 3-member RACI matrix & Mid-1 / Mid-2 / Final delivery milestones |
| **10** | DEI, Ethics & Legal Statement | M. Ibrahim Kiani | 0:25 | 8:30 | Open science, $0 local compute energy efficiency, copyleft compliance |
| **Q&A** | Multidisciplinary Panel Defense | All 3 Members | 7:00–10:00 | 15:30–18:30 | Mapped faculty defense protocol (DS, AI, CS, SE) |

---

## Word-for-Word Speaker Script & Stage Directions

### SECTION 1: PROBLEM, LANDSCAPE & GAP
**Speaker 1: M. Abdullah Ali (23i-2523)**  
*Total Section Time: 2m 30s (0:00 – 2:30)*

#### Slide 1: Title and One-Line Problem (0:00 – 0:45)
- **Visual:** Clean slide with bold title: *Patchwork: Controlled Factorial Study of Structural Retrieval, Editing & Repair in LLM Coding Agents*. Supervisor: Ms. Saira Qamar. Department of Data Science & AI, FAST-NUCES.
- **Spoken Script:**
  > *"Respected members of the FYP Committee, good morning. I am Muhammad Abdullah Ali, and alongside my team members Muhammad Abdullah Aamir and Muhammad Ibrahim Kiani, under the supervision of Ms. Saira Qamar, we present **Patchwork**.*
  >
  > *Our one-line problem statement is simple yet critical: **Current LLM coding agents fail on real-world repositories because they rely on naive text search and unstructured string edits, while recent structural upgrades have only ever been evaluated in isolation—leaving their combined synergies, conflicts, and resource competition completely unmeasured.***
  >
  > *Patchwork delivers the first unified, budget-controlled $2^3$ factorial study to rigorously measure how structural retrieval, AST editing, and execution-guided repair interact inside an autonomous coding agent."*

#### Slide 2: Problem and Users (0:45 – 1:45)
- **Visual:** Split graphic: Left shows developer workflow & naive agent failure; Right shows the 3 failure modes: (1) Grep recall explosion, (2) Fuzzy patch corruption, (3) Blind retry loops.
- **Spoken Script:**
  > *"Who has this problem? Software engineering teams and autonomous development platforms attempting to use LLMs on multi-thousand-line repositories. On SWE-bench, naive agents resolve less than 20% of realistic issues.*
  >
  > *Let us look at why this happens across three catastrophic failure modes:*
  > 1. *First, **Retrieval:** Naive agents use grep or embeddings. A search for a helper function returns 140 matches across 40 files—flooding the context window with 99% irrelevant noise and causing 'Lost in the Middle' attention failure.*
  > 2. *Second, **Editing:** Agents propose unified diffs or string replacements. A single indentation shift or repeated code block causes patch rejection, or worse, silent syntax errors.*
  > 3. *Third, **Repair:** When a unit test fails, naive agents simply re-dump the entire problem and guess again, burning tokens without localizing where the failure occurred.*
  >
  > *This matters because solving repository-scale bugs autonomously requires structured precision, not raw stochastic guessing."*

#### Slide 3: Existing Solutions & Prior FYP Comparison (1:45 – 2:30)
- **Visual:** 4-column comparison matrix comparing SWE-agent, RepoGraph, CodeStruct, TraceCoder, and Patchwork across: Retrieval (Graph vs Grep), Editing (AST vs Diff), Repair (Trace vs Re-run), and Factorial Control (Yes/No).
- **Spoken Script:**
  > *"State-of-the-art research recognized these individual bottlenecks. RepoGraph at ICLR 2025 introduced knowledge graph retrieval. CodeStruct at ACL 2026 introduced AST-level node editing. TraceCoder at ICSE 2026 introduced traceback-directed repair.*
  >
  > *However, look at the comparison matrix on screen. Every single prior work evaluated its upgrade in total isolation against a naive baseline for the other two stages!*
  > - *RepoGraph tested graph retrieval, but used naive diffs and no trace repair.*
  > - *CodeStruct tested AST surgery, but used naive grep retrieval.*
  > - *TraceCoder tested trace repair, but used naive grep and diffs.*
  >
  > *No prior FYP or published study has ever evaluated them together under matched conditions. We have no scientific evidence whether these three modules compound constructively or whether they compete for the token budget. This is the exact gap Patchwork resolves.*
  >
  > *I will now hand over to Abdullah Aamir to present our R&D review and system architecture."*

---

### SECTION 2: R&D, COMPUTING CHALLENGE & ARCHITECTURE
**Speaker 2: M. Abdullah Aamir (23i-2538)**  
*Total Section Time: 3m 00s (2:30 – 5:30)*

#### Slide 4: R&D / Recent Technical Work (2:30 – 3:25)
- **Visual:** Timeline & Taxonomy of Q1 Journal / Tier-1 Conference literature (IEEE TSE, ACM TOSEM, ICSE, ICLR, NeurIPS 2023–2026).
- **Spoken Script:**
  > *"Thank you, Ali. To ground Patchwork in peer-reviewed scientific rigor, we conducted a systematic literature review as of September 2026 across top Q1 software engineering journals and tier-1 AI conferences.*
  >
  > *We synthesized four foundational pillars:*
  > 1. *In **Structural Retrieval**, works like Aider's repo-map and RepoGraph demonstrated that personalized PageRank over symbol dependency graphs elevates retrieval precision by over 30% relative to lexical search.*
  > 2. *In **Structured Editing**, LibCST and CodeStruct proved that concrete syntax tree surgery guarantees lossless round-trip formatting while enforcing strict syntactic validity before patch emission.*
  > 3. *In **Execution Repair**, InterCode and TraceCoder proved that mapping runtime exception stack frames directly back to call-graph nodes isolates the fault region far better than whole-episode linguistic reflections.*
  > 4. *In **Empirical Methodology**, Kitchenham's guidelines in IEEE TSE and Montgomery's factorial experimental design define how multi-factor interactions must be controlled.*
  >
  > *Our critical takeaway: While individual components are proven, the software engineering literature lacks an empirical factorial study that isolates their multi-factor interaction terms."*

#### Slide 5: Complex Computing Challenge (3:25 – 4:25)
- **Visual:** 3D Factorial Cube ($2^3 = 8$ configurations) with ANOVA interaction equations and token-budget constraint curve.
- **Spoken Script:**
  > *"Why is this a Complex Computing Problem and not a standard software course project?*
  >
  > *First, **Non-Linear Multi-Module Interactions:** When you combine structural retrieval with AST editing, do they act synergistically, or does structural retrieval already constrain the search space so tightly that AST editing provides zero marginal benefit? Or worse: do their combined token footprints crowd out the context window, degrading execution repair? Standard engineering cannot answer this; it requires formal $2^3$ factorial experimental design analyzed via 3-way ANOVA and Generalized Linear Mixed Models.*
  >
  > *Second, **Algorithmic & Systems Overhead:** Constructing an AST property graph over hundreds of thousands of lines of code with tree-sitter requires strict $O(N)$ linear complexity and memory-mapped sparse caching to execute queries in under 15 milliseconds.*
  >
  > *Third, **Token Budget & Determinism:** Operating with a 245K context on a local Qwen3.8-27B backbone with KVarN quantization requires rigorous budgeting so that all 8 arms compete under identical token and inference constraints at zero marginal cloud API cost."*

#### Slide 6: Proposed Solution and Contribution (4:25 – 5:30)
- **Visual:** Architectural pipeline diagram: SWE-bench Issue $\to$ M1/M2 Retrieval Conduit $\to$ Local 27B Policy $\to$ M3 Editing Conduit $\to$ Docker Sandbox $\to$ M4 Repair Loop $\to$ M5 Factorial Orchestrator.
- **Spoken Script:**
  > *"Our proposed solution is Patchwork: a unified, budget-controlled autonomous coding agent architecture organized into five modular subsystems:*
  > - ***M1 & M2 (The Map-Maker):** Extracts concrete ASTs via tree-sitter, constructs a directed property graph of call and reference edges, and executes Personalized PageRank to inject top-k relevant subgraphs.*
  > - ***M3 (The Scalpel):** Employs LibCST for node-level AST transformations, guarded by an immediate compile-check gate and a resilient two-tier error-traceback fallback.*
  > - ***M4 (The Mechanic):** Parses Docker container pytest tracebacks, maps exception frames directly to graph nodes, and re-injects localized fault context.*
  > - ***M5 (The Factorial Harness):** An automated execution engine and MCP server that independently toggles M1, M3, and M4 across all 8 permutations.*
  >
  > *Our core academic contribution is two-fold: First, the first matched reimplementation of all three techniques in a single harness; Second, the definitive empirical interaction dataset and statistical ANOVA on SWE-bench Pro.*
  >
  > *I now pass to Ibrahim Kiani for our feasibility evidence, evaluation plan, and execution milestones."*

---

### SECTION 3: POC-LITE, EVALUATION, WORK PLAN & ETHICS
**Speaker 3: M. Ibrahim Kiani (23i-2536)**  
*Total Section Time: 3m 00s (5:30 – 8:30)*

#### Slide 7: POC-Lite / Feasibility Evidence (5:30 – 6:30)
- **Visual:** 3-panel verification evidence: (1) Tree-sitter AST extraction terminal output, (2) Subgraph PageRank visualization, (3) AST compile-gate check on the mutation sample; Docker sandbox bench honestly queued.
- **Spoken Script:**
  > *"Thank you, Aamir. Feasibility is demonstrated by a committed, reproducible POC — a three-issue retrieval risk-experiment on a vendored psf/requests snapshot:*
  > 1. *First, our **tree-sitter AST parser** extracts 787 function and class nodes with 864 call edges in about 0.1 seconds.*
  > 2. *Second, our **Personalized PageRank engine** ranks the verified fix at number 1, 4 and 8 of 787 across the three real issues — about 5 milliseconds per query at steady state, versus 4-to-7 percent file precision from naive grep.*
  > 3. *Third, our **AST compile gate** rejected ten out of ten deterministic malformed mutations and accepted the original source.*
  > 4. *Fourth, the **Docker sandbox bench** is honestly queued — the CLI is present but the daemon was not exercised in the POC window, so we claim no number there.*
  >
  > *Every figure on this slide is reproduced by running python benchmark.py on the committed artifacts, and the same pipeline runs live in our browser demo. The full 320-rollout sweep remains our pre-registered next milestone."*

#### Slide 8: Evaluation Plan and Risks (6:30 – 7:25)
- **Visual:** Evaluation design: 40 SWE-bench Pro tasks $\times$ 8 configs = 320 rollouts. Primary metric: GLMM Logit Pass@1. Secondary: Token & Execution Latency ANOVA. Risk & GenAI boundary matrix.
- **Spoken Script:**
  > *"Our evaluation methodology is designed to meet Q1 empirical standards:*
  > - *We benchmark on **SWE-bench Pro**, featuring 731 authentic GitHub issues across 11 repositories. Unlike older sets, Pro uses copyleft-clean code with zero pretraining contamination.*
  > - *We execute a stratified sample of $N=40$ issues across 8 factorial configurations, yielding **320 complete rollouts**.*
  > - *For statistical rigor, we address the binary Pass@1 distribution via **Generalized Linear Mixed Models** with repository random intercepts, while applying **3-way ANOVA** to continuous token and test-cycle efficiency metrics.*
  >
  > *Our risk mitigations are fully staged: LLM stochasticity is mitigated through frozen temperature ($\tau=0.2$) and fixed random seeds; long-running tests are protected by 60-second Docker watchdogs; and our GenAI boundary is transparent—LLMs generate candidate edits, while AST verification and test execution are 100% deterministic code."*

#### Slide 9: Work Division and Iteration Plan (7:25 – 8:05)
- **Visual:** Team RACI breakdown across the 3 members and Gantt milestone timeline (Mid-1, Mid-2, Final Defense).
- **Spoken Script:**
  > *"Our work division is balanced across 3 core roles aligned with our modular architecture:*
  > - *Muhammad Abdullah Ali leads **M1–M2 Retrieval, Graph Construction & PageRank**.*
  > - *Muhammad Abdullah Aamir leads **M3 AST Editing, LibCST Transformations & Compile Gates**.*
  > - *Muhammad Ibrahim Kiani leads **M4 Trace Repair, Docker Sandboxing & M5 Factorial Orchestration**.*
  >
  > *Our iteration timeline spans three milestones:*
  > - *By **Mid-1 (October 2026):** Completion of M1, M2, and M3 standalone pipelines and benchmark ingestion.*
  > - *By **Mid-2 (December 2026):** Full M4 trace repair loop, M5 factorial harness integration, and 8-configuration smoke runs.*
  > - *By **Final Defense (May 2027):** Execution of all 320 rollouts, statistical GLMM/ANOVA modeling, and thesis publication."*

#### Slide 10: DEI, Ethics and Legal Issues (8:05 – 8:30)
- **Visual:** Badges for Open Science, SDG 9, Green AI Energy Efficiency, and GPL License Compliance.
- **Spoken Script:**
  > *"Finally, we uphold strict ethical and legal standards:*
  > - ***Diversity, Equity & Inclusion:** By packaging Patchwork as an open-source toolchain running locally on consumer hardware at $0 inference cost, we democratize autonomous SE research for student and low-resource developers globally.*
  > - ***Environmental Ethics (Green AI):** Running quantized 27B models locally consumes less than 350 Watts—orders of magnitude greener than proprietary cloud data centers.*
  > - ***Legal Compliance:** All benchmark repositories in SWE-bench Pro are licensed under GPL/copyleft terms with verified provenance, preventing intellectual property infringement.*
  >
  > *Thank you for your time and attention. We are now ready for your questions."*

---

## Multidisciplinary Q&A Defense Quick-Reference (7–10 Minutes)

When the faculty panel questions begin, the designated speaker takes the lead while teammates provide supporting specifics:

| Faculty Domain | Primary Panel Question | Lead Responder | 15-Second Key Defense Summary |
|---|---|---|---|
| **Data Science (DS)** | *"Binary Pass@1 violates linear ANOVA assumptions; power is low on 3-way interaction."* | **M. Ibrahim Kiani** | *"We use a Binomial GLMM with logit link and repo random effects for Pass@1. Linear ANOVA is applied strictly to continuous token and test-cycle metrics. 3-way interaction is treated as an exploratory hypothesis with Clopper-Pearson 95% confidence intervals."* |
| **Artificial Intelligence (AI)** | *"Local Qwen 27B model bias; PageRank subgraphs cause 'Lost in the Middle' attention dilution."* | **M. Abdullah Ali** | *"We measure relative treatment deltas ($\Delta\text{Pass}$) under a frozen backbone, not absolute leaderboard scores. M1 strictly limits subgraphs to top-15 nodes ($<3.5\text{K}$ tokens) placed at the immediate recency boundary, avoiding attention decay."* |
| **Computer Science (CS)** | *"AST property graph construction is too slow for 500k LOC compared to ripgrep."* | **M. Abdullah Ali** | *"Tree-sitter parses in $O(N)$ linear time — measured at $0.1\text{s}$ for the 787-node requests snapshot in our committed POC, and linear scaling is the parser's structural property. Graph construction is an offline, one-time operation cached in memory; per-query PageRank takes ${\sim}5\text{ms}$ steady-state, avoiding dozens of repeated ripgrep context dumps."* |
| **Software Engineering (SE)** | *"LibCST syntax errors reject dynamic Python code that fuzzy diffs might apply."* | **M. Abdullah Aamir** | *"LibCST preserves concrete syntax losslessly and handles dynamic patterns. If an AST patch fails syntax validation, Tier 1 feeds the syntax error back to the LLM; if it fails twice, Tier 2 automatically falls back to fuzzy search/replace."* |
