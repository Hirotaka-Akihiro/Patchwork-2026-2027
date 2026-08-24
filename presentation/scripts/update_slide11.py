"""
Update Slide 11 Compute Plan & Feasibility with concise, perfectly fitted text.
"""

from pptx import Presentation
import os

def update_slide11(pptx_path):
    print(f'Updating Slide 11 in {pptx_path}...')
    prs = Presentation(pptx_path)
    s11 = prs.slides[10] # Slide 11 (0-indexed 10)
    
    replacements = {
        'Backbone — Apache-2.0': 'Backbone — Apache-2.0, dense hybrid SSM/Attn, W4A16 AutoRound (~4.2 bpw)',
        'dense hybrid SSM/Attn': 'Backbone — Apache-2.0, dense hybrid SSM/Attn, W4A16 AutoRound (~4.2 bpw)',
        '~5.0 bits/weight': 'Backbone — Apache-2.0, dense hybrid SSM/Attn, W4A16 AutoRound (~4.2 bpw)',
        '~150K usable context': '245.8K usable context',
        'Quantised KV cache on a single RTX 3090': 'KVarN 4/2-bit KV cache on 1× RTX 3090 (268K pool ceiling)',
        'KVarN 4/2-bit KV cache': 'KVarN 4/2-bit KV cache on 1× RTX 3090 (268K pool ceiling)',
        '~20 tok/s': '~77–130 tok/s',
        'Generation speed · 15–20 tool-turns': 'DFlash2 block speculation (up to 380 tok/s reproduction)',
        'DFlash2 block speculative drafting': 'DFlash2 block speculation (up to 380 tok/s reproduction)',
        '65–80 GPU-hrs': '20–36 GPU-hrs',
        'N=40 × 8 configs = 320 rollouts': 'N=40 × 8 configs = 320 rollouts (~1.5 days on 1× RTX 3090 @ 250W)',
    }
    
    for s in s11.shapes:
        if s.has_text_frame:
            for p in s.text_frame.paragraphs:
                for k, v in replacements.items():
                    if k in p.text:
                        print(f'  Replaced: "{p.text[:40]}..." -> "{v}"')
                        p.text = v
                if 'The full ablation sweep runs' in p.text:
                    new_footer = 'The full ablation sweep runs locally on a single RTX 3090 (24GB @ 250W) in ~20–36 GPU-hrs without cluster access. N finalised after a timing pilot, stratified across repositories.'
                    print(f'  Updated footer: {new_footer}')
                    p.text = new_footer
                    
    prs.save(pptx_path)
    print(f'Successfully saved {pptx_path}')

if __name__ == '__main__':
    update_slide11('presentation/Patchwork-FYP-Defense-Primary.pptx')
    update_slide11('presentation/Patchwork-FYP-Defense-Animated.pptx')
