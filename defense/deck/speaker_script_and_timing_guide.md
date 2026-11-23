# FYP Proposal Defense: Official Speaker Script & Timing Guide
### *Patchwork: Autonomous Structural Program Repair*

> **Notice**: This document mirrors the authoritative executive defense script located at [`presentation/SPEAKER_NOTES.md`](file:///d:/Work/Patchwork-2026-2027/presentation/SPEAKER_NOTES.md), the slide notes of [`presentation/Patchwork_Executive_Defense.pptx`](file:///d:/Work/Patchwork-2026-2027/presentation/Patchwork_Executive_Defense.pptx), and the live demo guide at [`presentation/POC_DEFENSE_DEMO_GUIDE.md`](file:///d:/Work/Patchwork-2026-2027/presentation/POC_DEFENSE_DEMO_GUIDE.md).

- **Date**: September 2026
- **Audience**: Multidisciplinary Faculty Committee (Head: Dr. Adil Majeed, Supervisor: Ms. Saira Qamar)
- **Defense Session Structure**:
  1. **Part 1: Slide Presentation (Slides 01–10)**: **5–7 Minutes** *(max 10m)*
  2. **Part 2: Live POC Demonstration**: **5–8 Minutes** *(max 10m)*
  3. **Part 3: Committee Examination & Q&A**: **10–15 Minutes**
- **Primary Speakers**:
  1. **Speaker 1**: M. Abdullah Ali (23i-2523) — *System & Problem Lead* (Slides 01–05, ~2m 30s)
  2. **Speaker 2**: M. Abdullah Aamir (23i-2538) — *Methodology & Architecture Lead* (Slides 06–10, ~2m 30s + Lead on POC Demo)
- **Technical Q&A Lead**:
  3. **M. Ibrahim Kiani (23i-2536)** — *Evaluation, Docker Sandboxing & Telemetry Lead* (Leads GLMM/ANOVA & Systems Q&A)

---

## Master Timing Overview

### Part 1: Presentation (5–7 Minutes)

| Slide # | Slide Title | Speaker | Target Time | Cumulative | Focus & Core Message |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **01** | System Objectives & Contribution | M. Abdullah Ali | 0:35 | 0:35 | Opening Hook: Vibecoding reality (*"Oops, patch failed"*); Stream A framing |
| **02** | The Multi-File Failure Barrier | M. Abdullah Ali | 0:30 | 1:05 | 1,420 grep matches, 99.3% noise, CodeStruct −76.2%→−87.8% tool-error / 46.6%→7.2% empty-patch (ACL '26), Final-1 baseline target |
| **03** | Literature Landscape & The Gap | M. Abdullah Ali | 0:30 | 1:35 | Prior tools (RepoGraph, CodeStruct, TraceCoder) evaluated in isolation; unmeasured synergy |
| **04** | Foundational Research Pillars | M. Abdullah Ali | 0:30 | 2:05 | Graph search, syntax surgery, error mapping, and $2^3$ factorial design |
| **05** | Complex Computing Challenge | M. Abdullah Ali | 0:30 | 2:35 | Fixed 245K budget parity, non-linear state space, pre-registered hypothesis ($H_0$ vs $H_1$) |
| *Handoff* | *Transition to Speaker 2* | *Ali $\to$ Aamir* | 0:05 | 2:40 | *"I now hand over to Abdullah Aamir for architecture and implementation."* |
| **06** | Modular Architecture & Objectives | M. Abdullah Aamir | 0:30 | 3:10 | Two-tier architecture: Tier 1 Forward Pipeline $\to$ Tier 2 Docker Closed-Loop |
| **07** | Empirical Feasibility Evidence | M. Abdullah Aamir | 0:30 | 3:40 | Committed POC: 787 nodes in 0.1s, true bug at #1, #4, #8, 10/10 syntax rejections |
| **08** | Factorial Evaluation & Governance | M. Abdullah Aamir | 0:30 | 4:10 | 40 issues $\times$ 8 arms = 320 rollouts, GLMM, and FAST §14 Core-Assist compliance |
| **09** | Work Division & Deliverables | M. Abdullah Aamir | 0:30 | 4:40 | Ownership (Ali: M1-M2, Aamir: M3, Kiani: M4-M5), Mid-1 verified, Mid-2, Final-2 |
| **10** | Ethics, Green AI & Closing | M. Abdullah Aamir | 0:30 | 5:10 | $0 cost on single RTX 3090, <0.5GB free VRAM, <350W TDP, grand closing |

### Part 2: Live POC Demonstration (5–8 Minutes)
*Detailed walkthrough in [`presentation/POC_DEFENSE_DEMO_GUIDE.md`](file:///d:/Work/Patchwork-2026-2027/presentation/POC_DEFENSE_DEMO_GUIDE.md)*
- **Step 1 (1:00m)**: Setup & Tree-sitter graph overview (787 AST nodes, 864 edges in 0.096s).
- **Step 2 (2:30m)**: Issue #6628 run — grep noise (4% precision) vs. PageRank rank #1 (`JSONDecodeError.__reduce__`).
- **Step 3 (1:30m)**: Issue #3772 (#8) and #1084 (#4) multi-issue robustness.
- **Step 4 (1:30m)**: Roadmap Preview — M3 LibCST compile gate (10/10 rejections) & M4 traceback repair loop.
- **Step 5 (0:30m)**: Reproducibility verification (`python benchmark.py`) and handoff to Q&A.

### Part 3: Committee Examination & Q&A (10–15 Minutes)
- All 3 members defend their respective domains per [`presentation/PANEL_DEFENSE_ANALYSIS.md`](file:///d:/Work/Patchwork-2026-2027/presentation/PANEL_DEFENSE_ANALYSIS.md).
- Head Panelist: Dr. Adil Majeed; Supervisor: Ms. Saira Qamar.

---

## Word-for-Word Speaker Scripts

### Slide 01 · System Objectives & Contribution
*Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead [0:00 – 0:35]*

> **[THE HOOK — VIBECODING REALITY]**  
> *"Respected committee members: anyone who has used an AI coding agent has watched it fail in real time. It floods context with thousand-line grep searches, breaks files with 'patch failed to apply', and apologizes while burning your tokens in blind test loops.*  
> 
> *Treating code like plain text breaks down in real repositories. Over the last three years, researchers proposed three isolated structural fixes: code knowledge graphs, lossless CST surgery, and traceback repair. Yet every published paper evaluated their fix in a vacuum.*  
> 
> *I am Abdullah Ali, presenting with Abdullah Aamir and Ibrahim Kiani. We propose Patchwork: a research platform connecting M1 through M5 to conduct the first controlled 2³ factorial study on SWE-bench Pro, backed by a working proof-of-concept that we will demonstrate live today."*

---

### Slide 02 · The Multi-File Failure Barrier
*Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead [0:35 – 1:05]*

> *"Here is the empirical reality of those failures. In large codebases, flat keyword grep floods the context with thousands of irrelevant lines — in our motivating case study, fourteen hundred matches across thirty-eight files with over ninety-nine percent noise.*  
> 
> *In our own measured POC on requests, flat grep produced ninety-six percent false-positive noise across twenty-five files. Then, prior literature from CodeStruct — published at ACL 2026 — measured tool-error reductions of seventy-six to eighty-eight percent on capable models, and drove the empty-patch rate from forty-six point six percent down to seven point two percent. And TraceCoder showed that blind test reruns burn context on random edits.*  
> 
> *Each failure was studied in isolation. At Final-1, we establish the true empirical naive baseline on SWE-bench Pro and measure the joint lift of all three."*

---

### Slide 03 · Literature Landscape & The Gap
*Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead [1:05 – 1:35]*

> *"The research community recognized these individual bottlenecks. One team built code knowledge graphs for retrieval. Another built lossless Concrete Syntax Tree surgery. A third fed test execution traces back to the model.*  
> 
> *However, every prior milestone was evaluated in complete isolation, keeping all other pipeline stages naive. No one has measured whether these tools compound constructively or compete for the same token budget. That engineering and empirical gap is where Patchwork begins."*

---

### Slide 04 · Foundational Research Pillars
*Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead [1:35 – 2:05]*

> *"Patchwork unites four foundational pillars into a cohesive platform. First, RepoGraph: extracting an AST property graph and using Personalized PageRank to prune repository symbols down to a compact, top-fifteen subgraph under 3.5K tokens.*  
> 
> *Second, CodeStruct and LibCST: performing lossless Concrete Syntax Tree, or CST, surgery. Unlike standard ASTs which discard whitespace and comments, LibCST preserves original formatting while an in-memory compile gate validates syntax before writing to disk. Third, TraceCoder: mapping pytest exception frames straight to failing AST nodes. And fourth, Montgomery and Kitchenham's factorial experimental design to systematically isolate main and interaction effects."*

---

### Slide 05 · Complex Computing Problem Formulation
*Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead [2:05 – 2:35]*

> *"Why is this a complex computing challenge? Because in autonomous repair, you cannot just throw more tools at the model. Under a fixed context budget, graph retrieval and error logs compete directly for memory with the model's reasoning space.*  
> 
> *This creates a non-linear optimization problem across eight system configurations. We formulate a pre-registered hypothesis to prove whether combining structural search, surgery, and repair achieves true super-additive synergy.*  
> 
> **[Handoff]:** *I now hand over to Abdullah Aamir to present Patchwork's architecture and working implementation."*

---

### Slide 06 · Modular Architecture & Objectives
*Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [2:35 – 3:05]*

> *"Thank you, Ali. Patchwork operates as a two-tier autonomous repair engine. When a defect report arrives, Tier One parses the repository into an AST property graph, extracts the relevant code subgraph, and generates a syntax-validated CST edit.*  
> 
> *Tier Two then verifies the patch inside an isolated Docker sandbox. If tests fail, the traceback loops directly back to the policy for targeted re-synthesis. Our evaluation design benchmarks this complete pipeline across forty stratified SWE-bench Pro defects with three hundred and twenty total rollouts across all eight arms."*

---

### Slide 07 · Empirical Feasibility Evidence
*Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [3:05 – 3:35]*

> *"Our core architectural feasibility is already verified by our committed proof-of-concept. Testing on Python's requests library, our Tree-sitter engine parsed seven hundred and eighty-seven functions in a tenth of a second.*  
> 
> *Personalized PageRank successfully localized the true bug to the top ranks, and our compile gate rejected ten out of ten malformed syntax edits before disk write. We will demonstrate this live right after the slides on our local server."*

---

### Slide 08 · Factorial Evaluation & Governance
*Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [3:35 – 4:05]*

> *"Our evaluation methodology enforces strict scientific rigor. We benchmark forty stratified issues across all eight factorial configurations under identical 245K context and 45-minute timeout parity.*  
> 
> *Under FAST Section 14 guidelines, our local LLM is strictly classified as Core-Assist. If you swap Qwen for Llama or DeepSeek, Patchwork's core contribution—our structural graph pipeline, CST compile gate, traceback repair, and factorial framework—remains one hundred percent intact."*

---

### Slide 09 · Work Division & Deliverables
*Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [4:05 – 4:35]*

> *"Our project assigns clear individual ownership. Ali owns graph extraction and PageRank search. I own LibCST concrete syntax tree surgery and compile gates. Ibrahim Kiani leads Docker sandboxing, telemetry logging, and statistical modeling.*  
> 
> *Our Mid-1 deliverable is already verified by our working proof-of-concept. Mid-2 delivers the automated Docker harness, and our Final Defense provides the complete 320-run benchmark package and open-source CLI release."*

---

### Slide 10 · Ethics, Green AI & Product Closing
*Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [4:35 – 5:05]*

> *"Finally, real-world accessibility and green AI. While proprietary agents require thousands of dollars in cloud API credits, Patchwork runs completely on a single desktop GPU at zero marginal cost, drawing less power than a desktop workstation.*  
> 
> *We maximize hardware efficiency with less than half a gigabyte of free memory under full load. Patchwork delivers an operable, privacy-preserving repair platform for developers and researchers. Respected committee, this concludes our slide presentation, and we now invite you to our live demonstration of the working proof-of-concept on localhost:8000."*

---

## Detailed Defense Manual

For full panel profiles (Dr. Adil Majeed, Dr. Usman Habib, Dr. Naveed Ahmad, Ms. Bushra Fatima Tariq, Ms. Sana Razzaq, Ms. Saira Qamar, Mr. Junaid Ali Khan, Ms. Daniya Jadoon, Mr. Abdullah Bin Zahid, Mr. Ali Umer, Ms. Gul E Zahra) and the top trap questions with model answers, see [`presentation/PANEL_DEFENSE_ANALYSIS.md`](file:///d:/Work/Patchwork-2026-2027/presentation/PANEL_DEFENSE_ANALYSIS.md).
