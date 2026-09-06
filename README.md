# Patchwork: Autonomous Structural Program Repair System

**FAST School of Computing · Department of Data Science & AI**  
**National University of Computer and Emerging Sciences (NUCES), Islamabad**

* **Declared Stream:** Stream A (Research-Derived) · Operable System Deliverable
* **Students:** M. Abdullah Ali (23i-2523), M. Abdullah Aamir (23i-2538), M. Ibrahim Kiani (23i-2536)
* **Supervisor:** Ms. Saira Qamar
* **SDG Alignment:** UN SDG 9 — Industry, Innovation & Infrastructure

---

## 📌 Project Overview

Autonomous LLM coding agents often fail on large, multi-file software repositories because naive scaffolding relies on unstructured grep search and raw text diff rewrites. While recent literature proposes individual upgrades—**Structural Retrieval** (e.g., RepoGraph/LocAgent), **Structural Editing** (e.g., CodeStruct), and **Traceback-Driven Repair** (e.g., TraceCoder)—each technique has historically been evaluated in isolation while holding all other stages at naive baselines.

**Patchwork** delivers an **operable, deployable autonomous software repair engine** that takes real-world GitHub issues, extracts code subgraphs via AST property graphs, executes localized LibCST AST transformations, and performs closed-loop repair inside isolated Docker containers. 

Simultaneously, Patchwork provides the first matched, budget-controlled reimplementation of all three techniques under a single agent, executing a full **$2^3 = 8$ factorial ablation experiment** across **SWE-bench Pro** using **Binomial GLMM with repository random intercepts ($u_{\text{repo}}$)** to determine whether these upgrades act additively, synergistically, or compete for limited context budgets.

---

## 🏛️ System Architecture (Two Tiers, Five Modules)

* **Tier 1 — Forward Synthesis Pipeline:**
  * **M1–M2: Structural Retrieval (The Map-Maker):** Tree-sitter AST parsing $\rightarrow$ Directed property graph $\rightarrow$ Personalized PageRank subgraph extraction (top-15 nodes, <3.5K tokens).
  * **Backbone Policy:** Qwen3.8-27B Local Policy Model running with a bounded 245K usable context window (W4A16 AutoRound + KVarN 4/2-bit KV cache, $0/inference).
  * **M3: Structural Editing (The Scalpel):** LibCST node-level surgery layer with a mandatory pre-disk syntax compile-check gate.

* **Tier 2 — Verification & Feedback:**
  * **Docker Sandbox:** Isolated multi-container execution (4GB cgroups, `--network none`, 60s watchdog) running pytest on hidden benchmark test suites.
  * **M4: Structural Repair (The Mechanic):** Stack trace parser mapping failing runtime exception frames back to AST/CodeKG nodes for localized self-repair loops.
  * **M5: Factorial Ablation Harness & MCP Server:** Orchestration testbench that independently toggles M1, M3, and M4 across all 8 configurations ($000 \to 111$) and records structured telemetry to SQLite.

---

## 📁 Repository Structure

```
Patchwork-2026-2027/
├── .editorconfig
├── .gitattributes
├── .gitignore
├── README.md
├── docs/                                  # Research, statistical models & defense preparation
│   ├── FAST_FYP_Student_Idea_Selection_Guide_School_of_Computing.pdf
│   ├── fyp_project_profile.md             # Project identity, team, SDG alignment & modules
│   ├── red_team_defense_analysis.md       # Anticipated committee objections & rebuttals
│   ├── slide_design_system.md             # Slide typography & theme design system
│   ├── speaker_script_and_timing_guide.md # 10-slide speaker rotation & timing protocol
│   ├── statistical_model_and_pptx_pipeline.md # 2³ factorial GLMM model & toolchain
│   └── systematic_literature_review_2026.md # Verified SOTA literature review & gap analysis
├── examples/                              # Reference FYP documents & sample presentations
│   ├── F25-112-D-GitCortex.pptx
│   └── Markly.pdf
├── patchwork-poc/                         # Engineering Proof-of-Concept
│   ├── benchmark.py                       # Single instrumented entry point -> results.json
│   ├── build_graph.py                     # Tree-sitter property graph builder
│   ├── compile_gate.py                    # AST accept/reject gate (M3 pillar evidence)
│   ├── bench_docker.py                    # Docker sandbox spin-up timing (M5 pillar)
│   ├── graph.json                         # Serialized AST graph
│   ├── results.json                       # Measured, machine-readable benchmark results
│   ├── POC_Retrieval_Precision_Demo.md    # Empirical benchmark comparison against naive grep
│   ├── rank_and_compare.py                # Personalized PageRank extractor
│   ├── requirements.txt                   # POC Python dependencies
│   └── requests/                          # Benchmark repository target
└── presentation/                          # Proposal Defense Deliverables
    ├── Patchwork_Executive_Defense.pptx   # Canonical 10-Slide Executive Defense Deck (60fps loops)
    ├── FYP_Rough_Proposal.pdf             # Proposal Document (PDF)
    ├── Fyp-Rough-Proposal.tex             # Proposal Document (LaTeX Source)
    ├── assets/                            # Media assets and 60fps video clips
    │   ├── proposal.png                   # Definitive 10-slide defense structure spec
    │   └── videos/                        # Seamless MP4 video loops & poster frames
    ├── design-canvas/                     # Canvas & slide design HTML/JSON assets
    ├── exports_final/                     # Full 1920x1080 PNG renders of all 10 slides
    ├── remotion/                          # Remotion 4 React/TypeScript animation engine
    │   └── src/widgets/                   # Widget02, Widget05, Widget06, Widget07 source
    └── scripts/                           # Programmatic PPTX builder & PowerPoint COM export tools
        └── build_executive_presentation.py # Single-source-of-truth deck builder
```

---

## 🚀 Running the Presentation

1. Open `presentation/Patchwork_Executive_Defense.pptx` in Microsoft PowerPoint.
2. Press `F5` to start the slideshow.
3. Slides 02 (Problem), 05 (Complex Computing Challenge), 06 (Architecture), and 07 (Feasibility) will automatically autoplay and loop their 60fps animations seamlessly in the background without presenter intervention.

---

## 🔬 Running the POC (Retrieval Precision Benchmark)

The `patchwork-poc/` directory is a self-contained, measured proof-of-concept for the M1–M2 retrieval module. It builds a tree-sitter + networkx call graph of the vendored `psf/requests` snapshot and compares **keyword grep** against **keyword-seeded Personalized PageRank** on **three real, verifiable `psf/requests` issues** (each fix is tied to a specific symbol by a verbatim comment/docstring in the source — no internet lookups, no fabricated titles):

* **#6628** — `JSONDecodeError.__reduce__` (pickling fix)
* **#3772** — `HTTPDigestAuth.handle_401` (non-4xx guard)
* **#1084** — `SessionRedirectMixin.resolve_redirects` (redirect header purge)

`benchmark.py` is the single instrumented entry point: it times the graph build, the grep baseline, and the PPR run per issue, measures the AST / PageRank / compile-gate / Docker pillars, and writes a machine-readable `results.json` that is the single source of truth for both the web UI and the defense slide.

```bash
cd patchwork-poc
pip install -r requirements.txt   # one-time
python benchmark.py               # rebuilds graph.json, writes results.json
```

`build_graph.py` and `rank_and_compare.py` remain runnable standalone (`python build_graph.py ./requests`, `python rank_and_compare.py`).