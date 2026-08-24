"""
Master pipeline to generate high-fidelity 60fps animations and embed them into Patchwork FYP Defense PPTX.
Slide 08: Pristine orthogonal 2-tier architecture with straight vertical conduits and clean feedback routing.
Slide 03: Fast typing terminal displaying 142 grep matches across 38 files with 99.3% false positive breakdown vs graph precision.
Slide 21: ANOVA statistical interaction proof.
"""

import os
import shutil
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio
import win32com.client

# Colors
BG_WHITE = (255, 255, 255)
CARD_BG = (255, 255, 255)
CARD_BORDER = (226, 232, 240)
DARK_BG = (15, 23, 42)
TEXT_MAIN = (15, 23, 42)
TEXT_MUTED = (100, 116, 139)
ACCENT_BLUE = (44, 92, 134)
ACCENT_GREEN = (30, 110, 99)
ACCENT_ORANGE = (193, 105, 79)
ACCENT_GOLD = (199, 149, 46)
ACCENT_PURPLE = (126, 34, 206)

def get_font(size, bold=False):
    fonts = [
        "C:\\Windows\\Fonts\\segoeuib.ttf" if bold else "C:\\Windows\\Fonts\\segoeui.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf" if bold else "C:\\Windows\\Fonts\\arial.ttf",
    ]
    for f in fonts:
        if os.path.exists(f):
            try: return ImageFont.truetype(f, size)
            except Exception: pass
    return ImageFont.load_default()

def get_mono_font(size, bold=False):
    fonts = [
        "C:\\Windows\\Fonts\\consola.ttf",
        "C:\\Windows\\Fonts\\cour.ttf"
    ]
    for f in fonts:
        if os.path.exists(f):
            try: return ImageFont.truetype(f, size)
            except Exception: pass
    return ImageFont.load_default()

def draw_rounded_rect(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)

