"""
High-Precision Animation Generator for Patchwork FYP Defense Presentation
Tailored exact aspect ratios to fit PowerPoint slide geometry with 0 letterboxing.
"""

import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import imageio

os.makedirs('videos', exist_ok=True)

# Color Palette (Matching presentation tokens)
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
# 1. SLIDE 08: Iconic 2-Tier Architecture & Ablation Harness
# Aspect ratio: 1920 x 760 (Height matches slide geometry perfectly)
# ==============================================================================
def render_slide08_architecture(out_path='videos/anim_slide08_architecture.mp4', fps=30, duration=10):
    total_frames = fps * duration
    w, h = 1920, 760
    writer = imageio.get_writer(out_path, fps=fps, codec='libx264', quality=8, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    
    font_head = get_font(21, bold=True)
    font_badge = get_font(13, bold=True)
    font_small = get_font(14)

    # Nodes for Upper Core Pipeline (Centered & Balanced)
    nodes = {
        'repo': {'x': 100, 'y': 60, 'w': 220, 'h': 140, 'title': 'Repo & Issue', 'sub': 'GitHub Task + AST', 'color': ACCENT_BLUE},
        'm1m2': {'x': 400, 'y': 60, 'w': 260, 'h': 140, 'title': 'M1–M2: Retrieval', 'sub': 'The Map-Maker (PageRank)', 'color': ACCENT_BLUE},
        'policy': {'x': 740, 'y': 60, 'w': 240, 'h': 140, 'title': 'Agent Policy', 'sub': 'Qwen3.8-27B Local', 'color': ACCENT_PURPLE},
        'm3': {'x': 1060, 'y': 60, 'w': 260, 'h': 140, 'title': 'M3: Editing', 'sub': 'The Scalpel (LibCST + Gate)', 'color': (225, 29, 72)},
        'docker': {'x': 1400, 'y': 60, 'w': 230, 'h': 140, 'title': 'Docker Sandbox', 'sub': 'Isolated Pytest Run', 'color': (79, 70, 229)},
        'm4': {'x': 1060, 'y': 280, 'w': 260, 'h': 130, 'title': 'M4: Repair Loop', 'sub': 'Traceback -> Graph Node', 'color': ACCENT_AMBER},
    }
    
    m5_box = {'x': 100, 'y': 480, 'w': 1120, 'h': 240}
    db_box = {'x': 1270, 'y': 480, 'w': 550, 'h': 240}

    for f in range(total_frames):
        t = f / total_frames
        cycle_t = (f % (fps * 5)) / (fps * 5)
        sweep_idx = int(t * 8) % 8
        
        img = Image.new('RGB', (w, h), BG_WHITE)
        draw = ImageDraw.Draw(img)

        # Background grid subtle
        for gx in range(0, w, 80): draw.line([(gx, 0), (gx, h)], fill=(248, 250, 252), width=1)
        for gy in range(0, h, 80): draw.line([(0, gy), (w, gy)], fill=(248, 250, 252), width=1)

        # M5 Ablation Envelope
        draw_rounded_rect(draw, (m5_box['x'], m5_box['y'], m5_box['x'] + m5_box['w'], m5_box['y'] + m5_box['h']), 
                          radius=16, fill=(240, 253, 250), outline=(20, 184, 166), width=2)
        draw.text((m5_box['x'] + 30, m5_box['y'] + 20), "M5: FACTORIAL ABLATION HARNESS & MCP SERVER", fill=(15, 118, 110), font=font_head)
        draw.text((m5_box['x'] + 30, m5_box['y'] + 50), "Orchestrates all 2³ = 8 configurations in isolated Docker containers with automated failure tagging", fill=TEXT_MUTED, font=font_small)

        configs = [
            "000: Naive Baseline", "100: Retrieval Only", "010: Editing Only", "001: Repair Only",
            "110: Ret + Edit", "101: Ret + Rep", "011: Edit + Rep", "111: Patchwork (All 3)"
        ]
        curr_cfg_name = configs[sweep_idx]
        t1_active = bool(sweep_idx & 4) or sweep_idx == 7 or (sweep_idx in [1, 4, 5])
        t2_active = bool(sweep_idx & 2) or sweep_idx == 7 or (sweep_idx in [2, 4, 6])
        t3_active = bool(sweep_idx & 1) or sweep_idx == 7 or (sweep_idx in [3, 5, 6])

        # Sweep badge
        draw_rounded_rect(draw, (m5_box['x'] + 30, m5_box['y'] + 90, m5_box['x'] + 400, m5_box['y'] + 190),
                          radius=10, fill=(19, 78, 74), outline=(13, 148, 136), width=1)
        draw.text((m5_box['x'] + 45, m5_box['y'] + 108), f"CURRENT SWEEP: [{sweep_idx + 1}/8]", fill=(94, 234, 212), font=font_badge)
        draw.text((m5_box['x'] + 45, m5_box['y'] + 138), curr_cfg_name, fill=(255, 255, 255), font=font_head)

        # Toggle channels
        toggles = [("M1-M2 Retrieval", t1_active, 440), ("M3 LibCST Edit", t2_active, 670), ("M4 Traceback Rep", t3_active, 900)]
        for name, is_on, tx in toggles:
            chip_col = (16, 185, 129) if is_on else (148, 163, 184)
            chip_bg = (236, 253, 245) if is_on else (241, 245, 249)
            draw_rounded_rect(draw, (m5_box['x'] + tx, m5_box['y'] + 90, m5_box['x'] + tx + 200, m5_box['y'] + 190),
                              radius=8, fill=chip_bg, outline=chip_col, width=2)
            status_text = "ENABLED [ON]" if is_on else "BYPASSED [OFF]"
            draw.text((m5_box['x'] + tx + 18, m5_box['y'] + 112), name, fill=TEXT_MAIN, font=font_badge)
            draw.text((m5_box['x'] + tx + 18, m5_box['y'] + 145), status_text, fill=chip_col, font=font_badge)

            # Conduit lines to upper stages
            conduit_x = m5_box['x'] + tx + 100
            target_y = 200 if name != "M4 Traceback Rep" else 410
            draw.line([(conduit_x, m5_box['y']), (conduit_x, target_y)], fill=chip_col, width=2)
            pulse_y = m5_box['y'] - int((f * 4) % (m5_box['y'] - target_y))
            if is_on: draw.ellipse((conduit_x - 4, pulse_y - 4, conduit_x + 4, pulse_y + 4), fill=(16, 185, 129))

        # Results DB Box
        draw_rounded_rect(draw, (db_box['x'], db_box['y'], db_box['x'] + db_box['w'], db_box['y'] + db_box['h']),
                          radius=16, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((db_box['x'] + 25, db_box['y'] + 20), "RESULTS DB & TELEMETRY", fill=TEXT_MAIN, font=font_head)
        draw.text((db_box['x'] + 25, db_box['y'] + 50), "Real-time SWE-bench Pro Evaluation", fill=TEXT_MUTED, font=font_small)

        sim_res = 22.5 + (12.0 if t1_active else 0) + (8.5 if t2_active else 0) + (14.0 if t3_active else 0) + (6.5 if (t1_active and t3_active) else 0)
        sim_val = 68.0 + (18.0 if t2_active else 0)
        draw.text((db_box['x'] + 25, db_box['y'] + 90), f"Resolved Rate: {sim_res:.1f}%", fill=ACCENT_BLUE, font=font_head)
        draw_rounded_rect(draw, (db_box['x'] + 25, db_box['y'] + 120, db_box['x'] + 510, db_box['y'] + 132), radius=6, fill=(226, 232, 240))
        draw_rounded_rect(draw, (db_box['x'] + 25, db_box['y'] + 120, db_box['x'] + 25 + int(4.85 * sim_res), db_box['y'] + 132), radius=6, fill=ACCENT_BLUE)

        draw.text((db_box['x'] + 25, db_box['y'] + 150), f"Patch Validity: {sim_val:.1f}%  |  Tagged Failures: 14", fill=TEXT_MUTED, font=font_badge)
        draw_rounded_rect(draw, (db_box['x'] + 25, db_box['y'] + 180, db_box['x'] + 510, db_box['y'] + 192), radius=6, fill=(226, 232, 240))
        draw_rounded_rect(draw, (db_box['x'] + 25, db_box['y'] + 180, db_box['x'] + 25 + int(4.85 * sim_val), db_box['y'] + 192), radius=6, fill=ACCENT_GREEN)

        draw.line([(m5_box['x'] + m5_box['w'], m5_box['y'] + 120), (db_box['x'], db_box['y'] + 120)], fill=(13, 148, 136), width=3)
        draw.polygon([(db_box['x'], db_box['y'] + 120), (db_box['x'] - 10, db_box['y'] + 113), (db_box['x'] - 10, db_box['y'] + 127)], fill=(13, 148, 136))

        # Forward pipeline lines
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

        # Data Packet flow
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

        # Draw Node Cards
        for key, n in nodes.items():
            draw_rounded_rect(draw, (n['x'], n['y'], n['x'] + n['w'], n['y'] + n['h']),
                              radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
            draw_rounded_rect(draw, (n['x'], n['y'] + 10, n['x'] + 6, n['y'] + n['h'] - 10), radius=3, fill=n['color'])
            draw.text((n['x'] + 20, n['y'] + 20), n['title'], fill=TEXT_MAIN, font=font_head)
            draw.text((n['x'] + 20, n['y'] + 52), n['sub'], fill=TEXT_MUTED, font=font_small)

            if key in ['m1m2', 'm3', 'm4']:
                is_on = t1_active if key == 'm1m2' else (t2_active if key == 'm3' else t3_active)
                t_bg = (220, 252, 231) if is_on else (241, 245, 249)
                t_fg = (22, 101, 52) if is_on else (100, 116, 139)
                t_label = "TOGGLE: [ON]" if is_on else "TOGGLE: [OFF]"
                draw_rounded_rect(draw, (n['x'] + 20, n['y'] + 85, n['x'] + 150, n['y'] + 115), radius=6, fill=t_bg)
                draw.text((n['x'] + 28, n['y'] + 92), t_label, fill=t_fg, font=font_badge)
            elif key == 'policy':
                draw_rounded_rect(draw, (n['x'] + 20, n['y'] + 85, n['x'] + 170, n['y'] + 115), radius=6, fill=(243, 232, 255))
                draw.text((n['x'] + 28, n['y'] + 92), "245K CTX BUDGET", fill=(107, 33, 168), font=font_badge)
            elif key == 'docker':
                draw_rounded_rect(draw, (n['x'] + 20, n['y'] + 85, n['x'] + 170, n['y'] + 115), radius=6, fill=(238, 242, 255))
                draw.text((n['x'] + 28, n['y'] + 92), "HIDDEN PYTEST", fill=(55, 48, 163), font=font_badge)

        writer.append_data(np.array(img))

    writer.close()
    print(f"Generated {out_path} ({os.path.getsize(out_path)} bytes)")

# ==============================================================================
# 2. SLIDE 03: Problem (Grep Noise vs Graph Precision)
# Aspect ratio: 1920 x 480 (Tailored horizontal strip)
# ==============================================================================
def render_slide03_problem(out_path='videos/anim_slide03_problem.mp4', fps=30, duration=8):
    total_frames = fps * duration
    w, h = 1920, 480
    writer = imageio.get_writer(out_path, fps=fps, codec='libx264', quality=8, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    
    font_mono = get_mono_font(18)
    font_mono_bold = get_mono_font(20)
    font_head = get_font(20, bold=True)
    font_sub = get_font(16)
    font_badge = get_font(14, bold=True)

    grep_lines = [
        ('billing/legacy_utils.py:88', '# comment mentions "payment"', True, 'FALSE POSITIVE: Comment'),
        ('test_strings.py:12', '"handle_payment" # test fixture', True, 'FALSE POSITIVE: Test Fixture'),
        ('payments/core.py:301', 'def handle_payment(account, amount):', False, 'TRUE DEFINITION: AST FunctionDef'),
        ('docs/CHANGELOG.md:4', '"fixed handle_payment typo"', True, 'FALSE POSITIVE: Doc')
    ]

    for f in range(total_frames):
        t = f / total_frames
        img = Image.new('RGB', (w, h), BG_WHITE)
        draw = ImageDraw.Draw(img)

        # Left Panel: Terminal
        term_box = (40, 20, 940, 460)
        draw_rounded_rect(draw, term_box, radius=14, fill=DARK_BG, outline=(51, 65, 85), width=2)
        draw.ellipse((60, 40, 72, 52), fill=(239, 68, 68))
        draw.ellipse((80, 40, 92, 52), fill=(245, 158, 11))
        draw.ellipse((100, 40, 112, 52), fill=(16, 185, 129))
        draw.text((130, 38), "Terminal: grep -rn 'handle_payment' .", fill=(148, 163, 184), font=font_sub)

        # Results
        for idx, (filepath, code, is_noise, tag) in enumerate(grep_lines):
            line_y = 80 + idx * 90
            border_col = (239, 68, 68) if is_noise else (16, 185, 129)
            bg_col = (45, 20, 25) if is_noise else (20, 45, 35)
            draw_rounded_rect(draw, (60, line_y, 920, line_y + 80), radius=8, fill=bg_col, outline=border_col, width=1)
            draw.text((75, line_y + 10), filepath, fill=(248, 250, 252) if not is_noise else (252, 165, 165), font=font_mono_bold)
            draw.text((75, line_y + 35), code, fill=(203, 213, 225), font=font_mono)
            draw_rounded_rect(draw, (550, line_y + 10, 905, line_y + 40), radius=6, fill=border_col)
            draw.text((560, line_y + 15), tag, fill=(255, 255, 255), font=font_badge)

        # Right Panel: Structural Property Graph
        graph_box = (980, 20, 1880, 460)
        draw_rounded_rect(draw, graph_box, radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((1010, 40), "STRUCTURAL PROPERTY GRAPH (AST + PAGERANK)", fill=TEXT_MAIN, font=font_head)
        draw.text((1010, 70), "Follows AST definitions, function calls, and import dependencies", fill=TEXT_MUTED, font=font_sub)

        gnodes = [
            (1140, 200, 'Issue Context', 'seed query', ACCENT_PURPLE),
            (1430, 200, 'handle_payment()', 'Target AST Node', ACCENT_GREEN),
            (1720, 200, 'process_tx()', 'Caller Function', ACCENT_BLUE),
            (1430, 360, 'LedgerService', 'Class Dependency', ACCENT_BLUE),
        ]
        gedges = [(0, 1), (1, 2), (1, 3)]
        for e1, e2 in gedges:
            n1 = gnodes[e1]; n2 = gnodes[e2]
            draw.line([(n1[0], n1[1]), (n2[0], n2[1])], fill=(203, 213, 225), width=3)
            pulse_prog = (t * 4 + e1 * 0.3) % 1.0
            px = n1[0] + pulse_prog * (n2[0] - n1[0])
            py = n1[1] + pulse_prog * (n2[1] - n1[1])
            draw.ellipse((px - 6, py - 6, px + 6, py + 6), fill=ACCENT_GREEN)

        for nx, ny, label, sub, col in gnodes:
            draw_rounded_rect(draw, (nx - 115, ny - 40, nx + 115, ny + 40), radius=10, fill=CARD_BG, outline=col, width=2)
            draw.text((nx - 95, ny - 22), label, fill=TEXT_MAIN, font=font_head)
            draw.text((nx - 95, ny + 5), sub, fill=TEXT_MUTED, font=font_sub)

        # Callout badge
        draw_rounded_rect(draw, (1010, 390, 1850, 440), radius=8, fill=(236, 253, 245), outline=ACCENT_GREEN, width=1)
        draw.text((1030, 405), "✓ ZERO FALSE POSITIVES: Exact AST FunctionDef isolated with 100% precision", fill=(6, 95, 70), font=font_badge)

        writer.append_data(np.array(img))

    writer.close()
    print(f"Generated {out_path} ({os.path.getsize(out_path)} bytes)")

# ==============================================================================
# 3. SLIDE 21: ANOVA Interaction Dynamics
# Aspect ratio: 1920 x 660
# ==============================================================================
def render_slide21_anova(out_path='videos/anim_slide21_anova.mp4', fps=30, duration=6):
    total_frames = fps * duration
    w, h = 1920, 660
    writer = imageio.get_writer(out_path, fps=fps, codec='libx264', quality=8, ffmpeg_params=['-pix_fmt', 'yuv420p'])
    
    font_head = get_font(22, bold=True)
    font_sub = get_font(16)
    font_badge = get_font(15, bold=True)

    for f in range(total_frames):
        t = f / total_frames
        draw_t = min(1.0, t * 1.4)
        
        img = Image.new('RGB', (w, h), BG_WHITE)
        draw = ImageDraw.Draw(img)

        # Left Panel
        box1 = (60, 20, 920, 630)
        draw_rounded_rect(draw, box1, radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((90, 45), "CASE 1: NO INTERACTION (ADDITIVE)", fill=TEXT_MAIN, font=font_head)
        draw.text((90, 75), "Repair adds the same gain regardless of Retrieval", fill=TEXT_MUTED, font=font_sub)

        ax1 = (140, 520, 840, 160)
        draw.line([(ax1[0], ax1[1]), (ax1[2], ax1[1])], fill=TEXT_MAIN, width=2)
        draw.line([(ax1[0], ax1[1]), (ax1[0], ax1[3])], fill=TEXT_MAIN, width=2)
        draw.text((ax1[0] - 20, ax1[1] + 20), "Retrieval OFF", fill=TEXT_MUTED, font=font_sub)
        draw.text((ax1[2] - 100, ax1[1] + 20), "Retrieval ON", fill=TEXT_MUTED, font=font_sub)

        y_a0, y_a1 = 440, 380
        y_b0, y_b1 = 300, 240
        end_x = ax1[0] + draw_t * (ax1[2] - ax1[0])
        curr_ya = y_a0 + draw_t * (y_a1 - y_a0)
        curr_yb = y_b0 + draw_t * (y_b1 - y_b0)
        
        draw.line([(ax1[0], y_a0), (end_x, curr_ya)], fill=ACCENT_BLUE, width=4)
        draw.line([(ax1[0], y_b0), (end_x, curr_yb)], fill=ACCENT_AMBER, width=4)
        draw.text((end_x + 10, curr_ya - 10), "Repair OFF", fill=ACCENT_BLUE, font=font_badge)
        draw.text((end_x + 10, curr_yb - 10), "Repair ON", fill=ACCENT_AMBER, font=font_badge)

        draw_rounded_rect(draw, (90, 560, 880, 605), radius=8, fill=(241, 245, 249))
        draw.text((110, 575), "Parallel Slopes  -->  Interaction Term F ≈ 0  (p > 0.05)", fill=TEXT_MUTED, font=font_head)

        # Right Panel
        box2 = (980, 20, 1840, 630)
        draw_rounded_rect(draw, box2, radius=14, fill=CARD_BG, outline=CARD_BORDER, width=2)
        draw.text((1010, 45), "CASE 2: SIGNIFICANT INTERACTION (SYNERGY)", fill=ACCENT_GREEN, font=font_head)
        draw.text((1010, 75), "Repair gain expands dramatically once Retrieval is active", fill=TEXT_MUTED, font=font_sub)

        ax2 = (1060, 520, 1760, 160)
        draw.line([(ax2[0], ax2[1]), (ax2[2], ax2[1])], fill=TEXT_MAIN, width=2)
        draw.line([(ax2[0], ax2[1]), (ax2[0], ax2[3])], fill=TEXT_MAIN, width=2)
        draw.text((ax2[0] - 20, ax2[1] + 20), "Retrieval OFF", fill=TEXT_MUTED, font=font_sub)
        draw.text((ax2[2] - 100, ax2[1] + 20), "Retrieval ON", fill=TEXT_MUTED, font=font_sub)

        y2_a0, y2_a1 = 440, 400
        y2_b0, y2_b1 = 300, 160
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

        draw_rounded_rect(draw, (1010, 560, 1800, 605), radius=8, fill=(236, 253, 245), outline=ACCENT_GREEN, width=1)
        draw.text((1030, 575), "Diverging Slopes  -->  Significant Synergy (ANOVA F-stat p < 0.001)", fill=(6, 95, 70), font=font_head)

        writer.append_data(np.array(img))

    writer.close()
    print(f"Generated {out_path} ({os.path.getsize(out_path)} bytes)")

if __name__ == '__main__':
    render_slide08_architecture()
    render_slide03_problem()
    render_slide21_anova()
    print("All animations re-rendered with precise aspect ratios!")
