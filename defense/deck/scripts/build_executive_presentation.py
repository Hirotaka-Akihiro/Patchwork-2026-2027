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
    1: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [0:00 – 0:35]",
        "Respected committee members: anyone who has used an AI coding agent has watched it fail "
        "in real time. It floods context with thousand-line grep searches, breaks files with 'patch failed to apply', "
        "and apologizes while burning your tokens in blind test loops.\n\n"
        "Treating code like plain text breaks down in real repositories. Over the last three years, researchers "
        "proposed three isolated structural fixes: code knowledge graphs, lossless CST surgery, and traceback repair. "
        "Yet every published paper evaluated their fix in a vacuum.\n\n"
        "I am Abdullah Ali, presenting with Abdullah Aamir and Ibrahim Kiani. We propose Patchwork: a research platform "
        "connecting M1 through M5 to conduct the first controlled 2³ factorial study on SWE-bench Pro, backed by a working "
        "proof-of-concept that we will demonstrate live today."),

    2: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [0:35 – 1:05]",
        "Here is the empirical reality of those failures. In large codebases, flat keyword grep floods "
        "the context with thousands of irrelevant lines — in our motivating case study, fourteen hundred matches "
        "across thirty-eight files with over ninety-nine percent noise.\n\n"
        "In our own measured POC on requests, flat grep produced ninety-six percent false-positive noise across "
        "twenty-five files. Then, prior literature from CodeStruct — published at ACL 2026 — "
        "measured tool-error reductions of seventy-six to eighty-eight percent on capable models, and drove the "
        "empty-patch rate from forty-six point six percent down to seven point two percent. And TraceCoder showed that blind test reruns burn context on random edits.\n\n"
        "Each failure was studied in isolation. At Final-1, we establish the true empirical naive baseline on "
        "SWE-bench Pro and measure the joint lift of all three."),

    3: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [1:05 – 1:35]",
        "The software engineering community recognized these flaws. One team built code knowledge graphs for retrieval. "
        "Another built lossless Concrete Syntax Tree surgery. A third fed execution traces back to the model.\n\n"
        "However, every prior system was evaluated in complete isolation, keeping other stages naive. "
        "No one has built an integrated pipeline to test whether these tools compound constructively or "
        "compete for the same token budget. That engineering and empirical gap is where Patchwork begins."),

    4: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [1:35 – 2:05]",
        "Patchwork unites four foundational pillars into a cohesive platform. First, RepoGraph: extracting an "
        "AST property graph and using Personalized PageRank to prune repository symbols down to a compact, "
        "top-fifteen subgraph under 3.5K tokens.\n\n"
        "Second, CodeStruct and LibCST: performing lossless Concrete Syntax Tree, or CST, surgery. Unlike standard "
        "ASTs which discard whitespace and comments, LibCST preserves original formatting while an in-memory compile "
        "gate validates syntax before writing to disk. Third, TraceCoder: mapping pytest exception frames straight to "
        "failing AST nodes. And fourth, Montgomery and Kitchenham's factorial experimental design to systematically "
        "isolate main and interaction effects."),

    5: ("M. Abdullah Ali (23i-2523) | System & Problem Lead [2:05 – 2:35]",
        "Why is this a complex computing challenge? Because in autonomous repair, you cannot just throw "
        "more tools at the model. Under a fixed context budget, graph retrieval and error logs compete directly "
        "for memory with the model's reasoning space.\n\n"
        "This creates a non-linear optimization problem across eight system configurations. We formulate a "
        "pre-registered hypothesis to prove whether combining structural search, surgery, and repair achieves "
        "true super-additive synergy.\n\n"
        "[Handoff]: I now hand over to Abdullah Aamir to present Patchwork's architecture and working implementation."),

    6: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [2:35 – 3:05]",
        "Thank you, Ali. Patchwork operates as a two-tier autonomous repair engine. When a defect report "
        "arrives, Tier One parses the repository into an AST property graph, extracts the relevant code subgraph, "
        "and generates a syntax-validated CST edit.\n\n"
        "Tier Two then verifies the patch inside an isolated Docker sandbox. If tests fail, the traceback "
        "loops directly back to the policy for targeted re-synthesis. Our evaluation design benchmarks this complete "
        "pipeline across forty stratified SWE-bench Pro defects with three hundred and twenty total rollouts across all eight arms."),

    7: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [3:05 – 3:35]",
        "Our core architectural feasibility is already verified by our committed proof-of-concept. Testing on Python's requests "
        "library, our Tree-sitter engine parsed seven hundred and eighty-seven functions in a tenth of a second.\n\n"
        "Personalized PageRank successfully localized the true bug to the top ranks, and our compile gate rejected "
        "ten out of ten malformed syntax edits before disk write. We will demonstrate this live right after the slides "
        "on our local server."),

    8: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [3:35 – 4:05]",
        "Our evaluation methodology enforces strict scientific rigor. We benchmark forty stratified issues "
        "across all eight factorial configurations under identical 245K context and 45-minute timeout parity.\n\n"
        "Under FAST Section 14 guidelines, our local LLM is strictly classified as Core-Assist. If you swap Qwen "
        "for Llama or DeepSeek, Patchwork's core contribution — our structural graph pipeline, CST compile gate, "
        "traceback repair, and factorial framework — remains one hundred percent intact."),

    9: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [4:05 – 4:35]",
        "Our project assigns clear individual ownership. Ali owns graph extraction and PageRank search. "
        "I own LibCST concrete syntax tree surgery and compile gates. Ibrahim Kiani leads Docker sandboxing, "
        "telemetry logging, and statistical modeling.\n\n"
        "Our Mid-1 deliverable is already verified by our working proof-of-concept. Mid-2 delivers the automated "
        "Docker harness, and our Final Defense provides the complete 320-run benchmark package and open-source CLI release."),

    10: ("M. Abdullah Aamir (23i-2538) | Methodology & Architecture Lead [4:35 – 5:05]",
         "Finally, real-world accessibility and green AI. While proprietary agents require thousands of dollars "
         "in cloud API credits, Patchwork runs completely on a single desktop GPU at zero marginal cost, drawing less "
         "power than a desktop workstation.\n\n"
         "We maximize hardware efficiency with less than half a gigabyte of free memory under full load. Patchwork "
         "delivers an operable, privacy-preserving repair platform for developers and researchers. Respected committee, "
         "this concludes our presentation, and we now invite you to our live demonstration of the working proof-of-concept on localhost:8000."),
}
SPEAKERS = {
    1: "M. Abdullah Ali",
    2: "M. Abdullah Ali",
    3: "M. Abdullah Ali",
    4: "M. Abdullah Ali",
    5: "M. Abdullah Ali",
    6: "M. Abdullah Aamir",
    7: "M. Abdullah Aamir",
    8: "M. Abdullah Aamir",
    9: "M. Abdullah Aamir",
    10: "M. Abdullah Aamir",
}

