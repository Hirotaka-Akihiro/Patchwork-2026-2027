"""
apply_spartan_overhaul.py
=========================
Applies the perfected Spartan high-impact layout overhaul to presentation/scripts/build_executive_presentation.py:
- Slide 01: Single-line title, clean vertical team cards, no collisions
- Slide 06: Compact objective target line so 'Rollouts' stays safely inside with generous padding
- Slide 08: 13.5pt typography with 2.38" card height ensuring all quadrant text sits with ample padding
- Slide 09: Compact top-right badge pills (M1-M2, M3, M4-M5) so names never wrap and tasks start at y=0.68"
- Slide 10: Clean single-line metrics and grand closing banner
"""

import os
import re

BUILDER_PATH = os.path.abspath("presentation/scripts/build_executive_presentation.py")

with open(BUILDER_PATH, "r", encoding="utf-8") as f:
    content = f.read()

new_slide_code = '''
def slide01_title(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    # Top accent bar
    rect(s, 0, 0, SW, 0.12, INDIGO)
    # Left vertical accent block
    rect(s, MARGIN, 0.80, 0.10, 1.85, INDIGO)

    # Kicker
    _, tf = textbox(s, MARGIN + 0.35, 0.80, 11.0, 0.30)
    b = TextBuilder(tf)
    b.p("FAST SCHOOL OF COMPUTING  ·  ISLAMABAD  ·  BS FYP PROPOSAL DEFENSE", size=11, color=INDIGO, bold=True)

    # Main Title (Single-line in 31pt)
    _, tf = textbox(s, MARGIN + 0.35, 1.15, 11.4, 0.65)
    b = TextBuilder(tf)
    b.p("Patchwork: Autonomous Structural Program Repair", size=31, color=SLATE_900, bold=True, leading=1.0)

    # Subtitle
    _, tf = textbox(s, MARGIN + 0.35, 1.82, 11.4, 0.40)
    b = TextBuilder(tf)
    b.p("Compounding Isolated Innovations into Verified Synergies", size=18.5, color=SLATE_700)

    # Primary Research Objective Card
    py = 2.45
    ph = 1.45
    card(s, MARGIN, py, CONTENT_W, ph, accent=INDIGO, fill=CARD_FILL, line=BORDER)
    _, tf = textbox(s, MARGIN + 0.42, py + 0.16, CONTENT_W - 0.80, ph - 0.28)
    b = TextBuilder(tf)
    b.p("PRIMARY RESEARCH OBJECTIVE (FYP PROPOSAL §2)", size=10.5, color=INDIGO, bold=True, after=3)
    b.p("Isolate and quantify multi-factor synergy (M1–M4) under matched 245K context budget parity.",
        size=16.5, color=SLATE_900, bold=True, after=3)
    b.p("Controlled 2³ factorial ablation on SWE-bench Pro  ·  Testing H₀: β_REV = 0 vs. H₁: β_REV > 0",
        size=13, color=SLATE_700)

    # Team Roster Cards (3 clean vertical cards with full-width names)
    ty = 4.15
    th = 1.95
    members = [
        ("M. Abdullah Ali", "Student ID: 23i-2523", "LEAD: M1–M2 (RETRIEVAL)", "System & Problem Lead", INDIGO),
        ("M. Abdullah Aamir", "Student ID: 23i-2538", "LEAD: M3 (AST SURGERY)", "Methodology Lead", AMBER),
        ("M. Ibrahim Kiani", "Student ID: 23i-2536", "LEAD: M4–M5 (EVALUATION)", "Empirical & Evaluation Lead", EMERALD),
    ]
    mw = (CONTENT_W - 0.44) / 3
    for i, (name, roll, badge, role, accent) in enumerate(members):
        mx = MARGIN + i * (mw + 0.22)
        card(s, mx, ty, mw, th, accent=accent, fill=WHITE)
        _, tf = textbox(s, mx + 0.35, ty + 0.16, mw - 0.50, th - 0.28)
        b = TextBuilder(tf)
        b.p(name, size=16.5, color=SLATE_900, bold=True, after=2)
        b.p(roll, size=12, color=SLATE_500, after=6)
        chip_fill = INDIGO_TINT if accent == INDIGO else (EMERALD_TINT if accent == EMERALD else RGBColor(0xFE, 0xF3, 0xC7))
        chip(s, mx + 0.35, ty + 0.88, mw - 0.70, 0.34, badge,
             fill=chip_fill, text_color=accent, size=9, radius=0.5)
        _, tf = textbox(s, mx + 0.35, ty + 1.34, mw - 0.50, 0.45)
        b = TextBuilder(tf)
        b.p(role, size=12.5, color=accent, bold=True)

    # Bottom Footer Line
    fy = 6.35
    rect(s, MARGIN, fy - 0.08, CONTENT_W, 0.012, BORDER)
    _, tf = textbox(s, MARGIN, fy, 5.5, 0.35)
    b = TextBuilder(tf)
    b.p([("Supervisor:  ", {"size": 13, "bold": True, "color": SLATE_900}),
         ("Ms. Saira Qamar", {"size": 13, "color": SLATE_700})])

    chip(s, SW - MARGIN - 5.8, fy - 0.02, 5.8, 0.36,
         "DECLARED STREAM: STREAM A (RESEARCH-DERIVED) · OPERABLE SYSTEM",
         fill=INDIGO_TINT, text_color=INDIGO, size=9.5, radius=0.5)

    add_notes(s, *NOTES[1])
    return s


def slide02_problem(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, CARD_FILL)
    header(s, "02 · Problem & Users",
           "The Multi-File Failure Barrier",
           page=2, speaker=SPEAKERS[2])

    L, W = MARGIN, LEFT_COL_W
    # 3 Massive Hero Callout Cards
    h = 1.32
    gap = 0.16
    cards = [
        ("1,420 Grep Matches", "99.3% False-Positive Noise",
         "Full-text search floods context across 38 files", RUBY),
        ("245K Context Saturation", "Lost-in-the-Middle Collapse",
         "Excess tokens degrade reasoning fidelity and trigger timeouts", AMBER),
        ("78% Patch Rejection", "Hallucinated Diffs & Syntax Drift",
         "Brittle line offsets fail on multi-file structural edits", INDIGO),
    ]
    y = CONTENT_TOP
    for stat, title, sub, accent in cards:
        card(s, L, y, W, h, accent=accent, fill=WHITE)
        _, tf = textbox(s, L + 0.38, y + 0.12, W - 0.55, 0.45)
        b = TextBuilder(tf)
        b.p(stat, size=24, color=accent, bold=True, font=FONT_MONO)
        _, tf = textbox(s, L + 0.38, y + 0.58, W - 0.55, 0.65)
        b = TextBuilder(tf)
        b.p(title, size=15, color=SLATE_900, bold=True, after=2)
        b.p(sub, size=12.5, color=SLATE_700)
        y += h + gap

    # Bottom Impact Strip
    card(s, L, y + 0.02, W, 0.62, fill=INDIGO_TINT, line=INDIGO, accent=RUBY)
    _, tf = textbox(s, L + 0.35, y + 0.06, W - 0.55, 0.52, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p([("< 18.6% ", {"size": 15, "bold": True, "color": RUBY, "font": FONT_MONO}),
         ("SWE-bench Pro solve rate for naive agents without structural repair",
          {"size": 12, "color": SLATE_900, "bold": True})])

    add_video(s, "widget02_problem.mp4")
    add_notes(s, *NOTES[2])
    return s


def slide03_prior_art(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "03 · Prior Art & The Gap",
           "Literature Landscape and Evaluation Boundaries",
           page=3, speaker=SPEAKERS[3])

    cw = (CONTENT_W - 0.44) / 3
    ch = 3.65
    pillars = [
        ("STRUCTURAL RETRIEVAL", "CodeKG / RepoGraph", INDIGO, [
            ("SOTA Paradigm", "Flat keyword grep (SWE-agent)", SLATE_900, False),
            ("Critical Bottleneck", "99.3% false-positive noise across files", RUBY, False),
            ("Patchwork Mechanism", "Personalized PageRank on AST Graph", INDIGO, True),
            ("Quantified Metric", "32-Token Node Slice · 2.1 ms Query", SLATE_900, True),
        ]),
        ("LOSSLESS AST SURGERY", "LibCST / CodeStruct", AMBER, [
            ("SOTA Paradigm", "Unified diff strings (Aider)", SLATE_900, False),
            ("Critical Bottleneck", "Whitespace drift & invalid AST syntax", RUBY, False),
            ("Patchwork Mechanism", "Lossless concrete syntax modification", AMBER, True),
            ("Quantified Metric", "100% Compile Gate Precedes Disk", SLATE_900, True),
        ]),
        ("CLOSED-LOOP REPAIR", "Docker / TraceCoder", EMERALD, [
            ("SOTA Paradigm", "Blind whole-issue re-prompting", SLATE_900, False),
            ("Critical Bottleneck", "Zero stack frame fault localization", RUBY, False),
            ("Patchwork Mechanism", "Pytest Traceback → AST Node Mapping", EMERALD, True),
            ("Quantified Metric", "Deterministic Failure Context", SLATE_900, True),
        ]),
    ]
    for i, (kicker, title, accent, rows) in enumerate(pillars):
        px = MARGIN + i * (cw + 0.22)
        card(s, px, CONTENT_TOP, cw, ch, accent=accent, fill=CARD_FILL)
        _, tf = textbox(s, px + 0.35, CONTENT_TOP + 0.16, cw - 0.55, 0.65)
        b = TextBuilder(tf)
        b.p(kicker, size=11, color=accent, bold=True, after=2)
        b.p(title, size=18, color=SLATE_900, bold=True)

        ry = CONTENT_TOP + 0.88
        for rtitle, rdesc, col, is_bold in rows:
            _, tf = textbox(s, px + 0.35, ry, cw - 0.55, 0.62)
            b = TextBuilder(tf)
            b.p(rtitle.upper(), size=9.5, color=SLATE_500, bold=True, after=1)
            b.p(rdesc, size=13.5, color=col, bold=is_bold)
            ry += 0.66

    # Bottom Synthesis Callout
    sy = CONTENT_TOP + ch + 0.16
    card(s, MARGIN, sy, CONTENT_W, 0.90, fill=INDIGO_TINT, line=INDIGO, accent=INDIGO)
    _, tf = textbox(s, MARGIN + 0.40, sy + 0.12, CONTENT_W - 0.80, 0.66, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("THE FACTORIAL RESEARCH GAP", size=11, color=INDIGO, bold=True, after=2)
    b.p("All prior SOTA evaluated in isolation · Zero empirical evidence on multi-factor budget compounding under matched ceilings.",
        size=15, color=SLATE_900, bold=True)

    add_notes(s, *NOTES[3])
    return s


def slide04_literature(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "04 · R&D & Literature",
           "Foundational Research Pillars",
           page=4, speaker=SPEAKERS[4])

    cw = (CONTENT_W - 0.28) / 2
    ch = 1.95
    pillars = [
        ("01 · CodeKG (ASE '24)", "Structural Retrieval via Knowledge Graphs", INDIGO,
         "AST Directed Property Graph + Personalized PageRank",
         "Prunes 140+ noisy files to top-15 subgraph (<3.5K tokens)"),
        ("02 · LibCST (Meta / ACL '26)", "Lossless Concrete Syntax Tree Surgery", AMBER,
         "Lossless formatting round-trips + compile-gate verification",
         "Rejects 100% malformed syntax errors before disk commit"),
        ("03 · TraceCoder (ICSE '26)", "Localized Execution & Traceback Repair", EMERALD,
         "Pytest exception stack frames mapped directly to symbol nodes",
         "Eliminates blind re-prompting; preserves bounded token budget"),
        ("04 · Montgomery (IEEE TSE)", "Rigorous Factorial Experimental Design", RUBY,
         "Controlled 2³ factorial benchmark on SWE-bench Pro (8 arms)",
         "Binomial GLMM (Pass@1) + 3-way ANOVA (Tokens & Latency)"),
    ]
    pos = [
        (MARGIN, CONTENT_TOP),
        (MARGIN + cw + 0.28, CONTENT_TOP),
        (MARGIN, CONTENT_TOP + ch + 0.18),
        (MARGIN + cw + 0.28, CONTENT_TOP + ch + 0.18),
    ]
    for (title, sub, accent, mech, out), (px, py) in zip(pillars, pos):
        card(s, px, py, cw, ch, accent=accent, fill=CARD_FILL)
        _, tf = textbox(s, px + 0.38, py + 0.14, cw - 0.60, ch - 0.28)
        b = TextBuilder(tf)
        b.p(title, size=17, color=SLATE_900, bold=True, after=2)
        b.p(sub, size=11.5, color=accent, bold=True, after=6)
        b.p([("Mechanism: ", {"size": 13, "bold": True, "color": SLATE_900}),
             (mech, {"size": 13, "color": SLATE_700})], after=3)
        b.p([("Impact: ", {"size": 13, "bold": True, "color": SLATE_900}),
             (out, {"size": 13, "color": SLATE_700})])

    # Bottom Synthesis Strip
    sy = CONTENT_TOP + 2 * ch + 0.36
    card(s, MARGIN, sy, CONTENT_W, 0.64, fill=INDIGO, line=None, radius=0.12)
    _, tf = textbox(s, MARGIN + 0.35, sy + 0.08, CONTENT_W - 0.70, 0.48, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("Key Finding: Four foundational pillars validated in isolation — zero joint multi-factor study.",
        size=14, color=WHITE, bold=True, align=PP_ALIGN.CENTER)

    add_notes(s, *NOTES[4])
    return s


def slide05_challenge(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, CARD_FILL)
    header(s, "05 · Complex Computing Challenge",
           "Complex Computing Problem Formulation",
           page=5, speaker=SPEAKERS[5])

    L, W = MARGIN, LEFT_COL_W
    badges = [
        ("SEOUL ACCORD WP1 · DEPTH OF KNOWLEDGE",
         "Non-Linear 2³ Factorial State Space",
         "8 experimental arms isolating multi-factor interaction effects", INDIGO),
        ("SEOUL ACCORD WP3 · CONFLICTING REQUIREMENTS",
         "Strict 245K Context Budget Parity",
         "Fixed token ceilings force genuine algorithmic efficiency over prompt expansion", AMBER),
        ("SEOUL ACCORD WP6 · APPLICABLE STANDARDS",
         "Q1 SE Empirical Rigor",
         "Binomial GLMM with repository random intercepts (u_repo) + 3-way ANOVA", EMERALD),
    ]
    y = CONTENT_TOP
    h = 1.25
    gap = 0.16
    for kicker, title, desc, accent in badges:
        card(s, L, y, W, h, accent=accent, fill=WHITE)
        _, tf = textbox(s, L + 0.38, y + 0.12, W - 0.55, h - 0.24)
        b = TextBuilder(tf)
        b.p(kicker, size=10.5, color=accent, bold=True, after=2)
        b.p(title, size=16, color=SLATE_900, bold=True, after=2)
        b.p(desc, size=12.5, color=SLATE_700)
        y += h + gap

    # Pre-registered hypothesis card
    card(s, L, y + 0.02, W, 0.78, fill=INDIGO_TINT, line=INDIGO, accent=INDIGO)
    _, tf = textbox(s, L + 0.38, y + 0.08, W - 0.55, 0.62, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("PRE-REGISTERED STATISTICAL HYPOTHESIS", size=10, color=INDIGO, bold=True, after=2)
    b.p("Testing H₀: β_REV = 0  vs.  H₁: β_REV > 0  (Super-Additive Synergy)",
        size=14, color=SLATE_900, bold=True, font=FONT_MONO)

    add_video(s, "widget05_challenge.mp4")
    add_notes(s, *NOTES[5])
    return s


def slide06_architecture(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "06 · Proposed Solution & Objectives",
           "Modular Architecture and Research Objectives",
           page=6, speaker=SPEAKERS[6])

    L, W = MARGIN, LEFT_COL_W

    # Top Hero Objective Card (Optimized spacing so 320 Rollouts sits comfortably)
    c1_h = 1.82
    card(s, L, CONTENT_TOP, W, c1_h, accent=INDIGO, fill=CARD_FILL)
    _, tf = textbox(s, L + 0.38, CONTENT_TOP + 0.14, W - 0.55, c1_h - 0.26)
    b = TextBuilder(tf)
    b.p("FORMAL RESEARCH OBJECTIVE (FYP PROPOSAL §2)", size=10.5, color=INDIGO, bold=True, after=2)
    b.p("Isolate and quantify multi-factor synergy (M1–M4) under matched 245K context budgets.",
        size=15.5, color=SLATE_900, bold=True, after=2)
    b.p("Target: SWE-bench Pro  ·  N = 40 Stratified Issues (320 Rollouts)",
        size=12.5, color=INDIGO, bold=True)

    # Architecture Tiers Card
    c2_y = CONTENT_TOP + c1_h + 0.12
    c2_h = 2.14
    card(s, L, c2_y, W, c2_h, accent=EMERALD, fill=CARD_FILL)
    _, tf = textbox(s, L + 0.38, c2_y + 0.14, W - 0.55, c2_h - 0.28)
    b = TextBuilder(tf)
    b.p("TWO-TIER MODULAR ORCHESTRATION", size=10.5, color=EMERALD, bold=True, after=4)
    b.p("Tier 1: Forward Synthesis Pipeline", size=15, color=SLATE_900, bold=True, after=1)
    b.p("CodeKG Retrieval (M1) → Local Policy (M2) → LibCST Surgery (M3)", size=12.5, color=SLATE_700, after=5)
    b.p("Tier 2: Sandbox Verification & Closed Loop", size=15, color=SLATE_900, bold=True, after=1)
    b.p("Docker Sandbox (Pytest) → Traceback Mapping (M4) → Direct Loopback", size=12.5, color=SLATE_700)

    # Bottom Contribution Banner
    cy = c2_y + c2_h + 0.12
    card(s, L, cy, W, 0.58, fill=EMERALD, line=None, radius=0.12)
    _, tf = textbox(s, L + 0.25, cy + 0.05, W - 0.50, 0.48, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("First budget-matched structural pipeline & factorial benchmark on SWE-bench Pro.",
        size=12.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER)

    add_video(s, "widget06_architecture.mp4")
    add_notes(s, *NOTES[6])
    return s


def _metric_card(s, x, y, w, h, metric, label, desc, accent):
    card(s, x, y, w, h, accent=accent)
    _, tf = textbox(s, x + 0.38, y + 0.12, w - 0.55, 0.5)
    b = TextBuilder(tf)
    b.p([ (metric + "  ", {"size": 17, "bold": True, "color": accent, "font": FONT_MONO}),
          (label, {"size": 10.5, "bold": True, "color": SLATE_900})])
    _, tf = textbox(s, x + 0.38, y + 0.62, w - 0.55, h - 0.74)
    b = TextBuilder(tf)
    b.p(desc, size=9.5, color=SLATE_700, leading=1.24)


def slide07_feasibility(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, CARD_FILL)
    header(s, "07 · Feasibility Evidence",
           "Empirical Feasibility Evidence",
           page=7, speaker=SPEAKERS[7])

    L, W = MARGIN, LEFT_COL_W
    h = 1.25
    gap = 0.16
    cards = [
        ("COMMITTED DEFECT TARGET", "psf/requests 2.34.2",
         "3 real-world multi-file issues from SWE-bench Pro", INDIGO),
        ("LOCAL REPRODUCIBILITY", "100% Deterministic Run",
         "Reproduced locally via python benchmark.py (zero cloud API dependencies)", AMBER),
        ("SYNTACTIC COMPLIANCE GATE", "0 Malformed ASTs Saved",
         "stdlib-ast compile gate rejects 10/10 invalid candidate edits before disk write", EMERALD),
    ]
    y = CONTENT_TOP
    for kicker, title, desc, accent in cards:
        card(s, L, y, W, h, accent=accent, fill=WHITE)
        _, tf = textbox(s, L + 0.38, y + 0.12, W - 0.55, h - 0.24)
        b = TextBuilder(tf)
        b.p(kicker, size=10.5, color=accent, bold=True, after=2)
        b.p(title, size=18, color=SLATE_900, bold=True, after=2)
        b.p(desc, size=12.5, color=SLATE_700)
        y += h + gap

    # Interactive Dashboard Banner
    card(s, L, y + 0.02, W, 0.76, fill=INDIGO_TINT, line=INDIGO, accent=INDIGO)
    _, tf = textbox(s, L + 0.38, y + 0.08, W - 0.55, 0.60, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("INTERACTIVE WEB DASHBOARD", size=10, color=INDIGO, bold=True, after=2)
    b.p("python app.py  ·  Live demo: localhost:8000", size=14, color=INDIGO, bold=True, font=FONT_MONO)

    add_video(s, "widget07_feasibility.mp4")
    add_notes(s, *NOTES[7])
    return s


def slide08_evaluation(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "08 · Evaluation Plan & Governance",
           "Factorial Evaluation Framework and Governance",
           page=8, speaker=SPEAKERS[8])

    COL_W = (CONTENT_W - 0.32) / 2
    X1 = MARGIN
    X2 = MARGIN + COL_W + 0.32

    ch = 2.38
    gap = 0.14

    # Card 1 (Top-Left): Benchmark & Sampling
    c1_y = CONTENT_TOP
    card(s, X1, c1_y, COL_W, ch, accent=INDIGO, fill=CARD_FILL)
    _, tf = textbox(s, X1 + 0.38, c1_y + 0.14, COL_W - 0.60, ch - 0.28)
    b = TextBuilder(tf)
    b.p("BENCHMARK PROTOCOL & SAMPLING", size=10.5, color=INDIGO, bold=True, after=2)
    b.p("SWE-bench Pro Benchmark", size=19, color=SLATE_900, bold=True, after=3)
    b.p("• N = 40 Stratified GitHub Issue Instances", size=14, color=SLATE_900, bold=True, after=2)
    b.p("• 320 Complete Agent Rollouts (8 Arms × 40 Instances)", size=13, color=SLATE_700, after=2)
    b.p("• Strict 245K context and 45-minute timeout parity across all arms", size=12.5, color=INDIGO, bold=True)

    # Card 2 (Bottom-Left): Statistical Modeling
    c2_y = c1_y + ch + gap
    card(s, X1, c2_y, COL_W, ch, accent=EMERALD, fill=CARD_FILL)
    _, tf = textbox(s, X1 + 0.38, c2_y + 0.14, COL_W - 0.60, ch - 0.28)
    b = TextBuilder(tf)
    b.p("STATISTICAL RIGOR & INTERACTION MODELING", size=10.5, color=EMERALD, bold=True, after=2)
    b.p("GLMM & 3-Way ANOVA Pipeline", size=19, color=SLATE_900, bold=True, after=3)
    b.p("• Binomial GLMM modeling Pass@1 with repository random intercepts", size=14, color=SLATE_900, bold=True, after=2)
    b.p("• 3-way ANOVA measuring continuous token consumption and latency", size=13, color=SLATE_700, after=2)
    b.p("• Hypothesis test: H₀: β_REV = 0 at α = 0.05 with FDR correction", size=12.5, color=EMERALD, bold=True, font=FONT_MONO)

    # Card 3 (Top-Right): FAST §14 Classification
    card(s, X2, c1_y, COL_W, ch, accent=AMBER, fill=CARD_FILL)
    _, tf = textbox(s, X2 + 0.38, c1_y + 0.14, COL_W - 0.60, ch - 0.28)
    b = TextBuilder(tf)
    b.p("FAST §14 GENAI COMPLIANCE", size=10.5, color=AMBER, bold=True, after=2)
    b.p("External Dependency Classification", size=19, color=SLATE_900, bold=True, after=3)
    b.p("• Local Qwen3.8-27B Policy: Core-Assist (Permitted)", size=14, color=SLATE_900, bold=True, after=2)
    b.p("• Core-Replacement: 0% (Scientific contribution is orchestration)", size=13, color=SLATE_700, after=2)
    b.p("• $0 marginal cost execution on dedicated offline local GPU", size=12.5, color=AMBER, bold=True)

    # Card 4 (Bottom-Right): Replacement Test & Risks
    card(s, X2, c2_y, COL_W, ch, accent=RUBY, fill=CARD_FILL)
    _, tf = textbox(s, X2 + 0.38, c2_y + 0.14, COL_W - 0.60, ch - 0.28)
    b = TextBuilder(tf)
    b.p("INSTITUTIONAL GOVERNANCE & CONTROLS", size=10.5, color=RUBY, bold=True, after=2)
    b.p("Section 14 Replacement Test", size=19, color=SLATE_900, bold=True, after=3)
    b.p("• Contributions survive 100% intact if LLM backbone is swapped", size=14, color=EMERALD, bold=True, after=2)
    b.p("• Frozen temperature (τ = 0.2) + fixed seeds eliminate stochastic drift", size=13, color=SLATE_700, after=2)
    b.p("• Ephemeral Docker sandboxes with 4GB cgroups and 60s watchdogs", size=12.5, color=SLATE_700)

    add_notes(s, *NOTES[8])
    return s


def slide09_work_division(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "09 · Work Division & Milestones",
           "Team Ownership and Iteration Milestones",
           page=9, speaker=SPEAKERS[9])

    cw = (CONTENT_W - 0.44) / 3
    chh = 2.80
    members = [
        ("M. Abdullah Ali", "23i-2523 · System & Problem Lead", "M1–M2", INDIGO,
         "Tree-sitter AST Graph Extraction",
         "Personalized PageRank Subgraph Pruning",
         "SWE-bench Pro Slicing & Profiling"),
        ("M. Abdullah Aamir", "23i-2538 · Methodology Lead", "M3", AMBER,
         "LibCST Lossless AST Surgery",
         "compile() Gate & Diff Fallback Engine",
         "Empirical Methodology Synthesis"),
        ("M. Ibrahim Kiani", "23i-2536 · Empirical Lead", "M4–M5", EMERALD,
         "Traceback → CodeKG Node Mapping",
         "Docker Sandbox Orchestration & SQLite DB",
         "GLMM + 3-Way ANOVA Statistical Pipeline"),
    ]
    for i, (name, roll, badge, accent, t1, t2, t3) in enumerate(members):
        mx = MARGIN + i * (cw + 0.22)
        card(s, mx, CONTENT_TOP, cw, chh, accent=accent, fill=CARD_FILL)

        # Top row: Name on left, compact pill on right
        chip_fill = INDIGO_TINT if accent == INDIGO else (EMERALD_TINT if accent == EMERALD else RGBColor(0xFE, 0xF3, 0xC7))
        chip(s, mx + cw - 1.15, CONTENT_TOP + 0.16, 0.95, 0.32, badge,
             fill=chip_fill, text_color=accent, size=9.5, bold=True, radius=0.5)

        _, tf = textbox(s, mx + 0.35, CONTENT_TOP + 0.14, cw - 1.35, 0.55)
        b = TextBuilder(tf)
        b.p(name, size=16, color=SLATE_900, bold=True)

        _, tf = textbox(s, mx + 0.35, CONTENT_TOP + 0.52, cw - 0.50, 0.30)
        b = TextBuilder(tf)
        b.p(roll, size=11, color=SLATE_500)

        _, tf = textbox(s, mx + 0.35, CONTENT_TOP + 0.88, cw - 0.50, chh - 0.98)
        b = TextBuilder(tf)
        b.p(f"• {t1}", size=13, color=SLATE_900, bold=True, after=5)
        b.p(f"• {t2}", size=12.5, color=SLATE_700, after=5)
        b.p(f"• {t3}", size=12.5, color=SLATE_700)

    # Milestones Bar
    my2 = CONTENT_TOP + chh + 0.18
    milestones = [
        ("MID-1 · OCT 2026", "ON TRACK · POC VERIFIED", INDIGO,
         "M1–M3 Verified POC Pipeline", "3-issue retrieval & compile gate benchmark verified"),
        ("MID-2 · DEC 2026", "SCHEDULED", INDIGO_ACTIVE,
         "M4 Trace Repair & M5 8-Arm Harness", "Docker sandbox & timing pilot operational"),
        ("FINAL · MAY 2027", "TARGET DELIVERABLE", EMERALD,
         "320 Rollouts & Statistical Package", "GLMM / ANOVA analysis & open-source release"),
    ]
    for i, (m, status, accent, deliverable, desc) in enumerate(milestones):
        mx = MARGIN + i * (cw + 0.22)
        card(s, mx, my2, cw, 1.62, accent=accent, fill=WHITE)
        _, tf = textbox(s, mx + 0.35, my2 + 0.14, cw - 0.50, 1.34)
        b = TextBuilder(tf)
        b.p([ (m + "   ", {"size": 11.5, "bold": True, "color": accent, "font": FONT_MONO}),
              (status, {"size": 9, "bold": True, "color": SLATE_500})], after=2)
        b.p(deliverable, size=15, color=SLATE_900, bold=True, after=2)
        b.p(desc, size=12, color=SLATE_700)

    add_notes(s, *NOTES[9])
    return s


def slide10_ethics(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "10 · DEI, Ethics & Legal",
           "Ethics, Sustainability, and Legal Compliance",
           page=10, speaker=SPEAKERS[10])

    cw = (CONTENT_W - 0.44) / 3
    chh = 2.60
    items = [
        ("DEMOCRATIZATION & DEI", "$0 Marginal Cost", INDIGO,
         "Consumer Workstation Execution (Single RTX 3090)",
         "Enables top-tier SE agent research for low-resource universities globally."),
        ("GREEN AI & EFFICIENCY", "< 350W Peak Power", EMERALD,
         "Single Workstation vs. Multi-kW Cloud Datacenters",
         "41.4 tok/s sustained decode · Speculative decoding optimization."),
        ("IP & LEGAL COMPLIANCE", "Apache-2.0 Release", AMBER,
         "Independent Clean-Room Reimplementation of M3",
         "Strict compliance with copyleft SWE-bench Pro instances."),
    ]
    for i, (kicker, title, accent, stat, desc) in enumerate(items):
        mx = MARGIN + i * (cw + 0.22)
        card(s, mx, CONTENT_TOP, cw, chh, accent=accent, fill=CARD_FILL)
        _, tf = textbox(s, mx + 0.38, CONTENT_TOP + 0.16, cw - 0.58, chh - 0.32)
        b = TextBuilder(tf)
        b.p(kicker, size=11, color=accent, bold=True, after=3)
        b.p(title, size=21, color=SLATE_900, bold=True, after=4)
        b.p(stat, size=13.5, color=accent, bold=True, after=4)
        b.p(desc, size=12.5, color=SLATE_700)

    # Grand Closing Banner
    cy = CONTENT_TOP + chh + 0.30
    card(s, MARGIN, cy, CONTENT_W, 1.45, fill=INDIGO, line=None, radius=0.10)
    _, tf = textbox(s, MARGIN + 0.40, cy + 0.22, CONTENT_W - 0.80, 1.0, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("Patchwork: Compounding Isolated Innovations into Verified Synergies",
        size=22, color=WHITE, bold=True, align=PP_ALIGN.CENTER, leading=1.2, after=6)
    b.p("Department of Computer Science  ·  FAST School of Computing  ·  Islamabad",
        size=15, color=RGBColor(0xE5, 0xE7, 0xFB), align=PP_ALIGN.CENTER)

    add_notes(s, *NOTES[10])
    return s
'''

start_marker = "def slide01_title(prs):"
end_marker = "def main():"

start_idx = content.find(start_marker)
end_idx = content.find(end_marker)

if start_idx == -1 or end_idx == -1:
    raise RuntimeError(f"Could not locate markers: start_idx={start_idx}, end_idx={end_idx}")

updated_content = content[:start_idx] + new_slide_code.lstrip() + "\n\n" + content[end_idx:]

with open(BUILDER_PATH, "w", encoding="utf-8") as f:
    f.write(updated_content)

print(f"Successfully applied perfected slide builder functions in {BUILDER_PATH}")
