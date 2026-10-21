"""Verify teacher-note coverage and displayed results against current/stored evidence."""

import json
import random
import re
from datetime import datetime
from pathlib import Path

from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent
REPO = HERE.parents[3]


def bootstrap(values):
    rng = random.Random(42)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(1000))
    alpha = (1.0 - 0.95) / 2.0
    return sum(values) / n, means[int(alpha * 1000)], means[int((1 - alpha) * 1000) - 1]


def verify():
    chapters = REPORT / "chapters"
    sources = "\n".join(p.read_text(encoding="utf-8") for p in chapters.glob("*.tex"))
    requirements = (chapters / "chapter4_requirements.tex").read_text(encoding="utf-8")
    assert requirements.count(r"\begin{table}[H]") == 7, "Seven whole use-case tables"
    assert not re.search(r"\bUC[- ]?\d", sources), "Use names, not UC codes"
    for group, minimum in ((1, 5), (2, 5), (3, 3), (4, 3), (5, 3), (6, 3)):
        ids = set(re.findall(rf"^FR-{group}\.(\d+) &", requirements, re.M))
        assert len(ids) == minimum, f"Missing granular group FR-{group}"
    for name in ("domain", "records", "data-flow", "workflow"):
        assert f"diagrams/{name}.pdf" in sources
    assert "not a syntax guarantee" in sources
    assert "not an accept/reject gate" in sources
    assert "No LLM, patch generation, or repair loop" in sources
    assert "p < 0.05" not in sources and "runtime GUI" not in sources
    current = json.loads((HERE / "validation-teacher-review.json").read_text())
    prior = json.loads((HERE / "validation-mid1.json").read_text())
    assert (current["nodes"], current["edges"]) == (1273, 3921)
    assert current["repeat_hash_equal"]
    assert current["e1"]["aggregate"] == prior["e1"]["aggregate"]
    assert current["context"] == prior["context"]
    assert current["build_report"]["resolution"] == {
        "resolved": 626,
        "ambiguous": 3,
        "unresolved": 1937,
    }
    appendix = (chapters / "appendix_test_cases.tex").read_text(encoding="utf-8")
    issues = {r["issue_id"]: r for r in current["e1"]["issues"]}
    for row in current["context"]:
        rank = issues[row["issue"]]["metrics"]["true_fix_rank"]
        text = (
            f"{row['issue']} & {rank if rank is not None else 'Outside 15'} & "
            f"{row['estimated_tokens']:,} & {row['nodes']} & "
            f"{'Yes' if row['fix_node_included'] else 'No'}"
        )
        assert text in appendix, text
    held = json.loads((REPO / "docs/eval/swebench-pro-results.json").read_text())
    assert held["n_instances"] == len(held["per_instance"]) == 79 and not held["errors"]
    testing = (chapters / "chapter8_testing.tex").read_text(encoding="utf-8")
    recomputed = {}
    for name, row_key in (
        ("file_at_1", "file_at_1"),
        ("file_at_10", "file_at_10"),
        ("func_mrr", "function_mrr"),
        ("func_map", "function_map"),
    ):
        values = bootstrap([r[row_key] for r in held["per_instance"]])
        recorded = held["aggregates"][name]
        assert all(
            abs(a - b) < 1e-12
            for a, b in zip(
                values, (recorded["point"], recorded["ci_low"], recorded["ci_high"]), strict=True
            )
        )
        for value in values:
            assert f"{value:.3f}" in testing
        recomputed[name] = dict(zip(("point", "ci_low", "ci_high"), values, strict=True))
    example = json.loads((HERE / "worked-example.json").read_text())
    nodes = {n["id"]: n for n in example["graph"]["nodes"]}
    assert len(nodes) == 3 and len(example["graph"]["edges"]) == 3
    assert example["ranked"][0]["node_id"] == "pricing.py#calculate_total"
    diagram = (REPORT / "diagrams/worked-graph.puml").read_text()
    for name, alias in (("calculate_total", "total"), ("checkout", "checkout")):
        span = nodes["pricing.py#" + name]["span"]
        assert f"{name}\\nfunction, lines {span['start_line']}-{span['end_line']}" in diagram
        assert f"module --> {alias} : contains" in diagram
    assert "checkout -left-> total : calls (resolved)" in diagram
    context_tex = (HERE / "worked-context.tex").read_text().strip()
    expected = (
        "\\begin{lstlisting}\n"
        + example["context"]["rendered_text"].replace("\r\n", "\n")
        + "\\end{lstlisting}"
    )
    assert context_tex == expected
    quality = json.loads((HERE / "quality-teacher-review.json").read_text())
    assert all(c["exit_code"] == 0 for c in quality["checks"])
    assert "257 passed in 58.41s" in quality["checks"][-1]["stdout"]
    pdf = PdfReader(REPORT / "Patchwork_Mid1_Report.pdf")
    text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    for forbidden in ("cd3ca9c", "UC-1", "runtime GUI", "snapshot"):
        assert forbidden not in text
    result = {
        "checked_on": datetime.now().astimezone().date().isoformat(),
        "diagnostic_measurements_recorded_on": current["checked_on"],
        "pages": len(pdf.pages),
        "teacher_notes": {
            "tabular_use_cases": 7,
            "named_use_case_labels": True,
            "granular_requirements": True,
            "domain_records_dataflow_views": True,
        },
        "current_e1_matches_prior_metrics": True,
        "current_context_matches_prior": True,
        "held_out_aggregates_recomputed": recomputed,
        "held_out_execution_rerun": False,
        "example_checked": True,
        "tests": 257,
        "limitations": [
            "Automated checks do not certify all prose/UML semantics",
            "Human review, contributions, signatures and minutes require confirmation",
        ],
    }
    (HERE / "teacher-review-verification.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    verify()
