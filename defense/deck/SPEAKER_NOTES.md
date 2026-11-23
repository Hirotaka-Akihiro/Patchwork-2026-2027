# Patchwork: Autonomous Structural Program Repair
## Official Executive Defense Speaker Notes & Timing Guide

- **Target Presentation Time**: Exactly 5 Minutes (~30 seconds per slide)
- **Primary Speakers**: 
  - **M. Abdullah Ali (23i-2523)**: Slides 01 – 05
  - **M. Abdullah Aamir (23i-2538)**: Slides 06 – 10
- **Lead / Technical Authority (Q&A)**: 
  - **M. Ibrahim Kiani (23i-2536)**: Docker Sandboxing, Telemetry, and GLMM/ANOVA Evaluation Lead
- **Supervisor**: Ms. Saira Qamar
- **Declared Stream**: Stream A (Research-Derived) · Operable System

---

### The Opening Hook Options (Slide 01)

#### Option 1: The Vibecoding Reality (RECOMMENDED — Visceral & Relatable)
> *"Respected committee members: anyone who has used an AI coding agent has watched it fail in real time. It floods context with thousand-line grep searches, breaks files with 'patch failed to apply', and apologizes while burning your tokens in blind test loops.*  
> 
> *Treating code like plain text breaks down in real repositories. Over the last three years, researchers proposed three isolated structural fixes: code knowledge graphs, lossless CST surgery, and traceback repair. Yet every published paper evaluated their fix in a vacuum.*  
> 
> *I am Abdullah Ali, presenting with Abdullah Aamir and Ibrahim Kiani. We propose Patchwork: a research platform connecting M1 through M5 to conduct the first controlled 2³ factorial study on SWE-bench Pro, backed by a working proof-of-concept that we will demonstrate live today."*

#### Option 2: The Vacuum Paradox (Pure R&D Focus)
> *"Respected committee: every major breakthrough in AI software engineering over the last three years has been evaluated in a vacuum. The paper that built code graphs tested them with crude text diffs. The paper that built CST surgery tested it with flat keyword grep. And the paper that built trace repair tested it with naive grep.*  
> 
> *No study has ever connected all three tools into a single pipeline under a matched budget. We literally do not know whether they compose additively, overlap redundantly, or compete for limited context. I am Abdullah Ali, presenting with Abdullah Aamir and Ibrahim Kiani. We propose Patchwork to resolve that exact question."*

---

### Slide-by-Slide Lethal Script (~30s per slide)

```
================================================================================
SLIDE 01 · SYSTEM OBJECTIVES & CONTRIBUTION
Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead
Target Time: [0:00 – 0:35] (Word Count: ~82 words)
================================================================================
```
> *"Respected committee members: anyone who has used an AI coding agent has watched it fail in real time. It floods context with thousand-line grep searches, breaks files with 'patch failed to apply', and apologizes while burning your tokens in blind test loops.*  
> 
> *Treating code like plain text breaks down in real repositories. Over the last three years, researchers proposed three isolated structural fixes: code knowledge graphs, lossless CST surgery, and traceback repair. Yet every published paper evaluated their fix in a vacuum.*  
> 
> *I am Abdullah Ali, presenting with Abdullah Aamir and Ibrahim Kiani. We propose Patchwork: a research platform connecting M1 through M5 to conduct the first controlled 2³ factorial study on SWE-bench Pro, backed by a working proof-of-concept that we will demonstrate live today."*

```
================================================================================
SLIDE 02 · THE MULTI-FILE FAILURE BARRIER
Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead
Target Time: [0:35 – 1:05] (Word Count: ~78 words)
================================================================================
```
> *"Here is the empirical reality of those failures. In large codebases, flat keyword grep floods the context with thousands of irrelevant lines — in our motivating case study, fourteen hundred matches across thirty-eight files with over ninety-nine percent noise.*  
> 
> *In our own measured POC on requests, flat grep produced ninety-six percent false-positive noise across twenty-five files. Then, prior literature from CodeStruct — published at ACL 2026 — measured tool-error reductions of seventy-six to eighty-eight percent on capable models, and drove the empty-patch rate from forty-six point six percent down to seven point two percent. And TraceCoder showed that blind test reruns burn context on random edits.*  
> 
> *Each failure was studied in isolation. At Final-1, we establish the true empirical naive baseline on SWE-bench Pro and measure the joint lift of all three."*

```
================================================================================
SLIDE 03 · LITERATURE LANDSCAPE & THE GAP
Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead
Target Time: [1:05 – 1:35] (Word Count: ~72 words)
================================================================================
```
> *"The research community recognized these individual bottlenecks. One team built code knowledge graphs for retrieval. Another built lossless Concrete Syntax Tree surgery. A third fed test execution traces back to the model.*  
> 
> *However, every prior milestone was evaluated in complete isolation, keeping all other pipeline stages naive. No one has measured whether these tools compound constructively or compete for the same token budget. That engineering and empirical gap is where Patchwork begins."*

```
================================================================================
SLIDE 04 · FOUNDATIONAL RESEARCH PILLARS
Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead
Target Time: [1:35 – 2:05] (Word Count: ~67 words)
================================================================================
```
> *"Patchwork unites four foundational pillars into a cohesive platform. First, RepoGraph: extracting an AST property graph and using Personalized PageRank to prune repository symbols down to a compact, top-fifteen subgraph under 3.5K tokens.*  
> 
> *Second, CodeStruct and LibCST: performing lossless Concrete Syntax Tree, or CST, surgery. Unlike standard ASTs which discard whitespace and comments, LibCST preserves original formatting while an in-memory compile gate validates syntax before writing to disk. Third, TraceCoder: mapping pytest exception frames straight to failing AST nodes. And fourth, Montgomery and Kitchenham's factorial experimental design to systematically isolate main and interaction effects."*

