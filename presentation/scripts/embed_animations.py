"""
Embed animations into Patchwork-FYP-Defense-Animated.pptx with exact layout alignment.
"""

import os, shutil, sys
import win32com.client

def run():
    # 1. Start fresh from Primary
    src = os.path.abspath('Patchwork-FYP-Defense-Primary.pptx')
    dst = os.path.abspath('Patchwork-FYP-Defense-Animated.pptx')
    shutil.copyfile(src, dst)
    print(f'Created fresh copy from {src} -> {dst}')

    # 2. Open PowerPoint COM
    ppt_app = win32com.client.Dispatch('PowerPoint.Application')
    presentation = ppt_app.Presentations.Open(dst, WithWindow=False)

    try:
        # --- Slide 8: System Architecture ---
        slide8 = presentation.Slides(8)
        print('Embedding on Slide 8...')
        # Remove old diagram shapes
        to_del_8 = []
        for s in slide8.Shapes:
            # Delete anything in the body diagram area (90 <= Top <= 480)
            if 80 <= s.Top <= 480:
                to_del_8.append(s)
        for s in to_del_8:
            try: s.Delete()
            except Exception: pass

        vid8 = os.path.abspath('videos/anim_slide08_architecture.mp4')
        if os.path.exists(vid8):
            # 900 x 356 pt (Aspect ratio ~2.53:1)
            v8_shape = slide8.Shapes.AddMediaObject2(vid8, False, True, 30, 85, 900, 356)
            v8_shape.Name = "Patchwork_Architecture_Loop"
            try:
                v8_shape.AnimationSettings.PlaySettings.PlayOnEntry = True
                v8_shape.AnimationSettings.PlaySettings.LoopUntilStopped = True
                v8_shape.AnimationSettings.PlaySettings.HideWhileNotPlaying = False
            except Exception as e:
                print('PlaySettings notice:', e)

        # --- Slide 3: Problem & Motivation ---
        slide3 = presentation.Slides(3)
        print('Embedding on Slide 3...')
        to_del_3 = []
        for s in slide3.Shapes:
            if s.Top >= 285 and s.Top <= 500:
                to_del_3.append(s)
        for s in to_del_3:
            try: s.Delete()
            except Exception: pass

        vid3 = os.path.abspath('videos/anim_slide03_problem.mp4')
        if os.path.exists(vid3):
            # 900 x 225 pt (Aspect ratio 4:1)
            v3_shape = slide3.Shapes.AddMediaObject2(vid3, False, True, 30, 290, 900, 225)
            v3_shape.Name = "Patchwork_Problem_Loop"
            try:
                v3_shape.AnimationSettings.PlaySettings.PlayOnEntry = True
                v3_shape.AnimationSettings.PlaySettings.LoopUntilStopped = True
                v3_shape.AnimationSettings.PlaySettings.HideWhileNotPlaying = False
            except Exception as e:
                print('PlaySettings notice:', e)

        # --- Slide 21: ANOVA Deep-Dive ---
        slide21 = presentation.Slides(21)
        print('Embedding on Slide 21...')
        to_del_21 = []
        for s in slide21.Shapes:
            if 130 <= s.Top <= 460:
                to_del_21.append(s)
        for s in to_del_21:
            try: s.Delete()
            except Exception: pass

        vid21 = os.path.abspath('videos/anim_slide21_anova.mp4')
        if os.path.exists(vid21):
            # 900 x 310 pt
            v21_shape = slide21.Shapes.AddMediaObject2(vid21, False, True, 30, 135, 900, 310)
            v21_shape.Name = "Patchwork_ANOVA_Loop"
            try:
                v21_shape.AnimationSettings.PlaySettings.PlayOnEntry = True
                v21_shape.AnimationSettings.PlaySettings.LoopUntilStopped = True
                v21_shape.AnimationSettings.PlaySettings.HideWhileNotPlaying = False
            except Exception as e:
                print('PlaySettings notice:', e)

        # Save and Export verified preview images
        presentation.Save()
        out_dir = os.path.abspath('slide_images_animated')
        os.makedirs(out_dir, exist_ok=True)
        for idx in [3, 8, 21]:
            presentation.Slides(idx).Export(os.path.join(out_dir, f'slide_{idx:02d}.png'), 'PNG', 1920, 1080)
        print(f'Successfully updated and exported verified slides to {out_dir}')

    finally:
        presentation.Close()
        ppt_app.Quit()

if __name__ == '__main__':
    run()
