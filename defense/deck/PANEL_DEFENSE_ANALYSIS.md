# Patchwork: FYP Proposal Defense Panel Analysis
## Strategic Evaluation Manual & Question-Answering Dossier

- **Institution**: FAST School of Computing, NUCES Islamabad
- **Project**: Patchwork (Stream A: Research-Derived · Operable System)
- **Head Panel Member**: Dr. Adil Majeed (Assistant Professor, CS)
- **Project Supervisor**: Ms. Saira Qamar (Lecturer, CS)

---

## 1. Executive Summary & Panel Landscape

The evaluation committee represents three distinct computer science sub-disciplines. To succeed, the team must address each faction's specific standards:

1. **The Machine Learning & Data Science Faction** (*Dr. Adil Majeed, Ms. Daniya Jadoon, Ms. Saira Qamar*): Demands mathematical justification for model selection, preprocessing pipelines, algorithmic complexity, baseline comparisons, and statistical significance.
2. **The Systems, Hardware & Security Faction** (*Dr. Naveed Ahmad, Dr. Usman Habib, Mr. Abdullah Bin Zahid*): Scrutinizes sandbox isolation, containerization, memory limits, network security, and local GPU hardware feasibility.
3. **The Software Engineering, SDLC & Architecture Faction** (*Ms. Bushra Fatima Tariq, Mr. Ali Umer, Ms. Sana Razzaq, Ms. Gul E Zahra, Mr. Junaid Ali Khan*): Evaluates system architecture, SDLC adherence, code quality, database schema, requirements traceability, and practical product usability.

---

## 2. Head Panelist Profile: Dr. Adil Majeed

### Academic & Research Background
- **Position**: Assistant Professor, Department of Computer Science, FAST-NUCES Islamabad.
- **Domains**: Machine Learning, Natural Language Processing, Data Science, Predictive Analytics.
- **Evaluation Style**: Known for intense, rigorous probing of the **mathematical and empirical rationale** behind technical claims. Dislikes vague qualitative statements (*"our model is smarter"*, *"better accuracy"*); expects formal equations, baseline tables, hyperparameter justifications, and rigorous statistical controls.

### His Top 4 Attack Vectors & Winning Responses

#### Attack 1: "Why a 2³ factorial design and Binomial GLMM? Why not standard linear regression or basic ANOVA on raw pass rates?"
- **Defense (M. Abdullah Ali / M. Ibrahim Kiani)**:
  > *"In SWE-bench Pro, issue resolution is strictly binary: an issue is either resolved (1) or unresolved (0). Applying Ordinary Least Squares (OLS) regression or basic ANOVA to binary data violates the fundamental assumptions of normality and homoscedasticity. We use a Binomial Generalized Linear Mixed Model with a logit link function:*
  > $$\text{logit}(P(\text{resolve}_{ij})) = \mu + \alpha \cdot \text{Ret}_j + \beta \cdot \text{Edit}_j + \gamma \cdot \text{Rep}_j + (\alpha\beta) + (\alpha\gamma) + (\beta\gamma) + \beta_{\text{REV}}(\text{Ret} \times \text{Edit} \times \text{Rep})_j + u_{\text{repo}_i}$$
  > *"Crucially, repositories have different baseline difficulty levels (`psf/requests` vs `sympy`). Modeling repository as a random intercept ($u_{\text{repo}} \sim \mathcal{N}(0, \sigma^2)$) separates the true treatment effect of our structural tools from repository difficulty variance. The 2³ factorial design is Montgomery's standard for isolating the 3-way interaction coefficient $\beta_{\text{REV}}$ to test for genuine super-additive synergy versus negative interference under fixed token budgets."*
  > **Deck Anchor**: Slide 05 & Slide 08.

#### Attack 2: "Why Qwen3.8-27B and why frozen temperature τ = 0.2? Why not test multiple frontier models or proprietary APIs?"
- **Defense (M. Abdullah Aamir)**:
  > *"Using closed proprietary APIs (like GPT-4 or Claude 3.5) introduces two fatal scientific flaws: first, commercial API updates are silent and non-deterministic, destroying historical reproducibility; second, running 320 full 245K context rollouts via commercial APIs costs upwards of $10,000. Qwen3.8-27B provides a state-of-the-art hybrid SSM/Attention architecture under an Apache-2.0 license, running locally on our RTX 3090 at $0 marginal cost. We freeze sampling temperature at $\tau = 0.2$ with fixed random seeds to suppress stochastic generation noise, ensuring observed performance deltas are driven by our structural scaffolding (M1–M4) rather than lucky sampling variance."*
  > **Deck Anchor**: Slide 08 & Slide 10.

