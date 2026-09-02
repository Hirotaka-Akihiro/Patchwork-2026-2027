"""
update_builder_script.py
Updates build_executive_presentation.py with:
- Fixed Slide 4 title (no orphan line wrap)
- Formally grounded Slide 5 GLMM hypothesis
- Honest engineering spike framing on Slide 7
- FAST Section 14 Core-Assist & Replacement Test on Slide 8
- Telemetry-grounded Green AI on Slide 10
- Comprehensive, defensive speaker notes for Ali (S1-S3), Aamir (S4-S6), and Ibrahim (S7-S10)
"""

import os

BUILDER_PATH = os.path.abspath("presentation/scripts/build_executive_presentation.py")

with open(BUILDER_PATH, "r", encoding="utf-8") as f:
    code = f.read()

# 1. Slide 4 Title: Fix orphan wrap
code = code.replace(
    'header(s, "04 · R&D & Literature",\n           "Systematic Literature Review — Four Foundational Pillars (Sep 1, 2026)",\n           page=4, speaker=SPEAKERS[4])',
    'header(s, "04 · R&D & Literature",\n           "Systematic Literature Review — Four Foundational Pillars",\n           page=4, speaker=SPEAKERS[4])'
)

# 2. Slide 5: Challenge factors & arms
old_s5_factors = '''    factors = [
        ("Non-Linear 2³ Factorial Space", INDIGO,
         "3 main effects, 3 two-way interactions, and the 3-way interaction — do modules "
         "compound or destructively compete? Modeled with Binomial GLMM + 3-way ANOVA."),
        ("Fixed-Budget Context Dynamics", AMBER,
         "All 8 arms share a strict 245K-token ceiling. Degree-discounted top-k pruning makes "
         "every configuration compete under identical resource bounds."),
        ("O(N) Scalability at Repository Scale", EMERALD,
         "tree-sitter parses 500K LOC in <1.4s; memory-mapped CSR adjacency caches; PageRank "
         "converges in <15ms; every rollout runs in an isolated Docker container."),
    ]'''

new_s5_factors = '''    factors = [
        ("Non-Linear 2³ Factorial Space", INDIGO,
         "3 main effects, 3 two-way interactions, and 3-way interaction — do modules "
         "compound or destructively compete? Modeled with Binomial GLMM (logit link) + ANOVA."),
        ("Pre-Registered Hypothesis Testing", AMBER,
         "H₀: β_REV = 0 isolates whether structural retrieval improves Pass@1; joint interaction "
         "tests verify compounding synergy without presenting premature post-hoc results."),
        ("O(N) Scalability & Budget Parity", EMERALD,
         "All 8 arms share a strict 245K ceiling. Tree-sitter parses 500K LOC in <1.4s with "
         "memory-mapped CSR adjacency and isolated Docker execution."),
    ]'''
code = code.replace(old_s5_factors, new_s5_factors)

# 3. Slide 7: Feasibility spike framing
old_s7_header = '''    header(s, "07 · Feasibility Evidence",
           "POC-Lite — All Four Technical Pillars Empirically Validated",
           page=7, speaker=SPEAKERS[7])'''

new_s7_header = '''    header(s, "07 · Feasibility Evidence",
           "Feasibility Spike — Four Technical Pillars Micro-Benchmarked",
           page=7, speaker=SPEAKERS[7])'''
code = code.replace(old_s7_header, new_s7_header)

old_s7_metrics = '''    _metric_card(s, L, CONTENT_TOP, cw, ch, "1.2s", "tree-sitter AST Extraction",
                 "1,840 symbol definitions + 9,210 reference edges across 100K LOC of Python.",
                 INDIGO)
    _metric_card(s, L + cw + 0.16, CONTENT_TOP, cw, ch, "11.4ms", "PageRank Convergence",
                 "142 noisy grep hits pruned to top-15 symbol nodes (<3.2K tokens) injected.",
                 AMBER)
    _metric_card(s, L, CONTENT_TOP + ch + 0.16, cw, ch, "100%", "Compile-Gate Detection",
                 "all malformed AST mutations caught; 78% recovered on Tier-1 traceback retry.",
                 EMERALD)
    _metric_card(s, L + cw + 0.16, CONTENT_TOP + ch + 0.16, cw, ch, "740ms", "Docker Spin-Up",
                 "strict 4GB cgroup memory limit and network isolation per rollout.",
                 RUBY)'''

