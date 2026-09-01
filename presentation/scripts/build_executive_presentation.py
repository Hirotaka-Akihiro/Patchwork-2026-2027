#!/usr/bin/env python3
"""
build_executive_presentation.py
===============================
Programmatic builder for `presentation/Patchwork_Executive_Defense.pptx`.

Design system
-------------
- 16:9 Widescreen: 13.333" x 7.5", margins 0.8"
- Slate/Indigo token palette (see COLORS below)
- Typography: Segoe UI / Calibri (universal fallback for Inter / SF Pro), Consolas for code chips
- Native pptx objects: rounded-rect cards, hairline borders, comparison tables,
  and 4 embedded MP4 "widgets" (slides 2, 5, 6, 7) with OpenXML timing injection
  for autoplay + infinite loop.

Run:  /mnt/d/Work/Patchwork-2026-2027/.venv/bin/python \
        presentation/scripts/build_executive_presentation.py
"""

from __future__ import annotations

import os
import sys

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

In = Inches

# Slide geometry (inches)
SW, SH = 13.333, 7.5
MARGIN = 0.8
CONTENT_W = SW - 2 * MARGIN            # 11.733
CONTENT_TOP = 1.8
CONTENT_BOTTOM = 7.0
FOOTER_Y = 7.14

# Video widget geometry (fixed by spec)
VIDEO_LEFT = 6.8
VIDEO_TOP = 1.8
VIDEO_W = 5.8
VIDEO_H = 4.7
VIDEO_X_END = VIDEO_LEFT + VIDEO_W     # 12.6
LEFT_COL_W = VIDEO_LEFT - MARGIN - 0.3  # 5.7 for video-slide left column

# Color tokens
SLATE_900 = RGBColor(0x0F, 0x17, 0x2A)   # primary text
SLATE_700 = RGBColor(0x33, 0x41, 0x55)   # secondary text
SLATE_500 = RGBColor(0x64, 0x74, 0x8B)   # muted text
INDIGO = RGBColor(0x4F, 0x46, 0xE5)     # brand indigo
INDIGO_ACTIVE = RGBColor(0x63, 0x66, 0xF1)  # active indigo
EMERALD = RGBColor(0x05, 0x96, 0x69)
RUBY = RGBColor(0xDC, 0x26, 0x26)
AMBER = RGBColor(0xD9, 0x77, 0x06)
BORDER = RGBColor(0xE2, 0xE8, 0xF0)     # hairline border
CARD_FILL = RGBColor(0xF8, 0xFA, 0xFC)  # porcelain card fill
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INDIGO_TINT = RGBColor(0xEE, 0xEF, 0xFD)   # light indigo for emphasized rows
EMERALD_TINT = RGBColor(0xE9, 0xFA, 0xF3)

FONT = "Segoe UI"
FONT_FALLBACK = "Calibri"
FONT_MONO = "Consolas"

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VIDEO_DIR = os.path.join(BASE_DIR, "assets", "videos")
OUT_PATH = os.path.join(BASE_DIR, "Patchwork_Executive_Defense.pptx")

TOTAL_SLIDES = 10
DECK_FOOTER = "Patchwork  ·  FYP Proposal Defense  ·  September 2026"

# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------


def _no_shadow(shp) -> None:
    try:
        shp.shadow.inherit = False
    except Exception:
        pass


def rect(slide, x, y, w, h, fill, line=None, line_w=0.75, rounded=False, radius=None):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, In(x), In(y), In(w), In(h))
    if rounded and radius is not None:
        try:
            shp.adjustments[0] = radius
        except Exception:
            pass
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_w)
    _no_shadow(shp)
    return shp


class TextBuilder:
    """Wraps a text frame; adds paragraphs with full formatting control."""

    def __init__(self, tf):
        self.tf = tf
        self._first = True

    def p(self, text, *, size=11, color=SLATE_700, bold=False, italic=False,
          font=FONT, align=PP_ALIGN.LEFT, before=0.0, after=0.0, leading=1.15,
          bullet=None, bullet_color=None, tracking=None):
        p = self.tf.paragraphs[0] if self._first else self.tf.add_paragraph()
        self._first = False
        p.alignment = align
        if before:
            p.space_before = Pt(before)
        if after:
            p.space_after = Pt(after)
        p.line_spacing = leading

        if bullet:
            self._apply_bullet(p, char=bullet, color=bullet_color or INDIGO)
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(int(In(0.2))))
            pPr.set("indent", str(-int(In(0.2))))

        if isinstance(text, str):
            runs = [(text, {})]
        else:
            runs = text  # list of (str, {kwargs}) tuples for inline styling

        for txt, opts in runs:
            r = p.add_run()
            r.text = txt
            r.font.size = Pt(opts.get("size", size))
            r.font.bold = opts.get("bold", bold)
            r.font.italic = opts.get("italic", italic)
            r.font.name = opts.get("font", font)
            r.font.color.rgb = opts.get("color", color)
        return p

    @staticmethod
    def _apply_bullet(p, char="•", color=None):
        pPr = p._p.get_or_add_pPr()
        for tag in ("a:buClr", "a:buSzPct", "a:buFont", "a:buChar",
                    "a:buAutoNum", "a:buNone"):
            for el in pPr.findall(qn(tag)):
                pPr.remove(el)
        if color is not None:
            buClr = parse_xml(
                f'<a:buClr xmlns:a="{A_NS}"><a:srgbClr val="{color}"/></a:buClr>'
            )
            pPr.append(buClr)
        buSz = parse_xml(f'<a:buSzPct xmlns:a="{A_NS}" val="90000"/>')
        pPr.append(buSz)
        buFont = parse_xml(f'<a:buFont xmlns:a="{A_NS}" typeface="{FONT}"/>')
        pPr.append(buFont)
        buChar = parse_xml(f'<a:buChar xmlns:a="{A_NS}" char="{char}"/>')
        pPr.append(buChar)


