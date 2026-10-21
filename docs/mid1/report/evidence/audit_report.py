"""Check source structure and rendered PDF evidence; run with bundled Python."""
import json
import re
import zipfile
from pathlib import Path
from pypdf import PdfReader

root = Path(__file__).resolve().parents[1]
repo = root.parents[2]
pdf = PdfReader(root / "Patchwork_Mid1_Report.pdf")
pages = [p.extract_text() or "" for p in pdf.pages]
implementation_records = json.loads((root / "evidence/implementation-records.json").read_text())
visible_commit_ids = sorted({
    revision for revision in implementation_records["records"].values()
    if any(revision in text for text in pages)
})
pdf_text = " ".join(" ".join(pages).split()).lower()
snapshot_references = [phrase for phrase in (
    "snapshot", "mid-1 evaluated implementation", "evaluated mid-1 version",
    "earlier main-branch implementation", "implementation-records.json",
) if phrase in pdf_text]
main = (root / "main.tex").read_text(encoding="utf-8")
includes = re.findall(r"\\input\{(chapters/[^}]+)\}", main)
sources = {name: (root / (name + ".tex")).read_text(encoding="utf-8") for name in includes}
chapters = [s for name, s in sources.items() if "/chapter" in name or name.endswith("/conclusion")]
appendices = [s for name, s in sources.items() if "/appendix_" in name]
abstract = sources["chapters/04_abstract"].split("\\addcontentsline{toc}{chapter}{Abstract}", 1)[1].strip()
words = re.findall(r"\S+", abstract)
sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", abstract)
exec_start = next(i for i, text in enumerate(pages) if text.lstrip().startswith("Executive Summary"))
toc_start = next(i for i, text in enumerate(pages) if i > exec_start and text.lstrip().startswith("Contents"))
keys = re.findall(r"\\bibitem\{([^}]+)\}", (root / "references/bibliography.tex").read_text())
cited = {key for text in sources.values() for group in re.findall(r"\\cite\{([^}]+)\}", text) for key in group.split(",")}
template_path = repo / "docs/references/F26_FYP1_Mid_Report_LaTeX_Complete.zip"
heading_differences = []
with zipfile.ZipFile(template_path) as archive:
    for name, source in sources.items():
        match = next((n for n in archive.namelist() if n.endswith(name + ".tex")), None)
        if not match:
            continue
        template = archive.read(match).decode("utf-8-sig")
        expected = re.findall(r"\\(?:chapter|section|subsection)\*?\{([^}]+)\}", template)
        actual = re.findall(r"\\(?:chapter|section|subsection)\*?\{([^}]+)\}", source)
        if expected != actual:
            heading_differences.append({"file": name, "template": expected, "report": actual})
log_path = root / "Patchwork_Mid1_Report.log" if (root / "Patchwork_Mid1_Report.log").exists() else root / "main.log"
assert log_path.exists(), "Compile log required; margins cannot be inferred"
log = log_path.read_text(errors="replace")
odd = re.search(r"\\oddsidemargin=([0-9.]+)pt", log)
even = re.search(r"\\evensidemargin=([0-9.]+)pt", log)
horizontal = re.search(r"h-part:\(L,W,R\)=\(([0-9.]+)pt, ([0-9.]+)pt, ([0-9.]+)pt\)", log)
assert odd and even and horizontal, "Geometry measurements missing from compile log"
odd_margin = float(odd.group(1))
even_margin = float(even.group(1))
result = {
    "pdf_pages": len(pdf.pages),
    "visible_commit_ids": visible_commit_ids,
    "snapshot_or_opaque_version_references": snapshot_references,
    "all_pages_a4": all(abs(float(p.mediabox.width) - 595.276) < 1 and abs(float(p.mediabox.height) - 841.89) < 1 for p in pdf.pages),
    "abstract_words": len(words),
    "abstract_sentences": len(sentences),
    "executive_summary_pages": toc_start - exec_start,
    "main_chapters": len(chapters),
    "appendices": len(appendices),
    "missing_citations": sorted(cited - set(keys)),
    "unused_bibliography": sorted(set(keys) - cited),
    "overfull_boxes": re.findall(r"Overfull [^\n]+", log),
    "undefined_references": bool(re.search(r"undefined references|Citation .+ undefined|Reference .+ undefined", log)),
    "duplicate_labels": bool(re.search(r"multiply defined|multiply-defined", log)),
    "heading_differences": heading_differences,
    "fixed_margins": abs(odd_margin - even_margin) < 0.01,
    "left_margin_inches": float(horizontal.group(1)) / 72.27,
    "right_margin_inches": float(horizontal.group(3)) / 72.27,
    "page_text_starts": [{"page": i + 1, "start": text[:140]} for i, text in enumerate(pages)],
}
(root / "evidence/document-audit.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps({k: v for k, v in result.items() if k != "page_text_starts"}, indent=2))
assert result["all_pages_a4"]
assert not result["visible_commit_ids"]
assert not result["snapshot_or_opaque_version_references"]
assert 50 <= len(words) <= 125 and 3 <= len(sentences) <= 5
assert 1 <= result["executive_summary_pages"] <= 2
assert len(chapters) == 10 and len(appendices) == 6
assert not result["missing_citations"] and not result["undefined_references"]
assert not result["overfull_boxes"]
assert not result["duplicate_labels"]
assert not heading_differences
assert result["fixed_margins"]
assert abs(result["left_margin_inches"] - 2) < 0.01
assert abs(result["right_margin_inches"] - 1) < 0.01