#### Attack 3: "What if the LLM has already memorized SWE-bench solutions during training? Isn't your evaluation contaminated?"
- **Defense (M. Abdullah Ali / M. Ibrahim Kiani)**:
  > *"We specifically chose SWE-bench Pro rather than standard SWE-bench. SWE-bench Pro was created to enforce strict data decontamination, containing newer enterprise repositories and private test splits. More importantly, our research design is a **within-model factorial ablation**: all 8 experimental arms run on the exact same base model weights. If memorization exists, it acts as a constant baseline across all arms. The interaction term $\beta_{\text{REV}}$ isolates only the marginal delta provided by graph retrieval, syntax surgery, and trace repair."*
  > **Deck Anchor**: Slide 08.

#### Attack 4: "Why Personalized PageRank on a code graph? Why not dense vector semantic search (RAG)?"
- **Defense (M. Abdullah Ali)**:
  > *"Vector embeddings operate on lexical and semantic proximity in natural language space. But in a 50,000-line software repository, a bug in an authentication handler rarely 'looks' textually similar to the helper function that caused it—it is linked through call hierarchies, class inheritance, and import chains. Personalized PageRank walks the actual directed property edges of the AST graph. It localizes code based on execution dependencies rather than surface semantics, eliminating 99% of retrieval noise."*
  > **Deck Anchor**: Slide 02, Slide 03 & Slide 04.

#### Attack 5: "Where are your baseline numbers? Have you actually measured Qwen on SWE-bench Pro yet?"
- **Defense (M. Abdullah Ali / M. Abdullah Aamir)**:
  > *"Establishing the empirical naive baseline ($000$: ReAct with flat grep, string diffs, and blind replay) for Qwen3.8-27B on SWE-bench Pro is our pre-registered exit deliverable for Final-1 per Table 2 of our proposal. What prior literature gives us are single-factor isolated benchmarks: RepoGraph (ICLR '25) showed a +32.8% relative lift over flat retrieval, and CodeStruct (ACL '26) measured -76.2% to -87.8% tool-error reductions on capable models, and drove the empty-patch rate from 46.6% down to 7.2% on multi-file edits. In our own measured POC on requests, flat grep produced a 96% false-positive noise floor across 25 files. In Patchwork, we do not guess or borrow metrics from older models like GPT-4 Turbo — we formally measure the naive baseline on Qwen under strict 245K budget controls at Final-1, and then isolate the exact compound lift across our 2³ factorial sweep."*
  > **Deck Anchor**: Slide 02 & Slide 09 (Table 2 Timeline).

#### Attack 6: "Why LibCST (Concrete Syntax Tree) for editing instead of standard Python AST or raw unified diffs?"
- **Defense (M. Abdullah Aamir)**:
  > *"Python's built-in `ast` module parses code into an Abstract Syntax Tree, which discards syntactic trivia: comments, inline documentation, blank lines, indentation style, and trailing commas. When you modify an AST and serialize it back to source code via `ast.unparse()`, it reformats the entire file, destroying existing formatting and producing massive multi-hundred-line git diff noise across untouched code. That breaks CI style checks and causes merge conflicts. LibCST constructs a Concrete Syntax Tree (CST) that retains 100% of formatting, comments, and whitespace trivia. We perform lossless node-level surgery on the target function or statement only. We then pass the modified source through an in-memory `ast.parse` compile gate to verify syntactic validity before writing to disk."*
  > **Deck Anchor**: Slide 03, Slide 04 & Slide 07.

---

## 3. Comprehensive Panelist Dossier & Tailored Counters

### 1. Dr. Usman Habib (Associate Professor)
- **Domains**: Computing Systems, Latency Bottlenecks, Embedded/Hardware Architectures, Signal Processing.
- **Focus**: System integration, memory bandwidth, latency profiling, deployment feasibility.
- **His Attack**: *"You claim 245K context on a single consumer GPU. Where is the memory bandwidth bottleneck, and what is your latency breakdown?"*
- **Your Counter**:
  > *"We run at near-total hardware saturation on our 24GB RTX 3090: W4A16 AutoRound weight quantization uses ~14.2 GB VRAM, while KVarN 4/2-bit quantized KV caching consumes ~9.3 GB for the 245K token pool, leaving <0.5 GB of free headroom under full load. Graph traversal is not a bottleneck: PageRank converges in memory in 1.8 milliseconds across 787 AST nodes. Generation runs at 41.4 tok/s with DFlash2 block speculative drafting achieving a 45.5% acceptance rate (4.2 tokens/step). The primary latency cost is model prefill on large prompts, which we optimize using vLLM prefix caching, peaking at 3,588 tokens/second."*
  > **Deck Anchor**: Slide 07 & Slide 10.

