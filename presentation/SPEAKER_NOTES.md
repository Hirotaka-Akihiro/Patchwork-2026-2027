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

#### Option 1: The "Code is Not Text" Axiom (RECOMMENDED — Best for Academic CS Panel)
> *"Respected committee members: in computer science, code has never been plain text. Code is an Abstract Syntax Tree—a directed graph of functions, scopes, and execution traces.*  
> 
> *Yet today, even frontier coding agents are forced to search repositories with raw keyword grep and edit files with brittle line diffs. You can give an LLM a million tokens of context, but if you treat code like an unstructured novel, you blind the model—causing naive agents to fail on over eighty percent of real-world defects on SWE-bench Pro.*  
> 
> *I am Abdullah Ali, presenting alongside Abdullah Aamir. We built Patchwork: an autonomous structural program repair engine that equips coding agents with code-graph vision, compile-checked syntax surgery, and closed-loop Docker execution—delivered as an operable developer tool backed by the first controlled factorial benchmark."*

#### Option 2: The Million-Token Mirage (Empirical & Direct)
> *"Respected committee: we now have AI models with million-token context windows. Yet on real-world multi-file benchmarks like SWE-bench Pro, naive agents still fail to resolve over eighty percent of defects. Why? Because more raw text does not solve complex bugs. Dumping entire repositories into context triggers attention collapse.*  
> 
> *The bottleneck is structural: standard scaffolding treats code like an unstructured document, drowning the model in noisy text and broken diffs. I am Abdullah Ali, presenting with Abdullah Aamir. We built Patchwork: an autonomous structural repair agent and installable CLI engine that replaces flat text guessing with AST knowledge graphs, lossless syntax editing, and closed-loop Docker repair."*

#### Option 3: The Surgeon & Butter Knife Analogy (Visual & Memorable)
> *"Respected committee: asking an AI to fix a multi-file software defect using flat text grep and string diffs is like asking a surgeon to operate with a butter knife while blindfolded. On SWE-bench Pro, naive agents fail over eighty percent of the time not from a lack of intelligence, but from broken tools.*  
> 
> *I am Abdullah Ali, presenting alongside Abdullah Aamir. We built Patchwork: an autonomous structural program repair engine that gives coding agents an AST scalpel and code-graph vision, backed by the first budget-controlled factorial benchmark at zero cloud cost."*

---

### Slide-by-Slide Lethal Script (~30s per slide)

```
================================================================================
SLIDE 01 · SYSTEM OBJECTIVES & CONTRIBUTION
Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead
Target Time: [0:00 – 0:35] (Word Count: ~78 words)
================================================================================
```
> *"Respected committee members: in computer science, code has never been plain text. Code is an Abstract Syntax Tree—a directed graph of functions, scopes, and execution traces.*  
> 
> *Yet today, standard coding agents still search code like plain text documents and edit files with brittle line diffs, failing on over eighty percent of real defects on SWE-bench Pro.*  
> 
> *I am Abdullah Ali, presenting with Abdullah Aamir on behalf of our team. We built Patchwork: an autonomous structural repair engine and installable CLI tool that equips agents with code-graph vision, compile-checked syntax surgery, and closed-loop Docker repair—engineered for local deployment at zero cloud cost."*

```
================================================================================
SLIDE 02 · THE MULTI-FILE FAILURE BARRIER
Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead
Target Time: [0:35 – 1:05] (Word Count: ~72 words)
================================================================================
```
> *"Here is the core failure mode Patchwork solves. When an agent searches for a helper function across a repository, flat keyword grep returns fourteen hundred matches across thirty-eight files.*  
> 
> *This floods the context window with ninety-nine percent irrelevant noise, causing attention collapse and severe hallucination. Then, when the agent attempts a fix, raw text diffs fail up to seventy-eight percent of the time due to whitespace drift. Naive search and string surgery break down at scale."*

```
================================================================================
SLIDE 03 · LITERATURE LANDSCAPE & THE GAP
Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead
Target Time: [1:05 – 1:35] (Word Count: ~72 words)
================================================================================
```
> *"The research community recognized these individual bottlenecks. One team built code knowledge graphs for retrieval. Another built AST syntax editing. A third fed test execution traces back to the model.*  
> 
> *However, every prior milestone was evaluated in complete isolation, keeping all other pipeline stages naive. No one has measured whether these tools compound constructively or compete for the same token budget. That engineering and empirical gap is where Patchwork begins."*

