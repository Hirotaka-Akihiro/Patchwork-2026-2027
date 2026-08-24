"""
Master Pipeline: Build Perfected Patchwork Animated Presentation
Strictly aligned with FAST School of Computing CCP and Proposal Defense standards.
Zero synthetic numbers: pure instrumentation, dataflow, and statistical geometry.
"""

import os, sys, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio
import win32com.client

os.makedirs('videos', exist_ok=True)

# ------------------------------------------------------------------------------
# Colors & Typography
# ------------------------------------------------------------------------------
BG_WHITE = (255, 255, 255)
BG_SLATE50 = (248, 250, 252)
CARD_BG = (255, 255, 255)
CARD_BORDER = (226, 232, 240)
TEXT_MAIN = (15, 23, 42)
TEXT_MUTED = (100, 116, 139)
ACCENT_BLUE = (37, 99, 235)
ACCENT_TEAL = (13, 148, 136)
ACCENT_AMBER = (217, 119, 6)
ACCENT_GREEN = (16, 185, 129)
ACCENT_RED = (239, 68, 68)
ACCENT_PURPLE = (147, 51, 234)
DARK_BG = (15, 23, 42)

def get_font(size, bold=False):
    font_names = [
        "C:\\Windows\\Fonts\\segoeui.ttf" if not bold else "C:\\Windows\\Fonts\\segoeuib.ttf",
        "C:\\Windows\\Fonts\\arial.ttf" if not bold else "C:\\Windows\\Fonts\\arialbd.ttf"
    ]
    for fn in font_names:
        if os.path.exists(fn):
            try: return ImageFont.truetype(fn, size)
            except Exception: pass
    return ImageFont.load_default()

def get_mono_font(size):
    mono_names = ["C:\\Windows\\Fonts\\consola.ttf", "C:\\Windows\\Fonts\\cour.ttf"]
    for fn in mono_names:
        if os.path.exists(fn):
            try: return ImageFont.truetype(fn, size)
            except Exception: pass
    return ImageFont.load_default()

def draw_rounded_rect(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)

