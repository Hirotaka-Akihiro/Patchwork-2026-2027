"""
export_slides.py
================
Exports all slides from Patchwork_Executive_Defense.pptx to PNG format (1920x1080)
using PowerPoint COM automation.
"""

import os
import sys

def export():
    import win32com.client
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    pptx_path = os.path.join(base_dir, "Patchwork_Executive_Defense.pptx")
    out_dir = os.path.join(base_dir, "exports_final")
    os.makedirs(out_dir, exist_ok=True)

    print(f"Opening {pptx_path} via PowerPoint COM...")
    ppt = win32com.client.Dispatch("PowerPoint.Application")
    pres = ppt.Presentations.Open(pptx_path, True, False, False)

    count = pres.Slides.Count
    print(f"Exporting {count} slides to {out_dir} at 1920x1080...")
    for i in range(1, count + 1):
        slide = pres.Slides.Item(i)
        filename = f"slide_{i:02d}.png"
        target_path = os.path.join(out_dir, filename)
        slide.Export(target_path, "PNG", 1920, 1080)
        print(f"  Exported slide {i:02d} -> {filename}")

    pres.Close()
    ppt.Quit()
    print("Export complete!")

if __name__ == "__main__":
    export()
