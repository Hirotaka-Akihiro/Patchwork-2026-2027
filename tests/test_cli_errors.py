"""CLI error-path coverage: ``patchwork.cli.app`` invoked in-process.

Pins the observable failure contract for the three implemented commands
(``m1 build``, ``m2 rank``, ``m2 eval``) when their required inputs are
missing or malformed. Contracts pinned (against ``src/patchwork/cli.py``):

1. ``m1 build`` with a ``root`` that is not a directory (e.g. a regular
   file) → ``app`` returns int 2, prints ``error: not a directory: <path>``
   to stdout, and raises nothing (no uncaught traceback at the API
   boundary).
2. ``m1 build`` with a nonexistent ``root`` → same contract as (1).
3. ``m2 rank`` with a valid issue file but a missing ``--graph`` file →
   ``app`` raises ``SystemExit(2)`` (same code as argparse usage errors),
   printing ``error: graph file not found: <path>`` to stdout; no
   ``FileNotFoundError``/traceback escapes.
4. ``m2 eval`` with a missing ``--graph`` file → same ``SystemExit(2)``
   contract as (3) (the graph is loaded before the E1 dir is checked).
5. ``m2 eval`` with a valid graph but a missing ``--e1`` directory →
   ``app`` returns int 2, prints ``error: E1 directory not found: <path>``.

All tests are offline: no corpus, no network; only tiny synthetic files in
``tmp_path``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from patchwork.cli import app


def _graph_json(tmp_path: Path) -> Path:
    """Write a minimal (empty) graph JSON file and return its path."""
    p = tmp_path / "graph.json"
    p.write_text(json.dumps({"nodes": [], "edges": []}) + "\n", encoding="utf-8")
    return p


def _assert_no_traceback_spew(capsys: pytest.CaptureFixture[str]) -> None:
    """The API boundary must fail clean, not with an uncaught traceback."""
    err = capsys.readouterr().err
    assert "Traceback (most recent call last)" not in err
    assert "Traceback" not in err


# ---------------------------------------------------------------------------
# 1. m1 build: root is a file, not a directory
# ---------------------------------------------------------------------------


def test_m1_build_not_a_directory_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    f = tmp_path / "not_a_dir.py"
    f.write_text("x = 1\n", encoding="utf-8")

    rc = app(["m1", "build", str(f)])

    assert rc == 2
    out = capsys.readouterr().out
    assert f"error: not a directory: {f}" in out
    _assert_no_traceback_spew(capsys)


# ---------------------------------------------------------------------------
# 2. m1 build: nonexistent root
# ---------------------------------------------------------------------------


def test_m1_build_nonexistent_root_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    missing = tmp_path / "no-such-tree"

    rc = app(["m1", "build", str(missing)])

    assert rc == 2
    out = capsys.readouterr().out
    assert f"error: not a directory: {missing}" in out
    _assert_no_traceback_spew(capsys)


# ---------------------------------------------------------------------------
# 3. m2 rank: missing graph file (valid issue file)
# ---------------------------------------------------------------------------


def test_m2_rank_missing_graph_raises_systemexit_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    issue = tmp_path / "issue.txt"
    issue.write_text("greeting greet\n", encoding="utf-8")
    missing_graph = tmp_path / "no-such-graph.json"

    with pytest.raises(SystemExit) as excinfo:
        app(["m2", "rank", str(issue), "--graph", str(missing_graph)])

    assert excinfo.value.code == 2
    out = capsys.readouterr().out
    assert f"error: graph file not found: {missing_graph}" in out
    _assert_no_traceback_spew(capsys)


# ---------------------------------------------------------------------------
# 4. m2 eval: missing graph file
# ---------------------------------------------------------------------------


def test_m2_eval_missing_graph_raises_systemexit_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    missing_graph = tmp_path / "no-such-graph.json"
    e1 = tmp_path / "e1"
    e1.mkdir()

    with pytest.raises(SystemExit) as excinfo:
        app(["m2", "eval", "--graph", str(missing_graph), "--e1", str(e1)])

    assert excinfo.value.code == 2
    out = capsys.readouterr().out
    assert f"error: graph file not found: {missing_graph}" in out
    _assert_no_traceback_spew(capsys)


# ---------------------------------------------------------------------------
# 5. m2 eval: missing E1 directory (valid graph)
# ---------------------------------------------------------------------------


def test_m2_eval_missing_e1_dir_returns_2(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    graph = _graph_json(tmp_path)
    missing_e1 = tmp_path / "no-such-e1-dir"

    rc = app(["m2", "eval", "--graph", str(graph), "--e1", str(missing_e1)])

    assert rc == 2
    out = capsys.readouterr().out
    assert f"error: E1 directory not found: {missing_e1}" in out
    _assert_no_traceback_spew(capsys)