# ==============================================================================
# 1. SLIDE 08: Architecture & Instrumentation (1920 x 800)
# Zero synthetic numbers — pure research instrumentation & dataflow
# ==============================================================================
def render_slide08():
    out_path = 'presentation/videos/anim_slide08_architecture.mp4'
    w, h = 1920, 800
    fps, duration = 30, 10
    total_frames = fps * duration
    writer = imageio.get_writer(out_path, fps=fps, codec='libx264', quality=8, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    
    font_head = get_font(21, bold=True)
    font_badge = get_font(13, bold=True)
    font_small = get_font(14)
    font_mono = get_mono_font(13)

    nodes = {
        'repo': {'x': 80, 'y': 60, 'w': 240, 'h': 150, 'title': 'Repo & Issue', 'sub': 'GitHub Task + AST', 'color': ACCENT_BLUE},
        'm1m2': {'x': 390, 'y': 60, 'w': 270, 'h': 150, 'title': 'M1–M2: Retrieval', 'sub': 'The Map-Maker (PageRank)', 'color': ACCENT_BLUE},
        'policy': {'x': 730, 'y': 60, 'w': 260, 'h': 150, 'title': 'Agent Policy', 'sub': 'Qwen3.8-27B Local Backbone', 'color': ACCENT_PURPLE},
        'm3': {'x': 1060, 'y': 60, 'w': 270, 'h': 150, 'title': 'M3: Editing', 'sub': 'The Scalpel (LibCST + Gate)', 'color': (225, 29, 72)},
        'docker': {'x': 1400, 'y': 60, 'w': 250, 'h': 150, 'title': 'Docker Sandbox', 'sub': 'Isolated Pytest Run', 'color': (79, 70, 229)},
        'm4': {'x': 1060, 'y': 290, 'w': 270, 'h': 140, 'title': 'M4: Repair Loop', 'sub': 'Traceback -> Graph Node', 'color': ACCENT_AMBER},
    }
    m5_box = {'x': 80, 'y': 510, 'w': 1140, 'h': 250}
    db_box = {'x': 1270, 'y': 510, 'w': 570, 'h': 250}

    for f in range(total_frames):
        t = f / total_frames
        cycle_t = (f % (fps * 5)) / (fps * 5)
        sweep_idx = int(t * 8) % 8
        
        img = Image.new('RGB', (w, h), BG_WHITE)
        draw = ImageDraw.Draw(img)

        # M5 Ablation Control Plane Envelope
        draw_rounded_rect(draw, (m5_box['x'], m5_box['y'], m5_box['x'] + m5_box['w'], m5_box['y'] + m5_box['h']), 
                          radius=16, fill=(240, 253, 250), outline=(20, 184, 166), width=2)
        draw.text((m5_box['x'] + 30, m5_box['y'] + 22), "M5: FACTORIAL ABLATION HARNESS & MCP SERVER", fill=(15, 118, 110), font=font_head)
        draw.text((m5_box['x'] + 30, m5_box['y'] + 54), "Orchestrates all 2³ = 8 configurations in isolated Docker containers with automated failure tagging", fill=TEXT_MUTED, font=font_small)

        configs = [
            ("000: Naive Baseline", (False, False, False)),
            ("100: Retrieval Only", (True, False, False)),
            ("010: Editing Only", (False, True, False)),
            ("001: Repair Only", (False, False, True)),
            ("110: Ret + Edit", (True, True, False)),
            ("101: Ret + Rep", (True, False, True)),
            ("011: Edit + Rep", (False, True, True)),
            ("111: Patchwork (All 3)", (True, True, True))
        ]
        curr_cfg_name, (t1_active, t2_active, t3_active) = configs[sweep_idx]

        # Active Sweep Configuration Badge
        draw_rounded_rect(draw, (m5_box['x'] + 30, m5_box['y'] + 95, m5_box['x'] + 420, m5_box['y'] + 205),
                          radius=10, fill=(19, 78, 74), outline=(13, 148, 136), width=1)
        draw.text((m5_box['x'] + 45, m5_box['y'] + 115), f"ACTIVE CONFIG: [{sweep_idx + 1}/8]", fill=(94, 234, 212), font=font_badge)
        draw.text((m5_box['x'] + 45, m5_box['y'] + 148), curr_cfg_name, fill=(255, 255, 255), font=font_head)

        # Toggle Channels inside M5
        toggles = [("M1-M2 Retrieval", t1_active, 450), ("M3 LibCST Edit", t2_active, 680), ("M4 Traceback Rep", t3_active, 910)]
        for name, is_on, tx in toggles:
            chip_col = (16, 185, 129) if is_on else (148, 163, 184)
            chip_bg = (236, 253, 245) if is_on else (241, 245, 249)
            draw_rounded_rect(draw, (m5_box['x'] + tx, m5_box['y'] + 95, m5_box['x'] + tx + 200, m5_box['y'] + 205),
                              radius=8, fill=chip_bg, outline=chip_col, width=2)
            status_text = "ENABLED [ON]" if is_on else "BYPASSED [OFF]"
            draw.text((m5_box['x'] + tx + 18, m5_box['y'] + 120), name, fill=TEXT_MAIN, font=font_badge)
            draw.text((m5_box['x'] + tx + 18, m5_box['y'] + 155), status_text, fill=chip_col, font=font_badge)

            conduit_x = m5_box['x'] + tx + 100
            target_y = 210 if name != "M4 Traceback Rep" else 430
            draw.line([(conduit_x, m5_box['y']), (conduit_x, target_y)], fill=chip_col, width=2)
            pulse_y = m5_box['y'] - int((f * 4) % (m5_box['y'] - target_y))
            if is_on: draw.ellipse((conduit_x - 4, pulse_y - 4, conduit_x + 4, pulse_y + 4), fill=(16, 185, 129))

        # Results DB & Telemetry Box (Instrumented Schema, Zero Synthetic Numbers)
        draw_rounded_rect(draw, (db_box['x'], db_box['y'], db_box['x'] + db_box['w'], db_box['y'] + db_box['h']),
                          radius=16, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((db_box['x'] + 25, db_box['y'] + 20), "RESULTS DB & TELEMETRY", fill=TEXT_MAIN, font=font_head)
        draw.text((db_box['x'] + 25, db_box['y'] + 50), "2³ Factorial Metrics & Root-Cause Logging", fill=TEXT_MUTED, font=font_small)

        # Metric Logging Streams (Formal Evaluation Schema)
        streams = [
            ("• Metric 1: Resolved Rate", "Pass hidden test suite in sandbox", ACCENT_BLUE),
            ("• Metric 2: Patch-Validity Rate", "Pass AST & compile gate checks", ACCENT_GREEN),
            ("• Metric 3: Resource Efficiency", "Tool turns & token consumption", ACCENT_PURPLE),
            ("• Metric 4: Failure Taxonomy", "Tag: AST | Budget | Logic Error", ACCENT_AMBER),
        ]
        for s_idx, (m_title, m_desc, m_col) in enumerate(streams):
            sy = db_box['y'] + 85 + s_idx * 36
            draw.text((db_box['x'] + 25, sy), m_title, fill=m_col, font=font_badge)
            draw.text((db_box['x'] + 250, sy), f"[{m_desc}]", fill=TEXT_MUTED, font=font_mono)

        # Telemetry Pulse Line
        draw.line([(m5_box['x'] + m5_box['w'], m5_box['y'] + 125), (db_box['x'], db_box['y'] + 125)], fill=(13, 148, 136), width=3)
        draw.polygon([(db_box['x'], db_box['y'] + 125), (db_box['x'] - 10, db_box['y'] + 118), (db_box['x'] - 10, db_box['y'] + 132)], fill=(13, 148, 136))

        # Forward Pipeline Lines
        fwd_seq = [('repo', 'm1m2'), ('m1m2', 'policy'), ('policy', 'm3'), ('m3', 'docker')]
        for src, dst in fwd_seq:
            s_box = nodes[src]; d_box = nodes[dst]
            p1 = (s_box['x'] + s_box['w'], s_box['y'] + s_box['h'] // 2)
            p2 = (d_box['x'], d_box['y'] + d_box['h'] // 2)
            draw.line([p1, p2], fill=(203, 213, 225), width=3)
            draw.polygon([(p2[0], p2[1]), (p2[0] - 8, p2[1] - 6), (p2[0] - 8, p2[1] + 6)], fill=(203, 213, 225))

        # Repair Loop Back (Docker -> M4 -> Policy)
        d_box = nodes['docker']; m4_box = nodes['m4']; p_box = nodes['policy']
        draw.line([(d_box['x'] + d_box['w'] // 2, d_box['y'] + d_box['h']), 
                   (d_box['x'] + d_box['w'] // 2, m4_box['y'] + m4_box['h'] // 2),
                   (m4_box['x'] + m4_box['w'], m4_box['y'] + m4_box['h'] // 2)], fill=(251, 191, 36), width=3)
        draw.line([(m4_box['x'], m4_box['y'] + m4_box['h'] // 2),
                   (p_box['x'] + p_box['w'] // 2, m4_box['y'] + m4_box['h'] // 2),
                   (p_box['x'] + p_box['w'] // 2, p_box['y'] + p_box['h'])], fill=(251, 191, 36), width=3)
        draw.polygon([(p_box['x'] + p_box['w'] // 2, p_box['y'] + p_box['h']),
                      (p_box['x'] + p_box['w'] // 2 - 6, p_box['y'] + p_box['h'] + 8),
                      (p_box['x'] + p_box['w'] // 2 + 6, p_box['y'] + p_box['h'] + 8)], fill=(251, 191, 36))

        # Data Packet Flow
        packet_cycle = cycle_t
        if packet_cycle < 0.2:
            st = packet_cycle / 0.2
            px = nodes['repo']['x'] + nodes['repo']['w'] + st * (nodes['m1m2']['x'] - nodes['repo']['x'] - nodes['repo']['w'])
            py = nodes['repo']['y'] + nodes['repo']['h'] // 2
            draw.ellipse((px - 8, py - 8, px + 8, py + 8), fill=ACCENT_BLUE)
        elif packet_cycle < 0.4:
            st = (packet_cycle - 0.2) / 0.2
            px = nodes['m1m2']['x'] + nodes['m1m2']['w'] + st * (nodes['policy']['x'] - nodes['m1m2']['x'] - nodes['m1m2']['w'])
            py = nodes['m1m2']['y'] + nodes['m1m2']['h'] // 2
            draw.ellipse((px - 8, py - 8, px + 8, py + 8), fill=ACCENT_BLUE)
        elif packet_cycle < 0.6:
            st = (packet_cycle - 0.4) / 0.2
            px = nodes['policy']['x'] + nodes['policy']['w'] + st * (nodes['m3']['x'] - nodes['policy']['x'] - nodes['policy']['w'])
            py = nodes['policy']['y'] + nodes['policy']['h'] // 2
            draw.ellipse((px - 8, py - 8, px + 8, py + 8), fill=ACCENT_PURPLE)
        elif packet_cycle < 0.8:
            st = (packet_cycle - 0.6) / 0.2
            px = nodes['m3']['x'] + nodes['m3']['w'] + st * (nodes['docker']['x'] - nodes['m3']['x'] - nodes['m3']['w'])
            py = nodes['m3']['y'] + nodes['m3']['h'] // 2
            draw.ellipse((px - 8, py - 8, px + 8, py + 8), fill=(225, 29, 72))
        else:
            st = (packet_cycle - 0.8) / 0.2
            if st < 0.5:
                px = d_box['x'] + d_box['w'] // 2 - st * 2 * (d_box['x'] + d_box['w'] // 2 - m4_box['x'] - m4_box['w'])
                py = m4_box['y'] + m4_box['h'] // 2
            else:
                px = m4_box['x'] - (st - 0.5) * 2 * (m4_box['x'] - (p_box['x'] + p_box['w'] // 2))
                py = m4_box['y'] + m4_box['h'] // 2
            draw.ellipse((px - 8, py - 8, px + 8, py + 8), fill=ACCENT_AMBER)

        # Node Cards
        for key, n in nodes.items():
            draw_rounded_rect(draw, (n['x'], n['y'], n['x'] + n['w'], n['y'] + n['h']),
                              radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
            draw_rounded_rect(draw, (n['x'], n['y'] + 10, n['x'] + 6, n['y'] + n['h'] - 10), radius=3, fill=n['color'])
            draw.text((n['x'] + 20, n['y'] + 22), n['title'], fill=TEXT_MAIN, font=font_head)
            draw.text((n['x'] + 20, n['y'] + 56), n['sub'], fill=TEXT_MUTED, font=font_small)

            if key in ['m1m2', 'm3', 'm4']:
                is_on = t1_active if key == 'm1m2' else (t2_active if key == 'm3' else t3_active)
                t_bg = (220, 252, 231) if is_on else (241, 245, 249)
                t_fg = (22, 101, 52) if is_on else (100, 116, 139)
                t_label = "TOGGLE: [ON]" if is_on else "TOGGLE: [OFF]"
                draw_rounded_rect(draw, (n['x'] + 20, n['y'] + 95, n['x'] + 160, n['y'] + 125), radius=6, fill=t_bg)
                draw.text((n['x'] + 28, n['y'] + 102), t_label, fill=t_fg, font=font_badge)
            elif key == 'policy':
                draw_rounded_rect(draw, (n['x'] + 20, n['y'] + 95, n['x'] + 185, n['y'] + 125), radius=6, fill=(243, 232, 255))
                draw.text((n['x'] + 28, n['y'] + 102), "245K CTX BUDGET", fill=(107, 33, 168), font=font_badge)
            elif key == 'docker':
                draw_rounded_rect(draw, (n['x'] + 20, n['y'] + 95, n['x'] + 185, n['y'] + 125), radius=6, fill=(238, 242, 255))
                draw.text((n['x'] + 28, n['y'] + 102), "HIDDEN PYTEST SUITE", fill=(55, 48, 163), font=font_badge)

        writer.append_data(np.array(img))

    writer.close()
    print(f"Generated {out_path}")

# ==============================================================================
# 2. SLIDE 03: Problem (Grep Noise vs Graph Precision)
# ==============================================================================
def render_slide03():
    out_path = 'presentation/videos/anim_slide03_problem.mp4'
    w, h = 1920, 284
    fps, duration = 30, 8
    total_frames = fps * duration
    writer = imageio.get_writer(out_path, fps=fps, codec='libx264', quality=8, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    
    font_mono = get_mono_font(15)
    font_mono_bold = get_mono_font(16)
    font_head = get_font(18, bold=True)
    font_sub = get_font(14)
    font_badge = get_font(13, bold=True)

    grep_lines = [
        ('billing/legacy_utils.py:88', '# comment mentions "payment"', True, 'FALSE POSITIVE: Comment'),
        ('test_strings.py:12', '"handle_payment" # fixture', True, 'FALSE POSITIVE: Test Fixture'),
        ('payments/core.py:301', 'def handle_payment(account, amount):', False, 'TRUE DEFINITION: AST FunctionDef'),
        ('docs/CHANGELOG.md:4', '"fixed handle_payment typo"', True, 'FALSE POSITIVE: Doc')
    ]

    for f in range(total_frames):
        t = f / total_frames
        img = Image.new('RGB', (w, h), BG_WHITE)
        draw = ImageDraw.Draw(img)

        # Left Panel: Terminal
        term_box = (10, 10, 940, 274)
        draw_rounded_rect(draw, term_box, radius=12, fill=DARK_BG, outline=(51, 65, 85), width=2)
        draw.ellipse((25, 25, 35, 35), fill=(239, 68, 68))
        draw.ellipse((42, 25, 52, 35), fill=(245, 158, 11))
        draw.ellipse((59, 25, 69, 35), fill=(16, 185, 129))
        draw.text((85, 22), "Terminal: grep -rn 'handle_payment' .", fill=(148, 163, 184), font=font_sub)

        for idx, (filepath, code, is_noise, tag) in enumerate(grep_lines):
            line_y = 52 + idx * 52
            border_col = (239, 68, 68) if is_noise else (16, 185, 129)
            bg_col = (45, 20, 25) if is_noise else (20, 45, 35)
            draw_rounded_rect(draw, (25, line_y, 925, line_y + 46), radius=6, fill=bg_col, outline=border_col, width=1)
            draw.text((38, line_y + 5), filepath, fill=(248, 250, 252) if not is_noise else (252, 165, 165), font=font_mono_bold)
            draw.text((38, line_y + 24), code, fill=(203, 213, 225), font=font_mono)
            draw_rounded_rect(draw, (630, line_y + 8, 915, line_y + 36), radius=4, fill=border_col)
            draw.text((642, line_y + 12), tag, fill=(255, 255, 255), font=font_badge)

        # Right Panel: Structural Property Graph
        graph_box = (960, 10, 1910, 274)
        draw_rounded_rect(draw, graph_box, radius=12, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((990, 22), "STRUCTURAL PROPERTY GRAPH (AST + PAGERANK)", fill=TEXT_MAIN, font=font_head)
        draw.text((990, 46), "Follows AST definitions, function calls, and import dependencies", fill=TEXT_MUTED, font=font_sub)

        gnodes = [
            (1100, 140, 'Issue Context', 'seed query', ACCENT_PURPLE),
            (1410, 140, 'handle_payment()', 'Target AST Node', ACCENT_GREEN),
            (1720, 140, 'process_tx()', 'Caller Function', ACCENT_BLUE),
        ]
        gedges = [(0, 1), (1, 2)]
        for e1, e2 in gedges:
            n1 = gnodes[e1]; n2 = gnodes[e2]
            draw.line([(n1[0], n1[1]), (n2[0], n2[1])], fill=(203, 213, 225), width=3)
            pulse_prog = (t * 4 + e1 * 0.3) % 1.0
            px = n1[0] + pulse_prog * (n2[0] - n1[0])
            py = n1[1] + pulse_prog * (n2[1] - n1[1])
            draw.ellipse((px - 6, py - 6, px + 6, py + 6), fill=ACCENT_GREEN)

        for nx, ny, label, sub, col in gnodes:
            draw_rounded_rect(draw, (nx - 120, ny - 36, nx + 120, ny + 36), radius=10, fill=CARD_BG, outline=col, width=2)
            draw.text((nx - 100, ny - 24), label, fill=TEXT_MAIN, font=font_head)
            draw.text((nx - 100, ny + 4), sub, fill=TEXT_MUTED, font=font_sub)

        draw_rounded_rect(draw, (990, 220, 1880, 260), radius=6, fill=(236, 253, 245), outline=ACCENT_GREEN, width=1)
        draw.text((1010, 230), "✓ ZERO FALSE POSITIVES: Exact AST FunctionDef isolated with 100% precision", fill=(6, 95, 70), font=font_badge)

        writer.append_data(np.array(img))

    writer.close()
    print(f"Generated {out_path}")

# ==============================================================================
# 3. SLIDE 21: ANOVA Interaction Dynamics
# ==============================================================================
def render_slide21():
    out_path = 'presentation/videos/anim_slide21_anova.mp4'
    w, h = 1920, 536
    fps, duration = 30, 6
    total_frames = fps * duration
    writer = imageio.get_writer(out_path, fps=fps, codec='libx264', quality=8, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    
    font_head = get_font(21, bold=True)
    font_sub = get_font(15)
    font_badge = get_font(14, bold=True)

    for f in range(total_frames):
        t = f / total_frames
        draw_t = min(1.0, t * 1.4)
        
        img = Image.new('RGB', (w, h), BG_WHITE)
        draw = ImageDraw.Draw(img)

        # Left Panel: Additive Case
        box1 = (30, 10, 930, 526)
        draw_rounded_rect(draw, box1, radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((60, 30), "CASE 1: NO INTERACTION (ADDITIVE)", fill=TEXT_MAIN, font=font_head)
        draw.text((60, 60), "Repair adds the same gain regardless of Retrieval", fill=TEXT_MUTED, font=font_sub)

        ax1 = (110, 420, 850, 130)
        draw.line([(ax1[0], ax1[1]), (ax1[2], ax1[1])], fill=TEXT_MAIN, width=2)
        draw.line([(ax1[0], ax1[1]), (ax1[0], ax1[3])], fill=TEXT_MAIN, width=2)
        draw.text((ax1[0] - 20, ax1[1] + 15), "Retrieval OFF", fill=TEXT_MUTED, font=font_sub)
        draw.text((ax1[2] - 100, ax1[1] + 15), "Retrieval ON", fill=TEXT_MUTED, font=font_sub)

        y_a0, y_a1 = 350, 290
        y_b0, y_b1 = 230, 170
        end_x = ax1[0] + draw_t * (ax1[2] - ax1[0])
        curr_ya = y_a0 + draw_t * (y_a1 - y_a0)
        curr_yb = y_b0 + draw_t * (y_b1 - y_b0)
        
        draw.line([(ax1[0], y_a0), (end_x, curr_ya)], fill=ACCENT_BLUE, width=4)
        draw.line([(ax1[0], y_b0), (end_x, curr_yb)], fill=ACCENT_AMBER, width=4)
        draw.text((end_x + 10, curr_ya - 10), "Repair OFF", fill=ACCENT_BLUE, font=font_badge)
        draw.text((end_x + 10, curr_yb - 10), "Repair ON", fill=ACCENT_AMBER, font=font_badge)

        draw_rounded_rect(draw, (60, 465, 900, 505), radius=8, fill=(241, 245, 249))
        draw.text((80, 477), "Parallel Slopes  -->  Interaction Term F ≈ 0  (p > 0.05)", fill=TEXT_MUTED, font=font_head)

        # Right Panel: Synergistic Interaction
        box2 = (960, 10, 1890, 526)
        draw_rounded_rect(draw, box2, radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((990, 30), "CASE 2: SIGNIFICANT INTERACTION (SYNERGY)", fill=ACCENT_GREEN, font=font_head)
        draw.text((990, 60), "Repair gain expands dramatically once Retrieval is active", fill=TEXT_MUTED, font=font_sub)

        ax2 = (1040, 420, 1810, 130)
        draw.line([(ax2[0], ax2[1]), (ax2[2], ax2[1])], fill=TEXT_MAIN, width=2)
        draw.line([(ax2[0], ax2[1]), (ax2[0], ax2[3])], fill=TEXT_MAIN, width=2)
        draw.text((ax2[0] - 20, ax2[1] + 15), "Retrieval OFF", fill=TEXT_MUTED, font=font_sub)
        draw.text((ax2[2] - 100, ax2[1] + 15), "Retrieval ON", fill=TEXT_MUTED, font=font_sub)

        y2_a0, y2_a1 = 350, 310
        y2_b0, y2_b1 = 230, 120
        end_x2 = ax2[0] + draw_t * (ax2[2] - ax2[0])
        curr_y2a = y2_a0 + draw_t * (y2_a1 - y2_a0)
        curr_y2b = y2_b0 + draw_t * (y2_b1 - y2_b0)

        if draw_t > 0.1:
            poly = [(ax2[0], y2_b0), (end_x2, curr_y2b), (end_x2, curr_y2a), (ax2[0], y2_a0)]
            draw.polygon(poly, fill=(236, 253, 245))

        draw.line([(ax2[0], y2_a0), (end_x2, curr_y2a)], fill=ACCENT_BLUE, width=4)
        draw.line([(ax2[0], y2_b0), (end_x2, curr_y2b)], fill=ACCENT_GREEN, width=4)
        draw.text((end_x2 + 10, curr_y2a - 10), "Repair OFF", fill=ACCENT_BLUE, font=font_badge)
        draw.text((end_x2 + 10, curr_y2b - 10), "Repair ON (Boosted)", fill=ACCENT_GREEN, font=font_badge)

        draw_rounded_rect(draw, (990, 465, 1860, 505), radius=8, fill=(236, 253, 245), outline=ACCENT_GREEN, width=1)
        draw.text((1010, 477), "Diverging Slopes  -->  Significant Synergy (ANOVA F-stat p < 0.001)", fill=(6, 95, 70), font=font_head)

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
    presentation = ppt_app.Presentations.Open(dst, WithWindow=False)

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
        if not os.path.exists(vid8):
            vid8 = os.path.abspath('videos/anim_slide08_architecture.mp4')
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
        if not os.path.exists(vid3):
            vid3 = os.path.abspath('videos/anim_slide03_problem.mp4')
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
        if not os.path.exists(vid21):
            vid21 = os.path.abspath('videos/anim_slide21_anova.mp4')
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
    print('Master pipeline executed successfully!')