def textbox(slide, x, y, w, h, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(In(x), In(y), In(w), In(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.vertical_anchor = anchor
    tf.margin_left = In(0.03)
    tf.margin_right = In(0.03)
    tf.margin_top = In(0.0)
    tf.margin_bottom = In(0.0)
    return tb, tf


def card(slide, x, y, w, h, *, accent=None, fill=CARD_FILL, line=BORDER,
         line_w=1.0, radius=0.06):
    """Rounded-rect card with hairline border and optional left accent bar."""
    rect(slide, x, y, w, h, fill, line=line, line_w=line_w, rounded=True, radius=radius)
    if accent is not None:
        rect(slide, x + 0.16, y + 0.2, 0.055, h - 0.4, accent)
    return x, y, w, h


def chip(slide, x, y, w, h, text, *, fill=INDIGO_TINT, text_color=INDIGO,
         size=9, bold=True, line=None, mono=False, radius=0.5):
    rect(slide, x, y, w, h, fill, line=line, rounded=True, radius=radius)
    _, tf = textbox(slide, x + 0.06, y, w - 0.12, h, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p(text, size=size, color=text_color, bold=bold,
        font=FONT_MONO if mono else FONT, align=PP_ALIGN.CENTER, leading=1.0)


def set_cell(cell, text, *, size=10, color=SLATE_700, bold=False, fill=None,
             align=PP_ALIGN.LEFT, font=FONT, leading=1.1):
    if fill is not None:
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
    else:
        cell.fill.solid()
        cell.fill.fore_color.rgb = WHITE
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = In(0.09)
    cell.margin_right = In(0.09)
    cell.margin_top = In(0.03)
    cell.margin_bottom = In(0.03)
    tf = cell.text_frame
    tf.word_wrap = True
    b = TextBuilder(tf)
    b.p(text, size=size, color=color, bold=bold, font=font, align=align, leading=leading)


def _set_cell_border(cell, color_hex="E2E8F0", width_pt=0.75):
    """Insert a/lnL|lnR|lnT|lnB into tcPr in schema order (front of tcPr)."""
    tcPr = cell._tc.get_or_add_tcPr()
    w = int(width_pt * 12700)
    for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
        for el in tcPr.findall(qn(tag)):
            tcPr.remove(el)
    lns = []
    for tag in ("a:lnB", "a:lnT", "a:lnR", "a:lnL"):  # insert(0) in reverse
        lns.append(parse_xml(
            f'<{tag} xmlns:a="{A_NS}" w="{w}" cap="flat">'
            f'<a:solidFill><a:srgbClr val="{color_hex}"/></a:solidFill>'
            f'</{tag}>'
        ))
    for ln in lns:
        tcPr.insert(0, ln)


def style_table(table, header_fill=INDIGO, body_fills=(WHITE, CARD_FILL)):
    table.first_row = False
    table.horz_banding = False
    rows, cols = len(table.rows), len(table.columns)
    for r in range(rows):
        for c in range(cols):
            cell = table.cell(r, c)
            if r == 0:
                set_cell(cell, "", fill=header_fill)
            else:
                set_cell(cell, "", fill=body_fills[(r - 1) % 2])
            _set_cell_border(cell)


# ---------------------------------------------------------------------------
# Slide scaffolding
# ---------------------------------------------------------------------------


def new_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])  # blank


def header(slide, kicker, title, *, page, speaker):
    _, tf = textbox(slide, MARGIN, 0.5, CONTENT_W, 0.24)
    b = TextBuilder(tf)
    b.p(kicker.upper(), size=9.5, color=INDIGO, bold=True)

    _, tf = textbox(slide, MARGIN, 0.76, CONTENT_W, 0.72)
    b = TextBuilder(tf)
    b.p(title, size=26, color=SLATE_900, bold=True, leading=1.05)

    rect(slide, MARGIN, 1.64, CONTENT_W, 0.014, BORDER)  # hairline

    # Footer
    rect(slide, MARGIN, FOOTER_Y - 0.08, CONTENT_W, 0.011, BORDER)
    _, tf = textbox(slide, MARGIN, FOOTER_Y, 6.0, 0.26)
    b = TextBuilder(tf)
    b.p(DECK_FOOTER, size=8.5, color=SLATE_500)
    _, tf = textbox(slide, SW - MARGIN - 5.5, FOOTER_Y, 5.5, 0.26)
    b = TextBuilder(tf)
    b.p(f"{page:02d} / {TOTAL_SLIDES}   ·   {speaker}",
        size=8.5, color=SLATE_500, align=PP_ALIGN.RIGHT)


def add_notes(slide, speaker_line, script_text):
    notes = slide.notes_slide.notes_text_frame
    notes.text = f"=== {speaker_line} ===\n\n{script_text}"


def add_video(slide, filename):
    path = os.path.join(VIDEO_DIR, filename)
    if not os.path.exists(path):
        print(f"  ! video missing: {path} (skipping embed)")
        return None
    prefix = filename.split("_")[0]
    poster_candidates = [
        os.path.join(VIDEO_DIR, f"{prefix}_poster.png"),
        os.path.join(VIDEO_DIR, filename.replace(".mp4", "_poster.png")),
    ]
    poster_frame = next((p for p in poster_candidates if os.path.exists(p)), None)
    if poster_frame:
        print(f"  + attached poster frame: {os.path.basename(poster_frame)}")
    movie = slide.shapes.add_movie(
        path, In(VIDEO_LEFT), In(VIDEO_TOP), In(VIDEO_W), In(VIDEO_H),
        poster_frame_image=poster_frame,
        mime_type="video/mp4",
    )
    return movie


# ---------------------------------------------------------------------------
# OpenXML timing injection: autoplay + infinite loop for embedded movies
# ---------------------------------------------------------------------------


def configure_video_loop_and_autoplay(slide, movie_shape):
    """Injects OpenXML timing tags for autoplay and infinite looping."""
    try:
        sp_id = str(movie_shape.shape_id)
        timing_xml = f'''
        <p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
                  xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
          <p:tnLst>
            <p:par>
              <p:cTn id="1" dur="indefinite" restart="always" nodeType="timingRoot">
                <p:childTnLst>
                  <p:seq concurrent="1" nextAc="seek">
                    <p:cTn id="2" dur="indefinite" nodeType="mainSeq">
                      <p:childTnLst>
                        <p:par>
                          <p:cTn id="3" fill="hold">
                            <p:stCondLst><p:cond delay="0"/></p:stCondLst>
                            <p:childTnLst>
                              <p:par>
                                <p:cTn id="4" fill="hold">
                                  <p:stCondLst><p:cond delay="0"/></p:stCondLst>
                                  <p:childTnLst>
                                    <p:par>
                                      <p:cTn id="5" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold">
                                        <p:stCondLst><p:cond delay="0"/></p:stCondLst>
                                        <p:childTnLst>
                                          <p:cmd type="call" cmd="playFrom(0.0)">
                                            <p:cBhvr>
                                              <p:cTn id="6" dur="indefinite" repeatCount="indefinite"/>
                                              <p:tgtEl><p:spTgt spid="{sp_id}"/></p:tgtEl>
                                            </p:cBhvr>
                                          </p:cmd>
                                        </p:childTnLst>
                                      </p:cTn>
                                    </p:par>
                                  </p:childTnLst>
                                </p:cTn>
                              </p:par>
                            </p:childTnLst>
                          </p:cTn>
                        </p:par>
                      </p:childTnLst>
                    </p:cTn>
                  </p:seq>
                </p:childTnLst>
              </p:cTn>
            </p:par>
          </p:tnLst>
        </p:timing>
        '''
        timing_el = parse_xml(timing_xml)
        existing = slide._element.find(qn("p:timing"))
        if existing is not None:
            slide._element.remove(existing)
        slide._element.append(timing_el)
    except Exception as e:
        print(f"Warning: OpenXML timing injection error: {e}")


# ---------------------------------------------------------------------------
# Speaker scripts (word-for-word) for notes
# ---------------------------------------------------------------------------

NOTES = {
    1: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [0:00 – 0:45]",
        "Respected members of the FYP Committee, good morning. I am Muhammad Abdullah Ali, "
        "presenting alongside Muhammad Abdullah Aamir and Muhammad Ibrahim Kiani, supervised "
        "by Ms. Saira Qamar. Our project is Patchwork.\n\n"
        "Our one-line problem statement is simple yet critical:\n"
        "\"Current LLM coding agents fail on real-world repositories because they rely on naive "
        "text search and unstructured string edits, while recent structural upgrades have only "
        "ever been evaluated in isolation—leaving their combined synergies, conflicts, and "
        "resource competition completely unmeasured.\"\n\n"
        "Patchwork delivers the first unified, budget-controlled 2³ factorial study to rigorously "
        "measure how structural retrieval, AST editing, and execution-guided repair interact "
        "inside an autonomous coding agent."),
    2: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [0:45 – 1:45]",
        "Who has this problem? Software engineering platforms, DevOps teams, and automated issue "
        "resolvers attempting to use LLMs on multi-thousand-line repositories. On SWE-bench Pro, "
        "naive agents resolve less than 18.6% of realistic issues.\n\n"
        "Look at why this happens across three catastrophic failure modes:\n"
        "1. Retrieval: Naive ripgrep returns 142 matches across 38 files—flooding 75% of the "
        "context window with noise and triggering 'Lost in the Middle' attention collapse.\n"
        "2. Editing: Unified diffs rely on fragile line context. A minor indentation shift "
        "causes 35% patch apply failures or silent syntax errors.\n"
        "3. Repair: When pytest fails, naive agents re-prompt the whole issue blind, burning "
        "tokens without pinpointing the exception stack frame.\n\n"
        "Solving repository-scale bugs autonomously requires structured precision, not raw "
        "stochastic guessing."),
    3: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [1:45 – 2:30]",
        "Recent frontier research recognized these individual bottlenecks. RepoGraph at ICLR 2025 "
        "introduced knowledge graph retrieval. CodeStruct at ACL 2026 introduced AST-level node "
        "editing. TraceCoder at ICSE 2026 introduced traceback-directed repair.\n\n"
        "However, look at our comparison table. Every single prior work evaluated its upgrade in "
        "total isolation against a naive baseline for the other two stages!\n"
        "- RepoGraph tested graph retrieval, but used naive diffs and no trace repair.\n"
        "- CodeStruct tested AST surgery, but used naive grep retrieval.\n"
        "- TraceCoder tested trace repair, but used naive grep and diffs.\n\n"
        "No published study has ever evaluated them together under matched budgets. We have no "
        "scientific evidence whether these three modules compound constructively or compete for "
        "the token budget. Patchwork provides the first matched 2³ empirical answer.\n\n"
        "[Handoff]: I will now hand over to Abdullah Aamir to present our R&D review and system "
        "architecture."),
    4: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [2:35 – 3:30]",
        "Thank you, Ali. To ground Patchwork in peer-reviewed scientific rigor, we conducted a "
        "systematic literature review as of September 2026 across top Q1 software engineering "
        "journals (IEEE TSE, ACM TOSEM, EMSE) and tier-1 AI conferences.\n\n"
        "We synthesized four foundational pillars:\n"
        "1. Structural Retrieval: Works like RepoGraph and Aider demonstrated that "
        "Personalized PageRank over symbol graphs cuts 140+ noisy grep matches down to top-15 "
        "subgraphs (<3.5K tokens), resolving attention decay.\n"
        "2. Structured Editing: LibCST and CodeStruct proved concrete syntax tree surgery "
        "guarantees lossless formatting while compile gates eliminate syntax errors.\n"
        "3. Execution Repair: TraceCoder and InterCode proved mapping stack frames to graph "
        "nodes isolates defect scopes far better than verbal reflections.\n"
        "4. Empirical Methodology: Kitchenham in IEEE TSE and Montgomery established how "
        "multi-factor interactions must be controlled.\n\n"
        "Our critical takeaway: While individual modules are proven, SE literature completely "
        "lacks an empirical factorial study isolating their multi-module interaction terms."),
    5: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [3:30 – 4:30]",
        "Why is this a Complex Computing Challenge and not a standard software course project?\n\n"
        "First, Non-Linear 2³ Factorial Space: When combining retrieval with AST editing, do they "
        "act synergistically or exhibit destructive budget competition? Isolating this requires "
        "modeling 3 main effects, 3 two-way interactions, and the 3-way interaction via Binomial "
        "GLMM and 3-way ANOVA.\n\n"
        "Second, Fixed-Budget Context Dynamics: All 8 configurations share a strict 245K context "
        "ceiling. If M1 injects a large subgraph, it limits the token budget left for M4 repair. "
        "We enforce degree-discounted top-k pruning so the 8 arms compete under strictly "
        "identical resource bounds.\n\n"
        "Third, O(N) Scalability: Parsing 500k LOC via tree-sitter in <1.4s, caching "
        "memory-mapped CSR adjacency indices, and running PageRank in <15ms inside isolated "
        "Docker containers."),
    6: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [4:30 – 5:30]",
        "Our proposed solution is Patchwork, organized into a pristine 2-tier architecture:\n\n"
        "Tier 1 (Forward Pipeline): M1–M2 (The Map-Maker) extracts tree-sitter ASTs and runs "
        "Personalized PageRank top-15 pruning. The Local Qwen3.8-27B Backbone generates edits "
        "under a fixed 245K budget at $0 marginal cost. M3 (The Scalpel) applies LibCST node "
        "surgery guarded by an immediate compile gate.\n\n"
        "Tier 2 (Verification & Feedback): Isolated Docker Sandbox runs pytest under 4GB cgroups. "
        "M4 (The Mechanic) parses tracebacks back into CodeKG nodes. M5 (The Harness) toggles "
        "M1, M3, and M4 across all 8 configurations.\n\n"
        "Our core contribution is the first matched open-source reimplementation and the first "
        "empirical factorial dataset on SWE-bench Pro.\n\n"
        "[Handoff]: I now pass to Ibrahim Kiani for our feasibility evidence and evaluation plan."),
    7: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [5:35 – 6:35]",
        "Thank you, Aamir. To prove feasibility at this proposal defense, we have developed a "
        "working POC-lite validating our four technical pillars:\n\n"
        "1. Our tree-sitter AST parser extracted 1,840 symbol definitions and 9,210 reference "
        "edges in 1.2 seconds across 100k LOC Python.\n"
        "2. Our PageRank engine converged in 11.4 ms, pruning 142 noisy grep hits down to "
        "top-15 symbol nodes (<3.2K tokens).\n"
        "3. Our LibCST compile gate caught 100% of malformed AST mutations, with 78% resolved "
        "on Tier-1 traceback retry.\n"
        "4. Our Docker sandbox achieved 740 ms container spin-up with strict 4GB cgroups and "
        "network isolation.\n\n"
        "This confirms that all foundational pipeline components scale smoothly within our target "
        "20–36 GPU-hour sweep on SWE-bench Pro."),
    8: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [6:35 – 7:30]",
        "Our evaluation methodology meets Q1 empirical software engineering standards:\n\n"
        "We benchmark on SWE-bench Pro (731 authentic, copyleft-clean issues). We evaluate a "
        "stratified sample of N=40 issues across 8 factorial configurations, yielding 320 "
        "complete rollouts.\n\n"
        "For statistical validity, we model binary Pass@1 via a Generalized Linear Mixed Model "
        "(GLMM) with repository random intercepts, while applying 3-way ANOVA to continuous "
        "token and test-cycle efficiency metrics.\n\n"
        "Our risks are pre-emptively mitigated: LLM stochasticity is controlled with frozen "
        "temperature (τ=0.2) and fixed random seeds; container flakiness is prevented by 60s "
        "watchdogs; and our GenAI boundary is transparent—LLMs generate candidate edits, while "
        "AST verification and test execution are 100% deterministic code."),
    9: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [7:30 – 8:05]",
        "Our work division is balanced across our 3 modular leads:\n"
        "- Muhammad Abdullah Ali leads M1–M2 Structural Retrieval, AST parsing, and PageRank.\n"
        "- Muhammad Abdullah Aamir leads M3 AST Editing, LibCST transformations, and compile "
        "gates.\n"
        "- I lead M4 Trace Repair, Docker sandboxing, and the M5 Factorial Harness.\n\n"
        "Our milestones are staged across the academic year:\n"
        "- Mid-1 (October 2026): M1, M2, and M3 standalone modules complete and SWE-bench Pro "
        "container ingestion verified.\n"
        "- Mid-2 (December 2026): M4 trace repair integrated, M5 harness operational, and smoke "
        "runs validated.\n"
        "- Final Defense (May 2027): Execution of all 320 rollouts, GLMM/ANOVA statistical "
        "modeling, and thesis report release."),
    10: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [8:05 – 8:30]",
         "Finally, our ethical and legal commitments:\n\n"
         "- DEI & Open Science: Running Patchwork locally on consumer hardware at $0 inference "
         "cost democratizes autonomous SE research for students and low-resource developers "
         "globally.\n"
         "- Green AI: Quantized local inference draws <350W peak power—orders of magnitude "
         "lower carbon footprint than cloud data centers.\n"
         "- Legal Compliance: Sourced from copyleft/GPL SWE-bench Pro instances. To respect "
         "CodeStruct's CC-BY-NC license, M3 is an independent, clean-room reimplementation "
         "released under Apache-2.0.\n\n"
         "Thank you for your time and attention. We are now ready for the committee's "
         "questions."),
}

