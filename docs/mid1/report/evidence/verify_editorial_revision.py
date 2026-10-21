"""Check submitted prose, algorithm presentation, and executed explanations."""

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent
FORBIDDEN = (
    r"\b(?:this|current|report) revision\b",
    r"\bprevious draft\b",
    r"\bnot (?:a )?(?:substitute|proof of complete call resolution)\b",
    r"\bnot supervisor acceptance\b",
    r"\bno image generator\b",
    r"\bnot GUI behavior\b",
    r"\bwithout requiring readers\b",
    r"\bmust be confirmed by the team\b",
    r"\bnot a fourth status\b",
    r"\bIGraphQuery\b",
    r"\bnot claimed\b",
    r"\bpromise of (?:publication|complete coverage)\b",
)


def check_text(text):
    normalized = re.sub(r"\s+", " ", text)
    for pattern in FORBIDDEN:
        assert not re.search(pattern, normalized, re.I), pattern


def verify():
    chapters = REPORT / "chapters"
    source = "\n".join(path.read_text() for path in chapters.glob("*.tex"))
    check_text(source)
    main = (REPORT / "main.tex").read_text()
    assert r"\usepackage{algorithm,algorithmic}" in main
    assert r"\begin{algorithmic}[1]" in main
    assert r"\begin{algorithm}[H]" in main
    algorithms = re.findall(
        r"\\begin\{reportalgorithm\}(.*?)\\end\{reportalgorithm\}", source, re.S
    )
    assert len(algorithms) == 4
    for algorithm in algorithms:
        assert all(command in algorithm for command in (r"\REQUIRE", r"\ENSURE", r"\RETURN"))
        assert algorithm.count(r"\IF{") == algorithm.count(r"\ENDIF")
        assert algorithm.count(r"\FOR{") == algorithm.count(r"\ENDFOR")
    pdf = PdfReader(REPORT / "Patchwork_Mid1_Report.pdf")
    pages = [page.extract_text() or "" for page in pdf.pages]
    check_text("\n".join(pages))
    locations = []
    for number, title in enumerate(
        ("Build, retrieve", "Map an issue", "Fuse four", "Pack ranked"), start=1
    ):
        matches = [i + 1 for i, page in enumerate(pages) if f"Algorithm {number} {title}" in page]
        assert len(matches) == 1, (number, matches)
        assert "Require:" in pages[matches[0] - 1] and "Ensure:" in pages[matches[0] - 1]
        locations.append({"algorithm": number, "pdf_page": matches[0]})
    implementation = (chapters / "chapter6_iteration1.tex").read_text()
    assert implementation.count(r"\begin{reportcode}") == 3
    assert implementation.count(r"\end{reportcode}") == 3
    assert "frame=none,numbers=left" in main
    bibliography = (REPORT / "references/bibliography.tex").read_text()
    for key in ("handbook", "template", "guide", "midrubric"):
        assert f"\\bibitem{{{key}}}" not in bibliography
        assert not re.search(r"\\cite\{[^}]*\b" + key + r"\b", source)
    explanation = json.loads((HERE / "explanation-verification.json").read_text())
    channel_table = (HERE / "worked-channels.tex").read_text()
    for row in explanation["worked_channels"]:
        total = sum(1 / (60 + r) for r in row["positions"].values() if r is not None)
        assert abs(total - row["score"]) < 1e-14
        cells = " & ".join(str(r) if r is not None else "---" for r in row["positions"].values())
        assert f"{cells} & {total:.6f}" in channel_table
    assert explanation["retained_calls"] == {"resolved": 256}
    return {
        "checked_on": datetime.now().astimezone().date().isoformat(),
        "editorial_patterns_checked": len(FORBIDDEN),
        "algorithms": locations,
    }


def self_test():
    caught = []
    for bad in ("This report revision", "A previous draft", "not a fourth status", "IGraphQuery"):
        try:
            check_text("Valid content. " + bad)
        except AssertionError:
            caught.append(bad)
        else:
            raise AssertionError(f"Undetected editorial residue: {bad}")
    return caught


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    result = verify()
    if args.self_test:
        result["injected_residue_detected"] = self_test()
    (HERE / "editorial-verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
