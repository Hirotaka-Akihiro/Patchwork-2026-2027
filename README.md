# Patchwork: Controlled Factorial Study of Structural Retrieval, Editing & Repair in LLM Coding Agents

**FAST School of Computing · Department of Data Science & AI**  
**National University of Computer and Emerging Sciences (NUCES), Islamabad**

* **Students:** M. Abdullah Ali (23i-2523), M. Abdullah Aamir (23i-2538), M. Ibrahim Kiani (23i-2536)
* **Supervisor:** Ms. Saira Qamar
* **SDG Alignment:** SDG 9 — Industry, Innovation & Infrastructure

---

## 📌 Project Overview

Autonomous LLM coding agents often fail on large, multi-file software repositories because naive scaffolding relies on unstructured grep search and raw text diff rewrites. While recent literature proposes individual upgrades—**Structural Retrieval** (e.g., RepoGraph/LocAgent), **Structural Editing** (e.g., CodeStruct), and **Traceback-Driven Repair** (e.g., TraceCoder)—each technique has historically been evaluated in isolation while holding all other stages at naive baselines.

**Patchwork** provides the first matched, apples-to-apples reimplementation of all three techniques under a single, budget-controlled agent, and executes a full **$2^3 = 8$ factorial ablation experiment** across **SWE-bench Pro** using **ANOVA** to determine whether these upgrades act additively, synergistically, or compete for limited context budgets.

---

## 🏛️ System Architecture (M1–M5)

* **M1–M2: Structural Retrieval (The Map-Maker):** Tree-sitter AST parsing $\rightarrow$ Directed property graph $\rightarrow$ Personalized PageRank subgraph extraction.
* **Agent Policy:** Qwen3.8-27B Local Backbone running with a bounded 245K usable context window (W4A16 AutoRound + KVarN 4/2-bit KV cache).
* **M3: Structural Editing (The Scalpel):** LibCST node-level transformation layer with a mandatory syntax compile-check gate.
* **Docker Sandbox:** Isolated multi-container execution running pytest on hidden benchmark test suites.
* **M4: Structural Repair (The Spellchecker):** Stack trace parser mapping failing pytest frames back to AST/Graph nodes for localized repair loops.
* **M5: Factorial Ablation Harness & MCP Server:** Orchestration testbench that independently toggles M1–M4 across all 8 permutations and tags failure root causes.

---

## 📁 Repository Structure

```
Patchwork-2026-2027/
├── .gitignore
├── .editorconfig
├── .gitattributes
├── README.md
├── docs/                                  # Research, statistical models & defense preparation
│   ├── FAST_FYP_Student_Idea_Selection_Guide_School_of_Computing.pdf
│   ├── fyp_project_profile.md             # Project identity, team, SDG alignment & modules
│   ├── systematic_literature_review_2026.md # Verified SOTA literature review & gap analysis
│   ├── statistical_model_and_pptx_pipeline.md # 2³ factorial GLMM/LMM model & toolchain
│   ├── slide_design_system.md             # Slide typography & theme design system
│   ├── red_team_defense_analysis.md       # Anticipated committee objections & rebuttals
│   └── speaker_script_and_timing_guide.md # 10-slide speaker rotation & timing protocol
├── examples/                              # Reference FYP documents & sample presentations
│   ├── F25-112-D-GitCortex.pptx
│   └── Markly.pdf
└── presentation/                          # Proposal Defense Deliverables
    ├── Patchwork_Executive_Defense.pptx   # Executive Light-Theme Defense Deck (60fps widget loops)
    ├── Patchwork-FYP-Defense-Animated.pptx # Primary Defense Deck (60fps animation loops baked in)
    ├── Patchwork-FYP-Defense-Primary.pptx  # Static Reference Deck
    ├── Patchwork-FYP-Proposal-Defense-10Slides.pptx # Committee 10-Slide Deck
    ├── FYP_Rough_Proposal.pdf             # Proposal Document (PDF)
    ├── Fyp-Rough-Proposal.tex             # Proposal Document (LaTeX Source)
    ├── assets/                            # Media assets, widget clips, and proposal diagram
    ├── design-canvas/                     # Canvas & slide design HTML/JSON assets
    ├── previews/                          # 24-slide canonical previews
    ├── previews_10slides/                 # 10-slide committee deck previews
    ├── prompts/                           # Presentation design & content briefs
    ├── remotion/                          # Remotion 4 React/TypeScript animation engine
    ├── scripts/                           # Programmatic PPTX builders & animation pipelines
    ├── videos/                            # 60fps H.264 video loops
    └── archive/                           # Deprecated & superseded draft decks
```

---

## 🚀 Running the Presentation

1. Open `presentation/Patchwork-FYP-Defense-Animated.pptx` in Microsoft PowerPoint.
2. Press `F5` to start the slideshow.
3. Slides 3 (Problem), 8 (Architecture), and 21 (ANOVA) will automatically play and loop their 60fps animations seamlessly in the background while the presenter speaks.