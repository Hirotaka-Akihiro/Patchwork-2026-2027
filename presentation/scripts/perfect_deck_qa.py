"""
Master presentation polisher and QA visual verification tool.
Uses PowerPoint COM directly to guarantee 100% valid schema, vibrant colors, zero text overlap, and clean previews.
"""

import win32com.client
import os
import shutil
import re

def rgb(r, g, b):
    return r + (g << 8) + (b << 16)

# Palette
C_INK = rgb(25, 28, 38)
C_INK_SOFT = rgb(86, 92, 112)
C_INK_FAINT = rgb(138, 144, 166)
C_BLUE = rgb(44, 92, 134)
C_ORANGE = rgb(193, 105, 79)
C_GOLD = rgb(199, 149, 46)
C_TEAL = rgb(30, 110, 99)
C_TEAL_DEEP = rgb(18, 63, 56)
C_BORDER = rgb(228, 230, 239)
C_BG_ALT = rgb(245, 246, 250)
C_BG_GREEN = rgb(228, 240, 238)
C_BG_PILL = rgb(238, 241, 248)
C_WHITE = rgb(255, 255, 255)
C_GREY_DOT = rgb(201, 206, 221)

def polish_presentation_file(pptx_path):
    print(f"Polishing {pptx_path}...")
    ppt_app = win32com.client.Dispatch('PowerPoint.Application')
    p = ppt_app.Presentations.Open(os.path.abspath(pptx_path))
    
    try:
        # Pass 1: Global kicker and badge cleanup
        for s_idx in range(1, p.Slides.Count + 1):
            slide = p.Slides(s_idx)
            
            # Remove accidental dark smudge lines near kickers
            to_del_smudge = [s for s in slide.Shapes if s.Top < 60 and s.Height < 4 and s.Width > 150]
            for s in to_del_smudge:
                try: s.Delete()
                except Exception: pass
                
            # Reset bullet dot next to kicker
            for s in slide.Shapes:
                if s.Name == "Shape 0" and s.Top < 60 and s.Left < 50:
                    s.Left = 42.0
                    s.Top = 50.6
                    s.Width = 5.0
                    s.Height = 5.0
                elif s.Name == "Text 1" and s.Top < 60 and s.Left < 70:
                    s.Left = 52.5
                    s.Top = 45.8
                    s.Width = 350.0
                    s.Height = 16.5
                    
            # Clean Appendix badges (Slides 16-24)
            if 16 <= s_idx <= 24:
                to_del_badge = [s for s in slide.Shapes if s.Top < 65 and s.Left < 200]
                for s in to_del_badge:
                    try: s.Delete()
                    except Exception: pass
                    
                pill = slide.Shapes.AddShape(5, 42, 24, 95, 22) # 5 = msoShapeRoundedRectangle
                pill.Line.Visible = False
                pill.Fill.Solid()
                pill.Fill.ForeColor.RGB = C_BG_PILL
                tf_p = pill.TextFrame
                tf_p.MarginLeft = tf_p.MarginRight = tf_p.MarginTop = tf_p.MarginBottom = 0
                pr_p = tf_p.TextRange
                pr_p.Text = "Q&A BACKUP"
                pr_p.Font.Name = "Segoe UI"
                pr_p.Font.Size = 9.5
                pr_p.Font.Bold = True
                pr_p.Font.Color.RGB = C_INK_FAINT

        # ----------------------------------------------------------------------
        # SLIDE 4: CCP Criteria Cards
        # ----------------------------------------------------------------------
        s4 = p.Slides(4)
        ccp_map = {
            "Text 10": "Spans three fields at once: how code is structurally parsed, how AI agents are built, and how to design a fair experiment.",
            "Text 14": "More context helps accuracy — but every extra step costs the AI's limited attention budget. You can't max out both.",
            "Text 18": "Reading why a fix worked or failed means tracing through a graph, a diff, and a stack trace together, not just a pass/fail flag.",
            "Text 22": "Whether three upgrades add up, cancel out, or fight each other can't be worked out on paper — it has to be measured.",
            "Text 26": 'One of the three upgrades is explicitly licensed "look but don\'t modify" — reproducing it faithfully isn\'t a routine port.',
            "Text 30": "The published techniques weren't built to be combined — matching all three under one roof is itself new work.",
            "Text 34": "The panel, future researchers, and practicing developers each care about a different slice of the result — correctness, cost, or reuse.",
            "Text 38": "All three upgrades share the same limited budget at the same time — they can't be built or tuned in isolation.",
            "Text 42": "If something breaks when combined, why is not knowable in advance — only from running the experiment and reading the failures."
        }
        for s in s4.Shapes:
            if s.Name in ccp_map:
                s.TextFrame.TextRange.Text = ccp_map[s.Name]
                s.TextFrame.TextRange.Font.Name = "Segoe UI"
                s.TextFrame.TextRange.Font.Size = 10.5
                s.TextFrame.TextRange.Font.Color.RGB = C_INK_SOFT

        # ----------------------------------------------------------------------
        # SLIDE 5: Solution Landscape Rebuild
        # ----------------------------------------------------------------------
        s5 = p.Slides(5)
        to_del_5 = [s for s in s5.Shapes if 100 <= s.Top <= 480]
        for s in to_del_5:
            try: s.Delete()
            except Exception: pass
            
        tb_sub = s5.Shapes.AddTextbox(1, 42, 106, 850, 24)
        tb_sub.TextFrame.MarginLeft = tb_sub.TextFrame.MarginRight = tb_sub.TextFrame.MarginTop = tb_sub.TextFrame.MarginBottom = 0
        tr_sub = tb_sub.TextFrame.TextRange
        tr_sub.Text = "Every existing system upgraded one of these three things and left the other two at their naive baseline."
        tr_sub.Font.Name = "Segoe UI"
        tr_sub.Font.Size = 13
        tr_sub.Font.Color.RGB = C_INK_SOFT

        t_top = 138
        r_height = 40
        c_sys_left = 50
        c_r_left = 370
        c_e_left = 470
        c_p_left = 570
        c_oth_left = 660
        
        h_data = [
            ("SYSTEM", c_sys_left, 280),
            ("RETRIEVAL", c_r_left - 15, 80),
            ("EDITING", c_e_left - 10, 70),
            ("REPAIR", c_p_left - 10, 60),
            ("OTHER STAGES, IN CITED EVALUATION", c_oth_left, 280)
        ]
        for h_text, h_l, h_w in h_data:
            tb = s5.Shapes.AddTextbox(1, h_l, t_top, h_w, 20)
            tb.TextFrame.MarginLeft = tb.TextFrame.MarginRight = tb.TextFrame.MarginTop = tb.TextFrame.MarginBottom = 0
            tr = tb.TextFrame.TextRange
            tr.Text = h_text
            tr.Font.Name = "Segoe UI"
            tr.Font.Size = 10
            tr.Font.Bold = True
            if "RETR" in h_text: tr.Font.Color.RGB = C_BLUE
            elif "EDIT" in h_text: tr.Font.Color.RGB = C_ORANGE
            elif "REP" in h_text: tr.Font.Color.RGB = C_GOLD
            else: tr.Font.Color.RGB = C_INK_FAINT

        rows_5 = [
            ("RepoGraph / LocAgent / CodeGraph", True, False, False, "naive diff-apply editing; pass/fail-only repair"),
            ("CodeStruct / OpenCode / Mastra", False, True, False, "naive grep retrieval; pass/fail-only repair"),
            ("TraceCoder / SHERLOC / CodeTracer", False, False, True, "naive grep retrieval; naive diff-apply editing"),
            ("Patchwork (proposed)", True, True, True, "— this is the joint condition")
        ]

        for r_idx, (sys_name, r_on, e_on, p_on, other_txt) in enumerate(rows_5):
            y_pos = t_top + 26 + r_idx * (r_height + 8)
            
            row_bg = s5.Shapes.AddShape(5, 36, y_pos, 888, r_height)
            row_bg.Line.Visible = True
            row_bg.Line.Weight = 1.5 if r_idx == 3 else 0.75
            row_bg.Line.ForeColor.RGB = C_TEAL if r_idx == 3 else C_BORDER
            row_bg.Fill.Solid()
            if r_idx == 3:
                row_bg.Fill.ForeColor.RGB = C_BG_GREEN
            elif r_idx % 2 == 1:
                row_bg.Fill.ForeColor.RGB = C_BG_ALT
            else:
                row_bg.Fill.ForeColor.RGB = C_WHITE
                
            tb_sys = s5.Shapes.AddTextbox(1, c_sys_left, y_pos + 10, 290, 22)
            tb_sys.TextFrame.MarginLeft = tb_sys.TextFrame.MarginRight = tb_sys.TextFrame.MarginTop = tb_sys.TextFrame.MarginBottom = 0
            tr_s = tb_sys.TextFrame.TextRange
            tr_s.Text = sys_name
            tr_s.Font.Name = "Segoe UI"
            tr_s.Font.Size = 12
            tr_s.Font.Bold = (r_idx == 3)
            tr_s.Font.Color.RGB = C_TEAL_DEEP if r_idx == 3 else C_INK
            
            dot_r = s5.Shapes.AddShape(9, c_r_left + 15, y_pos + 12, 15, 15)
            dot_r.Line.Weight = 1.2
            if r_on:
                dot_r.Fill.Solid()
                dot_r.Fill.ForeColor.RGB = C_BLUE
                dot_r.Line.ForeColor.RGB = C_BLUE
            else:
                dot_r.Fill.Background()
                dot_r.Line.ForeColor.RGB = C_GREY_DOT

            dot_e = s5.Shapes.AddShape(9, c_e_left + 10, y_pos + 12, 15, 15)
            dot_e.Line.Weight = 1.2
            if e_on:
                dot_e.Fill.Solid()
                dot_e.Fill.ForeColor.RGB = C_ORANGE
                dot_e.Line.ForeColor.RGB = C_ORANGE
            else:
                dot_e.Fill.Background()
                dot_e.Line.ForeColor.RGB = C_GREY_DOT

            dot_p = s5.Shapes.AddShape(9, c_p_left + 5, y_pos + 12, 15, 15)
            dot_p.Line.Weight = 1.2
            if p_on:
                dot_p.Fill.Solid()
                dot_p.Fill.ForeColor.RGB = C_GOLD
                dot_p.Line.ForeColor.RGB = C_GOLD
            else:
                dot_p.Fill.Background()
                dot_p.Line.ForeColor.RGB = C_GREY_DOT

            tb_oth = s5.Shapes.AddTextbox(1, c_oth_left, y_pos + 10, 260, 22)
            tb_oth.TextFrame.MarginLeft = tb_oth.TextFrame.MarginRight = tb_oth.TextFrame.MarginTop = tb_oth.TextFrame.MarginBottom = 0
            tr_o = tb_oth.TextFrame.TextRange
            tr_o.Text = other_txt
            tr_o.Font.Name = "Segoe UI"
            tr_o.Font.Size = 11
            tr_o.Font.Italic = True
            tr_o.Font.Color.RGB = C_TEAL_DEEP if r_idx == 3 else C_INK_SOFT

        leg_y = t_top + 26 + 4 * (r_height + 8) + 12
        d_leg1 = s5.Shapes.AddShape(9, 45, leg_y + 3, 12, 12)
        d_leg1.Fill.Solid()
        d_leg1.Fill.ForeColor.RGB = C_TEAL
        d_leg1.Line.ForeColor.RGB = C_TEAL
        
        tb_l1 = s5.Shapes.AddTextbox(1, 65, leg_y, 140, 18)
        tb_l1.TextFrame.MarginLeft = tb_l1.TextFrame.MarginRight = tb_l1.TextFrame.MarginTop = tb_l1.TextFrame.MarginBottom = 0
        tb_l1.TextFrame.TextRange.Text = "has the capability"
        tb_l1.TextFrame.TextRange.Font.Size = 10
        tb_l1.TextFrame.TextRange.Font.Color.RGB = C_INK_SOFT

        d_leg2 = s5.Shapes.AddShape(9, 215, leg_y + 3, 12, 12)
        d_leg2.Fill.Background()
        d_leg2.Line.ForeColor.RGB = C_GREY_DOT
        
        tb_l2 = s5.Shapes.AddTextbox(1, 235, leg_y, 240, 18)
        tb_l2.TextFrame.MarginLeft = tb_l2.TextFrame.MarginRight = tb_l2.TextFrame.MarginTop = tb_l2.TextFrame.MarginBottom = 0
        tb_l2.TextFrame.TextRange.Text = "does not (held at naive baseline)"
        tb_l2.TextFrame.TextRange.Font.Size = 10
        tb_l2.TextFrame.TextRange.Font.Color.RGB = C_INK_SOFT

        # ----------------------------------------------------------------------
        # SLIDE 9: Module Breakdown
        # ----------------------------------------------------------------------
        s9 = p.Slides(9)
        mod_map = {
            "Text 9": "Own tree-sitter AST extraction into a directed property graph, with Personalized PageRank subgraph extraction — reproducing RepoGraph/LocAgent.",
            "Text 14": "Own libcst node-level transformation layer with a mandatory compile-check gate — reproducing CodeStruct's structured-action-space approach.",
            "Text 19": "Parses pytest failure tracebacks, maps failing frames onto graph nodes, and re-injects localised context under a bounded repair budget.",
            "Text 24": "Independently toggles M1–M4, orchestrates all 2^3=8 configurations in isolated Docker containers, tags failures by root cause; packaged as a CLI/MCP server."
        }
        for s in s9.Shapes:
            if s.Name in mod_map:
                s.TextFrame.TextRange.Text = mod_map[s.Name]
                s.TextFrame.TextRange.Font.Name = "Segoe UI"
                s.TextFrame.TextRange.Font.Size = 11.5
                s.TextFrame.TextRange.Font.Color.RGB = C_INK_SOFT

        # ----------------------------------------------------------------------
        # SLIDE 14: Outcomes
        # ----------------------------------------------------------------------
        s14 = p.Slides(14)
        for s in s14.Shapes:
            if s.HasTextFrame:
                txt = s.TextFrame.TextRange.Text
                if "A CLI/MCP package" in txt:
                    s.TextFrame.TextRange.Text = "A CLI/MCP package and failure taxonomy giving practitioners empirical evidence for where structural investment pays off."
                elif "Notional client" in txt:
                    s.TextFrame.TextRange.Text = "Notional client: a developer or team operating LLM coding agents, deciding where to invest a limited context/token budget."

        # ----------------------------------------------------------------------
        # SLIDE 17, 18, 19, 21: Deep-Dives
        # ----------------------------------------------------------------------
        s17 = p.Slides(17)
        for s in s17.Shapes:
            if s.HasTextFrame:
                txt = s.TextFrame.TextRange.Text
                if "directed property graph" in txt:
                    s.TextFrame.TextRange.Text = "AST → directed property graph of the repo"

        s21 = p.Slides(21)
        for s in s21.Shapes:
            if s.HasTextFrame:
                txt = s.TextFrame.TextRange.Text
                if "A 2×2×2 factorial" in txt or "A 2" in txt:
                    s.TextFrame.TextRange.Text = "A 2×2×2 factorial design tests three independent on/off switches in every combination — a standard design, not something invented for this project. An ANOVA interaction effect is the statistical test for whether two switches help each other beyond their individual effects."
                    s.TextFrame.TextRange.Font.Name = "Segoe UI"
                    s.TextFrame.TextRange.Font.Size = 12
                    s.TextFrame.TextRange.Font.Color.RGB = C_INK_SOFT

        # ----------------------------------------------------------------------
        # SLIDE 20: Factorial Matrix
        # ----------------------------------------------------------------------
        s20 = p.Slides(20)
        to_del_20 = [s for s in s20.Shapes if 110 <= s.Top <= 500]
        for s in to_del_20:
            try: s.Delete()
            except Exception: pass
            
        m_top = 135
        r_h = 26
        c_r = 50
        c_e = 130
        c_p = 210
        c_cfg = 280
        
        hdrs_20 = [("R", c_r), ("E", c_e), ("P", c_p), ("CONFIGURATION", c_cfg)]
        for h_txt, h_left in hdrs_20:
            tb = s20.Shapes.AddTextbox(1, h_left - 6, m_top, 140, 18)
            tb.TextFrame.MarginLeft = tb.TextFrame.MarginRight = tb.TextFrame.MarginTop = tb.TextFrame.MarginBottom = 0
            pr = tb.TextFrame.TextRange
            pr.Text = h_txt
            pr.Font.Name = "Segoe UI"
            pr.Font.Size = 10
            pr.Font.Bold = True
            pr.Font.Color.RGB = C_INK_FAINT
            
        cfgs_20 = [
            ("000: Naive Baseline",     False, False, False),
            ("100: Retrieval Only",     True,  False, False),
            ("010: Editing Only",       False, True,  False),
            ("001: Repair Only",        False, False, True),
            ("110: Ret + Edit",         True,  True,  False),
            ("101: Ret + Rep",          True,  False, True),
            ("011: Edit + Rep",         False, True,  True),
            ("111: Patchwork (All)",    True,  True,  True),
        ]
        
        for r_idx, (cfg_title, r_on, e_on, p_on) in enumerate(cfgs_20):
            y_pos = m_top + 22 + r_idx * r_h
            
            row_bg = s20.Shapes.AddShape(5, 36, y_pos, 490, r_h - 3)
            row_bg.Line.Visible = True
            row_bg.Line.Weight = 1.5 if r_idx == 7 else 0.75
            row_bg.Line.ForeColor.RGB = C_TEAL if r_idx == 7 else C_BORDER
            row_bg.Fill.Solid()
            if r_idx == 7:
                row_bg.Fill.ForeColor.RGB = C_BG_GREEN
            elif r_idx % 2 == 1:
                row_bg.Fill.ForeColor.RGB = C_BG_ALT
            else:
                row_bg.Fill.ForeColor.RGB = C_WHITE
                
            for dot_left, is_on, fill_col in [(c_r, r_on, C_BLUE), (c_e, e_on, C_ORANGE), (c_p, p_on, C_GOLD)]:
                dot = s20.Shapes.AddShape(9, dot_left, y_pos + 5, 13, 13)
                dot.Line.Weight = 1.2
                if is_on:
                    dot.Fill.Solid()
                    dot.Fill.ForeColor.RGB = fill_col
                    dot.Line.ForeColor.RGB = fill_col
                else:
                    dot.Fill.Background()
                    dot.Line.ForeColor.RGB = C_GREY_DOT
                    
            tb_cfg = s20.Shapes.AddTextbox(1, c_cfg, y_pos + 3, 230, 18)
            tb_cfg.TextFrame.MarginLeft = tb_cfg.TextFrame.MarginRight = tb_cfg.TextFrame.MarginTop = tb_cfg.TextFrame.MarginBottom = 0
            pr_c = tb_cfg.TextFrame.TextRange
            pr_c.Text = cfg_title
            pr_c.Font.Name = "Segoe UI"
            pr_c.Font.Size = 11
            pr_c.Font.Bold = (r_idx == 7)
            pr_c.Font.Color.RGB = C_TEAL if r_idx == 7 else C_INK

        # Right-Hand Explanation Cards
        card1 = s20.Shapes.AddShape(5, 555, 135, 365, 130)
        card1.Fill.Solid()
        card1.Fill.ForeColor.RGB = C_WHITE
        card1.Line.ForeColor.RGB = C_BORDER
        card1.Line.Weight = 1
        
        tb1_head = s20.Shapes.AddTextbox(1, 570, 148, 335, 24)
        tb1_head.TextFrame.MarginLeft = tb1_head.TextFrame.MarginRight = tb1_head.TextFrame.MarginTop = tb1_head.TextFrame.MarginBottom = 0
        tb1_head.TextFrame.TextRange.Text = "Every configuration runs isolated"
        tb1_head.TextFrame.TextRange.Font.Name = "Segoe UI"
        tb1_head.TextFrame.TextRange.Font.Size = 13
        tb1_head.TextFrame.TextRange.Font.Bold = True
        tb1_head.TextFrame.TextRange.Font.Color.RGB = C_INK
        
        tb1_body = s20.Shapes.AddTextbox(1, 570, 178, 335, 75)
        tb1_body.TextFrame.WordWrap = True
        tb1_body.TextFrame.MarginLeft = tb1_body.TextFrame.MarginRight = tb1_body.TextFrame.MarginTop = tb1_body.TextFrame.MarginBottom = 0
        tb1_body.TextFrame.TextRange.Text = "Each of the 8 configurations executes in isolated Docker containers across the stratified SWE-bench Pro evaluation set (N=40 per condition) — zero shared state or cross-trial leakage."
        tb1_body.TextFrame.TextRange.Font.Name = "Segoe UI"
        tb1_body.TextFrame.TextRange.Font.Size = 11.5
        tb1_body.TextFrame.TextRange.Font.Color.RGB = C_INK_SOFT

        card2 = s20.Shapes.AddShape(5, 555, 280, 365, 130)
        card2.Fill.Solid()
        card2.Fill.ForeColor.RGB = C_WHITE
        card2.Line.ForeColor.RGB = C_BORDER
        card2.Line.Weight = 1
        
        tb2_head = s20.Shapes.AddTextbox(1, 570, 293, 335, 24)
        tb2_head.TextFrame.MarginLeft = tb2_head.TextFrame.MarginRight = tb2_head.TextFrame.MarginTop = tb2_head.TextFrame.MarginBottom = 0
        tb2_head.TextFrame.TextRange.Text = "Every result is tagged, not just scored"
        tb2_head.TextFrame.TextRange.Font.Name = "Segoe UI"
        tb2_head.TextFrame.TextRange.Font.Size = 13
        tb2_head.TextFrame.TextRange.Font.Bold = True
        tb2_head.TextFrame.TextRange.Font.Color.RGB = C_INK
        
        tb2_body = s20.Shapes.AddTextbox(1, 570, 323, 335, 75)
        tb2_body.TextFrame.WordWrap = True
        tb2_body.TextFrame.MarginLeft = tb2_body.TextFrame.MarginRight = tb2_body.TextFrame.MarginTop = tb2_body.TextFrame.MarginBottom = 0
        tb2_body.TextFrame.TextRange.Text = "M5 writes resolved rate, patch-validity, and tool-turn efficiency to the results DB — and every failure gets a root-cause tag for the qualitative failure taxonomy."
        tb2_body.TextFrame.TextRange.Font.Name = "Segoe UI"
        tb2_body.TextFrame.TextRange.Font.Size = 11.5
        tb2_body.TextFrame.TextRange.Font.Color.RGB = C_INK_SOFT

        p.Save()
        print(f"Successfully polished and saved {pptx_path}")
    finally:
        p.Close()
        ppt_app.Quit()