### 2. Dr. Naveed Ahmad (Associate Professor)
- **Domains**: Network Security, Distributed Systems, Cloud Computing, Privacy-Preserving Architectures.
- **Focus**: Attack surfaces, container sandboxing, unauthorized code execution, privacy.
- **His Attack**: *"Your agent generates code and executes it. How do you prevent host compromise, prompt injection, or rogue bash execution?"*
- **Your Counter**:
  > *"Patchwork enforces a strict zero-trust containment architecture. First, candidate edits never touch the host filesystem: LibCST compiles modifications in-memory; if an edit contains invalid syntax or malicious imports, the compile gate drops it immediately before disk write. Second, pytest execution takes place inside ephemeral Docker containers running non-root, with `--network none` (complete network isolation from the host and Internet), a 4GB cgroups memory ceiling, and a 60-second kernel watchdog timer. If an infinite loop or fork-bomb occurs, the container is SIGKILLed automatically with zero impact on the host."*
  > **Deck Anchor**: Slide 06 & Slide 08.

### 3. Ms. Bushra Fatima Tariq (Faculty)
- **Domains**: Core Software Engineering, SDLC, Requirements Analysis, HCI.
- **Focus**: SDLC adherence, design patterns, requirements traceability, user workflows.
- **His Attack**: *"Is this an operable software product or just an academic paper? Where is your SDLC traceability?"*
- **Your Counter**:
  > *"Patchwork is declared under **Stream A (Research-Derived · Operable System)**. The primary engineering deliverable is an installable CLI tool and Model Context Protocol (MCP) server that integrates directly into developer IDEs and CI pipelines. The architecture adheres to ISO 5807 flowchart standards. Our requirements trace directly from Proposal §2 into modular components M1–M5, validated through unit tests at Mid-1, integration tests in Docker at Mid-2, and full regression sweeps at Final Defense."*
  > **Deck Anchor**: Slide 01, Slide 06 & Slide 09.

### 4. Ms. Sana Razzaq (Lecturer)
- **Domains**: DBMS, Data Engineering, Enterprise Software Engineering.
- **Focus**: Data tier integrity, schema normalization, query optimization, test suites.
- **His Attack**: *"How is evaluation telemetry stored across 320 rollouts, and how do you ensure ACID compliance against crashes?"*
- **Your Counter**:
  > *"Module M5 persists all experimental telemetry into an ACID-compliant SQLite relational database using WAL (Write-Ahead Logging) mode. The schema is normalized across four tables: `experiments`, `rollouts`, `tool_invocations`, and `test_results`, linked via foreign keys and indexed on `issue_id` and `arm_bitmask`. Even if an individual rollout terminates or times out, previous rollout telemetry is transactionally committed, preventing data corruption across long benchmark sweeps."*
  > **Deck Anchor**: Slide 06 & Slide 08.

### 5. Ms. Saira Qamar (Lecturer & Project Supervisor)
- **Domains**: Fundamental Computing Principles, Data Structures, Algorithms, Applied ML.
- **Focus**: Code logic, $O(n)$ computational complexity, algorithmic justification.
- **His Attack**: *"Walk me through the algorithmic complexity of your graph extraction and PageRank pruning."*
- **Your Counter**:
  > *"Tree-sitter performs linear $O(N)$ concrete syntax tree parsing in C, processing 787 symbols across the `requests` library in 0.108 seconds. Personalized PageRank uses power iteration on a sparse adjacency matrix. With $V=787$ nodes and $E=864$ edges, each iteration takes $O(V + E)$ operations; at a damping factor $d=0.85$ and convergence tolerance $\epsilon=10^{-6}$, it converges in ~12 iterations (~1.8 ms). This proves our structural retrieval adds zero perceptible overhead compared to LLM token generation."*
  > **Deck Anchor**: Slide 07.

### 6. Mr. Junaid Ali Khan (Lecturer)
- **Domains**: Mobile Platform Development, Applied SE, User-Centric Frameworks.
- **Focus**: Practical usability, clean separation of concerns, API integration.
- **His Attack**: *"How does an engineer actually use this system in practice?"*
- **Your Counter**:
  > *"We provide two interfaces: a production CLI command (`patchwork repair --issue <id>`) for automated CI/CD workflows, and an interactive FastAPI web dashboard (`python app.py` on `localhost:8000`) for live visual inspection. The dashboard allows developers to visualize the Tree-sitter AST, observe PageRank subgraph extraction, and inspect syntax gate compile diffs in real time."*
  > **Deck Anchor**: Slide 07 & Slide 09.