# ---------------------------------------------------------------------------
# Slide builders
# ---------------------------------------------------------------------------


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
    b.p("SYSTEM OBJECTIVE & CONTRIBUTION (STREAM A)", size=10.5, color=INDIGO, bold=True, after=3)
    b.p("Autonomous structural repair engine compounding graph retrieval, syntax surgery, and closed-loop verification.",
        size=16, color=SLATE_900, bold=True, after=3)
    b.p("Operable agent platform & CLI with factorial benchmark validation on SWE-bench Pro",
        size=13, color=SLATE_700)

    # Team Roster Cards (3 clean vertical cards with full-width names)
    ty = 4.15
    th = 2.05
    members = [
        ("M. Abdullah Ali", "Student ID: 23i-2523", "LEAD: M1–M2 (RETRIEVAL)", "System & Problem Lead", INDIGO),
        ("M. Abdullah Aamir", "Student ID: 23i-2538", "LEAD: M3 (AST SURGERY)", "Methodology Lead", AMBER),
        ("M. Ibrahim Kiani", "Student ID: 23i-2536", "LEAD: M4–M5 (EVALUATION)", "Empirical & Evaluation Lead", EMERALD),
    ]
    mw = (CONTENT_W - 0.44) / 3
    for i, (name, roll, badge, role, accent) in enumerate(members):
        mx = MARGIN + i * (mw + 0.22)
        card(s, mx, ty, mw, th, accent=accent, fill=WHITE)
        _, tf = textbox(s, mx + 0.35, ty + 0.14, mw - 0.50, 0.65)
        b = TextBuilder(tf)
        b.p(name, size=16.5, color=SLATE_900, bold=True, after=2)
        b.p(roll, size=12, color=SLATE_500)
        chip_fill = INDIGO_TINT if accent == INDIGO else (EMERALD_TINT if accent == EMERALD else RGBColor(0xFE, 0xF3, 0xC7))
        chip(s, mx + 0.35, ty + 0.84, mw - 0.70, 0.32, badge,
             fill=chip_fill, text_color=accent, size=9, radius=0.5)
        _, tf = textbox(s, mx + 0.35, ty + 1.28, mw - 0.50, 0.45)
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
        ("-76.2%→-87.8% Tool Errors", "CodeStruct (ACL '26) Capable-Model Reduction",
         "Empty-patch rate falls 46.6% → 7.2% once edits are structure-verified", INDIGO),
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
    card(s, L, y + 0.02, W, 0.68, fill=INDIGO_TINT, line=INDIGO, accent=INDIGO)
    _, tf = textbox(s, L + 0.35, y + 0.08, W - 0.55, 0.52, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p([("FINAL-1 TARGET  ", {"size": 13.5, "bold": True, "color": INDIGO, "font": FONT_MONO}),
         ("Establish SWE-bench Pro naive baseline · Measure compound structural lift",
          {"size": 11.2, "color": SLATE_900, "bold": True})])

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
            ("Critical Bottleneck", "Unranked keyword text flood", RUBY, False),
            ("Patchwork Mechanism", "AST Graph PageRank Subgraphs", INDIGO, True),
            ("Quantified Metric", "+32.8% Relative Lift (RepoGraph ICLR '25)", SLATE_900, True),
        ]),
        ("LOSSLESS CST SURGERY", "LibCST / CodeStruct", AMBER, [
            ("SOTA Paradigm", "Unified diff strings (Aider)", SLATE_900, False),
            ("Critical Bottleneck", "Whitespace drift & invalid AST syntax", RUBY, False),
            ("Patchwork Mechanism", "Lossless CST Node Transformations", AMBER, True),
            ("Quantified Metric", "Cuts Tokens & Lifts Pass@1 (CodeStruct ACL '26)", SLATE_900, True),
        ]),
        ("CLOSED-LOOP REPAIR", "Docker / TraceCoder", EMERALD, [
            ("SOTA Paradigm", "Blind whole-issue re-prompting", SLATE_900, False),
            ("Critical Bottleneck", "Zero stack frame fault localization", RUBY, False),
            ("Patchwork Mechanism", "Pytest Trace to Symbol Mapping", EMERALD, True),
            ("Quantified Metric", "Fault-to-Frame Mapping (TraceCoder ICSE '26)", SLATE_900, True),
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
        size=13.5, color=SLATE_900, bold=True)

    add_notes(s, *NOTES[3])
    return s


def slide04_literature(prs):
    s = new_slide(prs)
    rect(s, 0, 0, SW, SH, WHITE)
    header(s, "04 · R&D & Literature",
           "Foundational Research Pillars",
           page=4, speaker=SPEAKERS[4])

    cw = (CONTENT_W - 0.28) / 2
    ch = 2.05
    pillars = [
        ("01 · RepoGraph (ICLR '25)", "Structural Retrieval via Knowledge Graphs", INDIGO,
         "AST Directed Property Graph + Personalized PageRank",
         "Prunes repository symbols to top-15 subgraph (<3.5K tokens)"),
        ("02 · CodeStruct / LibCST (ACL '26)", "Lossless Concrete Syntax Tree Surgery", AMBER,
         "Lossless formatting round-trips + compile-gate checks",
         "Rejects malformed syntax before disk commit"),
        ("03 · TraceCoder (ICSE '26)", "Localized Execution & Traceback Repair", EMERALD,
         "Pytest exception frames mapped directly to symbol nodes",
         "Eliminates blind re-prompting; preserves context budget"),
        ("04 · Montgomery / Kitchenham", "Rigorous Factorial Experimental Design", RUBY,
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
         "Binomial GLMM with repository random intercepts + 3-way ANOVA", EMERALD),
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
    card(s, L, y + 0.02, W, 0.76, fill=INDIGO_TINT, line=INDIGO, accent=INDIGO)
    _, tf = textbox(s, L + 0.38, y + 0.06, W - 0.55, 0.64, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("PRE-REGISTERED STATISTICAL HYPOTHESIS", size=10, color=INDIGO, bold=True, after=2)
    b.p("Testing H₀: β_REV = 0  vs.  H₁: β_REV > 0  (Super-Additive Synergy)",
        size=13, color=SLATE_900, bold=True, font=FONT_MONO)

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

    # Top Hero Objective Card (Product & Evaluation targets)
    c1_h = 1.90
    card(s, L, CONTENT_TOP, W, c1_h, accent=INDIGO, fill=CARD_FILL)
    _, tf = textbox(s, L + 0.38, CONTENT_TOP + 0.14, W - 0.55, c1_h - 0.26)
    b = TextBuilder(tf)
    b.p("SYSTEM OBJECTIVES & EVALUATION TARGET (FYP §2)", size=10.5, color=INDIGO, bold=True, after=2)
    b.p("Operable structural repair engine evaluated under matched 245K budgets.",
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
    b.p("AST Graph Retrieval (M1–M2) → Local Agent Policy → LibCST CST Surgery (M3)", size=12.5, color=SLATE_700, after=5)
    b.p("Tier 2: Sandbox Verification & Closed Loop", size=15, color=SLATE_900, bold=True, after=1)
    b.p("Docker Sandbox (Pytest) → Traceback Repair (M4) → Closed-Loop Re-prompt", size=12.5, color=SLATE_700)

    # Bottom Contribution Banner
    cy = c2_y + c2_h + 0.12
    card(s, L, cy, W, 0.58, fill=EMERALD, line=None, radius=0.12)
    _, tf = textbox(s, L + 0.25, cy + 0.05, W - 0.50, 0.48, anchor=MSO_ANCHOR.MIDDLE)
    b = TextBuilder(tf)
    b.p("First budget-matched structural agent & factorial benchmark on SWE-bench Pro.",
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
         "stdlib-ast gate rejects 10/10 invalid edits before disk write", EMERALD),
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
    b.p("• N = 40 Stratified GitHub Issue Instances", size=13.5, color=SLATE_900, bold=True, after=2)
    b.p("• 320 Complete Agent Rollouts (8 Arms × 40 Instances)", size=12.5, color=SLATE_700, after=2)
    b.p("• Strict 245K context & 45-min timeout parity across all arms", size=12, color=INDIGO, bold=True)

    # Card 2 (Bottom-Left): Statistical Modeling
    c2_y = c1_y + ch + gap
    card(s, X1, c2_y, COL_W, ch, accent=EMERALD, fill=CARD_FILL)
    _, tf = textbox(s, X1 + 0.38, c2_y + 0.14, COL_W - 0.60, ch - 0.28)
    b = TextBuilder(tf)
    b.p("STATISTICAL RIGOR & INTERACTION MODELING", size=10.5, color=EMERALD, bold=True, after=2)
    b.p("GLMM & 3-Way ANOVA Pipeline", size=19, color=SLATE_900, bold=True, after=3)
    b.p("• Binomial GLMM modeling Pass@1 with repository random intercepts", size=13.5, color=SLATE_900, bold=True, after=2)
    b.p("• 3-way ANOVA measuring continuous token consumption and latency", size=12.5, color=SLATE_700, after=2)
    b.p("• Significance: α = 0.05 with FDR correction across 28 contrasts", size=12, color=EMERALD, bold=True, font=FONT_MONO)

    # Card 3 (Top-Right): FAST §14 Classification
    card(s, X2, c1_y, COL_W, ch, accent=AMBER, fill=CARD_FILL)
    _, tf = textbox(s, X2 + 0.38, c1_y + 0.14, COL_W - 0.60, ch - 0.28)
    b = TextBuilder(tf)
    b.p("FAST §14 GENAI COMPLIANCE", size=10.5, color=AMBER, bold=True, after=2)
    b.p("External Dependency Classification", size=19, color=SLATE_900, bold=True, after=3)
    b.p("• Local Qwen3.8-27B Policy: Core-Assist (Permitted)", size=13.5, color=SLATE_900, bold=True, after=2)
    b.p("• Core-Replacement: 0% (Scientific contribution is orchestration)", size=12.5, color=SLATE_700, after=2)
    b.p("• $0 marginal cost execution on dedicated offline local GPU", size=12, color=AMBER, bold=True)

    # Card 4 (Bottom-Right): Replacement Test & Risks
    card(s, X2, c2_y, COL_W, ch, accent=RUBY, fill=CARD_FILL)
    _, tf = textbox(s, X2 + 0.38, c2_y + 0.14, COL_W - 0.60, ch - 0.28)
    b = TextBuilder(tf)
    b.p("INSTITUTIONAL GOVERNANCE & CONTROLS", size=10.5, color=RUBY, bold=True, after=2)
    b.p("Section 14 Replacement Test", size=19, color=SLATE_900, bold=True, after=3)
    b.p("• Contributions survive 100% intact if LLM backbone is swapped", size=13.5, color=EMERALD, bold=True, after=2)
    b.p("• Frozen temperature (τ = 0.2) + fixed seeds eliminate stochastic drift", size=12.5, color=SLATE_700, after=2)
    b.p("• Isolated Docker containers with 4GB RAM & 60s watchdogs", size=12, color=SLATE_700)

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
         "Subgraph Pruning via PageRank",
         "SWE-bench Pro Slicing & Profiling"),
        ("M. Abdullah Aamir", "23i-2538 · Methodology Lead", "M3", AMBER,
         "LibCST Lossless CST Surgery",
         "compile() Gate & Diff Fallback Engine",
         "Empirical Methodology Synthesis"),
        ("M. Ibrahim Kiani", "23i-2536 · Empirical Lead", "M4–M5", EMERALD,
         "Traceback to Symbol Mapping",
         "Docker Sandboxing & SQLite DB",
         "GLMM & 3-Way ANOVA Pipeline"),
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
         "M1–M3 Verified POC", "3-issue retrieval & compile gate verified"),
        ("MID-2 · DEC 2026", "SCHEDULED", INDIGO_ACTIVE,
         "M4 Trace & M5 Harness", "Docker sandbox & timing pilot operational"),
        ("FINAL · MAY 2027", "TARGET", EMERALD,
         "320 Rollouts & Analysis", "GLMM / ANOVA & open-source release"),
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
         "41.4 tok/s sustained decode · <0.5GB free VRAM under full 245K load."),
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
