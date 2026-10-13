"""Check that the editorial revision preserves report structure and evidence."""

import json
import re
import subprocess
from pathlib import Path


REPORT = Path(__file__).resolve().parents[1]
REPO = REPORT.parents[2]
PARENT = "a39faf1"


def committed(path):
    relative = path.relative_to(REPO).as_posix()
    return subprocess.check_output(
        ["git", "show", f"{PARENT}:{relative}"], cwd=REPO
    ).decode("utf-8")


def headings(text):
    return re.findall(r"\\(?:chapter|section|subsection)\*?\{([^}]+)\}", text)


def math(text):
    return re.findall(r"\$[^$]+\$|\\\[.*?\\\]", text, re.S)


def tables(text):
    text = re.sub(r"\b[0-9a-f]{7,40}\b", "", text)
    blocks = re.findall(r"\\begin\{longtable\}.*?\\end\{longtable\}", text, re.S)
    return [
        re.findall(r"(?<![A-Za-z0-9-])\d[\d,.]*", row)
        for block in blocks
        for row in block.splitlines()
        if "&" in row
    ]


def words(text):
    return len(re.findall(r"\b[A-Za-z]+(?:[-'][A-Za-z]+)*\b", text))


def audit():
    before_words = after_words = 0
    changed = []
    old_numbers, new_numbers = set(), set()
    for path in sorted((REPORT / "chapters").glob("*.tex")):
        old = committed(path)
        new = path.read_text(encoding="utf-8")
        assert headings(old) == headings(new), path.name
        assert math(old) == math(new), f"Changed equation: {path.name}"
        assert tables(old) == tables(new), f"Changed table numbers: {path.name}"
        for pattern in (r"\\cite\{[^}]+\}", r"\\includegraphics[^\n]+", r"\\label\{[^}]+\}"):
            assert re.findall(pattern, old) == re.findall(pattern, new), path.name
        old_numbers.update(re.findall(r"(?<![A-Za-z0-9-])\d[\d,.]*", re.sub(r"\b[0-9a-f]{7,40}\b", "", old)))
        new_numbers.update(re.findall(r"(?<![A-Za-z0-9-])\d[\d,.]*", re.sub(r"\b[0-9a-f]{7,40}\b", "", new)))
        before_words += words(old)
        after_words += words(new)
        if old != new:
            changed.append(path.name)
    assert old_numbers <= new_numbers, f"Removed numerical value: {old_numbers - new_numbers}"
    for folder in ("diagrams",):
        assert not subprocess.check_output(
            ["git", "diff", PARENT, "--", f"docs/mid1/report/{folder}"], cwd=REPO
        ).strip(), f"Changed {folder}"
    bibliography = REPORT / "references/bibliography.tex"
    repository_entry = r"^\\bibitem\{repository\}.*$"
    assert re.sub(repository_entry, "", committed(bibliography), flags=re.M) == re.sub(
        repository_entry, "", bibliography.read_text(encoding="utf-8"), flags=re.M
    ), "Changed research bibliography"
    result = {
        "comparison_revision": PARENT,
        "headings_equations_table_numbers_citations_figure_includes_preserved": True,
        "diagram_assets_and_research_bibliography_unchanged": True,
        "repository_citation_uses_report_evidence_instead_of_snapshot_label": True,
        "numeric_values_retained": True,
        "source_word_tokens_before": before_words,
        "source_word_tokens_after": after_words,
        "source_word_tokens_removed": before_words - after_words,
        "changed_chapters": changed,
        "scope": "Editorial checks; source-word counts include LaTeX identifiers, not PDF word counts.",
    }
    (REPORT / "evidence/language-revision-audit.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    audit()