```
================================================================================
SLIDE 05 · COMPLEX COMPUTING PROBLEM FORMULATION
Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead
Target Time: [2:05 – 2:35] (Word Count: ~76 words)
================================================================================
```
> *"Why is this a complex computing challenge? Because in autonomous repair, you cannot just throw more tools at the model. Under a fixed context budget, graph retrieval and error logs compete directly for memory with the model's reasoning space.*  
> 
> *This creates a non-linear optimization problem across eight system configurations. We formulate a pre-registered hypothesis to prove whether combining structural search, surgery, and repair achieves true super-additive synergy.*  
> 
> **[Handoff]:** *I now hand over to Abdullah Aamir to present Patchwork's architecture and working implementation."*

```
================================================================================
SLIDE 06 · MODULAR ARCHITECTURE & OBJECTIVES
Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead
Target Time: [2:35 – 3:05] (Word Count: ~77 words)
================================================================================
```
> *"Thank you, Ali. Patchwork operates as a two-tier autonomous repair engine. When a defect report arrives, Tier One parses the repository into an AST property graph, extracts the relevant code subgraph, and generates a syntax-validated CST edit.*  
> 
> *Tier Two then verifies the patch inside an isolated Docker sandbox. If tests fail, the traceback loops directly back to the policy for targeted re-synthesis. Our evaluation design benchmarks this complete pipeline across forty stratified SWE-bench Pro defects with three hundred and twenty total rollouts across all eight arms."*

```
================================================================================
SLIDE 07 · EMPIRICAL FEASIBILITY EVIDENCE
Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead
Target Time: [3:05 – 3:35] (Word Count: ~70 words)
================================================================================
```
> *"Our core architectural feasibility is already verified by our committed proof-of-concept. Testing on Python's requests library, our Tree-sitter engine parsed seven hundred and eighty-seven functions in a tenth of a second.*  
> 
> *Personalized PageRank successfully localized the true bug to the top ranks, and our compile gate rejected ten out of ten malformed syntax edits before disk write. We will demonstrate this live right after the slides on our local server."*

```
================================================================================
SLIDE 08 · FACTORIAL EVALUATION & GOVERNANCE
Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead
Target Time: [3:35 – 4:05] (Word Count: ~72 words)
================================================================================
```
> *"Our evaluation methodology enforces strict scientific rigor. We benchmark forty stratified issues across all eight factorial configurations under identical 245K context and 45-minute timeout parity.*  
> 
> *Under FAST Section 14 guidelines, our local LLM is strictly classified as Core-Assist. If you swap Qwen for Llama or DeepSeek, Patchwork's core contribution—our structural graph pipeline, CST compile gate, traceback repair, and factorial framework—remains one hundred percent intact."*

```
================================================================================
SLIDE 09 · WORK DIVISION & DELIVERABLES
Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead
Target Time: [4:05 – 4:35] (Word Count: ~68 words)
================================================================================
```
> *"Our project assigns clear individual ownership. Ali owns graph extraction and PageRank search. I own LibCST concrete syntax tree surgery and compile gates. Ibrahim Kiani leads Docker sandboxing, telemetry logging, and statistical modeling.*  
> 
> *Our Mid-1 deliverable is already verified by our working proof-of-concept. Mid-2 delivers the automated Docker harness, and our Final Defense provides the complete 320-run benchmark package and open-source CLI release."*

```
================================================================================
SLIDE 10 · ETHICS, GREEN AI & PRODUCT CLOSING
Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead
Target Time: [4:35 – 5:05] (Word Count: ~75 words)
================================================================================
```
> *"Finally, real-world accessibility and green AI. While proprietary agents require thousands of dollars in cloud API credits, Patchwork runs completely on a single desktop GPU at zero marginal cost, drawing less power than a desktop workstation.*  
> 
> *We maximize hardware efficiency with less than half a gigabyte of free memory under full load. Patchwork delivers an operable, privacy-preserving repair platform for developers and researchers. Respected committee, this concludes our slide presentation, and we now invite you to our live demonstration of the working proof-of-concept on localhost:8000."*

---

### Delivery Guidelines & Stage Presence

1. **Do NOT Read the Slides**: The slides contain the formal mathematical definitions, tables, and telemetry for the panel to read. Your job is to deliver the plain-English intuition and engineering narrative.
2. **Strict Time Discipline**: At 30–35 seconds per slide, you will complete the presentation in 5 minutes flat. FYP panels appreciate conciseness over rambling.
3. **Seamless Handoff at Slide 5**: Abdullah Ali introduces the problem and theory, then delivers the handoff: *"I now hand over to Abdullah Aamir to present Patchwork's architecture and working implementation."* Aamir steps in seamlessly on Slide 6 without missing a beat.
4. **Q&A Division of Labor**:
   - **Theoretical / ML / Math Questions**: M. Abdullah Ali & M. Ibrahim Kiani.
   - **Architecture / Code / AST / LibCST / Compilers**: M. Abdullah Aamir.
   - **Docker / Security / SQLite / Systems / ANOVA**: M. Ibrahim Kiani.
