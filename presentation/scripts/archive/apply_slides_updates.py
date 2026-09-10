"""
apply_slides_updates.py
=======================
Applies comprehensive updates to presentation/scripts/build_executive_presentation.py:
1. Incorporates the 5 formal research objectives from Section 2 of FYP_Rough_Proposal.pdf
   onto Slide 6 alongside the two-tier architecture and contribution statement, and adds
   the primary factorial objective to Slide 1.
2. Removes all full prose sentences across all 10 slides; enforces bulleted fragments,
   metrics, and technical chips.
3. Eliminates all em dashes (—) and trailing weak phrases from slide titles.
"""

import re
import os

BUILDER_PATH = os.path.abspath("presentation/scripts/build_executive_presentation.py")

with open(BUILDER_PATH, "r", encoding="utf-8") as f:
    content = f.read()

# Replacement code for slide functions from slide01_title through slide10_ethics
new_slides_code = '''
def slide01_title(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    # Top brand accent bar
    rect(s, 0, 0, SW, 0.10, INDIGO)
    # Left vertical accent block
    rect(s, MARGIN, 0.95, 0.09, 1.9, INDIGO)

    _, tf = textbox(s, MARGIN + 0.3, 0.95, 11.0, 0.3)
    b = TextBuilder(tf)
    b.p("FYP PROPOSAL DEFENSE  ·  SEPTEMBER 2026", size=11, color=INDIGO, bold=True)

    _, tf = textbox(s, MARGIN + 0.3, 1.35, 11.6, 1.1)
    b = TextBuilder(tf)
    b.p("Patchwork: Autonomous Structural Program Repair", size=34, color=SLATE_900,
        bold=True, leading=1.05)

    _, tf = textbox(s, MARGIN + 0.3, 2.58, 11.2, 0.6)
    b = TextBuilder(tf)
    b.p([
        ("Graph Retrieval (Tree-sitter)  ·  AST Surgery (LibCST)  ·  Traceback Repair  ·  2³ Factorial Sweep  ·  SWE-bench Pro",
         {"size": 12.5, "color": INDIGO, "bold": True})
    ])

    # One-line problem card & Primary Research Objective
    cy = 3.42
    card(s, MARGIN, cy, CONTENT_W, 1.42, accent=RUBY)
    _, tf = textbox(s, MARGIN + 0.42, cy + 0.12, CONTENT_W - 0.75, 1.18)
    b = TextBuilder(tf)
    b.p("One-Line Problem Statement & Primary Objective", size=11, color=RUBY, bold=True, after=4)
    b.p([("• Core Bottleneck: ", {"size": 10.5, "bold": True, "color": SLATE_900}),
         ("Autonomous coding agents fail on multi-file repositories via naive grep and brittle text diffs",
          {"size": 10.5, "color": SLATE_700})], after=3)
    b.p([("• Critical Gap: ", {"size": 10.5, "bold": True, "color": SLATE_900}),
         ("Structural retrieval, editing, and repair only ever evaluated in isolation",
          {"size": 10.5, "color": SLATE_700})], after=3)
    b.p([("• Primary Objective: ", {"size": 10.5, "bold": True, "color": INDIGO}),
         ("Controlled 2³ factorial benchmark measuring multi-factor synergy under matched 245K budget parity",
          {"size": 10.5, "color": SLATE_900, "bold": True})])

    # Team cards
    ty = 5.06
    members = [
        ("M. Abdullah Ali", "23i-2523", "System & Problem Lead", INDIGO),
        ("M. Abdullah Aamir", "23i-2538", "Methodology & Architecture Lead", INDIGO_ACTIVE),
        ("M. Ibrahim Kiani", "23i-2536", "Empirical & Evaluation Lead", EMERALD),
    ]
    mw = (CONTENT_W - 0.44) / 3
    for i, (name, roll, role, accent) in enumerate(members):
        mx = MARGIN + i * (mw + 0.22)
        card(s, mx, ty, mw, 0.94, accent=accent)
        _, tf = textbox(s, mx + 0.42, ty + 0.12, mw - 0.6, 0.70)
        b = TextBuilder(tf)
        b.p(name, size=12, color=SLATE_900, bold=True, after=2)
        b.p(f"{roll}  ·  {role}", size=9.5, color=SLATE_500)

    _, tf = textbox(s, MARGIN, 6.16, 5.5, 0.3)
    b = TextBuilder(tf)
    b.p([("Supervisor:  ", {"size": 10.5, "bold": True, "color": SLATE_700}),
         ("Ms. Saira Qamar", {"size": 10.5, "color": SLATE_700})])

    chip(s, MARGIN + 6.0, 6.12, 5.7, 0.34,
         "DECLARED STREAM: STREAM A (RESEARCH-DERIVED) · OPERABLE SYSTEM DELIVERABLE",
         fill=INDIGO_TINT, text_color=INDIGO, size=8.5, radius=0.5)

    # Bottom stat strip
    stat_y = 6.62
    stats = ["SWE-bench Pro Benchmark", "8 Factorial Arms", "320 Rollouts",
             "245K-Token Fixed Budget", "GLMM + 3-Way ANOVA"]
    sw_ = (CONTENT_W - 4 * 0.16) / 5
    for i, st in enumerate(stats):
        chip(s, MARGIN + i * (sw_ + 0.16), stat_y, sw_, 0.42, st,
             fill=INDIGO_TINT, text_color=INDIGO, size=9, radius=0.5)
    add_notes(s, *NOTES[1])
    return s


def slide02_problem(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, CARD_FILL)
    header(s, "02 · Problem & Users",
           "The Multi-File Failure Barrier",
           page=2, speaker=SPEAKERS[2])

    L, W = MARGIN, LEFT_COL_W
    failures = [
        ("Retrieval Blindness (99.3% Noise)", RUBY, [
            ("1,420 Keyword Matches Across 38 Files", True),
            ("Full-text ripgrep floods 245K context ceiling", False),
            ("Trigger for Lost-in-the-Middle attention collapse", False),
        ]),
        ("Fragile String Surgery (35% Failures)", AMBER, [
            ("Unified Diff Drift on Whitespace & Comments", True),
            ("Brittle line-offset matching failing on refactors", False),
            ("High frequency of silent syntax errors and broken ASTs", False),
        ]),
        ("Unlocalized Repair Loops", INDIGO, [
            ("Whole-Issue Re-Prompting on Pytest Failures", True),
            ("Zero traceback localization to failing call stack frames", False),
            ("Rapid token and turn budget depletion without repair progress", False),
        ]),
    ]
    y = CONTENT_TOP
    h, gap = 1.30, 0.16
    for title, accent, bullets in failures:
        card(s, L, y, W, h, accent=accent)
        _, tf = textbox(s, L + 0.42, y + 0.12, W - 0.68, h - 0.24)
        b = TextBuilder(tf)
        b.p(title, size=12, color=SLATE_900, bold=True, after=4)
        for text, bold in bullets:
            b.p(text, size=9.5, color=SLATE_900 if bold else SLATE_700, bold=bold,
                bullet="•", bullet_color=accent, after=2)
        y += h + gap

    # Impact strip
    iy = y + 0.02
    card(s, L, iy, W, 0.68, fill=INDIGO_TINT, line=INDIGO, accent=RUBY)
    _, tf = textbox(s, L + 0.42, iy + 0.1, W - 0.68, 0.50, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p([("< 18.6% ", {"size": 13, "bold": True, "color": RUBY, "font": FONT_MONO}),
         ("SWE-bench Pro solve rate for naive agents  ·  Target: Platform & DevOps Teams  ·  UN SDG 9 Alignment",
          {"size": 9.5, "color": SLATE_900, "bold": True})], leading=1.2)

    add_video(s, "widget02_problem.mp4")
    add_notes(s, *NOTES[2])
    return s


def slide03_prior_art(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "03 · Prior Art & The Gap",
           "Literature Landscape and Evaluation Boundaries",
           page=3, speaker=SPEAKERS[3])

    cols = [3.05, 2.5, 2.5, 2.2, 1.48]
    x = MARGIN
    y = CONTENT_TOP + 0.05
    w = sum(cols)
    table_shape = s.shapes.add_table(6, 5, In(x), In(y), In(w), In(3.1))
    tbl = table_shape.table
    for i, cw in enumerate(cols):
        tbl.columns[i].width = In(cw)
    tbl.rows[0].height = In(0.42)
    for r in range(1, 6):
        tbl.rows[r].height = In(0.52)

    style_table(tbl)

    heads = ["System", "Retrieval", "Editing", "Repair", "Factorial Design"]
    for c, htxt in enumerate(heads):
        set_cell(tbl.cell(0, c), htxt, size=10.5, color=WHITE, bold=True,
                 fill=INDIGO, align=PP_ALIGN.LEFT if c else PP_ALIGN.LEFT)

    rows = [
        ("SWE-agent (ICLR 2024)", "Unstructured grep / find", "Unified diff string match",
         "None (blind re-prompt)", "No · single arm"),
        ("RepoGraph (ICLR 2025)", "Knowledge-graph PPR", "Unstructured diff string",
         "None (unlocalized)", "No · isolated retrieval"),
        ("CodeStruct (ACL 2026)", "Unstructured grep", "AST node surgery (LibCST)",
         "None (blind re-prompt)", "No · isolated editing"),
        ("TraceCoder (ICSE 2026)", "Unstructured grep", "Unstructured diff string",
         "Traceback → node map", "No · isolated repair"),
        ("Patchwork (Proposed)", "M1–M2: CodeKG + PPR",
         "M3: LibCST + compile gate", "M4: traceback → node",
         "YES · 2³ = 8 arms + ANOVA"),
    ]
    for r, row in enumerate(rows, start=1):
        ours = r == 5
        fill = EMERALD_TINT if ours else None
        for c, val in enumerate(row):
            set_cell(tbl.cell(r, c), val,
                     size=9.5 if c else 10,
                     color=SLATE_900 if ours else SLATE_700,
                     bold=(ours and c == 0) or (c == 0 and not ours),
                     font=FONT_MONO if c == 4 and ours else FONT,
                     fill=fill if ours else None)
            _set_cell_border(tbl.cell(r, c))

    # Gap callout
    gy = 5.46
    card(s, MARGIN, gy, CONTENT_W, 1.25, accent=INDIGO, fill=INDIGO_TINT, line=INDIGO)
    _, tf = textbox(s, MARGIN + 0.42, gy + 0.14, CONTENT_W - 0.75, 0.98)
    b = TextBuilder(tf)
    b.p("The Isolated-Evaluation Gap", size=11, color=INDIGO, bold=True, after=4)
    b.p("• Literature Boundary: Prior state-of-the-art isolates single structural stages while holding downstream agent stages naive",
        size=9.5, color=SLATE_900, bold=True, after=3)
    b.p("• Unmeasured Multi-Factor Risk: Zero empirical data on budget competition, redundant signals, or error compounding under matched token ceilings",
        size=9.5, color=SLATE_700, after=3)
    b.p("• Patchwork Factorial Contribution: First controlled 2³ factorial sweep isolating individual and joint interaction effects on SWE-bench Pro",
        size=9.5, color=SLATE_900, bold=True)
    add_notes(s, *NOTES[3])
    return s


def slide04_literature(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "04 · R&D & Literature",
           "Foundational Research Pillars",
           page=4, speaker=SPEAKERS[4])

    pillars = [
        ("01 · Structural Retrieval", INDIGO,
         "RepoGraph (ICLR'25) · LocAgent (ACL'25)",
         [("Tree-sitter directed property graph extraction", True),
          ("Personalized PageRank subgraph pruning (<3.5K tokens)", False),
          ("99.3% reduction in lexical retrieval noise", False)]),
        ("02 · Structured Editing", AMBER,
         "CodeStruct (ACL'26) · LibCST",
         [("Concrete syntax tree surgery via LibCST", True),
          ("Lossless comment and indentation formatting round-trips", False),
          ("Compile-gate verification preceding disk write", False)]),
        ("03 · Execution Repair", EMERALD,
         "TraceCoder (ICSE'26) · InterCode",
         [("Automated pytest failure traceback parsing", True),
          ("Stack frame mapping directly onto CodeKG symbol nodes", False),
          ("Localized context re-injection under bounded budget", False)]),
        ("04 · Empirical Methodology", RUBY,
         "Montgomery · Kitchenham (IEEE TSE)",
         [("Controlled 2³ full factorial experimental design", True),
          ("Binomial GLMM with repository random intercepts", False),
          ("3-way ANOVA modeling token and latency efficiency", False)]),
    ]
    cw = (CONTENT_W - 0.24) / 2
    ch = 1.86
    pos = [(MARGIN, CONTENT_TOP), (MARGIN + cw + 0.24, CONTENT_TOP),
           (MARGIN, CONTENT_TOP + ch + 0.24), (MARGIN + cw + 0.24, CONTENT_TOP + ch + 0.24)]
    for (title, accent, refs, bullets), (px, py) in zip(pillars, pos):
        card(s, px, py, cw, ch, accent=accent)
        _, tf = textbox(s, px + 0.42, py + 0.14, cw - 0.68, ch - 0.28)
        b = TextBuilder(tf)
        b.p(title, size=12.5, color=SLATE_900, bold=True, after=2)
        b.p(refs, size=9, color=accent, bold=True, after=5, font=FONT_MONO)
        for text, bold in bullets:
            b.p(text, size=9.5, color=SLATE_900 if bold else SLATE_700, bold=bold,
                bullet="•", bullet_color=accent, after=2)

    # Takeaway strip
    ty = CONTENT_TOP + 2 * ch + 0.48
    card(s, MARGIN, ty, CONTENT_W, 0.62, fill=INDIGO, line=None, radius=0.16)
    _, tf = textbox(s, MARGIN + 0.3, ty + 0.08, CONTENT_W - 0.6, 0.46,
                    anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p([("Key Literature Finding: ", {"size": 11, "bold": True, "color": WHITE}),
         ("Individual modules validated in isolation; joint multi-factor compounding unmeasured.",
          {"size": 11, "color": RGBColor(0xE5, 0xE7, 0xFB)})], leading=1.15)
    add_notes(s, *NOTES[4])
    return s


def slide05_challenge(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, CARD_FILL)
    header(s, "05 · Complex Computing Challenge",
           "Complex Computing Problem Formulation",
           page=5, speaker=SPEAKERS[5])

    L, W = MARGIN, LEFT_COL_W
    factors = [
        ("Interdependent Multi-Factor Coupling (Seoul Accord #8)", INDIGO, [
            ("Non-linear closed feedback loops across pipeline stages", True),
            ("Retrieval precision shifts candidate diff distributions", False),
            ("Downstream syntax errors mutate runtime stack traces", False),
        ]),
        ("Conflicting Requirements & Budget Parity (Seoul Accord #1)", AMBER, [
            ("Structural precision vs. token budget consumption", True),
            ("Strict 245K context and 45-minute timeout parity across all 8 arms", False),
            ("Isolating true algorithmic value from raw prompt expansion", False),
        ]),
        ("Depth of Analysis & Empirical Rigor (Seoul Accord #2, #5)", EMERALD, [
            ("Binomial GLMM modeling with repository random intercepts (u_repo)", True),
            ("3-way ANOVA evaluating token consumption and latency efficiency", False),
            ("Benjamini-Hochberg FDR correction (q = 0.05) across 28 contrasts", False),
        ]),
    ]
    y = 1.74
    h, gap = 1.10, 0.12
    for title, accent, bullets in factors:
        card(s, L, y, W, h, accent=accent)
        _, tf = textbox(s, L + 0.42, y + 0.08, W - 0.68, h - 0.16)
        b = TextBuilder(tf)
        b.p(title, size=11, color=SLATE_900, bold=True, after=2)
        for text, bold in bullets:
            b.p(text, size=9.2, color=SLATE_900 if bold else SLATE_700, bold=bold,
                bullet="•", bullet_color=accent, after=1)
        y += h + gap

    # 8 factorial arms (4 x 2 chip grid)
    gy = y + 0.08
    _, tf = textbox(s, L, gy, W, 0.24)
    b = TextBuilder(tf)
    b.p("FACTORIAL DESIGN SPACE  ·  M1 Ret × M3 Edit × M4 Repair (2³ = 8 Arms)", size=8.5, color=SLATE_500, bold=True)
    arms = [
        ("000", "CONTROL", SLATE_500),
        ("100", "RETRIEVAL", INDIGO),
        ("010", "EDITING", AMBER),
        ("001", "REPAIR", EMERALD),
        ("110", "PAIR", SLATE_700),
        ("101", "PAIR", SLATE_700),
        ("011", "PAIR", SLATE_700),
        ("111", "FULL PATCHWORK", INDIGO),
    ]
    cw = (W - 3 * 0.12) / 4
    ch = 0.46
    ay = gy + 0.26
    for i, (code, tag, col) in enumerate(arms):
        ax = L + (i % 4) * (cw + 0.12)
        ay_i = ay + (i // 4) * (ch + 0.10)
        rect(s, ax, ay_i, cw, ch, WHITE, line=BORDER, rounded=True, radius=0.18)
        _, tf = textbox(s, ax + 0.06, ay_i, cw - 0.12, ch, anchor=MSO_ANCHOR.MIDDLE)
        b = TextBuilder(tf)
        b.p([ (code + "  ", {"size": 10, "bold": True, "color": col, "font": FONT_MONO}),
              (tag, {"size": 7, "color": SLATE_500, "bold": True})],
            align=PP_ALIGN.CENTER, leading=1.0)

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

    # Card 1: 5 Formal Research Objectives (FYP Proposal PDF §2)
    c1_h = 1.95
    card(s, L, CONTENT_TOP, W, c1_h, accent=INDIGO)
    _, tf = textbox(s, L + 0.38, CONTENT_TOP + 0.12, W - 0.6, c1_h - 0.22)
    b = TextBuilder(tf)
    b.p("Five Formal Research Objectives (FYP Proposal §2)", size=11, color=INDIGO, bold=True, after=4)
    objectives = [
        ("1. Modular Reproduction: ", "Independently toggleable M1–M4 modules faithful to literature"),
        ("2. Budget-Matched Pipeline: ", "Shared 245K context and turn budget across all arms"),
        ("3. 2³ Factorial Benchmark: ", "Controlled 8-configuration ablation sweep on SWE-bench Pro"),
        ("4. Statistical Characterization: ", "Binomial GLMM, 3-way ANOVA, and failure taxonomy"),
        ("5. Production Packaging: ", "Installable CLI and MCP Server artifact release"),
    ]
    for tag, desc in objectives:
        b.p([(tag, {"size": 9.2, "bold": True, "color": SLATE_900}),
             (desc, {"size": 9.2, "color": SLATE_700})], after=2)

    # Card 2: Two-Tier Closed-Loop Architecture
    c2_y = CONTENT_TOP + c1_h + 0.14
    c2_h = 1.95
    card(s, L, c2_y, W, c2_h, accent=EMERALD)
    _, tf = textbox(s, L + 0.38, c2_y + 0.12, W - 0.6, c2_h - 0.22)
    b = TextBuilder(tf)
    b.p("Two-Tier Closed-Loop System Architecture", size=11, color=EMERALD, bold=True, after=4)
    tiers = [
        ("• Tier 1 (Forward): ", "M1–M2 (Tree-sitter CodeKG) → Qwen-27B Local Policy → M3 (LibCST Surgery)"),
        ("• Tier 2 (Feedback): ", "Docker Sandbox (Pytest) → M4 (Traceback Repair) → M5 (Factorial Harness)"),
        ("• Closed-Loop Repair: ", "M4 maps pytest failure frames to CodeKG nodes for direct re-synthesis"),
        ("• Budget Invariant: ", "Identical 245K context window and 45-minute timeout across all 8 arms"),
    ]
    for tag, desc in tiers:
        b.p([(tag, {"size": 9.2, "bold": True, "color": SLATE_900}),
             (desc, {"size": 9.2, "color": SLATE_700})], after=2)

    # Core contribution strip
    cy = c2_y + c2_h + 0.14
    card(s, L, cy, W, 0.62, fill=EMERALD, line=None, radius=0.16)
    _, tf = textbox(s, L + 0.28, cy + 0.06, W - 0.5, 0.5, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("Core Contribution: First budget-controlled structural orchestration pipeline and empirical factorial benchmark on SWE-bench Pro.",
        size=9.5, color=WHITE, bold=True, leading=1.2)

    add_video(s, "widget06_architecture.mp4")
    add_notes(s, *NOTES[6])
    return s


def _metric_card(s, x, y, w, h, metric, label, desc, accent):
    card(s, x, y, w, h, accent=accent)
    _, tf = textbox(s, x + 0.42, y + 0.12, w - 0.62, 0.5)
    b = TextBuilder(tf)
    b.p([ (metric + "  ", {"size": 17, "bold": True, "color": accent, "font": FONT_MONO}),
          (label, {"size": 10, "bold": True, "color": SLATE_900})])
    _, tf = textbox(s, x + 0.42, y + 0.62, w - 0.62, h - 0.76)
    b = TextBuilder(tf)
    b.p(desc, size=9.5, color=SLATE_700, leading=1.24)


def slide07_feasibility(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, CARD_FILL)
    header(s, "07 · Feasibility Evidence",
           "Empirical Feasibility Evidence",
           page=7, speaker=SPEAKERS[7])

    L, W = MARGIN, LEFT_COL_W
    cw = (W - 0.16) / 2
    ch = 1.56
    _metric_card(s, L, CONTENT_TOP, cw, ch, "787 / 864", "AST Nodes & Call Edges",
                 "Tree-sitter extraction on psf/requests 2.34.2 (0.1s build time)",
                 INDIGO)
    _metric_card(s, L + cw + 0.16, CONTENT_TOP, cw, ch, "#1 · #4 · #8", "True-Fix Node Ranks",
                 "Keyword-seeded PPR across 3 real issues (~5ms query latency)",
                 AMBER)
    _metric_card(s, L, CONTENT_TOP + ch + 0.16, cw, ch, "10 / 10", "AST Syntax Rejections",
                 "100% malformed mutations caught by stdlib-ast compile gate",
                 EMERALD)
    _metric_card(s, L + cw + 0.16, CONTENT_TOP + ch + 0.16, cw, ch, "4GB / 60s", "Isolated Docker Sandbox",
                 "Isolated container environment with pytest telemetry collection",
                 RUBY)

    # Sweep strip
    sy = CONTENT_TOP + 2 * ch + 0.34
    card(s, L, sy, W, 0.6, fill=INDIGO_TINT, line=INDIGO)
    _, tf = textbox(s, L + 0.28, sy + 0.06, W - 0.5, 0.48, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("Committed POC Telemetry: python benchmark.py on psf/requests  ·  Live demo: localhost:8000",
        size=9.5, color=INDIGO, bold=True, leading=1.2)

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

    # ── LEFT COLUMN: Empirical Evaluation Plan ──────────────────────────────
    _, tf = textbox(s, X1, CONTENT_TOP - 0.22, COL_W, 0.26)
    b = TextBuilder(tf)
    b.p("EMPIRICAL EVALUATION PLAN  ·  Q1 SE & SEOUL ACCORD RIGOR",
        size=9.5, color=INDIGO, bold=True)

    # Card 1: Benchmark & Stratified Sampling
    c1_y = CONTENT_TOP + 0.1
    card(s, X1, c1_y, COL_W, 2.05, accent=INDIGO)
    _, tf = textbox(s, X1 + 0.38, c1_y + 0.14, COL_W - 0.6, 1.8)
    b = TextBuilder(tf)
    b.p("SWE-bench Pro Benchmark & Sampling", size=12.5, color=SLATE_900, bold=True, after=4)
    b.p("• 731 authentic, copyleft-clean GitHub issues across diverse ecosystems",
        size=9.5, color=SLATE_700, leading=1.24, after=3)
    b.p("• Stratified sample: N = 40 representative issue instances",
        size=9.5, color=SLATE_700, leading=1.24, after=3)
    b.p([("• Total Evaluation Budget: ", {"size": 9.5, "color": SLATE_700}),
         ("320 complete agent rollouts", {"size": 9.5, "bold": True, "color": SLATE_900}),
         (" under matched 245K context and 45-minute timeout parity", {"size": 9.5, "color": SLATE_700})],
        leading=1.24)

    # Card 2: Statistical Rigor & Hypotheses
    c2_y = c1_y + 2.22
    card(s, X1, c2_y, COL_W, 2.35, accent=EMERALD)
    _, tf = textbox(s, X1 + 0.38, c2_y + 0.14, COL_W - 0.6, 2.1)
    b = TextBuilder(tf)
    b.p("Statistical Rigor & Interaction Modeling", size=12.5, color=SLATE_900, bold=True, after=4)
    b.p([("• Primary Response (Pass@1): ", {"size": 9.5, "bold": True, "color": SLATE_900}),
         ("Binomial Generalized Linear Mixed Model (GLMM) with repository random intercepts (u_repo)",
          {"size": 9.5, "color": SLATE_700})], leading=1.24, after=4)
    b.p([("• Efficiency Modeling: ", {"size": 9.5, "bold": True, "color": SLATE_900}),
         ("3-way ANOVA measuring continuous token consumption and wall-clock latency across R, E, and V main effects",
          {"size": 9.5, "color": SLATE_700})], leading=1.24, after=4)
    b.p([("• Hypothesis Testing: ", {"size": 9.5, "bold": True, "color": SLATE_900}),
         ("Testing H₀: β_REV = 0 at α = 0.05 with Benjamini-Hochberg False Discovery Rate (FDR, q = 0.05) correction",
          {"size": 9.5, "color": SLATE_700})], leading=1.24)

    # ── RIGHT COLUMN: FAST §14 GenAI Boundary, Ownership & Risks ───────────
    _, tf = textbox(s, X2, CONTENT_TOP - 0.22, COL_W, 0.26)
    b = TextBuilder(tf)
    b.p("GENAI BOUNDARY, OWNERSHIP & RISKS  ·  FAST §14 COMPLIANCE",
        size=9.5, color=AMBER, bold=True)

    # Card 3: External Dependency Classification (FAST §14)
    card(s, X2, c1_y, COL_W, 2.05, accent=INDIGO)
    _, tf = textbox(s, X2 + 0.38, c1_y + 0.14, COL_W - 0.6, 1.8)
    b = TextBuilder(tf)
    b.p("FAST §14 GenAI Boundary & Classification", size=12.5, color=SLATE_900, bold=True, after=4)
    b.p([("• Support (Disclosed): ", {"size": 9.5, "bold": True, "color": SLATE_900}),
         ("Tree-sitter, LibCST, Docker, Pytest, SQLite — standard infrastructure under open licenses",
          {"size": 9.5, "color": SLATE_700})], leading=1.24, after=3)
    b.p([("• Core-Assist (Permitted): ", {"size": 9.5, "bold": True, "color": INDIGO}),
         ("Local Qwen3.8-27B LLM policy — operates at $0 marginal cost; outputs validated by compile and pytest gates",
          {"size": 9.5, "color": SLATE_700})], leading=1.24, after=3)
    b.p([("• Core-Replacement (0%): ", {"size": 9.5, "bold": True, "color": RUBY}),
         ("NONE. The scientific contribution is the structural orchestration pipeline and 2³ factorial framework",
          {"size": 9.5, "color": SLATE_700})], leading=1.24)

    # Card 4: Replacement Test & Technical Risk Controls
    card(s, X2, c2_y, COL_W, 2.35, accent=AMBER)
    _, tf = textbox(s, X2 + 0.38, c2_y + 0.14, COL_W - 0.6, 2.1)
    b = TextBuilder(tf)
    b.p("Section 14 Replacement Test & Risk Mitigation", size=12.5, color=SLATE_900, bold=True, after=4)
    b.p([("• Section 14 Replacement Test: ", {"size": 9.5, "bold": True, "color": EMERALD}),
         ("If Qwen is swapped for DeepSeek-Coder or Claude, Patchwork's claimed contributions survive 100% intact",
          {"size": 9.5, "color": SLATE_700})], leading=1.24, after=4)
    b.p([("• Risk 1 (LLM Stochasticity): ", {"size": 9.5, "bold": True, "color": SLATE_900}),
         ("Frozen temperature (τ = 0.2) + fixed random seeds; offline local weights eliminate API drift",
          {"size": 9.5, "color": SLATE_700})], leading=1.24, after=4)
    b.p([("• Risk 2 (Container Flakiness): ", {"size": 9.5, "bold": True, "color": SLATE_900}),
         ("Ephemeral Docker sandboxes with 4GB cgroups, 60s hard watchdogs, and automatic retry",
          {"size": 9.5, "color": SLATE_700})], leading=1.24)

    add_notes(s, *NOTES[8])
    return s


def slide09_work_division(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "09 · Work Division & Milestones",
           "Team Ownership and Iteration Milestones",
           page=9, speaker=SPEAKERS[9])

    members = [
        ("M. Abdullah Ali", "23i-2523 · System & Problem Lead", "M1–M2", INDIGO,
         ["Tree-sitter AST extraction & directed property graph construction",
          "Personalized PageRank & degree-discounted subgraph pruning",
          "SWE-bench Pro ingestion, repository slicing & baseline profiling"]),
        ("M. Abdullah Aamir", "23i-2538 · Methodology & Architecture Lead", "M3", AMBER,
         ["LibCST surgical transformations with lossless formatting round-trips",
          "compile(code) verification gate + two-tier diff fallback engine",
          "Empirical methodology & systematic literature synthesis"]),
        ("M. Ibrahim Kiani", "23i-2536 · Empirical & Evaluation Lead", "M4–M5", EMERALD,
         ["Traceback → CodeKG node mapping & Docker sandbox orchestration",
          "M5 8-configuration factorial harness + SQLite telemetry DB",
          "GLMM + 3-way ANOVA statistical analysis pipeline"]),
    ]
    cw = (CONTENT_W - 2 * 0.22) / 3
    chh = 2.78
    for i, (name, roll, badge, accent, tasks) in enumerate(members):
        mx = MARGIN + i * (cw + 0.22)
        my = CONTENT_TOP
        card(s, mx, my, cw, chh, accent=accent)
        chip(s, mx + cw - 1.18, my + 0.16, 0.96, 0.34, f"LEAD: {badge}",
             fill=accent, text_color=WHITE, size=8.5, radius=0.5)
        _, tf = textbox(s, mx + 0.4, my + 0.14, cw - 1.5, 0.62)
        b = TextBuilder(tf)
        b.p(name, size=12.5, color=SLATE_900, bold=True, after=1)
        b.p(roll, size=8.5, color=SLATE_500)
        _, tf = textbox(s, mx + 0.4, my + 0.78, cw - 0.62, chh - 0.95)
        b = TextBuilder(tf)
        for t in tasks:
            b.p(t, size=9.5, color=SLATE_700, leading=1.22, after=5,
                bullet="•", bullet_color=accent)

    # Milestones
    my2 = CONTENT_TOP + chh + 0.22
    _, tf = textbox(s, MARGIN, my2 - 0.02, 3.0, 0.26)
    b = TextBuilder(tf)
    b.p("MILESTONES", size=9.5, color=SLATE_500, bold=True)
    milestones = [
        ("MID-1 · OCT 2026", "M1–M3 pipeline integrated; committed POC benchmark verified",
         INDIGO, "ON TRACK · POC VERIFIED"),
        ("MID-2 · DEC 2026", "M4 trace repair integrated; M5 8-config harness; timing pilot complete",
         INDIGO_ACTIVE, "SCHEDULED"),
        ("FINAL · MAY 2027", "320 rollouts executed; GLMM + 3-way ANOVA; thesis & CLI package release",
         EMERALD, "TARGET DELIVERABLE"),
    ]
    for i, (m, desc, accent, status) in enumerate(milestones):
        mx = MARGIN + i * (cw + 0.22)
        card(s, mx, my2 + 0.28, cw, 0.98, accent=accent, fill=CARD_FILL)
        _, tf = textbox(s, mx + 0.4, my2 + 0.38, cw - 0.62, 0.78)
        b = TextBuilder(tf)
        b.p([ (m + "   ", {"size": 10, "bold": True, "color": accent, "font": FONT_MONO}),
              (status, {"size": 8, "bold": True, "color": SLATE_500})], after=2)
        b.p(desc, size=9, color=SLATE_700, leading=1.2)
    add_notes(s, *NOTES[9])
    return s


def slide10_ethics(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "10 · DEI, Ethics & Legal",
           "Ethics, Sustainability, and Legal Compliance",
           page=10, speaker=SPEAKERS[10])

    items = [
        ("Diversity, Equity & Inclusion", INDIGO, [
            ("$0 marginal cost execution on consumer workstation (single RTX 3090)", True),
            ("780,454 tokens processed locally at $0.00 during feasibility spike", False),
            ("Democratizes cutting-edge SE agent research for low-resource labs globally", False),
        ]),
        ("Environmental Sustainability (Green AI)", EMERALD, [
            ("350W peak workstation TDP vs multi-kW cloud datacenter clusters", True),
            ("41.4 tok/s sustained decode · 3,588 tok/s warm prefill", False),
            ("45.5% DFlash2 speculative decoding draft acceptance rate", False),
        ]),
        ("Legal Compliance & IP Integrity", AMBER, [
            ("Benchmark restricted to copyleft-clean SWE-bench Pro instances", True),
            ("M3 clean-room reimplementation released under Apache-2.0", False),
            ("Strict compliance with CodeStruct CC-BY-NC license boundaries", False),
        ]),
    ]
    cw = (CONTENT_W - 2 * 0.22) / 3
    chh = 2.5
    for i, (title, accent, bullets) in enumerate(items):
        mx = MARGIN + i * (cw + 0.22)
        card(s, mx, CONTENT_TOP, cw, chh, accent=accent)
        _, tf = textbox(s, mx + 0.4, CONTENT_TOP + 0.18, cw - 0.64, chh - 0.36)
        b = TextBuilder(tf)
        b.p(title, size=12.5, color=SLATE_900, bold=True, after=8)
        for text, bold in bullets:
            b.p(text, size=9.5, color=SLATE_900 if bold else SLATE_700, bold=bold,
                bullet="•", bullet_color=accent, after=4)

    # Closing panel
    cy = CONTENT_TOP + chh + 0.3
    card(s, MARGIN, cy, CONTENT_W, 1.16, fill=INDIGO, line=None, radius=0.1)
    _, tf = textbox(s, MARGIN + 0.4, cy + 0.18, CONTENT_W - 0.8, 0.8,
                    anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("Patchwork: Compounding Isolated Innovations into Verified Synergies",
        size=14, color=WHITE, bold=True, align=PP_ALIGN.CENTER, leading=1.25, after=4)
    b.p("Department of Computer Science  ·  FAST School of Computing  ·  Islamabad", size=11,
        color=RGBColor(0xE5, 0xE7, 0xFB), align=PP_ALIGN.CENTER)
    add_notes(s, *NOTES[10])
    return s
'''

# Find the start of slide01_title and the end of slide10_ethics
start_match = re.search(r'def slide01_title\(prs\):', content)
end_match = re.search(r'def main\(\):', content)

if not start_match or not end_match:
    raise ValueError("Could not locate slide functions in build_executive_presentation.py")

prefix = content[:start_match.start()]
suffix = content[end_match.start():]

updated_content = prefix + new_slides_code.strip() + "\n\n\n" + suffix

with open(BUILDER_PATH, "w", encoding="utf-8") as f:
    f.write(updated_content)

print("Successfully applied slide updates to build_executive_presentation.py")