```
================================================================================
SLIDE 04 · FOUNDATIONAL RESEARCH PILLARS
Speaker: M. Abdullah Ali (23i-2523) | System & Problem Lead
Target Time: [1:35 – 2:05] (Word Count: ~67 words)
================================================================================
```
> *"Patchwork unites four foundational pillars into a cohesive platform. First, CodeKG: pruning one hundred and forty repository files down to a compact, top-fifteen symbol subgraph.*  
> 
> *Second, LibCST: performing lossless AST surgery that validates syntax before touching disk. Third, TraceCoder: mapping test crashes straight to failing AST nodes. And fourth, a formal factorial design that systematically proves the exact value of each component."*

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
> *"Thank you, Ali. Patchwork operates as a two-tier autonomous repair engine. When a defect report arrives, Tier One parses the repository into an AST property graph, extracts the relevant code subgraph, and generates a syntax-validated edit.*  
> 
> *Tier Two then verifies the patch inside an isolated Docker sandbox. If tests fail, the traceback loops directly back to the policy for targeted re-synthesis. We benchmark this complete pipeline across forty SWE-bench Pro defects with three hundred and twenty total rollouts."*

```
================================================================================
SLIDE 07 · EMPIRICAL FEASIBILITY EVIDENCE
Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead
Target Time: [3:05 – 3:35] (Word Count: ~70 words)
================================================================================
```
> *"Patchwork is already operable and verified in our committed repository. Testing on Python's requests library, our Tree-sitter engine parsed seven hundred and eighty-seven functions in a tenth of a second.*  
> 
> *Personalized PageRank successfully localized the true bug to the top ranks, and our compile gate rejected ten out of ten malformed syntax edits before disk write. You can test the live interactive dashboard right now on our local server."*

```
================================================================================
SLIDE 08 · FACTORIAL EVALUATION & GOVERNANCE
Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead
Target Time: [3:35 – 4:05] (Word Count: ~72 words)
================================================================================
```
> *"Our evaluation methodology enforces strict scientific rigor. We benchmark forty stratified issues across all eight factorial configurations under identical 245K context and 45-minute timeout parity.*  
> 
> *Under FAST Section 14 guidelines, our local LLM is strictly classified as Core-Assist. If you swap Qwen for Llama or DeepSeek, Patchwork's core contribution—our structural graph pipeline, AST compile gate, traceback repair, and factorial framework—remains one hundred percent intact."*

```
================================================================================
SLIDE 09 · WORK DIVISION & DELIVERABLES
Speaker: M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead
Target Time: [4:05 – 4:35] (Word Count: ~68 words)
================================================================================
```
> *"Our project assigns clear individual ownership. Ali owns graph extraction and PageRank search. I own LibCST syntax surgery and compile gates. Ibrahim Kiani leads Docker sandboxing, telemetry logging, and statistical modeling.*  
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
> *We maximize hardware efficiency with less than half a gigabyte of free memory under full load. Patchwork delivers an operable, privacy-preserving repair agent for developers and universities. Respected committee, thank you, and we welcome your questions."*

---

### Delivery Guidelines & Stage Presence

1. **Do NOT Read the Slides**: The slides contain the formal mathematical definitions, tables, and telemetry for the panel to read. Your job is to deliver the plain-English intuition and engineering narrative.
2. **Strict Time Discipline**: At 30–35 seconds per slide, you will complete the presentation in 5 minutes flat. FYP panels appreciate conciseness over rambling.
3. **Seamless Handoff at Slide 5**: Abdullah Ali introduces the problem and theory, then delivers the handoff: *"I now hand over to Abdullah Aamir to present Patchwork's architecture and working implementation."* Aamir steps in seamlessly on Slide 6 without missing a beat.
4. **Q&A Division of Labor**:
   - **Theoretical / ML / Math Questions**: M. Abdullah Ali & M. Ibrahim Kiani.
   - **Architecture / Code / AST / LibCST / Compilers**: M. Abdullah Aamir.
   - **Docker / Security / SQLite / Systems / ANOVA**: M. Ibrahim Kiani.
