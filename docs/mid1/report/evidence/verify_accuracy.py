"""Verify revision-scoped report values against Git and run evidence."""

import argparse
import ast
import json
import random
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]


def git_source(path, revision="cd3ca9c"):
    return subprocess.check_output(
        ["git", "show", f"{revision}:{path}"], cwd=REPO
    ).decode("utf-8")


def fields(source, name):
    cls = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == name)
    return [n.target.id for n in cls.body if isinstance(n, ast.AnnAssign)]


def bootstrap(values):
    rng = random.Random(42)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(1000))
    alpha = (1.0 - 0.95) / 2.0
    return sum(values) / n, means[int(alpha * 1000)], means[int((1.0 - alpha) * 1000) - 1]


def verify(report):
    design = (report / "chapters/chapter5_design.tex").read_text()
    node_row = re.search(r"^Node & (.+)$", design, re.M).group(1)
    assert "kind, name, qualified name" not in node_row, "Node table invents stored name fields"
    assert "names are derived from ID" in node_row
    testing = (report / "chapters/chapter8_testing.tex").read_text()
    assert "H1/H2 pass" not in testing, "Protocol is descriptive, not a pass/fail gate"
    assert "not an accept/reject gate" in testing
    intro = (report / "chapters/chapter1_introduction.tex").read_text()
    assert "At Mid-1, Patchwork implements graph construction, retrieval, context assembly, and localization evaluation" in intro
    main_source = (report / "main.tex").read_text()
    assert r"\baseline" not in main_source
    labels = json.loads((report / "evidence/implementation-records.json").read_text())
    assert labels["records"]["Mid-1 evaluated implementation"] == "cd3ca9c"
    assert labels["records"]["Earlier main version"] == "eff509d"
    original_validation = json.loads((HERE / "validation-cd3ca9c.json").read_text())
    assert json.loads((report / "evidence/validation-mid1.json").read_text()) == original_validation
    for chapter in (report / "chapters").glob("*.tex"):
        text = chapter.read_text()
        assert not re.search(r"\b[0-9a-f]{7,40}\b", text), chapter.name
        assert "snapshot" not in text.lower(), chapter.name
        assert r"\baseline" not in text, chapter.name
        assert "implementation-records.json" not in text, chapter.name
    appendix_history = (report / "chapters/appendix_repository.tex").read_text()
    assert "earlier recorded checks" in appendix_history
    assert "Mid-1 results" in appendix_history
    assert "not merged into main" not in appendix_history

    original = json.loads((HERE / "validation-cd3ca9c.json").read_text())
    fresh = json.loads((REPO / ".scratch/report-verification-newer.json").read_text())
    main = json.loads((REPO / ".scratch/report-verification-main.json").read_text())
    for key in ("nodes", "edges", "sha256", "repeat_hash_equal", "context"):
        assert fresh[key] == original[key], f"Baseline rerun differs: {key}"
    for key in ("aggregate", "file_at_1_ci", "func_mrr_ci", "gates", "gate_thresholds"):
        assert fresh["e1"][key] == original["e1"][key], f"E1 rerun differs: {key}"
    assert sum(fresh["build_report"]["node_counts"].values()) == fresh["nodes"]
    assert sum(fresh["build_report"]["edge_counts"].values()) == fresh["edges"]
    assert sum(fresh["build_report"]["resolution"].values()) == fresh["build_report"]["edge_counts"]["calls"]
    appendix = (report / "chapters/appendix_test_cases.tex").read_text()
    issues = {x["issue_id"]: x for x in fresh["e1"]["issues"]}
    for row in fresh["context"]:
        issue = row["issue"]
        rank = issues[issue]["metrics"]["true_fix_rank"]
        expected = f"{issue} & {rank if rank is not None else 'Outside 15'} & {row['estimated_tokens']:,} & {row['nodes']} & {'Yes' if row['fix_node_included'] else 'No'}"
        assert expected in appendix, f"Context appendix differs for issue {issue}"
    assert sum(r["fix_node_included"] for r in fresh["context"]) == 8
    assert {r["issue"] for r in fresh["context"] if not r["fix_node_included"]} == {"3659", "6586"}

    held = json.loads((HERE / "source-records/swebench-pro-results.json").read_text())
    committed = json.loads(git_source("docs/eval/swebench-pro-results.json"))
    assert held == committed, "Preserved held-out evidence differs from baseline Git object"
    assert len(held["per_instance"]) == held["n_instances"] == 79 and not held["errors"]
    checks = {}
    for aggregate, per_item in (("file_at_1", "file_at_1"), ("file_at_10", "file_at_10"), ("func_mrr", "function_mrr"), ("func_map", "function_map")):
        point, low, high = bootstrap([r[per_item] for r in held["per_instance"]])
        recorded = held["aggregates"][aggregate]
        assert all(abs(a - b) < 1e-12 for a, b in zip((point, low, high), (recorded["point"], recorded["ci_low"], recorded["ci_high"])))
        for value in (point, low, high):
            assert f"{value:.6f}" in testing, f"Missing held-out value: {value}"
        checks[aggregate] = {"point": point, "ci_low": low, "ci_high": high}

    graph_source = git_source("src/patchwork/m1_graph/graph.py")
    record_fields = {name: fields(graph_source, name) for name in ("Node", "Span", "Edge")}

    quality = json.loads((HERE / "quality-recheck-2026-10-13.json").read_text())
    assert len(quality["checks"]) == 8 and all(r["exit_code"] == 0 for r in quality["checks"])
    result = {
        "checked_on": "2026-10-13", "technical_baseline": "cd3ca9c",
        "main_at_check": "879d017", "main_implementation_revision": "eff509d",
        "baseline_matches_prior_measurements": True,
        "held_out_fresh_execution": False, "held_out_recomputed_aggregates": checks,
        "baseline_record_fields": record_fields,
        "main_at_original_verification": {k: main[k] for k in ("nodes", "edges", "sha256")},
        "report_baseline": {k: fresh[k] for k in ("nodes", "edges", "sha256")},
        "newer_single_build_seconds": fresh["single_build_seconds"],
        "main_e1": main["e1"]["aggregate"], "baseline_e1": fresh["e1"]["aggregate"],
        "fresh_checks": quality,
        "limits": ["Live issue/CI state unverified", "Full held-out execution not rerun", "Actual model tokenizer and mutation adequacy unverified", "Human review/signatures pending"],
    }
    return result, main, fresh


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--report-root", type=Path, default=HERE.parent)
    args = parser.parse_args()
    result, main, fresh = verify(args.report_root)
    if args.report_root.resolve() == HERE.parent.resolve():
        for name, data in (("accuracy-audit.json", result), ("verification-main-2026-10-13.json", main), ("verification-cd3ca9c-2026-10-13.json", fresh)):
            (HERE / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