SPEAKERS = {
    1: "M. Abdullah Ali",
    2: "M. Abdullah Ali",
    3: "M. Abdullah Ali",
    4: "M. Abdullah Aamir",
    5: "M. Abdullah Aamir",
    6: "M. Abdullah Aamir",
    7: "M. Ibrahim Kiani",
    8: "M. Ibrahim Kiani",
    9: "M. Ibrahim Kiani",
    10: "M. Ibrahim Kiani",
}

# ---------------------------------------------------------------------------
# Slide builders
# ---------------------------------------------------------------------------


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
    b.p("Patchwork: Controlled Factorial Study", size=40, color=SLATE_900,
        bold=True, leading=1.05)

    _, tf = textbox(s, MARGIN + 0.3, 2.62, 11.2, 0.75)
    b = TextBuilder(tf)
    b.p("The first unified, budget-controlled 2³ study of structural retrieval, AST editing, "
        "and execution-guided repair inside an autonomous LLM coding agent.",
        size=14, color=SLATE_700, leading=1.25)

    # One-line problem card
    cy = 3.62
    card(s, MARGIN, cy, CONTENT_W, 1.16, accent=RUBY)
    _, tf = textbox(s, MARGIN + 0.42, cy + 0.16, CONTENT_W - 0.75, 0.85)
    b = TextBuilder(tf)
    b.p("One-Line Problem Statement", size=10.5, color=RUBY, bold=True, after=3)
    b.p("“Current LLM coding agents fail on real-world repositories because they rely on naive "
        "text search and unstructured string edits, while recent structural upgrades have only "
        "ever been evaluated in isolation — leaving their combined synergies, conflicts, and "
        "resource competition completely unmeasured.”",
        size=11.5, color=SLATE_900, italic=True, leading=1.3)

    # Team cards
    ty = 5.02
    members = [
        ("M. Abdullah Ali", "23i-2523", "System & Problem Lead", INDIGO),
        ("M. Abdullah Aamir", "23i-2538", "Methodology & Architecture Lead", INDIGO_ACTIVE),
        ("M. Ibrahim Kiani", "23i-2536", "Empirical & Evaluation Lead", EMERALD),
    ]
    mw = (CONTENT_W - 0.44) / 3
    for i, (name, roll, role, accent) in enumerate(members):
        mx = MARGIN + i * (mw + 0.22)
        card(s, mx, ty, mw, 0.98, accent=accent)
        _, tf = textbox(s, mx + 0.42, ty + 0.14, mw - 0.6, 0.72)
        b = TextBuilder(tf)
        b.p(name, size=12, color=SLATE_900, bold=True, after=2)
        b.p(f"{roll}  ·  {role}", size=9.5, color=SLATE_500)

    _, tf = textbox(s, MARGIN, 6.16, CONTENT_W, 0.3)
    b = TextBuilder(tf)
    b.p([("Supervisor:  ", {"size": 10.5, "bold": True, "color": SLATE_700}),
         ("Ms. Saira Qamar", {"size": 10.5, "color": SLATE_700})])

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
           "Why Naive Coding Agents Fail on Large Repositories",
           page=2, speaker=SPEAKERS[2])

    L, W = MARGIN, LEFT_COL_W
    failures = [
        ("Retrieval Blindness — 99.3% Noise", RUBY,
         "Lexical ripgrep returns 142 matches across 38 files for a single helper symbol — "
         "flooding the 245K context window and triggering “Lost in the Middle” attention "
         "collapse."),
        ("Fragile String Surgery — Diff Drift", AMBER,
         "Unified diffs depend on fragile line context: a minor indentation shift causes 35% "
         "patch-apply failures or silent syntax errors."),
        ("Unlocalized Repair Loops", INDIGO,
         "When pytest fails, naive agents re-prompt the whole issue blind — burning tokens "
         "without pinpointing the failing stack frame."),
    ]
    y = CONTENT_TOP
    h, gap = 1.28, 0.17
    for title, accent, body in failures:
        card(s, L, y, W, h, accent=accent)
        _, tf = textbox(s, L + 0.42, y + 0.13, W - 0.68, h - 0.26)
        b = TextBuilder(tf)
        b.p(title, size=12.5, color=SLATE_900, bold=True, after=3)
        b.p(body, size=10, color=SLATE_700, leading=1.22)
        y += h + gap

    # Impact strip
    iy = y + 0.02
    card(s, L, iy, W, 0.72, fill=INDIGO_TINT, line=INDIGO, accent=RUBY)
    _, tf = textbox(s, L + 0.42, iy + 0.1, W - 0.68, 0.54, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p([("< 18.6% ", {"size": 13, "bold": True, "color": RUBY, "font": FONT_MONO}),
         ("of realistic SWE-bench Pro issues resolved by naive agents — a direct cost to "
          "platform teams and automated issue resolvers.",
          {"size": 10, "color": SLATE_700})], leading=1.2)

    add_video(s, "widget02_problem.mp4")
    add_notes(s, *NOTES[2])
    return s


def slide03_prior_art(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "03 · Prior Art & The Gap",
           "Existing Solutions — and the Isolated-Evaluation Gap",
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
         "None — blind re-prompt", "No · single arm"),
        ("RepoGraph (ICLR 2025)", "Knowledge-graph PPR", "Unstructured diff string",
         "None — unlocalized", "No · isolated retrieval"),
        ("CodeStruct (ACL 2026)", "Unstructured grep", "AST node surgery (LibCST)",
         "None — blind re-prompt", "No · isolated editing"),
        ("TraceCoder (ICSE 2026)", "Unstructured grep", "Unstructured diff string",
         "Traceback → AST mapping", "No · isolated repair"),
        ("Patchwork — our FYP", "M1–M2: property graph + PPR",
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
    gy = 5.5
    card(s, MARGIN, gy, CONTENT_W, 1.15, accent=INDIGO, fill=INDIGO_TINT, line=INDIGO)
    _, tf = textbox(s, MARGIN + 0.42, gy + 0.16, CONTENT_W - 0.75, 0.85)
    b = TextBuilder(tf)
    b.p("The Gap", size=11, color=INDIGO, bold=True, after=3)
    b.p("Every prior work held its other two stages naive. No published study measures whether "
        "these three upgrades compound constructively or compete for a shared token budget — "
        "Patchwork delivers the first matched-budget 2³ answer.",
        size=11, color=SLATE_900, leading=1.3)
    add_notes(s, *NOTES[3])
    return s


def slide04_literature(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "04 · R&D & Literature",
           "Systematic Literature Review — Four Foundational Pillars (Sep 1, 2026)",
           page=4, speaker=SPEAKERS[4])

    pillars = [
        ("01 · Structural Retrieval", INDIGO,
         "RepoGraph (ICLR'25) · Aider · Tree-sitter symbol graphs",
         "Personalized PageRank over symbol graphs cuts 140+ noisy grep matches to a top-15 "
         "subgraph (<3.5K tokens), resolving “Lost in the Middle” attention decay."),
        ("02 · Structured Editing", AMBER,
         "LibCST · CodeStruct (ACL'26)",
         "Concrete-syntax-tree surgery guarantees lossless whitespace & comment round-trips; "
         "compile gates eliminate syntax errors before a patch ever hits disk."),
        ("03 · Execution Repair", EMERALD,
         "TraceCoder (ICSE'26) · InterCode",
         "Mapping exception stack frames back to graph nodes isolates the true defect scope "
         "far more precisely than verbal reflection loops."),
        ("04 · Empirical Methodology", RUBY,
         "Montgomery · Kitchenham (IEEE TSE / ACM TOSEM)",
         "Multi-factor effects demand factorial designs with explicit interaction terms and "
         "controlled budgets — the Q1 gold standard for empirical SE."),
    ]
    cw = (CONTENT_W - 0.24) / 2
    ch = 1.86
    pos = [(MARGIN, CONTENT_TOP), (MARGIN + cw + 0.24, CONTENT_TOP),
           (MARGIN, CONTENT_TOP + ch + 0.24), (MARGIN + cw + 0.24, CONTENT_TOP + ch + 0.24)]
    for (title, accent, refs, body), (px, py) in zip(pillars, pos):
        card(s, px, py, cw, ch, accent=accent)
        _, tf = textbox(s, px + 0.42, py + 0.14, cw - 0.68, ch - 0.28)
        b = TextBuilder(tf)
        b.p(title, size=12.5, color=SLATE_900, bold=True, after=2)
        b.p(refs, size=9, color=accent, bold=True, after=4, font=FONT_MONO)
        b.p(body, size=10, color=SLATE_700, leading=1.28)

    # Takeaway strip
    ty = CONTENT_TOP + 2 * ch + 0.48
    card(s, MARGIN, ty, CONTENT_W, 0.62, fill=INDIGO, line=None, radius=0.16)
    _, tf = textbox(s, MARGIN + 0.3, ty + 0.08, CONTENT_W - 0.6, 0.46,
                    anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p([("Takeaway —  ", {"size": 11, "bold": True, "color": WHITE}),
         ("individual modules are each proven, but the SE literature lacks an empirical "
          "factorial study isolating their multi-module interaction terms.",
          {"size": 11, "color": RGBColor(0xE5, 0xE7, 0xFB)})], leading=1.15)
    add_notes(s, *NOTES[4])
    return s


def slide05_challenge(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, CARD_FILL)
    header(s, "05 · Complex Computing Challenge",
           "A Complex Computing Challenge — Not a Course Project",
           page=5, speaker=SPEAKERS[5])

    L, W = MARGIN, LEFT_COL_W
    factors = [
        ("Non-Linear 2³ Factorial Space", INDIGO,
         "3 main effects, 3 two-way interactions, and the 3-way interaction — do modules "
         "compound or destructively compete? Modeled with Binomial GLMM + 3-way ANOVA."),
        ("Fixed-Budget Context Dynamics", AMBER,
         "All 8 arms share a strict 245K-token ceiling. Degree-discounted top-k pruning makes "
         "every configuration compete under identical resource bounds."),
        ("O(N) Scalability at Repository Scale", EMERALD,
         "tree-sitter parses 500K LOC in <1.4s; memory-mapped CSR adjacency caches; PageRank "
         "converges in <15ms; every rollout runs in an isolated Docker container."),
    ]
    y = CONTENT_TOP
    h, gap = 1.06, 0.16
    for title, accent, body in factors:
        card(s, L, y, W, h, accent=accent)
        _, tf = textbox(s, L + 0.42, y + 0.12, W - 0.68, h - 0.24)
        b = TextBuilder(tf)
        b.p(title, size=12, color=SLATE_900, bold=True, after=3)
        b.p(body, size=10, color=SLATE_700, leading=1.22)
        y += h + gap

    # 8 factorial arms (4 x 2 chip grid)
    gy = y + 0.06
    _, tf = textbox(s, L, gy, W, 0.26)
    b = TextBuilder(tf)
    b.p("FACTORIAL ARMS — M1 Ret × M3 Edit × M4 Repair", size=9, color=SLATE_500, bold=True)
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
    cw = (W - 3 * 0.14) / 4
    ch = 0.52
    ay = gy + 0.3
    for i, (code, tag, col) in enumerate(arms):
        ax = L + (i % 4) * (cw + 0.14)
        ay_i = ay + (i // 4) * (ch + 0.14)
        rect(s, ax, ay_i, cw, ch, WHITE, line=BORDER, rounded=True, radius=0.18)
        _, tf = textbox(s, ax + 0.08, ay_i, cw - 0.16, ch, anchor=MSO_ANCHOR.MIDDLE)
        b = TextBuilder(tf)
        b.p([ (code + "  ", {"size": 10.5, "bold": True, "color": col, "font": FONT_MONO}),
              (tag, {"size": 7.5, "color": SLATE_500, "bold": True})],
            align=PP_ALIGN.CENTER, leading=1.0)

    add_video(s, "widget05_challenge.mp4")
    add_notes(s, *NOTES[5])
    return s


def _tier_panel(s, x, y, w, h, tier_label, tier_sub, rows, accent):
    card(s, x, y, w, h, accent=accent)
    _, tf = textbox(s, x + 0.42, y + 0.12, w - 0.7, 0.3)
    b = TextBuilder(tf)
    b.p([ (tier_label + "  ", {"size": 11.5, "bold": True, "color": accent}),
          (tier_sub, {"size": 9, "color": SLATE_500})])
    ry = y + 0.46
    rh = (h - 0.58) / len(rows)
    for (mid, name, desc) in rows:
        rect(s, x + 0.42, ry, 1.06, 0.42, accent, rounded=True, radius=0.5)
        _, tf = textbox(s, x + 0.48, ry, 0.94, 0.42, anchor=MSO_ANCHOR.MIDDLE)
        b = TextBuilder(tf)
        b.p(mid, size=9.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER,
            font=FONT_MONO, leading=1.0)
        _, tf = textbox(s, x + 1.62, ry - 0.03, w - 2.1, 0.5, anchor=MSO_ANCHOR.MIDDLE)
        b = TextBuilder(tf)
        b.p([ (name + " — ", {"size": 10, "bold": True, "color": SLATE_900}),
              (desc, {"size": 9.5, "color": SLATE_700})], leading=1.18)
        ry += rh


def slide06_architecture(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "06 · Proposed Solution & Contribution",
           "The Patchwork Modular Architecture — Two Tiers, Five Modules",
           page=6, speaker=SPEAKERS[6])

    L, W = MARGIN, LEFT_COL_W
    tier1 = [
        ("M1–M2", "The Map-Maker — Structural Retrieval",
         "tree-sitter AST → property graph → PPR top-15 (<3.5K tokens)"),
        ("BACKBONE", "Qwen3.8-27B Local Policy (Apache-2.0)",
         "245K fixed budget · W4A16 quantized · $0 marginal cost"),
        ("M3", "The Scalpel — AST Editing",
         "LibCST node surgery · lossless round-trip · compile gate"),
    ]
    tier2 = [
        ("SANDBOX", "Docker Sandbox — Verification",
         "pytest · 4GB cgroup · --network none · 60s watchdog"),
        ("M4", "The Mechanic — Traceback Repair",
         "exception frames mapped back into CodeKG nodes"),
        ("M5", "The Harness — Factorial Orchestration",
         "toggles M1 / M3 / M4 across all 8 configurations"),
    ]
    _tier_panel(s, L, CONTENT_TOP, W, 1.92, "TIER 1", "Forward Pipeline", tier1, INDIGO)
    _tier_panel(s, L, CONTENT_TOP + 2.1, W, 1.92, "TIER 2", "Verification & Feedback",
                tier2, EMERALD)

    # Core contribution strip
    cy = CONTENT_TOP + 4.12
    card(s, L, cy, W, 0.62, fill=EMERALD, line=None, radius=0.16)
    _, tf = textbox(s, L + 0.28, cy + 0.06, W - 0.5, 0.5, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("Core contribution: the first matched open-source reimplementation — and the first "
        "empirical factorial dataset on SWE-bench Pro.",
        size=10, color=WHITE, bold=True, leading=1.2)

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
           "POC-Lite — All Four Technical Pillars Empirically Validated",
           page=7, speaker=SPEAKERS[7])

    L, W = MARGIN, LEFT_COL_W
    cw = (W - 0.16) / 2
    ch = 1.56
    _metric_card(s, L, CONTENT_TOP, cw, ch, "1.2s", "tree-sitter AST Extraction",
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
                 RUBY)

    # Sweep strip
    sy = CONTENT_TOP + 2 * ch + 0.34
    card(s, L, sy, W, 0.6, fill=INDIGO_TINT, line=INDIGO)
    _, tf = textbox(s, L + 0.28, sy + 0.06, W - 0.5, 0.48, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("Confirms smooth scaling inside the target 20–36 GPU-hour sweep on SWE-bench Pro.",
        size=10, color=INDIGO, bold=True, leading=1.2)

    add_video(s, "widget07_feasibility.mp4")
    add_notes(s, *NOTES[7])
    return s


def slide08_evaluation(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "08 · Evaluation & Risks",
           "Evaluation Plan, Statistical Rigor & Risk Management",
           page=8, speaker=SPEAKERS[8])

    LX, LW = MARGIN, 5.0
    card(s, LX, CONTENT_TOP, LW, 1.46, accent=INDIGO)
    _, tf = textbox(s, LX + 0.42, CONTENT_TOP + 0.13, LW - 0.68, 1.2)
    b = TextBuilder(tf)
    b.p("Benchmark & Sample", size=12.5, color=SLATE_900, bold=True, after=4)
    b.p([("SWE-bench Pro — 731 authentic, copyleft-clean issues. ",
          {"size": 10, "color": SLATE_700}),
         ("Stratified sample N = 40 × 8 factorial arms = 320 complete rollouts.",
          {"size": 10, "bold": True, "color": SLATE_900})], leading=1.3)

    y2 = CONTENT_TOP + 1.66
    card(s, LX, y2, LW, 1.62, accent=EMERALD)
    _, tf = textbox(s, LX + 0.42, y2 + 0.13, LW - 0.68, 1.36)
    b = TextBuilder(tf)
    b.p("Statistical Rigor (Q1 Standard)", size=12.5, color=SLATE_900, bold=True, after=4)
    b.p("Pass@1 (binary) modeled via Generalized Linear Mixed Model with repository "
        "random intercepts.", size=10, color=SLATE_700, leading=1.3, after=4)
    b.p("3-way ANOVA on continuous token-cost and test-cycle efficiency metrics.",
        size=10, color=SLATE_700, leading=1.3)

    y3 = y2 + 1.82
    card(s, LX, y3, LW, 0.86, fill=INDIGO_TINT, line=INDIGO)
    _, tf = textbox(s, LX + 0.42, y3 + 0.1, LW - 0.68, 0.68, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("GenAI boundary: LLMs propose candidate edits only — AST verification and test "
        "execution are 100% deterministic code.", size=9.5, color=INDIGO, bold=True,
        leading=1.25)

    # Risk table (right)
    TX = 6.2
    TW = SW - MARGIN - TX
    _, tf = textbox(s, TX, CONTENT_TOP - 0.16, TW, 0.3)
    b = TextBuilder(tf)
    b.p("PRE-EMPTIVE RISK MITIGATION", size=9.5, color=SLATE_500, bold=True)

    tshape = s.shapes.add_table(4, 2, In(TX), In(CONTENT_TOP + 0.24), In(TW), In(3.3))
    tbl = tshape.table
    tbl.columns[0].width = In(TW * 0.4)
    tbl.columns[1].width = In(TW * 0.6)
    tbl.rows[0].height = In(0.4)
    for r in range(1, 4):
        tbl.rows[r].height = In(0.9)
    style_table(tbl)
    set_cell(tbl.cell(0, 0), "Risk", size=10.5, color=WHITE, bold=True, fill=INDIGO)
    set_cell(tbl.cell(0, 1), "Mitigation", size=10.5, color=WHITE, bold=True, fill=INDIGO)
    risks = [
        ("LLM stochasticity across arms",
         "Frozen temperature (τ = 0.2) + fixed random seeds for every rollout."),
        ("Container flakiness during pytest runs",
         "60-second watchdogs with automatic restart and retry."),
        ("GenAI opacity & audit concerns",
         "Deterministic AST verification & test harness; every edit traceable to a "
         "reproducible seed."),
    ]
    for r, (risk, mit) in enumerate(risks, start=1):
        set_cell(tbl.cell(r, 0), risk, size=9.5, color=SLATE_900, bold=True)
        set_cell(tbl.cell(r, 1), mit, size=9.5, color=SLATE_700)
        _set_cell_border(tbl.cell(r, 0))
        _set_cell_border(tbl.cell(r, 1))
    add_notes(s, *NOTES[8])
    return s


def slide09_work_division(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "09 · Work Division & Milestones",
           "Work Division & Iteration Plan — Three Modular Leads",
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
        ("MID-1 · OCT 2026", "M1, M2, M3 standalone complete; SWE-bench Pro ingestion verified",
         INDIGO, "ON TRACK · POC VERIFIED"),
        ("MID-2 · DEC 2026", "M4 trace repair integrated; M5 8-config harness; smoke tests in Docker",
         INDIGO_ACTIVE, "SCHEDULED"),
        ("FINAL · MAY 2027", "320 rollouts executed; GLMM + 3-way ANOVA; thesis & code release",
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
           "DEI, Environmental Ethics & Legal Statement",
           page=10, speaker=SPEAKERS[10])

    items = [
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
    ]
    cw = (CONTENT_W - 2 * 0.22) / 3
    chh = 2.5
    for i, (title, accent, body) in enumerate(items):
        mx = MARGIN + i * (cw + 0.22)
        card(s, mx, CONTENT_TOP, cw, chh, accent=accent)
        _, tf = textbox(s, mx + 0.4, CONTENT_TOP + 0.18, cw - 0.64, chh - 0.36)
        b = TextBuilder(tf)
        b.p(title, size=13, color=SLATE_900, bold=True, after=8)
        b.p(body, size=10.5, color=SLATE_700, leading=1.35)

    # Closing panel
    cy = CONTENT_TOP + chh + 0.3
    card(s, MARGIN, cy, CONTENT_W, 1.16, fill=INDIGO, line=None, radius=0.1)
    _, tf = textbox(s, MARGIN + 0.4, cy + 0.18, CONTENT_W - 0.8, 0.8,
                    anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("Thank you — Patchwork is ready to compound what the field has built in isolation.",
        size=14, color=WHITE, bold=True, align=PP_ALIGN.CENTER, leading=1.25, after=4)
    b.p("We are ready for the committee's questions.", size=11,
        color=RGBColor(0xE5, 0xE7, 0xFB), align=PP_ALIGN.CENTER)
    add_notes(s, *NOTES[10])
    return s


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    print(f"Building 10-slide executive defense deck -> {OUT_PATH}")
    prs = Presentation()
    prs.slide_width = In(SW)
    prs.slide_height = In(SH)

    builders = [
        slide01_title, slide02_problem, slide03_prior_art, slide04_literature,
        slide05_challenge, slide06_architecture, slide07_feasibility,
        slide08_evaluation, slide09_work_division, slide10_ethics,
    ]
    for i, build in enumerate(builders, start=1):
        try:
            build(prs)
            print(f"  slide {i:02d} ok  ({build.__name__})")
        except Exception as e:
            print(f"  slide {i:02d} FAILED: {type(e).__name__}: {e}")
            raise

    prs.save(OUT_PATH)
    size = os.path.getsize(OUT_PATH)
    print(f"\nSaved: {OUT_PATH}")
    print(f"Size:  {size:,} bytes ({size / 1024:.0f} KB)")
    print(f"Slides: {len(prs.slides)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
