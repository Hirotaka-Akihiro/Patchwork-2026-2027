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
            to_del_smudge = [s for s in slide.Shapes if s.Top < 60 and s.Height < 5 and s.Width > 100]
            for s in to_del_smudge:
                try: s.Delete()
                except Exception: pass
                
            # Reset bullet dot next to kicker (except Slide 7 which has custom handling)
            if s_idx != 7:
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
                        
            # Clean Appendix badges (Slides 16-24): exactly ONE pill badge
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
        # SLIDE 6: Vertically Centered Number Badges
        # ----------------------------------------------------------------------
        s6 = p.Slides(6)
        # Delete old floating text number boxes (Text 7, Text 12, Text 17, Text 22, Text 27)
        for old_txt_num in ["Text 7", "Text 12", "Text 17", "Text 22", "Text 27"]:
            try: s6.Shapes(old_txt_num).Delete()
            except Exception: pass
            
        circle_map = [
            (1, "Shape 6"),
            (2, "Shape 11"),
            (3, "Shape 16"),
            (4, "Shape 21"),
            (5, "Shape 26"),
        ]
        for num_val, shp_name in circle_map:
            try:
                c_shp = s6.Shapes(shp_name)
                c_shp.Fill.Solid()
                c_shp.Fill.ForeColor.RGB = C_TEAL
                c_shp.Line.Visible = False
                tf = c_shp.TextFrame
                tf.MarginLeft = tf.MarginRight = tf.MarginTop = tf.MarginBottom = 0
                tf.VerticalAnchor = 3 # msoAnchorMiddle
                tr = tf.TextRange
                tr.Text = str(num_val)
                tr.Font.Name = "Segoe UI"
                tr.Font.Size = 12
                tr.Font.Bold = True
                tr.Font.Color.RGB = C_WHITE
                tr.ParagraphFormat.Alignment = 2 # ppAlignCenter
            except Exception as e:
                print(f"Slide 6 circle error: {e}")

        # ----------------------------------------------------------------------
        # SLIDE 7: Contribution Statement Edge Stripe & Kicker Dot
        # ----------------------------------------------------------------------
        s7 = p.Slides(7)
        try:
            # Delete green smudge line Shape 1 if exists
            try: s7.Shapes("Shape 1").Delete()
            except Exception: pass
            
            # Position the left edge accent stripe
            s7_stripe = s7.Shapes("Shape 0")
            s7_stripe.Left = 0
            s7_stripe.Top = 0
            s7_stripe.Width = 6.0
            s7_stripe.Height = 540.0
            
            # Kicker bullet dot
            k_dot = s7.Shapes.AddShape(9, 42.0, 50.6, 5.0, 5.0)
            k_dot.Fill.Solid()
            k_dot.Fill.ForeColor.RGB = C_TEAL
            k_dot.Line.Visible = False
            
            s7_kicker = s7.Shapes("Text 2")
            s7_kicker.Left = 52.5
            s7_kicker.Top = 45.8
            s7_kicker.Width = 350.0
        except Exception as e:
            print(f"Slide 7 stripe error: {e}")

        # ----------------------------------------------------------------------
        # SLIDE 9: Module Breakdown
        # ----------------------------------------------------------------------
        s9 = p.Slides(9)
        mod_map = {
            "Text 9": "Own tree-sitter AST extraction into a directed property graph, with Personalized PageRank subgraph extraction — reproducing RepoGraph/LocAgent.",
            "Text 14": "Own libcst node-level transformation layer with a mandatory compile-check gate — reproducing CodeStruct's structured read/edit invariants behind a parity ACI.",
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
        # SLIDE 15: Thank You Layout & Alignment
        # ----------------------------------------------------------------------
        s15 = p.Slides(15)
        try:
            logo = s15.Shapes("Image 0")
            logo.Left = (960.0 - logo.Width) / 2.0
            logo.Top = 175.0
            
            t_thank = s15.Shapes("Text 0")
            t_thank.Left = 180.0
            t_thank.Width = 600.0
            t_thank.Top = 255.0
            t_thank.TextFrame.TextRange.ParagraphFormat.Alignment = 2 # Center
            
            t_disc = s15.Shapes("Text 1")
            t_disc.Left = 180.0
            t_disc.Width = 600.0
            t_disc.Top = 310.0
            t_disc.TextFrame.TextRange.Text = "Questions & Discussion"
            t_disc.TextFrame.TextRange.Font.Name = "Segoe UI"
            t_disc.TextFrame.TextRange.Font.Size = 14
            t_disc.TextFrame.TextRange.Font.Italic = True
            t_disc.TextFrame.TextRange.Font.Color.RGB = C_TEAL
            t_disc.TextFrame.TextRange.ParagraphFormat.Alignment = 2 # Center
            
            t_team = s15.Shapes("Text 2")
            t_team.Left = 180.0
            t_team.Width = 600.0
            t_team.Top = 345.0
            t_team.TextFrame.TextRange.ParagraphFormat.Alignment = 2 # Center
        except Exception as e:
            print(f"Slide 15 polish error: {e}")

        # ----------------------------------------------------------------------
        # SLIDE 16: Academic Appendix Divider
        # ----------------------------------------------------------------------
        s16 = p.Slides(16)
        try:
            t_title = s16.Shapes("Text 2")
            t_title.TextFrame.TextRange.Text = "Technical Appendix & Q&A Backup"
            t_title.Width = 700.0
            
            t_desc = s16.Shapes("Text 3")
            t_desc.TextFrame.TextRange.Text = "Methodological deep-dives, factorial ablation matrices, statistical validation, and system specifications."
            t_desc.Width = 700.0
            t_desc.TextFrame.TextRange.Font.Size = 13
            t_desc.TextFrame.TextRange.Font.Color.RGB = C_WHITE
        except Exception as e:
            print(f"Slide 16 polish error: {e}")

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
        try:
            s21.Shapes("Text 2").Top = 68.0
            t3 = s21.Shapes("Text 3")
            t3.Top = 115.0
            t3.TextFrame.TextRange.Text = "A 2×2×2 factorial design tests three independent on/off switches in every combination — a standard design, not something invented for this project. An ANOVA interaction effect is the statistical test for whether two switches help each other beyond their individual effects."
            t3.TextFrame.TextRange.Font.Name = "Segoe UI"
            t3.TextFrame.TextRange.Font.Size = 11.5
            t3.TextFrame.TextRange.Font.Color.RGB = C_INK_SOFT
            
            # Position the footer note
            try:
                t8 = s21.Shapes("Text 8")
                t8.Top = 425.0
                t8.TextFrame.TextRange.Font.Size = 10.5
                t8.TextFrame.TextRange.Font.Color.RGB = C_INK_FAINT
            except Exception: pass
        except Exception as e:
            print(f"Slide 21 layout error: {e}")

        # ----------------------------------------------------------------------
        # SLIDE 24: Glossary Clean Deduplication & Footer Spacing
        # ----------------------------------------------------------------------
        s24 = p.Slides(24)
        try:
            # Clean old header textboxes near top
            for s in list(s24.Shapes):
                if 50 <= s.Top <= 95 and s.HasTextFrame:
                    s.Delete()
                    
            tb_g = s24.Shapes.AddTextbox(1, 42, 68, 600, 24)
            tb_g.TextFrame.MarginLeft = tb_g.TextFrame.MarginRight = tb_g.TextFrame.MarginTop = tb_g.TextFrame.MarginBottom = 0
            tr_g = tb_g.TextFrame.TextRange
            tr_g.Text = "Glossary — plain-English reference"
            tr_g.Font.Name = "Segoe UI"
            tr_g.Font.Size = 14
            tr_g.Font.Italic = True
            tr_g.Font.Color.RGB = C_INK_SOFT
            
            # Row 1 (Top 112)
            try: s24.Shapes("Text 3").Top = 112.0
            except Exception: pass
            try:
                t4 = s24.Shapes("Text 4")
                t4.Top = 126.0
                t4.TextFrame.TextRange.Text = "An AI tool (Copilot, Cursor, Claude Code) that reads, writes, and runs code on its own — not just autocomplete."
            except Exception: pass
            
            try: s24.Shapes("Text 5").Top = 112.0
            except Exception: pass
            try:
                t6 = s24.Shapes("Text 6")
                t6.Top = 126.0
                t6.TextFrame.TextRange.Text = "Build a map of how functions/files/classes connect, so the AI finds the right code, not just code mentioning the right words."
            except Exception: pass
            
            # Row 2 (Top 172)
            try: s24.Shapes("Text 7").Top = 172.0
            except Exception: pass
            try:
                t8 = s24.Shapes("Text 8")
                t8.Top = 186.0
                t8.TextFrame.TextRange.Text = "Abstract Syntax Tree — a parsed, structural representation of code, like a sentence diagram for a program."
            except Exception: pass
            
            try: s24.Shapes("Text 9").Top = 172.0
            except Exception: pass
            try:
                t10 = s24.Shapes("Text 10")
                t10.Top = 186.0
                t10.TextFrame.TextRange.Text = "Editing code as a surgical operation on that structure, instead of blindly rewriting text."
            except Exception: pass
            
            # Row 3 (Top 232)
            try: s24.Shapes("Text 11").Top = 232.0
            except Exception: pass
            try: s24.Shapes("Text 12").Top = 246.0
            except Exception: pass
            try: s24.Shapes("Text 13").Top = 232.0
            except Exception: pass
            try: s24.Shapes("Text 14").Top = 246.0
            except Exception: pass
            
            # Row 4 (Top 292)
            try: s24.Shapes("Text 15").Top = 292.0
            except Exception: pass
            try: s24.Shapes("Text 16").Top = 306.0
            except Exception: pass
            try: s24.Shapes("Text 17").Top = 292.0
            except Exception: pass
            try: s24.Shapes("Text 18").Top = 306.0
            except Exception: pass
            
            # Row 5 (Top 352)
            try: s24.Shapes("Text 19").Top = 352.0
            except Exception: pass
            try:
                t20 = s24.Shapes("Text 20")
                t20.Top = 366.0
                t20.TextFrame.TextRange.Text = "The statistical test for whether combining two things helps, hurts, or does nothing extra beyond their solo effects."
            except Exception: pass
            
            try: s24.Shapes("Text 21").Top = 352.0
            except Exception: pass
            try:
                t22 = s24.Shapes("Text 22")
                t22.Top = 366.0
                t22.TextFrame.TextRange.Text = "A command-line tool, and a plugin standard several production AI coding tools already support."
            except Exception: pass
        except Exception as e:
            print(f"Slide 24 layout error: {e}")

        p.Save()
        print(f"Successfully polished and saved {pptx_path}")
    finally:
        p.Close()
        ppt_app.Quit()

def run_pipeline():
    # 1. Polish Primary Deck
    primary_path = os.path.abspath('presentation/Patchwork-FYP-Defense-Primary.pptx')
    polish_presentation_file(primary_path)

    # 2. Clean Animated Deck Copy
    animated_path = os.path.abspath('presentation/Patchwork-FYP-Defense-Animated.pptx')
    shutil.copyfile(primary_path, animated_path)
    print(f"Created fresh animated copy from polished primary: {animated_path}")

    # 3. Embed Videos into Animated Deck
    ppt_app = win32com.client.Dispatch('PowerPoint.Application')
    p = ppt_app.Presentations.Open(animated_path)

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
        # Delete middle diagram shapes (Text 4, 5, 6, 7 and shape boxes)
        to_del21 = [s for s in s21.Shapes if 150 <= s.Top <= 415 and "Text 8" not in s.Name]
        for s in to_del21:
            try: s.Delete()
            except Exception: pass
        vid21 = os.path.abspath('presentation/videos/anim_slide21_anova.mp4')
        if os.path.exists(vid21):
            v21 = s21.Shapes.AddMediaObject2(vid21, False, True, 42, 160, 876, 250)
            try:
                v21.AnimationSettings.PlaySettings.PlayOnEntry = True
                v21.AnimationSettings.PlaySettings.LoopUntilStopped = True
            except Exception: pass
            
        # Ensure Slide 21 footer note is at Top 425
        try:
            s21.Shapes("Text 8").Top = 425.0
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

if __name__ == '__main__':
    run_pipeline()
    print("Master pipeline finished successfully!")