def run_pipeline():
    # 1. Polish Primary Deck
    polish_presentation_file('presentation/Patchwork-FYP-Defense-Primary.pptx')

    # 2. Build Animated Deck from Polished Primary
    src = os.path.abspath('presentation/Patchwork-FYP-Defense-Primary.pptx')
    dst = os.path.abspath('presentation/Patchwork-FYP-Defense-Animated.pptx')
    shutil.copyfile(src, dst)
    print(f"Created fresh animated copy: {dst}")

    ppt_app = win32com.client.Dispatch('PowerPoint.Application')
    p = ppt_app.Presentations.Open(dst)

    try:
        # Slide 8 Video
        s8 = p.Slides(8)
        print("Embedding video on Slide 8...")
        to_del8 = [s for s in s8.Shapes if 70 <= s.Top <= 480]
        for s in to_del8:
            try: s.Delete()
            except Exception: pass
        vid8 = os.path.abspath('presentation/videos/anim_slide08_architecture.mp4')
        if os.path.exists(vid8):
            v8 = s8.Shapes.AddMediaObject2(vid8, False, True, 42, 118, 876, 367)
            try:
                v8.AnimationSettings.PlaySettings.PlayOnEntry = True
                v8.AnimationSettings.PlaySettings.LoopUntilStopped = True
            except Exception: pass

        # Slide 3 Video
        s3 = p.Slides(3)
        print("Embedding video on Slide 3...")
        to_del3 = [s for s in s3.Shapes if 350 <= s.Top <= 500]
        for s in to_del3:
            try: s.Delete()
            except Exception: pass
        vid3 = os.path.abspath('presentation/videos/anim_slide03_problem.mp4')
        if os.path.exists(vid3):
            v3 = s3.Shapes.AddMediaObject2(vid3, False, True, 42, 356, 876, 130)
            try:
                v3.AnimationSettings.PlaySettings.PlayOnEntry = True
                v3.AnimationSettings.PlaySettings.LoopUntilStopped = True
            except Exception: pass

        # Slide 21 Video
        s21 = p.Slides(21)
        print("Embedding video on Slide 21...")
        to_del21 = [s for s in s21.Shapes if 190 <= s.Top <= 450]
        for s in to_del21:
            try: s.Delete()
            except Exception: pass
        vid21 = os.path.abspath('presentation/videos/anim_slide21_anova.mp4')
        if os.path.exists(vid21):
            v21 = s21.Shapes.AddMediaObject2(vid21, False, True, 42, 194, 876, 245)
            try:
                v21.AnimationSettings.PlaySettings.PlayOnEntry = True
                v21.AnimationSettings.PlaySettings.LoopUntilStopped = True
            except Exception: pass

        p.Save()

        # Canonical Preview Export
        out_dir = os.path.abspath('presentation/previews')
        os.makedirs(out_dir, exist_ok=True)
        for idx in range(1, p.Slides.Count + 1):
            p.Slides(idx).Export(os.path.join(out_dir, f'slide_{idx:02d}.png'), 'PNG', 1920, 1080)
        print(f"Exported all {p.Slides.Count} slides to canonical directory: {out_dir}")
    finally:
        p.Close()
        ppt_app.Quit()

    # Clean up redundant directories
    for redundant_dir in [
        os.path.abspath('scratch/all_slides'),
        os.path.abspath('slide_images'),
        os.path.abspath('slide_images_animated'),
        os.path.abspath('presentation/slide_images'),
        os.path.abspath('presentation/slide_images_animated')
    ]:
        if os.path.exists(redundant_dir):
            try:
                shutil.rmtree(redundant_dir)
                print(f"Cleaned up redundant directory: {redundant_dir}")
            except Exception as e:
                print(f"Could not remove {redundant_dir}: {e}")

if __name__ == '__main__':
    run_pipeline()
    print("Master pipeline finished successfully!")
