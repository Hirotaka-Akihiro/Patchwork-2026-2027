# FYP Project Profile — Patchwork

> Auto-generated profile of the repository as of 2026-09-01. Source of truth: `README.md`, `presentation/Fyp-Rough-Proposal.tex`, `presentation/scripts/*`, git history.

---

## 1. Project Identity

| Field | Value |
|---|---|
| **Title** | Patchwork: Controlled Factorial Study of Structural Retrieval, Editing & Repair in LLM Coding Agents |
| **Institution** | National University of Computer and Emerging Sciences (NUCES), Islamabad — FAST School of Computing, Department of Data Science & AI |
| **Students** | M. Abdullah Ali (23i-2523), M. Abdullah Aamir (23i-2538), M. Ibrahim Kiani (23i-2536) |
| **Supervisor** | Ms. Saira Qamar |
| **SDG Alignment** | SDG 9 — Industry, Innovation & Infrastructure |
| **Repo** | `Patchwork-2026-2027`, branch `main` (15 commits, active since 2026-08-24) |

### Domain & Problem Statement

Autonomous LLM coding agents fail on large, multi-file repositories because naive scaffolding relies on unstructured grep search and raw text-diff rewrites. Three upgrade families exist in the literature — **Structural Retrieval** (RepoGraph/LocAgent), **Structural Editing** (CodeStruct), **Traceback-Driven Repair** (TraceCoder) — but each has been evaluated in isolation against a naive baseline, so their **combined marginal contribution is unmeasured**.

**Patchwork's contribution:** the first matched, apples-to-apples reimplementation of all three techniques as independently toggleable modules under a single, budget-controlled agent, followed by a full **2³ = 8 factorial ablation** on **SWE-bench Pro** analysed with **ANOVA** to determine whether the upgrades act additively, synergistically, or compete for limited context budgets. Every module is reproduced from the published methodology (not wrapped around a product), enabling matched and explainable comparisons.

**Work division (from proposal):**
- **Ali:** M1–M2 + local inference infrastructure
- **Aamir:** M3 + CI/Docker sandbox
- **Kiani:** M4 + M5 (ANOVA, failure taxonomy)
- All three jointly own Agent Policy integration and the final benchmark run.

**Committed scope:** M1–M5, Python-only, compute-bounded SWE-bench Pro subset. **Optional/stretch:** multi-language support, SWE-bench cross-validation, graph dashboard.

---

## 2. Architecture & Technology Stack

| Module | Role | Implementation |
|---|---|---|
| **M1–M2: Retrieval** ("The Map-Maker") | Repo & issue → code context | Own tree-sitter AST extraction → directed property graph → **Personalized PageRank** subgraph extraction (reproduces RepoGraph/LocAgent) |
| **Agent Policy** | Orchestration | **Qwen3.8-27B local backbone**, bounded **245K usable context** (W4A16 AutoRound weights + KVarN 4/2-bit KV cache) |
| **M3: Editing** ("The Scalpel") | Code mutation | Own **LibCST** node-level transformation layer + mandatory syntax/compile-check gate (reproduces CodeStruct) |
| **Docker Sandbox** | Execution | Isolated multi-container execution, **pytest** against hidden benchmark test suites |
| **M4: Repair** ("The Spellchecker") | Failure-driven localisation | Stack-trace parser mapping failing pytest frames back to AST/graph nodes for bounded repair loops (reproduces TraceCoder) |
| **M5: Ablation Harness** (core contribution) | Experiment control | Independently toggles M1–M4 across all **8 permutations** in isolated containers; tags failures by root cause; packaged as an **installable CLI / MCP server**; Results DB + failure taxonomy |

**Benchmark:** SWE-bench Pro (731 public instances, 11 repos, GPL/copyleft-licensed, `datasets.load_dataset('ScaleAI/SWE-bench_Pro')`, Docker-graded).
**Baselines:** naive ReAct grep/diff/stdout agent + each single-factor config in isolation.
**Metrics:** Resolved Rate (%), Patch-Validity Rate, Tool-Turn & Token Efficiency, two-/three-way ANOVA interaction effect over the 2³ design, qualitative Failure Taxonomy.

**Timeline (from proposal):** Mid-1 — SRS/SDS baselined, M1–M2 implemented, dependency disclosure filed (later milestones per full proposal).

---

## 3. Current Code / Repository State

**The repository is in the *proposal-defense* phase.** It contains institutional docs and the defense/presentation deliverables — **no M1–M5 implementation source code is present in the repo yet**. Implementation work (M1–M2 first, per the Mid-1 milestone) is committed but lives outside this repo.

```
Patchwork-2026-2027/
├── README.md                     # Project overview, architecture summary, repo map
├── .editorconfig / .gitattributes / .gitignore
├── proposal.png                # Proposal diagram image (repo root)
├── docs/
│   └── FAST_FYP_Student_Idea_Selection_Guide_School_of_Computing.pdf
├── examples/
│   ├── F25-112-D-GitCortex.pptx  # Reference FYP deck
│   └── Markly.pdf                # Reference FYP document
├── scratch/
│   ├── all_slides_dump.txt        # Full text dump of the deck (18.7 KB)
│   ├── fast_guide_summary.txt     # Summarized FAST guidelines (111 KB)
│   └── slide_images_animated/     # 4 rendered key slides (03, 08, 11, 21)
└── presentation/               # Proposal Defense Deliverables (see §4)
```