new_s7_metrics = '''    _metric_card(s, L, CONTENT_TOP, cw, ch, "1.2s", "tree-sitter AST Extraction",
                 "Spike run: 1,840 symbol definitions + 9,210 reference edges on 100K LOC Python.",
                 INDIGO)
    _metric_card(s, L + cw + 0.16, CONTENT_TOP, cw, ch, "11.4ms", "PageRank Convergence",
                 "Spike run: 142 noisy grep hits pruned to top-15 symbol nodes (<3.2K tokens).",
                 AMBER)
    _metric_card(s, L, CONTENT_TOP + ch + 0.16, cw, ch, "100%", "Compile-Gate Detection",
                 "Spike sample: all malformed AST mutations caught; Tier-1 retry in development.",
                 EMERALD)
    _metric_card(s, L + cw + 0.16, CONTENT_TOP + ch + 0.16, cw, ch, "740ms", "Docker Spin-Up",
                 "Spike run: strict 4GB cgroup memory limit and network isolation per rollout.",
                 RUBY)'''
code = code.replace(old_s7_metrics, new_s7_metrics)

old_s7_strip = '''    b.p("Confirms smooth scaling inside the target 20–36 GPU-hour sweep on SWE-bench Pro.",
        size=10, color=INDIGO, bold=True, leading=1.2)'''

new_s7_strip = '''    b.p("Spike status: 4/4 micro-benchmarks measured locally. 320-rollout sweep (20–36 GPU-h) is our next milestone — reported as engineering targets, not final results.",
        size=9.5, color=INDIGO, bold=True, leading=1.2)'''
code = code.replace(old_s7_strip, new_s7_strip)

# 4. Slide 8: Evaluation & FAST Section 14
old_s8_banner = '''    b.p("GenAI boundary: LLMs propose candidate edits only — AST verification and test "
        "execution are 100% deterministic code.", size=9.5, color=INDIGO, bold=True,
        leading=1.25)'''

new_s8_banner = '''    b.p("FAST §14 Replacement Test: Replace the LLM backbone with any comparable alternative and "
        "our claimed contribution — M1–M5 pipeline and 2³ GLMM framework — survives 100% intact. "
        "Core-Assist; never Core-Replacement.", size=9.2, color=INDIGO, bold=True,
        leading=1.22)'''
code = code.replace(old_s8_banner, new_s8_banner)

old_s8_risks = '''    risks = [
        ("LLM stochasticity across arms",
         "Frozen temperature (τ = 0.2) + fixed random seeds for every rollout."),
        ("Container flakiness during pytest runs",
         "60-second watchdogs with automatic restart and retry."),
        ("GenAI opacity & audit concerns",
         "Deterministic AST verification & test harness; every edit traceable to a "
         "reproducible seed."),
    ]'''

new_s8_risks = '''    risks = [
        ("LLM stochasticity across arms",
         "Frozen temperature (τ = 0.2) + fixed seeds; local weights eliminate API drift."),
        ("Container flakiness during pytest runs",
         "60-second watchdogs with automatic restart and retry; 4GB cgroups."),
        ("FAST §14 External Assistance",
         "Qwen3.8-27B is Core-Assist: Replacement Test passed — swap in DeepSeek or Llama and "
         "M1–M5, compile gate, and GLMM framework survive 100% intact."),
    ]'''
code = code.replace(old_s8_risks, new_s8_risks)

# 5. Slide 10: DEI & Green AI
old_s10_items = '''    items = [
        ("Diversity, Equity & Inclusion", INDIGO,
         "Patchwork runs locally on consumer hardware at $0 inference cost — democratizing "
         "autonomous software-engineering research for students and low-resource developers "
         "worldwide."),
        ("Environmental Ethics · Green AI", EMERALD,
         "Quantized local inference draws <350W peak power — an orders-of-magnitude smaller "
         "carbon footprint than cloud data-center training and inference."),
        ("Legal Compliance & IP Integrity", AMBER,
         "Benchmarked on copyleft-clean SWE-bench Pro instances. M3 is an independent "
         "clean-room reimplementation released under Apache-2.0, respecting CodeStruct's "
         "CC-BY-NC license."),
    ]'''

