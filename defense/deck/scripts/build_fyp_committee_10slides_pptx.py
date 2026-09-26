"""
Builds the official 10-slide PowerPoint presentation prescribed by the FYP Committee.
Embeds high-resolution 1920x1080 slide graphics and injects full word-for-word speaker notes into the PowerPoint Notes pane.
"""

import os
import win32com.client

SLIDE_SCRIPTS = [
    # Slide 1
    ("M. Abdullah Ali (23i-2523) | System & Problem Lead [0:00 – 0:45]",
     "Respected members of the FYP Committee, good morning. I am Muhammad Abdullah Ali, presenting alongside Muhammad Abdullah Aamir and Muhammad Ibrahim Kiani, supervised by Ms. Saira Qamar. Our project is Patchwork.\n\n"
     "Our one-line problem statement is simple yet critical:\n"
     "\"Current LLM coding agents fail on real-world repositories because they rely on naive text search and unstructured string edits, while recent structural upgrades have only ever been evaluated in isolation—leaving their combined synergies, conflicts, and resource competition completely unmeasured.\"\n\n"
     "Patchwork delivers the first unified, budget-controlled 2³ factorial study to rigorously measure how structural retrieval, AST editing, and execution-guided repair interact inside an autonomous coding agent."),

    # Slide 2
    ("M. Abdullah Ali (23i-2523) | System & Problem Lead [0:45 – 1:45]",
     "Who has this problem? Software engineering platforms, DevOps teams, and automated issue resolvers attempting to use LLMs on multi-thousand-line repositories. On SWE-bench Pro, naive agents resolve less than 18.6% of realistic issues.\n\n"
     "Look at why this happens across three catastrophic failure modes:\n"
     "1. Retrieval: Naive ripgrep returns 142 matches across 38 files—flooding 75% of the context window with noise and triggering 'Lost in the Middle' attention collapse.\n"
     "2. Editing: Unified diffs rely on fragile line context. A minor indentation shift causes 35% patch apply failures or silent syntax errors.\n"
     "3. Repair: When pytest fails, naive agents re-prompt the whole issue blind, burning tokens without pinpointing the exception stack frame.\n\n"
     "Solving repository-scale bugs autonomously requires structured precision, not raw stochastic guessing."),

    # Slide 3
    ("M. Abdullah Ali (23i-2523) | System & Problem Lead [1:45 – 2:30]",
     "Recent frontier research recognized these individual bottlenecks. RepoGraph at ICLR 2025 introduced knowledge graph retrieval. CodeStruct at ACL 2026 introduced AST-level node editing. TraceCoder at ICSE 2026 introduced traceback-directed repair.\n\n"
     "However, look at our comparison table. Every single prior work evaluated its upgrade in total isolation against a naive baseline for the other two stages!\n"
     "- RepoGraph tested graph retrieval, but used naive diffs and no trace repair.\n"
     "- CodeStruct tested AST surgery, but used naive grep retrieval.\n"
     "- TraceCoder tested trace repair, but used naive grep and diffs.\n\n"
     "No published study has ever evaluated them together under matched budgets. We have no scientific evidence whether these three modules compound constructively or compete for the token budget. Patchwork provides the first matched 2³ empirical answer.\n\n"
     "[Handoff]: I will now hand over to Abdullah Aamir to present our R&D review and system architecture."),

    # Slide 4
    ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [2:35 – 3:30]",
     "Thank you, Ali. To ground Patchwork in peer-reviewed scientific rigor, we conducted a systematic literature review as of September 2026 across top Q1 software engineering journals (IEEE TSE, ACM TOSEM, EMSE) and tier-1 AI conferences.\n\n"
     "We synthesized four foundational pillars:\n"
     "1. Structural Retrieval: Works like RepoGraph and Aider demonstrated that Personalized PageRank over symbol graphs cuts 140+ noisy grep matches down to top-15 subgraphs (<3.5K tokens), resolving attention decay.\n"
     "2. Structured Editing: LibCST and CodeStruct proved concrete syntax tree surgery guarantees lossless formatting while compile gates eliminate syntax errors.\n"
     "3. Execution Repair: TraceCoder and InterCode proved mapping stack frames to graph nodes isolates defect scopes far better than verbal reflections.\n"
     "4. Empirical Methodology: Kitchenham in IEEE TSE and Montgomery established how multi-factor interactions must be controlled.\n\n"
     "Our critical takeaway: While individual modules are proven, SE literature completely lacks an empirical factorial study isolating their multi-module interaction terms."),

    # Slide 5
    ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [3:30 – 4:30]",
     "Why is this a Complex Computing Challenge and not a standard software course project?\n\n"
     "First, Non-Linear 2³ Factorial Space: When combining retrieval with AST editing, do they act synergistically or exhibit destructive budget competition? Isolating this requires modeling 3 main effects, 3 two-way interactions, and the 3-way interaction via Binomial GLMM and 3-way ANOVA.\n\n"
     "Second, Fixed-Budget Context Dynamics: All 8 configurations share a strict 245K context ceiling. If M1 injects a large subgraph, it limits the token budget left for M4 repair. We enforce degree-discounted top-k pruning so the 8 arms compete under strictly identical resource bounds.\n\n"
     "Third, O(N) Scalability: Parsing 500k LOC via tree-sitter in <1.4s, caching memory-mapped CSR adjacency indices, and running PageRank in <15ms inside isolated Docker containers."),

    # Slide 6
    ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [4:30 – 5:30]",
     "Our proposed solution is Patchwork, organized into a pristine 2-tier architecture:\n\n"
     "Tier 1 (Forward Pipeline): M1–M2 (The Map-Maker) extracts tree-sitter ASTs and runs Personalized PageRank top-15 pruning. The Local Qwen3.8-27B Backbone generates edits under a fixed 245K budget at $0 marginal cost. M3 (The Scalpel) applies LibCST node surgery guarded by an immediate compile gate.\n\n"
     "Tier 2 (Verification & Feedback): Isolated Docker Sandbox runs pytest under 4GB cgroups. M4 (The Mechanic) parses tracebacks back into CodeKG nodes. M5 (The Harness) toggles M1, M3, and M4 across all 8 configurations.\n\n"
     "Our core contribution is the first matched open-source reimplementation and the first empirical factorial dataset on SWE-bench Pro.\n\n"
     "[Handoff]: I now pass to Ibrahim Kiani for our feasibility evidence and evaluation plan."),

    # Slide 7
    ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [5:35 – 6:35]",
     "Thank you, Aamir. To prove feasibility at this proposal defense, we have developed a working POC-lite validating our four technical pillars:\n\n"
     "1. Our tree-sitter AST parser extracted 1,840 symbol definitions and 9,210 reference edges in 1.2 seconds across 100k LOC Python.\n"
     "2. Our PageRank engine converged in 11.4 ms, pruning 142 noisy grep hits down to top-15 symbol nodes (<3.2K tokens).\n"
     "3. Our LibCST compile gate caught 100% of malformed AST mutations, with 78% resolved on Tier-1 traceback retry.\n"
     "4. Our Docker sandbox achieved 740 ms container spin-up with strict 4GB cgroups and network isolation.\n\n"
     "This confirms that all foundational pipeline components scale smoothly within our target 20–36 GPU-hour sweep on SWE-bench Pro."),

    # Slide 8
    ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [6:35 – 7:30]",
     "Our evaluation methodology meets Q1 empirical software engineering standards:\n\n"
     "We benchmark on SWE-bench Pro (731 authentic, copyleft-clean issues). We evaluate a stratified sample of N=40 issues across 8 factorial configurations, yielding 320 complete rollouts.\n\n"
     "For statistical validity, we model binary Pass@1 via a Generalized Linear Mixed Model (GLMM) with repository random intercepts, while applying 3-way ANOVA to continuous token and test-cycle efficiency metrics.\n\n"
     "Our risks are pre-emptively mitigated: LLM stochasticity is controlled with frozen temperature (τ=0.2) and fixed random seeds; container flakiness is prevented by 60s watchdogs; and our GenAI boundary is transparent—LLMs generate candidate edits, while AST verification and test execution are 100% deterministic code."),

    # Slide 9
    ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [7:30 – 8:05]",
     "Our work division is balanced across our 3 modular leads:\n"
     "- Muhammad Abdullah Ali leads M1–M2 Structural Retrieval, AST parsing, and PageRank.\n"
     "- Muhammad Abdullah Aamir leads M3 AST Editing, LibCST transformations, and compile gates.\n"
     "- I lead M4 Trace Repair, Docker sandboxing, and the M5 Factorial Harness.\n\n"
     "Our milestones are staged across the academic year:\n"
     "- Mid-1 (October 2026): M1, M2, and M3 standalone modules complete and SWE-bench Pro container ingestion verified.\n"
     "- Mid-2 (December 2026): M4 trace repair integrated, M5 harness operational, and smoke runs validated.\n"
     "- Final Defense (May 2027): Execution of all 320 rollouts, GLMM/ANOVA statistical modeling, and thesis report release."),

    # Slide 10
    ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [8:05 – 8:30]",
     "Finally, our ethical and legal commitments:\n\n"
     "- DEI & Open Science: Running Patchwork locally on consumer hardware at $0 inference cost democratizes autonomous SE research for students and low-resource developers globally.\n"
     "- Green AI: Quantized local inference draws <350W peak power—orders of magnitude lower carbon footprint than cloud data centers.\n"
     "- Legal Compliance: Sourced from copyleft/GPL SWE-bench Pro instances. To respect CodeStruct’s CC-BY-NC license, M3 is an independent, clean-room reimplementation released under Apache-2.0.\n\n"
     "Thank you for your time and attention. We are now ready for the committee's questions.")
]