---

## 4. Presentation Assets Inventory

All under `presentation/`. **Deck structure: 24 slides = 15 main-deck + 9 QA/appendix.**

### 4.1 Slide Decks (PPTX)

| File | Role |
|---|---|
| `Patchwork-FYP-Defense-Animated.pptx` | **Primary defense deck** — 60fps animation loops baked into slides 03, 08, 21 |
| `Patchwork-FYP-Defense-Primary.pptx` | Static reference deck (no animation) |
| `Patchwork-FYP-Defense (Post Format Fixes).pptx` | Post-polish artifact |
| `archive/Patchwork-FYP-Defense.pptx` (+ "Repaired" copy) | Original dark-theme deck (superseded) |

### 4.2 Proposal Document

- `Fyp-Rough-Proposal.tex` — LaTeX source (228 lines): objectives, ISO 5807-notation TikZ architecture diagram, module descriptions, benchmark/metrics, work division, Gantt-style timeline, references.
- `FYP_Rough_Proposal.pdf` — rendered proposal.

### 4.3 Design Canvas (source of the deck)

`design-canvas/` — Claude Design canvas artifacts used to rebuild the deck with a light theme:
- `canvas.json` (219 lines) — canvas manifest.
- `main-deck/*.dc.html` — **15 main slides**: Main, Agenda, Problem, Landscape, Feasibility, Objectives, Contribution, CCP, Modules, Architecture, Timeline, WorkDivision, Evaluation, Outcomes, ThankYou.
- `qa-backup/*.dc.html` — **9 QA/appendix slides**: QAWhyNot, QAGlossary, QARetrieval, QAEditing, QARepair, QAStats, QAHarness, QASecurity.
- `patchwork-fyp-defense-canvas.html` (~10K lines) — combined canvas export.

### 4.4 Scripts (build & QA pipeline)

| Script | LOC | What it does |
|---|---|---|
| `scripts/build_animated_presentation.py` | 539 | **Master pipeline.** Renders 30fps 1920×800 animations with PIL/ImageDraw + NumPy (imageio → H.264 via ffmpeg, `-pix_fmt yuv420p`): Slide 08 architecture dataflow, Slide 03 "grep-noise" typing terminal (142 matches / 38 files / 99.3% false-positive vs graph precision), Slide 21 ANOVA interaction proof. Then embeds the MP4s into the PPTX via **win32com (PowerPoint COM)**. **Windows-only** (COM + `C:\Windows\Fonts`). |
| `scripts/perfect_deck_qa.py` | 591 | **QA polisher.** Drives PowerPoint COM directly to enforce a valid schema: removes text overlaps, cleans kicker/badge smudge shapes, enforces a one-badge rule on appendix slides, rebuilds complex tables (Slide 5 landscape matrix, Slide 20 8-config matrix) with native COM formatting, exports the canonical `previews/slide_01..24.png` set. |
| `scripts/generate_animations.py` | 454 | Earlier/simpler animation renderer (superseded by build_animated_presentation.py; no COM step). |

### 4.5 Other Assets

- `previews/` — `slide_01.png` … `slide_24.png` (canonical rendered previews of the full 24-slide deck).
- `videos/` — `anim_slide03_problem.mp4`, `anim_slide08_architecture.mp4`, `anim_slide21_anova.mp4` (baked animations) + `test_embed.mp4`.
- `prompts/` — workflow documentation: `00-README.md` (history: deck originally hand-coded with **pptxgenjs** → moved to **Claude Design** canvas for visual quality), `01-content-brief.md` (audience-calibrated per-slide script + glossary, for a mixed CYS/SE/CS/DS/AI panel), `02-claude-design-redesign.md` (prompt to rebuild the deck in Claude Design).

### 4.6 Build Pipeline Summary

```
prompts/01-content-brief ──▶ Claude Design canvas (design-canvas/*.dc.html)
        ──▶ PPTX export ──▶ scripts/build_animated_presentation.py (PIL/imageio 60fps frames → MP4 → COM embed)
        ──▶ scripts/perfect_deck_qa.py (COM polish, overlap fix, table rebuild, PNG previews)
        ──▶ final: Patchwork-FYP-Defense-Animated.pptx + previews/
```

**Notes / caveats:**
- Both build and QA scripts depend on **PowerPoint COM (Windows)** — they won't run on Linux/WSL as-is; previews and videos are already baked in as artifacts.
- There is **no Remotion** setup in this repo; the animation stack is Python (PIL + imageio + ffmpeg) with PowerPoint COM for embedding and polishing.
- Git history shows active deck iteration (edge accents, slide centering, table rebuilds, color-loss fixes) through late Aug 2026; latest commit is a Slide 7/15 polish.

---

## 5. Key Takeaways for FYP Work

1. **Stage:** Proposal defense complete/in progress (deck + rough proposal in repo); implementation of M1–M5 is the next phase (M1–M2 first, per Mid-1 milestone).
2. **The headline result to produce:** 2³ factorial ablation on SWE-bench Pro with ANOVA interaction effects + failure taxonomy (M5 harness + MCP server is the core deliverable).
3. **Presentation is already a finished artifact** — any rework should preserve the light theme, the 15+9 slide structure, and the three baked animations.
4. **Infrastructure constraints to respect:** 245K context budget (W4A16 + KVarN), Python-only, compute-bounded benchmark subset.