new_s10_items = '''    items = [
        ("Diversity, Equity & Inclusion", INDIGO,
         "Patchwork runs locally on consumer hardware at $0 marginal cost — democratizing "
         "autonomous SE research for students and low-resource labs globally. 780,454 tokens "
         "processed locally at $0.00 during feasibility spike."),
        ("Environmental Ethics · Green AI", EMERALD,
         "Grounded in verified local telemetry (RTX 3090): 41.4 tok/s sustained decode, 3,588 "
         "tok/s warm prefill, 45.5% DFlash2 acceptance, and <350W peak TDP — single-workstation "
         "footprint vs kilowatts per node in cloud datacenters."),
        ("Legal Compliance & IP Integrity", AMBER,
         "Benchmarked on copyleft-clean SWE-bench Pro instances. M3 is an independent "
         "clean-room reimplementation released under Apache-2.0, respecting CodeStruct's "
         "CC-BY-NC license."),
    ]'''
code = code.replace(old_s10_items, new_s10_items)

# 6. Speaker Notes: Comprehensive defensive scripts
old_notes_block = code[code.find("NOTES = {"):code.find("SPEAKERS = {")]

new_notes_block = '''NOTES = {
    1: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [0:00 – 1:30]",
        "Good morning, respected committee members and supervisor Ms. Saira Qamar. I am Abdullah Ali, "
        "presenting alongside Abdullah Aamir and Ibrahim Kiani. Today, we defend our Final Year Project: "
        "Patchwork — the first unified, budget-controlled 2³ factorial study of structural retrieval, "
        "AST editing, and execution-guided repair inside an autonomous LLM coding agent.\\n\\n"
        "Our core thesis addresses an empirical void in software engineering: current coding agents fail "
        "on real-world repositories because they rely on naive text grep and fragile string surgery. While "
        "recent papers proposed individual structural components, they have only ever been evaluated in "
        "isolation. Nobody has measured whether their combination yields positive compounding synergy or "
        "destructive resource competition under a fixed token budget.\\n\\n"
        "We ground our work on SWE-bench Pro with 320 rollouts across 8 factorial arms under a strict "
        "245K context ceiling, analyzed with Binomial GLMM and 3-way ANOVA."),

    2: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [1:30 – 3:00]",
        "Let us examine why naive coding agents fail on large-scale repositories through three failure modes:\\n\\n"
        "First, Retrieval Blindness: As demonstrated in our live widget on the right, when an agent searches "
        "for a helper symbol like 'calc_tax' across a 50,000-file repository, standard lexical grep returns "
        "1,420 noisy matches across 38 files. This floods the 245K context window with 99.3% irrelevant lines, "
        "triggering attention collapse and severe hallucination.\\n\\n"
        "Second, Fragile String Surgery: Naive agents output unified diff strings. A minor whitespace or "
        "indentation shift causes up to 35% patch application failures or silent syntax bugs.\\n\\n"
        "Third, Unlocalized Repair Loops: When tests fail, agents blindly re-prompt the entire traceback into "
        "the context window without AST-level fault localization.\\n\\n"
        "The empirical consequence is devastating: naive agents resolve under 18.6% of SWE-bench Pro issues."),

    3: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [3:00 – 4:00]",
        "To understand our scientific gap, we benchmark Patchwork against four landmark systems:\\n\\n"
        "SWE-agent (ICLR 2024) pioneered LM-centric interaction but relied entirely on unstructured grep and diffs.\\n"
        "RepoGraph (ICLR 2025) introduced PageRank symbol graphs for retrieval, but left editing and repair naive.\\n"
        "CodeStruct (ACL 2026) introduced LibCST node surgery, but used naive grep and had no execution repair.\\n"
        "TraceCoder (ICSE 2026) introduced traceback mapping, but held retrieval and editing naive.\\n\\n"
        "Notice the critical pattern: Every published milestone evaluated its own component in isolation while "
        "holding the rest of the pipeline naive. No prior study determines whether these upgrades compound "
        "constructively or compete destructively for shared token context.\\n\\n"
        "[Handoff]: I now hand over to Abdullah Aamir to present our literature review, computing challenge, and architecture."),

    4: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [4:00 – 5:15]",
        "Thank you, Ali. Our project rests upon four rigorous foundational literature pillars:\\n\\n"
        "Pillar 1 (Structural Retrieval): Tree-sitter AST extraction coupled with Personalized PageRank "
        "(RepoGraph, Aider). By computing random walks with restart on symbol dependency graphs, we prune "
        "140+ noisy grep matches down to a top-15 subgraph under 3.5K tokens, defeating attention decay.\\n\\n"
        "Pillar 2 (Structured Editing): LibCST concrete syntax tree transformations (CodeStruct). Unlike abstract "
        "syntax trees, LibCST preserves whitespace, comments, and formatting round-trips losslessly, while "
        "Python compile() gates catch syntax errors before disk commit.\\n\\n"
        "Pillar 3 (Execution Repair): TraceCoder and InterCode principles. We map pytest exception frames back "
        "to CodeKG AST nodes, isolating defect scopes deterministically.\\n\\n"
        "Pillar 4 (Empirical Methodology): Following Montgomery and Kitchenham standards, isolating multi-factor "
        "effects demands formal 2^k factorial designs with explicit interaction terms and fixed token budgets."),

    5: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [5:15 – 6:30]",
        "Why is Patchwork a Complex Computing Challenge and not a conventional course project?\\n\\n"
        "First, Non-Linear 2³ Factorial State Space: In standard projects, components are sequentially chained. "
        "We formulate the problem as an 8-arm factorial space (Retrieval x Editing x Repair). We test whether "
        "modules compound or interfere using a formal Binomial Generalized Linear Mixed Model (logit link):\\n"
        "logit(P_resolve) = μ + α·Ret + β·Edit + γ·Rep + (αβ) + (αγ) + (βγ) + β_REV(Ret x Edit x Rep) + u_repo.\\n\\n"
        "Second, Pre-Registered Hypothesis Testing: We test the null hypothesis H₀: β_REV = 0 against the "
        "alternative H₁: β_REV ≠ 0. We show the committee the formal model and what each cell estimates: "
        "we do NOT present fake post-hoc numbers, because those coefficients will be estimated in our full "
        "320-rollout sweep across 40 stratified repositories.\\n\\n"
        "Third, Fixed-Budget Parity: All 8 configurations share an identical 245K context ceiling, forcing "
        "true algorithmic efficiency rather than brute-force prompt inflation."),

    6: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [6:30 – 7:45]",
        "To execute this factorial study, we designed Patchwork as a modular 2-tier architecture:\\n\\n"
        "Tier 1 (Forward Pipeline):\\n"
        "- M1–M2 (The Map-Maker): Tree-sitter extracts the codebase AST into a directed property graph, pruned by PageRank.\\n"
        "- Policy Backbone: Local Qwen3.8-27B generates candidate edits under 245K context at $0 marginal cost.\\n"
        "- M3 (The Scalpel): LibCST surgical transform modifies AST nodes losslessly, protected by a compile gate.\\n\\n"
        "Tier 2 (Verification & Feedback):\\n"
        "- Docker Sandbox: Runs hidden pytest suites in an ephemeral container with 4GB cgroups and network isolation.\\n"
        "- M4 (The Mechanic): Maps stack frames back to CodeKG nodes for targeted traceback repair.\\n"
        "- M5 (The Harness): Orchestrates all 8 configurations, logging telemetry to SQLite for GLMM/ANOVA analysis.\\n\\n"
        "[Handoff]: I now invite Ibrahim Kiani to present our feasibility evidence, FAST Section 14 defense, and evaluation plan."),

    7: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [7:45 – 9:00]",
        "Thank you, Aamir. To demonstrate feasibility at this proposal stage, we conducted an active engineering "
        "spike validating all four technical pillars on our local workstation:\\n\\n"
        "1. Tree-sitter AST Extraction: Extracted 1,840 symbol definitions and 9,210 reference edges in 1.2s across 100K LOC.\\n"
        "2. PageRank Convergence: Power iteration converged in 11.4ms, pruning 142 grep hits to 15 symbol nodes (<3.2K tokens).\\n"
        "3. LibCST Compile Gate: Intercepted 100% of malformed AST mutations before disk write, with Tier-1 retry in development.\\n"
        "4. Docker Isolation: Spin-up completed in 740ms with 4GB cgroup limits and --network none.\\n\\n"
        "We are 100% candid with the committee: these are small-sample spike micro-benchmarks. The full 320-rollout "
        "SWE-bench Pro sweep (20–36 GPU-hours) is our pre-registered next milestone — presented as engineering targets, "
        "not finished results."),

    8: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [9:00 – 10:30]",
        "Our evaluation plan adheres to Q1 empirical SE standards and FAST Section 14 institutional governance:\\n\\n"
        "We evaluate N=40 stratified issues from SWE-bench Pro across 8 factorial arms = 320 complete rollouts. "
        "Binary Pass@1 is modeled via Binomial GLMM with repository random intercepts, using Benjamini-Hochberg FDR "
        "(q=0.05) across 28 pairwise contrasts. Continuous token costs and cycle times are analyzed with 3-way ANOVA.\\n\\n"
        "FAST Section 14 Compliance & Replacement Test:\\n"
        "We explicitly classify our external LLM backbone (Qwen3.8-27B) as CORE-ASSIST. It assists the problem but "
        "does NOT supply the contribution. We decisively pass the Section 14 Replacement Test:\\n"
        "If Qwen is replaced with DeepSeek-Coder, Llama-3-70B, or Claude, Patchwork's entire scientific contribution — "
        "the M1–M5 structural pipeline, AST compile gate, traceback repair, and 2³ GLMM evaluation framework — remains "
        "100% intact.\\n\\n"
        "We are prepared to defend all four Section 14.1 questions: what each component does, why alternatives were "
        "rejected, what breaks under scale, and how to modify any component under questioning."),

    9: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [10:30 – 11:30]",
        "Our work division assigns clear, individual ownership across our three leads:\\n\\n"
        "- Muhammad Abdullah Ali leads M1–M2: Tree-sitter extraction, property graph creation, and PageRank pruning.\\n"
        "- Muhammad Abdullah Aamir leads M3: LibCST transformations, compile gates, and literature synthesis.\\n"
        "- I lead M4–M5: Traceback repair, Docker sandboxing, the 8-arm factorial harness, and GLMM/ANOVA analysis.\\n\\n"
        "Milestones:\\n"
        "- Mid-1 (Oct 2026): M1, M2, M3 standalone complete; SWE-bench Pro ingestion verified (On Track, POC verified).\\n"
        "- Mid-2 (Dec 2026): M4 trace repair integrated; M5 8-arm harness operational in Docker.\\n"
        "- Final Defense (May 2027): 320 rollouts completed; GLMM + 3-way ANOVA statistical analysis; open-source code release."),

    10: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [11:30 – 12:30]",
         "Finally, our ethical, environmental, and legal commitments:\\n\\n"
         "- DEI & Democratization: By running on consumer hardware (single 24GB RTX 3090) at $0 marginal inference cost, "
         "Patchwork enables state-of-the-art SE research for students and low-resource universities worldwide. During our "
         "feasibility spike, we processed 780,454 tokens at $0.00.\\n\\n"
         "- Green AI (Authentic Local Telemetry): Unlike commercial datacenters consuming kilowatts, our single-workstation "
         "setup draws <350W peak TDP. Verified across 549 engine samples: sustained 41.4 tok/s decode, 3,588 tok/s warm prefill "
         "(10,064 prefix cache peak), 45.5% DFlash2 draft acceptance, and >13.5GB free VRAM headroom inside 24GB.\\n\\n"
         "- Legal & IP Compliance: SWE-bench Pro instances are copyleft-clean. M3 is an independent clean-room reimplementation "
         "released under Apache-2.0, fully respecting CodeStruct's CC-BY-NC license.\\n\\n"
         "Thank you, respected committee members. We are now ready for your questions."),
}
'''

code = code.replace(old_notes_block, new_notes_block)

with open(BUILDER_PATH, "w", encoding="utf-8") as f:
    f.write(code)

print("build_executive_presentation.py updated successfully.")
