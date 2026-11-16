"""Functional CLI integration tests for ``patchwork m3 mutate``."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from patchwork.cli import app
from patchwork.m1_graph import build_graph


def test_cli_m3_mutate_ranks_edits_and_writes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    calc = repo / "calc.py"
    calc.write_text(
        "def add(a: int, b: int) -> int:\n"
        "    return a + b\n"
        "\n"
        "def multiply(a: int, b: int) -> int:\n"
        "    return a * b\n",
        encoding="utf-8",
    )
    other = repo / "other.py"
    other.write_text("def helper() -> int:\n    return 0\n", encoding="utf-8")

    graph_path = tmp_path / "graph.json"
    graph_path.write_text(json.dumps(build_graph(repo).to_dict()), encoding="utf-8")

    issue = tmp_path / "issue.txt"
    issue.write_text("Bug in multiply: multiply returns wrong product\n", encoding="utf-8")

    out_copy = tmp_path / "mutated.py"
    rc = app(
        [
            "m3",
            "mutate",
            str(calc),
            str(issue),
            "--graph",
            str(graph_path),
            "--op",
            "replace_body",
            "--source",
            "return a * b + 1",
            "--write",
            "--out",
            str(out_copy),
        ]
    )

    assert rc == 0
    out = capsys.readouterr().out
    assert "target: calc.py#multiply" in out
    assert "gate: accepted" in out
    assert "changed: true" in out
    assert "post_span: calc.py:" in out
    assert "--- a/calc.py" in out

    expected = (
        "def add(a: int, b: int) -> int:\n"
        "    return a + b\n"
        "\n"
        "def multiply(a: int, b: int) -> int:\n"
        "    return a * b + 1\n"
    )
    assert calc.read_text(encoding="utf-8") == expected
    assert out_copy.read_text(encoding="utf-8") == expected
    assert other.read_text(encoding="utf-8") == "def helper() -> int:\n    return 0\n"


def test_cli_m3_mutate_explicit_node_id_dry_run(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    calc = repo / "calc.py"
    original = "def add(a: int, b: int) -> int:\n    return a + b\n"
    calc.write_text(original, encoding="utf-8")

    graph_path = tmp_path / "graph.json"
    graph_path.write_text(json.dumps(build_graph(repo).to_dict()), encoding="utf-8")
    issue = tmp_path / "issue.txt"
    issue.write_text("unrelated issue text\n", encoding="utf-8")

    rc = app(
        [
            "m3",
            "mutate",
            str(calc),
            str(issue),
            "--graph",
            str(graph_path),
            "--node-id",
            "calc.py#add",
            "--op",
            "insert_statement",
            "--position",
            "body_start",
            "--source",
            "total = a + b",
        ]
    )

    assert rc == 0
    out = capsys.readouterr().out
    assert "target: calc.py#add" in out
    assert "changed: true" in out
    assert "+    total = a + b" in out
    assert calc.read_text(encoding="utf-8") == original