### 7. Ms. Daniya Jadoon (Lecturer)
- **Domains**: Artificial Intelligence, Machine Learning, Model Evaluation Metrics.
- **Focus**: Evaluation methodology, metric appropriateness, cross-validation, dataset bias.
- **His Attack**: *"Why is Pass@1 your primary metric? What secondary metrics capture agent efficiency?"*
- **Your Counter**:
  > *"Pass@1 measures binary task completion without human intervention, which is the industry standard on SWE-bench. However, because Pass@1 is coarse, we evaluate three complementary continuous metrics analyzed via 3-way ANOVA: (1) Patch-Validity Rate (percentage of candidate edits that compile and apply cleanly), (2) Tool-Turn Efficiency (number of actions taken before resolving), and (3) Token Consumption (total prompt and generation tokens per fix)."*
  > **Deck Anchor**: Slide 06 & Slide 08.

### 8. Mr. Abdullah Bin Zahid (Lecturer)
- **Domains**: Systems Programming, Operating Systems, Cloud Deployment, Concurrency.
- **Focus**: Containerization, resource utilization, watchdog mechanisms, concurrency.
- **His Attack**: *"How do you handle multi-process concurrency and resource isolation during evaluation?"*
- **Your Counter**:
  > *"Our evaluation harness M5 orchestrates issue execution sequentially on the GPU to maintain deterministic latency profiling, while offloading test grading to ephemeral Docker containers. Each container is constrained via Linux cgroups to 4GB RAM and 2 CPU cores, isolated by IPC and PID namespaces. A Python `subprocess` wrapper monitors execution with a 60-second hard deadline, guaranteeing that hung test suites cannot leak memory or block the benchmark pipeline."*
  > **Deck Anchor**: Slide 06 & Slide 08.

### 9. Mr. Ali Umer (Lecturer)
- **Domains**: Web Technologies, Software Design & Architecture, SQA.
- **Focus**: Industry engineering standards, error handling, production-grade reliability.
- **His Attack**: *"Most LLM agent projects fail because they produce subtle syntax errors. How does Patchwork guarantee code reliability?"*
- **Your Counter**:
  > *"Traditional agents use unified diff text matching (like git apply), which fails when line numbers drift. Patchwork uses LibCST to perform syntax surgery directly on CST nodes (replacing whole functions or blocks). Before saving to disk, Python's native `compile()` validates the AST. In our verified POC, 10 out of 10 malformed mutations were caught and rejected by this gate. Zero malformed files were saved to disk."*
  > **Deck Anchor**: Slide 03, Slide 04 & Slide 07.

### 10. Ms. Gul E Zahra (Lecturer)
- **Domains**: Applied Data Science, Software Testing, Requirements Engineering.
- **Focus**: Verification and validation, alignment between proposal and deliverables.
- **His Attack**: *"How do we know the milestones you promised in your proposal will actually be met?"*
- **Your Counter**:
  > *"Our proposal committed to three phased milestones. Mid-1 committed to M1–M3 extraction, PageRank, and compile gates—which is already 100% verified and reproducible in our committed POC on `psf/requests` (`python benchmark.py`). Mid-2 committed to Docker test execution and timing pilots, which are scheduled for December. Final Defense in May 2027 delivers the 320-run sweep and statistical package. Our progress is ahead of schedule."*
  > **Deck Anchor**: Slide 07 & Slide 09.

---

## 4. Question Routing Strategy

During Q&A, follow this disciplined handoff protocol:

```
+------------------------------------+---------------------------------------+
| Category of Question               | Designated Lead / Speaker             |
+------------------------------------+---------------------------------------+
| Theory, SOTA, PageRank, Problem    | M. Abdullah Ali (23i-2523)            |
| AST, LibCST, Architecture, Compile | M. Abdullah Aamir (23i-2538)          |
| GLMM, ANOVA, Docker, Telemetry, DB | M. Ibrahim Kiani (23i-2536)           |
+------------------------------------+---------------------------------------+
```

When a panelist asks a question:
1. The designated lead takes one step forward and speaks clearly.
2. Answer directly in the first sentence with data (*"Yes, because..."* or *"We use X with Y parameters because..."*).
3. Point to the specific slide number (*"As shown on Slide 7..."*).
4. Keep the answer under 45 seconds. Do not ramble.
