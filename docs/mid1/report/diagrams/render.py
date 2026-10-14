"""Render PlantUML diagrams to SVG, vector PDF, and PNG previews."""
import os
import re
import subprocess
import sys
from pathlib import Path
import pymupdf

HERE = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parents[3]

JAVA_EXE = PROJECT_ROOT / "scripts" / "tools" / "jre" / "bin" / "java.exe"
PLANTUML_JAR = PROJECT_ROOT / "scripts" / "tools" / "plantuml.jar"

if not JAVA_EXE.is_file() or not PLANTUML_JAR.is_file():
    print(f"Error: Java or PlantUML not found in {PROJECT_ROOT / 'scripts' / 'tools'}")
    sys.exit(1)

puml_files = sorted([f for f in HERE.glob("*.puml") if f.name != "style.puml"])
print(f"Compiling {len(puml_files)} PUML diagrams with PlantUML...")

cmd = [
    str(JAVA_EXE),
    "-Djava.awt.headless=true",
    "-jar",
    str(PLANTUML_JAR),
    "-tsvg",
    "-charset",
    "UTF-8",
    *[str(f) for f in puml_files],
]

res = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
if res.returncode != 0:
    print("PlantUML compilation error:", res.stderr or res.stdout)
    sys.exit(res.returncode)

print("PlantUML SVG generation succeeded. Sanitizing SVGs and converting to vector PDF and PNG...")
for f in puml_files:
    base = f.stem
    svg_file = HERE / f"{base}.svg"
    pdf_file = HERE / f"{base}.pdf"
    png_file = HERE / f"{base}.png"

    if not svg_file.is_file():
        print(f"Warning: {svg_file} was not generated!")
        continue

    # W3C SVG 1.1 compliance & PyMuPDF renderer hygiene:
    # PlantUML outputs fill="transparent" which is non-standard in SVG 1.1 and causes
    # PDF rendering engines (including MuPDF) to default to solid black polygons.
    # Replace all transparent fills with standard fill="none".
    svg_text = svg_file.read_text(encoding="utf-8")
    sanitized_svg = re.sub(r'fill="transparent"', 'fill="none"', svg_text)
    sanitized_svg = re.sub(r'fill:\s*transparent', 'fill: none', sanitized_svg)
    svg_file.write_text(sanitized_svg, encoding="utf-8")

    # Convert sanitized SVG to Vector PDF via PyMuPDF
    doc = pymupdf.open("svg", sanitized_svg.encode("utf-8"))
    pdf_bytes = doc.convert_to_pdf()
    pdf_doc = pymupdf.open("pdf", pdf_bytes)
    pdf_doc.save(str(pdf_file))

    # Render PNG preview at 150 DPI
    pix = pdf_doc[0].get_pixmap(dpi=150)
    pix.save(str(png_file))

    print(f"  [OK] {base}: PDF ({pdf_doc[0].rect.width:.1f}x{pdf_doc[0].rect.height:.1f} pt), PNG ({pix.width}x{pix.height} px)")

print("All diagrams rendered successfully.")
