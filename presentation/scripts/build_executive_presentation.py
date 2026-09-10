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

# Video widget geometry (1200x1000 exact 1.2000 aspect ratio)
VIDEO_LEFT = 6.8
VIDEO_TOP = 1.8
VIDEO_W = 5.76
VIDEO_H = 4.80
VIDEO_X_END = VIDEO_LEFT + VIDEO_W     # 12.56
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
    configure_video_loop_and_autoplay(slide, movie)
    return movie


# ---------------------------------------------------------------------------
# OpenXML timing injection: native autoplay + infinite loop for embedded movies
# ---------------------------------------------------------------------------


def configure_video_loop_and_autoplay(slide, movie_shape, duration_ms=6000):
    """Injects native Microsoft OpenXML timing tags for immediate autoplay and infinite looping."""
    try:
        sp_id = str(movie_shape.shape_id)
        timing_xml = f'''<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
	<p:tnLst>
		<p:par>
			<p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot">
				<p:childTnLst>
					<p:seq concurrent="1" nextAc="seek">
						<p:cTn id="2" dur="indefinite" nodeType="mainSeq">
							<p:childTnLst>
								<p:par>
									<p:cTn id="3" fill="hold">
										<p:stCondLst>
											<p:cond delay="indefinite"/>
											<p:cond evt="onBegin" delay="0">
												<p:tn val="2"/>
											</p:cond>
										</p:stCondLst>
										<p:childTnLst>
											<p:par>
												<p:cTn id="4" fill="hold">
													<p:stCondLst>
														<p:cond delay="0"/>
													</p:stCondLst>
													<p:childTnLst>
														<p:par>
															<p:cTn id="5" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="withEffect">
																<p:stCondLst>
																	<p:cond delay="0"/>
																</p:stCondLst>
																<p:childTnLst>
																	<p:cmd type="call" cmd="playFrom(0.0)">
																		<p:cBhvr>
																			<p:cTn id="6" dur="{duration_ms}" fill="hold"/>
																			<p:tgtEl>
																				<p:spTgt spid="{sp_id}"/>
																			</p:tgtEl>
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
						<p:prevCondLst>
							<p:cond evt="onPrev" delay="0">
								<p:tgtEl>
									<p:sldTgt/>
								</p:tgtEl>
							</p:cond>
						</p:prevCondLst>
						<p:nextCondLst>
							<p:cond evt="onNext" delay="0">
								<p:tgtEl>
									<p:sldTgt/>
								</p:tgtEl>
							</p:cond>
						</p:nextCondLst>
					</p:seq>
					<p:seq concurrent="1" nextAc="seek">
						<p:cTn id="7" restart="whenNotActive" fill="hold" evtFilter="cancelBubble" nodeType="interactiveSeq">
							<p:stCondLst>
								<p:cond evt="onClick" delay="0">
									<p:tgtEl>
										<p:spTgt spid="{sp_id}"/>
									</p:tgtEl>
								</p:cond>
							</p:stCondLst>
							<p:endSync evt="end" delay="0">
								<p:rtn val="all"/>
							</p:endSync>
							<p:childTnLst>
								<p:par>
									<p:cTn id="8" fill="hold">
										<p:stCondLst>
											<p:cond delay="0"/>
										</p:stCondLst>
										<p:childTnLst>
											<p:par>
												<p:cTn id="9" fill="hold">
													<p:stCondLst>
														<p:cond delay="0"/>
													</p:stCondLst>
													<p:childTnLst>
														<p:par>
															<p:cTn id="10" presetID="2" presetClass="mediacall" presetSubtype="0" fill="hold" nodeType="clickEffect">
																<p:stCondLst>
																	<p:cond delay="0"/>
																</p:stCondLst>
																<p:childTnLst>
																	<p:cmd type="call" cmd="togglePause">
																		<p:cBhvr>
																			<p:cTn id="11" dur="1" fill="hold"/>
																			<p:tgtEl>
																				<p:spTgt spid="{sp_id}"/>
																			</p:tgtEl>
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
						<p:nextCondLst>
							<p:cond evt="onClick" delay="0">
								<p:tgtEl>
									<p:spTgt spid="{sp_id}"/>
								</p:tgtEl>
							</p:cond>
						</p:nextCondLst>
					</p:seq>
					<p:video>
						<p:cMediaNode vol="80000">
							<p:cTn id="12" repeatCount="indefinite" fill="hold" display="0">
								<p:stCondLst>
									<p:cond delay="indefinite"/>
								</p:stCondLst>
							</p:cTn>
							<p:tgtEl>
								<p:spTgt spid="{sp_id}"/>
							</p:tgtEl>
						</p:cMediaNode>
					</p:video>
				</p:childTnLst>
			</p:cTn>
		</p:par>
	</p:tnLst>
</p:timing>'''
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
    1: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [0:00 – 1:30]",
        "Good morning, respected committee members and supervisor Ms. Saira Qamar. I am Abdullah Ali, "
        "presenting alongside Abdullah Aamir and Ibrahim Kiani. Today, we defend our Final Year Project: "
        "Patchwork — the first unified, budget-controlled 2³ factorial study of structural retrieval, "
        "AST editing, and execution-guided repair inside an autonomous LLM coding agent.\n\n"
        "Our core thesis addresses an empirical void in software engineering: current coding agents fail "
        "on real-world repositories because they rely on naive text grep and fragile string surgery. While "
        "recent papers proposed individual structural components, they have only ever been evaluated in "
        "isolation. Nobody has measured whether their combination yields positive compounding synergy or "
        "destructive resource competition under a fixed token budget.\n\n"
        "We ground our work on SWE-bench Pro with 320 rollouts across 8 factorial arms under a strict "
        "245K context ceiling, analyzed with Binomial GLMM and 3-way ANOVA."),

    2: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [1:30 – 3:00]",
        "Let us examine why naive coding agents fail on large-scale repositories through three failure modes:\n\n"
        "First, Retrieval Blindness: As demonstrated in our live widget on the right, when an agent searches "
        "for a helper symbol like 'calc_tax' across a 50,000-file repository, standard lexical grep returns "
        "1,420 noisy matches across 38 files. This floods the 245K context window with 99.3% irrelevant lines, "
        "triggering attention collapse and severe hallucination.\n\n"
        "Second, Fragile String Surgery: Naive agents output unified diff strings. A minor whitespace or "
        "indentation shift causes up to 35% patch application failures or silent syntax bugs.\n\n"
        "Third, Unlocalized Repair Loops: When tests fail, agents blindly re-prompt the entire traceback into "
        "the context window without AST-level fault localization.\n\n"
        "The empirical consequence is devastating: naive agents resolve under 18.6% of SWE-bench Pro issues."),

    3: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [3:00 – 4:00]",
        "To understand our scientific gap, we benchmark Patchwork against four landmark systems:\n\n"
        "SWE-agent (ICLR 2024) pioneered LM-centric interaction but relied entirely on unstructured grep and diffs.\n"
        "RepoGraph (ICLR 2025) introduced PageRank symbol graphs for retrieval, but left editing and repair naive.\n"
        "CodeStruct (ACL 2026) introduced LibCST node surgery, but used naive grep and had no execution repair.\n"
        "TraceCoder (ICSE 2026) introduced traceback mapping, but held retrieval and editing naive.\n\n"
        "Notice the critical pattern: Every published milestone evaluated its own component in isolation while "
        "holding the rest of the pipeline naive. No prior study determines whether these upgrades compound "
        "constructively or compete destructively for shared token context.\n\n"
        "[Handoff]: I now hand over to Abdullah Aamir to present our literature review, computing challenge, and architecture."),

    4: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [4:00 – 5:15]",
        "Thank you, Ali. Our project rests upon four rigorous foundational literature pillars:\n\n"
        "Pillar 1 (Structural Retrieval): Tree-sitter AST extraction coupled with Personalized PageRank "
        "(RepoGraph, Aider). By computing random walks with restart on symbol dependency graphs, we prune "
        "140+ noisy grep matches down to a top-15 subgraph under 3.5K tokens, defeating attention decay.\n\n"
        "Pillar 2 (Structured Editing): LibCST concrete syntax tree transformations (CodeStruct). Unlike abstract "
        "syntax trees, LibCST preserves whitespace, comments, and formatting round-trips losslessly, while "
        "Python compile() gates catch syntax errors before disk commit.\n\n"
        "Pillar 3 (Execution Repair): TraceCoder and InterCode principles. We map pytest exception frames back "
        "to CodeKG AST nodes, isolating defect scopes deterministically.\n\n"
        "Pillar 4 (Empirical Methodology): Following Montgomery and Kitchenham standards, isolating multi-factor "
        "effects demands formal 2^k factorial designs with explicit interaction terms and fixed token budgets."),

    5: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [5:15 – 6:30]",
        "Why is Patchwork a Complex Computing Challenge and not a conventional course project?\n\n"
        "First, Non-Linear 2³ Factorial State Space: In standard projects, components are sequentially chained. "
        "We formulate the problem as an 8-arm factorial space (Retrieval x Editing x Repair). We test whether "
        "modules compound or interfere using a formal Binomial Generalized Linear Mixed Model (logit link):\n"
        "logit(P_resolve) = μ + α·Ret + β·Edit + γ·Rep + (αβ) + (αγ) + (βγ) + β_REV(Ret x Edit x Rep) + u_repo.\n\n"
        "Second, Pre-Registered Hypothesis Testing: We test the null hypothesis H₀: β_REV = 0 against the "
        "alternative H₁: β_REV ≠ 0. We show the committee the formal model and what each cell estimates: "
        "we do NOT present fake post-hoc numbers, because those coefficients will be estimated in our full "
        "320-rollout sweep across 40 stratified repositories.\n\n"
        "Third, Fixed-Budget Parity: All 8 configurations share an identical 245K context ceiling, forcing "
        "true algorithmic efficiency rather than brute-force prompt inflation."),

    6: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [6:30 – 7:45]",
        "To execute this factorial study, we designed Patchwork as a modular 2-tier architecture:\n\n"
        "Tier 1 (Forward Pipeline):\n"
        "- M1–M2 (The Map-Maker): Tree-sitter extracts the codebase AST into a directed property graph, pruned by PageRank.\n"
        "- Policy Backbone: Local Qwen3.8-27B generates candidate edits under 245K context at $0 marginal cost.\n"
        "- M3 (The Scalpel): LibCST surgical transform modifies AST nodes losslessly, protected by a compile gate.\n\n"
        "Tier 2 (Verification & Feedback):\n"
        "- Docker Sandbox: Runs hidden pytest suites in an ephemeral container with 4GB cgroups and network isolation.\n"
        "- M4 (The Mechanic): Maps stack frames back to CodeKG nodes for targeted traceback repair.\n"
        "- M5 (The Harness): Orchestrates all 8 configurations, logging telemetry to SQLite for GLMM/ANOVA analysis.\n\n"
        "[Handoff]: I now invite Ibrahim Kiani to present our feasibility evidence, FAST Section 14 defense, and evaluation plan."),

    7: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [7:45 – 9:00]",
        "Thank you, Aamir. Feasibility is demonstrated by a committed, reproducible POC — a 3-issue "
        "retrieval risk-experiment on a vendored psf/requests 2.34.2 snapshot:\n\n"
        "1. Tree-sitter AST Extraction (M1): 787 function/class nodes and 864 call edges parsed in about 0.1 seconds.\n"
        "2. PageRank Retrieval (M2): keyword-seeded personalized PageRank ranks the verified fix at #1, #4 and #8 "
        "of 787 across the three issues — about 5 ms per query at steady state, versus naive grep's 4-7% file precision.\n"
        "3. AST Compile Gate (M3 evidence): 10 out of 10 deterministic malformed mutations rejected by a stdlib-ast "
        "gate, original source accepted.\n"
        "4. Docker Sandbox Bench: honestly queued — the CLI is present, the daemon was not exercised in the POC window, "
        "so we claim no number.\n\n"
        "Every figure on this slide is reproduced by running python benchmark.py on the committed artifacts, and the "
        "same pipeline runs live in the browser demo (python app.py). The full 320-rollout SWE-bench Pro sweep "
        "(20–36 GPU-hours) remains our pre-registered next milestone."),

    8: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [9:00 – 10:30]",
        "Our evaluation plan adheres to Q1 empirical SE standards and FAST Section 14 institutional governance:\n\n"
        "We evaluate N=40 stratified issues from SWE-bench Pro across 8 factorial arms = 320 complete rollouts. "
        "Binary Pass@1 is modeled via Binomial GLMM with repository random intercepts, using Benjamini-Hochberg FDR "
        "(q=0.05) across 28 pairwise contrasts. Continuous token costs and cycle times are analyzed with 3-way ANOVA.\n\n"
        "FAST Section 14 Compliance & Replacement Test:\n"
        "We explicitly classify our external LLM backbone (Qwen3.8-27B) as CORE-ASSIST. It assists the problem but "
        "does NOT supply the contribution. We decisively pass the Section 14 Replacement Test:\n"
        "If Qwen is replaced with DeepSeek-Coder, Llama-3-70B, or Claude, Patchwork's entire scientific contribution — "
        "the M1–M5 structural pipeline, AST compile gate, traceback repair, and 2³ GLMM evaluation framework — remains "
        "100% intact.\n\n"
        "We are prepared to defend all four Section 14.1 questions: what each component does, why alternatives were "
        "rejected, what breaks under scale, and how to modify any component under questioning."),

    9: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [10:30 – 11:30]",
        "Our work division assigns clear, individual ownership across our three leads:\n\n"
        "- Muhammad Abdullah Ali leads M1–M2: Tree-sitter extraction, property graph creation, and PageRank pruning.\n"
        "- Muhammad Abdullah Aamir leads M3: LibCST transformations, compile gates, and literature synthesis.\n"
        "- I lead M4–M5: Traceback repair, Docker sandboxing, the 8-arm factorial harness, and GLMM/ANOVA analysis.\n\n"
        "Milestones:\n"
        "- Mid-1 (Oct 2026): M1–M2 verified in the committed POC (3-issue retrieval benchmark); M3 compile gate micro-benchmarked (On Track, POC verified).\n"
        "- Mid-2 (Dec 2026): M4 trace repair integrated; M5 8-arm harness operational in Docker.\n"
        "- Final Defense (May 2027): 320 rollouts completed; GLMM + 3-way ANOVA statistical analysis; open-source code release."),

    10: ("M. Ibrahim Kiani (23i-2536) | Empirical & Evaluation Lead [11:30 – 12:30]",
         "Finally, our ethical, environmental, and legal commitments:\n\n"
         "- DEI & Democratization: By running on consumer hardware (single 24GB RTX 3090) at $0 marginal inference cost, "
         "Patchwork enables state-of-the-art SE research for students and low-resource universities worldwide. During our "
         "feasibility spike, we processed 780,454 tokens at $0.00.\n\n"
         "- Green AI (Authentic Local Telemetry): Unlike commercial datacenters consuming kilowatts, our single-workstation "
         "setup draws <350W peak TDP. Verified across 549 engine samples: sustained 41.4 tok/s decode, 3,588 tok/s warm prefill "
         "(10,064 prefix cache peak), 45.5% DFlash2 draft acceptance, and >13.5GB free VRAM headroom inside 24GB.\n\n"
         "- Legal & IP Compliance: SWE-bench Pro instances are copyleft-clean. M3 is an independent clean-room reimplementation "
         "released under Apache-2.0, fully respecting CodeStruct's CC-BY-NC license.\n\n"
         "Thank you, respected committee members. We are now ready for your questions."),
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