# ==============================================================================
# 1. SLIDE 08: Architecture (Clean 2-Tier with Straight Conduits & Direct Repair)
# ==============================================================================
def render_slide08():
    out_path = 'presentation/videos/anim_slide08_architecture.mp4'
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    w, h = 1920, 800
    fps, duration = 30, 12
    total_frames = fps * duration
    writer = imageio.get_writer(out_path, fps=fps, codec='libx264', quality=8, ffmpeg_params=['-pix_fmt', 'yuv420p'])

    font_title = get_font(20, bold=True)
    font_sub = get_font(13)
    font_badge = get_font(12, bold=True)
    font_toggle = get_font(12, bold=True)
    font_mono = get_mono_font(13, bold=True)
    font_mono_small = get_mono_font(11)
    font_head = get_font(17, bold=True)
    font_sec = get_font(14, bold=True)

    # Node positions (M4 placed directly below Docker Sandbox for clean, zero-crossing flow)
    nodes = {
        'repo':    {'x': 30,   'y': 50,  'w': 210, 'h': 130, 'title': 'Repo & Issue',    'sub': 'SWE-bench Pro Task + AST', 'badge': None, 'color': (37, 99, 235), 'border': (191, 219, 254), 'fill': (248, 250, 252)},
        'm12':     {'x': 280,  'y': 50,  'w': 230, 'h': 130, 'title': 'M1–M2: Retrieval', 'sub': 'The Map-Maker (PageRank)', 'badge': 'T1 CONDUIT', 'color': ACCENT_BLUE, 'border': (186, 230, 253), 'fill': (240, 249, 255)},
        'policy':  {'x': 550,  'y': 50,  'w': 240, 'h': 130, 'title': 'Agent Policy',    'sub': 'Qwen3.8-27B Local Backbone', 'badge': '245K CTX BUDGET', 'color': ACCENT_PURPLE, 'border': (233, 213, 255), 'fill': (250, 245, 255)},
        'm3':      {'x': 830,  'y': 50,  'w': 230, 'h': 130, 'title': 'M3: Editing',      'sub': 'The Scalpel (LibCST + Gate)', 'badge': 'T2 CONDUIT', 'color': ACCENT_ORANGE, 'border': (254, 215, 170), 'fill': (255, 247, 237)},
        'docker':  {'x': 1100, 'y': 50,  'w': 230, 'h': 130, 'title': 'Docker Sandbox',  'sub': 'Isolated Multi-Container', 'badge': 'HIDDEN PYTEST SUITE', 'color': (15, 118, 110), 'border': (204, 251, 241), 'fill': (240, 253, 250)},
        'm4':      {'x': 1100, 'y': 250, 'w': 230, 'h': 120, 'title': 'M4: Repair Loop',  'sub': 'Traceback -> Graph Mapper', 'badge': 'T3 CONDUIT', 'color': ACCENT_GOLD, 'border': (254, 240, 138), 'fill': (254, 252, 232)}
    }

    configs = [
        ('000: Naive Baseline', False, False, False),
        ('100: Retrieval Only', True, False, False),
        ('010: Editing Only',   False, True, False),
        ('001: Repair Only',    False, False, True),
        ('110: Ret + Edit',     True, True, False),
        ('101: Ret + Rep',      True, False, True),
        ('011: Edit + Rep',     False, True, True),
        ('111: Patchwork (All)', True, True, True),
    ]

    for f in range(total_frames):
        t = f / total_frames
        img = Image.new('RGB', (w, h), BG_WHITE)
        draw = ImageDraw.Draw(img)

        cfg_idx = int((t * 8)) % 8
        cfg_name, t1_on, t2_on, t3_on = configs[cfg_idx]

        # ----------------------------------------------------------------------
        # Vertical Toggle Conduits (M5 to Modules)
        # ----------------------------------------------------------------------
        # M1-M2 Conduit (x = 395) - Straight UP from M5 to M1-M2
        conduit_m12_x = 395
        col1 = ACCENT_BLUE if t1_on else (203, 213, 225)
        draw.line([(conduit_m12_x, 460), (conduit_m12_x, 180)], fill=col1, width=3 if t1_on else 2)
        if t1_on:
            p_m12 = (t * 8) % 1.0
            py = 460 - p_m12 * (460 - 180)
            draw.ellipse((conduit_m12_x - 5, py - 5, conduit_m12_x + 5, py + 5), fill=ACCENT_BLUE)

        # M3 Conduit (x = 945) - Straight UP from M5 to M3
        conduit_m3_x = 945
        col2 = ACCENT_ORANGE if t2_on else (203, 213, 225)
        draw.line([(conduit_m3_x, 460), (conduit_m3_x, 180)], fill=col2, width=3 if t2_on else 2)
        if t2_on:
            p_m3 = (t * 8) % 1.0
            py = 460 - p_m3 * (460 - 180)
            draw.ellipse((conduit_m3_x - 5, py - 5, conduit_m3_x + 5, py + 5), fill=ACCENT_ORANGE)

        # M4 Conduit (x = 1215) - Straight UP from M5 to M4
        conduit_m4_x = 1215
        col3 = ACCENT_GOLD if t3_on else (203, 213, 225)
        draw.line([(conduit_m4_x, 460), (conduit_m4_x, 370)], fill=col3, width=3 if t3_on else 2)
        if t3_on:
            p_m4 = (t * 8) % 1.0
            py = 460 - p_m4 * (460 - 370)
            draw.ellipse((conduit_m4_x - 5, py - 5, conduit_m4_x + 5, py + 5), fill=ACCENT_GOLD)

        # ----------------------------------------------------------------------
        # Pipeline Flow Arrows
        # ----------------------------------------------------------------------
        # Forward Left-to-Right Pipeline
        draw.line([(240, 115), (280, 115)], fill=(148, 163, 184), width=3)
        draw.polygon([(280, 115), (272, 110), (272, 120)], fill=(148, 163, 184))

        draw.line([(510, 115), (550, 115)], fill=(148, 163, 184), width=3)
        draw.polygon([(550, 115), (542, 110), (542, 120)], fill=(148, 163, 184))

        draw.line([(790, 115), (830, 115)], fill=(148, 163, 184), width=3)
        draw.polygon([(830, 115), (822, 110), (822, 120)], fill=(148, 163, 184))

        draw.line([(1060, 115), (1100, 115)], fill=(148, 163, 184), width=3)
        draw.polygon([(1100, 115), (1092, 110), (1092, 120)], fill=(148, 163, 184))

        # Docker -> M4: Pytest Failure Traceback (Drops straight down)
        draw.line([(1215, 180), (1215, 250)], fill=(239, 68, 68), width=3)
        draw.polygon([(1215, 250), (1210, 242), (1220, 242)], fill=(239, 68, 68))
        draw.text((1225, 205), "pytest failure traceback", fill=(220, 38, 38), font=font_mono_small)

        # M4 -> Agent Policy: Localized Repair Feedback (Runs left along y=310, then straight UP to Policy)
        draw.line([(1100, 310), (670, 310)], fill=ACCENT_GOLD, width=3)
        draw.line([(670, 310), (670, 180)], fill=ACCENT_GOLD, width=3)
        draw.polygon([(670, 180), (665, 188), (675, 188)], fill=ACCENT_GOLD)
        draw.text((685, 288), "repaired subgraph context feedback", fill=(161, 98, 7), font=font_mono_small)

        # Bridge indicator where feedback loop intersects M3 conduit
        draw.arc((conduit_m3_x - 8, 310 - 8, conduit_m3_x + 8, 310 + 8), start=0, end=180, fill=ACCENT_GOLD, width=3)

        # Animated Pulse on Core Pipeline
        pulse_x = 30 + ((t * 4) % 1.0) * (1100 - 30)
        draw.ellipse((pulse_x - 6, 115 - 6, pulse_x + 6, 115 + 6), fill=(37, 99, 235))

        # ----------------------------------------------------------------------
        # Draw Nodes
        # ----------------------------------------------------------------------
        for key, n in nodes.items():
            draw_rounded_rect(draw, (n['x'], n['y'], n['x'] + n['w'], n['y'] + n['h']), radius=12, fill=n['fill'], outline=n['border'], width=2)
            draw_rounded_rect(draw, (n['x'], n['y'] + 10, n['x'] + 6, n['y'] + n['h'] - 10), radius=3, fill=n['color'])
            
            draw.text((n['x'] + 18, n['y'] + 16), n['title'], fill=TEXT_MAIN, font=font_title)
            draw.text((n['x'] + 18, n['y'] + 46), n['sub'], fill=TEXT_MUTED, font=font_sub)

            if key == 'm12':
                t_label = "TOGGLE: [ACTIVE]" if t1_on else "TOGGLE: [BYPASSED]"
                t_bg = (224, 242, 254) if t1_on else (241, 245, 249)
                t_fg = ACCENT_BLUE if t1_on else (148, 163, 184)
                draw_rounded_rect(draw, (n['x'] + 18, n['y'] + 80, n['x'] + 180, n['y'] + 110), radius=6, fill=t_bg)
                draw.text((n['x'] + 26, n['y'] + 87), t_label, fill=t_fg, font=font_toggle)
            elif key == 'm3':
                t_label = "TOGGLE: [ACTIVE]" if t2_on else "TOGGLE: [BYPASSED]"
                t_bg = (255, 237, 213) if t2_on else (241, 245, 249)
                t_fg = ACCENT_ORANGE if t2_on else (148, 163, 184)
                draw_rounded_rect(draw, (n['x'] + 18, n['y'] + 80, n['x'] + 180, n['y'] + 110), radius=6, fill=t_bg)
                draw.text((n['x'] + 26, n['y'] + 87), t_label, fill=t_fg, font=font_toggle)
            elif key == 'm4':
                t_label = "TOGGLE: [ACTIVE]" if t3_on else "TOGGLE: [BYPASSED]"
                t_bg = (254, 249, 195) if t3_on else (241, 245, 249)
                t_fg = (161, 98, 7) if t3_on else (148, 163, 184)
                draw_rounded_rect(draw, (n['x'] + 18, n['y'] + 75, n['x'] + 180, n['y'] + 105), radius=6, fill=t_bg)
                draw.text((n['x'] + 26, n['y'] + 82), t_label, fill=t_fg, font=font_toggle)
            elif key == 'policy':
                draw_rounded_rect(draw, (n['x'] + 18, n['y'] + 80, n['x'] + 180, n['y'] + 110), radius=6, fill=(243, 232, 255))
                draw.text((n['x'] + 26, n['y'] + 87), "245K CTX BUDGET", fill=(107, 33, 168), font=font_badge)
            elif key == 'docker':
                draw_rounded_rect(draw, (n['x'] + 18, n['y'] + 80, n['x'] + 180, n['y'] + 110), radius=6, fill=(204, 251, 241))
                draw.text((n['x'] + 26, n['y'] + 87), "HIDDEN PYTEST SUITE", fill=(15, 118, 110), font=font_badge)

        # ----------------------------------------------------------------------
        # Lower Tier: M5 Harness Box
        # ----------------------------------------------------------------------
        m5_box = (30, 460, 1230, 760)
        draw_rounded_rect(draw, m5_box, radius=14, fill=(240, 253, 250), outline=ACCENT_GREEN, width=2)
        draw.text((55, 480), "M5: FACTORIAL ABLATION HARNESS & MCP SERVER", fill=ACCENT_GREEN, font=font_head)
        draw.text((55, 506), "Orchestrates all 2^3 = 8 configurations in isolated Docker containers with automated failure tagging", fill=TEXT_MUTED, font=font_sub)

        # Active Config Card inside M5
        draw_rounded_rect(draw, (55, 545, 340, 735), radius=10, fill=DARK_BG)
        draw.text((75, 565), f"ACTIVE CONFIG: [{cfg_idx+1}/8]", fill=(45, 212, 191), font=font_badge)
        draw.text((75, 600), cfg_name, fill=(255, 255, 255), font=font_title)
        draw.text((75, 640), f"T1 Retrieval:  {'[ON]' if t1_on else '[OFF]'}", fill=(186, 230, 253) if t1_on else (148, 163, 184), font=font_mono)
        draw.text((75, 665), f"T2 LibCST Edit: {'[ON]' if t2_on else '[OFF]'}", fill=(254, 215, 170) if t2_on else (148, 163, 184), font=font_mono)
        draw.text((75, 690), f"T3 Repair Loop: {'[ON]' if t3_on else '[OFF]'}", fill=(254, 240, 138) if t3_on else (148, 163, 184), font=font_mono)

        # M1-M2 Subcard in M5 (Positioned under M1-M2)
        m12_sub_bg = (224, 242, 254) if t1_on else (248, 250, 252)
        draw_rounded_rect(draw, (360, 545, 580, 735), radius=10, fill=m12_sub_bg, outline=ACCENT_BLUE if t1_on else CARD_BORDER, width=2)
        draw.text((380, 565), "M1–M2 Conduit (T1)", fill=ACCENT_BLUE, font=font_sec)
        draw.text((380, 595), "State: " + ("ACTIVE [1]" if t1_on else "BYPASSED [0]"), fill=TEXT_MAIN if t1_on else TEXT_MUTED, font=font_mono)
        draw.text((380, 625), "Tree-sitter AST Graph", fill=TEXT_MUTED, font=font_sub)
        draw.text((380, 645), "PageRank Subgraph", fill=TEXT_MUTED, font=font_sub)
        draw.text((380, 675), "Target: M1–M2 Module", fill=(71, 85, 105), font=font_mono_small)

        # M3 Subcard in M5 (Positioned under M3)
        m3_sub_bg = (255, 237, 213) if t2_on else (248, 250, 252)
        draw_rounded_rect(draw, (600, 545, 820, 735), radius=10, fill=m3_sub_bg, outline=ACCENT_ORANGE if t2_on else CARD_BORDER, width=2)
        draw.text((620, 565), "M3 Conduit (T2)", fill=ACCENT_ORANGE, font=font_sec)
        draw.text((620, 595), "State: " + ("ACTIVE [1]" if t2_on else "BYPASSED [0]"), fill=TEXT_MAIN if t2_on else TEXT_MUTED, font=font_mono)
        draw.text((620, 625), "LibCST AST Surgery", fill=TEXT_MUTED, font=font_sub)
        draw.text((620, 645), "Syntax Compile Gate", fill=TEXT_MUTED, font=font_sub)
        draw.text((620, 675), "Target: M3 Module", fill=(71, 85, 105), font=font_mono_small)

        # M4 Subcard in M5 (Positioned under M4)
        m4_sub_bg = (254, 249, 195) if t3_on else (248, 250, 252)
        draw_rounded_rect(draw, (840, 545, 1060, 735), radius=10, fill=m4_sub_bg, outline=ACCENT_GOLD if t3_on else CARD_BORDER, width=2)
        draw.text((860, 565), "M4 Conduit (T3)", fill=(161, 98, 7), font=font_sec)
        draw.text((860, 595), "State: " + ("ACTIVE [1]" if t3_on else "BYPASSED [0]"), fill=TEXT_MAIN if t3_on else TEXT_MUTED, font=font_mono)
        draw.text((860, 625), "Traceback-to-Node", fill=TEXT_MUTED, font=font_sub)
        draw.text((860, 645), "Localized Re-injection", fill=TEXT_MUTED, font=font_sub)
        draw.text((860, 675), "Target: M4 Module", fill=(71, 85, 105), font=font_mono_small)

        # Telemetry Stream Arrow (M5 -> Results DB)
        draw.line([(1230, 610), (1270, 610)], fill=ACCENT_GREEN, width=4)
        draw.polygon([(1270, 610), (1260, 603), (1260, 617)], fill=ACCENT_GREEN)

        # Results DB & Telemetry
        db_box = (1270, 460, 1890, 760)
        draw_rounded_rect(draw, db_box, radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((1300, 480), "RESULTS DB & TELEMETRY", fill=TEXT_MAIN, font=font_head)
        draw.text((1300, 506), "2^3 Factorial Metrics & Root-Cause Logging Schema", fill=TEXT_MUTED, font=font_sub)

        metrics = [
            ("• Metric 1: Resolved Rate", "[Pass hidden test suite in sandbox]", (37, 99, 235)),
            ("• Metric 2: Patch-Validity Rate", "[Pass AST & compile gate checks]", (16, 185, 129)),
            ("• Metric 3: Resource Efficiency", "[Tool turns & token consumption]", (147, 51, 234)),
            ("• Metric 4: Failure Taxonomy", "[Tag: AST | Budget | Logic Error]", (217, 119, 6))
        ]

        for m_idx, (m_title, m_desc, m_col) in enumerate(metrics):
            my = 550 + m_idx * 45
            draw_rounded_rect(draw, (1295, my, 1865, my + 38), radius=6, fill=(248, 250, 252))
            draw.text((1310, my + 10), m_title, fill=m_col, font=font_sec)
            draw.text((1560, my + 10), m_desc, fill=(71, 85, 105), font=font_mono_small)

        writer.append_data(np.array(img))

    writer.close()
    print(f"Generated {out_path}")

# ==============================================================================
# 2. SLIDE 03: Problem (Interactive Typing Terminal: 142 matches vs AST precision)
# ==============================================================================
def render_slide03():
    out_path = 'presentation/videos/anim_slide03_problem.mp4'
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    w, h = 1920, 284
    fps, duration = 30, 9
    total_frames = fps * duration
    writer = imageio.get_writer(out_path, fps=fps, codec='libx264', quality=8, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    
    font_mono = get_mono_font(13)
    font_mono_bold = get_mono_font(13, bold=True)
    font_head = get_font(17, bold=True)
    font_sub = get_font(13)
    font_badge = get_font(12, bold=True)
    font_status = get_mono_font(12, bold=True)

    command_full = "grep -rn \"handle_payment\" ."

    grep_lines = [
        ("docs/payments/api.md:42", "    # Note: calls handle_payment internally", True, "DOCSTRING NOISE"),
        ("tests/mocks/fixtures.py:118", "    \"handle_payment\" = mock_handler_fn", True, "TEST FIXTURE NOISE"),
        ("frontend/static/strings.json:14", "    \"btn_action\": \"handle_payment\"", True, "STRING LITERAL"),
        ("billing/legacy_v1.py:89", "    # deprecated ref to handle_payment", True, "DEAD CODE NOISE"),
        ("... [137 more matches]", "    142 matches across 38 files (11.8K tokens burned)", True, "99.3% NOISE SPEW"),
        ("payments/core.py:301", "def handle_payment(account, amount):", False, "1 TRUE AST TARGET")
    ]

    for f in range(total_frames):
        t = f / total_frames
        img = Image.new('RGB', (w, h), BG_WHITE)
        draw = ImageDraw.Draw(img)

        # Left Panel: Terminal
        term_box = (10, 10, 940, 274)
        draw_rounded_rect(draw, term_box, radius=10, fill=DARK_BG, outline=(51, 65, 85), width=2)
        
        # Terminal Header Bar
        draw_rounded_rect(draw, (10, 10, 940, 42), radius=10, fill=(30, 41, 59))
        draw.rectangle((10, 30, 940, 42), fill=(30, 41, 59))
        draw.ellipse((25, 20, 35, 30), fill=(239, 68, 68))
        draw.ellipse((42, 20, 52, 30), fill=(245, 158, 11))
        draw.ellipse((59, 20, 69, 30), fill=(16, 185, 129))
        draw.text((85, 17), "agent@swe-sandbox:~ (SWE-bench / Django-1.11 repository)", fill=(148, 163, 184), font=font_sub)

        # Fast Typing Phase (0 to 1.2s -> frame 0 to 36)
        typed_chars = int(min(1.0, f / 30.0) * len(command_full))
        curr_cmd = command_full[:typed_chars]
        cursor = "▋" if (f // 6) % 2 == 0 else ""
        draw.text((25, 48), f"$ {curr_cmd}{cursor}", fill=(248, 250, 252), font=font_mono_bold)

        # Output Display Phase
        if f > 25:
            draw.text((25, 70), "Searching 1,420 files... [142 matches found across 38 files — 11,840 context tokens]", fill=(251, 191, 36), font=font_status)
            visible_count = min(len(grep_lines), int((f - 28) / 10) + 1)
            for idx in range(visible_count):
                filepath, code, is_noise, tag = grep_lines[idx]
                line_y = 92 + idx * 26
                border_col = (239, 68, 68) if is_noise else (16, 185, 129)
                bg_col = (45, 20, 25) if is_noise else (20, 45, 35)
                
                draw_rounded_rect(draw, (20, line_y, 930, line_y + 24), radius=4, fill=bg_col, outline=border_col, width=1)
                draw.text((28, line_y + 4), filepath, fill=(252, 165, 165) if is_noise else (167, 243, 208), font=font_mono_bold)
                draw.text((250, line_y + 4), code[:48], fill=(203, 213, 225), font=font_mono)
                draw_rounded_rect(draw, (730, line_y + 2, 922, line_y + 22), radius=3, fill=border_col)
                draw.text((740, line_y + 4), tag, fill=(255, 255, 255), font=font_badge)

            draw_rounded_rect(draw, (20, 248, 930, 270), radius=4, fill=(127, 29, 29))
            draw.text((28, 251), "[GREP NOISE] 141 False Positives (99.3% Noise) · 11.8K Tokens Wasted · Context Blindness", fill=(254, 202, 202), font=font_badge)

        # Right Panel: Structural Property Graph (AST + PageRank)
        graph_box = (960, 10, 1910, 274)
        draw_rounded_rect(draw, graph_box, radius=10, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((985, 20), "STRUCTURAL PROPERTY GRAPH (AST + PAGERANK)", fill=TEXT_MAIN, font=font_head)
        draw.text((985, 46), "Follows AST definitions, caller-callee edges, and class hierarchies", fill=TEXT_MUTED, font=font_sub)

        gnodes = [
            (1090, 135, 'Issue Query Seed', 'Natural Language Ref', ACCENT_PURPLE),
            (1380, 135, 'handle_payment()', 'payments/core.py:301', ACCENT_GREEN),
            (1670, 135, 'process_transaction()', 'Caller FunctionDef', ACCENT_BLUE),
        ]
        gedges = [(0, 1), (1, 2)]
        for e1, e2 in gedges:
            n1 = gnodes[e1]; n2 = gnodes[e2]
            draw.line([(n1[0], n1[1]), (n2[0], n2[1])], fill=(203, 213, 225), width=3)
            pulse_prog = (t * 5 + e1 * 0.4) % 1.0
            px = n1[0] + pulse_prog * (n2[0] - n1[0])
            py = n1[1] + pulse_prog * (n2[1] - n1[1])
            draw.ellipse((px - 7, py - 7, px + 7, py + 7), fill=ACCENT_GREEN)

        for nx, ny, label, sub, col in gnodes:
            draw_rounded_rect(draw, (nx - 115, ny - 35, nx + 115, ny + 35), radius=10, fill=CARD_BG, outline=col, width=2)
            draw.text((nx - 95, ny - 24), label, fill=TEXT_MAIN, font=font_head)
            draw.text((nx - 95, ny + 4), sub, fill=TEXT_MUTED, font=font_sub)

        draw_rounded_rect(draw, (985, 215, 1885, 260), radius=6, fill=(236, 253, 245), outline=ACCENT_GREEN, width=1)
        draw.text((1005, 226), "[GRAPH PRECISION] 1 Exact Target Isolated · 0 False Positives · 350 Tokens (97% Context Reduction)", fill=(6, 95, 70), font=font_badge)

        writer.append_data(np.array(img))

    writer.close()
    print(f"Generated {out_path}")

# ==============================================================================
# 3. SLIDE 21: ANOVA Interaction Dynamics
# ==============================================================================
def render_slide21():
    out_path = 'presentation/videos/anim_slide21_anova.mp4'
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    w, h = 1920, 536
    fps, duration = 30, 6
    total_frames = fps * duration
    writer = imageio.get_writer(out_path, fps=fps, codec='libx264', quality=8, ffmpeg_params=['-pix_fmt', 'yuv420p'])

    font_head = get_font(20, bold=True)
    font_sub = get_font(14)
    font_badge = get_font(13, bold=True)
    font_mono = get_mono_font(14, bold=True)

    for f in range(total_frames):
        t = f / total_frames
        img = Image.new('RGB', (w, h), BG_WHITE)
        draw = ImageDraw.Draw(img)

        # Panel 1: Null Hypothesis (Additive / Parallel)
        p1 = (20, 20, 940, 516)
        draw_rounded_rect(draw, p1, radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((45, 40), "NULL HYPOTHESIS: ADDITIVE COMPOSITION (PARALLEL)", fill=TEXT_MAIN, font=font_head)
        draw.text((45, 70), "Main effects sum independently with zero interaction: H0: (αβ)ij = 0", fill=TEXT_MUTED, font=font_sub)

        draw.line([(100, 420), (880, 420)], fill=(148, 163, 184), width=2)
        draw.line([(100, 420), (100, 130)], fill=(148, 163, 184), width=2)
        draw.text((100, 435), "Retrieval OFF [0]", fill=TEXT_MAIN, font=font_mono)
        draw.text((700, 435), "Retrieval ON [1]", fill=TEXT_MAIN, font=font_mono)
        draw.text((30, 110), "Resolved Rate (%)", fill=TEXT_MUTED, font=font_sub)

        draw.line([(140, 360), (740, 280)], fill=(148, 163, 184), width=3)
        draw.text((755, 272), "Editing OFF", fill=(100, 116, 139), font=font_mono)
        draw.line([(140, 260), (740, 180)], fill=ACCENT_BLUE, width=4)
        draw.text((755, 172), "Editing ON", fill=ACCENT_BLUE, font=font_mono)

        # Panel 2: Alternative Hypothesis (Synergistic / Diverging)
        p2 = (980, 20, 1900, 516)
        draw_rounded_rect(draw, p2, radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((1005, 40), "ALTERNATIVE: SYNERGISTIC INTERACTION (DIVERGING)", fill=TEXT_MAIN, font=font_head)
        draw.text((1005, 70), "Joint intervention yields super-additive gains: H1: (αβ)ij != 0 (p < 0.05)", fill=TEXT_MUTED, font=font_sub)

        draw.line([(1060, 420), (1840, 420)], fill=(148, 163, 184), width=2)
        draw.line([(1060, 420), (1060, 130)], fill=(148, 163, 184), width=2)
        draw.text((1060, 435), "Retrieval OFF [0]", fill=TEXT_MAIN, font=font_mono)
        draw.text((1660, 435), "Retrieval ON [1]", fill=TEXT_MAIN, font=font_mono)
        draw.text((990, 110), "Resolved Rate (%)", fill=TEXT_MUTED, font=font_sub)

        pulse = math.sin(t * 2 * math.pi) * 15
        draw.line([(1100, 360), (1700, 320)], fill=(148, 163, 184), width=3)
        draw.text((1715, 312), "Editing OFF", fill=(100, 116, 139), font=font_mono)
        
        draw.line([(1100, 280), (1700, 140 + pulse)], fill=ACCENT_GREEN, width=4)
        draw.text((1715, 132 + pulse), "Editing ON (Super-additive)", fill=ACCENT_GREEN, font=font_mono)
        draw.ellipse((1700 - 6, 140 + pulse - 6, 1700 + 6, 140 + pulse + 6), fill=ACCENT_GREEN)

        writer.append_data(np.array(img))

    writer.close()
    print(f"Generated {out_path}")

# ==============================================================================
# EMBEDDING FUNCTION
# ==============================================================================
def embed_into_pptx():
    src = os.path.abspath('presentation/Patchwork-FYP-Defense-Primary.pptx')
    dst = os.path.abspath('presentation/Patchwork-FYP-Defense-Animated.pptx')
    shutil.copyfile(src, dst)
    print(f'Created fresh working copy: {dst}')

    ppt_app = win32com.client.Dispatch('PowerPoint.Application')
    try:
        presentation = ppt_app.Presentations.Open(dst, False, False, False)
    except Exception:
        presentation = ppt_app.Presentations.Open(dst)

    try:
        # 1. Slide 8: Architecture
        slide8 = presentation.Slides(8)
        print('Embedding on Slide 8 (System Architecture)...')
        to_del_8 = []
        for s in slide8.Shapes:
            if 70 <= s.Top <= 480:
                to_del_8.append(s)
        for s in to_del_8:
            try: s.Delete()
            except Exception: pass

        vid8 = os.path.abspath('presentation/videos/anim_slide08_architecture.mp4')
        if os.path.exists(vid8):
            v8_shape = slide8.Shapes.AddMediaObject2(vid8, False, True, 42, 118, 876, 367)
            v8_shape.Name = "Patchwork_Architecture_Loop"
            try:
                v8_shape.AnimationSettings.PlaySettings.PlayOnEntry = True
                v8_shape.AnimationSettings.PlaySettings.LoopUntilStopped = True
                v8_shape.AnimationSettings.PlaySettings.HideWhileNotPlaying = False
            except Exception as e:
                print('PlaySettings notice:', e)

        # 2. Slide 3: Problem
        slide3 = presentation.Slides(3)
        print('Embedding on Slide 3 (Problem)...')
        to_del_3 = []
        for s in slide3.Shapes:
            if s.Top >= 350 and s.Top <= 500:
                to_del_3.append(s)
        for s in to_del_3:
            try: s.Delete()
            except Exception: pass

        vid3 = os.path.abspath('presentation/videos/anim_slide03_problem.mp4')
        if os.path.exists(vid3):
            v3_shape = slide3.Shapes.AddMediaObject2(vid3, False, True, 42, 356, 876, 130)
            v3_shape.Name = "Patchwork_Problem_Loop"
            try:
                v3_shape.AnimationSettings.PlaySettings.PlayOnEntry = True
                v3_shape.AnimationSettings.PlaySettings.LoopUntilStopped = True
                v3_shape.AnimationSettings.PlaySettings.HideWhileNotPlaying = False
            except Exception as e:
                print('PlaySettings notice:', e)

        # 3. Slide 21: ANOVA Deep-Dive
        slide21 = presentation.Slides(21)
        print('Embedding on Slide 21 (ANOVA Deep-Dive)...')
        to_del_21 = []
        for s in slide21.Shapes:
            if 190 <= s.Top <= 450:
                to_del_21.append(s)
        for s in to_del_21:
            try: s.Delete()
            except Exception: pass

        vid21 = os.path.abspath('presentation/videos/anim_slide21_anova.mp4')
        if os.path.exists(vid21):
            v21_shape = slide21.Shapes.AddMediaObject2(vid21, False, True, 42, 194, 876, 245)
            v21_shape.Name = "Patchwork_ANOVA_Loop"
            try:
                v21_shape.AnimationSettings.PlaySettings.PlayOnEntry = True
                v21_shape.AnimationSettings.PlaySettings.LoopUntilStopped = True
                v21_shape.AnimationSettings.PlaySettings.HideWhileNotPlaying = False
            except Exception as e:
                print('PlaySettings notice:', e)

        # Save and Export verified previews
        presentation.Save()
        out_dir = os.path.abspath('scratch/slide_images_animated')
        os.makedirs(out_dir, exist_ok=True)
        for idx in [3, 8, 11, 21]:
            presentation.Slides(idx).Export(os.path.join(out_dir, f'slide_{idx:02d}.png'), 'PNG', 1920, 1080)
        print(f'Successfully updated presentation and exported verified preview images to {out_dir}')

    finally:
        presentation.Close()
        ppt_app.Quit()

if __name__ == '__main__':
    render_slide08()
    render_slide03()
    render_slide21()
    embed_into_pptx()
    print("Master pipeline executed successfully!")