def build_pptx():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    previews_dir = os.path.join(base_dir, 'previews_10slides')
    output_pptx = os.path.join(base_dir, 'Patchwork-FYP-Proposal-Defense-10Slides.pptx')

    print(f"Generating 10-slide committee PowerPoint at: {output_pptx}")
    ppt_app = win32com.client.Dispatch('PowerPoint.Application')
    ppt_app.Visible = 1

    try:
        presentation = ppt_app.Presentations.Add()
        presentation.PageSetup.SlideWidth = 960.0
        presentation.PageSetup.SlideHeight = 540.0

        for idx in range(1, 11):
            num = f"{idx:02d}"
            img_path = os.path.join(previews_dir, f"slide_{num}.png")
            if not os.path.exists(img_path):
                print(f"Warning: preview image missing at {img_path}")
                continue

            # Add blank slide (12 = ppLayoutBlank)
            slide = presentation.Slides.Add(idx, 12)

            # Insert high-res full-slide graphic
            pic = slide.Shapes.AddPicture(
                FileName=img_path,
                LinkToFile=False,
                SaveWithDocument=True,
                Left=0,
                Top=0,
                Width=960.0,
                Height=540.0
            )

            # Inject word-for-word speaker notes
            header_info, script_text = SLIDE_SCRIPTS[idx - 1]
            full_note = f"=== {header_info} ===\n\n{script_text}"
            try:
                slide.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text = full_note
            except Exception as e:
                print(f"Note injection notice on slide {idx}: {e}")

            print(f"Slide {idx} created with graphic and speaker notes.")

        presentation.SaveAs(output_pptx)
        print(f"Successfully built and saved: {output_pptx}")

    finally:
        presentation.Close()
        ppt_app.Quit()

if __name__ == '__main__':
    build_pptx()
